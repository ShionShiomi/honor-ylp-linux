# SPDX-License-Identifier: GPL-2.0-only
"""One attachment. The caller supplies display, Hall and service events."""
from collections import deque
from struct import pack, unpack_from

from lifecycle import Monitor, SLEEP
from touchpad import indirect
from posture import Posture
from wire import ACK, Decoder, outgoing
from queries import NAME_QUERY, INFO_QUERY as INFO, Queries


def status(op, value):
    return bytes((58, op, 1, 1, int(value)))


def clock_message(epoch_ms, zone_minutes):
    return (bytes.fromhex('3a0c0106') + epoch_ms.to_bytes(8, 'big')[-6:]
            + bytes((2, 2, zone_minutes >= 0, abs(zone_minutes)//15)))


def identity(model, address, digest=None):
    if len(model) != 4 or len(address) != 6:
        return None
    msg = bytes.fromhex('3a020104') + model + b'\x02\x06' + address
    # J 102cf8 allocates 50 bytes even when hashSha256 returns byte[0].
    if digest is None:
        digest = b''
    if len(digest) not in (0, 32):
        raise ValueError('expected SHA256')
    return (msg + b'\x03\x20' + digest).ljust(50, b'\0')


class Session:
    def __init__(self, emit, notify=lambda *_: None, profile=None):
        self.monitor = Monitor(self, notify, profile)
        self.emit = emit
        self.queries = Queries()
        self.forwarded = set()
        self.require_pose = False
        self.verified = False
        self.cover_grace = None
        self.callback = None
        self.rx = Decoder()
        self.pose = Posture()
        self.queue = deque()
        self.seq = self.echo = 0
        self.previous = self.pending = self.info = self.desc = None
        self.hello = self.created = self.connected = self.ended = False
        self.legacy = self.interactive = False
        self.closed = self.visible = self.lock = self.published = None

    @property
    def ready(self):
        return bool(self.hello and self.info and self.desc and not self.ended
                    and not self.monitor.probing)

    def _destroy(self):
        if self.created:
            self.emit(pack('<I', 1).ljust(4380, b'\0'))
            self.created = False

    @property
    def accepts_input(self):
        return (self.ready and self.connected and self.interactive
                and self.closed is False and not self.lock
                and (not self.require_pose or self.published is False))

    def _sync(self):
        # During a keyboard reboot keep an output-only UHID for the two
        # stock notifications, never forward input through that exception.
        output_only = self.ready and not self.interactive and self.monitor.reboot_outputs
        if not (self.accepts_input or output_only):
            self._destroy()
        elif not self.created:
            name, vid, pid = self.info
            # Portable record: zero pointer, descriptor after the event.
            # Only the writer binds a pointer in its own address space.
            create = pack('<I128s64s64sQHHIIII', 0, name, b'', b'', 0,
                          len(self.desc), 6, vid, pid, 0, 0)
            self.emit(create.ljust(4380, b'\0') + indirect(self.desc))
            self.created = True

    def detach(self):
        if self.ended:
            return
        try:
            self._destroy()
        finally:
            self.ended = True
            self.created = self.connected = False
            self.queue.clear()
            self.rx = Decoder()
            self.pose = Posture()
            self.pending = self.info = self.desc = self.lock = self.published = None
            self.queries.clear()
            self.callback = None
            self.monitor.finish()

    def disconnect(self):
        self.queries.clear()
        self.connected = False
        self.interactive = False
        self.closed = None
        self.monitor.reboot_outputs = 0
        self._destroy()

    def wakeup(self):
        # D c294..c2a0 clears both ready bytes, cache and sleep marker.
        # A wake notification alone is neither a display event nor an unlock.
        self.pose = Posture()
        self.published = None
        self.monitor.asleep = False

    def observation(self, line, axes):
        self.pose.observation(line, axes)
        return self.decide()

    def start(self, epoch_ms, zone_minutes, interactive, visible, nfc=None, reboot=False):
        if not self.ready:
            raise ValueError('incomplete handshake')
        if self.connected and not reboot:
            return
        self.connected = True
        self.queue.append(clock_message(epoch_ms, zone_minutes))
        if nfc:
            msg = identity(*nfc)
            if msg:
                self.queue.append(msg)
        self.screen(interactive)
        if reboot:
            # J 103f56, 1048ba, 102ee2: cached signed byte starts at -1.
            self.queue.append(status(10, 255 if self.closed is None else self.closed))
        self.visible = visible  # local 3a/12
        self.queries.begin(self.monitor.last or 0)
        self.queue.extend((NAME_QUERY, INFO))

    def screen(self, on):
        if self.require_pose and not on:
            self.wakeup()
        self.interactive = bool(on)
        if self.connected:
            self.queue.append(status(11, self.interactive))
        self._sync()

    def hall(self, mask):
        if self.require_pose and mask & 1:
            self.wakeup()
        self.closed = bool(mask & 1)
        if self.connected:
            self.queue.append(status(10, self.closed))
        self._sync()
        self.decide()

    def decide(self):
        if self.ready and self.closed is not None:
            # D ba64 consumes tablet readiness before checking cover (bba8).
            result = self.pose.take()
            if self.closed:
                return None
            if result and self.published != result.locked:
                self.published = self.lock = result.locked
                self.queue.append(status(6, self.lock))
                self.monitor.notify('hardware_keyboard_locked', int(self.lock))
                self._sync()
            return result

    def feed(self, data):
        if self.ended:
            raise EOFError
        for flags, echo, peer, body in self.rx.feed(data):
            self.monitor.received = True
            if body.startswith(b'\x3a\xff'):
                continue
            if flags & 16:
                self.echo = peer
                self.queue.appendleft(ACK)
            if peer == self.previous:
                continue
            self.previous = peer
            # D 9efc before a110. D a148 consumes a short matching ACK.
            if flags & 64 and self.pending and self.pending[0] == echo:
                self.pending = None
                if self.monitor.inflight and self.monitor.inflight[:2] in (b'\x3a\x0a', b'\x3a\x0b', b'\x3a\x15'):
                    print('YLP_ACK MATCH', self.monitor.inflight[:2].hex(), echo, flush=True)
                self.cover_grace = None
                self.monitor.complete()
                if len(body) <= 3:
                    continue
            if len(body) >= 2:
                self._dispatch(body)

    def _dispatch(self, body):
        group, op = body[:2]
        if group == 20 and op == 5 and not self.ready:
            self.legacy = True
        if group in (58, 46) and op in (3, 4) and self.created and self.accepts_input and len(body) > 2:
            self.emit(pack('<I4096sH278x', 8, body[2:], len(body)-2))
            self.forwarded.add(op)
        if self.connected:
            self.queries.reply(body)
        if group != 58:
            return
        if op == 13:
            reboot = self.ready
            if reboot:
                if self.require_pose:
                    self.wakeup()
                self.monitor.reboot()
            self.queue.append(status(13, 3 if reboot else 2))
            self._destroy()
            self.hello = True
            # D c660 -> a450 -> a770 -> d49c, then registered J handler.
            if reboot and self.connected and self.callback and len(body) >= 4:
                self.callback()
        elif op == 8 and not self.ready and len(body) >= 12:
            n = body[3]
            if 0 < n <= 127 and len(body) >= n+12:
                pid, vid = unpack_from('<H2xH', body, n+6)
                self.info = body[4:4+n], vid, pid
        elif op == 1 and not self.ready and len(body) > 5:
            size, = unpack_from('<H', body, 3)
            if size == len(body)-5:
                self.desc = body[5:]
        elif op == 5 and len(body) == 34:
            if self.require_pose and self.connected and (self.closed or not self.interactive):
                return
            self.pose.accessory(body[4:])
        elif op == 15:
            self.published = None
        elif op == 6 and len(body) == 5 and body[4] in (0, 1):
            self.lock = bool(body[4])
            self.monitor.notify('hardware_keyboard_locked', body[4])
        self.decide()
        self._sync()

    def output(self, event):
        kind, = unpack_from('<I', event)
        if kind in (9, 13):
            self.emit(pack('<IIHH', kind+1, unpack_from('<I', event, 4)[0], 5, 0))
        elif kind == 6 and self.created and len(event) >= 4103:
            if not self.interactive and not self.monitor.reboot_outputs:
                return
            n, typ = unpack_from('<HB', event, 4100)
            if typ == 1 and 2 <= n <= 32 and event[4] == 1:
                self.queue.append(bytes((58, 9, 1, n-1)) + event[5:4+n])
                if self.monitor.reboot_outputs:
                    self.monitor.reboot_outputs -= 1
                    self._sync()

    def transmit(self, write, now_ms, replay=False):
        """Single writer. Deadline starts at completed write, including turnaround."""
        if self.ended:
            return False
        if self.pending:
            seq, packet, deadline, retries = self.pending
            if now_ms() >= deadline:
                body = self.monitor.inflight
                opcode = packet[12:14].hex()
                # A post-link close gets a separate grace period. Input
                # suppression is already in effect. Never replay or forge an ACK.
                if (not replay and self.verified and self.connected and
                        body == status(10, True) and packet[12:17] == body):
                    if self.cover_grace != seq:
                        self.cover_grace = seq
                        self.pending = seq, packet, deadline + 46, retries
                        print('YLP_ACK GRACE', opcode, seq, flush=True)
                        return False
                    print('YLP_ACK UNCONFIRMED', opcode, seq, self.rx.invalid,
                          self.rx.discarded, flush=True)
                    self.pending = self.monitor.inflight = self.cover_grace = None
                    return False
                # D b0ec..b208, b370..b480. Reuse the complete frame.
                # Only 3a/15 completion can enable sleep monitoring.
                sleep = body == SLEEP and packet[12:17] == SLEEP
                display = (self.verified and self.connected and
                           body in (status(11, False), status(11, True)) and
                           packet[12:17] == body)
                retryable = sleep or display
                if retryable and retries >= 2:
                    print('YLP_ACK EXHAUSTED', opcode, seq, retries,
                          self.rx.invalid, self.rx.discarded, flush=True)
                    self.pending = self.cover_grace = None
                    self.monitor.complete()
                    return False
                if not retryable and (not replay or retries >= 2):
                    print('YLP_ACK TIMEOUT', opcode, seq, self.rx.invalid,
                          self.rx.discarded, flush=True)
                    raise TimeoutError('missing peer ACK')
                write(packet)
                self.pending = seq, packet, now_ms()+23, retries+1
                if retryable:
                    print('YLP_ACK RETRY', opcode, seq, retries+1,
                          self.rx.invalid, self.rx.discarded, flush=True)
                return True
            # D b150 blocks the sole writer. Incoming ACK requests can
            # preempt queued work, never the current transaction.
            return False
        if not self.queue:
            return False
        body = self.queue.popleft()
        self.monitor.before(body, now_ms())
        packet = outgoing(body, self.seq, self.echo)
        write(packet)
        if packet[6] & 16:
            self.pending = self.seq, packet, now_ms()+23, 0
            if body[:2] in (b'\x3a\x0a', b'\x3a\x0b', b'\x3a\x15'):
                print('YLP_ACK WAIT', body[:2].hex(), self.seq, int(body[-1]), flush=True)
        else:
            self.monitor.complete()
        self.seq = (self.seq+1) & 65535
        return True
