# YLP-W00 · Denial 0.7.6 离线预检

这是给原生 NixOS GNOME 平板的 ARM64 测试包。文件放在普通用户的家目录下解压，保留目录结构。使用当前登录用户在终端运行。

```sh
sh check.sh
```

不需要 sudo，不下载依赖，不安装软件，不切换桌面，不改变启动设置。可以在本机或已连接的普通用户 SSH 会话里运行。

预检校验文件摘要、板型、内屏和触控注册信息。随后使用原系统已有的 bubblewrap 构造临时只读环境，运行 Denial 可执行文件和两个启动配置的自检。只读挂载提供设备节点的元数据，程序不取得 DRM 主控权，不监听输入或截屏。进程退出后隔离环境消失。只检查包本身时可以运行 `sh check.sh --package-only`，此时会明确标记未检查平板。

## 看结果

- `board_metadata_checked` 和 `launcher_check` 均为 true 表示本次板型和启动器检查通过。
- `touch_registered` 只表明是否发现 T174 输入设备。若为 false，请保留结果，检查平板原有的 `ylp-touch.service`。
- `scanout_verified`、`touch_verified` 和 `session_started` 应为 false。本步没有启动桌面，无法验收出图和触控交互。
- 找不到匹配的 Nix 依赖或系统不允许创建隔离环境时，改用源码构建包的 `sh build-ylp-preview.sh`，无需手工改动 Nix store 或调整权限。

保留末尾的 JSON 或简短报错即可，无需发送账号、密钥、截图或整份系统日志。

仅适配本次 YLP-W00 系统基线。包内保留 Denial 与 Flutter 引擎的上游许可证和说明，附带 Nix 软件包所需的 libseat 及 ddcutil 运行时。其余依赖从当前系统只读引用。
