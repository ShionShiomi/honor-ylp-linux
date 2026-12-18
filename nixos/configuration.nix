{ modulesPath, pkgs, ... }:
{
  imports = [
    ./hardware/ylp-w00.nix
    "${modulesPath}/profiles/image-based-appliance.nix"
  ];

  networking.hostName = "ylp-w00";
  networking.useDHCP = false;
  system.stateVersion = "26.11";
  # Stage 2 is observed through the boot test. Keep all login passwords locked.
  users.allowNoPasswordLogin = true;
  users.users.root.hashedPassword = "!";

  # This derivation delivers stage 2. The caller supplies the kernel and stage 1.
  boot.kernel.enable = false;
  boot.initrd.enable = false;
  hardware.deviceTree.enable = false;
  boot.loader.external = {
    enable = true;
    installHook = "${pkgs.coreutils}/bin/true";
  };

  fileSystems."/" = {
    device = "/dev/disk/by-label/YLP-ROOTFS";
    fsType = "ext4";
  };
}
