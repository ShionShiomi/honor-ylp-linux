# Reproduce the public build

[Getting started](getting-started.md) · [Overview](../README.md) · [Boot and partition formats](boot-layout.md) · [Source revisions](sources.md) · [Hardware scope](hardware.md)

For a persistent kernel workspace, see [Build on a tablet](tablet-build.md)
or [平板本地构建与增量更新](tablet-build.zh-CN.md). The following manual
kernel steps work on AArch64 and x86-64 Linux with Git and Nix. No tablet or proprietary
firmware is needed. The [shell](../shell.nix) pins Nixpkgs and LLVM 21.
Run from the repository root. Use the pinned shell for the kernel commands
and your host shell for commands starting with `nix-`. The pure kernel
shell supplies the compiler but does not put the Nix CLI on `PATH`.

For U-Boot, start with the [separate U-Boot guide](../u-boot/README.md).
It uses its own source repository, shell, compiler and output directory.
For v0.1.2 builds with local board inputs, follow the [daily build guide](local-build.md).
It covers the integrated kernel, early modules, [stage 1](../stage1/README.md)
and volume assembly. The [full-system inventory](full-build.md) lists the
remaining inputs and packaging gaps.

## 1. Prepare a clean source tree

Use the [v0.1.2 source tag](getting-started.md#2-get-the-source). In an
existing clean clone, run `git fetch --tags origin` then
`git switch --detach v0.1.2`. Keep the source manifest and the board
files from the same revision. The short check builds the WCN7861 suspend
objects and checks RC0 timing in a separate radio composition. The preview
base still has PCIe0 disabled.

Start in the host shell. Create the workspace outside Nix's temporary
directory so the sources and build outputs survive shell exit. Choose a
filesystem with enough space for a full Linux checkout and object tree.

```sh
work=$(mktemp -d /tmp/ylp-linux.XXXXXXXX) &&
  export work &&
  nix-shell --pure --keep work
```

In the kernel shell, prepare the sources.

```sh
git clone --depth 1 --branch v7.4 --no-checkout \
  https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git "$work/upstream"
tools/prepare.sh "$work/upstream" "$work/linux"
```

An existing Linux Git repository with [the required commit](../kernel/upstream)
works in place of `"$work/upstream"`. The script archives that commit
without changing the input checkout. It applies the 99 [patches](../kernel/series)
in file order, copies the 42 [board sources](../board/) and checks all 627
listed files. Look for `Verified Linux sources`. A missing commit, patch
error or hash mismatch stops preparation. Use a fresh destination outside
any Git checkout for each replay.

To repeat the digest check on the prepared sources, stay in the same shell.

```sh
manifest=$PWD/kernel/files.sha256
(cd "$work/linux" && sha256sum --strict --quiet -c "$manifest")
```

## 2. Run the short checks

```sh
tools/test.sh
tools/build.sh "$work/linux" "$work/obj" check
```

[The tests](../tools/test.sh) use local sockets, fake clocks and temporary
files. They cover Pogo events and the [NixOS helpers](integration.md).
They do not load drivers or communicate with a tablet.

[The build script](../tools/build.sh) verifies the digests again and
resolves the [preview configuration](../kernel/preview.config) and selected
fragments. Repeat with the same source and output paths for incremental
builds. Unchanged configuration and relay inputs retain their timestamps.
Do not edit the generated `.config` directly.
Use a dedicated output directory. The default check verifies the selected
options and builds the base DTB, 77 explicit object targets and the
`arch/arm64/net/` directory. [The DT check](../tools/check-dtb.sh)
resolves the supply phandles and PMIC temperature channel in the base tree
and a temporary dual-radio composition. The temporary variant is discarded.
The check uses Kbuild's usual warning settings for inherited node addresses.
The checks also compose and inspect the [optional native trees](integration.md#native-usb-rtc-and-ufs).
Clang can warn about `-nostdlibinc`. When compiled alone, the RTC overlay
has no interrupt parent. The script verifies the SPMI interrupt controller
and four-cell specifier in the applied tree. This check covers selected
connections only.

For dual-role support choose a separate output directory. The check
compiles DWC3, platform xHCI, storage, UAS, HID and NCM. Use the matching
`arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00-ss-otg.dtb` under that
directory for the dual-PHY, RTC and MCQ combination. The base DTB retains
its peripheral configuration.

```sh
YLP_USB=otg tools/build.sh "$work/linux" "$work/otg" check
```

For [Waydroid kernel features](sources.md#optional-android-container-kernel-support),
use `exit` to return to the host shell. The following command starts a
Rust-enabled shell for this check only. Keep the path ASCII-only for the
host Rust linker. To resume ordinary kernel commands after any host step,
run `nix-shell --pure --keep work` again from the same host shell.

```sh
export work
YLP_WAYDROID=1 nix-shell --pure --keep YLP_WAYDROID --keep work \
  --run 'YLP_USB=otg tools/build.sh "$work/linux" "$work/waydroid" check'
```

### Optional storage and network filesystems

In the kernel shell, set `YLP_FILESYSTEMS=1` to merge the [filesystem fragment](../kernel/filesystems.config).
For a USB storage device, also select the OTG profile and matching DTB.
The option works independently of Waydroid.

```sh
YLP_USB=otg YLP_FILESYSTEMS=1 tools/build.sh "$work/linux" "$work/storage" check
```

This adds MBR, UTF-8 defaults, CP936, exFAT, NTFS3, ext2 through ext4,
Btrfs, XFS, F2FS, EROFS, SquashFS, ISO9660/Joliet and UDF.
NFS v3/v4 and SMB clients are modules so the existing radio stack keeps
its modular crypto dependencies. SMB1 is disabled.

For network mounts, run the same command with `full` in place of `check`,
then stage the matching module tree in a new directory.

```sh
tools/netfs-modules.sh "$work/storage" "$work/storage-modules"
```

The helper indexes in-tree modules and prints the dependency chains without
loading anything. On the target, verify `SHA256SUMS` and compare `notes.bin`
with `/sys/kernel/notes` before using the directory with `modprobe -d`.
Mount helpers and desktop automount policy belong to userspace.
An integrated USB 3.0 storage mount has been reported; the full filesystem
and network module matrix still needs validation.

### Droidloom on ARM64

Use the Android and filesystem options together for the native MSM DRM
backend and standard EROFS partitions. Run this from the host shell with
an ASCII-only output path.

```sh
export work
YLP_WAYDROID=1 nix-shell --pure --keep YLP_WAYDROID --keep work \
  --run 'YLP_FILESYSTEMS=1 tools/build.sh "$work/linux" "$work/droidloom" check'
```

The Android option includes the system DMA-BUF heap used by Codec2.
The combined profile runs [check-droidloom.sh](../tools/check-droidloom.sh)
after Kconfig resolution. It checks the kernel side of the
[host requirements](https://github.com/denialwm/droidloom/blob/d2ceea0fa630261c8dfeb95ca2d2813c90ba8593/runtime/droidloom-doctor/src/lib.rs)
and [runtime](https://github.com/denialwm/droidloom/tree/d2ceea0fa630261c8dfeb95ca2d2813c90ba8593/runtime/droidloom-supervisor/src).
The owner confirmed an on-device Droidloom test on an integrated
daily build. The public preview still needs target validation of render
node and DMA-BUF heap permissions, cgroup delegation, Android startup
and media playback as a complete matrix. Legacy cpuset and blkio profiles
depend on host controller availability. This repository does not package the Droidloom userspace.

The ARM64 preview enables BPF JIT by default and retains the interpreter.
Check `/proc/sys/net/core/bpf_jit_enable` after boot. With the filesystem
profile, UDF and the Pogo relay share the in-tree CRC-ITU-T module.

### Joint camera and audio checks

[The optional camera module](../nixos/media/camera/) adds per-sensor CPU
SoftISP profiles, GT9772 focus control, session handling and GNOME
Snapshot to a NixOS desktop. Its native tests run without a camera.
The default NixOS example remains minimal.

In the kernel shell (`nix-shell --pure --keep work`), use the
[optional fragment](../kernel/joint.config) with the dual-role USB
profile. The command selects OTG, builds the affected ARM64 objects and
checks separate camera and DP device trees plus the microphone overlay.

```sh
YLP_JOINT=1 tools/build.sh "$work/linux" "$work/joint" check
```

The base tree still uses the inherited framebuffer. The integrated system
combines dual DSI, camera, microphone and DP wiring in a different tree.
Neither standalone DTB is a replacement for that tree.

To build and test the [media components](../nixos/media/) on the host,
leave the kernel shell and run the following at the repository root.
Use the host shell through the end of section 2.

```sh
nix-build --no-out-link -E 'let pkgs = import (import ./shell.nix).nixpkgsSource {}; in pkgs.callPackage ./nixos/media {}'
```

For topology compilation, supply GNU m4, alsatplg and an [AudioReach](https://github.com/linux-msm/audioreach-topology)
topology checkout at `35e482d209ecacdda205eea75866a957396e7b0a`.
Set `TOPOLOGY` to the directory containing `audioreach/` and `util/`.

```sh
m4 -I "$TOPOLOGY" nixos/media/ylp.m4 > "$work/mm3.conf"
m4 -I "$TOPOLOGY" -DWITH_DP nixos/media/ylp.m4 > "$work/mm3-mm5.conf"
alsatplg -c "$work/mm3.conf" -o "$work/mm3.tplg"
alsatplg -c "$work/mm3-mm5.conf" -o "$work/mm3-mm5.tplg"
```

Both variants require 48 kHz S16_LE capture on three channels. The second
adds two-channel DP playback. The compiler may report unresolved
`TX_CODEC_DMA_TX_3 Capture` and `DISPLAY_PORT_RX_0 Playback` endpoints.
The matching DSP port driver supplies them at runtime. MM3 capture
worked on the integrated desktop with DP unplugged. External audio
still awaits a real sink.

### Optional DP audio

Use this only with a combined MM3/MM5 card and the existing
`YLP-W00-Mic1` UCM2 profile containing `If.dp` and `HDMI0`. The shared
HiFi profile can otherwise disappear when ACP tries to open an unplugged
DP output before probing the microphones. The [ALSA SPA change](../nixos/media/optional-dp/)
skips that probe only for the expected MM5 mapping when a readable
DP0 jack explicitly reports disconnected. Connected, absent or unreadable
jack states take the normal probe path. Actual playback still requires
link training and a working PCM.

Use a separate Nixpkgs checkout with **PipeWire 1.6.12**. The public
kernel shell supplies 1.6.11 and the plugin rejects that version. From
the repository root, point `NIXPKGS` at the matching checkout and
`UCM_ROOT` at a writable staging copy of the existing UCM2 tree.

```sh
nix-build --no-out-link -I "nixpkgs=$NIXPKGS" -E 'let pkgs = import <nixpkgs> {}; in pkgs.callPackage ./nixos/media/optional-dp {}'
patch -d "$UCM_ROOT" --batch --forward --fuzz=0 -p1 < nixos/media/optional-dp/HiFi.patch
```

Install that profile with the desktop's existing `ALSA_CONFIG_UCM2`
setting pointing to the updated tree. Add
[`./nixos/media/optional-dp/module.nix`](../nixos/media/optional-dp/module.nix)
to NixOS `imports`, adjusting the relative path. This puts the ALSA
plugin first for WirePlumber and keeps PipeWire's camera and fallback
plugin paths. For processed voice, also import the module below.
The base UCM tree, board firmware and desktop are separate inputs.

### Automatic microphone processing

The [desktop module](../nixos/media/auto/module.nix) loads a passive
PipeWire filter for `alsa_input.ylp_w00.mic3`. It expects the YLP-W00-Mic1
UCM profile and the MM3 topology above, with AMIC3, AMIC1 and AMIC5 in
that order. The public headless example does not load the module. On an
already integrated NixOS desktop, add `./nixos/media/auto/module.nix` to
the system's `imports`, adjusting the relative path to the checkout.
The matching board UCM files and firmware are separate inputs.

The filter processes three 48 kHz channels through the speech mask, RNNoise
and automatic gain control. WirePlumber connects its mono output to clients
recording the internal array. The last active recording stream
controls processing. An application that only mutes its own output can
keep recording. A passive connection can remain while idle. Direct ALSA
hardware access bypasses this policy.
The [manual capture utility](../nixos/media/array/capture.py) remains a
separate diagnostic tool. It takes exclusive control of the ALSA route.
Ordinary recording requires no command-line capture process.

Run these commands from the repository root to check the source manifest,
build just the filter and exercise the automatic path on the host.

```sh
sha256sum --strict --quiet -c nixos/media/files.sha256
nix-build --no-out-link -E 'let pkgs = import (import ./shell.nix).nixpkgsSource {}; in (pkgs.callPackage ./nixos/media {}).voiceFilter'
nix-shell --pure nixos/media/auto/test-shell.nix --run 'dbus-run-session -- python3 -IB nixos/media/auto/test.py'
```

The test uses a short-lived directory below `/tmp` for the Unix sockets.
The [test environment](../nixos/media/auto/test-shell.nix) evaluates the
public ARM64 profile with and without the module and runs the host plugin
under a private PipeWire session. The test uses synthetic sources. It does
not require a tablet or sample recordings.

## 3. Link the kernel and modules

Use the kernel shell. If you left it for a host command, re-enter it with
`nix-shell --pure --keep work` from the repository root.

```sh
tools/build.sh "$work/linux" "$work/obj" full
cat "$work/obj/include/config/kernel.release"
wc -l "$work/obj/modules.order"
```

`full` includes `check`. The normal release string is
`7.4.0-ylp-preview`. Look under `"$work/obj"` for these outputs.

| File | Meaning |
| --- | --- |
| `arch/arm64/boot/Image` | ARM64 kernel with an empty embedded firmware list |
| `arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00.dtb` | Base board, including the M31 and UFS REFGEN connections |
| `modules.order` | Build order for the selected in-tree modules |
| `relay/ylp-oem.ko` and `relay/crc-itu-t.ko` | Pogo relay and matching CRC dependency |

### Sleep diagnostics

Use the same source tree with a separate output directory per profile.
The default (`YLP_TRACE=0`) skips detailed suspend sampling. It keeps
`/proc/ylp_sleep_result`, error propagation and shared memory power votes.
Stage display, debugfs and dynamic debug remain disabled.

On an integrated YLP-W00, `ylp_sleep.residency=N` is the normal setting.
The optional live parameter `/sys/module/ylp_sleep/parameters/residency`
selects PSCI, APSS and SoC boundary samples. It does not measure PCIe L1.2.
Keep the same sampling choice across power comparisons. A successful
PSCI request alone cannot establish the duration spent in SS3.

```sh
YLP_TRACE=stats tools/build.sh "$work/linux" "$work/stats" check
YLP_TRACE=1 tools/build.sh "$work/linux" "$work/trace" check
```

`stats` enables `CONFIG_YLP_SLEEP_DIAGNOSTICS` for CPU, clock, residency
and RPMh reports. `1` also enables `CONFIG_YLP_SLEEP_TRACE`, which allocates
per-CPU event buffers and can affect timing. Both modes work with `full`.
Rebuild matching modules when changing profiles: the statistics build
exports `ylp_sleep_count` and the default build omits it.

## 4. Evaluate the NixOS example

Leave the kernel shell and run this from the repository root. Keep the
workspace until you have saved any needed outputs.

```sh
nix-instantiate nixos -A rootfs
```

This evaluates an AArch64 stage 2 system and prints a derivation path.
With a configured AArch64 builder or emulation, the optional build is

```sh
nix-build nixos -A rootfs --no-out-link
```

The [example](../nixos/configuration.nix) expects an external kernel,
stage 1 and an ext4 root labelled `YLP-ROOTFS`. The root account is locked.
It supplies no credentials, desktop, remote access or automatic hardware
services. The example does not turn the kernel outputs into a boot image.

## Optional desktop replay

Outside the build shell, run the GNOME Shell 51.1 brightness test with the
pinned Nixpkgs. It extracts the original module from the binary package
and reads the replacement through its resource URI. GJS exercises both
versions with real GLib variants. The Python suspend tests run under `tools/test.sh`
with simulated display, audio and power state.

```sh
nix-build nixos/tests/gnome-brightness.nix --no-out-link
nix-instantiate --eval --strict -E 'import ./nixos/tests/cabl-default.nix {}'
```
