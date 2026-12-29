#!/bin/sh
# Build a separate YLP candidate. Never switch, activate or change a profile.
set -efu
case "${1:-}" in
    '') board=true ;;
    --build-only) board=false ;;
    *) echo "usage: sh build-ylp-preview.sh [--build-only]" >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || exit 2
base=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
[ -r /etc/nixos/configuration.nix ] || {
    echo 'Missing /etc/nixos/configuration.nix' >&2
    exit 2
}
[ "$(uname -m)" = aarch64 ] || {
    echo 'Run this preview on ARM64 NixOS.' >&2
    exit 2
}
if "$board"; then
    # Fail before invoking Nix if this is not the intended panel.
    python3 -IB - "$base/ylp_session.py" <<'PY'
import json, runpy, sys
entry = runpy.run_path(sys.argv[1])
try:
    print(json.dumps(entry["hardware"](), sort_keys=True))
except (entry["Unavailable"], OSError) as error:
    sys.exit(str(error))
PY
fi
set -- "$base/ylp-candidate.nix"
if [ -d "$base/assets" ]; then
    export SHIO_DENIAL_ASSETS="$base/assets"
    set -- "$@" --arg localAssets '/. + (builtins.getEnv "SHIO_DENIAL_ASSETS")'
fi
printf '%s\n' 'Checking session, account and board configuration...'
nix-instantiate --eval --strict --json "$@" -A audit
printf '\n%s\n' 'Building an inactive candidate...'
paths=$(nix-build "$@" --no-out-link -A package -A desktops -A toplevel)
pkg= entries= top=
for path in $paths; do
    case "$path" in
        /nix/store/*-shio-denial-0.7.6-aarch64-linux) pkg=$path ;;
        /nix/store/*-desktops) entries=$path ;;
        /nix/store/*-nixos-system-*) top=$path ;;
        *) echo 'Unexpected Nix result' >&2; exit 1 ;;
    esac
done
if [ -z "$pkg" ] || [ -z "$entries" ] || [ -z "$top" ]; then
    echo 'Incomplete Nix results' >&2
    exit 1
fi
printf '%s\n' "$paths"
python3 -IB "$base/tests/verify_ylp.py" "$pkg" "$entries" "$top"
if "$board"; then
    "$pkg/bin/shio-denial" check
fi
printf '%s\n' 'Preview built and checked. No system activation or desktop startup was requested.'
