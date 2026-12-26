# The system PipeWire and WirePlumber packages retain their normal SPA and audio ABI.
{ config, lib, pkgs, ... }:
let
  camera = pkgs.libcamera;
  # Keep IPA, CPU debayer and SPA on one build with the distribution signing hooks.
  soft = camera.overrideAttrs (old: {
    pname = "ylp-camera-ipa";
    mesonFlags = old.mesonFlags ++ [ "-Dipas=softisp" ];
    buildInputs = (old.buildInputs or []) ++ [ pkgs.systemdLibs ];
    postPatch = (old.postPatch or "") + ''
      echo 'c237d3ce229bda4f83d55490cdb2308a4ed9570943c618ac38f0c85cf4e2a5e5  src/libcamera/pipeline/simple/simple.cpp' | sha256sum -c -
      patch -p1 --fuzz=0 < ${./camera/apps/apps.patch}
      patch -p1 --fuzz=0 < ${./camera/focus/focus.patch}
      patch -p1 --fuzz=0 < ${./camera/tuning/tuning.patch}
      install -m644 ${./camera/tuning/ov08x40.yaml} src/ipa/softisp/data/ov08x40.yaml
      install -m644 ${./camera/tuning/ov13b10.yaml} src/ipa/softisp/data/ov13b10.yaml
      install -m644 ${./camera/tuning/sc202cs.yaml} src/ipa/softisp/data/sc202cs.yaml
      substituteInPlace src/ipa/libipa/camera_sensor_helper.cpp \
        --replace-fail 'class CameraSensorHelperVd55g1 : public CameraSensorHelper' \
        'class CameraSensorHelperOv13b10 : public CameraSensorHelper
      {
      public:
          CameraSensorHelperOv13b10() { gain_ = AnalogueGainLinear{ 1, 0, 0, 128 }; }
      };
      REGISTER_CAMERA_SENSOR_HELPER("ov13b10", CameraSensorHelperOv13b10)

      class CameraSensorHelperSc202cs : public CameraSensorHelper
      {
      public:
          CameraSensorHelperSc202cs() { gain_ = AnalogueGainLinear{ 1, 0, 0, 1024 }; }
      };
      REGISTER_CAMERA_SENSOR_HELPER("sc202cs", CameraSensorHelperSc202cs)

      class CameraSensorHelperVd55g1 : public CameraSensorHelper'
    '';
    postFixup = (old.postFixup or "") + ''
      test -s "$out/lib/libcamera/ipa/ipa_softisp.so"
      test -s "$out/lib/libcamera/ipa/ipa_softisp.so.sign"
      for model in ov08x40 ov13b10 sc202cs; do
        cmp "../src/ipa/softisp/data/$model.yaml" "$out/share/libcamera/ipa/softisp/$model.yaml"
      done
    '';
  });
  env = {
    LIBCAMERA_IPA_MODULE_PATH = "${soft}/lib/libcamera/ipa";
    LIBCAMERA_IPA_CONFIG_PATH = "${soft}/share/libcamera/ipa";
    LIBCAMERA_SOFTISP_MODE = "cpu";
  };
  # Use the same manager in the resident SPA plugin as in cam. Leave all
  # other SPA plugins, audio policy and the global library path untouched.
  spa = "${config.services.pipewire.package}/lib/spa-0.2";
  cameraSpa = pkgs.runCommand "ylp-camera-spa" {
    nativeBuildInputs = [ pkgs.patchelf ];
  } ''
    f="$out/libcamera/libspa-libcamera.so"
    install -Dm755 "${spa}/libcamera/libspa-libcamera.so" "$f"
    for lib in libcamera.so.0.8 libcamera-base.so.0.8; do
      test -f "${soft}/lib/$lib"
      patchelf --print-needed "$f" | grep -Fx "$lib"
      patchelf --replace-needed "$lib" "${soft}/lib/$lib" "$f"
      patchelf --print-needed "$f" | grep -Fx "${soft}/lib/$lib"
    done
  '';
  serviceEnv = env // {
    SPA_PLUGIN_DIR = "${cameraSpa}:${spa}";
    YLP_CAMERA_SESSION = "1";
  };
  raw = pkgs.stdenv.mkDerivation {
    name = "ylp-camera-raw";
    src = ./ylp-camera.cpp;
    dontUnpack = true;
    nativeBuildInputs = [ pkgs.pkg-config ];
    buildInputs = [ soft ];
    buildPhase = ''
      $CXX -std=c++20 -O2 -Wall -Wextra -pthread -x c++ "$src" -x none \
        -o ylp-camera $(pkg-config --cflags --libs libcamera)
    '';
    doCheck = pkgs.stdenv.buildPlatform.canExecute pkgs.stdenv.hostPlatform;
    checkPhase = "./ylp-camera --self-test";
    installPhase = "install -Dm755 ylp-camera $out/bin/ylp-camera";
  };
in {
  imports = [ ./camera/apps/default.nix ];
  assertions = [{
    assertion = camera.version == "0.8.0";
    message = "Recheck the YLP CAMSS links, SPA ABI and SoftISP gain helpers when changing libcamera.";
  }];
  environment.systemPackages = [ soft pkgs.v4l-utils pkgs.snapshot raw ];
  environment.sessionVariables = env;
  systemd.user.services.wireplumber.environment = serviceEnv;
  systemd.user.services.pipewire.environment = serviceEnv;

  # Seat ACLs are applied by 73-seat-late. Keep unrelated USB cameras and
  # the Iris mem2mem device out of our CAMSS-specific rules.
  services.udev.packages = [ (pkgs.writeTextFile {
    name = "ylp-camera-seat";
    destination = "/lib/udev/rules.d/71-ylp-camera.rules";
    text = ''
      SUBSYSTEM=="media", DRIVERS=="qcom-camss", TAG+="uaccess"
      SUBSYSTEM=="video4linux", DRIVERS=="qcom-camss", TAG+="uaccess"
      SUBSYSTEM=="video4linux", ATTR{name}=="ov08x40 *|ov13b10 *|sc202cs *|gt9772 *", TAG+="uaccess"
      SUBSYSTEM=="dma_heap", KERNEL=="system", TAG+="uaccess"
    '';
  }) ];
  services.pipewire = {
    enable = true;
    wireplumber.enable = true;
    wireplumber.extraConfig."60-ylp-camera" = {
      # Camera discovery must not prevent the session audio policy from starting.
      "wireplumber.profiles".main."monitor.libcamera" = "optional";
      "monitor.v4l2.rules" = [{
        matches = [
          { "device.bus-path" = "~.*900b000[.]isp.*"; }
          { "api.v4l2.cap.driver" = "qcom-camss"; }
        ];
        actions.update-props = { "device.disabled" = true; "node.disabled" = true; };
      }];
    };
  };
  # GNOME supplies the Camera portal through xdg-desktop-portal.
  xdg.portal.enable = lib.mkDefault true;
}
