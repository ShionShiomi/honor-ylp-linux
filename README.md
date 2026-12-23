# Mainline Linux on HONOR MagicPad 3 Pro (YLP-W00)

> **ShioOS fork:** [ARM64 stage 2, local read-only MCP and experimental Denial](nixos/shioos/README.md).
> Opt-in only. Both tested QEMU render paths produced black frames.
>
> **Stock APK review:** [user-space sysfs/HAL hints for the port](docs/stock-apk-reverse-engineering/README.md)
> (strings-level; no boot chain, firmware or kernel modules found in the APKs).

**Unofficial Developer Preview · source only** for the YLP-W00 VB (SM8850P).
This independent port builds on mainline Linux v7.4-rc6. It carries local
drivers, board changes and third-party patches that have not all landed
upstream. HONOR does not maintain this project.

Start with the offline build below. The result is a development tree and a
base device tree. The tablet tests used additional device-tree integration,
firmware, an early userspace and a configured system. This repository omits
those deployment inputs and provides no ready-to-boot image. Do not deploy
the base DTB as a replacement for a working tablet configuration.

## Reproduce the build

Use an x86-64 Linux host with Nix and Git. From this repository, enter the
pinned shell (LLVM 21) and keep the following commands in the same shell.
Choose a workspace outside any Git checkout, with room for Linux and its
object files.

```sh
nix-shell --pure
work=$(mktemp -d)
git clone --depth 1 --branch v7.4-rc6 --no-checkout \
  https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git "$work/upstream"
tools/prepare.sh "$work/upstream" "$work/linux"
tools/build.sh "$work/linux" "$work/obj" check
```

An existing Linux repository containing the pinned commit also works.
Preparation exports [the upstream commit](kernel/upstream), applies
[the series](kernel/series) in order (Linux changes, then bindings and
SoC DTS integration), and copies [the board files](board/) into
`arch/arm64/boot/dts/qcom/`. It checks all 287 resulting paths against
[SHA-256 digests](kernel/files.sha256) of the merged sources. Always use
a new destination. No checkout of the input repository is required.

`check` resolves [the ARM64 configuration](kernel/preview.config), builds
`arch/arm64/boot/dts/qcom/kaanapali-honor-ylp-w00.dtb` under the object
directory, and compiles sleep, battery, PMIC GLINK, native GLINK, display
and keyboard relay objects. To continue through kernel linking and module
builds, run

```sh
tools/build.sh "$work/linux" "$work/obj" full
```

Look for `arch/arm64/boot/Image`, in-tree modules and the external Pogo
modules in `relay/` under the object directory. The preview suffix and empty
embedded firmware list differ from the tested tablet build. Supply any
required GPU, video, radio or DSP firmware separately under its own terms.

### NixOS

Outside the shell, evaluate the minimal ARM64 stage 2 system and ext4
root filesystem with `nix-instantiate nixos -A rootfs`. To build locally
with a configured AArch64 builder or emulation, use
`nix-build nixos -A rootfs --no-out-link`. The [configuration](nixos/)
expects an external kernel and stage 1, a root label of `YLP-ROOTFS` and a
locked root account. It provides no login credentials, desktop, remote
access or automatic hardware services. Plan access and storage separately.

## Hardware evidence and limits

The observations below come from one VB tablet. “Paired” refers to the kernel
revision listed below with the previous on-device service revision. “Earlier”
means a different integration on this board. No tablet ran this public export.

