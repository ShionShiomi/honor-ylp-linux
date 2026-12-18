# Licensing by directory

This collection has no single repository-wide license. Keep the original
notices, copyright lines and SPDX identifiers with each file.

* **board/** — Ten DTS/DTSI files specify BSD-3-Clause.
  `honor-ylp-w00-reserved.dtsi` has no standalone SPDX declaration.
  It is included as Linux board source under the kernel's default
  GPL-2.0-only terms. No separate BSD grant is asserted for that file.
* **kernel/** — Apply patches under the terms of each affected Linux file.
  The upstream [COPYING](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/COPYING?h=v7.4-rc6)
  and LICENSES directory explain the kernel default and exceptions.
  Preserve dual-license choices in bindings, BSD-3-Clause-Clear in wireless
  code and GPL version choices where specified. The config, series and
  checksums describe the build. [CREDITS](kernel/CREDITS) records original
  authors and trailers for third-party contributions. Those reviews and
  sign-offs apply to the original changes only.
* **pogo/** — GPL-2.0-only as marked in the Python sources.
* **tools/** — The build and preparation scripts specify GPL-2.0-only.
  The diagnostic helper has no separate license declaration in its source.
* **nixos/**, **shell.nix** and project documentation — The source project
  supplied no separate license for these files. No additional license is
  asserted here. Nixpkgs packages retain their own terms.

Local reference texts are available for [GPL-2.0](LICENSES/GPL-2.0),
[BSD-2-Clause](LICENSES/BSD-2-Clause), [BSD-3-Clause](LICENSES/BSD-3-Clause)
and [BSD-3-Clause-Clear](LICENSES/BSD-3-Clause-Clear). Firmware names and
digests are compatibility checks. No firmware is distributed here.
