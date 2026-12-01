# The Sites tab and the sheet, streamlined: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the owner's picks of 2026-12-01: the Sites table grouped by type (1), the sheet's settings in four sections
with Mode a menu and Hide controls and Export PDF icons in its head (5A), the rail's shapes a muted line of frets
(7B), the chord card's alternatives a row of small diagrams (6G). Parts 2–4 unchanged.

**Architecture:** library_assets/sites.js and sites.css (the Sites tab, copied to the phone); viewer/page.py's
`_CONTROLS` (the settings and the card, read by the phone from the corpus's page.json), viewer.js, overlay.js and
viewer.css (copied to the phone). The Kotlin side follows through the corpus, and SheetPage.kt's `withGuitar` anchor.

**Tech Stack:** plain JS and CSS (createElement, no innerHTML, CSP by hash), pytest with headless Chromium, the
conformance corpus, Gradle.

**Spec:** docs/superpowers/specs/2026-12-01-sites-and-sheet.md (f6fd8ddf); mockup
.superpowers/streamline/pages2/index.html.

## Global Constraints

- No innerHTML; nothing from the network; every icon named and titled, 44 px on a touch screen.
- The pages are the phone's too: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`,
  `git status tests/conformance` clean, `gradle -p android test` green.
- One way to each thing, never zero: a control that goes has its way named in the ledger.
- A removed control's tests move to the control that stays; viewer/AGENTS.md, library_assets/AGENTS.md and
  docs/sheets.md (docs/usage.md where it names them) in step.

## Review Focus

1. Sites: every site under exactly one heading, the column header once, a heading row not a button, the phone's
   lines (site, status, chevron) as before.
2. Settings: the transposition's way back once the read-out goes (the key list's key as written, Reset all).
3. Mode menu: the song's own mode said in it; changing it transposes nothing.
4. The card: the shown diagram cycles its shapes and the position is kept for the chord played (`keepAt`), as ‹ › did.
5. The card on piano, harmonica and winds: their own pictures, or the name alone; nothing runs off the edge.

---

### Task 1: the Sites table grouped by type (sites.js, sites.css)

**Interfaces:** sites.js `GROUPS = [["Chord sheets", ["ug","lacuerda","ireal"]], ["Tabs", ["gtptabs","harptabs",
"gametabs"]], ["Lyrics", ["lrclib","megalobiz","azlyrics"]], ["Scores", ["musescore"]], ["Audio", ["youtube"]]]`; a
site of none under "Other" last. Each group a `div.site-group` (`role="group"`, `aria-labelledby` its heading),
its heading `h3.site-group-head` in the column header's style, then its sites in the data's order.

- [ ] Tests (test_sites_tab.py): the headings in order with their sites; the header once; a site in one group; on a
  phone the heading spans the line. RED. Implement. GREEN. Corpus (library_page) regenerated. Commit
  `feat(sites): the Sites table grouped by what each site gives`.

### Task 2: the settings in four sections (page.py `_CONTROLS`, viewer.js, viewer.css)

**Interfaces:** the head: `h2 Settings`, then `#full-open` (icon, "Hide controls"), on a sheet `#export` /
`#export-fold` (icon, "Export PDF", the version's words in its title), ×; `#export-file` under the head. No
`#panel-sum`, no `#t-row`/`#shift`/`#reset-t`. Sections `h3.set-head` Key (Capo, easier shapes, easy keys, Mode),
Show (chord names, Role colours, All chord shapes, Chinese, Pinyin, the Guitar Pro row), Sound (instrument, volume,
the instrument's rows), Screen (Keep the screen on); Reset all at the foot. Mode a `select#mode-pick`, an option a
mode ("Dorian", the song's own "Minor · the song's own"), what it sounds like its title and description. Role
colours' legend in its title and `aria-describedby`. `_with_guitar` anchors on `_GUITAR_AFTER` (the strip's switch);
SheetPage.kt's `withGuitar` too.

- [ ] Tests (test_viewer_panels.py, test_viewer.py, test_viewer_bar.py, test_viewer_book.py and the rest that press
  these controls): the sections and their order, the head's icons, Mode's menu, Hide and Export from the head, the
  legend in the tooltip, no read-out. RED. Implement. GREEN. Corpus regenerated; SheetPageTest; gradle. Commit
  `feat(viewer): the settings in four sections, Mode a menu, Hide and Export in the head`.

### Task 3: the rail's shapes a line of frets (overlay.js, viewer.css)

**Interfaces:** `.nk-head`: the chord's name, then `.nk-legend` (the radiogroup, as today) of buttons whose text is
the fret ("open", "2", "tab" for the tab's), " · " between them (aria-hidden), muted, the chosen in the text's colour;
each button's name the words of today ("2 · fret 2"). No swatch, no chip.

- [ ] Tests (test_viewer_necks.py): the line's words, one line, the chosen's colour, a tap and the arrows as today.
  RED. Implement. GREEN. Commit `feat(viewer): the rail's shapes a line of frets beside the chord`.

### Task 4: the chord card's alternatives as diagrams (page.py, viewer.js, viewer.css)

**Interfaces:** the card: head (name, `#card-tip` an icon "Circle & keyboard", ×); `div#alts.alt-row`
(`role="group"`, "Chords to play") of `button.alt` (the written chord first): a small diagram (its first shape, the
shown one its shape now; an instrument's own picture where `drawnBy` gives one; else the name alone), its name under
it, the shown `.on` `aria-pressed`, with `small.count` "2 of 4" (in its name too); a tap on another picks it (and
sounds it); a tap on the shown one its next shape, cycling, kept (`keepAt`); arrows move along the row; the shape's
note under the row; Use as today; `p#card-notes`: the notes, " · ", the solo scale (its notes in its title). No
`#diagram`, `#prev`, `#next`, `#alts-title`.

- [ ] Tests (test_viewer.py, test_viewer_shapes.py, test_viewer_sound.py, test_viewer_instruments_page.py,
  test_viewer_winds_page.py, test_viewer_numerals.py, test_viewer_book.py, test_viewer_necks.py): moved to the row.
  RED. Implement. GREEN. Corpus; gradle. Commit `feat(viewer): the chord card's alternatives as a row of diagrams`.

### Task 5: docs, corpus, screenshots, gates

- [ ] viewer/AGENTS.md, library_assets/AGENTS.md, docs/sheets.md, docs/usage.md; the corpus clean; the whole suite;
  gradle test; the viewer's device tests; screenshots sheet, harmony, phone-chord, sites retaken; stop-all.sh
  --gradle.