| Area | Observed on hardware | Remaining limits |
| --- | --- | --- |
| Boot, UFS and USB | Paired system booted NixOS, matched the full boot volume and running config, reached SSH over USB NCM and reported two UFS lanes at G5 with zero faults in the sample. | A coredump registration unit failed. Cable re-enumeration and host network recovery have varied. |
| Display, GPU and touch | Earlier Wayland sessions showed Mesa MSM activity, 120 Hz display and touch interaction. | A previous cable change stalled touch. The base DTS describes an inherited framebuffer. |
| Wi-Fi, Bluetooth and sensors | Earlier tests obtained a Wi-Fi route, transferred data, paired Bluetooth and observed motion and light events. | Separate firmware and board integration required. |
| Audio and video | Earlier desktop duplex audio worked. Direct Iris decode matched reference NV12 output for 24 frames each of H.264, HEVC, VP9 and AV1. | Protected audio routing is outside the base configuration. FFmpeg M2M reported first-frame corruption for the first three codecs and lacked an AV1 path. |
| Power | Earlier short system suspend cycles resumed. | Long standby reliability, power consumption and reset causes remain open. |
| Pogo idle | Paired services were active with the keyboard detached, detect high, zero probes, UART suspended and IRQ unmasked. | No attached-input or sustained heartbeat test on that build. |
| Pogo hot-plug | Earlier same-kernel H12 tests registered late attachment and awake reattachment with key and touchpad input. | After detaching during keyboard sleep, one reattachment lost the link briefly. One service recheck restored input. The current policy still needs a tablet test. |
| System suspend/resume with keyboard attached | **Unverified.** | Keyboard protocol sleep and independent system suspend tests do not establish this case. |
| Cover close | Earlier same-kernel runs confirmed GNOME session locking and display off. A keyboard sleep acknowledgement timed out in one version and matched after two retries in a later version. | No claim of system suspend on lid close. |

The [Pogo sources](pogo/) implement serial framing, UHID input, posture
and session locking. The tested UART default pin group used PMIH GPIO12
with bias, input and output disabled. That integrated pin group and the
relay endpoint are absent from the base board target. The cover helper
requires an explicit numeric `YLP_SEAT_UID` for the local Wayland session.
No accessory daemon or fallback profile is bundled.

### Pogo display transitions and recovery

A locked tablet stopped accepting keyboard input when the display went
off and the service did not match an ACK within 23 ms. The system had
not suspended. A verified session now retries display notifications
twice with the original sequence and continues after the last timeout.
Only the sleep transaction requests removal monitoring.

The event loop processes readable frames before sampling the heartbeat.
A delayed dispatch counts one interval. Three consecutive missed samples
still end a normal session.

After an abnormal close the stock relay waits for at least 100 ms of
observed idle high and a new falling interrupt. It grants no software
probe on failure. A supervisor can restart auto.py with an absolute
insmod path as its sole argument. It reuses resident modules and skips
initial detection on an already configured idle port. Exit status 78
indicates that startup could not verify a safe relay state.

The new policy has offline coverage only. Real lock, wake and insertion
after a failed session still need testing. Run the socket and timer tests
with Python 3 from the repository root.

```sh
python3 -IB pogo/tests/heartbeat.py
```

## Optional diagnostics

Sleep tracing, stage display, debugfs and dynamic debug are off by default.
The normal display configuration suppresses the test pattern. For a separate
instrumented check, run inside the shell

```sh
YLP_TRACE=1 tools/build.sh "$work/linux" "$work/trace" check
```

Use the same variable with `full` to build the instrumented kernel. Sleep
tracing allocates per-CPU buffers and can affect timing. On an already
running system, [diagnostics.sh](tools/diagnostics.sh) requires an explicit
mode. `status` reads system state, `log` prints the kernel log, `follow`
streams messages and `fdt` emits binary device-tree data. Keep raw output
private. Nothing installs or starts this helper automatically.

## Source provenance and verification

| Input | Revision |
| --- | --- |
| Linux v7.4-rc6 | `292ac9b693fa0ccb541abb54c60a8507507ce364` |
| Linux port main | `6f9d613e86a084ba4733300fe46077d46684cc7c` |
| Integration main | `935921c18c5d448a8c9a72f9d32037ee2053e010` |

The Iris driver includes Radxa patches 0004 and 0005 by Xilin Wu.
They preserve timestamps on error buffers and recycle successful hidden
decoder pictures inside the driver. The decoding results above predate
these patches. On-device regression testing is pending.

The two port revisions identify source snapshots. Their histories are
outside this repository. The patch series captures the final tree difference,
including merge resolutions. Offline checks covered clean replay, source
digests, default and traced `check` builds, and NixOS derivation evaluation.
Full kernel and module linking, root filesystem construction, schema checks,
QEMU and hardware testing of this export remain outstanding.

See [licensing by directory](LICENSE.md) and [third-party credits](kernel/CREDITS).

## CPU scheduling on YLP-W00 VB

The board supplies per-MHz CPU capacities of 1792 for CPUs 0–5 and 1894
for CPUs 6–7. The preview configuration enables the Linux Energy Model.
On the integrated tablet build, SCMI Performance v4 reported power in
microwatts for 28 and 29 states respectively. Both domains registered,
and the scheduler enabled EAS with capacities of 799 and 1024. The two
highest states on CPUs 6–7 are boost states. Boost remained disabled.
This verifies scheduler activation on that firmware. Battery-life effects
and sustained thermal behavior have not been measured.

