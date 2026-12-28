# Offline build with local inputs / 带本地输入的离线构建

[English inventory](full-build.md) · [中文依赖表](full-build.zh-CN.md) · [Firmware / 固件](firmware.md) · [Licensing / 许可](../LICENSE.md)

Start with the [public preview](build.md) if you have no local inputs.
The commands below use the v0.1.2 port of Linux v7.4. The kernel
revision for the December 26 retained volume is older. No command here
installs a system or selects a boot slot. Keep all outputs private.

无同板输入时先按[预览构建](build.md)验证公开代码。下列步骤使用 v0.1.2 发布的
Linux v7.4 适配源码，12 月 26 日早期留用卷的内核版本另列。以下命令只生成普通文件，不接触
平板。所有输出留在仓库外的私有目录。

## 1. Linux

Use a clean `v0.1.2` checkout. The release pairs the updated
[series](../kernel/series) and [Peach fragment](../board/honor-ylp-w00-peach.dtsi)
with the PCM40 changes and [Pogo client](../pogo/auto.py). Rebuild the
matching early and second-stage modules and regenerate the stage 1 sums.
A matching release string alone does not establish module identity.

请使用干净的 `v0.1.2` 工作树。内核补丁、Peach 板树、PCM40 和 Pogo 服务
按本版配对，重新生成早期模块、第二阶段模块和第一阶段清单。即使内核
版本字符串相同，也要核对实际模块摘要。

Run from the checkout root. For offline use, cache the pinned Nixpkgs
and tool dependencies in advance. In the host shell, set and export
`WORK` and `KERNEL_GIT` as absolute paths. Use a new, owner-only ASCII
work directory without spaces outside any Git checkout. The local Linux
Git repository must contain [the pinned commit](../kernel/upstream).
Prepare the five files in [daily-firmware.sha256](../kernel/daily-firmware.sha256)
under `$WORK/seed/firmware`. The build checks their hashes, the effective
configuration, kernel notes and presence of all five files in Image.
Use a real Linux directory. Kbuild looks for firmware next to it.

离线使用前缓存固定版本的 Nixpkgs 与构建依赖。在仓库根目录的主机 shell 中
设置并导出 `WORK` 和 `KERNEL_GIT` 的绝对路径。前者为所有 Git 工作树外、
仅本人可访问且不含空格的全新 ASCII 目录，后者为含[固定提交](../kernel/upstream)
的本地 Linux Git 仓库。先按上述清单在 `$WORK/seed/firmware` 下准备五件
本地固件。Linux 源目录与 seed 同级，不使用 Linux 源目录软链接。

```sh
nix-shell tools/daily/shell.nix --pure --keep WORK --keep KERNEL_GIT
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

The [composer](../tools/daily/compose.py) verifies the previous joint
tree, then reads `t-power-on-us` from the compiled dual-radio source
and copies that one cell to RC0. The final SHA-256 must be
`66e3ab4a6f98f54722e300f7fa0888316b9abb74eb64e77bfee2513b5634fc60`.
See [sleep selection and fallback](integration.md#wcn7861-sleep).

组合脚本校验原三摄、DP、三麦组合后，从编译后的双无线板树读取
`t-power-on-us` 并仅将此属性写入输出文件的 RC0 节点。核对最终摘要
及 80 µs 取值。默认断联保链，显式全停和可选 WoW 见[待机选择](integration.md#wcn7861-sleep)。

`BASE_DTB` is the previous integrated **Linux** board tree with SHA-256
`000d922076124a3be4154b477db95f01588e596eedcc6d535c186121ac9f33ce`.
Set `BASE_DTB` to its absolute path **inside the daily shell**.
The Audio41 joint source and its idle, bus and VA overlays are missing
from this export. A stock FDT, the U-Boot control FDT and the standalone
preview DTB cannot replace it. The final tree includes landscape camera
orientation, DP and the three microphones. The flash stays disabled.

须另备上述摘要的 Linux 基础树，在日用 shell 内设置 `BASE_DTB` 绝对路径。
当前缺少 Audio41 的组合源码及三份覆盖层。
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
test "$(fdtget -tu "$WORK/board.dtb" /soc@0/pcie@1c00000/pcie@0 t-power-on-us)" = 80
tools/daily/modules.sh "$WORK" "$WORK/modules"
mkdir "$WORK/local" "$WORK/payload"
cp -R "$WORK/modules/early/." "$WORK/local/"
cp "$WORK/daily-obj/arch/arm64/boot/Image" "$WORK/daily-obj/notes.bin" "$WORK/local/"
cp "$WORK/local/Image" "$WORK/board.dtb" "$WORK/payload/"
```

## 3. Early userspace and ext4 / 第一阶段与封装

Leave the daily shell. Run the next commands from the host shell at the
checkout root. The source check works independently of the local inputs.

先退出日用 shell。以下命令均从仓库根目录的主机 shell 发起。源码自查可单独执行。

```sh
nix-shell stage1/shell.nix --pure --run 'python3 -IB stage1/build.py --check'
```

For the full build, set the paths below, then follow the [stage 1 recipe](../stage1/README.md).
Supply the local command line as `$LOCAL/cmdline` and copy it to
`$OUT/cmdline` before making the four-file manifest. Keep the stage 1
inputs and the four-file payload in separate directories.

完整构建先设置下列路径，再按[第一阶段说明](../stage1/README.md)补齐本地输入。
将启动参数写入 `$LOCAL/cmdline`，生成四文件清单前将它复制到 `$OUT/cmdline`。
第一阶段输入与封装目录分开存放。

```sh
export LOCAL="$WORK/local" OUT="$WORK/payload" LINUX="$WORK/linux"
```

After the recipe creates `$OUT/SHA256SUMS`, build the volume.
第一阶段生成四文件清单后再封装。

```sh
nix-shell tools/daily/shell.nix --pure --keep OUT --keep WORK --run \
  'python3 -IB tools/volume.py "$OUT" "$WORK/local.ext4"'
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
