# Licensing by directory

This collection has no single repository-wide license. Keep the original
notices, copyright lines and SPDX identifiers with each file.

* **board/** — See the SPDX tag on each device tree file. Most specify
  BSD-3-Clause. Some camera descriptions use GPL-2.0-only. The microphone
  overlay offers GPL-2.0-only or BSD-2-Clause.
  `honor-ylp-w00-reserved.dtsi` has no standalone SPDX declaration.
  It is included as Linux board source under the kernel's default
  GPL-2.0-only terms. No separate BSD grant is asserted for that file.
* **kernel/** — Apply patches under the terms of each affected Linux file.
  The upstream [COPYING](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/COPYING?h=v7.4)
  and LICENSES directory explain the kernel default and exceptions.
  The separate PCM40 sleep client, registration target, supply sampling,
  startup cancellation and bulk copy changes use GPL-2.0-only.
  Preserve dual-license choices in bindings, BSD-3-Clause-Clear in wireless
  code and GPL version choices where specified. The config, series and
  checksums describe the build. [CREDITS](kernel/CREDITS) records original
  authors and trailers for third-party contributions. Those reviews and
  sign-offs apply to the original changes only.
* **u-boot/** — Keep each changed file's original copyright and SPDX
  terms, including GPL-2.0-only and GPL-2.0-or-later where marked. See the
  upstream [COPYING](https://github.com/u-boot/u-boot/blob/e82ab63cb18f9abefde245ac9757e112749dcabf/COPYING)
  and [Licenses](https://github.com/u-boot/u-boot/tree/e82ab63cb18f9abefde245ac9757e112749dcabf/Licenses).
  The manager sources, glyph generator, host tests and scripts specify
  GPL-2.0-only. The build derives the display glyphs from Inter 4.1,
  copyright 2016 The Inter Project Authors. Keep its [SIL Open Font
  License 1.1](u-boot/manager/ui/Inter-OFL.txt) with the generated glyphs.
  The shell expression, configuration and manifests describe the build.
* **kernel/identity/** — The MACBT driver specifies GPL-2.0-only.
  The signed provisioning record remains on the owner's system.
  The PCM40 preparation patches apply to GPL-2.0-only driver files.
  The checksums grant no rights to the required external files.
* **stage1/** — The builder, Nix expressions, fs18, PD sources and slot
  guard C code specify GPL-2.0-only. Keep the GPL-2.0-or-later notice
  and attribution in [sha.h](stage1/sha.h), adapted from the pinned
  U-Boot source. The root selector, early USB script, policy and service
  templates have no separate license declaration.
* **pogo/** — GPL-2.0-only as marked in the Python sources.
* **tools/** — The preparation, build, DT check and test scripts specify
  GPL-2.0-only. The diagnostic helper has no separate license declaration.
* **nixos/media/** — The microphone array, PipeWire bridge and voice
  engine and automatic routing test use [MIT](LICENSES/MIT). The speaker
  volume plugin, speaker and voice filters, their C tests, the volume
  package and the voice filter's graph and package
  use [LGPL-2.1-or-later](LICENSES/LGPL-2.1). The desktop module, test
  shell, library build expression, session control, RAW camera utility and
  standalone build expression use GPL-2.0-only. AudioReach
  topology input uses BSD-3-Clause. External dependencies, including
  the AudioReach macros, keep their own terms.
  The libcamera patches follow the source files they modify. Added
  libcamera code, C++ fixtures and the lifecycle script use
  LGPL-2.1-or-later. The YAML profiles use CC0-1.0. The RAW measurement
  tool and replay script use MIT.
  The optional DP Nix expressions specify GPL-2.0-only. The HiFi UCM
  delta has no separate license declaration. The ACP changes follow
  the [PipeWire 1.6.12 source files](https://gitlab.freedesktop.org/pipewire/pipewire/-/tree/1.6.12/spa/plugins/alsa/acp).
  `acp.c` uses MIT (Wim Taymans, 2020). `alsa-ucm.c` and `alsa-ucm.h` use
  LGPL-2.1-or-later (Wolfson Microelectronics PLC, 2011, and Feng Wei,
  Freescale, 2012). The ALSA plugin follows upstream LGPL terms.
* **nixos/media/iris/** — Keep the FFmpeg 9.1 terms and copyright notices
  of each patched file, including LGPL-2.1-or-later in the V4L2 sources.
  The Firefox expression specifies GPL-2.0-only. The other Nix expressions
  carry no separate license declaration. See the [build notes](nixos/media/iris/).
* **nixos/media/droidloom/** — The patches modify Android files bearing
  the [Apache 2.0](LICENSES/Apache-2.0) notice of the 2026 Denial OS /
  Droidloom Contributors. The separate build and test fixtures have no
  standalone license declaration.
* **Other nixos/ files** — The USB compatibility module, its mock and test script,
  the brightness test and the Python helpers and tests carrying SPDX
  identifiers specify GPL-2.0-only. Other files, including the desktop
  sleep policy and guard, carry no separate license declaration.
  Nixpkgs packages retain their own terms.
* **shell.nix** and project documentation — The source project supplied no
  separate license for these files. No additional license is asserted here.

Local reference texts are available for [GPL-2.0](LICENSES/GPL-2.0),
[BSD-2-Clause](LICENSES/BSD-2-Clause), [BSD-3-Clause](LICENSES/BSD-3-Clause)
and [BSD-3-Clause-Clear](LICENSES/BSD-3-Clause-Clear). Firmware names and
digests are compatibility checks. No firmware is distributed here.
