# Invoked by ylp-speakers.service. The original ExecStart still owns arming.
set -eu
export PATH=/run/current-system/sw/bin
release=$(cat /run/ylp/release)
test -n "$release"
test "$(uname -r)" = "$release"
cd "$(dirname "$0")"
sha256sum --quiet --strict -c SHA256SUMS
test -e /proc/asound/YLPW00Mic1/pcm2c/sub0/status
p=/sys/module/ylp_pcm40
if ! test -d "$p"; then
 insmod ./ylp_pcm40.ko
fi
test "$(cat "$p/version")" = slot192
test "$(cat "$p/parameters/failed")" = N
test "$(cat "$p/parameters/armed")" = 0
test -e /proc/asound/YLPSpk40/pcm0p/sub0/status
