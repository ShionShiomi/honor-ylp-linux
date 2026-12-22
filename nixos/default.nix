{ nixpkgs ? (import ../shell.nix).nixpkgsSource
, buildSystem ? builtins.currentSystem
, shioMcp ? false
, shioYlpReadiness ? false
, shioDenial ? false
, shioDenialAssets ? null
}:
let
  system = import (nixpkgs + "/nixos/lib/eval-config.nix") {
    system = "aarch64-linux";
    modules = [
      ./configuration.nix
      ./shioos/module.nix
      ./shioos/desktop.nix
      ({ lib, pkgs, ... }: {
        programs.shioObserver = {
          enable = shioMcp;
          ylpReadiness = shioYlpReadiness;
          package = lib.mkIf shioMcp (host.callPackage ./shioos/package.nix {
            inherit (pkgs) python3;
            withYlpReadiness = shioYlpReadiness;
          });
        };
        programs.shioDesktop = {
          enable = shioDenial;
          package = lib.mkIf shioDenial (import ./shioos/denial-package.nix {
            inherit nixpkgs buildSystem;
            system = pkgs.stdenv.hostPlatform.system;
            localAssets = shioDenialAssets;
          });
        };
      })
    ];
  };
  toplevel = system.config.system.build.toplevel;
  host = import nixpkgs { system = buildSystem; };
in {
  inherit toplevel;
  rootfs = host.callPackage (nixpkgs + "/nixos/lib/make-ext4-fs.nix") {
    storePaths = [ toplevel ];
    volumeLabel = "YLP-ROOTFS";
    populateImageCommands = ''
      cd files
      mkdir -p dev etc nix/var/nix/profiles proc run sbin sys tmp var
      chmod 1777 tmp
      touch etc/NIXOS
      ln -s ${toplevel}/init init
      ln -s ${toplevel}/init sbin/init
      ln -s ${toplevel} nix/var/nix/profiles/system
    '';
  };
}
