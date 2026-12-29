"""Offline preflight for the bundled YLP build. No install or session start."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys


BASE = Path(__file__).resolve().parent
STORE = Path("/nix/store")
BWRAP = STORE / "2fy5vmnvn28vwi8y8ppypgwn350y1ixa-bubblewrap-0.13.1/bin/bwrap"
NAME = re.compile(r"[a-z0-9]{32}-[A-Za-z0-9+?=._-]+")


def select(paths, pattern):
    matches = [p for p in paths if re.fullmatch(pattern, p.name[33:])]
    if len(matches) != 1:
        raise ValueError(f"Expected one {pattern} path in the ARM64 build")
    return matches[0]


def mounts(base, store):
    """Resolve the original Nix closure without changing the machine store."""
    names = (base / "runtime-paths").read_text(encoding="ascii").splitlines()
    if (not names or len(names) > 512 or len(names) != len(set(names))
            or not all(NAME.fullmatch(name) for name in names)):
        raise ValueError("Invalid Nix runtime manifest")
    paths = [STORE / name for name in names]
    package = select(paths, r"shio-denial-0\.7\.6-aarch64-linux")
    python = select(paths, r"python3-[0-9.]+") / "bin/python3"
    loader = select(paths, r"glibc-[0-9.]+-[0-9]+") / "lib/ld-linux-aarch64.so.1"
    local = {package, select(paths, r"seatd-[0-9.]+"), select(paths, r"ddcutil-[0-9.]+")}
    args = []
    missing = []
    for dest in paths:
        src = (base / "runtime" if dest in local else store) / dest.name
        if not src.is_dir() or src.is_symlink():
            missing.append(dest.name)
        args.extend(["--ro-bind", str(src), str(dest)])
    if missing:
        raise ValueError(f"缺少 {len(missing)} 个运行依赖，首个为 {missing[0]}。请改用源码构建包。")
    return args, package, python, loader


def command(base, *, device):
    bindings, package, python, loader = mounts(base, STORE)
    if not BWRAP.is_file():
        raise ValueError("当前系统没有匹配的 bubblewrap，请改用源码构建包。")
    cmd = [str(BWRAP), "--die-with-parent", "--unshare-all", "--new-session",
           "--clearenv", "--setenv", "PATH", "/nonexistent", "--setenv", "HOME", "/tmp",
           "--setenv", "LANG", "C", "--dev", "/dev", "--proc", "/proc", "--dir", "/etc",
           "--tmpfs", "/tmp", "--dir", "/run", "--chdir", "/tmp", *bindings,
           "--ro-bind", str(base / "tests/quick_probe.py"), "/run/probe.py"]
    if device:
        # Only metadata is needed. Keep the bind nodev and never expose input
        # devices, the host bus, a desktop socket or a writable home.
        cmd += ["--ro-bind", "/sys", "/sys", "--ro-bind", "/dev/dri", "/dev/dri"]
    return cmd + ["--", str(python), "-IB", "/run/probe.py", str(package), str(loader),
                  "board" if device else "package"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-only", action="store_true", help="skip all device checks")
    args = parser.parse_args()
    if os.getuid() == 0 or os.uname().machine != "aarch64":
        sys.exit("请在平板上用普通用户运行，无需 sudo。")
    try:
        if not args.package_only:
            # Check machine identity before running any bundled binary.
            entry = runpy.run_path(str(BASE / "ylp_session.py"))
            print(json.dumps(entry["hardware"](), sort_keys=True), flush=True)
        proc = subprocess.run(command(BASE, device=not args.package_only), check=True,
                              env={"LANG": "C", "PATH": "/nonexistent"}, timeout=120)
        return proc.returncode
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        if isinstance(error, subprocess.CalledProcessError):
            sys.exit(f"隔离预检退出，状态码 {error.returncode}。请保留上方错误信息。")
        if isinstance(error, subprocess.TimeoutExpired):
            sys.exit("隔离预检超时。")
        sys.exit(str(error))


if __name__ == "__main__":
    sys.exit(main())
