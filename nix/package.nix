# caracole as a Python application built from nixpkgs dependencies only. The
# wrapper puts `chordpro` on PATH for sheet PDFs, points CARACOLE_PDF_FONTS at the
# fonts they are set in (./pdf-fonts.nix: Adwaita Sans and Mono, GNOME's), and
# CARACOLE_CJK_FONT at a font with Chinese glyphs, so a song like 斑马斑马 renders. The `autochords`
# variant's wrapper also points at the model files the offline unit needs, and
# puts `yt-dlp`, `demucs` and `ffmpeg` on PATH, for the audio of songs nobody has charted. Both point
# CARACOLE_ALPHATAB_DIR at alphaTab (./alphatab.nix), which caracole serve's Guitar
# Pro page draws and plays a song's Guitar Pro file with.
{
  lib,
  callPackage,
  python3Packages,
  perl5Packages,
  demucs-rs,

  # yt-dlp, which the nightly run's YouTube step runs (src/caracole/youtube.py),
  # in the auto-chords variant alone: without auto-chords caracole takes no audio
  # from YouTube. nixpkgs' wrapper brings what it needs: ffmpeg and ffprobe for
  # `-x`, and deno, the JavaScript runtime YouTube's player needs, patched in.
  yt-dlp,

  # ffmpeg and ffprobe, which take the sound out of a video you give caracole (src/caracole/video.py), in the
  # auto-chords variants alone; yt-dlp's wrapper brings the same one, but for itself.
  ffmpeg-headless,

  # demucs-rs, which separates the vocals from a mix (src/caracole/autochords/) before Whisper is
  # trusted with the words, in the auto-chords variants alone. Its backend is fixed at compile
  # time (`demucs --help` has no option for it): nixpkgs builds it for the GPU (wgpu), and its cargo
  # feature `cpu` swaps that for ndarray. The free `autochords` package, for where there is no GPU,
  # gets the `cpu` build: measured 712 s for a 149 s song (about 5x its length, 1.4 GB of memory).
  # The `cudaTorch` package keeps nixpkgs' own wgpu build, so the separation runs on the GPU
  # (about 35 s for that song); where no Vulkan adapter is found it fails ("No possible adapter")
  # and caracole's separator reports that, never transcribing unguarded. The feature goes in
  # `cargoBuildFeatures`: buildRustPackage turns `buildFeatures` into it when it builds the
  # derivation, so an override of `buildFeatures` alone is ignored.
  demucs ?
    if cudaTorch then
      demucs-rs
    else
      demucs-rs.overrideAttrs {
        cargoBuildFeatures = [ "cpu" ];
        cargoCheckFeatures = [ "cpu" ];
      },

  # `chordpro`, without its wxWidgets GUI: the full package pulls GTK, WebKit
  # and GStreamer (about 1 GiB) into a closure that only ever runs headless.
  chordpro ? perl5Packages.AppMusicChordPro.overrideAttrs (old: {
    propagatedBuildInputs = lib.remove perl5Packages.Wx old.propagatedBuildInputs;
    postInstall = (old.postInstall or "") + ''
      rm $out/bin/wxchordpro
    '';
  }),

  # The CJK font for sheets, as one static .ttf or .otf file. ChordPro 6.050.7
  # opens only those as font files, so a .ttc collection (noto-fonts-cjk-sans,
  # source-han-sans) does not work. And its PDF library corrupts the glyph
  # subsets it embeds from TrueType fonts with odd-length glyph records, which
  # most CJK TTFs have (LXGW Neo XiHei and WenKai among them); src/caracole/render.py
  # refuses those. FusionKaiJ, a Kai (brush) face, has none, and renders with
  # normal subsetting: about 0.4 MB per Chinese sheet. ./cjk-font.nix: that one file of lxgw-fusionkai's two.
  cjkFont ? callPackage ./cjk-font.nix { },

  # The fonts every PDF is set in (./pdf-fonts.nix): Adwaita Sans, static Regular, Bold and
  # Italic instances of GNOME's variable fonts, and Adwaita Mono for tabs, in one folder
  # (src/caracole/pdf_fonts.py). The CJK font above takes the words only where they need
  # letters Adwaita lacks (Chinese). Null leaves CARACOLE_PDF_FONTS unset: the PDFs then
  # keep ChordPro's built-in Helvetica and Courier.
  pdfFonts ? callPackage ./pdf-fonts.nix { },

  # alphaTab's browser build, its music font and its SoundFont (./alphatab.nix), which
  # caracole serve sends to its Guitar Pro page (src/caracole/web/alphatab.py). Null
  # leaves CARACOLE_ALPHATAB_DIR unset: Guitar Pro files are then downloads alone.
  alphatab ? callPackage ./alphatab.nix { },

  # The `autochords` extra: torch, beat-this, librosa and friends.
  withAutochords ? false,
  # Marks the build whose python takes its torch from torch-bin (CUDA); flake.nix's
  # `autochords-cuda` passes the matching python3Packages. Plain torch is CPU-only.
  cudaTorch ? false,
  # The model files the auto-chords variant's wrapper sets by default
  # (CARACOLE_BTC_WEIGHTS, CARACOLE_BEAT_CHECKPOINT, and below): the fixed-output downloads in
  # ./autochords.nix, because the unit has no network. The NixOS module's
  # options, then settings.autochords, win over them. Null leaves one unset.
  models ? callPackage ./autochords.nix { },
  btcWeights ? models.btcWeights,
  beatCheckpoint ? models.beatThisCheckpoint,
  # Whisper large-v3 and HTDemucs (CARACOLE_WHISPER_MODEL, CARACOLE_DEMUCS_MODEL), likewise.
  whisperModel ? models.whisperLargeV3,
  separatorModel ? models.htdemucs,

  # The test suite. A build a system takes (nixos-rebuild, `nix build`) runs only the checks on $out below
  # (postCheck), in seconds; flake.nix's checks (`nix flake check`) set it, and the merge gates run the suite before.
  runTests ? false,
}:

