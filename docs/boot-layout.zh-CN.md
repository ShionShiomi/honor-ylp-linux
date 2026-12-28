# 启动链、分区与镜像格式

[English](boot-layout.md) · [项目导览](zh-CN.md) · [构建](build.md) · [U-Boot 源码](../u-boot/README.md)

[v0.1.0 集成系统](hardware.md#v010)已在 YLP-W00 VB（SM8850P）上从 Linux A 启动，64 MiB 整卷回读与日用构建一致。[公开 BM01 构建](../u-boot/README.md)生成供离线检查的 U-Boot ELF。实机使用另行封装的引导器，含板级控制树和选择记录。本仓不分发该封装、[第一阶段](../stage1/README.md)成品、私有固件与校准数据、救援镜像或桌面闭包。

## 正常启动链

```text
原厂固件（ABL → EFISP，保留 Gunyah）
  -> boot_a：ARMd + U-Boot 启动管理器 BM01，在 ARM64 EL1 Guest 中执行
  -> recovery_a（默认）或 recovery_b：从 UFS 读取一个 ext4 启动卷
     /Image                 ARM64 Linux 内核
     /board.dtb             配套的 Linux 板级设备树
     /initramfs.cpio.gz     配套的外置第一阶段早期用户态
     /cmdline               Linux 命令行及固定的 NixOS 系统路径
  -> Linux：自行接管 UFS，先在 RAM 中运行 initramfs
  -> userdata：卷标 YLP-ROOTFS 的持久 ext4 根盘
     switch_root 到选定的 NixOS 系统代 → systemd → 桌面
```

选 A 时四个文件全部来自 `recovery_a`，选 B 时全部来自 `recovery_b`。只要已有配套的模块和 NixOS 系统代，换核就能保留引导器和根文件系统。U-Boot 使用自己的控制树，另将选定卷的 Linux DTB 与固件当次内存信息合成，释放 UFS 后直接交给 Linux，不使用 kexec 或 GRUB。

## BM01 菜单

BM01 在 3200 × 2136 屏幕上显示黑底 YLP 标志，识别存储后倒计时三秒。倒计时消失后，Linux 接管显示并保留静态标志。实测系统没有额外的 Linux 开机动画程序。

倒计时内按音量键唤出菜单，松开后再按音量键移动，短按并松开电源键确认。音量下可循环所有选项。音量上依赖固件留下的引脚配置。此阶段未启用触控或键盘。

| 菜单项 | 作用 |
| --- | --- |
| Linux A / Linux B | 仅本次从 `recovery_a` 或 `recovery_b` 启动，Android 固件活动槽保持不变。 |
| Default kernel | 选 A 或 B 更新内存中的 `DEFAULT` 标记并重新倒计时。再选一次 **Default kernel** 可取消设置。重启后恢复封装预设值，本次封装选 A。 |
| Fastboot | 请求原 ABL/EFISP 的 bootloader Fastboot。BM01 自身不开启 USB Fastboot 服务。 |
| Rescue | 从 `boot_b` 加载独立 RAM 救援系统，无需切换固件槽。 |
| U-Boot Shell | 用实体键执行本机只读命令。`a` 和 `b` 显示卷信息，`exit` 返回菜单。 |
| Reboot / Power off | 释放存储资源后请求重启或关机。 |

Fastboot、Rescue、Reboot 和 Power off 都要再次按电源键确认，音量键可取消。卷缺失或文件加载失败时，菜单选中另一个 Linux 选项，可手选该卷、Rescue 或 Fastboot。BM01 不自动重试或计数回滚。GPT 数据异常、UFS 传输故障锁存或资源释放失败时，引导器可能停止。应保留硬件长按复位和手动进入 A 槽 bootloader Fastboot 的路径。

**实机范围。** 默认 A 已进入 NixOS 桌面并通过 SSH 回读。机主另行确认菜单唤出、选项移动和电源键确认正常。Android A 槽成功位保持置位，GPT 数据不变。BM01 不写成功位。同板历史上通过 Fastboot 写入 `boot_a` 曾清除此位。本轮实测的 Fastboot 返回由 Linux 发起。菜单里的 Fastboot 和电源动作、本机 Shell 和 B2 救援启动仅有离线验证。后续[平板实测](hardware.md#v012)已覆盖手动选择 Linux B 及返回 A。公开 ELF 未单独上机试启。

<a id="切根后的启动确认"></a>

## 槽位检查与根系统选择

BM01 只读选卷，不提前标记成功、不扣次、不自动切槽。换内核时保留固件原有成功位。集成系统按 recovery 分区和整卷摘要另记首次验收，Linux 不读取或校验 `boot_a`、`boot_b` 的镜像内容。

v0.1.0 的[第一阶段](../stage1/fs18)在挂载根盘前调用[槽位检查程序](../stage1/slot.c)，使用 `s2-readonly` 模式。固件 A 槽必须已标记成功，检查程序没有 GPT 写入路径。菜单中的 Linux A/B 只选择内核卷，和固件槽检查彼此独立。

命令行的 `init=` 指向固定的 NixOS 系统。第一阶段还会检查根盘上的可选文件 `/nix/var/nix/profiles/ylp-stage2.current`，有效时可选用另一系统代，交接给所选系统的 `init` 前会再次核对。系统正常运行时根盘可写。

早期集成版本曾在切根后用独立的 systemd 服务复核。两次实测 A 槽均已成功，对待确认 A 槽补写成功位的分支仅做过离线回放。公开第一阶段不执行这项写入。

## 五个目标分区

沿用现有 GPT 分区。不同设备的块设备编号、GUID 和容量可能不同，需按实际分区名称与容量核对。

| 分区 | 格式与容量 | 在集成系统中的作用 |
| --- | --- | --- |
| `boot_a` | Android boot image v4，96 MiB | ARMd 与 BM01。封装记录两个内核分区和救援分区的 GUID 以及默认 Linux 选项。 |
| `boot_b` | Android boot image v4，96 MiB | 独立 B2 救援内核，内建 initramfs。整区回读与 B2 一致。历史 B1 已进入 RAM 根并取得 SSH，确切取件槽未确认。 |
| `recovery_a` | 裸 ext4，64 MiB | 已实测的主用 Linux 卷。BM01 要求文件系统状态干净、4 KiB 块、无日志。 |
| `recovery_b` | 64 MiB | 可选的独立 Linux B 卷，采用相同 ext4 布局，已做主机回放。原厂 Android Recovery 内容无法直接充当 Linux 卷。 |
| `userdata` | 裸 ext4，卷标 `YLP-ROOTFS`，容量依存储版本 | 持久 NixOS 根文件系统、Nix Store、系统代和个人数据。BM01 不读写此分区。从原 Android 格式迁移会清除旧内容。 |

保留 ABL、EFISP、Gunyah、GPT 和其他分区。离机备份必要数据，保留同板已验证的恢复路径。本仓不提供解锁、修改校验策略、分区迁移或刷写工具。

## 可选版本清单

仅菜单读取每个 Linux 卷的 `/ylp.manifest`，显示内核版本、提交号前 12 位及 UTC 构建时间。清单缺失或格式错误时显示 **Version unknown**，该卷仍可选。正常倒计时启动跳过清单。

清单最多 768 个 ASCII 字节。按下方固定顺序写九行，每行包括最后一行均以 LF 结束。尖括号中的内容是占位符。

```text
YLP-MANIFEST-1
release=<kernel release>
built=<YYYY-MM-DDTHH:MM:SSZ>
commit=<40 hex digits>
system=<SHA-256 of the userspace pairing record>
Image=<SHA-256>
board.dtb=<SHA-256>
initramfs.cpio.gz=<SHA-256>
cmdline=<SHA-256>
```

提交号与摘要使用小写十六进制，每份 SHA-256 摘要占 64 个字符。`release` 为 1～64 个字符，数字开头，可用英文字母、数字及 `._+-`。`system` 记录用户态配对文件的摘要。最后四项按文件原始字节计算，含 `cmdline` 可能携带的末尾 LF。BM01 检查文件系统布局、长度、头格式与内存边界，不计算 recovery 整区或文件摘要，也不绑定内核版本或文件系统 UUID。制卷时需另行核实来源与系统配对。

## 各个文件是什么

| 文件 | 格式 / 内容 | 对应位置 |
| --- | --- | --- |
| 公开构建的 `u-boot` ELF | AArch64 引导器可执行文件 | 是后续板级封装的输入，不能直接作为 boot_a 镜像。 |
| 实机集成引导器的 `boot.img` | 包含匹配 ARMd 与 U-Boot 的 Android v4 封装 | 配对的 `boot_a`，本仓不提供成品。 |
| `arch/arm64/boot/Image` | 裸 ARM64 Linux 内核 | 所选 Linux 启动卷中的 `/Image`。 |
| Linux 板级 DTB | 生效的内核设备树 | 启动卷中的 `/board.dtb`。公开基础 DTB 与 U-Boot 控制树各有其他用途。 |
| `initramfs.cpio.gz` | gzip 压缩的 CPIO，第一阶段 PID 1、模块、固件及切根逻辑 | 启动卷中的 `/initramfs.cpio.gz`。 |
| `cmdline` | 单行启动参数，含固定的 NixOS 系统路径 | 启动卷中的 `/cmdline`。参数须与实际设备匹配。 |
| `recovery_a.ext4` | 完整裸 ext4 卷，内部无新分区表 | 可用[本地封装器](../tools/volume.py)生成，本仓不分发镜像。 |
| `rootfs.ext4` | 裸 ext4 根盘，包含配套系统闭包 | `userdata`。公开最小 stage 2 示例不含桌面。 |

2026-12-24 实测的 64 MiB 日用卷中，Image 为 24.78 MiB，initramfs.cpio.gz 为 31.54 MiB，board.dtb 为 0.13 MiB，cmdline 为 312 字节。
BM01 允许 Image 和 initramfs 各至多 32 MiB，DTB 至多 256 KiB，单行命令文本 1～1535 字节，末尾可额外带一个 LF。[第一阶段构建器](../stage1/build.py)要求末尾恰有一个 LF，含该 LF 的总长度小于 1024 字节。所有文件与 ext4 元数据合计必须放进 64 MiB。即使内核版本字符串相同，也要核对内核、配置、DTB、initramfs、模块与系统代的配对。

## 公开仓实际上能构建什么

参见[完整系统构建阶段与本地依赖清单](full-build.zh-CN.md)。

- [预览构建](build.md)和[平板原生 ARM64 构建](tablet-build.zh-CN.md)生成 Image、模块和预览 DTB，默认不构建第一阶段。
- [带本地输入的构建](local-build.md)覆盖日用内核、板树合成、模块、[第一阶段](../stage1/README.md)和 64 MiB ext4 文件。需另备匹配的基础 DTB、固件、PCM40 输入和已安装系统的配对记录。封装器读取卷外的 `SHA256SUMS`，卷内只写四个启动文件，菜单可显示 **Version unknown**。
- [U-Boot 源码构建](../u-boot/README.md)生成 BM01 ELF，实机需另行集成并封装 ARMd。
- 有合适的构建环境时，[NixOS 最小示例](../nixos/)可生成 ARM64 最小 stage 2 闭包及 ext4 根镜像，不包含完整日用桌面、凭据或第一阶段引导。
- 完整实机集成仍需要适配的引导封装、本地合法取得的固件、板级输入、配对配置和救援准备。本仓不分发原厂私有二进制或镜像，见[许可说明](../LICENSE.md)。

可在主机上只读检查自己生成的普通文件，例如 file、e2fsck -fn、只读 debugfs（均对离线文件，不在挂载中的实机根盘操作），并核对同一批构建产物的 SHA-256。
切勿看到文件名带 Image、boot.img 或 ext4 就直接刷入设备。
