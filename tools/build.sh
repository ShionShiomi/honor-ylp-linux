#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
test "$#" = 3 || { echo "usage: $0 SOURCE OUTPUT check|full" >&2; exit 2; }
src=$(realpath "$1")
out=$(realpath -m "$2")
case "$3" in check|full) ;; *) exit 2 ;; esac
(cd "$src" && sha256sum --strict --quiet -c "$root/kernel/files.sha256")
mkdir -p "$out"
export KBUILD_BUILD_USER=ylp KBUILD_BUILD_HOST=preview KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='2026-12-15 00:00:00 UTC'
export LD_LIBRARY_PATH=$(pkg-config --variable=libdir libcrypto)
args=(-C "$src" O="$out" ARCH=arm64 LLVM=1 CC="$TARGET_CLANG" HOSTCC=cc LOCALVERSION= -j"$(nproc)")
cp "$root/kernel/preview.config" "$out/.config"
case "${YLP_TRACE:-0}" in
  0) trace=n ;;
  1) trace=y; "$src/scripts/config" --file "$out/.config" -e YLP_SLEEP_TRACE ;;
  *) echo "YLP_TRACE must be 0 or 1" >&2; exit 2 ;;
esac
make "${args[@]}" olddefconfig
test "$("$src/scripts/config" --file "$out/.config" -s YLP_SLEEP_TRACE)" = "$trace"
grep -qx 'CONFIG_ENERGY_MODEL=y' "$out/.config"
grep -qx 'CONFIG_NO_HZ_IDLE=y' "$out/.config"
grep -qx 'CONFIG_CPU_IDLE_GOV_TEO=y' "$out/.config"
grep -qx 'CONFIG_QCOM_ICC_BWMON=y' "$out/.config"
grep -qx 'CONFIG_PCIEASPM_POWER_SUPERSAVE=y' "$out/.config"
grep -qx 'CONFIG_DRM_MSM_YLP_DAILYUSE=y' "$out/.config"
grep -qx 'CONFIG_EXTRA_FIRMWARE=""' "$out/.config"
if grep -Eq '^CONFIG_(DEBUG_FS|DYNAMIC_DEBUG|YLP_STAGE_DISPLAY|DRM_MSM_GPU_STATE)=y' "$out/.config"; then exit 1; fi
make "${args[@]}" qcom/kaanapali-honor-ylp-w00.dtb drivers/cpufreq/scmi-cpufreq.o drivers/cpuidle/ylp-sleep.o drivers/soc/qcom/icc-bwmon.o drivers/ufs/core/ufshcd.o drivers/soundwire/qcom.o drivers/pinctrl/qcom/pinctrl-lpass-lpi.o drivers/pinctrl/qcom/pinctrl-sm8650-lpass-lpi.o drivers/input/misc/pm8941-pwrkey.o drivers/firmware/arm_scmi/driver.o drivers/gpu/drm/msm/disp/dpu1/dpu_encoder.o drivers/power/supply/qcom_battmgr_ro.o drivers/soc/qcom/pmic_glink.o drivers/rpmsg/qcom_glink_native.o drivers/gpu/drm/msm/ylp_first.o drivers/input/keyboard/ylp-pogo-relay/serial.o drivers/input/keyboard/ylp-pogo-relay/relay.o
if [[ $3 == full ]]; then
    make "${args[@]}" Image modules
    relay="$out/relay"
    mkdir -p "$relay"
    cp "$src"/drivers/input/keyboard/ylp-pogo-relay/{relay.c,serial.c,rx.h} "$src/lib/crc/crc-itu-t.c" "$relay/"
    printf '%s\n' 'obj-m := crc-itu-t.o ylp-oem.o' 'ylp-oem-y := serial.o relay.o' > "$relay/Makefile"
    make "${args[@]}" M="$relay" modules
fi
