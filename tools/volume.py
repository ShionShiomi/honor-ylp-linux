#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build a fresh 64 MiB recovery_a file from a trusted local directory."""
from pathlib import Path
from hashlib import sha256
from uuid import uuid5, NAMESPACE_OID
import argparse
import gzip
import re
import os
import struct
import subprocess as sp
import tempfile

LIMIT = {"Image": 32 << 20, "board.dtb": 256 << 10,
         "initramfs.cpio.gz": 32 << 20, "cmdline": 1536}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def create(source, dest):
    checksums = {}
    for line in (source / "SHA256SUMS").read_text().splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9.]+)", line)
        require(match and match[2] not in checksums, "invalid checksum record")
        checksums[match[2]] = match[1]
    require(set(checksums) == LIMIT.keys(), "expected four local digests")
    key = "".join(checksums[name] for name in LIMIT)
    fixed_uuid = str(uuid5(NAMESPACE_OID, "ylp-dev19:" + key))
    require(not os.path.lexists(dest), "output must be new")
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        root = Path(work)
        payload = root / "payload"
        payload.mkdir()
        for name, cap in LIMIT.items():
            src = source / name
            require(not src.is_symlink() and src.is_file() and 0 < src.stat().st_size <= cap, name)
            data = src.read_bytes()
            require(0 < len(data) <= cap and sha256(data).hexdigest() == checksums[name], name)
            (payload / name).write_bytes(data)
        image = (payload / "Image").read_bytes()
        require(len(image) >= 64, "short Image")
        offset, span, flags = struct.unpack_from("<3Q", image, 8)
        require(image[56:60] == b"ARM\x64" and not offset and
                len(image) <= span <= LIMIT["Image"] and flags == 10, "arm64 Image header")
        dt = (payload / "board.dtb").read_bytes()
        require(len(dt) >= 40 and struct.unpack_from(">II", dt) == (0xd00dfeed, len(dt)), "FDT")
        rd = (payload / "initramfs.cpio.gz").read_bytes()
        require(len(rd) >= 18 and rd[:3] == b"\x1f\x8b\x08", "gzip")
        require(gzip.decompress(rd).startswith(b"070701"), "expected newc")
        cmd = (payload / "cmdline").read_bytes().removesuffix(b"\n")
        require(0 < len(cmd) < LIMIT["cmdline"] and not set(cmd).intersection(b"\0\r\n"), "cmdline")
        vol = root / "volume"
        with vol.open("xb") as stream:
            stream.truncate(64 << 20)
        extra = "lazy_itable_init=0"
        env = os.environ.copy()
        env["E2FSPROGS_FAKE_TIME"] = "1797249600"
        extra += ",hash_seed=" + fixed_uuid
        sp.run(["mke2fs", "-t", "ext4", "-q", "-F", "-b4096", "-I256",
                "-O", "none,filetype,extent,sparse_super,large_file", "-U", fixed_uuid,
                "-E", extra, "-d", "payload", "volume", "16384"], cwd=root, env=env, check=True)
        # Reproduce the reference inode attributes, including on a different build user.
        attrs = {"mode": "0100600", "uid": "1000", "gid": "1000"}
        attrs.update(dict.fromkeys(["atime", "ctime", "mtime", "crtime"], "@1797249600"))
        commands = "".join(f"set_inode_field /{name} {field} {value}\n"
                           for name in LIMIT for field, value in attrs.items())
        sp.run(["debugfs", "-w", "-f", "-", "volume"], input=commands, text=True,
               cwd=root, env=env, check=True)
        vol.chmod(0o400)
        sp.run(["e2fsck", "-fn", "volume"], cwd=root, check=True)
        for name in LIMIT:
            readback = sp.check_output(["debugfs", "-R", "cat /" + name, "volume"], cwd=root)
            require(readback == (payload / name).read_bytes(), name + " readback")
        os.link(vol, dest)
        print(sha256(vol.read_bytes()).hexdigest(), dest)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    create(args.source, args.dest)
