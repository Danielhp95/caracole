# Jump to a Progression's Parts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Execution is decided: a fresh subagent per task, on Opus 5.5 at medium effort, then a reviewer, task by task.

**Goal:** Under a progression's or colour's filter, the library says which parts of each song play it and opens the sheet there; the card's Progressions and Colours become one Harmony box with a band of parts; the sheet marks the parts it was opened at and steps between them; the Harmony tab lists each progression once with its parts as chips.

**Architecture:** One Python function names a sheet's parts from its page's headings (`sections.part_names`); the record (`progressions.sheet_progressions`) tags each section with its part (`at`, `part`), read from the text the page is drawn from; the library's data carries each item's parts and colours, and each song's `colourParts` and `partCount`; the library page builds the sheet's address (`parts`, `part`, `lens`) from that data alone, and the sheet marks exactly what the address or a Harmony chip says. The phone ports the names, the record, the library data and the sheet's data to the byte.

**Tech Stack:** Python 3.14, plain JavaScript and CSS in `library_assets/` and `viewer/`, Kotlin in `:viewer` and `:server`, the conformance corpus, Chromium browser tests (`helpers.browser.in_chromium`).

**Spec:** `docs/superpowers/specs/2026-12-10-jump-to-parts-design.md` (the owner's picks 1A 2A 3A 4B). Read it whole before any task.

**The look:** the mockups the owner picked, read as HTML for the exact markup, words and colours (the spec wins where they differ: no "×4" in the band, no arrow on any chip):

- 1A, the list: `/home/dani/Projects/caracole/.superpowers/design/jump-to/canvas/project/L-A.dc.html`
- 2A, the card: `/home/dani/Projects/caracole/.superpowers/design/jump-to/canvas/project/Card-A.dc.html`
- 3A, the sheet: `/home/dani/Projects/caracole/.superpowers/design/jump-to/canvas/project/Sheet-A.dc.html`
- 4B, the Harmony tab: `/home/dani/Projects/caracole/.superpowers/design/jump-to/canvas/project/Harmony-B.dc.html`
- Their stylesheet: `/home/dani/Projects/caracole/.superpowers/design/jump-to/canvas/project/caracole.css` (`.part`, `.part.sm`, `.band`, `.ctag`, `.sec.found`, `.pill`), taken into the pages' own stylesheets and variables, light and dark.

All paths below are relative to the worktree, `/home/dani/Projects/caracole/.claude/worktrees/jump-to`. Never touch `/home/dani/Projects/caracole` itself but to read the mockups.

**Order:** 1 → 2 → 3, then two lanes: Tasks 4–5 (`library_assets/`) and Tasks 6–7 (`viewer/`) touch disjoint files and may run side by side; each lane's corpus regeneration runs alone (one heavy job at a time), and the second lane to finish regenerates again on the merged tree. Task 8 last.

## Global Constraints

- Test first: the failing test, then the code. Never a live request in a test. Python always through `nix develop -c pytest …` from the worktree root.
- Each task runs its targeted tests (the files it names, the conformance generators of the areas it regenerates, the Gradle test tasks of the modules it touches), never the whole suite; the full gates run once, in Task 8: `python3 -m tests.helpers.gates --out /home/dani/Projects/caracole/.claude/worktrees/jump-to/.superpowers/gates`.
- The laptop is shared: one heavy job at a time; `nice -n 19` before every suite, corpus and Gradle run.
- The phone agrees to the byte: a change to library_assets, the record, `viewer/` assets or anything the Kotlin side ports regenerates the corpus in the same commit, `CARACOLE_CORPUS=write nice -n 19 nix develop -c pytest -q -n 0 tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`, never edited by hand; the Kotlin side follows in the same task, `nice -n 19 nix develop ./android -c gradle -p android :viewer:testDebugUnitTest :server:testDebugUnitTest` (the touched modules) passing. After any Gradle use: `android/scripts/stop-all.sh --gradle`.
- `:core`, `:viewer`, `:server` call no JDK or ICU text API: folding is core's `Normalize.fold`, an ASCII digit is tested by its code, never `Char.isDigit()` or `lowercase()`.
- A ported function has every line run by a corpus record, or is named in `tests/conformance/unported.toml` (tests/test_corpus_coverage.py).
- Pages load nothing from the network; scripts build elements with `createElement`/`textContent`, never `innerHTML`; inline scripts and styles are allowed by hash (they follow where the code inlines them; the tests that pin them are regenerated, never loosened).
- `PAGES_VERSION` (src/caracole/viewer/page.py) goes 9 → 10 by hand in Task 6, once, its comment saying why; Task 7 ships in the same unreleased design and bumps nothing. tests/test_pages_design.py's `== 9` becomes `== 10` there.
- Words on screen are the spec's, no more ("too verbose" is the owner's note): "Every part", "+N", "In this song", "<Colour> in this song", "Harmony", "part 1 of 2", the screen reader's "Open the sheet at Chorus 1", "Parts with Axis", "The part before: …", "The next part: …", "Clear the marks".
- A part is opened by its place, never by its name.
- docs/usage.md and the AGENTS.md of each touched folder change in the same commit as the behaviour.
- Conventional commits scoped by area (`feat(viewer)`, `feat(library)`, `feat(progressions)`, `feat(android)`, `test(...)`, `docs(...)`); no Claude or AI attribution anywhere.
- `python -m tests.helpers.big_library measure --out <file>` (in `nix develop`, from the root, `nice -n 19`) before Task 3 and after Task 5; the page drawn and a card opened may not get slower than their noise.

