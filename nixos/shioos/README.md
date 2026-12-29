# ShioOS：ARM64 NixOS stage 2
这份分支保留板级工程与 CI，只增加 ShioOS 的用户空间组件。它不提供可刷镜像、板级引导或固件。

**当前进度见 [M8 平板预览和验收方法](M8.md)**。YLP-W00 的原生 NixOS 候选保留 GNOME 和 GDM，增加 Denial 0.7.6 桌面、触控两个入口，使用 logind。可以在 GNOME 下先做[离线预检](QUICK.md)或只构建候选，不会切换系统代。真机出图与触控已完成首轮验收，剩余项目见 M8。

通用 ARM64 QEMU 在同一根盘、同一 logind 后端上延长采样后通过双帧检查。前 18 次采样全黑，约 128 秒后出现时钟，约 170 秒后出现完整桌面。[M8 证据](m8-evidence.json)区分了通用虚拟机、平板候选和实机。[M7 六轮记录](M7.md)保留当时的构建与观察条件。

## 只读系统接口（M1–M4）
- `shioctl mcp` 是本地 stdio 服务，不监听端口、不新增权限。
- `shioMcp` 与 `shioYlpReadiness` 默认关闭；后一项需要前一项。开启后，硬件探针只读触控、传感器或 USB 的状态。未找到设备时返回 `not-observed`，不是硬件验收通过。
- M4 在上游 [32b89a3](https://github.com/ydog0654/honor-ylp-linux/commit/32b89a3705814aaebb60d6f061794daf8e3a3e02) 的 ARM64 stage-2 文件系统上进行构建与 QEMU 验收。该基线与本分支起点的 `shell.nix` 和三个 NixOS 输入文件一致；没有同步上游内核或修改板级启动件。
- 在普通 Linux 构建机上，有可用的 ARM64 Nix builder 时，执行：
  `nix-build nixos -A rootfs --arg shioMcp true --arg shioYlpReadiness true --no-out-link`。这只构建用户空间，不是平板安装命令。

从仓库根目录运行代码回归测试：

```sh
sh nixos/shioos/tests/run.sh
```

## Denial 预览（M3）
`denial-preview/` 保留早期通用虚拟机配置，不参与 stage 2。它与 M6 声明同名选项，请勿同时导入。Droidloom 暂未集成。

## M6：Denial + MCP 联合构建（实验）

`shioDenial` 默认关闭，可独立启用。使用固定摘要的 Denial v0.7.6 发行包，重设 ARM64 动态链接器和库路径，不执行 Debian 安装脚本。仅注册会话；不开放登录，不把出厂用户加入 seatd 专组。MCP 仍为只读，客户端入口 `/etc/shio/mcp.json`。不包含真机启动链。

早期 QEMU 记录中，普通用户 Wayland 会话、Flutter 初始化和 3 次 MCP 调用成功，默认软件渲染与离屏拷贝各有 **0/8** 帧达到要求。见[历史采样摘要](tests/m6/renderer-comparison.json)。M8 增加了可选的长时间采样，保留原有的尺寸、亮度与颜色门槛。

在仓库根目录执行（使用可构建 ARM64 的 Nix 环境）：

```sh
D="$PWD/nixos/shioos/tests/m6"
nix-instantiate --eval --strict --json "$D/audit-profile.nix"
ROOTFS=$(nix-build nixos -A rootfs --arg shioMcp true --arg shioDenial true --no-out-link)
TOP=$(nix-build nixos -A toplevel --arg shioMcp true --arg shioDenial true --no-out-link)
python3 -B "$D/inspect_image.py" --rootfs "$ROOTFS" --toplevel "$TOP"
```

上述 M6 验收刻意不启用硬件探针。`tests/run.sh` 仅跑 Python 回归，不启动虚拟机。[完整复验步骤](tests/m6/README.md) 使用通用虚拟内核而非 YLP 内核。现有 Linux Actions 仅编译板级内核，不构建这里的用户空间。
