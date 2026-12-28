# SPDX-License-Identifier: GPL-2.0-only
"""Supervise one physical port. Bound software rechecks after silent power-off."""
from contextlib import ExitStack
from pathlib import Path
import errno
import os
import select
import subprocess
import sys
import time

from endpoint import Endpoint, now
from lifecycle import Controller, START, CONNECTED, MissingProfile, LinkSilent

SYS = Path('/sys')
PORT = SYS/'class/misc/ylp-pogo-uart/device'


def unique(paths):
    item, = paths
    return item


def sensor(kind):
    return unique(p.parent/'observation' for p in
                  (SYS/'bus/iio/devices').glob('iio:device*/name')
                  if p.read_text().strip() == 'ylp-qsh-'+kind)


def panel_files():
    panel = SYS/'class/backlight/ylp-panel'
    dsi = unique((SYS/'class/drm').glob('card[0-9]*-DSI-1'))
    return dsi/'enabled', dsi/'dpms', panel/'bl_power'


def snapshot(source, watch=None):
    if watch is not None:
        watch.seek(0)
        return watch.read()
    if isinstance(source, int):
        # All six sysfs attributes fit in one page. Offset zero invokes
        # show() again, including after an ENODATA during sensor resume.
        return os.pread(source, 4096, 0).decode('ascii')
    return source.read_text()


def display(files=None):
    enabled, dpms, power = files or panel_files()
    return (snapshot(enabled).strip() == 'enabled'
            and snapshot(dpms).strip() == 'On' and int(snapshot(power)) == 0)


def read_counts(watch=None, *, fd=None):
    text = snapshot(PORT/'counts' if fd is None else fd, watch)
    c = {k: int(v) for k, v in (pair.split('=') for pair in text.split())}
    if c['fault'] or c['level'] not in (0, 1):
        raise OSError('relay fault')
    return c


def edge(c):
    return (c['level'] == 0 and c['edges'] == c['falling'] > 0
            and not any(c[k] for k in ('opened', 'powered', 'attempted', 'fault')))


def pending(c):
    if c.get('oem'):
        return (bool(c['startup']) != bool(c['falling']) and not c['blocked']
                and c['level'] in (0, 1)
                and not any(c[k] for k in ('opened', 'powered', 'attempted', 'fault')))
    startup = c['startup']
    if startup:
        return (c['edges'] == startup and not c['falling'] and c['level'] == 0
                and not any(c[k] for k in ('opened', 'powered', 'attempted', 'fault')))
    return edge(c)


def stable(c):
    if not pending(c):
        return False
    # K a220..a234, a71c..a760. The relay independently checks elapsed time.
    time.sleep(.100)
    after = read_counts()
    if c.get('oem'):
        return pending(after) and all(after[k] == c[k] for k in
                                      ('oem', 'generation', 'startup', 'falling'))
    return pending(after) and not after.get('late') and after['edges'] == c['edges']


def mask(path, watch=None):
    count, _, _, _, value, _, _ = map(int, snapshot(path, watch).split())
    if count < 1 or not 0 <= value < 2**32:
        raise ValueError('invalid hall observation')
    return value


def read_accel(path):
    try:
        return snapshot(path)
    except OSError as exc:
        if exc.errno != errno.ENODATA:
            raise
        return None


