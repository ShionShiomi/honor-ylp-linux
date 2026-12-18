# SPDX-License-Identifier: GPL-2.0-only
"""Nonblocking local sockets, deterministic service clock, no hardware."""
from contextlib import contextmanager
from pathlib import Path
import socket
import sys

assert __debug__
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from endpoint import Endpoint
from lifecycle import LinkSilent
from session import status
from wire import frame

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
        step(ep, 500*i - 1)
        step(ep, 500*i)
        assert m.missed == 0
    # The fixed deadline scheduler accounts for every elapsed window.
    lost(ep, events, 7000)
print('PASS fixed deadlines after delayed dispatch')

for data in (b'', bad):
    with link() as (ep, peer, m, events):
        for i in range(1, 14):
            peer.sendall(valid if i <= 11 else data)
            step(ep, 500*i - 1)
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
    # The old endpoint checks the deadline before reading returned data.
    lost(ep, events, 1499)
print('PASS pre-read deadline order at poll boundary')

with link() as (ep, peer, m, events):
    step(ep, 500)
    step(ep, 1000)
    peer.sendall(valid[:6])
    step(ep, 1200)
    peer.sendall(valid[6:])
    step(ep, 1499)
    step(ep, 1500)
    assert m.missed == 0 and m.beat == 2000
    m.before(status(11, False), 1550)
    assert m.beat is None
    m.advance(9000)
    assert m.beat is None and not m.missed
    m.before(status(11, True), 9000)
    assert m.beat == 9500
print('PASS split frame before deadline, sleep stops and wake restarts heartbeat')

with link() as (ep, peer, m, events):
    m.update_finished = True
    for i in range(1, 30):
        step(ep, i*500)
    assert m.missed == 29
    lost(ep, events, 15000)
print('PASS update-only threshold remains 30')
