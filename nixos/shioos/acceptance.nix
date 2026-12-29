# 验收专用候选：把 Denial 触控设为 GDM 默认会话。
# 不修改 /etc/nixos，也不含激活或回退脚本；只生成真机验收用的系统闭包。
{ nixpkgs ? <nixpkgs>
, system ? "aarch64-linux"
, configuration ? /etc/nixos/configuration.nix
, localAssets ? if builtins.pathExists (./assets) then ./assets else null
}:
let
  package = import ./denial-package.nix {
    inherit nixpkgs system localAssets;
    profile = "ylp-w00";
  };
  eval = extra: (import (nixpkgs + "/nixos/lib/eval-config.nix") {
    inherit system;
    modules = [ configuration ] ++ extra;
  }).config;
  candidate = eval [
    ./ylp-denial.nix
    ({ lib, ... }: {
      programs.shioDesktop.package = package;
      services.displayManager.defaultSession = lib.mkForce "denial-touch";
    })
  ];
in candidate.system.build.toplevel
