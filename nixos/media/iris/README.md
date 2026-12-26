# Optional Iris players / 可选 Iris 播放路径

Use a local checkout of Nixpkgs `cdaea047fcab9e534ffff5011e32872ec500665d`
for these files. This is the integrated desktop revision, separate from
the preview kernel shell. FFmpeg 9.1 needs the two patches in order.
The base patch handles the Iris V4L2 M2M queue and pixel formats.
The PRIME patch reuses one DMA-BUF export per active CAPTURE slot
and attaches frame geometry for DRM import. The consumer must hold
each frame until it is finished with the buffer.

这些文件使用上述独立的桌面 Nixpkgs 版本。FFmpeg 9.1 先应用基础补丁，
再应用 PRIME 补丁。每代 CAPTURE 的槽位按需复用导出，消费者读完后
才能释放帧。桌面和最小根系统默认不会因添加这些文件而改变。

## Local build

Run at the repository root with an AArch64 builder and a local Nixpkgs
checkout at the revision above. Set `NIXPKGS` to its absolute directory.
Choose one file for each build. The commands leave system profiles alone.

```sh
test "$(git -C "$NIXPKGS" rev-parse HEAD)" = cdaea047fcab9e534ffff5011e32872ec500665d
nix-build --no-out-link -I nixpkgs="$NIXPKGS" -E \
  'import ./nixos/media/iris/mpv.nix (import <nixpkgs> { system = "aarch64-linux"; })'
```

Use `default.nix` in the same directory for FFmpeg alone, or `firefox.nix`
for a standalone Firefox wrapper. This repository omits the personal
package list, application profiles, Android libraries and device firmware.
The integrated Linux board tree, Iris firmware and appropriate device
access are required for hardware playback.

## Scope

* The separate `ylp-mpv` launcher requests the direct V4L2 path for H.264,
  HEVC, VP9 and AV1, then the copy path. Software fallback remains available.
  Inspect the selected decoder and output format during playback.
* The Firefox recipe selects the same FFmpeg through the Nixpkgs wrapper.
  The integrated Firefox 162.0.2 trial also used a separate FFVPX filter.
  That filter and the personal wrapper are outside this export. The public
  recipe leaves Mozilla's bundled decoders available. Browser library
  selection alone does not establish which decoder was used.
* Direct import does not establish display scanout or whole-system power
  savings. The supplied players are opt-in and do not change desktop defaults.

`ylp-mpv` 按顺序请求直通、复制与软件回退。Firefox 示例只配对同版 FFmpeg，
保留内置解码器。实测环境另有 FFVPX 过滤器和个人包装器，未随源码提供。
请核对实际解码器及输出格式。直接导入不能证明已直接扫描输出或整机节电。

The FFmpeg patches follow the license of each upstream file. Preserve the
FFmpeg 9.1 notices and authors, including the LGPL-2.1-or-later notices in
the V4L2 sources. The linked packages retain their own license terms.
