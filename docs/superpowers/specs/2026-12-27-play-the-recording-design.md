# Play the recording, and follow it beat by beat

The owner, 2026-12-27: "I want to be able, in the same style as Cordify, to assign an audio to a song, have that this
audio be by default the audio that gets used to generate the chord sheets […] like if we make a sheet from a YouTube
video, then use the audio from that video. I want to be able to essentially press play and have the audio of the video
[…] to be played, and then have that kind of like Cordify follow along the song, such that we're highlighting what part
of the song we're in, beat-wise, so that we can play along".

And, shown the main points of this design the same day: "Make it for android too, stert the implementation". So the
Android app is part of this build (decisions 6, 9 and 10, "The phone app"), and the other decisions stand.

Branch `feat/play-the-recording`. The plan is `docs/superpowers/plans/2026-12-27-play-the-recording.md`.

## Decisions you may want otherwise

1. **Play is a button of its own, before Scroll.** Play sounds the recording; Scroll moves the page in silence, or with
   the strummed chords (its ♪), at a tempo you set, as today. Starting one ends the other.
   *Why*: they answer two needs, playing along with the record and practising without it. *Instead*: one button, with
   "recording, chords or nothing" to choose in its pill; then every silent scroll of a song that has a recording would
   begin with music, or with one press more.
2. **The beats show in a strip at the foot**: this row of beats and the next one, a cell a beat, the beat now lit. A
   sheet that is itself a chart of bars gets no strip: its own cells light.
   *Why*: a sheet with lyrics has no place for the beats between two chords, and yours may write only the words.
   *Instead*: Chordify's whole grid as a second view of every song. The strip leaves your sheet where it is.
3. **On a sheet somebody wrote, the strip shows the chords heard in the recording**, named in your sheet's key. The
   sheet's own chords light only on the lines where they are the ones heard; its lines light where the song has timed
   lyrics that fit the recording. *Why*: such a sheet says nowhere when its chords come. *Instead*: guess a time for
   every chord; a wrong light is worse than none when your hands follow it.
4. **Following needs auto chords made from the recording.** Without them Play still plays, and says what is missing. A
   song with a sheet of its own is not heard by itself, as today: you press Make auto chords on its card, which now
   offers the song's own recording first. *Instead*: hear every recording at night, minutes of work for each song.
5. **A video's sound stays once the song has a human sheet**, and on the phone once its sheet is made. Today the next
   night deletes it, and the phone deletes it at once. It costs about 1 MB a minute, in the cache folder of the device
   that fetched it. *Instead*: keep it only where you asked for auto chords.
6. **It works wherever you open caracole serve, and in the Android app**: the same Play, strip and light, and the same
   Recording tile. (This said "not yet in the app"; you asked for it.)
7. **Remove lets go of a file you gave or a video's sound, never of a track you bought.** That one is linked from your
   Music folder, and would come back at the next scan. Give the song another file and that one is used.
8. **Play starts at once, with no count-in. Scrolling by hand never stops the music**: the page stays where you put it
   and goes back to following four seconds after your last touch.
9. **A recording comes to the phone the first time you play it there.** What the phone has itself (a file you gave the
   app, the sound of a video it made a sheet from) plays with no network. A song only your computer has a recording of
   shows Play too: the first press gets it from the computer, a few seconds on your network, and the phone keeps it, so
   it plays anywhere from then on. If the computer can't be reached, Play says so. The beats are there before: they
   come with every sync, as they do today. *Why*: a recording is 3 to 40 MB, a sync runs every 6 hours, and most songs
   are never played along to on the phone. *Instead*: copy them all at each sync. Nothing goes the other way: no
   recording leaves the phone.
10. **Leaving the app pauses the recording, and so does pulling out the headphones.** *Why*: the app has no controls
    outside its page, so a sound going on behind another app could be stopped only by coming back, and Android cuts such
    a sound off by itself after a while. *Instead*: a notification with ❚❚ and ▶, as a music player has, which is a
    service of its own: a later step. In a browser the music plays on, as browsers show controls of their own.

## What you see and do

### On the sheet

A song with a recording has **Play** in its bar, right before Scroll, with the filled disc that Scroll has on other
songs. Press it and the recording sounds at once. On a phone the bar goes away, as it does for Scroll, and the player
takes its place at the foot:

