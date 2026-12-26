# Offline build with local inputs / 带本地输入的离线构建

[English inventory](full-build.md) · [中文依赖表](full-build.zh-CN.md) · [Firmware / 固件](firmware.md) · [Licensing / 许可](../LICENSE.md)

Start with the [public preview](build.md) if you have no local inputs.
The commands below use the v0.1.0 port of Linux v7.4. The kernel
revision for the December 26 retained volume is older. No command here
installs a system or selects a boot slot. Keep all outputs private.

无同板输入时先按[预览构建](build.md)验证公开代码。下列步骤使用 v0.1.0 发布的
Linux v7.4 适配源码，12 月 26 日早期留用卷的内核版本另列。以下命令只生成普通文件，不接触
平板。所有输出留在仓库外的私有目录。

## 1. Linux

Run from the checkout root. Start a pure shell and set absolute paths
inside it. Use a new, owner-only ASCII work path without spaces.
Prepare the five files in [daily-firmware.sha256](../kernel/daily-firmware.sha256)
under `$WORK/seed/firmware`. The build checks their hashes, the effective
configuration, kernel notes and presence of all five files in Image.
Use a real Linux directory. Kbuild looks for firmware next to it.

从仓库根目录打开下列 shell，进入后再设置绝对路径。WORK 使用只允许本人访问、
不含空格的全新 ASCII 路径。先按上述清单在 `$WORK/seed/firmware` 下准备五件
本地固件。Linux 源目录与 seed 同级，不使用 Linux 源目录软链接。

```sh
nix-shell tools/daily/shell.nix --pure
```

```sh
set -euo pipefail
umask 077
: "${WORK:?}" "${KERNEL_GIT:?}"
tools/prepare.sh "$KERNEL_GIT" "$WORK/linux"
tools/daily/build.sh "$WORK"
(cd "$WORK/daily-obj" && sha256sum --strict --quiet -c SHA256SUMS)
```

The daily configuration uses a relative firmware path. Even with matching
modules, changing the embedded configuration changes Image and notes.
Always use the locally generated pair.

日用配置已采用相对固件路径。即使模块一致，内嵌配置不同也会改变 Image 和
notes，请使用同次构建的两项文件。

## 2. Board and modules / 板树与模块

`BASE_DTB` is the previous integrated **Linux** board tree with SHA-256
`000d922076124a3be4154b477db95f01588e596eedcc6d535c186121ac9f33ce`.
The Audio41 joint source and its idle, bus and VA overlays are missing
from this export. A stock FDT, the U-Boot control FDT and the standalone
preview DTB cannot replace it. The final tree includes landscape camera
orientation, DP and the three microphones. The flash stays disabled.

须另备上述摘要的 Linux 基础树。当前缺少 Audio41 的组合源码及三份覆盖层。
原厂 FDT、引导控制树和预览 DTB 均不能代替。最终板树含横屏三摄、DP、三麦，
闪光灯保持禁用。

Place all 23 [PCM40 inputs](../kernel/pcm40/base.sha256) under
`$WORK/seed/pcm`. These include the protected speaker graph and tuning.
Do not substitute defaults. The [module builder](../tools/daily/modules.sh)
checks the 24 [patched files](../kernel/pcm40/result.sha256), builds
PCM40, Pogo, USB and the volatile Bluetooth identity provider against
the same object tree, then stages the 37 early modules and release.
The provider checks a local signed record at runtime. No record is included.

把同板 PCM40 的 23 个基件放入 `$WORK/seed/pcm`。保留受保护的扬声器图和
调校参数，禁止使用猜测值。脚本核对补丁后的 24 项、四个外置模块与 37 项
早期模块的来源。MACBT 在运行时读取本机签名记录，仓库不含记录。

```sh
: "${BASE_DTB:?}"
python3 -IB tools/daily/compose.py "$WORK/linux" "$BASE_DTB" "$WORK/board.dtb"
tools/daily/modules.sh "$WORK" "$WORK/modules"
mkdir "$WORK/local" "$WORK/payload"
cp -R "$WORK/modules/early/." "$WORK/local/"
cp "$WORK/daily-obj/arch/arm64/boot/Image" "$WORK/daily-obj/notes.bin" "$WORK/local/"
cp "$WORK/local/Image" "$WORK/board.dtb" "$WORK/payload/"
```

## 3. Early userspace and ext4 / 第一阶段与封装

Follow the [stage 1 recipe](../stage1/README.md) with
`LOCAL=$WORK/local`, `OUT=$WORK/payload` and `LINUX=$WORK/linux`.
Add the same local command line to both directories. The recipe lists
the extra firmware, layout, root, service and authorized public key inputs.
For a source-only check use the first command below. For a complete
payload, run the second command in the daily shell after generating
`$OUT/SHA256SUMS`.

按[第一阶段说明](../stage1/README.md)补齐固件、磁盘布局摘要、根系统、
服务模板和公钥等输入，两处使用相同的 cmdline。第一条命令可独立检查源码，
第二条须在上述日用 shell 内、四文件清单生成后执行。

```sh
nix-shell stage1/shell.nix --pure --run 'python3 -IB stage1/build.py --check'
python3 -IB tools/volume.py "$OUT" "$WORK/local.ext4"
```

The packer fixes ext4 metadata, checks the filesystem and reads back all
four files. It does not create the optional BM01 menu manifest. A menu
can report **Version unknown**. Preserve the manifest, the source revision,
the kernel and module checksums, and the matching root generation locally.
A successful build says nothing about booting a particular tablet.

封装器固定 ext4 元数据，检查文件系统并回读四项。未生成 BM01 可选菜单清单，
菜单可显示 **Version unknown**。在本地保存四项摘要、源码版本、模块清单和
根系统代配对。完整桌面、引导封装和独立救援仍有额外依赖，离线通过不代表
新卷已经实机启动。
