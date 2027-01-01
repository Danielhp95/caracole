# services.caracole: a nightly `caracole run` as a hardened oneshot on a timer
# (with auto-chords on, the auto-chords package's, which also takes the audio
# of up to 50 songs a night from YouTube), an optional auto-chords unit after
# it with no network, an optional caracole-web (`caracole serve`: the library
# page and song requests), an ntfy message when one fails, `caracole-admin`
# for the interactive commands, and /etc/caracole/service, which tells a
# caracole started by hand with no --config that the service is here.
# Everything caracole keeps sits in one folder, dataDir, unless an option
# moves a part. Its options are told in docs/nixos.md: an option added,
# removed or renamed, or whose default or description changes, changes that
# document's table and examples in the same commit.
{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.services.caracole;
  toml = pkgs.formats.toml { };
  configFile = toml.generate "caracole.toml" cfg.settings;

  # The four folders by option, and dataDir, which holds them by default.
  folders = [
    "libraryDir"
    "musicDir"
    "stateDir"
    "cacheDir"
  ];
  dirs = [ "dataDir" ] ++ folders;
  # The caracole.toml key of each.
  keys = {
    dataDir = "data_dir";
    libraryDir = "library_dir";
    musicDir = "music_dir";
    stateDir = "state_dir";
    cacheDir = "cache_dir";
  };
  # The folders as the generated caracole.toml names them: the paths the units'
  # sandbox opens. Not data_dir, which these four would win over.
  dirSettings = lib.listToAttrs (map (name: lib.nameValuePair keys.${name} cfg.${name}) folders);

  inside = parent: dir: lib.hasPrefix "${parent}/" dir;
  # Options with their paths, one per line, for a message.
  listed = lib.concatMapStrings (name: "\n  ${name} = \"${cfg.${name}}\";");

  # What caracole writes. The hardened units may write there and nowhere else.
  writable = [
    cfg.libraryDir
    cfg.stateDir
    cfg.cacheDir
  ];

  # Hardening every unit here shares: plan §6 plus the usual extras. RemoveIPC
  # is left out because the caracole units and caracole-admin share one user.
  sandbox = {
    NoNewPrivileges = true;
    ProtectSystem = "strict";
    ProtectHome = true;
    PrivateTmp = true;
    PrivateDevices = true;
    PrivateMounts = true;
    ProtectProc = "invisible";
    ProtectKernelTunables = true;
    ProtectKernelModules = true;
    ProtectKernelLogs = true;
    ProtectControlGroups = true;
    ProtectClock = true;
    ProtectHostname = true;
    RestrictAddressFamilies = [
      "AF_INET"
      "AF_INET6"
      "AF_UNIX"
    ];
    RestrictNamespaces = true;
    RestrictRealtime = true;
    RestrictSUIDSGID = true;
    MemoryDenyWriteExecute = true;
    LockPersonality = true;
    SystemCallArchitectures = "native";
    SystemCallFilter = [
      "@system-service"
      "~@privileged"
    ];
    SystemCallErrorNumber = "EPERM";
    CapabilityBoundingSet = "";
  };

  # Who caracole runs as: both units and caracole-admin.
  identity = {
    User = "caracole";
    Group = "caracole";
    # The files it writes are group-writable: Syncthing, in group caracole, syncs
    # the library both ways (the inbox, edits from a phone). The database
    # stays with the caracole user alone, in a folder of mode 0700.
    UMask = "0007";
  };

  # No StateDirectory or CacheDirectory: systemd keeps those in /var/lib and
  # /var/cache only, so tmpfiles creates the folders and the state and cache
  # are opened like the library.
  paths = {
    ReadWritePaths = writable;
    # "-": the music folder may not exist yet.
    ReadOnlyPaths = [ "-${cfg.musicDir}" ];
  };

  # HOME (/var/empty) is read-only, and librosa's numba refuses to import
  # without a writable cache ("no locator available"); torch caches there too.
  # caracole's own cache is cache_dir in the generated file, which wins over these.
  cacheEnv = {
    XDG_CACHE_HOME = cfg.cacheDir;
    NUMBA_CACHE_DIR = "${cfg.cacheDir}/numba";
  };

  # The model files for auto-chords. Null ones stay unset, so the package
  # wrapper's --set-default values apply; settings.autochords wins over both.
  modelEnv = lib.filterAttrs (_: value: value != null) {
    CARACOLE_BTC_WEIGHTS = cfg.autochords.btcWeights;
    CARACOLE_BEAT_CHECKPOINT = cfg.autochords.beatCheckpoint;
    CARACOLE_WHISPER_MODEL = cfg.autochords.whisperModel;
    CARACOLE_DEMUCS_MODEL = cfg.autochords.separatorModel;
  };

  # The GPU, for the units that run a transcription: caracole-web (its job
  # children) and caracole-admin, never the nightly units. Whisper uses CUDA and
  # demucs-rs uses Vulkan (wgpu), so both need the NVIDIA device nodes; Vulkan's
  # ICD and libraries come from /run/opengl-driver, which ProtectSystem=strict
  # leaves readable. DeviceAllow takes device groups (from /proc/devices), not
  # path globs. The entries are nixpkgs' ollama module's
  # (nixos/modules/services/misc/ollama.nix) for CUDA: char-nvidiactl,
  # char-nvidia-caps, char-nvidia-frontend, char-nvidia-uvm. Its char-drm
  # (listed there for ROCm) is /dev/dri, which Vulkan opens. Its char-fb,
  # char-kfd and /dev/dxg (ROCm, WSL) are left out. DevicePolicy=closed and
  # PrivateDevices=false are its too (PrivateDevices hides the nodes), and
  # `render` is its SupplementaryGroups; `video` is for the /dev/dri/card* nodes.
  gpu = lib.optionalAttrs cfg.autochords.cuda {
    PrivateDevices = false;
    DevicePolicy = "closed";
    DeviceAllow = [
      "char-nvidiactl"
      "char-nvidia-caps"
      "char-nvidia-frontend"
      "char-nvidia-uvm"
      "char-drm"
    ];
    SupplementaryGroups = [
      "video"
      "render"
    ];
  };

  # The nightly run takes the audio of songs nobody has charted from YouTube
  # (src/caracole/youtube_fetch.py) only when it could make chords of it: when
  # it finds auto-chords' packages, its model files and yt-dlp, which the
  # auto-chords package has. So with auto-chords on, the run is that package's,
  # with the model paths, as caracole-admin and caracole-web are: their pages
  # say whether caracole takes that audio, so they must find what the run
  # finds. The run imports no torch, and yt-dlp's deno runs without its JIT,
  # so its MemoryDenyWriteExecute stays; caracole-web's goes (below).
  runPackage = if cfg.autochords.enable then cfg.autochords.package else cfg.package;
  runEnv = cacheEnv // lib.optionalAttrs cfg.autochords.enable modelEnv;

  # `caracole serve`'s options, from services.caracole.web. Their types allow no
  # whitespace or quote, so they need no quoting on the ExecStart line.
  webArgs = lib.concatStringsSep " " (
    [
      "--address"
      cfg.web.address
      "--port"
      (toString cfg.web.port)
    ]
    ++ lib.concatMap (host: [
      "--allow-host"
      host
    ]) cfg.web.allowedHosts
  );

  ntfyUrl = cfg.settings.ntfy.url or "";

  # As root, after a publish that succeeded: the upload user's own caracole-upload.service started in their
  # manager, never waited for. Their manager is asked of the system manager first and reached over their own bus:
  # `systemctl --user --machine=<user>@` would go through a PAM login bridge, which starts a manager that isn't
  # running, for logind to stop seconds later. A manager that isn't running is no failure: the user's catch-up
  # timer uploads it. Anything else that goes wrong (no such user, no such unit, a bus error) fails this unit.
  uploadUser = toString cfg.publish.uploadUser;
  uploadNotify = pkgs.writeShellApplication {
    name = "caracole-publish-upload-notify";
    text = ''
      user=${lib.escapeShellArg uploadUser}
      systemctl=${config.systemd.package}/bin/systemctl
      uid=$(${pkgs.coreutils}/bin/id -u "$user")
      if ! "$systemctl" is-active --quiet "user@$uid.service"; then
        echo "$user's user manager isn't running, so the upload waits for $user's catch-up timer (caracole-upload.timer)"
        exit 0
      fi
      ${pkgs.util-linux}/bin/runuser -u "$user" -- ${pkgs.coreutils}/bin/env XDG_RUNTIME_DIR="/run/user/$uid" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
        "$systemctl" --user start --no-block caracole-upload.service
      echo "started $user's caracole-upload.service"
    '';
  };

  notifyFailure = pkgs.writeShellApplication {
    name = "caracole-notify-failure";
    runtimeInputs = [ pkgs.curl ];
    text = ''
      url=${lib.escapeShellArg ntfyUrl}
      if [ -z "$url" ]; then
        echo "a caracole unit failed; ntfy is not configured (services.caracole.settings.ntfy.url), so nothing was sent"
        exit 0
      fi

      # systemd sets MONITOR_* for a unit started through OnFailure=.
      unit=''${MONITOR_UNIT:-caracole.service}
      result=''${MONITOR_SERVICE_RESULT:-failed}
      args=(
        --silent --show-error --fail-with-body --max-time 30 --retry 3
        --header "Title: caracole: $unit failed"
        --header "Priority: high"
        --header "Tags: warning"
        --data-binary "$unit failed on ${config.networking.hostName} ($result). See: journalctl -u $unit"
      )

      curl "''${args[@]}" "$url"
    '';
  };

  # caracole as its units run it, for `index build` and one-off commands: a
  # transient unit under the caracole user, in the units' sandbox, with the
  # same folders and generated config. It keeps the network
  # (`index build` and `get` need it). With the auto-chords
  # package when that is on, so `caracole-admin autochords` and `youtube` work
  # too, and then, as in the auto-chords unit, without MemoryDenyWriteExecute.
  adminPackage = runPackage;
  adminEnv = {
    CARACOLE_CONFIG = configFile;
  }
  // cacheEnv
  // lib.optionalAttrs cfg.autochords.enable modelEnv;
  adminProperties =
    sandbox
    // identity
    // paths
    // {
      # As the units: started once the folders' file systems are mounted.
      RequiresMountsFor = writable;
    }
    # `sudo caracole-admin index publish <publish.folder>` writes there, as the publish unit does.
    // lib.optionalAttrs cfg.publish.enable { ReadWritePaths = writable ++ [ cfg.publish.folder ]; }
    // lib.optionalAttrs cfg.autochords.enable { MemoryDenyWriteExecute = false; }
    // lib.optionalAttrs cfg.autochords.enable gpu;
  # One --property per list item, as a unit file gets one line per item (for
  # SystemCallFilter, the order is the units' too); booleans as yes or no.
  property =
    name: value:
    map (v: "--property=${name}=${if lib.isBool v then (if v then "yes" else "no") else toString v}") (
      lib.toList value
    );
  adminArgs =
    lib.mapAttrsToList (name: value: "--setenv=${name}=${value}") adminEnv
    ++ lib.concatLists (lib.mapAttrsToList property adminProperties);
  caracoleAdmin = pkgs.writeShellApplication {
    name = "caracole-admin";
    runtimeInputs = [ config.systemd.package ];
    text = ''
      if [ "$EUID" -ne 0 ]; then
        echo "caracole-admin starts a system unit as the caracole user: run it with sudo" >&2
        exit 1
      fi
      # --pty on a terminal (review and remove ask questions), --pipe otherwise.
      exec systemd-run --quiet --collect --wait --pty --pipe \
        ${lib.escapeShellArgs adminArgs} \
        -- ${lib.getExe adminPackage} "$@"
    '';
  };
