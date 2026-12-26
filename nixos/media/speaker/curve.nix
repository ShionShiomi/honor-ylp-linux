# SPDX-License-Identifier: LGPL-2.1-or-later
{ stdenv, pipewire }:
stdenv.mkDerivation {
  pname = "ylp-media";
  version = "2";
  dontUnpack = true;
  buildPhase = ''
    runHook preBuild
    export LADSPA_INCLUDE=${pipewire.src}/spa/plugins/filter-graph
    $CC -I"$LADSPA_INCLUDE" -std=c11 -O2 -Wall -Wextra -Werror -fPIC -shared \
      ${./curve.c} -Wl,-z,defs -o ylp_media.so
    runHook postBuild
  '';
  doCheck = stdenv.buildPlatform.canExecute stdenv.hostPlatform;
  checkPhase = ''
    runHook preCheck
    $CC -I"$LADSPA_INCLUDE" -std=c11 -O2 -Wall -Wextra -Werror \
      ${./test-curve.c} ./ylp_media.so -lm -o curve-test
    ./curve-test
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 ylp_media.so "$out/lib/ladspa/ylp_media.so"
    runHook postInstall
  '';
}
