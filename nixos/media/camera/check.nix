# Local build, synthetic session bus and no camera access.
{ src ? (import ../../../shell.nix).nixpkgsSource }:
let
  pkgs = import src {};
  camera = import ../ylp-camera.nix {
    inherit pkgs;
    inherit (pkgs) lib;
    config.services.pipewire.package = pkgs.pipewire;
  };
  env = camera.systemd.user.services.wireplumber.environment;
  soft = builtins.head camera.environment.systemPackages;
  sources = ./.;
  session = import (sources + "/apps/session-check.nix") { inherit pkgs soft; };
  cli = builtins.elemAt camera.environment.systemPackages 3;
in assert pkgs.libcamera.version == "0.8.0";
pkgs.runCommand "ylp-camera-experience-check" {
  nativeBuildInputs = [ pkgs.stdenv.cc pkgs.pkg-config pkgs.patch ];
  buildInputs = [ soft ];
} ''
  set -eu
  mkdir "$out"
  cat ${session} | tee "$out/session"
  cp -r ${soft.src} source
  chmod -R u+w source
  cd source
  patch -p1 --fuzz=0 < ${sources}/apps/apps.patch
  patch -p1 --fuzz=0 < ${sources}/focus/focus.patch
  "$CXX" -std=c++20 -O2 -Wall -Wextra -Werror -UNDEBUG \
    -Isrc/libcamera/pipeline/simple ${sources}/focus/test.cpp \
    -o test-af $(pkg-config --cflags --libs libcamera)
  ./test-af > "$out/af"
  cat "$out/af"
  ipa=${env.LIBCAMERA_IPA_MODULE_PATH}/ipa_softisp.so
  test -s "$ipa.sign"
  for sensor in Ov08x40 Ov13b10 Sc202cs; do
    grep -aFq "CameraSensorHelper$sensor" "$ipa"
  done
  d="${env.SPA_PLUGIN_DIR}"
  f="''${d%%:*}/libcamera/libspa-libcamera.so"
  ${pkgs.glibc.bin}/bin/ldd "$f" > "$out/links"
  for lib in libcamera libcamera-base; do
    grep -F "${soft}/lib/$lib.so.0.8" "$out/links"
  done
  if grep -F 'not found' "$out/links"; then exit 1; fi
  ${cli}/bin/ylp-camera --self-test
  ln -s "${soft}" "$out/libcamera"
  ln -s "${cli}/bin/ylp-camera" "$out/ylp-camera"
  ln -s "$f" "$out/spa"
''