```
 phone, a sheet with lyrics                        laptop, the same: strip and controls side by side

 VERSE 1                                           ┌────────────────────────────────────────────────────────────┐
   D       G       D       Bm                      │ ❚❚  0:42 ━━━━●───────── 3:41  ×   ▌D ▪ · · ▌G · · · ▌D ·…  │
 Oh Shenandoah, I long to see you,                 │                                   ▌Bm· · · ▌G · · · ▌A ·…  │
 ▒▒G▒▒▒▒▒▒▒▒A▒▒▒▒▒▒▒D▒▒▒▒▒▒▒▒▒▒▒▒▒  ← line sung     └────────────────────────────────────────────────────────────┘
 ▒Away, you rolling river.▒▒▒▒▒▒▒▒
   D       G       D       Bm                       a chart: no strip, its own cells light
 Oh Shenandoah, I long to see you,
 ┌─────────────────────────────────┐               | D · · · | D · ■ · | G · · · | G · · · |
 │▌G  ■  ·  · ▌A  ·  ·  ·          │ ← this row    | D · · · | D · · · | Bm · · ·| Bm · · ·|
 │▌D  ·  ·  · ▌D  ·  ·  ·          │ ← the next
 │ ❚❚  0:42 ━━━━━●──────────  3:41 ×│
 └─────────────────────────────────┘
```

- **The strip** is a row of cells, one a beat: the chord's name where it begins, a dot on its other beats, a heavier
  rule where a bar begins. The beat now is filled; the chord's other beats are tinted, so that the chord sounding is
  read from any of them. At the row's end the next row takes its place and the one after it shows.
- **On the sheet** the line being sung has the band it has today, the chord sounding in it is lit where it can be told,
  and a chart's bar and beat light in their own cells.
- **Above the player** the small card of today's ♪ shows the chord sounding and its shape on your instrument.
- **A press on a beat** goes there, and so does one on a line's words or on a chart's bar; the slider goes anywhere.
- ❚❚ pauses and ▶ goes on from there; × ends it. On a phone a pause brings the bar back, standing on the player, so that
  you can transpose or open the settings and ❚❚ never moves; so does a tap beside the song's lines, for four seconds.
  A press that goes somewhere in the song does only that. On a laptop the toolbar is at the
  top, out of the player's way: it stays, and fades by itself when idle, as it does today.
- At the song's end it goes back to the start and waits.
- The page keeps the line being sung a third of the way down the window, up as well as down (a chorus written once and
  sung three times). Where no line has a time, the page glides evenly from the song's start to its end; from where you
  put it, if you moved it. A song that a laptop shows whole, in columns, stays as it is.
- The screen stays on while it plays. In a hidden tab the music plays on, as a music player's does; the app pauses.

What it says when it can't:

- Its beats aren't known: the strip's place says "No beats known yet: make auto chords and it follows them", with a
  link to the song's card where this caracole makes them.
- The sound can't be had (the file changed or went since the page was opened, the server stopped): "Can't reach the
  recording. Reload the page and try again". A browser doesn't tell a page which of them it was.
- A format this browser doesn't play (AIFF in most): no Play at all.
- In the app, a recording only the computer has: "Getting it from Desk" while it comes, and where it doesn't, "Can't get
  it from Desk. Is it on, and on this network?" (Desk being your library's name). ▶ tries again.

### On the song's card

```
 PLAY
 ┌──────────────────────────────────────────────┐
 │ [♫]  Chords                       UG  ♪   ⌄  │
 │      ★ 4.8 · Ver 1                           │
 ├──────────────────────────────────────────────┤
 │ [▶]  Recording                        YT  ⌄  │   ← new, for every song that has one
 │      3:41 · Shenandoah (live)                │
 │      ┌ video ↗ ─────────────── Remove ┐      │   ← its drawer
 └──────────────────────────────────────────────┘
 FIND OR MAKE
 │ +  Make auto chords                          │
 │    From its recording, YouTube or a file     │   ← its own recording is new, and first
```

