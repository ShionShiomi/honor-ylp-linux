# Import alongside the existing YLP-W00 GNOME configuration.
{ ... }:
{
  imports = [ ./desktop.nix ./input-method.nix ];
  programs.shioDesktop = {
    enable = true;
    profile = "ylp-w00";
  };
}
