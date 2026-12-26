# An opt-in player for the board FFmpeg. Leave the user's mpv and defaults alone.
pkgs:
let
  ffmpeg = import ./default.nix pkgs;
  player = pkgs.mpv.override {
    mpv-unwrapped = pkgs.mpv-unwrapped.override { inherit ffmpeg; };
    youtubeSupport = false;
  };
in
pkgs.writeShellScriptBin "ylp-mpv" ''
  exec ${player}/bin/mpv --hwdec-codecs=h264,hevc,vp9,av1 \
    --hwdec=v4l2m2m,v4l2m2m-copy "$@"
''
