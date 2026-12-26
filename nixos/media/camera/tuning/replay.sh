#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Replay the installed native module. No camera manager or device nodes.
set -euo pipefail
drv=${1:?usage: replay.sh /nix/store/...-ylp-camera-ipa-0.8.0.drv}
base=$(cd "$(dirname "$0")" && pwd)
source_dir=$(nix-store --query --binding src "$drv")
out=$(nix-store --query --binding out "$drv")
dev=$(nix-store --query --binding dev "$drv")
test "$(nix-store --query --binding system "$drv")" = "$(uname -m)-linux"
ipa="$out/lib/libcamera/ipa/ipa_softisp.so"
data="$out/share/libcamera/ipa/softisp"
test -s "$ipa"
test -s "$ipa.sign"
for model in ov08x40 ov13b10 sc202cs; do
    cmp "$base/$model.yaml" "$data/$model.yaml"
done
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cp -R "$source_dir" "$tmp/source"
chmod -R u+w "$tmp/source"
cd "$tmp/source"
# The legacy Bayer fix in tuning.patch uses the pipeline context added by
# apps and focus. Keep the same patch order as the NixOS module.
for change in "$base/../apps/apps.patch" "$base/../focus/focus.patch" "$base/tuning.patch"; do
    patch --batch --fuzz=0 -p1 < "$change"
done
g++ -std=c++20 -O2 -Wall -Wextra -DLIBCAMERA_BASE_PRIVATE \
    -Iinclude -I"$dev/include/libcamera" -Isrc/libcamera/software_isp \
    "$base/replay.cpp" "$ipa" -L"$out/lib" -lcamera -lcamera-base \
    -Wl,-rpath,"$out/lib" -o "$tmp/replay"
sha256sum "$ipa" "$data"/{ov08x40,ov13b10,sc202cs}.yaml
"$tmp/replay" "$data"
