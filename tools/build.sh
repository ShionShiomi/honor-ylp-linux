#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
export LANG=C.UTF-8 LC_ALL=C.UTF-8
root=$(cd "$(dirname "$0")/.." && pwd)
test "$#" = 3 || { echo "usage: $0 SOURCE OUTPUT check|full" >&2; exit 2; }
src=$(realpath "$1")
out=$(realpath -m "$2")
case "$3" in check|full) ;; *) exit 2 ;; esac
(cd "$src" && sha256sum --strict --quiet -c "$root/kernel/files.sha256")
if [[ $src == "$out" || ( -L $out/source && ! $out/source -ef $src ) ]]; then
    echo "Use a separate output directory for this Linux tree" >&2
    exit 2
fi
mkdir -p "$out"
tmp=$(mktemp -d "$out/.preview.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
export KBUILD_BUILD_USER=ylp KBUILD_BUILD_HOST=preview KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='2026-12-15 00:00:00 UTC'
LD_LIBRARY_PATH=$(pkg-config --variable=libdir libcrypto)
export LD_LIBRARY_PATH
args=(-C "$src" O="$out" ARCH=arm64 LLVM=1 CC="$TARGET_CLANG" HOSTCC=cc LOCALVERSION= -j"$(nproc)")
cp "$root/kernel/preview.config" "$tmp/.config"
trace=n
stats=n
case "${YLP_TRACE:-0}" in
  0) ;;
  stats) stats=y; "$src/scripts/config" --file "$tmp/.config" -e YLP_SLEEP_DIAGNOSTICS ;;
  1) trace=y; stats=y; "$src/scripts/config" --file "$tmp/.config" -e YLP_SLEEP_TRACE ;;
  *) echo "YLP_TRACE must be 0, stats or 1" >&2; exit 2 ;;
esac
case "${YLP_JOINT:-0}" in
  0) ;;
  1)
    : "${YLP_USB:=otg}"
    [[ $YLP_USB == otg ]] || { echo "YLP_JOINT=1 requires OTG" >&2; exit 2; }
    "$src/scripts/kconfig/merge_config.sh" -m -O "$tmp" "$tmp/.config" "$root/kernel/joint.config"
    ;;
  *) echo "YLP_JOINT must be 0 or 1" >&2; exit 2 ;;
esac
usb=(USB_DWC3_GADGET PHY_QCOM_QMP_COMBO)
extra=()
case "${YLP_USB:-peripheral}" in
  peripheral) ;;
  otg)
    "$src/scripts/config" --file "$tmp/.config" -d USB_DWC3_GADGET -e USB_DWC3_DUAL_ROLE \
        -e USB_XHCI_HCD -e USB_XHCI_PLATFORM -d USB_XHCI_PCI -e USB_HID -e HID_GENERIC -e USB_STORAGE -e USB_UAS
    usb=(USB_DWC3_DUAL_ROLE USB_XHCI_HCD USB_XHCI_PLATFORM USB_HID HID_GENERIC
         USB_STORAGE USB_UAS BLK_DEV_SD USB_CONFIGFS_NCM USB_CONFIGFS_ACM PHY_QCOM_QMP_COMBO)
    extra=(drivers/usb/{dwc3,storage,host}/ drivers/hid/{hid-generic,usbhid/hid-core}.o
           drivers/usb/gadget/function/{f_ncm,u_ether}.o)
    ;;
  *) echo "Expected YLP_USB=peripheral or otg" >&2; exit 2 ;;
esac
if [[ ${YLP_WAYDROID:-0} == 1 ]]; then
    make "${args[@]}" rustavailable
    "$src/scripts/kconfig/merge_config.sh" -m -O "$tmp" "$tmp/.config" "$root/kernel/waydroid.config"
    extra+=(drivers/android/ drivers/block/loop.o fs/fuse/ net/bridge/ net/netfilter/ net/ipv4/netfilter/ kernel/sched/psi.o)
    extra+=(drivers/dma-buf/)
    usb+=(DMABUF_HEAPS DMABUF_HEAPS_SYSTEM)
    usb+=(RUST ANDROID_BINDER_IPC_RUST MEMFD_CREATE PSI USER_NS PID_NS NET_NS IPC_NS UTS_NS
          CGROUP_BPF MEMCG CGROUP_PIDS SECCOMP_FILTER TUN VETH BRIDGE NF_NAT NFT_MASQ
          IP_NF_FILTER IP_NF_MANGLE IP_NF_NAT NETFILTER_XT_TARGET_MASQUERADE BLK_DEV_LOOP FUSE_FS)
