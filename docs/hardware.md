# What ran on the tablet

[Overview](../README.md) · [Getting started](getting-started.md) · [Build scope](build.md) · [Integration](integration.md) · [Patch guide](sources.md) · [中文历史回执](history.zh-CN.md)

<a id="latest-integrated-daily-use-results-2026-12-25"></a>

<a id="integrated-system-status-2026-12-26"></a>

## Integrated system status

The table combines evidence from several integrated builds on one
YLP-W00 VB. See [v0.1.2](#v012) for wireless sleep, [v0.1.0](#v010) for the release boot and media tests
and [December 26](#december-26-daily-build) for the earlier daily build.
The [public preview target](build.md) has offline coverage only.

| Area | Observed on the integrated device | Remaining limits |
| --- | --- | --- |
| Boot and storage | [BM01](#bm01-boot-manager) booted NixOS from UFS. MCQ, storage resume, manual Linux B boot and return to A passed. | B2 rescue and menu power actions await device tests. |
| Display and GPU | Native dual-DSI 3200 × 2136 at 120/165 Hz and hardware-accelerated Wayland. | [165 Hz fix](#165-hz-peak-bandwidth) followed by no further artifacts reported in daily use; root cause and long-term reliability not established. |
| Touch and Pogo | Touchscreen, keyboard and touchpad work. The live keymap now maps the Pogo Esc scan to Escape and preserves Back. | Physical Esc after the remap and Android app delivery await testing. Pen pressure and hover are unsupported. |
| Wi-Fi, Bluetooth and sensors | Wireless traffic, Bluetooth and motion/light sensing demonstrated. | Connection retention via WoW and automatic brightness remain unverified. No desktop auto-rotation. |
| [WCN7861 s2idle](#v012) | PDEV accepted, MHI M3 completed, firmware generation preserved on resume. No L2 timeout in this trial. | Association may drop. L1.2 residency unmeasured. Full shutdown can still time out waiting for L2. |
| [Audio](#audio) | Three-channel capture, automatic processing and release with DP unplugged. Earlier low-volume V9 playback. | Speech quality, array synchronization, calibrated audio, analog headsets and PCM40 recovery after a temperature-read rejection. |
| USB-C | NCM peripheral at 480 Mbps. USB 3.0 storage mounted at a negotiated link rate of 5 Gbps. | An insertion produced a USB 2 path error. USB 2-only Host, both orientations, role changes and 10 Gbps await further testing. |
| [DisplayPort Alt Mode](#displayport-alt-mode) | Implemented and checked offline. | No on-device negotiation, external picture or sound verified. |
| Power and suspend | [Earlier battery-only tests](#battery-only-resume) included an overnight run estimated at 135 mW. That run predates PDEV. | Long-duration power on this policy and actual SS3 residency need independent measurements. |
| [Video and Android apps](#v010) | mpv and Firefox used Iris for H.264. One foreground HEVC stream used Surface import in Droidloom. Earlier [ByteBuffer tests](#screen-on-power-and-video) matched 8/10-bit samples. | Apps can still choose software decoding. HDR, sustained playback and net power savings across workloads remain unverified. |
| [Cameras](#cameras) | Three RAW streams tested separately, main autofocus, CPU software ISP and PipeWire. GNOME Snapshot switched sources and saved three photos. | Flash disabled. ISP parameters estimated. Full calibration, camera resume and long-run tests pending. |
| Backlight efficiency | Manual brightness and [Medium CABL](integration.md#optional-desktop-sources) demonstrated. | Savings vary with content. Brightness restoration across different saved levels needs further testing. |

### v0.1.2

The owner reported a successful **disconnected** suspend on integrated B
build `473078a7`, project `24b92a73` and Linux `cf414f201`. This build
selected PDEV explicitly. The release makes that same path the default
on YLP-W00. The default change was tested offline, including the fallback
and failure paths. The public preview keeps PCIe0 disabled.

| What was checked | Result and scope |
| --- | --- |
| Target and transport | PDEV suspend and MHI M3 confirmed on the tablet. The firmware generation was unchanged after resume. Wi-Fi may reassociate. |
| Link | No L2 timeout in that cycle. The retained path skips the L2 request. The full shutdown handshake remains a separate issue. |
| Power | No direct L1.2 residency, long-duration power or SoC SS3 measurement for this trial. Earlier estimates apply only to their original builds. |
| Optional WoW | A separate trial received a firmware NACK with reason 0 and fell back to full stop. No connected-standby claim. |
| Earlier B integration | Manual Linux B selection and return to A, cold Wi-Fi, bidirectional traffic, fixed 165 Hz, touch, H.264 playback with sound, PCM40 drain and reopen, three cameras and independent microphone channels were exercised across builds. |

### v0.1.0

The integrated release kernel combines the audit and video work. Its
four-file daily volume matched the tested video volume byte for byte.
These results come from the recorded integration runs on a single tablet.
The [public preview](build.md) is a separate offline target.

The final daily volume booted Linux A into the selected NixOS generation.
The full 64 MiB readback, 37 early modules and both audio topologies
matched. All eight monitored services were active. Wi-Fi was up, the UFS
fault counter was zero, and the expected vendor image was mounted read-only.
This boot check reused the earlier playback evidence.

| Test | Observation | Limits |
| --- | --- | --- |
| mpv 0.42.0 | H.264 1080p30, Iris V4L2 M2M to DRM PRIME. No dropped frames in either the copy or direct path. | One 20-second window per path. The 0.621 W lower mean for direct import applies to that comparison alone. |
| Firefox 162.0.2 | Both FFmpeg variants used Iris. Short diagnostics showed surface handoff on both. | The integrated browser had an additional decoder filter. The [public recipe](../nixos/media/iris/) keeps bundled decoders available. No reliable power difference. |
| Droidloom | One foreground HEVC stream used NV12 Surface import after an episode change. | The first video could still use software decoding. Compatibility copies remain possible. No end-to-end zero-copy claim. |
| Earlier audit build | At 165 Hz, 25% brightness and Medium CABL, screen-on idle averaged about 4.75 W over 120 seconds while connected to USB. | Estimated from input and battery readings. No battery-life projection. |
| Earlier unplugged suspend | Manual s2idle lasted 255 seconds. One power-key press restored the screen, unlock and touch. | Missing battery endpoints preclude a new standby power estimate. The overnight result below predates this release. |

Iris and the GPU reached runtime suspend after the native playback tests.
The tablet used temporary player and service overrides for those tests.
The v0.1.0 release excluded Droidloom. The [v0.1.1 patches](../nixos/media/droidloom/)
cover the Codec2 service. The Android runtime and proprietary dependencies remain external.

Earlier suspend tests logged a PCIe L2 timeout (state `0x12`). An
experimental reset change broke Wi-Fi resume and is excluded. Some earlier
USB-connected runs woke early. The owner observed no recurrence after
rollback. The wake source was not established. DisplayPort Alt Mode,
USB 10 Gbps and B2 rescue boot remain unverified on hardware. Camera
flash stays disabled.

### December 26 daily build

The [paired main revisions](sources.md) reproduced the **entire 64 MiB
recovery_a volume** already read back from the tablet. Its SHA-256 is
`afd9eff6090b1786dc10575f4d39cd22ca61571aa75f222056479b0df2719c49`.
The tablet kept that volume and desktop revision `21b65db6`. No additional
flash or reboot was necessary. The public build does not produce this volume.

| Check | Observation on the integrated system |
| --- | --- |
| Boot | Linux `b41cb1985`, 37 bundled modules and two audio topologies matched. The new root confirmed A was already successful. No GPT write occurred. The owner verified display, brightness, touch and Pogo input. |
| USB-connected suspend | One `s2idle` cycle with the desktop locked, displays off, no external display and no media stream. Linux accounted for **86.743 s** asleep. Entry and resume both returned zero. The kernel and PCM40 counters each advanced once. |
| Resume | The owner pressed Power once, saw the screen light, unlocked and used touch. NCM reappeared on the same port in the same boot. DSI returned at brightness 483, UFS MCQ reported zero faults, four QSH sensors were present and PCM40 was armed. |
| GPU and Iris | Adreno 840 passed a GLES pixel check. Iris decoded 1,500 H.264 frames in 50.134 s with zero errors and 3,031 additional interrupts. Both devices returned to runtime suspend. |
| Microphone and Android container | With DP unplugged, ordinary recording activated three input channels and released the PCM on stop. The running Codec2 executable matched the installed fix. See [audio](#audio) and [video](#screen-on-power-and-video). |

The power comparison used a static 3200 × 2136 desktop at 165 Hz,
brightness 483 and Medium CABL. Each interval had eight samples five
seconds apart. The silent 1080p30 H.264 stream went to a null sink.
Iris was active only during decode. GPU runtime PM reported suspended
at all 24 sample points.

| Phase | Mean USB input | Mean battery charging | Estimated system power |
| --- | ---: | ---: | ---: |
| Screen on, idle | 4.5380 W | 0.6639 W | 3.8740 W |
| Decode without rendering | 4.4756 W | 0.6234 W | 3.8522 W |
| Screen on, idle again | 4.5717 W | 0.6859 W | 3.8858 W |

Subtracting signed battery charging power from USB input gave **3.8799 W**
across both idle intervals. The decode mean was 27.7 mW lower, while its
median was 8.3 mW higher. The scatter and charging losses prevent an
estimate of decoder power or savings. One connected resume also leaves
the exact wake source, deepest-state residency, media restart and
overnight battery use on this revision open.

### BM01 boot manager

The integrated `boot_a` package booted the existing Linux A volume to the
NixOS desktop and SSH. The owner saw the YLP logo and countdown, then
confirmed [menu entry, navigation and Power selection](boot-layout.md#bm01-menu)
in a separate check. The selected item and the two volume directions were
not recorded individually. Linux kept the static logo during display
handoff. No separate splash service was installed.

The Android A success flag stayed set and the GPT was unchanged. Both boot
partitions matched their intended contents on readback. This check did not
include starting the B2 rescue system in `boot_b`. The observed return to
bootloader Fastboot came from Linux. The menu's Fastboot, reboot, power off,
local shell and B2 rescue paths have only offline coverage. A later test covered manual Linux B selection and return to A.

The [public ELF](../u-boot/README.md#revisions-and-evidence) matched the
one used for the integrated package after stripping debug information.
The public build omits the device-specific packaging.

### Earlier joint build at 977e0c7f

The [joint volume build](sources.md) at project revision `977e0c7f` produced the same 64 MiB recovery
volume on the integration branch and on main. A readback of the local
ext4 file matched all four payloads. The compressed initramfs used
33,076,417 bytes of its 32 MiB limit. It contains the V9-tested PCM40
module and the updated FastRPC, T174 and QSH modules. The microphone
graph and the graph with optional DP audio both specify three capture
channels. The latter adds two playback channels.

The desktop delta preserves the camera configuration and V9 Standard.
It changes the capture rules, combined UCM profile and suspend check.
A simulated transfer covered seven paths. No hardware commands ran.
These results do not demonstrate that the combined system boots or that
the external display works.

## Subsystem tests

These tests span several Linux 7.4 builds. The audit build used Linux
`0589aabe9`. The [release boot](#v010) used `b8205657a`.

### Cameras

With the integrated tablet running its retained kernel, red and blue
targets confirmed BGGR at the current crop and flip settings on all
three sensors. A temporary [libcamera 0.8.0 build](../nixos/media/camera/)
corrected the earlier mosaic and mounting metadata on that kernel.
The front preview was upright in landscape and the visible magenta cast
disappeared. The updated driver and board sources provide the corrected
metadata directly.

The later audit kernel booted with those changes. Each sensor delivered
four RGB888 frames through the CPU SoftISP, and closing each stream
restored all 12 monitored power states. The photo and autofocus results
below came from the earlier isolated session.

A single GNOME Snapshot 51.0 process switched from front to main to
macro and back to main on an isolated PipeWire graph. Full RGB decoding
succeeded for front (1600 × 900), main (1920 × 1080) and macro
(1536 × 864) photos. Closing, reopening and closing again restored all
12 monitored resource states. In a separate 72-frame sequence the main
autofocus reported scanning for 60 frames and focused for 12. Lens
position, near/far sharpness, color accuracy, the normal desktop portal
and recovery of an active preview across suspend still need validation.
The tuning parameters are estimated. The flash remains disabled.

On the earlier integrated volume `cce3b163` with Linux `b41cb1985`,
each camera delivered four 640 × 480 RGBA frames through PipeWire in
sequence. All three returned to their prior device and PM state. The
autofocus and RAW tests below used a separate build.

On `43ab6615b`, each sensor delivered four consecutive packed RAW10
frames. CPU SoftISP produced four RGB888 frames per sensor. PipeWire
then delivered four 640 × 480 RGBA frames per sensor and end of stream.

| Sensor | RAW10 | Software ISP |
| --- | --- | --- |
| OV08X40 front | 1920 × 1200 | 1280 × 800 |
| OV13B10 main | 4208 × 3120 | 1280 × 960 |
| SC202CS macro | 1600 × 1200 | 1280 × 960 |

The GT9772 actuator completed a 12-step contrast autofocus scan on the
main camera. Switching from macro back to main yielded 16 more frames.
A competing capture request returned `EBUSY`. The monitored resources
returned to baseline after each stage. One early PHY initialization
error was logged before all three paths bound and streamed.

That earlier GNOME Snapshot 51.0 test previewed the front camera with 72
Wayland buffer submissions. It did not save a photo or switch between
cameras inside Snapshot. Libcamera 0.8.0 used its uncalibrated software
ISP profile for all three sensors. Color accuracy, manual color
temperature and operation across suspend remain open. The PMH0101 flash
controller and lamp nodes stayed disabled.

### Audio

**Microphones.** On `4cbac876a`, one 18-second recording at 48 kHz
produced 864,000 frames of three-channel signed 16-bit audio. The
manually started speech processor combines a three-channel mask, RNNoise and
automatic gain control. On the same recording, enabling gain control
raised the selected louder and quieter speech windows by 22.50 and
23.36 dB respectively. It left both quiet end windows at unity gain.
These are level changes. They do not measure noise rejection or prove
physical synchronization, microphone positions or beamforming. That
build required an explicit command to process speech.

**Automatic microphone path.** The desktop policy
routes recordings of the internal MM3 array through a passive PipeWire
filter. It consumes three channels at 48 kHz and supplies mono speech.
A host [replay](build.md#automatic-microphone-processing) with synthetic
sources checked default and saved internal selections. When two clients
recorded together, the array stayed active until the second one closed.
Pausing the last PulseAudio stream also stopped processing while the
client kept the stream open. The idle timeout is 250 ms. A later recording
restarted processing without a command. An external source
bypassed the filter, including after removal of the internal source.
The filter matched the reference engine across three activations with
variable block sizes. Its 1,920-sample processing delay is 40 ms at 48 kHz.

On the tablet, the original shared HiFi profile failed discovery when
the unplugged DP output was probed before the microphones. The
[optional ACP and UCM changes](build.md#optional-dp-audio) kept MM3
available with DP disconnected. A `pw-cat` recording activated all
three 48 kHz S16_LE inputs and delivered 91,136 processed mono samples,
8,127 nonzero. No audio was saved. At the check about 694 ms after
SIGINT the PCM was closed and both sources were suspended.

The test script stopped on exit code 1. PipeWire 1.6.12's `pw-cat`
exits its main loop on SIGINT and returns zero only after drain. The
sample and release observations come from that same run. A SoundWire
parity warning appeared at startup. Its connection to capture is unknown.

On the audit build, two more recording cycles each delivered 65,536
processed samples and closed the PCM. Both clients returned 1 after
SIGINT. Speech quality, physical synchronization, application-specific
routing and end-to-end latency remain open.

**Speakers.** On `d9832d7e8`, the six-speaker output passed left/right
checks and a low-volume comparison with the effect off, V8 and V9.
Mode changes, mute and short-stream cleanup worked. One USB-connected
suspend resumed with V9 active. The integrated desktop subsequently
switched the default to V9 Standard, retaining the existing limits and
protection. A virtual sink verified the new default. The audit build
subsequently played a 48 kHz stereo stream through the protected
six-speaker path and released it. Individual speaker response and
high-volume performance remain unverified.

### Screen-on power and video

The `0fb95fce1` build reduced redundant Pogo, touch and sensor work and
updated how the GPU releases a temporary frequency request. The display
ran at 165 Hz with Medium CABL and backlight level 442. Over three
120-second static windows, estimated system power averaged 3.660 W with
Droidloom stopped, 3.884 W with it resident and 3.715 W after stopping
it. The estimate subtracts signed battery charging power from USB input.
Wi-Fi traffic varied and the difference was within the observed scatter.
There was no matched comparison against the previous kernel. No net
power saving or isolated container cost has been established.

A temporary Codec2 service built for Droidloom 0.1.0-73 decoded two
320 × 240 HEVC clips through Iris. With explicit ByteBuffer output,
all 460,800 YUV samples per clip matched the reference over four frames
each, using NV12 for Main and P010 for Main 10. Both reached end of
stream. The test restored the original service. It did not establish
Surface or HDR output, nor a change in how often apps use the decoder.

The December 26 desktop pinned the repaired Codec2 service to its
matching Droidloom 0.1.0-73 runtime, image and base. Both the installed
file and running process matched `c875610f` without an override. The
update check rejected mismatched package sets offline. No live upgrade,
Android app decoding or Surface comparison ran in this check. The public
repository omits the service binary and desktop updater. See [v0.1.0](#v010)
for later foreground playback and Surface import.

### DisplayPort Alt Mode

**Implemented, pending hardware verification.** The integrated path
connects Type-C mode notifications, lane switching and hot-plug events
to MSM DRM. It targets DisplayPort 1.2 SST up to HBR2, with a separate
stereo playback route. Offline checks covered the code and device tree.
A real sink is still needed to verify orientation, EDID, link training,
video alongside the internal panel, audio, USB coexistence, unplug and
suspend recovery. The earlier 5 Gbps USB test did not exercise DP.

### Desktop startup

On 2026-12-25 the integrated kernel `d9832d7e8` booted with detailed
sleep statistics disabled. The image readback, kernel configuration and
37 modules matched the build. The earlier overnight power measurement
used a different build.

An unrelated network service delayed the graphical target on a previous
boot. Touch started streaming at 17.46 s. With the revised dependencies,
T174 streamed at 5.94 s and the login shell started at 6.50 s, even as the
network service retried. These times describe two boots on the same tablet.

Both the greeter and desktop loaded the brightness resource. An early
service override also replaced `PATH`. Restoring the session path in a
GIO comparison increased visible launchers from 11 to 31, including
Settings. The published drop-in only sets the resource override. After
rebooting into the corrected system, GIO enumerated 31 visible launchers
in the running Shell environment, including Settings.

### PCM40 sampling update

A later daily-volume build on 2026-12-24 retained the same Image, DTB
and command line, replacing only the PCM40 module and associated checksum
manifest in the initramfs. The integrated system booted, the running module
Build ID matched the supplied module, and the YLPSpk40 sound card registered
with no latched fault. No playback or failure was deliberately triggered.
The [sampling and recovery changes](integration.md#optional-desktop-sources)
have offline coverage. The [later V9 run](#audio) exercised playback on
a different build. Recovery from a naturally occurring temperature-read
rejection remains unverified.

The following sections retain individual historical test results. A limitation
reported in an earlier snapshot should be read in the context of that build,
not as a replacement for the current table.

## 165 Hz peak bandwidth

[Patch 0079](../kernel/0079-ylp-165-peak.patch) sets a minimum peak
request of 2,500,000 kB/s on the shared display memory path when the
YLP 165 Hz mode has nonzero fetch demand. The average bandwidth calculation,
pipe allocation and clock policy are unchanged.

On an integrated YLP-W00 VB build, the desktop switched from 165 to 120 Hz
and back. Both interfaces completed the first flush after each switch.
The full-screen AB/IB requests were 4,066,100/1,588,320 kB/s at 120 Hz
and 5,519,924/2,500,000 kB/s at 165 Hz. A higher request of
6,403,111/2,501,216 kB/s also passed through. These are software requests.
The logs show two rectangles on SSPP 9 and an additional AR24 plane on 10.

The owner saw no corrupt frame during the short two-rate test. No video
underrun or DSI error appeared in the sampled log through 164.90 seconds
of uptime. Logging is rate limited. The owner later reported no further
artifacts in daily use. The exact cause of earlier artifacts, worst-case
service latency and power cost remain open. The public preview
itself was tested offline.

## Battery-only resume

On 2026-12-24 a YLP-W00 VB running the **integrated** Linux 7.4 port
`35646d12b` and NixOS returned from one unplugged RTC test. This run used
the full tablet device tree, firmware, speaker support and GNOME desktop.
The public preview has offline verification only.

| Stage | Evidence from the same boot |
| --- | --- |
| Before suspend | A 90-second alarm was armed before unplug. No Type-C partner remained. The USB controller spent at least 4.304 s runtime suspended and both PCM streams were closed. The owner then suspended once from GNOME. |
| Entry | The standard systemd 262.2 service requested `freeze`. Linux recorded one s2idle entry and exit, one idle loop and one successful DRV2 flush on CPU5. |
| Requests | The AP recorded SLEEP words `0x20004000` for MC0 and SH0 and `0x60004000` for SN0. Each had X=1, Y=0. The last word also carried the commit bit. These are AP commands. Remote votes and final firmware aggregation were unavailable. |
| Return | CPU5 returned successfully from PSCI `0x0200c354` (SS3). CPU0 returned first from state `0x4`, about 310 µs earlier. APSS recorded one closed interval of 64.599822 s. Linux counted about 64.605 s asleep. The alarm interval included the time spent unplugging and using the menu. |
| Wake | The screen lit before reconnection. The RTC alarm IRQ and RTC wakeup count each advanced by one. The power key counters were unchanged. The PCIe root port wakeup count also advanced by one, and Linux did not identify a unique wake IRQ. |
| Recovery | System and device resume returned success. PCM40 advanced once. The first 4 KiB UFS read completed via MCQ with one completion interrupt and no fault. PCIe reported an L2 timeout at `0x12` and recovered at Gen3 ×2. Wi-Fi was up. Both display interfaces logged underruns before entry and after return. |

The preceding build already retained the USB domains, applied the QUP
active/wake floor and skipped both SoCCP `0x0f` notifications. Its screen
stayed black after the alarm deadline. No same-cycle log survived to show
whether a CPU returned. The only kernel change for the successful trial
was [the AP sleep bandwidth floor](sources.md#native-power-management).
This comparison cannot establish which resource was necessary. The CX,
DDR and AOSD records were inactive. Neither their physical state nor
overnight energy use can be inferred from the APSS interval.

### Overnight standby

The owner subsequently suspended the unplugged integrated tablet on
2026-12-24 and woke it after **7 h 15 min**. The displayed battery charge
fell from **83% to 81%**. Assuming approximately 49 Wh nominal battery
energy, this is an estimated average of **135 mW** (0.98 Wh / 7.25 h).
This is a gauge-based estimate from one run, not a direct instrument
measurement or proof of CX/DDR residency. The interval between readings
does not establish uninterrupted deep sleep; intervening wakes and the
final wake source were not recorded. Integer battery reporting limits
the precision. A further roughly 2.5-hour suspend showed no change
in the displayed percentage; that does not imply zero power draw.
Repeatability over different conditions remains to be established.

Earlier integrated builds also returned from two USB-connected cycles.
The power key and RTC runs recorded 82.190066 s and 74.999254 s of APSS
residency respectively. Those builds used an earlier userspace writer.
The dual-PHY peripheral connected at 480 Mbps in either orientation.
The [later Host test](#integrated-system-status)
established 5 Gbps mass-storage enumeration.

## Dual DSI display

The tablet observations below predate [patches 0073–0076](sources.md#display-timing-and-pipe-ownership).
The [later integrated test](#165-hz-peak-bandwidth) included those patches. For intermittent corruption
during active scanout, compare both underrun counters within one continuous
enable interval. Re-enabling a physical encoder resets its counter.
An underrun alone cannot identify DDR as the cause.

On 2026-12-23 the owner accepted a 3200 × 2136 display run on the integrated
YLP-W00 VB with [display patches 0030–0037](sources.md#display-changes).
The desktop selected 165 Hz after startup. The owner returned to 120 Hz.
The public base device tree still uses the inherited framebuffer.

| Mode | Scanout | Average / peak ICC vote (kB/s) | Extra fetch lines per interface | Fetch start |
| --- | --- | --- | --- | --- |
| 120 Hz at startup | XR24 | 4066100 / 1588320 | 42 | 1774481 |
| 165 Hz | XR30 | 5519924 / 2156220 | 14 | 1307057 |
| 120 Hz on return | XR30 | 4066100 / 1588320 | 42 | 1774481 |

The single memory path received the higher vote before the first switch
and the lower vote after both interfaces completed the return. Both halves
used SAFE 0xfff0 and DANGER 0xffff. These values describe driver requests.
The peak calculation uses four channels and assumes 64% efficiency.
Neither actual DDR latency nor FIFO occupancy was measured.

With the first six patches, both interfaces reported an underrun during
the switch. The owner also saw corruption at a steady 165 Hz without a
matching error report. Video idle could then mask underruns. Patches 0036 and 0037
defer shared teardown until the master stop wait finishes and keep
underrun reporting active while video scans during idle.

The owner saw no corruption in the follow-up run. The kernel log through
74.94 seconds contained no display underruns, DSI errors or display commit
timeouts. About 44 seconds elapsed at 165 Hz. The run did not isolate the
cause of the earlier artifacts or establish long-term reliability.

Later in that boot, each interface recorded 13 underruns at a steady
165 Hz. The last recorded underrun preceded the observed System Monitor
process. The counters stayed unchanged during the next observation on the
Resources tab. The owner also reported artifacts during screen blanking.
Those observations do not identify a trigger or a count of corrupted frames.

[Display patches 0038–0049](sources.md#display-changes) have targeted offline
coverage. Their specific timing cases remain unverified on hardware. On the integration tree, host and AArch64 user-mode tests
exercised extracted driver functions with simulated registers and interrupts.
Delaying a cursor timer across a state swap produced three mismatches across
three constructed cases before the handoff fix and none afterwards.
With a delayed VSYNC and a second shared flush, the master pending count
after the last latch fell from one to zero. Neither sequence was traced
on the tablet. The cause of the observed artifacts remains open.

## Linux 7.4 · 2026-12-22

The integrated tablet used the earlier Linux port revision `7c13f432e`, a composed
DTB, private firmware and an existing desktop. The public base DTB leaves
several devices disabled. These measurements apply only to the integrated
system on one YLP-W00 VB.

| Area | Observation | Limit |
| --- | --- | --- |
| Sensors | A clean service stop removed the four IIO devices. Restart reused the resident FastRPC channel and restored all four. Acceleration, angular velocity and ambient light samples advanced. | The generated systemd unit ran on the existing boot. The next NixOS generation has yet to boot. |
| Ambient light | The QSH raw reading scaled by 0.001 yielded values from 0 to 8 lux. The proxy identified the sensor on an isolated bus. | The bus lacked PolicyKit. Continuous desktop readings and automatic brightness remain unverified. |
| Audio | Six seconds of stereo capture at 48 kHz produced 288,000 frames. Playback completed and both PCM devices closed. | The recorder exited with status 1 at the expected byte count. Capture quality remains open. |
| Video | Firefox used the Iris decoder. Later the picture froze while audio continued. The interrupt count stopped and runtime power management reported suspended. Playback recovered in the same decoder process and interrupts advanced again. | The cause remains open. This observation does not isolate the kernel, FFmpeg or Firefox. |
| USB-connected sleep | CPU7 returned zero from PSCI state `0x0200c354`. APSS recorded 97.287388 seconds. The display, touch, keyboard and Wi-Fi returned. | PCIe reported an L2 entry timeout before the Gen3 ×2 link returned. Battery-only wake was not tested. |

## Fifth integration run · 2026-12-21

The owner accepted this batch on one YLP-W00 VB. Two quality issues remain
open. The integrated system used Linux port `714522e97` based on v7.4-rc6,
a composed device tree, firmware, stage 1, additional modules and an existing
NixOS desktop. The desktop kept its own FFmpeg and Firefox builds. **The
public preview has only been built and checked offline.**

The run covered 28 scenarios in 45 steps. Eighteen steps have the intended
measurement, 23 have partial evidence and four track the two quality issues.
These are counts of test steps. They do not measure a driver pass rate.

| Area | Observation | Limit |
| --- | --- | --- |
| Boot and services | The tablet booted the selected NixOS generation. The running kernel and DT wiring matched the intended build. All 18 tracked service units and 37 expected modules were present. | Directed reboot only. A power-off cold start was outside this run. |
| CPU and temperature | Eight CPUs online, both frequency domains changed rates. The PMIC ADC and first readings from 57 thermal zones were visible. | No sustained thermal or calibration test. |
| UFS | Four direct reads of the same immutable file on the live root filesystem, each two 4 KiB blocks, matched buffered reads. Samples included first use after resume and both playback windows. | No raw device writes. That run covered connected recovery only. |
| USB and charging | USB NCM returned after wake. The battery service acknowledged 14 of 14 configuration transfers. Battery level, temperature, current and voltage were readable. | No independent ACM data test, charger negotiation or discharge comparison. |
| Wi-Fi | Tablet-originated traffic over Wi-Fi delivered 48 MiB in each direction, including four 2 MiB exchanges and a 40 MiB stream. Payloads matched before and after sleep and during playback. USB NCM carried control only. | PCIe L2 entry timed out. See below. |
| Bluetooth | The owner used a paired device, disconnected, reconnected and used it again after wake. | It was deliberately disconnected before browser sampling. Sustained concurrent Bluetooth use remains unmeasured. |
| Display, GPU and touch | The desktop ran at 3200 × 2136 and 120 Hz. The static lock screen lit without input. Touch worked on the first attempt. GPU runtime suspend returned after playback. | Three single-frame artifacts. No dedicated 165 Hz run or capture of a late first-frame completion. |
| Pogo | Keyboard and touchpad worked after removal and reattachment. The first key and touchpad worked after the connected sleep cycle. | Cover open throughout the sleep test. |
| Sensors | Tilt and light changes were visible. The first post-wake samples for acceleration, gyro and light were each less than 130 ms old. | No new Hall transition. |
| Audio | Both WCD links attached. Left and right tones, short cues and playback worked before and after wake. Both captures produced 288,000 stereo frames at 48 kHz, signed 16-bit. Streams closed and protection stayed clear. | Voice was audible but quiet or unclear on both playbacks. |
| Video | 336 decoded frames matched software references. H.264 and HEVC encoding each produced 24 frames checked by software decoding. Iris returned to runtime suspend. | Short clips only. |
| Browser | Firefox playback, seeking, pause and resume, fullscreen and post-wake playback worked. Browser decoding and rendering activity were sampled in two windows of about 60 and 34 seconds. | The public NixOS example omits the desktop and its media builds. |

The decode comparison used 24 frames per codec and format before sleep
and again after wake. NV12 covered H.264, HEVC, VP9 and AV1. P010 covered
HEVC, VP9 and AV1. The encode check compared dimensions, frame order and
color regions, allowing for lossy encoding.

## Suspend and wake

The following measurements are from the fifth run on v7.4-rc6.

**USB connected, Pogo attached, cover open** — one `s2idle` cycle returned
on the power key. CPU4 requested PSCI state `0x0200c354` and returned zero.
The APSS counter advanced by 1,003,156,320 ticks at 19.2 MHz, or
**52.247725 seconds**. Linux accounted for about 52.253 seconds asleep.
These readings belong to the same cycle. The static lock screen, first input,
storage, Wi-Fi and media checks above followed the wake.

**PCIe** — the controller reported an L2 entry timeout at LTSSM `0x12`.
The link then returned at Gen3 ×2, firmware became ready, the messaging
channel bound and traffic passed. The timeout remains recorded. ASPM L1.2
was configured. No L1.2 entry or dwell time was measured in this test.

**Battery only, issue 003** — an earlier integrated build failed to wake
after unplugging. There was no same-cycle return or residency record to
establish its depth. The fifth run did not repeat that test.
[Four patches](sources.md#suspend-changes) improve error handling and
reporting. A [later run](#battery-only-resume) recovered on battery. Reliability remains open.
Neither successful screen-on nor a suspend counter alone can establish
a deepest-state return. The optional SoCCP `0x0f` notification stayed off.

## Historical quality issues and remaining work

- **Single-frame corruption (historical).** Earlier runs saw isolated
  artifacts during idle, volume adjustment and screen blanking. The
  subsequent timing, pipe-ownership and peak-bandwidth fixes improved the
  situation; no further artifact was reported in the latest daily observation.
  The exact cause and long-term reliability are not proven.
- **Microphone level.** Two six-second stereo recordings produced the
  expected byte count but quiet or unclear speech. The [subsequent
  three-channel test](#audio) measured voice gain on a separate build.

## Other limits

Normal stop and cleanup are separate from forced device removal. Forced
teardown of active USB, display, GPU and video paths remains unsupported
when shutdown cannot be confirmed. The early CPU restore error path lacks a
validated fallback. There was no destructive error injection or extended
stress soak. The overnight battery observation above is separate from
the historical fifth-run measurements.

The current integration lacks independent pen pressure and hover, automatic
desktop rotation, a general analog headset route and a complete Linux
fast-charge policy. The owner observed different charging power using
different chargers at roughly 80% charge. Peak charging power remains
uncharacterized.
