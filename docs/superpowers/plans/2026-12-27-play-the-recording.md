# Play the recording, and follow it beat by beat — Implementation Plan

**Goal:** A song's sheet, sent by caracole serve, has Play: the song's own recording sounds, and the sheet shows the
beat, the bar, the chord and the line it is at. The song's card names the recording, plays it, makes the sheet from it,
takes a file for it without making a sheet, and lets go of it. The Android app does the same, with a recording of its
own or the computer's, which it gets at the first Play.

**Architecture:** The page on disk stays what it is but for an empty place (`#recording`, `null`). caracole serve fills
the place as it sends the page, from the song's record and what was heard in its audio: a pure module
(`web/follow.py`) turns the hearing and the page's own lines and chords into beats, bars, chords, lines and marks; a
server module (`web/recording.py`) decides what may be trusted, makes the keyed address and fills the place. In the page
a new script (`player.js`) owns the sound, the controls and the strip; viewer.js lights the sheet and moves the page by
the time the player gives. Every change to a song's recording is a `caracole audio` command, queued by the server. The
app's server fills the place as caracole serve does, by a port of both modules, and answers the page's request for the
sound by its key; the app itself only pauses the sound where Android asks a player to.

**Tech stack:** Python 3.14, plain browser JS and CSS, pytest with Chromium (`helpers.browser`), Kotlin (`:viewer`,
`:server`).

**Design:** `docs/superpowers/specs/2026-12-27-play-the-recording-design.md`. Baseline of the branch, 2026-12-27:
`pytest -m "not slow"`: 11170 passed, 2 skipped.

## Settled while planning (the design says so now)

1. **The heard chord is called by the sheet's own name** where the sheet writes that very chord, or one with its root
   and third (Am for the Am7 heard): strip, card and lit chord say one name. A chord the sheet doesn't write is named as
   heard, in the sheet's key.
2. **From 1200 px the toolbar stays while the recording plays**: it is at the top, out of the player's way, and fades by
   itself when idle, so that you can transpose without pausing. On a phone the bar goes away as the player opens, comes
   back on a pause or a tap on the page, and stands on the player, so that ❚❚ never moves.
3. **One message when the sound can't be had**: a browser doesn't say whether the file is gone or the server is. The
   page is told whether there is a recording as it is sent.
4. **A chorus written once lights each time it is sung** where at least two of its lines come back in a row: the page's
   own match lights it the first time alone.

## Rules for every task

- Test first. No live request in a test. No test pins a UI detail (size, wording, class, order). Browser tests are
  `@in_chromium` and wait for a state, never a time.
- `merge.py` and `beats.py` are called, never changed. The highlight goes by the times heard, never by a tempo.
- The corpus is written by its command alone, and the Kotlin side follows in the same commit:
  `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`,
  then `nix develop ./android -c gradle -p android test`.
- docs/ and the AGENTS.md of each folder touched change with the behaviour. `ruff check --select E4,E7,E9,F src tests`.
- Nothing of the private bench recordings goes into the repository, not a number.

## What the place holds

```
{"src": "/audio/song?song=12&key=…", "type": "audio/mpeg", "name": "Shenandoah (live)", "seconds": 221.4,
 "beats": [0, 612, …],            each beat's ms in the recording
 "bars": [0, 4, 7, …],            the beats that begin a bar
 "chords": [[0, 3], [4, [7, "sus4"]], [8, null], …],   from that beat: the page's chord 3; a chord the sheet doesn't
                                  write, its root as the sheet would write it and its suffix; no chord
 "lines": [[1500, 0], …],         from that ms the page's line 0 (null: none), a chart's row an entry a bar; or null
 "marks": [[4, 0, [1]], [8, null, []], …],   from that beat the chords 1 of line 0 are lit
 "makes": "/#song=12&open=1"}     only without beats: the card that makes auto chords, or null where none are made here
```

`beats` absent: nothing trusted was heard, and the strip's place says so.

## Task 1: What was heard, for a page to follow (`web/follow.py`)

Pure: no database, no file, no web.