fi
case "${YLP_FILESYSTEMS:-0}" in
  0) ;;
  1)
    fragment="$root/kernel/filesystems.config"
    cp "$tmp/.config" "$tmp/before-filesystems.config"
    "$src/scripts/kconfig/merge_config.sh" -m -O "$tmp" "$tmp/.config" "$fragment"
    extra+=(block/partitions/msdos.o fs/{fat,ext4,exfat,ntfs3,btrfs,xfs,f2fs,erofs,squashfs,isofs,udf,nls,nfs,nfs_common,smb/common,smb/client,lockd,netfs}/
            net/{sunrpc,dns_resolver}/ crypto/ lib/crypto/)
    ;;
  *) echo "YLP_FILESYSTEMS must be 0 or 1" >&2; exit 2 ;;
esac
# Kconfig resolves the requested options. Keep its previous result only if
# neither the requested fragments nor the effective configuration changed.
if ! cmp -s "$tmp/.config" "$out/.ylp-input" || ! cmp -s "$out/.config" "$out/.ylp-effective"; then
    cp "$tmp/.config" "$out/.config"
fi
make "${args[@]}" olddefconfig
if [[ ${YLP_FILESYSTEMS:-0} == 1 ]]; then
    diff -u <(grep -E '^(# )?CONFIG_' "$fragment" | sort) <(grep -Fxf "$fragment" "$out/.config" | sort)
    if grep -Fxvf "$out/.config" <(grep '=m$' "$tmp/before-filesystems.config"); then
        echo "Existing module selection changed" >&2
        exit 1
    fi
fi
if [[ ${YLP_WAYDROID:-0} == 1 ]]; then
    grep -qx 'CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"' "$out/.config"
    if [[ ${YLP_FILESYSTEMS:-0} == 1 ]]; then
        "$root/tools/check-droidloom.sh" "$out/.config"
    fi
fi
test "$("$src/scripts/config" --file "$out/.config" -s YLP_SLEEP_TRACE)" = "$trace"
test "$("$src/scripts/config" --file "$out/.config" -s YLP_SLEEP_DIAGNOSTICS)" = "$stats"
for required in IP_ADVANCED_ROUTER IP_MULTIPLE_TABLES IPV6_MULTIPLE_TABLES FIB_RULES \
    INET_DIAG INET_UDP_DIAG INET_DIAG_DESTROY NET_SCHED NET_CLS_ACT NET_SCH_INGRESS NET_CLS_BPF NET_ACT_BPF \
    BPF_JIT BPF_JIT_DEFAULT_ON ENERGY_MODEL NO_HZ_IDLE CPU_IDLE_GOV_TEO QCOM_ICC_BWMON \
    PCIEASPM_POWER_SUPERSAVE DRM_MSM_YLP_DAILYUSE ZONE_DMA32 QCOM_SPMI_ADC5_GEN3 \
    QCOM_SPMI_TEMP_ALARM YLP_UFS_S2IDLE_H8 QCOM_RPMHPD PHY_QCOM_M31_EUSB \
    PHY_QCOM_QMP_UFS VIDEO_QCOM_IRIS SND_SOC_QDSP6_APM \
    YLP_SOC_SLEEP RTC_DRV_PM8XXX USB_ROLE_SWITCH \
    TYPEC_UCSI UCSI_PMIC_GLINK "${usb[@]}"; do
    grep -qx "CONFIG_$required=y" "$out/.config" || {
        echo "Expected CONFIG_$required=y" >&2
        exit 1
    }
