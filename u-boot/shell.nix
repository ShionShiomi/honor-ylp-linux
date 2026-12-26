let
  base = import ../shell.nix;
  pkgs = import base.nixpkgsSource {};
  cc = pkgs.pkgsCross.aarch64-multiplatform-musl.stdenv.cc;
in pkgs.mkShell {
  inputsFrom = [ base ];
  packages = with pkgs; [ freetype inter gnutls libuuid swig xxd util-linux python3Packages.setuptools ];
  INTER_FONT = "${pkgs.inter}/share/fonts/truetype/InterVariable.ttf";
  CROSS_COMPILE = "${cc}/bin/aarch64-unknown-linux-musl-";
  LC_ALL = "C.UTF-8";
}