```python
@dataclass(frozen=True)
class Line:    words: str; chords: tuple[int, ...]; bars: bool
@dataclass(frozen=True)
class Drawn:   chords: tuple[tuple[int, str], ...]; capo: int; lines: tuple[Line, ...]
               sung: tuple[tuple[int, int | None], ...]; auto: bool
@dataclass(frozen=True)
class Beats:   at: tuple[int, ...]; bars: tuple[int, ...]; chords: tuple[tuple[int, str | None], ...]

def drawn_of(page: bytes) -> Drawn | None              # from the bytes caracole wrote: its data and its lines
def beats_of(heard: Heard) -> Beats | None             # merge.py's own grid and bars; None under two beats
def third(suffix: str) -> int | None                   # 3, 4 or None
def offset(beats, drawn) -> int                        # semitones the recording sounds over the sheet's shapes
def lines_of(drawn, timed, shift_ms) -> list | None    # the page's sung in the recording's ms, choruses again
def marks_of(drawn, beats, lines, chords) -> list      # right or nothing
def following(drawn, heard, timed, shift) -> dict      # beats, bars, chords, lines, marks
```

- [x] `tests/test_web_follow.py`, first: beats uneven and missing (every beat heard is there, a gap filled); bars of
      1, 2, 3 and 5; no downbeats; fewer than two beats; times no recording has (infinite, a day) are no hearing.
- [x] `drawn_of` gives the very lines and chords `page._drawn_lines` draws, for the demo library's sheets, a chart, a
      word with a chord inside, Chinese, a page with notes before the song; None for a page with no data.
- [x] The offset: the capo's by default; another only where it makes at least 15 % more of the time heard fall on chords
      the sheet writes (a guitar tuned a semitone down); 0 for an auto sheet.
- [x] Chords: the sheet's exact chord, else its triad of that root and third, else its first such, else as heard.
- [x] Lines: moved by the shift; a chorus written once lights each time; one line alone come back lights nothing.
- [x] Marks: a line whose chords are the ones heard, the chord ringing on into it written or not, half a beat of grace
      before it; `G G` written for one G heard lights both; an extra chord heard, or one more written, lights none.
- [x] `feat(web): what a page needs to follow a recording by the beats heard in it`

## Task 2: The page's empty place and policy

- [x] Tests: `build_viewer`'s page holds `json_block("recording", None)` once and allows `media-src 'self'`; a songbook
      and a harmonica tab's page neither; `viewer_csp` carries it.
- [x] `page.py`: `RECORDING_PLACE`, `_page(..., media=False)`; `PAGES_VERSION` waits for Task 4, where a reader sees a
      change. Kotlin: `PageFrame.page(media=)`, `SheetPage.build`. Corpus, Gradle.
- [x] `feat(viewer): a sheet's page keeps a place for its recording`

## Task 3: The recording's address and what fills the place (`web/recording.py`)

```python
AUDIO_TYPES                                            # audio_store.py, audio_routes.py's table moved
def key_of(secret: bytes, song: Song, path: Path, found: os.stat_result) -> str      # HMAC-SHA256: id, path, time, size
def playable(song: Song) -> tuple[Path, os.stat_result] | tuple[None, None]
def recording_of(app, conn, song, name: str, page: bytes) -> dict | None
def filled(app, conn, parts: tuple[str, ...], page: bytes) -> bytes
```