in
{
  options.services.caracole = {
    enable = lib.mkEnableOption "caracole, the nightly chord sheet, lyrics and guitar part library";

    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.callPackage ./package.nix { };
      defaultText = lib.literalExpression "pkgs.callPackage ./package.nix { }";
      description = "The caracole package. The flake's module sets it to the flake's build.";
    };

    dataDir = lib.mkOption {
      # A string, as are the folders below, so it is never copied to the store.
      type = lib.types.str;
      default = "/var/lib/caracole";
      example = "/data/caracole";
      description = ''
        The folder that holds everything caracole keeps: `library`, `music`,
        `state` and `cache`, unless libraryDir, musicDir, stateDir or cacheDir
        puts one elsewhere. When missing, it is created as `caracole:caracole`, mode
        0710, so that the group gets through to the library and the music. An
        existing folder keeps its owner and mode, so it can be one that other
        things share, such as a disk's root; it must then let `caracole` and its
        group through.
      '';
    };

    libraryDir = lib.mkOption {
      type = lib.types.str;
      default = "${cfg.dataDir}/library";
      defaultText = lib.literalExpression ''"''${config.services.caracole.dataDir}/library"'';
      description = ''
        The library caracole writes: sheets, lyrics, guitar parts, PDFs,
        `index.html` (the library page), `_todo.md`, `wanted.txt`,
        `overrides.toml`, `songbooks.toml` and `_inbox/`, where you drop files
        for it to file. It is created setgid, group `caracole`, mode 2775, so a
        Syncthing user in that group can share it.
      '';
    };

    musicDir = lib.mkOption {
      type = lib.types.str;
      default = "${cfg.dataDir}/music";
      defaultText = lib.literalExpression ''"''${config.services.caracole.dataDir}/music"'';
      description = ''
        Purchased audio, read-only, for auto-chords. It may not exist yet:
        whoever fills it creates it.
      '';
    };

    stateDir = lib.mkOption {
      type = lib.types.str;
      default = "${cfg.dataDir}/state";
      defaultText = lib.literalExpression ''"''${config.services.caracole.dataDir}/state"'';
      description = ''
        The database, its last three copies (`backups/`, made at the end of
        each nightly run), the audio files you give caracole (`audio/`) and
        caracole's lock: back it up, but don't share it. It is created as
        `caracole:caracole`, mode 0700.
      '';
    };

    cacheDir = lib.mkOption {
      type = lib.types.str;
      default = "${cfg.dataDir}/cache";
      defaultText = lib.literalExpression ''"''${config.services.caracole.dataDir}/cache"'';
      description = ''
        Every raw HTTP response, kept forever, the private folders PDFs are made
        in, and numba's and torch's caches. It is created as `caracole:caracole`,
        mode 0700. Losing it costs only requests.
      '';
    };

    schedule = lib.mkOption {
      type = lib.types.str;
      default = "*-*-* 03:30";
      description = "When `caracole run` starts (systemd.time(7) calendar event), up to 45 minutes late.";
    };

    settings = lib.mkOption {
      inherit (toml) type;
      default = { };
      example = lib.literalExpression ''
        {
          ntfy.url = "https://ntfy.sh/my-caracole-topic";
          providers.ug.budget = 40;
        }
      '';
      description = ''
        caracole.toml, as src/caracole/config.py reads it. Unknown keys are fatal
        there. `library_dir`, `music_dir`, `state_dir` and `cache_dir` come from
        the options above, the folders the units' sandbox opens: set those, not
        these keys or `data_dir`. caracole reads no secret: `ntfy.url` is the
        topic's URL alone, posted to with no token.
      '';
    };

    web = {
      enable = lib.mkEnableOption ''
        caracole-web: `caracole serve`, the library page over HTTP with a form to
        request songs, each request run as caracole commands, one at a time,
        under caracole's lock'';

      address = lib.mkOption {
        type = lib.types.strMatching "[^[:space:]\"'\\\\]+";
        default = "127.0.0.1";
        example = "100.64.0.7";
        description = ''
          Where caracole-web listens. 127.0.0.1, the default, is this machine
          alone (reach it through `ssh -L` or a reverse proxy). The host's tailnet
          or LAN address opens it to those networks, and 0.0.0.0 to every
          network. It has no sign-in: anyone who can reach it can read the
          library and request songs, so listen only on a network you trust (your
          LAN or tailnet), and see `openFirewall`.
        '';
      };

      port = lib.mkOption {
        type = lib.types.port;
        default = 8737;
        description = "The port caracole-web listens on, 1024 or above: the unit has no capabilities.";
      };

      allowedHosts = lib.mkOption {
        type = lib.types.listOf (lib.types.strMatching "[A-Za-z0-9._:-]+");
        default = [ ];
        example = [ "nuc.example-tailnet.ts.net" ];
        description = ''
          More names caracole-web answers to, such as its full tailnet name. It
          answers to localhost, any IP address, and the host's name and its
          `.local` name already, and refuses every other name a browser sends,
          so that no other site can reach it under a name of its own (DNS
          rebinding).
        '';
      };

      openFirewall = lib.mkOption {
        type = lib.types.bool;
        default = false;
        description = ''
          Open `port` in the firewall on every interface, for a LAN address. A
          tailnet whose interface is in `networking.firewall.trustedInterfaces`
          needs no opening.
        '';
      };
    };

    publish = {
      enable = lib.mkEnableOption ''
        the weekly caracole-publish unit: `caracole index publish` writes a gzip
        of every site index into `publish.folder`, offline, for the owner to
        upload to GitHub with their own login (docs/nixos.md)'';

      folder = lib.mkOption {
        type = lib.types.path;
        default = "${cfg.dataDir}/publish";
        defaultText = lib.literalExpression ''"''${config.services.caracole.dataDir}/publish"'';
        description = ''
          Where the gzip is written, an absolute path. Mode 2750, owner and
          group caracole, so a user in group caracole may read it to upload
          it. The module checks it less than the folders above: keep it out
          of /home, /root, /run/user, /tmp and /var/tmp, which the units'
          sandbox hides, and write it as a string ("/data/publish"), since a
          Nix path (/data/publish) would be copied to the store.
        '';
      };

      calendar = lib.mkOption {
        type = lib.types.str;
        default = "Sun 05:00";
        description = "When the publish unit runs, as a systemd OnCalendar value.";
      };

      uploadUser = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        example = "alice";
        description = ''
          The user whose own systemd user service, `caracole-upload.service`,
          uploads the file (docs/nixos.md). Once a publish succeeds,
          caracole-publish-upload-notify.service starts it in that user's
          manager, if it is running (it never starts one: an upload in a
          manager with no session would find gh's keyring locked). When it
          isn't, the notifier says so in one line and succeeds, and the upload
          waits for that user's catch-up timer; any other failure fails the
          notifier, never the publish. A user path unit can't do this: systemd
          watches every folder from / down to the file, and dataDir is 0710.
        '';
      };
    };

    autochords = {
      enable = lib.mkEnableOption ''
        the caracole-autochords unit, run after each successful caracole run. The
        nightly run then runs the auto-chords package too, so that it takes the
        audio of up to 50 songs nobody has charted from YouTube each night, for this
        unit to make chords of, unless settings.providers.youtube.enabled is false'';

      package = lib.mkOption {
        type = lib.types.package;
        default = cfg.package.override { withAutochords = true; };
        defaultText = lib.literalExpression "config.services.caracole.package.override { withAutochords = true; }";
        description = ''
          caracole with the autochords extra (torch, beat-this, librosa,
          openai-whisper), and yt-dlp, demucs (demucs-rs) and ffmpeg on its
          PATH. Its wrapper defaults CARACOLE_BTC_WEIGHTS,
          CARACOLE_BEAT_CHECKPOINT, CARACOLE_WHISPER_MODEL and
          CARACOLE_DEMUCS_MODEL to the model files fetched by
          nix/autochords.nix, so the offline unit needs nothing else. With
          auto-chords on, the nightly run, caracole-web and caracole-admin run
          it too.
        '';
      };

      cuda = lib.mkEnableOption ''
        the GPU for the transcription of lyrics from the audio (Whisper on CUDA,
        demucs-rs on Vulkan), which caracole-web's job children and caracole-admin
        run: the flake's module then defaults `package` to its autochords-cuda
        build (on torch-bin: about 10 GB against the CPU build's 6.7 GB, with
        unfree CUDA libraries) and these two units see
        the NVIDIA devices (PrivateDevices off, DeviceAllow for the GPU's groups).
        The nightly units keep their sandbox, and BTC and beat_this stay on the CPU.
        It needs the NVIDIA driver (hardware.graphics, hardware.nvidia) on the host,
        and autochords.enable: without it, it does nothing (a warning says so).
        nix/module.nix imported on its own, without the flake, leaves `package` as
        it is: set it to a CUDA build of caracole yourself'';

      whisperModel = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = ''
          Another Whisper checkpoint, as CARACOLE_WHISPER_MODEL. Null leaves the
          package's own (large-v3); settings.autochords.whisper_model wins over both.
        '';
      };

      separatorModel = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = ''
          Another demucs-rs model (safetensors), as CARACOLE_DEMUCS_MODEL. Null leaves
          the package's own (htdemucs); settings.autochords.separator_model wins over both.
        '';
      };

      btcWeights = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = ''
          Other BTC chord model weights, as CARACOLE_BTC_WEIGHTS. Null leaves the
          package's own; settings.autochords.btc_weights wins over both.
        '';
      };

      beatCheckpoint = lib.mkOption {
        type = lib.types.nullOr lib.types.path;
        default = null;
        description = ''
          Another beat_this checkpoint, as CARACOLE_BEAT_CHECKPOINT. Null leaves
          the package's own; settings.autochords.beat_checkpoint wins over both.
        '';
      };
    };
  };

  config = lib.mkIf cfg.enable {
    # Not an assertion: a GPU asked for and not used breaks nothing.
    warnings =
      lib.optional (cfg.autochords.cuda && !cfg.autochords.enable) ''
        services.caracole.autochords.cuda does nothing without services.caracole.autochords.enable: the GPU is
        for the transcription of lyrics from the audio, which only the auto-chords package runs.''
      ++ lib.optional (cfg.publish.uploadUser != null && !cfg.publish.enable) ''
        services.caracole.publish.uploadUser does nothing without services.caracole.publish.enable: it starts
        the user's upload once a publish succeeds, and no publish runs.'';

    assertions =
      let
        # The options whose caracole.toml key settings sets to a path of its own.
        stray = lib.filter (
          name:
          let
            key = keys.${name};
          in
          cfg.settings ? ${key} && cfg.settings.${key} != dirSettings.${key} or null
        ) dirs;
        # Absolute, without whitespace, a trailing slash or an empty, "." or
        # ".." part: one spelling per folder, so that the checks below can
        # compare paths as strings.
        plain =
          dir:
          builtins.match "(/[^/[:space:]]+)+" dir != null
          && !(lib.elem "." (lib.splitString "/" dir) || lib.elem ".." (lib.splitString "/" dir));
        notPlain = lib.filter (name: !plain cfg.${name}) dirs;
        # The ones the units' sandbox hides.
        hidden = lib.filter (
          name:
          lib.any (top: cfg.${name} == top || inside top cfg.${name}) [
            "/home"
            "/root"
            "/run/user"
            "/tmp"
            "/var/tmp"
          ]
        ) dirs;
        # Each pair of the four that is one folder, or one inside the other.
        pairs = lib.concatLists (
          lib.imap0 (i: a: map (b: { inherit a b; }) (lib.drop (i + 1) folders)) folders
        );
        tangle =
          { a, b }:
          let
            shown = name: "${name} (\"${cfg.${name}}\")";
          in
          if cfg.${a} == cfg.${b} then
            [ "${a} and ${b} are both \"${cfg.${a}}\"" ]
          else if inside cfg.${a} cfg.${b} then
            [ "${shown b} is inside ${shown a}" ]
          else if inside cfg.${b} cfg.${a} then
            [ "${shown a} is inside ${shown b}" ]
          else
            [ ];
        tangles = lib.concatMap tangle pairs;
      in
      [
        {
          assertion = stray == [ ];
          message = ''
            services.caracole: the units' sandbox opens the folders the options
            name, and the generated caracole.toml names them, so set the options
            instead of their keys in settings:${
              lib.concatMapStrings (name: "\n  ${name}, not settings.${keys.${name}}") stray
            }
          '';
        }
        {
          assertion = notPlain == [ ];
          message = ''
            services.caracole: these must be absolute paths without whitespace, a
            trailing slash or a "." or ".." part, such as "/data/caracole":${listed notPlain}
          '';
        }
        {
          assertion = hidden == [ ];
          message = ''
            services.caracole: the units' sandbox hides /home, /root and /run/user
            (ProtectHome) and /tmp and /var/tmp (PrivateTmp), so these must be
            elsewhere:${listed hidden}
          '';
        }
        {
          assertion = !cfg.web.enable || cfg.web.port >= 1024;
          message = ''
            services.caracole.web.port must be 1024 or above: caracole-web runs
            without capabilities, so it can't listen on port ${toString cfg.web.port}.
          '';
        }
        {
          assertion = tangles == [ ];
          message = ''
            services.caracole: libraryDir, musicDir, stateDir and cacheDir must be
            four folders, none inside another: the state and the cache are
            caracole's alone, while Syncthing writes the library and the music.${
              lib.concatMapStrings (tangle: "\n  ${tangle}") tangles
            }
          '';
        }
      ];

    # The generated file names the folders the sandbox opens. At default
    # priority, so that a value settings sets shows, for the assertion above.
    services.caracole.settings = lib.mapAttrs (_: lib.mkDefault) dirSettings;

    users.users.caracole = {
      isSystemUser = true;
      group = "caracole";
      description = "caracole";
    };
    users.groups.caracole = { };

    systemd.tmpfiles.settings.caracole = {
      # setgid, so whatever Syncthing or caracole creates inside stays in group caracole.
      ${cfg.libraryDir}.d = {
        user = "caracole";
        group = "caracole";
        mode = "2775";
      };
      # The database, the lock and every response.
      ${cfg.stateDir}.d = {
        user = "caracole";
        group = "caracole";
        mode = "0700";
      };
      ${cfg.cacheDir}.d = {
        user = "caracole";
        group = "caracole";
        mode = "0700";
      };
    }
    // lib.optionalAttrs cfg.publish.enable {
      ${cfg.publish.folder}.d = {
        user = "caracole";
        group = "caracole";
        mode = "2750";
      };
    }
    # dataDir, when it holds any of the four: the group gets through to the
    # library and the music, and no further. ":" applies the owner and mode
    # only to a folder tmpfiles creates, so one that exists keeps its own.
    // lib.optionalAttrs (lib.any (name: inside cfg.dataDir cfg.${name}) folders) {
      ${cfg.dataDir}.d = {
        user = ":caracole";
        group = ":caracole";
        mode = ":0710";
      };
    };

    systemd.services.caracole = {
      description = "caracole nightly run: sync, match, fetch and write the library";
      wants = [ "network-online.target" ];
      after = [ "network-online.target" ];
      onFailure = [ "caracole-notify-failure.service" ];
      # OnSuccess rather than Wants/After: auto-chords follows only a run that
      # finished, and can still be started on its own without starting a run.
      onSuccess = lib.optional cfg.autochords.enable "caracole-autochords.service";
      # A switch never cuts a run short; the next run uses the new unit.
      restartIfChanged = false;
      unitConfig.RequiresMountsFor = writable;
      environment = runEnv;
      serviceConfig =
        sandbox
        // identity
        // paths
        // {
          Type = "oneshot";
          # --config is a root option of the CLI, so it precedes the subcommand.
          ExecStart = "${lib.getExe runPackage} --config ${configFile} run";
          # SIGTERM stops caracole as Ctrl-C does (exit 130, its cleanup run): a stop is no failure.
          SuccessExitStatus = "130";
          # The run tells systemd where it is (sd_notify's STATUS=, progress.py), so `systemctl status caracole`
          # says "Status: [6/19] lyrics · LRCLIB · 37 of up to 200 requests"; the wrapper execs, so the main
          # process is caracole's own.
          NotifyAccess = "main";
          # The polite pauses alone come to about 15 minutes, 20 at most (a quarter
          # of what they were before 2026-11-03, the owner's choice): 100 UG (60 before 2026-12-05), 30 LaCuerda,
          # 20 gtptabs.com, 20 harptabs.com and 20 iReal Pro forum requests 2.5-5 s apart, 20 gametabs.net
          # ones 0.25 s apart, 200 LRCLIB ones 0.25-0.5 s apart, 60 Megalobiz ones 0.5-1 s
          # apart; 100 yt-dlp runs 3.75-7.5 s apart add about 9 minutes, 12.5 at most (50 before 2027-01-01, 6 before 2026-11-27). AZLyrics has no pause.
          # The answers, yt-dlp's downloads (a usual song under a minute; at their time limits, 17 minutes a song,
          # 50 songs would pass this timeout: such a night is cut here and its songs wait for the next), the PDFs and the lookups the run hands its lock to
          # come on top; a hung run must not hold the next night's.
          TimeoutStartSec = "3h";
        };
    };

    systemd.timers.caracole = {
      description = "Nightly caracole run";
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = cfg.schedule;
        Persistent = true;
        RandomizedDelaySec = "45m";
      };
    };

    # Weekly, the site indexes gzipped into a folder: no network, no token.
    systemd.services.caracole-publish = lib.mkIf cfg.publish.enable {
      description = "caracole publish: gzip the site indexes for upload";
      onFailure = [ "caracole-notify-failure.service" ];
      # The owner's upload, started by the system: a user path unit can't watch a file under the 0710 dataDir.
      onSuccess = lib.optional (cfg.publish.uploadUser != null) "caracole-publish-upload-notify.service";
      restartIfChanged = false;
      unitConfig.RequiresMountsFor = writable;
      environment = cacheEnv;
      serviceConfig =
        sandbox
        // identity
        // paths
        // {
          ReadWritePaths = writable ++ [ cfg.publish.folder ];
          Type = "oneshot";
          ExecStart = "${lib.getExe cfg.package} --config ${configFile} index publish ${cfg.publish.folder}";
          # SIGTERM stops caracole as Ctrl-C does (exit 130, its cleanup run): a stop is no failure.
          SuccessExitStatus = "130";
          PrivateNetwork = true;
          TimeoutStartSec = "1h";
        };
    };

    systemd.services.caracole-publish-upload-notify =
      lib.mkIf (cfg.publish.enable && cfg.publish.uploadUser != null)
        {
          description = "Start ${uploadUser}'s caracole-upload.service after a publish";
          restartIfChanged = false;
          serviceConfig = {
            Type = "oneshot";
            # As root, which may reach any user's manager.
            ExecStart = lib.getExe uploadNotify;
          };
        };

    systemd.timers.caracole-publish = lib.mkIf cfg.publish.enable {
      description = "Weekly caracole index publish";
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = cfg.publish.calendar;
        Persistent = true;
      };
    };

    systemd.services.caracole-autochords = lib.mkIf cfg.autochords.enable {
      description = "caracole auto-chords: chord sheets from purchased audio, offline";
      after = [ "caracole.service" ];
      onFailure = [ "caracole-notify-failure.service" ];
      restartIfChanged = false;
      unitConfig.RequiresMountsFor = writable;
      environment = cacheEnv // modelEnv;
      serviceConfig =
        sandbox
        // identity
        // paths
        // {
          Type = "oneshot";
          ExecStart = "${lib.getExe cfg.autochords.package} --config ${configFile} autochords";
          # SIGTERM stops caracole as Ctrl-C does (exit 130, its cleanup run): a stop is no failure.
          SuccessExitStatus = "130";
          # The model files ship with the package: no network at all.
          PrivateNetwork = true;
          # PyTorch's CPU kernels generate code at run time.
          MemoryDenyWriteExecute = false;
          # A first backlog of purchases can take a while on a CPU.
          TimeoutStartSec = "6h";
          CPUSchedulingPolicy = "batch";
          IOSchedulingClass = "idle";
        };
    };

    # The library page, and song requests: `caracole serve`, with no sign-in. A
    # request runs caracole commands in this unit, one at a time, each under
    # caracole's lock, so it has the nightly run's folders, network and sandbox.
    # With auto-chords on, it runs the nightly run's package (runPackage), and
    # one of those commands, a sheet from a YouTube video (`caracole youtube
    # --sheet`, src/caracole/youtube_sheet.py), runs yt-dlp on the youtube
    # step's terms and then auto-chords' models, whose PyTorch generates code at
    # run time: so, as in the auto-chords unit and caracole-admin, without
    # MemoryDenyWriteExecute. Without auto-chords it keeps it, and the page
    # offers no such sheet.
    systemd.services.caracole-web = lib.mkIf cfg.web.enable {
      description = "caracole web: the library page and song requests";
      wantedBy = [ "multi-user.target" ];
      wants = [ "network-online.target" ];
      after = [ "network-online.target" ];
      onFailure = [ "caracole-notify-failure.service" ];
      # A fault that lasts (the port taken, the address gone) fails the unit for
      # good after 30 starts in 10 minutes, about 5 minutes of retries, with one
      # alert.
      startLimitIntervalSec = 600;
      startLimitBurst = 30;
      unitConfig.RequiresMountsFor = writable;
      environment = runEnv;
      serviceConfig =
        sandbox
        // identity
        // paths
        // {
          Type = "exec";
          ExecStart = "${lib.getExe runPackage} --config ${configFile} serve ${webArgs}";
          # SIGTERM stops caracole as Ctrl-C does (exit 130, its cleanup run): a stop is no failure.
          SuccessExitStatus = "130";
          # A tailnet address may not exist yet at boot: try again until it does.
          Restart = "on-failure";
          RestartSec = "10s";
          # Straight back to starting, not through `failed`, which would start
          # OnFailure= and send an alert on every try.
          RestartMode = "direct";
        }
        // lib.optionalAttrs cfg.autochords.enable ({ MemoryDenyWriteExecute = false; } // gpu);
    };

    networking.firewall.allowedTCPPorts = lib.mkIf (cfg.web.enable && cfg.web.openFirewall) [
      cfg.web.port
    ];

    systemd.services.caracole-notify-failure = {
      description = "Tell ntfy that a caracole unit failed";
      wants = [ "network-online.target" ];
      after = [ "network-online.target" ];
      serviceConfig = sandbox // {
        Type = "oneshot";
        # Its own throwaway user: it needs nothing of caracole's.
        DynamicUser = true;
        ExecStart = lib.getExe notifyFailure;
      };
    };

    environment.systemPackages = [ caracoleAdmin ];

    # The service's marker, readable by everyone: a caracole started by hand with no --config (from a
    # shell, a checkout's dev shell) runs on its home folders, so it warns before it writes there and
    # builds no index there unasked (src/caracole/service.py), naming these folders and caracole-admin.
    environment.etc."caracole/service".text = ''
      # caracole runs here as a service (services.caracole): `sudo caracole-admin COMMAND` runs a
      # command on its library. caracole started without --config reads this file (src/caracole/service.py).
      state_dir = ${builtins.toJSON cfg.stateDir}
      library_dir = ${builtins.toJSON cfg.libraryDir}
    '';
  };
}
