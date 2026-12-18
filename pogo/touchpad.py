# SPDX-License-Identifier: GPL-2.0-only
"""Correct the application usage of a Pogo keyboard with a direct finger pad."""


def indirect(desc):
    # Only change a one-byte local Usage at an item boundary. Do not guess
    # through long items, global stacks or ambiguous application collections.
    i = depth = page = 0
    usage = target = None
    keyboard = False
    pad = False
    fields = set()
    while i < len(desc):
        tag = desc[i]
        size = (0, 1, 2, 4)[tag & 3]
        end = i + 1 + size
        if tag in (0xfe, 0xa4, 0xb4) or end > len(desc):
            return desc
        value = int.from_bytes(desc[i+1:end], 'little')
        if tag & 0xfc == 0x04:
            page = value
        elif tag & 0xfc == 0x08:
            usage = (page, value, i) if tag == 0x09 else None
            if pad:
                fields.add((page, value))
        elif pad and tag == 0x19 and page == 9 and value == 1:
            fields.add((9, 1))
        elif tag == 0xa1:
            if depth == 0 and value == 1 and usage:
                keyboard |= usage[:2] == (1, 6)
                if usage[:2] == (13, 4):
                    if target is not None or usage[2]+2 != i:
                        return desc
                    target = i-1
                    pad = True
            depth += 1
        elif tag == 0xc0:
            if not depth:
                return desc
            depth -= 1
            if not depth:
                pad = False
        if tag & 0x0c == 0:
            usage = None
        i = end
    # Finger, tip switch, contact ID, count, X/Y and primary button.
    needed = {(13, 0x22), (13, 0x42), (13, 0x51), (13, 0x54), (1, 0x30), (1, 0x31), (9, 1)}
    if depth or not keyboard or target is None or not needed <= fields:
        return desc
    return desc[:target] + b'\x05' + desc[target+1:]
