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
- [Shows each sheet](docs/sheets.md) with transpose, capo, chord shapes for several instruments, sound, and a
  [tuner](docs/usage.md#the-tuner).
- [Plays the song's recording](docs/usage.md#playing-the-recording) on its sheet, which follows it beat by beat: a
  track you bought, a file of yours or a video's sound.
- [Searches](docs/search.md) your songs and the sites' catalogues as you type, offline.
- [Makes PDFs and songbooks](docs/songbooks.md).
- Optional: [works out chords from the audio](docs/autochords.md) when no site has them, on the computer or,
  from a file or a YouTube video, [on the phone](docs/autochords.md#on-the-phone).
- [Syncs with an Android app](docs/phone.md).

## Computer and phone

The computer does the nightly work. The phone keeps a copy and syncs with it, or works alone with the site
catalogues it downloads.

| | Computer | Phone |
|---|:-:|:-:|
| Nightly run over your song list | Yes | No |
| Build the sites' catalogues | Yes | No, downloads them or gets them by sync |
| Search, offline | Yes | Yes |
| Fetch one song now | Yes | Yes |
| Read sheets, songbooks, Guitar Pro | Yes | Yes |
| Play a song's recording, its sheet following | Yes | Yes, the computer's too |
| PDFs | Yes | Print only |
| Chords from audio | Yes | From a file or a YouTube video (an arm64 phone) |
| Words heard from the audio | Yes | No |
| Share a song, an artist or a file from another app | No | Yes |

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

caracole isn't in Google Play. It comes through F-Droid, a free app store for Android, which reads
caracole's own list of apps (its *repository*). The phone needs Android 8 or newer. Do every step
on the phone:

1. **Get F-Droid.** Open [f-droid.org](https://f-droid.org) and tap its download button. A file
   downloads.
2. **Install F-Droid.** Open that file. Android asks whether your browser may install apps
   ("Install unknown apps"): allow it, then install.
3. **Add caracole's repository.** Tap **[Add caracole to F-Droid](https://fdroid.link/#https://danielhp95.github.io/caracole/fdroid/repo?fingerprint=B34AD39AD80D6CE828F0885C68FD81816230BB3CB482C9E7BCC6DAD844500397)**.
   F-Droid opens and offers to add the repository: accept.
4. **Install caracole.** In F-Droid, search for "caracole" and install it. Android asks once more,
   now whether F-Droid may install apps: allow it. From then on F-Droid keeps caracole updated.
5. **Open caracole.** The first step of its **Getting started** card downloads the site catalogues,
   the lists of what each site has (about 80 MB), so that search works with no computer.

**Check that it works:** type a song's name in the search box and tap **Fetch** on a result. A few
seconds later the song is in your library, with its sheet.

If caracole doesn't show up in F-Droid, pull F-Droid's first screen down to refresh and search
again; [the app's page](docs/phone.md#if-caracole-doesnt-show-up) has more to try, and a [QR
code](docs/phone.md#other-ways-to-add-the-repository) to scan when you read this on a computer. With
caracole on a computer too, [connect the two](docs/phone.md#connect-it-to-your-computer) and the phone
keeps a copy of the computer's library.

### On NixOS, as a flake input

NixOS is a Linux system described by configuration files. A flake input is a line in them that
names a source to install from.

1. In your system's `flake.nix`, add caracole to the inputs, and `caracole.nixosModules.default` to
   your system's modules:

   ```nix
   inputs.caracole.url = "github:Danielhp95/caracole";
   ```

2. In `configuration.nix`, turn it on:

   ```nix
   services.caracole = {
     enable = true; # the nightly run, at 03:30
     web.enable = true; # the library page
   };
   ```

3. Rebuild the system, then build caracole's list of what Ultimate Guitar has, once, about 4
   minutes: `sudo caracole-admin index build`.

**Check that it works:** open `http://127.0.0.1:8737/` in a browser on that computer. The library
page's **Getting started** card puts you in the search box: type a song and press **Fetch**. A few
seconds later the song is in your library, with its sheet.

[docs/nixos.md](docs/nixos.md) has the whole `flake.nix`, every option you can set (the folders,
the hour, the page's address, auto-chords) and a fuller example.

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

- [Manual](docs/usage.md) · [Install](docs/install.md) · [On NixOS](docs/nixos.md) · [On Ubuntu, without Nix](docs/deploy.md)
- [The sites caracole reads, and its rules there](docs/sources.md)
- [Building the Android app](android/README.md) · [Working on the code](AGENTS.md)

MIT licensed. The sheets and lyrics are other people's work, so keep your library private.
