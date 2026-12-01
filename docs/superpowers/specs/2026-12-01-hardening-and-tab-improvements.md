# Hardening and text-tab improvements (2026-12-01)

The owner's ask: "Do a fable 5.2 medium improvement for generating those tabs. Then do a fable 5.2 bug hunt. Plan
implementation with opus and execute. I want to harden caracole." Two read-only Fable reports came back; this file is
their scope, as the controller ruled it. Branch `fix/hardening-and-tabs` (on top of `fix/no-syncing-line`, which
removes the phone's "Syncing with the computer" line: already done, keep it).

Binding: everything in docs/superpowers/specs/2026-11-30-text-tabs-in-alphatab-design.md stays (conversion in the
browser, rhythm only from a gametabs.net rhythm line else even eighths, a block that would be read wrong is left out
and counted, never played wrong; fixtures synthetic, never a real song's tab: the repository is public). The project's
rules are AGENTS.md's and the folder AGENTS.md files'.

## Part A: text-tab conversion (src/caracole/web/textab.js), items to do now

Measured over the owner's 66 tabs (`find /var/lib/caracole/library \( -name tab.txt -o -name 'gametab-*.txt' \)`,
read-only). Baseline: 65 of 66 convert, 16,558 notes, 803 blocks, 2,085 bars. Fable's prototype of 1–6:
/tmp/claude-1000/-home-dani-Projects-caracole/358edf09-0c57-40cf-aea8-3923a37584a1/scratchpad/imp/tx3.js (built by
mk2.js/mk3.js; s3.js prints before/after). The corpus harness: scratchpad/rv/ (run.js, dur.js read a file list on
stdin; files.txt there). Items 1–4 together took irregular bars in the six timed tabs from 80 of 334 to 6 of 302.

1. **Triplet brackets.** A span `|-*3-*|` on a bracket line (between the rhythm line and the block, or directly above
   the rhythm line) gives each rhythm letter in its columns `{tu 3}`; lengths counted in 192nds; a bar with a partial
   triplet drops the tuplets for that bar. Only `3` is read. Reach: 136 brackets, 2 tabs. Test: a `|--3--|` line over
   `E  E  E  Q` gives `tu 3` and the bar needs no `\ts` change from 4/4.
2. **A timed block with no inner bar line is one bar** (no eight-cut when it has a rhythm line; the 32-numerator cap
   still applies). Test: an 11-letter block with no bar line gives one bar.
3. **Letters paired to beats in order** when a bar has as many rhythm letters as beats and each is within ±2 columns;
   the greedy match stays as the fallback. Fixes His Theme's letter one column after its fret (the ledgered gap).
   Test: letters one column right of every fret give no rest.
4. **Grace notes `NgM`**: N a `{gr}` beat of no length that takes no letter and never merges into a chord; `g` not
   followed by a digit stays passed over. Test: `2g4` under `Q` gives `2.1{gr} :4 4.1` (exact alphaTex as 1.8.4 takes
   it: check in node).
5. **Repeat dots**: `*` at the body's first column or right after a `|` opens (`\ro`) that bar; `*` right before a `|`
   or at the body's end closes it (`\rc 2`); a block with no inner bars uses its first and last bar. `*` elsewhere stays
   passed over. Reach: 21 marks, 5 tabs. Test: `||*--1--|--2--*||` gives `\ro … \rc 2`.
6. **Tempo from the tab**: the first line before any block matching `^\s*(tempo|bpm)\s*[:=-]?\s*(\d{2,3})\b`
   (case-insensitive), 30–300, else 90. Test: `BPM- 127` gives `\tempo 127`; "tempo" in prose gives 90.
7. **Bend targets `NbM` and `NbMrN` are one note**: read M as the target only when M > N and M−N ≤ 3; value
   2×(M−N) quarter tones, `b (0 n)`, with `r` back to N `b (0 n 0)`. Today it plays 8 phantom notes in one real tab.
   Test: `17b19r17-14` gives two notes.
8. **Slides with one end**: `N/` or `N\` with no digit after gives `sou`/`sod`; `/N` or `\N` with no fret before gives
   `sib`/`sia`; a two-ended slide stays `sl`. Reach: 47 slide-outs, 18 slide-ins. Test: `--3/--1--` gives `3.1{sou}`.
9. **Plain labels as sections**: a line within 2 lines above a block that is `(Name)` alone, `Name:` alone, or
   `Guitar|Part|Riff N [xK]`, at most 40 characters, names the block as `[name]` does; a trailing `xK` is the block's
   repeat too. Reach: 134 blocks, 10 tabs. Test: `Guitar 2:` above a block gives `\section "Guitar 2"`; a quoted lyric
   line doesn't.
10. **Ghost notes and palm mute**: `(N)` gives `N.s{g}`; a `pm…`/`PM` line directly above or below a block gives `pm`
    to the notes in each span's columns. Tests: `(7)` gives `7.1{g}`; `pm....` under three of five notes gives three
    `{pm}`.

Not now (each its own design later): parallel guitars as separate tracks (Hotel California's three parts); volta
endings (`1st ending`). Skip: reversed string names, `(x4)` after a closing bar, harmonics, taps, capo, artist,
reading typo'd string names.

After Part A, rerun the corpus harness: report converted/loaded/zero-beat counts, notes, and over/underfull bars (must
stay 0 over, 0 under) before and after.

## Part B: bug hunt findings, all to fix

Reproduction scripts: /tmp/claude-1000/-home-dani-Projects-caracole/358edf09-0c57-40cf-aea8-3923a37584a1/scratchpad/h/
(harness.py, t0.py–t4.py). Each fix test-first.

Important:
1. **A taken song can break every page build** (peer_sync.py:1492-1532 `_storable`/`_check_storable`): a song document
   whose digest checks out with a version `raw` of `"5"`, `"null"`, `"[]"`, or `rating`/`votes`/`coverage` as text, or
   `match_candidates` not a list of objects with `review: 1`, is taken and then `todo.write_pages` and `render_all`
   raise for the whole library (keys.py:377, rank.py:45). Check shape and type (raw an object; candidates a list of
   objects; numeric columns numbers); such a unit is left as one that can't be taken. Test: `apply_units` over each
   leaves it, and `write_pages` still runs. The phone's take (Kotlin `Take`/`SongTake`) must refuse the same documents
   in the same words (conformance: vectors/sync; follow the drift protocol).
2. **A songbook unit can overwrite another songbook** (peer_sync.py:1299-1306): `songbook/other book` with document
   name "Campfire" empties the local Campfire. Raise `UnitError` unless the document's name keys to the unit's rest.
   Same on the phone.
3. **Carried kv under another song's id** (peer_sync.py:1464-1467): `"kv": {"sheet_versions:yours:|7": …}` on a song
   that gets id 10 writes `sheet_versions:yours:107`. Accept the suffix only when empty or starting with `":"`. Same on
   the phone.
4. **A huge duration aborts the whole take** (peer_sync.py:1386 `_names_of`, raised at songs.py:217): `duration_ms =
   2**70` raises OverflowError at the SQLite bind, outside `apply_units`' except list (1247), killing peer take/pull/
   import mid-way. Bound it as `_storable` does, and catch `ArithmeticError` per unit. Test: the unit is left and the
   next is taken.
5. **Pull-to-sync steals a songbook grip's downward drag** (MainActivity.kt:363-375, PullToSync.kt:38-41): on the
   Songbooks tab at the page's top, dragging a song's grip down is cancelled (songbooks.js pointercancel) and past the
   refresh distance starts a sync. `pullableAt` returns false under an element with `touch-action: none` (or any
   ancestor of the touched node with it), and the pull is allowed only on the Library tab (`#tab=` absent or
   `library`). Test: PullToSyncTest for the script; PullToSyncDeviceTest a grip drag queues no sync.
