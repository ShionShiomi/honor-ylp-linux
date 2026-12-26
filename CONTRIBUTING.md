# Contributing

[中文](#中文) · [Getting started](docs/getting-started.md) · [Current hardware status](docs/hardware.md) · [Licensing](LICENSE.md)

Contributions to this independent YLP-W00 Linux port are welcome.
Read the [build and deployment limits](docs/getting-started.md#3-understand-the-outputs) before
attempting hardware integration.

## Report an issue

Use the repository's Issues if available. Include:

- Exact board variant, public Git commit or integrated-build revision,
  Linux version, relevant kernel configuration and effective DT variant.
- Expected and actual behavior, steps to reproduce, and frequency.
  For suspend, note power source, wake source and confirmed wake stage;
  for USB, note role, cable/device type and negotiated speed.
- Relevant log excerpts and whether the result was a host test,
  offline replay, build check or real-device observation. State what
  was not verified. Remove serial numbers, credentials and personal data.

Avoid uploading entire device dumps, private firmware or calibration
files. If a log does not survive, describe the last observed event
rather than assigning an unproven root cause.

## Submit a change

1. Start with a fresh checkout and the [pinned upstream source](kernel/upstream).
   Use the documented [build](docs/build.md) and [U-Boot](u-boot/README.md)
   flows as appropriate.
2. Keep each change focused on the responsible subsystem. Prefer Linux
   native interfaces; document board-specific electrical or firmware
   dependencies. Explain why behavior changes and what is intentionally
   unchanged.
3. Update the corresponding patch/series and affected file digests
   when changing prepared Linux or U-Boot sources. Pair configurations
   with their intended device-tree variant. Keep kernel and userspace
   revisions matched.
4. Run the smallest relevant reproducible check and include its result.
   Use the host tests and relevant ARM64 object/DT checks for affected
   paths. Full linking or on-device validation should be reported only
   if performed. Documentation-only changes need link and consistency
   checks, not a kernel rebuild.
5. Submit a focused pull request with rationale, testing, provenance,
   known limits and relevant documentation changes. Preserve original
   copyright and SPDX identifiers, author attribution and applicable
   upstream trailers; do not claim an upstream review covers modified code.

### Driver changes

- Identify the owner of each clock, bandwidth vote, interrupt and DMA
  mapping. State how completion is observed and which work must drain
  before suspend, rollback or removal. A queued request only proves submission.
- Follow one normal workload from first use through idle. Prefer an existing
  subsystem event over polling. Cache state only while valid across resets,
  power loss and reconnection. Keep hardware protection and recovery active.
- Report saved copies, wakeups or work items separately from measured energy.
  For power comparisons record brightness, refresh rate, power source and
  whether video was rendered. Include a comparable idle interval.

Use [LICENSE.md](LICENSE.md) and [kernel/CREDITS](kernel/CREDITS) for
license and attribution boundaries. Submit only material you have the
right to contribute. Do not add proprietary blobs, private device
calibration or personal configuration. This repository does not
distribute flashable images or bootloader-unlock tools.

## 中文

- **问题报告：** 提供设备版本、源码提交、内核配置及生效设备树，说明复现步骤、预期/实际结果与相关日志。区分离线、编译、模拟和实机；没有日志不等于故障位置已确定。
- **代码贡献：** 从固定上游及当前公开源码开始，每次处理一个明确问题，优先使用 Linux 原生框架。改动 Linux/U-Boot 源码时同步补丁清单、摘要与配套配置。
- **驱动修改**　说明谁持有时钟、带宽、IRQ 和 DMA 映射，如何判定完成，以及挂起、回滚和退出前应排空哪些工作。沿首次使用到空闲检查开销，优先复用子系统事件，复位或掉电后重建失效缓存，保留保护和恢复能力。
- **效率证据**　减少复制或唤醒的次数与实测节电量分别报告。测量时记录亮度、刷新率、供电方式、是否实际渲染和可比的空闲对照。
- **测试：** 做与修改直接相关的最小回归，明确未验证项；文档只核对链接与事实，不重复构建内核。
- **PR：** 附修改原因、测试结果、已知限制以及来源和许可信息；保留原作者、SPDX 和适用的上游签名。不上传专有固件、校准、个人数据或未获授权的材料。
