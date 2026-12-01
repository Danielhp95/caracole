# Hardening and text-tab improvements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ten improvements to the text-tab converter and twelve bug-hunt fixes (sync hardening on both sides, pull-to-sync, SIGTERM orphans, regex backtracking, 500s), each test-first.

**Architecture:** textab.js stays a pure converter (text → alphaTex), lengths now counted in 192nds so a triplet is whole; each new reading is a small pass over a block's lines that adds marks to events or beats. The sync fixes go in peer_sync.py's `_check_storable`/`_names_of`/`_apply` (refusals as `TypeError`/`UnitError`, so a unit is left whole) and the same refusals in the phone's `SongTake`/`Take`, held together by new cases of vectors/sync/take.jsonl. The rest are local fixes where the bug is.

**Tech Stack:** JavaScript (textab.js, run in Chromium by the tests, alphaTab 1.8.4), Python 3.14 (pytest, pytest-xdist), Kotlin (JVM tests, one device test).

**Spec:** docs/superpowers/specs/2026-12-01-hardening-and-tab-improvements.md (with docs/superpowers/specs/2026-11-30-text-tabs-in-alphatab-design.md, still binding).

## Global Constraints

- Conversion in the browser; rhythm only from a gametabs.net rhythm line, else even eighths; a block that would be read wrong is left out and counted, never played wrong.
- Fixtures synthetic, never a real song's tab (the repository is public); no live network requests in tests.
- The phone agrees with the computer to the byte: a sync refusal on the computer gets the same on the phone, corpus regenerated (`CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`), Kotlin tests green.
- No AI attribution; conventional commits; docs and AGENTS.md in step.
- One heavy job at a time (pytest, Gradle, emulator); device tests only through android/scripts/device-test.sh; `android/scripts/stop-all.sh --gradle` at the end.
- Part A corpus harness (scratchpad rv/run.js, rv/dur.js over rv/files.txt): 0 over, 0 under before and after. Baseline: 65 of 66 converted and loaded, 1 zero-beat, 16,558 notes, 803 blocks, 2,085 bars.

## Review Focus

1. A tab with no rhythm line keeps its bars of eight eighths (A2 applies to timed blocks alone): `test_a_block_with_no_inner_bar_is_cut_into_bars_of_eight_beats` stays as is.
2. A sung line that ends in a colon ("And she said:") or a quoted line is no section (A9): the "quoted lyric line" test, plus a sung line over 40 characters.
3. A `pm` line made of other words ("pm the next day") is no palm-mute line (A10): only `^\s*(pm|PM)[-.\s|]*$`-shaped runs count.
4. A song document from an older caracole whose match candidates are `"[]"`, a raw `"{}"` or null still syncs (B1): the existing take.jsonl cases stay taken.
5. Stopping `caracole serve` by Ctrl-C or SIGTERM still stops it gracefully and its children with it (B6): the runner test and the existing serve stop tests.

---

### Task 1: textab.js, long space runs and a dotted 32nd rest (B8, B12)

**Files:** Modify `src/caracole/web/textab.js` (`staffLine`, `barText`); Test `tests/test_web_textab.py`.

- [ ] **Step 1: Failing tests** `test_a_line_of_twenty_thousand_spaces_converts_at_once` (convert `"e|--3--|" + " " * 20000 + "x2\n" + ...` and a bare 20,000-space line; time the call in the page with `performance.now()`, assert < 100 ms) and `test_a_dotted_32nd_rest_fills_its_bar` (`"  E Q T.\n" + block("0---1------")`: every bar `fits`).
- [ ] **Step 2: Run** `nix develop -c pytest -q -n 0 tests/test_web_textab.py -k "spaces or dotted_32nd"` → FAIL (time over, a bar not fitting).
- [ ] **Step 3: Implement**: in `staffLine`, cut a line at 4,000 characters and collapse every run of spaces past the staff's last `|`/body to one before `TRAILING`/`REPEAT` (they only read the tail); in `barText`, a dotted rest of 32 writes `:64 r` (any dotted rest writes its half as the next duration, 64 the floor).
- [ ] **Step 4: Run** the same → PASS; then the whole file.
- [ ] **Step 5: Commit** `fix(textab): long space runs and a dotted 32nd rest`.