done
grep -qx 'CONFIG_EXTRA_FIRMWARE=""' "$out/.config"
if grep -Eq '^CONFIG_(DEBUG_FS|DYNAMIC_DEBUG|YLP_STAGE_DISPLAY|DRM_MSM_GPU_STATE)=y' "$out/.config"; then exit 1; fi
dtb=qcom/kaanapali-honor-ylp-w00.dtb
dtbs=("$dtb")
if [[ ${YLP_JOINT:-0} == 1 ]]; then
    while read -r setting; do
        case "$setting" in
            CONFIG_*|'# CONFIG_'*) grep -Fxq "$setting" "$out/.config" || {
                echo "Lost joint setting $setting" >&2
                exit 1
            } ;;
        esac
    done < "$root/kernel/joint.config"
    dtbs+=(qcom/kaanapali-honor-ylp-w00-{camera-joint-front,dp}.dtb)
    extra+=(
        drivers/clk/qcom/{camcc-kaanapali,cambistmclkcc-kaanapali,clk-alpha-pll,common}.o
        drivers/dma/qcom/gpi.o drivers/i2c/busses/i2c-qcom-cci.o
        drivers/leds/flash/leds-qcom-flash.o drivers/media/i2c/{gt9772,ov08x40,ov13b10,sc202cs}.o
        drivers/media/mc/mc-device.o drivers/media/platform/qcom/camss/
        drivers/media/v4l2-core/{v4l2-device,v4l2-flash-led-class}.o
        drivers/nvmem/honor-c923qcp.o drivers/phy/qualcomm/phy-qcom-mipi-csi2-{core,3ph-dphy}.o
        drivers/regulator/qcom-rpmh-regulator.o drivers/remoteproc/qcom_q6v5_pas.o
        drivers/soc/qcom/ylp-camera-{owner,pd,ssr}.o
        drivers/iio/accel/ylp-qsh/client.o drivers/input/touchscreen/ylp-t174/{core,report}.o
        drivers/gpu/drm/msm/{msm_gpu_devfreq,msm_drv,ylp_dp}.o drivers/gpu/drm/msm/dp/dp_{aux,ctrl,debug,display,drm,link,panel,audio,utils}.o
        drivers/gpu/drm/bridge/aux-hpd-bridge.o drivers/gpu/drm/display/drm_bridge_connector.o
        drivers/gpu/drm/msm/disp/dpu1/dpu_rm.o drivers/soc/qcom/pmic_glink_altmode.o
        drivers/usb/typec/{class,mux,mux/wcd939x-usbss}.o
        sound/soc/codecs/{hdmi-codec,lpass-tx-macro,wcd-mbhc-v2,wcd939x}.o
        sound/soc/qcom/{qdsp6/audioreach,qdsp6/topology,sc8280xp,common}.o sound/soc/soc-core.o
    )
    dtc -@ -I dts -O dtb -o "$out/ylp-mic-array.dtbo" \
        "$src/arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00-mic-array.dtso"
