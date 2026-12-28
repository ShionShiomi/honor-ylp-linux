#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Compose the daily camera, DP, microphone and RC0 layers on the local Linux base."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camera
import dp
import mic

JOINT = "8a101ac4ed14d43fd9d69ac65e2ddac43e66f54686116318691c1482187f247b"
EXPECTED = "66e3ab4a6f98f54722e300f7fa0888316b9abb74eb64e77bfee2513b5634fc60"


def peach_timing(linux, result):
    # The local Audio41 base predates the RC0 timing property. Read just
    # that cell from the compiled radio tree also used by check-dtb.sh.
    board = linux / "arch/arm64/boot/dts/qcom"
    source = b'#include "kaanapali-honor-ylp-w00.dts"\n#include "honor-ylp-w00-dual-radio.dtsi"\n'
    dts = subprocess.check_output(["cc", "-E", "-nostdinc", "-I", board, "-I",
                                   linux / "scripts/dtc/include-prefixes", "-undef",
                                   "-D__DTS__", "-x", "assembler-with-cpp", "-"], input=source)
    radio = result.with_name("radio.dtb")
    subprocess.run(["dtc", "-q", "-I", "dts", "-O", "dtb", "-o", radio, "-"],
                   input=dts, check=True)
    port, prop = "/soc@0/pcie@1c00000/pcie@0", "t-power-on-us"
    value = subprocess.check_output(["fdtget", "-tu", radio, port, prop], text=True).strip()
    subprocess.run(["fdtput", "-tu", result, port, prop, value], check=True)


def compose(linux, base, output):
    if not __debug__:
        raise ValueError("run without -O")
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        path = Path(work)
        cameras = path / "cameras.dtb"
        result = path / "board.dtb"
        camera.compose(linux, base, cameras, "joint-front")
        dp.compile_tree(linux, cameras, result, camera=True, landscape=True)
        dp.check(result, cameras)
        mic.board(linux, path, dict(entry="ylp-joint-1226",
                                   overlay="kaanapali-honor-ylp-w00-mic-array.dtso"), landscape=True)
        camera.verify(result, "joint-front")
        dp.check(result)
        if sha256(result.read_bytes()).hexdigest() != JOINT:
            raise ValueError("unexpected camera, DP and microphone composition")
        peach_timing(linux, result)
        data = result.read_bytes()
        if sha256(data).hexdigest() != EXPECTED:
            raise ValueError("unexpected joint DTB")
        with output.open("xb") as f:
            f.write(data)
        print(EXPECTED, output)


if __name__ == "__main__":
    compose(*(Path(p).resolve() for p in sys.argv[1:]))
