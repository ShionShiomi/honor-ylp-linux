# SPDX-License-Identifier: GPL-2.0-only
let
  guest = import (import ../shell.nix).nixpkgsSource { system = "aarch64-linux"; };
in {
  busybox = guest.pkgsStatic.busybox;
  inherit (guest) dropbear glibc libxcrypt zlib;
}
