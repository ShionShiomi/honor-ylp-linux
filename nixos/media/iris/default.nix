pkgs:
pkgs.ffmpeg-full.overrideAttrs (old: {
  patches = (old.patches or [ ]) ++ [ ./ffmpeg.patch ./prime.patch ];
})
