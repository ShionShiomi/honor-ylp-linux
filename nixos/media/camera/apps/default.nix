# Only the three internal CAMSS cameras share the same capture engine.
# WirePlumber names libcamera nodes before applying monitor.libcamera.rules.
{ ... }:
let
  camera = path: label: {
    matches = [{
      "factory.name" = "api.libcamera.source";
      "api.libcamera.path" = "/base/soc@0/${path}/camera@36";
    }];
    actions.update-props = {
      "node.description" = "YLP-W00 ${label}";
      "node.nick" = label;
      # The default false keeps the previous sensor running during a switch.
      "node.pause-on-idle" = true;
      "session.suspend-timeout-seconds" = 0.25;
    };
  };
in {
  services.pipewire.wireplumber.extraConfig."61-ylp-camera-idle"."monitor.libcamera.rules" = [
    (camera "geniqup@8c0000/i2c@880000" "Front (OV08X40)")
    (camera "cci@941b000/i2c-bus@1" "Main (OV13B10)")
    (camera "cci@941d000/i2c-bus@0" "Macro (SC202CS)")
  ];
}
