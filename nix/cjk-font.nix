# The one CJK font file caracole sets Chinese words in (package.nix's `cjkFont`): FusionKaiJ-Regular.ttf alone, out of
# nixpkgs' lxgw-fusionkai, which ships FusionKaiT beside it (13 MB nothing reads). The path is the file's.
{
  runCommand,
  lxgw-fusionkai,
}:
let
  name = "FusionKaiJ-Regular.ttf";
  font = runCommand "fusionkaij-${lxgw-fusionkai.version}" { } ''
    install -Dm444 ${lxgw-fusionkai}/share/fonts/truetype/${name} $out/share/fonts/truetype/${name}
  '';
in
"${font}/share/fonts/truetype/${name}"
