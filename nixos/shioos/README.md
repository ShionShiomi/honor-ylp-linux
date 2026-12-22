# ShioOS：ARM64 NixOS stage 2
这份分支保留板级工程与 CI，只增加 ShioOS 的用户空间组件。它不提供可刷镜像、板级引导或固件。

**当前进度：[M7 六轮 ARM64 QEMU 图形诊断](M7.md)**。已定位到绘图缓冲区绑定之后、画面提交之前；桌面双帧验收仍未通过。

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

**已知问题：虚拟屏幕仍是黑屏。** dot 提供的 QEMU 记录显示，普通用户 Wayland 会话、Flutter 初始化和 3 次 MCP 调用成功，但默认软件渲染与离屏拷贝分别 **0/8** 帧可见。见[采样摘要](tests/m6/renderer-comparison.json)。没有判定故障组件，也未验证平板图形、触控或 GPU 加速。

在仓库根目录执行（使用可构建 ARM64 的 Nix 环境）：

```sh
D="$PWD/nixos/shioos/tests/m6"
nix-instantiate --eval --strict --json "$D/audit-profile.nix"
ROOTFS=$(nix-build nixos -A rootfs --arg shioMcp true --arg shioDenial true --no-out-link)
TOP=$(nix-build nixos -A toplevel --arg shioMcp true --arg shioDenial true --no-out-link)
python3 -B "$D/inspect_image.py" --rootfs "$ROOTFS" --toplevel "$TOP"
```

上述 M6 验收刻意不启用硬件探针。`tests/run.sh` 仅跑 Python 回归，不启动虚拟机。[完整复验步骤](tests/m6/README.md) 使用通用虚拟内核而非 YLP 内核。现有 Linux Actions 仅编译板级内核，不构建这里的用户空间。