## Runtime and system power management

The integrated YLP-W00 VB test covered one short s2idle cycle after H.264
decode. Audio PRM acknowledged the final shared MACRO/LPR and DCODEC releases
before suspend. Linux recorded 40.191 seconds asleep and the APSS counter
advanced by 40.188 seconds. Playback and capture streams ran again after
resume. Two CPU frequency requests returned -EAGAIN during resume. The
screen keyboard and lock screen still need follow-up after a transient
focus issue. This run does not establish overnight stability or CX/DDR depth.

A follow-up build restored CPU policy limits at 384 and 768 MHz before
restarting the governors. Both policies were re-evaluated after thaw began.
A second short test after decode recorded 36.604 seconds of Linux sleep
and 36.601 seconds of APSS residency. Both domains reported frequencies
above their floors after wake. No target errors appeared in that cycle.
The old log did not identify which limit caused either rejection.

Separate awake tests on the integrated build observed increasing runtime
suspend times before and after read traffic on UFS, and on the associated
Wi-Fi endpoint, root port and controller around a successful packet.
WCN7861 retains PCI D0. MHI reported M2 across that packet window, so
there is no demonstrated M0 transition or measured radio residency.
The preview omits the boot volume, firmware, audio payload and test tooling.

## SoCCP link reporting and stock OEM charge sync on YLP-W00

The board driver announces AP OEM GLINK availability (`0x4e`) once per service
interval using a deferred, session-checked transport attempt (`qcom_glink_send_once`,
negotiating at most one RX intent when needed). When `soccp_charge_sync=1`
(default), it then sends the stock `adsp_charge.ko` Buck and SC/HSC
direct-charge defaults over the standard `OEM_SET` (`0x10001`, 532 B) GLINK
interface (`0x200=1`, `0x601=0`, `0x100=0`, `0x101=1`, `0x103=2300`, `0x009=0`;
SC `0x301/0x302=1`, `0x30c=100`, `0x300=1`; HSC `0x381/0x382=1`, `0x385=100`,
`0x380=1`), waiting for each 16 B `status==0` acknowledgement and stopping on
the first error, followed by the AP module-readiness notification (`0x4f`, 528 B)
so unmodified SoCCP firmware flushes outbound OEM notifications after 3 s
instead of 20 s.

The auxiliary power-supply device exposes a root-readable `soccp_events`
snapshot reporting service transitions, event count, the `0x4e` result, the
per-step `OEM_SET` sync counter/error (`charge_sync_done`, `failed_prop`, `rc`)
and `module_up_rc`, plus up to 32 received event IDs with boot-time timestamps.
No event payload is stored. The history clears on link changes.

Set `qcom_battmgr_ro.soccp_charge_sync=0` to revert to the `0x4e`-only link
announcement, `qcom_battmgr_ro.soccp_link_up=0` to observe without announcing
the link, or `qcom_battmgr_ro.observe_soccp=0` to disable all OEM hooks.
The existing telemetry GETs and conversion rules remain in place.

Earlier on-device testing with the `0x4e`-only transport reported one
successful local submission and 138 successful telemetry transactions with no
failures. The extended `0x4e` → `OEM_SET` → `0x4f` sync sequence has full
offline and ARM64 QEMU replay coverage; on-device charging power and SC/HSC
negotiation results remain to be measured on hardware.

## Idle and power-policy tuning (`0010-ylp-power-p0.patch`)

The preview configuration and board tree enable `CONFIG_NO_HZ_IDLE`,
`CONFIG_CPU_IDLE_GOV_TEO`, `CONFIG_QCOM_ICC_BWMON`, and
`CONFIG_PCIEASPM_POWER_SUPERSAVE`, disable unused camera clock controllers
(`cambistmclkcc`, `camcc`) and TZ-owned `crypto@1dfa000` so `rpmhpd_sync_state`
and `icc_sync_state` complete at boot, set an initial minimum OPP with shared
IRQ suspend/resume handling in `icc-bwmon`, defer steady-state `scmi-cpufreq`
cap rechecks so they do not wake idle CPUs, and shorten YLP UFS runtime
autosuspend delay to 250 ms via the existing Hibern8 park path. On-device boot
and short `s2idle` acceptance passed; long-term battery life and overnight
residency remain under evaluation.

