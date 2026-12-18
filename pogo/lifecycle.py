# SPDX-License-Identifier: GPL-2.0-only
"""Normal daemon timers and local notifications. No GPIO or procfs operations."""
from hashlib import sha256

from wire import ACK

SLEEP = bytes.fromhex('3a15010101')
LEGACY = bytes.fromhex('14050204')
START = 'POGOPIN_KEYBOARD_DEAMON=START'
STOP = 'POGOPIN_KEYBOARD_DEAMON=STOP'
CONNECTED = 'POGOPIN_KEYBOARD=START'
DISCONNECTED = 'POGOPIN_KEYBOARD=STOP'
WAKE = 'pogopin:wakeup'


def fallback_profile(daemon):
    # D 958c..960c. Keep both name and descriptor in private test memory.
    if sha256(daemon).hexdigest() != '3b78f977a2784dfc54470c5a281fc9033c8d1dcc0cc0478eac300156276aeaab':
        raise ValueError('unexpected keyboard_daemon')
    return (daemon[0x35ef:0x3600], 0x09c6, 0x0511), daemon[0x18628:0x1879a]


class LinkSilent(TimeoutError):
    """The connected accessory stopped sending valid frames."""


class MissingProfile(TimeoutError):
    """No normal profile by the stock legacy decision point."""


class Monitor:
    def __init__(self, session, notify, profile):
        self.s = session
        self.notify = notify
        self.profile = profile
        self.check = self.beat = self.idle = None
        self.checks = self.missed = 0
        self.probing = self.received = self.activity = False
        self.off = self.asleep = self.irq_requested = False
        self.reboot_outputs = 0
        self.inflight = None
        self.last = None
        self.updating = self.update_finished = False

    def handshake(self, now):
        if self.last is not None:
            raise ValueError('monitor already started')
        self.check = now + 500
        self.last = now

    def result(self, value):
        for target in ('keyboard_pogo_pin', 'keyboard_power'):
            self.notify(target, value)

    def fail(self, reason, error=TimeoutError):
        self.result('FAILED')
        self.s.detach()
        raise error(reason)

    def _check(self):
        # D 94ec..957c, 9794..9930. Only the legacy branch sends 14/05.
        self.checks += 1
        if not self.probing:
            if self.s.ready:
                self.check = None
                self.result('SUCCESS')
            elif self.checks == 18:
                if self.profile is None:
                    self.fail('missing verified fallback profile', MissingProfile)
                self.probing = True
                self.s.info, self.s.desc = self.profile
                self.s.queue.append(LEGACY)
                self.checks = 0
                self.check += 100
            else:
                self.check += 500
        elif self.s.legacy:
            self.check = None
            self.probing = False
            self.s.hello = True
            self.s._sync()
            self.result('SUCCESS')
        elif self.checks == 10:
            self.fail('handshake timeout')
        else:
            self.check += 100

    def _stop_beat(self):
        self.beat = None
        self.missed = 0
        self.received = False

    def _sleep_request(self):
        self.s.queue.append(SLEEP)
        if self.beat is not None:
            self._stop_beat()

    def _wake_link(self, now):
        self.notify('message_enable_int', 'OFF')
        self.irq_requested = self.asleep = False
        if self.beat is None:
            self.beat = now + 500

    def before(self, body, now):
        # D aae4..ac18, b498..b564, then aa44 -> 876c. Local 3a/12
        # never reaches this writer. Only a non-ACK leaves link sleep.
        if len(body) == 5 and body[:2] == b'\x3a\x0b':
            self.off = not body[4]
            if self.off:
                # A wake queued before this write must not be followed by
                # a stale automatic sleep request.
                if (self.beat is not None and not self.s.interactive and
                        not (self.updating or self.update_finished)):
                    self._sleep_request()
                if self.idle is None:
                    self.idle = now + 60000
                    self.activity = False
            else:
                self.idle = None
                self._wake_link(now)
        if self.asleep and self.off and body != ACK:
            self._wake_link(now)
        self.inflight = body

    def complete(self):
        body, self.inflight = self.inflight, None
        if body == SLEEP:
            self.irq_requested = self.asleep = True
            self.activity = False
            self.notify('message_enable_int', 'ON')
        elif self.off and body and body[0] != 58 and body[1] != 11:
            # D b438..b47c tests the two bytes separately.
            self.activity = True
            self.asleep = False

    def reboot(self):
        self.reboot_outputs = 2
        self.update_finished = False
        self._stop_beat()

    def deadline(self, *, include_beat=True):
        pending = self.s.queries.waiting
        query = pending[0][0] if pending else None
        return min((t for t in (self.check, self.beat if include_beat else None, self.idle, query)
                    if t is not None), default=None)

    def heartbeat(self, now):
        # D 90d8..919c waits afresh after each sample. One RX flag
        # cannot tell us how many past windows were empty.
        if self.beat is None or now < self.beat:
            return
        late = int(now - self.beat)
        self.beat = now + 500
        self.missed = 0 if self.received else self.missed + 1
        self.received = False
        if self.missed or late >= 500:
            print('YLP_BEAT', 'missed', self.missed, 'late_ms', late,
                  'invalid', self.s.rx.invalid, 'discarded', self.s.rx.discarded,
                  flush=True)
        if self.missed >= (30 if self.update_finished else 3):
            self.fail('heartbeat timeout', LinkSilent)

    def advance(self, now, *, defer_beat=False):
        if self.last is not None and now < self.last:
            raise ValueError('clock moved backwards')
        self.last = now
        while (due := self.deadline(include_beat=not defer_beat)) is not None and due <= now:
            self.s.queries.expire(due, self.notify)
            if self.check == due:
                self._check()
            if not defer_beat and self.beat == due:
                self.heartbeat(now)
            if self.idle == due:
                self.idle += 60000
                if self.activity:
                    self.activity = False
                elif self.beat is not None or not self.asleep:
                    self._sleep_request()

    def finish(self):
        self._stop_beat()
        self.check = self.idle = self.inflight = None
        if self.irq_requested:
            self.notify('message_enable_int', 'OFF')
        self.irq_requested = self.asleep = False


