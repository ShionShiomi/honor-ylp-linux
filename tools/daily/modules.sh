#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Build the four external modules and stage a matched, unstripped early set.
set -euo pipefail
umask 077
test "$#" = 2 || { echo "usage: $0 WORK NEW_DIRECTORY"; exit 2; }
root=$(cd "$(dirname "$0")/../.." && pwd)
work=$(realpath "$1")
src=$work/linux
obj=$work/daily-obj
pcm=$root/kernel/pcm40
test "$obj/source" -ef "$src"
(cd "$src" && sha256sum --strict --quiet -c "$root/kernel/files.sha256")
(cd "$obj" && sha256sum --strict --quiet -c SHA256SUMS)
cmp "$root/kernel/daily.config" "$obj/.config"
(cd "$work/seed/pcm" && sha256sum --strict --quiet -c "$pcm/base.sha256")
mkdir -- "$2"
out=$(realpath "$2")
ext=$out/external
mkdir -p "$ext"/{pogo,usb,identity,board}
cp "$src"/drivers/input/keyboard/ylp-pogo-relay/{serial.c,relay.c,rx.h} "$ext/pogo/"
printf '%s\n' 'obj-m := ylp-oem.o' 'ylp-oem-y := serial.o relay.o' > "$ext/pogo/Makefile"
cp "$root"/nixos/usb/{Makefile,ylp_usb_auto.c} "$ext/usb/"
cp "$root"/kernel/identity/{Makefile,macbt.c} "$ext/identity/"
while read -r hash name; do
    cp "$work/seed/pcm/$name" "$ext/board/"
done < "$pcm/base.sha256"
cp "$pcm/sleep.h" "$ext/board/"
for part in recovery connect stop preflight counters owner temperature cancel-start sleep bulk-copy \
            packets drain-rendered scan-copy monitor; do
    patch --batch --forward --fuzz=0 -d "$ext/board" -p1 < "$pcm/$part.patch"
done
(cd "$ext/board" && sha256sum --strict --quiet -c "$pcm/result.sha256")
export KBUILD_BUILD_USER=ylp KBUILD_BUILD_HOST=local KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='2026-12-24 09:00:00 UTC'
export LD_LIBRARY_PATH
LD_LIBRARY_PATH=$(pkg-config --variable=libdir libcrypto)
for name in pogo usb identity board; do
    make -C "$src" O="$obj" ARCH=arm64 LLVM=1 CC="$TARGET_CLANG" HOSTCC=cc \
        LOCALVERSION= -j"$(nproc)" M="$ext/$name" modules
done
python3 -IB - "$root/stage1/inputs.list" "$obj" "$out" <<'PY'
from pathlib import Path
import hashlib, shutil, sys
index, obj, out = map(Path, sys.argv[1:])
paths = [obj / Path(n).with_suffix(".ko") for n in (obj / "modules.order").read_text().splitlines()]
paths.extend((out / "external").glob("*/*.ko"))
release = (obj / "include/config/kernel.release").read_bytes().strip()
dest = out / "early"
sums = []
for key in index.read_text().splitlines():
    if not key.endswith(".ko"):
        continue
    src, = [p for p in paths if p.name == Path(key).name]
    target = dest / key
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, target)
    data = target.read_bytes()
    if b"vermagic=" + release + b" " not in data:
        sys.exit("wrong module release " + key)
    sums.append(hashlib.sha256(data).hexdigest() + "  " + key)
if len(sums) != 37:
    sys.exit("wrong module count")
(dest / "ylp/release").write_bytes(release + b"\n")
(out / "early.sha256").write_text("\n".join(sums) + "\n")
PY
(cd "$out/early" && sha256sum --strict --quiet -c ../early.sha256)
echo "PASS four external modules, 37 early modules"
