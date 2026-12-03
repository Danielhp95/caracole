# Clean design before 1.0: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** build the spec's decisions for 1.0, a stage at a time: first the speed of a render on a wide screen (stage 0,
done), then one vocabulary, the sheet viewer, the Guitar Pro page, the library page and the phone's native side.

**Architecture:** each stage changes the files that own what it changes, on a branch of its own off main. The pages are
written once, in Python, JS and CSS, and the phone shows the same bytes: it inlines the scripts and styles, ports the
markup in Kotlin, and the conformance corpus holds the two equal, so a task that moves a page's bytes regenerates the
corpus and runs the phone's JVM tests in the same commit. Stage 0 changed one function, viewer.js's `layout()`.
Stages 4 and 5 meet at one hand-off between the page and the app, named in Tasks 4.3, 4.5 and 5.1.

**Tech Stack:** Python 3.14 (the pages), plain JS and CSS (inlined, allowed by their hash, no `innerHTML`), Kotlin (the
phone: `:core`, `:viewer`, `:server`, `:app`, framework views alone), pytest with headless Chromium (helpers.browser,
helpers.chromium), the conformance corpus, Gradle's JVM tests, device tests through `android/scripts/device-test.sh`.

**Spec:** [2026-12-03-clean-design-before-1.0.md](../specs/2026-12-03-clean-design-before-1.0.md), in
docs/superpowers/specs/: section 11 for stage 0, sections 1 to 9 for the others.

## The stages

| Stage | The spec's sections | Planned |
|---|---|---|
| 0. Speed on a wide screen | 11 | Task 1: done, merged into main as ea7ccda9 (3 December) |
| 1. Words | 6, 7's first repair, 9.13 | Tasks 1.1 to 1.9 |
| 2. The sheet viewer and the harmonica tab's page | 1, 2, 9.1, 9.2, 9.14 | Tasks 2.1 to 2.10 |
| 3. The Guitar Pro page | 3, 9.3 | Tasks 3.1 to 3.5 |
| 4. The library page | 4.1, 4.2, the page's side of 4.4 and 4.6, 9.5, 9.10, 9.11 | Tasks 4.1 to 4.6 |
| 5. The native side | 4.5, 5, the phone's side of 4.4 and 4.6, 9.4, 9.6 to 9.9, 9.12 | Tasks 5.1 to 5.8 |

Stage 0 landed first and alone. Stage 1 goes next, alone: it touches strings in every folder. Stages 2, 3 and 4
touch different folders and can run side by side once stage 1 is merged. Stage 5 comes after stage 4, whose message
and Getting started card it feeds. Each stage ends in its own gates and its own list of rulings: the points where the
spec left a choice and the plan made it, each the owner's to overrule.

## Global Constraints

- **The layout does not change.** For every song, window and text size, `html[data-columns]`, the sheet's box, each
  section's box and each chord column's `min-width` are what main gives.
