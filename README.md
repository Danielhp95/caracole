<img src="docs/logo/caracole_icon-256.png" alt="caracole's logo" width="128" align="right">

# caracole

caracole collects chords, lyrics and tabs (guitar parts written as fret numbers) for the songs you
want to play.

You keep a list of songs. Every night caracole looks them up on a few tab and lyrics sites and
saves what it finds in a folder on your computer. You read the songs in a browser, in the Android
app, or on paper. There is no account and no cloud.

**[Install it](#install)** on an Android phone, on a Linux computer, or on both.

![The library page after searching "traditional": four songs you have and three you can get](docs/screenshots/library.png)

## What it does

- Finds chord sheets, lyrics, Guitar Pro files, harmonica tabs and jazz charts on [several sites](docs/sources.md).
- [Shows each sheet](docs/sheets.md) with transpose, capo, chord shapes for several instruments, and sound.
- [Searches](docs/search.md) your songs and the sites' catalogues as you type, offline.
- [Makes PDFs and songbooks](docs/songbooks.md).
- Optional: [works out chords from the audio](docs/autochords.md) when no site has them, on the computer or,
  from a file or a YouTube video, [on the phone](docs/autochords.md#on-the-phone).
- [Syncs with an Android app](docs/phone.md).

## Computer and phone

The computer does the nightly work. The phone keeps a copy and syncs with it.

| | Computer | Phone |
|---|:-:|:-:|
| Nightly run over your song list | Yes | No |
| Build the sites' catalogues | Yes | No, gets them by sync |
| Search, offline | Yes | Yes |
| Fetch one song now | Yes | Yes |
| Read sheets, songbooks, Guitar Pro | Yes | Yes |
| PDFs | Yes | Print only |
| Chords from audio | Yes | From a file or a YouTube video (an arm64 phone) |
| Words heard from the audio | Yes | No |
| Share a song or file from another app | No | Yes |

## Install

Pick the row that fits you. No route needs an account or costs anything.

| You have | Install | You get |
|---|---|---|
| An Android phone | [The app](#on-an-android-phone) | Search, sheets and song lookups on the phone. It needs no computer. |
| A computer running NixOS | [caracole as a flake input](#on-nixos-as-a-flake-input) | The nightly run and the library page, started by the system. |
| A computer running Ubuntu | [The Ubuntu guide](#on-ubuntu-without-nix) | The same, set up by hand, without Nix. |

Three words the steps use:

- **The nightly run**: once a night, caracole looks up the songs on your list.
- **The library page**: caracole's page in your browser, where you search, ask for songs and read them.
- **A service**: a program the system starts by itself, so the run happens without you.

The computer routes need Linux on an ordinary Intel or AMD machine (x86-64). No guide covers
Windows or macOS. To try caracole without a service, or to work on its code, see
[docs/install.md](docs/install.md).

### On an Android phone

1. Install [F-Droid](https://f-droid.org), a free app store for Android.
2. In F-Droid, open Settings › Repositories › **+** and paste this address:
   `https://danielhp95.github.io/caracole/fdroid/repo?fingerprint=B34AD39AD80D6CE828F0885C68FD81816230BB3CB482C9E7BCC6DAD844500397`
3. Install **caracole** from F-Droid's list. F-Droid keeps it updated.
4. Open caracole. The first step of its **Getting started** card downloads the site catalogues,
   the lists of what each site has (about 80 MB), so that search works with no computer.

**Check that it works:** type a song's name in the search box and tap **Fetch** on a result. A few
seconds later the song is in your library, with its sheet.

With caracole on a computer too, [connect the two](docs/phone.md#install-and-connect) and the
phone keeps a copy of the computer's library.

### On NixOS, as a flake input

NixOS is a Linux system described by configuration files. A flake input is a line in them that
names a source to install from. These steps are for a system built from a `flake.nix`, usually in
`/etc/nixos`.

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

#### Every option

All under `services.caracole`. Only `enable` is needed; `<dataDir>` stands for `dataDir`'s value.

| Option | Type | Default | What it does, and when to change it |
|---|---|---|---|
| `enable` | boolean | `false` | Turns caracole on: the nightly run and its timer, a `caracole` user, the folders and the `caracole-admin` command. |
| `package` | package | this flake's `default` build | The caracole program the service runs. Change it only to run a build of your own. |
| `dataDir` | string, an absolute path | `"/var/lib/caracole"` | The one folder for everything caracole keeps. Change it to keep that on another disk. Never under `/home`, `/root`, `/run/user`, `/tmp` or `/var/tmp`: the service can't see those. |
| `libraryDir` | string, an absolute path | `"<dataDir>/library"` | Your songs: sheets, lyrics, PDFs and `wanted.txt`, the list of songs. The folder to sync to your other devices. |
| `musicDir` | string, an absolute path | `"<dataDir>/music"` | Music you bought, which caracole only reads, and only for auto-chords. Point it at the folder your music is in. It needn't exist. |
| `stateDir` | string, an absolute path | `"<dataDir>/state"` | caracole's database and its nightly copies. Back it up; never sync it. |
| `cacheDir` | string, an absolute path | `"<dataDir>/cache"` | Every page caracole downloaded, kept so that it asks no site twice. Losing it costs only requests. |
| `schedule` | string, a [systemd calendar time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html#Calendar%20Events) | `"*-*-* 03:30"` | When the nightly run starts, give or take 45 minutes. A run missed while the computer was off starts when it is next on. |
| `settings` | attribute set (TOML values) | `{ }` | caracole's own settings file, `caracole.toml`: the library's name, the address alerts go to, each site's switch and limits. [The manual](docs/usage.md#configure) lists every key; one caracole doesn't know stops it with an error. Leave the folder keys to the options above. |
| `web.enable` | boolean | `false` | The library page, as the service `caracole-web`. Without it there is no page to open, only the files in `libraryDir`. |
| `web.address` | string, no spaces or quotes | `"127.0.0.1"` | Where the page listens. The default is this computer alone. Set the computer's address on your home network or VPN to open it from your phone and other devices. It has no sign-in, so never an address the internet reaches. |
| `web.port` | integer, a port number | `8737` | The page's port, 1024 or above. Change it when another program has 8737. |
| `web.allowedHosts` | list of strings | `[ ]` | More names the page answers to, such as `"songs.example.net"`. It answers to IP addresses, `localhost`, the computer's name and its `.local` name already, and refuses any other name. |
| `web.openFirewall` | boolean | `false` | Opens `web.port` in the firewall, on every network interface. Needed with an address on your home network. |
| `autochords.enable` | boolean | `false` | [Auto-chords](docs/autochords.md): chords worked out from a song's audio when no site has them, after each nightly run and from the library page. A download of several GB. The nightly run then takes the audio of up to 25 songs a night from YouTube, against YouTube's terms ([the manual](docs/usage.md#audio-from-youtube)), unless `settings.providers.youtube.enabled` is `false`. |
| `autochords.cuda` | boolean | `false` | Uses an NVIDIA graphics card to hear a song's words, in minutes rather than up to half an hour. A bigger download with NVIDIA's unfree libraries; it needs the NVIDIA driver set up, and `autochords.enable` ([details](docs/deploy.md#4-auto-chords)). |
| `autochords.package` | package | this flake's `autochords` build, or `autochords-cuda` with `autochords.cuda` | caracole with auto-chords' programs and models. Change it only to run a build of your own. |
| `autochords.btcWeights` | null or absolute path | `null` | Another file for the model that hears chords (BTC). `null` keeps the package's own, as for the three below. |
| `autochords.beatCheckpoint` | null or absolute path | `null` | Another file for the model that hears beats (beat_this). |
| `autochords.whisperModel` | null or absolute path | `null` | Another file for the model that hears words (Whisper; the package's is large-v3). |
| `autochords.separatorModel` | null or absolute path | `null` | Another file for the model that separates the voice from the band (demucs-rs; the package's is htdemucs). |
| `publish.enable` | boolean | `false` | Writes one file of every site catalogue each week, for phones that have no computer. Only for someone who publishes those files, as caracole's author does ([how](docs/deploy.md#6-publishing-the-site-indexes)). |
| `publish.folder` | absolute path | `"<dataDir>/publish"` | Where that file is written. |
| `publish.calendar` | string, a systemd calendar time | `"Sun 05:00"` | When it is written. |
| `publish.uploadUser` | null or string | `null` | The user whose own upload service starts once the file is written. `null` starts none. |

The four folders must each be apart: none inside another.

#### A fuller example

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

[docs/deploy.md](docs/deploy.md#nixos) goes on from here: syncing the library with Syncthing,
backups, and the page on your network.

### On Ubuntu, without Nix

[The Ubuntu guide](docs/deploy.md#ubuntu-2404-without-nix) is blocks of commands to paste into a
terminal, in order. It needs Ubuntu 24.04 and a user who can use `sudo`.

1. Run its sections 1 to 8: the programs caracole needs, caracole itself, and its services.
2. Build caracole's list of what Ultimate Guitar has, once, about 4 minutes:
   `sudo caracole-admin index build`.

**Check that it works:** open `http://127.0.0.1:8737/` in a browser on that computer, and fetch a
first song as on NixOS, above.

Its sections 9 to 13 are optional: syncing, backups, the page on your home network, auto-chords.

## Gallery

The pictures show a demo library of public-domain songs.

<table>
<tr><td valign="top" width="400"><img src="docs/screenshots/library.png" width="400" alt="The library page, searching"><br><b>Search:</b> your songs and what the sites have, in one list.</td><td valign="top" width="400"><img src="docs/screenshots/card.png" width="400" alt="A song's card beside the list"><br><b>A song's card:</b> its files and where each came from.</td></tr>
<tr><td valign="top" width="400"><img src="docs/screenshots/sheet.png" width="400" alt="A sheet on a laptop"><br><b>A sheet:</b> chords over the lyrics, chord shapes, key and capo.</td><td valign="top" width="400"><img src="docs/screenshots/harmony.png" width="400" alt="The Harmony tab"><br><b>Harmony:</b> each section's progression in Roman numerals.</td></tr>
<tr><td valign="top" width="400"><img src="docs/screenshots/harmonica.png" width="400" alt="A harmonica tab"><br><b>A harmonica tab:</b> the holes over the words.</td><td valign="top" width="400"><img src="docs/screenshots/guitar-pro.png" width="400" alt="A Guitar Pro file"><br><b>Guitar Pro:</b> score and tab, with playback.</td></tr>
<tr><td valign="top" width="400"><img src="docs/screenshots/songbooks.png" width="400" alt="The Songbooks tab"><br><b>Songbooks:</b> a set list, each song in your key.</td><td valign="top" width="400"><img src="docs/screenshots/songbook-pdf.png" width="400" alt="A page of a songbook's PDF"><br><b>A songbook's PDF.</b></td></tr>
<tr><td valign="top" width="400"><img src="docs/screenshots/sites.png" width="400" alt="The Sites tab"><br><b>Sites:</b> what each site has, and what you kept from it.</td><td valign="top" width="400"><img src="docs/screenshots/share.png" width="400" alt="The Sync tab"><br><b>Sync:</b> sync with another caracole, or export to a file.</td></tr>
</table>

<table>
<tr><td valign="top" width="260"><img src="docs/screenshots/phone-library.png" width="260" alt="The library on a phone"><br><b>Phone:</b> the library.</td><td valign="top" width="260"><img src="docs/screenshots/phone-chord.png" width="260" alt="A chord's card on a phone"><br><b>Phone:</b> a chord's shape, notes and scale.</td><td valign="top" width="260"><img src="docs/screenshots/phone-pinyin.png" width="260" alt="A Chinese song with pinyin"><br><b>Phone:</b> pinyin over Chinese lyrics.</td></tr>
</table>

## More

- [Manual](docs/usage.md) · [Install](docs/install.md) · [Run it as a nightly service](docs/deploy.md)
- [The sites caracole reads, and its rules there](docs/sources.md)
- [Building the Android app](android/README.md) · [Working on the code](AGENTS.md)

MIT licensed. The sheets and lyrics are other people's work, so keep your library private.