### Task 2: textab.js, lengths in 192nds, a timed block with no inner bar is one bar, letters in order (A2, A3)

**Files:** Modify `src/caracole/web/textab.js` (`lengthOf`, `signature`, `fitted`, `timeBeats(rhythm, beats, barLines)`, the cut in `convert`); Test `tests/test_web_textab.py`.

**Produces:** `lengthOf(item)` in 192nds (`192 / dur × 1.5 if dotted × 2/3 if tu`, a grace 0); `signature(length)` over 192nds; `timeBeats(rhythm, beats, barLines)`.

- [ ] **Step 1: Failing tests** `test_a_timed_block_with_no_inner_bar_line_is_one_bar` (11 `E` letters over 11 frets, no inner `|`: one bar, `ts == [[11, 8]]`) and `test_letters_one_column_after_their_frets_are_paired_in_order` (`"  Q Q Q Q\n"` shifted one column right of `block("0-1-2-3--")`'s frets: bars `["0.1:4 1.1:4 2.1:4 3.1:4"]`, no `r`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**: lengths in 192nds; with a rhythm line and no inner bar the block is one bar (then `fitted`'s 32-numerator cap); in `timeBeats`, per bar (by `barLines`), when the bar's letters and its beats are as many and each pair is within ±2 columns, pair them in order; else the greedy match as now.
- [ ] **Step 4: Run** the file → PASS (the untimed bars-of-eight tests unchanged).
- [ ] **Step 5: Commit** `feat(textab): a timed block with no inner bar is one bar, letters paired in order`.

### Task 3: textab.js, triplet brackets (A1)

**Files:** Modify `src/caracole/web/textab.js` (the rhythm line read in `convert`, `beatText`, `barText`); Test `tests/test_web_textab.py`.

- [ ] **Step 1: Failing test** `test_a_triplet_bracket_makes_its_letters_a_triplet`: `"  E  E  E  Q\n  |--3--|\n" + block("0--1--2--3--")` → tex holds `{tu 3}` on the three eighths, alphaTab's bar `fits`, `ts == [[4, 4]]`... (3 triplet eighths = one quarter + Q = 2/4: assert the signature alphaTab reads is `[2, 4]` and `fits`); and `test_a_bar_with_half_a_triplet_drops_it` (the bracket over two letters of three: no `tu` in the tex, every bar fits).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**: spans of `/\|-*3-*\|/` on the bracket lines between the rhythm line and the block, and on the line directly above the rhythm line; a letter whose column is within a span's columns (± its edges) is `tu`; a beat or rest taking it writes `tu 3`; a bar whose length in 192nds makes no signature drops its `tu`s and is measured again.
- [ ] **Step 4: Run** the file → PASS.
- [ ] **Step 5: Commit** `feat(textab): triplet brackets`.

### Task 4: textab.js, grace notes (A4)

**Files:** Modify `src/caracole/web/textab.js` (`eventsOf`, `beatsOf`, `timeBeats`, `beatText`, `barText`); Test `tests/test_web_textab.py` (and `test_a_letter_over_no_fret_is_a_rest_and_a_double_bar_is_one`, whose `0g3` now reads a grace).

- [ ] **Step 1: Failing test** `test_a_grace_note_takes_no_letter_and_no_length`: `"  Q\n" + block("--2g4--")` → tex contains `2.1{gr} :4 4.1`, alphaTab bar fits; and `g` not followed by a digit (`--2g--`) is passed over (one note).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**: `N g M`: N marked `grace`, a beat of its own never merged into a chord, length 0, no letter, written with the bar's current duration and `{gr}` (check the exact text alphaTab 1.8.4 takes in node).
- [ ] **Step 4: Run** the file → PASS; update gt-rest's expectation (its grace now `{gr}`) with a ruling.
- [ ] **Step 5: Commit** `feat(textab): grace notes`.

### Task 5: textab.js, repeat dots and tempo (A5, A6)

