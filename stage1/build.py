#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Build the BM01 read-only-A early userspace from reviewed local files."""
import argparse
import base64
import gzip
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
APPLETS = """awk blkid cat cp grep ip ln mkdir mount od readlink rm rmdir sh
             sha256sum sleep stat switch_root tr umount uname unshare""".split()
RUNTIME = {"libz.so.1", "libcrypt.so.2", "ld-linux-aarch64.so.1", "libc.so.6"}
LOCAL = {
    "bin/busybox": 0o755, "bin/dropbear": 0o755,
    "etc/userdata.range": 0o400, "etc/userdata.sha256": 0o400,
    "etc/ylp-blocks": 0o400, "etc/ylp-fs-uuid": 0o444,
    "etc/ylp-g1": 0o755, "etc/ylp-root.sha256": 0o400, "etc/ylp-system": 0o400,
    "root/.ssh/authorized_keys": 0o600,
    "slot192/20-slot192.conf": 0o444, "slot192/preload.sh": 0o444,
    "slot192/ylp_pcm40.ko": 0o444, "slot192/SHA256SUMS": 0o444,
    "ylp/pogo/ylp-cover.service": 0o444, "ylp/pogo/ylp-pogo.service": 0o444,
    "ylp/pogo/SHA256SUMS": 0o400, "ylp/release": 0o400, "ylp/SHA256SUMS": 0o400,
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def regular(root, name):
    path = root / name
    need(path.resolve(strict=True) == path and path.is_file(), f"ordinary file required: {name}")
    return path.read_bytes()


def checksums(data):
    seen = set()
    for row in data.decode().splitlines():
        value, name = row.split("  ", 1)
        path = Path(name)
        need(re.fullmatch("[0-9a-f]{64}", value) and name not in seen and
             re.fullmatch(r"[A-Za-z0-9_./+-]+", name) and
             not path.is_absolute() and ".." not in path.parts and name == str(path),
             "invalid or duplicate manifest entry")
        seen.add(name)
        yield name, value


def fixed_inputs():
    names = (HERE / "inputs.list").read_text().splitlines()
    need(names == sorted(set(names)) and LOCAL.keys() <= set(names), "input list")
    return set(names)


def load(root):
    files = {}
    manifest = dict(checksums(regular(root, "SHA256SUMS")))
    required = fixed_inputs()
    need(required <= manifest.keys(), f"missing inputs: {sorted(required - manifest.keys())}")
    runtime = manifest.keys() - required
    need(len(runtime) == len(RUNTIME) and {Path(n).name for n in runtime} == RUNTIME and
         all(re.fullmatch(r"nix/store/[a-z0-9]{32}-[^/]+/lib/[^/]+", n) for n in runtime),
         "expected the four ARM64 runtime libraries")
    for name, expected in manifest.items():
        data = regular(root, name)
        need(data and digest(data) == expected, f"empty or checksum mismatch: {name}")
        files[name] = data
    for name in runtime | {"bin/busybox", "bin/dropbear", "ylp/ylp-sensors-pd"}:
        data = files[name]
        need(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\0", f"ARM64: {name}")
    layout = files.pop("layout.sha256").decode().splitlines()
    image, notes, cmd = (files.pop(n) for n in ("Image", "notes.bin", "cmdline"))
    need(len(notes) < 1024 and image.count(notes) == 1 and image[56:60] == b"ARM\x64", "kernel notes")
    release = files["ylp/release"].strip()
    need(b"Linux version " + release + b" " in image and
         b"ylp.kernel=" + release in cmd.split(), "kernel release")
    need(len(cmd) < 1024 and cmd.endswith(b"\n") and cmd.count(b"\n") == 1 and
         b" ylp.mode=rw ylp.generation=unified1 " in b" " + cmd[:-1] + b" " and
         b"init=" + files["etc/ylp-system"].strip() + b"/init" in cmd.split(), "boot arguments")
    key = files["root/.ssh/authorized_keys"]
    need(re.fullmatch(rb"ssh-ed25519 [A-Za-z0-9+/]{68}\n", key) and
         base64.b64decode(key.split()[1], validate=True).startswith(
             b"\0\0\0\x0bssh-ed25519\0\0\0\x20"), "one Ed25519 public key, no comment")
    modules = {n for n in files if n.endswith(".ko")}
    for folder, index, members in [
        ("slot192", "SHA256SUMS", {"slot192/ylp_pcm40.ko"}),
        ("ylp", "SHA256SUMS", {n for n in files if n.startswith("ylp/") and
                               not n.startswith("ylp/pogo/") and n != "ylp/SHA256SUMS"}),
        ("ylp/pogo", "SHA256SUMS", {n for n in files if n.startswith("ylp/pogo/") and
                                    n.endswith((".py", ".ko"))}),
        ("ylp/pogo", "cover.sha256", {"ylp/pogo/cover.py"}),
    ]:
        listed = {folder + "/" + n: h for n, h in checksums(files[folder + "/" + index])}
        need(listed.keys() == members, f"incomplete index: {folder}/{index}")
        for path, expected in listed.items():
            need(digest(files[path]) == expected, f"payload mismatch: {path}")
    for name in modules:
        need(b"vermagic=" + release + b" " in files[name], f"module release: {name}")
    return files, layout, notes, cmd


def guard(layout, notes, cmd):
    need(len(layout) == 6 and all(re.fullmatch("[0-9a-f]{64}", h) for h in layout),
         "expected one layout hash per LU, in order")
    values = iter([*layout, digest(notes), digest(cmd)])
    policy = re.sub("@SHA256@", lambda m: next(values), (HERE / "policy.h.in").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        (out / "policy.h").write_text(policy)
        binary = out / "slot-readonly"
        sp.run([os.environ["TARGET_CC"], "-Os", "-Wall", "-Wextra", "-Werror", "-std=gnu11",
                "-static", "-s", "-I", out, HERE / "slot.c", "-o", binary], check=True)
        data = binary.read_bytes()
    need(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\0" and
         b"S2 ALREADY no writes" in data and b"S2 SUBMIT" not in data and
         all(data.count(h.encode()) == 1 for h in (*layout, digest(notes), digest(cmd))),
         "slot guard build mismatch")
    return data


def assemble(files, layout, notes, cmd):
    entries = {}

    def add(name, mode, data=b"", dev=(0, 0)):
        path = Path(name)
        need(path not in entries, f"duplicate: {name}")
        for parent in path.parents:
            if parent != Path("."):
                entries.setdefault(parent, (stat.S_IFDIR | 0o755, b"", (0, 0)))
                need(stat.S_ISDIR(entries[parent][0]), "non-directory parent")
        entries[path] = (mode, data, dev)

    for name in ("proc", "sys", "run", "newroot", "etc/dropbear"):
        add(name, stat.S_IFDIR | 0o755)
    for name in ("root", "root/.ssh"):
        add(name, stat.S_IFDIR | 0o700)
    add("tmp", stat.S_IFDIR | 0o1777)
    add("dev/console", stat.S_IFCHR | 0o600, dev=(5, 1))
    add("lib/firmware", stat.S_IFLNK | 0o777, b"/ylp/firmware")
    add("sbin", stat.S_IFLNK | 0o777, b"bin")
    for name in APPLETS:
        add("bin/" + name, stat.S_IFLNK | 0o777, b"busybox")
    for name, data in (("passwd", b"root:x:0:0:root:/root:/bin/sh\n"),
                       ("group", b"root:x:0:\n"), ("shells", b"/bin/sh\n")):
        add("etc/" + name, stat.S_IFREG | 0o644, data)
    add("etc/ylp-cmdline", stat.S_IFREG | 0o400, cmd)
    add("etc/fs18-cmdline", stat.S_IFREG | 0o755, cmd)
    for name, src in (("fs18", HERE / "fs18"), ("init", HERE / "fs18"),
                      ("bin/select-userdata", HERE / "select-userdata"),
                      ("bin/ncm", HERE.parent / "nixos/readiness/ncm"),
                      ("bin/usb-early", HERE / "usb-early")):
        sp.run(["sh", "-n", src], check=True)
        add(name, stat.S_IFREG | 0o755, src.read_bytes())
    add("bin/slot-readonly", stat.S_IFREG | 0o755, guard(layout, notes, cmd))
    for name, data in files.items():
        mode = LOCAL.get(name)
        if name.startswith("nix/store/"):
            mode = 0o755
        elif name.startswith("ylp/") and mode is None:
            mode = 0o400
        need(mode is not None, f"unsupported input: {name}")
        add(name, stat.S_IFREG | mode, data)
    return entries


def encode(entries):
    """Root-owned newc. Preserve sorted path components and deterministic inodes."""
    buf = bytearray()

    def record(ino, path, mode, data, device):
        name = str(path).encode() + b"\0"
        fields = (ino, mode, 0, 0, 2 if stat.S_ISDIR(mode) else 1, 0,
                  len(data), 0, 0, *device, len(name), 0)
        buf.extend(b"070701" + "".join(f"{n:08x}" for n in fields).encode())
        for value in (name, data):
            buf.extend(value)
            buf.extend(b"\0" * (-len(buf) % 4))

    for ino, path in enumerate(sorted(entries), 1):
        record(ino, path, *entries[path])
    record(0, "TRAILER!!!", 0, b"", (0, 0))
    buf.extend(b"\0" * (-len(buf) % 512))
    return gzip.compress(bytes(buf), compresslevel=9, mtime=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="in-memory source check, no board input")
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.check:
        if args.inputs or args.output:
            parser.error("the source check takes no local files")
        fixed_inputs()
        entries = assemble({}, [digest(bytes([i])) for i in range(6)], b"notes", b"cmdline\n")
        sample = encode(entries)
        need(sample == encode(entries) and gzip.decompress(sample).startswith(b"070701"), "newc")
        print("PASS shell syntax, synthetic ARM64 guard and deterministic in-memory newc")
        return
    if not args.inputs or not args.output:
        parser.error("specify both --inputs and --output")
    need(not any(p.resolve().is_relative_to(HERE.parent) for p in (args.output, args.inputs)),
         "keep private inputs and output outside source")
    entries = assemble(*load(args.inputs.resolve(strict=True)))
    archive = encode(entries)
    need(len(archive) <= 32 << 20, "initramfs exceeds the BM01 window")
    with args.output.open("xb") as out:
        out.write(archive)
    print(f"{digest(archive)}  {args.output.name}")


if __name__ == "__main__":
    main()
