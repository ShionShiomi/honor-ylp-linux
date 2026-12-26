#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Link the native board ELF only. No packaging, device access or deployment.
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
if [[ $# != 2 ]]; then
    echo "usage: $0 SOURCE OUTPUT" >&2
    exit 2
fi
src=$(realpath "$1")
out=$(realpath -m "$2")
: "${CROSS_COMPILE:?Use the U-Boot Nix shell}"
(cd "$src" && sha256sum --quiet --strict -c "$root/files.sha256")
mkdir -p -- "$out"
export SOURCE_DATE_EPOCH=1797120000
args=(-C "$src" O="$out" ARCH=arm CROSS_COMPILE="$CROSS_COMPILE" HOSTCC=gcc -j"$(nproc)")
make "${args[@]}" ylp_w00_defconfig
for symbol in ARM64 ARCH_SNAPDRAGON POSITION_INDEPENDENT QCOM_RPMH QCOM_COMMAND_DB \
    UFS SCSI FS_EXT4 EFI_PARTITION SHA256 YLP_UFS_READER YLP_BOOT_VOLUME \
    YLP_SM8850_BACKEND YLP_ARMD_BOARD; do
    grep -qx "CONFIG_$symbol=y" "$out/.config" || {
        echo "Expected CONFIG_$symbol=y" >&2
        exit 1
    }
done
if grep -E '^CONFIG_(EXT4_WRITE|CMD_YLP_QEMU|YLP_ARMD_QEMU|UFS_PCI|UFS_QCOM|CMDLINE|USB|NET)=y$' "$out/.config"; then
    echo 'Unexpected options in the board build' >&2
    exit 1
fi
make "${args[@]}" u-boot
cd "$out"
llvm-readelf -h u-boot | grep 'Machine:.*AArch64'
llvm-nm --undefined-only u-boot > unresolved.nm
test ! -s unresolved.nm
llvm-nm --defined-only u-boot > linked.nm
for symbol in ylp_armd_entry ylp_armd_main ylp_owner ylp_sm8850_load \
    ylp_qmp_calibrate ylp_s1_attach ylp_s1_detach ylp_board_finish_io \
    ylp_find_boot_set bm_probe_volume bm_load_volume ext4fs_read ylp_enter_linux \
    bm_run bm_poll bm_power bm_after_release ylp_ui_logo ylp_ui_draw find_cmd_tbl; do
    grep -Eq " [Tt] $symbol$" linked.nm || {
        echo "Missing linked function $symbol" >&2
        exit 1
    }
done
if grep -Eq ' [Tt] (sha256_csum_wd|ext4fs_write|do_fastboot|env_save)$' linked.nm; then
    echo 'Unexpected payload digest, storage write or USB Fastboot path' >&2
    exit 1
fi
echo 'Verified YLP-W00 AArch64 ELF'
sha256sum .config u-boot