fi
install -C -m 0644 "$tmp/.config" "$out/.ylp-input"
install -C -m 0644 "$out/.config" "$out/.ylp-effective"
objects=(
    net/ipv4/inet_diag.o net/ipv4/udp_diag.o net/sched/sch_ingress.o net/sched/cls_bpf.o net/sched/act_bpf.o
    net/core/fib_rules.o net/ipv4/fib_rules.o net/ipv6/fib6_rules.o
    arch/arm64/net/ kernel/bpf/core.o
    drivers/base/core.o
    drivers/clk/clk.o
    drivers/clk/qcom/clk-branch.o
    drivers/clk/qcom/clk-rcg2.o
    drivers/clk/qcom/gdsc.o
    drivers/gpu/drm/msm/dsi/dsi_host.o
    drivers/gpu/drm/msm/dsi/phy/dsi_phy.o
    drivers/gpu/drm/msm/msm_kms.o
    drivers/i2c/busses/i2c-qcom-geni.o
    drivers/interconnect/qcom/kaanapali.o
    drivers/irqchip/qcom-pdc.o
    drivers/phy/qualcomm/phy-qcom-qmp-combo.o
    drivers/pinctrl/qcom/pinctrl-msm.o
    drivers/pmdomain/core.o
    drivers/soc/qcom/llcc-qcom.o
    drivers/soc/qcom/qcom-geni-se.o
    drivers/soc/qcom/rpmh.o
    drivers/soc/qcom/smp2p-sleepstate.o
    drivers/ufs/core/ufs-mcq.o
    drivers/usb/dwc3/core.o
    drivers/usb/dwc3/dwc3-qcom.o
    drivers/usb/gadget/udc/core.o
    drivers/usb/typec/ucsi/ucsi.o
    drivers/usb/typec/ucsi/ucsi_glink.o
    net/qrtr/mhi.o
    drivers/rtc/rtc-pm8xxx.o
    drivers/cpufreq/scmi-cpufreq.o
    drivers/cpuidle/ylp-sleep.o
    drivers/cpuidle/cpuidle-psci.o
    kernel/power/suspend.o
    drivers/irqchip/irq-gic-v3.o
    drivers/spmi/spmi-pmic-arb.o
    drivers/input/misc/pm8941-pwrkey.o
    drivers/firmware/arm_scmi/driver.o
    drivers/soc/qcom/icc-bwmon.o
    drivers/soc/qcom/rpmh-rsc.o
    drivers/misc/fastrpc.o
    drivers/pmdomain/qcom/rpmhpd.o
    drivers/iio/adc/qcom-spmi-adc5-gen3.o
    drivers/thermal/qcom/qcom-spmi-temp-alarm.o
    drivers/power/supply/qcom_battmgr_ro.o
    drivers/soc/qcom/pmic_glink.o
    drivers/rpmsg/qcom_glink_native.o

    drivers/ufs/core/ufshcd.o
    drivers/ufs/host/ufs-qcom.o
    drivers/phy/qualcomm/phy-qcom-qmp-ufs.o
    drivers/phy/qualcomm/phy-qcom-m31-eusb2.o
    drivers/usb/dwc3/gadget.o
    drivers/clk/qcom/gcc-kaanapali.o
    drivers/pci/controller/dwc/pcie-qcom.o
    drivers/bus/mhi/host/pm.o
    drivers/net/wireless/ath/ath12k/pci.o
    drivers/net/wireless/ath/ath12k/{core,htc,mhi,wmi,wow}.o
    net/mac80211/pm.o
    drivers/bluetooth/hci_qca.o

    drivers/soundwire/qcom.o
    drivers/pinctrl/qcom/pinctrl-lpass-lpi.o
    drivers/pinctrl/qcom/pinctrl-sm8650-lpass-lpi.o
    sound/soc/qcom/qdsp6/q6apm.o
    sound/soc/qcom/qdsp6/q6apm-dai.o
    drivers/gpu/drm/msm/disp/dpu1/dpu_core_perf.o
    drivers/gpu/drm/msm/disp/dpu1/dpu_encoder.o
    drivers/gpu/drm/msm/ylp_first.o
    drivers/gpu/drm/msm/adreno/a6xx_gmu.o
    drivers/gpu/drm/panel/panel-ylp-w00.o
    drivers/media/platform/qcom/iris/iris_core.o
    drivers/media/platform/qcom/iris/iris_hfi_gen2_response.o
    drivers/input/touchscreen/ylp-t174/spi.o
    drivers/input/keyboard/ylp-pogo-relay/serial.o
    drivers/input/keyboard/ylp-pogo-relay/relay.o
)
# Mixing DTBs with individual objects makes Kbuild run a separate recursive
# make for every goal, even when every object is already up to date.
make "${args[@]}" "${dtbs[@]}"
make "${args[@]}" "${objects[@]}" "${extra[@]}"
YLP_USB="${YLP_USB:-peripheral}" "$root/tools/check-dtb.sh" "$src" "$out/arch/arm64/boot/dts/$dtb"
if [[ $3 == full ]]; then
    make "${args[@]}" Image modules
    relay="$out/relay"
    mkdir -p "$relay"
    # Identical input files must keep their timestamps across full builds.
    install -C -m 0644 "$src"/drivers/input/keyboard/ylp-pogo-relay/{relay.c,serial.c,rx.h} \
        "$src/lib/crc/crc-itu-t.c" "$relay/"
    if grep -qx CONFIG_CRC_ITU_T=m "$out/.config"; then
        printf "%s\n" "obj-m := ylp-oem.o" "ylp-oem-y := serial.o relay.o" > "$tmp/Makefile"
    else
        printf "%s\n" "obj-m := crc-itu-t.o ylp-oem.o" "ylp-oem-y := serial.o relay.o" > "$tmp/Makefile"
    fi
    install -C -m 0644 "$tmp/Makefile" "$relay/Makefile"
    make "${args[@]}" M="$relay" modules
    if grep -qx CONFIG_CRC_ITU_T=m "$out/.config"; then
        install -C -m 0644 "$out/lib/crc/crc-itu-t.ko" "$relay/"
    fi
fi
