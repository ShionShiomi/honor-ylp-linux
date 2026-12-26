# SPDX-License-Identifier: GPL-2.0-only
# Pair the external codec library only. Keep the upstream bundled codecs.
pkgs:
let
  wrap = pkgs.wrapFirefox.override { ffmpeg_9 = import ./default.nix pkgs; };
in
assert pkgs.lib.versionAtLeast pkgs.firefox-unwrapped.version "153.1";
wrap pkgs.firefox-unwrapped { }
