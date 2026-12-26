#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Host tests of the prepared sources with in-memory devices and simulated time.
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
[[ $# == 1 || $# == 2 ]] || { echo "usage: $0 SOURCE [NEW_MENU.ppm]" >&2; exit 2; }
tmp=$(mktemp -d)
trap 'rm -f "$tmp/fs_devread.inc" "$tmp/test" "$tmp/manager" "$tmp/ui"; rmdir "$tmp"' EXIT
awk '/^int fs_devread\(/ { copy = 1 } copy { print } copy && /^}/ { exit }' \
    "$1/fs/fs_internal.c" > "$tmp/fs_devread.inc"
flags=(-std=gnu11 -O2 -Wall -Wextra -Werror)
gcc "${flags[@]}" -I"$tmp" "$root/read-test.c" -o "$tmp/test"
"$tmp/test"
manager=$1/drivers/ufs/manager
gcc "${flags[@]}" -I"$manager" "$root/manager-test.c" -o "$tmp/manager"
"$tmp/manager"
gcc "${flags[@]}" -I"$manager" "$root/ui-test.c" "$manager/ui/ui.c" -o "$tmp/ui"
"$tmp/ui" "${@:2}"
