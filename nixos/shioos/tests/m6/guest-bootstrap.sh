#!/bin/sh
# Test fixture only: executes in a networkless generic QEMU guest.
set -eu
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:/bin
B=/mnt/shio-m6
R=/run/shio-m6
U=shio-m6
uid=15008
die() { printf 'SHIO_M6_ERROR=%s\n' "$1" >&2; exit 65; }
report() { rc=$?; printf 'SHIO_M6_RETURN=%s\n' "$rc"; }
trap report EXIT
[ "$(id -u)" = 0 ] && [ "$(uname -m)" = aarch64 ] || die "not the ARM64 test boot"
[ "$(systemd-detect-virt --vm)" = qemu ] || die "refusing anything except generic QEMU"
[ "$(uname -r)" = 6.18.68 ] || die "wrong standard fixture kernel"
[ "$(cat /proc/1/comm)" = systemd ] || die "not full stage 2"
[ "$(findmnt -nr -o MAJ:MIN,FSTYPE --target "$B")" = "$(cat /sys/class/block/vdb/dev) ext4" ] || die "wrong read-only test disk"
case ",$(findmnt -nr -o OPTIONS --target "$B")," in *,ro,*) ;; *) die "test disk not readonly";; esac
[ "$(findmnt -nr -o MAJ:MIN,FSTYPE --target /)" = "$(cat /sys/class/block/vda/dev) ext4" ] || die "wrong stage-2 root"
[ "$(readlink -f /dev/disk/by-label/YLP-ROOTFS)" = /dev/vda ] || die "wrong ext4 label"
[ "$(readlink -f /run/booted-system)" = "$(cat "$B/expected-toplevel")" ] || die "different Nix generation booted"
[ "$(readlink -f /run/current-system)" = "$(readlink -f /run/booted-system)" ] || die "system not activated"
[ "$(ls /sys/class/net)" = lo ] || die "guest networking is not isolated"
runtime=165
samples=4
if grep -Fqw 'shio_m6.extended=1' /proc/cmdline; then
    runtime=600
    samples=18
fi
[ "$(cat /etc/shio/desktop)" = denial ] || die "module desktop config missing"
[ -s /etc/shio/mcp.json ] || die "module MCP config missing"
[ "$(systemctl show --property=LoadState --value sshd.service)" = not-found ] || die "SSH loaded"
[ "$(systemctl show --property=LoadState --value display-manager.service)" = not-found ] || die "a display manager was shipped"
[ "$(systemctl show --property=LoadState --value greetd.service)" = not-found ] || die "greetd was shipped"
awk -F: '$1=="root"{ root++ } $2 !~ /^[!*]/{ bad=1 } END{exit(root!=1 || bad)}' /etc/shadow \
  || die "factory account lock check"
if getent passwd "$U" >/dev/null; then die "a validation user already exists"; fi
gid=$(getent group shio-denial-seat | awk -F: 'NF==4 && $4=="" {print $3}')
[ -n "$gid" ] || die "seat group missing or prepopulated"
if awk -F: -v g="$gid" '$4==g { found=1 } END { exit(!found) }' /etc/passwd; then die "seat group has a primary member"; fi
printf 'SHIO_M6_POLICY_OK=1\n'

# The installed desktop entry must point to the same launcher used below.
launcher=$(readlink -f /run/current-system/sw/bin/denial-session)
printf '%s\n' "$launcher" | grep -Eq '^/nix/store/[a-z0-9]{32}-shio-denial-0\.7\.6-aarch64-linux/bin/denial-session$' || die "wrong Denial entry"
denial=${launcher%/bin/denial-session}
set -- "$denial"/share/wayland-sessions/*.desktop
[ "$#" = 1 ] && [ "$1" = "$denial/share/wayland-sessions/denial.desktop" ] || die "not a single Denial session"
grep -Fxq "Exec=$launcher" "$1" || die "desktop entry mismatches launcher"
printf 'SHIO_M6_STAGE=stage2-profile\n'

# Load the normal, unmodified virtio driver shipped with this verified generic
# test kernel, from the fixture only. The production stage 2 contains no kernel.
(cd "$B" && sha256sum -c --quiet SHA256SUMS) || die "test sidecar not intact"
backend=$(cat "$B/seat-backend")
case "$backend" in seatd|logind) ;; *) die "unknown seat backend";; esac
modprobe -d "$B/kmods" virtio_gpu || die "generic virtio GPU driver not available"
# Do not wait on unrelated global udev work. Require the actual virtual
# connector and devtmpfs nodes before the desktop is allowed to start.
ready=0
for _ in $(seq 1 22); do
    for f in /sys/class/drm/card[0-9]*-Virtual-*/status; do
        if [ -r "$f" ] && [ "$(cat "$f")" = connected ] &&
           [ -c /dev/dri/card0 ] && [ -c /dev/dri/renderD128 ]; then
            ready=1
            break
        fi
    done
    [ "$ready" = 0 ] || break
    sleep 1
