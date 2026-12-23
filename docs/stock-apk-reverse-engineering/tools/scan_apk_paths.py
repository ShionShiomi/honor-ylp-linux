#!/usr/bin/env python3
"""Scan .apk/.apks DEX string pools for /sys /proc /dev paths.

Usage: python3 scan_apk_paths.py /path/to/apk-dir > paths.txt

Reads only the deflated classes*.dex entries; does not extract to disk.
"""
import os
import re
import sys
import zipfile

PATH_RE = re.compile(rb'/(?:sys|proc|dev|vendor)/[A-Za-z0-9_./%-]{3,80}')
MIN_LEN = 5


def main(root):
    for name in sorted(os.listdir(root)):
        if not name.endswith(('.apk', '.apks')):
            continue
        try:
            z = zipfile.ZipFile(os.path.join(root, name))
        except zipfile.BadZipFile:
            continue
        hits = set()
        for entry in z.namelist():
            if not entry.endswith('.dex'):
                continue
            info = z.getinfo(entry)
            if info.file_size > 30_000_000:
                continue
            try:
                data = z.read(entry)
            except Exception:
                continue
            for match in PATH_RE.findall(data):
                text = match.decode('latin1').rstrip('.')
                if len(text) >= MIN_LEN:
                    hits.add(text)
        if hits:
            print(f"### {name} {len(hits)}")
            for h in sorted(hits):
                print(h)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