## Review Focus

1. **A record from an older caracole, or one of odd types** (`at` missing, a string, negative, a bool; `part` no string). Its song's line and card say nothing of parts, its tile opens as today, and nothing throws. Pinned in Task 3 (`ODD_RECORDS` gain such sections) and Task 4.
2. **An address typed or kept by hand** (`#parts=99`, `parts=2,x,2,-1`, `part=7` not in `parts`, a `lens` of 200 characters or with `<b>`). Places that are no part drop; none left, the sheet opens as today and the three members leave the address; `lens` is text, cut at 40. Pinned in Task 6.
3. **A sheet whose notes before the song take its whole first section, or a section a lift cuts in two.** The notes have no `at`; both halves of a lifted section have the same `at`, and the part is listed once. Pinned in Task 2.
4. **Headings that collide** ("Chorus", "Chorus", "Chorus 2"; "Verse 1" twice; "chorus" and "CHORUS "; Chinese headings). Each name is its own and written as the sheet writes it. Pinned in Task 1.
5. **A filter whose song has no sheet tile, or whose sheet tile opens a PDF or a site.** The names still show; the tile is as today; the band's names are text, not chips. Pinned in Tasks 4 and 5.

---

### Task 1: A part's name

**Files:**
- Modify: `src/caracole/viewer/sections.py` (docstring: a paragraph "**A part's name**")
- Modify: `tests/test_conformance_harmony_read.py` (`section_records`: `part_names_of`; `test_every_branch_of_sections_is_in_the_vectors`)
- Modify: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/harmony/Sections.kt`, `android/viewer/src/testFixtures/kotlin/io/github/danielhp95/caracole/viewer/testing/replays/HarmonyReadReplay.kt`
- Test: `tests/test_viewer_sections.py`, `android/viewer/src/test/kotlin/io/github/danielhp95/caracole/viewer/harmony/SectionsTest.kt`
- Regenerated: `tests/conformance/vectors/harmony/sections.jsonl`

**Interfaces:**
- Produces: `sections.part_names(labels: Sequence[str | None]) -> list[str]`, one name a label, in order; Kotlin `Sections.partNames(labels: List<String?>): List<String>`.

The rules (the spec's "One new thing: a part"; the plan's calls in brackets):
- A label is no heading when it is None or blank after trimming: "Section N", N its place from 1.
- Two headings are the same when `fold(label.strip())` is. A heading alone stays as written [trimmed].
- A group of the same heading is numbered in order, each its own trimmed text, a space and its number: "Chorus 1", "Chorus 2".
- A group uses brackets, "Chorus (1)", when its heading ends in an ASCII digit, or when one of its plain names folds to the same as another part's name (a heading alone, or another group's plain name). [Names are compared folded. A bracketed name that still meets a heading written so by hand, "Chorus (1)", is left: the one case two parts may share a name; which part opens is its place.]

- [ ] **Step 1: Write the failing tests** in `tests/test_viewer_sections.py`

```python
def test_a_heading_alone_stays_as_written_and_repeated_ones_are_numbered():
    assert part_names(["Intro", "Chorus", "Verse 1", " chorus ", None, "CHORUS", ""]) == [
        "Intro", "Chorus 1", "Verse 1", "chorus 2", "Section 5", "CHORUS 3", "Section 7"]

def test_a_group_that_would_meet_another_name_or_ends_in_a_digit_takes_brackets():
    assert part_names(["Chorus", "Chorus", "Chorus 2"]) == ["Chorus (1)", "Chorus (2)", "Chorus 2"]
    assert part_names(["Verse 1", "Verse 1", "Bridge"]) == ["Verse 1 (1)", "Verse 1 (2)", "Bridge"]

def test_a_chinese_heading_is_never_turned_to_the_other_script():
    assert part_names(["副歌", "主歌", "副歌"]) == ["副歌 1", "主歌", "副歌 2"]

def test_every_name_is_its_own():
    names = part_names(["Chorus", "Chorus 1", "Chorus", "Bridge", "Bridge"])
    assert len({fold(n) for n in names}) == len(names)
```

- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_viewer_sections.py`. Expected: FAIL (`cannot import name 'part_names'`).
- [ ] **Step 3: Implement** `part_names` in `src/caracole/viewer/sections.py` (no Unicode class of the platform: the digit test is ASCII `0`–`9`), and its paragraph in the module docstring.
- [ ] **Step 4:** Run it again. Expected: PASS.
- [ ] **Step 5: Add `part_names_of`** to `section_records` (`{"fn": HELPER + "part_names_of", "args": [labels], "out": part_names(labels)}`) for the four tests' inputs and a few more (a lone None, an empty list, `"Verse2"`), and assert in `test_every_branch_of_sections_is_in_the_vectors` that the vectors hold a bracketed group, a "Section N" and a group of three. Regenerate the corpus (the Global Constraints' command).
- [ ] **Step 6: Port** `Sections.partNames` (folding with `Normalize.fold`), dispatch `part_names_of` in `HarmonyReadReplay.kt`, and add the four tests' cases to `SectionsTest.kt`. Run `nice -n 19 nix develop ./android -c gradle -p android :viewer:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 7: Commit** `feat(viewer): a part's name, from its heading, numbered where headings repeat; the phone's port` (the code, the tests, the regenerated vectors, `src/caracole/viewer/AGENTS.md`'s sections bullet).

