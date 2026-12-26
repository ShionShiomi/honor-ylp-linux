#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Measure a neutral patch in an existing ylp-camera CSI-2 RAW10 file."""

import argparse
import json
import math
from pathlib import Path

# width, height, byte stride, physical phase from red/blue targets, including older mislabeled captures
MODES = {
    "ov08x40": (1920, 1200, 2400, "BGGR"),
    "ov13b10": (4208, 3120, 5264, "BGGR"),
    "sc202cs": (1600, 1200, 2000, "BGGR"),
}
SITES = {"BGGR": ("B", "Gb", "Gr", "R")}


def measure(raw, mode, roi):
    width, height, stride, phase = mode
    if len(raw) != height * stride:
        raise ValueError(f"expected {height * stride} bytes with stride {stride}")
    x, y, w, h = roi
    if x < 0 or y < 0 or x + w > width or y + h > height or w < 2 or h < 2:
        raise ValueError("ROI outside image or smaller than one Bayer cell")
    if w % 2 or h % 2:
        raise ValueError("use even ROI dimensions")
    sums = [0] * 4
    squares = [0] * 4
    clipped = [0] * 4
    for row in range(y, y + h):
        for col in range(x, x + w):
            index = row * stride + 5 * (col // 4)
            lane = col % 4
            sample = raw[index + lane] * 4 + ((raw[index + 4] >> (2 * lane)) & 3)
            site = (row & 1) * 2 + (col & 1)
            sums[site] += sample
            squares[site] += sample * sample
            clipped[site] += sample >= 972  # Exclude the top ~5% as in CPU AWB.
    n = w * h // 4
    report = {}
    for i, name in enumerate(SITES[phase]):
        mean = sums[i] / n
        report[name] = {
            "mean": mean,
            "spatial_std": math.sqrt(max(0, squares[i] / n - mean * mean)),
            "near_clip_fraction": clipped[i] / n,
        }
    return report


def grey_gains(light, dark):
    signal = {k: light[k]["mean"] - dark[k]["mean"] for k in light}
    if any(site["near_clip_fraction"] for site in light.values()):
        raise ValueError("near clipping in grey patch")
    if min(signal.values()) < 8:
        raise ValueError("weak grey signal after dark subtraction")
    green = (signal["Gr"] + signal["Gb"]) / 2
    return [green / signal["R"], green / signal["B"]]


def read_frame(path, mode, roi):
    if not path.is_file() or path.stat().st_size != mode[1] * mode[2]:
        raise ValueError(f"expected a regular {mode[1] * mode[2]}-byte RAW10 file")
    return measure(path.read_bytes(), mode, roi)


def self_test():
    # Deliberately add row padding and start on an odd column.
    def row(a, b):
        low = (a & 3) | (b & 3) << 2
        return bytes([a >> 2, b >> 2] * 2 + [low | low << 4]) * 2 + b"\xff" * 6

    dark = row(64, 64) * 2
    for order, channels in SITES.items():
        values = dict(R=165, Gr=266, Gb=266, B=267)
        a, b, c, d = (values[k] for k in channels)
        mode = (8, 2, 16, order)
        roi = (1, 0, 6, 2)
        stats = measure(row(a, b) + row(c, d), mode, roi)
        assert all(stats[k]["mean"] == v and not stats[k]["spatial_std"]
                   for k, v in values.items())
        black = measure(dark, mode, roi)
        assert grey_gains(stats, black) == [2.0, 202 / 203]
        for case in [lambda: measure(dark[:-1], mode, roi),
                     lambda: measure(dark, mode, (4, 0, 6, 2)),
                     lambda: grey_gains(black, black),
                     lambda: grey_gains(measure(row(1023, 1023) * 2, mode, roi), black)]:
            try:
                case()
            except ValueError:
                continue
            raise AssertionError("accepted invalid calibration sample")
    print("RAW10 BGGR, LSB packing, ROI, padding, grey gains and rejection PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODES, nargs="?")
    parser.add_argument("raw", type=Path, nargs="?")
    parser.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"))
    parser.add_argument("--dark", type=Path,
                        help="matched covered frame, only for neutral patches")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.model or not args.raw:
        parser.error("supply the model and RAW10 file")
    mode = MODES[args.model]
    roi = args.roi or (mode[0] // 2 - 64, mode[1] // 2 - 64, 128, 128)
    try:
        stats = read_frame(args.raw, mode, roi)
        result = {"model": args.model, "reported_phase": mode[3],
                  "roi": roi, "raw10": stats, "calibration": "unverified"}
        if args.dark:
            dark = read_frame(args.dark, mode, roi)
            result["dark10"] = dark
            result["candidate_R_B"] = grey_gains(stats, dark)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
