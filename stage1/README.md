# BM01 early userspace for a successful A slot

The source check uses the repository's pinned Nixpkgs. From the checkout root run

```sh
nix-shell stage1/shell.nix --pure --run 'python3 stage1/build.py --check'
```

This checks shell syntax, compiles a static ARM64 slot guard with synthetic
inputs and compares two in-memory newc encodings. No tablet, firmware or
private files are needed. The check does not boot a kernel.

## What the full build consumes

Keep an owner-only directory outside the checkout. Supply ordinary files
at the relative paths in [inputs.list](inputs.list), four runtime libraries
as described below, and a top-level `SHA256SUMS`. Each checksum row has a
lowercase SHA-256, two spaces and a relative path without a leading `./`.
The manifest must cover exactly the 142 listed files and the four runtime
libraries. Exclude the top-level manifest itself. Review their provenance and pairing
before making the manifest. A self-generated manifest detects changes but
cannot establish that two builds with the same kernel release match.

* Use the uncompressed ARM64 `Image`, `notes.bin` from
  `llvm-objcopy -O binary --only-section=.notes vmlinux notes.bin`, the
  kernel release in `ylp/release` and all 37 uncompressed modules from
  that same build. Include the board PCM40, identity provider, USB and
  Pogo modules. Match each firmware and calibration file to the board
  and build. See the [system input guide](../docs/full-build.md).
* `cmdline` is the exact Linux command line with a single final LF.
  Include `ylp.kernel=<release>`, `init=<anchor>/init` and adjacent
  `ylp.mode=rw ylp.generation=unified1`. Match the [firmware layout](../docs/firmware.md)
  with `firmware_class.path=/run/ylp/firmware`. Both the raw command line and
  notes must fit in the guard's 1024-byte buffers with room to spare.
* `layout.sha256` has six lowercase hashes, one per line for physical
  LU0 through LU5. Use trusted offline records of the same disk layout.
  For each LU, hash the 16 disk GUID bytes at primary GPT header offset
  56 followed by bytes `[16,48)` and `[56,128)` of each 128-byte entry,
  including unused entries, in order. See [validate](slot-gpt.h) and
  the fixed block geometry and zero-based entry map in [policy.h.in](policy.h.in).
  The build takes no block device or raw GPT as input.
* `etc/userdata.sha256` is the digest of the lowercase canonical PARTUUID
  string with hyphens and no terminator. `etc/userdata.range` holds the
  decimal start and length in **512-byte sectors** separated by one space.
  `etc/ylp-blocks` is the decimal ext4 **4096-byte block** count and
  `etc/ylp-fs-uuid` is the filesystem UUID. End each text file with LF.
* `etc/ylp-g1` and `etc/ylp-system` contain the installed first system and
  daily anchor store paths. `etc/ylp-root.sha256` checks the sealed files
  relative to that root. Match the profile links, boot mount masks and
  optional stage 2 selector ABI checked by [fs18](fs18). The minimal
  NixOS example alone does not create this installed profile.
* Use one comment-free Ed25519 public key with final LF for
  `root/.ssh/authorized_keys`. Never provide host keys or private keys.
  [usb-early](usb-early) uses [NCM](../nixos/readiness/ncm) and a temporary
  Dropbear in a PID namespace. The worker allows status and log reads
  and exits before the switch to stage 2.
* [runtime.nix](runtime.nix) selects the guest BusyBox, Dropbear, glibc,
  libxcrypt and zlib packages. Use an ARM64 builder or cached outputs,
  for example `nix-build stage1/runtime.nix --no-out-link -A busybox`.
  Place the static BusyBox and compatible Dropbear executables in `bin/`.
  Follow the target ELF interpreter and dependencies. Copy the actual
  files for `ld-linux-aarch64.so.1`, `libc.so.6`, `libcrypt.so.2` and
  `libz.so.1` into their matching `nix/store/<package>/lib/` paths.
