"""Aggregate Denial's interval counters from one bounded guest log snapshot."""
import json
import os
import re
import stat
import sys

KEYS = ('ready_published', 'ready_with_fence', 'fence_signals', 'real_submissions',
        'presentations', 'physical_presentations', 'estimated_presentations')
LIMIT = 16 * 1024 * 1024


def summarize(data):
    totals = {}
    ids = set()
    intervals = 0
    audit_lines = 0
    info_lines = 0
    for line in data.splitlines():
        line = re.sub(r'\x1b\[[0-9;]*m', '', line)
        if 'expired completion-tagged output authorization' in line:
            ids.update(re.findall(r'\bcompletion_id=(\d+)\b', line))
        info_lines += int('INFO' in line)
        audit_lines += int('render_audit' in line)
        if 'render_audit' not in line or 'output_scheduler' not in line:
            continue
        fields = dict(re.findall(r'\b([a-z_]+)=(\d{1,15})(?=\s|$|,)', line))
        if 'ready_published' not in fields:
            continue
        intervals += 1
        for key in KEYS:
            if key in fields:
                totals[key] = totals.get(key, 0) + int(fields[key])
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
