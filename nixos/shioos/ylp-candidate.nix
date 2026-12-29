# Build or evaluate a candidate without switching profiles or changing fs18.
{ nixpkgs ? <nixpkgs>
, configuration ? /etc/nixos/configuration.nix
, localAssets ? null
}:
let
  system = "aarch64-linux";
  package = import ./denial-package.nix {
    inherit nixpkgs system localAssets;
    profile = "ylp-w00";
  };
  eval = extra: (import (nixpkgs + "/nixos/lib/eval-config.nix") {
    inherit system;
    modules = [ configuration ] ++ extra;
  }).config;
  original = eval [ ];
  candidate = eval [
    ./ylp-denial.nix
    { programs.shioDesktop.package = package; }
  ];
  sessions = cfg: cfg.services.displayManager.sessionData.sessionNames;
  accounts = cfg: builtins.mapAttrs (_: u: {
    inherit (u) uid group extraGroups hashedPasswordFile;
  }) cfg.users.users;
  boardUnits = cfg: builtins.filter
    (name: builtins.match "ylp-.*" name != null)
    (builtins.attrNames cfg.systemd.services);
in {
  inherit package;
  inherit (candidate.system.build) toplevel;
  desktops = candidate.services.displayManager.sessionData.desktops;
  audit =
    assert candidate.services.displayManager.defaultSession == "gnome";
    assert candidate.services.displayManager.gdm.enable;
    assert candidate.services.desktopManager.gnome.enable;
    assert builtins.elem "gnome" (sessions candidate);
    assert builtins.elem "denial" (sessions candidate);
    assert builtins.elem "denial-touch" (sessions candidate);
    assert builtins.all (s: builtins.elem s (sessions candidate)) (sessions original);
    assert original.services.displayManager.autoLogin == candidate.services.displayManager.autoLogin;
    assert !candidate.services.seatd.enable;
    assert !(candidate.users.groups ? shio-denial-seat);
    assert accounts original == accounts candidate;
    assert original.services.openssh.enable == candidate.services.openssh.enable;
    assert original.networking.hostName == candidate.networking.hostName;
    assert original.services.udisks2.enable == candidate.services.udisks2.enable;
    assert original.system.name == candidate.system.name;
    assert !candidate.boot.kernel.enable && !candidate.boot.initrd.enable;
    assert original.boot.loader.external.installHook == candidate.boot.loader.external.installHook;
    assert boardUnits original == boardUnits candidate;
    assert candidate.systemd.services ? ylp-touch;
    assert (original.xdg.portal.config.gnome or {}) == (candidate.xdg.portal.config.gnome or {});
    assert candidate.xdg.portal.config.denial."org.freedesktop.impl.portal.Settings" == "denial;gtk";
    {
      target = candidate.nixpkgs.hostPlatform.system;
      sessionsBefore = sessions original;
      sessionsAfter = sessions candidate;
      defaultSession = candidate.services.displayManager.defaultSession;
      seatBackend = "logind";
      inherit (package) upstreamRevision;
      accountsUnchanged = true;
      boardServices = boardUnits candidate;
      tabletVerified = false;
    };
}
