# BM01 boot manager for YLP-W00 VB

[Project overview](../README.md) · [中文版使用说明](../docs/boot-layout.zh-CN.md#bm01-菜单) · [Boot layout](../docs/boot-layout.md) · [Hardware results](../docs/hardware.md#bm01-boot-manager) · [Licensing](../LICENSE.md)

BM01 runs in the ARM64 EL1 guest on the HONOR MagicPad 3 Pro (SM8850P).
It shows the YLP logo, counts down for three seconds and boots the
selected Linux volume. Press a volume key during the countdown to open
the [menu](../docs/boot-layout.md#bm01-menu). Move with the volume keys
and press and release Power to confirm.

- **Linux A and B** load one complete file set from `recovery_a` or
  `recovery_b`. The Android slot stays unchanged. **Default kernel**
  restarts the countdown with a RAM-only choice. A reboot restores the
  packaged default, A on the tested device.
- **Version information** comes from an optional
  [`/ylp.manifest`](../docs/boot-layout.md#optional-volume-manifest).
  An absent or malformed manifest gives **Version unknown**. Automatic
  boot skips the manifest. BM01 checks the partition mapping, ext4
  layout, read lengths, image format and memory bounds. It does not pin
  a Linux version or compare payload digests. Keep each kernel paired
  with its DTB, initramfs, command line, modules and NixOS generation.
- **Rescue** loads the independent RAM system from `boot_b`. **Fastboot**
  requests the existing firmware bootloader. Both actions, reboot and
  power off need a second confirmation.
- **U-Boot Shell** uses a local command table and the same buttons.
  It accepts `help`, `version`, `bdinfo`, `printenv`, `a`, `b` and `exit`.
  The last command returns to the menu. The generic command line, scripts,
  network access, USB Fastboot and filesystem writes remain disabled.

**Build and inspect offline.** The output is an AArch64 ELF. A complete
installation also needs the board control tree, a device-specific selection
record and ARMd packaging. This release omits those inputs, rescue
images and installation tools. The Linux board DTB and the U-Boot control
tree have separate roles.

For the Linux side, the [local build](../docs/local-build.md) covers
[stage 1](../stage1/README.md) and [volume assembly](../tools/volume.py)
with matching local inputs. The four-file packer omits `/ylp.manifest`.
Stage 1 requires a successful firmware A slot even when the menu offers
both Linux volumes. The [v0.1.0 tablet check](../docs/hardware.md#v010)
covered Linux A. [Later trials](../docs/hardware.md#v012) covered manual Linux B
selection and return to A. B2 rescue boot remains untested on hardware.

## Build and preview

Start at the repository root on x86-64 Linux with Git and Nix. If you
already have a Git checkout containing [the pinned commit](upstream),
pass its path to `prepare.sh` and skip the init and fetch commands.

```sh
nix-shell --pure u-boot/shell.nix
work=$(mktemp -d)
git init -q "$work/upstream"
git -C "$work/upstream" fetch --depth=1 https://github.com/u-boot/u-boot.git \
  "$(cat u-boot/upstream)"
u-boot/prepare.sh "$work/upstream" "$work/src"
u-boot/test.sh "$work/src" "$work/menu.ppm"
u-boot/build.sh "$work/src" "$work/obj"
```

[prepare.sh](prepare.sh) archives the upstream tree outside the checkout,
applies the [six patches](series), copies the board sources and
[defconfig](configs/ylp_w00_defconfig), then generates the glyphs. It
checks [80 digests](files.sha256) covering 71 patched files, seven
manager sources, the generated header and the defconfig.

[test.sh](test.sh) runs entirely on the host. Its optional second argument
creates a new 3200 × 2136 PPM preview with example metadata on A and
a legacy volume on B. Omit it to run the tests without saving a picture.

| Host test | Coverage |
| --- | --- |
| [Block reads](read-test.c) | Aligned, partial and split reads, transfer errors and retry on an in-memory disk |
| [Manifest and buttons](manager-test.c) | Valid and malformed metadata, key debounce, watchdog timing, Fastboot reason readback and single power requests with simulated hardware |
| [Display](ui-test.c) | Incremental menu updates, countdown and static handoff compared against full redraws in memory |

[build.sh](build.sh) verifies the sources again, configures the board,
links `$work/obj/u-boot` and checks the architecture, required functions,
excluded paths and unresolved symbols. Look for
`Verified YLP-W00 AArch64 ELF`. To compare builds without local debug paths,
run the following in the same shell.

```sh
llvm-objcopy --strip-debug "$work/obj/u-boot" "$work/compare.elf"
sha256sum "$work/obj/.config" "$work/compare.elf"
```

## Source map

| Source | Purpose |
| --- | --- |
| [0001](patches/0001-ylp-volume-and-ufs.patch) | Block, SCSI and ext4 reads and the original volume interface |
| [0002](patches/0002-ylp-power-and-clock-providers.patch) | RPMh votes, clocks, regulators, power domains, reset and interconnects |
| [0003](patches/0003-ylp-sm8850-ufs-host.patch) | UFS controller and PHY initialization, completion and file reads |
| [0004](patches/0004-ylp-dma-and-irq-lifecycle.patch) | Translated DMA, interrupt state, quiescence and cleanup |
| [0005](patches/0005-ylp-arm64-entry-and-fdt.patch) | ARM64 entry, memory layout, FDT composition and Linux handoff |
| [0006](patches/0006-ylp-boot-manager.patch) | BM01 native loader, volume selection, failure handling, rescue and local shell |
| [Board](manager/board/board.c) · [Manifest](manager/volume/manifest.h) | Button and power handling, bounded metadata parser |
| [Renderer](manager/ui/ui.c) · [Glyph generator](manager/ui/glyphs.c) | Inherited XRGB8888 framebuffer and host-generated [Inter 4.1](manager/ui/Inter-OFL.txt) glyphs |

Apply the entire series. Patch 0006 replaces the original native
selection format with a 64-byte `YLPBM001` record. Earlier selection
records are incompatible. The hardware-specific record stays outside
the source tree.

## Revisions and evidence

| Input or result | Revision or SHA-256 |
| --- | --- |
| [Upstream U-Boot](https://github.com/u-boot/u-boot/tree/e82ab63cb18f9abefde245ac9757e112749dcabf) | `e82ab63cb18f9abefde245ac9757e112749dcabf` (2027.01-rc3) |
| BM01 port source | `c7f6ed439b32d31369529df3f8bdadebf9ce1caf` |
| Original BM01 integration snapshot | `e6393b6f697aa7631f2a812c94b34395dbc4144a` |
| Resolved configuration | `9a21a133a5968748c6df8a3beae0f7cc163d872d5d37e2054ef3fcbd235e72e7` |
| ELF after `llvm-objcopy --strip-debug` | `4188bd4d4c8bf78eb62a6b3da54342b5fda5aac5fd7768c6c49a54d9ea9597be` |

The port and integration commits identify source snapshots in separate
repositories. Only the upstream commit is needed for replay. After debug
information was removed, the public ELF matched the ELF used to package
the integrated BM01 byte for byte. The tablet ran the integrated package.
See [what ran on the tablet](../docs/hardware.md#bm01-boot-manager) for
the exact acceptance scope.
