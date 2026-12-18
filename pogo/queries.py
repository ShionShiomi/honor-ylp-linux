# SPDX-License-Identifier: GPL-2.0-only
"""J 102b8c, 104230, 10441e and 104b1c. Attachment-local state only."""
from struct import unpack_from

NAME_QUERY = bytes.fromhex('3a0e0100')
INFO_QUERY = bytes.fromhex('0107 030100 070100 090100 0f0100 0c0100')


def name_fields(body):
    if len(body) < 4 or body[2] != 1:
        return None
    size = 0
    cursor = 3
    for _ in range(5):
        if cursor >= len(body):
            return None
        byte = body[cursor]
        cursor += 1
        size = (size << 7) | (byte & 127)
        if byte < 128:
            break
    else:
        return None
    if not size or cursor+size > len(body):
        return None
    # J 10426c..104288 discards the last byte of the name value.
    text = body[cursor:cursor+size-1].decode('utf8', errors='replace')
    cursor += size
    ids = {}
    for tag in (2, 3):
        if len(body)-cursor < 4 or body[cursor:cursor+2] != bytes((tag, 2)):
            break
        ids[tag], = unpack_from('<H', body, cursor+2)
        cursor += 4
    return text, ids


def info_fields(body):
    fields = {}
    cursor = 2
    while cursor+2 <= len(body):
        tag, size = body[cursor:cursor+2]
        cursor += 2
        if not 0 < size < 128 or cursor+size > len(body):
            break
        if tag in (3, 7, 9, 12, 15):
            fields[tag] = body[cursor:cursor+size]
        cursor += size
    return fields


class Queries:
    def __init__(self):
        self.clear()

    def clear(self):
        self.name = None
        self.fields = {}
        self.waiting = []

    def begin(self, now):
        self.name = None
        self.fields = {}
        self.waiting.extend([(now+2000, 10), (now+2000, 9)])

    def reply(self, body):
        if len(body) < 4:
            return
        if body[:2] == NAME_QUERY[:2]:
            kind = 10
            self.name = name_fields(body)
        elif body[:2] == INFO_QUERY[:2]:
            kind = 9
            self.fields = info_fields(body)
        else:
            return
        self.waiting = [(t, k) for t, k in self.waiting if k != kind]

    def expire(self, now, notify):
        # Handler messages 10/9 are local diagnostics, not retries.
        while self.waiting and self.waiting[0][0] <= now:
            _, kind = self.waiting.pop(0)
            notify('query_timeout', 2 if kind == 10 else 1)
