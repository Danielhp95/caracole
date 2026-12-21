# AGENTS.md: nix/

The package, the module and their checks.

## `nix/`

- **package.nix**: `buildPythonApplication`.
  - `runTests ? false`: the package builds untested, its install check (the wheel src/ file for file, the wrapper)
    in `postCheck` alone, in seconds, so nixos-rebuild takes a change at once; flake.nix's `checks.package` and
    `checks.autochords` override it to true, the suite in `nix flake check` alone.
  - The wrapper puts `chordpro` on PATH and defaults `CARACOLE_CJK_FONT`, `CARACOLE_PDF_FONTS` and
    `CARACOLE_ALPHATAB_DIR`.
  - pdf-fonts.nix: nixpkgs' adwaita-fonts as four files, static Regular, Bold and Italic instances of Adwaita Sans
    made by pdf-fonts.py with fontTools, each glyph record padded to an even length, Adwaita Mono, and the OFL.
  - alphatab.nix: alphaTab's npm package, fixed-output, three files and their licences.
  - `withAutochords` adds the extra, the model files (the wrapper's `CARACOLE_BTC_WEIGHTS`,
    `CARACOLE_BEAT_CHECKPOINT`, `CARACOLE_WHISPER_MODEL` and `CARACOLE_DEMUCS_MODEL` defaults), and `yt-dlp` and
    `demucs` (demucs-rs) on PATH.
  - `cudaTorch` (flake.nix's `autochords-cuda`, on `pkgsCuda`'s torch-bin; its demucs-rs the wgpu build) sets
    `CARACOLE_TORCH_CUDA=1` in the wrapper, as the `.#autochords-cuda` shell does: youtube_fetch.py
    `transcribe_time` reads it, with `[autochords] transcribe_device` not "cpu" and `/dev/nvidiactl` there, to offer
    a transcription as "a couple of minutes" rather than "up to half an hour"; the package check fails a CPU wrapper
    that sets it.
- **autochords.nix**: the model files, fixed-output.
- **autochords-onnx.nix**: `packages.chord-models`, export.py's four files from autochords.nix's pins, the same bytes
  every build (`nix build --rebuild`).
- **module.nix**: `services.caracole`: units, timer, `caracole-admin`.
  - Every option is told in docs/nixos.md ("Every option", and its two examples): a change to the module's options
    (one added, removed or renamed, a default, a type or a description changed) updates that table and those
    examples in the same commit, and README.md's NixOS route where it shows the line. No test checks it: compare
    the table's names with `options.services.caracole` by `nix eval`, and evaluate the examples against
    `nixosModules.default` (no failed assertion, no warning).
  - No `credentials` option, as caracole reads no secret, so no unit and not `caracole-admin` loads one.
  - With auto-chords on, the nightly unit runs the auto-chords package, for its youtube step, and caracole-web and
    `caracole-admin` run it too, so their pages agree.
  - caracole-web then without MemoryDenyWriteExecute, as the auto-chords unit and `caracole-admin`, since a sheet from
    a YouTube video runs the models in it.
  - `autochords.cuda` picks `autochords-cuda` as the flake's default `autochords.package`; then caracole-web and
    `caracole-admin` (the units whose children transcribe) get `PrivateDevices = false`, `DevicePolicy = "closed"`,
    `DeviceAllow` (`char-nvidiactl`, `-nvidia-caps`, `-nvidia-frontend`, `-nvidia-uvm` from nixpkgs' ollama module,
    `char-drm` for Vulkan) and the `video` and `render` groups. The nightly units never get them (the owner's
    decision of 2026-11-25), so the nightly auto-chords pass of this build hears no words, and says so (run.py).
    Without `autochords.enable` it does nothing, and the module warns (a `warnings` entry, not an assertion);
    nix/module.nix alone, without the flake, doesn't switch `autochords.package`.
    `whisperModel` and `separatorModel` are `CARACOLE_WHISPER_MODEL` and `CARACOLE_DEMUCS_MODEL`.
  - And `/etc/caracole/service`, the service's marker, service.py's.
  - Every unit that runs caracole (run, autochords, publish, web; deploy.md's Ubuntu units too) has
    `SuccessExitStatus = "130"`: SIGTERM stops a command as Ctrl-C does (cli.py `stop_as_ctrl_c`), its cleanup run,
    so a stop or a shutdown mid-run fails no unit and starts no caracole-notify-failure (module-check.nix pins it).
  - caracole.service has `NotifyAccess = "main"` (deploy.md's Ubuntu unit too): the run tells systemd its status line
    (progress.py `systemd_status`), the wrappers exec'ing, so caracole is the main process.
  - `publish` (off): `caracole-publish.service` and its weekly timer run `caracole index publish` offline into
    `publish.folder` (2750), with no network and no token, which `caracole-admin` may then write too. The upload is
    the owner's own systemd user service in their own configuration (`caracole-upload.service`), running
    `publish-indexes DIR` with their `gh` login (docs/deploy.md); the module has no token file and no upload unit.
    `publish.uploadUser` (null by default; set without `publish.enable`, a `warnings` entry) starts it:
    `caracole-publish.service`'s `OnSuccess=` is `caracole-publish-upload-notify.service`, a oneshot as root, every
    program by its store path: `systemctl is-active user@<uid>.service` first, and when the user's manager isn't
    running one line (the upload waits for their catch-up timer) and exit 0; else `runuser -u <user> -- env
    XDG_RUNTIME_DIR=/run/user/<uid> DBUS_SESSION_BUS_ADDRESS=… systemctl --user start --no-block
    caracole-upload.service`, whose failure (no such unit, a bus error), as no such user, fails the notifier, never the
    publish. Never `systemctl --user --machine=<user>@`: its PAM bridge starts a manager that isn't running, for logind
    to stop seconds later, with gh's keyring locked. module-check.nix runs the notifier with stand-ins for id,
    systemctl and runuser in each case. No user path unit: systemd watches every folder from / down to
    `published.json`, and the 0710 dataDir refuses the user's inotify watch. A publish by hand (`caracole-admin index
    publish`) starts no upload.
- **module-check.nix**: `checks.module`, which loads the marker with service.py.
- **publish-models.sh** (`.#publish-models`, publish-models.nix): the owner's upload, by hand, of beat_this's two
  converted graphs (`.#chord-models`' `beat_this-final0.onnx` and `-fp16.onnx`) to the GitHub prerelease `models`
  the phone's models' job fetches from: the files checked against models.json's pins (PINS) first, each uploaded once
  and read back, one already there with the pinned digest left, one of another digest never replaced, no other asset
  touched; tests/test_publish_models.py against helpers/fake_gh.py.
