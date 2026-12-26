# SPDX-License-Identifier: GPL-2.0-only
# Apply HiFi.patch to the desktop's existing YLP-W00-Mic1 UCM2 tree.
{ config, lib, pkgs, ... }:
let
  pipewire = config.services.pipewire.package;
  alsaSpa = pkgs.callPackage ./. { inherit pipewire; };
in {
  services.pipewire.enable = true;
  services.pipewire.wireplumber.enable = true;

  # WirePlumber instantiates ACP. Preserve PipeWire's camera and fallback paths.
  systemd.user.services.wireplumber.environment.SPA_PLUGIN_DIR = lib.mkForce (
    "${alsaSpa}:" + (config.systemd.user.services.pipewire.environment.SPA_PLUGIN_DIR
      or "${pipewire}/lib/spa-0.2")
  );
}
