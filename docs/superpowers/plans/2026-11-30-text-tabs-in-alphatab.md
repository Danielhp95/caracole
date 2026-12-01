# Text Guitar Tabs Played in alphaTab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A text guitar tab caracole keeps (`tab.txt`, `gametab-N.txt`) opens in the existing Guitar Pro page, converted to alphaTex in the browser and drawn and played by alphaTab 1.8.4, on the computer and on the Android phone, with the tab as written beneath.

**Architecture:** One new plain-JS converter, `src/caracole/web/textab.js` (`window.caracoleTextab.convert`), inlined in the Guitar Pro page before guitar.js; guitar.js converts a text tab's bytes and hands the alphaTex's UTF-8 bytes to the `ScoreLoader.loadScoreFromBytes` call it already makes. `/guitar?file=` learns a second lookup (`inbox.text_tab_files`); card.js and kinds.js build `/guitar?file=` links for text tabs from data they already have. The phone copies textab.js as an asset and ports only the lookup, the route and the page's markup (no Kotlin converter).

**Tech Stack:** Python 3.14 (caracole serve), plain browser JS, alphaTab 1.8.4, pytest + Chromium (`helpers.browser`), Kotlin (`:core`, `:server`, `:app`), the conformance corpus.

**Spec:** `docs/superpowers/specs/2026-11-30-text-tabs-in-alphatab-design.md` (binding; read it first, the owner's decisions in it are not reopened here).

**Branch:** `feat/text-tabs-alphatab`, off `main`. One agent, inline, tasks in order.

## Global Constraints

- **Fixtures are synthetic (ruling of 2026-11-30, overriding this plan's Task 1 wherever it says otherwise).** The
  repository is public, and tests/helpers/guitar.py's rule stands: no real song's tab is a fixture. Each fixture
  under tests/fixtures/textab/ is a made-up tab (invented notes, or a public-domain tune such as Greensleeves) that
  reproduces the *shape* the plan names from the real file (its line layout, labels, marks, rhythm line, trailing
  `x2`, digit runs, right-aligned `10`, unnamed lines, `L` ties, rests), never its notes or words. The README lists
  each fixture's shape and which real file showed it (by name only, no content). Keep tests/helpers/guitar.py's
  sentence as it is. Re-derive the per-bar expectations from the synthetic fixtures.

- alphaTab stays 1.8.4; no new dependency anywhere (Python, JS, Gradle, Nix).
- The converter runs in the browser alone: nothing stored in the library, no Kotlin port, no vectors of its own.
- Rhythm: a gametabs.net rhythm line where a block has one; else even eighths. No guess from spacing, no tempo from the song (`\tempo 90` always).
- Anti-goal: a tab read wrong silently. What the converter can't read is left out, never invented.
- The page's scripts build every element with `createElement` and `textContent`, never `innerHTML`; the page loads nothing but alphaTab's bundle; no page binds a key on the document.
- Words, byte for byte (they are in the vectors): label "Guitar tab" (`tab.txt`) or "Game music tab N" (`gametab-N.txt`); the Download link's word "Text"; "Not a tab file" / "Not a Guitar Pro file or a guitar tab in the book."; "That tab is gone from the book. Tonight's run fetches it again."; "No tab in this file the player can read: it is below, as written."; "Even eighths: this tab gives no rhythm."; "Couldn't read this tab: it is below, as written."; "Turn on JavaScript to hear the tab, or open it as text."; the `<details>` summary "The tab as written". Guitar Pro files keep every word they have.
- A text tab's cap is 512 KiB (`MAX_TEXT = 512 * 1024`).
- `library_page.py`'s data, `render.py`'s kinds data, `Cards.kt` and the phone's kinds data do not change.
- Never a live request in a test; a Kotlin test never reaches the network.
- No Claude/AI attribution in commits, code or docs. Conventional commits scoped by area.
- One heavy job at a time on the machine (a pytest run, a Gradle run, an emulator): never two at once. Always through `nix develop`. After any emulator or Gradle use: `android/scripts/stop-all.sh`.
- The corpus is never edited by hand: regenerate with `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`. Between Task 3 and Task 6 the Kotlin side is behind the regenerated `guitar.jsonl`; that is expected on this branch, and `gradle test` passes again at Task 6, before anything merges.

## Decisions the design left to the builder (made here)

1. **The alphaTab call.** Checked in Node against `alphaTab.min.js` 1.8.4: `alphaTab.importer.ScoreLoader.loadScoreFromBytes(new TextEncoder().encode(tex), settings)` returns the Score of alphaTex bytes without rendering (it detects alphaTex itself; `ScoreLoader.loadAlphaTex(tex, settings)` and `AlphaTexImporter.initFromString` + `readScore()` give the same Score). guitar.js uses `loadScoreFromBytes`, the call it already has. Text with no alphaTex in it throws ("No alphaTex data found").
2. **Signature:** `convert(text, title = "")`; the design's `\title` "from the page" is guitar.js passing the page's `<h1>` text.
3. **`beats`** counts notes read (a chord of three is 3; ties and rests are none), as the design's "`beats` notes read".
4. **alphaTex written** (all verified to load in 1.8.4): one bar a line; a bar is `[\section "name" ][\ro ][\rc N ]` then its beats, then ` |`; `:D` (1, 2, 4, 8, 16, 32 for W H Q E S T) at the bar's start and again whenever the duration changes; a note `fret.string`, a muted note `x.string`, a tie `-.string`, a chord `(a.s b.s)` with its notes by string, a rest `r`; a dotted beat `{d}` after it; note marks right after the note: `{h}` (h, p), `{sl}` (`/`, `\`, `s`), `{b (0 4)}` (b), `{v}` (`~`). `\ro` on a repeated block's first bar, `\rc N` on its last (one bar: both). With `beats === 0`, `tex` is `""`.
5. **A beat's column** is the last column of its span (frets are right-aligned under their letter): a rhythm letter is its beat's when the letter's column is the beat's column or up to two before it; a letter claims one beat, the nearest; a letter that claims none is a rest, placed by its column, in the bar whose columns hold it.
6. **A beat with no letter in a timed block** is an eighth (the untimed default), e.g. the grace `2` of `2g4`.
7. **Bar lines:** adjacent `|` are one bar line; a bar with no beat and no rest is not written.
8. **A staff line with no bar after its opening one** is read to its end (trailing spaces off); "stops at its last `|`" applies to a `|` that follows body content.
9. **A tie (`L`) with no earlier note on its string in the tab** is left out.
10. **The page:** `data-kind="text"` is on the `#gp` block of a text tab alone (a Guitar Pro page's `#gp` tag is unchanged); order `#gp`, the bundle's `<script src>`, `<script>` textab.js, `<script>` guitar.js; a text tab's "Text" link has no `download` attribute (the `.txt` is served inline). The `<details>` and the even-eighths line are made by guitar.js, not by the server.
11. **Too large:** a text tab past `MAX_TEXT` is the existing 413, same words.
12. **Without alphaTab:** a path `text_tab_files` finds is `303` to `"/" + quote(path)`; every other path keeps today's 503.
13. **kinds.js** adds no "in the browser" note to a text tab's row: it can't know whether the server has alphaTab.
14. **Fixtures** are trimmed excerpts of the owner's own library (the task's brief allows it); `tests/helpers/guitar.py`'s docstring sentence "No real song's tab is a fixture here" is amended in Task 1 to say Guitar Pro files, with `tests/fixtures/textab/README.md` naming each excerpt's source.

## Review Focus

1. **A staff line with no closing bar** (a UG tab's wrapped line, `e|---3---0---`): expected, its notes are read to the line's end, not dropped by "stops at its last `|`". Test in Task 1 (`test_a_line_with_no_closing_bar_is_read_to_its_end`).
2. **Prose and chord lines that look like staff lines** (`D - G - A - D`, `--- Chorus ---`, `e|B|G|D|A|E` legends, a line of dashes used as a rule): expected, never notes; they are no block or are counted in `skipped`. Test in Task 1 (`test_prose_and_rules_are_never_notes`).
3. **A tab not in UTF-8 or with CRLF/tabs** (a Latin-1 `é` in a lyric line, `\r\n` ends, a tab character inside a staff line): expected, the page still converts (invalid bytes replaced, `\r` dropped, a staff line with a tab character is no candidate) and the as-written text shows what the file holds. Tests in Task 1 (`test_crlf_and_stray_bytes_change_nothing`) and Task 4 (the page test's Latin-1 byte).
4. **Markup in a tab or a title** (`</script>`, `<b>`, `"` and `\` in a `[section]` or the song's title): expected, shown as text in the `<pre>`, stripped from `\section`/`\title`, never run and never breaking the alphaTex. Tests in Task 2 (`test_names_are_stripped_of_quotes_backslashes_and_controls`) and Task 4.
5. **A tab alphaTab refuses though the converter read notes** (a fret past the neck, a bar alphaTab rejects): expected, the status "Couldn't read this tab: it is below, as written.", the `<details>` open, Play disabled, no half-drawn score. Test in Task 4 (`test_a_tab_alphatab_refuses_says_so_and_shows_it_as_written`).

One real-world misfit is **not** fixed here and is for the owner: in `Undertale/His Theme/gametab-1.txt` line 21, a rhythm letter sits one column *after* its fret (col 43 over a fret at col 42). By the design's rule that fret is an eighth and the letter a rest. The fixture stops before that bar. Do not widen the rule without the owner.

## File Structure

- Create `src/caracole/web/textab.js`: the converter, nothing else (no DOM, no alphaTab).
- Create `tests/fixtures/textab/*.txt` + `README.md`, `tests/helpers/textab.py`, `tests/test_web_textab.py`.
- Modify `src/caracole/inbox.py` (lookup), `src/caracole/web/guitar_routes.py`, `guitar_page.py`, `guitar.js`, `guitar.css`.
- Modify `src/caracole/library_assets/card.js`, `src/caracole/viewer/kinds.js`.
- Modify `tests/helpers/guitar.py`, `tests/test_web_guitar.py`, `tests/test_web_guitar_browser.py`, `tests/test_library_plays.py`, `tests/test_library_card.py`, `tests/test_viewer_versions.py`, `tests/test_conformance_guitar.py`.
- Phone: `android/server/build.gradle.kts`; create `android/core/src/main/kotlin/io/github/danielhp95/caracole/core/inbox/TextTabFiles.kt` and its test; modify `server/guitar/GuitarPage.kt`, `server/routes/GuitarRoutes.kt`, `server/testing/replays/GuitarReplay.kt`, `server/src/test/.../guitar/GuitarPageTest.kt`, `app/src/androidTest/.../GuitarPageTest.kt`.
- Docs: `docs/usage.md`, `docs/sheets.md`, `src/caracole/web/AGENTS.md`, `android/AGENTS.md`, `src/caracole/library_assets/AGENTS.md`, `src/caracole/viewer/AGENTS.md`.

---

### Task 1: The converter reads staff blocks (UG tabs)

**Files:**
- Create: `src/caracole/web/textab.js`
- Create: `tests/fixtures/textab/README.md`, `ug-bars.txt`, `ug-nobars.txt`, `ug-dense.txt`, `ug-repeat.txt`, `ug-names.txt`, `ug-dropd.txt`, `nothing.txt`
- Create: `tests/helpers/textab.py`, `tests/test_web_textab.py`
- Modify: `tests/helpers/guitar.py` (docstring sentence, decision 14)

**Interfaces:**
- Produces (JS): `window.caracoleTextab = Object.freeze({ convert })`, `convert(text: string, title: string = "") -> { tex: string, beats: number, blocks: number, timed: number, skipped: number }`. Pure: no DOM, no `window.alphaTab`.
- Produces (Python, tests): `helpers.textab.FIXTURES: Path`, `helpers.textab.fixture(name) -> str`, `helpers.textab.convert(browser, text, title="") -> dict` (the converter's result), `helpers.textab.score(browser, tex) -> dict` (what alphaTab 1.8.4 makes of `tex`: `{"title", "tempo", "tuning": [midi…], "tracks": n, "bars": [str…], "sections": {bar: name}, "repeat_start": [bar…], "repeat_count": {bar: n}}`).
- `score`'s bar notation (used by every assertion below): beats joined by a space; a beat is `r:D` or its notes joined by `+` in string order, then `:D`, then `d` if dotted; a note is `fret.string` (string 1 the top line; alphaTab's model counts the other way: `strings - note.string + 1`), `x.string` if dead, then `T` if a tie's destination, `h` if a hammer/pull origin, `/` if it slides out, `b` if bent, `~` if vibrato.

**Fixtures** (read-only source: `/var/lib/caracole/library/`; copy the lines exactly, trailing spaces kept, a final newline added; README.md lists each file's source and lines):

| File | From | Lines |
|---|---|---|
| `ug-bars.txt` | `Ren/Pink Heineken/tab.txt` | 1–9 |
| `ug-nobars.txt` | `Jorge Rivera-Herrans/Just a Man/tab.txt` | 11–16 |
| `ug-dense.txt` | `Jorge Rivera-Herrans/Warrior of the Mind/tab.txt` | 71–83 |
| `ug-repeat.txt` | `Ren/Patience/tab.txt` | 1–7 |
| `ug-names.txt` | `Glass Animals/Gooey/tab.txt` | 7–20 |
| `ug-dropd.txt` | `Jorge Rivera-Herrans/Thunder Bringer/tab.txt` | 4–11, each of the six staff lines cut to its first 40 characters and closed with `|` |
| `nothing.txt` | `Undertale/His Theme/gametab-1.txt` | 1–9 (title, credits, the capo note) |

- [ ] **Step 1: Branch.** `git switch -c feat/text-tabs-alphatab main`.

- [ ] **Step 2: Write the fixtures, README.md and `tests/helpers/textab.py`.**

`convert` and `score` follow `helpers.guitar.export_alphatex`: on a `Browser` page of nothing, `browser.js(source + ";0")` of `src/caracole/web/textab.js` (and of `alphatab_dir() / LIBRARY` for `score`), then one `browser.js` that returns JSON. `score` loads with `alphaTab.importer.ScoreLoader.loadScoreFromBytes(new TextEncoder().encode(tex), new alphaTab.Settings())` and reads `score.tracks[0].staves[0]` (`tuning`, `bars[i].voices[0].beats`: `isRest`, `duration`, `dots`, `notes[j]`: `fret`, `string`, `isDead`, `isTieDestination`, `isHammerPullOrigin`, `slideOutType`, `hasBend`, `vibrato`) and `score.masterBars[i]` (`isRepeatStart`, `repeatCount`, `section && section.text`).

- [ ] **Step 3: Write the failing tests** in `tests/test_web_textab.py` (`pytestmark = CHROMIUM_MARKS`; one module-scoped `Browser` on `about:blank`, skipped as `test_web_guitar_browser.opened` skips; `read(name, title="")` = `convert` then `score` of its `tex`, returning both):

```python
STANDARD = [64, 59, 55, 50, 45, 40]

def test_a_ug_tab_with_inner_bars_is_its_bars_and_its_section(page):
    out, s = read("ug-bars.txt", "Pink Heineken")
    assert out["tex"] == ('\\title "Pink Heineken"\n\\tempo 90\n.\n\\track "Guitar"\n\\staff {tabs}\n'
                          '\\tuning e4 b3 g3 d3 a2 e2\n\\section "Intro" :8 4.5 5.2 6.3 |\n:8 4.5 5.2 6.3 |\n')
    assert {k: out[k] for k in ("beats", "blocks", "timed", "skipped")} == {"beats": 6, "blocks": 1, "timed": 0, "skipped": 0}
    assert (s["title"], s["tempo"], s["tracks"], s["tuning"]) == ("Pink Heineken", 90, 1, STANDARD)
    assert s["bars"] == ["4.5:8 5.2:8 6.3:8", "4.5:8 5.2:8 6.3:8"] and s["sections"] == {"0": "Intro"}

def test_a_block_with_no_inner_bar_is_cut_into_bars_of_eight_beats(page):
    out, s = read("ug-nobars.txt")
    assert s["bars"] == ["2.3:8 1.2:8 0.3:8 2.4:8 3.4:8 3.2:8 1.2:8 0.3:8", "2.4:8 3.4:8"]
    assert (out["beats"], out["blocks"]) == (10, 1) and s["tuning"] == STANDARD

def test_a_dense_line_counts_and_a_run_of_digits_is_single_frets(page):
    out, s = read("ug-dense.txt")
    assert (out["beats"], out["blocks"], out["skipped"]) == (66, 2, 0)
    assert len(s["bars"]) == 9  # 32 notes in bars of eight, then 34
    assert s["bars"][0] == "3.5:8 3.5:8 3.5:8 3.5:8 3.5:8 6.5:8 6.5:8 6.5:8"
    assert s["bars"][1] == "6.5:8 6.5:8 7.5:8 6.5:8 4.5:8 7.5:8 4.5:8 4.5:8"  # its last 4 opens "(474)": brackets passed over
    assert s["bars"][4] == "4.5:8 4.5:8 4.5:8 4.5:8 4.5:8 4.5:8 7.5:8 4.5:8"  # "44" is 4, 4: no fret 44
    assert s["bars"][5] == "4.5:8 6.4:8 6.4:8 4.4:8 6.4:8 7.4:8 6.4:8 9.5:8"  # the D string's run between the A string's
    assert all(":8" in beat and "+" not in beat for bar in s["bars"] for beat in bar.split())

def test_a_trailing_repeat_is_the_blocks_repeat_and_never_notes(page):
    out, s = read("ug-repeat.txt")
    assert (out["beats"], len(s["bars"])) == (28, 8)
    assert s["bars"][:2] == ["7.5/+0.6~:8 9.5:8 9.5+0.6:8", "9.5~+0.6~:8"]  # a chord's notes in string order
    assert s["repeat_start"] == [0] and s["repeat_count"] == {"7": 2}

def test_names_without_a_bar_two_digit_frets_and_a_shorter_block(page):
    out, s = read("ug-names.txt")
    assert s["bars"] == ["9.4:8 12.4:8 11.3:8 10.2:8 9.1:8", "7.4:8 9.4:8 7.3:8 7.2:8 7.1:8"]
    assert s["repeat_start"] == [0, 1] and s["repeat_count"] == {"0": 3, "1": 3}
    assert (out["beats"], out["blocks"]) == (10, 2) and s["tuning"] == STANDARD

def test_the_first_blocks_names_are_the_tuning_drop_d(page):
    out, s = read("ug-dropd.txt")
    assert s["tuning"] == [64, 59, 55, 50, 45, 38] and s["sections"] == {"0": "Intro"}
    assert s["bars"] == ["3.5+3.6:8 3.5+3.6:8 5.3:8 3.3:8 5.4:8 6.4:8 3.4:8 1.4:8",
                         "3.5+3.6:8 3.5+3.6:8 5.3:8 3.3:8 5.4:8 6.4:8 3.4:8"]
    assert out["beats"] == 19

def test_a_file_with_nothing_readable_says_so(page):
    out = convert(page, fixture("nothing.txt"))
    assert out == {"tex": "", "beats": 0, "blocks": 0, "timed": 0, "skipped": 0}
    assert convert(page, "") == out
```

Inline-text tests (no fixture), each a few lines of text built in the test:

```python
def test_marks_after_a_fret(page):  # h p / \ s b ~ x, on one six-line block
    # e|-5h7-7p5-3/5-5\3-2s4-7b-9~-x-|  (the other five lines all dashes, same length)
    assert s["bars"] == ["5.1h:8 7.1:8 7.1h:8 5.1:8 3.1/:8 5.1:8 5.1/:8 3.1:8", "2.1/:8 4.1:8 7.1b:8 9.1~:8 x.1:8"]

def test_frets_10_to_24_only_as_a_run_of_two_and_never_from_a_zero(page):
    # one line "-10-24-25-05-111110-": 10, 24, then 2 5, then 0 5, then 1 1 1 1 1 0
    assert [b.split(":")[0] for bar in s["bars"] for b in bar.split()] == [
        "10.1", "24.1", "2.1", "5.1", "0.1", "5.1", "1.1", "1.1", "1.1", "1.1", "1.1", "0.1"]

def test_a_right_aligned_ten_under_a_nine_is_one_chord(page):
    # two lines of a six-line block: "---9---" over "--10---"
    assert s["bars"] == ["9.4+10.5:8"]

def test_groups_of_fewer_than_four_or_more_than_eight_lines_are_skipped(page):
    # a 3-line group, a blank line, a 9-line group, a blank line, a 4-line block (a bass: g d a e named)
    assert (out["blocks"], out["skipped"]) == (1, 2) and s["tuning"] == [55, 50, 45, 40]

def test_seven_and_eight_unnamed_lines_add_low_strings(page):
    assert score(page, convert(page, seven)["tex"])["tuning"] == STANDARD + [35]
    assert score(page, convert(page, eight)["tex"])["tuning"] == STANDARD + [35, 30]

def test_one_tuning_for_the_whole_tab_the_first_blocks(page):  # block 1 named e B G D A D, block 2 named E B G D A E
    assert s["tuning"] == [64, 59, 55, 50, 45, 38]

def test_string_numbers_name_lines_too(page):  # "1|--", "2|--" … "6|--": no names that read as notes → standard
    assert s["tuning"] == STANDARD and out["blocks"] == 1

def test_lines_of_unlike_length_are_no_block(page):  # four candidate lines, one 60 % longer than the others
    assert out["blocks"] == 0 and out["skipped"] == 1

def test_a_line_with_no_closing_bar_is_read_to_its_end(page):  # Review Focus 1: "e|---3---0---" × 6, no closing bar
    assert out["beats"] == 2 and s["bars"] == ["3.1:8 0.1:8"]

def test_prose_and_rules_are_never_notes(page):  # Review Focus 2
    # "D - G - A - D", "--- Chorus ---", "e|B|G|D|A|E", a line of 40 dashes alone, "Capo 2 - play it slow - 4 times"
    assert out["beats"] == 0 and out["blocks"] == 0

def test_crlf_and_stray_bytes_change_nothing(page):  # Review Focus 3
    plain = fixture("ug-bars.txt")
    assert convert(page, plain.replace("\n", "\r\n"), "T")["tex"] == convert(page, plain, "T")["tex"]
    assert convert(page, plain + "caf\ufffd \u00e9\n", "T")["tex"] == convert(page, plain, "T")["tex"]
    assert convert(page, plain.replace("B|---5", "B|\t--5"), "T")["blocks"] == 0  # a tab character: no candidate, 5 lines left
```

- [ ] **Step 4: Run them to see them fail.** `nix develop -c pytest -q tests/test_web_textab.py` → every test fails ("caracoleTextab is not defined").

- [ ] **Step 5: Implement `convert` in `src/caracole/web/textab.js`** for this task's scope: candidate lines, blocks, where a line ends, the trailing `xN`/`[xN]`, strings and tuning, frets, beats (column spans), marks, bars, sections (`[name]`, ≤ 40 characters, before a block), the header, the counts, decisions 3, 4, 7, 8. An IIFE in strict mode that assigns `window.caracoleTextab`; a header comment that states the rules (it is this module's docstring). Rhythm lines and `L` ties come in Task 2: here every beat is an eighth and `timed` is 0, and `L` is passed over.

  The tuning rule the tests don't fully determine: a name is a note letter with an optional `#`/`b`, case ignored; for a block of N ≤ 6 named lines, line i (1-based) takes the octave that puts its pitch nearest standard's string i (64, 59, 55, 50, 45, 40); for 7 and 8 lines the nearest to 35 and 30; written lower-case with its octave (`e4`, `f#1`, `bb3`). Names count only when there are as many as lines and all are note names.

- [ ] **Step 6: Run them to see them pass.** `nix develop -c pytest -q tests/test_web_textab.py` → all pass. Then `nix develop -c ruff check --select E4,E7,E9,F tests/test_web_textab.py tests/helpers/textab.py` → clean.

- [ ] **Step 7: Commit.** `git add src/caracole/web/textab.js tests/fixtures/textab tests/helpers/textab.py tests/helpers/guitar.py tests/test_web_textab.py && git commit -m "feat(web): textab.js reads a text tab's staff blocks into alphaTex"`

---

### Task 2: Rhythm lines, rests, ties and names

**Files:**
- Modify: `src/caracole/web/textab.js`
- Create: `tests/fixtures/textab/gt-rhythm.txt`, `gt-rest.txt`, `gt-tie.txt`, `gt-ten.txt`; modify `README.md`
- Modify: `tests/test_web_textab.py`

**Interfaces:**
- Consumes: Task 1's `convert`, `helpers.textab`.
- Produces: `convert`'s `timed` (blocks that had a rhythm line) and rhythm in its `tex`; nothing new for later tasks.

**Fixtures:**

| File | From | Lines |
|---|---|---|
| `gt-rhythm.txt` | `Undertale/His Theme/gametab-1.txt` | 11–17, each cut to its first 43 characters; three blank lines; 21–27, each cut to its first 24 characters (its first bar: stops before the misfit named under Review Focus) |
| `gt-rest.txt` | `Cowboy Bebop/Waltz for Zizi/gametab-1.txt` | 12–19, each cut to its first 43 characters |
| `gt-tie.txt` | `Undertale/Megalovania/gametab-1.txt` | 28–34, each cut to its first 59 characters |
| `gt-ten.txt` | `Final Fantasy VII/Still More Fighting/gametab-1.txt` | 352–358 |

- [ ] **Step 1: Write the fixtures and the failing tests.**

```python
def test_a_rhythm_line_times_its_block_named_or_not(page):
    out, s = read("gt-rhythm.txt")
    assert {k: out[k] for k in ("beats", "blocks", "timed", "skipped")} == {"beats": 25, "blocks": 2, "timed": 2, "skipped": 0}
    assert s["bars"] == [
        "0.3+1.6:8 3.2:8 1.2:8 0.3:8 0.2:8d 0.2:8d 1.2:8",
        "3.6:8 0.3:8 1.2:8 0.3:8 0.2:8d 0.2:8d 1.2:8",
        "0.3+1.6:8 3.2:8 1.2+3.5:8 0.3:8 0.2+0.4:8d 0.2:16 3.5:8 1.2:8"]  # the unnamed system: the same strings
    assert s["tuning"] == STANDARD

def test_a_letter_over_no_fret_is_a_rest_and_a_double_bar_is_one(page):
    out, s = read("gt-rest.txt")
    assert s["bars"] == ["r:2 0.2:8d 0.2:16", "0.2+1.3+2.4+2.5:4 2.1:8 4.1:4 4.2:4"]  # the ungraced 2: an eighth
    assert (out["beats"], out["timed"]) == (9, 1)

def test_an_l_extends_the_note_before_it_on_its_string(page):
    out, s = read("gt-tie.txt")
    assert s["bars"] == [
        "4.6:16 6.4:16 7.1:8 7.2:8d 6.2:8 0.1:8 7.3:8 0.2:16 7.3:16 0.1:16",
        "3.6:16 0.3:16 7.1:8 7.2:8 3.6T:16 6.2+0.5:8 0.1:8 7.3:8 0.2+0.5T:16 7.3:16 0.1:16"]
    assert (out["beats"], out["timed"]) == (21, 1)  # the two ties are no notes read

def test_a_right_aligned_ten_takes_the_letter_over_its_last_digit(page):
    out, s = read("gt-ten.txt")
    assert s["bars"] == ["9.4+10.5:2 10.4+12.5:4 12.4+14.5:4"] and (out["beats"], out["timed"]) == (6, 1)

def test_every_letter_is_its_length(page):  # inline: one bar, W H Q E S T over six frets
    assert [b.split(":")[1] for b in s["bars"][0].split()] == ["1", "2", "4", "8", "16", "32"]

def test_bracket_lines_between_the_letters_and_the_block_are_ignored(page):
    # inline: a rhythm line, then "  |--3--|  " (only |, digits, - and spaces), then a six-line block
    assert out["timed"] == 1 and out["skipped"] == 0 and out["beats"] == 3

def test_a_block_without_letters_among_timed_ones_is_even_eighths(page):  # gt-ten.txt, a blank line, ug-bars.txt
    assert (out["blocks"], out["timed"]) == (2, 1) and s["bars"][-1] == "4.5:8 5.2:8 6.3:8"

def test_a_tie_with_nothing_before_it_is_left_out(page):  # inline: "--L--3--" on one string
    assert s["bars"] == ["3.1:8"] and out["beats"] == 1

def test_names_are_stripped_of_quotes_backslashes_and_controls(page):  # Review Focus 4
    out = convert(page, '[Verse "1" \\ro </script>\x07]\n' + fixture("ug-bars.txt").split("\n", 2)[2], 'A "B" \\title\x00C')
    s = score(page, out["tex"])
    assert s["title"] == "A B titleC" and s["sections"] == {"0": "Verse 1 ro </script>"}
    long = "[" + "x" * 41 + "]\n" + fixture("ug-bars.txt").split("\n", 2)[2]
    assert score(page, convert(page, long)["tex"])["sections"] == {}  # over 40 characters: no section
```

- [ ] **Step 2: Run to see them fail.** `nix develop -c pytest -q tests/test_web_textab.py` → the new tests fail; Task 1's still pass.

- [ ] **Step 3: Implement** in `textab.js`: the rhythm line (only `W H Q E S T`, `.` and spaces, with at least one letter, right above a block, lines of only `|`, digits, `-` and spaces between them ignored), decisions 5, 6 and 9, `L` as a tie on its string, dotted letters, `timed`.

- [ ] **Step 4: Run to see them pass.** `nix develop -c pytest -q tests/test_web_textab.py` → all pass.

- [ ] **Step 5: Commit.** `git commit -am "feat(web): textab.js reads gametabs.net rhythm lines, rests and ties"` (after `git add tests/fixtures/textab`).

---

### Task 3: The lookup, the route and the page's markup

**Files:**
- Modify: `src/caracole/inbox.py` (beside `guitar_files`, line ~89)
- Modify: `src/caracole/web/guitar_routes.py`, `src/caracole/web/guitar_page.py`
- Modify: `tests/helpers/guitar.py`, `tests/test_web_guitar.py`, `tests/test_conformance_guitar.py`
- Regenerate: `tests/conformance/vectors/web/guitar.jsonl`

**Interfaces:**
- Produces: `inbox.TextTabFile` (frozen dataclass: `song_id: int`, `name: str`, `path: str`, `number: int | None`; property `label -> str`: `"Guitar tab"` when `number is None`, else `f"Game music tab {number}"`); `inbox.text_tab_files(conn, song_id: int | None = None, *, path: str | None = None) -> list[TextTabFile]`: files named exactly `tab.txt` on a version whose kind is in `ug.fetch.TAB_KINDS` (`("tabs",)`; write the literal in inbox.py as `TEXT_TAB_KIND = "tabs"` with a comment naming `TAB_KINDS`, since inbox.py must not import `caracole.ug`), or matching `GAMETAB_FILE` (fullmatch) on a version of kind `GAMETAB_KIND`; sorted by song, `tab.txt` first, then N, then name.
- Produces: `guitar_routes.MAX_TEXT = 512 * 1024`; `guitar_page.textab() -> str` (textab.js's text, cached as `script()` is); `guitar_page.build_page(..., kind: str = "gp")` with `kind` `"gp"` or `"text"`; `guitar_page.policy(at)`'s `script-src` is `{at.script_source} {sha256_source(textab())} {sha256_source(script())}`.
- Produces (tests): `helpers.guitar.keep_text_tab(conn, cfg, song, data: bytes, *, name: str = "tab.txt") -> str` (its library path): a `ug` version of kind `tabs` for `tab.txt` (as `tests/test_library_card.py:453` makes one), a `gametabs` version of kind `gametab` for `gametab-N.txt` (as `tests/test_library_plays.py:149`), then `keep_file`.

- [ ] **Step 1: Write the failing tests** in `tests/test_web_guitar.py` (and update the two existing tests the change touches: `test_the_page_s_policy_is_a_sandbox…`'s expected `script-src` gains `sha_source(page.textab().encode())` between the bundle's and the script's; `test_only_a_guitar_pro_file_caracole_keeps_is_shown` expects "Not a Guitar Pro file or a guitar tab in the book").

```python
TAB = b"e|--0--3--|\nB|--1-----|\nG|--------|\nD|--------|\nA|--------|\nE|--------|\n"

def test_text_tab_files_are_ug_s_tab_and_gametabs_tabs_by_their_versions_kind(conn, cfg):
    song = add_song(conn, "caracole tests", "Synthetic Study")
    tab = keep_text_tab(conn, cfg, song, TAB)
    game2 = keep_text_tab(conn, cfg, song, TAB + b"2", name="gametab-2.txt")
    game1 = keep_text_tab(conn, cfg, song, TAB + b"1", name="gametab-1.txt")
    keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    # names of the right shape under another kind, and another name under the right kind: none of them
    # (keep_file with a version of kind "chords" named tab.txt for a second song; "gametab-x.txt"; "Tab.txt")
    found = text_tab_files(conn)
    assert [(f.name, f.number, f.label) for f in found] == [
        ("tab.txt", None, "Guitar tab"), ("gametab-1.txt", 1, "Game music tab 1"), ("gametab-2.txt", 2, "Game music tab 2")]
    assert [f.path for f in text_tab_files(conn, path=game2)] == [game2]
    assert text_tab_files(conn, path="nowhere/tab.txt") == [] and text_tab_files(conn, song_id=song.id + 99) == []

def test_a_text_tab_s_page_holds_its_bytes_and_says_what_it_is(app, conn, cfg, fake_alphatab):
    song = add_song(conn, "caracole tests", "Synthetic Study")
    path = keep_text_tab(conn, cfg, song, TAB)
    response = get(app, guitar_url(path))
    html = text(response)
    assert response.status == 200
    assert f'<script type="application/octet-stream" id="gp" data-kind="text">{b64(TAB)}</script>' in html
    assert 'title="tab.txt">Guitar tab</span>' in html and "<title>Synthetic Study · Guitar tab" in html
    assert f'<a class="navlink" href="/{quote(path)}">Text</a>' in html and ">Download<" not in html
    assert "Turn on JavaScript to hear the tab, or open it as text." in html
    at = alphatab.load(fake_alphatab)
    tail = (f'<script src="{at.href}" integrity="{at.integrity}" crossorigin="anonymous"></script>\n'
            f"<script>{guitar_page.textab()}</script>\n<script>{guitar_page.script()}</script>\n</body>\n</html>\n")
    assert html.endswith(tail)
    assert header(response, "content-security-policy").startswith("sandbox allow-scripts allow-downloads; ")
    game = keep_text_tab(conn, cfg, song, TAB, name="gametab-3.txt")
    assert 'title="gametab-3.txt">Game music tab 3</span>' in text(get(app, guitar_url(game)))

def test_a_guitar_pro_page_carries_the_same_scripts_and_keeps_its_words(app, conn, cfg):
    _, path = song_with_gp(conn, cfg)
    html = text(get(app, guitar_url(path)))
    assert '<script type="application/octet-stream" id="gp">' in html and "data-kind" not in html.split("<script>")[0]
    assert f"<script>{guitar_page.textab()}</script>\n<script>{guitar_page.script()}</script>" in html
    assert ' download>Download<' in html and "Turn on JavaScript to see and hear the tab, or download the file." in html

def test_a_text_tab_past_512_kib_is_too_large_and_one_at_it_is_shown(app, conn, cfg):
    song = add_song(conn, "caracole tests", "Long")
    path = keep_text_tab(conn, cfg, song, TAB)
    (cfg.library_dir / path).write_bytes(b"-" * (512 * 1024))
    assert get(app, guitar_url(path)).status == 200
    (cfg.library_dir / path).write_bytes(b"-" * (512 * 1024 + 1))
    assert get(app, guitar_url(path)).status == 413

def test_a_text_tab_gone_or_a_link_in_its_place_says_so(app, conn, cfg, tmp_path):
    song = add_song(conn, "caracole tests", "Gone")
    path = keep_text_tab(conn, cfg, song, TAB)
    (cfg.library_dir / path).unlink()
    response = get(app, guitar_url(path))
    assert response.status == 404
    assert "That tab is gone from the book. Tonight's run fetches it again." in unescape(text(response))
    (tmp_path / "elsewhere.txt").write_bytes(TAB)
    (cfg.library_dir / path).symlink_to(tmp_path / "elsewhere.txt")
    assert get(app, guitar_url(path)).status == 404

def test_a_text_file_caracole_keeps_as_no_tab_is_refused_in_the_shared_words(app, conn, cfg):
    song = add_song(conn, "caracole tests", "Other")
    path = keep_text_tab(conn, cfg, song, TAB)
    folder = song_dir(cfg.library_dir, song)
    (folder / "gametab-9.txt").write_bytes(TAB)      # by hand: no record
    (folder / "lyrics.txt").write_text("la la")
    for asked in (path.replace("tab.txt", "gametab-9.txt"), path.replace("tab.txt", "lyrics.txt"), path + "\n"):
        response = get(app, guitar_url(asked))
        assert response.status == 404 and "Not a tab file" in unescape(text(response))
        assert "Not a Guitar Pro file or a guitar tab in the book." in unescape(text(response))

def test_without_alphatab_a_text_tab_is_its_text_and_a_guitar_pro_file_still_says_so(cfg, conn):
    plain = WebApp(cfg, JobQueue(Recorder()), allowed=ALLOWED, csrf="tok")
    song = add_song(conn, "caracole tests", "Ñandú Study")
    tab = keep_text_tab(conn, cfg, song, TAB)
    response = get(plain, guitar_url(tab))
    assert response.status == 303 and header(response, "location") == "/" + quote(tab)
    assert get(plain, header(response, "location")).status == 200
    gp = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    assert get(plain, guitar_url(gp)).status == 503 and get(plain, guitar_url("nowhere/tab.txt")).status == 503
```

- [ ] **Step 2: Run to see them fail.** `nix develop -c pytest -q tests/test_web_guitar.py` → the new tests fail on `keep_text_tab` / `text_tab_files` / `textab`.

- [ ] **Step 3: Implement.**
  - `inbox.py`: `TextTabFile`, `TEXT_TAB_KIND`, `text_tab_files` (one query over `files JOIN versions`, as `guitar_files`).
  - `guitar_page.py`: `textab()`; `build_page(kind=)`: for `"text"`: `data-kind="text"` on `#gp`, the last nav link `<a class="navlink" href="…">Text</a>` (no `download`), the `<noscript>` line "Turn on JavaScript to hear the tab, or open it as text."; for both kinds the `<script>` of textab.js before guitar.js's; `policy`. Docstring: the text tab's page.
  - `guitar_routes.py`: `NOT_KEPT = Refused(404, "Not a tab file", "Not a Guitar Pro file or a guitar tab in the book.")`; `guitar()`: validate as today; with no alphaTab: `303` (`caracole.web.app.redirect("/" + quote(path))`) for a path `text_tab_files` finds, else `NO_ALPHATAB`; with it: `guitar_files` first (unchanged path, `MAX_FILE`, its gone words), then `text_tab_files` (`label=file.label`, `kind="text"`, cap `MAX_TEXT`, gone: `Refused(404, "Not in the book", "That tab is gone from the book. Tonight's run fetches it again.")`), else `NOT_KEPT`. The module docstring says all of it (both kinds, the cap, the words, the 303).
  - `helpers/guitar.py`: `keep_text_tab`.

- [ ] **Step 4: Run to see them pass.** `nix develop -c pytest -q tests/test_web_guitar.py tests/test_web_app.py` → pass.

- [ ] **Step 5: Extend the generator, `tests/test_conformance_guitar.py`,** and its docstring's record list:
  - a record `{"fn": "caracole.web.guitar_page.textab", "out": {"sha256_source", "length"}}` after `.script`;
  - `build_page` records carry `"kind"` in `kw` (every existing case `"gp"`; add three `"text"` cases: `("Synthetic Étude", "caracole tests", 1, "caracole tests/Synthetic Étude/tab.txt", "Guitar tab", {"base64": b64 of fixture ug-bars.txt}, None, NAME)`, a `gametab-2.txt` / "Game music tab 2" case with markup in its title and a sheet, and one with empty data; the first of them `"page"` whole);
  - `build_library`: on `study`, `tab.txt` (kind `tabs`, `tests/fixtures/textab/ug-bars.txt`'s bytes) and `gametab-1.txt`, `gametab-10.txt` (kind `gametab`); on `soda`: `tab.txt` under kind `chords` ("a tab of another kind"), `gametab-x.txt` and `Tab.txt` under the right kinds ("names of no such shape"), a `gametab-3.txt` by hand; songs "Text Too Large" (`{"zeros": path, "size": guitar_routes.MAX_TEXT + 1}`), "Text At The Limit" (`size: MAX_TEXT`), "Text Gone", "A Link In A Tab's Place" (`{"link": …, "to": "elsewhere.txt"}`, `outside` gains it);
  - `{"fn": "caracole.inbox.text_tab_files", "kw": {song_id?, path?}, "out": [[song_id, name, path, number, label], ...]}` records for the same asks `guitar_files_records` makes;
  - `route_targets` gains each new path; they are asked with and without alphaTab as every target already is (so the 303s are recorded);
  - `test_the_cases_meet_what_they_name` asserts: the plain text tab's GET is 200 with alphaTab and 303 without, with `Location`; the too-large one 413 and the at-the-limit one 200; the gone one 404 with the tab's message; the other-kind and by-hand ones 404 "Not a tab file"; a Guitar Pro file without alphaTab still 503.

- [ ] **Step 6: Regenerate and check.** `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py`, then `nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py` → pass; `git diff --stat tests/conformance` shows `vectors/web/guitar.jsonl` alone.

- [ ] **Step 7: Commit.** `git commit -am "feat(web): /guitar shows a kept text tab; the page carries textab.js"` (with `git add` of the new paths).

---

### Task 4: guitar.js plays a text tab; the page in Chromium

**Files:**
- Modify: `src/caracole/web/guitar.js` (the load at lines ~150–157, the header comment), `src/caracole/web/guitar.css`
- Modify: `tests/test_web_guitar_browser.py`
- Regenerate: `tests/conformance/vectors/web/guitar.jsonl` (the script's and stylesheet's hashes)

**Interfaces:**
- Consumes: `window.caracoleTextab.convert(text, title)`; `#gp[data-kind="text"]`; `helpers.guitar.keep_text_tab`; `helpers.textab.fixture`.
- Produces (the page, for the tests here and the phone's device test): for a text tab, `document.documentElement.dataset.textab` is `JSON.stringify({beats, blocks, timed, skipped})`; `details#as-written.gp-written` (after `#score`) > `summary` "The tab as written" + `pre` (the decoded text, by `textContent`); `p#gp-note.gp-note` (right after `#gp-bar`) with "Even eighths: this tab gives no rhythm." when `beats > 0 && timed === 0`, absent otherwise; with `beats === 0` or a failure: `dataset.player === "none"`, no `AlphaTabApi` made, `#as-written` open. A Guitar Pro page has none of the three.

- [ ] **Step 1: Write the failing tests** in `tests/test_web_guitar_browser.py`. A helper beside `serving`: `serving_text(cfg, conn, data, name="tab.txt", title="Synthetic Study")` (as `serving`, with `keep_text_tab`), and a fixture-less pattern `try: … finally: page.close(); server.shutdown(); server.server_close()`.

```python
WRITTEN = "document.getElementById('as-written')"

def test_a_text_tab_is_converted_drawn_and_played_with_the_tab_as_written_beneath(cfg, conn, tmp_path):
    data = fixture("gt-rhythm.txt").encode() + b"caf\xe9 </script><b>x</b>\n"   # a Latin-1 byte, markup: Review Focus 3, 4
    server, base, url = serving_text(cfg, conn, data, name="gametab-1.txt")
    page = opened(tmp_path, url)
    assert page.wait(RENDERED, 30), page.js("document.getElementById('gp-status').textContent")
    assert json.loads(page.js("document.documentElement.dataset.textab")) == {"beats": 25, "blocks": 2, "timed": 2, "skipped": 0}
    assert page.js("window.caracoleGuitar.score.tracks.map((t) => t.name)") == ["Guitar"]
    assert page.js("window.caracoleGuitar.score.title") == "Synthetic Study"
    assert page.js("window.caracoleGuitar.score.masterBars.length") == 3
    assert page.js("document.getElementById('tracks').hidden") is True          # one track: no buttons
    assert page.js(f"{WRITTEN}.open") is False
    assert page.js(f"{WRITTEN}.querySelector('summary').textContent") == "The tab as written"
    assert page.js(f"{WRITTEN}.querySelector('pre').textContent") == data.decode("utf-8", errors="replace")
    assert page.js(f"{WRITTEN}.querySelector('pre').children.length") == 0     # text, never markup
    assert page.js(f"{WRITTEN}.previousElementSibling.id") == "score"
    assert page.js("document.getElementById('gp-note')") is None               # timed: no even-eighths line
    assert page.js("window.caracoleViolations") == []
    asked = [u for u in requests(page) if not u.startswith("data:")]
    assert asked[:2] == [url, base.rstrip("/") + alphatab.load(alphatab_dir()).href]
    assert all(u.startswith("blob:null/") for u in asked[2:])
    assert page.wait("document.documentElement.dataset.player === 'ready'", 30)
    page.click("#play"); assert page.wait("document.documentElement.dataset.player === 'playing'", 30)
    page.click("#stop"); assert page.wait("document.documentElement.dataset.player !== 'playing'", 30)
    # the tempo and Tab/Score controls are the Guitar Pro page's own: one redraw on a view change
    ...

def test_a_tab_with_no_rhythm_line_says_even_eighths(cfg, conn, tmp_path):
    # fixture("ug-bars.txt") as tab.txt
    assert page.wait(RENDERED, 30)
    assert page.js("document.getElementById('gp-note').textContent") == "Even eighths: this tab gives no rhythm."
    assert page.js("document.getElementById('gp-note').previousElementSibling.id") == "gp-bar"
    assert page.js("document.querySelector('.top-sub .file').textContent") == "Guitar tab"

def test_a_file_with_nothing_readable_shows_it_as_written_and_no_score(cfg, conn, tmp_path):
    # fixture("nothing.txt")
    assert page.wait("document.documentElement.dataset.player === 'none'", 30)
    assert page.js("document.getElementById('gp-status').textContent") == \
        "No tab in this file the player can read: it is below, as written."
    assert page.js(f"{WRITTEN}.open") is True and page.js("document.querySelector('#score canvas')") is None
    assert page.js("document.getElementById('play').disabled") is True and page.js("window.caracoleGuitar") is None
    assert page.js("document.getElementById('gp-note')") is None and page.js("window.caracoleViolations") == []

def test_a_tab_alphatab_refuses_says_so_and_shows_it_as_written(cfg, conn, tmp_path):  # Review Focus 5
    # ug-bars.txt, the page opened with one more script added on new document (Page.addScriptToEvaluateOnNewDocument,
    # as WATCH is) that defines window.caracoleTextab's convert to return {tex: "garbage ( ) here", beats: 3, blocks: 1,
    # timed: 0, skipped: 0} once the page's own script has set it (Object.defineProperty on window, set ignored)
    assert page.wait("document.documentElement.dataset.player === 'none'", 30)
    assert page.js("document.getElementById('gp-status').textContent") == "Couldn't read this tab: it is below, as written."
    assert page.js("document.getElementById('gp-status').classList.contains('failed')") is True
    assert page.js(f"{WRITTEN}.open") is True and page.js("document.getElementById('play').disabled") is True

def test_a_text_tab_s_text_link_opens_the_text(cfg, conn, tmp_path):
    # click the nav link whose text is "Text": the browser lands on the .txt, served inline (document.contentType text/plain)

def test_a_phone_shows_a_text_tab_with_no_sideways_scroll(cfg, conn, tmp_path):
    # PHONE size, gt-tie.txt: rendered; document.documentElement.scrollWidth <= innerWidth with #as-written open
    # (the <pre> scrolls inside itself: its scrollWidth > clientWidth, overflow-x auto)
```

If `window.caracoleTextab` is frozen so that the stand-in of Review Focus 5 can't replace it, the test instead serves a tab whose only block is `e|--99--|` × 6 named lines after checking in the converter test's browser that alphaTab 1.8.4 throws on fret 99; if it does not throw, keep the injected-script route. Either way the test asserts the four lines above.

- [ ] **Step 2: Run to see them fail.** `nix develop -c pytest -q tests/test_web_guitar_browser.py -k "text or tab_with or nothing_readable or refuses"` → fail (alphaTab can't read the bytes: today's "couldn't read this file" status).

- [ ] **Step 3: Implement in `guitar.js`.** Before the `try` at line ~152: read `const gp = $("gp")`, `const isText = gp.dataset.kind === "text"`. For a text tab: `text = new TextDecoder("utf-8").decode(bytesOf(gp.textContent.trim()))`; build `#as-written` (always) and insert it after `#score`; `convert(text, document.querySelector("header.top h1").textContent)` in a `try`; set `root.dataset.textab`; `beats === 0` → the nothing-readable status (not `failed`), `details.open = true`, `root.dataset.player = "none"`, return; else `score = lib.importer.ScoreLoader.loadScoreFromBytes(new TextEncoder().encode(out.tex), settings)`; a throw from `convert` or the loader → `say("Couldn't read this tab: it is below, as written.", true)`, open, `"none"`, return; `timed === 0` → insert `#gp-note`. `api.error` for a text tab says the same failure words and opens the details. Everything after (`shown`, `look`, the API, tracks, tempo, views) is untouched. `window.caracoleGuitar` stays undefined when no API is made. Update the header comment (the page's kinds, the three `data-` attributes).

  `guitar.css`: `.gp-written` (margin above, the page's muted border), its `summary` a 44 px target, its `pre` in the page's mono stack, `overflow-x: auto`, `white-space: pre`, `max-width: 100%`; `.gp-note` a muted line. Radii from base.css's tokens (`--radius-m`), as `test_caracole_serves_own_pages_have_the_same_four_radii` checks.

- [ ] **Step 4: Run to see them pass.** `nix develop -c pytest -q tests/test_web_guitar_browser.py` (the whole file: the Guitar Pro tests must still pass) and `nix develop -c pytest -q tests/test_page_calm.py -k radii`.

- [ ] **Step 5: Regenerate `guitar.jsonl`** (the script and style hashes moved): `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py`, then run it without the variable → pass.

- [ ] **Step 6: Commit.** `git commit -am "feat(web): the Guitar Pro page converts and plays a text tab, the tab as written beneath"`

---

### Task 5: The card's tiles and the viewer's list link to the player

**Files:**
- Modify: `src/caracole/library_assets/card.js` (lines ~520–575: the `tab` tile and the `gametab` tile)
- Modify: `src/caracole/viewer/kinds.js` (`itemTo`, lines ~294–301, and its comment)
- Modify: `tests/test_library_plays.py`, `tests/test_library_card.py`, `tests/test_viewer_versions.py`
- Regenerate: the corpus (card.js is in library_assets, kinds.js in every viewer page)

**Interfaces:**
- Consumes: `/guitar?file=<library path>` (Task 3).
- Produces: card.js `player(f)`: `{ href: "guitar?file=" + encodeURIComponent(path) }` when `o.guitar` is true and `f.href` is a relative library path (no scheme, no leading `/`, no `?` or `#`; `path = decodeURIComponent(f.href)`, in a `try`: a href that won't decode gives null), else null. kinds.js: for `kind === "tab" || kind === "gametab"`, served, `folder !== null`: `{ href: "/guitar?file=" + encodeURIComponent(folder + "/" + item.name) }` (no `browser`, no `download`).

- [ ] **Step 1: Write the failing tests.**

`tests/test_library_plays.py`:
```python
def test_served_with_alphatab_a_text_tab_and_a_game_music_tab_open_in_the_player(conn, cfg, tmp_path):
    hotel_california(conn, cfg)
    tab = plays(conn, cfg, tmp_path, "Hotel California", controls=SERVED)[2]
    assert (tab["kind"], tab["href"], tab["download"]) == ("tab", "guitar?file=Eagles%2FHotel%20California%2Ftab.txt", None)
    assert tab["said"] == "Open the guitar tab of Hotel California, from UG"   # the words it has today, unchanged
    # served without alphaTab, and from the file: the text, as before
    assert plays(conn, cfg, tmp_path, "Hotel California", controls=WebControls(csrf="tok"))[2]["href"] == HOTEL + "tab.txt"
    assert plays(conn, cfg, tmp_path, "Hotel California")[2]["href"] == HOTEL + "tab.txt"
    # … the Resting Grounds song of test_game_music_tabs_are_a_button…, served:
    assert game["href"] == "guitar?file=Hollow%20Knight%2FResting%20Grounds%2Fgametab-1.txt"
```
(Take the exact `said` string from what the unserved test at line ~70 already asserts for the tab; it must not change.)

`tests/test_library_card.py`:
```python
def test_served_a_text_tab_s_tile_opens_the_player_and_its_drawer_keeps_the_text(conn, cfg, tmp_path):
    # the Creep song of test_a_text_tab_alone_is_a_guitar_tab_tile, run(..., controls=SERVED), its drawer opened
    assert guitar["href"] == "guitar?file=Radiohead%2FCreep%2Ftab.txt"
    assert [(f["text"], f["href"]) for f in drawer["files"]] == [("Text", "Radiohead/Creep/tab.txt")]

def test_served_each_game_music_tab_of_the_drawer_opens_the_player(conn, cfg, tmp_path):
    # Resting Grounds (two gametabs), SERVED: the tile's href is gametab-1's player link; in its drawer the row of
    # gametab-2 opens "guitar?file=Hollow%20Knight%2FResting%20Grounds%2Fgametab-2.txt"; Download stays "Text" → the file
```
(If `noteDrawer`'s notes don't carry each file's `href` or each row's opener, add those two members to the note the test script makes, in the test file's own script, not in card.js.)

`tests/test_viewer_versions.py`, in `test_served_guitar_pro_opens_in_the_browser_and_versions_keep_through_caracole_serve`:
```python
    assert groups["tab"] == [["Guitar tab · UG", "/guitar?file=Artist%2FTitle%2Ftab.txt", None, None]]
    assert groups["gametab"] == [["Game music tab 1 · gametabs", "/guitar?file=Artist%2FTitle%2Fgametab-1.txt", None, None]]
```
and `test_the_list_groups_every_kind_in_the_cards_order` (not served) keeps `"tab.txt"` and `"gametab-1.txt"` as it asserts today; in `test_a_tab_of_a_song_with_no_sheet_lists_its_kinds_with_no_sheet_path` (a served page with no folder), a text tab's row stays its file name.

- [ ] **Step 2: Run to see them fail.** `nix develop -c pytest -q tests/test_library_plays.py tests/test_library_card.py tests/test_viewer_versions.py -k "text_tab or game_music or served_guitar_pro"`.

- [ ] **Step 3: Implement.** card.js: `player` beside `browser`; the `tab` tile's `open: player(tab) || { href: tab.href }`; the `gametab` tile's `open: player(first) || { href: first.href }` and `opener: (f) => player(f) || { href: f.href }`; `said`, `from`, `downloads`, chips unchanged; the comment over the gametab tile says where it opens. kinds.js: the new branch in `itemTo`, and the comment above it.

- [ ] **Step 4: Run to see them pass,** the three files whole: `nix develop -c pytest -q tests/test_library_plays.py tests/test_library_card.py tests/test_viewer_versions.py tests/test_render_kinds.py tests/test_library_assets.py`. A test elsewhere that ran served with `guitar=True` and asserted a text tab's file href is updated to the player's (find them: `grep -n "tab\.txt\|gametab-" tests/test_library_*.py tests/test_web_page*.py`).

- [ ] **Step 5: Regenerate the corpus** (card.js and kinds.js are inlined in pages the vectors hold): `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, then `nix develop -c pytest -q -n 0 tests/test_conformance_*.py` → pass. `git diff --stat tests/conformance`: only files whose pages inline card.js or kinds.js (data/caracole/page, vectors/web/library_page.json, vectors/viewer/pages*, harmonica_pages*, render) and no cards' data (`vectors/web/cards*.jsonl` unchanged: if one changed, the tile's data changed, which the design forbids).

- [ ] **Step 6: Commit.** `git commit -am "feat(library, viewer): a text tab's tile and its row open the player when served"`

---

### Task 6: The phone: asset, lookup, route, page, replay

**Files:**
- Modify: `android/server/build.gradle.kts:29-34` (`include("guitar.js", "guitar.css", "textab.js")`)
- Create: `android/core/src/main/kotlin/io/github/danielhp95/caracole/core/inbox/TextTabFiles.kt`, `android/core/src/test/kotlin/io/github/danielhp95/caracole/core/inbox/TextTabFilesTest.kt`
- Modify: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt`, `.../server/routes/GuitarRoutes.kt`
- Modify: `android/server/src/testFixtures/kotlin/io/github/danielhp95/caracole/server/testing/replays/GuitarReplay.kt`, `android/server/src/test/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPageTest.kt`

**Interfaces:**
- Consumes: `vectors/web/guitar.jsonl` as Tasks 3–5 left it (`caracole.inbox.text_tab_files`, `caracole.web.guitar_page.textab`, `build_page`'s `kw.kind`, the new GETs).
- Produces: `data class TextTabFile(val songId: Long, val name: String, val path: String, val number: BigInteger?)` with `val label: String` ("Guitar tab" / "Game music tab $number"); `object TextTabFiles { const val TAB_KIND = "tabs"; const val GAMETAB_KIND = "gametab"; fun of(db: Db, songId: Long? = null, path: String? = null): List<TextTabFile> }` (inbox.text_tab_files: `tab.txt` exactly; `gametab-(\d+)\.txt` by `PyRegex`/`PyRe.fullmatch`, N by `PyInt.parse`, past its digits the same IllegalArgumentException `GuitarFiles.number` throws; order: song, `tab.txt` first, N, name in code points). `GuitarPage.textab(): String`; `GuitarPage.build(..., kind: String = "gp")`; `GuitarPage.policy` with the three script sources; `GuitarRoutes.MAX_TEXT = 512 * 1024`.

- [ ] **Step 1: Write the failing tests.**
  - `TextTabFilesTest` (as `GuitarFilesTest`): `aSongsTextTabsAreUgsTabAndGametabsTabsByTheirVersionsKindTabFirstThenNumber` (a `tab.txt` under `tabs`, `gametab-2.txt` and `gametab-10.txt` under `gametab`, a `tab.txt` under `chords`, a `gametab-x.txt`, a `Tab.txt`: `of(db)` gives the first three as `tab.txt`, 2, 10 with labels "Guitar tab", "Game music tab 2", "Game music tab 10"; `of(db, path = …)` one; `of(db, songId = other)` none).
  - `GuitarReplay.kt`: `"caracole.web.guitar_page.textab" -> misses.expect(fn, "", r["out"]) { digested(GuitarPage.textab()) }`; `page(...)` passes `kind = kw["kind"]`; `"caracole.inbox.text_tab_files"` records replayed against `TextTabFiles.of` (`[songId, name, path, number-or-null, label]`); the `make` actions and `outside` files already cover the new library records.
  - `GuitarPageTest` (server): `aTextTabsPageIsCaracoleServesAndWithoutABundleItIsTheTextItself` (a library with a kept `tab.txt`: with the stand-ins' bundle 200, the body holds `data-kind="text"`, `>Guitar tab<`, `>Text</a>`; with `alphaTab = { null }` 303 with `Location` `/` + `PyUrl.quote(path)`; a Guitar Pro file with no bundle still 503); extend `aFileOnlyTheMirrorHoldsIsTheFileItself…` with a mirrored `tab.txt` the phone's library doesn't record: 303 to the file, as before.

- [ ] **Step 2: Run to see them fail.** `nix develop ./android -c gradle -p android :core:test --tests '*TextTabFilesTest*' :server:test --tests '*GuitarPageTest*'` → compile errors / the vector's new records miss.

- [ ] **Step 3: Implement.**
  - Gradle include. `TextTabFiles.kt` (KDoc: inbox.text_tab_files, held by guitar.jsonl's records).
  - `GuitarPage.kt`: `textabText` (`readText(caracoleResource("caracole/web/textab.js"))`), `textab()`, `policy`, `build(kind)` byte for byte as Task 3's `build_page` (the `#gp` tag, the last nav link, the `<noscript>` line, the textab `<script>`); KDoc.
  - `GuitarRoutes.kt`: `guitar()` in Python's order: no bundle → a path `TextTabFiles.of(db, path = path)` finds is the 303, else the 503; with a bundle → `GuitarFiles` (unchanged), then `TextTabFiles` (label, `kind = "text"`, `MAX_TEXT`, the tab's gone words), then the mirrored 303, then `notKept()` with the new title and words. `readLibraryFile` takes its limit (`MAX_FILE` or `MAX_TEXT`) so a text tab past 512 KiB is refused before it is read. KDoc: the two kinds, the cap, the 303.

- [ ] **Step 4: Run to see them pass.** The command of Step 2, then the whole JVM suite: `nix develop ./android -c gradle -p android test` → BUILD SUCCESSFUL (this is also the gate for Task 5's regenerated corpus: the page and viewer replays pass on the copied card.js and kinds.js with no Kotlin change; if one fails, it is drift to fix here, not in the vectors).

- [ ] **Step 5: Commit.** `git commit -am "feat(android): the phone's Guitar Pro page shows and plays a kept text tab"` (with the new files added).

---

### Task 7: The phone's device test

**Files:**
- Modify: `android/app/src/androidTest/kotlin/io/github/danielhp95/caracole/GuitarPageTest.kt`

**Interfaces:**
- Consumes: the test APK's assets `fixtures/textab/gt-rhythm.txt` (`tests/fixtures` is copied whole, app/build.gradle.kts:178); Task 4's `data-textab`, `#as-written`, `data-player`.

- [ ] **Step 1: Write the test** `aTextTabOpensOnThePhonesOwnPageConvertedAndPlayedByAlphaTabFromTheApk`, modelled on `aGuitarProFileOpens…` (same setup, `Versions.upsert(db, "gametabs", "tabs/x/y", song.id, "guitar", "gametab", 5.0, 10, 1, null, "https://gametabs.net/tabs/x/y", JsonObject(emptyMap()), STAMP)` and `Kept.keepFile(..., "gametab-1.txt", data, 1, STAMP)`): loads `/guitar?file=…`; waits for `dataset.rendered >= 1` and a `#score canvas, #score svg`; asserts origin `"null"`, the status not `failed`, `JSON.parse(dataset.textab)` is `{beats: 25, blocks: 2, timed: 2, skipped: 0}`, `#as-written` there, closed, its `pre.textContent` the file's text, `.top-sub .file` "Game music tab 1"; waits for `player === "ready"`; taps `#play` → `"playing"`, `#stop` → not playing. No Download step (a text tab's link is "Text").

- [ ] **Step 2: Run it on the emulator pool.** `android/scripts/device-test.sh GuitarPageTest` → both tests of the class pass. (The script builds, takes a free emulator and stops what it started.)

- [ ] **Step 3: Leave nothing running.** `android/scripts/stop-all.sh` → every line says stopped or left with why; no pool emulator of this run left up.

- [ ] **Step 4: Commit.** `git commit -am "test(android): a text tab opens and plays on the phone's Guitar Pro page"`

---

### Task 8: Docs and the full gates

**Files:**
- Modify: `docs/usage.md` (line ~2018–2020: what a card's tiles open; ~2344: "a text tab … opens the file"; ~3408 "Guitar Pro files in the browser": a text tab opens there too when served, converted in the browser, even eighths unless the tab gives a rhythm line, the tab as written beneath, the page opened as a file still opens the text), `docs/sheets.md` (where tabs are described: two or three plain sentences)
- Modify: `src/caracole/web/AGENTS.md` (the guitar_routes.py bullet: textab.js, `inbox.text_tab_files`, `MAX_TEXT`, the words, the no-alphaTab 303, `data-kind`, `data-textab`), `android/AGENTS.md` ("Guitar Pro on the phone": `TextTabFiles.of`, the copied textab.js, no Kotlin converter, the device test), `src/caracole/library_assets/AGENTS.md` (the tiles: Guitar tab and Game music tab open `guitar?file=` when `o.guitar`), `src/caracole/viewer/AGENTS.md` (kinds.js: a `tab` or `gametab` row served)
- Modify (root `AGENTS.md`, only if it still carries these sections rather than the per-folder files): the same four facts where it describes guitar_routes.py, the card's tiles, kinds.js and "Guitar Pro on the phone".

- [ ] **Step 1: Write the docs.** Short plain prose, in the files' own voice; `docs/usage.md` in step with the behaviour (the words a user sees, quoted exactly from Global Constraints).

- [ ] **Step 2: The Python gate.** `nix develop -c pytest -q` → all pass (the package check of `nix flake check` compares src/ file for file: textab.js is under `src/caracole/web/`, which the wheel takes whole).

- [ ] **Step 3: The corpus is current.** `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py` → `git status --short tests/conformance` is empty (nothing changed since Tasks 3–5). If it is not, commit the regenerated files and run Step 4 again after.

- [ ] **Step 4: The Kotlin gate.** `nix develop ./android -c gradle -p android test` → BUILD SUCCESSFUL. Then `android/scripts/stop-all.sh`.

- [ ] **Step 5: Packaging.** This branch adds one Java resource to `:server` (`caracole/web/textab.js`, a few KB) and no native code, manifest entry or dependency, so `android/scripts/release-check.sh` is not needed; run it only if a step above changed anything under `android/app/build.gradle.kts`, a manifest or a native build. `git add` every new file before `nix flake check` (the flake sees tracked files alone); run `nix flake check` once, last, alone on the machine.

- [ ] **Step 6: Commit.** `git commit -am "docs: text tabs play in the Guitar Pro page"`. Do not merge: the branch is handed back for review.

---

## Self-review notes (done while writing)

- **Spec coverage:** the converter's rules (Tasks 1–2), the page and its words (3–4), the route, lookup, cap, 303 (3), the card and kinds.js with no data change (5, checked by the cards' vectors staying as they are), the phone's five bullets (6–7), tests and fixtures (each case of the design's list has a fixture: inner bars `ug-bars`, none `ug-nobars`, dense and digit run `ug-dense`, trailing repeat `ug-repeat` and `ug-names`, right-aligned 10 `gt-ten` and an inline case, drop D `ug-dropd`, rhythm line and unnamed lines after the first system `gt-rhythm`, a rest `gt-rest`, an `L` tie `gt-tie`, nothing readable `nothing`), docs (8).
- **Hand-computed expectations:** every `s["bars"]` list above was worked out from the real files' columns by the design's rules. If one disagrees with a correct implementation of the rule, re-derive it from the fixture's columns and the design before changing either, and say which was wrong in the commit message.
- **Names used across tasks:** `convert(text, title)`, `text_tab_files`, `TextTabFile.label`, `MAX_TEXT`, `guitar_page.textab()`, `build_page(kind=)`, `keep_text_tab`, `data-kind="text"`, `data-textab`, `#as-written`, `#gp-note`, `data-player="none"`, `TextTabFiles.of`, `GuitarPage.textab()`.
