# SPDX-License-Identifier: GPL-2.0-only
"""No device discovery. Borrow two nonblocking descriptors from a caller."""
import ctypes
import os
import struct
import select
import time
from session import Session


def send(fd, data):
    if os.write(fd, data) != len(data):
        raise OSError('short record')


def write_uhid(fd, record):
    # Legacy ARM64 UHID_CREATE carries a synchronous userspace pointer.
    if record[:4] != bytes(4):
        send(fd, record)
        return
    event = bytearray(record[:4380])
    n, = struct.unpack_from('<H', event, 268)
    if not n or len(record) != 4380+n or struct.calcsize('P') != 8:
        raise ValueError('invalid native descriptor')
    descriptor = ctypes.create_string_buffer(record[4380:], n)
    struct.pack_into('<Q', event, 260, ctypes.addressof(descriptor))
    send(fd, event)


def now():
    return time.monotonic_ns() / 1000000


class Endpoint:
    def __init__(self, relay, uhid, writer=write_uhid, *, clock=now,
                 notify=lambda *_: None, profile=None, release=None):
        self.clock = clock
        self.release = release
        self.relay = relay
        self.uhid = uhid
        self.session = Session(lambda record: writer(uhid, record), notify, profile)
        self.session.monitor.handshake(clock())
        self.poll = select.poll()
        self.poll.register(relay, select.POLLIN)

    def close(self):
        try:
            self.session.detach()
        finally:
            release, self.release = self.release, None
            if release:
                release()

    def step(self, timeout=0):
        s = self.session
        if s.ended:
            raise EOFError
        try:
            return self._step(s, timeout)
        except Exception:
            self.close()
            raise

    def _step(self, s, timeout):
        if timeout < 0:
            raise ValueError('negative timeout')
        s.monitor.advance(self.clock(), defer_beat=True)
        due = s.monitor.deadline()
        if due is not None:
            timeout = min(timeout, max(0, due-self.clock()))
        if s.created:
            self.poll.register(self.uhid, select.POLLIN)
        else:
            try:
                self.poll.unregister(self.uhid)
            except KeyError:
                pass
        if s.pending:
            timeout = min(timeout, max(0, s.pending[2]-self.clock()))
        if s.queue and not s.pending:
            timeout = 0
        events = self.poll.poll(timeout)
        s.monitor.advance(self.clock(), defer_beat=True)
        for fd, mask in events:
            if mask & (select.POLLERR | select.POLLHUP | select.POLLNVAL):
                raise EOFError
            if fd == self.uhid and not s.created:
                continue
            data = os.read(fd, 8192)
            if not data:
                raise EOFError
            (s.feed if fd == self.relay else s.output)(data)
        # Poll still includes the beat deadline (zero timeout if overdue).
        # Let already readable complete frames reach the RX flag first.
        s.monitor.heartbeat(self.clock())
        return s.transmit(lambda data: send(self.relay, data), self.clock)