done
[ "$ready" = 1 ] || die "virtual DRM device and connected output not ready"
test -d /sys/module/virtio_gpu || die "virtio GPU module did not bind"
[ -e /dev/tty1 ] || die "emulated console VT missing"
systemctl start --no-block multi-user.target
if [ "$backend" = seatd ]; then
    timeout 20s systemctl start seatd.service || die "installed seatd did not start"
else
    [ "$(systemctl show --property=LoadState --value seatd.service)" = masked ] &&
        [ ! -S /run/seatd.sock ] || die "must mask seatd for logind verification"
fi
for _ in $(seq 1 22); do
    { [ "$backend" = logind ] || [ -S /run/seatd.sock ]; } &&
        [ -r /run/opengl-driver/lib/gbm/dri_gbm.so ] && break
    sleep 1
done
if [ "$backend" = seatd ]; then
    [ -S /run/seatd.sock ] && [ "$(stat -c '%u:%g' /run/seatd.sock)" = "0:$gid" ] || die "seat socket is not owned by its dedicated group"
    case "$(stat -c '%a' /run/seatd.sock)" in 660|770) ;; *) die "seat socket gives broad access";; esac
fi
[ -L /run/opengl-driver ] && [ -r /run/opengl-driver/lib/gbm/dri_gbm.so ] &&
    [ -r /run/opengl-driver/lib/dri/kms_swrast_dri.so ] || die "normal Nix graphics provider unavailable"
printf 'SHIO_M6_GRAPHICS=virtio-and-declarative-mesa\n'

# Create a password-locked test identity ONLY in the QEMU copy-on-write snapshot.
# The real image stays unchanged, and the test preserves normal PAM hooks.
install -d -m0755 "$R"
cat >"$R/users.conf" <<'CONF'
g shio-m6 15008 -
u shio-m6 15008:15008 "Disposable graphical acceptance" /run/shio-m6/home /bin/sh
CONF
if [ "$backend" = seatd ]; then
    printf '%s\n' 'm shio-m6 shio-denial-seat' >> "$R/users.conf"
fi
systemd-sysusers "$R/users.conf" || die "fixture user setup failed"
[ "$(id -u "$U")" = "$uid" ] && [ "$(id -g "$U")" = "$uid" ] || die "wrong fixture identity"
groups=$(id -Gn "$U")
case "$backend:$groups" in
    "seatd:shio-m6 shio-denial-seat"|"seatd:shio-denial-seat shio-m6"|"logind:shio-m6") ;;
    *) die "unexpected group membership";;
esac
awk -F: '$1=="shio-m6" && $2 ~ /^[!*]/ { found=1 } END {exit(!found)}' /etc/shadow || die "fixture account is not locked"
install -d -m0700 -o "$uid" -g "$uid" "$R/home"
printf '%s\n' "$launcher" > "$R/launcher"
interp=$(sed -n '1s/^#!\([^ ]*\) -IB$/\1/p' "$(readlink -f /run/current-system/sw/bin/shioctl)")
printf '%s\n' "$interp" | grep -Eq '^/nix/store/[0-9a-z]{32}-python3-[0-9.]+/bin/python3$' || die "wrong MCP Python launcher"
printf '%s\n' "$interp" > "$R/python"
printf '%s\n' "$gid" > "$R/seat-gid"
[ -x "$(command -v chvt)" ] || die "no standard virtual console switch"
chvt 1 || die "could not switch the emulator to its VT"
timeout 20s systemctl start systemd-user-sessions.service systemd-logind.service || die "normal PAM session services unavailable"
if [ "$backend" = logind ]; then
    # A devtmpfs node alone is insufficient for logind TakeDevice. Wait for
    # processing of this card only, then verify that udev assigned it to a seat.
    if ! udevadm wait --timeout=12 /dev/dri/card0; then
        printf 'M8_VIRTUAL_CARD_RETRY=1\n'
        udevadm info --query=property --name=/dev/dri/card0 || :
        udevadm trigger --action=add --subsystem-match=drm --sysname-match=card0 ||
            die "could not replay the virtual card event"
        udevadm wait --timeout=105 /dev/dri/card0 || {
            udevadm info --query=property --name=/dev/dri/card0 || :
            systemctl status --no-pager systemd-udevd.service || :
            journalctl -b -u systemd-udevd.service --no-pager -n 12 --output cat || :
            die "virtual card udev event timed out"
        }
    fi
    udevadm info --query=property --name=/dev/dri/card0 | grep '^TAGS=.*:seat:' ||
        die "virtual card has no seat tag"
    loginctl show-seat seat0 --property=CanGraphical --property=ActiveSession
    systemctl service-log-level systemd-logind.service debug || :
