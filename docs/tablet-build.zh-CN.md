# 在平板上编译和增量更新 ARM64 内核

[English](tablet-build.md) · [构建选项](build.md) · [完整系统还需要什么](full-build.zh-CN.md)

适用于已能运行 NixOS 的 ARM64 平板。用普通用户打开终端，准备好 Git、Bash 和提供 `nix-shell` 的 Nix。无需连接工作站。以下命令使用公开默认配置，生成 **Image、基础 DTB 和配对模块**。此预览流程不生成 initramfs 或 recovery 卷，不安装模块、不改启动配置、不写分区。使用 [v0.1.2 日用构建流程](local-build.md)时，需另备本地固件、扬声器保护资料和配套的基础设备树。

## 第一次构建

首次拉源码和获取 Nix 依赖需要网络。下面两个目录互相独立，`honor-ylp-linux` 存放公开仓，`ylp-preview` 存放上游源码、自动生成的 Linux 树和编译缓存。工作目录应位于所有 Git 工作树之外，绝对路径用 ASCII 字符，不含空格或冒号。先用 `df -h "$HOME" /nix/store` 检查空间，预留数 GiB 给内核源码和对象，另计 Nix 依赖及更新时的临时副本。

```sh
cd "$HOME" &&
  git clone --branch v0.1.2 https://github.com/ydog0654/honor-ylp-linux.git &&
  git clone --depth 1 --branch v7.4 --no-checkout \
    https://github.com/torvalds/linux.git "$HOME/ylp-preview/upstream"
```

已有公开仓就跳过第一条 clone。已有包含 [固定提交](../kernel/upstream) 的 Linux Git 仓库时，也可把 `upstream` 链接到该仓库。脚本只读取 Git 对象，不改其工作树。运行以下命令一次即可完成准备、检查和链接。

```sh
cd "$HOME/honor-ylp-linux" && tools/preview.sh "$HOME/ylp-preview" full
```

[入口](../tools/preview.sh)自动进入[固定 Nix 环境](../shell.nix)。平板上第一行应显示 `Host aarch64` 和 `Clang aarch64-…`。同一命令在 x86-64 Linux 上执行交叉编译。首次运行会调用 [prepare.sh](../tools/prepare.sh) 重放有序补丁、复制板级源码并校验摘要，随后由 [build.sh](../tools/build.sh) 按 `nproc` 并行构建。若只想检查选定对象和设备树，将 `full` 换为 `check`。两者无需依次执行。

## 找到并校验产物

看到 `PASS full` 后按其打印的路径取文件。以下路径都相对于 `$HOME/ylp-preview/obj/`。

| 文件 | 用途 |
| --- | --- |
| `arch/arm64/boot/Image` | 公开预览内核，内置固件列表为空 |
| `arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00.dtb` | 基础设备树，保留继承的帧缓冲 |
| `modules.order` 与对应的 `.ko` | 同次构建的树内模块。列表里的 `.o` 对应同路径的 `.ko` |
| `relay/ylp-oem.ko`、`relay/crc-itu-t.ko` | Pogo 外部模块及 CRC 依赖 |
| `preview.json`、`.config`、`Module.symvers` | 源码版本、输入摘要、主机架构、最终配置及符号表 |
| `SHA256SUMS` | 以上文件和各模块的相对路径与摘要 |

```sh
(cd "$HOME/ylp-preview/obj" && sha256sum --strict -c SHA256SUMS)
```

成功后会原地更新文件。需要保留某次结果时，先将清单和所列文件按原相对路径另存。不要仅凭相同的 `7.4.0-ylp-preview` 混用两次构建的模块。清单只能验证文件一致性，不能证明实机可启动。

## 下次构建和更新源码

**不拉取更新**时直接重复首次的 `full` 命令。保留 `upstream/`、`linux/` 和 `obj/` 的位置。固定依赖已在 Nix store 时可以离线运行。不要执行 `make clean`，也不用再次运行 `prepare.sh`。

使用已有仓库复现本版时，在干净工作树中执行 `git fetch --tags origin` 和 `git switch --detach v0.1.2`。需要**更新到公开仓最新 main** 时，在干净的 main 工作树执行以下命令。若有本地修改，先在自己的分支提交并处理合并。

```sh
cd "$HOME/honor-ylp-linux" &&
  git switch main &&
  git pull --ff-only origin main &&
  tools/preview.sh "$HOME/ylp-preview" full
```

- 只改文档或配置时沿用现有 Linux 树。工具会核对源码摘要，重新解析配置，复用内容未变的配置和外部模块输入。Kbuild 根据依赖决定重编范围。
- 同一上游版本的补丁、板级文件或准备脚本有变动时，先校验旧树，再在临时目录重放和校验新树。未变文件保留时间戳，继续使用原 `obj/`。旧源码保留在打印的 `previous-…/linux` 路径，确认无需保留后可单独移走。
- [上游提交](../kernel/upstream)改变时另建工作目录，准备含新提交的 `upstream/`。不要跨内核基底、主机架构或配置方案共用对象目录。
- 修改公开源码时编辑仓内补丁、`kernel/series` 或 `board/`，按[贡献指南](../CONTRIBUTING.md#中文)同步维护 `kernel/files.sha256`。不要直接修改生成的 `linux/` 或 `obj/.config`。默认配置在 [kernel/preview.config](../kernel/preview.config)。可选 USB、文件系统等配置用[独立输出目录](build.md#2-run-the-short-checks)。

同一目录同时只运行一个任务。若出现摘要不符，先检查本地改动、固定提交及清单。不要跳过校验。仅 `PASS check`、中断或报错都不能作为完整构建成功的依据，修正后重跑 `full`。