## `s2idle` and runtime PM fixes (`0012-ylp-s2idle-pm-fixes.patch`)

- **SoundWire (`drivers/soundwire/qcom.c`)**: track system suspend and check
  `SWRM_COMP_CFG_ENABLE` after enabling `hclk` on runtime resume; when LPASS or
  SWRM hardware context is lost across `s2idle`, clear `page1/2_cache`, call
  `sdw_clear_slave_status(SDW_UNATTACH_REQUEST_MASTER_RESET)`, issue
  `SWRM_COMP_SW_RESET` and `qcom_swrm_init()`, and fall back once to full reset
  reusing the held `hclk` if shallow clock-stop exit unexpectedly fails. Mask
  `wake_irq` before `pm_runtime_get_sync()` and return `IRQ_HANDLED` on error
  to prevent high-level interrupt storms, and preserve `clock_stop_not_supported`
  across multi-slave enumeration.
- **LPASS LPI pinctrl (`drivers/pinctrl/qcom/pinctrl-lpass-lpi.{h,c}`,
  `pinctrl-sm8650-lpass-lpi.c`)**: export shared `lpi_pinctrl_pm_ops` with
  explicit `lpi_pinctrl_suspend()`/`lpi_pinctrl_resume()` callbacks mirroring
  `lpass_pm_sleep()`, add consumer->supplier device links to `q6prmcc` so idle
  votes are released before `q6prm` suspends, and propagate
  `ylp_supplier_check()` / `clk_bulk_prepare_enable()` failures so callers abort
  without touching LPI MMIO.
- **`icc-bwmon` (`drivers/soc/qcom/icc-bwmon.c`)**: pair `enable_irq()` on both
  `bwmon_resume()` OPP error paths so shared `GIC_SPI 581` is never left masked.
- **Power key (`drivers/input/misc/pm8941-pwrkey.c`)**: use
  `ktime_get_boottime()` for the 15.6 ms mechanical debounce deadline so elapsed
  `s2idle` time is accounted for on wake presses.

These fixes pass `checkpatch.pl`, deterministic C callback/ordering replay, full
ARM64 kernel build, and ARM64 QEMU regression; plugged-in `s2idle` verified
`lpass_tlmm` sleep ordering, `icc-bwmon` IRQ handling, and `pm8941-pwrkey` wake.

## SoundWire attach, SCMI timeout, and DPU DSC fixes (`0013-ylp-s2idle-swr-scmi-dpu.patch`)

- **SoundWire (`drivers/soundwire/qcom.c`)**: keep shallow clock-stop exit
  across `s2idle` when `SWRM_COMP_CFG_ENABLE_MSK` is still set (instead of
  unconditionally forcing a controller reset); on LPASS power collapse or
  shallow-resume fallback, verify both the live `SWRM_MCP_SLV_STATUS` slot and
  core `slave->status` in `swrm_check_wcd()` and loop until `TIMEOUT_MS`
  rearming and re-checking `ctrl->enumeration` so the transient `dev0 -> dev1`
  window no longer returns `-ENODEV` (`-19`) or races with `wcd939x` resume.
- **SCMI (`drivers/firmware/arm_scmi/driver.c`)**: when the device tree omits
  `arm,max-rx-timeout-ms`, raise the default `max_rx_timeout_ms` from 30 ms to
  200 ms on `honor,ylp-w00` so deep-idle CPUCP responses after screen blank do
  not trip false timeouts or `shmem_tx_prepare` busy-channel warnings.
- **DPU DSC (`drivers/gpu/drm/msm/disp/dpu1/dpu_encoder.c`)**: track active
  video-mode DSC programming (`dsc_configured`, cleared on `mode_set`,
  `atomic_enable`, `atomic_disable`, `runtime_resume`, and `phys_cleanup`) and
  skip redundant per-frame `dpu_encoder_prep_dsc()` / `CTL_DSC_FLUSH`
  (`0x400000`) rewrites during steady-state `DPU_ENC_ENABLED` video commits.

These follow-up fixes pass `checkpatch.pl`, expanded offline C replay, and
incremental ARM64 build verification; on-device plugged and unplugged `s2idle`
retesting is pending.