class Controller:
    """Model Android service events, with caller-provided transport and state."""
    def __init__(self, factory, metadata, notify=lambda *_: None):
        self.factory, self.metadata = factory, metadata
        self.notify = notify
        self.endpoint = None
        self.system_ready = self.waiting = False

    def listener_ready(self):
        self.notify('message_uevent_listener_ready', 'READY')

    def _start(self):
        if self.endpoint and self.waiting and self.system_ready:
            session = self.endpoint.session
            if session.ready:
                session.start(**self.metadata())
                self.waiting = False

    def event(self, name):
        if name == START:
            if self.endpoint is None:
                self.endpoint = self.factory()
                self.endpoint.session.callback = self.service_reboot
        elif name == STOP:
            self.close()
        elif name == CONNECTED:
            self.waiting = True
            self._start()
        elif name == DISCONNECTED:
            self.waiting = False
            if self.endpoint:
                self.endpoint.session.disconnect()
        elif name == WAKE and self.endpoint:
            self.endpoint.session.wakeup()

    def running(self):
        self.system_ready = True
        self._start()

    def service_reboot(self):
        # J 10446c, separate from the UART HELLO path.
        if self.endpoint and self.endpoint.session.connected:
            self.endpoint.session.start(**self.metadata(), reboot=True)

    def step(self, timeout=0):
        if not self.endpoint:
            raise EOFError
        try:
            sent = self.endpoint.step(timeout)
            self._start()
            return sent
        except Exception:
            self.close()
            raise

    def close(self):
        self.waiting = False
        link, self.endpoint = self.endpoint, None
        if link:
            link.close()
