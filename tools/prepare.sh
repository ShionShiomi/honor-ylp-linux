#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
base=$(cat "$root/kernel/upstream")
test "$#" = 2 || { echo "usage: $0 LINUX_GIT NEW_SOURCE_DIR" >&2; exit 2; }
git -C "$1" cat-file -e "$base^{commit}"
mkdir -- "$2"
git -C "$1" archive "$base" | tar -x -C "$2"
cd "$2"
while read -r patch; do
    git apply --whitespace=error "$root/kernel/$patch"
done < "$root/kernel/series"
cp "$root"/board/*.dts* arch/arm64/boot/dts/qcom/
sha256sum --strict --quiet -c "$root/kernel/files.sha256"
echo "Verified Linux sources"