* Copy [preload.sh](services/preload.sh) and [20-slot192.conf](services/20-slot192.conf)
  into `slot192/`. Copy [Pogo Python sources](../pogo/) into `ylp/pogo/`
  and render both [service templates](services/) there without the
  `.in` suffix. Replace the tokens with absolute executable paths from
  the target system and the local desktop user's numeric seat UID.
  The public cover helper reads `YLP_SEAT_UID` at runtime.
* Build the [sensor listener](pd/) using the matching Linux UAPI.
  In the host shell, export `LINUX` and `LOCAL` as absolute paths to
  the prepared Linux tree and the private input directory. The [daily
  build](../docs/local-build.md) stages the modules under `$LOCAL/ylp`.

```sh
nix-shell stage1/shell.nix --pure --keep LINUX --keep LOCAL --run '
  "$TARGET_CC" -static -pthread -std=gnu11 -Wall -Wextra -Werror -O2 \
  -iquote "$LINUX/include/uapi/misc" stage1/pd/{daemon,service,provider}.c \
  -o "$LOCAL/ylp/ylp-sensors-pd"
'
```

The listener's board-specific sensor registry remains a local stage 2
dependency. The source package includes no device identity, registry,
firmware, module binary, disk image or key.

## Checksums and deterministic archive

Use a clean staging directory. After verifying all sources, generate the
nested checksums relative to their respective directories. Keep the
top-level checksum file outside the set it describes.

```sh
set -euo pipefail
umask 077
export LC_ALL=C
(cd "$LOCAL/slot192" && sha256sum ylp_pcm40.ko > SHA256SUMS)
(cd "$LOCAL/ylp/pogo" && sha256sum *.ko *.py > SHA256SUMS && sha256sum cover.py > cover.sha256)
(cd "$LOCAL/ylp" && {
  sha256sum release ylp-sensors-pd *.ko
  find firmware -type f -print0 | sort -z | xargs -0 sha256sum
} > SHA256SUMS)
(cd "$LOCAL" && find . -type f ! -path ./SHA256SUMS -printf '%P\0' |
  sort -z | xargs -0 sha256sum > SHA256SUMS)
```

Export `LOCAL` and `OUT` as absolute directory names. Use a new private
output directory with the matching `Image`, integrated `board.dtb` and
`cmdline`. The following commands create a new file and the separate
four-file manifest consumed by `tools/volume.py`.

```sh
nix-shell stage1/shell.nix --pure --keep LOCAL --keep OUT --run \
  'python3 stage1/build.py --inputs "$LOCAL" --output "$OUT/initramfs.cpio.gz"'
cmp "$LOCAL/Image" "$OUT/Image"
cmp "$LOCAL/cmdline" "$OUT/cmdline"
(cd "$OUT" && sha256sum Image board.dtb initramfs.cpio.gz cmdline > SHA256SUMS)
```

The builder fixes newc metadata, ordering and gzip time. Reuse the same
toolchain and byte-identical inputs, including checksum file ordering, for
byte comparisons. The 32 MiB boot window applies to the compressed archive.
Keep all generated files private.

**The build never mounts a filesystem or contacts a device.** At boot,
[select-userdata](select-userdata) checks the stopped handoff and all six
LUs. [slot.c](slot.c) is invoked in `s2-readonly` mode and requires a
successful A slot. It cannot mark a slot successful. The installed ext4
root on userdata is writable at runtime. Even a read-only mount may replay
its journal when recovery is pending. Do not run the init scripts on the
build host.

## Source and terms

The shell entry points follow the verified BM01 read-only-A camera volume.
The slot guard uses the original Linux userspace sources and a policy
template with local hashes removed. [sha.h](sha.h) retains the streaming
functions and context from U-Boot `lib/sha256.c` and `include/u-boot/sha256.h`
at `e82ab63cb18f9abefde245ac9757e112749dcabf`, with standalone declarations
and no weak linkage. Preserve its GPL-2.0-or-later notice and the SPDX
identifiers in the other files. See [licensing](../LICENSE.md).
