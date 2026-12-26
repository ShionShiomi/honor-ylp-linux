# SPDX-License-Identifier: GPL-2.0-only
let
  base = import ../shell.nix;
  pkgs = import base.nixpkgsSource {};
  cross = pkgs.pkgsCross.aarch64-multiplatform-musl.stdenv.cc;
in pkgs.mkShell {
  inputsFrom = [ base ];
  TARGET_CC = if pkgs.stdenv.hostPlatform.isAarch64
    then "${pkgs.pkgsMusl.stdenv.cc}/bin/cc"
    else "${cross}/bin/aarch64-unknown-linux-musl-gcc";
}
