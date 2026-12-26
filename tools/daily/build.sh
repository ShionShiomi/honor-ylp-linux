#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# WORK/linux must come from tools/prepare.sh, with WORK/seed/firmware next to it.
set -euo pipefail
umask 077
test "$#" = 1 || { echo "usage: $0 WORK"; exit 2; }
root=$(cd "$(dirname "$0")/../.." && pwd)
work=$(realpath "$1")
src=$work/linux
obj=$work/daily-obj
test "$(realpath "$src")" = "$src"
(cd "$src" && sha256sum --strict --quiet -c "$root/kernel/files.sha256")
(cd "$work/seed/firmware" && sha256sum --strict -c "$root/kernel/daily-firmware.sha256")
mkdir -p "$obj"
test ! -L "$obj"
if [[ -e "$obj/Makefile" ]]; then test "$obj/source" -ef "$src"; fi
rm -f "$obj/SHA256SUMS"
install -C -m600 "$root/kernel/daily.config" "$obj/.config"
export KBUILD_BUILD_USER=ylp KBUILD_BUILD_HOST=local KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='2026-12-24 09:00:00 UTC'
export LD_LIBRARY_PATH
LD_LIBRARY_PATH=$(pkg-config --variable=libdir libcrypto)
args=(-C "$src" O="$obj" ARCH=arm64 LLVM=1 CC="$TARGET_CLANG" HOSTCC=cc LOCALVERSION= -j"$(nproc)")
make "${args[@]}" olddefconfig
cmp "$root/kernel/daily.config" "$obj/.config"
"$root/tools/check-droidloom.sh" "$obj/.config"
dt=arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00
make "${args[@]}" qcom/kaanapali-honor-ylp-w00-camera-joint-front.dtb qcom/kaanapali-honor-ylp-w00-dp.dtb
make "${args[@]}" Image modules
cd "$obj"
cmp "$root/kernel/daily.config" .config
llvm-objcopy -O binary --only-section=.notes vmlinux notes.bin
python3 -IB - "$work/seed/firmware" "$root/kernel/daily-firmware.sha256" <<'PY'
import sys
from pathlib import Path
image = Path("arch/arm64/boot/Image").read_bytes()
for row in Path(sys.argv[2]).read_text().splitlines():
    name = row.split()[1]
    if (Path(sys.argv[1]) / name).read_bytes() not in image:
        sys.exit("Missing firmware " + name)
if image.count(Path("notes.bin").read_bytes()) != 1:
    sys.exit("Kernel notes mismatch")
PY
mapfile -t modules < <(sed 's/\.o$/.ko/' modules.order)
test "${#modules[@]}" = 66
sha256sum .config Module.symvers modules.order notes.bin arch/arm64/boot/Image \
    "$dt"-camera-joint-front.dtb "$dt"-dp.dtb "${modules[@]}" > SHA256SUMS
sha256sum --strict --quiet -c SHA256SUMS
echo "PASS ARM64 daily Image and 66 in-tree modules. Complete stage 1 separately."
