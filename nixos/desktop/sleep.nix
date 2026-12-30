{ pkgs, lib, ... }:
let
  # GSD combines the user and static accelerators, and inhibits logind.
  # Keep the normal Super+L and XF86ScreenSaver bindings.
  locked = settings: {
    inherit settings;
    locks = lib.concatLists (lib.mapAttrsToList (section: keys:
      map (key: "/${section}/${key}") (builtins.attrNames keys)) settings);
  };
  userPolicy = settings: let db = locked settings; in db // {
    # GNOME Settings owns the session idle policy. Keep key bindings locked.
    locks = builtins.filter (key: !(lib.hasPrefix
      "/org/gnome/settings-daemon/plugins/power/sleep-inactive-" key)) db.locks;
  };
  policy = {
    "org/gnome/settings-daemon/plugins/power" = {
      power-button-action = "nothing";
      sleep-inactive-ac-type = "nothing";
      sleep-inactive-battery-type = "nothing";
    };
    "org/gnome/settings-daemon/plugins/media-keys" = {
      power = [ "" ];
      power-static = [ "" ];
      screensaver-static = [ "XF86ScreenSaver" "XF86PowerOff" ];
    };
  };
in {
  services.displayManager.gdm.autoSuspend = false;
  programs.dconf.profiles = {
    gdm.databases = lib.mkBefore [ (locked policy) ];
    user.databases = [ (userPolicy (policy // {
      "org/gnome/settings-daemon/plugins/power" =
        policy."org/gnome/settings-daemon/plugins/power";
      "org/gnome/desktop/lockdown".disable-lock-screen = false;
      "org/gnome/desktop/session".idle-delay = lib.gvariant.mkUint32 600;
      "org/gnome/desktop/screensaver" = {
        lock-enabled = true;
        lock-delay = lib.gvariant.mkUint32 0;
      };
    })) ];
  };
  services.logind.settings.Login = {
    SleepOperation = "suspend";
    HandlePowerKey = "ignore";
    HandlePowerKeyLongPress = "ignore";
    HandleLidSwitch = "ignore";
    HandleLidSwitchExternalPower = "ignore";
    HandleLidSwitchDocked = "ignore";
    HandleSuspendKey = "lock";
    HandleHibernateKey = "lock";
    IdleAction = "ignore";
  };
  systemd.sleep.settings.Sleep = {
    AllowSuspend = true;
    SuspendState = "freeze";
    AllowHibernation = false;
    AllowHybridSleep = false;
    AllowSuspendThenHibernate = false;
  };
  systemd.services.systemd-suspend = {
    path = [ pkgs.systemd ];
    # Keep the vendor oneshot as the sole writer. system-sleep hooks cannot
    # veto entry and run after systemd attempts to freeze user.slice.
    serviceConfig = {
      RuntimeDirectory = "ylp-sleep";
      RuntimeDirectoryMode = "0700";
      ExecStartPre = "${pkgs.python3}/bin/python3 ${./sleep.py} prepare";
      ExecStopPost = "${pkgs.python3}/bin/python3 ${./sleep.py} finish";
    };
  };
}
