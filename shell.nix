# Native AArch64 or x86-64 build host, always targeting ARM64 Linux.
let
  revision = "c555305170f8bdcc9d420912c04cdf3d6d61d08c";
  source = builtins.fetchTarball {
             name = "source";
             url = "https://github.com/NixOS/nixpkgs/archive/${revision}.tar.gz";
             sha256 = "sha256-P2MPChVGraSc3Lt8RCUpTwu07reSinLxqmVV/rzq2io=";
           };
  pkgs = import source {};
  rust = builtins.getEnv "YLP_WAYDROID" == "1";
  llvm = pkgs.llvmPackages_21;
in pkgs.mkShell {
  passthru.nixpkgsSource = source;
  # Nix compiler wrappers must preserve UTF-8 project paths in pure shells.
  LC_ALL = "C.UTF-8";
  packages = with pkgs; [
    python3 llvm.clang llvm.llvm llvm.lld gnumake gcc bc bison flex pkg-config
    openssl elfutils dtc patch git kmod
    perl which file
  ] ++ pkgs.lib.optionals rust [ rustc-unwrapped rust-bindgen-unwrapped rustfmt ];
  RUST_LIB_SRC = pkgs.lib.optionalString rust pkgs.rustPlatform.rustLibSrc;
  LIBCLANG_PATH = pkgs.lib.optionalString rust "${llvm.libclang.lib}/lib";
  TARGET_CLANG = "${llvm.clang-unwrapped}/bin/clang";
  LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [ pkgs.openssl pkgs.elfutils ];
}
