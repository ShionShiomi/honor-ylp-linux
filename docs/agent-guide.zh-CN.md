# 面向 Agent 的构建与集成指南

[English](agent-guide.md) · [项目导览](zh-CN.md) · [完整构建依赖](full-build.zh-CN.md) · [硬件验收](hardware.md)

本页供接手本项目的编程 Agent 和开发者使用。目标是从公开源码独立复现可构建部分、识别日用系统所需的本地输入，并准确交付配对产物，而非猜测安装方法。当前公开版本是 **v0.1.2 源码发布版**，面向 HONOR MagicPad 3 Pro **YLP-W00 VB / SM8850P / ARM64**，Linux 基线为 v7.4。

> 首次安装工具不公开。公开仓不提供可直接刷入的镜像。首次迁移会清除原 userdata，可能无法启动；用户必须自行备份、准备恢复路径并承担风险。不要在没有设备所有者明确授权的情况下操作真实分区。离线构建成功、QEMU 启动或历史同型号实测均不构成当前设备的实机验收。

## 1. 接手后先确定目标

1. **只复现或研究**：从公开预览构建开始，不需要平板或原厂固件。
2. **构建日用系统**：需要同板本地输入、完整配置和封装依赖；先建立输入清单并确定缺口。
3. **维护已运行的 NixOS**：优先在现有系统上增量构建普通文件；保留当前内核、根系统代和已验回退卷。
4. **首次安装**：在完成上述所有依赖、设备身份和恢复条件核对后，由机主独立进行。没有可复现的完整引导封装或其他必要输入时，应报告阻塞，不把预览产物当成成品。

确认范围后读取本次目标版本的文档与源码。优先使用已发布标签；若用户明确选择 main 或提交号，记录其完整 SHA，不能混用其他版本的补丁、DTB、模块与配置。

## 2. 启动结构和分区

本板运行于 ARM64 EL1 Guest，保留原厂 ABL、EFISP、Gunyah 和 GPT。正常路径为：

```text
原厂固件 → boot_a 中的 ARMd + U-Boot BM01
         → recovery_a 或 recovery_b 中的四文件 Linux 卷
         → Linux 自行接管 UFS → 外置 initramfs
         → userdata 上的 NixOS 系统代 → systemd
```

| 分区 | 当前集成方案 | 注意事项 |
| --- | --- | --- |
| boot_a | Android boot image v4，96 MiB | ARMd + BM01；公开 ELF 不能直接替代实际封装 |
| boot_b | Android boot image v4，96 MiB | 独立 RAM 救援系统；成品未公开 |
| recovery_a | 裸 ext4，64 MiB，4 KiB 块、无日志 | 主用内核卷 |
| recovery_b | 同布局的可选 64 MiB Linux 卷 | 备用内核，实机启动未验收 |
| userdata | 裸 ext4，卷标 YLP-ROOTFS | 两个 Linux 内核共享的持久根文件系统、Nix Store、系统代及个人数据 |

Linux A/B 只是内核卷选择，不等于 Android 固件活动槽。BM01 读取卷中的 Image、board.dtb、initramfs.cpio.gz、cmdline；Linux 不使用 kexec。保留 GPT 边界、其他分区和原厂启动链。详细格式、容量限制和可选版本清单见[启动链与分区](boot-layout.zh-CN.md)。

**实际安装的先决条件**：设备所有者确认具体型号、硬件修订、现有分区名称与容量、解锁及自定义系统启动条件、固件 A 槽成功状态和可用恢复路径。必要的 vbmeta 配置由机主在安装前自行处理；本仓不提供解锁或修改验证机制的工具。已满足条件的设备无需重复修改。不得为通过检查而更改或伪造成功标记。

## 3. 按目标版本准备源码和环境

在普通 Linux 用户环境中准备 Git、Nix、足够的磁盘空间及与目标架构匹配的构建器。编译目录和构建输出放在 Git 工作树之外，使用 ASCII 路径。资源有限时串行执行内核、NixOS 与 QEMU 等重型任务，避免内存耗尽。

```sh
git clone https://github.com/ydog0654/honor-ylp-linux.git
cd honor-ylp-linux
git switch --detach v0.1.2
git rev-parse HEAD
```

记录发布标签和对应提交。后续构建须以选定版本中的固定配置和实际入口为准。核对 [kernel/upstream](../kernel/upstream)、[kernel/series](../kernel/series)、[kernel/files.sha256](../kernel/files.sha256)，以及独立的 [U-Boot 上游和补丁](../u-boot/README.md)；不要自行替换为 upstream master。用同次构建生成的配置、模块和板树。

## 4. 执行顺序与已有入口

