# Denial 触控键盘的输入法支持。
# Denial 的 shell 键盘通过 fcitx5 的 virtualkeyboard 插件显示候选词和转发按键；
# 这里只在 Denial 会话启动 fcitx5，GNOME 原有的 IBus 会话保持不变。
{ config, lib, pkgs, ... }:
let
  enabled = config.programs.shioDesktop.enable
    && config.programs.shioDesktop.profile == "ylp-w00";
  fcitx5 = pkgs.qt6Packages.fcitx5-with-addons.override {
    withConfigtool = false;
    addons = [
      (pkgs.fcitx5-rime.override {
        rimeDataPkgs = [ pkgs.rime-data pkgs.rime-ice ];
      })
    ];
  };
in
{
  imports = [ ./desktop.nix ];

  config = lib.mkIf enabled {
    environment.systemPackages = [ fcitx5 ];

    environment.etc = {
      # 包自带的 fcitx5 自启会对所有桌面生效；这里隐藏它，改用仅限 Denial 的条目。
      "xdg/autostart/org.fcitx.Fcitx5.desktop".text = ''
        [Desktop Entry]
        Type=Application
        Name=Fcitx 5
        Hidden=true
      '';
      "xdg/autostart/shio-denial-fcitx5.desktop".text = ''
        [Desktop Entry]
        Type=Application
        Name=Fcitx 5 (Denial)
        Exec=${fcitx5}/bin/fcitx5
        NoDisplay=true
        OnlyShowIn=Denial;
      '';
      "xdg/fcitx5/profile".text = ''
        [Groups/0]
        Name=Default
        Default Layout=us
        DefaultIM=rime

        [Groups/0/Items/0]
        Name=keyboard-us
        Layout=

        [Groups/0/Items/1]
        Name=rime
        Layout=

        [GroupOrder]
        0=Default
      '';
      # IBus 的自动启动条目原本会进入所有非 GNOME/KDE 会话，包括 Denial。
      # GNOME 自己的 org.freedesktop.IBus.session.GNOME.service 不受影响。
      "xdg/autostart/ibus-daemon.desktop" = lib.mkIf (config.i18n.inputMethod.type == "ibus") {
        text = ''
          [Desktop Entry]
          Name=IBus
          Type=Application
          Exec=${config.i18n.inputMethod.package}/bin/ibus-daemon --daemonize --xim
          NotShowIn=GNOME;KDE;Denial;
        '';
      };
    };
  };
}
