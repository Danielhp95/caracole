# caracole on NixOS

caracole installs on NixOS as a flake input: a line in your system's `flake.nix` that names where
to get it. Its module then gives you the `services.caracole` options. This page has the steps,
[every option](#every-option), [a fuller example](#a-fuller-example), and what you can add after:
[Syncthing](#syncthing-for-the-library-and-the-music), [backups](#backups-with-restic),
[auto-chords](#auto-chords), [the page on your network](#the-library-page-on-your-network) and
[publishing the site indexes](#publishing-the-site-indexes).

The system must be built from a `flake.nix`, usually in `/etc/nixos`, on an Intel or AMD machine
(x86_64-linux).

## Install

1. In `flake.nix`, add caracole to the inputs, and its module to your system's modules:

   ```nix
   {
     inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable"; # yours, as it is
     inputs.caracole.url = "github:Danielhp95/caracole";

     outputs = { nixpkgs, caracole, ... }: {
       nixosConfigurations.my-computer = nixpkgs.lib.nixosSystem {
         modules = [
           ./configuration.nix
           caracole.nixosModules.default # adds the services.caracole options
         ];
       };
     };
   }
   ```

2. In `configuration.nix`, turn it on:

   ```nix
   services.caracole = {
     enable = true; # the nightly run, at 03:30
     web.enable = true; # the library page
   };
   ```

3. Rebuild the system: `sudo nixos-rebuild switch --flake /etc/nixos#my-computer`
   (`my-computer` is your system's name in `flake.nix`).
4. Build caracole's list of what Ultimate Guitar has, once, about 4 minutes:
   `sudo caracole-admin index build`. `caracole-admin` runs any caracole command on the service's
   library.

**Check that it works:** open `http://127.0.0.1:8737/` in a browser on that computer. The library
page's **Getting started** card puts you in the search box: type a song and press **Fetch**. A few
seconds later the song is in your library, with its sheet. From then on caracole looks up your
list every night; `systemctl list-timers caracole.timer` says when.

To update caracole: `nix flake update caracole` beside `flake.nix`, then step 3 again. caracole builds
with its own nixpkgs. With `caracole.inputs.nixpkgs.follows = "nixpkgs";` beside the input, it builds
and runs its tests with yours: if your tomlkit or ChordPro is newer than caracole supports yet
(tomlkit 0.15.1, ChordPro 6.060), the build fails.

## Every option

All under `services.caracole`. Only `enable` is needed; `<dataDir>` stands for `dataDir`'s value.

| Option | Type | Default | What it does, and when to change it |
|---|---|---|---|
| `enable` | boolean | `false` | Turns caracole on: the nightly run and its timer, a `caracole` user, the folders and the `caracole-admin` command. |
| `package` | package | caracole's own `default` build | The caracole program the service runs. Change it only to run a build of your own. |
| `dataDir` | string, an absolute path | `"/var/lib/caracole"` | The one folder for everything caracole keeps. Change it to keep that on another disk. Never under `/home`, `/root`, `/run/user`, `/tmp` or `/var/tmp`: the service can't see those. |
| `libraryDir` | string, an absolute path | `"<dataDir>/library"` | Your songs: sheets, lyrics, PDFs, the library page (`index.html`) and `wanted.txt`, the list of songs; and `_inbox/`, where you drop files for caracole to file. The folder to sync to your other devices. |
| `musicDir` | string, an absolute path | `"<dataDir>/music"` | Music you bought, which caracole only reads, and only for auto-chords. Point it at the folder your music is in. It needn't exist. |
| `stateDir` | string, an absolute path | `"<dataDir>/state"` | caracole's database, its last three nightly copies, and the audio files you give it. Back it up; never sync it. |
| `cacheDir` | string, an absolute path | `"<dataDir>/cache"` | Every page caracole downloaded, kept so that it asks no site twice. Losing it costs only requests. |
| `schedule` | string, a [systemd calendar time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html#Calendar%20Events) | `"*-*-* 03:30"` | When the nightly run starts, or up to 45 minutes after. A run missed while the computer was off starts when it is next on. |
| `settings` | attribute set (TOML values) | `{ }` | caracole's own settings file, `caracole.toml`: the library's name, the address alerts go to, each site's switch and limits. [The manual](usage.md#configure) lists every key; one caracole doesn't know stops it with an error. Leave the folder keys to the options above. |
| `web.enable` | boolean | `false` | The library page, as the service `caracole-web`. Without it there is no page to open, only the files in `libraryDir`. |
| `web.address` | string, no spaces or quotes | `"127.0.0.1"` | Where the page listens. The default is this computer alone. Set the computer's address on your home network or VPN to open it from your phone and other devices. It has no sign-in, so never an address the internet reaches. |
| `web.port` | integer, a port number | `8737` | The page's port, 1024 or above. Change it when another program has 8737. |
| `web.allowedHosts` | list of strings | `[ ]` | More names the page answers to, such as `"songs.example.net"`. It answers to IP addresses, `localhost`, the computer's name and its `.local` name already, and refuses any other name. |
| `web.openFirewall` | boolean | `false` | Opens `web.port` in the firewall, on every network interface. Needed with an address on your home network. |
| `autochords.enable` | boolean | `false` | [Auto-chords](autochords.md): chords worked out from a song's audio when no site has them, after each nightly run and from the library page. A download of about 6.7 GB. The nightly run then takes the audio of up to 50 songs a night from YouTube, against YouTube's terms ([the manual](usage.md#audio-from-youtube)), unless `settings.providers.youtube.enabled` is `false`. |
| `autochords.cuda` | boolean | `false` | Uses an NVIDIA graphics card to hear a song's words, in minutes rather than up to half an hour. A bigger download, about 10 GB, with NVIDIA's unfree libraries; it needs the NVIDIA driver set up, and `autochords.enable` ([details](#auto-chords)). |
| `autochords.package` | package | caracole's own `autochords` build, or `autochords-cuda` with `autochords.cuda` | caracole with auto-chords' programs (yt-dlp, demucs and ffmpeg among them) and its four model files. Change it only to run a build of your own. |
| `autochords.btcWeights` | null or absolute path | `null` | Another file for the model that hears chords (BTC). `null` keeps the package's own, as for the three below. |
| `autochords.beatCheckpoint` | null or absolute path | `null` | Another file for the model that hears beats (beat_this). |
| `autochords.whisperModel` | null or absolute path | `null` | Another file for the model that hears words (Whisper; the package's is large-v3). |
| `autochords.separatorModel` | null or absolute path | `null` | Another file for the model that separates the voice from the band (demucs-rs; the package's is htdemucs). |
| `publish.enable` | boolean | `false` | Writes one file of every site catalogue each week, for phones that have no computer. Only for someone who publishes those files, as caracole's author does ([how](#publishing-the-site-indexes)). |
| `publish.folder` | absolute path | `"<dataDir>/publish"` | Where that file is written. Write it as a string, and keep it out of `/home`, `/root`, `/run/user`, `/tmp` and `/var/tmp`: the module doesn't check this one. |
| `publish.calendar` | string, a systemd calendar time | `"Sun 05:00"` | When it is written. |
| `publish.uploadUser` | null or string | `null` | The user whose own upload service starts once the file is written. `null` starts none. |

The four folders must each be apart: none inside another.

## A fuller example

```nix
services.caracole = {
  enable = true;
  dataDir = "/data/caracole"; # on the big disk
  schedule = "*-*-* 04:00";
  settings = {
    name = "Family songbook";
    ntfy.url = "https://ntfy.sh/a-long-random-topic"; # a summary after each run, and alerts
    providers.gametabs.enabled = false; # never ask gametabs.net
  };
  web = {
    enable = true;
    address = "192.168.1.20"; # this computer's address on the home network
    openFirewall = true;
    allowedHosts = [ "songs.example.net" ];
  };
  autochords.enable = true;
};
```

## After the install

The sections below are optional, and the [Ubuntu guide](deploy.md#ubuntu-2404-without-nix) has
the same ones. Their snippets go inside `configuration.nix`'s braces, and read caracole's folders
from `cfg`:

```nix
{ config, lib, pkgs, ... }:
let
  cfg = config.services.caracole;
in
{
  services.caracole.enable = true; # and the rest of your configuration
}
```

`settings.ntfy.url`, like everything in a NixOS configuration, ends up in the Nix store, which
every user of the computer can read: it is only a topic's address, so make it long and random.

## Syncthing for the library and the music

The library is `caracole:caracole`, mode 2775 with setgid, and caracole writes with umask 0007.
Syncthing joins group `caracole` with the same umask, so it can write there too:

```nix
  services.syncthing = {
    enable = true;
    # For devices on the LAN; over a tailnet whose interface is trusted, it needs none.
    openDefaultPorts = true;
    # The GUI stays on localhost: ssh -L 8384:localhost:8384 my-computer
    settings = {
      devices.laptop.id = "…"; # syncthing --device-id, on the laptop
      devices.phone.id = "…";
      # ignorePerms: a new file gets 0666 minus Syncthing's umask, not the
      # sender's 0644, which would take the group's write bit from caracole.
      folders.tabs = { path = cfg.libraryDir; devices = [ "laptop" "phone" ]; ignorePerms = true; };
      folders.music = { path = cfg.musicDir; devices = [ "laptop" ]; ignorePerms = true; };
    };
  };
  users.users.syncthing.extraGroups = [ "caracole" ];
  systemd.services.syncthing.serviceConfig.UMask = "0007";
  # Syncthing fills the music folder; caracole reads it through the group.
  systemd.tmpfiles.settings.caracole-music.${cfg.musicDir}.d = {
    user = "syncthing";
    group = "caracole";
    mode = "2770";
  };
```

After the first switch, run `sudo systemctl restart syncthing` so it picks up its new group.

## Backups with restic

This backs up the state, the library and the music. The live database goes in as a consistent
copy, made with SQLite's online backup:

```nix
  services.restic.backups.caracole = {
    initialize = true;
    repository = "/mnt/backup/restic/caracole"; # or sftp:host:/path, s3:…
    passwordFile = "/etc/restic/caracole-password";
    paths = [ cfg.stateDir cfg.libraryDir cfg.musicDir ];
    # The live database goes in as the copy below; backups/ holds caracole's own nightly copies.
    exclude = [ "${cfg.stateDir}/caracole.sqlite*" "${cfg.stateDir}/backups" ];
    backupPrepareCommand = ''
      if [ -f ${cfg.stateDir}/caracole.sqlite ]; then
        ${lib.getExe' pkgs.sqlite "sqlite3"} ${cfg.stateDir}/caracole.sqlite \
          ".backup ${cfg.stateDir}/caracole-backup.sqlite"
      fi
    '';
    timerConfig = { OnCalendar = "*-*-* 05:30"; Persistent = true; RandomizedDelaySec = "30m"; };
    pruneOpts = [ "--keep-daily 7" "--keep-weekly 5" "--keep-monthly 12" ];
  };
```

The password is restic's own. Make it once, and keep a copy elsewhere:

```sh
sudo install -d -m 0700 /etc/restic
sudo sh -c 'umask 077; openssl rand -base64 32 > /etc/restic/caracole-password'
```

To restore, stop caracole, restore, and put the copy back as the database:

```sh
sudo systemctl stop caracole.timer caracole-web.service caracole.service   # and caracole-autochords.service
sudo restic-caracole restore latest --target /
cd /var/lib/caracole/state
sudo rm -f caracole.sqlite-wal caracole.sqlite-shm
sudo install -o caracole -g caracole -m 0600 caracole-backup.sqlite caracole.sqlite
sudo systemctl start caracole.timer caracole-web.service
```

## Auto-chords

For a song nobody has charted, a local model writes `sheet (auto).txt` from its audio. The audio
can be a track you bought and dropped into the music folder, audio the nightly run takes from
YouTube, or a video you paste on the library page. See [autochords.md](autochords.md).

```nix
  services.caracole.autochords.enable = true;
```

This builds the `autochords` package, about 6 GB more: torch, librosa, beat_this, yt-dlp with
ffmpeg and deno, and ffmpeg for the sound of a video you give caracole. It uses the two model files `nix/autochords.nix` fetches, checked by their hashes.
JKU's server is sometimes down. If the build can't fetch beat_this's checkpoint, add a copy of
`final0.ckpt` to the store, where Nix finds it by its hash:
`cp final0.ckpt beat_this-final0.ckpt && nix-store --add-fixed sha256 beat_this-final0.ckpt`. Then:

- `caracole-autochords.service` runs after each successful run, with no network, on the CPU, a few
  minutes a song. Before the chords it hears the words of up to three songs no lyrics site has
  (`[autochords] transcribe_per_run`), about 7 times a song's length each on the CPU.
- The nightly run takes the audio of up to 50 songs a night with no human sheet from YouTube.
  This goes against YouTube's robots.txt and terms, on the terms
  [usage.md](usage.md#audio-from-youtube) gives.
- caracole-web can make a sheet from a YouTube video, pasted in the request form or picked among a
  search's. The models run inside it, so caracole-web and `caracole-admin` run without
  `MemoryDenyWriteExecute`. The nightly run keeps it.

With an NVIDIA GPU (the host's driver set up with `hardware.graphics` and `hardware.nvidia`), lyrics
transcription can run on it:

```nix
  services.caracole.autochords.cuda = true;
```

This uses the flake's `autochords-cuda` build (about 10 GB, unfree CUDA libraries). Whisper runs
on CUDA and demucs-rs on Vulkan. Only caracole-web and `caracole-admin` get the GPU devices; the
nightly units don't, and the chord models stay on the CPU. So with this build the nightly
auto-chords unit hears no words (its separator needs the GPU it doesn't see), and the to-do page
says so. The words come from the library page's jobs instead: a sheet from a video, or Transcribe
the lyrics on a song's card. It needs `autochords.enable`, or it does
nothing and the build warns. If you import nix/module.nix without the flake, set
`autochords.package` to a CUDA build yourself.

For purchases only, with no yt-dlp and no YouTube on the library page:

```nix
  services.caracole.settings.providers.youtube.enabled = false;
```

Suggested videos show a thumbnail from `i.ytimg.com`, a provider of its own:
`settings.providers.ytimg.enabled = false` drops only the thumbnails. Then [check that it
works](deploy.md#checking-auto-chords).

## The library page on your network

`web.address` decides who can reach it:

- `127.0.0.1`, the default: this machine only. From the laptop,
  `ssh -L 8737:127.0.0.1:8737 my-computer`, then `http://127.0.0.1:8737/`.
- The tailnet address (`tailscale ip -4`): your tailnet. A tailnet whose interface is in
  `networking.firewall.trustedInterfaces` needs no firewall opening.
- The LAN address, with `web.openFirewall = true`: everyone on the LAN.

It answers to its IP addresses and the names it knows. Put a full tailnet name in `allowedHosts`, or
the browser gets a 421. If the tailnet address doesn't exist yet at boot, it retries every 10
seconds. [usage.md](usage.md#caracole-serve) says what the page does.

## Publishing the site indexes

`services.caracole.publish.enable = true` adds `caracole-publish.service` and its timer
(`publish.calendar`, `Sun 05:00` by default). It runs `caracole index publish` with no network and
writes a gzip of every site index into `publish.folder` (`/var/lib/caracole/publish`, mode 2750, group
`caracole`, so a user in that group can read it).

Uploading to GitHub is your own user's job, with your own `gh` login: the module holds no token.
`publish.uploadUser = "<login>";` makes a publish that succeeds start your user service,
`caracole-upload.service`, in your user manager. Define it in your own configuration, with a weekly
timer to catch up (the example assumes your user is in group `caracole` and `gh auth login` is done):

```nix
  services.caracole.publish = {
    enable = true;
    uploadUser = "<login>";
  };

  systemd.user.services.caracole-upload = {
    description = "Upload the site indexes to GitHub";
    unitConfig.ConditionPathExists = "/var/lib/caracole/publish/published.json";
    path = [ pkgs.gh ];
    script = ''
      export GH_TOKEN=$(gh auth token --user <account>)
      exec ${caracole.packages.${pkgs.stdenv.hostPlatform.system}.publish-indexes}/bin/publish-indexes /var/lib/caracole/publish
    '';
  };
  systemd.user.timers.caracole-upload = {
    wantedBy = [ "timers.target" ];
    timerConfig = { OnCalendar = "Mon 06:00"; Persistent = true; };
  };
```

`<login>` is your user on this machine, `<account>` the GitHub account that owns the repository
(`gh`'s active account may be another). Once a publish succeeds, `caracole-publish-upload-notify.service`
asks whether your user manager runs, and starts the upload in it only if it does: it never starts one,
since an upload in a manager with no session would find `gh`'s keyring locked. When it doesn't run,
the notifier says so in one line, succeeds, and the timer catches up at your next login (`Persistent`);
any other failure (no such user, no `caracole-upload.service`) fails the notifier, never the publish.
An upload of a file already there says "already published" and changes nothing; one GitHub lists
with no digest can't be checked, so it is deleted and uploaded again. `gh` may keep its
token in a login keyring, locked without a session, which is why the example doesn't enable linger.

Only the service's run starts the upload. After a publish by hand (`sudo caracole-admin index publish
/var/lib/caracole/publish`), upload it yourself with `systemctl --user start caracole-upload`.

The upload says each step as it begins, and every 30 seconds while `gh` sends the file, how far it has
read it (`publish-indexes: uploading · 31 of 80 MB · 3 min so far, about 5 min left`; where it can't
tell, the time so far and the file's size). An 80 MB file can take several minutes. Watch it with
`journalctl --user -fu caracole-upload`.

There is no user path unit watching `published.json`: systemd watches every folder from `/` down to
the file, and your user can't read `/var/lib/caracole` (mode 0710), so such a unit never fires.

`caracole`, in the script, is the flake input: pass it to your modules with
`specialArgs = { inherit caracole; };` in `flake.nix`'s `nixosSystem`, and name it among
`configuration.nix`'s arguments (`{ config, lib, pkgs, caracole, ... }:`). `publish-indexes DIR`
checks what GitHub holds and prunes old files.

## Running it

These are in the Ubuntu guide, and are the same on NixOS:

- [The first run](deploy.md#the-first-run): your first songs from a terminal, and `wanted.txt`.
- [Checking auto-chords](deploy.md#checking-auto-chords).
- [Logs](deploy.md#logs).
- [Moving an index into the service](deploy.md#moving-an-index-into-the-service).
- [Restoring the database](deploy.md#restoring-the-database).
- [When something is wrong](deploy.md#when-something-is-wrong).
