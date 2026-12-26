# 中文历史验收记录

[当前项目导览](zh-CN.md) · [最新硬件状态与原始验收范围](hardware.md)

以下保留 2026-12-21 至 2026-12-24 的阶段性结果及当时的构建说明。
阶段性限制不等同于最新系统状态，请优先以硬件状态页的最新矩阵为准。

## 拔线挂起与自动唤醒

**2026-12-24，集成版完成一次拔线 RTC 自动唤醒。** 机主拔线后，USB 控制器已在运行时挂起状态保持至少 4.304 秒。随后从 GNOME 菜单挂起一次，屏幕自动亮起后才重新接线。CPU5 从 SS3 成功返回，CPU0 最先从 C4 返回，APSS 实测驻留 64.60 秒。RTC 中断和唤醒计数各增加 1，电源键计数未变。PCIe 根端口也记录了唤醒事件，无法确定唯一来源。

前一版同场景仍黑屏。本轮只在 s2idle 期间给 AP 的 SN0、SH0 和 MC0 保留最低平均带宽，三项均有实机请求记录。后续过夜挂起成功（83% → 81%，7 小时 15 分钟；按约 49 Wh 标称容量估算 135 mW）。电量整数读数存在误差，远端私有请求、实际 CX 和 DDR 驻留及重复唤醒可靠性仍待确认。详见[逐阶段证据](hardware.md#battery-only-resume)。

本次补齐[原生睡眠、RTC、USB 角色、UFS MCQ 及其依赖](sources.md#native-power-management)。早期双 PHY 外设正反插均测到 480 Mbps，后续 Host U 盘以 5000 Mbps 枚举并挂载。[可选桌面配置](../nixos/desktop/)保留标准 systemd 挂起服务和唯一 `freeze` 入口。最小 NixOS 示例默认不启用这些组件。[PCM40 温度与电压采样补丁、睡眠回调及注册补丁](../kernel/pcm40/)单独提供，需要配套的外置声卡实现，不含扬声器保护数据。采样与恢复改动已通过离线测试；后续日用卷已确认新版模块加载和声卡注册，实际播放与采样故障恢复尚待验证。

[0078](../kernel/0078-ylp-driver-interfaces.patch) 将面板扫描区、面板状态和看门狗按键接口从早期诊断中分离。最小系统共用[板级启动配置](../nixos/hardware/ylp-w00.nix)。[触控、USB、串口与无线服务](integration.md#nixos-boundaries)按需导入，需配套的启动件和模块。无线启动脚本由集成方提供。公开预览版仅做离线核对，驱动整合已随日用内核启动。

## 离线复核

本节数据对应旧版 [43a422c](https://github.com/ydog0654/honor-ylp-linux/blob/43a422c0c9fde52a4354965acbe1b8d797cf5d03/README.md)。当前版本请按[构建说明](build.md)或[平板原生构建指南](tablet-build.zh-CN.md)操作。

- 当时的 `prepare.sh` 按[清单](https://github.com/ydog0654/honor-ylp-linux/blob/43a422c0c9fde52a4354965acbe1b8d797cf5d03/kernel/series)重放 78 份补丁，复制板级 DTS，并核对 [471 项文件摘要](https://github.com/ydog0654/honor-ylp-linux/blob/43a422c0c9fde52a4354965acbe1b8d797cf5d03/kernel/files.sha256)。
- `test.sh` 在主机上用临时文件、模拟事件和本地套接字运行 8 个脚本，不连接平板。
- [当时的构建脚本](https://github.com/ydog0654/honor-ylp-linux/blob/43a422c0c9fde52a4354965acbe1b8d797cf5d03/tools/build.sh)列出 68 个内核对象和基础 DTB，另核对双无线、RTC、USB2 双角色、双 PHY 和 MCQ 接线。`full` 继续链接内核、树内模块和 2 个外部 Pogo 模块。

## U-Boot 源码

以下为 12 月 22 日首版移植的记录。12 月 26 日发布的 [BM01](boot-layout.zh-CN.md#bm01-菜单) 已更新选择记录和读卷方式，当前版本只在菜单读取[可选清单](boot-layout.zh-CN.md#可选版本清单)，不校验 recovery 载荷摘要。

[首版构建指南](https://github.com/ydog0654/honor-ylp-linux/blob/935e49638fe079691dc80fa9292a21901caf3cb0/u-boot/README.md)使用单独的 `nix-shell --pure u-boot/shell.nix`。固定上游 `e82ab63c`，重放 5 个补丁，核对 68 个移植文件和一份配置。AArch64 ELF 链接通过，内存模拟覆盖读取成功、分段失败和重试。

首版公开源码保留原有卷和文件摘要核对。当时实机上的开发加载器另有集成差异。首版公开 ELF 未上板，不含控制树、设备选择记录、封装或刷写工具。

## Waydroid 内核选项

[构建说明](build.md#2-run-the-short-checks)中的 `YLP_WAYDROID=1` 启用 Linux 7.4 Rust Binder、BinderFS、PSI、回环设备及容器网络。未包含 Android 镜像，用户态须另行配置。

## Droidloom 内核选项

[ARM64 构建](build.md#droidloom-on-arm64)同时启用 `YLP_WAYDROID=1` 和 `YLP_FILESYSTEMS=1`。Android 配置内建 DMA-BUF System Heap，组合配置检查 Binder、EROFS、网络、图形及媒体缓冲区依赖。机主已确认集成版 Droidloom 实机测试通过。公开仓不包含 Droidloom 用户空间；实际设备权限、GPU/媒体加速覆盖及常驻功耗仍需按使用场景验证。

## 文件系统内核选项

[文件系统选项](build.md#optional-storage-and-network-filesystems)使用 `YLP_FILESYSTEMS=1`，支持 MBR、exFAT、NTFS3、UTF-8、CP936 及常用 Linux 文件系统。接 USB 存储时一起启用 `YLP_USB=otg` 并使用对应设备树。NFS、SMB 模块按同次内核配对，自动挂载由用户空间管理。USB 3.0 U 盘已有一次实机挂载记录；完整文件系统与网络挂载矩阵尚未验证。

## 双 PHY OTG

使用 `YLP_USB=otg` 单独构建双角色配置及双 PHY 树，支持平台 xHCI、USB 存储、UAS 和通用 HID。默认树保持外设模式。后续集成卷已通过 USB 3.0 Host 存储实测（5000 Mbps）；该数值是链路速率而非传输吞吐量。USB 2-only Host、10 Gbps、正反插、切回 NCM 和挂起后的重新枚举仍待补充验收。

## 双路显示验收

[0073–0076](sources.md#display-timing-and-pipe-ownership) 同步两档 C-PHY 与主机时序，限定错误计数区间，细分视频 FIFO 错误，并清除不可见虚拟图层的旧 SSPP 绑定。离线回放中，并行模式丢失从 4 例中的 2 例降至 0 例。下文 12 月 23 日的记录早于这组修改，后续整合实测见 [165 Hz 显示峰值带宽](#165-hz-显示峰值带宽)，正常亮屏时偶发彩条的根因仍待确认。

2026-12-23，机主确认集成版在 3200×2136 下完成 120 → 165 → 120 Hz 切换，启动及桌面观察期间未见彩条。两路均未记录欠载或显示提交超时。[0030–0037 八项补丁](sources.md#display-changes)涵盖多平面取数、ICC 投票、QoS、消隐预取、停扫顺序和错误诊断。165 Hz 桌面阶段约 44 秒，长期稳定性和早期偶发彩条的根因仍待观察。[两档参数与验收范围](hardware.md#dual-dsi-display)。

同次启动稍后在 165 Hz 下，两路接口各记录 13 次欠载。最后一次记录早于当时观察到的系统监视器进程，无法归因于资源曲线页。锁屏转黑时也有彩条反馈。[0038–0049](sources.md#display-changes) 补齐共享 CTL、停扫、IRQ、VBIF、光标提交和帧计数处理。主机及 AArch64 用户态回放验证了构造的错误顺序。特定时序尚未实机验收，彩条根因仍未确认。

## Linux 7.4 正式版集成验收

2026-12-22，集成系统完成启动、正式传感器单元停启重连、双声道录放与一次插线挂起恢复。CPU7 系统态返回 0，APSS 驻留 97.287388 秒。PCIe L2 超时后恢复到 Gen3 ×2。未测拔线唤醒。

Firefox 硬解期间发生过有声停帧，随后同一解码进程恢复，中断重新增长，原因待定位。光感读数为 0 至 8 lux，隔离总线缺少 PolicyKit，桌面连续读取与自动亮度待验。新系统代尚未启动。公开仓只提供[可选光感模块和重连检查](integration.md)，没有平板的个人环境或整机部署配置。

## 第五轮联合验收（v7.4-rc6）

机主于 2026-12-21 确认本批通过。以下结果来自同一台平板的集成系统。公开预览版本身只做了离线验证。

| 项目 | 同轮证据与边界 |
| --- | --- |
| 插线挂起 | Pogo 保持开盖。CPU4 对 `0x0200c354` 返回 0，APSS 驻留 52.247725 秒。静态锁屏自行亮起，触控和 Pogo 首次操作正常。 |
| 存储与无线 | 实际根盘文件 4 次直接读取一致。Wi-Fi 双向各 48 MiB 内容校验一致。PCIe L2 等待仍有超时，恢复后链路为 Gen3 ×2。L1.2 仅确认配置。 |
| 音视频 | 硬解 336 帧与参考一致，H.264 和 HEVC 各编码 24 帧后回读。原 Firefox 播放、拖动和醒后续播正常。录音可听见人声，音量偏小或不清楚。 |
| 后期优化 | 静置、调音量和锁屏转黑前各出现一次单帧花屏。与麦克风音量一起留作后续优化。 |
| 003 拔线唤醒 | 此前有拔线未唤醒记录。第五轮包含[四项相关修复](sources.md#suspend-changes)，没有做拔线挂起。后续集成版已完成拔线短测和过夜唤醒，重复可靠性待验。 |

更多限制见[实机回执](hardware.md)。分发和第三方贡献见[许可说明](../LICENSE.md)与[来源记录](../kernel/CREDITS)。

## 165 Hz 显示峰值带宽

[0079](../kernel/0079-ylp-165-peak.patch) 在精确匹配 165 Hz 且存在取数需求时，将显示共享路径的 IB 下限设为 2500000 kB/s。保留更高请求，不调整 AB、SSPP 分配和时钟策略。

[整合版实机短测](hardware.md#165-hz-peak-bandwidth)中，120/165 Hz 全屏 AB/IB 请求分别为 4066100/1588320 和 5519924/2500000 kB/s。两次切档的双路首次刷新均成功。机主短测及后续日用暂未再观察到花帧，短测采集区间未见欠载或 DSI 错误日志。日志有限频，历史花帧根因和功耗影响仍未确认。公开预览版只做了离线验证。
