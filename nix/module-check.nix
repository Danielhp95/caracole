# `nix build .#checks.x86_64-linux.module`: evaluates small NixOS systems that
# enable services.caracole and fails, naming every broken expectation, when a unit
# setting the design relies on is wrong. The build then loads the generated
# caracole.toml files with caracole's own loader (an unknown key is fatal there),
# parses the units' command lines with caracole's own CLI (a command or an option
# renamed or removed there fails here), and runs the failure notifier with ntfy
# unset, which must succeed quietly.
#
# The systems run a stub `caracole`, so this check neither builds nor tests the
# real package; `checks.package` does that.
{
  lib,
  pkgs,
  runCommand,
  writeShellScriptBin,
  python3,
  # A Python with caracole's dependencies (the flake's runtimeDeps), for its CLI.
  cliPython,
  # The module under test: the flake's nixosModules.default.
  module,
  # What services.caracole.package and autochords.package must default to.
  defaultPackage,
  autochordsPackage,
  # What autochords.package must default to with autochords.cuda.
  autochordsCudaPackage,
}:
let
  # caracole's source: its config loader, run against the generated files, and
  # its CLI, which parses the units' command lines.
  source = lib.fileset.toSource {
    root = ../.;
    fileset = ../src;
  };

  stub = writeShellScriptBin "caracole" "exit 0";
  # The auto-chords package's stand-in, told apart from the default one.
  stubAutochords = writeShellScriptBin "caracole" "# with auto-chords\nexit 0";
  toml = pkgs.formats.toml { };

  evalSystem =
    modules:
    (pkgs.nixos (
      [
        module
        {
          boot.isContainer = true;
          system.stateVersion = lib.trivial.release;
          services.caracole.enable = true;
        }
      ]
      ++ modules
    )).config;

  stubbed.services.caracole = {
    package = stub;
    autochords.package = stubAutochords;
  };

  # ntfy, as the NUC will have it: a topic's URL, no token.
  configured.services.caracole.settings.ntfy.url = "https://ntfy.example/caracole";

  autochordsOn.services.caracole.autochords = {
    enable = true;
    btcWeights = "/models/btc.pt";
    beatCheckpoint = "/models/beat_this.ckpt";
  };

  # What the packages' wrappers must default to: the fetched models, the one
  # CJK font ChordPro 6.050.7 renders correctly (see src/caracole/render.py), the
  # fonts the PDFs are set in (src/caracole/pdf_fonts.py), and
  # alphaTab, for caracole serve's Guitar Pro page (src/caracole/web/alphatab.py).
  models = pkgs.callPackage ./autochords.nix { };
  fusionKai = "${pkgs.lxgw-fusionkai}/share/fonts/truetype/FusionKaiJ-Regular.ttf";
  pdfFonts = "${pkgs.callPackage ./pdf-fonts.nix { }}";
  alphatab = "${pkgs.callPackage ./alphatab.nix { }}";

  # Whether makeWrapperArgs holds `--set-default NAME VALUE`.
  setsDefault =
    package: name: value:
    let
      args = package.makeWrapperArgs;
    in
    lib.any (
      i:
      lib.elemAt args i == "--set-default"
      && lib.elemAt args (i + 1) == name
      && lib.elemAt args (i + 2) == value
    ) (lib.range 0 (lib.length args - 3));
  setsAny = package: name: lib.elem name package.makeWrapperArgs;
  # Whether the wrapper puts that program's bin/ on PATH, as `--prefix PATH : …` does.
  putsOnPath =
    package: program:
    let
      plain = builtins.unsafeDiscardStringContext;
    in
    lib.any (arg: lib.elem (plain "${program}/bin") (lib.splitString ":" (plain arg))) package.makeWrapperArgs;

  bare = evalSystem [ stubbed ];
  nuc = evalSystem [
    stubbed
    configured
  ];
  nucAutochords = evalSystem [
    stubbed
    configured
    autochordsOn
  ];
  # Auto-chords on, with the model files left to the package.
  nucModelsFromPackage = evalSystem [
    stubbed
    configured
    { services.caracole.autochords.enable = true; }
  ];
  # The weekly publish of the site catalogues, offline.
  publishOn = evalSystem [
    stubbed
    configured
    { services.caracole.publish.enable = true; }
  ];
  # And, once it is written, the owner's user upload started by the system (docs/deploy.md).
  publishUpload = evalSystem [
    stubbed
    configured
    {
      services.caracole.publish = {
        enable = true;
        uploadUser = "alice";
      };
    }
  ];
  # An upload user named while publishing is off: nothing to start.
  uploadAlone = evalSystem [
    stubbed
    configured
    { services.caracole.publish.uploadUser = "alice"; }
  ];
  # caracole-web with its defaults, and on a tailnet address.
  webDefault = evalSystem [
    stubbed
    { services.caracole.web.enable = true; }
  ];
  webTailnet = evalSystem [
    stubbed
    configured
    {
      services.caracole = {
        web = {
          enable = true;
          address = "100.64.0.7";
          port = 8740;
          allowedHosts = [
            "nuc.example.ts.net"
            "nuc"
          ];
          openFirewall = true;
        };
      };
    }
  ];
  # caracole-web with auto-chords on: it shows the pages the nightly run writes.
  webAutochords = evalSystem [
    stubbed
    configured
    autochordsOn
    { services.caracole.web.enable = true; }
  ];
  # caracole-web with the GPU on: transcription runs in its job children. The model
  # paths are given, as for the other auto-chords units.
  webCuda = evalSystem [
    stubbed
    configured
    autochordsOn
    {
      services.caracole.autochords = {
        cuda = true;
        whisperModel = "/models/large-v3.pt";
        separatorModel = "/models/htdemucs.safetensors";
      };
      services.caracole.web.enable = true;
    }
  ];
  # caracole-web on every address.
  webOpen = evalSystem [
    stubbed
    configured
    {
      services.caracole.web = {
        enable = true;
        address = "0.0.0.0";
      };
    }
  ];
  defaults = evalSystem [ ];
  # The flake's own default package, with the GPU on.
  cudaDefault =
    (pkgs.nixos [
      module
      {
        boot.isContainer = true;
        system.stateVersion = lib.trivial.release;
        services.caracole = {
          enable = true;
          autochords.cuda = true;
        };
      }
    ]).config;
  # nix/module.nix imported on its own, without the flake's wrapper.
  standalone =
    (pkgs.nixos [
      ./module.nix
      {
        boot.isContainer = true;
        system.stateVersion = lib.trivial.release;
        services.caracole.enable = true;
      }
    ]).config;
  # Everything caracole keeps in /data/caracole instead, with every unit on.
  moved = evalSystem [
    stubbed
    configured
    autochordsOn
    { services.caracole.dataDir = "/data/caracole"; }
  ];
  # The same, with the library somewhere else, on its own.
  libraryAlone = evalSystem [
    stubbed
    {
      services.caracole = {
        dataDir = "/data/caracole";
        libraryDir = "/srv/tabs";
      };
    }
  ];
  # Every folder set on its own, outside dataDir; the state at dataDir's path.
  noneInDataDir = evalSystem [
    stubbed
    {
      services.caracole = {
        libraryDir = "/srv/tabs";
        musicDir = "/srv/music";
        stateDir = "/var/lib/caracole";
        cacheDir = "/var/cache/caracole";
      };
    }
  ];

  failedAssertions = cfg: map (a: a.message) (lib.filter (a: !a.assertion) cfg.assertions);
  # The failed assertions of a system with these services.caracole settings.
  rejections =
    caracole:
    failedAssertions (evalSystem [
      stubbed
      { services.caracole = caracole; }
    ]);
  # Whether one of the messages has all of these lines or words.
  says = words: lib.any (message: lib.all (word: lib.hasInfix word message) words);

  stateDirSet = rejections { settings.state_dir = "/elsewhere"; };
  cacheDirForced = rejections { settings.cache_dir = lib.mkForce "/elsewhere"; };
  dataDirSet = rejections { settings.data_dir = "/elsewhere"; };
  libraryDirSet = rejections { settings.library_dir = "/srv/tabs"; };
  libraryInHome = rejections { libraryDir = "/home/alice/Tabs"; };
  dataInRoot = rejections { dataDir = "/root/caracole"; };
  cacheInVarTmp = rejections { cacheDir = "/var/tmp/caracole"; };
  dataRelative = rejections { dataDir = "data/caracole"; };
  stateWithSlash = rejections { stateDir = "/data/caracole/state/"; };
  musicWithDots = rejections { musicDir = "/data/caracole/../music"; };
  libraryWithSpace = rejections { libraryDir = "/srv/my tabs"; };
  stateInLibrary = rejections { stateDir = "/var/lib/caracole/library/.state"; };
  libraryInState = rejections { stateDir = "/var/lib/caracole"; };
  stateIsCache = rejections { cacheDir = "/var/lib/caracole/state"; };
  webOnPort80 = rejections {
    web = {
      enable = true;
      port = 80;
    };
  };

  # The folders a system's units must open: the library, music, state and cache.
  layout = data: {
    library = "${data}/library";
    music = "${data}/music";
    state = "${data}/state";
    cache = "${data}/cache";
  };
  defaultLayout = layout "/var/lib/caracole";
  movedLayout = layout "/data/caracole";
  libraryAloneLayout = movedLayout // {
    library = "/srv/tabs";
  };

  # Whether a system has these folders, as its options and as the settings the
  # generated caracole.toml comes from, with no data_dir there.
  hasLayout =
    system: dirs:
    let
      caracole = system.services.caracole;
    in
    caracole.libraryDir == dirs.library
    && caracole.musicDir == dirs.music
    && caracole.stateDir == dirs.state
    && caracole.cacheDir == dirs.cache
    && caracole.settings.library_dir == dirs.library
    && caracole.settings.music_dir == dirs.music
    && caracole.settings.state_dir == dirs.state
    && caracole.settings.cache_dir == dirs.cache
    && !(caracole.settings ? data_dir);

  # Whether a unit writes the library, the state and the cache and nothing
  # else, reads the music if it is there, waits for their file systems, and
  # caches in the cache folder.
  opens =
    unit: dirs:
    let
      sc = unit.serviceConfig;
      writable = [
        dirs.library
        dirs.state
        dirs.cache
      ];
    in
    sc.ReadWritePaths == writable
    && sc.ReadOnlyPaths == [ "-${dirs.music}" ]
    && unit.unitConfig.RequiresMountsFor == writable
    && unit.environment.XDG_CACHE_HOME == dirs.cache
    && unit.environment.NUMBA_CACHE_DIR == "${dirs.cache}/numba"
    # Which systemd keeps under /var/lib and /var/cache only: tmpfiles makes
    # the folders instead.
    && !(sc ? StateDirectory)
    && !(sc ? CacheDirectory);

  # The failure notifier opens no folder of caracole's.
  opensNothing =
    unit:
    let
      sc = unit.serviceConfig;
    in
    !(sc ? ReadWritePaths || sc ? ReadOnlyPaths || sc ? StateDirectory || sc ? CacheDirectory);

  # The folders tmpfiles makes: caracole's own, and dataDir when it holds any.
  makesFolders =
    system: dirs: data:
    let
      rules = system.systemd.tmpfiles.settings.caracole;
      is =
        dir: mode: owner:
        rules.${dir}.d.mode == mode && rules.${dir}.d.user == owner && rules.${dir}.d.group == owner;
    in
    lib.attrNames rules == lib.sort lib.lessThan (
      [
        dirs.library
        dirs.state
        dirs.cache
      ]
      ++ lib.optional (data != null) data
    )
    && is dirs.library "2775" "caracole"
    && is dirs.state "0700" "caracole"
    && is dirs.cache "0700" "caracole"
    # Created as caracole:caracole 0710, so the group gets through to the library
    # and the music; ":" leaves the owner and mode of one that exists alone.
    && (data == null || is data ":0710" ":caracole");

  configFile = toml.generate "caracole.toml" nuc.services.caracole.settings;
  movedConfigFile = toml.generate "caracole.toml" moved.services.caracole.settings;
  run = nuc.systemd.services.caracole;
  runSc = run.serviceConfig;
  runAutochords = nucAutochords.systemd.services.caracole;
  runAutochordsPackageModels = nucModelsFromPackage.systemd.services.caracole;
  timer = nuc.systemd.timers.caracole;
  notify = nuc.systemd.services.caracole-notify-failure;
  autochords = nucAutochords.systemd.services.caracole-autochords;
  autochordsSc = autochords.serviceConfig;
  autochordsPackageModels = nucModelsFromPackage.systemd.services.caracole-autochords;
  web = webDefault.systemd.services.caracole-web;
  webSc = web.serviceConfig;
  webConfigFile = toml.generate "caracole.toml" webDefault.services.caracole.settings;
  tailnetWeb = webTailnet.systemd.services.caracole-web;
  webAutochordsUnit = webAutochords.systemd.services.caracole-web;
  webAutochordsConfigFile = toml.generate "caracole.toml" webAutochords.services.caracole.settings;
  findAdmin =
    system: lib.findFirst (p: lib.getName p == "caracole-admin") null system.environment.systemPackages;
  admin = findAdmin nuc;
  adminAutochords = findAdmin nucAutochords;
  adminMoved = findAdmin moved;
  publish = publishOn.systemd.services.caracole-publish;
  publishSc = publish.serviceConfig;
  publishFolder = "/var/lib/caracole/publish";
  uploadPublish = publishUpload.systemd.services.caracole-publish;
  uploadNotify = publishUpload.systemd.services.caracole-publish-upload-notify;

  adminCuda = findAdmin webCuda;
  webCudaSc = webCuda.systemd.services.caracole-web.serviceConfig;
  autochordsCudaSc = webCuda.systemd.services.caracole-autochords.serviceConfig;
  # The GPU's device groups, as nixpkgs' ollama module lists them for CUDA (nixos/modules/services/misc/ollama.nix),
  # and char-drm, which that module lists for ROCm and Vulkan's /dev/dri needs too. Not its char-fb, char-kfd and /dev/dxg.
  gpuDevices = [
    "char-nvidiactl"
    "char-nvidia-caps"
    "char-nvidia-frontend"
    "char-nvidia-uvm"
    "char-drm"
  ];
  # The rendered tmpfiles.d file of the moved system.
  movedTmpfiles = lib.findFirst (p: p.name == "caracole.conf") null moved.systemd.tmpfiles.packages;

  hardened =
    sc:
    sc.NoNewPrivileges
    && sc.ProtectSystem == "strict"
    && sc.ProtectHome == true
    && sc.PrivateTmp
    && sc.PrivateDevices
    && sc.ProtectProc == "invisible"
    && sc.ProtectKernelTunables
    && sc.ProtectKernelModules
    && sc.ProtectControlGroups
    && sc.RestrictNamespaces
    && sc.LockPersonality
    &&
      sc.RestrictAddressFamilies == [
        "AF_INET"
        "AF_INET6"
        "AF_UNIX"
      ]
    && lib.elem "@system-service" sc.SystemCallFilter
    && sc.CapabilityBoundingSet == "";

  sameUser = sc: sc.User == "caracole" && sc.Group == "caracole" && sc.UMask == "0007";

  expectations = {
    # `--config` is a root option of the CLI (src/caracole/cli.py), so it goes
    # before the subcommand: `caracole run --config X` is a usage error there.
    "caracole.service runs `caracole --config <generated caracole.toml> run`" =
      runSc.ExecStart == "${lib.getExe stub} --config ${configFile} run";
    "caracole.service is a oneshot" = runSc.Type == "oneshot";
    # SIGTERM stops a caracole command as Ctrl-C does (cli.py stop_as_ctrl_c), exit 130: a stop or a shutdown
    # mid-run is no failure (no caracole-notify-failure), for every unit that runs caracole.
    "a stopped caracole command (exit 130) fails no unit" =
      lib.all (sc: (sc.SuccessExitStatus or null) == "130") [ runSc autochordsSc webSc publishSc ];
    "caracole.service lets the run tell systemd its status line, and nothing else may" = runSc.NotifyAccess == "main";
    "caracole.service runs as caracole, with a group-writable umask" = sameUser runSc;
    "by default, the library, music, state and cache are in /var/lib/caracole, and the generated settings name them" =
      nuc.services.caracole.dataDir == "/var/lib/caracole" && hasLayout nuc defaultLayout;
    "caracole.service writes only the library, state and cache in /var/lib/caracole, reads the music if it exists, waits for their mounts and caches there" =
      opens run defaultLayout;
    "caracole.service has MemoryDenyWriteExecute and RestrictNamespaces" =
      runSc.MemoryDenyWriteExecute && runSc.RestrictNamespaces;
    "caracole.service has the rest of the plan's hardening" = hardened runSc;
    # caracole reads no secret, so no unit loads one, wherever caracole-web listens.
    "no unit loads credentials" = lib.all (sc: !(sc ? LoadCredential) || sc.LoadCredential == [ ]) [
      runSc
      notify.serviceConfig
      autochordsSc
      webSc
      tailnetWeb.serviceConfig
      webOpen.systemd.services.caracole-web.serviceConfig
    ];
    "caracole.service notifies on failure" = run.onFailure == [ "caracole-notify-failure.service" ];
    "caracole.service waits for the network" =
      lib.elem "network-online.target" run.wants && lib.elem "network-online.target" run.after;
    "caracole.service starts nothing on success without auto-chords" = run.onSuccess == [ ];
    "without auto-chords, caracole.service runs the default package and gets no model paths" =
      !(run.environment ? CARACOLE_BTC_WEIGHTS) && !(run.environment ? CARACOLE_BEAT_CHECKPOINT);
    # Its YouTube step (src/caracole/youtube_fetch.py) runs only where auto-chords' packages,
    # model files and yt-dlp are: the auto-chords package.
    "with auto-chords on, caracole.service runs the auto-chords package, with the model paths" =
      runAutochords.serviceConfig.ExecStart == "${lib.getExe stubAutochords} --config ${configFile} run"
      && runAutochords.environment.CARACOLE_BTC_WEIGHTS == "/models/btc.pt"
      && runAutochords.environment.CARACOLE_BEAT_CHECKPOINT == "/models/beat_this.ckpt"
      && !(runAutochordsPackageModels.environment ? CARACOLE_BTC_WEIGHTS);
    # The run never imports torch, and yt-dlp's deno runs without its JIT (DENO_V8_FLAGS=--jitless).
    "with auto-chords on, caracole.service keeps MemoryDenyWriteExecute and the rest of its hardening" =
      runAutochords.serviceConfig.MemoryDenyWriteExecute && hardened runAutochords.serviceConfig
      && !(runAutochords.serviceConfig ? PrivateNetwork);
    "the auto-chords package puts yt-dlp on PATH, and the default package doesn't" =
      putsOnPath autochordsPackage pkgs.yt-dlp && !(putsOnPath defaultPackage pkgs.yt-dlp);
    "caracole.timer fires at the schedule, catches up and spreads the start" =
      timer.timerConfig.OnCalendar == "*-*-* 03:30"
      && timer.timerConfig.Persistent == true
      && timer.timerConfig.RandomizedDelaySec == "45m"
      && lib.elem "timers.target" timer.wantedBy;
    "caracole-notify-failure.service is a oneshot" = notify.serviceConfig.Type == "oneshot";
    "caracole-notify-failure.service is hardened, under a user of its own" =
      hardened notify.serviceConfig && notify.serviceConfig.DynamicUser;
    "caracole-notify-failure.service opens none of caracole's folders, wherever they are" =
      opensNothing notify && opensNothing moved.systemd.services.caracole-notify-failure;
    "caracole-autochords.service exists only when enabled" = !(nuc.systemd.services ? caracole-autochords);
    "caracole-autochords.service has PrivateNetwork and no MemoryDenyWriteExecute" =
      autochordsSc.PrivateNetwork == true && autochordsSc.MemoryDenyWriteExecute == false;
    # btc.py and librosa's numba need a writable cache; HOME is read-only.
    "caracole-autochords.service opens the same folders as caracole.service, numba's cache in the cache" =
      opens autochords defaultLayout;
    "caracole-autochords.service runs `caracole --config <generated caracole.toml> autochords`" =
      autochordsSc.ExecStart == "${lib.getExe stubAutochords} --config ${configFile} autochords";
    "caracole-autochords.service runs as caracole, with a group-writable umask" = sameUser autochordsSc;
    "caracole-autochords.service is otherwise hardened the same way" =
      hardened autochordsSc && autochordsSc.Type == "oneshot";
    "caracole-autochords.service gets the model paths" =
      autochords.environment.CARACOLE_BTC_WEIGHTS == "/models/btc.pt"
      && autochords.environment.CARACOLE_BEAT_CHECKPOINT == "/models/beat_this.ckpt";
    # Unset, so the package wrapper's --set-default values apply.
    "caracole-autochords.service leaves the model paths to the package when the options are null" =
      !(autochordsPackageModels.environment ? CARACOLE_BTC_WEIGHTS)
      && !(autochordsPackageModels.environment ? CARACOLE_BEAT_CHECKPOINT)
      && failedAssertions nucModelsFromPackage == [ ];
    "the auto-chords package points at the fetched BTC weights and beat_this checkpoint" =
      setsDefault autochordsPackage "CARACOLE_BTC_WEIGHTS" "${models.btcWeights}"
      && setsDefault autochordsPackage "CARACOLE_BEAT_CHECKPOINT" "${models.beatThisCheckpoint}";
    "the default package carries no model files" =
      !(setsAny defaultPackage "CARACOLE_BTC_WEIGHTS")
      && !(setsAny defaultPackage "CARACOLE_BEAT_CHECKPOINT");
    "both packages default CARACOLE_CJK_FONT to lxgw-fusionkai's FusionKaiJ-Regular.ttf" =
      setsDefault defaultPackage "CARACOLE_CJK_FONT" fusionKai
      && setsDefault autochordsPackage "CARACOLE_CJK_FONT" fusionKai;
    "both packages default CARACOLE_PDF_FONTS to Adwaita Sans and Mono (nix/pdf-fonts.nix)" =
      setsDefault defaultPackage "CARACOLE_PDF_FONTS" pdfFonts
      && setsDefault autochordsPackage "CARACOLE_PDF_FONTS" pdfFonts;
    "both packages default CARACOLE_ALPHATAB_DIR to the fetched alphaTab" =
      setsDefault defaultPackage "CARACOLE_ALPHATAB_DIR" alphatab
      && setsDefault autochordsPackage "CARACOLE_ALPHATAB_DIR" alphatab;
    "caracole-autochords.service follows a successful run and notifies on failure" =
      nucAutochords.systemd.services.caracole.onSuccess == [ "caracole-autochords.service" ]
      && autochords.onFailure == [ "caracole-notify-failure.service" ];
    "caracole-web.service exists only when web.enable is set" =
      !(nuc.systemd.services ? caracole-web) && !(nucAutochords.systemd.services ? caracole-web);
    # --config is a root option of the CLI, so it precedes the subcommand.
    "caracole-web.service runs `caracole --config <generated caracole.toml> serve` on 127.0.0.1:8737 by default" =
      webSc.ExecStart == "${lib.getExe stub} --config ${webConfigFile} serve --address 127.0.0.1 --port 8737";
    "caracole-web.service listens where web.address and web.port say, answering to web.allowedHosts" =
      lib.hasSuffix " serve --address 100.64.0.7 --port 8740 --allow-host nuc.example.ts.net --allow-host nuc"
        tailnetWeb.serviceConfig.ExecStart;
    # Its pages and the commands it runs (get, add, fetch, render, ...) rewrite _todo.md and index.html,
    # which say whether caracole takes audio from YouTube (src/caracole/youtube_fetch.py
    # route_problem): with auto-chords on, they must say it as the nightly run does. A sheet from a
    # YouTube video (`caracole youtube --sheet`) runs auto-chords' models in it, whose PyTorch generates
    # code at run time: without MemoryDenyWriteExecute then, as caracole-autochords.service.
    "with auto-chords on, caracole-web.service runs the auto-chords package, with the model paths" =
      webAutochordsUnit.serviceConfig.ExecStart
      == "${lib.getExe stubAutochords} --config ${webAutochordsConfigFile} serve --address 127.0.0.1 --port 8737"
      && webAutochordsUnit.environment.CARACOLE_BTC_WEIGHTS == "/models/btc.pt"
      && webAutochordsUnit.environment.CARACOLE_BEAT_CHECKPOINT == "/models/beat_this.ckpt"
      && webAutochordsUnit.serviceConfig.MemoryDenyWriteExecute == false
      && hardened webAutochordsUnit.serviceConfig;
    "caracole-web.service with autochords.cuda sees the GPU and nothing else" =
      webCudaSc.PrivateDevices == false
      && webCudaSc.DevicePolicy == "closed"
      && lib.sort lib.lessThan webCudaSc.DeviceAllow == lib.sort lib.lessThan gpuDevices
      && lib.sort lib.lessThan webCudaSc.SupplementaryGroups == [ "render" "video" ]
      && webCudaSc.ProtectSystem == "strict"
      && webCudaSc.CapabilityBoundingSet == ""
      && webCuda.systemd.services.caracole-web.environment.CARACOLE_WHISPER_MODEL == "/models/large-v3.pt"
      && webCuda.systemd.services.caracole-web.environment.CARACOLE_DEMUCS_MODEL == "/models/htdemucs.safetensors"
      && !(webCuda.systemd.services.caracole-web.environment ? LD_LIBRARY_PATH);
    "caracole-autochords.service keeps PrivateDevices with autochords.cuda" =
      hardened autochordsCudaSc
      && !(autochordsCudaSc ? DeviceAllow)
      && !(autochordsCudaSc ? SupplementaryGroups)
      && !(autochordsCudaSc ? DevicePolicy);
    "without autochords.cuda, caracole-web keeps PrivateDevices" =
      hardened webAutochordsUnit.serviceConfig
      && !(webAutochordsUnit.serviceConfig ? DeviceAllow)
      && !(webAutochordsUnit.serviceConfig ? SupplementaryGroups);
    "the auto-chords package defaults to this flake's cuda package with autochords.cuda" =
      cudaDefault.services.caracole.autochords.package.drvPath == autochordsCudaPackage.drvPath;
    # cudaDefault has autochords.cuda alone, auto-chords off: the GPU would serve nothing.
    "autochords.cuda without autochords.enable warns that it does nothing" =
      says [ "services.caracole.autochords.cuda does nothing" "autochords.enable" ] cudaDefault.warnings;
    "autochords.cuda with autochords.enable is no warning" =
      !(says [ "autochords.cuda" ] webCuda.warnings);
    "caracole-web.service is hardened as caracole.service is, MemoryDenyWriteExecute included" =
      hardened webSc && webSc.MemoryDenyWriteExecute && webSc.RestrictNamespaces;
    "caracole-web.service runs as caracole, with a group-writable umask" = sameUser webSc;
    # Its requests run caracole commands, which write what the nightly run writes.
    "caracole-web.service writes only the library, state and cache, reads the music if it exists, waits for their mounts and caches there" =
      opens web defaultLayout;
    # It has no sign-in, by the owner's choice: the network it listens on is trusted, and nothing warns.
    "caracole-web listening beyond loopback is no warning" = lib.all (system: !(says [ "services.caracole.web" ] system.warnings)) [
      webOpen
      webTailnet
      webDefault
    ];
    "caracole-web.service starts at boot after the network, restarts when it fails, and notifies on failure" =
      lib.elem "multi-user.target" web.wantedBy
      && lib.elem "network-online.target" web.after
      && lib.elem "network-online.target" web.wants
      && webSc.Restart == "on-failure"
      && webSc.Type == "exec"
      && web.onFailure == [ "caracole-notify-failure.service" ];
    # RestartMode=normal goes through `failed` before each restart, which starts OnFailure=: an
    # alert every 10 seconds while a tailnet address is missing, for ever with a lasting fault.
    "caracole-web.service restarts without an alert each time, and fails once after 30 starts in 10 minutes" =
      (webSc.RestartMode or null) == "direct"
      && webSc.RestartSec == "10s"
      && web.startLimitIntervalSec == 600
      && web.startLimitBurst == 30;
    "web.openFirewall opens web.port, and only it opens it" =
      lib.elem 8740 webTailnet.networking.firewall.allowedTCPPorts
      && !(lib.elem 8737 webDefault.networking.firewall.allowedTCPPorts);
    "a web.port below 1024 is rejected" = says [
      "1024"
      "port 80"
    ] webOnPort80;
    "the caracole system user and group exist" =
      nuc.users.users.caracole.isSystemUser
      && nuc.users.users.caracole.group == "caracole"
      && nuc.users.groups ? caracole;
    "tmpfiles creates /var/lib/caracole 0710, the library 2775 and the state and cache 0700, all caracole:caracole, and leaves the music alone" =
      makesFolders nuc defaultLayout "/var/lib/caracole";
    "with dataDir = /data/caracole, the library, music, state and cache follow it, and the generated settings name them" =
      hasLayout moved movedLayout;
    "with dataDir = /data/caracole, both units write only its library, state and cache, and read its music" =
      opens moved.systemd.services.caracole movedLayout
      && opens moved.systemd.services.caracole-autochords movedLayout;
    "with dataDir = /data/caracole, tmpfiles creates it and its folders, and nothing in /var/lib" =
      makesFolders moved movedLayout
        "/data/caracole";
    "with dataDir = /data/caracole, both units run with the generated caracole.toml" =
      moved.systemd.services.caracole.serviceConfig.ExecStart
      == "${lib.getExe stubAutochords} --config ${movedConfigFile} run"
      &&
        moved.systemd.services.caracole-autochords.serviceConfig.ExecStart
        == "${lib.getExe stubAutochords} --config ${movedConfigFile} autochords";
    "libraryDir set on its own moves the library alone" =
      hasLayout libraryAlone libraryAloneLayout
      && opens libraryAlone.systemd.services.caracole libraryAloneLayout
      && makesFolders libraryAlone libraryAloneLayout "/data/caracole";
    # The state is /var/lib/caracole itself: one rule for it, 0700.
    "dataDir holding none of the folders is left alone" =
      hasLayout noneInDataDir {
        library = "/srv/tabs";
        music = "/srv/music";
        state = "/var/lib/caracole";
        cache = "/var/cache/caracole";
      }
      && makesFolders noneInDataDir {
        library = "/srv/tabs";
        state = "/var/lib/caracole";
        cache = "/var/cache/caracole";
      } null;
    "without publish, no publish unit, timer or folder exists" =
      !(nuc.systemd.services ? caracole-publish)
      && !(nuc.systemd.timers ? caracole-publish)
      && !(nuc.systemd.tmpfiles.settings.caracole ? ${publishFolder});
    "caracole-publish.service runs `caracole --config <generated caracole.toml> index publish <folder>`, offline" =
      publishSc.ExecStart == "${lib.getExe stub} --config ${configFile} index publish ${publishFolder}"
      && publishSc.Type == "oneshot"
      && publishSc.PrivateNetwork == true
      && !(publishSc ? LoadCredential)
      && sameUser publishSc
      && hardened publishSc;
    "caracole-publish.service may write its folder, notifies on failure and starts nothing after it" =
      lib.elem publishFolder publishSc.ReadWritePaths
      && publish.onFailure == [ "caracole-notify-failure.service" ]
      && publish.onSuccess == [ ]
      && !(publishOn.systemd.services ? caracole-publish-upload)
      && !(publishOn.systemd.services ? caracole-publish-upload-notify);
    "with publish.uploadUser, a publish that succeeds starts caracole-publish-upload-notify.service" =
      uploadPublish.onSuccess == [ "caracole-publish-upload-notify.service" ]
      && uploadPublish.onFailure == [ "caracole-notify-failure.service" ]
      && uploadPublish.serviceConfig.ExecStart == publishSc.ExecStart;
    "caracole-publish-upload-notify.service is a oneshot as root that starts the user's caracole-upload.service" =
      uploadNotify.serviceConfig.Type == "oneshot"
      && !(uploadNotify.serviceConfig ? User)
      && !(uploadNotify.serviceConfig ? DynamicUser)
      && uploadNotify.onSuccess or [ ] == [ ]
      && uploadNotify.onFailure or [ ] == [ ];
    "publish.uploadUser without publish adds no unit, and warns that it does nothing" =
      !(uploadAlone.systemd.services ? caracole-publish)
      && !(uploadAlone.systemd.services ? caracole-publish-upload-notify)
      && says [ "services.caracole.publish.uploadUser does nothing" "publish.enable" ] uploadAlone.warnings;
    "publish.uploadUser with publish is no warning" = !(says [ "uploadUser" ] publishUpload.warnings);
    "caracole-publish.timer fires weekly on Sunday at 05:00" =
      publishOn.systemd.timers.caracole-publish.timerConfig.OnCalendar == "Sun 05:00"
      && publishOn.systemd.timers.caracole-publish.timerConfig.Persistent == true
      && lib.elem "timers.target" publishOn.systemd.timers.caracole-publish.wantedBy;
    "the publish folder is made 2750 caracole:caracole" =
      (
        let
          d = publishOn.systemd.tmpfiles.settings.caracole.${publishFolder}.d;
        in
        d.user == "caracole" && d.group == "caracole" && d.mode == "2750"
      );
    "caracole-admin is installed" = admin != null && adminMoved != null;
    "the configured systems pass every assertion" = lib.all (system: failedAssertions system == [ ]) [
      nuc
      nucAutochords
      moved
      libraryAlone
      noneInDataDir
      webDefault
      webTailnet
      webOpen
      publishOn
      publishUpload
      uploadAlone
    ];
    "settings.state_dir is rejected, for stateDir" = says [
      "stateDir, not settings.state_dir"
    ] stateDirSet;
    "settings.cache_dir is rejected, even when forced" = says [
      "cacheDir, not settings.cache_dir"
    ] cacheDirForced;
    "settings.data_dir is rejected, for dataDir" = says [ "dataDir, not settings.data_dir" ] dataDirSet;
    "settings.library_dir other than libraryDir is rejected" = says [
      "libraryDir, not settings.library_dir"
    ] libraryDirSet;
    "a library under /home, which the sandbox hides, is rejected" = says [
      "ProtectHome"
      ''libraryDir = "/home/alice/Tabs";''
    ] libraryInHome;
    "a dataDir under /root, which the sandbox hides, is rejected, with all it holds" = says [
      "ProtectHome"
      ''dataDir = "/root/caracole";''
      ''stateDir = "/root/caracole/state";''
    ] dataInRoot;
    "a cache under /var/tmp, which the sandbox hides, is rejected" = says [
      "PrivateTmp"
      ''cacheDir = "/var/tmp/caracole";''
    ] cacheInVarTmp;
    "a relative dataDir is rejected" = says [
      "absolute"
      ''dataDir = "data/caracole";''
    ] dataRelative;
    "a stateDir with a trailing slash is rejected" = says [
      "absolute"
      ''stateDir = "/data/caracole/state/";''
    ] stateWithSlash;
    "a musicDir with a .. part is rejected" = says [
      "absolute"
      ''musicDir = "/data/caracole/../music";''
    ] musicWithDots;
    "a libraryDir with whitespace is rejected" = says [
      "absolute"
      ''libraryDir = "/srv/my tabs";''
    ] libraryWithSpace;
    "a state folder inside the library is rejected" = says [
      "none inside another"
      ''stateDir ("/var/lib/caracole/library/.state") is inside libraryDir ("/var/lib/caracole/library")''
    ] stateInLibrary;
    "a library inside the state folder is rejected" = says [
      "none inside another"
      ''libraryDir ("/var/lib/caracole/library") is inside stateDir ("/var/lib/caracole")''
    ] libraryInState;
    "one folder for both the state and the cache is rejected" = says [
      "none inside another"
      ''stateDir and cacheDir are both "/var/lib/caracole/state"''
    ] stateIsCache;
    "the package defaults to this flake's package" =
      defaults.services.caracole.package.drvPath == defaultPackage.drvPath;
    "the auto-chords package defaults to this flake's autochords package" =
      defaults.services.caracole.autochords.package.drvPath == autochordsPackage.drvPath;
    "without the flake, the module builds the same packages from nix/package.nix" =
      standalone.services.caracole.package.drvPath == defaultPackage.drvPath
      && standalone.services.caracole.autochords.package.drvPath == autochordsPackage.drvPath;
    # A caracole started by hand with no --config reads it (src/caracole/service.py); the build below loads it.
    "the service leaves its marker in /etc/caracole/service" =
      nuc.environment.etc ? "caracole/service" && moved.environment.etc ? "caracole/service";
    "the whole system evaluates" =
      nucAutochords.system.build.toplevel.drvPath != ""
      && moved.system.build.toplevel.drvPath != ""
      && webTailnet.system.build.toplevel.drvPath != "";
  };

  broken = lib.attrNames (lib.filterAttrs (_: ok: !ok) expectations);

  unitText = cfg: name: cfg.systemd.units.${name}.text;

  # The generated files, the environment each unit gives caracole, and the
  # folders caracole must then use: the file's explicit paths win over the
  # unit's XDG_CACHE_HOME.
  loads = system: dirs: {
    config = toml.generate "caracole.toml" system.services.caracole.settings;
    env = {
      HOME = "/var/empty";
      inherit (system.systemd.services.caracole.environment) XDG_CACHE_HOME NUMBA_CACHE_DIR;
    };
    paths = {
      library_dir = dirs.library;
      music_dir = dirs.music;
      state_dir = dirs.state;
      cache_dir = dirs.cache;
      wanted_file = "${dirs.library}/wanted.txt";
      overrides_file = "${dirs.library}/overrides.toml";
    };
  };
