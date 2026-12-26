#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Apply the reviewed landscape, DP and microphone layers to the local Linux base."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camera
import dp
import mic

EXPECTED = "8a101ac4ed14d43fd9d69ac65e2ddac43e66f54686116318691c1482187f247b"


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
        data = result.read_bytes()
        if sha256(data).hexdigest() != EXPECTED:
            raise ValueError("unexpected joint DTB")
        with output.open("xb") as f:
            f.write(data)
        print(EXPECTED, output)


if __name__ == "__main__":
    compose(*(Path(p).resolve() for p in sys.argv[1:]))
