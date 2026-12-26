# SPDX-License-Identifier: GPL-2.0-only
"""Keep a prepared public source tree and its Kbuild output together."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
BASE = (KERNEL / "upstream").read_text().strip()
FILES = KERNEL / "files.sha256"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(work, src):
    # Kconfig fragments are consumed by build.sh, not source preparation.
    series = KERNEL / "series"
    inputs = [FILES, series, ROOT / "tools/prepare.sh"]
    inputs.extend(KERNEL / name for name in series.read_text().splitlines())
    inputs.extend(sorted((ROOT / "board").glob("*.dts*")))
    state = {"upstream": BASE, "inputs": {str(p.relative_to(ROOT)): digest(p) for p in inputs}}
    marker = ".ylp-preview.json"
    manifest = ".ylp-files.sha256"
    if src.exists():
        if not (src / marker).is_file():
            sys.exit("Unmanaged linux/ directory. Choose a fresh workspace.")
        old = json.loads((src / marker).read_text())
        if old["upstream"] != BASE:
            sys.exit("Linux base changed. Use a new workspace and matching upstream.")
        if digest(src / manifest) != old["inputs"]["kernel/files.sha256"]:
            sys.exit("Saved source manifest changed.")
        if old == state:
            return  # build.sh still verifies the prepared files on every invocation.
        sp.run(["sha256sum", "--strict", "--quiet", "-c", manifest], cwd=src, check=True)

    with tempfile.TemporaryDirectory(dir=work) as temp:
        new = Path(temp) / "linux"
        sp.run([ROOT / "tools/prepare.sh", work / "upstream", new], cwd=ROOT, check=True)
        (new / marker).write_text(json.dumps(state, indent=2) + "\n")
        (new / manifest).write_bytes(FILES.read_bytes())
        if not src.exists():
            new.rename(src)
            return

        # git archive keeps the same upstream timestamps. Restore timestamps
        # for identical patched files, and invalidate files restored to upstream.
        paths = {line.split("  ", 1)[1] for m in (src / manifest, FILES)
                 for line in m.read_text().splitlines()}
        for name in paths:
            before, after = src / name, new / name
            if not after.is_file() or after.is_symlink():
                continue
            if before.is_file() and digest(before) == digest(after):
                st = before.stat()
                os.utime(after, ns=(st.st_atime_ns, st.st_mtime_ns))
            else:
                after.touch()
        previous = Path(tempfile.mkdtemp(prefix="previous-", dir=work)) / "linux"
        src.rename(previous)
        try:
            new.rename(src)
        except OSError:
            previous.rename(src)
            raise
        print("Previous source retained at", previous, flush=True)


def record(src, out, host, target):
    state = json.loads((src / ".ylp-preview.json").read_text())
    if (ROOT / ".git").exists():
        state["project"] = sp.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        state["modified"] = bool(sp.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    state.update(host=host, compiler_target=target, arch="arm64", config=digest(out / ".config"),
                 release=(out / "include/config/kernel.release").read_text().strip())
    (out / "preview.json").write_text(json.dumps(state, indent=2) + "\n")
    files = ["preview.json", ".config", "Module.symvers", "modules.order", "arch/arm64/boot/Image",
             "arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00.dtb",
             "relay/ylp-oem.ko", "relay/crc-itu-t.ko"]
    files.extend(str(Path(name).with_suffix(".ko"))
                 for name in (out / "modules.order").read_text().splitlines())
    sums = "".join(f"{digest(out / name)}  {name}\n" for name in files)
    (out / "SHA256SUMS").write_text(sums)
    sp.run(["sha256sum", "--strict", "--quiet", "-c", "SHA256SUMS"], cwd=out, check=True)


def build(work, mode):
    src, out = work / "linux", work / "obj"
    for path in (src, out):
        if path.is_symlink():
            sys.exit(f"Expected a workspace directory, got a symlink: {path}")
    host = platform.machine()
    target = sp.check_output([os.environ["TARGET_CLANG"], "-dumpmachine"], text=True).strip()
    if host not in ("x86_64", "aarch64") or not target.startswith(host + "-"):
        sys.exit(f"Unexpected compiler for {host}: {target}")
    print(f"Host {host}, Clang {target}, Kbuild ARCH=arm64", flush=True)
    fresh = not out.exists() or not any(out.iterdir())
    if not fresh and (out / "source").resolve() != src:
        sys.exit("Use an empty obj/ or the Kbuild directory for this workspace.")
    prepare(work, src)
    if fresh:
        # Match Kbuild's outputmakefile before the first .config write. An
        # interrupted first build can then reuse this directory safely.
        out.mkdir(exist_ok=True)
        (out / "source").symlink_to(src)
    # A check or an interrupted build does not certify a previous Image.
    (out / "SHA256SUMS").unlink(missing_ok=True)
    sp.run([ROOT / "tools/build.sh", src, out, mode], cwd=ROOT, check=True)
    if mode == "full":
        record(src, out, host, target)
    print(f"PASS {mode} {out}")


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    if not str(work).isascii() or any(c.isspace() or c == ":" for c in str(work)):
        sys.exit("Use an ASCII workspace path without spaces or colons.")
    if any((p / ".git").exists() for p in (work, *work.parents)):
        sys.exit("Choose a workspace outside Git checkouts.")
    work.mkdir(parents=True, exist_ok=True)
    with (work / ".preview.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("This preview workspace is busy.")
        build(work, sys.argv[2])
