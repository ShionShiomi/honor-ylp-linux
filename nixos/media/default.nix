# SPDX-License-Identifier: GPL-2.0-only
# Standalone host build for the media components. No services or device access.
{ stdenv, pkg-config, libcamera, pipewire, rnnoise, pffft, python3, callPackage }:
let
  voiceFilter = callPackage ./auto {};
  volumeCurve = callPackage ./speaker/curve.nix {};
in
assert rnnoise.version == "0.2";
stdenv.mkDerivation {
  name = "ylp-media-components";
  src = ./.;
  passthru = { inherit voiceFilter volumeCurve; };
  nativeBuildInputs = [ pkg-config ];
  buildInputs = [ libcamera pipewire rnnoise pffft ];
  nativeCheckInputs = [ python3 ];
  buildPhase = ''
    runHook preBuild
    $CXX -std=c++20 -O2 -pthread ylp-camera.cpp -o ylp-camera $(pkg-config --cflags --libs libcamera)
    $CC -std=gnu11 -O2 array/pipewire/source.c -o ylp-pw-source $(pkg-config --cflags --libs libpipewire-0.3) -lm
    $CC -std=c11 -O2 voice/{main,voice,spectral,level}.c -o ylp-voice -lpffft -lrnnoise -lm
    export LADSPA_INCLUDE=${pipewire.src}/spa/plugins/filter-graph
    $CC -I"$LADSPA_INCLUDE" -std=c11 -O2 -shared -fPIC speaker/tone.c -o ylp_tone.so -Wl,-z,defs -lm
    runHook postBuild
  '';
  doCheck = stdenv.buildPlatform.canExecute stdenv.hostPlatform;
  checkPhase = ''
    runHook preCheck
    ./ylp-camera --self-test
    python3 -IB array/test.py array/capture.py array/analyze.py
    $CC -std=c11 -O2 voice/{level-test,level}.c -o level-test -lm
    ./level-test
    $CC -I"$LADSPA_INCLUDE" -std=c11 -O2 speaker/test.c ./ylp_tone.so -o tone-test -lm
    LD_LIBRARY_PATH="$PWD" ./tone-test
    $CC -I"$LADSPA_INCLUDE" -std=c11 -O2 speaker/test-profile.c -o profile-test -lm
    ./profile-test
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 -t "$out/bin" ylp-camera ylp-pw-source ylp-voice
    install -Dm755 ylp_tone.so "$out/lib/ladspa/ylp_tone.so"
    install -Dm644 -t "$out/share/ylp" array/{capture,analyze}.py speaker/control.sh ylp.m4
    install -Dm644 ${pffft}/include/pffft/pffft.h "$out/share/licenses/ylp/pffft.h"
    ln -s ${volumeCurve}/lib/ladspa/ylp_media.so "$out/lib/ladspa/ylp_media.so"
    ln -s ${voiceFilter}/lib/ladspa/ylp_voice.so "$out/lib/ladspa/ylp_voice.so"
    runHook postInstall
  '';
}
