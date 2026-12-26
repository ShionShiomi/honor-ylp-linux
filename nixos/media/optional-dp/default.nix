# SPDX-License-Identifier: GPL-2.0-only
# Only the ALSA SPA plugin changes. Use the matching distribution mixer profiles.
{ stdenv, pipewire, meson, ninja, pkg-config, python3, alsa-lib, systemdLibs }:
assert pipewire.version == "1.6.12";
stdenv.mkDerivation {
  pname = "ylp-alsa-spa";
  inherit (pipewire) src version;
  nativeBuildInputs = [ meson ninja pkg-config python3 ];
  buildInputs = [ alsa-lib systemdLibs ];
  patches = [ ./optional-dp.patch ];
  patchFlags = [ "-p1" "--fuzz=0" ];
  mesonFlags = [
    "-Dauto_features=disabled" "-Ddbus=disabled" "-Dflatpak=disabled"
    "-Dtests=disabled" "-Dexamples=disabled" "-Dsession-managers="
    "-Dalsa=enabled" "-Dudev=enabled" "-Dcompress-offload=enabled"
    "-Dudevrulesdir=lib/udev/rules.d"
  ];
  buildPhase = ''ninja -j"$NIX_BUILD_CORES" spa/plugins/alsa/libspa-alsa.so'';
  installPhase = ''
    install -Dm755 spa/plugins/alsa/libspa-alsa.so "$out/alsa/libspa-alsa.so"
    ln -s ${pipewire}/share "$out/share"
  '';
}
