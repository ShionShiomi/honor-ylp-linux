{ config, lib, pkgs, ... }:
let
  cfg = config.programs.shioObserver;
in
{
  options.programs.shioObserver = {
    enable = lib.mkEnableOption "ShioOS read-only local stdio MCP for stage 2";
    ylpReadiness = lib.mkEnableOption "one-scope passive YLP-W00 hardware evidence";
    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.callPackage ./package.nix { withYlpReadiness = cfg.ylpReadiness; };
      description = "The unprivileged shioctl CLI and MCP server.";
    };
  };
  config = lib.mkMerge [
    {
      assertions = [ {
        assertion = !cfg.ylpReadiness || cfg.enable;
        message = "ShioOS YLP readiness requires the local Shio MCP module.";
      } ];
    }
    (lib.mkIf cfg.enable {
      environment.systemPackages = [ cfg.package ];
      environment.etc."shio/mcp.json".text = builtins.toJSON {
        mcpServers.shio = {
          command = "${cfg.package}/bin/shioctl";
          args = [ "mcp" ];
        };
      };
    })
  ];
}