fi
systemd-run --quiet --no-block --collect --unit=shio-m6-session \
  --uid="$U" --gid="$U" --property=PAMName=login \
  --property=TTYPath=/dev/tty1 --property=StandardInput=null \
  --property=StandardOutput=journal --property=StandardError=journal \
  --property=NoNewPrivileges=yes --property=CapabilityBoundingSet= --property=AmbientCapabilities= \
  --property="WorkingDirectory=$R/home" --property="RuntimeMaxSec=${runtime}s" \
  --setenv=XDG_SESSION_TYPE=wayland --setenv=XDG_SEAT=seat0 --setenv=XDG_VTNR=1 \
  --setenv=XDG_CURRENT_DESKTOP=Denial --setenv=DESKTOP_SESSION=denial \
  "$B/guest-session.sh" || die "could not start the disposable PAM session"
printf 'SHIO_M6_STAGE=pam-session\n'
proof="/run/user/$uid/shio-m6-proof.json"
i=0
while [ "$i" -lt 130 ]; do
    if [ -f "$proof" ] && [ ! -L "$proof" ] && [ "$(stat -c '%u' "$proof")" = "$uid" ]; then
        [ "$(stat -c '%s' "$proof")" -le 4096 ] || die "invalid proof size"
        printf 'SHIO_M6_EVIDENCE=%s\n' "$(cat "$proof")"
        printf 'SHIO_M6_CAPTURE=window\n'
        # Allow a slow first raster frame under nonaccelerated TCG. The
        # host independently requires real scanout content, not a timer.
        for settle_sample in $(seq 1 "$samples"); do
            sleep 12
            systemctl is-active --quiet shio-m6-session.service || die "desktop stopped during scanout capture"
            log="/run/user/$uid/shio-m6-denial.log"
            if [ -f "$log" ]; then
                printf 'M6_RENDER_TRACE sample=%s\n' "$settle_sample"
                systemd-run --quiet --wait --pipe --uid="$U" --gid="$U" \
                    --property=NoNewPrivileges=yes --property=RuntimeMaxSec=15s \
                    "$interp" -IB "$B/render_stats.py" "$log" || printf 'M7_STATS_UNAVAILABLE\n'
            fi
        done
        exit 0
    fi
    if [ -e "/run/user/$uid/shio-m6-failed" ]; then break; fi
    if [ "$i" -gt 14 ] && ! systemctl is-active --quiet shio-m6-session.service; then break; fi
    i=$((i + 1))
    sleep 1
done
if [ -f "/run/user/$uid/shio-m6-denial.log" ]; then
    systemd-run --quiet --wait --pipe --uid="$U" --gid="$U" \
        --property=NoNewPrivileges=yes --property=RuntimeMaxSec=5s \
        "$interp" -IB "$B/render_stats.py" "/run/user/$uid/shio-m6-denial.log" || :
fi
journalctl --no-pager -b -u shio-m6-session.service -n 18 --output cat || :
if [ "$backend" = logind ]; then
    journalctl --no-pager -b -u systemd-logind.service -n 80 --output cat |
        grep -Ei 'device|controller|TakeControl|seat0|dri' | tail -16 || :
fi
journalctl --no-pager -b -u seatd.service -n 14 --output cat || :
for f in "/run/user/$uid"/shio-m6-*.log; do
    if [ -f "$f" ]; then printf 'M6 TEST LOG %s\n' "${f##*/}"; tail -20 "$f"; fi
done
die "no sustained graphical session proof"
