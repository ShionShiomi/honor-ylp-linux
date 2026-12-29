# 荣耀 MagicPad 3 Pro 主线 Linux 适配

[English](../README.md) · [快速开始](getting-started.md#中文快速开始) · [Agent 指南](agent-guide.zh-CN.md) · [项目计划书](plan.zh-CN.md) · [2026-12-29 实机修复记录](ylp-w00-fixes-20261229.zh-CN.md) · [硬件状态](hardware.md) · [启动链与分区](boot-layout.zh-CN.md) · [完整构建依赖](full-build.zh-CN.md) · [贡献指南](../CONTRIBUTING.md#中文) · [更新记录](../CHANGELOG.md)

**YLP-W00 VB · SM8850P · Linux v7.4 · ARM64 · [v0.1.2 源码发布版](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.2)**

本项目为独立社区适配，并非荣耀官方项目。公开仓提供内核补丁、设备树、独立 U-Boot 移植、Pogo 键盘与触控板支持及最小 NixOS 第二阶段示例。

**本仓不提供可直接刷入的镜像。** 实机日用系统采用另外集成的引导封装、组合设备树、第一阶段早期用户态、固件、校准及完整桌面环境。公开基础设备树保留继承的帧缓冲，默认关闭原生显示、PCIe0 和 ADSP。请勿把公开构建产物直接替换实机启动文件。

[日用离线构建](local-build.md)提供内核、组合板树、配套模块、[第一阶段](../stage1/README.md)及四文件封装入口。请先核对[固件来源](firmware.md)和额外板级依赖。

## v0.1.2 更新

在 YLP-W00 集成系统上，WCN7861 默认采用**断联保链待机**。无 WoW 请求时，Wi-Fi 允许断开。固件确认 PDEV 挂起且 MHI 完成 M3 后，保留 PCIe D0 和原生 L1SS，唤醒后重新关联。此路径不主动请求 L2。

[平板实测](hardware.md#v012)确认 PDEV、M3 和同一固件世代恢复，该轮没有 L2 超时。长时整机功耗及实际 L1.2 驻留仍待验证。WoW 需显式选择，驻留诊断默认关闭。清空 WoW 触发器后，可用 `ath12k.pdev_sleep=N` [回退到全停重载](integration.md#wcn7861-sleep)。

[本版补丁](sources.md#v012)同时整合供电与互联、UFS、USB-C、显示与视频队列、音频和输入修复。仅发布源码。[本机构建](tablet-build.zh-CN.md)需区分基础预览与[日用组合](local-build.md)，后者还需同板的私有输入。

## v0.1.1 更新

新增 [Droidloom Codec2 补丁及回归测试](../nixos/media/droidloom/)，修复硬解时 Surface 缓冲不足导致的输出超时。实机播放跨越一次换集，未再观察到原有单核空转。完整 Android 环境需自行提供。v0.1.1 沿用首版内核和引导组件。

[内置扬声器音量曲线](../nixos/media/speaker/)降低前 20% 的增幅。音量从 6% 调到 12% 时，增益变化由 12.04 dB 缩小至 8.41 dB。20% 处的数字增益比旧版低 8.72 dB，50% 及以上保持不变。未调整外接音频设备。

## 平板本地编译

首次使用请按[平板本地构建和增量更新](tablet-build.zh-CN.md)准备源码。之后在平板终端执行下列命令即可复用编译缓存，生成并校验预览 Image、DTB 和模块。按 `PASS full` 后的路径取文件。

```sh
cd "$HOME/honor-ylp-linux" && tools/preview.sh "$HOME/ylp-preview" full
```

## 当前功能概览

### v0.1.0 首版

[发布版源码](sources.md#v010)从 Linux v7.4 顺序应用 96 份补丁，加入 42 份板级文件后，605 项摘要与集成内核一致。公开仓提供日用配置、组合板树、早期模块、第一阶段和离线制卷入口。完整日用系统仍需自行合法准备固件、校准和系统配置。

正式日用卷从 Linux A 进入已选的 NixOS 系统代。64 MiB 整区回读、37 个早期模块和两份音频拓扑均匹配，八项服务正常，Wi-Fi 接口已启动，UFS 未报告故障。

[同板实测](hardware.md#v010)覆盖 mpv 的 DRM PRIME 导入和 Firefox 的 H.264 硬解。Droidloom 换集后观察到一次前台 HEVC Surface 导入，首条视频仍可能软解。[可选播放组件](../nixos/media/iris/)保留软件回退。公开 Firefox 配方保留内置解码器，未包含实测环境的额外过滤器。

早期审计卷拔线挂起约 255 秒后短按唤醒正常，缺少电量端点，无法据此估算待机功耗。机主确认回退后未再提前唤醒，历史唤醒源未定。PCIe L2 超时单独跟踪。后续实测已覆盖手动启动 Linux B 及返回 A。DP、USB 10 Gbps 和 B2 救援启动待实机确认，闪光灯保持禁用。

[GNOME 亮度模块](../nixos/desktop/brightness.nix)默认启用 Medium 内容自适应背光（CABL），可用 `services.ylp-cabl.enable = false;` 关闭。集成系统在 165 Hz、亮度请求 1052/4095 的静态桌面实测整机节电 0.350 W（7.65%），机主未发现画面异常。收益随内容和亮度变化。最小预览系统不加载该桌面模块。

### 2026-12-26 更新

以下记录按当时的集成版本列出，另注明后续审计结果。正式卷的首启范围见 [v0.1.0 实测](hardware.md#v010)。

[BM01 启动管理器](boot-layout.zh-CN.md#bm01-菜单)已在集成版平板上从 Linux A 进入 NixOS 桌面。机主另行确认能唤出菜单、移动选项并用电源键确认。选择 Linux A/B 不切换 Android 槽位。菜单默认项只在本轮启动有效，重启恢复封装预设值。公开仓可[构建 ELF 并预览菜单](../u-boot/README.md#build-and-preview)。Linux B、B2 救援、菜单 Fastboot、Shell 和电源动作仍限离线验证。

**[日用整卷已在同板验收](hardware.md#december-26-daily-build)。** 项目 `73bf9633` 与 Linux `b41cb1985` 从 main 制出的 64 MiB 卷与平板整卷回读逐字节一致，保留原卷和已验收的桌面 `21b65db6`。接线状态下正常挂起 86.743 秒，短按电源键后亮屏，解锁和触控正常。内核与 PCM40 各完成一个周期，原 USB 口重新枚举，UFS MCQ 无故障。未测本版整夜待机。

[补丁与版本](sources.md#board-driver-audit)记录了新增的七组修复。当时含三摄改动的公开源码从 Linux v7.4 重放 94 份补丁，600 项文件与内核 main 一致。[公开构建](build.md#joint-camera-and-audio-checks)可选 `YLP_JOINT=1`，仅做离线验证。以下实测涵盖多次集成构建，所需固件、校准和个人桌面另行配套。

- [三摄](hardware.md#cameras)均通过 RAW10 采集、CPU SoftISP 和 PipeWire 输出。横屏方向与三路 BGGR 色序已修正。主摄报告合焦。GNOME Snapshot 在留用内核的临时视频会话中切换三路并分别拍照，三张横图均可解码，前摄正立且偏紫消失。关闭、重开再退出后资源恢复。[可选相机模块和调校](../nixos/media/camera/)保留估算标记。后续审计内核已启动，各传感器通过 CPU SoftISP 输出 4 帧，关闭后 12 项电源状态均恢复。正常桌面门户、持流休眠和实拍标定待验。
- [三麦](hardware.md#audio)与 DP 音频共卡。采用[可选的 PipeWire 1.6.12 与 UCM 修正](build.md#optional-dp-audio)后，无外屏时普通录音可启用三路 48 kHz 输入和单声道增强输出。主动中断后确认硬件已释放。该次脚本因 `pw-cat` 退出码为 1 而停止。后续审计卷完成两轮录停，每轮获得 65,536 个增强样本，PCM 均关闭。音质和物理同步待验。
- [六扬声器](hardware.md#audio)通过低音量试听及一次插线休眠恢复。集成桌面默认开启 V9，保留原有保护。后续审计卷通过 48 kHz 双声道播放及释放，未单独评价每个扬声器的听感。
- [亮屏与视频](hardware.md#december-26-daily-build)在 165 Hz、亮度 483、CABL Medium 下，USB 供电时整机估算空闲 3.880 W，无声 H.264 硬解不渲染 3.852 W。差值处于波动范围，无法据此量化硬解增量。
- [Droidloom 0.1.0-73](hardware.md#screen-on-power-and-video) 当时的 Codec2 运行进程与安装文件一致。HEVC 8/10 位逐样本对照来自此前的 ByteBuffer 测试。后续 [Surface 实测](hardware.md#v010)仅覆盖一次前台换集，HDR 待验。
- [USB-C DP Alt Mode](hardware.md#displayport-alt-mode)已实现并完成离线检查，外屏协商、画面、双声道音频、USB 共存、热插拔和休眠恢复均待实机验收。

### 2026-12-25 更新

- 日用和专项调试共用一份内核源码。[默认构建](build.md#sleep-diagnostics)保留休眠结果、失败回传和供电保护，关闭详细采样。`YLP_TRACE=stats` 开启统计，`YLP_TRACE=1` 另加逐事件追踪。更换配置时请重新配对模块。
- [触控服务](../nixos/readiness/touch.nix)随显示管理器拉起，保留面板和输入流就绪检查。两次启动对照中，触控上报从 17.46 秒提前至 5.94 秒，早于登录界面的 6.50 秒。
- GNOME Shell 51.1 直接复用二进制包，仅覆盖亮度脚本，处理内屏缺少 EDID 时保存亮度报错的问题。修正服务对会话 `PATH` 的覆盖后，重启实测 GIO 可见应用从 11 个恢复到 31 个，含“设置”。亮度脚本通过保存和重载回放，不同亮度跨重启恢复仍待复核。

### 历次集成系统实测摘要

- NixOS 已能从原生 UFS 启动，MCQ 和挂起恢复有实测。
- 3200×2136 原生双 DSI 显示、120/165 Hz、Wayland 硬件加速。
- 触控、Pogo 键盘与触控板、无线、扬声器、双声道录音和视频硬解。
- USB-C 双角色，NCM 外设模式及 USB Host U 盘 5 Gbps 链路已实测（并非吞吐量）。
- [早期集成版](hardware.md#overnight-standby)拔线 s2idle 唤醒成功，过夜 7 小时 15 分钟掉电 2 个百分点，按约 49 Wh 名义容量估算平均 135 mW。
- 机主确认集成版 Droidloom 实机测试通过。

PCM40 在温度读取被拒后的自然恢复、显示稳定性、睡眠重复性和 USB 兼容性仍待观察。详见[硬件状态与实测证据](hardware.md)。

## 从哪里开始

| 目的 | 阅读 |
| --- | --- |
| 第一次接触项目 | [快速开始](getting-started.md#中文快速开始) |
| 让 Agent 独立接手构建 | [Agent 指南](agent-guide.zh-CN.md) · [English](agent-guide.md) |
| 构建内核及选择 USB、容器、文件系统配置 | [构建步骤](build.md) |
| 理解分区、镜像格式和 Linux 如何被引导 | [启动链与分区](boot-layout.zh-CN.md) |
| 构建 BM01、预览菜单、查阅版本清单 | [U-Boot](../u-boot/README.md) · [清单格式](boot-layout.zh-CN.md#可选版本清单) |
| 板级驱动、设备树与 NixOS 服务 | [集成说明](integration.md) · [补丁与版本](sources.md) |
| 核对历史实验过程 | [中文历史验收记录](history.zh-CN.md) |
| 报告问题或提交补丁 | [贡献指南](../CONTRIBUTING.md#中文) |
| 查看更新 | [更新记录](../CHANGELOG.md) |

## 许可与分发

[许可说明](../LICENSE.md)和[来源记录](../kernel/CREDITS)区分各目录和第三方补丁的授权。仓库不分发未获分发授权的原厂文件、专有校准数据或完整部署镜像。