let
  inherit (lib.importTOML ../pyproject.toml) project;

  # Wrapper defaults only: a variable already set (by the NixOS unit, say) wins.
  modelFiles = lib.filterAttrs (_: file: file != null) {
    CARACOLE_BTC_WEIGHTS = btcWeights;
    CARACOLE_BEAT_CHECKPOINT = beatCheckpoint;
    CARACOLE_WHISPER_MODEL = whisperModel;
    CARACOLE_DEMUCS_MODEL = separatorModel;
  };
  modelDefaults = lib.concatLists (
    lib.mapAttrsToList (name: file: [
      "--set-default"
      name
      "${file}"
    ]) modelFiles
  );
in
python3Packages.buildPythonApplication (finalAttrs: lib.optionalAttrs (!runTests) {
  # The installed package's checks (preCheck, postCheck) without the suite: the phase pytestCheckHook would be.
  checkPhase = ''
    runHook preCheck
    runHook postCheck
  '';
} // {
  pname = "caracole";
  inherit (project) version;
  pyproject = true;

  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions ([
      ../pyproject.toml
      ../README.md
      # hatchling puts it in the wheel's dist-info, as pip's install from the repository has it.
      ../LICENSE
      ../src
    ]
    # The suite (about 100 MB, its conformance corpus most of it) only where it runs: a build a system takes copies
    # none of it into the store.
    ++ lib.optional runTests ../tests);
  };

  build-system = [ python3Packages.hatchling ];

  dependencies =
    with python3Packages;
    [
      httpx
      selectolax
      rapidfuzz
      typer
      click
      mutagen
      tomlkit
      pypinyin
      opencc
    ]
    ++ lib.optionals withAutochords finalAttrs.passthru.optional-dependencies.autochords;

  optional-dependencies.autochords = with python3Packages; [
    torch
    # btc.py decodes .m4a (AAC) through it; beat-this pulls it in too.
    torchaudio
    # torchaudio's decoder. nixpkgs' source torchaudio brings it along, torchaudio-bin (the GPU
    # build's) does not.
    torchcodec
    beat-this
    librosa
    numpy
    scipy
    soundfile
    pyyaml
    # Whisper, for the lyrics of a song no lyrics site has (large-v3, on the GPU where there is one).
    openai-whisper
  ];

  makeWrapperArgs = [
    "--prefix"
    "PATH"
    ":"
    (lib.makeBinPath ([ chordpro ] ++ lib.optionals withAutochords [ yt-dlp demucs ffmpeg-headless ]))
    "--set-default"
    "CARACOLE_CJK_FONT"
    cjkFont
  ]
  ++ lib.optionals (pdfFonts != null) [
    "--set-default"
    "CARACOLE_PDF_FONTS"
    "${pdfFonts}"
  ]
  ++ lib.optionals (alphatab != null) [
    "--set-default"
    "CARACOLE_ALPHATAB_DIR"
    "${alphatab}"
  ]
  ++ lib.optionals withAutochords modelDefaults
  # transcribe_time (youtube_fetch.py) tells a GPU build from the CPU one by this.
  ++ lib.optionals (withAutochords && cudaTorch) [
    "--set-default"
    "CARACOLE_TORCH_CUDA"
    "1"
  ];

  # `chordpro` on PATH lets the tests marked `chordpro` run. Those marked
  # `autochords` need the model weights; they run in `nix develop .#autochords`.
  # pytest-xdist's setup hook runs them on $NIX_BUILD_CORES workers.
  nativeCheckInputs = lib.optionals runTests [
    python3Packages.pytestCheckHook
    python3Packages.pytest-xdist
    python3Packages.pytest-rerunfailures
    chordpro
    ffmpeg-headless
  ]
  # pyproject's `export` extra, for export.py's tests: no command imports it, so the package never carries it.
  ++ lib.optionals (runTests && withAutochords) [ python3Packages.onnx ];
  disabledTestMarks = [ "autochords" ];
  # With runTests, the default package runs the whole suite; the auto-chords one, the tests of what its extra adds alone
  # (auto-chords and transcription, with torch, librosa and Whisper importable): `nix flake check` builds both, and the
  # suite once is enough there, the merge gates having run it already.
  enabledTestPaths = if withAutochords then [
    "tests/test_autochords_*.py"
    "tests/test_conformance_autochords*.py"
    "tests/test_transcribe*.py"
  ] else null;  # null, the whole suite: pytestCheckHook refuses an empty list

  preCheck = ''
    export HOME=$(mktemp -d)
    export CARACOLE_CJK_FONT=${lib.escapeShellArg cjkFont}
  ''
  + lib.optionalString (pdfFonts != null) ''
    export CARACOLE_PDF_FONTS=${pdfFonts}
  ''
  + lib.optionalString (alphatab != null) ''
    export CARACOLE_ALPHATAB_DIR=${alphatab}
  '';

  # After the tests (without runTests, in their place), on the installed package: it is src/, file for file. The
  # tests import caracole from src/ (pyproject's pythonpath), so they would pass
  # with a stylesheet, script, template or data file the code reads at run time
  # (library_assets/, viewer/, chordpro-style.json) left out of the wheel, or
  # with a folder beside src/caracole that the wheel never takes.
  # Then on the wrapped program: the font exists, and the wrapper
  # sets it and finds chordpro, and points at the PDF fonts' four files and at
  # alphaTab's three. The auto-chords variant finds its models, their
  # packages and yt-dlp, so its YouTube route is on (with no song to ask about,
  # it asks nothing); the default one says where to get them, and takes no audio
  # from YouTube.
  postCheck = ''
    if ! diff -r --exclude=__pycache__ --exclude='caracole-*.dist-info' --exclude=AGENTS.md \
      src $out/${python3Packages.python.sitePackages}; then
      echo "the installed package is not src/ file for file: see the lines above" >&2
      exit 1
    fi
    if [ ! -f ${lib.escapeShellArg cjkFont} ]; then
      echo "CJK font not found: ${cjkFont}" >&2
      exit 1
    fi
    grep -qF -- ${lib.escapeShellArg cjkFont} $out/bin/caracole
    grep -qF -- ${lib.escapeShellArg "${chordpro}/bin"} $out/bin/caracole
  ''
  + lib.optionalString (pdfFonts != null) ''
    for role in regular bold italic mono; do
      test -f ${pdfFonts}/$role.ttf
    done
    grep -qF -- "CARACOLE_PDF_FONTS" $out/bin/caracole
    grep -qF -- ${pdfFonts} $out/bin/caracole
  ''
  + lib.optionalString (alphatab != null) ''
    for file in alphaTab.min.js Bravura.woff2 sonivox.sf3; do
      test -f ${alphatab}/$file
    done
    grep -qF -- "CARACOLE_ALPHATAB_DIR" $out/bin/caracole
    grep -qF -- ${alphatab} $out/bin/caracole
  ''
  + ''
    $out/bin/caracole --version | grep -qFx "caracole ${finalAttrs.version}"
  ''
  + (
    if withAutochords then
      lib.concatMapStrings (file: ''
        test -f ${lib.escapeShellArg file}
        grep -qF -- ${lib.escapeShellArg file} $out/bin/caracole
      '') (lib.attrValues modelFiles)
      + ''
        $out/bin/caracole autochords > autochords.out
        grep -qFx "auto-chords: 0 generated, 0 skipped, 0 failed" autochords.out
        grep -qF -- ${lib.escapeShellArg "${yt-dlp}/bin"} $out/bin/caracole
        grep -qF -- ${lib.escapeShellArg "${demucs}/bin"} $out/bin/caracole
        test -x ${lib.escapeShellArg "${demucs}/bin/demucs"}
        grep -qF -- ${lib.escapeShellArg "${lib.getBin ffmpeg-headless}/bin"} $out/bin/caracole
        test -x ${lib.escapeShellArg "${lib.getBin ffmpeg-headless}/bin/ffmpeg"}
        test -x ${lib.escapeShellArg "${lib.getBin ffmpeg-headless}/bin/ffprobe"}
      ''
      + (
        if cudaTorch then
          ''
            grep -qF -- "CARACOLE_TORCH_CUDA" $out/bin/caracole
          ''
        else
          ''
            if grep -qF -- "CARACOLE_TORCH_CUDA" $out/bin/caracole; then
              echo "the CPU package says its torch has CUDA" >&2
              exit 1
            fi
          ''
      )
      + ''
        $out/bin/caracole youtube > youtube.out
        grep -qFx "No song is waiting for audio from YouTube." youtube.out
      ''
    else
      ''
        if $out/bin/caracole autochords 2> autochords.err; then
          echo "caracole autochords ran without torch, librosa and beat_this" >&2
          exit 1
        fi
        grep -qF "packages.autochords" autochords.err
        if $out/bin/caracole youtube 2> youtube.err; then
          echo "caracole youtube ran without auto-chords" >&2
          exit 1
        fi
        grep -qF "packages.autochords" youtube.err
        if grep -qF -- "CARACOLE_TORCH_CUDA" $out/bin/caracole; then
          echo "the default package says its torch has CUDA" >&2
          exit 1
        fi
        if grep -qF -- ${lib.escapeShellArg "${yt-dlp}/bin"} $out/bin/caracole; then
          echo "the default package puts yt-dlp on PATH" >&2
          exit 1
        fi
        if grep -qF -- ${lib.escapeShellArg "${demucs}/bin"} $out/bin/caracole; then
          echo "the default package puts demucs on PATH" >&2
          exit 1
        fi
        if grep -qF -- ${lib.escapeShellArg "${lib.getBin ffmpeg-headless}/bin"} $out/bin/caracole; then
          echo "the default package puts ffmpeg on PATH" >&2
          exit 1
        fi
      ''
  );

  # library_page reads index.html's stylesheets and scripts (library_assets/) at import:
  # importing it from $out checks the package holds them.
  pythonImportsCheck = [
    "caracole"
    "caracole.cli"
    "caracole.library_page"
  ];

  passthru = {
    inherit
      chordpro
      yt-dlp
      demucs
      ffmpeg-headless
      cjkFont
      pdfFonts
      withAutochords
      cudaTorch
      alphatab
      btcWeights
      beatCheckpoint
      whisperModel
      separatorModel
      ;
  };

  meta = {
    inherit (project) description;
    homepage = "https://github.com/Danielhp95/caracole";
    license = lib.licenses.mit;
    mainProgram = "caracole";
    platforms = lib.platforms.linux;
  };
})
