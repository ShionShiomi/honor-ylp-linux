# YLP-W00 internal speaker volume

The [ylp_media plugin](curve.c) maps the desktop slider to digital amplitude
before the stereo [ylp_tone filter](tone.c). Each channel has its own plugin
instance. The [PipeWire graph fragment](volume.json) uses cubic scaling to
recover the slider position from the channel volume. Apply the curve once
on the internal speaker sink. Keep external outputs and capture unchanged.

For a slider position x between 0 and 0.5, the gain is
`x² / (1 + 200 x² (1 − 2x)³)`. It joins the old square law at 50% with
matching slope and curvature. Mute gives zero, and gain is capped at unity.
The default desktop key step on the test tablet was six percentage points.
The first increase from 6% to 12% now adds 8.41 dB, down from 12.04 dB.

| Slider | Previous gain | New gain | Change |
| ---: | ---: | ---: | ---: |
| 6% | 0.003600 | 0.002415 | −3.47 dB |
| 10% | 0.010000 | 0.004941 | −6.12 dB |
| 12% | 0.014400 | 0.006360 | −7.10 dB |
| 18% | 0.032400 | 0.012006 | −8.62 dB |
| 20% | 0.040000 | 0.014663 | −8.72 dB |
| 30% | 0.090000 | 0.041822 | −6.66 dB |
| 50% | 0.250000 | 0.250000 | 0 dB |
| 100% | 1.000000 | 1.000000 | 0 dB |

## Build and test

From the repository root, run the following command to build the plugin
and exercise its [LADSPA entry points](test-curve.c) on a native host.

```sh
nix-build --no-out-link -E 'let pkgs = import (import ./shell.nix).nixpkgsSource {}; in (pkgs.callPackage ./nixos/media {}).volumeCurve'
```

The full media package also exposes `lib/ladspa/ylp_media.so`. On an
integrated system with the existing YLP stereo graph, replace the old
ylp_media package in `services.pipewire.extraLadspaPackages` with
`(pkgs.callPackage ./nixos/media/speaker/curve.nix {})`. The relative
path assumes a module at the repository root. Keep both left and right
volume nodes before ylp_tone. The fragment shows only the volume stage.
The speaker driver, protection and calibration must already be in place.

Both x86-64 and ARM64 builds passed the 65,537-position test. A separate
comparison of the two ARM64 binaries confirmed identical output from 50%
through 100%. The tablet loaded the new plugin and retained its previous
slider and mute state. A private PipeWire graph with a null sink covered
channel controls, mute, mode switching and reopening. The table shows
digital gain before the tone filter. Acoustic output was not measured.
