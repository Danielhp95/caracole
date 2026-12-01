# Text guitar tabs played in alphaTab

The owner's ask of 2026-11-30 (item 4 of four): a guitar tab opens as a bare text file; make it do more than a
prettier view. Of four options shown (on the neck, playback, riffs in the sheet, a practice tracker) the owner chose
playback with alphaTab, then converting in the browser (approach A of three). Reviewed the same day against the code
and the library's 66 real text tabs; this version takes that review in.

## Why

To hear a text tab, slowed down, a section looped, with a cursor following the notes: what the Guitar Pro page
already gives a `.gp` file. Rhythm matters little to the owner: "If it's parsable, fine, otherwise, don't add too much
complexity for this."

## The owner's decisions (binding)

- Playback in the existing Guitar Pro page, alphaTab 1.8.4.
- The converter runs in the browser: one script for the computer and the phone, nothing stored in the library.
- Rhythm: a gametabs.net rhythm line where a block has one; else even eighths. No guess from spacing, no tempo from
  the song.

## What changes

### The converter, `src/caracole/web/textab.js` (new; plain JS, no dependency, `window.caracoleTextab`)

`convert(text) -> { tex, beats, blocks, timed, skipped }`: a text tab to alphaTex.

- **Staff lines.** A candidate line is, after an optional string name (`[A-Ga-g][#b]?`, or a string number `1`–`8`
  followed by a space or `|`) and an optional opening `|`, `||` or `:`, a body made only of the tab alphabet: `-`,
  digits, `|`, `x X`, `h p b r s / \ ~ ( ) < > . * L g t`, spaces. It must contain at least one `-` and at least one
  digit or `-` run of 4, and no run of 3+ letters other than those marks. A **block** is 4 to 8 consecutive candidate
  lines of similar length (within 25%); blocks of fewer lines or more are left out. Dense lines with no `---`
  (`A|33333-66666-…`) count, since the test is the alphabet and the neighbours, not a dash count. (Review of
  2026-11-30:) `v` is vibrato too. A staff-like line it can't read (a name or number, `|`, a dash) on top of a group
  or between two of its lines leaves that block out rather than shift the strings below it. Lines that begin `1`, `2`,
  `3`… in order with no separator are read with the numbers as labels.
- **Where a line ends.** Its body stops at its last `|`; anything after it (`| x2`, `|  [x2]`) is never read as notes.
  `xN` / `[xN]` after the last bar is a repeat count of that block (`\ro` … `\rc N`). A line with no closing bar
  loses a trailing repeat written after a space (` x2`, ` [x2]`, ` x 4`, ` (x4)`), a repeat count where it reads as
  one.
