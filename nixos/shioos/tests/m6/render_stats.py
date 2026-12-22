"""Aggregate Denial's interval counters from one bounded guest log snapshot."""
import json
import os
import re
import stat
import sys

KEYS = ('ready_published', 'ready_with_fence', 'fence_signals', 'real_submissions',
        'presentations', 'physical_presentations', 'estimated_presentations')
LIMIT = 16 * 1024 * 1024
UPSTREAM = {
    'frame_scheduler': ('output_ticks', 'dirty_output_ticks', 'render_requests',
                        'scheduler_unavailable_ticks', 'target_unavailable_ticks'),
    'embedder': ('presented_outputs', 'empty_transactions', 'raster_restarts',
                 'target_blocked_ready', 'target_blocked_exhausted'),
}
SIGNALS = ('Unhandled Exception', 'Dart Error', 'Failed to load', 'EGL_BAD_',
           'GL_INVALID_', 'panicked at', 'No such file', 'Permission denied',
           'ERROR', 'Exception caught', 'Unable to load asset', 'Failed to initialize',
           'TimeoutException', 'PlatformException', 'FileSystemException', 'SocketException',
           'PathNotFoundException', 'LateInitializationError', 'Bad state:', 'Null check operator')


def summarize(data):
    totals = {}
    last_pool = {}
    stages = []
    events = 0
    acquired_tx = None
    ids = set()
    intervals = 0
    audit_lines = 0
    info_lines = 0
    for line in data.splitlines():
        line = re.sub(r'\x1b\[[0-9;]*m', '', line)
        if 'SHIO_GL ' in line:
            event = re.fullmatch(r'SHIO_GL (begin|idle|retired|create|acquired|bound|store|collect|view|present|presenting|fence|damage|ready|publish|release)(?: tx=(\d{1,15}))?',line.strip())
            if event:
                events += 1
                stages = stages[-23:] + [event[1]]
                if event[1] == 'acquired' and event[2]:
                    acquired_tx = int(event[2])
            continue
        if 'SHIO_POOL sample=' in line:
            fields = dict(re.findall(r'\b([a-z_]+)=(\d{1,15})\b', line))
            last_pool = {k:int(fields[k]) for k in ('sample','missing','auth','tagged','active',
                'free','held','rendering','replaying','transferring','ready','pending','tx') if k in fields}
            continue
        for signal in SIGNALS:
            if signal in line:
                totals[signal] = totals.get(signal, 0) + 1
        if 'expired completion-tagged output authorization' in line:
            ids.update(re.findall(r'\bcompletion_id=(\d+)\b', line))
        info_lines += int('INFO' in line)
        audit_lines += int('render_audit' in line)
        if 'render_audit' not in line:
            continue
        fields = dict(re.findall(r'\b([a-z_]+)=(\d{1,15})(?=\s|$|,)', line))
        for source, keys in UPSTREAM.items():
            if source in line:
                for key in keys:
                    if key in fields:
                        totals[key] = totals.get(key, 0) + int(fields[key])
        if 'output_scheduler' not in line or 'ready_published' not in fields:
            continue
        intervals += 1
        for key in KEYS:
            if key in fields:
                totals[key] = totals.get(key, 0) + int(fields[key])
    if last_pool:
        totals['broker'] = last_pool
    if events:
        totals.update(gl_events=events,gl_tail=stages,acquired_tx=acquired_tx)
    return dict(intervals=intervals, watchdog_ids=len(ids), info_lines=info_lines,
                audit_lines=audit_lines, **totals)


if __name__ == '__main__':
    fd = os.open(sys.argv[1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise SystemExit(2)
        buf = f.read(LIMIT + 1)
    result = summarize(buf[:LIMIT].rpartition(b'\n')[0].decode(errors='replace'))
    result['truncated'] = len(buf) > LIMIT
    print('M7_STATS=' + json.dumps(result, separators=(',', ':')))
