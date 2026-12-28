# Full system build: inputs and reproducibility boundary

[中文版](full-build.zh-CN.md) · [Public build](build.md) · [Boot layout](boot-layout.md) · [Integration](integration.md)

This document distinguishes a clean-checkout source build from a complete
YLP-W00 VB installation. It describes the public v0.1.2 source release
and the additional inputs used for the integrated daily build.
**A clone alone cannot yet reproduce the complete integrated tablet.**
An installer, a flashable image and the proprietary inputs are not provided.

## 1. Build graph

| Stage | Inputs | Output | Public status |
| --- | --- | --- | --- |
| Linux | [Pinned Linux](../kernel/upstream), [ordered patches](../kernel/series), [board sources](../board/), [pinned toolchain](../shell.nix) | ARM64 Image, preview DTBs and matching modules | Reproducible independently; [build guide](build.md) |
| BM01 | [Pinned U-Boot](../u-boot/upstream), its patches, board source and defconfig | AArch64 ELF, menu preview | Reproducible independently; [instructions](../u-boot/README.md) |
| NixOS | [Public minimal ARM64 stage 2 example](../nixos/default.nix), optional board/media components | Minimal system closure and ext4 root image | Evaluates/builds with an appropriate ARM64 builder; not the full desktop |
| Integrated board | Full production configuration, Linux DT composition, matching local firmware/calibration and board metadata | Production Image, DTB and same-build modules | [Daily build](local-build.md) requires a local base DTB, PCM40 inputs and [firmware](firmware.md) |
| Early userspace | Full stage 1 source, matching modules and local firmware, root/boot parameter pairing | Gzip CPIO initramfs | [BM01 A-slot builder](../stage1/README.md) with local inputs |
| Boot integration | BM01 ELF, ARMd carrier, U-Boot control FDT, device selection record; separate rescue sources | Board-specific loader and rescue packages | Packaging and rescue build entry not yet exported |
| Daily desktop | Full NixOS host configuration, UCM, optional media services, local device data and selected system generation | Integrated root closure | The repository includes [optional media components](../nixos/media/) and [Iris player recipes](../nixos/media/iris/). Full desktop composition remains local |
| Volume assembly | Matching Image, Linux DTB, initramfs, command line and intended system generation | Raw ext4 volume with four files | [Packer](../tools/volume.py) consumes local checksums and omits the optional menu manifest |

Build Linux, BM01 and the minimal NixOS example independently with their
documented entry points. Do not substitute an optional profile or a
preview DTB for the verified integrated configuration. The full system
requires all downstream stages to be reproducible too; a successful
kernel link is not a complete installation.

## 2. Local inputs and origin

Use inputs lawfully available for the same device model, hardware revision
and compatible stock firmware release. The integrated development used
MagicOS SP4 material. Match input versions to the particular build;
a similar filename from a different board/release is not a substitute.

There are three distinct classes of board description:

- The Linux DTS/DTSI in [board/](../board/) is maintained source. It is
  sufficient for the public preview build, not a verbatim stock device
  tree. A stock DTB/DTS is **not** a blanket prerequisite for building it.
- A stock device tree and stock running-FDT observations are reference
  evidence for verifying board wiring, resources and firmware contracts.
  They are not replacements for Linux or U-Boot trees.
- The U-Boot control FDT and runtime firmware memory/handoff data have
  different roles from the Linux DTB; the complete device-specific
  control-tree and handoff input assembly is not yet publicly reproducible.

The following inventory identifies the expected *runtime firmware lookup
names or families* from the integrated build. It is not a claim that all
source paths or extraction tools are published.

| Component | Local input / runtime name | Origin and staging |
| --- | --- | --- |
| Adreno 840 | `qcom/gen80200_aqe.fw`, `qcom/gen80200_gmu.bin`, `qcom/gen80200_sqe.fw`, `qcom/kaanapali/gen80200_zap.mbn` | Matching stock vendor filesystem, under `/firmware/` by basename in the tested SP4 archive; integrated build embeds these in Image. Preserve the normal firmware authentication path. |
| Iris | `qcom/kaanapali/ylp-w00/vpu40_2v.mbn` | Matching vendor filesystem `/firmware/vpu40_2v.mbn` in tested SP4; embedded in integrated Image. |
| Wi-Fi | `ath12k/WCN7861/hw2.0/` including amss20, auxiliary/PHY code, trace config, regdb and matching board data | Compatible WCN7861 firmware and board data, local early firmware bundle. See the [SP4 file map](firmware.md). |
| Bluetooth | `qca/brhbtfw20.*`, matching board NVM, PERI firmware/NVM and Peach firmware | Same-board radio material, local early firmware bundle. Use the [W00 RF variant](firmware.md) of the NVM. |
| Touch | `ilitek/ylp-w00-t174bj320-b2.ili`, `ilitek/ylp-w00-t174bj320.cal` | Matching panel firmware and board tuning material; integrated early firmware bundle. See the [SP4 HAL offsets](firmware.md). |
| Audio and sensors | `qcom/kaanapali/ylp/adsp.mdt`, its matching segment files, `adsp_dtb.mdt` and matching segments; board topology and UCM | Compatible DSP firmware and board resources using the normal verified loader. The public topology/filter sources do not replace the complete protected audio payload or integrated UCM. |
| Radio regulatory data | `regulatory.db` and matching `regulatory.db.p7s` | Matching signed regulatory files. Keep the pair together. |
| Local provisioning | Device-specific data, appropriate NixOS configuration and account setup | Supply locally; never copy another device's identity, MAC, calibration, credentials or provisioning record. |

Names are lookup paths, not permission to redistribute the file. Some
inputs may have a separate redistributable distribution under their own
license; otherwise keep them outside Git and public releases. The public
kernel preview has an empty embedded firmware list. Enabling the full
feature set requires the matching firmware deployment and configuration,
not merely enabling a driver in Kconfig.

For offline input preparation use ordinary local files from an authorized
firmware source. Keep a local manifest (not raw firmware or device
identity in Git) with these fields:

```text
component | stock release | source archive/path | relative runtime name |
bytes | sha256 | stage (Image/initramfs/root) | required feature |
license/provenance | verification status
```

Record hashes from the actual files and compare with independently
verified references for that version. Hash equality is an identity check,
not a grant of redistribution rights or evidence of hardware compatibility.
Where no original path or matching reference exists, mark the item
unresolved rather than inventing a file or using a similar device's data.

## 3. Criteria for reproducing a complete system

Before claiming a complete source-to-image build, verify a fresh checkout
using only the documented public code, pinned dependencies and the
user's lawfully supplied local inputs:

1. All sources, configuration fragments and composition steps for the
   production board, stage 1, BM01 packaging, rescue and desktop have
   versioned, documented entry points.
2. Each mandatory local input has a source role, compatible version,
   relative destination, expected format and independent integrity check.
   No dependence on a maintainer's private absolute paths, old build
   directory or previous sealed volume remains.
3. The Linux Image, DTB, initramfs, modules and root generation are paired;
   a complete output manifest identifies the source commits and hashes.
   See [partition formats and size limits](boot-layout.md).
4. Check the resulting ordinary files offline. Confirm the planned system
   generation is present in the root filesystem and retained for any
   fallback volume. Never report an image as bootable on the basis of a
   link or file checksum alone.
5. Actual deployment and hardware validation are separate, device-specific
   tasks. This document does not supply flashing instructions; an offline
   replay is not an on-device acceptance result.

v0.1.2 is a source release. The public preview is an independent build
target. Reproducing the full installation still requires the steps above. See
[licensing by directory](../LICENSE.md) and [hardware evidence](hardware.md).