**Files:** Modify `src/caracole/web/textab.js`; Test `tests/test_web_textab.py`.

- [ ] **Step 1: Failing tests** `test_repeat_dots_open_and_close_their_bars` (`block("*--1--|--2--*")` with `||` ends: `repeat_start == [0]`, `repeat_count == {"1": 2}`; a `*` mid-bar passed over), `test_a_tempo_line_before_the_first_block_is_the_tempo` (`"BPM- 127\n" + block(...)` → tempo 127; `"play it at a slow tempo 60 or so\n"` prose → 90; 301 → 90).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**: per block, a `*` at a staff body's first column or right after a `|` opens the bar it begins (`\ro`), right before a `|` or at the body's end closes it (`\rc 2`), a block with no inner bars its first/last bar; a block's trailing repeat (`x3`) wins. Tempo: the first line before any block matching `/^\s*(tempo|bpm)\s*[:=-]?\s*(\d{2,3})\b/i`, 30–300, else 90.
- [ ] **Step 4: Run** the file → PASS.
- [ ] **Step 5: Commit** `feat(textab): repeat dots and the tab's tempo`.

### Task 6: textab.js, bends with a target, one-ended slides, ghost notes and palm mute (A7, A8, A10)

**Files:** Modify `src/caracole/web/textab.js` (`eventsOf`, `MARKS`, the block read); Test `tests/test_web_textab.py`.

