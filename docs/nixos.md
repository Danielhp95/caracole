# caracole on NixOS

caracole installs on NixOS as a flake input: a line in your system's `flake.nix` that names where
to get it. Its module then gives you the `services.caracole` options. This page has the steps,
[every option](#every-option) and [a fuller example](#a-fuller-example).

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

To update caracole: `nix flake update caracole` beside `flake.nix`, then step 3 again.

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
| `autochords.enable` | boolean | `false` | [Auto-chords](autochords.md): chords worked out from a song's audio when no site has them, after each nightly run and from the library page. A download of about 6.7 GB. The nightly run then takes the audio of up to 25 songs a night from YouTube, against YouTube's terms ([the manual](usage.md#audio-from-youtube)), unless `settings.providers.youtube.enabled` is `false`. |
| `autochords.cuda` | boolean | `false` | Uses an NVIDIA graphics card to hear a song's words, in minutes rather than up to half an hour. A bigger download, about 10 GB, with NVIDIA's unfree libraries; it needs the NVIDIA driver set up, and `autochords.enable` ([details](deploy.md#4-auto-chords)). |
| `autochords.package` | package | caracole's own `autochords` build, or `autochords-cuda` with `autochords.cuda` | caracole with auto-chords' programs (yt-dlp, demucs and ffmpeg among them) and its four model files. Change it only to run a build of your own. |
| `autochords.btcWeights` | null or absolute path | `null` | Another file for the model that hears chords (BTC). `null` keeps the package's own, as for the three below. |
| `autochords.beatCheckpoint` | null or absolute path | `null` | Another file for the model that hears beats (beat_this). |
| `autochords.whisperModel` | null or absolute path | `null` | Another file for the model that hears words (Whisper; the package's is large-v3). |
| `autochords.separatorModel` | null or absolute path | `null` | Another file for the model that separates the voice from the band (demucs-rs; the package's is htdemucs). |
| `publish.enable` | boolean | `false` | Writes one file of every site catalogue each week, for phones that have no computer. Only for someone who publishes those files, as caracole's author does ([how](deploy.md#6-publishing-the-site-indexes)). |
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

## What next

- [The first run](deploy.md#the-first-run): your first songs from a terminal, and `wanted.txt`.
- [deploy.md's NixOS part](deploy.md#nixos) adds to this configuration: syncing the library with
  Syncthing, backups with restic, auto-chords, the page on your network.
- [Logs](deploy.md#logs) and [When something is wrong](deploy.md#when-something-is-wrong).
