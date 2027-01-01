# The Android app

The app keeps a copy of your library on the phone, so you can read and play with the computer
off. It syncs with the computer when you ask, or by itself on Wi-Fi.

<p>
  <img src="screenshots/phone-library.png" width="260" alt="The library on a phone">
  <img src="screenshots/phone-chord.png" width="260" alt="A sheet on a phone, with a chord's card open">
</p>

## Install and connect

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

(Or [build the app yourself](../android/README.md#build).)

### Other ways to add the repository

- **From a computer's screen:** open [the repository's page](https://danielhp95.github.io/caracole/fdroid/repo/) on
  the computer. On the phone, in F-Droid, go to Settings › Repositories › **+** and scan the
  page's QR code.
- **By hand:** in the same place, paste this address:
  `https://danielhp95.github.io/caracole/fdroid/repo?fingerprint=B34AD39AD80D6CE828F0885C68FD81816230BB3CB482C9E7BCC6DAD844500397`

The long code after `fingerprint=` names the key caracole's repository is signed with. With it,
F-Droid refuses a repository that isn't caracole's own. The link, the QR code and the address all carry it, and the
repository's page shows it too, to compare.

### If caracole doesn't show up

- **Refresh.** Pull F-Droid's first screen down to update its lists, wait for it to finish, and
  search again. F-Droid reads a new repository's list before it can show its apps.
- **Check the repository.** In F-Droid's Settings › Repositories, "Caracole" should be in the list
  and switched on. If it isn't there, do step 3 again.
- **Check the phone.** caracole needs Android 8 or newer on a 64-bit phone, as most phones are.
  F-Droid hides an app the phone can't run.

### Connect it to your computer

Without a computer the app works [by itself](#without-a-computer). With caracole on a computer:

1. On the computer, run `caracole serve --address 0.0.0.0`. It has no sign-in, so do this only
   on a network you trust. A service's library page does the same once it listens on your network
   ([NixOS](nixos.md#the-library-page-on-your-network), [Ubuntu](deploy.md#11-the-library-page-on-your-network)).
2. In the app's Settings, type the computer's address, for example `http://192.168.1.20:8737`.
3. Tap **Sync** beside it, or **Sync** at the end of the library page's tabs. It compares first,
   and says so if nothing answers at that address.

The app has no title bar: the library page's tabs end in **Sync** and **⋮** (Settings), and the
library's name is the page's title (the computer's, once a sync gave it).

The phone and the computer have one version number. The library page's foot, **About this
library**, names the caracole that made it (Version 0.9.9, Updated 4 Dec, 10:43), on either side. Settings
shows the app's version at its foot, and, under the computer's address once a sync has asked it,
the computer's ("Desk · caracole 0.9.9").

When the two differ, the phone says which to update. The first sync that finds a new pair of
versions adds a sentence to its message ("Desk's caracole is older (0.9.0). Update it.", or
"This app is older than Desk's caracole (1.0.0). Update the app."), with **Details**, which opens
Settings at **Computer**. There, while they differ, a dot marks the computer's version and
a line under it says the same. The **Sync** button carries a dot too, and the sheet it opens says
why at its top. The phone never asks anyone whether a newer app exists: F-Droid tells you that.

## Without a computer

If you have no computer to sync with, search still works. In Settings, **Download** beside
**Site catalogues** fetches every site's index, about 80 MB to download and several times that on the
phone once it is unpacked. The library's Getting started card, on an empty library, has the
same download as its first row. On mobile data it asks first.

The catalogues are made on the author's computer and published once a week, so a download is
usually a week old at most. Settings shows the date of the ones you have. Tap again to
get newer ones; it says "Up to date" when there are none. Once you have them, the app looks once
a week, on Wi-Fi, whether newer ones are out, and says so in Settings and in a card at the top of the
library page, with **Download** and **Not now**;
nothing downloads until you tap, and Settings' **Look for newer ones weekly** turns the look off.
You can go on using the app while they download, and look songs up or redraw your sheets meanwhile.
Otherwise nothing is asked of GitHub until you tap. If the newest file is for a different version of the app, it says so: update the app, or
wait for new catalogues. Your own songs, sheets and lookups don't depend on them.

### What the phone says of its own

The phone says what the computer says, word for word, except where those words aren't true on a
phone. There it says its own:

- With no catalogue of a site, a lookup and the search say the phone has none yet and how to get
  it (Settings › Download the site catalogues, or a sync), never that the site doesn't list the
  song: nothing was asked. The Journal says a lookup that met no Ultimate Guitar catalogue waits
  for the catalogues.
- What the computer leaves for "tonight's run": on a phone that synced in the last 14 days, the
  computer does it after a sync ("fetched after a sync"); on a phone alone nothing happens by
  itself, so it says Fetch ("Fetch to get it", "Fetch again later").
- A song waiting for a pick: its card's Pick, never `caracole review` or overrides.toml.
- An artist Ultimate Guitar names by number alone: paste a link to their page, or to one of their
  tabs, into the search box.
- A lookup that found no sheet, on a phone with nothing of iReal Pro's forum's catalogue, says the
  forum wasn't asked; the search shows the forum's mark as having no catalogue.
- A site turned off: off in the computer's settings, taken at the last sync. In the Sites tab, a
  site whose catalogue the phone hasn't got, or holds in part, says "No catalogue" or "In part"
  (never "Cataloguing": the phone catalogues nothing itself).
- A song with no lyrics and a chords-only sheet: the phone can't hear words; a computer can, from
  its own audio of the song.

## Sync

The sync button compares the two libraries, and each side takes what the other changed. You
choose what to include: your songs, your songbooks, and the site catalogues that search needs.
If a song changed on both sides, you pick which one to keep. The phone backs up its library
before it takes anything.

A sync downloads a site's index only when the computer has read that site since the phone's
copy, whether that copy came from an earlier sync, a file or the downloaded catalogues; the pages
your lookups sent it don't count. It then downloads only what the phone doesn't hold: the
sitemaps read again and the pages read since, a few MB after a night rather than the whole
index. The **Site catalogues** line lists those, and the pages your
lookups read that go to the computer. When the computer runs a caracole of another database
version than the app, no index goes either way, and the line says which to update. Once done,
the sync says how many tabs each index brought that the phone didn't have ("+231 new tabs"),
or "up to date".

**Pull down** at the top of the library page to sync now as Sync on Wi-Fi does (below): a spinner while it
runs, then what it did as a message at the foot of the page. A pull with the filter panel or the sync sheet open does nothing, and so does one
on another tab than Library (dragging a song in a songbook never syncs).

**Sync on Wi-Fi**, in Settings, does this every 6 hours. It leaves conflicts for you and sends a
notification. Its line says "Up to date" only when nothing was left; otherwise it counts what
wasn't synced. Conflicts end it with "tap Sync to choose": the sheet shows each one. Anything
else left ends it with "the Journal says why" ("1 taken · 1 not synced: the Journal says
why"): open that sync's Output in the Journal to see each one and why, by its name ("Left as it
was: Radiohead - Creep: changed here since compared"). The same Output names what a sync or a
file's import took and gave ("Took Oasis - Wonderwall (removed)", "Gave Muse - Hysteria", "Took
Blur - Song 2: changed on both sides"), the first 20 each way, then how many more.

Both sides must run versions of caracole that name songs by the same rules. When they don't, the
sync refuses before taking anything: "This caracole and the other name songs by different rules:
update both to the same version, then sync."

If the phone can't reach the computer, **Export** in Settings writes the library to a
`.caracole` file and **Import a file** reads one. Two computers sync the same way, with
[`caracole peer`](usage.md#two-caracoles-the-phones-and-the-computers). An import that left
something reads the same on both: "Synced · 1 change left as it was", its Output naming each and why.

## What works on the phone

- Reading, offline: sheets with all their tools, kept versions, harmonica tabs, Guitar Pro files
  and songbooks.
- Search across your songs and the sites, offline, once a sync or the catalogues download has brought
  the site catalogues. Filter › Status › **On device** keeps the songs the phone can open itself (its
  own files, and the computer's pages it keeps), and a search then stays among them.
- **Fetch**: the phone looks a song up itself, over Wi-Fi or mobile data. It finds an artist's UG
  page as the computer does (see [caracole fetch](usage.md#caracole-fetch)), so a song a search
  lists from an artist's page is fetched from it. A jazz standard the sheet sites lack gets its iReal Pro
  chart, and a search's iReal Pro line fetches that chart.
- [Playing along with the recording](#playing-along-with-the-recording): the song's own sound, its beats lit.
- The [tuner](usage.md#the-tuner), on a sheet's bar. Android asks whether caracole may use the microphone the first time
  you press **Tuner**, and the app listens only while the tuner is on the screen. If you said no and Android asks no
  more, allow it in Android's settings: Apps › caracole › Permissions.
  To open it from your home screen, add its button: hold a finger on an empty place there, tap **Widgets**, and drag
  caracole's **Tuner** out.
- Making and editing songbooks, and choosing a sheet's version.
- Looking a song's lyrics up under another name, from its card, and picking the ones to keep.
- [Chords from audio](autochords.md#on-the-phone), on an arm64 phone: an audio file you pick
  or share becomes the song's sheet, worked out on the phone once Settings › Chords from audio
  has downloaded the models; for a song with a sheet already, its auto chords beside it.
- The **Sites** tab is the phone's own, paired with a computer or not: each site's catalogue as the
  phone holds it (its songs, how far it was read, when its newest listing is from), what your
  phone's library keeps from it, the requests the phone sent it today and in the last hour (in
  place of the computer's nightly run, which a phone hasn't got), and its status on the phone: OK,
  waiting out a block until when, a site that keeps blocking it, or off. A site is off only by the
  computer's settings, which the phone takes at a sync; a phone that never synced has every site on.
  Nothing of the computer's numbers or cooldowns shows there.
- **Export PDF** opens Android's print dialog, to print or save as PDF.
- The Journal's **Export for debugging** (its last row) and a request's **Export** (beside its
  Output) hand a JSON file to Android's share sheet, to send to whoever is helping: the requests,
  what each asked which site, and this phone's records of the song, the same file the computer
  saves ([usage](usage.md#journal)). The form token and the computer's address are left out.
- Sharing to caracole from another app: a song or an artist from Spotify, Apple Music, TIDAL,
  YouTube, Deezer or Shazam to look them up, or a Guitar Pro file or score to file under its song.
- Backups, daily and before each sync (Settings › Backups).
- Pinch to change the text size, or use − and + beside Text size in Settings.
- On an arm64 phone, a search for a song shows YouTube's first three videos under what the sites
  have, as the computer's page does, on Wi-Fi or mobile data: a row fills the request form, and
  nothing is downloaded until you send it.

## Playing along with the recording

A song that has a recording has **Play** on its sheet, and the sheet follows the sound, as in the
browser ([how it plays](usage.md#playing-the-recording)). It plays what the phone has itself (an
audio file you gave it, the sound of a video) and what the computer has: a track you bought, a
file you gave it there, a video's sound.

A sync brings no recordings. The first time you press **Play** on one the computer has, the phone
gets it from the computer, a few seconds on your network, and keeps it: from then on it plays
anywhere. The player says "Getting it from Desk" (your computer's name) meanwhile. If the computer
is off or out of reach it says that, and ▶ asks again. So before a trip, press Play once on the
songs you want with you.

The song's card says which is where: its **Recording** says "on Desk" until the phone has it. Tap
it to hear it. **Remove** in its drawer deletes the phone's copy, and the computer keeps its own.
A video's sound takes about 1 MB a minute, a bought track more. When the computer's recording
changes, the next sync deletes the old copy. No recording goes from the phone to the computer.

## A sheet from a YouTube video

A song no site has chords for can get a sheet made from a YouTube video, on the phone itself
([more](../android/README.md#a-sheet-from-a-youtube-video)). It needs an arm64 phone (on any other
the app says "this phone's caracole has no yt-dlp") and the chord models: Settings › **Chords from
audio** downloads them.

Paste the video into the request form's YouTube field, or into a song's card and tap **Make
sheet**, or share it from the YouTube app and tap **Make it from this video**. The phone
downloads the audio with yt-dlp, asks the lyrics sites for the words, works out the chords and
keeps the sheet, with the audio as the song's recording (about 1 MB a minute): the sheet plays it,
and **Remove** on the song's card deletes it. It works on Wi-Fi or mobile data. A song that has a sheet
already gets its auto chords beside it (the card's **Make auto chords**), and keeps its own as its
sheet; only an ignored song is refused.

The phone also does it by itself, on Wi-Fi with the battery not low: a few minutes after a lookup
finds no sheet on the sites, and once a day while charging on a phone that hasn't synced with a
computer in 14 days. It takes only songs with no sheet at all, whose sites were asked, and stops at a
block, near the day's limit of 100 runs, or after 8 minutes, going on later with the songs it
didn't reach. Settings › **Find audio on YouTube by
itself** turns that off.
A video you paste while caracole is finding audio for that song by itself is the one its sheet is made from.

Settings › **YouTube audio** says whether it can run, and how many of the day's runs of yt-dlp
it used in the last 24 hours. The phone keeps the computer's limits, counted on its own, and the same caveat:
taking audio from YouTube goes against its terms ([the sites caracole reads](sources.md)).
`[providers.youtube] enabled = false` on the computer turns it off on the phone at the next
sync.

## What stays on the computer

The nightly run, building the site catalogues, hearing the words of a song and PDF files. A song you
add on the phone without fetching it is picked up by the computer's next nightly run, after a sync.

| | Computer | Phone |
|---|---|---|
| Nightly run over your song list | Yes | No |
| Build the site catalogues | Yes | No, gets them by sync or one tap |
| Search, offline | Yes | Yes, once synced or downloaded |
| Fetch one song now | Yes | Yes |
| Sheets, songbooks, versions, Guitar Pro | Yes | Yes |
| Play a song's recording, its sheet following | Yes | Yes, the computer's too |
| Tuner | In a browser on the computer itself | Yes |
| PDF files | Yes | No, prints instead |
| Chords from audio | Optional | From a file you give it (an arm64 phone) |
| YouTube | Optional | A sheet from a video (an arm64 phone) |
| Words heard from the audio | Optional | No |
| iReal Pro charts | Yes | Yes, from the catalogues a sync or a tap gives |
| Watch your `Music/` and `_inbox/` folders | Yes | No, share files to the app |
| Share from another app | No | Yes |
| Web page for other devices | Yes, `caracole serve` | No |
| Backups | Yes | Yes |
| Alerts | ntfy | Android notifications |
| Request limits per site | Its own | Its own |

More: [syncing from the phone](../android/README.md#sync-from-the-phone),
[sharing a song](../android/README.md#sharing-a-song-from-a-music-app).
