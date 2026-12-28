# 完整构建：依赖清单与复现边界

[English](full-build.md) · [公开构建指南](build.md) · [启动链及分区](boot-layout.zh-CN.md) · [板级集成](integration.md)

**仅克隆 v0.1.2 源码无法复现完整日用系统。** 下表列出 YLP-W00 VB 各组件的构建入口和所需本地输入。本仓不提供安装器、成品刷机镜像和原厂私有输入。

## 1. 构建阶段与依赖关系

| 阶段 | 输入 | 输出 | 当前公开状态 |
| --- | --- | --- | --- |
| Linux | [固定上游](../kernel/upstream)、[有序补丁](../kernel/series)、[板级源码](../board/)、[编译环境](../shell.nix) | ARM64 Image、预览 DTB、配对模块 | 可独立复现，[构建指南](build.md) |
| BM01 | [固定 U-Boot 上游](../u-boot/upstream)、补丁、板级源码和 defconfig | AArch64 ELF、菜单预览 | 可独立复现，[构建指南](../u-boot/README.md) |
| NixOS | [最小 ARM64 stage 2 示例](../nixos/default.nix)、可选板级及媒体组件 | 最小系统闭包、ext4 根盘 | 有合适 ARM64 构建器时可构建；不是完整桌面 |
| 日用板级组合 | 正式配置、Linux 组合 DT、匹配固件与校准、板级元数据 | 正式 Image、DTB 和同批模块 | [日用构建](local-build.md)需本地 Linux 基础树、PCM40 基件和[固件](firmware.md) |
| 第一阶段 | 完整 stage 1 源码、同批模块、本地固件、切根与启动参数配对 | gzip CPIO initramfs | [已提供只读 A 槽入口](../stage1/README.md)，需配套本地输入 |
| 引导集成 | BM01 ELF、ARMd 封装、U-Boot 控制 FDT 与设备选择记录；独立救援源码 | 引导与救援封装 | 完整封装与救援构建入口尚未公开 |
| 日用桌面 | 完整 NixOS 主机配置、UCM、可选媒体服务、本地数据和系统代 | 集成根盘闭包 | 已公开[媒体组件](../nixos/media/)及 [Iris 播放配方](../nixos/media/iris/)，完整桌面组合仍需本地提供 |
| 启动卷封装 | 配对 Image、Linux DTB、initramfs、cmdline 和对应系统代 | 四文件 ext4 卷 | [封装器](../tools/volume.py)核对本地摘要，不含菜单清单 |

先按各自指南独立构建 Linux、BM01 与最小 NixOS。预览 DTB 或选配配置不等同于实机已验的组合配置。仅编译出内核不代表完整系统已经可以部署。

## 2. 是否需要原厂 DTS 与固件

实机集成使用同板 MagicOS SP4 资料作为参考和兼容输入。应匹配设备型号、硬件修订、固件版本及本次构建，不得仅因文件名相似就从其他设备替代。

原厂设备树与我们维护的设备树要区分：

- 本仓 [board/](../board/) 的 Linux DTS/DTSI 是项目维护的源码；不需要先提取整份原厂 DTS 才能构建公开预览。
- 原厂 DTB/DTS、运行时 FDT 记录是核对接线、资源与固件契约的参考证据，不可直接替代 Linux 或 U-Boot 设备树。
- U-Boot 控制 FDT、运行时固件内存交接数据与 Linux DTB 的用途不同；完整的设备专用控制树与交接输入组合尚未公开复现入口。

以下清单列出日用实测构建中的**运行时固件查找名称或文件族**，不代表原始提取位置及工具已经全部公开。

