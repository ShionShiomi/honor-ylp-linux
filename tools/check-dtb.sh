#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Check resolved phandles, including a radio-only composition kept in temporary storage.
set -euo pipefail
test "$#" = 2 || { echo "usage: $0 SOURCE BASE_DTB" >&2; exit 2; }
src=$1
board="$src/arch/arm64/boot/dts/qcom"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/radio.dts" "$tmp/radio.dtb"; rmdir "$tmp"' EXIT

expect() {
    local got
    got=$(fdtget -t "$1" "$dtb" "$2" "$3")
    if [[ $got != "$4" ]]; then
        printf '%s %s: expected %s, got %s\n' "$2" "$3" "$4" "$got" >&2
        exit 1
    fi
}

rails=/soc@0/rsc@18900000
usb=/soc@0/phy@88e3000
ufs=/soc@0/phy@1d80000
pcie=/soc@0/phy@1c06000
adc=/soc@0/arbiter@c400000/spmi@c426000/pmic@0/adc@9000
alarm=/soc@0/arbiter@c400000/spmi@c437000/pmic@7/temp-alarm@a00

check_common() {
    expect s / compatible 'honor,ylp-w00 qcom,kaanapali'
    expect s "$usb" status okay
    expect s "$ufs" status okay
    expect s /soc@0/ufs@1d84000 status okay
    expect s "$rails/regulators-6/ldo3" regulator-name pmh0110_i_l3
    l3i=$(fdtget -tx "$dtb" "$rails/regulators-6/ldo3" phandle)
    l1d=$(fdtget -tx "$dtb" "$rails/regulators-1/ldo1" phandle)
    l4f=$(fdtget -tx "$dtb" "$rails/regulators-2/ldo4" phandle)
    expect x "$usb" vdd-refgen-supply "$l3i"
    expect x "$ufs" vdda-refgen-supply "$l3i"
    expect x "$usb" vdda12-supply "$l1d"
    expect x "$ufs" vdda-pll-supply "$l1d"
    expect x "$usb" vdd-supply "$l4f"
    expect s "$adc" compatible qcom,spmi-adc5-gen4
    channel=$(fdtget -tx "$dtb" "$adc" phandle)
    expect x "$adc/channel@2703" reg 2703
    expect x "$alarm" io-channels "$channel 2703"
}

dtb=$2
check_common
expect s /soc@0/pcie@1c00000 status disabled
expect s "$pcie" status disabled

# Unmodified base plus the optional fragment, without changing Kbuild inputs.
cc -E -nostdinc -I "$board" -I "$src/scripts/dtc/include-prefixes" \
    -undef -D__DTS__ -x assembler-with-cpp -o "$tmp/radio.dts" - <<'DTS'
#include "kaanapali-honor-ylp-w00.dts"
#include "honor-ylp-w00-dual-radio.dtsi"
DTS
dtb="$tmp/radio.dtb"
# Use Kbuild's default warning classes for the inherited address layout.
dtc -I dts -O dtb -b 0 -Wno-unique_unit_address -Wno-unit_address_vs_reg \
    -Wno-avoid_unnecessary_addr_size -o "$dtb" "$tmp/radio.dts"
check_common
expect s /soc@0/pcie@1c00000 status okay
expect u /soc@0/pcie@1c00000/pcie@0 t-power-on-us 80
expect s "$pcie" status okay
expect x "$pcie" vdda-phy-supply "$l3i"
expect x "$pcie" vdda-pll-supply "$l1d"
echo 'Verified base and dual-radio DT wiring (USB, UFS, PCIe0 and PMIC temperature)'

