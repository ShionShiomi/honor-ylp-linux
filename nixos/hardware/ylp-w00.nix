{ lib, ... }:
{
  nixpkgs.hostPlatform = lib.mkDefault "aarch64-linux";
  hardware.deviceTree.name = lib.mkDefault "qcom/kaanapali-honor-ylp-w00.dtb";

  # ABL and EFISP load the kernel and DTB from the board boot image.
  boot.loader.grub.enable = lib.mkDefault false;
  boot.loader.systemd-boot.enable = lib.mkDefault false;
  boot.loader.efi.canTouchEfiVariables = lib.mkDefault false;
}