in
if broken != [ ] then
  throw ''
    caracole module check failed:
    ${lib.concatMapStrings (name: "  - ${name}\n") broken}''
else
  runCommand "caracole-module-check"
    {
      nativeBuildInputs = [ python3 ];
      inherit configFile;
      notifyUnconfigured = bare.systemd.services.caracole-notify-failure.serviceConfig.ExecStart;
      notifyConfigured = notify.serviceConfig.ExecStart;
      adminScript = lib.getExe admin;
      adminAutochordsScript = lib.getExe adminAutochords;
      adminCudaScript = lib.getExe adminCuda;
      adminMovedScript = lib.getExe adminMoved;
      adminPublishScript = lib.getExe (findAdmin publishOn);
      uploadNotifyScript = uploadNotify.serviceConfig.ExecStart;
      systemctl = "${publishUpload.systemd.package}/bin/systemctl";
      runuser = "${pkgs.util-linux}/bin/runuser";
      idProgram = "${pkgs.coreutils}/bin/id";
      movedTmpfiles = "${movedTmpfiles}/lib/tmpfiles.d/caracole.conf";
      passAsFile = [
        "serviceMarker"
        "movedServiceMarker"
        "loadCases"
        "runUnit"
        "timerUnit"
        "notifyUnit"
        "autochordsUnit"
        "movedRunUnit"
        "movedAutochordsUnit"
        "movedNotifyUnit"
        "webUnit"
        "webDefaultUnit"
        "webAutochordsUnit"
        "publishUnit"
        "uploadPublishUnit"
      ];
      loadCases = builtins.toJSON [
        (loads nuc defaultLayout)
        (loads moved movedLayout)
        (loads libraryAlone libraryAloneLayout)
      ];
      serviceMarker = nuc.environment.etc."caracole/service".text;
      movedServiceMarker = moved.environment.etc."caracole/service".text;
      runUnit = unitText nuc "caracole.service";
      timerUnit = unitText nuc "caracole.timer";
      notifyUnit = unitText nuc "caracole-notify-failure.service";
      autochordsUnit = unitText nucAutochords "caracole-autochords.service";
      movedRunUnit = unitText moved "caracole.service";
      movedAutochordsUnit = unitText moved "caracole-autochords.service";
      movedNotifyUnit = unitText moved "caracole-notify-failure.service";
      webUnit = unitText webTailnet "caracole-web.service";
      webDefaultUnit = unitText webDefault "caracole-web.service";
      webAutochordsUnit = unitText webAutochords "caracole-web.service";
      publishUnit = unitText publishOn "caracole-publish.service";
      uploadPublishUnit = unitText publishUpload "caracole-publish.service";
    }
    ''
      # Fails the build when the file has the text: `! grep` would not, since
      # set -e ignores a command whose status is inverted.
      lacks() {
        if grep -q -- "$1" "$2"; then
          echo "$2 has $1" >&2
          exit 1
        fi
      }

      # The generated files must load with caracole's own strict loader, in the
      # units' environment, and name the folders the units open.
      PYTHONPATH=${source}/src python3 - "$loadCasesPath" <<'EOF'
      import json
      import sys
      from pathlib import Path

      from caracole.config import load_config

      with open(sys.argv[1], encoding="utf-8") as f:
          cases = json.load(f)
      for case in cases:
          cfg = load_config(Path(case["config"]), env=case["env"])
          for key, value in case["paths"].items():
              assert getattr(cfg, key) == Path(value), (case["config"], key, getattr(cfg, key))
          print("generated caracole.toml loads:", case["config"])
      cfg = load_config(Path(cases[0]["config"]), env=cases[0]["env"])
      assert cfg.ntfy.url == "https://ntfy.example/caracole", cfg.ntfy.url
      EOF

      # The service's marker names its folders as caracole reads it, so that a caracole started by hand
      # with no --config warns before it writes into its home folders, naming the service's.
      PYTHONPATH=${source}/src python3 - <<'EOF'
      import os
      from pathlib import Path

      from caracole.service import find

      for name, data in (("serviceMarkerPath", "/var/lib/caracole"), ("movedServiceMarkerPath", "/data/caracole")):
          found = find({"CARACOLE_SERVICE_FILE": os.environ[name]})
          assert found is not None, name
          assert found.state_dir == Path(f"{data}/state"), (name, found)
          assert found.library_dir == Path(f"{data}/library"), (name, found)
          print("the service's marker names", found.state_dir, "and", found.library_dir)
      EOF

      # Each unit's command line, as systemd reads it, parses with caracole's own CLI,
      # its values checked as the CLI checks them, and reaches the command the unit is
      # for (stood in for here). caracole-admin's CARACOLE_CONFIG is the root option's
      # variable.
      PYTHONPATH=${source}/src ${cliPython}/bin/python3 - <<'EOF'
      import os
      import shlex

      import typer.main

      from caracole.cli import build_app

      root = typer.main.get_command(build_app())
      config = next(p for p in root.params if p.name == "config")
      assert config.envvar == "CARACOLE_CONFIG", config.envvar
      ran = []
      for name in ("run", "autochords", "serve"):
          root.commands[name].callback = lambda name=name, **params: ran.append((name, params))
      root.commands["index"].commands["publish"].callback = (
          lambda **params: ran.append(("publish", params))
      )
      units = {
          "runUnit": "run", "movedRunUnit": "run",
          "autochordsUnit": "autochords", "movedAutochordsUnit": "autochords",
          "webUnit": "serve", "webDefaultUnit": "serve", "webAutochordsUnit": "serve",
          "publishUnit": "publish",
      }
      for unit, command in units.items():
          with open(os.environ[unit + "Path"], encoding="utf-8") as f:
              (line,) = [line for line in f if line.startswith("ExecStart=")]
          argv = shlex.split(line.removeprefix("ExecStart="))[1:]
          ran.clear()
          root.main(argv, prog_name="caracole", standalone_mode=False)
          assert [name for name, _ in ran] == [command], (unit, argv, ran)
          print(f"{unit}: caracole {shlex.join(argv)}")
          if unit == "webUnit":
              params = ran[0][1]
              assert params["address"] == "100.64.0.7" and params["port"] == 8740, params
      EOF

      # Without ntfy the notifier says so and succeeds; with it, it posts to the
      # topic's URL alone, reading no token and sending no credential.
      "$notifyUnconfigured" > notify.log
      grep -q "not configured" notify.log
      grep -q -- "https://ntfy.example/caracole" "$notifyConfigured"
      lacks Authorization "$notifyConfigured"
      lacks CREDENTIALS_DIRECTORY "$notifyConfigured"

      # caracole-admin runs as the units do: their user, folders and sandbox,
      # network included, and no credentials.
      grep -q -- "CARACOLE_CONFIG=$configFile" "$adminScript"
      grep -q -- "--property=User=caracole" "$adminScript"
      lacks LoadCredential "$adminScript"
      grep -q -- "'--setenv=NUMBA_CACHE_DIR=/var/lib/caracole/cache/numba'" "$adminScript"
      for property in \
        ProtectSystem=strict ProtectHome=yes PrivateTmp=yes PrivateDevices=yes \
        NoNewPrivileges=yes RestrictNamespaces=yes MemoryDenyWriteExecute=yes \
        LockPersonality=yes ProtectProc=invisible CapabilityBoundingSet= \
        SystemCallFilter=@system-service SystemCallFilter=~@privileged \
        RestrictAddressFamilies=AF_INET RestrictAddressFamilies=AF_UNIX \
        ReadWritePaths=/var/lib/caracole/library ReadWritePaths=/var/lib/caracole/state \
        ReadWritePaths=/var/lib/caracole/cache ReadOnlyPaths=-/var/lib/caracole/music \
        RequiresMountsFor=/var/lib/caracole/state; do
        grep -q -- "'--property=$property'" "$adminScript" \
          || { echo "caracole-admin lacks --property=$property" >&2; exit 1; }
      done
      lacks PrivateNetwork "$adminScript"
      # With publish on, it may write the publish folder too (`caracole-admin index publish`); without, never.
      grep -q -- "'--property=ReadWritePaths=/var/lib/caracole/publish'" "$adminPublishScript"
      grep -q -- "'--property=ReadWritePaths=/var/lib/caracole/state'" "$adminPublishScript"
      lacks ReadWritePaths=/var/lib/caracole/publish "$adminScript"
      # With the auto-chords package, as in its unit, torch may generate code.
      grep -q -- "'--property=MemoryDenyWriteExecute=no'" "$adminAutochordsScript"
      # With autochords.cuda it sees the GPU as caracole-web does; without it, no.
      lacks DeviceAllow "$adminAutochordsScript"
      grep -q -- "'--property=PrivateDevices=yes'" "$adminAutochordsScript"
      grep -q -- "'--property=PrivateDevices=no'" "$adminCudaScript"
      grep -q -- "'--property=DevicePolicy=closed'" "$adminCudaScript"
      for device in char-nvidiactl char-nvidia-caps char-nvidia-frontend char-nvidia-uvm char-drm; do
        grep -q -- "'--property=DeviceAllow=$device'" "$adminCudaScript" \
          || { echo "caracole-admin lacks DeviceAllow=$device" >&2; exit 1; }
      done
      lacks MemoryDenyWriteExecute=yes "$adminAutochordsScript"

      # Moved to /data/caracole, caracole-admin opens what the units open there.
      grep -q -- "'--setenv=XDG_CACHE_HOME=/data/caracole/cache'" "$adminMovedScript"
      grep -q -- "'--setenv=NUMBA_CACHE_DIR=/data/caracole/cache/numba'" "$adminMovedScript"
      for property in \
        ReadWritePaths=/data/caracole/library ReadWritePaths=/data/caracole/state \
        ReadWritePaths=/data/caracole/cache ReadOnlyPaths=-/data/caracole/music \
        RequiresMountsFor=/data/caracole/library RequiresMountsFor=/data/caracole/state \
        RequiresMountsFor=/data/caracole/cache; do
        grep -q -- "'--property=$property'" "$adminMovedScript" \
          || { echo "caracole-admin lacks --property=$property" >&2; exit 1; }
      done
      # Nothing still names the default folders, or asks systemd for its own.
      for file in "$adminScript" "$adminMovedScript" "$movedRunUnitPath" \
        "$movedAutochordsUnitPath" "$movedNotifyUnitPath"; do
        lacks StateDirectory "$file"
        lacks CacheDirectory "$file"
      done
      for file in "$adminMovedScript" "$movedRunUnitPath" "$movedAutochordsUnitPath" \
        "$movedNotifyUnitPath" "$movedTmpfiles"; do
        lacks /var/lib/caracole "$file"
        lacks /var/cache/caracole "$file"
      done
      # The rendered tmpfiles.d lines, as systemd-tmpfiles reads them.
      grep -qx -- "'d' '/data/caracole' ':0710' ':caracole' ':caracole' '-' *" "$movedTmpfiles"
      grep -qx -- "'d' '/data/caracole/library' '2775' 'caracole' 'caracole' '-' *" "$movedTmpfiles"
      grep -qx -- "'d' '/data/caracole/state' '0700' 'caracole' 'caracole' '-' *" "$movedTmpfiles"
      grep -qx -- "'d' '/data/caracole/cache' '0700' 'caracole' 'caracole' '-' *" "$movedTmpfiles"

      # The publish unit runs caracole offline and holds no credential.
      grep -qx -- "PrivateNetwork=true" "$publishUnitPath"
      lacks LoadCredential "$publishUnitPath"
      lacks OnSuccess "$publishUnitPath"
      # With an upload user, systemd starts the notifier once it succeeds, and the notifier starts the user's
      # upload in their own manager, with systemd's systemctl by its store path, enqueued and not waited for.
      grep -qx -- "OnSuccess=caracole-publish-upload-notify.service" "$uploadPublishUnitPath"
      # The notifier asks the system manager whether alice's user manager runs (never `--machine=alice@`, whose
      # PAM bridge would start one), and only then starts her upload in it as her, over her own bus.
      grep -qF -- "$systemctl" "$uploadNotifyScript"
      grep -qF -- "$runuser" "$uploadNotifyScript"
      grep -qF -- "$idProgram" "$uploadNotifyScript"
      grep -qxF -- "user=alice" "$uploadNotifyScript"
      lacks "--machine" "$uploadNotifyScript"
      lacks GH_TOKEN "$uploadNotifyScript"
      # Run with stand-ins for id, systemctl and runuser, each scene's answers in the environment.
      mkdir stubs
      cat > stubs/id <<'EOF'
      #!/bin/sh
      [ "$1 $2" = "-u alice" ] && [ -z "$NO_USER" ] && { echo 1000; exit 0; }
      echo "id: '$2': no such user" >&2; exit 1
      EOF
      cat > stubs/systemctl <<'EOF'
      #!/bin/sh
      echo "systemctl $*" >> "$CALLS"
      if [ "$1" = is-active ]; then
        [ "$*" = "is-active --quiet user@1000.service" ] && [ -n "$MANAGER" ] && exit 0
        exit 3
      fi
      echo "XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR DBUS_SESSION_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS" >> "$CALLS"
      [ -z "$START_FAILS" ] && exit 0
      echo "Failed to start caracole-upload.service: Unit caracole-upload.service not found." >&2; exit 5
      EOF
      cat > stubs/runuser <<'EOF'
      #!/bin/sh
      echo "runuser $1 $2 $3" >> "$CALLS"
      shift 3
      exec "$@"
      EOF
      chmod +x stubs/*
      sed -e "s|$systemctl|$PWD/stubs/systemctl|g" -e "s|$runuser|$PWD/stubs/runuser|g" \
        -e "s|$idProgram|$PWD/stubs/id|g" "$uploadNotifyScript" > notify-stubbed
      notify() {
        rm -f calls.log
        status=0
        env CALLS=$PWD/calls.log "$@" bash notify-stubbed > upload-notify.log 2>&1 || status=$?
      }
      # No user manager running: one line, success, and no upload started (no bridge, no session opened).
      notify
      test "$status" = 0 && test "$(wc -l < upload-notify.log)" = 1 || { cat upload-notify.log >&2; exit 1; }
      grep -q "alice's catch-up timer" upload-notify.log
      grep -qxF "systemctl is-active --quiet user@1000.service" calls.log
      lacks "start" calls.log
      lacks runuser calls.log
      # Her manager running: the upload started in it, as her, over her bus, not waited for.
      notify MANAGER=1
      test "$status" = 0 || { cat upload-notify.log >&2; exit 1; }
      grep -qxF "runuser -u alice --" calls.log
      grep -qxF "systemctl --user start --no-block caracole-upload.service" calls.log
      grep -qxF "XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus" calls.log
      grep -q "started alice's caracole-upload.service" upload-notify.log
      # A start that fails while her manager runs (no such unit, a bus error) fails the notifier, in its own words.
      notify MANAGER=1 START_FAILS=1
      test "$status" = 5 || { echo "status $status" >&2; cat upload-notify.log >&2; exit 1; }
      grep -q "Unit caracole-upload.service not found" upload-notify.log
      # No such user: a misconfiguration, a failure.
      notify NO_USER=1
      test "$status" != 0 || { cat upload-notify.log >&2; exit 1; }
      grep -q "no such user" upload-notify.log

      # No unit holds a secret: caracole reads none.
      for file in "$runUnitPath" "$autochordsUnitPath" "$notifyUnitPath" "$webUnitPath" "$webDefaultUnitPath"; do
        lacks LoadCredential "$file"
      done

      # caracole-web, as systemd reads it.
      grep -q -- " serve --address 100.64.0.7 --port 8740 " "$webUnitPath"
      grep -qx -- "Restart=on-failure" "$webUnitPath"
      grep -qx -- "RestartMode=direct" "$webUnitPath"
      grep -qx -- "StartLimitIntervalSec=600" "$webUnitPath"
      grep -qx -- "StartLimitBurst=30" "$webUnitPath"

      mkdir -p $out/data-caracole
      cp "$configFile" $out/caracole.toml
      cp "$serviceMarkerPath" $out/service
      cp "$runUnitPath" $out/caracole.service
      cp "$timerUnitPath" $out/caracole.timer
      cp "$notifyUnitPath" $out/caracole-notify-failure.service
      cp "$autochordsUnitPath" $out/caracole-autochords.service
      cp "$webUnitPath" $out/caracole-web.service
      cp "$movedRunUnitPath" $out/data-caracole/caracole.service
      cp "$movedTmpfiles" $out/data-caracole/caracole-tmpfiles.conf
    ''
