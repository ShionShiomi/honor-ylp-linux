先在同一终端完成[联合构建](../../README.md)，保留绝对路径变量 `D`、`TOP`、`ROOTFS`。本目录仅用于虚拟机，勿直接在宿主执行 guest 脚本。未取得两帧有效画面时脚本以失败退出，保留 `.partial.json`，不要将其当作通过。

# 用实际产物启动完整 ARM64 虚拟机

准备 `qemu-system-aarch64`、`xorriso`、`unsquashfs`（支持 `-offset`）、`e2fsprogs` 和 Python 3.10+。从[固定官方 ARM64 NixOS ISO](https://releases.nixos.org/nixos/26.11/nixos-26.11.2936.d33083e70a19) 只取通用 6.18.68 内核和这个内核配套的通用 virtio GPU 模块。ISO 的用户态不参与启动。QEMU 从新 ext4 的 `/init` 启动、没有网络，根盘用快照，另一个盘是只读验收夹具。

```sh
set -eu
WORK=$(mktemp -d)
cd "$WORK"
ISO="$PWD/nixos-minimal-26.11.2936.d33083e70a19-aarch64-linux.iso"
curl -fL 'https://releases.nixos.org/nixos/26.11/nixos-26.11.2936.d33083e70a19/nixos-minimal-26.11.2936.d33083e70a19-aarch64-linux.iso' -o "$ISO"
printf '%s  %s\n' '773b45aabce9f6a5186c688a46f36cce1f402cad057921c179cadcaa8886139a' "$ISO" | sha256sum -c -
xorriso -osirrox on -indev "$ISO" -extract /boot/nix/store/lw8dl3rf0102pl5c8g83gpdxdpfin3x0-linux-6.18.68/Image "$PWD/arm64-Image"
python3 -B "$D/prepare_official_modules.py" --unsquashfs "$(command -v unsquashfs)" --iso "$ISO" --out "$PWD/m6-generic-modules"
sh "$D/prepare-guest-fixture.sh" "$TOP" "$PWD/m6-generic-modules" "$PWD/m6-test-sidecar.ext4"
python3 -B "$D/verify_guest.py" --qemu "$(command -v qemu-system-aarch64)" \
  --kernel "$PWD/arm64-Image" --rootfs "$ROOTFS" --payload "$PWD/m6-test-sidecar.ext4" \
  --serial "$PWD/m6-serial.log" --evidence "$PWD/m6-evidence.json" --timeout 300
```

如果要复现同一产物的额外图形对照，可在 `prepare-guest-fixture.sh` 的最后加 `software-offscreen`，并使用另一个虚拟盘、日志和证据文件名。它只在夹具里传给 Denial [文档化的离屏拷贝选项](https://github.com/denialwm/denial/blob/15b033b19335647808d19df7a75ace4fd48e8fa0/docs/GPU_TRANSFER.md)，不改镜像、权限或同步保护。

验收不把碰巧出现的 socket 当成通过。真实的 Wayland 客户端完成 registry 同步并确认 socket 对端是该普通用户的 Denial 进程；在间隔至少 6 秒的两次观测之间，运行真正的 MCP 握手及系统、桌面和服务状态回读。还要用 QEMU [screendump](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html) 两次读到与 Denial 活动模式尺寸相同的非空合成画面，才能认定虚拟屏幕有输出。要求来宾有明确的正常返回，原 ext4 启动前后内容相同。没有证明真机可用。

资料包不含 ext4、启动件、固件、虚拟显卡截图或完整串口日志。默认不开启任何硬件操作或自动改动。
