# 荣耀 MagicPad 3 Pro 主线 Linux 适配

[English](../README.md) · [快速开始](getting-started.md#中文快速开始) · [硬件状态](hardware.md) · [启动链与分区](boot-layout.zh-CN.md) · [贡献指南](../CONTRIBUTING.md#中文) · [更新记录](../CHANGELOG.md)

**YLP-W00 VB · SM8850P · Linux v7.4 · ARM64 · 源码预览**

本项目为独立社区适配，并非荣耀官方项目。公开仓提供内核补丁、设备树、独立 U-Boot 移植、Pogo 键盘与触控板支持及最小 NixOS 第二阶段示例。

**本仓不提供可直接刷入的镜像。** 实机日用系统采用另外集成的引导封装、组合设备树、第一阶段早期用户态、固件、校准及完整桌面环境。公开基础设备树保留继承的帧缓冲，默认关闭原生显示、PCIe0 和 ADSP。请勿把公开构建产物直接替换实机启动文件。

## 当前功能概览

[GNOME 亮度模块](../nixos/desktop/brightness.nix)默认启用 Medium 内容自适应背光（CABL），可用 `services.ylp-cabl.enable = false;` 关闭。集成系统在 165 Hz、亮度请求 1052/4095 的静态桌面实测整机节电 0.350 W（7.65%），机主未发现画面异常。收益随内容和亮度变化。最小预览系统不加载该桌面模块。

### 2026-12-26 更新

[BM01 启动管理器](boot-layout.zh-CN.md#bm01-菜单)已在集成版平板上从 Linux A 进入 NixOS 桌面。机主另行确认能唤出菜单、移动选项并用电源键确认。选择 Linux A/B 不切换 Android 槽位。菜单默认项只在本轮启动有效，重启恢复封装预设值。公开仓可[构建 ELF 并预览菜单](../u-boot/README.md#build-and-preview)。Linux B、B2 救援、菜单 Fastboot、Shell 和电源动作仍限离线验证。

**本次联合构建只做了离线检查，尚未试启。** [联合内核与项目提交](sources.md)配对制卷，开发线和 main 的 64 MiB 卷逐字节一致，四项载荷与模拟队列通过。[公开构建](build.md#joint-camera-and-audio-checks)可选 `YLP_JOINT=1`，另提供[媒体组件源码](../nixos/media/)。 下列实测来自同一台平板上的不同专项版本。集成桌面用到的固件、校准和完整用户配置不随源码分发。

- [三摄](hardware.md#cameras)均通过 RAW10 采集、CPU SoftISP 和 PipeWire 输出。主摄完成对比度自动对焦扫描，GNOME Snapshot 以前摄预览。未保存照片，软件 ISP 仍用未校准配置，闪光灯禁用。
- [三麦](hardware.md#audio)此前在平板上手动完成 48 kHz 三路录音及弱声增益对照。新版集成桌面在应用录制内置麦克风时自动开启三麦降噪和增益，输出单声道。最后一个录音流暂停或关闭后停止处理，空闲 250 毫秒后挂起采集。主机已用合成音源验证自动启停，平板应用选路、硬件释放和语音质量仍待实测。公开仓提供[可选模块和验证入口](build.md#automatic-microphone-processing)，手动工具保留供诊断。物理同步与阵列几何未验证。
- [六扬声器](hardware.md#audio)通过低音量试听及一次插线休眠恢复。集成桌面默认开启 V9，保留原有保护。默认开启后的首次实体输出仍待核验。
- [亮屏与视频](hardware.md#screen-on-power-and-video)保留 165 Hz、CABL Medium 和原休眠策略。三段静态测量不足以证明净节电。Droidloom 0.1.0-73 临时 Codec2 修复通过 HEVC 8/10 位 ByteBuffer 逐样本比对，验收后恢复原服务。Surface 和 HDR 待验。
- [USB-C DP Alt Mode](hardware.md#displayport-alt-mode)已实现并完成离线检查，外屏协商、画面、双声道音频、USB 共存、热插拔和休眠恢复均待实机验收。

### 2026-12-25 更新

- 日用和专项调试共用一份内核源码。[默认构建](build.md#sleep-diagnostics)保留休眠结果、失败回传和供电保护，关闭详细采样。`YLP_TRACE=stats` 开启统计，`YLP_TRACE=1` 另加逐事件追踪。更换配置时请重新配对模块。
- [触控服务](../nixos/readiness/touch.nix)随显示管理器拉起，保留面板和输入流就绪检查。两次启动对照中，触控上报从 17.46 秒提前至 5.94 秒，早于登录界面的 6.50 秒。
- GNOME Shell 51.1 直接复用二进制包，仅覆盖亮度脚本，处理内屏缺少 EDID 时保存亮度报错的问题。修正服务对会话 `PATH` 的覆盖后，重启实测 GIO 可见应用从 11 个恢复到 31 个，含“设置”。亮度脚本通过保存和重载回放，不同亮度跨重启恢复仍待复核。

以下为同一台 YLP-W00 VB 集成系统的历次实机结果：

- NixOS 已能从原生 UFS 启动，MCQ 和挂起恢复有实测。
- 3200×2136 原生双 DSI 显示、120/165 Hz、Wayland 硬件加速。
- 触控、Pogo 键盘与触控板、无线、扬声器、双声道录音和视频硬解。
- USB-C 双角色，NCM 外设模式及 USB Host U 盘 5 Gbps 链路已实测（并非吞吐量）。
- 拔线 s2idle 唤醒成功，过夜 7 小时 15 分钟掉电 2 个百分点，按约 49 Wh 名义容量估算平均 135 mW。
- 机主确认集成版 Droidloom 实机测试通过。

PCM40 在温度读取被拒后的自然恢复、显示稳定性、睡眠重复性和 USB 兼容性仍待观察。详见[硬件状态与实测证据](hardware.md)。

## 从哪里开始

| 目的 | 阅读 |
| --- | --- |
| 第一次接触项目 | [快速开始](getting-started.md#中文快速开始) |
| 构建内核及选择 USB、容器、文件系统配置 | [构建步骤](build.md) |
| 理解分区、镜像格式和 Linux 如何被引导 | [启动链与分区](boot-layout.zh-CN.md) |
| 构建 BM01、预览菜单、查阅版本清单 | [U-Boot](../u-boot/README.md) · [清单格式](boot-layout.zh-CN.md#可选版本清单) |
| 板级驱动、设备树与 NixOS 服务 | [集成说明](integration.md) · [补丁与版本](sources.md) |
| 核对历史实验过程 | [中文历史验收记录](history.zh-CN.md) |
| 报告问题或提交补丁 | [贡献指南](../CONTRIBUTING.md#中文) |
| 查看更新 | [更新记录](../CHANGELOG.md) |

## 许可与分发

[许可说明](../LICENSE.md)和[来源记录](../kernel/CREDITS)区分各目录和第三方补丁的授权。仓库不分发未获分发授权的原厂文件、专有校准数据或完整部署镜像。
