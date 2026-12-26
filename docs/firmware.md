# YLP-W00 VB firmware paths / 固件路径

[Full build](full-build.md) · [完整构建](full-build.zh-CN.md) · [Hardware / 实机记录](hardware.md) · [Licensing / 许可](../LICENSE.md)

This inventory covers the 72 regular files under `ylp/firmware/` in the
integrated initramfs. Paths on the left are relative to the named stock
filesystem root on MagicOS 11.0.0.117 SP4. Use only matching inputs you
may lawfully use. Keep proprietary files and device data outside Git.

下表覆盖集成版 initramfs 内 `ylp/firmware/` 下的 72 个普通文件。原厂路径从
同板 MagicOS 11.0.0.117 SP4 对应分区的文件系统根算起。仅在本地准备合法取得、
版本匹配的输入，私有文件及设备数据不入库。

For the exact stage 1 paths, see [inputs.list](../stage1/inputs.list).
The [MACBT driver](../kernel/identity/macbt.c) requests the device's signed
`qca/ylp-macbt.bin` record separately at runtime. Keep this record local
and outside the 72-file bundle.

第一阶段的精确路径见[输入清单](../stage1/inputs.list)。
[MACBT 驱动](../kernel/identity/macbt.c)在运行时另行请求本机签名记录
`qca/ylp-macbt.bin`。该记录仅在本机保存，不加入这 72 件固件。

## File map / 文件映射

Keep the basename unless a new name is shown. Targets are relative to
the firmware directory. Ranges are inclusive.
目标相对固件目录，未注明改名时保留原名，编号范围含首尾。

| Component / 功能 | Source / 来源 | Files / 文件 | Target / 目标 |
| --- | --- | --- | --- |
| Wi-Fi (6) | `modem` `/image/peach/` | `amss20.bin`, `aux_ucode20.elf`, `phy_ucode20.elf`, `qdss_trace_config_v2.cfg`, `regdb.bin`, `ylp_w10_bdwlan.elf` | `ath12k/WCN7861/hw2.0/` |
| Bluetooth / 蓝牙 (6) | `bluetooth` `/image/` | `brhbtfw20.mbn`, `brhbtfw20.tlv`, `brhperifw20.mbn`, `brhperinv20.b43`, `brhperinv20.b45`, `brhperinv20.bin` | `qca/` |
| TMEL (1) | `modem` `/image/` | `tmel_peach_20.elf` | `qca/` |
| Bluetooth NVM (1) | W00 RF adjustment / 经 W00 射频调整 | See below / 见下文 | `qca/brhbtnv20-ylp-w00.b34` |
| ADSP (48) | `modem` `/image/` | `adsp.mdt`, `adsp.b00`–`adsp.b22`, `adsp.b24`–`adsp.b46`, `adsp.b48` | `qcom/kaanapali/ylp/` |
| ADSP DT (4) | `modem` `/image/` | `adsp_dtb.mdt`, `adsp_dtb.b00`–`adsp_dtb.b02` | `qcom/kaanapali/ylp/` |
| Touch / 触摸 (2) | `vendor` `/lib64/libafehalT174BJ3200.so` | See offsets below / 文件偏移见下文 | `ilitek/` |
| cfg80211 (2) | `wireless-regdb` 2026.09.03 | `regulatory.db`, `regulatory.db.p7s` | `./` |
| MM3 (1) | [Build / 构建](build.md#joint-camera-and-audio-checks) | `mm3.tplg` | `qcom/kaanapali/YLP-W00-Mic1-tplg.bin` |
| MM3 + MM5 (1) | [Build / 构建](build.md#joint-camera-and-audio-checks) | `mm3-mm5.tplg` | `qcom/kaanapali/YLP-W00-Mic1-dp-tplg.bin` |

### Radio / 无线

- The [driver](../kernel/series) selects the **w10** board file on this W00. Keep the signed cfg80211 pair together. Both files matched the uncompressed `wireless-regdb` release above. The separate `regdb.bin` belongs to the radio firmware.
- **Bluetooth input still required.** The stock `bluetooth` file `/image/brhbtnv20.b34` and the adjusted NVM both have 14,049 bytes, but their contents differ. Renaming the stock file fails `qca_brahma_firmware_ok()`. This tree contains no verified RF adjustment procedure. Keep the driver checks intact and provision device addresses separately.

- 本板驱动选择 **w10** 板级文件。cfg80211 签名与数据库必须配套，解压后的上述发行版两件与集成版逐字节相同。无线固件另用 `regdb.bin`。
- **蓝牙仍需另备输入。** 原厂 `bluetooth` 的 `/image/brhbtnv20.b34` 与调整后 NVM 同为 14,049 字节，内容不同。仅改名会被驱动拒绝。本仓尚无已验证的射频调整流程。保留驱动校验，设备地址单独在本机配置。

### Touch / 触摸

These byte ranges matched the packaged files in the **665,832-byte**
SP4 HAL above. Offsets are zero-based file offsets. Verify the exact
revision and driver checks before use. Per-unit calibration requirements
remain unknown.

下列区间与打包文件逐字节一致，仅核对了上述 **665,832 字节** 的 SP4 HAL。
偏移自文件开头按字节从零计。须核实版本并通过驱动校验，每机独立校准需求未知。

| Target / 目标 | Offset / 偏移 | Bytes / 长度 |
| --- | --- | --- |
| `ilitek/ylp-w00-t174bj320-b2.ili` | `0x54564` | 274944 |
| `ilitek/ylp-w00-t174bj320.cal` | `0x9abe8` | 14400 |

## Verification scope / 核验范围

Stage 1 links `/lib/firmware` to `/ylp/firmware`. It copies the payload to
`/run/ylp` and preserves the `/run` mount across the root switch. Verify the
local `/ylp/SHA256SUMS` against the payload and pair the command line
`firmware_class.path=/run/ylp/firmware` with this layout. The five
GPU and Iris files listed in the [full build](full-build.md) are embedded
in Image separately. Bundled alternatives depend on hardware selection.
File checks alone cannot establish Bluetooth reconnection or DP audio.

第一阶段将 `/lib/firmware` 链到 `/ylp/firmware`，复制资源到 `/run/ylp`
并在切根时保留 `/run` 挂载。按本地 `/ylp/SHA256SUMS` 核对内容，启动参数须配套
`firmware_class.path=/run/ylp/firmware`。[完整构建](full-build.zh-CN.md)
列出的 GPU 和 Iris 五件单独内建于 Image。部分文件按硬件条件选用。
蓝牙重连和 DP 音频的实机验收须另看对应记录。
