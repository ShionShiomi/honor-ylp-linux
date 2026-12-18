{ nixpkgs ? (import ../shell.nix).nixpkgsSource
, buildSystem ? builtins.currentSystem
}:
let
  system = import (nixpkgs + "/nixos/lib/eval-config.nix") {
    system = "aarch64-linux";
    modules = [ ./configuration.nix ];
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