6. **Stopping `caracole serve` by SIGTERM orphans yt-dlp and demucs** (web/jobs.py:1148-1156): the `caracole` child dies
   without `youtube.py`'s `_stop`; yt-dlp (own session) and demucs-rs keep running. Turn SIGTERM into KeyboardInterrupt
   in the CLI root (so every command's existing cleanup runs), or have `terminate()` send SIGINT first and wait. Test: a
   fake long child of a command is gone after `runner.terminate()`.

Minor:
7. **The pull's spinner drops while a sync still runs** (Syncs.kt:108-116, MainActivity.kt:393-395): a second
   `Syncs.run` finding a sync queued or running sets `status = Idle`. Restore the prior status in the `job == null`
   branch (never Idle over a Running).
8. **textab.js regex backtracking on long space runs** (textab.js:52,69 `TRAILING`, `REPEAT`): 4,000 spaces take 3.9
   s. Collapse space runs or cap line length before the regexes. Test: a line of 20,000 spaces converts in under
   100 ms.
9. **Malformed index-export META is a 500 and holds a staging slot** (index_transfer.py:809-813,
   web/peer_routes.py:402-414): META `sites` of 5, null or `[["ug"]]` raises TypeError in `check_pages`/`merge`.
   Require a list of strings, else `TransferError` (the route then unlinks the staged file). Same rule in the phone's
   merge (core.index) if it reads META sites.
10. **Some taken songs never read back at the digest taken** (peer_sync.py:681,691 `_song_value_of`): `tab_id: 1.5` or
    an extra member in `names` is taken but this side's digest then differs. Require `tab_id` text and `names` to hold
    only known members; else the unit is left. Same on the phone.
11. **Two GET paths answer 500 instead of 404** (web/files.py:70, web/app.py:635): a directory named like a served
    file (`/Artist/Song.txt/`) raises IsADirectoryError (and may leak the fd); `/x/harmonica-<5000 digits>.html`
    raises ValueError. Catch OSError around the open (closing the fd), bound the digits in `HARMONICA_PAGE`. Check the
    phone's LibraryFiles for the same two.
12. **A dotted 32nd rest makes its bar underfull** (textab.js:247-252): emit the extra `:64 r`.

Areas the bug hunt did not cover (no work asked here; listed for the record): library.js search state machine in a
browser, YouTube/audio runners on the phone, ml/, parts of the Kotlin sync engine, audio routes, lock concurrency,
lyrics search/pick.

## Done means

Every item above fixed test-first (or ruled out with a ledgered reason), docs and AGENTS.md in step, the gates green:
`nix develop -c pytest -q`; corpus regenerated and committed (`CARACOLE_CORPUS=write nix develop -c pytest -q -n 0
tests/test_conformance_*.py`, then a clean `git status tests/conformance`); `nix develop ./android -c gradle -p android
test`; the device tests the changes touch (PullToSyncDeviceTest, GuitarPageTest) through android/scripts/device-test.sh;
then android/scripts/stop-all.sh --gradle.
