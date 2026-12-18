# SPDX-License-Identifier: GPL-2.0-only
"""Nonblocking local sockets, deterministic service clock, no hardware."""
from contextlib import contextmanager
from pathlib import Path
import socket
import sys
from unittest.mock import patch

assert __debug__
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto
from endpoint import Endpoint
from lifecycle import LinkSilent, SLEEP
from session import Session, status
from wire import ACK, frame, outgoing

valid = frame(bytes.fromhex('3aff'), 1, 0, 7)
bad = valid[:-4] + bytes([valid[-4] ^ 1]) + valid[-3:]


@contextmanager
def link():
    host, peer = socket.socketpair()
    with host, peer:
        host.setblocking(False)
        events = []
        ep = Endpoint(host.fileno(), peer.fileno(), clock=lambda: 0,
                      notify=lambda *args: events.append(args))
        ep.stamp = 0
        ep.clock = lambda: ep.stamp
        s = ep.session
        m = s.monitor
        m.check = None
        m.before(status(11, True), 0)
        m.complete()
        events.clear()
        try:
            yield ep, peer, m, events
        finally:
            ep.close()


def step(ep, stamp):
    ep.stamp = stamp
    ep.step(0)


def lost(ep, events, now):
    try:
        step(ep, now)
    except LinkSilent:
        assert ep.session.ended
        assert events == [('keyboard_pogo_pin','FAILED'), ('keyboard_power','FAILED')]
    else:
        raise AssertionError('missing heartbeat failure')


with link() as (ep, peer, m, events):
    for i in range(1, 12):
        peer.sendall(valid)
        step(ep, 500*i)
        assert m.missed == 0
    step(ep, 7000)
    assert m.missed == 1 and m.beat == 7500
    step(ep, 7499)
    assert m.missed == 1
    step(ep, 7500)
    assert m.missed == 2
    peer.sendall(valid)
    step(ep, 8000)
    assert not m.missed and m.beat == 8500
    # Coincident query and beat must still accept the ready frame.
    m.s.queries.waiting = [(8500, 10)]
    peer.sendall(valid)
    step(ep, 8500)
    assert not m.missed and m.beat == 9000 and not m.s.queries.waiting
print('PASS delayed 5500 to 7000 ms counts once, ready duplicate frame wins at third deadline')

for data in (b'', bad):
    with link() as (ep, peer, m, events):
        for i in range(1, 14):
            peer.sendall(valid if i <= 11 else data)
            step(ep, 500*i)
        assert m.missed == 2
        peer.sendall(data)
        lost(ep, events, 7000)
print('PASS silence and corrupt frames trigger paired FAILED at 7000 ms')

with link() as (ep, peer, m, events):
    step(ep, 500)
    step(ep, 1000)
    peer.sendall(valid[:6])
    step(ep, 1200)
    peer.sendall(valid[6:])
    # The deadline can also cross inside poll.
    poll = ep.poll
    class Boundary:
        unregister = poll.unregister
        def poll(self, timeout):
            ep.stamp = 1500
            return poll.poll(0)
    ep.poll = Boundary()
    step(ep, 1499)
    assert m.missed == 0 and m.beat == 2000
    m.before(status(11, False), 1550)
    assert m.beat is None
    m.advance(9000)
    assert m.beat is None and not m.missed
    m.before(status(11, True), 9000)
    assert m.beat == 9500
print('PASS split frame at poll boundary, sleep stops and wake restarts heartbeat')

with link() as (ep, peer, m, events):
    m.update_finished = True
    for i in range(1, 30):
        step(ep, i*500)
    assert m.missed == 29
    lost(ep, events, 15000)
print('PASS update-only threshold remains 30')


def linked():
    s = Session(lambda _: None)
    s.verified = s.connected = s.hello = s.interactive = True
    s.info, s.desc, s.closed = (b'test', 1, 2), b'abc', False
    s.monitor.beat = 500
    s.seq = 86
    s._sync()
    assert s.created
    return s


for match in (1, 2, 3, None):
    s = linked()
    packets = []
    s.screen(False)
    assert not s.created
    for on, seq, start in [(False, 86, 0), (True, 88, 100)]:
        if on:
            s.screen(True)
        first = len(packets)
        for attempt in range(1, 4):
            now = start + (attempt-1)*23
            assert s.transmit(packets.append, lambda: now)
            assert not s.monitor.irq_requested
            assert not s.transmit(packets.append, lambda: now+22)
            if attempt == match:
                s.feed(frame(ACK, 0x41, seq, seq))
                break
        else:
            assert not s.transmit(packets.append, lambda: start+69)
        assert packets[first:] == [outgoing(status(11, on), seq, 0)] * (match or 3)
        assert s.pending is s.monitor.inflight is None and s.seq == seq+1
        assert not s.monitor.irq_requested and not s.ended
        if not on:
            assert s.transmit(packets.append, lambda: 70)
            assert s.monitor.inflight == SLEEP
            s.feed(frame(ACK, 0x41, 86, 90))
            assert s.pending[0] == 87 and not s.monitor.irq_requested
            s.feed(frame(ACK, 0x41, 87, 91))
            assert s.monitor.irq_requested and s.monitor.asleep
    assert s.created and s.accepts_input and s.monitor.beat == 600
print('PASS display off/on ACK attempts 1/2/3 and exhaustion, stale ACK, sleep IRQ, input restored')

s = linked()
s.screen(False)
s.screen(True)
for seq in (86, 87):
    assert s.transmit(lambda _: None, lambda: 0)
    s.feed(frame(ACK, 0x41, seq, seq))
assert not s.queue and s.monitor.beat and s.created and not s.monitor.irq_requested
print('PASS queued wake does not leave stale sleep')

s = linked()
s.screen(False)
assert s.transmit(lambda _: None, lambda: 0)
def fail(_):
    raise OSError('transport')


try:
    s.transmit(fail, lambda: 23)
except OSError as err:
    assert str(err) == 'transport'
else:
    raise AssertionError('display retry write error ignored')
print('PASS display retry propagates transport failure')

idle = dict(stock=1, oem=1, parked=1, irq_masked=0, powered=0, opened=0,
            attempted=0, fault=0, blocked=1, startup=0, falling=0, level=0)
assert not auto.resume_listener(dict(idle, stock=0))
assert auto.resume_listener(idle) and not auto.pending(idle)
assert auto.pending(dict(idle, blocked=0, falling=4))
for key in ('oem', 'parked', 'irq_masked', 'powered', 'opened', 'attempted', 'fault'):
    try:
        auto.resume_listener(dict(idle, **{key: 1-idle[key]}))
    except OSError:
        continue
    raise AssertionError(key)
with patch.object(Path, 'is_dir', return_value=False), patch.object(auto.subprocess, 'run') as load:
    auto.load_modules('/insmod')
    assert [call.args[0] for call in load.call_args_list] == [
        ['/insmod', 'crc-itu-t.ko'], ['/insmod', 'uhid.ko'],
        ['/insmod', 'hid-multitouch.ko'], ['/insmod', 'ylp-oem.ko', 'active=1']]
with patch.object(Path, 'is_dir', return_value=True), patch.object(auto.subprocess, 'run') as load:
    auto.load_modules('/insmod')
    load.assert_not_called()
with patch.object(auto, 'sensor'), patch.object(auto, 'read_counts', side_effect=[idle, EOFError]), \
        patch.object(auto.time, 'sleep'), patch.object(Path, 'write_text') as write:
    try:
        auto.run(resume=True)
    except EOFError:
        pass
    write.assert_not_called()
print('PASS clean restart keeps resident modules, blocked listener never probes, unsafe state rejected')