- [ ] **Step 1: Failing tests** `test_a_bend_with_its_target_is_one_note` (`block("-17b19r17-14-")` → two notes, the first `b (0 4 0)`-bent; `7b9` → `b (0 4)`; `7b12` stays two notes), `test_a_slide_with_one_end_slides_out_or_in` (`--3/--1--` → `3.1{sou}`; `--3\\--` → `{sod}`; `--/5--` → `{sib}`; `--\\5--` → `{sia}`; `3/5` stays `sl`), `test_ghost_notes_and_palm_mute` (`(7)` → `7.1{g}`; a `pm....` line under the block spanning three of five notes → three `pm`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**: after `b`, digits M with N < M ≤ N+3 are the target (`b (0 2(M−N))`), then `r` and digits N again release (`b (0 n 0)`), no new notes; a slide mark with no digit after is `sou`/`sod`; a slide mark before a fret with no fret before it on the line is `sib`/`sia`; `(N)` a ghost `g`; a line directly above or below the block matching `^\s*(pm|PM)[-.\s|]*$`-shaped spans gives `pm` to notes in its columns.
- [ ] **Step 4: Run** the file → PASS.
- [ ] **Step 5: Commit** `feat(textab): bend targets, one-ended slides, ghost notes and palm mute`.

### Task 7: textab.js, plain labels as sections (A9)

**Files:** Modify `src/caracole/web/textab.js` (`convert`'s section read); Test `tests/test_web_textab.py`.

- [ ] **Step 1: Failing tests** `test_a_plain_label_above_a_block_names_it` (`"Guitar 2:\n" + block` → section "Guitar 2"; `"(Chorus)\n\n"` → "Chorus"; `"Riff 1 x2\n"` → section "Riff 1" and repeat 2), `test_a_quoted_or_sung_line_is_no_label` (`'"Oh my love:"\n'`, a 41+ character `Name:` line → no section).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**: within 2 lines above a block, `(Name)` alone, `Name:` alone or `(Guitar|Part|Riff) N( xK)?`, ≤ 40 characters, no quote, names it as `[name]` does; a trailing `xK` its repeat when it has none.
- [ ] **Step 4: Run** the file → PASS.
- [ ] **Step 5: Commit** `feat(textab): plain labels as sections`.

### Task 8: textab's rules written down, fixtures README, corpus numbers

**Files:** Modify `src/caracole/web/textab.js` (header comment), `src/caracole/web/AGENTS.md`, `tests/fixtures/textab/README.md` (any fixture added), `tests/conformance/vectors/web/guitar.jsonl` (regenerated).

- [ ] **Step 1:** Header comment describes every rule of Tasks 1–7.
- [ ] **Step 2:** Run the corpus harness (rv/run.js, rv/dur.js): Expected 0 over, 0 under; record before/after in the ledger.
- [ ] **Step 3:** `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py` then the guitar tests → PASS.
- [ ] **Step 4: Commit** `docs(textab): the converter's rules, and the corpus regenerated`.

### Task 9: a taken song can't break the page build (B1, B4, B10)

**Files:** Modify `src/caracole/peer_sync.py` (`_check_storable`, `_names_of`, `apply_units`), `android/core/.../sync/internal/take/SongTake.kt` (`checkJsonCells`, `names`, a new `checkShapes`), `tests/test_conformance_sync.py` (new `TAKES` cases), `android/core/src/testFixtures/.../replays/SyncReplay.kt` (left words compared for `its entry can't be read (TypeError: ` and `its album, duration or variant`, `its names can't be read`); Test `tests/test_peer_sync.py` (or the existing take tests' file).

**Produces:** refusal words (both sides, exact): `"a version's raw record that isn't a JSON object"`, `"a version's rating that isn't a number"` (also `votes`, `coverage`), `"its match candidates that aren't a list of objects"`, `"a version's tab_id that isn't text"` — each as `its entry can't be read (TypeError: …)`; `"its names can't be read"` for a member beyond artist, title, artists, album, duration_ms, variant; `"its album, duration or variant can't be read"` for a duration SQLite can't hold.

- [ ] **Step 1: Failing tests** `test_a_taken_song_whose_shapes_the_library_cant_read_is_left_and_pages_still_build` (parametrized: raw `"5"`, `"null"`, `"[]"`; rating/votes/coverage `"x"`; candidates `'{"a":1}'`, `"[1,2]"`; tab_id `1.5`; names member `"zzz"`; duration `2**70`): `apply_units` leaves it with the words above, the next unit is taken, `todo.write_pages` runs.
- [ ] **Step 2: Run** → FAIL (taken, or OverflowError raised).
- [ ] **Step 3: Implement** the checks; `apply_units` also catches `ArithmeticError` per unit; the same checks in SongTake in the same words; take.jsonl cases `raw_not_an_object`, `rating_as_text`, `candidates_not_objects`, `tab_id_a_number`, `names_beyond`, `duration_past_64_bits`.
- [ ] **Step 4: Run** the Python test, regenerate the sync corpus, run `nix develop ./android -c gradle -p android :core:test --tests '*Sync*'` → PASS.
- [ ] **Step 5: Commit** `fix(sync): a song whose shapes the library can't read is left, on both sides`.

### Task 10: a songbook unit or carried kv can't reach another's (B2, B3)

**Files:** Modify `src/caracole/peer_sync.py` (`_apply`'s songbook, `_check_storable`'s kv), `Take.kt` (`takeSongbook`), `SongTake.kt` (`write`'s kv); take.jsonl cases; tests.

**Produces:** words `"its name, 'Campfire', is another songbook's"` (UnitError) and `its entry can't be read (TypeError: a record of its kept versions, 'sheet_versions:yours:|7', that isn't its own)`.

- [ ] **Step 1: Failing tests** `test_a_songbook_unit_whose_name_keys_elsewhere_is_left` (unit `songbook/other book`, doc name "Campfire": left, Campfire unchanged), `test_carried_kv_under_another_songs_id_is_left` (`sheet_versions:yours:|7`: left; `|` and `|:101` taken).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** both sides; take.jsonl cases `songbook_named_elsewhere`, `kv_of_another_song`; the replay compares `its name, ` words too.
- [ ] **Step 4: Run** Python + corpus + `:core:test` → PASS.
- [ ] **Step 5: Commit** `fix(sync): a songbook or a kept-versions record taken only under its own key`.

### Task 11: a malformed index export's META is refused (B9)

**Files:** Modify `src/caracole/index_transfer.py` (`_merged_sites`), `src/caracole/peer_file.py` (`read_file`'s index export), `android/core/.../index/IndexTransfer.kt` (`listed`); Test `tests/test_index_transfer.py`, `tests/test_web_peer.py`, Kotlin `IndexTransferTest`.

**Produces:** words `"{path}'s sites aren't a list of names: it is no index export of caracole's"` (TransferError) both sides.

- [ ] **Step 1: Failing tests** `test_meta_sites_that_arent_a_list_of_names_are_refused` (`5`, `null`, `[["ug"]]`: `check_pages` and `merge` raise TransferError), `test_a_posted_index_with_bad_sites_is_refused_and_unstaged` (`POST /peer/index`: 400, no staged file left), Kotlin the merge throws TransferError.
- [ ] **Step 2–4:** Run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** `fix(index): META sites that aren't a list of names refused, never a 500`.

### Task 12: two GET paths answer 404, never 500 (B11)

**Files:** Modify `src/caracole/web/files.py` (`read_library_file`, `read_written_page`: fstat the descriptor, close it, NotServed for a non-regular file), `src/caracole/web/app.py` (`harmonica_page_number`: at most 9 digits); Test `tests/test_web_files.py`/`tests/test_web_app.py`; Kotlin `LibraryFilesTest` checks the phone's two.

- [ ] **Step 1: Failing tests** `test_a_folder_named_like_a_served_file_is_404` (`/Artist/Song.txt/`, no descriptor left open: count `/proc/self/fd`), `test_a_harmonica_page_of_thousands_of_digits_is_404`.
- [ ] **Step 2–4:** Run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** `fix(web): a folder named like a file, and a huge harmonica page number, are 404`.

### Task 13: stopping serve by SIGTERM leaves no yt-dlp or demucs behind (B6)

**Files:** Modify `src/caracole/cli.py` (`main`: SIGTERM raises KeyboardInterrupt in the main thread, so each command's cleanup runs); Test `tests/test_web_jobs.py` (or a new test in tests/test_cli.py).

- [ ] **Step 1: Failing test** `test_a_commands_own_session_child_goes_when_the_runner_terminates_it`: `CaracoleRunner(python=shim)`, the shim running `caracole.cli.main` with a test command that starts `sleep 300` in its own session and kills its group on `BaseException` (as youtube.py's `_stop`); after `runner.terminate()` the sleep's pid is gone within 10 s.
- [ ] **Step 2–4:** Run → FAIL (the sleep survives), implement, run → PASS; the serve stop tests still pass.
- [ ] **Step 5: Commit** `fix(cli): SIGTERM stops a command as Ctrl-C does, its children with it`.

### Task 14: pull-to-sync leaves a songbook grip's drag alone; the spinner stays with a running sync (B5, B7)

**Files:** Modify `android/app/.../PullToSync.kt` (`mayPull`: the fragment's `tab` absent or `library`; `pullableAt`: false under an element, or its ancestor, whose computed `touch-action` is `none`), `Syncs.kt` (the `job == null` branch restores the status before it), `MainActivity.kt` (docs); Test `PullToSyncTest`, `SyncsTest`, `PullToSyncDeviceTest`.

- [ ] **Step 1: Failing tests** `PullToSyncTest`: `$origin/#tab=songbooks` never pulls, `#tab=library` does, `pullableAt`'s script reads `touchAction`; `SyncsTest`: a second run that finds a sync queued leaves `Running` as it was; `PullToSyncDeviceTest`: a pull on `#tab=songbooks`, and from a `touch-action: none` box at the library's top, queues no sync.
- [ ] **Step 2–4:** Run → FAIL, implement, run → PASS (`nix develop ./android -c gradle -p android :app:testDebugUnitTest --tests '*PullToSync*' --tests '*SyncsTest*'`).
- [ ] **Step 5: Commit** `fix(android): a pull leaves a songbook grip's drag alone, and the spinner a running sync`.

### Task 15: gates

- [ ] `nix develop -c pytest -q` → all pass.
- [ ] `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, then `git status tests/conformance` clean after commit.
- [ ] `nix develop ./android -c gradle -p android test` → BUILD SUCCESSFUL.
- [ ] `android/scripts/device-test.sh PullToSyncDeviceTest=DIR` and `GuitarPageTest` → OK.
- [ ] `android/scripts/stop-all.sh --gradle`.
