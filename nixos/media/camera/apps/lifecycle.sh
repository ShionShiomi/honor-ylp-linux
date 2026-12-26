#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1
mkdir "$out"
# Compile the added methods verbatim. Any change to this patch range
# should fail compilation until the matching fixture is updated.
sed -n '/^+int SimpleCameraData::restoreRoute()/,/^ void SimpleCameraData::imageBufferReady(/p' \
  "$here/apps.patch" | sed '$d;s/^+//' > "$out/lifecycle.inc"
g++ -std=c++20 -Wall -Wextra -Werror -O2 -I"$out" "$here/lifecycle.cpp" -o "$out/lifecycle"
"$out/lifecycle" 2> "$out/expected-fault.log"
sha256sum "$here/apps.patch" "$out/lifecycle.inc" "$here/lifecycle.cpp"
