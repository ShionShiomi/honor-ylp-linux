# Changelog

[Overview](README.md) · [中文导览](docs/zh-CN.md) · [Hardware evidence](docs/hardware.md) · [Source and patch history](docs/sources.md)

This log tracks source releases. Dates use UTC+8. See the
[hardware notes](docs/hardware.md) for the integrated tablet results.

## v0.1.2 · 2026-12-28

- Default to [disconnected WCN7861 PDEV sleep](docs/integration.md#wcn7861-sleep)
  on YLP-W00. Keep full shutdown selectable, WoW opt-in and residency diagnostics off.
- Preserve the PCIe link and firmware context after a verified target ACK and
  MHI M3. Pair M0 with a matching PDEV resume event before data IRQs resume.
  Carry RC0's 80 µs power-on timing into the daily tree.
- Integrate the [driver fixes](docs/sources.md#v012) for resource ownership,
  DMA, UFS, USB-C, display, video, capture and input. Keep speaker protection
  and wait for rendered audio before completing a full-period PCM40 drain.
- [Tablet evidence](docs/hardware.md#v012) confirms same-generation resume
  with no L2 timeout in the tested cycle. Actual L1.2 residency, sustained
  power and repeatability remain open. No boot layout or firmware update.

## v0.1.1 · 2026-12-27

- Fix a Droidloom HEVC playback stall by deferring optional CAPTURE refills
  when the Surface pool is full. Preserve the driver's minimum queue depth.
- Publish the [nine Codec2 patches, source checksums, build recipe and
  regression tests](nixos/media/droidloom/). Android platform inputs are external.
- Ease the [internal speaker curve](nixos/media/speaker/) at low volume.
  Gain is unchanged from half travel through full scale. Include the LADSPA
  plugin and its regression test in the media build.
- Keep the v0.1.0 kernel, firmware requirements and boot layout unchanged.

## v0.1.0 · 2026-12-27

[First tagged source release](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.0) for YLP-W00 VB. Integrated tablet builds
require [additional local inputs](docs/full-build.md).

- Publish the [daily build process](docs/local-build.md), including the
  combined board tree, 37 early modules, stage 1 and offline ext4 packer.
- Complete the driver audit and Iris/MSM changes in [0096 and 0097](docs/sources.md#v010).
  All 605 kernel manifest entries match the integrated port.
- Add [optional FFmpeg, mpv and Firefox recipes](nixos/media/iris/).
  Document [on-device video results and known suspend issues](docs/hardware.md#v010).
- Add the [camera desktop module](nixos/media/camera/) and
  [kernel patch 0095](kernel/0095-ylp-camera-experience.patch).
  Correct the fixed BGGR modes and landscape orientation. Document the
  [three-camera Snapshot test](docs/hardware.md#cameras), estimated
  image parameters and limits of the on-device results.

- Add a [persistent kernel workspace](docs/tablet-build.md) for native
  AArch64 and x86-64 cross builds. Reuse unchanged Kbuild and Pogo inputs,
  verify the public outputs and pass the joint profile's OTG selection to
  the device tree checks.

- Use one kernel source tree for normal use, sleep statistics and full
  tracing. Keep suspend results and recovery checks in all three builds.
- Start T174 input after the display manager and SSH, independently of
  unrelated network startup jobs.
- Reuse the GNOME Shell 51.1 binary and override only the brightness
  resource. Preserve the session `PATH` so Settings and other launchers
  can find their executables. See [desktop startup](docs/hardware.md#desktop-startup).

- Update [Iris Gen2 decoding](docs/sources.md#iris-gen2-decoding) for stream
  changes, reference buffer lifetime, seek and firmware error recovery.

- Preserve DSPP ownership and add paired content-adaptive backlight control.
  The [example configuration](nixos/configuration.nix) enables Medium
  automatically with GNOME. Set `services.ylp-cabl.enable = false;` to opt out.

- Organize first-time reader guidance, contribution instructions and
  current hardware evidence; retain the historical Chinese test records.
- Document the later PCM40 daily-volume boot/module-registration result
  without claiming that playback or rejection recovery was tested.

## 2026-12-26

- Publish the [driver audit series](docs/sources.md#board-driver-audit)
  through 0094 and the separate PCM40 bulk copy change. The Linux replay
  covers 93 patches and 598 source digests. Correct the external PCM40
  sleep patch offsets so Git and GNU patch reproduce the same sources.
- Pair the [optional MM5 playback fix](docs/build.md#optional-dp-audio)
  with PipeWire 1.6.12 so the microphone remains available without an
  external display. Check DP output state before suspend.
- Record the [integrated daily build](docs/hardware.md#december-26-daily-build),
  [post-root confirmation](docs/boot-layout.md#slot-checks-and-root-selection),
  connected suspend and wake, three-microphone capture and release,
  GLES, Iris, power measurements and the running Codec2 revision.

- Publish the [BM01 U-Boot manager](u-boot/README.md), button-driven
  Linux A/B selection, an optional [volume manifest](docs/boot-layout.md#optional-volume-manifest)
  and a reproducible host menu preview. The integrated device booted
  default A and passed basic menu interaction checks.
- Connect three-microphone speech processing to ordinary internal microphone
  recordings through a [passive PipeWire filter](docs/build.md#automatic-microphone-processing).
  The host replay covers automatic start and stop. The earlier tablet test
  used manual capture. The command-line tools remain available for diagnosis.
- Publish [patches 0084 to 0087](docs/sources.md#camera-audio-active-power-and-displayport),
  a [joint build profile](docs/build.md#joint-camera-and-audio-checks),
  standalone media sources and the separate PCM40 cancellation guard.
- Extend the [Linux and board sources](docs/sources.md) for three camera
  sensors, the main camera focus actuator and three-channel capture.
  Keep the flash disabled.
- Add DisplayPort Alt Mode support for video and stereo playback. The
  [external display path](docs/hardware.md#displayport-alt-mode) awaits
  device testing.
- Reduce redundant work in touch, sensor and Pogo processing and release
  an expired GPU frequency request. The [screen-on measurements](docs/hardware.md#screen-on-power-and-video)
  do not establish a net power saving.
- Record [separate hardware tests](docs/hardware.md#subsystem-tests)
  of RAW capture, software ISP, PipeWire, GNOME Snapshot, manually started
  microphone processing, V9 speaker playback and a version-specific
  Codec2 change. The original joint build `977e0c7f` was checked offline.

## 2026-12-25

- [Boot architecture and partition/image formats](docs/boot-layout.md)
  documented in English and Chinese.
  Source commit [4af3604](https://github.com/ydog0654/honor-ylp-linux/commit/4af36047986e714b98f30f4525cb78fec92af445).

## 2026-12-24

- Native s2idle, PMIC RTC, USB role management and UFS MCQ integration
  ([80da415](https://github.com/ydog0654/honor-ylp-linux/commit/80da415)).
- C-PHY timing alignment, scoped DSI diagnostics, SSPP ownership fix,
  and 165 Hz peak-bandwidth floor ([4d2c466](https://github.com/ydog0654/honor-ylp-linux/commit/4d2c466),
  [43a422c](https://github.com/ydog0654/honor-ylp-linux/commit/43a422c)).
- Optional dual-PHY OTG, filesystem and network storage support,
  driver-interface and NixOS handoff consolidation.
- ARM64 Waydroid/Droidloom kernel prerequisites, BPF JIT, IPv4/IPv6 policy
  routing, socket diagnostics and BPF traffic control.
- PCM40 supply sampling and controlled recovery after temperature
  rejection ([de4ac2d](https://github.com/ydog0654/honor-ylp-linux/commit/de4ac2dea0e1c8acba96209e3393d45d3cd92154)).
  The PCM40 card implementation is a separate integration dependency.

Integrated observations during this period: unplugged RTC wake and
overnight standby, 5 Gbps USB storage, 165 Hz desktop and owner-reported
Droidloom operation. Verification details and remaining work are in
[hardware.md](docs/hardware.md).

## 2026-12-22 to 23

- Rebase the kernel source export to Linux v7.4 final.
- Publish the independent U-Boot source port and offline verification.
- Display bandwidth, QoS, scanout stop-ordering, shared CTL and
  atomic-handoff fixes.
- Sensor reconnect, NixOS readiness and ambient-light integration helpers.

Earlier development and exact per-subsystem changes are recorded in
[the patch guide](docs/sources.md) and Git history.

## 中文索引

- 12 月 27 日发布 [v0.1.0](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.0)。提供[日用配置、第一阶段和离线制卷入口](docs/local-build.md)，合入驱动审计修复和 Iris 视频优化。见[正式卷首启与视频实测](docs/hardware.md#v010)。

- 12 月 26 日同步[全板驱动审计](docs/sources.md#board-driver-audit)和 [MM3/MM5 共卡修正](docs/build.md#optional-dp-audio)。更新[切根后的启动确认](docs/boot-layout.zh-CN.md#槽位检查与根系统选择)、日用卷挂起恢复、硬解功耗与 Codec2 进程核对结果。
- 12 月 26 日发布 [BM01 启动管理器](docs/boot-layout.zh-CN.md#bm01-菜单)、版本清单和主机菜单预览。集成版默认 A 启动和菜单基本交互实测通过。
- 12 月 26 日增加[三麦自动录音处理](docs/build.md#automatic-microphone-processing)。主机验证自动启停，平板验证无外屏时的采集和释放。
- 12 月 26 日合入三摄、三麦、扬声器 V9、亮屏优化和 DP 外接显示相关适配。各项[实测范围](docs/zh-CN.md#2026-12-26-更新)分开记录，DP 仍待实机验收。
- 12 月 25 日：补充中英文启动链、分区与镜像格式。
- 12 月 24 日：原生 s2idle、RTC、双 PHY OTG、UFS MCQ、165 Hz 显示修正、Android 容器内核选项、文件系统及 PCM40 采样修正。
- 12 月 22–23 日：7.4 正式版、独立 U-Boot 源码移植、显示管线与传感器集成。

这里记录源码变更，不代表每个公开构建均已上板；实机状态以[硬件证据](docs/hardware.md)为准。