- A count the tests rule out is never one that would show the song whole: both keep to the safe side (`TALL_SURE`
  0.9 of the height; `BREAK_EM` 3 em a column's break). A count they do not rule out is laid out and measured as on
  main.
- Pages load nothing from the network; no `innerHTML`; the inline script's hash is the page builders', never typed.
- The phone agrees to the byte: the corpus regenerated in the same commit
  (`CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`), and
  `nix develop ./android -c gradle -p android test -x testReleaseUnitTest` passing.
- Always through `nix develop`. One heavy job at a time. Nothing left running (`android/scripts/stop-all.sh --gradle`
  after Gradle).
- Conventional commits; no AI attribution; the owner's untracked files untouched.
- Subagents, each implementer of a task and each reviewer among them, run on Opus 5.5 at medium effort (the owner's
  word of 2026-12-03).
- **The hand-off between the page and the app** (stages 4 and 5) is one: the app says a message by calling
  `window.caracoleMessage.say(text, label, href)` and marks a step by `window.caracoleStart.done(name)`; the page
  reaches the app by links under `/app/` (`/app/sync`, `/app/settings?card=computer`, `/app/catalogues`); the Getting
  started card reads `server.start` = `{"steps": [...], "done": {...}, "size": …, "go": {...}}`, its words in library.js.
  No JavaScript bridge, no window event, no route for Hide.

## Review Focus

Stage 0:

1. **Firefox, where it was slow.** The suite runs in Chromium, which was never slow enough to notice. Step 8 times
   the press in Firefox, on the owner's longest song.
2. **A song that reads in columns still does.** The tests must rule out no count that works: `test_viewer_layout.py`'s
   own tests of two, three and more columns, of Chinese with pinyin and of a songbook's song pass unchanged (step 5),
   and step 7 compares every song's layout with main's.
3. **The page stays where it was.** Measuring must not scroll it:
   `test_measuring_the_columns_never_moves_the_page`, unchanged.
4. **A song not ruled out at first sight.** One whose lines wrap many times is short by its count of lines and tall
   in fact: the second test, in one column at the columns' size, catches it. Task 1's second test.
5. **The page never rests in columns nobody measures.** `data-columns` above 1 with the sheet let go is a layout in
   columns at the next read. Both of Task 1's tests watch every state the page passes through.

Stages 1 to 5:

1. **A song filed after the page loaded.** The message's Open must still reach its card: Task 4.3's test with the
   live app.
2. **Two long instrument names.** "Sheet for: Baritone ukulele" beside "Showing: Harmonica" does not fit a row: the
   second menu goes under the first, both whole. Task 2.4's `test_a_long_pair_puts_showing_under_sheet_for`.
3. **A phone 320 px wide.** The card's foot (Task 4.2, its marks a row of their own) and the settings' Text line
   (Task 2.2) are both tried there.
4. **A clock change and a year's end.** "3 Dec, 14:05" in the device's own time, the year only when it is not this
   one: Task 1.6's vectors sit either side of both 2026 clock changes and of New Year, in four zones.
5. **Text at 200% and a screen 600 dp wide.** No test draws them: stage 5's gates end in a look on a device.

---

## Stage 0: Speed on a wide screen

### Task 1: `layout()` lays out no count the song's height rules out

**Files:**
- Modify: `src/caracole/viewer/viewer.js` (`layout()`; new beside it: `TALL_SURE`, `BREAK_EM`, `ONE_LARGER`,
  `songRoom()`, `mayShowWhole()`)
- Modify: `src/caracole/viewer/AGENTS.md` (the **Columns** bullet)
- Modify: `tests/conformance/` (regenerated, never by hand)
- Test: `tests/test_viewer_layout.py`

**Interfaces:**
- Consumes: viewer.js's own `fit()`, `fitIn(px)`, `widest()`, `toolbarRoom()`, `MOST_COLUMNS`, `COLUMN_EM`,
  `state.fs`, `sheetEl`, `doc`; viewer.css's `:root[data-columns="2"] .sheet { column-count: 2; column-gap: … }`
  (the gap is how the script now asks whether columns are offered) and `calc(var(--fs) + 3px)` (`ONE_LARGER`).
- Produces: `layout()` as before for its callers: `html[data-columns]` "1" to "5", the sheet fitted, the scroll kept.

- [x] **Step 1: Write the failing tests.** In `tests/test_viewer_layout.py`, before
  `test_a_songbooks_song_takes_as_many_columns_as_it_takes`:

```python
# Each state the page passed through while it was drawn again, in order: [html's data-columns, the sheet's own
# column-count ("1" while the script holds it in one column, else "")], rebuilt from a MutationObserver's records of
# the two attributes (each record's new value is the next one's old value, or what the attribute holds now).
WATCH = """(() => {
  const doc = document.documentElement, sheet = document.getElementById("sheet");
  const records = [];
  const seen = new MutationObserver((list) => records.push(...list));
  seen.observe(doc, {attributes: true, attributeFilter: ["data-columns"], attributeOldValue: true});
  seen.observe(sheet, {attributes: true, attributeFilter: ["style"], attributeOldValue: true});
  window.caracoleStates = () => {
    records.push(...seen.takeRecords());
    const now = {"data-columns": doc.getAttribute("data-columns"), style: sheet.getAttribute("style") || ""};
    const after = [], next = {};
    for (let i = records.length - 1; i >= 0; i--) {
      const name = records[i].attributeName;
      after[i] = name in next ? next[name] : now[name];
      next[name] = records[i].oldValue;
    }
    const state = {"data-columns": "data-columns" in next ? next["data-columns"] : now["data-columns"],
                   style: "style" in next ? next.style : now.style};
    return records.map((r, i) => {
      state[r.attributeName] = after[i];
      return [state["data-columns"], /column-count:\\s*1\\b/.test(state.style || "") ? "1" : ""];
    });
  };
})()"""
# Drawn again three ways: the rail of necks hidden, shown, and the key a semitone up.
AGAIN = ("necks-toggle", "necks-toggle", "t-up")


def test_a_song_too_long_for_any_count_is_drawn_again_without_leaving_one_column(tmp_path):
    # Laying a song out in columns is what a browser does slowest (Firefox: 60 to 80 ms a count for 150 lines), and
    # every render asked for it, count after count, to learn that a song ten windows tall fits none. Its lines, each
    # on one row at the columns' smaller size, are taller than five windows: no count is asked for at all.
    long = "{title: Long Song}\n{artist: The Placeholders}\n" + "".join(
        f"{{comment: Verse {n}}}\n[G]Made up words [D]for verse {n},\n[Em]a line that [C]goes on\n"
        f"[G]and another [D]one after it,\n[Em]until the [C]verse ends\n\n" for n in range(1, 61))
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        tab = opened(browser, build_viewer(long), tmp_path)
        before = tab.eval(LAYOUT) | {"columns": tab.eval("document.documentElement.dataset.columns")}
        tab.eval(WATCH)
        for control in AGAIN:
            tab.eval(f"document.getElementById('{control}').click()")
        states = tab.eval("window.caracoleStates()")
    assert before["columns"] == "1" and before["font"] == 18 + 3, before  # one column's text, 3 px over the columns'
    assert states and all(columns == "1" for columns, _ in states), states


def test_a_count_the_songs_height_rules_out_is_never_laid_out(tmp_path):
    # A song of few lines, each so long it wraps many times: its lines on one row each would fit five windows, so
    # it is measured in one column at the columns' size (data-columns 2, the sheet held in one), and there it is
    # taller than five windows: no count is laid out, and the page is never in columns the sheet isn't held out of.
    words = " ".join(["made up words that run along the line for a while"] * 18)
    wrapping = "{title: Wrapping Song}\n{artist: The Placeholders}\n" + "".join(
        f"{{comment: Verse {n}}}\n" + "".join(f"[G]{words} [D]{words}\n" for _ in range(4)) + "\n" for n in range(1, 9))
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        tab = opened(browser, build_viewer(wrapping), tmp_path)
        before = tab.eval("document.documentElement.dataset.columns")
        tab.eval(WATCH)
        for control in AGAIN:
            tab.eval(f"document.getElementById('{control}').click()")
        states = tab.eval("window.caracoleStates()")
    assert before == "1", before
    assert ["2", "1"] in states, states  # measured at the columns' size, in one column
    assert not [s for s in states if s[0] != "1" and s[1] != "1"], states
```

- [x] **Step 2: Run them to see them fail.**

Run: `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_layout.py -k "too_long_for_any_count or rules_out"`
Expected: 2 failed. The first prints states that leave one column, `[['2', ''], ['2', '1'], ['2', ''], ['2', ''],
['3', ''], ['4', ''], ...]`; the second fails on its last assertion.

- [x] **Step 3: Replace `layout()`.** In `src/caracole/viewer/viewer.js`, the whole of `const layout = () => { … };`
  (it ends before `let fitting = 0;`) becomes:

```js
  // Laying a song out in columns to see whether they show it whole is what a browser does slowest (Firefox: 60 to
  // 80 ms a count for a song of 150 lines, at every render), and most songs are far too long for any count. So a
  // count is laid out only where the song's height doesn't rule it out, by two tests on the safe side (TALL_SURE of
  // the height): one a count rules out is never one that would show the song whole.
  const TALL_SURE = 0.9;
  const BREAK_EM = 3;  // the margin a column's break may drop between two sections, at most
  const ONE_LARGER = 3;  // px: one column's text over the columns' (viewer.css, `calc(var(--fs) + 3px)`)
  // The window's height for the song: less the room the page keeps at its foot and, from 1200 px, the toolbar's.
  const songRoom = () => {
    const page = sheetEl.closest(".page") || document.body;
    return window.innerHeight - (parseFloat(getComputedStyle(page).paddingBottom) || 0) - toolbarRoom();
  };
  // Whether any count could show the song whole, read from its one column as it stands, with nothing laid out
  // again: each of its lines on one row (a line of words, one line of text; a line with chords, its first chord's
  // column), at the smaller size the columns are read in, is the least the song can be tall in any columns.
  const mayShowWhole = () => {
    const text = parseFloat(getComputedStyle(sheetEl).lineHeight) || 0;
    let least = 0;
    for (const line of sheetEl.querySelectorAll(".sec > .l")) {
      if (!line.getClientRects().length) continue;  // folded away
      const chord = line.querySelector(".s");
      least += Math.max(text, chord ? chord.getBoundingClientRect().height : 0);
    }
    return least * (state.fs / (state.fs + ONE_LARGER)) * TALL_SURE <= MOST_COLUMNS * songRoom();
  };
  const layout = () => {
    const y = window.scrollY;
    let count = 1;
    // One column first, where most songs stay: fitted at the reader's larger size.
    sheetEl.style.columnCount = "";
    doc.dataset.columns = "1";
    fit();
    if (mayShowWhole()) {
      // The sheet held in one column while the stylesheet is asked: asking lays out no columns.
      sheetEl.style.columnCount = "1";
      doc.dataset.columns = "2";
      if (getComputedStyle(sheetEl).columnGap !== "normal") {  // offered here (viewer.css gives two columns their gap)
        // The page's width for columns, the song across it in one at the reader's own size: its lines measured there.
        fit();
        const one = sheetEl.getBoundingClientRect();
        const em = parseFloat(getComputedStyle(sheetEl).fontSize);
        const room = songRoom();
        // n columns, narrower than this one, share its height at best evenly.
        const never = (n) => one.height * TALL_SURE - (n - 1) * BREAK_EM * em > n * room;
        if (!never(MOST_COLUMNS)) {
          const line = widest();
          const width = one.width;
          const least = Math.min(COLUMN_EM[1] * em, Math.max(COLUMN_EM[0] * em, line));
          for (let n = 2; n <= MOST_COLUMNS; n++) {
            if (never(n)) continue;
            sheetEl.style.columnCount = "1";
            doc.dataset.columns = String(n);
            const gap = parseFloat(getComputedStyle(sheetEl).columnGap) || 0;
            const column = (width - (n - 1) * gap) / n;
            if (column < least - 0.5) break;  // n such columns don't fit side by side
            if (line > column) fitIn(column);  // its long lines wrap in these: their chords fitted where they wrap
            sheetEl.style.columnCount = "";
            const box = sheetEl.getBoundingClientRect();
            const end = sheetEl.lastElementChild && sheetEl.lastElementChild.lastElementChild;
            const last = box.left + (n - 1) * (box.width + gap) / n;  // where the last column starts
            if (end && end.getBoundingClientRect().left > last - gap / 2 && box.height <= room) {
              count = n;
              break;
            }
          }
        }
      }
      // Back in one column before the sheet is let go: the page is in columns only while a count is measured.
      if (count === 1) doc.dataset.columns = "1";
      sheetEl.style.columnCount = "";
      if (count === 1) fit();
    }
    // Columns are shorter than one: measuring them may have moved the page. Back to where it was.
    if (window.scrollY !== y) window.scrollTo(0, y);
  };
```

- [x] **Step 4: Run the two tests.**

Run: the command of step 2.
Expected: 2 passed.

- [x] **Step 5: Run the viewer's tests.**

Run: `nix develop -c pytest -q -n 6 tests/test_viewer_*.py`
Expected: 2123 passed (2121 before, and the two new ones).

- [x] **Step 6: Say it where the folder's notes say the rest.** In `src/caracole/viewer/AGENTS.md`, at the end of the
  **Columns** bullet (after "never in balanced columns."), add:

```
  A count is laid out only where the song's height doesn't rule it out (`mayShowWhole()`: its lines, each on one
  row at the columns' size, within `MOST_COLUMNS` windows, read from the one column as it stands; then `never(n)`:
  its height in one column at that size within `n` windows), each on the safe side (`TALL_SURE`, `BREAK_EM`): a
  browser lays columns out slowly (Firefox: 60 to 80 ms a count for 150 lines) and `layout()` runs at every render,
  so a long song never leaves one column, and the page is in columns only while a count is measured
  (test_viewer_layout.py's two tests of the states it passes through).
```

- [x] **Step 7: Compare every layout with main's.** On the owner's laptop, with the scripts and their README in
  `.superpowers/perf/2026-12-03-wide-screen-render/`: the songs' ChordPro into a temporary folder (`fetch_songs.py`,
  from the laptop's own caracole, read-only), each one's page built with main's `src/` and with the branch's
  (`build_pages.py`), then

Run: `nix develop -c python .superpowers/perf/2026-12-03-wide-screen-render/differ.py PAGES_MAIN PAGES_BRANCH`
Expected: `differences: 0`, the columns seen including 2, 3 and 4 (133 songs gave 1,862 states: 1,166 in one column,
393 in two, 247 in three, 56 in four).

- [x] **Step 8: Time it in Firefox.** The longest song's page from step 7, main's and the branch's, in one
  `omnibin-shell` with `geckodriver@0.37.0 --port 4455 &`:

Run: `python3 -I .superpowers/perf/2026-12-03-wide-screen-render/ff_files.py 4455 1920x1080 MAIN.html BRANCH.html`
Expected: main about 600 ms to show the rail and 450 to hide it; the branch under 60 ms for both (measured: 27 and
18). With `BTN_A=t-up BTN_B=t-down`, the key: main 600 to 850 ms, the branch under 60 (measured: 21).

- [x] **Step 9: Regenerate the corpus and run the phone's tests.**

Run: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, then
`nix develop ./android -c gradle -p android test -x testReleaseUnitTest`, then `android/scripts/stop-all.sh --gradle`
Expected: `git status --short` names files under `tests/conformance/` and the three files above, nothing else; Gradle
ends in BUILD SUCCESSFUL.

- [x] **Step 10: Run the gates and commit.**

Run: `python3 -m tests.helpers.gates`
Expected: every gate it names exits 0.

```bash
git add src/caracole/viewer/viewer.js src/caracole/viewer/AGENTS.md tests/test_viewer_layout.py tests/conformance
git commit -m "fix(viewer): a render lays out no columns the song's height rules out"
```

### Stage 0: left by its review

A fresh reviewer read the commit and found nothing that changes a layout. Four small points were set aside, the
owner's to take up or leave:

1. **The question the script asks the stylesheet.** It asks whether two columns have a gap (`columnGap !== "normal"`)
   where it asked for their count. The two agree today; a later `gap` on `.sheet` would read as columns offered below
   1100 px and in print. Ask `matchMedia("screen and (min-width: 1100px)")` instead.
2. **One fitting too many.** A song the first test lets through and that ends in one column is fitted three times
   where it was fitted twice: remember that the sheet is still fitted in one column, and skip the last.
3. **A first word of 35 em with no space** wraps inside its chord's column, which the first test takes whole: on a
   window over about 5,000 px wide, a song made of such lines could be ruled out wrongly. Take the column's first row.
4. **No test fails when a test of the height is too eager** (`TALL_SURE` at 1.0, the font's scaling dropped): the
   comparison of 1,862 states is not in the suite. Add a song just inside two columns and one just inside five that
   keep their count.

---

## Stage 1: Words

The spec's section 6, 7's first repair and 9.13: one name for each thing, in every string a person reads on the pages,
in the Journal, on the phone's screens and in a refusal. Code identifiers, routes (`#tab=requests`, `#tab=sync`),
JSON keys, CLI names (`caracole index`) and comments keep their names. A new test, `tests/test_vocabulary.py`, reads
every such string (Python constants but docstrings, JS and Kotlin literals outside comments, HTML text and labels,
strings.xml) and each task adds the rule for its term to it first, so the test names every hit before the code moves
and keeps them out after. Order: the guard and "library" (the most hits, and it sets the form), the Journal, Sync,
catalogues with "the scribe", then the dates (pages, then what the computer and the phone write), the chevron, the
labels, the documents. Most strings live twice, Python and Kotlin, held by the corpus: each task that moves one
regenerates it and runs the JVM tests in the same commit.

How the words reach the phone: **library_assets/** is copied byte for byte into `:server` at build time
(server/build.gradle.kts), so a JS, CSS or HTML change needs only the corpus (`vectors/web/library_page.json`,
`data/caracole/page/*.json`); **viewer/**'s JS and CSS are copied into `:viewer`, page.py's HTML ported in
`PageHtml.kt`; **web/*.py, get.py, staged.py, stamps.py and the commands' words** are retyped in Kotlin (`:server`'s
jobs/ and routes/, `:core`'s lookup/LookupWords.kt, sync/) and held by `vectors/web`, `lookup`, `songbook`: change
both, regenerate, and the replays name what was missed; **strings.xml** is the phone's alone.

Commands used below:
- `TEST`: `nix develop -c pytest -q -n 0 -p no:rerunfailures <paths>`
- `CORPUS`: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`
- `PHONE`: `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`, then `android/scripts/stop-all.sh --gradle`

### Task 1.1: The guard, and "library" for the logbook and the book

**Files:**
- Create: `tests/test_vocabulary.py`
- Modify (the 48 files that hold such a string today, `grep -rlIiE "logbook|(the|your) book\b" src android/*/src/main`):
  library_assets/rows.js, library.js, songbooks.js, sites.js, requests.js; web/status.py, jobs.py, jobs_routes.py,
  app.py, remove_routes.py, offline_routes.py, search_routes.py, songbooks.py, harmonica_routes.py, guitar_routes.py,
  versions_routes.py, export_routes.py, outcome.py; get.py, staged.py, youtube_sheet.py, transcribe_job.py,
  lyrics_pick.py, versions_cmd.py, audio_store.py, songbook.py, library_page.py, commands/lyrics.py; their Kotlin
  twins in `:server` (jobs/Commands.kt, Status.kt, PhoneKinds.kt, routes/, pages/, http/App.kt, files/LibraryFiles.kt,
  songbooks/SongbookEntries.kt, lookups/BackupRunner.kt) and `:core` (lookup/LookupWords.kt, internal/LookupRun.kt,
  sites/LyricsPickCommands.kt, VersionsCommands.kt); strings.xml (`offline_note`, `no_cookie`, `backups_hint`)
- Test (pin the old words today): 23 Python files and 19 Kotlin ones,
  `grep -rlIiE "logbook|(the|your) book\b" tests/*.py android/*/src/test android/*/src/testFixtures android/*/src/androidTest`
  (test_web_status.py, test_web_outcome.py, test_conformance_web.py, BackupRunnerTest.kt and JobViewsTest.kt the most)
- Modify: `tests/conformance/` (regenerated)

**Interfaces:**
- `tests/test_vocabulary.py`: `ROOT = Path(__file__).resolve().parents[1]`; `SAID = ("src/caracole/**/*.py",
  "src/caracole/**/*.js", "src/caracole/**/*.html", "android/*/src/main/kotlin/**/*.kt",
  "android/app/src/main/res/values/strings.xml")`; `PAGES = ("src/caracole/library_assets/*", "src/caracole/web/*",
  "src/caracole/library_page.py", "android/server/src/main/kotlin/**/*.kt", "android/app/src/main/kotlin/**/*.kt",
  "android/app/src/main/res/values/strings.xml")`; `RULES: dict[str, tuple[str, tuple[str, ...]]]`, a rule's name to
  its pattern and globs; `said(path: Path) -> Iterator[tuple[int, str]]`: a `.py` file's `ast.Constant` strings (the
  parts of f-strings too) but those of an `ast.Expr` statement (docstrings, bare strings); a `.js` or `.kt` file's
  `"…"`, `'…'` (JS) and `` `…` `` (JS) literals on lines whose stripped start is not `//`, `*` or `/*`; an `.html`
  file's text between tags and its `aria-label`, `title`, `placeholder` and `alt` values, `<!-- … -->` dropped;
  strings.xml's `<string>` and `<item>` texts, comments dropped. A missing folder (the package build has no android/)
  globs to nothing.
- New words: "logbook" and "book" (the library) become "library", the rest of each string as it is. So: "The
  library page" (the `pages` stage: get.py, jobs.py, youtube_sheet.py, transcribe_job.py, lyrics_pick.py,
  LookupWords.kt, Commands.kt ×6), "Writing the library page", `get.LIBRARY_PAGE = "the library shows it as it is
  now"`, `get.ADDED = "added to the library"`, "in the library" (the song stage, `youtube_sheet.IN_BOOK`),
  `songbook.MISSING_SONG = SongbookEntries.MISSING_SONG = "not in the library"`, `app.NO_SUCH_SONG = "That song isn't
  in the library."` (three Kotlin twins), "In your library" and "In your library as {display}." (rows.js ×13,
  library.js ×3, sites.js ×3, search_routes.py, LibraryRoutes.kt, LookupForms.kt), `status._WAITING = "waiting for
  the library"` with "Waiting for the library…" (status.py, library.js `WAITS` without "…"), "Adding to the library",
  "Removing from the library", `staged.LEFT = "{display} left the library while {making} (removed, or merged into a
  song of the same name)"`, "No such sheet in the library.", `audio_store.NOT_IN_BOOK = "{song} isn't in the library
  any more."`, BackupRunner.kt "Back up the library", "Backing up the library…", "Restore the library of {date}";
  strings.xml `no_cookie` "Couldn't set the page's cookie. The library can't open.", `backups_hint` "Copies of the
  phone's library, to restore from. Made by hand, every day and before each sync.", `offline_note` "the library".

- [ ] **Step 1:** Write `tests/test_vocabulary.py` with `said`, `RULES = {"library": (r"(?i)\blogbook\b|\b(?:the|your|phone's|phone\\'s) book\b", SAID)}`
  and `@pytest.mark.parametrize("rule", sorted(RULES))` `test_no_string_a_person_reads_says_an_old_word(rule)`:
  `hits = [f"{path.relative_to(ROOT)}:{line}: {text}" for glob in globs for path in sorted(ROOT.glob(glob)) for line,
  text in said(path) if re.search(pattern, text)]`, `assert hits == [], "\n".join(hits)`. Beside it
  `test_said_reads_strings_not_comments_or_docstrings(tmp_path)`: a `.py` with a docstring and a `# logbook` comment
  and `X = f"in the {where} logbook"` yields one hit, line 3; a `.kt` with `// the book` and `val s = "the book"`
  yields one; an `.html` with `<!-- logbook -->` and `<a title="logbook">x</a>` yields one.
- [ ] **Step 2:** `TEST tests/test_vocabulary.py`: the parser test passes; the rule fails, listing about 150 hits
  (`src/caracole/library_assets/rows.js:565: In your logbook` among them).
- [ ] **Step 3:** Write the words above in every file listed and in each test the grep names. Where "book" in a
  string means a songbook, write "songbook". A line `requests.jsonl` holds says what it said (no shim).
- [ ] **Step 4:** `TEST tests/test_vocabulary.py tests/test_web_status.py tests/test_web_outcome.py tests/test_requests_tab.py tests/test_web_songbooks.py tests/test_get.py`: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE`: BUILD SUCCESSFUL; `git status --short tests/conformance` lists the regenerated files.
- [ ] **Step 6:** Commit `feat(words): one name for the library, and a test that holds the pages' words`.

### Task 1.2: The Journal

**Files:**
- Modify: src/caracole/library_assets/requested.html, library.js (`serverAction`'s `going.title`),
  web/sync_file_routes.py (`WAITS`), commands/peer.py (1097), `:server` routes/SyncFileRoutes.kt (`WAITS`),
  RequestsRoutes.kt (52, a route's description), tests/test_vocabulary.py
- Test: tests/test_web_page.py (the tray), tests/test_web_sync_files.py, tests/test_requests_tab.py

**Interfaces:**
- requested.html: `<aside class="tray" id="tray" aria-label="Journal" hidden>`, `#tray-sum`'s first text "Journal".
- library.js: `going.title = "See it in the Journal"` (rows.js's words for its Details link).
- `sync_file_routes.WAITS = SyncFileRoutes.WAITS = "That file waits to be imported: cancel its request in the Journal first."`;
  peer.py's push "… ended {state}, in its Journal."; RequestsRoutes.kt "the Journal's requests, for the page's script (open)".
- The tray's count keeps its noun: "2 of 2 requests to go", "2 requests · done" (a Journal lists requests).

- [ ] **Step 1:** Add `RULES["journal"] = (r"\bRequests tab\b|\bYour requests\b|\bSee requests\b|^Requests$", PAGES + ("src/caracole/commands/peer.py",))`;
  in test_web_page.py's tray test add `assert page.js("document.getElementById('tray').getAttribute('aria-label')") == "Journal"`.
- [ ] **Step 2:** `TEST tests/test_vocabulary.py tests/test_web_page.py -k "journal or tray"`: fails on requested.html:5,
  requested.html:8, library.js:2112, sync_file_routes.py:82, peer.py:1097, SyncFileRoutes.kt:410, RequestsRoutes.kt:52.
- [ ] **Step 3:** Write the words above.
- [ ] **Step 4:** `TEST tests/test_vocabulary.py tests/test_web_page.py tests/test_web_sync_files.py tests/test_requests_tab.py`: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE`.
- [ ] **Step 6:** Commit `feat(words): the Journal, never "requests", in the tray and in a refusal`.

### Task 1.3: Sync, and "computer" on both sides

**Files:**
- Modify: src/caracole/library_assets/sync-tab.html, sync-panel.html, sync.js (lines 321, 705, 817), sync-words.js
  (`sides`); web/sync_routes.py (`shown`, line 500), web/peer_routes.py (line 198); android/server/…/routes/SyncRoutes.kt
  (lines 182, 205); android/app/…/Working.kt (`SHARE_WITH`); strings.xml (`export_hint`); tests/test_vocabulary.py
- Test: tests/test_sync_sheet.py (lines 494, 1540), tests/test_web_sync.py (443, 739), tests/test_library_tabs.py
  (its comment "Share last"), android/app/src/test/…/WorkingTest.kt (58, 142, 332, 348, 349)

**Interfaces:**
- sync-tab.html: the tab's text "Sync"; sync-panel.html: `<h2 class="visually-hidden">Sync</h2>`; the first panel
  `<span class="sync-icon" data-icon="tower"></span>Sync with a computer`; Export's line "This library in one file:
  for another computer, a phone, or to keep."; Import's line, and sync.js:321's, "A file a phone or a computer
  exported, synced as if its caracole were here." (sync.js's without the full stop, as today).
- sync-words.js `sides`: the branch for another caracole serve keeps its name and takes the icon `"tower"`, not `"rack"`.
- A sync's request: `f"Sync with {…}"` (sync_routes.py, peer_routes.py), `"Sync with ${…}"` (SyncRoutes.kt ×2);
  Working.kt `private const val SYNC_WITH = "Sync with "` in `SHARE_WITH`'s place; sync.js's two prefix patterns
  `/^Sync with /` and `/^Sync with (?:a file from )?/`.
- strings.xml `export_hint` "This library in one file: for another caracole, or to keep". "share" stays where it is
  Android's share sheet (`export_failed`, `export_readying`, ShareActivity).

- [ ] **Step 1:** Add `RULES["sync"] = (r"^Share$|\bShare with |\bSync with a server\b|\banother server\b|\ba server exported\b", PAGES)`;
  in test_sync_sheet.py the panels' heads become `["Sync with a computer", "Export", "Import a file"]` and the file's
  line `"A file a phone or a computer exported, synced as if its caracole were here"`; test_web_sync.py's two
  `f"Share with …"` become `f"Sync with …"`; add to tests/test_library_tabs.py
  `test_the_computers_fifth_tab_says_sync`: the served page's `#tab-sync` text is "Sync" and `#sync h2` "Sync".
- [ ] **Step 2:** `TEST tests/test_vocabulary.py tests/test_sync_sheet.py tests/test_web_sync.py tests/test_library_tabs.py`: fail on those strings.
- [ ] **Step 3:** Write the words and the icon above; WorkingTest.kt's five "Share with Daniel's library" become "Sync with Daniel's library".
- [ ] **Step 4:** Step 2's command: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE`.
- [ ] **Step 6:** Commit `feat(words): the Sync tab, and a computer on both sides of a sync`.

### Task 1.4: Site catalogues, the share page's sentence, and caracole for "the scribe"

**Files:**
- Modify: library_assets/rows.js, songbooks.js, sync-sheet.html, sync.js, sites.js, library.js (1938–1948);
  web/status.py, jobs.py, outcome.py, sync_routes.py, sync_file_routes.py, search_routes.py, peer_routes.py; get.py;
  commands/peer.py (`NO_INDEX`, `INDEXES_LEFT_OUT`, 656, 704, 1123); peer_push.py; `:server` jobs/Commands.kt,
  Status.kt, Outcomes.kt, routes/SyncFileRoutes.kt, SyncRoutes.kt, search/Looked.kt, ShareRoutes.kt, http/App.kt;
  `:core` lookup/LookupWords.kt, sync/SyncEngine.kt; strings.xml (`wifi_sync_hint`, `offline_note`, `backups_about`,
  `catalogues_date_failed`); tests/test_vocabulary.py
- Test: tests/test_web_sync.py, test_web_peer.py, test_web_status.py, test_peer_push.py, test_sync_words.py,
  test_web_outcome.py, test_conformance_web.py, test_conformance_audio_sheet.py, test_conformance_sync_routes.py;
  ShareRoutesTest.kt, SyncRoutesTest.kt, RoutingTest.kt, LocalServerTest.kt (`:server` and androidTest),
  PageRoutesTest.kt, SyncEngineTest.kt, FakeComputer.kt, LocalFilesTest.kt, PhoneEndToEndTest.kt

**Interfaces:**
- The rule: in what a person reads, a site's copy is its **catalogue**, the set the **site catalogues**: "index" →
  "catalogue", "indexes" → "catalogues" ("site catalogues" where no site is named), "Indexed" → "Catalogued". A
  command's name (`caracole index build`) stays, as in `UG_EMPTY = "Our copy of UG's catalogue is empty. Run caracole
  index build once (about 4 minutes)."`.
- So, among them: sync-sheet.html's part "Site catalogues"; sync.js's chip "Catalogues", `W.counted(many,
  "catalogue", "catalogues")`, "Catalogues not synced"; library.js "Look in the catalogue", title "Our copy of UG's
  catalogue, to pick from"; rows.js "Nothing in your songs or the site catalogues", " · catalogue empty"; sites.js
  "Catalogued", "Its catalogue"; "Updating the site catalogues" (status.py, jobs.py, Commands.kt, Status.kt);
  `outcome.py`/Outcomes.kt `"index": "Catalogues"`; `sync_routes.INDEXES_NEWER = "The site catalogues there are of a
  newer caracole: update this one to take them"` (and `INDEXES_OLDER`); `peer.NO_INDEX = "no site catalogue is newer
  on either side"`, `INDEXES_LEFT_OUT = "Site catalogues aren't synced this time"`; `get.MATCH_NOT_FOUND = "not in
  UG's catalogue"`; strings.xml "site catalogues" (×3) and "the catalogues are downloaded again" for "the indexes are
  imported again".
- The share page (7, row 2): `ShareRoutes.NO_INDEX = "No Ultimate Guitar catalogue on the phone yet: Settings ›
  Download the site catalogues brings it, or a sync with your computer."` (the button's own words, strings.xml
  `catalogues_download`).
- "the scribe" → caracole: "That push comes from this same caracole (same id): its database is a copy of ours. …"
  (peer_push.py, peer.py:1123); "The caracole at {address} is this one (same id, {me}): …" (peer.py:656,
  sync_routes.py, SyncEngine.kt), "The caracole at {address} is this one: nothing to take. …" (peer.py:704); the
  refusal's title "The same caracole" (sync_routes.py, SyncRoutes.kt); "Merging the other caracole's catalogue pages"
  (status.py, `jobs.INDEX_MERGE_STAGES`, Commands.kt, Status.kt, FakeComputer.kt); "Catalogue pages from another
  caracole" (jobs.py title and display, FakeComputer.kt); `get.NO_PDFS = "no PDFs on this caracole"`,
  `PAGES_MADE = "pages made; no PDFs on this caracole"` (LookupWords.kt twins); App.kt `"Not this app's caracole.\n"`.

- [ ] **Step 1:** Add `RULES["catalogues"] = (r"\b(?:site|sites'|the|offline) indexes\b|\bIndex(?:es|ed)\b|\b(?:its|UG's|LaCuerda's) index\b|\bin index\b|\bindex (?:empty|in part|pages)\b|\bno index is\b|Import indexes", PAGES + ("src/caracole/get.py", "src/caracole/sites.py", "src/caracole/commands/peer.py", "android/core/src/main/kotlin/**/lookup/LookupWords.kt"))`
  and `RULES["scribe"] = (r"(?i)\bscribe\b", SAID)`; ShareRoutesTest.kt asserts
  `"No Ultimate Guitar catalogue on the phone yet: Settings › Download the site catalogues" in html`; update the
  pinned tests above to the new words (test_sync_words.py: `W.counted(1204, "catalogue", "catalogues")` is
  "1,204 catalogues").
- [ ] **Step 2:** `TEST tests/test_vocabulary.py`: the two rules fail and name each line above.
- [ ] **Step 3:** Write the words above, Python and Kotlin alike.
- [ ] **Step 4:** `TEST tests/test_vocabulary.py tests/test_web_sync.py tests/test_web_peer.py tests/test_web_status.py tests/test_peer_push.py tests/test_sync_words.py tests/test_web_outcome.py tests/test_get.py`: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE` (the share page's test and the replays of `lookup/words.jsonl`, `web/queue.jsonl`,
  `web/job_views*.jsonl`, `web/outcome.jsonl`, `library/audio_sheet.json` among them).
- [ ] **Step 6:** Commit `feat(words): site catalogues wherever a person reads them, caracole for the scribe, and a share page that names Settings' own row`.

### Task 1.5: One date form on the pages

**Files:**
- Modify: src/caracole/library_assets/rows.js (top level, before `caracoleRows`; drop `shortDate`, `dayShort`),
  library.js (2205 and the foot, 3042–3043), songbooks.js (`dayOf`, 23 and 171), sync-words.js (`day`, `when`,
  `readOn`), sync.js (282, 309, 330, 331, 339, 837, 944, 1113)
- Test: tests/test_library_dates.py (create), tests/test_sync_words.py (its fixture loads rows.js first; 144–157),
  tests/test_library_card.py (1233–1250), tests/test_songbooks_tab.py, tests/test_sync_sheet.py, tests/test_library_page.py

**Interfaces:**
- rows.js, at the top level so every later script and a page with rows.js alone sees it:
  `const caracoleDay = (stamp, now = new Date()) => …` → "3 Dec", or "3 Dec 2025" when the year is not `now`'s;
  `const caracoleSaid = (stamp, now = new Date()) => …` → "3 Dec, 14:05" (the day as `caracoleDay` says it, then
  ", HH:MM"). Both read a stored time (ISO 8601, "2026-12-03T13:05:00Z") in this device's own zone, and a day alone
  ("2026-10-22") as that day with no zone and no time (`caracoleSaid` gives the day alone then). Anything else:
  `String(stamp || "").slice(0, 10)`; none: "". English months `["Jan", …, "Dec"]`, no locale API.
- Body (the zone rule is the one thing names do not fix):
  ```js
  const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(stamp || ""));
  const at = day ? new Date(Number(day[1]), Number(day[2]) - 1, Number(day[3])) : new Date(String(stamp || ""));
  if (!stamp || Number.isNaN(at.getTime())) return String(stamp || "").slice(0, 10);
  ```
  then the day `at.getDate() + " " + MONTHS[at.getMonth()]` and `" " + at.getFullYear()` unless it equals
  `now.getFullYear()`; `caracoleSaid` adds `", " + pad(at.getHours()) + ":" + pad(at.getMinutes())` unless `day`.
- Callers: the card's chip `caracoleDay(s.added)`; the removed badge `"Removed " + caracoleDay(gone.removed_at)`; a
  songbook "made " + `caracoleDay(b.changed)`; the foot `"Updated by caracole " + caracoleSaid(data.generated) + ". "`
  (no " UTC"); sync.js's `W.when(x)` → `caracoleSaid(x)`, `W.day(x)` → `caracoleDay(x)`; `readOn` keeps "today" and
  "yesterday", else `caracoleDay(stamp, today)`. sync-words.js's `day` and `when` leave its exports. `dayLong` (the
  chip's tooltip, "Added 22 October 2026") stays.

- [ ] **Step 1:** tests/test_library_dates.py, `test_one_date_form_in_this_devices_time(tmp_path)`: a page of rows.js
  alone in `helpers.browser.Browser`, asserting `caracoleSaid(new Date(2026, 11, 3, 14, 5).toISOString(), new Date(2026, 11, 10))
  === "3 Dec, 14:05"`, the same with `new Date(2025, 11, 3, 14, 5)` → "3 Dec 2025, 14:05", `caracoleDay("2026-10-22",
  new Date(2026, 11, 1)) === "22 Oct"`, `caracoleDay("2025-10-22", new Date(2026, 11, 1)) === "22 Oct 2025"`,
  `caracoleSaid("2026-10-22", …) === "22 Oct"`, `caracoleSaid(null) === ""`, `caracoleSaid("nonsense") === "nonsense"`;
  and on a served page `#updated`'s text matches `^Updated by caracole \d{1,2} [A-Z][a-z]{2}(?: \d{4})?, \d{2}:\d{2}\. $`.
  test_sync_words.py's dates move here; its `W.readOn` case for 30 Oct is "30 Oct"; test_library_card.py's `days`
  note uses `caracoleDay` (["22 Oct", "22 Oct 2025", "2 Jan", "nonsense"]).
- [ ] **Step 2:** `TEST tests/test_library_dates.py tests/test_sync_words.py tests/test_library_card.py -k "date or days or number"`: fail (`caracoleSaid is not defined`).
- [ ] **Step 3:** Write the two functions and move the callers. Update the dd/mm/yy strings in test_songbooks_tab.py,
  test_sync_sheet.py and test_library_page.py to the new form, written from local `Date`s as Step 1 does.
- [ ] **Step 4:** `TEST tests/test_library_dates.py tests/test_sync_words.py tests/test_library_card.py tests/test_songbooks_tab.py tests/test_sync_sheet.py tests/test_library_page.py`: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE`.
- [ ] **Step 6:** Commit `feat(library): one date form, 3 Dec, 14:05, in the device's own time`.

### Task 1.6: The same form from the computer and the phone

**Files:**
- Modify: stamps.py, web/feed.py (`_output`, `_finished`), sites.py (`_local`, `_shown`), song_sites.py (`_day`,
  `song_sites(..., now)`), peer_file.py (705); `:core` sync/file/SyncFiles.kt (`OLDER_DAY`), catalogues/Release.kt
  (`date`); `:server` jobs/Feed.kt (delete `ZoneNames`), page/internal/cards/SongSites.kt, YouTubeRow.kt,
  lookups/BackupRunner.kt, CataloguesRunner.kt; `:app` AndroidAlerts.kt (`SHOWN`), SiteCatalogues.kt, BackupsActivity.kt
- Create: tests/helpers/zones.py (`tzdata_folder()`, `local_zone(name)`, moved out of test_conformance_requests.py),
  tests/test_conformance_dates.py, `android/core/src/main/…/core/web/Dates.kt`, `…/core/web/DatesTest.kt`
- Test: test_stamps.py, test_web_feed.py, test_requests_tab.py, test_conformance_requests.py, test_song_sites.py,
  test_sites_tab.py, test_peer_file.py, test_conformance_sync_file.py, test_conformance_cards.py; FeedTest.kt,
  RequestsReplay.kt, BackupRunnerTest.kt, the catalogues' tests

**Interfaces:**
- `stamps.MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")`
- `stamps.said(dt: datetime | None, now: datetime, none: str = "") -> str`: `at, today = utc(dt).astimezone(),
  utc(now).astimezone()` (this machine's zone); `f"{at.day} {MONTHS[at.month - 1]}"`, `f" {at.year}"` when
  `at.year != today.year`, then `f", {at:%H:%M}"`. `stamps.said_day(dt: datetime | date | None, now: datetime, none:
  str = "") -> str`: a datetime's day in this zone, a date as it is, the same day form without the time.
- `stamps.shown(dt, none="?")`: UTC alone, as today's default (the to-do page, a command's words, logs).
- `Dates` (`io.github.danielhp95.caracole.core.web`): `fun said(at: Instant, now: Instant, zone: ZoneId =
  ZoneId.systemDefault()): String`, `fun day(at: Instant, now: Instant, zone: ZoneId = ZoneId.systemDefault()):
  String`, `fun day(at: LocalDate, now: Instant, zone: ZoneId = …): String`, months from its own table (no
  `DateTimeFormatter` month names, no locale).
- Moves: feed.py meta `f"{job.title} · asked {said(job.queued_at, now)}"` and `when = {"stamp": stamp(ended),
  "text": said(ended, now)}` (the time alone for today goes); sites.py `f"Until {said(s.cooldown_until, now)}: …"`
  and `"last": said(last, now)`; song_sites.py `" · looked " + said_day(parse(looked), now)`; peer_file.py's
  `newer_than(..., now: datetime | None = None)` and `day = said_day(latest, now or datetime.now(UTC))`; Kotlin:
  Feed.kt, SongSites.kt and SyncFiles.kt the same; YouTubeRow `{when}` = `Dates.said(cooldownUntil, now)`;
  `BackupRunner.date(at, now = Instant.now(), zone)` = `Dates.said`; `Release.date(named, now, zone)` =
  `Dates.day(named.at, now, zone)`; AndroidAlerts' `alert_cooling` argument (line 90) = `Dates.said(until,
  Instant.now())`, `SHOWN` deleted. `YtDlp.coolingUntil` and the commands' "… UTC" stay (rulings).

- [ ] **Step 1:** test_stamps.py `test_a_time_is_said_as_a_person_reads_it_in_this_machines_zone`, under
  `local_zone("Europe/Madrid")`, `NOW = datetime(2026, 12, 10, tzinfo=UTC)`: `said(datetime(2026, 12, 3, 13, 5,
  tzinfo=UTC), NOW) == "3 Dec, 14:05"`; `said(datetime(2025, 12, 3, 13, 5, tzinfo=UTC), NOW) == "3 Dec 2025, 14:05"`;
  `said(datetime(2026, 12, 31, 23, 30, tzinfo=UTC), datetime(2026, 12, 31, 12, tzinfo=UTC)) == "1 Jan 2027, 00:30"`;
  `said(None, NOW) == ""`; `said_day(datetime(2026, 10, 16, 3, 30, tzinfo=UTC), NOW) == "16 Oct"`;
  `said_day(date(2025, 10, 16), NOW) == "16 Oct 2025"`. tests/test_conformance_dates.py writes
  `vectors/web/dates.jsonl`: under `local_zone(zone)` for "UTC", "Europe/Madrid", "America/New_York" and
  "Asia/Kathmandu", each time either side of both 2026 clock changes (03-29 and 10-25, 00:30Z and 01:30Z), 2026-12-31
  23:30Z, 2027-01-01 00:10Z and 2025-06-01 12:00Z, against now 2026-12-03 12:00Z and 2027-01-01 00:00Z: `{"fn":
  "caracole.stamps.said" | "caracole.stamps.said_day", "tz", "args": [time, now], "out"}`. DatesTest.kt
  `everyRecordIsAnsweredAsStampsSaysIt` replays them (`Misses("web/dates.jsonl")`, `ZoneId.of(tz)`).
  test_song_sites.py: "UG: not there · looked 16 Oct"; test_web_feed.py: "Fetch Radiohead - Creep · asked 3 Dec,
  14:05" under `local_zone("Europe/Madrid")`.
- [ ] **Step 2:** `TEST tests/test_stamps.py tests/test_conformance_dates.py tests/test_song_sites.py tests/test_web_feed.py`: fail on the missing names.
- [ ] **Step 3:** Write `said`, `said_day`, `Dates` and the moves above; delete `stamps.shown`'s `local`, sites.py's
  `_local`, Feed.kt's `ZoneNames` and its loader, and `zone_labels`/`"zones"` in test_conformance_requests.py
  (`data/caracole/page/requests.json` loses `zones`). Update the pinned tests listed to the new form.
- [ ] **Step 4:** Step 2's command, then `TEST tests/test_requests_tab.py tests/test_sites_tab.py tests/test_peer_file.py tests/test_conformance_requests.py`: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE` (DatesTest, FeedTest, the requests replay, SyncFilesTest, the catalogues' tests).
- [ ] **Step 6:** Commit `feat(words): the computer and the phone say a time as 3 Dec, 14:05, in their own zone`.

### Task 1.7: The chevron for every fold

**Files:**
- Modify: src/caracole/library_assets/base.css (the rule below), requests.css (drop 58–61's "›"), songbooks.css
  (drop 260–263's "›"); web/lookup_page.py (`STYLE`, the same rule); viewer/viewer.css (the same rule for
  `.licence`)
- Test: tests/test_library_folds.py (create)

**Interfaces:**
- One rule, the same text in the three stylesheets: every `details > summary` that is not a button of its own
  (`details.request`, `details.picker`, `details.gp-more`, `details.pre` keep theirs) loses the browser's marker
  (`list-style: none`, `::-webkit-details-marker { display: none }`) and ends in the chevron rows.js draws
  (`GLYPHS.chevron`, path `M6 9l6 6 6-6`): `summary::after` an inline-block 1em square, `background: currentColor`,
  `mask` (and `-webkit-mask`) `url("data:image/svg+xml,…")` of that path (stroke 1.8, round caps, viewBox
  0 0 24 24) `center / contain no-repeat`, `margin-inline-start: .3em`; `details[open] > summary::after {
  transform: rotate(180deg) }`. `img-src data:` already allows the mask on all three pages. No markup changes, so
  page.py and PageHtml.kt keep theirs.
- It reaches: Lyrics under another name, Rename or delete, The command to run, Why isn't it found?, Output, Look it
  up by name, What was left, and why, the chords-db licence.

- [ ] **Step 1:** tests/test_library_folds.py `test_every_fold_opens_by_the_chevron(tmp_path)`: on the served library
  page with a finished request (Journal open, its Output folded), a songbook (Rename or delete), a lookup page and a
  sheet page, for each `details > summary` not of the four kept classes: `getComputedStyle(s, "::after").maskImage`
  (or `webkitMaskImage`) contains `M6 9l6 6 6-6`, `getComputedStyle(s).listStyleType === "none"`,
  `getComputedStyle(s, "::before").content` is `"none"` or `"normal"`; opened, `::after`'s transform is
  `matrix(-1, 0, 0, -1, 0, 0)` (give the `::after` no `transition`, so the read is final). Mark it `slow`.
- [ ] **Step 2:** `TEST tests/test_library_folds.py`: fails (no `::after` mask; Output's `::before` is "›").
- [ ] **Step 3:** Write the rule; drop the two "›" rules.
- [ ] **Step 4:** `TEST tests/test_library_folds.py tests/test_requests_tab.py tests/test_songbooks_tab.py tests/test_web_lookup_page.py tests/test_viewer_layers.py`: pass.
- [ ] **Step 5:** `CORPUS`, then `PHONE`.
- [ ] **Step 6:** Commit `feat(pages): the chevron for every fold, never the browser's triangle or "›"`.

### Task 1.8: Library, Not now and Cancel, and no button ending in "…"

**Files:**
- Modify: web/pages.py (`message_page`), android/server/…/http/MessagePage.kt (`page`'s `back`); strings.xml
  (`open_library`, `chords_remove_no`, `backup_export`, `backup_restore`); library_assets/library.js (491, 1037,
  1401, 1402, 2218), select.js (55, 134); tests/test_vocabulary.py
- Test: test_web_app.py, test_library_card.py, test_library_card_place.py, test_library_page.py,
  test_library_filter.py, test_library_page_songbooks.py, test_web_page_search.py, test_web_page_audio.py,
  test_web_page_lyrics_search.py (`grep -rln "…\"" tests` names their lines); androidTest BackupsTest.kt

**Interfaces:**
- Message pages: `<a class="btn" href="/">Library</a>` (pages.py and MessagePage.kt, byte for byte); strings.xml
  `open_library` "Library".
- Refusals: `chords_remove_no` "Cancel" (backing out of a removal); "Not now" stays for putting off a download
  (`chords_ask_no`, `catalogues_asking_no`, `offer_not_now`); Backups' restore keeps `android.R.string.cancel`.
- No "…" on a button's text, title or name: "Sheet from an audio file", "Lyrics under another name", title "Add to a
  songbook", `aria-label` and title "Remove {title}", select.js "Make songbook" (and line 134 without `+ "…"`),
  `backup_export` "Save a copy" (the spec's 5.3 word, so Settings' Export is the only Export), `backup_restore`
  "Restore". A line saying work in progress keeps its "…" ("Removing…", "Working…", `backup_working`).
- Notification titles that carry the app's name, for stage 5 (5.5), not changed here: Notifications.kt:44
  (`app_name`, conflicts), SyncService.kt:98 (`app_name`, work in progress), `alert_outdated` "caracole: YouTube
  audio out of date", `alert_blocked` "caracole: %1$s blocked".

- [ ] **Step 1:** Add `RULES["labels"] = (r"Open Library|Back to the library|^Keep them$", SAID)`; in
  test_vocabulary.py `test_no_label_ends_in_an_ellipsis`: every `<string>` of strings.xml ending in "…" is one of
  `{"opening_open", "opening_update", "opening_start", "opening_draw", "working", "backup_working",
  "backup_restoring", "backup_exporting"}`; in tests/test_library_card.py
  `test_no_button_of_a_card_ends_in_an_ellipsis`: with a served card open (Hotel California, a song with no human
  sheet beside it), no `button, summary, a.btn, [role=button]` has `textContent.trim()`, `title` or `aria-label`
  ending in "…" but a `.line-busy`; test_web_app.py: a 404's page has `<a class="btn" href="/">Library</a>`.
- [ ] **Step 2:** `TEST tests/test_vocabulary.py tests/test_library_card.py tests/test_web_app.py -k "ellipsis or labels or message"`: fail.
- [ ] **Step 3:** Write the words above; update the listed tests' strings ("Add to a songbook", "Remove Hotel
  California", "Make songbook", "Sheet from an audio file", "Lyrics under another name").
- [ ] **Step 4:** `TEST` on every test file listed: pass.
- [ ] **Step 5:** `CORPUS` (routing.jsonl and every message page), then `PHONE`.
- [ ] **Step 6:** Commit `feat(words): Library, Cancel to back out, and no button ending in "…"`.

### Task 1.9: The documents in step

**Files:**
- Modify: docs/usage.md (the Sync tab, the Journal, "In your library", "not in the library", the sync sheet's
  "Site catalogues", "Sync with a computer", the dates' form), docs/phone.md and docs/search.md where they quote a
  changed string, src/caracole/AGENTS.md (`stamps.shown`'s `local` gone, `said`), src/caracole/library_assets/AGENTS.md
  and `__init__.py` (the Sync tab's three panels' names, `caracoleSaid`/`caracoleDay`, the chevron rule),
  src/caracole/web/AGENTS.md, android/AGENTS.md (Feed's zone names gone, `core.web.Dates`, "Sync with <its name>")
- Modify: docs/screenshots/*.png (retaken)

- [ ] **Step 1:** `grep -nE "logbook|the book\b|Share tab|\*\*Share\*\*|site indexes|Sync with a server|Requests tab|[0-9]{2}/[0-9]{2}/[0-9]{2}" docs/usage.md docs/phone.md docs/search.md`
  lists each line to write again; write it in the stage's words, where it quotes what a person reads (a sample
  library name such as `horde_logbook` stays).
- [ ] **Step 2:** The AGENTS.md lines above, each where its code moved.
- [ ] **Step 3:** `nix shell nixpkgs#poppler-utils nixpkgs#oxipng -c nix develop -c python docs/screenshots/make.py`
  (one heavy job at a time); `git status --short docs/screenshots` lists the pictures of the Sync tab, the Journal
  and the card.
- [ ] **Step 4:** Commit `docs: the stage's words in usage.md, the AGENTS.md files and the screenshots`.

### Stage 1 gates

- `python3 -m tests.helpers.gates`: the whole suite, the debug JVM tests and the Android e2e (sync's words moved),
  each exit 0; then `CORPUS` leaves `git status --short tests/conformance` empty.
- `android/scripts/device-test.sh --app` (Settings, Backups, the share page, LocalServerTest, PhoneEndToEndTest),
  then `android/scripts/stop-all.sh --gradle`.

### Stage 1 rulings

- The guard reads strings, not comments or docstrings (code names stay); strings.xml and HTML are read whole.
- "Waiting for the library" for the lock's wait, and old `requests.jsonl` lines read as written: no shim.
- The tray keeps "2 of 2 requests to go": the Journal is the place, a request the thing in it.
- "Sync with a computer" and the icon `tower` on the computer's tab: another caracole serve is a computer, as the phone says.
- A site's "index" is its "catalogue" and "Indexed" "Catalogued", not only the plural: one noun on the page.
- A command's times (terminal, a request's Output lines, the to-do page, logs) stay UTC, byte for byte with the
  phone's ports; its "index" moves only where a page or a request's line shows it; CLI help keeps the command's noun.
- A day alone (a song added, a catalogue, a songbook made, "looked") is "22 Oct", with no time.
- The Journal's ended time is "3 Dec, 14:05" even today: one form, not a shorter one for today.
- A sentence the server makes (Sites tab, a refusal's day, the Journal) uses the serving machine's zone; what a
  page's script draws, the browser's.
- Backups' "Export…" becomes "Save a copy" here (a word); the notification titles wait for 5.5.
- The share page names "Settings › Download the site catalogues", a row that exists today, which stage 5 keeps.
- The chevron is CSS on `summary`, not markup: page.py and its Kotlin port stay as they are.

---

## Stage 2: The sheet viewer and the harmonica tab's page

The spec's sections 1 and 2, the "One design" bullets that name them, and items 1, 2 and 14 of section 9. A branch
off main once stages 0 and 1 are merged (stage 0 changes `layout()`, which nothing here touches; stage 1 changes words
in these files: rebase on it, never reword its words).

**Approach.** Most of it is markup in page.py's and harptab_page.py's constants, which the phone reads from the corpus
(`PageConstants.CONTROLS`, `HarmonicaPage.BAR`: never retyped), and script and style the phone inlines from the
same files: those tasks end in a corpus regeneration and no Kotlin. Three tasks change what Kotlin ports by hand
(`PageHtml.kt`'s aside and `factsHtml`, `SheetPage.kt`'s `body`, `HarmonicaPage.kt`'s `header` and `rowHtml`):
those run Gradle in the task. The one deep change is 2.4: the rail's three tabs become two menus, "Sheet for" (the
instrument the sheet is drawn for, today's settings menu, `state.inst`) and "Showing" (the pane open, the page's
alone), and every pane may show an instrument other than the sheet's.

**Order.** 2.1 first (the word every later test names). Then 2.2 and 2.3, each alone. 2.4 next; 2.5 and 2.9 after
it. 2.6, 2.7 and 2.8 need only 2.1 and can be reviewed alone, in any order. 2.10 after 2.1 and 2.2.

**For every task.** Tests first. viewer.css: a rule the spec changes is changed in place, and that commit copies the
file over the guard's copy (`cp src/caracole/viewer/viewer.css tests/fixtures/viewer/guard/viewer.css`) and writes
again the guard scenes it changes (`CARACOLE_VIEWER_GUARD=write nix develop -c pytest -q -n 0
tests/test_viewer_instruments_guard.py`), naming both in its message (tests/AGENTS.md, "The instruments guard"). The
corpus: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, after which `git status
--short tests/conformance` names only `data/caracole/viewer/` and `vectors/viewer*` files. The viewer's tests: `nix
develop -c pytest -q -n 6 tests/test_viewer_*.py`, all passing. src/caracole/viewer/AGENTS.md, docs/usage.md and
docs/sheets.md in step in the same commit.

### Task 2.1: The tool and the rail say Instruments

**Files:** `src/caracole/viewer/page.py` (`_CONTROLS`, `_song_html`, the bar's comment above `_UNDO`),
`src/caracole/viewer/harptab_page.py` (`_BAR`, `build`'s aside), `src/caracole/viewer/overlay.js` (`SHEET`, `rail`'s
`railName`, `headOf`'s Hide), `src/caracole/viewer/viewer.js` (`drawNecks`), `src/caracole/viewer/harptab.js` (its
`drawRail`'s titles), `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/pages/internal/PageHtml.kt`
(line 114), `.../pages/HarmonicaPage.kt` (line 120); tests `tests/test_viewer_bar.py`, `test_viewer_toolbar.py`,
`test_viewer_necks.py`, `test_viewer_overlay_sheet.py`, `test_viewer_rail_instruments.py`,
`test_viewer_harptab_page.py`, `test_viewer_harptab_browser.py`.

**Interfaces:** produces the words every later task's tests use: `#necks-toggle` and `#necks-open` say
`<span class="bw">Instruments</span>`, each `title="Instruments"`; `<aside class="necks" … aria-label="Instruments">`;
the phone's sheet named "Instruments" (`overlay.js` `SHEET`); the rail's Hide `aria-label="Hide instruments"`. The
"held" naming ("Flute and harps", "Hide flute and harps") goes: one name whatever the pane holds.

- [ ] **Step 1:** In `test_viewer_bar.py` `WORDS` becomes `[("necks-toggle", "Instruments"), ("necks-open",
  "Instruments"), ("size", "Text"), ("scroll", "Scroll"), ("more", "More")]` (Text goes in 2.2); the two `re.search`es
  of `test_the_bar_is_on_the_page_hidden_until_the_script_runs` expect `title="Instruments"`. In
  `test_viewer_toolbar.py` (1280 × 800) `words = ["Instruments", "Text", "Auto-scroll", "More"]`. In
  `test_viewer_necks.py::test_the_bars_button_hides_the_rail_…` `named == "Instruments"`, `word == "Instruments"`,
  `railNamed == "Instruments"`. In `test_viewer_overlay_sheet.py` (390 × 844): `buttonWord == "Instruments"`,
  `buttonTitle == "Instruments"`, `half["named"] == "Instruments"`, and at 1280 `wide["named"] == "Instruments"`. In
  `test_viewer_rail_instruments.py::test_the_rail_and_the_sheet_are_named_for_what_they_hold` (renamed
  `test_the_rail_and_the_sheet_are_named_instruments_whatever_they_hold`): `own == guitar == ["Instruments", "Hide
  instruments", "Instruments", "Instruments"]`, and `phone[0] == phone[3] == "Instruments"`. In
  `test_viewer_harptab_page.py::test_the_harmonica_bar_says_shapes_notes_text_and_scroll` the pairs say
  `"Instruments"`, the aside test expects `aria-label="Instruments"`; `test_viewer_harptab_browser.py` line 270
  `named == "Instruments"`.
- [ ] **Step 2:** Run `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_bar.py
  tests/test_viewer_toolbar.py tests/test_viewer_necks.py tests/test_viewer_overlay_sheet.py
  tests/test_viewer_rail_instruments.py tests/test_viewer_harptab_page.py tests/test_viewer_harptab_browser.py`.
  Expected: those tests fail on "Shapes", "Chord necks", "Necks and harps", "Kazoo and harps".
- [ ] **Step 3:** The words: both buttons' `<span class="bw">Shapes</span>` and titles in `_CONTROLS` and `_BAR`;
  `aria-label="Instruments"` on the aside in `_song_html` and `harptab_page.build`, and in `PageHtml.kt` and
  `HarmonicaPage.kt` the same string; `overlay.js`: `SHEET = "Instruments"`, `railName` falls back to "Instruments",
  Hide's label "Hide instruments", and `held` goes with its uses (`draw`, `unmark`, `headOf`); `viewer.js`
  `drawNecks`: both titles "Instruments", `held` gone; `harptab.js` the same. The page.py comment says "Instruments"
  where it lists "Shapes".
- [ ] **Step 4:** Step 2's command: all pass. Then the corpus, the viewer's tests,
  `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`, `android/scripts/stop-all.sh --gradle`:
  BUILD SUCCESSFUL.
- [ ] **Step 5:** AGENTS.md (viewer/): the rail bullet's "named by the entry's `tab` … ("Flute and harps", "Hide
  flute and harps")" becomes "named Instruments, its Hide "Hide instruments", whatever it holds". usage.md: **Shapes**
  becomes **Instruments** in both bars' tables and in "#### Necks, harps and Harmony" (retitled "#### Instruments").
  Commit `feat(viewer): the tool and the rail say Instruments`.

### Task 2.2: Text leaves the bar and opens the settings

**Files:** `src/caracole/viewer/page.py` (`_CONTROLS`: `#size-box` goes, `#set-text` comes first in `#panel`),
`viewer.js`, `viewer.css`; tests `test_viewer_bar.py`, `test_viewer_theme.py`, `test_viewer_panels.py`,
`test_viewer_toolbar.py`.

**Interfaces:** consumes 2.1. Produces in `#panel`, before `#set-key`: `<div class="set" id="set-text" role="group"
aria-labelledby="set-text-head"><h3 class="set-head" data-hint id="set-text-head">Text</h3><div class="text-line"
id="text-line">` + today's `span.size-row` (`#smaller`, `output#fs-now`, `#bigger`, its `aria-label="Text size"`) +
today's `span.seg.theme#theme` (`#theme-auto`, `#theme-light`, `#theme-dark`, `aria-label="Theme"`) + `</div></div>`.
The same ids, so `PinchTest.kt`'s `getElementById('smaller')` and screen.js keep working. Gone from the sheet: `#size`,
`#sizes`, `#size-box`, viewer.js's `sizes` layer. The harmonica page keeps its box until 2.10.

- [ ] **Step 1:** `test_viewer_bar.py`: `WORDS` loses `("size", "Text")`; new
  `test_the_bar_has_four_tools_and_no_text` at 360 × 800: `#bar` holds no `#size`, `#sizes` or `#size-box`, its
  visible tools are `["keys", "necks-open", "scroll", "more"]`, and `#key-now`'s width is at least 190 px (the
  spec's 195, where it is 174 today). `test_aa_shows_the_size_beside_the_song_and_changes_it` becomes
  `test_the_settings_text_line_changes_the_size`: `#more`, then `#bigger` twice: `#fs-now` "22 px", `--fs` 22px,
  hash `#fs=22`, the panel still open, the focus on `#bigger`. `test_the_size_says_when_it_can_grow_no_more` opens
  `#more`. `test_the_text_size_box_fits_a_phone_…` becomes `test_the_text_line_is_one_line_at_the_panels_edges`,
  at 360, 390 and 1280: `#smaller`, `#bigger` and each theme button 44 px wide (±0.5), `#smaller`'s and
  `#theme-dark`'s tops equal (±1), the stepper's left at the panel's content edge and the theme's right at the other;
  at 360 the stepper 146 px and the theme 140 (±2), at least 36 px apart; neither group shows a visible label
  (`#set-text .text-line` has no text node of its own). `test_viewer_panels.py::test_the_settings_are_…`: the first
  section is `["Text", ["text-line"]]`. `test_viewer_theme.py`: `test_aa_offers_auto_light_and_dark_…` and
  `test_the_aa_box_is_whole_on_a_320_px_phone` (renamed `…_text_line_is_whole_…`) open `#more`, not `#size`; the
  harmonica page's theme test stays on its Aa until 2.10. `test_viewer_toolbar.py` (1280): ids `["keys",
  "necks-toggle", "scroll", "more"]`, words `["Instruments", "Auto-scroll", "More"]`.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_bar.py
  tests/test_viewer_theme.py tests/test_viewer_panels.py tests/test_viewer_toolbar.py`: the new and changed tests
  fail (`#size` still in the bar, no `#set-text`).
- [ ] **Step 3:** page.py: `#size-box` out of `_CONTROLS`, `#set-text` in. viewer.js: `sizes`, `sizeButton`, their
  click, `pointerdown` and `focusout` handlers, `close(sizes, …)` in `open` (the "Aa gives way" line), in the
  orientation handler and in the reveal's test, and `sizeButton`'s `aria-expanded` go; `render()` still writes
  `#fs-now`, `#smaller`, `#bigger` and `drawTheme()`. viewer.css (additions): `#set-text .text-line { display: flex;
  align-items: center; justify-content: space-between; gap: 8px; }`, `#set-text .size-row > button, #set-text .theme >
  button { width: 44px; min-width: 44px; height: 44px; }`, `#set-text .size-row output { min-width: 58px; }`, and
  `.bar #scroll { margin-left: auto; } .bar .tool:not([hidden]) ~ #scroll { margin-left: 0; }` (Scroll starts the
  tools' end where no tool is before it, as `.size-box` did). `#set-key .set-head`'s `margin-top: 4px` rule becomes
  `#set-text .set-head` (in place; the guard's copy follows).
- [ ] **Step 4:** Step 2's command: pass. The corpus; the viewer's tests; the guard's css copied.
- [ ] **Step 5:** AGENTS.md: the settings bullet ("four sections … Text, Key, Show, Sound, Screen"), the theme bullet
  ("Aa's theme" becomes "the settings' Text line's theme"), the Layers bullet (no `sizes` on a sheet). usage.md: the
  bar's table loses **Text**; the settings' table gains a first row `Text | **Size** and **theme** | A− and A+ …;
  Auto, Light or Dark`. sheets.md line 20: "**Text**, first in ⋯, sets the text size and the theme." Commit
  `feat(viewer): text size and theme move from the bar into the settings`.

### Task 2.3: The key button's two lines

**Files:** `src/caracole/viewer/viewer.js` (`keyShort`, `render`'s key lines); test `tests/test_viewer_bar.py`.

**Interfaces:** consumes `moved()`, `signed()`, `capoWords()`, `names(s)`, `MODES`, `modeNow()`, `sheetCapo`. Produces
`keyShort()` → `[first, second, changed]`: with a key, `first` is the key's short name, `keyName(shift())` cut at
its first space (the tonic, with its `m` in a minor key: "Am", "D#m"; "Ab mixolydian" gives "Ab"), plus `" (" +
signed(moved()) + ")"` when `moved()` is not 0 ("Bb (+2)"); `second` is `capoWords()` while
`takesCapo() && capoNow() !== sheetCapo`, else `[MODES[modeNow()][0].toLowerCase()]` ("minor", "mixolydian");
without a key, as today (`"Transpose"`, `changes()`). `changed` as today. `#key-full` (`keyLabel(true)`) unchanged.

- [ ] **Step 1:** The parametrized `test_the_bar_says_the_key_in_short_…` (390 × 844) table becomes, `(main, sub,
  changed)`: each row's `main` is today's `main` cut at its first space (a minor key keeps its `m`: "Em", "Cm",
  "D#m"; "Ab mixolydian" becomes "Ab"), then `" (+N)"` where the row is moved (transposed "D#m (+3)", capo-off
  "… (+2)", mode "Ab (+1)"); each row's `sub` is the mode's word ("major", "minor", "mixolydian"), or the capo's
  words where the capo differs from the sheet's (capo-plays-it "capo 2", capo-off "no capo"); no-key `("Transpose",
  "capo 1", False)`; `full` unchanged. `test_a_move_past_an_octave_is_said_within_one`: `["Dm (+2)", "minor", "Key Dm
  · +2"]`. `test_the_key_under_it_is_never_cut_short_…` at 344 px `#capo=0`: `.k` is its key with "(+2)" whole (its
  text's range no wider than its box) and `.d` "no capo" whole; its `edge` part goes (no second line holds two words
  with a key).
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_bar.py -k "key_in_short or
  octave or cut_short"`: they fail on today's second lines ("key" where "major" is expected, "+3" under "D#m").
- [ ] **Step 3:** `keyShort()` as above; `fitKey()` unchanged (it fits `.k`, now with its move, and stacks `.d`).
- [ ] **Step 4:** Step 2's command: pass. The corpus; the viewer's tests.
- [ ] **Step 5:** AGENTS.md's "What moved" bullet: "the bar's key says the key's short name with the move in brackets
  ("Bb (+2)", "Am") over the mode in a word, or over the capo's words while the capo differs from the sheet's (`keyShort`)".
  usage.md, the key's row: "The key, with how far you moved it ("Bb (+2)"), over its mode ("mixolydian"), or over the
  capo while it differs from the sheet's." Commit `feat(viewer): the key button says the key and its move over the
  mode`.

### Task 2.4: Sheet for and Showing

**Files:** `src/caracole/viewer/overlay.js` (`rail`, `headOf`, `draw`, its handlers, the header comment),
`viewer.js` (the rail's `page`, `setInst`, `drawInstruments`, new `showing`), `harptab.js` (its `page`), `page.py`
(`#inst-line`, `#inst-row`, `#insts` out of `_CONTROLS`), `viewer.css`; `tests/helpers/viewer_pages.py`,
`tests/test_viewer_overlay.py`, `test_viewer_overlay_sheet.py`, `test_viewer_rail_instruments.py`,
`test_viewer_instruments_page.py`, `test_viewer_panels.py`, `test_viewer_reload.py`, `test_viewer_harptab_browser.py`,
`test_viewer_instruments_guard.py` and every test naming `[role=tab]` (`grep -l "role=tab" tests/test_viewer_*.py`);
`docs/screenshots/make.py` (line 455).

**Interfaces:** consumes 2.1. Produces:
- overlay.js's `page` for `rail(aside, page)`: `menus()` → `{sheetFor: {now, items} | null, showing: {now, items}}`,
  each `items` a list of `[id, name]`; `setSheetFor(id)`; `setShowing(id)`; `instrument(id)` → a necks model
  (today's `guitar()` shape), `{own: true, inst, name, full, draw(pane)}`, or null; `harmonica()`, `harmony(pane)`,
  `pick`, `chooseHarp`, `hide`, `sheet`, `grow`, `close` as today; `first`, `guitar` and `left` go.
- The rail's head, in `.nk-row` where `.ov-tabs` was: `<div class="ov-menus">`, then for each menu `<label
  class="ov-menu"><span class="ov-lab">Sheet for:</span> <span class="ov-val">Guitar</span><span class="ov-caret"
  aria-hidden="true">▾</span><select class="ov-pick" id="{aside.id}-sheet-for" data-f="sheet-for" aria-label="Sheet
  for">…</select></label>`, and the same with "Showing:", `-showing`, `data-f="showing"`, `aria-label="Showing"`. The
  select covers its whole label (`position: absolute; inset: 0; opacity: 0`), so the phrase is the target; `.ov-val`
  in `var(--accent)`; `.ov-menu { position: relative; display: inline-flex; min-height: 44px; }`; `.ov-menus {
  display: flex; flex-wrap: wrap; column-gap: 16px; }`, so a pair too long for the row puts Showing under Sheet for;
  the focus ring on the label (`.ov-menu:has(.ov-pick:focus-visible)`).
- The pane: `pane.dataset.tab` is Showing's id; `"harmonica"` draws `harpPane`, `"harmony"` `page.harmony`, any other
  `page.instrument(id)` (an own drawing marked `data-inst`, else `guitarPane`). The rail keeps its scroll unless
  Showing changed.
- viewer.js: `let showing = null` (null: the sheet's instrument); `showNow()` → `showing` while it is offered, else
  `state.inst`. Sheet for's items: `INSTRUMENTS.filter(drawn)` by `name`, now `state.inst`; `setSheetFor(id)` sets
  `showing = null`, then `setInst(id)` (kept in `caracole-viewer-instrument` and `inst=` as today). Showing's items:
  the same, then `["harmony", "Harmony"]` where `hasHarmony`; `setShowing(id)` sets `showing` (null when `id ===
  state.inst`), stops a playing progression when Harmony is left (`stopPlaying(true)`, what `left` did), then
  `drawNecks()`. `instrument(id)` for `it = instOf(id)`: its own rail (`partsFor(it).rail`) → own; a strings
  instrument → its necks at `shiftFor(it)`; any other (the piano, until 2.5) → the guitar's necks at the guitar's
  capo, as today's first tab. New beside `inst()`: `shiftFor(it)` (`it.capo !== false ? guitarShift() : state.t +
  sheetCapo`), `partsFor(it)`, `variantFor(it)`, `viewFor(it)` (today's `view()` at `shiftFor(it)` with
  `instrument: it`), with `partsOf = () => partsFor(inst())` and `view = () => viewFor(inst())`. A shape picked on
  another instrument's necks: `railAt[it.id + "|" + name]`. `railUi` per instrument: `setVariant(v)` sets
  `state.variant[it.id]`.
- harptab.js: `menus()` → `{sheetFor: null, showing: {now, items: [["harmonica", "Harmonica"], ["guitar", "Guitar"]]}}`
  (Guitar only where `guitarTab()` gives one), Harmonica first; `instrument("guitar")` → `guitarTab()`.
- The settings: no instrument menu; `drawInstruments()` keeps Capo and Easy keys.
- tests/helpers/viewer_pages.py: `SHOW = "(id) => …"` and `show(b, id)`, `sheet_for(b, id)`: the sheet opened
  below 1200 px as `HARMONY_TAB` does, the select's `value` set and a bubbling `change` dispatched, then waited for
  `#necks .ov-pane[data-tab=…]`; `HARMONY_TAB` uses it.

- [ ] **Step 1: The failing tests.** In `test_viewer_overlay.py` (1280 × 800):
  `test_a_sheet_opens_on_guitar_and_harmonica_is_a_tab_away_and_not_kept` becomes
  `test_the_rail_opens_showing_the_sheets_instrument_and_showing_is_not_kept`: the head's `.ov-menu` texts (each
  `textContent` with spaces collapsed) are `["Sheet for: Guitar ▾", "Showing: Guitar ▾"]` on one line (equal tops),
  no `[role=tab]` in `#necks`; Showing set to `harmonica` gives pane `harmonica`, `centre == "Bm"`, the focus on
  `#necks-showing`; a reload and another sheet show `guitar` again. New
  `test_showing_another_instrument_never_changes_the_sheet`: Showing `ukulele`, then `piano`: `#sheet .c` texts,
  `#facts` text, `localStorage['caracole-viewer-instrument']` (null) and `location.hash` (no `inst=`) as before; the
  ukulele's pane has `.nk` necks of four strings (`svg.neck` with 4 `.nk-string`). New
  `test_sheet_for_draws_the_sheet_for_its_instrument_and_showing_follows`: Sheet for `piano`: hash has `inst=piano`,
  the menus say `"Sheet for: Piano ▾"` and `"Showing: Piano ▾"`, `#facts` has no Tuning. New
  `test_showing_lists_every_instrument_then_harmony`: the Showing select's option texts are `["Guitar", "Ukulele",
  "Ukulele, low G", "Baritone ukulele", "Piano", "Harmonica", "Flute", "Recorder", "Tin whistle", "Low whistle",
  "Handpan", "Harmony"]`; on `NO_KEY` the list ends at "Handpan". New `test_a_long_pair_puts_showing_under_sheet_for`:
  at 1200 × 800, Sheet for "Baritone ukulele" and Showing "Harmonica": Showing's top at or below Sheet for's bottom.
  `test_the_arrows_go_from_tab_to_tab_and_round_the_circle` keeps its circle half alone. In
  `test_viewer_overlay_sheet.py` (360 × 800) new `test_the_sheets_head_holds_the_two_menus_on_one_line`: the sheet
  open, Showing `harmonica`: both menus' tops equal and both at least 44 px tall;
  `test_on_a_harmonica_tabs_page_harmonica_comes_first…`: `.ov-menu` texts `["Showing: Harmonica ▾"]`, items
  `["Harmonica", "Guitar"]`. `test_viewer_panels.py`: `test_the_instrument_is_a_select_…` becomes
  `test_the_settings_have_no_instrument_menu` (no `#insts`, `#inst-row`, `#inst-line` in `_CONTROLS`), and its
  `every` lists lose `insts`. `test_viewer_rail_instruments.py`: Kazoo's pane shows for Showing `kazoo`, and
  "switching instruments" goes through `sheet_for`. `test_viewer_reload.py`'s `PICK` and
  `test_viewer_instruments_page.py`'s menu reads go through `sheet_for` and `#necks-sheet-for`. The guard's `_tab(name)`
  calls `show(b, name)`.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_overlay.py
  tests/test_viewer_overlay_sheet.py tests/test_viewer_panels.py tests/test_viewer_rail_instruments.py`: the new tests
  fail (no `.ov-menu`, `#insts` present).
- [ ] **Step 3:** overlay.js, viewer.js, harptab.js, page.py and viewer.css as the Interfaces say; overlay.js's
  `change` listener on `.ov-pick` calls `setSheetFor` or `setShowing` by its `data-f`; the tablist's click and arrow
  handling goes (a select keeps its own arrows; the circle's and the shapes' stay). The header comment documents the
  new `page`.
- [ ] **Step 4:** Step 2's command, then every test file Files names: pass. The guard: every scene's fixture written
  again (the head changed in all; `harmonica` and `harmonica-harps` now open on the harps). The corpus; the viewer's
  tests. `docs/screenshots/make.py` line 455's click becomes `("js", "(() => { const s =
  document.getElementById('necks-showing'); s.value = 'harmony'; s.dispatchEvent(new Event('change', {bubbles:
  true})); })()")`.
- [ ] **Step 5:** AGENTS.md: the rail bullet ("three tabs …") rewritten: "its head two menus, Sheet for (the
  instrument the sheet is drawn for: `state.inst`) and Showing (the pane open: `showing`, the page's alone, reset to
  the sheet's instrument by each page and by a new Sheet for), every instrument, then Harmony; a harmonica tab's page
  Showing alone, Harmonica and Guitar"; the Instrument bullet: "chosen by the rail's Sheet for, no settings menu".
  usage.md's Instruments section: two menus, what each does, the friend's example. Commit `feat(viewer): the
  Instruments sheet's two menus, Sheet for and Showing`, its body naming the guard's fixtures written again.

### Task 2.5: The piano's pane

**Files:** `src/caracole/viewer/overlay.js` (new `keyKeys(spec)`, exported), `viewer.js` (`instrument("piano")`),
`viewer.css`; test `tests/test_viewer_necks.py`.

**Interfaces:** consumes 2.4's `instrument(id)`, `shiftFor`, `keySpec(s, it)`, `kit.keyboard`. Produces
`caracoleOverlay.keyKeys(spec)` → `<section class="kn pn-scale">`: `p.kn-name` ("Am scale", or "Am minor pentatonic"),
the same chips as `keyNeck` (`data-f="kn"`, Scale and the pentatonic, `spec.onSwitch`), then `<svg class="kb scale"
viewBox="0 0 281 49" role="img" aria-label="Am scale, tonic A marked">`: C4 to B5 (MIDI 60 to 83), 14 `rect.kb-white`
20 wide and 48 tall, 10 `rect.kb-black` 12 wide and 30 tall, and a `circle.kk-dot` for each key of the scale
(`mod12(note - spec.tonic)` in the steps): on a white key `cy` 38, `r` 5.5; on a black one class `black`, `cy` 22, `r`
4.5; the tonic's also class `tonic`; each with `data-note`. viewer.js's piano pane, `{own: true, inst: "piano", …,
draw(pane)}`: `keyKeys(keySpec(s, PIANO))` where the sheet has a key, then `<div class="pn-grid">`, a `<figure
class="pn-chord" data-name="…">` for each of `shownOnce(s)`: `kit.keyboard(list[chosen], name, true, list)` and
`<figcaption>` its name, `chosen` the card's (`state.at[c]`) where the piano is Sheet for, else 0. No picks here: the
card picks a piano's inversion. CSS: `.pn-grid { display: grid; grid-template-columns: repeat(auto-fill,
minmax(calc(92px * var(--nk)), 1fr)); gap: calc(10px * var(--nk)); }`, `.pn-chord { margin: 0; }`, `.pn-chord
figcaption { font-weight: 650; font-size: .9em; }`, `.kk-dot { fill: var(--kb-black); }`, `.kk-dot.black { fill:
var(--kb-white); }`, `.kk-dot.tonic { fill: var(--accent); stroke: var(--kb-black); stroke-width: .8; }`.

- [ ] **Step 1:** `test_viewer_necks.py`, new `test_the_pianos_pane_is_its_scale_over_a_grid_of_keyboards` at 1280 ×
  800 and 390 × 844 (the sheet), `SONG` in Am with `#inst=piano`: the pane `data-tab="piano"`, `data-inst="piano"`;
  its first child `.pn-scale` with `.kn-name` "Am scale"; `svg.kb.scale` with 14 white and 10 black keys, the dots on
  white keys `r == "5.5"`, on black `r == "4.5"`, seven dots for the scale, one `.tonic` with `data-note` 69; the
  chips switch it to "Am minor pentatonic" with five dots; then one `.pn-chord` per chord name the sheet shows, in
  order, each an `svg.kb` with lit keys; nothing wider than the pane (`scrollWidth <= clientWidth`). And Sheet for the
  guitar with Showing `piano` draws the same grid, the sheet unchanged.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_necks.py -k pianos_pane`:
  fails, the pane holding the guitar's necks.
- [ ] **Step 3:** As the Interfaces say.
- [ ] **Step 4:** Step 2's command: pass. The guard's `piano` and `piano-harmony` scenes written again; the corpus;
  the viewer's tests.
- [ ] **Step 5:** AGENTS.md's rail bullet: "the piano's pane: its key's scale on a keyboard (`keyKeys`), dots as on the
  neck, then a grid of the chords' keyboards". usage.md: one paragraph. Commit `feat(viewer): the piano's pane, its
  scale on top and its chords in a grid`, naming the guard's two scenes.

### Task 2.6: The shape in use solid, every fret word its dot

**Files:** `src/caracole/viewer/overlay.js` (`guitarPane`'s legend), `viewer.css`; test `tests/test_viewer_necks.py`.

**Interfaces:** each legend button holds `<span class="nk-sw p{p % 4}" aria-hidden="true"></span>` before its word,
for every shape; the `alike` class and its four rules go (replaced in place). CSS: `.nk-sw { display: inline-block;
width: .55em; height: .55em; margin-right: .3em; border-radius: 50%; vertical-align: .05em; }` and `.nk-sw.p0` to `.p3`
filled `var(--p1)` to `var(--p4)`; `svg.neck circle[data-p]:not(.chosen) { opacity: .35; }`.

- [ ] **Step 1:** `test_viewer_necks.py`: `test_the_chosen_position_is_drawn_bolder` becomes
  `test_the_shape_in_use_is_solid_and_the_others_faint` (1280 × 800): every `circle[data-p]` of a chord's neck has
  computed `opacity` "1" where `.chosen`, "0.35" otherwise, and after a pick of shape 1 the two swap.
  `test_every_legend_names_its_shapes_apart` asserts each legend button has exactly one `.nk-sw.p{p % 4}` whatever
  its word, and no `.alike` in the rail. The same at 390 × 844 in the sheet.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_necks.py -k "solid or
  apart"`: fail.
- [ ] **Step 3:** As the Interfaces say.
- [ ] **Step 4:** Step 2's command: pass. The guard's css copy and its guitar and ukulele scenes written again; the
  corpus; the viewer's tests.
- [ ] **Step 5:** AGENTS.md's rail bullet: "each fret word with a dot of its shape's colour; the shape in use solid,
  the others faint". Commit `feat(viewer): the shape in use solid, each fret word with its colour's dot`.

### Task 2.7: The chord card grows to fit its pictures

**Files:** `src/caracole/viewer/viewer.css`; test `tests/test_viewer_panels.py`.

**Interfaces:** `.card:not([data-kind="strings"]) { height: auto; }` and, below 900 px,
`.sheet-ui.card:not([data-kind="strings"]) { max-height: 60vh; max-height: 60dvh; }` (`card.dataset.kind`, viewer.js
`drawCard`). A guitar's card keeps 320 px.

- [ ] **Step 1:** `test_viewer_panels.py`, new parametrized `test_a_cards_pictures_show_whole_on_every_instrument`,
  `inst` in `piano`, `flute`, `whistle`, `handpan`, `harmonica`, at 390 × 844 and 1280 × 800: the card of a chord
  with eight alternatives (`SONG`'s Am) open: nine `.alt`s, each one's box inside `#alts`' and the card's,
  `#alts.scrollHeight <= #alts.clientHeight + 1` and `#card.scrollHeight <= #card.clientHeight + 1`. And the guitar's
  card at 390 is still 320 px tall.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_panels.py -k
  pictures_show_whole`: fails on the phone (the row cut at 320 px).
- [ ] **Step 3:** The two rules; viewer.css's card comment says the card holds 320 px on a fretted instrument alone.
- [ ] **Step 4:** Step 2's command: pass. The guard's css copy and its `piano` and `harmonica` scenes written again;
  the corpus; the viewer's tests.
- [ ] **Step 5:** AGENTS.md's card bullet: "On a phone the card is 320 px tall for a chord box, a long row scrolling
  in it; another instrument's card as tall as its pictures, at most 60 % of the screen". Commit `fix(viewer): a
  card's pictures show whole on piano, winds and handpan`.

### Task 2.8: The head

**Files:** `src/caracole/viewer/page.py` (`_body`, `facts_html`, `_KEY_LIST`), `harptab_page.py` (`_header`),
`viewer.js` (`drawFacts`, `drawKeyList`), `layers.js` (`MARGIN_SKIP`), `viewer.css`;
`android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/pages/SheetPage.kt` (`body`),
`.../pages/internal/PageHtml.kt` (`factsHtml`), `.../pages/HarmonicaPage.kt` (`header`); tests
`tests/test_viewer_header.py`, `test_viewer_key_list.py`.

**Interfaces:** `<header class="head">\n<div class="title-row"><a class="back" …>‹</a>\n<h1>…</h1></div>\n<div
class="byline">` + `artist_line(…)` + `_VERSIONS` + `</div>\n` + `facts_html(…)`; harptab_page's `_header` the same
(its ‹ and the version list's line). `facts_html` writes no `.from` (with a capo: `<b>Em</b> shapes · sounds
<b>F#m</b>`); `drawFacts` draws no `f[3]`. `_KEY_LIST` gains `<p class="hint" id="key-from" hidden></p>` after its
header; `drawKeyList` writes "The sheet's key " + `keyName(0)` + ", " + `key.from` there ("The sheet's key Am, from
the tab"), hidden where `key.from` is "". CSS: `.title-row { display: flex; align-items: center; }`, `.title-row h1 {
flex: 1 1 auto; min-width: 0; }`, `.byline { display: flex; flex-wrap: wrap; align-items: center; column-gap: 6px;
margin: 2px 0 0; }`, `.byline .artist, .byline .versions { margin: 0; }`, `.byline .artist ~ .versions:not([hidden])::before
{ content: "·"; color: var(--muted); }`; `.vnow` in place: `border: 0; background: none; padding: 5px 2px`; `dl.facts`
in place: `display: flex; flex-wrap: wrap; gap: 0`; `dl.facts .fact { display: inline; }`, `dl.facts dt, dl.facts dd
{ display: inline; }`, `dl.facts dd { margin: 0 0 0 .35em; }`, `dl.facts .fact + .fact::before { content: "·"; margin:
0 .45em; color: var(--muted); }`. `MARGIN_SKIP` adds `.title-row, .byline`.

- [ ] **Step 1:** `test_viewer_header.py`: `test_the_title_block_opens_with_a_back_arrow_alone` becomes
  `test_the_back_arrow_and_the_title_share_a_row` (the markup above, in page.py and harptab_page.py);
  `test_the_facts_are_tuning_capo_and_key` and its capo twin expect no `class="from"`; new
  `test_the_head_is_three_short_lines` at 390 × 844 and 1280 × 800 on a sheet of key Am from the tab with versions:
  `.back`'s vertical middle within `h1`'s box; `.artist` and `#ver-now` tops within 4 px; `#ver-now` computed
  `border-top-width` "0px" and `background-color` transparent; `#facts`' `dt`/`dd` texts `[["Tuning", "E A D G B E"],
  ["Capo", "none"], ["Key", "Am"]]` and its height under 1.6 line-heights; at 390 the first `#sheet .sec`'s top below
  the strip under 40 % of the window's height (46 % today). `test_viewer_key_list.py`: new
  `test_the_key_list_says_where_the_key_came_from`: `#key-from` "The sheet's key Am, from the tab"; hidden on a sheet
  whose key names no source.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_header.py
  tests/test_viewer_key_list.py`: fail.
- [ ] **Step 3:** page.py, harptab_page.py, viewer.js, layers.js, viewer.css as above; Kotlin: `SheetPage.body` and
  `HarmonicaPage.header` write the same `title-row` and `byline`, `PageHtml.factsHtml` drops its two `from` spans (the
  `source` local goes).
- [ ] **Step 4:** Step 2's command: pass. The guard's css copy and its `harmonica` scenes (`#facts`) written again;
  the corpus; the viewer's tests; `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`, then
  `android/scripts/stop-all.sh --gradle`: BUILD SUCCESSFUL.
- [ ] **Step 5:** AGENTS.md's Versions bullet ("the version line under the artist" becomes "on the artist's line, no
  box") and key list bullet (`#key-from`). usage.md, the version line section: "beside the artist". Commit
  `feat(viewer): a shorter head, the back arrow by the title and the facts on one line`.

### Task 2.9: The settings' headings and Sound's row

**Files:** `src/caracole/viewer/page.py` (`_CONTROLS`), `viewer.js` (`panelHead()`), `viewer.css`; test
`tests/test_viewer_panels.py`.

**Interfaces:** consumes 2.2's `#set-text` and 2.4's panel without a menu. `#set-sound` goes; at the end of
`#names-row` (Show): `<div class="duo" id="sound-row" hidden><span id="vol-lab">Strum volume</span><span class="seg
icons" id="volumes" role="group" aria-labelledby="vol-lab" aria-describedby="strum-hint"></span><span class="vh"
id="strum-hint">Tap a chord or its shape to hear it.</span></div>`. viewer.js `panelHead()`: writes `--panel-head` on
`#panel` (its `.ui-head`'s `offsetHeight` in px) as the panel opens and on `resize`. CSS: `#panel .ui-head {
position: sticky; z-index: 2; top: -6px; margin: -6px -16px 0; padding: 6px 16px 2px; background: var(--surface); }`,
from 900 px `top: -14px; margin: -14px -20px 0; padding: 14px 20px 2px;`; `#panel .set-head { position: sticky; z-index:
1; top: calc(var(--panel-head, 50px) - 6px); margin-inline: -16px; padding: 4px 16px; background: var(--surface); }`,
from 900 px `top: calc(var(--panel-head, 50px) - 14px); margin-inline: -20px; padding-inline: 20px;`; `.set-head` in
place: `font-size: 12.5px; color: var(--text);`; `#sound-row { display: flex; align-items: center; justify-content:
space-between; }` where shown.

- [ ] **Step 1:** `test_viewer_panels.py`: the sections test expects `[["Text", ["text-line"]], ["Key", […]], ["Show",
  [… , "sound-row"]], ["Screen", ["awake-row"]]]`, no Sound. New `test_the_settings_head_and_the_heading_in_view_stay`
  at 390 × 844 and 1280 × 800: `#more`, the panel scrolled to its end: `.ui-head`'s top equals the panel's top (±1)
  and `elementFromPoint` at its middle and at 2 px inside each end is within it (no row shows over or round it); the
  Screen heading's top equals the head's bottom (±1); scrolled so Show's rows fill the panel, Show's heading there.
  New `test_the_headings_are_larger_and_darker`: `.set-head` font-size "12.5px", colour equal to `#panel-title`'s.
  `test_the_instrument_and_the_strum_share_a_line…` becomes `test_strum_volume_is_a_row_of_show`: `#vol-lab` "Strum
  volume" and `#volumes` share a line.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_panels.py`: the new tests
  fail.
- [ ] **Step 3:** As the Interfaces say; viewer.js's section-hiding pass is unchanged.
- [ ] **Step 4:** Step 2's command: pass. The guard's css copy; the corpus; the viewer's tests.
- [ ] **Step 5:** AGENTS.md's settings bullet: "Text, Key, Show (Strum volume last), Screen; the head and the heading
  in view stay as the rows scroll (`--panel-head`)". usage.md: Sound's row goes, Strum volume under Show. Commit
  `feat(viewer): the settings' head and headings stay in view, strum volume under Show`.

### Task 2.10: The harmonica tab's bar

**Files:** `src/caracole/viewer/harptab_page.py` (`_BAR`, `_BAR_RAW`, `_row_html`), `harptab.js` (`drawHarp`, the
"sizes" layer), `harptab.css`; `.../pages/HarmonicaPage.kt` (`rowHtml`); tests `tests/test_viewer_harptab_page.py`,
`test_viewer_harptab_browser.py`, `test_viewer_theme.py`, `test_viewer_harptab_layout.py`.

**Interfaces:** consumes 2.1 and 2.2's text line. `_BAR`'s tools: the harp, Instruments, Notes, Scroll, then
`<span class="size-box" id="size-box"><button type="button" class="tool" id="more" aria-expanded="false"
aria-controls="sizes">` + the sheet's ⋯ svg + `<span class="bw">More</span></button><span class="sizes" id="sizes"
hidden role="group" aria-labelledby="sizes-head"><span class="set-head" id="sizes-head">Text</span><span
class="text-line">` + the size row and theme + `</span></span></span>`. `_BAR_RAW` cuts from `<button type="button"
class="tool notes"` to `<button type="button" class="tool play"`. `#harp-why` says the position alone ("1st
position"): `drawHarp` drops `why`. `_row_html` puts the line's last column (`span.cell`, `span.s` or `span.w`) and
its `button.rp` in one `<span class="word">`, which wraps whole. harptab.js: `sizeButton = $("more")`, its layer named
"more" (giving way as "sizes" did).

- [ ] **Step 1:** `test_viewer_harptab_page.py`: the bar test (renamed `test_the_harmonica_bar_says_instruments_notes_
  scroll_and_more`) expects those words in that order and no `id="size"`; `_BAR_RAW` has the harp's keys and Notes
  out, More in. `test_viewer_harptab_browser.py`, new `test_the_harp_button_says_the_harp_over_its_position` at 360 ×
  800 and 1280 × 800: `#harp-name` "G harp", `#harp-why` "1st position", and the header's `#facts` still says "with
  the record"; new `test_more_opens_the_text_line`: `#more` shows `#sizes` with "Text" and the size and theme on one
  line, Escape closes it, the focus back on `#more`. `test_viewer_harptab_layout.py`, new
  `test_a_lines_play_button_never_wraps_alone` at 360 × 800: each `.rp`'s top is within its `.word`'s first row
  (above the bottom of the column beside it). `test_viewer_theme.py`'s harmonica test opens `#more`.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_viewer_harptab_page.py
  tests/test_viewer_harptab_browser.py tests/test_viewer_harptab_layout.py tests/test_viewer_theme.py`: fail.
- [ ] **Step 3:** As the Interfaces say; `HarmonicaPage.rowHtml` the same `span.word` around its last column and
  button. harptab.css's `.sizes` gains `display` of a column (heading over its line) where shown.
- [ ] **Step 4:** Step 2's command: pass. The guard's `harptab` scenes; the corpus; the viewer's tests; Gradle, then
  `android/scripts/stop-all.sh --gradle`.
- [ ] **Step 5:** AGENTS.md: the Layers bullet ("`"more"` (More's Text line), … it has no More panel" becomes "its
  More, a small box with the Text line"). usage.md, the harmonica page's table: **Instruments**, **Notes**,
  **Scroll**, **More** (the text size and the theme); "The page has no settings" becomes "Its More holds the text size
  and the theme alone". Commit `feat(viewer): the harmonica tab's bar says Instruments and its More holds Text`.

### Stage 2 gates

- [ ] `nix develop -c pytest -q` (the whole suite), then `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0
  tests/test_conformance_*.py` leaves `git status --short` clean.
- [ ] `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`: BUILD SUCCESSFUL; then
  `android/scripts/device-test.sh --app` (SheetLayersBackTest opens `#more`, PinchTest clicks `#smaller`: both ids
  kept); then `android/scripts/stop-all.sh --gradle`.
- [ ] `nix develop -c python docs/screenshots/make.py`: the sheet's, its rail's and the harmonica page's pictures
  taken again, looked at, committed with `docs(screenshots): the sheet viewer's clean design`.
- [ ] `python3 -m tests.helpers.gates`: every gate it names exits 0. In Firefox, by hand at 1920 × 1080: the rail's
  two menus open and Showing changes in well under 100 ms on the longest song (stage 0's measure).

### Stage 2 rulings

- **Showing is the page's alone**: in memory (`showing`, null for the sheet's instrument), never in localStorage or the
  address, as today's tab is "not kept"; each page, a reload and a new Sheet for start it on the sheet's instrument
  (9.1).
- **Sheet for is today's instrument** unchanged: `state.inst`, `caracole-viewer-instrument`, `inst=`, a songbook's
  player and Export PDF's title; only its control moves.
- **Showing's entries** are Sheet for's, in `instruments.py`'s order, then Harmony where the sheet has a key: one list
  for both menus, so the eye finds an instrument in the same place.
- **The menus are native selects** under their phrase: the whole phrase is the target, the phone's own picker, a
  select's own arrows; the tablist and its arrow keys go.
- **The harmonica tab's page has Showing alone** (Harmonica, Guitar): its sheet is a harmonica's, nothing to choose.
- **One name, Instruments**, for both bar buttons, the rail, the sheet and Hide: what it holds changes with Showing.
- **The key's first line is its short name as the page writes it today**, "Am" over "minor" and "Bb (+2)" over
  "mixolydian", as the owner's drawings have it; the mode's word is `MODES`' lower-cased. (The tonic alone, "A" over
  "minor", would say minor once: the owner's to choose.) Without a key the button says what it says today.
- **The key's origin** is a line under the key list's head, "The sheet's key Am, from the tab".
- **Strum volume gets a visible label** under Show: four speakers alone among switches would say nothing.
- **The card grows on every kind but a chord box**, the harmonica's too (the same cut), up to 60 % of a phone's
  screen, past which it scrolls whole; a guitar's keeps 320 px, held by the guard.
- **The piano's grid shows each chord's inversion in use**, picked on the card; the grid picks nothing. Its scale's
  keyboard is C4 to B5.
- **The harmonica page's More is last**, after Scroll, as on a sheet, and opens Aa's old box with a "Text" heading, a
  small panel (9.14), not a rail.
- **The head's shape applies to the harmonica tab's page too** (its ‹, title and version line): the classes are
  shared and one design was asked for.
- **viewer.css's rules change in place** where the spec changes them, the guard's copy and scenes written again in that
  commit and named, as tests/AGENTS.md allows "on purpose".

---

## Stage 3: The Guitar Pro page

The spec's section 3 and its 9.3. Today the page has a head with ‹, the title, the line "artist · file · library", the
Sheet icon and ⋯ (`#gp-more`: `#gp-file` and the view, `fieldset#view`); a row of track chips under it (`#gp-bar`,
`#tracks`; under 600 px guitar.js makes `#tracks-open`, which opens the `dialog#tracks-sheet`); and a pill floating at
the foot (`#gp-pill`: `#play`, `#stop`, the tempo `#tempo`/`#tempo-now`). The pill and `#gp-bar` give way to one bar at
the foot, `#gp-foot`, in the sheet viewer's form (viewer.css `.bar`, `.tool`, `.bw`, `.play .disc`): five tools, an icon
over a word each. Below 1200 px Tempo, Tracks, View and More open what they hold; from 1200 px (the viewer's wide
break, `TOOLBAR`) the bar shows the slider and the chips in itself, and stays at the foot. The ids the scripts and
tests know (`play`, `stop`, `tempo`, `tempo-now`, `tracks`, `tracks-open`, `tracks-sheet`, `gp-more`, `gp-file`,
`view`) keep their names; `gp-pill` and `gp-bar` go. The page is built twice, guitar_page.py and GuitarPage.kt, byte
for byte (vectors/web/guitar.jsonl), so every markup change lands in both with the corpus regenerated. guitar.js and
guitar.css are copied into the APK as they are.

### Task 3.1: The bar at the foot, in Python and Kotlin

**Files:** `src/caracole/web/guitar_page.py` (`build_page`, `_FOOT_HEAD`, `_FOOT_TAIL`, `_VIEW` unchanged; `_BAR` and
`_PILL` removed; the docstring), `src/caracole/web/guitar.js`, `src/caracole/web/guitar.css`,
`android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt` (`FOOT_HEAD`, `FOOT_TAIL`;
`BAR`, `PILL` removed; the KDoc), `tests/test_web_guitar.py`, `tests/test_web_guitar_browser.py`,
`tests/conformance/vectors/web/guitar.jsonl` (regenerated).

**Interfaces:** after `<noscript>`, where `_PILL` was, `build_page` writes `_FOOT_HEAD + file_link + _FOOT_TAIL`:
```html
<div class="gp-foot" id="gp-foot" role="region" aria-label="Player">
<div class="gp-foot-in">
<button type="button" class="gp-tool gp-play" id="play" title="Play" disabled><span class="gp-disc">{i-play svg}{i-pause svg}</span><span class="gp-w">Play</span></button>
<div class="gp-tempo" id="tempo-box">
<button type="button" class="gp-tool" id="tempo-open" title="Tempo: 100%" aria-expanded="false" aria-controls="tempo-panel"><span class="gp-val" id="tempo-val" aria-hidden="true">100%</span><span class="gp-w">Tempo</span></button>
<div class="gp-panel" id="tempo-panel"><label class="tempo" for="tempo">{today's label: Tempo, #tempo, #tempo-now}</label></div>
</div>
<div class="gp-tracks" id="tracks" role="group" aria-label="Tracks" hidden></div>
<button type="button" class="gp-tool" id="tracks-open" aria-haspopup="dialog" aria-expanded="false" aria-controls="tracks-sheet" hidden><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.25h12v1.5H2zM2 7.25h12v1.5H2zM2 11.25h12v1.5H2z"/></svg><span class="gp-w">Tracks</span></button>
<details class="gp-pop" id="gp-view"><summary class="gp-tool"><svg viewBox="0 0 16 16" aria-hidden="true"><path fill-rule="evenodd" d="M3 1.5h10A1.5 1.5 0 0 1 14.5 3v10a1.5 1.5 0 0 1-1.5 1.5H3A1.5 1.5 0 0 1 1.5 13V3A1.5 1.5 0 0 1 3 1.5zM3 3v10h10V3zM4.5 5h7v1h-7zm0 2.5h7v1h-7zm0 2.5h7v1h-7z"/></svg><span class="gp-w">View</span></summary>
<div class="gp-menu">
{_VIEW}</div></details>
<details class="gp-pop gp-more" id="gp-more"><summary class="gp-tool"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="2.5" cy="8" r="1.6"/><circle cx="8" cy="8" r="1.6"/><circle cx="13.5" cy="8" r="1.6"/></svg><span class="gp-w">More</span></summary>
<div class="gp-menu">
<!-- _FOOT_HEAD ends here; file_link (#gp-file: Download, or a text tab's Text) -->
<button type="button" class="gp-menu-item" id="stop" disabled>Back to the start</button>
</div></details>
</div>
</div>
```
(`_FOOT_TAIL` is `"\n"` plus the last five lines.) The `i-play`/`i-pause` svgs are today's `_PILL` bytes. The head's ⋯
and `DOTS_GLYPH` go (Task 3.4 does the head); in this task `#gp-more` moves out of `.gp-acts` into the foot.

- [ ] **Step 1:** In `tests/test_web_guitar.py`, rewrite the pill part of
  `test_the_page_holds_the_file_and_loads_alphatab_by_its_hash` and add `test_the_foot_is_the_sheets_bar_five_tools_in_order`:
  `'id="gp-pill"' not in html`, `'id="gp-bar"' not in html`, `'class="gp-go"' not in html`; the foot after `id="score"`;
  `html.index(x)` increasing for `id="play"`, `id="tempo-open"`, `id="tracks"`, `id="tracks-open"`, `id="gp-view"`,
  `id="gp-more"`; each of `<span class="gp-w">Play</span>`, `Tempo`, `Tracks`, `View`, `More` in the foot once;
  `<span class="gp-val" id="tempo-val" aria-hidden="true">100%</span>` in it; More's menu (split on
  `id="gp-more"`, up to `</details>`) holds `id="gp-file"` before
  `<button type="button" class="gp-menu-item" id="stop" disabled>Back to the start</button>`; `fieldset class="view"`
  inside `id="gp-view"`'s split, not More's; `#play` has no `aria-label`. The 44 px loop adds `id="tempo-open"` and
  `id="tracks-open"`.
- [ ] **Step 2:** `nix develop -c pytest -q tests/test_web_guitar.py`: fails on `id="gp-pill"` still there.
- [ ] **Step 3:** guitar_page.py: `_FOOT_HEAD`/`_FOOT_TAIL` as above, `_BAR` and `_PILL` deleted, `build_page` writes
  the foot after `<noscript>`. guitar.js:
  - `const wide = window.matchMedia("(min-width: 1200px)")`; in the sheet's code every `narrow.matches` becomes
    `!wide.matches` (`openSheet`'s guard, `closeSheet`'s focus `(wide.matches ? buttons[shown[0]].show : opener)`), and
    its listener is `wide.addEventListener("change", () => { if (wide.matches) closeSheet(); })`. `narrow` (599 px)
    still picks Tab only and the 0.8 scale.
  - `opener = $("tracks-open")`, shown by `opener.hidden = bar.hidden` (the creation, `.now`, `.count` and ▴ go, and
    `mark()` writes no text into it).
  - `const viewMenu = $("gp-view")`; the ⋯ code (toggle, `menuAway`, Escape) runs for each of `[more, viewMenu]`, and
    one opening closes the other; a view's `change` closes `viewMenu`.
  - `playerStateChanged` sets `play.querySelector(".gp-w").textContent` and `play.title` to "Pause" or "Play" (no
    `aria-label`); `stop`'s click also sets `more.open = false`.
  - `tempo`'s `input` also writes `$("tempo-val").textContent = percent + "%"` and
    `$("tempo-open").title = "Tempo: " + percent + "%"`.
  - `#gp-left` goes after `header.gp-head` (`document.querySelector("header.gp-head").after(note)`).
  guitar.css: `.gp-pill`, `.gp-go`, `.gp-bar` and `.page.gp`'s 96 px go. New, after the viewer's values:
  - `:root { --gp-foot: calc(63px + env(safe-area-inset-bottom)); }`, `.page.gp { padding-bottom: calc(var(--gp-foot) + 19px); }`;
  - `.gp-foot`: viewer.css `.bar` (fixed, left/right/bottom 0, `z-index: 8`, padding `4px max(8px, safe-left)
    calc(4px + safe-bottom)`, top border, `--surface`, its shadow), no `.away`;
  - `.gp-foot-in { display: flex; align-items: center; justify-content: space-around; gap: 4px; max-width: 728px; margin: 0 auto; }`;
  - `.gp-tool`: `.bar .tool`'s column (icon slot 34 px, gap 3 px, 54 px tall), `flex: 1 1 0; max-width: 88px; min-width: 44px`,
    `border-radius: var(--radius-l)`, `list-style: none` and no `::-webkit-details-marker`; `.gp-w` as `.bw`
    (.66rem, 600, muted), accent where `[aria-expanded="true"]` or `details[open] > summary`; `.gp-tool svg` 16 px;
  - `.gp-disc` as `.bar .play .disc` (34 px, accent, `--on-accent`), its svgs 16 px, `.gp-play.playing .i-play`
    hidden; `.gp-val` the slot's line, `font-weight: 700; font-size: .82rem; font-variant-numeric: tabular-nums`;
  - `.gp-pop { position: relative; }`, `.gp-pop .gp-menu { top: auto; bottom: calc(100% + 8px); right: 0; }`,
    `.gp-menu button.gp-menu-item` with `.gp-menu-item`'s look, `:disabled` muted;
  - `@media (pointer: coarse)` `.gp-tool { min-height: 48px; }`;
  - `@media (max-width: 1199.98px) { .gp-tracks { display: none; } #tempo-box:not([data-open]) .gp-panel { display: none; } }`,
    `@media (min-width: 1200px) { #tempo-open, #tracks-open { display: none; } }`; the 599 px block keeps the h1's size alone.
- [ ] **Step 4:** In `tests/test_web_guitar_browser.py` the tests naming what went: `test_play_starts_on_a_click_and_stop_stops`
  and the text tab's test press `#gp-more > summary` before `#stop` and assert More shut after; Play's checks read
  `accessible_names(page, "#play") == ["Pause"]` and `#play .gp-w` "Pause"; `test_a_phone_gets_the_tab_alone_…`'s
  targets are `#gp-foot button, #gp-foot summary, .gp-head a` (none under 44 px) and its five middles are
  `#play, #tempo-open, #tracks-open, #gp-view > summary, #gp-more > summary` (within 4 px), its view chosen through
  `#gp-view > summary`; `test_the_button_is_named_by_its_words_…` becomes
  `test_the_tracks_tool_is_named_tracks` (`accessible_names == ["Tracks"]`); line 499's `.now` assertion becomes
  `#tracks-open .gp-w` "Tracks"; `test_a_sheet_open_as_the_screen_widens_…` widens to 1280 × 1000; `#gp-left`'s
  `previousElementSibling.className == "gp-head"`; `test_the_menu_holds_the_file_and_the_view_…` is split into More
  (Download, Back to the start) and View (`#gp-view > summary`, `.view label`), each closing on Escape, a press on
  `#score` and a choice. `test_the_player_floats_…` becomes `test_the_foot_is_the_sheets_bar`, same parameters
  (390 × 844 touch light, 1280 × 800 dark): `#gp-foot` fixed, its bottom `height ± 1`, left 0, right `width`, height
  60 to 70; `#play .gp-disc`'s background the accent; `ICONS` is `.gp-back, .gp-sheet` alone; scrolled to the end the
  score's bottom ≤ the foot's top.
- [ ] **Step 5:** `nix develop -c pytest -q tests/test_web_guitar.py tests/test_web_guitar_browser.py tests/test_page_calm.py`: pass.
- [ ] **Step 6:** GuitarPage.kt: `FOOT_HEAD`/`FOOT_TAIL` the same bytes, `build` writes them where `PILL` was;
  `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py`, then
  `nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py` clean and
  `nix develop ./android -c gradle -p android test -x testReleaseUnitTest` (GuitarReplay) passing.
- [ ] **Step 7:** Commit `feat(guitar): one bar at the foot in the sheet's form, Play, Tempo, Tracks, View and More`.

### Task 3.2: What the tools open, below 1200 px

**Files:** `src/caracole/web/guitar.js`, `src/caracole/web/guitar.css`, `tests/test_web_guitar_browser.py`.

**Interfaces:** `#tempo-box[data-open]` and `#tempo-open[aria-expanded]`; `#tempo-panel` a panel over the score, docked
on the bar; `#gp-view`, `#gp-more` popovers opening upward; `dialog#tracks-sheet` as today, opened by `#tracks-open`.

- [ ] **Step 1:** New tests at `PHONE` (390 × 844, touch):
  `test_tempo_opens_its_slider_over_the_bar_and_says_its_value`: press `#tempo-open` → `aria-expanded` "true",
  `#tempo-panel` displayed, its bottom ≤ `#gp-foot`'s top, its left ≥ 0 and right ≤ 390, `#tempo` ≥ 200 px wide;
  value 75 and `input` → `#tempo-val` "75%", `#tempo-open` title "Tempo: 75%", `caracoleGuitar.playbackSpeed` 0.75;
  Escape → closed, focus on `#tempo-open`; opened again, a press on `#score` closes it; opened again, `#gp-more > summary`
  closes it (one open at a time).
  `test_more_holds_the_file_and_back_to_the_start`: play until `timePosition > 500`, open More, its menu's bottom ≤
  the foot's top, press `#stop` → `dataset.player` "paused", `timePosition === 0`, More shut.
  `test_a_window_under_1200_px_has_the_tracks_tool_and_its_sheet` (900 × 800, mouse): `#tracks` not displayed,
  `#tracks-open` 44 px at least, its press opens `#tracks-sheet`.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 tests/test_web_guitar_browser.py -k "tempo_opens or back_to_the_start or under_1200"`:
  the first fails on `aria-expanded` "false".
- [ ] **Step 3:** guitar.js: `const tempoBox = $("tempo-box"), tempoOpen = $("tempo-open")`; `shutTempo(refocus)`
  removes `data-open`, sets `aria-expanded` "false", drops the captured outside-click listener, focuses `tempoOpen`
  when asked; its click toggles; a captured `click` outside `tempoBox` shuts; Escape inside `tempoBox` shuts with
  refocus (`stopPropagation`); `wide`'s change shuts; opening it shuts `more` and `viewMenu`, and their `toggle` to
  open shuts it. guitar.css, below 1200 px: `.gp-panel { position: fixed; z-index: 8; left: 12px; right: 12px;
  bottom: calc(var(--gp-foot) + 8px); display: flex; padding: 6px 16px; border: 1px solid var(--border-strong);
  border-radius: var(--radius-l); background: var(--surface); box-shadow: 0 10px 30px rgb(0 0 0 / 18%); }`,
  `.gp-panel .tempo input { flex: 1 1 auto; width: auto; }`.
- [ ] **Step 4:** The same command, then the whole file: pass.
- [ ] **Step 5:** guitar.js and guitar.css only: the corpus records their hashes, so regenerate it and run Gradle as
  in Task 3.1 Step 6.
- [ ] **Step 6:** Commit `feat(guitar): Tempo opens its slider, More holds the file and Back to the start`.

### Task 3.3: The wide screen's bar

**Files:** `src/caracole/web/guitar.css`, `src/caracole/web/guitar.js`, `tests/test_web_guitar_browser.py`.

**Interfaces:** from 1200 px `#gp-foot` is one row: `#play`, `#tempo-panel` (the slider and `#tempo-now`), `#tracks`
(the chips, scrolling sideways in their own box), `#gp-view`, `#gp-more`; tools as the viewer's wide `.bar .tool` pills.

- [ ] **Step 1:** `test_a_wide_screen_s_bar_holds_the_slider_and_the_chips`, parametrized `[(1280, 800, False),
  (1280, 800, True)]` (light, dark): `#tempo-open` and `#tracks-open` not displayed; `#tempo` and `#tracks` inside
  `#gp-foot` and displayed; five `#tracks .track`; the middles of `#play`, `#tempo`, `#tracks`, `#gp-view > summary`,
  `#gp-more > summary` within 4 px; `#gp-foot` 70 px tall at most; `#tracks`' right ≤ `#gp-view`'s left; the chip
  shown (`.show[aria-pressed=true]`) wholly within `#tracks`' box; a chip's speaker still mutes
  (`changeTrackMute` as `test_each_track_mutes_on_its_own_…`); `#play .gp-disc`'s background the accent;
  `test_a_wide_screen_keeps_its_chips_and_no_sheet` unchanged.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 tests/test_web_guitar_browser.py -k wide_screen_s_bar`: fails on the
  middles (the tools are columns).
- [ ] **Step 3:** guitar.css `@media (min-width: 1200px)`: `.gp-foot { padding: 9px max(16px, safe-right)
  calc(9px + safe-bottom) max(16px, safe-left); }` (63 px with its line), `.gp-foot-in { max-width: none;
  justify-content: flex-start; gap: 8px; }`, `.gp-tool` as viewer.css's wide `.bar .tool` (row, gap 7 px, 44 px tall,
  padding `0 15px 0 12px`, `var(--radius-pill)`, `--surface`, inset 1 px `--border`, `flex: none; max-width: none`),
  `.gp-w { font-size: .84rem; color: var(--text); }`, `.gp-disc` 26 px; `.gp-panel { display: flex; }` with
  `.tempo input { width: 9rem; }`; `.gp-tracks { flex: 1 1 auto; min-width: 0; flex-wrap: nowrap; overflow-x: auto;
  scrollbar-width: thin; }`, `.track .show { max-width: 11rem; }`. guitar.js `mark()`: on a wide screen the first chip
  shown is brought into `#tracks`' view by setting `bar.scrollLeft` (never `scrollIntoView`, which may move the page).
- [ ] **Step 4:** The whole browser file and test_page_calm.py (radii: tokens alone): pass.
- [ ] **Step 5:** Corpus and Gradle as Task 3.1 Step 6. Commit `feat(guitar): from 1200 px the bar holds the tempo's slider and the track chips`.

### Task 3.4: The head's one line, and Play scrolls nothing

**Files:** `src/caracole/web/guitar_page.py`, `GuitarPage.kt`, `src/caracole/web/guitar.js`, `src/caracole/web/guitar.css`,
`tests/test_web_guitar.py`, `tests/test_web_guitar_browser.py`, the corpus.

**Interfaces:** `.gp-sub` = `<span class="by">{artist}</span><span class="sep" aria-hidden="true">·</span><span
class="file" title="{name}">{label}</span>` (no `.by`/`.sep` without an artist), never `library_name.markup()`;
`library_name` still gives the icon and `<title>`. `<nav class="gp-acts" aria-label="This song">` written only with a
sheet, holding `.gp-sheet` alone; `DOTS_GLYPH` deleted. guitar.js `follow(beat)`.

- [ ] **Step 1:** test_web_guitar.py: `test_the_page_says_which_library_after_the_artist_line_with_its_badge` becomes
  `test_the_files_line_names_no_library_but_the_tab_title_does`: the sub is exactly
  `<span class="by">Band</span><span class="sep" aria-hidden="true">·</span><span class="file" title="guitar-1.gp">Guitar Pro 1</span>`,
  `libname` not in it, `<title>` the `LibraryName("Tabs", "Demo").title(...)` one; the head (split on
  `</header>`) holds no `<details`; without a sheet no `gp-acts`. Browser, at 390 × 844 touch, light and dark, a song
  whose artist is "The Rather Long Named Traditional Ensemble": `.gp-sub` one line (height < 1.6 × its line height),
  `.sep` and `.file` on one top, `.file` not cut (`scrollWidth <= clientWidth`), `.sep`'s right < `.file`'s left.
  `test_play_scrolls_nothing_while_the_bar_played_is_in_view` (390 × 844 touch): ready, `scrollY` 0, press `#play`,
  wait `timePosition > 1000`, `scrollY` still 0 and `.gp-head`'s top ≥ 0.
  `test_playing_brings_the_bar_played_into_view_above_the_foot`: scrolled to the end, press `#play` (from the start),
  wait `scrollY < end`, then `.at-cursor-bar`'s top ≥ 0 and bottom ≤ `#gp-foot`'s top.
- [ ] **Step 2:** `nix develop -c pytest -q tests/test_web_guitar.py` and `-n 0 tests/test_web_guitar_browser.py -k "scrolls_nothing or into_view or one_line"`:
  fail on `libname`, and on `scrollY` 244-ish after Play.
- [ ] **Step 3:** guitar_page.py and GuitarPage.kt as the Interfaces. guitar.css: `.gp-sub { flex-wrap: nowrap;
  white-space: nowrap; }`, `.gp-sub .by { min-width: 0; overflow: hidden; text-overflow: ellipsis; }`,
  `.gp-sub .sep, .gp-sub .file, .gp-tip { flex: none; }`; `.gp-sub .libname` goes. guitar.js: the Play handler's
  switch to `ScrollMode.Continuous` and `scrollOffsetY` go (alphaTab stays `ScrollMode.Off`; its own off-screen mode
  counts the window under the bar as in view); `api.playedBeatChanged.on(follow)`, where `follow` returns unless
  `dataset.player` is "playing", takes `api.renderer.boundsLookup.findBeat(beat).barBounds.masterBarBounds.visualBounds`
  (relative to `#score .at-surface`), its top in the window `surface.getBoundingClientRect().top + b.y`, the room
  `$("gp-foot").getBoundingClientRect().top`, and only when `top < 0 || top + b.h > room` scrolls the window to
  `scrollY + top - 12` (`behavior` "smooth", "auto" under `prefers-reduced-motion: reduce`).
- [ ] **Step 4:** Both commands, then the whole of both files: pass. Corpus regenerated and Gradle as Task 3.1 Step 6.
- [ ] **Step 5:** Commit `fix(guitar): the head's line keeps to one line with no library name, and Play scrolls nothing`.

### Task 3.5: The words, the picture and the phone

**Files:** the docstrings of guitar_page.py, guitar.js, guitar.css and GuitarPage.kt's KDoc (each states the page as
built); `src/caracole/web/AGENTS.md` (the guitar_routes.py bullet: `#gp-foot` and its five tools, `#stop` in More,
1200 px, no library on `.gp-sub`, `follow`); `docs/usage.md` (the paragraph at "Open in the browser goes to
`/guitar?file=…`"); `docs/screenshots/make.py` (`guitar-pro`'s clip `None`, the whole window with its bar) and
`docs/screenshots/guitar-pro.png`; `android/app/src/androidTest/kotlin/io/github/danielhp95/caracole/GuitarPageTest.kt`.

- [ ] **Step 1:** GuitarPageTest.kt: both `tap(main, "#stop")` follow `tap(main, "#gp-more > summary")`.
- [ ] **Step 2:** usage.md: "The player is a bar at the foot: **Play** (**Pause** while it plays), **Tempo** (the
  slider, 50 to 125 %), **Tracks**, **View** (Tab only or Score and tab) and **More** (Download, a text tab's Text,
  and Back to the start). On a screen 1200 px wide or more the bar holds the slider and the track chips itself." The
  head sentence loses ⋯.
- [ ] **Step 3:** `nix develop -c python docs/screenshots/make.py`, then keep `guitar-pro.png` alone
  (`git restore` the other pictures); look at it: the bar at the foot, no row of chips under the head.
- [ ] **Step 4:** `android/scripts/device-test.sh GuitarPageTest`, then `android/scripts/stop-all.sh --gradle`.
- [ ] **Step 5:** Commit `docs(guitar): the bar at the foot in usage.md, web/AGENTS.md and the Guitar Pro picture`.

### Stage 3 gates

- `nix develop -c pytest -q` (the whole suite).
- `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, then `git status` clean.
- `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`.
- `android/scripts/device-test.sh GuitarPageTest` (the app's class this page touches).
- `python3 -m tests.helpers.gates --list` agreeing with the above; `android/scripts/stop-all.sh --gradle`.

### Stage 3 rulings

- **Stop goes into More** as "Back to the start" (`#stop`): alphaTab's `playPause` pauses in place, so Pause does not
  return to the start (spec 9.3); the id stays so the app's test and the script keep it.
- **More holds** the file (`#gp-file`, Download or Text) and Back to the start; the view is View's alone (one way).
- **View opens a popover** with today's `fieldset#view` (Tab only, Score and tab), not a one-tap toggle: it keeps the
  fieldset's disabled state for a track with no tab and the two words.
- **Tempo's panel on a phone** is a panel docked over the bar, the slider at full width and its %; the button's top
  line is the value ("100%"), its word Tempo; its name "Tempo" (the value `aria-hidden`; the slider's output says it).
- **Tracks on a phone** opens today's `dialog#tracks-sheet`; the tool says "Tracks" only, the track shown leaving its
  words (the sheet's ticks say it). With one track the tool is hidden: four tools.
- **"Wide" is 1200 px**, the viewer's break: five chips do not fit beside the rest under it. The 600 px break keeps
  choosing Tab only and the 0.8 scale.
- **On a wide screen the chips keep one row** and scroll sideways in their box, so the bar's height, and the room the
  page leaves for it, never change.
- **Play scrolls nothing** while the bar played is in view; playing, the page moves only to bring that bar back above
  the foot (`follow`), never alphaTab's Continuous mode, whose first move hid the head (244 px, row 10).
- **The artist is cut** with an ellipsis where the line is too long; the file's label never is.
- **The `<title>` and the icon keep the library's name**: the spec takes it off the head's line alone.

---

## Stage 4: The library page

The spec's 4.1, 4.2, the page's side of 4.4 and 4.6, the library bullets of "One design", and 9.5, 9.10, 9.11. Every
file is in `src/caracole/library_assets/` but `library_page.py`'s data member; the phone inlines the same files
(android/server's `LibraryPage.served`, from `data/caracole/page/library_assets.json`), so each task regenerates the
corpus and runs the phone's JVM tests, and no Kotlin changes in this stage. Words are stage 1's (it lands first): the
computer's fifth tab says **Sync** (sync-tab.html said Share), Add to a songbook has no "…", "library" everywhere; the
tests below are written in them. Order: the tab row (4.1) and the foot (4.2) are CSS and one function each; then the
message (the piece 4.6 needs), then a sync's outcome said in it, then Getting started, then the docs and pictures.

What the code does today, which the tasks start from:
- **The tab row** (body.html `.masthead.lib > .tabs[role=tablist]`, tabs.js): Library, Songbooks, Sites; served, Journal
  (`library_page._requests_tab`, LibraryPage.kt `RequestsTab.tab`); caracole serve's alone, Sync (sync-tab.html,
  `_sync_tab` for `WebControls.sync == "tab"`). So the phone has four, the computer five, the file three. Under 720 px
  the row scrolls (library.css `overflow: auto hidden`), its edge tab cut with no cue; under 380 px the computer's
  tabs take a row of their own (sync.css). From 720 px they fit. The mark and the word are `.app` in the grid's `app`
  area. tabs.js `show()` already scrolls the chosen tab into the row on every show, the page's first included, but
  to the row's very edge, where a fade would cover it.
- **The foot** (card.js `foot`, `sitesOf`; card.css `.foot`, `.foot-sites`): `.again` Fetch again, the book button,
  `form.remove`, then `.foot-sites` (`margin-left: auto`), every site of `song_sites.ORDER` that is on (up to nine:
  iReal Pro once asked, YouTube on its route; seven is the usual), each a `tapTip` whose button is 24 px wide at least
  and 44 tall over a 16 px mark (`--mark`, rows.css letters 8 px); `none` grey at .45, `unasked` .3 dashed. With a 4 px
  gap and an 8 px lead the row needs 312 px for seven: on a phone the marks wrap to a second row.
- **An empty library** (library.js `render`, `!songs.length`): "No songs", then "Add a line to wanted.txt, or run
  `caracole add ARTIST TITLE`. The next run lists it here." on all three pages; `#q`'s placeholder "Search songs".
- **No message at the foot exists.** The page's live regions are `#count`, `#bar-status`, `#prog` and each line's
  progress; the tray (requested.html `#tray`, fixed at the foot's right) lists requests. A job's outcome reaches the
  page by `/jobs.json` (library.js `track`, `apply`, `paint`, then `caracole:job`); a sync the sheet follows ends in
  sync.js `showJob` (`ended`, `drawDone` only `if (sheet.open)`). The phone says a share's outcome in a Toast
  (ShareActivity `tell`) and a sync's in the bar's line (SyncLine): stage 5's to move.
- **What only the phone knows** reaches its page through the data's `server` member, which `LibraryPage.withServer`
  writes from `ServerControls` (the vector's `server` holds it to `build_library_page`'s for the phone's controls,
  `SERVER_CONTROLS`, whose `sync` is None).

### Task 4.1: The tab row fades at its trailing edge, the tab in use clear of it

**Files:** `src/caracole/library_assets/tabs.js`, `library.css`, `AGENTS.md` (the tabs bullet);
`tests/test_library_tabs.py`; `tests/conformance/` (regenerated).

**Interfaces:**
- library.css: `.masthead.lib .tabs { --tabs-fade: 32px; }`; under 720 px
  `.masthead.lib .tabs[data-more] { mask-image: linear-gradient(to right, #000 calc(100% - var(--tabs-fade)), transparent); }`.
- tabs.js: `list.dataset.more` is `"end"` while more of the row lies past its trailing edge
  (`list.scrollLeft + list.clientWidth < list.scrollWidth - 1`), absent else; `const fade = () => …` sets it, run on
  the list's `scroll` (passive), by a `ResizeObserver` on the list, and at the end of `show()`. `const inView = (tab) =>
  …` replaces `show()`'s inline scroll: the tab whole between the row's left and its right less `--tabs-fade` (the last
  tab: the right itself), by `list.scrollLeft` alone; the observer runs `inView(current tab)` then `fade()`.
- For stage 5 (4.5): the fade belongs to `.tabs` alone. Sync and More go after it in the masthead's grid, outside the
  scroller, and `fade()` and `inView()` read the list's own box, so they need no change.

- [ ] **Step 1: The failing tests.** In `tests/test_library_tabs.py`, after the 48 px test, a script `EDGE` returning
  `{scroll, client, left, more: row.dataset.more || null, mask: getComputedStyle(row).maskImage, row: [left, right],
  tab: [left, right] of the selected tab, fade: parseFloat(getComputedStyle(row).getPropertyValue('--tabs-fade'))}`,
  and:
  - `test_a_row_too_wide_fades_at_its_end_and_keeps_the_tab_in_use_clear_of_it`, parametrized `width` 360, 390 and
    `page` `"phone"` (`WebControls(csrf="tok", active=1, sync="sheet", in_app=True)`: four tabs) and `"computer"`
    (`sync="tab"`: five), `Browser(width=width, height=844, mobile=True)`, opened at `#tab=songbooks`: `more == "end"`
    exactly when `scroll > client + 1` at `left == 0`, and `"linear-gradient" in mask` then, `mask == "none"` else; the
    Songbooks tab's left ≥ row left − 0.5 and its right ≤ row right − fade + 0.5. For `"computer"` at 390,
    `scroll > client` (five never fit there today). Then `caracoleTabs.show('requests')` (the Journal, last but one or
    last): its box inside `[row left, row right]`, and on the phone's page, where it is last, `more is None`. Then
    `row.scrollLeft = 0` and a `scroll` event: `more == "end"` again where the row overflows.
  - `test_on_a_wide_screen_the_tabs_fit_with_no_fade`: the computer's page at 1280 × 900: `scroll <= client`,
    `more is None`, `mask == "none"`.
- [ ] **Step 2: See them fail.** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_library_tabs.py -k
  "fades or no_fade"`. Expected: the first fails on `more` (None where the row overflows); the wide one passes
  already (it guards the change).
- [ ] **Step 3: The code.** library.css and tabs.js as in Interfaces; `show()` calls `inView(chosen)` where its
  `if (list.scrollWidth > list.clientWidth) { … }` block was, then `fade()`.
- [ ] **Step 4: Pass.** The command of step 2: 9 passed (8 and 1); then
  `nix develop -c pytest -q -n 0 tests/test_library_tabs.py tests/test_library_name_pages.py`: all pass.
- [ ] **Step 5: Notes, corpus, phone.** library_assets/AGENTS.md, "The page's tabs" bullet: "… scrolling sideways when
  five don't fit, ending in a fade (`--tabs-fade`, 32 px) while more lies past its trailing edge (`data-more="end"`,
  tabs.js `fade`), the tab in use kept whole and clear of the fade as the page opens, as the tab changes and as the
  row resizes (`inView`); from 720 px they fit and nothing fades". Then
  `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`,
  `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`, `android/scripts/stop-all.sh --gradle`:
  `git status --short` names the three files, the test and `tests/conformance/` alone; BUILD SUCCESSFUL.
- [ ] **Step 6: Commit.** `fix(library): the tab row fades at its end and keeps the tab in use in view`

### Task 4.2: The card's foot is one row, its marks 22 px

**Files:** `src/caracole/library_assets/card.css`, `AGENTS.md` (the card's parts bullet);
`tests/test_library_card.py`; `tests/conformance/` (regenerated).

**Interfaces:** card.css only; card.js's `foot` and `sitesOf` keep their markup.
- `.foot { gap: 0; }` (the three icons touch, each its own 44 × 44).
- `.foot-sites { --mark: calc(22 * var(--sp)); --mark-gap: calc(2 * var(--sp)); gap: 0 var(--mark-gap); padding-left: 0; }`.
- `.foot-sites .site-tip > .tap-tip-btn { min-width: calc(22 * var(--sp)); padding: 0; }` (and the coarse rule the
  same): a target 22 wide and 44 tall, 24 from the next one's start (WCAG 2.5.8's spacing: 24 px circles never cross).
- `.foot-sites span.source { font-size: 10px; }` (no `--sp` in a font size: the app's text zoom sizes it already).
- Faint stays rows.css's: `none` grey at .45, `unasked` .3 dashed. Seven marks and the three icons: 132 + 166 =
  298 px, the drawing's; the foot keeps `flex-wrap: wrap`, so where it is narrower the marks drop whole to a row of
  their own, right-aligned by their `margin-left: auto`.

- [ ] **Step 1: The failing test.** In `FOOT`, note also `centres` (each foot child's `Math.round((top + bottom) / 2)`),
  `marks22` (each `.foot-sites .source`'s rounded `[width, height]`), `letters` (each `span.source`'s computed
  `fontSize`), `lefts` (each `.foot-sites .tap-tip-btn`'s left), `tall` (each one's height) and `markTops` (each one's
  rounded top). Parametrize `test_the_foot_is_fetch_again_a_songbook_and_remove_then_every_site` with `("320,640",
  True)` added, its names' title "Add to a songbook" (stage 1's), and replace its last assertion with:
  `min(widths) >= 22`, consecutive `lefts` at least 23.5 apart, `min(tall) >= 44`, `set(map(tuple, marks22)) ==
  {(22, 22)}`, `set(letters) <= {"10px"}`, `inside`, `not sideways`; at 360, 390 and 1280 `max(centres) - min(centres)
  <= 1` (one row; Step 2's run prints how many marks Hotel California has: at most seven for this to hold, iReal
  Pro and YouTube being absent from it);
  at 320 `len(set(markTops)) == 1` (the marks one row, under the icons where they don't fit).
- [ ] **Step 2: See it fail.** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_library_card.py -k
  foot_is_fetch_again`. Expected: 4 failed, on `marks22` ({(16, 16)}) and, at 360 and 390, `centres` (two rows).
- [ ] **Step 3: The CSS** as in Interfaces; the comment above `.foot` says one row, the marks 22 px at a 24 px pitch.
- [ ] **Step 4: Pass.** The command of step 2: 4 passed. Then `nix develop -c pytest -q -n 4 tests/test_library_card.py
  tests/test_library_card_place.py tests/test_library_plays.py tests/test_page_calm.py tests/test_library_long.py`:
  all pass (a site's tip still opens over the card, the radii are the tokens').
- [ ] **Step 5: Notes, corpus, phone.** AGENTS.md's foot words: "at its end `.foot-sites`, every site's mark, 22 px
  (its letters 10 px), in its state's look, each a tapTip of its words, its target 22 px wide and 44 tall at a 24 px
  pitch: one row with the three icons from a 360 px phone, the marks a row of their own under them at 320". Corpus
  and Gradle as in 4.1 step 5.
- [ ] **Step 6: Commit.** `fix(library): a card's foot is one row, its site marks 22 px`

### Task 4.3: A message at the foot

**Files:** create `src/caracole/library_assets/message.js`, `message.css`; modify `body.html`, `library.js`,
`library.css` (the tray), `src/caracole/library_page.py` (`STYLESHEETS`, `SCRIPTS`, `WebControls`'s docstring:
`timers`' `say`), `AGENTS.md` (a new bullet under "Songs gone, and the page's tabs"); create
`tests/test_library_message.py`; `tests/conformance/` (regenerated: `library_assets.json` gains both files).

**Interfaces:**
- body.html, right before `<footer class="footer">`:
  `<div class="say" id="say" role="status"><div class="say-box" id="say-box" hidden><p class="say-text"
  id="say-text"></p><a class="say-go" id="say-go" hidden></a></div></div>` (the region always in the page, so each
  message is read once; no `<dialog>`, which PullToSync's `OPEN_LAYER_JS` would read as a layer open).
- `library_page.STYLESHEETS` gains `"message.css"` after `"requests.css"`; `SCRIPTS` `"message.js"` between
  `"card.js"` and `"library.js"`.
- message.js: `window.caracoleMessage = Object.freeze({ say, leaveAfter })`.
  `say(text, label, href)`: the box shown with `text`; with a `label` and an `href` that starts with `#` or with
  `/app/` (the phone's app answers those itself, stage 5), `#say-go` shown, its text `label`, its `href` the address
  (any other `href`: no action); a second `say` replaces the first.
  It leaves (`hidden`, the region emptied) `SAY_FOR` ms after it shows (6000; `leaveAfter(ms)` sets it), the count
  held while a pointer is over the box or the focus is in it, and when its action is pressed. `#say-go` pressed with
  `#song=<id>`: `preventDefault()` and `document.dispatchEvent(new CustomEvent("caracole:song", { detail: { id } }))`;
  any other `#…` is a plain link, which tabs.js (`#tab=`) and sync.js's `hashchange` (`#sheet=`) answer.
- message.css: `.say` fixed, `left: 16px; right: 16px; bottom: calc(16px + env(safe-area-inset-bottom)); z-index: 4;
  display: flex; justify-content: center; pointer-events: none`; `.say-box` `pointer-events: auto; width: min(560px,
  100%); display: flex; align-items: center; gap: 12px; min-height: calc(48 * var(--sp)); padding: 4px 4px 4px 16px;
  border-radius: var(--radius-l); background: var(--text); color: var(--bg); box-shadow: var(--card-shadow)`;
  `.say-go` a 44 px tall text button in `--accent`'s dark-on-light pair, `margin-left: auto`. While shown,
  `body.saying` and `--say-h` (the box's height, message.js) on `:root`; library.css:
  `body.saying .tray { bottom: calc(24px + env(safe-area-inset-bottom) + var(--say-h, 56px)); }`.
- library.js: `window.caracoleMessage.leaveAfter(paced("say", 6000))` once; a `caracole:song` listener,
  `openSong(id)`: on the page (`lines.get(byIndex.get(id))` connected), the Library tab shown
  (`window.caracoleTabs.show("library")`), the line scrolled to the centre and its chevron (`.line-more`) clicked where
  `aria-expanded` isn't `"true"`; not on the page (a song filed since it loaded), `location.replace("#song=" + id +
  "&open=1")` then `location.reload()`, and `toSong()` opens the card too where the address has `open=1`.
- For stage 5: the app says a share's outcome, while it is in front, by
  `evaluateJavascript("window.caracoleMessage && window.caracoleMessage.say(\"Filed in Greensleeves\", \"Open\", \"#song=12\")")`
  (its texts as JSON strings); one piece on both devices.

- [ ] **Step 1: The failing tests,** `tests/test_library_message.py` (`pytestmark = CHROMIUM_MARKS`), the served
  page written as test_library_tabs.py's are, two songs (`add_song(conn, "Traditional", "Greensleeves")`, Radiohead's
  Creep), `WebControls(csrf="tok", sync="tab", timers={"say": 600})`:
  - `test_a_message_says_its_words_with_one_action_and_leaves_by_itself`, at 390 × 844 mobile and 1280 × 900: after
    `caracoleMessage.say('Filed in Greensleeves', 'Open', '#song=<id>')`, `#say-box` shown, `#say-text` "Filed in
    Greensleeves", one link in it, "Open"; `#say`'s role `status`; the box inside the window, under its foot's 16 px;
    no `dialog[open]`; then `wait("document.getElementById('say-box').hidden")` and the region's text "".
  - `test_open_opens_the_songs_card`: `say(…, 'Open', '#song=<Greensleeves' id>')`, `#say-go` clicked: Greensleeves'
    `.line-more` `aria-expanded="true"`, the box hidden, the address unchanged (`location.hash` as before).
  - `test_the_message_stays_while_the_focus_is_in_it`: `#say-go` focused, 1.5 s waited (the `say` timer 600): still
    shown; blurred: hidden within 2 s.
  - `test_an_action_that_leaves_the_page_is_none`: `say('x', 'Go', 'https://example.org/')`: `#say-go` hidden;
    `say('x', 'Settings', '/app/settings?card=computer')`: `#say-go` shown, its `href` ending
    `/app/settings?card=computer`.
  - `test_open_for_a_song_filed_since_the_page_loaded_reloads_onto_its_card` (the live app, as test_web_page.py's
    tray tests open the page): a third song added to the database after the page loaded, `say('Filed in Shenandoah',
    'Open', '#song=<its id>')`, `#say-go` clicked: the page loads again and Shenandoah's `.line-more` is
    `aria-expanded="true"`.
  - `test_the_message_never_covers_the_tray`: a lookup queued twice so the tray shows (test_web_page.py's tray
    tests' way), then a `say`: the tray's and the box's rectangles don't intersect, at 390 and 1280.
- [ ] **Step 2: See them fail.** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_library_message.py`:
  every test fails on `caracoleMessage` undefined.
- [ ] **Step 3: The code** as in Interfaces.
- [ ] **Step 4: Pass.** The command of step 2: all pass. Then `nix develop -c pytest -q -n 4
  tests/test_library_assets.py tests/test_page_calm.py tests/test_web_page.py tests/test_library_remove.py`: pass.
- [ ] **Step 5: Notes, corpus, phone.** AGENTS.md: "**A message at the foot** (message.js, message.css: the spec's
  4.6): `window.caracoleMessage.say(text, label, href)`, one action at most, a link to this page; it leaves after
  `SAY_FOR` (6 s; `timers.say`), held while pointed at or focused; `#song=<id>` opens that song's card
  (`caracole:song`, library.js `openSong`); the tray rises above it (`body.saying`, `--say-h`)." Corpus and Gradle as
  in 4.1 step 5 (`library_assets.json` gains the two names).
- [ ] **Step 6: Commit.** `feat(library): a message at the foot with one action`

### Task 4.4: A sync's outcome at the foot, Choose where it left changes on both sides

**Files:** `src/caracole/library_assets/sync-words.js`, `sync.js`, `AGENTS.md` (the Sync sheet's "A sync on its way"
bullet); `tests/test_sync_words.py`, `tests/test_sync_sheet.py`; `tests/conformance/` (regenerated).

**Interfaces:**
- sync-words.js: `UNSETTLED = "both books changed it: choose one"` (commands/peer.py's and SyncEngine.kt's, as
  stage 1 leaves it) and `bothSides(outcome)`: the `left` entries whose why is `UNSETTLED`, counted: "" for none,
  "1 song changed on both sides", "2 songs changed on both sides" where every unit starts `song/`, else "2 changed on
  both sides"; both added to `window.caracoleSyncWords`.
- sync.js `showJob`, where it sets `ended`: `if (!sheet.open && window.caracoleMessage)`, with `both =
  W.bothSides(objOf(job.outcome) || {})`: `both` said with "Choose" and `#sheet=sync`; else the job's own line
  (`objOf(job.line).text`, status.py's words, the Journal's) with "Journal" and `#tab=requests&job=<id>`. Nothing while
  the sheet is open: its done view says it (one way each).
- The phone's page says the same of a sync its sheet ran and Hide hid. Stage 5's app says, through the same `say`,
  only what no page followed (pull to sync, Sync on Wi-Fi).

- [ ] **Step 1: The failing tests.**
  - test_sync_words.py, `test_changes_left_on_both_sides_are_counted_in_words(words)`: `words("W.UNSETTLED") ==
    caracole.commands.peer.UNSETTLED`; `bothSides` of `{left: [["song/a/b", U], ["song/c/d", U], ["song/e/f", "changed
    here since compared"]]}` is "2 songs changed on both sides"; of one `song/` entry "1 song changed on both sides";
    of `["song/a/b", U]` and `["songbook/campfire", U]` "2 changed on both sides"; of `{}` "".
  - test_sync_sheet.py, `test_a_hidden_sync_that_left_changes_on_both_sides_says_so_at_the_foot_with_choose(served,
    tmp_path)`: the flow of `test_escape_while_the_sync_is_sent_hides_it_…` to Escape, with `fake.views[-1]` a
    `sync_view("done", …, TAKEN_GIVEN + [("song/blur/song 2", "left", UNSETTLED), ("song/pulp/disco 2000", "left",
    UNSETTLED)], REPORT)`; then `#say-text` "2 songs changed on both sides", `#say-go` "Choose", its href
    `#sheet=sync`; clicked: `at_view(page, "what")`.
  - `test_a_hidden_sync_says_its_line_at_the_foot`: the same with `VIEWS` as they are: `#say-text` is
    `VIEWS[-1]["line"]["text"]`, `#say-go` "Journal", href `#tab=requests&job=<JOB>`.
  - `test_a_sync_whose_sheet_is_open_says_nothing_at_the_foot`: `test_a_sync_on_its_way_as_the_page_loads_…`'s flow,
    the sheet open to the end: `#say-box` stays hidden.
- [ ] **Step 2: See them fail.** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_sync_words.py
  tests/test_sync_sheet.py -k "both_sides or at_the_foot"`: four failed (`W.UNSETTLED` undefined; `#say-text` "").
- [ ] **Step 3: The code** as in Interfaces.
- [ ] **Step 4: Pass.** The command of step 2; then `nix develop -c pytest -q -n 4 tests/test_sync_sheet.py
  tests/test_sync_words.py`: all pass.
- [ ] **Step 5: Notes, corpus, phone.** AGENTS.md, after "A sync on its way": "Over while its sheet is closed, it is
  said at the foot (message.js): its changes left on both sides (`W.bothSides`, kept.jsonl's `UNSETTLED`) with Choose,
  `#sheet=sync`, else its line with Journal." Corpus and Gradle as in 4.1 step 5.
- [ ] **Step 6: Commit.** `feat(sync): a sync's outcome said at the foot, with Choose for changes on both sides`

### Task 4.5: Getting started on an empty library

**Files:** `src/caracole/library_page.py` (`start_member`, `build_library_page`), `src/caracole/library_assets/
library.js`, `library.css`, `AGENTS.md` (a bullet under "The library page's list"); create
`tests/test_library_start.py`; `tests/conformance/` (regenerated).

**Interfaces:**
- `library_page.start_member(conn: sqlite3.Connection) -> dict[str, Any]`: `{"steps": ["song", "phone"], "done":
  {"phone": <bool>}, "size": None, "go": {"phone": "#tab=sync"}}`, `done.phone` true where kv holds a key that starts
  `peer_sync.BASE_KEY` or `peer_push.PEER_KEY` (both "sync:…:" 10 characters: `substr(key, 1, 10) IN (?, ?)`, the
  imports inside the function). `build_library_page` puts it at `data["server"]["start"]` only for `controls.sync ==
  "tab"` (caracole serve), so the phone's `server` member, and its vector, are as they were.
- For stage 5, the phone's `LibraryPage.withServer` writes `start` from `ServerControls`: `{"steps": ["catalogues",
  "song", "computer"], "done": {"catalogues": <bool>, "computer": <bool>}, "size": "<the download's size, as
  SizeLabel says it>", "go": {"catalogues": "/app/catalogues", "computer": "/app/settings?card=computer"}}` (the app's own links), and
  calls `window.caracoleStart.done("catalogues")` when the download ends while the page shows.
- library.js `START` (words a step): `catalogues` "Download the site catalogues" / "Search six sites offline" + (`size`
  ? " · " + size : ""); `song` "Look up your first song" / "Type its name in the box above"; `computer` "Sync with a
  computer" / "Optional"; `phone` "Sync with your phone" / "Optional". `startCard()` draws, first in `#list`:
  `section.start-card#start[aria-labelledby=start-head]` > `.start-top` (`h2#start-head` "Getting started",
  `p.start-count`: `span` "0 of 2", `span[aria-hidden]` " · ", `button.start-hide` "Hide") and `ol.start-steps`, a
  `li.start-step[data-step][data-done]` a step, holding `a.start-go` (where `go` names one) or `button.start-go`
  (`song`: focuses `#q`), with `span.start-mark[aria-hidden]` (the circle), `span.start-name`, `span.start-detail`,
  and a done step's visually hidden ", done". Done: `song` where the page has a song (`songs.length > 0 ||
  arrived.size > 0`), the others `start.done[name]`, and `phone`/`computer` too once a `caracole:job` of kind `sync`
  ends `done`; `window.caracoleStart = Object.freeze({ done(name) })` marks one and draws again.
- When: `server.start` given, localStorage `caracole-start` not `"hidden"`, a step not done, and the page loaded with
  no songs or `caracole-start` is `"shown"` (written as it first draws). Hide, or every step done: the card goes,
  `caracole-start` `"hidden"`, the focus (Hide's) on `#q`. Storage read and written in try/catch.
- With no songs the list says "No songs yet"; on the file (no `server`) the wanted.txt hint after it, as today; served,
  none. `#q`'s placeholder: "Search or add a song" on a served page with no songs, else "Search songs" (render sets it).
- library.css: `.start-card` on `--surface`, `1px solid var(--border)`, `var(--radius-l)`, 12px 16px; `.start-top`
  a flex row, the count muted at its right; each `.start-go` 48 px at the least (`calc(48 * var(--sp))`), a grid of
  the mark (22 px circle, `2px solid var(--border-strong)`, filled `var(--accent)` where `[data-done=true]`) beside
  the name (600) over the detail (muted, .9rem).

- [ ] **Step 1: The failing tests,** `tests/test_library_start.py` (`CHROMIUM_MARKS` but the first), each Browser a
  fresh profile (no storage):
  - `test_the_start_member_says_whether_this_caracole_ever_synced(conn)`: `start_member(conn)["done"] ==
    {"phone": False}`; after `kv_set(conn, "sync:base:1234abcd", "{}")` `{"phone": True}`; the whole of it as in
    Interfaces; `build_library_page(…, controls=WebControls(csrf="tok"))`'s data has no `server.start`.
  - `test_an_empty_library_opens_on_getting_started`, at 390 × 844 mobile and 1280 × 900, served (`sync="tab"`), no
    songs: `#list`'s first child `#start`; its head "Getting started", count "0 of 2", Hide; rows' names and details
    `[["Look up your first song", "Type its name in the box above"], ["Sync with your phone", "Optional"]]`, both
    `data-done="false"`; then `p.empty` "No songs yet" and no `.empty-hint`; `#q.placeholder` "Search or add a song".
  - `test_its_steps_lead_where_they_say`: the song row pressed: `document.activeElement.id == "q"`; Back to the page,
    the sync row pressed: `caracoleTabs.current() == "sync"`.
  - `test_hide_puts_it_away_for_good`: Hide: no `#start`, focus on `#q`, "No songs yet" stays; reload: no `#start`.
  - `test_a_step_done_fills_its_circle`: kv `sync:base:…` set before the page is built: count "1 of 2", the sync row
    `data-done="true"`, its mark's computed background the accent's (a probe's color of `var(--accent)`).
  - `test_a_library_with_songs_shows_none`: one song: no `#start`, placeholder "Search songs".
  - `test_the_file_says_no_songs_yet_and_how_to_add_one`: no controls: no `#start`, "No songs yet", the hint.
- [ ] **Step 2: See them fail.** `nix develop -c pytest -q -n 0 -p no:rerunfailures tests/test_library_start.py`:
  ImportError on `start_member` (the file fails to collect).
- [ ] **Step 3: The code** as in Interfaces; `render`'s `!songs.length` branch: "No songs yet", the hint where
  `!server`.
- [ ] **Step 4: Pass.** The command of step 2; then `nix develop -c pytest -q -n 4 tests/test_library_page.py
  tests/test_conformance_library_page.py tests/test_page_calm.py tests/test_library_search_mode.py`: pass.
- [ ] **Step 5: Notes, corpus, phone.** AGENTS.md: "**Getting started** (library.js `startCard`, the spec's 4.4): a
  card first in the list on a first start, from `server.start` (`library_page.start_member` on caracole serve: Look up
  your first song, Sync with your phone; the phone's writes three, the site catalogues first), each step's circle
  filled when done, gone when all are or Hide is pressed (localStorage `caracole-start`); "No songs yet" under it, the
  box saying "Search or add a song"." Corpus and Gradle as in 4.1 step 5.
- [ ] **Step 6: Commit.** `feat(library): Getting started on an empty library`

### Task 4.6: The docs and the pictures

**Files:** `docs/usage.md` (a `#### Getting started` before `#### Searching` under caracole serve; under `#### How
it goes, on the page`, the message at the foot), `docs/screenshots/library.png`, `card.png`, `phone-library.png`,
`share.png` (retaken).

- [ ] **Step 1: usage.md,** two short paragraphs in its plain style: the card and its two steps on the computer, three
  on the phone, Hide; a message at the foot says a share's or a sync's outcome for a few seconds, with Open, Choose or
  Journal.
- [ ] **Step 2: The pictures.** `nix shell nixpkgs#poppler-utils nixpkgs#oxipng -c nix develop -c python
  docs/screenshots/make.py`; keep the four named above (the tab row's fade, the foot), `git checkout` the rest if only
  their bytes moved.
- [ ] **Step 3: Commit.** `docs: Getting started, the message at the foot, the pictures retaken`

### Stage 4 gates

- `python3 -m tests.helpers.gates` (the suite, gradle test, the e2e for the corpus): every gate exits 0.
- `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py` leaves `git status` clean.
- `android/scripts/device-test.sh --app` (the page in the app's WebView: SettingsChordsTest waits on `#tab-library`),
  then `android/scripts/stop-all.sh --gradle`.
- `nix develop -c python -m tests.helpers.big_library measure --runs 3` against main's: the page drawn and a card
  opened within 10 % (the card and the tab row add no work to the list).

### Stage 4 rulings

1. The fade shows only while more lies past the edge (`data-more`): at the row's end, or where the tabs fit, the last
   tab is whole and unmasked; the spec's "ends in a fade" is about the cut.
2. The tab in use is kept clear of the fade, not merely on the row: a tab under the fade reads as cut.
3. The mark and the word "caracole" stay as they are: "keeps the mark" changes nothing there.
4. The foot's marks are 22 px wide targets at a 24 px pitch (WCAG 2.5.8 by spacing), the icons touching: that is the
   drawing's 298 px. At 320 px the marks drop whole to a second row; neither marks nor letters shrink.
5. "Faint" is today's two looks (none .45 grey, not asked .3 dashed): they already say "without the song".
6. The message is a status region at the foot, not a dialog, so pull to sync and Back ignore it; 6 s, held while
   pointed at or focused (WCAG 2.2.1); a newer one replaces it; the tray rises above it.
7. An action is a link to this page (`#…`) or one of the app's (`/app/…`, which only the phone says): Open is `#song=<id>` and opens the song's card, reloading at
   `#song=<id>&open=1` for a song filed since the page loaded.
8. On the computer the message says what its page followed and its sheet didn't show: a sync ended with the sheet
   hidden. Changes on both sides say Choose (9.5); any other end says its Journal line, with Journal.
9. Getting started shows on a first start alone (no songs at load, or already shown and not hidden), so a library
   with songs never gains it; Hide and "all done" are kept per browser (localStorage), as Recently opened is.
10. The computer's "Sync with your phone" is done once this caracole synced with any other (kv `sync:base:` or
    `sync:peer:`); its second line is "Optional", as the phone's.
11. `server.start` is caracole serve's alone in this stage, so the phone's vector is unchanged; stage 5 writes the
    phone's, catalogues first.
12. The file on disk shows no card (it can look nothing up) and keeps its wanted.txt hint under "No songs yet".

---

## Stage 5: The native side

The spec's 4.5, section 5 whole, and the phone's side of 4.4 and 4.6, with section 9's items 4, 6, 7, 8, 9 and 12.
Branch `feat/native-side` off main, after stage 4 is merged (the same library_assets files, and stage 4's Getting
started card and message at the foot, which this stage feeds). Stage 1's words are taken as merged: "site catalogues",
"library" (never "the book" or "logbook"), "Not now" to put off and "Cancel" to back out, "Journal", no "…" ending a
button.

The app has no JavaScript bridge today, and gets none. The page reaches the app by a link the app intercepts, as the
share page's Cancel already does (`SharedLink.isCancel` in `MainActivity.follow`); the app reaches the page by an
address (`SheetAddress`, `#sheet=sync`) and by `evaluateJavascript`, as `PullToSync.pullableAt` and `RELAYOUT` already
do. Task 5.1 names both ways once; every later task uses them. Order: 5.1, then 5.2 (the bar goes, so the page must
carry Sync and More first: 5.3 lands in the same branch before 5.2 is merged to main), then 5.4 to 5.8 in any order.

**What stage 4 gives (its Interfaces; Task 5.1 fails until they are on main):**
- `window.caracoleMessage.say(text, label, href)` (message.js): the message at the foot, one action at most, its
  `href` a link to the page (`#song=<id>`, `#sheet=sync`, `#tab=requests`) or one of the app's links (`/app/…`, Task
  5.1). The app calls it through `evaluateJavascript`; it is the piece the computer's page says its own sync with.
- `window.caracoleStart.done(name)` (library.js): a step of the Getting started card marked done while the page
  shows, `name` `"catalogues"` or `"computer"`.
- The card reads `data.server.start` = `{"steps": ["catalogues", "song", "computer"], "done": {"catalogues": bool,
  "computer": bool}, "size": str|null, "go": {"catalogues": str, "computer": str}}` (absent: no card). Its words are
  library.js's (`START`); a step with a `go` address is an `<a href>`, `song` focuses `#q`; each step is
  `li.start-step[data-step][data-done]`; Hide is the page's own (localStorage `caracole-start`), so the phone keeps
  no record of it.
- The tab row's fade is on `.tabs` alone (tabs.js `fade` and `inView` read the list's own box): Task 5.3 puts its two
  buttons after the tablist, in the masthead's grid.

### Stage 5 constraints

- Framework views only (no Material Components, no AppCompat): `LinearLayout`, `TextView`, `Button`, `ImageButton`,
  `Switch`, `AlertDialog`, `PopupMenu`, shape drawables. AndroidX stays WorkManager, SwipeRefreshLayout, core.
- The page's rules (root AGENTS.md): it loads nothing, connects to nothing but the phone's server, builds with
  `createElement`/`textContent`. The `/app/…` links never reach the server: the app answers them before the WebView
  loads them, and only on a tap (`request.hasGesture()`).
- library_assets changes regenerate the corpus in the same commit:
  `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`.
- JVM: `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`. Device classes only through
  `android/scripts/device-test.sh CLASS` or `--app`. `android/scripts/stop-all.sh --gradle` at each task's end.
  `android/scripts/release-check.sh` when the manifest changes (Tasks 5.7).
- `python3 -m tests.helpers.gates` before each merge. Conventional commits, no AI attribution.

---

### Task 5.1: The page and the app speak to each other

**Files:**
- Create: `android/app/src/main/kotlin/io/github/danielhp95/caracole/AppLinks.kt`, `PageMessage.kt`, `LibraryAt.kt`
  (replaces `SheetAddress.kt`)
- Modify: `MainActivity.kt`, `Caracole.kt`, `SettingsActivity.kt` (its `sheet()`), `Notifications.kt` (the extra)
- Test: `android/app/src/test/kotlin/io/github/danielhp95/caracole/AppLinksTest.kt`, `PageMessageTest.kt`,
  `LibraryAtTest.kt` (replaces `SheetAddressTest.kt`)

**Interfaces:**
- `sealed interface AppLink { data object Sync; data class Settings(val card: String?); data object Catalogues }`
- `object AppLinks { const val PREFIX = "/app/"; fun of(url: String, origin: String?): AppLink?; fun isApp(url: String, origin: String?): Boolean }`:
  `/app/sync`, `/app/settings` (query `card=computer`, any other card null), `/app/catalogues` at the server's exact
  origin; `isApp` true for any path under `/app/` there (so an unknown one is swallowed, never loaded).
- `data class PageMessage(val text: String, val action: String? = null, val href: String? = null, val done: String? = null) { fun script(): String }`:
  `window.caracoleMessage&&window.caracoleMessage.say(<text>,<action>,<href>);` and, where `done` is set (`"catalogues"`
  or `"computer"`), `window.caracoleStart&&window.caracoleStart.done(<done>);`. Each argument is a JSON literal written
  by kotlinx.serialization (`JsonPrimitive(…).toString()`, `null` for none): no text is spliced into the script unquoted.
- `object PageMessages { @Volatile var taker: ((PageMessage) -> Boolean)?; fun offer(message: PageMessage): Boolean }`
  (main thread): true when a resumed library screen showing the library page took it.
- `object LibraryAt { const val EXTRA = "at"; fun address(library: String, at: String?): String; fun isLibrary(url: String?, origin: String?): Boolean }`:
  `"sync"`, `"export"`, `"import"` → `#sheet=…` (SheetAddress's rule); `"sites"` → `#tab=sites`; `"journal"` →
  `#tab=requests`; `"song:<digits>"` → `#song=<digits>`; anything else the page alone. `isLibrary`: path `/` or
  `/index.html` at that origin, any query or fragment (BarTitle's `isLibrary`, moved).
- `MainActivity.SHEET` is renamed `LibraryAt.EXTRA`; `MainActivity.SYNC` stays `"sync"`.

- [ ] **Step 1:** Write the tests. `AppLinksTest`: `` `the page's three app links are told at the server's origin alone` ``
  (`http://127.0.0.1:8738/app/sync` → `AppLink.Sync`; `…/app/settings?card=computer` → `Settings("computer")`;
  `…/app/settings?card=x` → `Settings(null)`; `…/app/catalogues` → `Catalogues`; `http://127.0.0.1:8737/app/sync` →
  null; `…/app/other` → null with `isApp` true; `…/apps` → `isApp` false). `PageMessageTest`:
  `` `a message is one call whose arguments are JSON` `` (text `Filed in "Greensleeves" </script>`: the first argument
  cut out of `script()` parses back to it with `Json.parseToJsonElement`; no action: `null,null`; `done = "catalogues"`
  adds the second call; the script names `window.caracoleMessage.say`).
  `LibraryAtTest`: the six rules above, a fragment already on the library address dropped, and `"song:12a"` → page.
- [ ] **Step 2:** Run `nix develop ./android -c gradle -p android :app:testDebugUnitTest --tests '*AppLinksTest*' --tests '*PageMessageTest*' --tests '*LibraryAtTest*'`:
  fails to compile on the missing names.
- [ ] **Step 3:** Write the three objects. In `MainActivity.follow`, before `links.route`: `if (AppLinks.isApp(url, origin)) { if (gesture) AppLinks.of(url, origin)?.let(::act); return true }`,
  where `act` is `Sync -> showSheet(SYNC)`, `Settings -> openSettings(card)`, `Catalogues -> catalogues()` (Task 5.6;
  until then a log line). In `onResume` set `PageMessages.taker = ::sayOnPage`, in `onPause` set it null.
  `sayOnPage(m)`: false unless `LibraryAt.isLibrary(web.url, origin)`; else `web.evaluateJavascript(m.script(), null)`
  when the page has finished (`Client.onPageFinished` sets `pageReady = true`, `onPageStarted` false), else kept as
  `pendingMessage` and said in `onPageFinished`; true. `showSheet` and `onNewIntent` read `LibraryAt.EXTRA`.
- [ ] **Step 4:** The command of step 2 passes; then the whole `:app` unit tests
  (`… -p android :app:testDebugUnitTest`).
- [ ] **Step 5:** android/AGENTS.md's `:app` bullet: "The app has no JavaScript bridge: the page reaches it by
  `/app/sync`, `/app/settings`, `/app/catalogues` links it answers on a tap (`AppLinks`), and it reaches the page by an
  address (`LibraryAt`) or by calling the page's `caracoleMessage.say` (`PageMessage`)". `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): the page's app links and the app's messages to the page`.

### Task 5.2: No title bar; the page under the status bar

**Files:**
- Modify: `res/layout/activity_main.xml` (`bar`, `title`, `sync`, `more` and `status` go; the `catalogue_offer` card
  waits for Task 5.6), `MainActivity.kt`, `OpeningScreen.kt`, `Syncs.kt`,
  `Caracole.kt` (`Outcome`), `Settings.kt`, `res/values/colors.xml`, `res/values-night/colors.xml`,
  `res/values/themes.xml`, `res/values-night/themes.xml`, `res/values/strings.xml`
- Create: `PageTop.kt`, `SyncMessage.kt`
- Delete: `BarTitle.kt`, `SyncLine.kt`, `res/menu/main.xml`, `res/drawable/ic_more.xml`, `res/drawable/ic_sync.xml`,
  `test/…/BarTitleTest.kt`, `test/…/SyncLineTest.kt`
- Test: `test/…/PageTopTest.kt`, `test/…/SyncMessageTest.kt`, `SyncsTest.kt`, `SettingsTest.kt`; device:
  `androidTest/…/GuitarPageTest.kt` (its bar assertions), `PullToSyncDeviceTest.kt`

**Interfaces:**
- `object PageTop { const val READ = "getComputedStyle(document.body).backgroundColor"; fun of(css: String?): Int?; fun lightIcons(color: Int): Boolean }`:
  `of` reads the JSON string evaluateJavascript returns (`"\"rgb(246, 245, 241)\""`, `rgba(…, 1)`), null for anything
  else or an alpha under 1; `lightIcons` is the colour's relative luminance (WCAG) at least 0.5, dark icons over it.
- `data class Outcome(val at: Long, val ok: Boolean, val text: String, val next: String? = null)`: `next` is
  `"choose"` (conflicts left), `"journal"` (a unit not synced, or a failure), `"settings"` (no address), or null.
  `Settings.lastOutcome` keeps it (`last_sync_next`).
- `object SyncMessage { fun of(outcome: Outcome): PageMessage }`: `text` the outcome's; `"choose"` → action "Choose",
  href `#sheet=sync`; `"journal"` → "Journal", `#tab=requests`; `"settings"` → "Settings", `/app/settings?card=computer`;
  `done = "computer"` when `ok`.
- `Syncs.said` ends with no ": tap Sync to choose" and no ": the Journal says why" (`TO_CHOOSE`, `TO_SEE_WHY` go): the
  action says it. `Syncs.run` sets `next`.
- `OpeningScreen.failed(text: String)`: the shine stopped, the segments hidden, `opening_said` showing [text] on as
  many lines as it takes, `opening_more` hidden; the screen stays (never `done()`).
- Colours, light / dark (base.css's): `page` `#F6F5F1` / `#131312`, `surface` `#FFFFFF` / `#1C1B1A`, `border`
  `#E3DFD6` / `#34322F`, `border_strong` `#CDC7BB` / `#4B4844`, `text` `#1D1C1A` / `#EDEBE7`, `muted` `#645F57` / `#AAA59C`, `on_accent` `#FFFFFF` /
  `#1B0E07`; `background` becomes `@color/page`; `status` goes; `bar` and `on_bar` stay for the pinch pill alone.

- [ ] **Step 1:** Write the tests. `PageTopTest`: `` `the page's own colour is read from what the WebView answers` ``
  (`"\"rgb(246, 245, 241)\""` → `0xFFF6F5F1.toInt()`; `"\"rgb(19, 19, 18)\""` → `0xFF131312.toInt()`; `"\"rgba(0, 0, 0, 0)\""`,
  `"null"`, `null` → null) and `` `dark icons over a light page, light over a dark one` `` (`#F6F5F1` true, `#F7F6F3`
  true, `#131312` false). `SyncMessageTest`: "2 changed on both sides" with `next = "choose"` → action "Choose", href
  `#sheet=sync`; "1 taken · 1 not synced" with `"journal"` → "Journal", `#tab=requests`; "Up to date" ok → no action,
  `done = "computer"`; "No computer's address yet. Type it in Settings." with `"settings"` → "Settings",
  `/app/settings?card=computer`. `SyncsTest`: its expectations lose the two endings and gain `next`
  (`` `a sync that left conflicts says so once, in a notification` ``: text "2 changed on both sides", next "choose").
  `SettingsTest` `` `the last unattended sync's outcome is kept, and none at first` ``: `next` round-trips.
- [ ] **Step 2:** `nix develop ./android -c gradle -p android :app:testDebugUnitTest --tests '*PageTopTest*' --tests '*SyncMessageTest*' --tests '*SyncsTest*' --tests '*SettingsTest*'`:
  fails on the missing names and on the old endings.
- [ ] **Step 3:** The code. activity_main.xml: the root `LinearLayout` holds the content `FrameLayout` alone. In
  `onCreate`: no `title`, `status`, `sync`, `more`, `menu()`; `onReceivedTitle` goes; the insets
  (`fitInsets`) pad the root `sys.top` at the top (the page, not the status icons, takes the inset, item 12),
  `sys.left`, `sys.right`, `max(sys.bottom, ime.bottom)`; `isAppearanceLightStatusBars = (night mode off)` at create.
  `Client.onPageFinished` and each `ACTION_UP` in the touch listener run `web.evaluateJavascript(PageTop.READ)`; a
  colour read sets `window.decorView.setBackgroundColor(it)` and `isAppearanceLightStatusBars = PageTop.lightIcons(it)`
  (a sheet in its own Dark theme in a light system gets a dark strip and light icons). `show(state)` becomes: on
  `SyncState.Ended` within 5 s of its end, `PageMessages.offer(SyncMessage.of(outcome))`; the line and `hiding` go.
  `say(text)` becomes `opening.failed(text)` (item 7: "Couldn't start · {why}" on the opening screen; the cookie's
  refusal too, its string `no_cookie` "Couldn't set the page's cookie. The library can't open.").
- [ ] **Step 4:** Step 2's command passes; the whole JVM suite passes. Device: in `GuitarPageTest` the bar's two
  checks become the page's own title (`js("document.title")` starts with "Phone · caracole", unchanged); in
  `PullToSyncDeviceTest` "the bar saying it syncs" stays a check of `Caracole.status`. Run
  `android/scripts/device-test.sh GuitarPageTest PullToSyncDeviceTest`: both pass.
- [ ] **Step 5:** android/README.md: "Point it at caracole serve" and "Sync from the phone" say the tab row's Sync
  and ⋮ (Task 5.3) where they say the bar's button and menu, and an unattended sync's outcome is "a message at the
  foot of the library page, with Choose where it left changes on both sides"; android/AGENTS.md's `:app` bullet: "the
  bar's line" becomes "the page's message (`SyncMessage`)", `BarTitle` gone; docs/phone.md lines 19 and 22 (the top
  bar) say the tab row's Sync and that the library's name is the page's title. `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): no title bar: the page under the status bar, a sync said at the page's foot`.

### Task 5.3: Sync and More at the end of the tab row (the phone's page)

**Files:**
- Create: `src/caracole/library_assets/app-tools.html`
- Modify: `src/caracole/library_assets/body.html` (the blank `__APPTOOLS__` right after the tablist's closing
  `</div>`, inside `header.masthead.lib`), `library.css` and `sync.css` (`.app-tools`, the masthead's grid),
  `src/caracole/library_page.py` (`TEMPLATES`, `_app_tools`), `android/server/…/server/page/LibraryPage.kt`
  (`served`), `src/caracole/library_assets/AGENTS.md`, `tests/conformance/` (regenerated)
- Test: `tests/test_library_tabs.py`; `android/server/src/test/…/page/LibraryPageTest.kt` (vectors, unchanged code);
  device: `SyncSheetTest.kt`, `ExportImportTest.kt`, `PhoneEndToEndTest.kt`

**Interfaces:**
- app-tools.html: `<div class="app-tools"><a class="app-tool" id="app-sync" href="/app/sync" aria-label="Sync" title="Sync"><svg aria-hidden="true" …>(ic_sync.xml's two arrows as a 24×24 path)</svg></a><a class="app-tool" id="app-more" href="/app/settings" aria-label="Settings" title="Settings"><span aria-hidden="true">⋮</span></a></div>`.
- `library_page._app_tools(controls)`: `_APP_TOOLS if controls is not None and controls.in_app else ""`, replacing
  `__APPTOOLS__` right after `__LIBRARY__` in `assemble_page`'s chain; Kotlin `LibraryPage.served` the same, at the
  same place (`if (controls.inApp) assets.template("app-tools.html") else ""`).
- CSS: `.app-tools { display: flex; flex: none; }`, `.app-tool { inline-size: 44px; block-size: 44px; display: grid; place-items: center; color: var(--text); border-radius: var(--radius-pill); }`,
  `.app-tool:focus-visible` the pages' ring; `.masthead.lib .app-tools { grid-area: tools; }`, with a column `auto`
  named `tools` after `tabs` in each of `.masthead.lib`'s `grid-template-areas` (library.css; sync.css's under
  380 px), empty on a page with none.

- [ ] **Step 1:** The failing test, `tests/test_library_tabs.py::test_the_phones_page_ends_its_tab_row_in_sync_and_settings`:
  the page built with `WebControls(csrf=…, badge="Phone", sync="sheet", in_app=True)` in `helpers.browser.in_chromium`
  at 360 × 740: `#app-sync` and `#app-more` are 44 × 44 px, on the tabs' row (their tops within 2 px of `#tab-library`'s
  centre band), right of the last tab's clip; `#tab-library` and `#tab-songbooks` whole on screen (their right edges
  ≤ `.tabs`' right edge); `href`s `/app/sync` and `/app/settings`; the page built with `in_app=False` has neither. Mark
  it `slow`.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 tests/test_library_tabs.py -k app`: fails, no `#app-sync`.
- [ ] **Step 3:** The template, the two replacements, the CSS and body.html's blank; regenerate the corpus
  (the in_app cases of `tests/test_conformance_library_page.py`, lines 196–199, change).
- [ ] **Step 4:** Step 2 passes; `nix develop -c pytest -q -m "not slow"`; `nix develop ./android -c gradle -p android :server:test --tests '*LibraryPageTest*'`
  passes on the regenerated vectors.
- [ ] **Step 5:** The device tests reach Sync and Settings through the page: `onView(withId(R.id.sync)).perform(click())`
  becomes `Pages.tapElement(main, "#app-sync")` (SyncSheetTest twice, PhoneEndToEndTest once); "Settings from the
  bar's ⋮" becomes `Pages.tapElement(main, "#app-more")` and no popup (SyncSheetTest, ExportImportTest
  `settingsRow`). `android/scripts/device-test.sh --app`: the five classes pass.
- [ ] **Step 6:** library_assets/AGENTS.md: the phone's page (`in_app`) ends its tab row in Sync and ⋮, links the app
  answers; the computer's never has them. `stop-all.sh --gradle`.
- [ ] **Step 7:** Commit `feat(library): the phone's page ends its tab row in Sync and Settings` (corpus in it).

### Task 5.4: Settings in four cards, with the pages' head

**Files:**
- Modify: `res/layout/activity_settings.xml`, `SettingsActivity.kt`, `res/values/strings.xml`, `res/values/themes.xml`
- Create: `res/layout/screen_head.xml`, `res/drawable/card.xml` (replaces `offer_card.xml` in Task 5.6),
  `res/drawable/pill.xml`, `res/drawable/pill_filled.xml`, `res/drawable/ic_back.xml`
- Test: device `androidTest/…/SettingsCardsTest.kt` (new); `SyncSheetTest.kt` (the blank address's words)

**Interfaces:**
- screen_head.xml: a horizontal `LinearLayout` `@id/head` on `@color/page`: `ImageButton` `@id/back` (48 × 48 dp,
  `@drawable/ic_back`, tinted `@color/text`, borderless) and `TextView` `@id/head_title` (20sp, `@color/text`,
  bold). Included by Settings (`android:text` "Settings", back's contentDescription `@string/library` "Library") and
  Backups (Task 5.5).
- Styles: `Card` (`@drawable/card`: `@color/surface`, 1dp `@color/border`, 12dp corners; 16dp padding, 12dp below),
  `CardHead` (13sp bold `@color/muted`, all caps off), `Hint` (13sp `@color/muted`), `Pill` (`@drawable/pill`:
  999dp corners, 1dp `@color/border_strong` stroke, `@color/surface`; 44dp min height, 16dp side padding, 15sp
  `@color/text`, `android:textAllCaps="false"`, `android:stateListAnimator="@null"`), `PillFilled`
  (`@drawable/pill_filled`, `@color/accent`, text `@color/on_accent`).
- The cards, top to bottom, ids kept where they exist: `@id/card_computer` (`card_computer` "Computer": `address`,
  `open_sync` Pill, `sync_said`, `wifi` with `wifi_sync_hint`); `@id/card_offline` (`card_offline` "Offline":
  `catalogues_date`, `catalogues_download` Pill, `catalogues_status`, `catalogues_hint`; `chords_line`,
  `chords_download`, `chords_remove`, `chords_status`, `chords_hint`; `youtube_row`; `storage`);
  `@id/card_text_size` (`card_text_size` "Text size": `text_size`, `reset_text_size` Pill, `text_size_hint`);
  `@id/card_library` (`card_library` "Your library": `export`, `export_hint`, `import_file`, `import_file_hint`,
  `backups` Pill, `backups_hint`). `open_library` and the closing note go (`offline_note`, `open_library` strings
  deleted).
- Strings, exact: `wifi_sync_hint` "Every 6 hours, when the computer answers"; `catalogues_hint` "Search six sites
  with no computer"; `chords_hint` "Sheets from audio files, on the phone"; `youtube_hint` "Audio for a sheet from a
  video"; `youtube_auto_hint` "Songs no site has, on Wi-Fi"; `text_size_hint` "Pinch any page to change it";
  `export_hint` "This library in one file"; `import_file_hint` "A file another caracole exported"; `backups_hint`
  "Copies to restore from"; `storage` "The computer's pages on the phone · %1$s"; `sync_no_address` "Type the
  computer's address first."
- `SettingsActivity.CARD` = `"io.github.danielhp95.caracole.CARD"`: with `"computer"`, the screen scrolls to
  `card_computer` and focuses `address` with the keyboard (`openSettings(card)` in MainActivity passes it).
- Openers: `openSync()` with a blank address says `getString(R.string.sync_no_address)` in `sync_said`.

- [ ] **Step 1:** The failing device test, `SettingsCardsTest`:
  `theFourCardsHoldTheirRowsInOrder` (each card's id displayed in the order computer, offline, text size, your
  library; `open_sync` inside `card_computer`, `backups` inside `card_library`, `storage` inside `card_offline`; no
  view whose text is the old note's first words "Offline, the phone shows"); `theComputerCardOpensWithTheAddressFocused`
  (launched with `CARD = "computer"`: `address` has focus and `card_computer`'s top is on screen);
  `theHeadsArrowGoesBackToTheLibrary` (`back` clicked: the activity finishing); `aBlankAddressSaysSoWithoutNamingSettings`
  (`sync_said` = "Type the computer's address first."). In SyncSheetTest the blank-address check expects
  `R.string.sync_no_address`'s words where it expected `Syncs.noAddress()`.
- [ ] **Step 2:** `android/scripts/device-test.sh SettingsCardsTest`: fails (no `card_computer`).
- [ ] **Step 3:** The layout, drawables, styles and strings; `fitInsets` pads the root `sys.top` (no bar),
  `isAppearanceLightStatusBars = (night mode off)`; `back` finishes; `CARD` handled in `onCreate` after layout
  (`post { scroll.smoothScrollTo(0, card.top); address.requestFocus() }`, the keyboard asked with
  `InputMethodManager.showSoftInput`).
- [ ] **Step 4:** `android/scripts/device-test.sh SettingsCardsTest SyncSheetTest`: pass. JVM suite passes.
- [ ] **Step 5:** android/README.md "Point it at caracole serve" step 2 (Settings no longer opens by itself: the
  Getting started card's "Sync with a computer", or ⋮); "Text size" (Settings' Text size card); docs/phone.md's
  Settings paths unchanged in words. `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): Settings in four cards, with the pages' head and pill buttons`.

### Task 5.5: Backups in a card for each kind

**Files:**
- Modify: `BackupsActivity.kt`, `res/layout/activity_backups.xml`, `res/values/strings.xml`
- Create: `BackupCards.kt`, `res/drawable/ic_more_line.xml` (⋯)
- Test: `test/…/BackupCardsTest.kt`; device `BackupsTest.kt`

**Interfaces:**
- `object BackupCards { data class Card(val label: String?, val backups: List<Backup>); fun of(backups: List<Backup>): List<Card>; fun canSaveCopy(backup: Backup): Boolean }`:
  three cards always, in the order `Backups.BY_HAND`, `Backups.DAILY`, `Backups.BEFORE_SYNC`, each newest first; a
  fourth, label null ("Backup"), only when a backup has another label; `canSaveCopy` is `missing == 0`.
- Layout: screen_head (title "Backups", back's contentDescription "Settings"); one line `@id/backups_kept`
  ("Three of each kind are kept.") with the link `@id/backups_how` ("How backups work ›", accent, 44dp tall); the
  `backups_status` line; `@id/backups_cards`, a vertical list the activity fills: each card a `Card` with its head
  (the label; By hand's head holds `@id/backup_now`, `PillFilled`, "Back up now"; Daily's a `Hint` "While the phone is
  idle"), then a line a backup: its date (`BackupRunner.date`, stage 1's "3 Dec, 14:05"), its size, " · 2 of its files
  not kept" where some are, and an `ImageButton` ⋯ tagged `BackupsActivity.MENU_TAG + file name`, contentDescription
  "More for the backup of {date}"; a card with none says `backups_none` "None yet".
- The ⋯: a `PopupMenu` of `backup_restore` "Restore" and `backup_save_copy` "Save a copy" (disabled where
  `!canSaveCopy`); Restore asks the dialog as it is (`backup_restore_title`, `_message`, "Restore", Android's
  Cancel); Save a copy is today's export (`ACTION_CREATE_DOCUMENT`), its words `backup_exporting` "Saving a copy",
  `backup_exported` "Saved.", `backup_export_failed` "Not saved: %1$s". `backups_how` opens an `AlertDialog` of
  `backups_about`: "Each backup holds the phone's songs, versions, songbooks and kept files; the site catalogues are
  downloaded again, not backed up. A restore puts the library back as it was and keeps the phone's cooldowns, pace
  and settings; the next sync gives the restored library to the computer." (button "Done").
- Strings deleted: `backup_row`, `backup_export`, `backups_label`'s use as a bar; `EXPORT_TAG`, `RESTORE_TAG` go.

- [ ] **Step 1:** `BackupCardsTest`: `` `three cards in their order, each newest first, whatever the list's order` ``
  (two by hand, one daily, none before a sync: three cards, the last empty); `` `a backup of another label gets a fourth card` ``;
  `` `a copy is saved only of a backup with every file` ``.
- [ ] **Step 2:** `… :app:testDebugUnitTest --tests '*BackupCardsTest*'` fails to compile.
- [ ] **Step 3:** `BackupCards`, the layout and the activity (`show()` builds the cards from `BackupCards.of`).
- [ ] **Step 4:** Step 2 passes. BackupsTest: its Export press becomes the ⋯ (`findViewWithTag<ImageButton>(MENU_TAG + name).performClick()`)
  then `onView(withText(R.string.backup_save_copy)).inRoot(isPlatformPopup()).perform(click())`, its Restore the same
  with `R.string.backup_restore`; it adds that the By hand card holds `backup_now`. `android/scripts/device-test.sh BackupsTest`
  passes.
- [ ] **Step 5:** android/README.md "Alerts and backups" and android/AGENTS.md's **The app** bullet: "Save a copy"
  under each backup's ⋯, a card a kind. `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): Backups in a card for each kind, Save a copy under each line's ⋯`.

### Task 5.6: A first start: the library and its Getting started card

**Files:**
- Modify: `MainActivity.kt`, `res/layout/activity_main.xml` (the offer card goes), `SiteCatalogues.kt`
  (`firstStart`, `FirstStart`, `OFFERED` go), `SettingsActivity.kt`, `android/server/…/server/Assembly.kt`
  (`controls()`), `…/server/page/LibraryPage.kt` (`ServerControls.start`, `withServer`)
- Create: `CataloguesFlow.kt` (app), `android/server/…/server/page/StartCard.kt`
- Delete: `CatalogueOffer.kt`, `test/…/CatalogueOfferTest.kt`, `res/drawable/offer_card.xml`, strings `offer_*`
- Test: `android/server/src/test/…/page/StartCardTest.kt`; `SiteCataloguesTest.kt`
  (its firstStart cases go); device `CataloguesTest.kt`

**Interfaces:**
- `object StartCard { fun of(hasIndex: Boolean, synced: Boolean): JsonObject }`: stage 4's `start` shape with the
  phone's steps, `{"steps":["catalogues","song","computer"],"done":{"catalogues":<hasIndex>,"computer":<synced>},
  "size":null,"go":{"catalogues":"/app/catalogues","computer":"/app/settings?card=computer"}}`. Always written: the
  page decides whether its card shows (no songs as it loads, not hidden, a step left). Size ruling below: none
  before a download.
- `Assembly.controls()` reads, in one `database.read`: `TabCounts.of(db).values.any { it > 0 }` (an index on the
  phone) and `YouTubeAuto.lastSync(db) != null` (a sync with a computer); `ServerControls(start = StartCard.of(…))`;
  `LibraryPage.withServer` puts `start` in the server member.
- `class CataloguesFlow(activity: Activity, scope: CoroutineScope, settings: Settings, phone: suspend () -> Phone?, say: (String) -> Unit, ended: (Job) -> Unit)`
  with `fun download(meteredOk: Boolean)`, `fun follow()`, `fun close()`: SettingsActivity's `downloadCatalogues`,
  `followCatalogues`, `follow`, `ended`, `askMetered`, `lineOf` moved whole (its questions, its
  `Settings.cataloguesAnswered`), so Settings and the library screen ask one question the same way.
- MainActivity: `start()` no longer opens Settings or offers anything; `AppLink.Catalogues` → `catalogues()`:
  `askToNotify()`, then a `CataloguesFlow` whose `say` is a no-op (the notification and the Journal follow it) and
  whose `ended(job)` offers `PageMessage(JobViews.line(job).text, done = "catalogues")` when it ended done, else
  `PageMessage(line, "Journal", "#tab=requests")`.

- [ ] **Step 1:** The failing tests. `StartCardTest`: `` `a new phone's card has three steps, none done` `` (`steps`
  `["catalogues","song","computer"]`, `done` both false, `size` null, `go` as above); `` `an index fills the first, a sync the third` ``
  (`of(true, false)`: `done.catalogues` true alone; `of(true, true)`: both). The page's vector (`LibraryPageTest`) gains
  `start` in its `server` member once the corpus is regenerated.
- [ ] **Step 2:** `nix develop ./android -c gradle -p android :server:test --tests '*StartCardTest*'`:
  fails to compile.
- [ ] **Step 3:** StartCard, the server member (and `build_library_page`'s phone controls in
  `tests/test_conformance_library_page.py`'s `SERVER_CONTROLS` given the same `start`, the corpus regenerated);
  CataloguesFlow moved out of SettingsActivity (its calls
  now `flow.download(false)`, `flow.follow()` in `onResume`, `flow.close()` in `onDestroy`); MainActivity's offer
  code (`offer`, `offerState`, `showOffer`, `answered`, `offerBack*`, `OFFERING`, `OFFER_SETTINGS`, the offer branch of
  `onBackPressed`) deleted; `catalogues()` added.
- [ ] **Step 4:** Step 2 passes; the JVM suite passes. CataloguesTest `a_theFirstStartOffersThemAndSettingsSaysTheirDate`
  becomes `a_theGettingStartedRowDownloadsThemAndSettingsSaysTheirDate`: the library page shows
  `#start a[href="/app/catalogues"]`, no Settings resumed, `github.asked` empty; `Pages.tapElement(scenario, "a[href=\"/app/catalogues\"]")`;
  imported as before; the page's catalogues circle done (`js("document.querySelector('[data-step=catalogues]').dataset.done")` is
  `"true"`, stage 4's marker); Settings' date as before, Settings opened by `#app-more`. Its last block: a next start opens no
  Settings. `b_onMobileDataSettingsAsksFirst` gains a twin `c_onMobileDataTheCardAsksFirst` (the row tapped with
  `Caracole.meteredForTests = true`: the dialog titled "{size} on a metered network?" over the library, Download its
  go-ahead). `android/scripts/device-test.sh CataloguesTest` passes.
- [ ] **Step 5:** android/README.md "Point it at caracole serve" step 2 and android/AGENTS.md's `core.catalogues`
  bullet ("The app's Settings row and the library's Getting started card ask natively, `CataloguesFlow`; no
  first-start offer"); docs/phone.md "If you have no computer… Settings › Download the site catalogues" also names the
  card. `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): a first start opens the library, its Getting started card asking natively`.

### Task 5.7: Notifications: what happened, a text, a button

**Files:**
- Modify: `Working.kt`, `SyncService.kt`, `Notifications.kt`, `AndroidAlerts.kt`, `YouTubeWorker.kt`, `Syncs.kt`,
  `AndroidManifest.xml`, `res/values/strings.xml`, `android/server/…/server/jobs/PhoneKinds.kt`,
  `…/server/lookups/YouTubeAuto.kt`
- Create: `NotNowReceiver.kt`
- Test: `WorkingTest.kt`, `SyncsTest.kt`, `android/server/src/test/…/lookups/YouTubeAutoTest.kt`; device
  `AlertsTest.kt`, `YouTubeWorkerTest.kt`

**Interfaces:**
- `Working.Shown(val title: String, val text: String, val progress: Pair<Double, Double>? = null)`. `shownOf`: a lookup
  `"Looking up {display}"` / `"{JobViews line}{ · step i of n}"` (i the running stage's place, n `stages.size`, only
  where n > 1); a sync `"Syncing with {name}"` / `Working.doing(job)` (the display's "Share with " or "Sync with "
  prefix taken off); a phone kind `PhoneKinds.fill(kind.doing, …)` / its line; add `"Adding {display}"`, remove
  `"Removing {display}"`; queued `"Waiting"` / `what(job)`; `" · N waiting"` ends the text. `lineOf` stays the text.
- `PhoneKinds.Kind.doing`: RENDER "Remaking the pages", INBOX "Filing {name}", BACKUP "Backing up the library",
  RESTORE "Restoring the library of {date}", CATALOGUES "Downloading the site catalogues", MODELS "Downloading the
  chord models". A field the Journal never reads.
- SyncService's notification: `setContentTitle(shown.title)`, `setContentText(shown.text)`; no action (item 9: no
  Stop, ruling).
- `YouTubeAuto.pass(onSong: (display: String, at: Int, of: Int) -> Unit = { _, _, _ -> })`: called before each job is
  submitted, `at` = songs tried this pass, `of` = `at + next.left`. YouTubeWorker sets
  `setForeground(foregroundInfo(context, getString(R.string.youtube_auto_song, display, at, of)))`, text
  "Shenandoah · song 1 of 3"; the title stays `youtube_auto_working` "Finding audio on YouTube".
- `Notifications.conflictsLeft(context, count, songs, names: List<String>)`: title plurals `conflicts_title`
  ("%d song changed on both sides") or `conflicts_title_changes` ("%d change on both sides"); text the names joined
  ", " (the first 5, then "and N more"; "Songbooks and removals" where none is a song); actions `choose` "Choose"
  (MainActivity, `LibraryAt.EXTRA` "sync", request code 41) and `not_now` "Not now" (a broadcast to
  `NotNowReceiver`, request code 42, which cancels `CONFLICTS`). `Syncs.run` reads the names: `Songs.byKey(db,
  id.removePrefix("song/"))?.display` for each `song/` unit left.
- `NotNowReceiver : BroadcastReceiver`: `EXTRA_ID` the notification to cancel. Manifest:
  `<receiver android:name=".NotNowReceiver" android:exported="false" />`.
- AndroidAlerts: `blocked` title `alert_blocked` "%1$s blocked caracole", text `alert_until` "Nothing is asked of it
  until %1$s" (then the message on its own line), action `open_sites` "Open Sites" (`LibraryAt.EXTRA` "sites");
  `outdated` title "YouTube audio out of date", action `open_settings` "Open Settings"; `failed(title, line)` title
  the line ("Not imported: GitHub answered 503"), text the job's title, action `open_journal` "Open the Journal"
  ("journal"). `post(id, title, text, action: Pair<String, PendingIntent>)`.

- [ ] **Step 1:** Tests. WorkingTest: `` `a lookup is titled by its song, its text the step it is at` `` (title
  "Looking up Greensleeves", text "{line} · step 2 of 4" for a running second stage of four);
  `` `a sync is titled by its computer` ``; `` `a phone kind is titled by what it does` `` ("Downloading the site
  catalogues", text "Downloading · 31 of 52 MB", progress 31/52); the existing `lineOf` cases keep their words as
  text. YouTubeAutoTest: `` `a pass tells each song it takes, and how many are due` `` (three due: ("…", 1, 3), (…, 2,
  3), (…, 3, 3)). SyncsTest: `notify` receives the names.
- [ ] **Step 2:** `… :app:testDebugUnitTest --tests '*WorkingTest*' --tests '*SyncsTest*'` and `… :server:test --tests '*YouTubeAutoTest*'`
  fail.
- [ ] **Step 3:** The code above; the strings `alert_cooling` and the `conflicts_left*` plurals deleted.
- [ ] **Step 4:** Step 2 passes. AlertsTest expects "LRCLIB blocked caracole", its text starting "Nothing is asked
  of it until ", and one action titled "Open Sites" (`notification.actions[0].title`); YouTubeWorkerTest checks the
  foreground notification's text matches `"^.+ · song \\d+ of \\d+$"`. `android/scripts/device-test.sh AlertsTest YouTubeWorkerTest`
  passes. `android/scripts/release-check.sh` passes (the manifest's receiver).
- [ ] **Step 5:** android/README.md "Sync from the phone" (the notification's Choose and Not now) and "Alerts and
  backups" (the titles), android/AGENTS.md's **Alerts** bullet (the titles; "titled as the computer's ntfy alert"
  becomes "titled by what happened, without the app's name"). `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): notifications say what happened, with a button for what comes next`.

### Task 5.8: A share's answer

**Files:**
- Modify: `ShareActivity.kt`, `Notifications.kt`, `res/values/strings.xml`
- Create: `ShareAnswer.kt`
- Test: `test/…/ShareAnswerTest.kt`; device `ShareTest.kt`

**Interfaces:**
- `data class ShareAnswer(val title: String, val text: String, val songId: Long?)`,
  `object ShareAnswers { fun of(job: Job?, said: String?): ShareAnswer }`: a job done with a song
  (`job.songId`, `job.songDisplay`) → "Filed in {song}" / its file's name (`job.display`) / the id; a job whose line
  is INBOX's `otherwise` → "Waiting for its song" / the name; failed → "Not filed" / the line less "Not filed: ";
  still running at the end of the wait → "Filing {name}" / "The Journal says when it's done"; no job, [said] → "Not
  filed" / [said]. `fun message(): PageMessage` = `PageMessage(title, if (songId != null) "Open" else null, songId?.let { "#song=$it" })`.
- `Notifications.shared(context, id: Int, answer: ShareAnswer)`: channel `shares` (`shares_channel` "Shared files",
  default importance), title and text the answer's, action `open_song` "Open the song" (`LibraryAt.EXTRA`
  `"song:<id>"`) where there is a song; id `SHARED + index` (`SHARED = 6000`).
- ShareActivity: each file's answer, once its job is over or `WAIT_MS` on, goes to the page
  (`withContext(Dispatchers.Main) { PageMessages.offer(answer.message()) }`) and, when the page didn't take it, to
  `Notifications.shared`. The toast and `tell` go; `told` becomes `answered: List<ShareAnswer>` (the test's record),
  `NOTHING` an answer ("Not filed" / "the app shared no file").

- [ ] **Step 1:** `ShareAnswerTest`: `` `a file filed is said in its song's name` `` (a done INBOX job, songId 7,
  songDisplay "Greensleeves", display "greensleeves.gp" → "Filed in Greensleeves", "greensleeves.gp", message action
  "Open", href "#song=7"); `` `a file waiting for its song says so` ``; `` `a file not filed says why` ``;
  `` `a refusal before any job is not filed` `` ("Share one audio file at a time.").
- [ ] **Step 2:** `… :app:testDebugUnitTest --tests '*ShareAnswerTest*'` fails to compile.
- [ ] **Step 3:** `ShareAnswer`, `Notifications.shared`, ShareActivity.
- [ ] **Step 4:** Step 2 passes. ShareTest `aGuitarProFileSharedIsFiledForItsSong` waits for `ShareActivity.answered`
  = `[ShareAnswer("Filed in <its song>", "<file>.gp5", <id>)]` and, the library screen not in front, one notification
  on `shares` with action "Open the song"; `aShareWithNoFileSaysSo` expects the NOTHING answer. A new case,
  `aShareWhileTheLibraryIsInFrontIsSaidOnThePage`: MainActivity launched on the library page, the share sent, the
  page's message (stage 4's `#say`, its text) "Filed in …" and no notification posted.
  `android/scripts/device-test.sh ShareTest` passes.
- [ ] **Step 5:** android/README.md "Sharing files to caracole" and android/AGENTS.md's **Files shared to the app**
  ("Then finished, and a toast…" becomes "its answer said on the library page when it is in front, else a
  notification, Filed in {song} with Open the song"). `stop-all.sh --gradle`.
- [ ] **Step 6:** Commit `feat(android): a share's answer on the page, or a notification that opens the song`.

### Stage 5 gates

- [ ] `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`; `git status tests/conformance` clean.
- [ ] `nix develop -c pytest -q` green.
- [ ] `nix develop ./android -c gradle -p android test -x testReleaseUnitTest` green.
- [ ] One device session: `android/scripts/device-test.sh --app GuitarPageTest PullToSyncDeviceTest SettingsCardsTest BackupsTest CataloguesTest AlertsTest YouTubeWorkerTest ShareTest`.
- [ ] `android/scripts/release-check.sh` (the manifest's receiver).
- [ ] `python3 -m tests.helpers.gates`; `android/scripts/stop-all.sh --gradle`.
- [ ] On a device, by eye (the spec's section 10): the tab row with its two buttons at 360 dp, text at 200%, a
  screen 600 dp wide, both themes' status bar over the library and over a sheet in its own Dark theme, TalkBack on
  Sync, ⋮, the cards and a notification's button.

### Stage 5 rulings

- **More is one button that opens Settings** (item 4): drawn ⋮ as the owner saw it, its name "Settings" for a
  screen reader and a long press; a menu of one entry costs a tap for nothing.
- **"Couldn't start · {why}" is said on the opening screen** (item 7), which stays up with the words in place of
  its steps: the line under the bar is gone and the page never came.
- **No Stop on work in progress** (item 9): the phone's queue cancels only a job that hasn't started (`JobQueue.cancel`;
  `JobsRoutes.cancel` answers "Already running. We never stop a command halfway.").
- **The conflicts' second button says "Not now"**, not the table's "Later": section 6 makes "Not now" the one word
  for putting something off.
- **"{size}" under "Download the site catalogues" is left out until a download has begun**: GitHub's listing gives
  the size, and nothing is asked of GitHub before the tap (AGENTS.md, The site catalogues).
- **The page's message is said only on the library page**; on any other page a sync's outcome is dropped (a
  conflict still notifies) and a share's goes to its notification.
- **The phone's library page still draws no library-name row**: the drawing has none, and the name stays in the
  page's title (Recents, a screen reader).
- **The status strip takes the shown page's own background**, read from the page after each load and each tap, so a
  sheet in its own Dark theme gets a dark strip in a light system.
- **Settings and Backups follow the system theme** in the pages' colours (`page`, `surface`, `border`), the arrow
  and the name on the page's background (item 6); the pinch's pill keeps the bar's copper, as 5.1 keeps it.
- **Hide is the page's** (stage 4 keeps it in the browser's localStorage): the phone's server has no route and no
  record for it, and writes `start` on every page.
- **"How backups work ›" opens a dialog** of the old paragraph shortened: the phone has no help page to link.
- **A failed job's alert is titled by its line** ("Not imported: …") with the job's name as its text, so the title
  says what happened.
