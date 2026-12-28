# Board and service integration

[Overview](../README.md) · [Offline build](build.md) · [Boot and partitions](boot-layout.md) · [Tablet results](hardware.md) · [Patch guide](sources.md)

## Device trees and firmware

For stock reference data, board inputs and runtime firmware, see the
[full-system input inventory](full-build.md).

[The U-Boot sources](../u-boot/README.md) build independently. The
U-Boot control tree and the board description passed to Linux serve
different users. The [local volume packer](../tools/volume.py) takes the
integrated Linux DTB alongside Image, the initramfs and the command line.
The U-Boot control tree belongs to the separate loader build.

The [base DTS](../board/kaanapali-honor-ylp-w00.dts) includes the reserved
memory, core board, reference supply, interconnect and PMIC fragments. It
describes an inherited 3200 × 2136 framebuffer. The base tree leaves native
display, PCIe0 and ADSP disabled. It expects the early SoCCP to be running.
The Iris node names its firmware. The repository contains [early userspace
sources](../stage1/README.md) and a [local build recipe](local-build.md).
The builder requires matching modules and local firmware. Proprietary
firmware, device calibration, protected speaker data and boot images are omitted.

| Supply | M31 eUSB2 PHY | UFS PHY | PCIe0 PHY in the radio composition |
| --- | --- | --- | --- |
| L3I | `vdd-refgen-supply` | `vdda-refgen-supply` | `vdda-phy-supply` |
| L1D | `vdda12-supply` | `vdda-pll-supply` | `vdda-pll-supply` |
| L4F | `vdd-supply` | — | — |
| L3D | — | `vdda-qref-supply` | — |

[The shared L3I regulator](../board/honor-ylp-w00-refgen.dtsi) is declared
once. USB and UFS can vote for the reference supply even when PCIe0 is off.
The [dual-radio fragment](../board/honor-ylp-w00-dual-radio.dtsi) adds
the PCIe PHY consumer through the [Peach fragment](../board/honor-ylp-w00-peach.dtsi).
Each PHY manages its own use. A startup voltage alone cannot show which
consumer holds a vote during suspend. The [PMIC fragment](../board/honor-ylp-w00-pm.dtsi)
routes ADC channel `0x2703` to the temperature alarm.

The optional audio fragments describe only part of the tablet audio stack.
Speaker setup depends on additional board-specific components and their
protection checks. The public example does not arm speakers. On capture
shutdown the kernel keeps DMA mappings while the DSP may still own them.
After confirmed shutdown it can release the retained resources.

## WCN7861 sleep

With the integrated radio tree, YLP-W00 defaults to disconnected PDEV
sleep in s2idle. Keep Wi-Fi enabled and leave WoW triggers empty.
mac80211 stops the radio and removes virtual interfaces. Only after TX
drains and the link and wake prerequisites pass does ath12k request target
suspend. A positive HTC reply permits MHI M3. With the link healthy the
root port stays up, without PME Turn Off or PERST. On wake, the host checks
M0, restores the command path and waits for a matching PDEV resume event
before re-enabling data interrupts. Userspace can reconnect normally.

| Selection | Behavior |
| --- | --- |
| No WoW triggers, `ath12k.pdev_sleep=Y` (default) | Try disconnected PDEV sleep. A clean refusal or missing prerequisites select the existing full stop. An unconfirmed transition remains an error. |
| No WoW triggers, `ath12k.pdev_sleep=N` | Full shutdown and firmware reload. The original L2 timeout can still occur. |
| Explicit WoW disconnect trigger | Request connection retention and wake on loss of association. Optional and firmware-dependent. A rejected WoW request never switches to PDEV. |

The live switch is `/sys/module/ath12k/parameters/pdev_sleep`. Use the
module parameter or the live switch before suspend. An existing WoW
configuration takes precedence. `ylp_sleep.residency` defaults to off.
Keeping the PCI function in D0 permits native ASPM. Neither D0 nor M3
establishes that PCIe reached L1.2 or the SoC reached SS3.

