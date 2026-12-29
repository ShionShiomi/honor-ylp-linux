#!/bin/sh
# Reproduce the M8 offline preflight, using the built package or its export.
set -efu
umask 022
case "$#" in
    1) store=/nix/store ;;
    3) store=$2 ;;
    *) echo 'usage: sh prepare-check.sh OUTPUT_DIR [EXPORTED_STORE CLOSURE_FILE]' >&2; exit 2 ;;
esac
src=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
out=$(CDPATH='' cd -- "$1" && pwd -P)
bundle=YLP-W00-Denial-0.7.6-Check
archive=$bundle.tar.gz
if [ -e "$out/$archive" ] || [ -L "$out/$archive" ]; then
    echo 'Output archive already exists' >&2
    exit 2
fi
stage=$(mktemp -d "$out/.shio-check.XXXXXXXX")
trap 'chmod -R u+w -- "$stage"; rm -rf -- "$stage"' EXIT
dest=$stage/$bundle
mkdir -m0755 "$dest" "$dest/tests" "$dest/runtime"
pkg=zdykqgwqclw8lhbbk1y60vj4x38b9iph-shio-denial-0.7.6-aarch64-linux
if [ "$#" = 1 ]; then
    nix-store --query --requisites "/nix/store/$pkg" >"$stage/paths"
else
    cp -- "$3" "$stage/paths"
fi
# This archive targets a specific OS baseline. Unexpected references or a new
# build require a fresh audit of the delta from the tablet's own system.
LC_ALL=C sort "$stage/paths" >"$stage/closure"
printf '%s  %s\n' 634981da4eb8e1739066bf7f19cd48f1a6cc39c86ef299f7fa1da4bc36d4da77 "$stage/closure" | sha256sum -c --quiet
sed 's|^/nix/store/||' "$stage/closure" >"$dest/runtime-paths"
copy_output() {
    path="$store/$1"
    [ -d "$path" ] && [ ! -L "$path" ] || exit 1
    [ "$(nix-hash --type sha256 --base32 "$path")" = "$2" ] || {
        echo "Unexpected NAR hash for $1" >&2
        exit 1
    }
    cp -a -- "$path" "$dest/runtime/"
}
copy_output 9yirvm10i2av0hhh7gfy337i3h0lhbp9-seatd-0.9.3 05vv2icm8fplndk4gqjp1raas2fn2njf7f48r8csyxk21hp58lfn
copy_output sr4qq3v89qfd3lw15xx68p2ywjrm0rcc-ddcutil-3.0.2 168jy6q8y6vswg4fcld2630gjfnmk8kfma3crkndsgqww1c40rxh
copy_output "$pkg" 1pbpgnnwb1j9awkbw52kp8h54h1wnfzj9hgizlh50z1hgyvl372j
install -m0755 "$src/check.sh" "$dest/"
install -m0644 "$src/QUICK.md" "$dest/README.md"
install -m0644 "$src/quick-ylp.py" "$src/ylp_session.py" "$dest/"
install -m0644 "$src/tests/quick_probe.py" "$dest/tests/"
cd "$dest"
find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >"$stage/SHA256SUMS"
install -m0444 "$stage/SHA256SUMS" .
sha256sum --quiet -c SHA256SUMS
cd "$stage"
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime=2026-12-29T00:00:00Z -cf input.tar "$bundle"
gzip -3nc input.tar >"$archive"
tar -tzf "$archive" >/dev/null
ln -T -- "$archive" "$out/$archive"
sha256sum "$archive"
