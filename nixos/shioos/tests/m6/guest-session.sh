#!/bin/sh
# Executed by systemd/PAM as the dedicated unprivileged QEMU-only user.
set -eu
phase=login
v=
cleanup() {
    rc=$?
    printf 'M6_SESSION_END phase=%s rc=%s\n' "$phase" "$rc"
    if [ -n "$v" ]; then
        kill -TERM "$v" 2>/dev/null || :
        wait "$v" 2>/dev/null || :
    fi
}
trap cleanup EXIT
trap 'printf "M6_SESSION_SIGNAL=HUP\n"; exit 60' HUP
printf 'M6_SESSION_STAGE=started\n'
R=/run/shio-m6
B=/mnt/shio-m6
launcher=$(cat "$R/launcher")
py=$(cat "$R/python")
export PATH="/run/current-system/sw/bin:${launcher%/*}"
export DENIAL_DISPLAY_WAIT=70 DENIAL_NO_VULKAN=1 DENIAL_RUST_LOG=warn,deniald=info,smithay=warn
export DENIAL_RENDER_AUDIT=1 DENIAL_OUTPUT_FRAME_TRACE=1
test "$(id -u)" = 15008
test "$(id -g)" = 15008
test "${XDG_RUNTIME_DIR:-}" = /run/user/15008
test -n "${XDG_SESSION_ID:-}"
# Use the appliance default unless explicitly testing logind without seatd.
unset LIBSEAT_BACKEND SEATD_SOCK WAYLAND_DISPLAY DISPLAY
case "$(cat "$B/seat-backend")" in
    logind) export LIBSEAT_BACKEND=logind
        export DENIAL_RUST_LOG=warn,deniald=info,smithay::backend::session=debug,libseat=debug ;;
    seatd) ;;
    *) exit 32 ;;
esac
phase=user-manager
for _ in $(seq 1 12); do
    [ ! -S "$XDG_RUNTIME_DIR/bus" ] || break
    sleep 1
done
[ -S "$XDG_RUNTIME_DIR/bus" ] || { printf 'No user session bus\n' >&2; exit 33; }
phase=preflight
printf 'M6_SESSION_STAGE=preflight\n'
"$launcher" --check >"$XDG_RUNTIME_DIR/shio-m6-check.log" 2>&1 || {
    touch "$XDG_RUNTIME_DIR/shio-m6-failed"
    tail -20 "$XDG_RUNTIME_DIR/shio-m6-check.log"
    exit 34
}
route=$(cat "$B/render-route")
case "$route" in
    software-default) set -- --software-rendering ;;
    software-locked) set -- --software-rendering --start-locked ;;
    software-single) export LP_NUM_THREADS=1; set -- --software-rendering ;;
    software-softpipe) export GALLIUM_DRIVER=softpipe; set -- --software-rendering ;;
    software-offscreen) set -- --software-rendering --flutter-offscreen-blit ;;
    *) exit 32 ;;
esac
printf 'M6_SESSION_RENDER_ROUTE=%s\n' "$route"
"$launcher" "$@" >"$XDG_RUNTIME_DIR/shio-m6-denial.log" 2>&1 &
v=$!
phase=denial-mcp
printf 'M6_SESSION_STAGE=denial-mcp\n'
SHIO_M6_LAUNCHER_PID="$v" "$py" -IB "$B/guest-probe.py" >"$XDG_RUNTIME_DIR/shio-m6-probe.log" 2>&1 || {
    touch "$XDG_RUNTIME_DIR/shio-m6-failed"
    tail -14 "$XDG_RUNTIME_DIR/shio-m6-probe.log"
    exit 35
}
phase=running
wait "$v"