- **Strings.** By position, the block's top line string 1. Tuning: the first block's names, when there are as many as
  lines and all read as notes, mapped to octaves by standard 6-string ranges (string 1 near E4 down to string 6 near
  E2: each name takes the octave that puts it closest to standard's pitch for that string; `e B G D A D` is drop D);
  else standard (E4 B3 G3 D3 A2 E2) for 6 lines, its top N for fewer, and for 7–8 lines B1/F#1 added below. One tuning
  for the whole tab (alphaTab has one a track): (the controller's ruling of 2026-11-30, replacing "the first block's
  wins") its most common block size (ties: the larger), named by the first block of that size; a block of fewer lines
  is read by position, one of more lines, or whose names aren't the tuning's in order, is left out (skipped).
- **Frets.** A run of digits: a `0` never starts a pair; a pair `10`–`24` is one fret only where the run is exactly
  two digits long; a run of three or more is single-digit frets in a row (`111110` is six notes). `x`/`X` is a muted
  note.
- **Beats.** Each fret spans the columns of its digits; frets on different strings whose spans overlap are one beat
  (a chord), so a right-aligned `10` under a `9` is one chord.
- **Marks after a fret:** `h`/`p` hammer-on/pull-off; `/`, `\`, `s` slide; `b` bend (a whole tone); `~` vibrato;
  anything else passed over. `L` in the staff extends the previous note on that string (a tie), never a new note.
- **Bars.** Bar lines inside the staff are bars; a block's end is a bar too. A block with no inner bar line is cut
  into bars of eight beats. Each bar's time signature is its notes' length (`\ts`, the first of x/4, x/8 … x/64 that
  holds it whole, written where it changes), so no bar plays longer or shorter than its notes; a bar past alphaTab's
  numerator of 32 is cut where it would be.
- **Rhythm.** A rhythm line is a line of only `W H Q E S T`, `.` and spaces right above a block (lines between it and
  the block of only `|`, digits, `-` and spaces, such as triplet brackets, may sit between and are ignored). Each
  letter is read at its beat's column or up to two columns before it; a letter over no fret is a rest (`r`). A block
  without one: every beat an eighth.
- **Sections.** A line `[name]` (≤ 40 characters) before a block becomes `\section "name"`, the name stripped of
  `"`, `\` and control characters; a block left out first takes the name with it.
- **Header.** `\title` from the page (the song's title, escaped likewise), `\tempo 90`, one track "Guitar", `\staff
  {tabs}`. Several guitars written one after another ("Guitar 1", "Guitar 2") become one track, in order: accepted.
- **Out:** `beats` notes read, `blocks` read, `timed` blocks that had a rhythm line, `skipped` candidate groups left
  out. `beats === 0` is "nothing readable".

### The Guitar Pro page (`web/guitar_page.py`, `web/guitar.js`)

- `build_page(..., kind="gp" | "text")`. The file's bytes stay in today's base64 `#gp` block; a `data-kind="text"`
  attribute marks a text tab. textab.js is inlined before guitar.js, both in the policy by their hashes (`policy` then
  has two script hashes besides the bundle's); a text tab's page carries the same scripts as a Guitar Pro file's.
- guitar.js, for a text tab: decode the bytes as UTF-8 (`TextDecoder`, invalid bytes replaced), `convert`, then hand
  the tex's UTF-8 bytes to the same `ScoreLoader.loadScoreFromBytes` it uses today (else alphaTab's `AlphaTexImporter`,
  whichever 1.8.4 takes: the builder checks), so the tracks, mute, tempo and Tab/Score code is untouched.
- Under the score, always for a text tab, a folded `<details>` "The tab as written" with the text in a `<pre>`
  (built with `textContent`): it carries what the converter leaves out (lyrics, chord lines, notes) and is the
  fallback. With `beats === 0`: no score, the status "No tab in this file the player can read: it is below, as
  written.", the `<details>` open. With no block timed: a line under the bar, "Even eighths: this tab gives no rhythm."
  (some timed: "Even eighths where this tab gives no rhythm."). With parts left out (`skipped`): a line under it, "N
  parts of the tab are left out: they are below, as written." ("1 part … it is below"), the `<details>` open.
- Words for a text tab (byte for byte in the vectors): label "Guitar tab" (`tab.txt`) or "Game music tab N"
  (`gametab-N.txt`); the Download link's word "Text" (a `.txt` is served inline, so the link opens the text);
  guitar.js's failure "Couldn't read this tab: it is below, as written."; the `<noscript>` line "Turn on JavaScript to
  hear the tab, or open it as text." Guitar Pro files keep every word they have.

### The route (`web/guitar_routes.py`, `GET /guitar?file=`)

- A new lookup, `inbox.text_tab_files(conn, path=)` (beside `guitar_files`): files whose name is `tab.txt` on a
  version of kind `"tabs"` (ug/fetch.py `TAB_KINDS`) or `gametab-N.txt` on a version of kind `inbox.GAMETAB_KIND`
  (`"gametab"`). `/guitar` tries `guitar_files` first, then this.
- Same checks (one `file` field, length, control characters, `read_library_file` with no link followed, the sandbox),
  but a text tab's cap is 512 KiB (`MAX_TEXT`; the largest real one is 51 KB).
- Words: `NOT_KEPT` becomes "Not a tab file" / "Not a Guitar Pro file or a guitar tab in the book." (both kinds share
  it); a text tab gone from the library: "That tab is gone from the book. Tonight's run fetches it again."
- Without alphaTab, a text tab's `/guitar` answers 303 to the text file itself (never the 503 page), so no link gets
  worse than today. A Guitar Pro file keeps its 503.
- The docstring says all of it.

### The card and the viewer (no data changes)

- card.js: the Guitar tab and Game music tab tiles open `guitar?file=<the file's path>` when the card's `o.guitar`
  (served with alphaTab) is true, else the text as now; the text stays a download in the tile's drawer. Built from the
  file's existing href; `library_page.py`'s data, `Cards.kt` and the cards vectors are unchanged.
- kinds.js: a `tab` or `gametab` item links to `/guitar?file=…` when served (as it does for a Guitar Pro item whose
  `browser` is true), else its file. Without alphaTab the route's 303 sends it to the text. `render.py`'s kinds data
  and the phone's are unchanged; kinds.js being in `page.BUILD_FILES`, every viewer page is made again on both sides:
  expected.

### The phone

- `android/server/build.gradle.kts`: `textab.js` added to the copied web assets beside `guitar.js`, `guitar.css`.
- `:core`: `GuitarFiles`' companion lookup of text tabs (`TextTabFiles.of`, the same rule as `text_tab_files`).
- `GuitarRoutes.kt`: the same lookup order, cap, words and the no-alphaTab 303; the mirrored 303 for a file only the
  mirror has stays as it is.
- `GuitarPage.kt`: `kind`, `data-kind`, the second script hash, the text tab's words.
- Corpus: `vectors/web/guitar.jsonl` regenerated (a text tab's page whole, its refusals, the 303s);
  `GuitarPageTest` on the device opens a text tab and plays it.
- The converter itself runs in the browser alone (the WebView on the phone): no Kotlin port, no vectors of its own.

### Tests and docs

- `tests/fixtures/textab/`: trimmed real tabs (UG with and without inner bars, a dense line, a trailing `x2`, a
  digit run, a right-aligned `10`, drop D, a gametabs.net tab with a rhythm line, a rest, an `L` tie, unnamed lines
  after the first system, a file with nothing readable).
- `@in_chromium` tests of the converter (each fixture's alphaTex and counts) and of the page (a text tab loads, plays,
  shows the as-written `<details>`; nothing readable; even eighths line), `test_web_guitar.py` for the route (lookup,
  cap, words, 303 without alphaTab), the card and kinds.js links (`test_library_plays`/`test_library_card`,
  `test_viewer_versions`/`test_render_kinds`).
- textab.js reaches the wheel (the package check compares src/ file for file).
- Docs: the route docstring, `docs/usage.md` and `docs/sheets.md` where tabs are described, `src/caracole/web/AGENTS.md`
  (the Guitar Pro page), `android/AGENTS.md` (Guitar Pro on the phone), `src/caracole/library_assets/AGENTS.md` (the
  tiles), `src/caracole/viewer/AGENTS.md` (kinds.js).

## Goals, non-goals

- Goal: every text tab caracole keeps opens in the player when served, plays, loops and slows like a Guitar Pro file,
  and shows the tab as written beneath.
- Non-goals: rhythm guessed from spacing; tempo from the song; separate tracks for several guitars; editing a tab; the
  page opened as a file (no server: the text, as today); the "on the neck" view.
- Anti-goal: a tab read wrong silently. What the converter can't read is left out, never invented, and the text as
  written is always one tap away.

## Approaches considered

- **A, chosen**: convert in the browser, one script for computer and phone, nothing stored.
- B: convert at render into a file beside the tab: a Kotlin port and its vectors for the phone's own pages.
- C: convert to a Guitar Pro or MusicXML file: a second copy of each tab, harder to write.

## Evidence

A throwaway spike over the library's 66 text tabs (2026-11-30): 59 loaded in alphaTab 1.8.4 (13,239 notes), Open
Arms drawn right string by string. The review then found the spike's rules would drop most gametabs.net content and
misread digit runs and trailing `x2`: the rules above are the fixed ones.

## Left to the builder

The exact regexes; how alphaTab 1.8.4 takes alphaTex bytes; the fixtures' trimming; CSS for the `<details>`.
