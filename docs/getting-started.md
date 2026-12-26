# Getting started

[中文快速开始](#中文快速开始) · [Overview](../README.md) · [Hardware status](hardware.md) · [Contributing](../CONTRIBUTING.md)

## 1. Choose your goal

This repository is a source preview for the HONOR MagicPad 3 Pro
YLP-W00 VB (SM8850P), not an installer. You can reproduce and inspect
the port without a tablet. Do not substitute the public DTB or ELF
for the working device's integrated assets.

- **Review how the device boots:** read [boot and partition formats](boot-layout.md).
- **Reproduce source and builds:** follow the steps below.
- **Adapt a driver or another board:** read [integration](integration.md),
  [patch guide](sources.md) and [contribution guidelines](../CONTRIBUTING.md).
- **Check feature availability:** read [current integrated hardware evidence](hardware.md).
  A feature demonstrated on the integrated device is not necessarily usable
  from the public preview.

## 2. Get the source

On AArch64 or x86-64 Linux with Git and Nix, see the
[tablet build and incremental update guide](tablet-build.md) for a
persistent kernel workspace. To get the public checkout:

```sh
git clone https://github.com/ydog0654/honor-ylp-linux.git
cd honor-ylp-linux
```

Keep source preparation and build output in a separate workspace. Follow
the pinned [kernel build instructions](build.md) to fetch Linux v7.4,
replay the ordered patches, validate the source manifest and run the
host tests and ARM64 checks. The optional full build links Image and
modules. Use the [separate U-Boot guide](../u-boot/README.md) for its own
source pin, compiler shell and output tree. No proprietary inputs or
device connection are required for these offline builds.

## 3. Understand the outputs

| Component | Public reproducible output | Integrated deployment boundary |
| --- | --- | --- |
| Kernel | ARM64 Image, matching modules and preview DTBs | Not an Android boot image; the integrated tree differs from the base DTB. |
| U-Boot | AArch64 ELF | Not the deployed loader carrier or the tablet's control tree. |
| NixOS | Minimal ARM64 stage 2 closure and ext4 root image | Not a complete GNOME desktop or standalone bootable image. |
| Boot integration | Architecture and format documentation | Board-specific packaging, full stage 1, necessary local firmware/calibration and provisioning are not distributed. |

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
it came from an integrated build or the public source preview and
include the tested conditions. See [Contributing](../CONTRIBUTING.md).

## 中文快速开始

1. 本仓面向 YLP-W00 VB，是源码预览，不是刷机包。先看[硬件状态](hardware.md)与[启动链、分区、镜像格式](boot-layout.zh-CN.md)。
2. 在安装 Git 和 Nix 的 ARM64 平板或 x86-64 Linux 主机上执行上面的 clone 命令。按[平板本地构建与增量更新](tablet-build.zh-CN.md)复用工作目录，或按[构建指南](build.md)逐步检查源码和可选配置。U-Boot 使用[独立构建指南](../u-boot/README.md)。
3. 公开构建得到裸内核、模块、预览设备树、U-Boot ELF，以及可选最小 NixOS 第二阶段 ext4 根盘。它们不是能直接刷入设备的整机镜像。完整部署需要另外配对的引导封装、早期用户态、组合设备树和依法取得的板级输入。 见[完整构建依赖清单](full-build.zh-CN.md)。
4. 改动或报告问题时记录源码版本、配置、树变体和真实测试范围，区分离线验证与集成实机结果。详见[贡献指南](../CONTRIBUTING.md#中文)，版本变化见[更新记录](../CHANGELOG.md)。