本板默认在无 WoW 请求时断联保链，唤醒后重新关联。全停回退需先确认没有
WoW 触发器，再将 `/sys/module/ath12k/parameters/pdev_sleep` 设为 `N`，
读回确认。设为 `Y` 可恢复默认。已配置的掉线唤醒请求单独处理，可能被固件
拒绝。驻留采样默认关闭。见[同板实测边界](hardware.md#v012)。

## Native USB, RTC and UFS

[Board sources](../board/) use the prefix `kaanapali-honor-ylp-w00`.
The default board remains a USB2 peripheral with a single UFS register
window. The preview kernel enables the optional RTC and UCSI drivers.
The board graph selects which clients actually bind.

| Variant | Source selection |
| --- | --- |
| RTC | Apply `-rtc.dtso` to the desired tree. The PMK8850 alarm has no writable wall-clock offset. |
| UCSI provider | Apply `-ucsi.dtso`. The connector exposes Type-C state. The legacy watcher still owns the data session. |
| USB2 device | Apply `-device.dtso` after UCSI to add the data graph and transfer ownership to the kernel. |
| USB2 dual role | Add `-otg.dtso` after both USB2 overlays. Use the [separate dual-role build](build.md#2-run-the-short-checks). Host operation still requires suitable power and data roles. |
| Dual PHY | Start with `-ss.dts`. It includes its own connector, M31, orientation GPIO and QMP path. Omit the USB2 connector overlays. |
| Dual PHY OTG | Apply `-otg.dtso` over the dual-PHY tree. Use the OTG kernel. UCSI must report a data partner, valid orientation and source power for Host. |
| UFS MCQ | Use `-mcq.dts` or include `honor-ylp-w00-mcq.dtsi` with the chosen board before compilation. It adds the second register window and the ITS device ID. |

[The wiring check](../tools/check-dtb.sh) builds these combinations in a
temporary directory. It also composes the dual-PHY and MCQ sources with
the RTC overlay. The complete integrated tablet tree includes additional
display, radio and audio dependencies. A later integrated dual-PHY OTG
build demonstrated USB Host mass storage at a negotiated 5 Gbps. See
[hardware results](hardware.md#integrated-system-status)
for the remaining USB test boundaries. The base tree leaves DisplayPort off.
The [joint profile](build.md#joint-camera-and-audio-checks) compiles an
optional DisplayPort path. Negotiation, video, audio and recovery still
need [hardware verification](hardware.md#displayport-alt-mode).

## NixOS boundaries

[The stage 2 example](../nixos/default.nix) has no implicit dependency on
a particular desktop. The [readiness helpers](../nixos/readiness/) are
standalone sources. They are neither imported nor enabled automatically.
Their intended callers provide the matching device nodes and services.
The [hardware module](../nixos/hardware/ylp-w00.nix) keeps the kernel,
initramfs and device tree under the external loader.

The optional [touch](../nixos/readiness/touch.nix), [USB](../nixos/readiness/usb.nix)
and [radio](../nixos/readiness/radio.nix) modules share the
[stage 1 contract](../nixos/readiness/handoff.nix). Use them only with a
matching module bundle, release file, checksum manifest and handoff marker.
Use the same NCM script in the initramfs and stage 2. The USB watcher
also requires the compatibility module when the kernel does not own roles.

Import the radio module with a caller-provided `radioStart` shell script
string. The serial unit prepares PMIC GPIO and GENI UART first. The caller
handles radio firmware, identity provisioning and module ordering. Keep
device-specific data out of the Nix store.

| Helper | Caller and completion condition |
| --- | --- |
| [Touch](../nixos/readiness/touch-ready.py) | The display manager pulls in `ylp-touch`. It runs after the display manager and SSH without waiting for `graphical.target`. After T174 binds, wait for input registration and a live stream on the same SPI instance. Report stopped or faulted state. |
| [Refresh](../nixos/readiness/ylp-refresh.py) | A separate optional task can offer 165 Hz to the compositor on a ready 120 Hz panel. An absent or busy mode gate does not change the touch result. |
| [Sensors](../nixos/readiness/sensor-ready.py) | The integrator supplies event, module setup and readiness callbacks. Check the running ADSP, RPMSG channel identity and a matching compute bank bind before proceeding. |
| [Capture](../nixos/readiness/mic-ready.sh) | Trigger on the capture PCM device, including coldplug. Wait for the corresponding ALSA status file. Missing capture hardware fails the check. Speaker preflight is a separate step. |
| [USB](../nixos/readiness/usb-ready.sh) | Run after [NCM reconciliation](../nixos/readiness/ncm). The optional example uses 192.168.7.2/30. Exit 75 means the UDC is absent or changing. Retry on the next normal service pass. With `usb-role-switch` leave the session to Linux. Otherwise check telemetry and UDC state before publishing the one-time handoff marker. A configured host does not require extra cable property queries. |

After a successful service stop and removal of the QSH module, the
integrator can call `reuse_ready(root, secure)` before reattaching to
a resident FastRPC channel. The caller supplies the sysfs root and a
callback that checks the secure device. A failed stop must not arm reuse.
The helper checks the running ADSP, channel identity and bound compute
bank without loading a second module or waiting for a new bind event.

[The optional light module](../nixos/readiness/light.nix) selects the QSH
illuminance channel for iio-sensor-proxy. Its udev rule avoids starting
another FastRPC sensor client. Import it only with the corresponding QSH
integration. The public example leaves it disabled.

[The closure comparison tool](../tools/compare-closures.py) reports system
and application changes separately using `nix store diff-closures`. Pass
four built store paths in order, old system, new system, old applications
and new applications. It leaves generation selection to the caller.

The host tests substitute disposable files and callbacks. Use
[the test runner](../tools/test.sh) for offline checks. The helpers
themselves expect a specific system and some write runtime state.

## Pogo keyboard, touchpad and cover

[The client](../pogo/auto.py) uses a serial relay, UHID, display state,
accelerometer and Hall observations. The integrated UART uses a board-specific
pin group and endpoint absent from the base DTB. The public tree omits
proprietary accessory software and any fallback profile.

- A detached keyboard waits for relay events. A closed cover can defer an
  already pending startup request. Reopening repeats the stability check.
  A missing accelerometer sample can be retried later.
- The [session](../pogo/session.py) keeps in-flight transactions ordered
  and sends pending acknowledgements before new commands. A verified link
  can retry display and sleep messages twice with the same sequence. Only
  the sleep transaction requests removal monitoring.
- The [event loop](../pogo/endpoint.py) consumes readable frames before
  sampling the heartbeat. Delayed dispatch counts one interval. Three
  consecutive missed samples still end a normal session.
- [Cover locking](../pogo/cover.py) requires an explicit numeric
  `YLP_SEAT_UID` for the local Wayland user. It rechecks the active seat
  before requesting a lock. Cover closure does not establish system sleep.
- After an abnormal close the relay requires at least 100 ms of observed
  idle high and a new falling edge. A restarted listener reuses resident
  modules. Exit status 78 means it could not confirm a safe idle state.

## Power policy and observability

The configuration enables the Energy Model, tickless idle, TEO, the
interconnect bandwidth monitor and the power-saving ASPM policy. Earlier
integrated tests observed EAS on both CPU domains with scheduler capacities
of 799 and 1024. Boost stayed off. Earlier runtime measurements saw UFS
and PCIe suspend time advance. These observations do not quantify energy
savings or individual link-state residency.

On this board the GLINK battery service announces AP availability (`0x4e`),
synchronizes 14 default settings with acknowledgements, then reports module
readiness (`0x4f`). It stops at the first failed transfer. Firmware manages
charging policy. The `soccp_events` snapshot includes link and transaction
status and up to 32 event IDs. Event payloads are omitted. During system
sleep the driver gates local queries and sends neither edge of `0x0f`.
The [previous integration notes](https://github.com/ydog0654/honor-ylp-linux/blob/4c5e8daf145bb95cf51e7c39ba7df6243b5cfd88/README.md)
retain the original charge sync table and historical CPU measurements.

[The optional diagnostic helper](../tools/diagnostics.sh) is not installed
automatically. Its modes are `status` for system state, `log` and `follow`
for kernel messages, and `fdt` for the binary device tree. Keep raw output
private. Separate the diagnostic build from timing measurements.

## Optional desktop sources

The [GNOME brightness module](../nixos/desktop/brightness.nix) handles missing
EDID strings on the built-in DSI panel. It extracts `brightnessManager.js`
from the GNOME Shell 51.1 binary and supplies fallback strings for missing
monitor identifiers on save and reload. A literal `org.gnome.Shell@.service`
drop-in sets only `G_RESOURCE_OVERLAYS`. Preserve the inherited `PATH`:
the default service tool path hides applications with unqualified `Exec`
commands. Other Shell versions skip the override; check the upstream
monitor ID handling before extending it.

It also imports [content-adaptive backlight control](../nixos/desktop/cabl.nix)
with `Medium` enabled by default. Use `services.ylp-cabl.enable = false;`
to keep manual brightness alone. This desktop module requires the integrated
native panel and the paired backlight driver. The [example configuration](../nixos/configuration.nix)
enables the service automatically when `services.desktopManager.gnome.enable`
is true. The headless preview starts neither brightness service.
The controller uses `/dev/ylp-cabl` only during an unlocked graphical user
session. Closing it restores the manual request on a lit panel.

On the integrated tablet at 165 Hz with a fixed desktop and a brightness
request of 1052/4095, battery power averaged 4.567 W off, 4.223 W on and
4.578 W off (45 samples per segment at 1 Hz after 8 seconds of settling).
The reduction was 0.350 W (7.65%) for this scene. The owner reported no
visible issues. Both 120 and 165 Hz, manual brightness and lock/unlock
were exercised. The measurement used a temporary controller.

The [sleep policy](../nixos/desktop/sleep.nix) and [guard](../nixos/desktop/sleep.py)
are paired sources for the integrated GNOME system. They require a locked
Wayland seat, the board panel, the PCM40 owner and the kernel result
interface. The preview lacks the protected speaker stack and leaves this
policy disabled. The guard refuses entry when these prerequisites are absent.

GNOME and logind request suspend. The prepare step checks the panel, PCM
ownership and `wakeup_count`. An enabled DP output with DPMS On blocks
entry. A connected dock may remain attached with the output blanked.
The [tablet resume test](hardware.md#december-26-daily-build) used no
external display. The vendor `systemd-sleep suspend` command
issues a single `freeze` request. The kernel coordinates PCM40 with remote
sleep and unwinds earlier clients on a veto. The finish step checks the
same invocation, kernel cycle and PCM40 counter. No frozen user process
has to acknowledge the transition.

### PCM40 module

For a complete build from the pinned 23 local inputs, use the
[offline module recipe](local-build.md). It applies the six prerequisite
changes before the four changes listed below.

The separate PCM40 ALSA module requires the [local board driver and
protected speaker data](../kernel/pcm40/base.sha256). The [module builder](../tools/daily/modules.sh)
applies the bundled counter and ownership patches before the steps below.
Keep this sequence separate from the Linux series.

1. Apply [temperature.patch](../kernel/pcm40/temperature.patch) followed
   by [cancel-start.patch](../kernel/pcm40/cancel-start.patch).
2. Copy [sleep.h](../kernel/pcm40/sleep.h) into the module directory
   and apply [sleep.patch](../kernel/pcm40/sleep.patch). Check that the
   include sits after `ops36` and before `init36`. The corrected hunk
   offsets prevent Git from placing the include inside `trigger36`.
3. Apply [bulk-copy.patch](../kernel/pcm40/bulk-copy.patch) only when
   `ylp_pcm_sample` passes S16_LE through unchanged. The stream still
   takes a separate snapshot under the lock. The DSP keeps its own buffer.

For each zero-context patch, use `git apply --check --unidiff-zero`
before `git apply --unidiff-zero` on a matching source tree. This
sequence and GNU `patch --batch --forward --fuzz=0 -p1` independently
reproduced all 24 files used for the integrated module. The final
`pcm.h` SHA-256 was
`58dc8ce8e809a2404ba819547684fabae41cb94a6833d3d454ac11d280ee3419`.

The module checks fresh temperature and voltage at startup. During playback
it requests both after 120 ms and then every five seconds, aligned to the
next four-period boundary. A rejected temperature read gets up to three
attempts in total. After three failures playback stops. Following a clean
shutdown, a new ALSA start request can retry after one second. Hardware
faults and incomplete shutdown still block recovery. Offline tests covered
these paths. The later integrated daily volume booted with the updated
module loaded and the sound card registered. Later [V9 tests](hardware.md#audio)
verified low-volume playback. Recovery from a naturally occurring sampling
rejection remains unverified. See
[PCM40 sampling update](hardware.md#pcm40-sampling-update).

### Legacy peripheral graph

The [optional USB watcher](../nixos/usb/) supports systems using the old
peripheral graph. It stands down on a native data graph, even if an older
service attempts to arm it. The public stage 2 example does not load it.