class Inputs:
    def __init__(self, hall, accel, panel=None):
        self.hall, self.accel = hall, accel
        self.panel = panel
        self.cover = self.high = self.live_high = None
        self.next = 0

    def poll_timeout(self, s, c):
        # While the stock relay masks the contact IRQ, the heartbeat owns
        # removal. Endpoint still polls UART/UHID and clips protocol timers.
        if (c.get('stock') and c['irq_masked'] and s.verified and s.connected
                and s.interactive and not s.monitor.asleep
                and s.monitor.beat is not None and s.pending is None):
            return max(0, self.next - now())
        return 5

    def update(self, s, c, stamp):
        if c.get('timeout'):
            raise TimeoutError('OEM handshake state 8')
        if not c['powered']:
            raise OSError('lost power')
        # Pogo10 received valid frames on a sustained high level. Once
        # connected, use the link monitor instead of treating that level
        # as unplug. A new edge during sleep remains a separate event.
        if not c['level']:
            self.live_high = None
        elif s.connected and s.monitor.beat is not None:
            self.live_high = c['edges']
        if c.get('stock') and s.monitor.asleep and c['unplug']:
            return False
        if not c.get('stock') and (not c.get('oem') or s.monitor.asleep) and c['level'] and c['edges'] != self.live_high:
            if not self.high or self.high[0] != c['edges']:
                self.high = c['edges'], stamp
            elif stamp - self.high[1] >= 500:
                check = read_counts()
                if check['level'] and check['edges'] == c['edges']:
                    return False
                self.high = None
        else:
            self.high = None
        if s.connected and stamp >= self.next:
            self.next = stamp + 20
            on = display(self.panel)
            hall = mask(self.hall)
            if s.interactive != on:
                print('YLP_POGO DISPLAY', int(on), flush=True)
                s.screen(on)
            if self.cover != (hall & 1):
                print('YLP_POGO COVER', hall & 1, flush=True)
                s.hall(hall)
                self.cover = hall & 1
            if on and not self.cover:
                s.observation(read_accel(self.accel), (1, 2, 3))
        return True


def confirm_event(name):
    if (PORT/'confirm').write_text(name+'\n') != len(name)+1:
        raise OSError('short '+name)


def attachment(inputs, relay, uhid, counts_fd):
    def metadata():
        return dict(epoch_ms=time.time_ns()//1000000,
                    zone_minutes=time.localtime().tm_gmtoff//60,
                    interactive=display(inputs.panel), visible=False)

    results = []
    def notify(target, value):
        if target == 'keyboard_pogo_pin':
            if value not in ('SUCCESS', 'FAILED') or results:
                raise ValueError('invalid UART result')
            confirm_event('uart-ok' if value == 'SUCCESS' else 'uart-fail')
            results.append(value)
        elif target == 'keyboard_power':
            if results != [value]:
                raise ValueError('unpaired power result')
            results.clear()

    def factory():
        ep = Endpoint(relay, uhid, notify=notify)
        ep.session.require_pose = True
        return ep

    controller = Controller(factory, metadata)
    linked = listening = False
    try:
        controller.event(START)
        controller.running()
        controller.event(CONNECTED)
        s = controller.endpoint.session
        reported = set()
        while True:
            counts = read_counts(fd=counts_fd)
            if not inputs.update(s, counts, now()):
                break
            controller.step(inputs.poll_timeout(s, counts))
            if not linked and s.connected and s.ready and s.monitor.check is None:
                confirm_event('linked')
                s.verified = linked = True
                print('YLP_POGO VERIFIED', flush=True)
            if linked and listening != s.monitor.irq_requested:
                listening = s.monitor.irq_requested
                confirm_event('sleep' if listening else 'awake')
                print('YLP_POGO', 'SLEEP_ARMED' if listening else 'AWAKE', flush=True)
            for name, seen in (('LINK', s.connected), ('INPUT', s.accepts_input),
                               ('KEY', 3 in s.forwarded), ('PAD', 4 in s.forwarded)):
                if seen and name not in reported:
                    print('YLP_POGO', name, flush=True)
                    reported.add(name)
        if linked and s.monitor.asleep:
            return 'unplug'
    except LinkSilent:
        if not linked:
            raise
        print('YLP_POGO LINK_SILENT', flush=True)
        return 'lost'
    finally:
        controller.close()


def wait_request(hall):
    # Read the same file we poll. An edge during debounce stays pending
    # because the independent stability check opens its own descriptor.
    with (PORT/'counts').open() as counts:
        poll = select.poll()
        poll.register(counts, select.POLLPRI)
        while True:
            c = read_counts(counts)
            if not pending(c):
                poll.poll()
                continue
            if not stable(c):
                continue
            if not (c.get('oem') and mask(hall) & 1):
                return c
            if c['startup']:
                # No new probe or open UART while the cover stays closed.
                print('YLP_POGO DEFER', flush=True)
                with hall.open() as cover:
                    poll.register(cover, select.POLLPRI)
                    if mask(hall, cover) & 1:
                        poll.poll()
                    poll.unregister(cover)
                # Repeat both the relay debounce and final Hall check.
                continue
            confirm_event('cancel')
            print('YLP_POGO CANCEL', flush=True)


