# SPDX-License-Identifier: GPL-2.0-only
"""Little-endian keyboard framing. One padded write per request."""
from binascii import crc_hqx
from struct import pack, unpack_from

SYNC = b'Z'*4
ACK = b'ack'
# D 4888, opcode minus two. Only commands used by the normal client.
ACK_REQUIRED = {0x02, 0x06, 0x09, 0x0a, 0x0b, 0x0c, 0x0e, 0x15}


def frame(body, flags, local, remote, padded=False):
    length = 8 + len(body)
    core = pack('<HHHH', length, flags, local, remote) + body
    result = SYNC + core + pack('<HH', crc_hqx(core, 0), 0x0d0a)
    if padded:
        return result.ljust((length & ~7) + 16, b'\0')
    return result


def outgoing(body, seq, echo):
    if body == ACK:
        return frame(body, 0x41, seq, echo, True)
    wants_ack = body[:2] == b'\x01\x07' or (body[0] == 58 and body[1] in ACK_REQUIRED)
    return frame(body, 0x11 if wants_ack else 1, seq, 0, True)


class Decoder:
    def __init__(self):
        self.buf = bytearray()
        self.invalid = self.discarded = 0

    def feed(self, data):
        self.buf.extend(data)
        while len(self.buf) >= 6:
            i = self.buf.find(SYNC)
            if i:
                skip = len(self.buf)-3 if i < 0 else i
                self.discarded += skip
                del self.buf[:skip]
                continue
            length, = unpack_from('<H', self.buf, 4)
            # D 9b44..9b5c, 0x1816c holds the 1024-byte buffer size.
            if 8 <= length <= 1024 - 8:
                end = length + 8
                if len(self.buf) < end:
                    return
                check, trailer = unpack_from('<HH', self.buf, end-4)
                if trailer == 0x0d0a and crc_hqx(self.buf[4:end-4], 0) == check:
                    fields = unpack_from('<HHH', self.buf, 6)
                    body = bytes(self.buf[12:end-4])
                    del self.buf[:end]
                    yield (*fields, body)
                    continue
            self.invalid += 1
            del self.buf[:1]