### Task 2: The record keeps each section's part, read from the page's text

**Files:**
- Modify: `src/caracole/viewer/page.py` (two functions beside `_shown`), `src/caracole/progressions.py` (`sheet_progressions`, its docstring), `src/caracole/render.py:1775-1780` (`_render_sheet` → `_note_progressions`)
- Modify: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/sheet/SheetView.kt`, `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/progressions/Progressions.kt` (`sheetProgressions`), `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/render/internal/SongPass.kt:423` (records `shown`, as line 383 draws it)
- Test: `tests/test_progressions.py`, `tests/test_render_all.py`, `tests/test_conformance_viewer_version.py` (its sheets), `android/viewer/src/test/kotlin/io/github/danielhp95/caracole/viewer/progressions/ProgressionsTest.kt`
- Regenerated: `tests/conformance/vectors/viewer/progressions.jsonl` and every vector that holds a record

**Interfaces:**
- Consumes: `sections.part_names` (Task 1).
- Produces:
  - `page.section_places(sheet: Sheet) -> list[int | None]`: for each of `sheet.sections`, its place among `_shown(sheet)[1]`, None for a section the page shows as no part. [The plan's call for the spec's "left to the builder": with notes before the song, `sheet.sections[0]` is at 0 when `_shown` keeps a section after the notes, else None, and the later ones shift by one less.]
  - `page.part_names_of(sheet: Sheet) -> list[str]`: `part_names` of `_shown(sheet)[1]`'s labels; Kotlin `SheetView.sectionPlaces(sheet)`, `SheetView.partNames(sheet)`.
  - Each record section gains, right after `"section"`, `"at": int` and `"part": str` (its place and that place's name), both left out where the place is None. A lifted section's halves share one `at`; a filled section has its own `at`, never its source's.

- [ ] **Step 1: Write the failing tests** in `tests/test_progressions.py`. `NOTES_THEN_AXIS` is `AXIS` with three lines of notes and no heading before its Verse (what `page.preamble_section` folds); `LIFTED` a Verse, then a Chorus whose second half is the same loop a semitone up, as tests/test_viewer_keyread.py writes a lift.

```python
AXIS = ("{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
        "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n"
        "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n")

def test_each_section_keeps_its_part_and_that_parts_name():
    found = sheet_progressions(AXIS, "C major", "chords")["sections"]
    assert [(s["at"], s["part"]) for s in found] == [(0, "Verse"), (1, "Chorus 1"), (2, "Chorus 2"), (3, "Chorus 3")]
    assert list(found[0])[:3] == ["section", "at", "part"]

def test_notes_before_the_song_are_no_part_and_the_parts_count_after_them():
    found = sheet_progressions(NOTES_THEN_AXIS, "C major", "chords")["sections"]  # notes page.preamble_section folds
    assert "at" not in found[0] and "part" not in found[0]  # only where the notes take the whole first section
    assert [s["at"] for s in found[1:]] == [0, 1, 2, 3]

def test_a_lifted_sections_halves_share_its_part_and_a_filled_one_has_its_own():
    found = sheet_progressions(LIFTED, None)["sections"]  # a Chorus lifted a semitone halfway (keyread.find_lifts)
    assert [s["at"] for s in found if s["section"] == "Chorus"] == [1, 1] and found[2].get("lift") == 1
    filled = sheet_progressions(CHO + "{comment: Verse 2}\nwords alone\n", None)["sections"][-1]
    assert filled["filled"] is True and filled["at"] == 3 and filled["part"] == "Verse 2"
```

and in `tests/test_render_all.py`:

```python
def test_an_auto_sheet_from_youtube_records_its_parts_as_its_page_draws_them(conn, cfg):
    # the existing YouTube auto sheet test's song (test_an_auto_sheet_from_youtube_names_the_video_…):
    # every record section's "at" names a section.sec of sheet (auto).html, the same heading at that place
