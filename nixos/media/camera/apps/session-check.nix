# Native-only. Use private libcamera headers from the same source as the IPA.
{ pkgs, soft }:
pkgs.runCommand "ylp-camera-session-check" {
  nativeBuildInputs = [ pkgs.stdenv.cc pkgs.pkg-config pkgs.dbus pkgs.patch ];
  buildInputs = [ soft pkgs.systemdLibs ];
} ''
  set -eu
  cp -r ${soft.src} source
  chmod -R u+w source
  cd source
  patch -p1 --fuzz=0 < ${./apps.patch}
  "$CXX" -std=c++20 -Wall -Wextra -Werror -UNDEBUG -DLIBCAMERA_BASE_PRIVATE \
    -Isrc/libcamera/pipeline/simple -Iinclude ${./session-test.cpp} \
    -pthread -o session-test $(pkg-config --cflags --libs libcamera-base libsystemd)
  timeout 10s dbus-run-session --config-file=${pkgs.dbus}/share/dbus-1/session.conf -- env YLP_PRIVATE_BUS=1 ./session-test > "$out"
  grep -F 'PASS session' "$out"
''