# RTC is independent. Only the USB2 variants use the connector overlay.
# The SS tree supplies its own connector and dual-PHY graph.
compile_dts() {
    cc -E -nostdinc -I "$board" -I "$src/scripts/dtc/include-prefixes" \
        -undef -D__DTS__ -x assembler-with-cpp "$1" |
        dtc -I dts -O dtb -b 0 -Wno-unique_unit_address \
            -Wno-unit_address_vs_reg -Wno-avoid_unnecessary_addr_size -o "$2"
}
trap 'rm -f "$tmp"/*.dts "$tmp"/*.dtb "$tmp"/*.dtbo; rmdir "$tmp"' EXIT
name=kaanapali-honor-ylp-w00
ctrl=/soc@0/usb@a600000
conn=/pmic-glink/connector@0
rtc=/soc@0/arbiter@c400000/spmi@c426000/pmic@0/rtc@6100
host=/soc@0/ufs@1d84000
for overlay in rtc ucsi device otg; do
    compile_dts "$board/$name-$overlay.dtso" "$tmp/$overlay.dtbo"
done
dtb="$tmp/high-speed.dtb"
fdtoverlay -i "$2" -o "$dtb" "$tmp/ucsi.dtbo" "$tmp/device.dtbo"
expect s "$ctrl" dr_mode peripheral
expect s "$ctrl" maximum-speed high-speed
expect s "$conn" data-role device
expect x "$ctrl" usb-role-switch ''
expect x "$ctrl/port/endpoint" remote-endpoint "$(fdtget -tx "$dtb" "$conn/port/endpoint" phandle)"
fdtoverlay -i "$dtb" -o "$tmp/otg.dtb" "$tmp/otg.dtbo"
dtb="$tmp/otg.dtb"
expect s "$ctrl" dr_mode otg
expect s "$conn" data-role dual
expect s "$conn" power-role dual

compile_dts "$board/$name-mcq.dts" "$tmp/mcq.dtb"
compile_dts "$board/$name-ss.dts" "$tmp/ss.dtb"
printf '#include "%s-ss.dts"\n#include "honor-ylp-w00-mcq.dtsi"\n' "$name" > "$tmp/joint.dts"
compile_dts "$tmp/joint.dts" "$tmp/joint.dtb"
fdtoverlay -i "$tmp/joint.dtb" -o "$tmp/combined.dtb" "$tmp/rtc.dtbo"
for dtb in "$tmp/ss.dtb" "$tmp/combined.dtb"; do
    expect s "$ctrl" maximum-speed super-speed-plus
    expect s "$ctrl" phy-names "usb2-phy usb3-phy"
    expect x "$ctrl" usb-role-switch ''
    expect s "$conn" data-role device
done
for dtb in "$tmp/mcq.dtb" "$tmp/combined.dtb"; do
    expect s "$host" reg-names "std mcq"
    expect x "$host" reg "0 1d84000 0 3000 0 1da0000 0 15000"
    read -r its device_id <<< "$(fdtget -tx "$dtb" "$host" msi-parent)"
    test "$its" != 0
    test "$device_id" = 60
done
check_common
expect x "$ufs" vdda-qref-supply "$(fdtget -tx "$dtb" "$rails/regulators-1/ldo3" phandle)"
expect s "$rtc" compatible qcom,pmk8350-rtc
# The standalone overlay has no interrupt provider. Check its parent after application.
expect x "${rtc%/*/*}" '#interrupt-cells' 4
expect x "${rtc%/*/*}" interrupt-controller ''
expect x "$rtc" interrupts '0 62 1 1'
dtb="$tmp/combined-otg.dtb"
fdtoverlay -i "$tmp/combined.dtb" -o "$dtb" "$tmp/otg.dtbo"
expect s "$ctrl" dr_mode otg
expect s "$ctrl" role-switch-default-mode peripheral
expect s "$ctrl" maximum-speed super-speed-plus
expect s "$ctrl" phy-names "usb2-phy usb3-phy"
expect x "$ctrl" usb-role-switch ''
expect s "$conn" data-role dual
expect s "$conn" power-role dual
if [[ ${YLP_USB:-peripheral} == otg ]]; then
    cp "$dtb" "$(dirname "$2")/$name-ss-otg.dtb"
fi
echo 'Verified native USB2, dual-role, dual-PHY, RTC and MCQ DT wiring'
