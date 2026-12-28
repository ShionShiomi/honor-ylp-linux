# Getting started

[中文快速开始](#中文快速开始) · [Overview](../README.md) · [Hardware status](hardware.md) · [Contributing](../CONTRIBUTING.md)

## 1. Choose your goal

For a complete handoff to a coding agent, start with the [Agent guide](agent-guide.md) or [中文 Agent 指南](agent-guide.zh-CN.md).

[v0.1.2](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.2) is a source release
for the HONOR MagicPad 3 Pro YLP-W00 VB (SM8850P). Start with the
preview target to inspect the port without a tablet. Keep the preview
DTB and U-Boot ELF off a working device. This repository distributes
no installer or flashable image.

- **Review how the device boots:** read [boot and partition formats](boot-layout.md).
- **Build the preview.** Follow the steps below.
- **Build with local board inputs.** Read the [input inventory](full-build.md)
  before following the [daily build](local-build.md).
- **Adapt a driver or another board:** read [integration](integration.md),
  [patch guide](sources.md) and [contribution guidelines](../CONTRIBUTING.md).
- **Check feature availability:** read [current integrated hardware evidence](hardware.md).
  A feature demonstrated on the integrated device is not necessarily usable
  from the public preview.

## 2. Get the source

On AArch64 or x86-64 Linux with Git and Nix, see the
[tablet build and incremental update guide](tablet-build.md) for a
persistent kernel workspace. Start from a clean checkout of `main`.

```sh
git clone https://github.com/ydog0654/honor-ylp-linux.git
cd honor-ylp-linux
```

For the exact v0.1.2 source snapshot, run `git switch --detach v0.1.2`
in this checkout. Use `git switch main` to return to the current docs and
development branch. The [revision table](sources.md) distinguishes the
public tag from the separate integration commits.

Keep source preparation and build output in a separate workspace. Follow
the pinned [kernel build instructions](build.md) to fetch Linux v7.4,
replay the ordered patches, validate the source manifest and run the
host tests and ARM64 checks. The optional full build links Image and
modules. Use the [separate U-Boot guide](../u-boot/README.md) for its own
source pin, compiler shell and output tree. No proprietary inputs or
device connection are required for these offline builds.

## 3. Understand the outputs

| Component | Output or build entry | Additional inputs and limits |
| --- | --- | --- |
| Kernel | ARM64 Image, matching modules and preview DTBs | Not an Android boot image; the integrated tree differs from the base DTB. |
| U-Boot | AArch64 ELF | Not the deployed loader carrier or the tablet's control tree. |
| NixOS | Minimal ARM64 stage 2 closure and ext4 root image | Not a complete GNOME desktop or standalone bootable image. |
| Local daily build | [Stage 1 and 64 MiB ext4 builders](local-build.md) | Requires a matching base DTB, PCM40 inputs, firmware and system records. Loader packaging and provisioning remain separate. |

See [the build output descriptions](build.md#3-link-the-kernel-and-modules)
and [the complete partition map](boot-layout.md). In the verified
integrated system the loader, kernel boot volume and persistent root
are distinct layers. The public build does not assemble these into
a device installation. Do not guess the device layout from filenames.
See the [full-system input inventory and missing build stages](full-build.md)
before planning a complete installation.

## 4. Before contributing

Use the exact source pins and record the kernel configuration and
device-tree variant, not just the Linux release name. Start with one
relevant offline check. If reporting a hardware result, state whether
it came from an integrated build or the preview target and
include the tested conditions. See [Contributing](../CONTRIBUTING.md).

## 中文快速开始

1. [v0.1.2](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.2) 面向 YLP-W00 VB，仅发布源码。先看[硬件状态](hardware.md)与[启动链、分区、镜像格式](boot-layout.zh-CN.md)。
2. 在安装 Git 和 Nix 的 ARM64 平板或 x86-64 Linux 主机上执行上面的 clone 命令。需要精确复现本版源码时执行 `git switch --detach v0.1.2`，用 `git switch main` 返回最新文档和主线。按[平板本地构建与增量更新](tablet-build.zh-CN.md)复用工作目录，或按[构建指南](build.md)逐步检查源码和可选配置。U-Boot 使用[独立构建指南](../u-boot/README.md)。
3. 预览目标生成裸内核、模块和基础设备树。U-Boot ELF 与最小 NixOS 根盘各自独立构建。另有[日用构建入口](local-build.md)可生成第一阶段和 64 MiB 启动卷，需要自行准备匹配的基础设备树、PCM40 输入、固件及系统配对记录。详见[完整构建依赖清单](full-build.zh-CN.md)。
4. 改动或报告问题时记录源码版本、配置、树变体和真实测试范围，区分离线验证与集成实机结果。详见[贡献指南](../CONTRIBUTING.md#中文)，版本变化见[更新记录](../CHANGELOG.md)。
