# Boot chain, image formats and partition roles

[中文说明](boot-layout.zh-CN.md) · [Overview](../README.md) · [Build](build.md) · [U-Boot source port](../u-boot/README.md)

The [v0.1.0 integration](hardware.md#v010) booted Linux A on a YLP-W00 VB
(SM8850P). The full 64 MiB volume readback matched the daily build.
The [public BM01 build](../u-boot/README.md) produces a U-Boot
ELF for offline inspection. The tablet test used a separately packaged
loader with its board control tree and selection record. The package,
the assembled [stage 1](../stage1/README.md), private firmware and calibration, rescue images and desktop
closure remain outside this release.

## Normal boot

```text
Stock firmware (ABL → EFISP with Gunyah retained)
  -> boot_a: ARMd + U-Boot boot manager BM01 in the ARM64 EL1 guest
  -> recovery_a (default) or recovery_b: one ext4 volume read over UFS
     /Image                 ARM64 Linux kernel
     /board.dtb             matching Linux board description
     /initramfs.cpio.gz     matching external early userspace
     /cmdline               Linux parameters and NixOS anchor
  -> Linux: own UFS driver and early userspace in RAM
  -> userdata: persistent ext4 root, YLP-ROOTFS
     switch_root to the selected NixOS generation → systemd → desktop
```

Both Linux choices load all four files from a single volume. A kernel
update can leave the loader and root filesystem in place if the matching
modules and NixOS generation are available. U-Boot uses its own control
tree, combines the selected Linux DTB with runtime firmware memory data,
releases UFS and hands control directly to Linux without kexec or GRUB.

## BM01 menu

BM01 shows the YLP logo on a black 3200 × 2136 screen. After storage
discovery it counts down for three seconds. Linux inherits the static
logo when the countdown clears. The tested system uses no separate Linux
splash player.

Press a volume key during the countdown to open the menu. Release it,
use the volume keys to move, then press and release Power to select.
Volume Down cycles through all entries. Volume Up depends on the pin
configuration left by firmware. Touch and keyboards are inactive here.

| Choice | Effect |
| --- | --- |
| Linux A / Linux B | Boot `recovery_a` or `recovery_b` once. The Android firmware slot stays unchanged. |
| Default kernel | Choose A or B to change the `DEFAULT` marker in RAM and restart the countdown. Choose **Default kernel** again to cancel. Reboot restores the packaged default (A on the tested tablet). |
| Fastboot | Request the existing ABL/EFISP bootloader Fastboot path. BM01 runs no USB Fastboot service. |
| Rescue | Load the independent RAM rescue from `boot_b` without switching firmware slots. |
| U-Boot Shell | Use the buttons to run local read-only commands. `a` and `b` report volume information. `exit` returns to the menu. |
| Reboot / Power off | Request a reset or shutdown after storage release. |

Fastboot, Rescue, Reboot and Power off require a second Power confirmation.
A volume key cancels the request. If a volume is missing or its boot files
fail to load, the menu highlights the other Linux choice. The user can
select it, Rescue or Fastboot. BM01 never retries automatically or counts
failed boots. Invalid GPT data, a latched UFS transport error or a failed
resource release can stop the loader. Keep the hardware reset and manual
slot-A bootloader Fastboot route available.

**Tablet results.** Default A reached the NixOS desktop and SSH. The owner
also confirmed menu entry, navigation and Power selection. The Android A
success flag remained set and GPT data stayed unchanged. BM01 does not set
this flag. Earlier Fastboot writes to `boot_a` cleared it on this board.
The tested return to Fastboot came from Linux. The menu's Fastboot and power
actions, local shell and B2 rescue boot have only offline coverage.
Later [B trials](hardware.md#v012) covered manual selection of Linux B and return to A. The public ELF has no separate tablet boot test.

<a id="boot-success-after-switching-root"></a>

## Slot checks and root selection

BM01 reads the selected kernel volume. It never marks success, decrements
a retry counter or changes the firmware slot. Changing the kernel leaves
the existing firmware success bit in place. The integrated system tracks
first boot separately by recovery partition and full volume digest. Its
Linux checks do not read or hash the `boot_a` or `boot_b` payloads.

In v0.1.0, [stage 1](../stage1/fs18) calls the [slot guard](../stage1/slot.c)
in `s2-readonly` mode before mounting the root. Firmware slot A must
already be successful. The guard cannot write GPT. The menu's choice of
Linux kernel volume is independent of this check.

The command line names a fixed NixOS system via `init=`. A valid
`/nix/var/nix/profiles/ylp-stage2.current` on the installed root can
select another generation. Stage 1 checks the selection again before
switching to its `init`. The root is writable during normal operation.

An earlier integration used a separate systemd service after switching
root. A was already successful on both boots. The conditional update for
a pending A was exercised offline only. The public stage 1 has no such
update path.

## The five target partitions

The integrated system uses existing GPT entries. Check the actual partition
names and capacities on each device. Linux block device numbers, GUIDs and
storage capacities can differ.

| GPT partition | Format / capacity | Role in the integrated system |
| --- | --- | --- |
| `boot_a` | Android boot image v4, 96 MiB | ARMd and BM01. The package identifies the two kernel partitions and rescue partition by GUID and holds the default Linux choice. |
| `boot_b` | Android boot image v4, 96 MiB | B2 rescue kernel with built-in initramfs. Full partition readback matched B2. A historical B1 rescue session reached RAM and SSH, with the exact source slot unconfirmed. |
| `recovery_a` | Raw ext4, 64 MiB | Tested primary Linux boot volume. BM01 expects a clean filesystem with 4 KiB blocks and no journal. |
| `recovery_b` | 64 MiB | Optional independent Linux B volume with the same ext4 layout. Tested in host replay. Stock Android recovery contents cannot serve as a Linux volume. |
| `userdata` | Raw ext4, label `YLP-ROOTFS`, size varies | Persistent NixOS root, Nix store, profiles and user data. BM01 leaves this partition alone. Conversion from the Android format destroys the previous contents. |

Keep ABL, EFISP, Gunyah, GPT and all other partitions intact. Back up
essential data and keep a verified device-specific recovery route. This
repository supplies no unlock, partition migration, verification-policy
modification or flashing tools.

## Optional volume manifest

Only the menu reads `/ylp.manifest` on each Linux volume. It displays the
kernel release, first 12 commit digits and UTC build time. A missing or
malformed manifest shows **Version unknown** and leaves the volume eligible
for boot. The default countdown path skips the manifest entirely.

The file has at most 768 ASCII bytes. Use these nine lines in order with an
LF after each line, including the last. Angle brackets denote placeholders.

```text
YLP-MANIFEST-1
release=<kernel release>
built=<YYYY-MM-DDTHH:MM:SSZ>
commit=<40 hex digits>
system=<SHA-256 of the userspace pairing record>
Image=<SHA-256>
board.dtb=<SHA-256>
initramfs.cpio.gz=<SHA-256>
cmdline=<SHA-256>
```

Use lowercase hex and 64 digits per SHA-256. The release starts with a
digit and contains 1–64 ASCII letters, digits or `._+-`. Hash the exact file
bytes, including any final LF in `cmdline`. BM01 checks filesystem layout,
sizes, headers and memory bounds. It does not hash recovery partitions or
files, pin a kernel version or require a particular filesystem UUID.
Verify provenance and system pairing separately when preparing the volume.

## Which build output is which?

| File or build output | Meaning | Where it belongs in the integrated layout |
| --- | --- | --- |
| Public U-Boot `u-boot` ELF | AArch64 executable | Input to separate board-specific packaging. Never write the ELF directly to `boot_a`. |
| Integrated loader `boot.img` | Android v4 carrier with ARMd and the matching loader | Private artifact for the paired `boot_a` installation. |
| Kernel `arch/arm64/boot/Image` | Raw ARM64 Linux kernel binary | `/Image` inside the selected Linux volume. |
| Linux board DTB | Compiled effective board topology for that kernel/configuration | `/board.dtb` inside the boot volume. The public base DTB and U-Boot control tree serve different roles. |
| `initramfs.cpio.gz` | Compressed CPIO with PID 1, required drivers, firmware and early root handoff | `/initramfs.cpio.gz` inside the boot volume. |
| `cmdline` | Linux parameters and the fixed NixOS system path | `/cmdline` inside the same volume. Device-specific values are not generic defaults. |
| `recovery_a.ext4` | Entire raw, no-nested-partition ext4 boot volume | [Local packer](../tools/volume.py) output for `recovery_a`. No image is distributed. |
| NixOS `rootfs.ext4` | Persistent root filesystem, including the intended system closure | `userdata`. The public [minimal stage 2 example](build.md#4-evaluate-the-nixos-example) omits the desktop. |

The 64 MiB integrated volume measured on 2026-12-24 held a 24.78 MiB
Image, a 31.54 MiB initramfs, a 0.13 MiB DTB and a 312-byte command line.
BM01 accepts up to 32 MiB each for Image and initramfs, 256 KiB for the
DTB, and 1–1535 bytes of single-line command text plus an optional LF.
The [stage 1 builder](../stage1/build.py) requires a single final LF
and fewer than 1024 bytes including that LF.
All files and ext4 metadata must fit together in 64 MiB. Match the kernel,
configuration, DTB, initramfs, modules and system generation even when
the kernel release strings are identical.

## What the source-only build does and does not reproduce

See the [complete-system build graph and local input checklist](full-build.md).

- The [preview](build.md) and [native ARM64 guide](tablet-build.md)
  cover Image, modules and preview DTBs. These targets omit stage 1.
- The [local build](local-build.md) covers the daily kernel, board
  composition, modules, [stage 1](../stage1/README.md) and a 64 MiB
  ext4 file. It requires the matching base DTB, firmware, PCM40 inputs
  and installed system records. The packer consumes an external
  `SHA256SUMS` and writes only the four boot files, so the menu can
  display **Version unknown**.
- [U-Boot build](../u-boot/README.md) produces the BM01 ELF. The board
  integration and ARMd carrier must be supplied separately.
- [NixOS example](../nixos/) produces an ARM64 minimal stage 2 closure and
  ext4 root image when an appropriate builder is available. It does not
  produce the integrated desktop, credentials or installation workflow.
- The integrated recovery and persistent root require compatible local
  firmware, board inputs, provisioning and recovery arrangements not
  distributed here. Required proprietary material must be lawfully
  supplied by each device owner. See [licensing](../LICENSE.md).

Do not flash any public build output as a replacement partition merely
because its filename looks like an image. Inspect locally generated files
offline. Use `file`, `e2fsck -fn` and read-only `debugfs` on an unmounted
ext4 image and check SHA-256 for the matched build artifacts.
