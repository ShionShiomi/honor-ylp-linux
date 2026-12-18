# SPDX-License-Identifier: GPL-2.0-only
"""Sensor units and PadKeyboardAngle reconstruction, independent of the UART."""
import math
import struct
from collections import deque
from dataclasses import dataclass

G = 9.806


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


@dataclass(frozen=True)
class Result:
    angle: float
    still: bool
    state: int
    locked: bool


def reduce_batch(batch):
    if len(batch) != 5:
        return None
    norms = [math.hypot(*v) for v in batch]
    if not all(8.5 <= n <= 11.5 for n in norms):
        return None
    avg = sum(norms) / 5
    variance = sum((n - avg)**2 for n in norms) / 5
    xyz = [sum(v) / 5 for v in zip(*batch)]
    length = math.hypot(*xyz)
    if not length:
        return None
    return tuple(f32(t / length) for t in xyz), variance, avg


def classify(keys, tablet):
    # A 47a8..48f4, 4a60..4ce4. The daemon supplies accessory first.
    k, t = reduce_batch(keys), reduce_batch(tablet)
    if k is None or t is None:
        return None
    (x, _, z), var, norm = k
    (a, b, c), _, _ = t
    angle = 0.0
    if (x or z) and (a or c):
        rad = f32(f32(math.atan2(x, z)) + 3.141592 - f32(math.atan2(a, c)))
        if rad > 6.283184:
            rad = f32(rad - 6.283184)
        elif rad < 0:
            rad = f32(rad + 6.283184)
        angle = f32(rad * 57.29579143313326)
    state = 0
    if abs(f32((abs(b) - 1) * G)) >= 0.3:
        for i, (low, high) in enumerate(((10, 80), (80, 175), (175, 190),
                                         (190, 350)), 1):
            if low < angle < high:
                state = i
                break
        if angle < 10 or 350 < angle < 360:
            state = 5
    # D be98..beac overrides the library's state-zero result.
    return Result(angle, var <= .1 and abs(norm-G) <= .2, state, state in (0, 4, 5))


class Posture:
    def __init__(self):
        self.keys = ()
        self.tablet = deque(maxlen=5)
        self.previous = None
        self.repeats = self.new = 0
        self.last = None

    def accessory(self, payload):
        if len(payload) != 30:
            raise ValueError("accessory batch size")
        self.keys = [tuple(f32(raw * f32(G) / 1024) for raw in row)
                     for row in struct.iter_unpack('<hhh', payload)]

    def observation(self, line, axes):
        # QSH observation_show. axes explicitly maps calibrated IIO to AIDL.
        count, arrival, tick, quality, x, y, z = map(int, line.split())
        stamp = count, arrival, tick
        if self.last == stamp:
            return
        if self.last and any(a <= b for a, b in zip(stamp, self.last)):
            raise ValueError("out-of-order QSH observation")
        if sorted(map(abs, axes)) != [1, 2, 3]:
            raise ValueError("missing signed axis permutation")
        self.last = stamp
        raw = (x, y, z)
        self.sample(tuple(raw[abs(i)-1] * (1 if i > 0 else -1) / 1e6 for i in axes))

    def sample(self, xyz):
        if len(xyz) != 3 or not all(map(math.isfinite, xyz)):
            raise ValueError("invalid tablet acceleration")
        # D e8e8..e9a4: repeated unchanged samples eventually enter as zero.
        same = self.previous and all(abs(x-y) < 1e-8 for x, y in zip(xyz, self.previous))
        self.previous = tuple(xyz)
        self.repeats = self.repeats + 1 if same else 0
        self.tablet.append(self.previous if self.repeats <= 7 else (0, 0, 0))
        self.new += 1

    def take(self):
        if self.new < 5 or not self.keys:
            return None
        self.new = 0
        return classify(self.keys, self.tablet)
