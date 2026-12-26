# SPDX-License-Identifier: GPL-2.0-only
let
  base = import ../../shell.nix;
  pkgs = import base.nixpkgsSource {};
in pkgs.mkShell {
  inputsFrom = [ base ];
  packages = with pkgs; [ e2fsprogs rustc-unwrapped rust-bindgen-unwrapped rustfmt ];
  inherit (base) TARGET_CLANG LC_ALL;
  RUST_LIB_SRC = pkgs.rustPlatform.rustLibSrc;
  LIBCLANG_PATH = "${pkgs.llvmPackages_21.libclang.lib}/lib";
}