- [x] Tests (`tests/test_web_recording.py`): each kind of audio (bought, given, YouTube's) is played on its sheet; no
      audio, a gone file, a type no browser plays: `null`; the page's bytes but for the place unchanged, and its policy
      still that of its bytes; a page changed on disk is refused as today.
- [x] Trust: the record's SHA-256 against the file's, whoever heard it; with none named, heard here and the audio not
      changed since; a human sheet whose auto sheet is retired; lyrics changed since; lyrics that didn't fit; a
      transcript.
- [x] `/api/offline` and the `.caracole` export get the page as it is in the library: `?as=written` in the manifest's
      address of each page the server fills, whose size and SHA-256 stay the library's.
- [x] The key: right → 200 or 206 with `Cross-Origin-Resource-Policy: cross-origin`, whatever site asks; wrong, or of
      the file before → 404; none → today's rules. YouTube's sound served, `test_web_audio_play.py` saying so now.
- [x] `app.py`: `WrittenPage.fills` for sheets' pages; `WebApp.secret`; `_written_page` sends the page filled.
- [x] docs: root AGENTS.md (the page that loads something), web/AGENTS.md, viewer/AGENTS.md.
- [x] `feat(web): a sheet's page is sent with its song's recording and the beats heard in it`

## Task 4: The player (`viewer/player.js`)

```js
window.caracolePlayer = { attach(recording, host) → null | {
  open(), toggle(), close(), seek(ms), now(), beat(), isOpen(), isPlaying(), redraw() } };
host = { charted, name(chord) → string, changed(state), sized(), frame(ms, beat, chord) }
```

- Markup in page.py `_PLAYER`, on a sheet's page alone, hidden; Play (`#play`) before Scroll in the bar, hidden until
  attached. The audio element is made by the script (`preload="none"`). Rows: bars laid whole into 8 or 16 cells, or the
  nearest even number of the song's usual bar; a bar longer than a row is cut.
- `tests/helpers/recording.py`: a WAV of a hearing (a click a beat, the first of a bar higher, its chord under it), and
  the demo library's Shenandoah recording, its beats uneven and a bar of 2 and one of 3 in it.
- [x] Browser tests (`tests/test_viewer_player.py`, the page served): Play sounds and its clock moves; the lit cell is
      the beat that clock is in, watched over many frames; ❚❚ and ▶; the slider; a press on a beat; the end back at the
      start; the address gone: said, and the bar back; no recording, a file from disk, an unplayable type: no Play;
      Play ends Scroll, Scroll ends Play; no beats: said, with its way to the card; names follow −, + and the capo.
- [x] `PAGES_VERSION` 21 and its line; `BUILD_FILES`; `ViewerAssets.kt`, `RenderBuild.kt`; the lists of scripts in
      tests and AGENTS.md files; corpus, Gradle.
- [x] `feat(viewer): play the song's recording on its sheet, its beats in a strip`

## Task 5: The sheet follows

- `viewer.js`: the clock and the lines are the recording's while the player is open (`lightSung`, `cellOf`, `timeOf`);
  `marks` light a line's chords; a chart's cells get the beats their bar was heard to have, and the beat now is filled;
  the page glides (a third down, up and down; to its end with the song where no line has a time), lets go for four
  seconds after a hand scroll, and stays still in columns; the card of the chord
  sounding; `awake` while it plays; a chord tapped opens its card without a strum; Harmony's ▶ pauses the recording.
- [x] Browser tests: the line lit is the one sung at the sound's time, before and after a seek; a chorus again; a press
      on a line and on a chart's bar; a chart's beat, in bars of 2 and 3; the marks; a hand scroll and the return; the
      end of the page with the end of the song; columns still; nothing over the player when settings or a card open.
- [x] `feat(viewer): the sheet follows its recording, line, chord and bar`

## Task 6: A video's sound stays

- [x] `tests/test_youtube_fetch.py`: `tidy` keeps the sound of a song that has a human sheet now; still lets go of one
      `[youtube]` declines, one a purchase or a file replaced, one of no song; `caracole youtube --none` as today.
- [x] `youtube_fetch.tidy`; its docstring, docs/usage.md, `src/caracole/AGENTS.md`.
- [x] `feat(youtube): keep a video's sound for a song that has a sheet now, to play it`

## Task 7: Keep, use and remove a recording by hand (`caracole audio`)

- `caracole audio FILE --only-keep [--song]`: song, audio and pages stages; needs no models.
- `caracole audio --linked --song …`: the sheet from the audio the song has; refused with none.
- `caracole audio --remove --song …`: a given file deleted (`audio_store.let_go`), a purchase in Music/ linked again; a
  video's sound deleted, `[youtube]` "none"; a bought track refused, saying where it is.
- Server: `POST /audio` with `keep=1` or `linked=1` (one route, one refusal of a song), `POST /audio/remove`;
  `jobs.AUDIO_KEEP`, `AUDIO_REMOVE`; `uploads_named` counts a keep's upload.
- [x] Tests: `test_audio_sheet.py`, `test_audio_store.py`, `test_web_audio.py`, `test_web_jobs.py`,
      `test_web_status.py`, `test_web_outcome.py`, `test_conformance_queue.py` where a table lists the kinds.
- [x] docs/usage.md, docs/autochords.md; commands/, web/ AGENTS.md.
- [x] `feat(audio): give a song a recording alone, make its sheet from it, remove it`

## Task 8: The recording on the song's card

- `library_page.py`: `recording` for every song that has one: `kind` ("youtube", "given" or "bought"), `name`,
  `seconds`, `type` (null: no browser plays it), `here` (its file is there), `src` (`audio/song?song=12&v=…`, `v` a
  digest of the file's path and time: the route refuses another's), `video` (its address), `heard` (the digest of the
  audio the song's auto version was heard in, where that is this file by its record, no file read). It takes the place
  of `autoAudio`, which said less of the same file.
- `card.js`: the tile *Recording* (its body plays, its drawer the video and Remove); the auto chords' row without its ▶.
  `library.js`: `playButton` becomes the tile's; Make auto chords offers the recording first; Only keep it.
- The app's cards come from the same files, so the phone answers what they press: `caracole audio --only-keep`,
  `--linked` and `--remove` in `AudioRunner`, `POST /audio` and `/audio/remove`, the upload's limits where it makes no
  sheet.
- [x] Tests: `tests/test_web_audio_play.py` and the card's browser tests. `Cards.kt` and `MirrorPageData.kt` say the
      same of a phone's own recording; the audio job's and routes' vectors, `AudioRunnerTest`; Gradle.
- [x] docs/usage.md, library_assets/AGENTS.md, android/AGENTS.md.
- [x] `feat(library): a song's recording on its card, to play, use or remove`

The browser's part is whole here, and can be tried.

## Task 9: The app's server plays a sheet's recording

- `AudioRoutes.songAudio`: a video's sound too; `key=` as audio_routes.py's (`Cross-Origin-Resource-Policy`, 404 for
  another); a keyed request let in without the launch cookie: `Route.keyed`, asked by `App` where the cookie is missing,
  and by nothing else.
- A video's sound stays once its sheet is made: `YouTubeSheetRunner`'s and `LyricsPickJob`'s letting go removed;
  `YouTubeAudio.sweep` lets go after 3 days of a download no sheet was made of, and of one a file given replaced.
- [x] Tests first: `AudioSongRouteTest`, `RoutingTest` and `LocalServerTest` (no cookie: refused, but for a right key at
      that one path), `YouTubeSheetRunnerTest`, `YouTubeAudioTest`; the YouTube sheet's replay compared with no change
      for the phone.
- [x] `feat(android): the app's server plays a sheet's recording, and keeps a video's sound`

## Task 10: The app's server fills the place

- `:viewer` `follow/Follow.kt` is web/follow.py, function for function, over AutoSheet's grid and bars, Sung's match and
  Theory's chords; `:server` `Recordings` is web/recording.py's `recording_of`; `LibraryFiles` fills a sheet's page, the
  phone's own or the computer's.
- [x] `tests/test_conformance_follow.py`: records of `following` over the edges and some hundred random songs (seeded);
      `tests/test_conformance_recording.py`, of the trust rules' scenes; replayed in `:viewer` and `:server`.
- [x] `feat(android): the app's sheets follow their recording`

## Task 11: The computer's recordings on the phone

- `Recordings`: a song's recording is the phone's own file or what the computer's card names (Task 8), the one its beats
  were heard in first. `ComputersRecordings`: got whole, from the address the phone syncs with, into `cache/recordings/`,
  one at a time a song, 4 s for the computer to answer; named by the song and the computer's mark. `tidy` after a sync.
- player.js: `recording.from`, the computer's name while the recording isn't on the phone: said while it comes, and
  where it doesn't; ▶ asks again. `Cards.kt`: the computer's `recording` on the phone's card, `here` false until kept.
- [x] Tests first: `ComputersRecordingsTest` (a fake computer: kept and played again with it gone; out of reach; refused
      by its mark; cut short; two asked at once), `tests/test_viewer_player.py` (a recording that takes its time, one
      that doesn't come, then comes), the card's tile in `tests/test_web_audio_play.py`, the whole on `AssemblyTest`'s
      phone.
- [x] `feat(android): a recording only the computer has, got at the first Play and kept`

## Task 12: The app around it

- `MainActivity`: every `<audio>` of the page paused as the app is left (`onStop`) and where Android says the
  headphones went (`ACTION_AUDIO_BECOMING_NOISY`): the sheet's and the card's alike, and nothing for the pages to
  know. Another app's sound: what the WebView does of it measured first, and added only where it does nothing (it
  pauses by itself: nothing added).
- `python -m tests.helpers.demo_library DIR`: the demo library, Shenandoah's recording in it, as a device test's computer.
- [x] `RecordingTest` on an emulator (`android/scripts/device-test.sh`, `CARACOLE_EMULATORS=1`): the design's list.
- [x] docs/phone.md, docs/autochords.md, android/README.md, android/AGENTS.md.
- [x] `feat(android): the app pauses the recording when it is left or its headphones go`

## Task 13: The whole, tried

- [ ] The demo library with its recording, for the user: one command; and the app beside it.
- [ ] A real browser, Chromium and Firefox: sound, light against clock, pause, seek, end, a file over 1 MiB, a file
      gone, a page from disk, 390 px and 1440 px, light and dark. The private recordings' hearings on a page in a
      temporary folder: uneven beats, bars of 2.
- [ ] `python3 -m tests.helpers.gates --targeted`, then its presentation gates; `gradle test`; before and after pictures
      (`python -m tests.helpers.shots --base main`).
- [ ] The design doc read against the build once more. Nothing of mine left running.
