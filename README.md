# Mainline Linux on HONOR MagicPad 3 Pro

**YLP-W00 VB · SM8850P · Linux v7.4 · ARM64 · [v0.1.2 source release](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.2)**

> **ShioOS fork:** [ARM64 stage 2, local read-only MCP and experimental Denial](nixos/shioos/README.md).
> Opt-in only. Both tested QEMU render paths produced black frames.
>
> **Stock APK review:** [user-space sysfs/HAL hints for the port](docs/stock-apk-reverse-engineering/README.md)
> (strings-level; no boot chain, firmware or kernel modules found in the APKs).

[中文导览](docs/zh-CN.md) · [Getting started](docs/getting-started.md) · [Agent guide](docs/agent-guide.md) · [Hardware status](docs/hardware.md) · [Build](docs/build.md) · [Full-system input checklist](docs/full-build.md) · [Boot layout](docs/boot-layout.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

This independent port contains Linux patches, device trees, a U-Boot port,
Pogo keyboard and touchpad support, and a minimal NixOS stage 2 example.
HONOR does not maintain it. Some changes are board-specific and remain outside
upstream Linux.

**Start with the [preview build](docs/build.md).** Its base device tree
uses an inherited framebuffer. The preview omits boot integration,
firmware, calibration and the personal desktop. There is no flashable image. Keep the base DTB off
a working tablet. See [boot and partition formats](docs/boot-layout.md)
for the integrated system and how the artifacts relate to one another.

[Offline daily build](docs/local-build.md) documents the integrated kernel,
external modules, [stage 1](stage1/README.md) and four-file ext4 packer.
Check the [local firmware map](docs/firmware.md) and board dependencies first.

**Building on an ARM64 tablet?** Follow the [native build and incremental
update guide](docs/tablet-build.md) or [中文平板构建说明](docs/tablet-build.zh-CN.md).
The default preview uses the same pinned tools and Kbuild targets on
AArch64 and x86-64 Linux.

## Changes in v0.1.2

On the integrated YLP-W00, WCN7861 now **disconnects Wi-Fi and keeps the
firmware running across s2idle** when the device accepts PDEV suspend.
The host waits for the firmware acknowledgement and MHI M3, keeps PCIe
in D0 with native L1 substates available, and lets Wi-Fi reconnect on wake.
This path does not request PCIe L2.

The [tablet trial](docs/hardware.md#v012) confirmed PDEV, M3 and resume
in the same firmware generation with no L2 timeout in that cycle. Long-term
sleep power and actual PCIe L1.2 residency remain unmeasured. WoW is optional
and residency diagnostics are off by default. With WoW triggers cleared,
`ath12k.pdev_sleep=N` selects [full shutdown and reload](docs/integration.md#wcn7861-sleep).

The [new patches](docs/sources.md#v012) also cover storage and power
transitions, USB-C, display and video queues, audio and input devices.
The release contains source only. The base preview leaves PCIe0 disabled.

## Changes in v0.1.1

The [Droidloom Codec2 patch series](nixos/media/droidloom/) fixes a Surface
buffer stall during hardware playback. The source release includes the
finite-pool regression tests. The Android runtime and build inputs remain
external. That release kept the v0.1.0 kernel and boot components.

The [internal speaker volume curve](nixos/media/speaker/) gives finer
control at low levels. Digital gain at 20% is 8.72 dB lower. The upper
half of the slider is unchanged.

## Hardware status at v0.1.0

The [v0.1.0 integration](docs/hardware.md#v010) combines the audited
drivers, three-camera support and Iris video changes on one YLP-W00 VB.
The public preview target has offline coverage. See [source revisions
and replay](docs/sources.md) for the relationship between the two.

The following results span several builds on the same YLP-W00 VB.

- The integrated [BM01 boot manager](docs/hardware.md#bm01-boot-manager)
  booted Linux A to the desktop. The owner confirmed menu navigation
  and selection with the tablet buttons.
- Native UFS boot, MCQ and hardware-accelerated Wayland at 3200 × 2136,
  120/165 Hz.
- Touch, Pogo keyboard and touchpad, wireless and hardware video decoding.
- [Three cameras](docs/hardware.md#cameras) delivered RAW frames, software
  ISP output and PipeWire video. The main camera passed an autofocus scan.
  GNOME Snapshot switched between all three cameras and saved one
  decodable image per camera. [SoftISP profiles](nixos/media/camera/)
  use estimated parameters. The flash remains disabled.
- [Three microphones and six speakers](docs/hardware.md#audio). A normal
  recording activated all three inputs with DP unplugged, delivered
  processed mono audio and released the hardware on stop. See the
  [optional PipeWire 1.6.12 integration](docs/build.md#optional-dp-audio).
  Earlier speaker checks covered low-volume V9 playback.
- [Earlier touchscreen startup and adaptive backlight](docs/hardware.md#desktop-startup).
  On the December 25 test boot, touch input was ready before the login shell.
- USB-C dual role, including 480 Mbps NCM peripheral and 5 Gbps Host
  mass storage (negotiated USB link rate, not disk throughput).
- Earlier battery-only s2idle wake, including an overnight 7 h 15 min run with
  83% → 81% indicated charge (about **135 mW** estimated average).
- [Video playback](docs/hardware.md#v010) on the integrated desktop used
  Iris for H.264 in mpv and Firefox. See the [optional FFmpeg and player
  recipes](nixos/media/iris/). A separate Droidloom test confirmed HEVC
  Surface import after an episode change. Apps can still use software decoding.
- The earlier full shutdown path reported a PCIe L2 timeout. The owner reported no further
  early wakes after reverting the diagnostic build.

**[DisplayPort Alt Mode](docs/hardware.md#displayport-alt-mode) is implemented
and awaits hardware testing.** See [hardware status](docs/hardware.md) for
the test conditions, open issues and details of each build.

## What the source includes

| Area | Status |
| --- | --- |
| Kernel and board | [Ordered patches](kernel/series), [board files](board/) and [source checksums](kernel/files.sha256). See the [patch guide](docs/sources.md) for revisions and replay results. [Sleep diagnostics](docs/build.md#sleep-diagnostics) are optional. |
| USB and storage | [Optional device trees](docs/integration.md#native-usb-rtc-and-ufs) for PMIC RTC, UCSI, dual-PHY OTG and UFS MCQ. Use the corresponding kernel and tree together. |
| Camera and audio | [Build the optional profile](docs/build.md#joint-camera-and-audio-checks) or test [media components](nixos/media/) on the host. These include the camera utility, three-microphone processing, the V9 speaker filter and MM3/MM5 topology source. |
| Desktop power management | [Optional NixOS sources](nixos/desktop/) use standard systemd suspend with a single `freeze` target. The separate [PCM40 sleep client](kernel/pcm40/) requires the integrated sound card driver. The minimal example leaves both disabled. |
| Android container prerequisites | The [optional ARM64 profile](docs/build.md#droidloom-on-arm64) includes Binder, PSI, DMA-BUF heaps, filesystem and network prerequisites. |
| U-Boot | [Build BM01 and preview the menu](u-boot/README.md). The six patches and board sources reproduce the AArch64 ELF after removing debug information. Device-specific packaging is separate. |

## Start here

| Goal | Read next |
| --- | --- |
| Understand the project and reproduce the public source | [Getting started](docs/getting-started.md) |
| Hand off a reproducible build to an agent | [Agent guide](docs/agent-guide.md) · [中文](docs/agent-guide.zh-CN.md) |
| Build the kernel, DTBs and optional profiles | [Build guide](docs/build.md) |
| Understand which image belongs to which layer | [Boot chain and partition formats](docs/boot-layout.md) |
| Build the independent U-Boot source port | [U-Boot guide](u-boot/README.md) |
| Integrate board services or review Linux patches | [Integration](docs/integration.md) · [Patch guide](docs/sources.md) |
| Report a problem or submit a patch | [Contributing](CONTRIBUTING.md) |
| See what changed | [Changelog](CHANGELOG.md) |

## Find the code

| Directory | Contents |
| --- | --- |
| [board](board/) | Base DTS, PMIC and PHY wiring, optional radio, audio, camera and DisplayPort fragments |
| [kernel](kernel/) | [Ordered patches](kernel/series), preview and daily configurations, [source checksums](kernel/files.sha256) and [credits](kernel/CREDITS) |
| [stage1](stage1/) | Early userspace, read-only slot check, NixOS root selection and local initramfs builder |
| [u-boot](u-boot/) | BM01 source, board defconfig, AArch64 build, menu preview and host tests |
| [pogo](pogo/) | UART relay client, UHID keyboard and touchpad, cover and display handling |
| [nixos](nixos/) | Minimal stage 2, optional desktop modules, USB handoff and offline tests |
| [tools](tools/) | Source preparation, builds, DT checks, tests and [offline ext4 assembly](tools/volume.py) |

For attribution, redistribution and the firmware boundary, see
[licensing by directory](LICENSE.md).