| 功能 | 本地输入／运行时名称 | 来源与放置阶段 |
| --- | --- | --- |
| Adreno 840 | `qcom/gen80200_aqe.fw`、`qcom/gen80200_gmu.bin`、`qcom/gen80200_sqe.fw`、`qcom/kaanapali/gen80200_zap.mbn` | 已验 SP4 的 vendor 文件系统中 `/firmware/` 下同 basename 文件；集成版内建于 Image，保持正常固件认证路径。 |
| Iris 硬解 | `qcom/kaanapali/ylp-w00/vpu40_2v.mbn` | 已验 SP4 的 vendor 文件系统 `/firmware/vpu40_2v.mbn`；集成版内建于 Image。 |
| Wi-Fi | `ath12k/WCN7861/hw2.0/`，含 amss20、辅助/PHY 代码、trace config、regdb 与配套 board data | 匹配 WCN7861 固件及板级输入，进入本地早期固件包；详见[SP4 文件映射](firmware.md)。 |
| 蓝牙 | `qca/brhbtfw20.*`、板级 NVM、PERI 固件/NVM、Peach 固件 | 同板射频输入，进入本地早期固件包；需[W00 射频调整件](firmware.md)。 |
| 触摸 | `ilitek/ylp-w00-t174bj320-b2.ili`、`ilitek/ylp-w00-t174bj320.cal` | 匹配屏幕的固件与板级调校，进入本地早期固件包；已核对[SP4 HAL 提取区间](firmware.md)。 |
| 音频、传感器 | `qcom/kaanapali/ylp/adsp.mdt` 及匹配分段、`adsp_dtb.mdt` 及分段、板级拓扑与 UCM | 配套 DSP 固件和板级资源，使用正常认证加载；已公开拓扑/滤镜源码不等同于完整受保护的音频数据与集成 UCM。 |
| 射频监管数据库 | `regulatory.db`、匹配的 `regulatory.db.p7s` | 配套签名数据库，必须配对。 |
| 本地设备配置 | 设备专属数据、NixOS 本机配置、账户初始化 | 本地提供，不复制他人设备标识、MAC、校准、凭据或 provisioning 记录。 |

文件名不代表拥有再分发许可。可依法从独立固件发行源获取的文件需遵守各自许可，否则在 Git 和公开 Release 之外本地准备。公开预览的内建 firmware list 为空；仅打开 Kconfig 驱动不会生成所需固件或完整日用配置。

从本人有权使用的匹配固件来源获取本地普通文件，建立本地输入清单：

```text
功能 | 原厂版本 | 来源归档/路径 | 相对运行时名称 |
长度 | SHA-256 | 放置阶段 (Image/initramfs/root) |
所需功能 | 许可和来源 | 核对状态
```

逐项记录实际文件摘要，并与同版本独立确认的参考值核对。摘要只能证明内容身份，不证明许可或硬件兼容。缺原始路径或参考时标为未解决，不猜测路径、不用其他板文件凑齐。原厂私有二进制和设备专属数据不上传 GitHub。

## 3. 完整系统的复现条件

正式声明可从公开源码构建完整系统之前，应在新的干净 checkout 中，仅使用公开代码、固定依赖及用户自行合法准备的输入完成：

1. 正式组合设备树、日用配置、stage 1、BM01 封装、救援及桌面组合都有固定版本的公开构建入口。
2. 所有必要的本地输入都有来源用途、适用版本、目标相对路径、格式和独立校验依据。不再依赖维护者的私有绝对路径、旧构建目录或上一份封存卷。
3. Linux Image、DTB、initramfs、模块和根盘系统代配对，输出清单包含对应源码提交及摘要，满足[分区格式和容量限制](boot-layout.zh-CN.md)。
4. 在普通离线文件上核对整个输出。确认 recovery 引用的 NixOS 系统代实际存在，备用卷相关系统代不会因垃圾回收失效；单独看到内核、镜像或摘要并不代表能正常启动。
5. 实机部署与硬件验收另行处理，明确设备范围及实际结果，不把离线回放写成实机通过。本页不提供刷写操作。

v0.1.2 是源码发布版。公开预览是独立的构建目标，完整复现日用安装仍需满足上述条件。详见[许可说明](../LICENSE.md)、[硬件验收](hardware.md)。