```

- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_progressions.py tests/test_render_all.py -k "part"`. Expected: FAIL (`KeyError: 'at'`).
- [ ] **Step 3: Implement** `section_places` and `part_names_of` in `page.py`; carry each part's sheet-section index through `sheet_progressions`' `parts` tuples and write `at`/`part`; in `render.py` `_render_sheet`, record `viewer_text or text` (the page's text), its docstring saying so.
- [ ] **Step 4:** Run the same command, then `nice -n 19 nix develop -c pytest -q tests/test_progressions.py tests/test_render_all.py tests/test_viewer_harmony.py`. Expected: PASS.
- [ ] **Step 5: Regenerate** the corpus; add to `tests/test_conformance_viewer_version.py`'s sheets the three new tests' sheets (notes before the song, a lift, a fill), so every new line of `sheet_progressions` runs in a record.
- [ ] **Step 6: Port** `SheetView.sectionPlaces`, `SheetView.partNames`, the record's `at`/`part` in `Progressions.sheetProgressions`, and `SongPass` recording the page's text; `ProgressionsTest.kt` gains the first test's case. Run `nice -n 19 nix develop ./android -c gradle -p android :viewer:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 7: Commit** `feat(progressions): each section of the record says its part, read from the text the page is drawn from; the phone's port` (with `src/caracole/AGENTS.md`'s render step and `android/AGENTS.md`'s version-progressions bullet in step).

### Task 3: The library's data says where each progression and colour is played

**Files:**
- Modify: `src/caracole/progressions.py` (`library_progressions`, new `library_parts`), `src/caracole/library_page.py:660-668` (cards) and its Progressions docstring paragraph
- Modify: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/progressions/Progressions.kt` (`library`, new `libraryParts`), `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/page/internal/cards/Cards.kt:97-105`
- Test: `tests/test_progressions.py`, `tests/test_library_page.py`, `tests/test_conformance_viewer_version.py` (`library_of`, new `library_parts_of`, `ODD_RECORDS`), `tests/test_conformance_cards.py`, `android/viewer/src/test/kotlin/io/github/danielhp95/caracole/viewer/progressions/ProgressionsTest.kt`, the cards' replay (`android/server/src/testFixtures/kotlin/io/github/danielhp95/caracole/server/testing/replays/CardsReplay.kt`)

**Interfaces:**
- Consumes: the record's `at`/`part` (Task 2).
- Produces (the data shapes Tasks 4 and 5 read):
  - `library_progressions` items: `{"key", "plays", "steps", "parts": [[at, name], …], "colours": [ids]}`. `parts` always (`[]` for a record with no `at`), in the song's order, each `at` once: the sections whose own key it is, those that play it within (`contains`), and for a name's key those of that name. `colours` (left out when none): the chip colours (base ids, `CHIPS`' order) of the sections that play it whole (own key, or the name's key).
  - `library_parts(conn) -> dict[int, dict[str, Any]]`: for a song whose record has any well-formed `at`: `{"colourParts": {id: [[at, name, key], …]}, "partCount": n}`; `colourParts` its chip colours in `CHIPS`' order, each the parts whose section has it (base id), in order, each `at` once [the plan's call: a lifted part's first half gives its `key`], `key` that section's own key; `partCount` the distinct `at`s of the record's sections. A song with none is absent.
  - Each card gains, after `"colours"`, `"colourParts"` and `"partCount"`, only for a song `library_parts` gives. [The plan's call: absent, not empty, to keep index.html small; JS reads absent as none.] The phone's card the same, from its own record, else the computer's card's members.
  - Kotlin: `Progressions.libraryParts(db: Db): Map<Long, JsonObject>`.

- [ ] **Step 0: Measure before.** `nice -n 19 nix develop -c python -m tests.helpers.big_library measure --out .superpowers/perf/jump-to-before.json` (on this commit, before any library change).
- [ ] **Step 1: Write the failing tests** in `tests/test_progressions.py` (with Task 2's `AXIS` rendered for one song)

```python
def test_each_progression_says_the_parts_that_play_it_and_their_colours(conn, cfg):
    items = {p["key"]: p for p in library_progressions(conn)[song.id]}
    assert items["I V vi IV"]["parts"] == [[0, "Verse"], [1, "Chorus 1"], [3, "Chorus 3"]]
    assert items["I V vi IV"]["colours"] == ["axis"]
    assert items["I IV"]["parts"] == [[2, "Chorus 2"]] and "colours" not in items["I IV"]

def test_each_song_says_where_each_colour_is_and_how_many_parts_it_has(conn, cfg):
    assert library_parts(conn)[song.id] == {
        "colourParts": {"axis": [[0, "Verse", "I V vi IV"], [1, "Chorus 1", "I V vi IV"], [3, "Chorus 3", "I V vi IV"]]},
        "partCount": 4}

def test_a_record_with_no_parts_gives_none(conn, cfg):  # Review Focus 1
    # records of an older caracole (no "at") and of odd types ("at": "1", -1, True, 1.5; "part": 3)
    assert all(p["parts"] == [] for p in library_progressions(conn)[old.id]) and old.id not in library_parts(conn)
```

and in `tests/test_library_page.py`, beside `test_each_song_carries_its_colours_that_are_chips_and_the_page_names_them`: a card's `colourParts` and `partCount` as above, and none on a song with no record.
- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_progressions.py tests/test_library_page.py -k "parts or colours"`. Expected: FAIL.
- [ ] **Step 3: Implement** `library_progressions`' `parts`/`colours`, `library_parts`, and the cards' members in `library_page.py`; a well-formed `at` is an `int` (never a `bool`) ≥ 0 with a `str` `part`.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5: Regenerate** the corpus: `library_of` records now hold the new members; add `library_parts_of(records)` beside `library_colours_of`; `ODD_RECORDS` gain the odd `at`/`part` sections. `tests/test_conformance_cards.py` checks the cards with the new members.
- [ ] **Step 6: Port** `Progressions.library`'s members and `libraryParts`, and Cards.kt's `colourParts`/`partCount` (its own, else `computer?.get(…)`, else absent); dispatch `library_parts_of` in `VersionReplay.kt`. Run `nice -n 19 nix develop ./android -c gradle -p android :viewer:testDebugUnitTest :server:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 7: Commit** `feat(progressions): each progression and colour of a song says the parts that play it; the phone's cards` (with `library_page.py`'s docstring, `src/caracole/AGENTS.md` and `android/AGENTS.md` in step).

### Task 4: 1A — the list under a filter names the parts and its sheet tile opens there

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`lineFor`, `render`'s lines, new helpers beside `progsOf`/`playsProg`), `src/caracole/library_assets/card.js` (`plays`: a hook to re-aim the sheet's button), `src/caracole/library_assets/rows.css` (`.line-parts`)
- Test: `tests/test_library_page.py`
- Docs: `docs/usage.md` (under the `#prog=`/`#colour=` table, ~line 2226), `src/caracole/library_assets/AGENTS.md`

**Interfaces:**
- Consumes: the cards' `progressions[].parts`, `colourParts`, `partCount` (Task 3).
- Produces (Task 5 uses them):
  - `partsOf(s) -> Array<[number, string]>`: under `state.prog`, every item `playsProg` matches (the key, or the same catalogue name), parts merged in the song's order, each place once; under `state.colour`, `colourParts[id]`'s `[at, name]`; under `state.like` or none, `[]`.
  - `partsWords(parts, count) -> string`: "Every part" when `parts.length === count`; up to three names joined " · "; more, the first two and " +N" ("Verse 1 · Chorus +2").
  - `lensWords() -> string`: `colourName(state.colour)`, or `progNumerals(state.prog)` (the filter's numerals, never its catalogue name).
  - `sheetAddress(href, places, at, words) -> string`, `at` a place among `places`: `href` + `#parts=0,1,3` + (`&part=<at>` unless `at` is `places[0]`) + `&lens=` + `encodeURIComponent(words)`. [The plan's call: commas unescaped, built by hand; the viewer reads either.]

The behaviour (spec 1A):
- Under `state.prog` or `state.colour` (never `state.like`), each song's line shows, under its title, `p.line-parts` (small capitals, the accent; no icon) with `partsWords`; nothing for a song whose `partsOf` is empty. Lines are cached (`lines`): the parts and the tile are re-drawn on each `render` when the lens changed, and cleared when it goes.
- The line's sheet button (card.js `plays`' `a.play[data-kind="sheet"]`) whose href is the sheet's own page (`.html`) gets `sheetAddress(href, places, places[0], lensWords())` and `aria-label`/`title` "Open the sheet at <first name>"; restored when the lens goes. Any other button (a PDF, a site) is as today. [The plan's call, from the mockup: under "Every part" the button opens as today, "Open the sheet": every part marked is no mark.]
- The line still opens the card; the line over the list is unchanged.

- [ ] **Step 1: Write the failing tests** in `tests/test_library_page.py` (a library of Task 2's `AXIS` song, one with five parts playing Axis, one with no `at`, one with no sheet tile)

```python
@in_chromium
def test_under_a_colour_each_line_names_the_parts_that_play_it(conn, cfg, tmp_path):
    dom = dump_dom(path, tmp_path, "#colour=axis")
    assert parts_on_line(dom, "Axis Song") == "Verse · Chorus 1 · Chorus 3"
    assert parts_on_line(dom, "Five Parts") == "Verse 1 · Chorus 1 +3"
    assert parts_on_line(dom, "Older Record") is None
    assert parts_on_line(dom, "No Tile") == "Chorus"  # Review Focus 5

@in_chromium
def test_the_lines_sheet_tile_opens_the_sheet_at_the_first_part_named(conn, cfg, tmp_path):
    dom = dump_dom(path, tmp_path, "#colour=axis")
    assert sheet_button(dom, "Axis Song")["href"].endswith("sheet.html#parts=0,1,3&lens=Axis")
    assert sheet_button(dom, "Axis Song")["aria-label"] == "Open the sheet at Verse"
    dom = dump_dom(path, tmp_path, "#prog=" + quote("I IV"))
    assert sheet_button(dom, "Axis Song")["href"].endswith("#parts=2&lens=I%E2%80%93IV")

@in_chromium
def test_every_part_says_so_and_a_like_or_no_filter_names_none(conn, cfg, tmp_path): ...

@in_chromium
def test_show_all_takes_the_parts_off_the_lines_and_the_tiles_address(conn, cfg, tmp_path): ...
```

- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_library_page.py -k "parts or tile_opens"`. Expected: FAIL.
- [ ] **Step 3: Implement** the helpers and the line's parts in `library.js`, the sheet button's re-aiming in `card.js`, `.line-parts` in `rows.css` from L-A's `.where`.
- [ ] **Step 4:** Run the same command, then `nice -n 19 nix develop -c pytest -q tests/test_library_page.py tests/test_library_card.py`. Expected: PASS.
- [ ] **Step 5: Regenerate** the corpus (library_assets changed); run `nice -n 19 nix develop ./android -c gradle -p android :server:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 6: Commit** `feat(library): under a progression's or colour's filter, each line names the parts that play it and its sheet opens at the first` (with docs/usage.md and library_assets/AGENTS.md).

### Task 5: 2A — the card's Harmony box and its band

**Files:**
- Modify: `src/caracole/library_assets/card.js` (`progressions` and `colours` give way to `harmony` and `band`), `src/caracole/library_assets/library.js` (`progressionsOf` and `coloursCard` give way to `harmonyOf`, new `bandOf`; `cardFor`), `src/caracole/library_assets/card.css`
- Test: `tests/test_library_card.py` (the four progression and colour tests there change with it), `tests/test_library_page.py` (`test_the_progression_line_and_a_songs_progressions_fit_a_touch_phone`), `tests/test_library_card_place.py`
- Docs: `docs/usage.md`, `src/caracole/library_assets/AGENTS.md`

**Interfaces:**
- Consumes: Task 4's `partsOf`, `lensWords`, `sheetAddress`; the cards' data (Task 3).
- Produces:
  - `card.harmony({ progs: [{ text, said, go, tags: [{ text, title, said, go }] }], colours: [{ text, title, said, go }], similar })`: `div.harmony`, label "Harmony"; each progression a chip as today's (`button.prog`, the magnifier, `prog-text`) followed by its tags, each its own `button.ctag` [the plan's call: chip and tags in one `span.prog-pair` that looks like one chip: a button never inside a button]; then the colour chips no item carries; then Similar songs, last. Four chips shown, the rest behind "+N", the progressions with a tag first (each group in the song's order), never hidden. `null` when it would be empty.
  - `card.band({ label, lines: [{ text, parts: [{ name, href, said }] }] })`: `div.band` at the card's top; a part with no `href` is text, not a link.
  - `bandOf(s)`: under `state.colour`: label "<colour name> in this song", a line a distinct `key` of `colourParts[id]` (in order of first part), its text that item's `plays` and " · <catalogue name>" where it has one; under `state.prog`: label "In this song", a line a matching item, its parts. The band's parts are exactly `partsOf(s)`; each part's `href` is `sheetAddress(sheetHref, allPlaces, at, lensWords())` (every part of the band marked, that one current), `null` where the song has no sheet page. None outside a filter, or with no parts. No "×N".

The behaviour (spec 2A):
- A tag's text is the colour's name alone; its `title` and `aria-label` are today's colour chip's ("Songs with Axis: often heard as …", and ", heard from the recording" on an auto song); pressed: `setLens("colour", id)`. The chip's body: `setProg(key)` as today.
- The band is drawn whenever the card shows, from the lens then: opened under `#colour=axis`, a band; after Show all, none. [The plan's call: the card re-draws its band on opening and on each `render` while it is open, as the line's parts do.] The laptop's card pane shows the same card.

- [ ] **Step 1: Write the failing tests** in `tests/test_library_card.py`

```python
@in_chromium
def test_one_harmony_box_its_progression_chip_carrying_its_colour_as_a_tag(conn, cfg, tmp_path):
    box = harmony_box(open_card(dom, "Axis Song"))
    assert box.label == "Harmony" and box.chips == ["I–V–vi–IV [Axis]", "I–IV"]
    assert box.tag("Axis")["aria-label"].startswith("Songs with Axis: often heard as ")

@in_chromium
def test_the_tag_finds_the_colour_and_the_chips_body_the_progression(conn, cfg, tmp_path): ...  # #colour=axis, #prog=

@in_chromium
def test_a_progression_with_a_colour_is_never_behind_the_more_button(conn, cfg, tmp_path): ...  # six items, the coloured fifth

@in_chromium
def test_an_auto_songs_tag_says_heard_in_its_tooltip_alone(conn, cfg, tmp_path):
    assert tag.text == "Axis" and "heard from the recording" in tag["title"]

@in_chromium
def test_under_a_colour_the_cards_band_lists_the_parts_the_line_names(conn, cfg, tmp_path):
    band = band_of(open_card(dump_dom(path, tmp_path, "#colour=axis"), "Axis Song"))
    assert band.label == "Axis in this song"
    assert band.lines == [("I–V–vi–IV · the pop progression", ["Verse", "Chorus 1", "Chorus 3"])]
    assert band.href("Chorus 1").endswith("sheet.html#parts=0,1,3&part=1&lens=Axis")

@in_chromium
def test_no_band_without_a_filter_and_text_not_chips_without_a_sheet(conn, cfg, tmp_path): ...  # Review Focus 5
```

- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_library_card.py -k "harmony or band or tag"`. Expected: FAIL.
- [ ] **Step 3: Implement** `card.harmony`, `card.band`, `harmonyOf`, `bandOf`, and their CSS from Card-A's `.band`, `.part.sm`, `.ctag`, light and dark.
- [ ] **Step 4:** Run `nice -n 19 nix develop -c pytest -q tests/test_library_card.py tests/test_library_card_place.py tests/test_library_page.py`. Expected: PASS (the old Progressions/Colours tests rewritten to the Harmony box, none deleted without its case moved).
- [ ] **Step 5: Measure after.** `nice -n 19 nix develop -c python -m tests.helpers.big_library measure --out .superpowers/perf/jump-to-after.json`; the page drawn and a card opened within the before file's noise, else find why before committing. Put both numbers in the commit's body.
- [ ] **Step 6: Regenerate** the corpus; `nice -n 19 nix develop ./android -c gradle -p android :server:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 7: Commit** `feat(library): the card's Harmony box, a progression's colours as its tags, and under a filter a band of the parts that play it` (with docs/usage.md and library_assets/AGENTS.md).

### Task 6: 3A — the sheet opens at its marked parts and steps between them

**Files:**
- Modify: `src/caracole/viewer/page.py` (`_data`: `parts`; the pill's place in `_CONTROLS` or the body; `PAGES_VERSION = 10` and its comment), `src/caracole/viewer/viewer.js` (the found set, `adopt`'s neighbour, `save`, `drawHeadings`), `src/caracole/viewer/viewer.css`
- Modify: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/pages/internal/PageData.kt` (`parts`, after `shapes`, as page.py puts it)
- Test: new `tests/test_viewer_found.py` (browser tests, the helpers of `tests/test_viewer_harmony_tab.py`), `tests/test_pages_design.py` (`== 10`), `tests/test_viewer_reload.py`
- Docs: `docs/usage.md` (the sheet's address table and a short paragraph), `src/caracole/viewer/AGENTS.md`

**Interfaces:**
- Consumes: `page.part_names_of` (Task 2); the address Tasks 4 and 5 write.
- Produces:
  - The sheet's data gains `parts`: `part_names_of(sheet)`, always (a list, maybe empty), right after `shapes`.
  - In viewer.js, one found set, `found = { words: string, parts: number[], at: number } | null` (`at` an index into `parts`), never in `state` nor localStorage:
    - `foundOf(params) -> found | null`: `parts` read as `^\d+$` places below `data.parts.length`, each once, in the song's order; `part` its index there, else 0; `lens` cut at 40 code points (`Array.from`); null when no place is left. Read only outside a songbook (`!data.store`).
    - `setFound(next: found | null, scroll: "jump" | "step" | null)`: marks, tags, pill, address (`save()`).
  - `save()` keeps `parts`, `part` (only when `at > 0`) and `lens` (only when `words`) while `found` is set, and deletes all three when it is not; `vAddress` and the export's address never carry them.

The behaviour (spec 3A):
- Each part of the set: its `section.sec` gets `found` (a wash of the accent; the chorus's rule stays) and its heading a `span.found-tag` with `words` (`textContent`), after the heading's own text and before `.prog-of` (`drawHeadings` keeps that order).
- Opening with a set: scroll to the current part, its heading under the page's top bar (`scroll-margin-top` on `.sec.found`), no animation; a step scrolls smoothly unless `calm`.
- `#found-pill` (`role="group"`, `aria-label` "Parts with <words>", or "Parts" with none): "<words> · part i of n"; ‹ ("The part before: <name>") and › ("The next part: <name>") step and make current, each `disabled` and dimmed at its end, neither with one part; ✕ ("Clear the marks") clears the set. One line, the bar's surface and type, over the bottom bar; hidden while the Harmony pane shows, back when it closes; on another pane's top edge; hidden with the sheet when a pane covers it. [The plan's call: the pill is a child of the page body after `#bar`, placed by CSS; on a wide screen it sits over the sheet's column, not the rail.]
- "Current" is the last part gone to, never read from the scroll. Auto-scroll, playing along and a songbook are untouched.

- [ ] **Step 1: Write the failing tests** in `tests/test_viewer_found.py` (Task 2's `AXIS` sheet, built with `build_viewer`)

```python
@in_chromium
def test_the_address_marks_its_parts_and_opens_at_the_part_it_names(tmp_path):
    page = open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis")
    assert found_sections(page) == [0, 1, 3] and tags(page) == ["Axis", "Axis", "Axis"]
    assert heading_at_top(page) == "Chorus"  # the second section.sec, under the top bar
    assert pill(page) == "Axis · part 2 of 3"

@in_chromium
def test_the_pill_steps_to_the_next_part_and_the_address_follows(tmp_path):
    ...  # › → "part 3 of 3", › disabled, address part=3; ‹ twice → part 1, ‹ disabled, no part= in the address

@in_chromium
def test_clearing_the_marks_takes_them_and_the_three_members_off_the_address(tmp_path): ...

@in_chromium
def test_places_that_are_no_part_drop_and_none_left_opens_as_today(tmp_path):  # Review Focus 2
    for hash in ("#parts=99", "#parts=x", "#parts=", "#part=1&lens=Axis"):
        page = open_at(tmp_path, AXIS, hash)
        assert found_sections(page) == [] and pill(page) is None and address(page) == ""
    page = open_at(tmp_path, AXIS, "#parts=3,2,x,3,-1&part=7&lens=" + "<b>" + "A" * 60)
    assert found_sections(page) == [2, 3] and tags(page)[0] == "<b>" + "A" * 37 and pill_step(page) == 1

@in_chromium
def test_a_reload_keeps_the_marks_and_another_versions_link_carries_none(tmp_path): ...

@in_chromium
def test_one_part_has_no_arrows_and_the_pill_hides_while_harmony_shows(tmp_path): ...

def test_the_sheets_data_names_its_parts():
    assert song_data(build_viewer(AXIS))["parts"] == ["Verse", "Chorus 1", "Chorus 2", "Chorus 3"]
```

- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_viewer_found.py`. Expected: FAIL.
- [ ] **Step 3: Implement** `parts` in `_data`, the found set and pill in viewer.js, their CSS from Sheet-A's `.sec.found`, `.tag` and `.pill`; `PAGES_VERSION = 10` ("10: a sheet opened at a progression's parts marks them and steps between them; the Harmony tab a row a progression, its parts as chips (2026-12-10)"), `tests/test_pages_design.py` to `== 10`.
- [ ] **Step 4:** Run `nice -n 19 nix develop -c pytest -q tests/test_viewer_found.py tests/test_pages_design.py tests/test_viewer_reload.py tests/test_viewer_harmony_tab.py tests/test_render_all.py`. Expected: PASS.
- [ ] **Step 5: Regenerate** the corpus (page.json's `PAGES_VERSION`, the pages' data and assets); port `parts` in `PageData.kt`. Run `nice -n 19 nix develop ./android -c gradle -p android :viewer:testDebugUnitTest :server:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 6: Commit** `feat(viewer): a sheet opened at a progression's parts marks them and steps between them (PAGES_VERSION 10)` (with docs/usage.md and viewer/AGENTS.md).

### Task 7: 4B — the Harmony tab, a row a progression, its parts as chips

**Files:**
- Modify: `src/caracole/viewer/viewer.js` (`harmonyPane`, `drawPlaying`, `sectionName` reads `data.parts`), `src/caracole/viewer/viewer.css`
- Test: `tests/test_viewer_harmony_tab.py` (its row-a-section tests become row-a-progression ones: `test_on_a_phone_the_harmony_tab_lists_each_sections_progression`, `test_a_section_tapped_in_the_tab_comes_into_view`, `test_a_sheet_with_no_headings_has_one_section_to_list`, `test_a_link_focused_in_the_tab_keeps_the_focus_though_the_tab_is_drawn_anew`), `tests/test_viewer_found.py`
- Docs: `docs/usage.md` (Harmony, ~line 2466), `src/caracole/viewer/AGENTS.md` (the Harmony bullets)

**Interfaces:**
- Consumes: `data.parts`, `setFound` (Task 6); `table("progressions")` rows as today (`[n, numerals, repeats, name, ending, key, chords, variations, contains, colours]`).
- Produces: the pane's `li.prog` a row a group of rows whose `numerals.join(" ")` agree, in order of each group's first part; `data-f`: `prog-play:<g>`, `prog-songs:<g>`, `prog-named:<g>:<j>`, `prog-col:<g>:<j>`, and `part:<n>` for a part chip (`g` the group's first part's place).

The behaviour (spec 4B):
- A row: the numerals, "×N" (and its variations) only where every part of the row has the same repeats and variations [the plan's call: variations must agree too]; one muted line of what today's row says (colours with what each is often heard as, its catalogue name, what it contains, how it ends), the parts' own where they agree, else the first part's; the part chips (`button.part.sm`, no arrow, each the part's name from `data.parts`); then the links as today. ▶ plays the row's first part.
- A part chip pressed: `setFound({ words: first colour's name, else numerals joined "–", parts: the row's places, at: its index }, "jump")`; the pane stays at its height.
- Chips lit: [the plan's call, the spec saying both "its chip is lit" and "lights the chips of its parts"] every chip whose place is in the found set is lit (filled in the accent, `aria-pressed="true"`), whichever row holds it, and the current one carries `aria-current="true"`.
- The key's line, the neck, the tempo and "No chords we can read." are unchanged.

- [ ] **Step 1: Write the failing tests** in `tests/test_viewer_harmony_tab.py`

```python
@in_chromium
def test_a_row_a_progression_its_parts_as_chips(tmp_path):
    rows = harmony_rows(open_harmony(tmp_path, AXIS))
    assert [r.numerals for r in rows] == ["vi–IV–I–V ×2", "I–V–vi–IV ×2", "I–IV"]  # numerals as shown: two rows
    assert [r.parts for r in rows] == [["Verse"], ["Chorus 1", "Chorus 3"], ["Chorus 2"]]

@in_chromium
def test_repeats_that_differ_between_parts_show_no_times(tmp_path): ...

@in_chromium
def test_a_part_chip_marks_its_rows_parts_and_goes_to_it(tmp_path):
    page = press_part(open_harmony(tmp_path, AXIS), "Chorus 3")
    assert found_sections(page) == [1, 3] and tags(page) == ["Axis", "Axis"]
    assert lit_chips(page) == ["Chorus 1", "Chorus 3"] and current_chip(page) == "Chorus 3"
    assert "parts=1,3&part=3&lens=Axis" in address(page) and pill(page) is None  # hidden while Harmony shows

@in_chromium
def test_an_address_set_lights_its_chips_in_whichever_rows_hold_them(tmp_path): ...

@in_chromium
def test_play_plays_the_rows_first_part(tmp_path): ...
```

- [ ] **Step 2:** Run `nice -n 19 nix develop -c pytest -q tests/test_viewer_harmony_tab.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the grouped rows and part chips in `harmonyPane` and `drawPlaying` (it keys `li` by its group), the chips' CSS from Harmony-B.
- [ ] **Step 4:** Run `nice -n 19 nix develop -c pytest -q tests/test_viewer_harmony_tab.py tests/test_viewer_found.py tests/test_viewer_reload.py`. Expected: PASS.
- [ ] **Step 5: Regenerate** the corpus (viewer.js); `nice -n 19 nix develop ./android -c gradle -p android :viewer:testDebugUnitTest`, then `android/scripts/stop-all.sh --gradle`. Expected: PASS.
- [ ] **Step 6: Commit** `feat(viewer): the Harmony tab lists each progression once, its parts as chips that mark them and go there` (with docs/usage.md and viewer/AGENTS.md).

### Task 8: The gates

**Files:** none but what a gate's failure needs.

- [ ] **Step 1:** If the two lanes ran side by side, regenerate the corpus on the merged tree (twice if `vectors/search/fixtures/` or `page/icon.json` changed) and commit any difference as `test(conformance): the corpus regenerated on the merged tree`.
- [ ] **Step 2:** Run `nice -n 19 python3 -m tests.helpers.gates --out /home/dani/Projects/caracole/.claude/worktrees/jump-to/.superpowers/gates`. Expected: every gate it names exits 0 (the suite, the Android unit tests, the e2e for the corpus).
- [ ] **Step 3:** Fix any failure test first in the task's own area, re-run that gate, commit with the area's scope.
- [ ] **Step 4:** `android/scripts/stop-all.sh --gradle`; check that no emulator, adb server or Gradle daemon of this branch is left.
- [ ] **Step 5:** Report the before and after `big_library` numbers, the gates' times, and the spec's "Calls caracole made" list for the owner, beside the plan's calls above.
