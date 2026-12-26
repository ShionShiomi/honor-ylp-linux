# Mainline Linux on HONOR MagicPad 3 Pro

**YLP-W00 VB · SM8850P · Linux v7.4 · ARM64 · source preview**

[中文导览](docs/zh-CN.md) · [Getting started](docs/getting-started.md) · [Hardware status](docs/hardware.md) · [Build](docs/build.md) · [Boot layout](docs/boot-layout.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

This independent port contains Linux patches, device trees, a U-Boot port,
Pogo keyboard and touchpad support, and a minimal NixOS stage 2 example.
HONOR does not maintain it. Some changes are board-specific and remain outside
upstream Linux.

**Start with an offline build.** The public target uses an inherited display
framebuffer and omits the tablet's boot integration, firmware, calibration
and personal desktop. There is no flashable image. Keep the base DTB off
a working tablet. See [boot and partition formats](docs/boot-layout.md)
for the integrated system and how the artifacts relate to one another.

## Current hardware status (2026-12-26)

These results come from several NixOS builds on one YLP-W00 VB.
**The combined build has only been checked offline.**

- The integrated [BM01 boot manager](docs/hardware.md#bm01-boot-manager)
  booted Linux A to the desktop. The owner confirmed menu navigation
  and selection with the tablet buttons.
- Native UFS boot, MCQ and hardware-accelerated Wayland at 3200 × 2136,
  120/165 Hz.
- Touch, Pogo keyboard and touchpad, wireless and hardware video decoding.
- [Three cameras](docs/hardware.md#cameras) delivered RAW frames, software
  ISP output and PipeWire video. The main camera passed an autofocus scan.
  GNOME Snapshot previewed the front camera. The flash stays disabled
  and the software ISP uses an uncalibrated profile.
- [Three microphones and six speakers](docs/hardware.md#audio). The tablet
  tests used manual voice processing and low-volume V9 speaker playback.
  The new [PipeWire module](docs/build.md#automatic-microphone-processing)
  starts noise suppression and automatic gain control when an application
  records the internal microphone. Both stop with the last active stream. Automatic routing has offline coverage only.
  V9 remains enabled by default on the integrated desktop.
- [Earlier touchscreen startup and adaptive backlight](docs/hardware.md#desktop-startup).
  On the December 25 test boot, touch input was ready before the login shell.
- USB-C dual role, including 480 Mbps NCM peripheral and 5 Gbps Host
  mass storage (negotiated USB link rate, not disk throughput).
- Battery-only s2idle wake, including an overnight 7 h 15 min run with
  83% → 81% indicated charge (about **135 mW** estimated average).
- [Screen-on power measurements and HEVC tests](docs/hardware.md#screen-on-power-and-video)
  with Droidloom. A temporary Codec2 build passed the 8-bit and 10-bit
  output comparisons. The original service remains the default.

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
| [kernel](kernel/) | [Ordered patches](kernel/series), preview configuration, [source checksums](kernel/files.sha256) and [credits](kernel/CREDITS) |
| [u-boot](u-boot/) | BM01 source, board defconfig, AArch64 build, menu preview and host tests |
| [pogo](pogo/) | UART relay client, UHID keyboard and touchpad, cover and display handling |
| [nixos](nixos/) | Minimal stage 2, optional desktop modules, USB handoff and offline tests |
| [tools](tools/) | Source preparation, builds, DT wiring checks, mock tests and optional diagnostics |

For attribution, redistribution and the firmware boundary, see
[licensing by directory](LICENSE.md).