- **See it**: a tile *Recording* under what the song has to play from: its length, its name and its mark (YT for a
  video's, ♪ for a file of yours). Its body plays and pauses it. Today a recording is named in the auto chords' drawer
  alone, and plays only when it is a file of yours; that row keeps the name and gives its ▶ to the tile.
- **Assign or change it**: Make a sheet, or Make auto chords, as today, from a video or a file: that becomes the song's
  recording. New: after choosing a file, **Only keep it** beside Make sheet gives the song the recording and makes
  nothing.
- **Make the sheet from it**: the same dialog offers the song's own recording first, when no sheet was made of it yet.
- **Remove it**: in the tile's drawer. A file you gave is deleted from caracole's own folder, yours stays; a video's
  sound is deleted and `[youtube]` says "none" for the song, so no night fetches it again. Sheets made stay.
- **In the app** the tile is the same, for a recording of the phone's own and for the computer's, which says "on Desk"
  until it has been played once; Remove deletes what the phone holds.

| You | The song's recording | Heard for chords and beats |
|---|---|---|
| make a sheet from a video | the video's sound | now |
| make a sheet from a file | that file | now |
| give a file, Only keep it | that file | when you ask; at night for a song with no human sheet |
| put a bought track in `Music/` | that track, unless you gave a file | when you ask; at night for a song with no human sheet |

One song, one recording, as today (`songs.audio_path`): what is played, what is heard and what the beats belong to are
always the same file. At the command line: `caracole audio FILE --only-keep`, `caracole audio --linked --song …` (from
the recording it has) and `caracole audio --remove --song …`.

## Following: which times, and when they are trusted

- **Beats and bars** come from `raw["heard"]` of the song's auto version, through the same functions the sheet was laid
  out with (merge.py `_beat_grid`, `_bar_starts`, `snap_to_beats`, called and not changed). So strip and chart agree,
  and nothing is timed by a constant tempo: the light moves when the next beat was heard.
- **Uneven beats and short bars.** On a loosely played recording the beats are uneven and the bars differ in length,
  in some songs nearly all of 2 beats where 4 may be meant. So a row is filled with whole bars, by beats and never by a
  count of bars: 8 cells on a phone, 16 on a wider window, or the nearest whole number of the song's usual bar (6 and
  12 in three). A bar that doesn't fit begins the next row. On a chart, whose cells always drew four beats, a cell gets
  the beats its bar was heard to have, while the recording's times are known.
- **The auto version outlives its sheet**: when a human sheet retires an auto sheet, what was heard stays in the
  database, and the human sheet follows by it.
- **Only for the very audio heard.** The times are used when the file's SHA-256 is the one the record names
  (`audio_sha16`: whoever heard it, wherever the file lies now). A record older than that name is trusted when it was
  made here and the song's audio hasn't changed since (`autochords_mtime` is `audio_mtime`). Otherwise the recording
  plays without beats.
- **Lines** light by the page's own `sung`, moved to the recording's clock: by the shift the auto sheet found
  (`lyrics_shift`), while the song's timed lyrics are those it was laid over; with no auto version, when the lyrics' and
  the recording's lengths agree within 2 s, the rule auto chords trusts them by. Else no line lights. A chorus the sheet
  writes once lights each time it is sung, where two or more of its lines come back in a row.
- **Names on a sheet somebody wrote.** Heard chords sound; the sheet writes shapes, under a capo or in another key. The
  offset taken is the capo's, unless another makes clearly more of the time heard fall on chords the sheet writes, three
  kinds of them at least (a sheet of two chords fits too many keys to say). A
  chord heard is called by the sheet's own name where the sheet writes it, or writes its root and third (Am for the Am7
  heard), so that strip, card and sheet say one name; else as heard. The strip follows the sheet's − and +, its capo and
  its naming.
- **A sheet's own chord lights** when the chords a lit line writes are, in order, the ones heard while it is sung
  (root and third compared, Am7 is Am); a line where they differ lights no chord.
- The clock is the audio element's own, read every frame around each change and left alone in between, for the phone's
  battery. Nothing counts on the side, so nothing drifts.

## How it is served