先独立验证前三项；有了合法且完整的本地输入后，再处理日用集成。不要把其中一步的成功当成全部成功。

| 顺序 | 工作 | 公开入口 / 交付 |
| --- | --- | --- |
| 1 | Linux 预览：固定代码、补丁、配置、主机测试、ARM64 编译 | [构建指南](build.md) 或 [原生平板构建](tablet-build.zh-CN.md)，Image / 预览 DTB / 配套模块 |
| 2 | 独立 BM01 | [u-boot/README.md](../u-boot/README.md)，主机测试、AArch64 ELF、菜单预览 |
| 3 | NixOS 最小 ARM64 根系统 | [build.md](build.md) 中 stage 2 章节、[nixos/default.nix](../nixos/default.nix)，toplevel / 裸 ext4 根盘 |
| 4 | 日用 Linux / 合成板树 / 外部模块 | [local-build.md](local-build.md)、[firmware.md](firmware.md)，正式 Image / 同批 DTB / 早期与后期模块 |
| 5 | 第一阶段 | [stage1/README.md](../stage1/README.md)，匹配的 initramfs 和本地 cmdline；第一阶段只读检查固件槽 |
| 6 | 独立引导、救援、完整桌面组合 | [full-build.zh-CN.md](full-build.zh-CN.md) 列出仍缺的输入、公共构建入口和限制 |
| 7 | 离线启动卷封装 | [tools/volume.py](../tools/volume.py)，普通 64 MiB ext4 文件、四文件摘要与只读回读 |

最小 NixOS 示例不含桌面、账户密码、远程登录和完整硬件服务；并不是首次安装成品。日用 NixOS 需要独立配置系统、合法本地资源和必要的账户初始化。记录实际可访问的系统代，而不是猜测 Nix Store 路径。

## 5. 原厂与本地输入的检查

[完整构建依赖表](full-build.zh-CN.md)和[固件映射](firmware.md)应作为入口。项目提供并维护 Linux 板树源码，不需要为了构建公开预览而提取整份原厂 DTS。原厂 DTB/DTS 仅用于核对硬件接线和固件契约；不能替代已适配 Linux DTB 或 U-Boot 控制 FDT。

日用构建还需要匹配的 GPU、Iris、无线、触控、DSP 固件与板级校准，PCM40 保护基件、指定组合基础 Linux DTB、设备专用 BM01 选择记录、完整桌面配置及系统代配对资料。逐件记录来源、型号/修订、原厂版本、相对运行时路径、大小、SHA-256、用途、许可和核对状态。

缺少必要的组合树、调校参数、引导封装或救援源码时，明确报告哪一步不能完成。不要从其他板型补齐、猜测保护参数、移除验证检查或借用他人的设备专属标识、校准、凭据。私有输入和构建输出保存在仓库之外，不发布到 GitHub。

## 6. 交付和验收

每次构建记录如下内容：

- 项目完整 commit、Linux 与 U-Boot 上游固定 commit、补丁顺序和构建环境。
- Linux effective config、Image、DTB、kernel notes、模块符号及清单；同一 release 字符串不代表产物配对。
- initramfs、cmdline、根盘卷标、所引用 NixOS 系统代及其闭包、外部模块版本。
- 四文件 SHA-256、完整 ext4 文件摘要、格式与容量检查、离线只读回读结果；可选菜单清单不得当成验证机制。
- 对已安装系统，保留当前运行系统代、卷引用的旧系统代和至少一份已验回退件。不要自动清理仍被引用的 Nix Store 路径。

以源码配对、普通文件回读和有针对性的测试作为离线验收。实机验收另行记录设备身份、启动方式、显示、触控、存储、音视频、无线、USB、睡眠恢复等实际测试条件。已实测手动选择 Linux B 和返回 A。DP Alt Mode、USB 10 Gbps 与 B2 救援启动仍缺实机确认。闪光灯保持禁用。以[硬件状态](hardware.md)和目标版本实际回执为准。

## 7. 给用户的最终回执

按以下状态分别报告每个组件：

- **已构建 / 已离线验证**：具体文件、摘要、来源、检查结果。
- **已实机验收**：仅在有同次设备和测试证据时使用。
- **未验证**：尚未执行的测试或没有现场条件的功能。
- **缺少输入**：准确列出缺失文件、版本、用途、阻塞阶段及合法取得方式（已知时）。

如用户只要求离线构建，到此结束，不主动刷写、切换槽、重启或格式化。若要手动安装，先依据[分区说明](boot-layout.zh-CN.md)核对产物及独立恢复路径，并由机主自行决定。仓库不提供通用一键安装流程。