def run(resume=False):
    hall, accel = sensor('hall'), sensor('accel')
    if resume:
        print('YLP_POGO RESUME_LISTENER', flush=True)
    elif (PORT/'confirm').write_text('ready-stock\n') != 12:
        raise OSError('short ready')
    print('YLP_POGO READY', flush=True)
    while True:
        c = wait_request(hall)
        with ExitStack() as stack:
            def acquire(path, flags=os.O_RDONLY):
                fd = os.open(path, flags | os.O_CLOEXEC)
                stack.callback(os.close, fd)
                return fd

            # Pin the providers for this attachment only. Keep wait_request's
            # POLLPRI descriptors and its debounce snapshot independent.
            inputs = Inputs(acquire(hall), acquire(accel), tuple(map(acquire, panel_files())))
            counts_fd = acquire(PORT/'counts')
            if display(inputs.panel):
                read_accel(inputs.accel)
            uhid = acquire('/dev/uhid', os.O_RDWR | os.O_NONBLOCK)
            relay = acquire('/dev/ylp-pogo-uart', os.O_RDWR | os.O_NONBLOCK)
            if (PORT/'confirm').write_text('connect\n') != 8:
                raise OSError('short connect')
            if c.get('late'):
                print('YLP_POGO LATE', flush=True)
            mode = 'RECHECK' if c['recheck'] else 'INITIAL'
            print('YLP_POGO', mode if c['startup'] else 'INSERT', flush=True)
            try:
                reason = attachment(inputs, relay, uhid, counts_fd)
                if reason:
                    confirm_event(reason)
                    print('YLP_POGO RELEASE', reason, flush=True)
            except MissingProfile:
                end = read_counts()
                partial = any(end[key] != c[key] for key in ('rx_bytes', 'tx_writes'))
                confirm_event('failed' if partial else 'silent')
                print('YLP_POGO FAILED' if partial else 'YLP_POGO SILENT', flush=True)
        previous = c['generation']
        c = read_counts()
        if c['powered'] or c['opened'] or c.get('blocked'):
            raise OSError('release failed')
        print('YLP_POGO OFF', flush=True)
        if c['generation'] != previous:
            print('YLP_POGO REARM', flush=True)


def load_modules(insmod):
    # systemd rechecks the manifest on every start. Never unload a live relay.
    for name in ('crc-itu-t', 'uhid', 'hid-multitouch', 'ylp-oem'):
        if not (SYS/'module'/name.replace('-', '_')).is_dir():
            args = ['active=1'] if name == 'ylp-oem' else []
            subprocess.run([insmod, name+'.ko', *args], check=True)


def resume_listener(c):
    if not c['stock']:
        return False
    if (not c['oem'] or not c['parked'] or c['irq_masked'] or
            c['powered'] or c['opened'] or c['attempted'] or c['fault']):
        raise OSError('relay not idle')
    # blocked stays set until a new insertion. Never resend ready-stock.
    return True


if __name__ == '__main__':
    if len(sys.argv) == 2:
        load_modules(sys.argv[1])
    for _ in range(600):
        try:
            if (PORT/'counts').exists() and Path('/dev/uhid').exists():
                accel = sensor('accel')
                mask(sensor('hall'))
                if display():
                    accel.read_text()
                break
        except (ValueError, FileNotFoundError):
            pass
        except OSError as exc:
            if exc.errno != errno.ENODATA:
                raise
        time.sleep(.1)
    else:
        raise TimeoutError('Pogo suppliers unavailable')
    try:
        resume = resume_listener(read_counts())
    except OSError as exc:
        print('YLP_POGO STOP', exc, flush=True)
        sys.exit(78)
    run(resume)
