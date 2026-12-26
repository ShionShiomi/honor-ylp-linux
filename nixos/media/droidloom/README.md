# Droidloom Codec2 for YLP-W00 VB

The v0.1.1 fix is [patch 0009](0009-v4l2-surface-backpressure.patch).
The complete series targets [Droidloom v0.1.0-73](https://github.com/denialwm/droidloom/tree/e5746b5f399f56400b50ef8250396c2a86cbbc8f).
The tested system used the ARM64 runtime and image from that release and base 0.1.0-49.
These patches apply to the Android vendor service. The Linux kernel and the
tablet's boot layout are unchanged.

## Why playback could stall

On the tablet, CAPTURE queued 14 NV12 buffers against a Surface dequeue
limit of 16. In a finite-pool test, retaining three pictures left no
destination for a frame decoded into private staging. After 500 ms the
previous service returned a work error. A busy MediaCodec thread persisted
in the client after hardware decoding stopped.

When a new lease would block, the decoder now leaves an optional CAPTURE
index unqueued. It keeps the driver's minimum queue depth and restores at
most one deferred index per successful refill. Flush and LAST restore the
full queue. At minimum depth it can still use private staging. If the same
Surface remains blocked for the 500 ms delivery budget, the decoder can
mark that staged frame as dropped while preserving EOS. Control commands
can interrupt the wait. Allocation failures still propagate.

## Replay the patches

Run from the root of this repository with a separate local Droidloom Git
checkout. The commands export just the two affected directories to a fresh
tree. To update a tree with this exact series through 0008, apply only 0009
and check the same manifest.

```bash
set -euo pipefail
patches="$PWD/nixos/media/droidloom"
src=$(mktemp -d)
git -C "$DROIDLOOM" archive e5746b5f399f56400b50ef8250396c2a86cbbc8f \
    android/media/droidloom-c2 android/media/droidloom-v4l2-c2 |
    tar -x -C "$src"
(
    cd "$src"
    for f in "$patches"/000[1-9]-*.patch; do
        git apply --whitespace=error "$f"
    done
    sha256sum -c "$patches/patched.sha256"
)
```

## Build and test with external inputs

[build.sh](build.sh) is a standalone ARM64 build recipe. It takes a prepared
Android platform kit. No APK, Android image, private kit or executable is
included. Use a writable scratch directory for KIT. The script writes to
its obj/ subdirectory. It expects the following inputs.

- `aosp/` with headers matching the upstream Android source lock, including
  the private Codec2 VNDK headers from frameworks/av.
- `ndk/aosp/` with Bionic and the platform libc++ headers from clang-r584948b,
  plus `gen/include/` with generated NDK AIDL headers for Codec2 V2 and
  its dependencies. The build uses the platform libc++ ABI and SDK 37.
- `vendor/lib64/` with the matching shared libraries, one library name per
  line in `vendor/needed.txt` in original DT_NEEDED order. Supply
  `vendor/inputs.sha256` with relative paths from vendor/.
- For tests, `vendor/qroot/system/bin/linker64` and the combined runtime
  libraries in `vendor/qroot/lib64/`. Place their checksum list at
  `vendor/qroot_src/qroot.sha256` with paths relative to vendor/.
- LLVM 21.1.8, GNU Make, Bash and qemu-aarch64. Set TARGET_CLANG to the
  unwrapped clang executable. The check-v010 argument selects the ioctl
  test fixture retained from the previous integration.

```bash
ln -s "$(realpath "$KIT")/aosp/frameworks/av/media/codec2/vndk/internal/C2BlockInternal.h" \
    "$src/android/media/droidloom-v4l2-c2/C2BlockInternal.h"
bash "$patches/build.sh" "$KIT" "$src" check-v010
```

The reference build produced `android.hardware.media.c2-service.droidloom`
with SHA-256 `90d0ce495a50afd98852f1c272e74118aa8fe672a1805eaba87f50976f2a660b`.
The [test program](qcheck.cpp) uses Android Codec2 blocks with simulated
leases, memory and video ioctls. Eleven groups passed, including 16- and
18-lease pressure, minimum depth, EOS, resume, flush, fences, failed queue
retirement, P010 and fallback copies. The fixture uses a combined library
path and does not validate Android loader namespaces or physical hardware.

## Device check

A 62-second HEVC playback window on one YLP-W00 VB included an episode
change. Iris stayed active and the previous sustained CPU spin did not
recur. Across five sessions including preload, the service recorded 68
deferred refills and zero pressure drops. It counted 1,376 direct and
4,351 copied frames. These are decoder counters. They do not measure
presentation drops or establish an energy saving for matched content.

The modified Android source files retain their upstream copyright and
[Apache 2.0](../../../LICENSES/Apache-2.0) notices. The patches record
the changes to those files. This is an independent integration.
