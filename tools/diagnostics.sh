#!/bin/sh
# Send output to ACM or SSH. No register, debugfs or block-device access.
set -eu
case "${1:-}" in
    log) exec dmesg ;;
    follow) exec cat /dev/kmsg ;;
    fdt) exec cat /sys/firmware/fdt ;;
    status)
        uname -a
        cat /proc/mounts /proc/partitions
        for dir in /sys/class/udc/* /sys/class/scsi_host/* /sys/class/block/*; do
            [ -d "$dir" ] || continue
            echo "$dir"
            for file in state current_speed uevent; do
                [ ! -r "$dir/$file" ] || cat "$dir/$file"
            done
        done
        for link in /sys/bus/platform/devices/*/driver /sys/bus/spmi/devices/*/driver; do
            [ ! -L "$link" ] || echo "$link -> $(readlink "$link")"
        done ;;
    *) echo 'usage: diagnostics.sh status|log|follow|fdt' >&2; exit 2 ;;
esac
