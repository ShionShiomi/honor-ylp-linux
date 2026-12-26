#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Use the public default profile. Optional profiles stay in tools/build.sh.
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
if [[ $# != 2 || ( $2 != check && $2 != full ) ]]; then
    echo "usage: $0 WORKSPACE check|full" >&2
    exit 2
fi
unset YLP_WAYDROID
export NIX_BUILD_SHELL="$BASH"
printf -v command '%q ' python3 -IB "$root/tools/preview.py" "$1" "$2"
exec nix-shell "$root/shell.nix" --pure --run "exec $command"