- **The page on disk doesn't change with the recording.** It holds an empty place, `<script type="application/json"
  id="recording">null</script>`. caracole serve fills it as it sends a sheet, after checking the page is still the one
  caracole wrote: the audio's address, type and length, the beats, the bars, the chords and the shift. So nothing is
  written again when a recording comes or goes, no address reaches a synced folder, and a file opened from disk finds
  `null` and shows no Play. Nothing there is dead.
- **The app copies the page as written**, and its own server fills it. `/api/offline` lists each file by its size and
  SHA-256, and the app fetches it from this server: a filled page would put a dead Play in the copy, and another key, so
  another page to fetch, at each start of the server. So a sheet's address in that list ends in `?as=written`, which
  sends the library's own bytes; the app installed today follows it as it is.
- **The policy** gains `media-src 'self'`: the one thing a sheet may load, and only from the server that sent it. The
  root AGENTS.md's "the one page that loads anything from caracole serve is the Guitar Pro page" is amended to say so.
- **The address carries a key.** A sheet runs in a sandbox, an origin of its own: its request for the audio comes
  without cookie or referrer, marked `cross-site`, exactly as another site's would (tried in Chromium and Firefox 162).
  So `GET /audio/song?song=ID&key=…` is answered to any page that knows the key, with `Cross-Origin-Resource-Policy:
  cross-origin`, without which both browsers refuse it. The key is an HMAC of the song, its file's path, time and size
  under a secret made as the server starts: no other site can guess it, and it is void once the recording changes, so
  one song's beats never light over another's sound. Without a key the route answers as today, to caracole's own pages.
- **A video's sound is served too**, which the review of 2026-12-01 had ruled out: the owner's words above are for
  exactly this. It is played, never offered for download, and nothing else about YouTube changes: its terms, budget and
  pauses, who starts a download, and that a video's sound comes only with a sheet to make.
- Nothing is loaded until Play is pressed. The server only reads; Only keep it, from its recording and Remove are
  `caracole audio` commands in the queue, like every change.

## The phone app

The app's own server sends the same pages, so the page's script, its strip and its light are the browser's, unchanged.
What the phone adds is behind them.

**Which recording.** The phone's own (`audio_path` there: a file given to the app, a video's sound), or the computer's.
A song may have one on each side; the one its beats were heard in is played, else the phone's own.

**How the phone knows what the computer has.** Every sync brings the computer's library page, whose cards name each
song's recording: its name, length and type, its address on the computer, with a mark that changes when the file does
(`/audio/song?song=12&v=…`), and the digest of the audio its beats were heard in. So a sync asks nothing new and
carries no audio, and an older computer, whose cards name none, simply gives none.

**The first Play.** The page asks the phone's server for the sound, as on the computer. A recording that isn't there yet
is fetched whole from the computer first, kept in the app's `cache/recordings/`, and then played, while the page says
where it is coming from. Asked for with its mark, so that a recording changed since the last sync is refused rather than
played under another's beats. A copy goes when the computer's recording is another, when the song goes, and by Remove
in its tile on the phone (the computer keeps its own).

**What fills the place** is `web/follow.py` and `web/recording.py` in Kotlin, over what the app has already ported
(merge.py's grid and bars, the lyrics' match, the chords' reader), held to the computer's answers by corpus records. It
fills the pages the phone made and the computer's pages it keeps alike.

**The launch cookie.** The app's server answers only its own WebView, by a cookie, which a sandboxed page can't send.
So one route, `GET /audio/song`, takes a right key in its place; every other request without the cookie is refused as
before.

**A video's sound stays** on the phone once its sheet is made (it was deleted at once). A download no sheet came of
still goes after 3 days. Remove deletes it and writes no "none" under `[youtube]`: that would travel to the computer at
the next sync and delete the computer's recording too, and the phone fetches a video by itself only for a song with no
sheet. A sheet the phone made before this has no sound left: made from its video again it gets it back, and nothing is
heard twice.

**What only a phone does:**

| | |
|---|---|
| The screen | stays on while it plays, as while the page scrolls by itself |
| Turning the phone | the sound goes on; on its side the controls stand beside the beats, so that the song keeps the room |
| Another app, the lock button | paused where it is (decision 10); ▶ goes on from there. A shade pulled down or a split screen leaves it playing |
| Headphones pulled out, Bluetooth gone | paused |
| Another app's sound, a call | paused, as Android asks of every player: the WebView does it by itself |
| A slow phone | the light goes by the sound's own clock: late by a frame, never further behind |

Bluetooth headphones sound a little late, on some by a fifth of a second, so the light may lead the sound there. Only a
real phone with the real headphones shows how much.

## Not in this build, and possible later

Slower playback, a loop over some bars, a count-in, the recording's volume beside the strummed chords', the song's parts
on the slider, transposing the sound; songbook pages and harmonica tabs; the whole grid as a view; correcting beats or
bars by hand. On the phone: controls in a notification and on the lock screen, getting a songbook's recordings before a
trip, an offset for Bluetooth headphones.

## Tests

- Python: what fills the place (beats, bars, chords, shift; other audio than was heard; a gone file; no hearing), the
  offset between heard and written chords, the key and the headers, the store's keep and remove, `tidy` keeping a
  video's sound beside a human sheet, the three ways of `caracole audio`.
- A real browser on a generated recording with uneven beats and bars of 2, 3 and 4: the sound's clock moves, the lit
  beat is the one that clock is in, pause, seek, a press on a beat, the end, a hand scroll and the return, a missing
  file, one of Play and Scroll at a time, and nothing shown from a file.
- The corpus and the Kotlin tests, for the page's frame, the card's data, the route and what fills the place.
- The app on an emulator (`android/scripts/device-test.sh`): Play on a sheet of the phone's own and on one of the
  computer's, whose recording comes at the first press and plays again with the computer gone; the computer out of
  reach; the lit beat against the sound's clock; the phone turned, the app left and come back to, the headphones'
  signal, another app taking the sound, the screen kept on.
