{ config, lib, pkgs, ... }:
let
  cfg = config.programs.shioDesktop;
  tablet = cfg.profile == "ylp-w00";
  seatGroup = "shio-denial-seat";
in
{
  options.programs.shioDesktop = {
    enable = lib.mkEnableOption "the Denial Wayland session for the ShioOS stage-2 profile";
    profile = lib.mkOption {
      type = lib.types.enum [ "appliance" "ylp-w00" ];
      default = "appliance";
      description = "Use seatd in the headless test appliance or logind alongside GNOME on YLP-W00.";
    };
    package = lib.mkOption {
      type = lib.types.package;
      default = import ./denial-package.nix {
        nixpkgs = pkgs.path;
        system = pkgs.stdenv.hostPlatform.system;
        buildSystem = pkgs.stdenv.buildPlatform.system;
        inherit (cfg) profile;
      };
      description = "The pinned Denial compatibility package and registered session.";
    };
  };
  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ cfg.package ];
    environment.etc."shio/desktop".text = if tablet then "gnome\ndenial\ndenial-touch\n" else "denial\n";
    services.displayManager.sessionPackages = [ cfg.package ];
    # xdg.portal.extraPortals registers the user units and D-Bus files on YLP.
    systemd.packages = lib.mkIf (!tablet) [ cfg.package ];
    services.dbus.packages = lib.mkIf (!tablet) [ cfg.package ];
    hardware.graphics.enable = true;
    fonts.fontconfig.enable = true;
    fonts.packages = [ pkgs.dejavu_fonts ];

    # Access to the seat broker is explicit; this module adds no group member.
    # No getty, user, greeter, login policy or privileged model service is added.
    services.seatd = lib.mkIf (!tablet) {
      enable = true;
      group = seatGroup;
    };
    users.groups."shio-denial-seat" = lib.mkIf (!tablet) { };

    assertions = lib.optionals tablet [
      {
        assertion = pkgs.stdenv.hostPlatform.isAarch64
          && (cfg.package.shioProfile or null) == "ylp-w00";
        message = "The YLP-W00 session requires the ARM64 Denial package with logind support.";
      }
      {
        assertion = config.services.displayManager.gdm.enable
          && config.services.desktopManager.gnome.enable
          && lib.elem config.services.displayManager.defaultSession [
            "gnome" "denial" "denial-touch"
          ];
        message = "The YLP-W00 preview needs the existing GDM login and GNOME installed; the default session must be gnome, denial, or denial-touch.";
      }
    ];
    xdg.portal = lib.mkIf tablet {
      enable = true;
      extraPortals = [ cfg.package pkgs.xdg-desktop-portal-gtk ];
      # Scope routing to Denial. The tablet's GNOME preferences stay intact.
      config.denial = {
        default = [ "gtk" ];
        "org.freedesktop.impl.portal.Settings" = [ "denial" "gtk" ];
        "org.freedesktop.impl.portal.Access" = [ "denial" "gtk" ];
        "org.freedesktop.impl.portal.AppChooser" = [ "denial" "gtk" ];
        "org.freedesktop.impl.portal.FileChooser" = [ "denial" "gtk" ];
        "org.freedesktop.impl.portal.Inhibit" = "denial";
      };
    };
  };
}
