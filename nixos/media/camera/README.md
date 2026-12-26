# YLP-W00 camera module

Import [ylp-camera.nix](../ylp-camera.nix) into a NixOS desktop with a
working camera portal backend. Use the module with the integrated CAMSS
device tree and working sensor power, clock and firmware providers.
The public base DTB alone cannot enable capture. The default minimal
NixOS example omits this module.

The module supplies Snapshot, V4L2 tools, the RAW client, libcamera
0.8.0, the signed CPU SoftISP and WirePlumber routing rules. PipeWire
and WirePlumber use the same private libcamera build. The SPA change
is limited to the camera plugin. A different libcamera version requires
a fresh patch and ABI review before updating.

| Sensor | Fixed RAW10 | Profile | Focus |
| --- | --- | --- | --- |
| OV08X40 front | 1920 × 1200 | [Estimated](tuning/ov08x40.yaml) | Fixed |
| OV13B10 main | 4208 × 3120 | [Estimated](tuning/ov13b10.yaml) | GT9772 |
| SC202CS macro | 1600 × 1200 | [Estimated](tuning/sc202cs.yaml) | Fixed |

These modes have a measured BGGR mosaic. Recheck pixel phase after
changing crop, flip or mode. The legacy workaround matches the board's
sensor paths and previous metadata. Newly reported BGGR passes through.
The module uses automatic exposure and analogue gain, grey-world white
balance, interpolated color matrices and gain-dependent spatial denoise.
Main AF uses bounded contrast scans and the lens driver's EEPROM range.
Flash support is deferred. Keep both PMIC and lamp disabled.

## Native offline checks

Start in the host shell at the repository root. The replay uses
`nix-store` to look up the native libcamera outputs. Pass its directory
into the pinned compiler shell along with the derivation path.

```sh
work_camera=$(mktemp -d)
nix-build nixos/media/camera/check.nix -o "$work_camera/check"
drv=$(nix-store -q --deriver "$(readlink -f "$work_camera/check/libcamera")")
nix_bin=$(dirname "$(command -v nix-store)")
export drv nix_bin
nix-shell --pure --keep drv --keep nix_bin --run '
  set -eu
  export PATH="$PATH:$nix_bin"
  bash nixos/media/camera/tuning/replay.sh "$drv"
  python3 -IB nixos/media/camera/tuning/measure.py --self-test
  bash nixos/media/camera/apps/lifecycle.sh "$(mktemp -d)/result"
'
```

## Minimum hardware pass

1. Use a moving target in landscape. Start Snapshot, switch front → main
   → macro → main and decode a saved photo from each camera. Verify one
   active source at a time. Close and reopen, then check for idle resources.
2. Use the same card with neutral grey, reference colors and fine detail
   in warm light and daylight. Record the light, exposure, gain, RAW and
   matched dark frames. Check recovery from a brief light change and compare
   noise reduction on and off at fixed exposure and gain. Compare main
   focus at about 30 cm and 2 m. See [the measurement tool](tuning/measure.py).
3. Where suspend is supported, check that locking stops the stream, then
   suspend and resume. After unlock, verify fresh frames, focus, a new photo
   and resource release. A closed app must stay closed.

See [the device results](../../../docs/hardware.md#cameras) for the tests
already performed. Keep `calibration: estimated` until measured profiles
have been independently validated.
