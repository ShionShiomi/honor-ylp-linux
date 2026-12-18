# SPDX-License-Identifier: GPL-2.0-only
"""Keep seat locking independent of the serial endpoint and its deadlines."""
from pathlib import Path
import re
import os
import subprocess
import time


def log(*args):
    print('YLP_COVER', *args, flush=True)


def login(*args):
    return subprocess.run(['/run/current-system/sw/bin/loginctl', *args],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          check=True, timeout=2).stdout.strip()


def lock(call=login, pause=time.sleep):
    sid = call('show-seat', 'seat0', '-p', 'ActiveSession', '--value')
    if not re.fullmatch(r'[a-zA-Z0-9_]+', sid):
        return 'NO_SESSION'
    uid = os.environ.get('YLP_SEAT_UID', '')
    if not re.fullmatch(r'[1-9][0-9]*', uid):
        return 'SKIP_SESSION'
    want = dict(User=uid, Type='wayland', Class='user', Remote='no',
                Active='yes', Seat='seat0')
    props = dict(line.split('=', 1) for line in call('show-session', sid).splitlines() if '=' in line)
    if not want.items() <= props.items():
        return 'SKIP_SESSION'
    if props.get('LockedHint') == 'yes':
        return 'ALREADY_LOCKED'
    if call('show-seat', 'seat0', '-p', 'ActiveSession', '--value') != sid:
        return 'SEAT_CHANGED'
    call('lock-session', sid)
    log('LOCK_REQUESTED')
    for _ in range(20):
        pause(.1)
        if call('show-session', sid, '-p', 'LockedHint', '--value') == 'yes':
            return 'LOCK_CONFIRMED'
    return 'LOCK_UNCONFIRMED'


def observe(path):
    count, _, _, _, value, _, _ = map(int, path.read_text().split())
    if count < 1 or not 0 <= value < 2**32:
        raise ValueError('invalid Hall observation')
    return bool(value & 1)


def transition(previous, closed, request=lock):
    if previous != closed:
        log('CLOSED' if closed else 'OPEN')
        if closed:
            try:
                log(request())
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                log('LOCK_FAILED', type(exc).__name__)
    return closed


def run():
    previous = None
    path = None
    while True:
        try:
            if path is None:
                path, = (p.parent/'observation' for p in Path('/sys/bus/iio/devices').glob('iio:device*/name')
                         if p.read_text().strip() == 'ylp-qsh-hall')
            previous = transition(previous, observe(path))
        except (OSError, ValueError) as exc:
            if path is not None:
                log('HALL_UNAVAILABLE', type(exc).__name__)
            path = None
            time.sleep(1)
        else:
            time.sleep(.1)


if __name__ == '__main__':
    run()
