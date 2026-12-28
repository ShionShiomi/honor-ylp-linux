# Linux source revisions and patch guide

[Overview](../README.md) · [Build](build.md) · [Hardware results](hardware.md) · [Licensing](../LICENSE.md)

The [U-Boot port](../u-boot/README.md) has a separate upstream pin,
patch series, build and verification record.

| Input | Revision |
| --- | --- |
| Linux v7.4 | `87b69755cfd30f028f8f8822a7f1ea88036f7d88` |
| Linux port for v0.1.2 | `462470117e989c05a3cd629ac9ad77d510de4ef8` |
| Integration main for v0.1.2 | `84dda88a72df3716ded9fc9947a8ef797efbdfb5` |
| Linux port used for the 96 patches and v0.1.0 daily build | `b8205657a9acdb4f9c740253a7dc2d4f5453a3ab` |
| Integration main for v0.1.1 (userspace) | `445037c3ce24159baee12bec3795010a6e3ae298` |
| Integration main for v0.1.0 | `9465565b725bfc495c888963967bc386a3e30ea2` |
| Linux port for the earlier December 26 daily volume | `b41cb1985ed040a81ea99d34623e2721ada804cc` |
| December 26 integration main | `73bf9633966db8c3dbb13d8d37c6e3176692f41d` |
| December 26 first boot | `c982f3df48048aaba125f1a5ae72f0c21b1d289f` |
| December 26 desktop update | `1c8cf98c4f331c778fecd9986b4a138ecfd9199d` |
| Tagged source release | [v0.1.2](https://github.com/ydog0654/honor-ylp-linux/releases/tag/v0.1.2) |
| Previous public snapshot | [`b6285505`](https://github.com/ydog0654/honor-ylp-linux/commit/b6285505c6e4542c720fe7c3f3e8f4fc02424c3e) |

The port and integration hashes identify snapshots in separate repositories.
To prepare the Linux source, use this checkout and the [upstream
commit](../kernel/upstream). The [daily build](local-build.md) also requires
local board inputs. The [series](../kernel/series) records the apply order, including
the historical gap before 0004. The order matters. Use the complete series
and the matching [board files](../board/) together.

## What changed

### v0.1.2

The patch series follows the final integrated files. It excludes the withdrawn
L23 register sampling and does not require a zero Q6 warm entry before reset.
A clean replay of **99 patches** and **42 board files** from Linux v7.4
matched all **627** source entries. The public short ARM64 check and the
daily board composition passed offline. See [hardware scope](hardware.md#v012)
for the separate tablet evidence.

| Source | Changes |
| --- | --- |
| [0098](../kernel/0098-ylp-system-pm.patch) | RPMh and interconnect resource lifetime, GPI ring ordering, UFS MCQ and Hibern8, USB-C partner state, thermal reads and optional residency sampling |
| [0099](../kernel/0099-ylp-media-input.patch) | Adreno and DPU, CABL readback, Iris queue and PM ownership, camera CCI, MM3 capture completion, touch and QSH events |
| [0100](../kernel/0100-ylp-wcn-standby.patch) | PCIe and MHI reset and resume, QRTR, wake IRQ ownership, mac80211 recovery, WCN7861 PDEV default and optional WoW |
| [Board](../board/honor-ylp-w00-peach.dtsi) and [daily composition](../tools/daily/compose.py) | Carry the 80 µs RC0 power-on time through the integrated DTB |
| [PCM40](../kernel/pcm40/) and [Pogo](../pogo/auto.py) | Drain on rendered completion, separate monitoring and data requests, reuse open sysfs files for Pogo sensor and display snapshots |

### v0.1.0

[0096](../kernel/0096-ylp-driver-lifetimes.patch) groups the driver audit
fixes. [0097](../kernel/0097-ylp-video-power.patch) carries the Iris and MSM
video changes. Replaying the 96 patches in order and adding the 42 board
files reproduced all 605 entries in the [kernel manifest](../kernel/files.sha256).
This compares source files. It does not compare complete system images.

The [local build](local-build.md) now covers the daily configuration,
board composition, early modules, stage 1 and offline volume assembly.
The [Iris recipes](../nixos/media/iris/) use a separate desktop Nixpkgs
pin. See [hardware evidence](hardware.md#v010) for what ran on the tablet.

The base is the final Linux 7.4 release. Patch 0012 keeps the upstream
GPIO checks. Patch 0014 uses the upstream RPMh message encoding and
preserves the board's pre-off flush. Patch 0017 keeps the upstream
FastRPC interruption and deferred release paths together with QSH
listener wake protection, disconnect serialization and DMA setup.
The RPMh and FastRPC changes formerly split across 0001 and later
patches now appear in their respective subsystem patches.

Changes after 0013 are grouped by subsystem. The resulting source bytes
for every listed path match the Linux port revision above. The new device
tree fragments are copied with the board, outside the patch sequence.

| Patch | Area |
| --- | --- |
| [0014](../kernel/0014-ylp-resource-providers.patch) | RPMh, interconnect, clocks, power domains, regulator and IOMMU lifetime |
| [0015](../kernel/0015-ylp-idle-scmi-and-wake.patch) | Idle selection, SCMI, mailbox, interrupts, power key and watchdog |
| [0016](../kernel/0016-ylp-pmic-and-sensors.patch) | PMIC die temperature, sensor events, battery telemetry and service transitions |
| [0017](../kernel/0017-ylp-dsp-and-ipc.patch) | Remote processors, FastRPC, GLINK and QMI |
| [0018](../kernel/0018-ylp-refgen-phy-and-ufs.patch) | Shared REFGEN consumers, PHY power sequencing and UFS |
| [0019](../kernel/0019-ylp-usb.patch) | DWC3, gadget endpoints and USB networking |
| [0020](../kernel/0020-kaanapali-pcie0-pipe.patch) | Kaanapali PCIe0 PIPE memory controls from Qualcomm |
| [0021](../kernel/0021-ylp-pcie-mhi-and-radio.patch) | PCIe, MHI, ath12k, Bluetooth and radio sequencing |
| [0022](../kernel/0022-ylp-geni-and-input.patch) | GENI buses, DMA, Pogo event notifications and T174 touch |
| [0023](../kernel/0023-ylp-display-and-gpu.patch) | Display commits, DPU, dual DSI, panel, backlight and Adreno |
| [0024](../kernel/0024-ylp-audio.patch) | SoundWire, WCD, ALSA, DSP streams and deferred capture DMA cleanup |
| [0025](../kernel/0025-ylp-iris-and-vb2.patch) | Iris codecs, buffer accounting, timestamps and stream changes |

### Suspend changes

Patches 0026–0029 preserve the individual changes from the tested
kernel. Their normal and error paths have offline coverage. The tablet
returned from one connected cycle on [each integrated build](hardware.md).

| Patch | Behavior |
| --- | --- |
| [0026](../kernel/0026-ylp-gic-idle-result.patch) | Distinguish a GIC idle rejection from a failure to restore interrupt state. |
| [0027](../kernel/0027-ylp-spmi-wake.patch) | Reconcile a failed child unmask before enabling wake on the parent. |
| [0028](../kernel/0028-ylp-ufs-mx-recovery.patch) | Verify the MX vote before unwinding UFS parking. Keep Hibern8 if the prerequisite remains uncertain. |
| [0029](../kernel/0029-ylp-psci-result.patch) | Retain system-level PSCI results across idle iterations so a later iteration cannot hide the outcome. |

### Display changes

The [integrated display run](hardware.md#dual-dsi-display) covered both
refresh rates and the return to 120 Hz through patch 0037. Patches 0038–0049
have offline coverage for their timing cases. Apply the following patches in order.

| Patch | Behavior |
| --- | --- |
| [0030](../kernel/0030-ylp-plane-bandwidth.patch) | Include chroma traffic for planar 4:2:0 and P010 without changing SSPP format encoding. |
| [0031](../kernel/0031-ylp-icc-votes.patch) | Round average votes up and derive the Kaanapali peak request from aggregate demand per memory channel. |
| [0032](../kernel/0032-ylp-landscape-qos.patch) | Select landscape SAFE and scaler CREQ independently. |
| [0033](../kernel/0033-ylp-video-prefetch.patch) | Start bonded video fetch in vertical blanking and preserve the first front porch line. |
| [0034](../kernel/0034-ylp-display-errors.patch) | Report the interface on underrun and the DSI host error status. |
| [0035](../kernel/0035-ylp-display-reporting.patch) | Report accepted ICC votes, QoS settings and fetch positions with rate limits. |
| [0036](../kernel/0036-ylp-bonded-stop.patch) | Request both timing stops and wait on the master before either side resets the shared display pipeline. |
| [0037](../kernel/0037-ylp-idle-underrun.patch) | Keep underrun callbacks during video idle and remove them at full stop. |
| [0038](../kernel/0038-ylp-shared-flush.patch) | Submit a single shared video CTL flush for both halves of the panel. |
| [0039](../kernel/0039-ylp-shared-cleanup.patch) | Reset and latch the bonded display teardown once. Report reset errors. |
| [0040](../kernel/0040-ylp-video-irq.patch) | Preserve IRQ callback ownership on registration and removal errors. |
| [0041](../kernel/0041-ylp-underrun-sample.patch) | Correlate underruns with interrupt samples and the last master flush. |
| [0042](../kernel/0042-ylp-stop-status.patch) | Check that both timing engines stopped before disconnecting the shared path. |
| [0043](../kernel/0043-ylp-idle-vsync.patch) | Require the master VSYNC interrupt before submitting a new frame after idle. |
| [0044](../kernel/0044-ylp-frame-retire.patch) | Retire an outstanding frame when stopping after a lost final vblank. |
| [0045](../kernel/0045-ylp-vblank-owner.patch) | Balance DRM vblank references across delayed work and CRTC detach. |
| [0046](../kernel/0046-ylp-vbif-remap.patch) | Refresh VBIF priority mappings when a virtual plane changes its fetch pipe. |
| [0047](../kernel/0047-ylp-cursor-pending.patch) | Claim deferred cursor work atomically across CRTC locks. |
| [0048](../kernel/0048-ylp-atomic-handoff.patch) | Recheck late failures before state exchange and defer cursor work during the handoff. |
| [0049](../kernel/0049-ylp-video-overlap.patch) | Keep one pending master completion when a second shared flush overtakes a delayed IRQ. |

## Native power management

Patches 0050–0064 group the merged changes through `ff07dfded` by
subsystem, including the DWC3 merge resolution. Patches 0065–0072 retain
the eight subsequent Linux commits individually. All board sources are
copied separately. [Device tree combinations](integration.md#native-usb-rtc-and-ufs)
and [integrated results](hardware.md#battery-only-resume) describe the
dependencies and the tests for each mode.

| Patch | Change |
| --- | --- |
| [0050](../kernel/0050-ylp-pm-dependencies.patch) | Restore supplier votes on PM failures and defer an idle USB leaf to runtime PM. |
| [0051](../kernel/0051-ylp-sleep-observation.patch) | Record per-CPU returns, clock activity and sleep counters across s2idle. |
| [0052](../kernel/0052-ylp-rpmh-control.patch) | Track DRV2 requests, preserve BCM wait semantics and check CX transitions. |
| [0053](../kernel/0053-ylp-llcc-capacity.patch) | Apply the YLP last-level cache capacity policy. |
| [0054](../kernel/0054-ylp-clock-lifetime.patch) | Unwind shared RCG, branch and GDSC failures and retain UFS AXI memory. |
| [0055](../kernel/0055-ylp-pdc-gpio.patch) | Track PDC trigger settings and query the parent for routed GPIOs. |
| [0056](../kernel/0056-ylp-pcie-retrain.patch) | Keep PCIe training and runtime votes paired across suspend and recovery. |
| [0057](../kernel/0057-ylp-remote-sleep.patch) | Coordinate sensor stream quiescence and remote messaging rollback. |
| [0058](../kernel/0058-ylp-panel-resume.patch) | Handle failed panel handoff and time backlight enable from successful display ON. |
| [0059](../kernel/0059-ylp-ufs-supplies.patch) | Describe and handle the QREF, reference pad and VCCQ input dependencies. |
| [0060](../kernel/0060-ylp-ufs-mcq.patch) | Use the two-window UFS tree for MCQ and pair queue interrupts with controller PM. |
| [0061](../kernel/0061-ylp-glink-ucsi.patch) | Expose UCSI over PMIC GLINK and manage connector, orientation and PPM lifetimes. |
| [0062](../kernel/0062-ylp-usb-phy.patch) | Restore M31 host mode and handle combo PHY orientation and PIPE errors. |
| [0063](../kernel/0063-ylp-gadget-session.patch) | Propagate pullup failures to sleepable gadget session providers. |
| [0064](../kernel/0064-ylp-dwc3-roles.patch) | Coordinate native device and dual-role sessions, runtime parking, clocks, bandwidth and remote wake. |
| [0065](../kernel/0065-ylp-s2idle-wake.patch) | Honor a wake event at the locked s2idle entry check. |
| [0066](../kernel/0066-ylp-stream-unwind.patch) | Unwind previously prepared stream clients if a later client rejects suspend. |
| [0067](../kernel/0067-ylp-geni-rollback.patch) | Report GENI resource rollback failures. |
| [0068](../kernel/0068-ylp-geni-irq.patch) | Avoid a second IRQ disable on a blocked I²C adapter. |
| [0069](../kernel/0069-ylp-dsi-ahb.patch) | Pair DSI PHY AHB clock preparation with system sleep. See [credits](../kernel/CREDITS). |
| [0070](../kernel/0070-ylp-usb-retention.patch) | Retain the USB30_PRIM and USB3_PHY domains under parent control while allowing work clocks to stop. |
| [0071](../kernel/0071-ylp-qup-floor.patch) | Keep a small ACTIVE and WAKE vote on five QUP core BCMs. No QUP SLEEP floor. |
| [0072](../kernel/0072-ylp-s2idle-shared-memory.patch) | During s2idle, change existing zero withdrawals on SN0, SH0 and MC0 to X=1, Y=0. Preserve nonzero requests and restore the ordinary idle policy on the next flush. |

Patch 0072 is a YLP-specific experimental policy on the AP's DRV2. It
does not raise the CPU idle limit or change SoCCP messaging. The USB and
QUP changes can be reviewed separately. Battery-only recovery succeeded
once with all three policies present. No run isolated each of the three
memory paths or measured their individual power cost.

## Earlier layers

- **0001–0002** introduce the Linux port, device bindings and SoC DTS changes.
- **0004–0005** carry Xilin Wu's Iris timestamp and non-display picture
  handling. **0006** covers Pogo reinsertion.
- **0007–0008** address runtime power management and CPU policy restoration.
  **0009–0011** add SoCCP link reporting, idle policy and charge sync.
- **0012–0013** address SoundWire, LPI pin control, bandwidth monitor IRQs,
  wake key timing, SCMI response time and redundant DPU DSC flushes.

[Credits](../kernel/CREDITS) identify third-party work, including the
Kaanapali part of the PIPE change and Qualcomm Adreno and Iris fixes.
Original reviews apply to the corresponding upstream work. The
[previous README](https://github.com/ydog0654/honor-ylp-linux/blob/4c5e8daf145bb95cf51e7c39ba7df6243b5cfd88/README.md)
preserves details of earlier tests and their original limits.

## Display timing and pipe ownership

| Patch | Change |
| --- | --- |
| [0073](../kernel/0073-ylp-cphy-timing.patch) | Share the board C-PHY pre/post values (0x23 and 0x19) with the DSI host at both 120 and 165 Hz. |
| [0074](../kernel/0074-ylp-dsi-error-window.patch) | Keep cumulative IRQ history while checking errors relative to the current enable interval. |
| [0075](../kernel/0075-ylp-video-fifo.patch) | Distinguish video FIFO underflow and overflow from occupancy and lane errors. |
| [0076](../kernel/0076-ylp-sspp-ownership.patch) | Drop stale pipe bindings on invisible virtual planes before another plane reuses the SSPP. |
| [0079](../kernel/0079-ylp-165-peak.patch) | Apply the core IB floor to the shared memory path during nonzero fetch demand in the exact YLP 165 Hz mode. [Tablet results](hardware.md#165-hz-peak-bandwidth). |
| [0080](../kernel/0080-dpu-dspp-ownership.patch) | Preserve another mixer's DSPP ownership and clear released references. |
| [0081](../kernel/0081-ylp-cabl.patch) | Sample paired histograms, commit both compensation tables and scale the two backlight controllers. [Desktop policy](integration.md#optional-desktop-sources). |

## Iris Gen2 decoding

[0082](../kernel/0082-iris-gen2-decode.patch) adapts the Qualcomm
[decoder fixes](https://lore.kernel.org/r/20261218-iris-gen1-fixes-v2-0-5eaaf1d8b652@oss.qualcomm.com/)
and [seek series](https://lore.kernel.org/r/20261218-fix_dec_seek-v4-0-e05542fc5440@oss.qualcomm.com/)
to the Gen2 firmware and existing session recovery code. It defers CAPTURE
setup until sequence parameters arrive, keeps retired reference buffers
mapped until safe release and separates resolution changes from end of
stream. An explicit OUTPUT format change resends the input properties.

On the integrated tablet, FFmpeg selected Iris through V4L2 M2M for H.264,
HEVC, VP9 and AV1. All four 24-frame NV12 hashes matched the reference
outputs. A [later foreground test](hardware.md#v010) observed HEVC
Surface import after one episode change. Sustained playback and decoder
selection across apps remain open.

## Dual-PHY USB role switching

[0077](../kernel/0077-ylp-dual-phy-otg.patch) extends managed YLP sessions
to the SuperSpeed Plus tree and sets the optional QMP mode before xHCI
or UDC startup. The PPM retains control of the power role.

## Optional Android container kernel support

The [Waydroid configuration](../kernel/waydroid.config) builds the Linux
7.4 Rust Binder driver. Its binderfs creates binder, hwbinder and vndbinder
at mount. The locked Waydroid 1.6.3 network script prefers iptables-legacy
when available, so the fragment includes the IPv4 filter, NAT, mangle and
checksum targets alongside nftables. It keeps the existing DRM/MSM stack.

The locked NixOS module still lists ANDROID_BINDER_IPC and ANDROID_BINDERFS.
These are stale checks for 7.4. The external-kernel integration evaluates
with Waydroid and LXC 7.0.0 enabled because nixpkgs skips those assertions
for kernel packages with a features attribute. Inspect the actual kernel
configuration independently. No Android images or guest runtime are part
of this preview.

## Driver interfaces

[0078](../kernel/0078-ylp-driver-interfaces.patch) shares the scanout
geometry between DRM and the SMMU. DISPCC uses the existing board and
panel check. The PMK8850 key handshake now has a provider header.
Clock programming, panel timings and the watchdog sequence are unchanged.

## Optional sleep diagnostics

[0083](../kernel/0083-ylp-sleep-diagnostics.patch) separates detailed CPU,
clock and RPMh sampling from the suspend path. The default retains the
idle guard, GIC redistributor failure propagation, shared memory power
floor and per-cycle result. See [build profiles](build.md#sleep-diagnostics).

## Camera, audio, active power and DisplayPort

| Patch | Changes relative to the previous snapshot |
| --- | --- |
| [0084](../kernel/0084-ylp-camera.patch) | CAMSS, CSID and VFE 1080, PHY, clocks, CCI, GENI, sensor and focus drivers, power suppliers and shared camera ownership. L2F stays outside synchronous display probing. |
| [0085](../kernel/0085-ylp-audio-routes.patch) | WCD939x, LPASS and AudioReach. Three-channel MM3 capture and optional stereo MM5 playback have separate format and completion handling. |
| [0086](../kernel/0086-ylp-active-power.patch) | GPU boost release, T174 and QSH. See also the [Pogo service](../pogo/auto.py). |
| [0087](../kernel/0087-ylp-dp-altmode.patch) | PMIC GLINK, UCSI, WCD939x USB switch, shared QMP lanes, DWC3 and MSM display drivers for DisplayPort. |

[Credits](../kernel/CREDITS) identify the 21 upstream camera backports.
The board files include separate [three-camera](../board/kaanapali-honor-ylp-w00-camera-joint-front.dts)
and [DP](../board/kaanapali-honor-ylp-w00-dp.dts) trees plus the
[three-microphone overlay](../board/kaanapali-honor-ylp-w00-mic-array.dtso).
The [PCM40 cancellation fix](../kernel/pcm40/cancel-start.patch) applies to
the separate speaker module. The [media components](../nixos/media/)
include the camera utility, voice tools and filter, V9 filter and AudioReach
topology source. The [camera module](../nixos/media/camera/) includes the
libcamera patches and estimated profiles. The private desktop configuration,
calibration data and Droidloom Codec2 service remain separate.

### Camera update after the board audit

[0095](../kernel/0095-ylp-camera-experience.patch) updates the three fixed
RAW10 formats, exposure control ordering, CAMSS stream ownership and
media links. The board sources use landscape orientation. The LED and
V4L2 flash paths remain disabled on this board. At that milestone the series
contained 94 patches and the Linux file manifest had 600 entries.

## Board driver audit

The audit followed 18 paths across shared resources, suspend, I/O,
display and media. These seven patches follow 0087 in the Linux series.
They retain the existing SS3 policy, panel bandwidth margin, Medium CABL
support and speaker protection.

| Patch | Behavior and scope |
| --- | --- |
| [0088](../kernel/0088-ylp-power-votes.patch) | Propagate regulator read errors, preserve CPU limit recheck deadlines, restore bandwidth monitoring and avoid redundant RPMh and interconnect work. |
| [0089](../kernel/0089-ylp-wake-thermal.patch) | Balance RTC wake references, honor deferred wake setup and handle normalized TSENS mask bits without repeated register reads. |
| [0090](../kernel/0090-ylp-bus-lifetimes.patch) | Handle partial GLINK frames and short UCSI replies. Reuse GPI and GENI setup where valid and avoid empty UFS frequency work. |
| [0091](../kernel/0091-ylp-input-bluetooth.patch) | Protect QSH scan layout, propagate Pogo resume failures, reduce T174 processing and use Bluetooth serial write notifications. |
| [0092](../kernel/0092-ylp-display-gpu.patch) | Coalesce internal-panel CABL events, advance DP AUX reads by acknowledged bytes and batch GPU activity accounting. |
| [0093](../kernel/0093-ylp-media-queues.patch) | Prioritize CCI errors, skip copies for cancelled camera frames and wake active Iris queues on fatal errors while retaining DMA ownership until safe. |
| [0094](../kernel/0094-ylp-tx-macro.patch) | Serialize TX clock requests, unwind failed starts and resolve the analog microphone route once per power-up. |

The separate [PCM40 copy change](../kernel/pcm40/bulk-copy.patch)
targets the external speaker module. See [integration order](integration.md#pcm40-module).
The [optional DP audio fix](build.md#optional-dp-audio) pairs the
desktop update above with PipeWire 1.6.12. Neither patch set belongs
in the Linux series.

## Public verification

### v0.1.1 media update

The [Codec2 patch series](../nixos/media/droidloom/) reproduced the ARM64
service used on the tablet. The [speaker plugin](../nixos/media/speaker/)
passed its native tests on ARM64 and x86-64. The current [media manifest](../nixos/media/files.sha256)
covers both sets of sources. This release reuses the Linux port from v0.1.0.

### v0.1.0 through 0097

The [release replay](#v010) matched all 605 kernel entries. A clean
checkout of the release also passed the 57 checks in its [media
manifest](https://github.com/ydog0654/honor-ylp-linux/blob/v0.1.0/nixos/media/files.sha256). The [tablet results](hardware.md#v010)
use the integrated boot files and desktop. The counts below belong to
earlier snapshots.

### Audit snapshot through 0094

All **93 patches** applied to the pinned Linux v7.4 tree. All **598**
files in the manifest matched the replay and the corresponding Linux
main sources byte for byte. The integration used targeted ARM64 builds
and driver replays. The public export reused those checks and did not
repeat a full kernel build or boot the preview.

The [media manifest at 88223ca](https://github.com/ydog0654/honor-ylp-linux/blob/88223ca40e1b6b56c2217cda63dbeca0267867d4/nixos/media/files.sha256) covered 35 files.
The optional ALSA plugin was checked on x86-64 with PipeWire 1.6.12.
The UCM patch reproduced the integrated HiFi changes. The two desktop
modules evaluated together for AArch64, retaining camera and fallback
plugin paths. Host suspend checks covered active and blanked DP output.
See the [daily results](hardware.md#december-26-daily-build) for the
separate on-device tests with DP disconnected.

### Earlier desktop microphone update

The [filter and graph](../nixos/media/auto/) and their tests come from the
integration revision above. The public package wraps the existing MIT voice
engine. Its NixOS module supplies the internal microphone rules separately
from the private desktop and leaves speakers untouched. The [media manifest](../nixos/media/files.sha256)
covers the public source files used in this profile. The host plugin and
[synthetic recording replay](build.md#automatic-microphone-processing)
passed with PipeWire 1.6.11 and WirePlumber 0.5.19. The integration team
also ran this test with PipeWire 1.6.12 and WirePlumber 0.5.21. The
[subsequent tablet check](hardware.md#audio) covered a single client.

### Earlier joint kernel snapshot through 0087

The full series of **86 patches** applied to Linux v7.4. All **595** source
digests matched. The joint ARM64 object and DT checks, Pogo replay and host
media build passed. The dual topology reproduced three-channel capture
and stereo playback. The [build guide](build.md#joint-camera-and-audio-checks)
lists the optional inputs. These checks did not boot the preview.

The joint boot candidate at `977e0c7f` passed offline checks for
the combined device tree, 37 bundled modules, 66 stage 2 modules, two
topologies and four boot payloads. The [hardware results](hardware.md)
identify which individual builds ran on the device. No combined image,
firmware or private boot inputs are published.

### Sleep diagnostics snapshot (0083)

All 82 patches applied against Linux v7.4 and 477 source digests matched.
The default, statistics and tracing ARM64 `check` builds passed the USB,
RTC and MCQ wiring checks. The PSCI statistics string appeared only in
the two diagnostic builds. Host tests, minimal NixOS evaluation, desktop
unit checks and the GJS resource replay passed. These checks cover the
public preview; [tablet results](hardware.md#desktop-startup) use separate
boot integration.

### Driver interface snapshot (0078)

The minimal NixOS evaluation retained its output path. With the same
radio startup input, the six optional service and path units matched
the integration build. These checks did not build or boot an image.

### Dual-PHY snapshot

All 76 patches applied and 470 file digests matched. The OTG check built
the dual-PHY DTB with RTC and MCQ and compiled the ARM64 host, gadget,
storage and HID paths. Integration fixtures exercised 64 role cycles,
runtime and system PM and transient UDC removal during NCM setup. Host
power, data rates, network return and wake were not tested in this public
snapshot. Later integrated-device results are recorded in
[hardware status](hardware.md#integrated-system-status).

### Display snapshot (4d2c466)

The display update replayed 75 patches and 21 board files. All 470 digests
matched. A second replay in a Git index matched the port tree apart from
its local contributor instructions. The ARM64 build compiled dpu_plane.o,
dsi_host.o and dsi_phy_7nm.o from the public sources. Integration tests on
the host and under AArch64 user emulation reproduced loss of parallel mode
in two of four handoff cases before 0076 and zero afterward. These checks
did not include a full kernel link or a tablet run.

### Previous snapshot (80da415)

A clean replay of 71 patches and 21 board files against the upstream pin
matched [470 SHA-256 entries](https://github.com/ydog0654/honor-ylp-linux/blob/80da415fd71f85886d5d0a528baf5a351a47153c/kernel/files.sha256). A separate Git
index replay matched the entire Linux port tree except its local
contributor instructions. The preview keeps its own release suffix
and embeds no firmware.

Before 0083, all three ARM64 `check` builds passed. The normal and tracing builds
differed only in `YLP_SLEEP_TRACE`. The USB2 dual-role build also compiled
the host, role-switch and xHCI platform paths. The checks covered the
base and radio supply graph, the RTC overlay, both USB2 roles, the
dual-PHY peripheral and the MCQ windows. The legacy USB watcher compiled
as an external object.

The eight host test scripts passed. The minimal NixOS root filesystem
evaluated. The optional desktop evaluation preserved `SleepOperation=suspend`,
`SuspendState=freeze` and the vendor writer on systemd 262.2. The GNOME Shell
51.1 replay reproduced the null EDID field error before the overlay and
passed the patched cases.

The [earlier full build record](https://github.com/ydog0654/honor-ylp-linux/blob/ff2cf9b53bdd81a0fbcb44a2554a27fa582de790/docs/sources.md#public-verification)
covers a previous kernel and module link. This update ran incremental
builds. It did not link a new public Image, boot a VM or deploy the
public preview to a tablet.
