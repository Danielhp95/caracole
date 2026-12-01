# A streamlined look: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** fewer words on caracole's controls: the Guitar Pro page as the sheet viewer looks (icons, a floating player),
the library's search bar icon-only with its count in the box, a song's card in chips and icons, the phone's title bar
the library's name alone, and informational hints behind an ⓘ.

**Architecture:** markup and styles change in the files that own them (web/guitar_page.py, guitar.js, guitar.css;
library_assets/'s body.html, library.js, card.js, rows.js and their stylesheets); the phone follows the page byte for
byte (GuitarPage.kt; library_assets copied as is) and the corpus is regenerated; the app's bar title is one pure
function (`BarTitle`) MainActivity calls.

**Tech Stack:** Python 3.14 (pages), plain JS and CSS (no innerHTML, CSP by hash), Kotlin (the phone), pytest with
headless Chromium (helpers.browser), Gradle JVM tests, device-test.sh on the emulator.

**Spec:** docs/superpowers/specs/2026-12-01-streamlined-look.md (the owner's picks: 1.c with the tracks' instrument
detail, 2.b, 3.a, 4 unchanged, 5.a, 6.b); mockups .superpowers/streamline/index.html.

## Global Constraints

- Pages load nothing from the network; every element made with `createElement`/`createElementNS`/`textContent`.
- Inline scripts and stylesheets allowed by their hash (guitar_page.policy, library_page's policy): any text change
  moves its hash, which the pages compute, never a test by hand.
- Every icon-only control: an accessible name (`aria-label`, or the label of its field) and a tooltip (`title`),
  targets 44 px each way (`calc(44 * var(--sp))` on the library page), light and dark (base.css tokens only).
- Play/Pause: the viewer's own paths, `i-play` `M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z`
  and `i-pause` two rects `x=3`/`x=9.4`, `y=2 width=3.6 height=12 rx=1`, viewBox `0 0 16 16`; `aria-label` and
  `title` "Play" / "Pause".
- The phone agrees to the byte: GuitarPage.kt's `build` is guitar_page.build_page's; corpus regenerated with
  `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, `git status tests/conformance`
  clean after the commit.
- The sheet viewer's header is unchanged (§4).
- Conventional commits; no AI attribution; the owner's six untracked files untouched.

## Review Focus

1. A text tab's Guitar Pro page (`kind="text"`): its ⋯ holds "Text" (no `download`), and a tab with no rhythm shows
   its ⓘ; a tab nothing reads (`data-player="none"`) leaves Play and Stop disabled in the pill. Task 1 and 2 tests.
2. A score of one track: no chips, the pill still plays; the pill never hides the score's last line (the page's
   bottom padding is the pill's height and its gap). Task 2's test measures it at 390 and 1280 px.
3. A song with no key, no lyrics state and no day added: no empty chip row (`facts` null). Task 4's test.
4. A song no site has (every site `none` or `unasked`): no marks beside the foot and no empty box. Task 4's test.
5. The ⓘ on a touch screen: a tap opens it, a second tap or a tap elsewhere or Escape closes it, and its words are in
   the accessibility tree whether it is open or not. Task 5's test.

---

### Task 1: The Guitar Pro page's markup: header, ⋯ menu, floating player (Python and Kotlin)

**Files:**
- Modify: `src/caracole/web/guitar_page.py` (`build_page`, `_BAR`, docstring; no more `top()`)
- Modify: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt` (same bytes;
  its private `top` goes)
- Test: `tests/test_web_guitar.py`

**Interfaces:**
- Produces (ids guitar.js and Task 2 use): `header.gp-head` > `a.gp-back` (href `/#song=<id>`, `aria-label` and
  `title` "Back to the song", text "‹"), `div.gp-titles` > `h1` + `p.gp-sub` (`span.by`, " · ", `span.file`
  titled with the file's name), `nav.gp-acts[aria-label="This song"]` > optional `a.gp-icon.gp-sheet`
  (`aria-label`/`title` "Sheet", inline SVG) and `details.gp-more#gp-more` > `summary.gp-icon` (`aria-label`/`title`
  "More", ⋯ SVG) + `div.gp-menu` holding `a.gp-menu-item#gp-file` ("Download" with `download`, or "Text") and the
  `fieldset.view#view` (radios `name="view"` `tab`/`score`, labels "Tab only"/"Score and tab").
- `div.gp-bar#gp-bar` holds `div.gp-tracks#tracks` alone (not sticky).
- `div.gp-pill#gp-pill[role=toolbar][aria-label=Playback]`: `button.gp-go#play` (`aria-label`/`title` "Play",
  disabled, `svg.i-play` + `svg.i-pause`), `button.gp-icon#stop` (`aria-label` "Stop", `title` "Stop: back to the
  start", square SVG, disabled), `label.tempo` (visually hidden "Tempo", `input#tempo` titled "Tempo",
  `output#tempo-now` "100%"). Placed after `#score`/noscript, inside `.page`.

- [ ] **Step 1:** In test_web_guitar.py rewrite the header and bar assertions: `'<header class="gp-head">'`,
  `'<header class="top">' not in html`, `'aria-label="Back to the song"'`, `f'href="/{quote(path)}" download>Download<'`
  inside `details`, `'id="gp-pill"'`, `'aria-label="Play" title="Play"'`, the `i-play` path, `'class="i-pause"'`,
  and the sheet link `'aria-label="Sheet" title="Sheet"'` (`test_the_page_links_the_song_s_sheet_viewer`); the text
  tab's `'<a class="gp-menu-item" id="gp-file" href="…">Text</a>'`.
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 tests/test_web_guitar.py` fails on them.
- [ ] **Step 3:** Write the markup in guitar_page.py (glyph SVGs as constants: `BACK` is the text "‹"; `SHEET` the
  library's sheet glyph path, `DOTS` three circles, `STOP` a rect); the same constants and `build` in GuitarPage.kt.
- [ ] **Step 4:** test_web_guitar.py passes; `nix develop ./android -c gradle -p android :server:test --tests
  '*GuitarPageTest*'` after Task 2's corpus regeneration (the vector holds the page).
- [ ] **Step 5:** Commit `feat(guitar): the page's header and player as the sheet viewer's` (with Task 2 if the
  pages only pass together).

### Task 2: The Guitar Pro page's behaviour and look (guitar.js, guitar.css)

**Files:**
- Modify: `src/caracole/web/guitar.js`, `src/caracole/web/guitar.css`
- Test: `tests/test_web_guitar_browser.py`, `tests/test_page_calm.py` (radii, unchanged rule)

**Interfaces:**
- Consumes Task 1's ids.
- Produces: `#play`'s `aria-label`/`title` "Pause" while playing (no `aria-pressed`), `html[data-player]` as today;
  `#gp-more` closes on a choice, Escape (focus back to its summary) or a press outside; `#gp-note` is an ⓘ
  (`span.gp-tip#gp-note` > `button.gp-tip-btn[aria-label="About this tab"][title=<the words>][aria-expanded]` +
  `span.gp-tip-text[role=note]` the words), placed at the end of `.gp-sub`; `#gp-left` stays a line of words after
  `#gp-bar`.

- [ ] **Step 1:** Update the browser tests: Play/Pause read `#play`'s `aria-label` (not its text); the view switch is
  reached by opening `#gp-more`; `#gp-note`'s words are its `.gp-tip-text` and it sits in `.gp-sub`
  (`closest('.gp-sub') !== null`), `#gp-left` follows `#gp-bar`; new test
  `test_the_player_floats_at_the_foot_and_hides_none_of_the_score` (390 and 1280 px, light and dark: `#gp-pill`
  `position: fixed`, its bottom within 24 px of the window's, each of `#play`, `#stop`, `#gp-more > summary`,
  `.gp-back`, `.gp-sheet` at least 44×44 with an accessible name and a `title`; scrolled to the end, the score's
  bottom is above the pill's top); new test `test_the_tab_s_note_is_an_info_button` (hover shows the words, a
  tap toggles `aria-expanded`, Escape closes, the words are in the accessibility tree closed).
- [ ] **Step 2:** `nix develop -c pytest -q -n 0 tests/test_web_guitar_browser.py` fails on them.
- [ ] **Step 3:** guitar.js: Play's label and title follow the player state; scroll offset `-12` (no sticky bar);
  the ⋯ menu's closing; the ⓘ (`infoTip(words)`, made once, the same pattern as Task 5's rows.js one, written
  here again: guitar.js has no rows.js). guitar.css: `.gp-head` grid (back, titles, actions), `.gp-icon` 44 px round
  ghost buttons, `.gp-menu` popover (`--surface`, `--border-strong`, `--radius-l`), `.gp-pill` fixed at
  `bottom: calc(12px + env(safe-area-inset-bottom))`, centred, `--radius-pill`, `.gp-go` the accent round button,
  `.page.gp { padding-bottom: 88px }`; tracks as pill chips (`--radius-pill`), the narrow opener restyled the same.
  Stop stays (an icon): it is the one way back to the start; Tab/Score lives in ⋯ alone.
- [ ] **Step 4:** test_web_guitar_browser.py, test_web_guitar.py and test_page_calm.py's served pages pass.
- [ ] **Step 5:** Regenerate the guitar corpus area, run `:server:test`, commit `feat(guitar): play, pause and
  stop as icons in a floating player; tabs and score in ⋯` with tests/conformance.

### Task 3: The library's search bar (body.html, library.js, filter.css, library.css)

**Files:**
- Modify: `src/caracole/library_assets/body.html`, `library.js` (`tell`, `say`, `drawBar`, the sort's title),
  `filter.css`, `library.css`
- Test: `tests/test_library_filter.py`, `tests/test_library_search_yours.py`, `tests/test_web_page_search.py`,
  `tests/test_web_page.py`

**Interfaces:**
- Produces: `#filter` with no words (`aria-label` "Filter"/"Filter N", `title` the same); `#sort`'s `title`
  "Sort: " + its option's text, set at start and on change; `#count` moved into `.field` as `span.in-count#count`
  (`aria-live=polite`): `span[aria-hidden]` "N / T" + `span.visually-hidden` "N of T songs", hidden when nothing is
  filtered out; `say(text, marks, hint)`: `hint` true puts `.bar-said.hinted`, which hides `#bar-status` visually
  (it stays the box's description); every `drawBar` line is a hint, the sites' search's lines and errors are not.

- [ ] **Step 1:** Tests: `test_filter_and_sort_are_icons_at_every_width` (390 and 1280 px: no visible words in
  either, 44 px, names and titles, the sort's title follows a change: "Sort: Title A–Z");
  `test_the_count_is_in_the_box` (typing a query that keeps 1 of N: `#count` inside `.field`, its visible text
  "1 / N", its words "1 of N songs", right of the text, left of ×, the input's text never under it);
  `test_nothing_shows_under_the_bar_while_typing_your_songs` (`#bar-status` text "Your songs only · Enter searches
  the sites too", the box described by it, its box 1×1 clipped; a sites' search's marks row still shows). Update
  the tests that read `#count`'s text and the visible hint.
- [ ] **Step 2:** They fail.
- [ ] **Step 3:** Implement; the phone-only rules of filter.css's `max-width: 719px` block for `.bar-row .tool`
  apply at every width.
- [ ] **Step 4:** The library tests above pass, and test_library_text_size.py, test_page_calm.py.
- [ ] **Step 5:** Commit `feat(library): Filter and Sort as icons, the count in the search box, no hint line`.

### Task 4: A song's card (library.js `factsOf`, card.js tiles, foot and sites)

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`factsOf`, `againActions`, `bookButton`, `cardFor`),
  `card.js` (`tileOf`, `things`' version, `foot`, `sitesOf`), `card.css`, `rows.js` (`dayShort(stamp, now)`)
- Test: `tests/test_library_card.py`, `tests/test_library_page.py`, `tests/test_web_page_again.py`,
  `tests/test_library_card_place.py`, `tests/test_library_plays.py`

**Interfaces:**
- `factsOf(s)` → `div.facts.chips` of `span.chip`: key `span.chip.key` (shown "Am" `aria-hidden`, visually hidden
  "Key A minor (from the tab)", `title` the same words), transposition "+2" (title as today), lyrics
  `span.chip.lyrics` "lyrics pending" / "no lyrics found" / "instrumental", day `span.chip.added` "22 Oct" (or
  "22 Oct 2025" when not this year; visually hidden "Added " before it; `title` "Added 22 October 2026"), others
  "with X, Y"; null when empty.
- rows.js `dayShort(stamp, now = new Date())` → "22 Oct" / "22 Oct 2025"; anything not a day as `shortDate` gives.
- A tile's from line: `span.tile-rated` "★ 4.8" (one decimal, no votes) then " · Ver 1"; no "in use".
- The foot: `again` (Fetch again) an icon button (`refresh` glyph, `aria-label` as today, `title` "Fetch again"),
  the book an icon button (`book`, `aria-label` as today, `title` "Add to a songbook"), ⋯ as today; Use LaCuerda's
  sheet moves into ⋯'s menu (words, first item); then `card.sites(sites)` → `span.foot-sites` of the marks whose
  state is `have` alone (no heading), appended to the foot (`margin-left: auto`), null when none.

- [ ] **Step 1:** Tests: chips (`test_the_cards_facts_are_chips`: words, titles, the year rule against a pinned
  clock, none for a bare song); `test_a_tiles_line_is_its_rating_and_version` ("★ 4.8 · Ver 1", no "in use");
  `test_the_foot_is_icons_and_the_sites_that_have_it` (names, titles, 44 px with a finger, only `have` marks, no
  "On the sites"); update Use LaCuerda's sheet tests to open ⋯ first.
- [ ] **Step 2:** They fail.
- [ ] **Step 3:** Implement; card.css: `.facts.chips` a wrapping row, `.chip` `--radius-pill` on `--raised`,
  the foot's icon buttons 44 px round.
- [ ] **Step 4:** The card tests pass.
- [ ] **Step 5:** Commit `feat(library): a song's card in chips and icons`.

### Task 5: Hints behind an ⓘ (rows.js `infoTip`, rows.css)

**Files:**
- Modify: `src/caracole/library_assets/rows.js` (`infoTip(words, name)`, exported), `rows.css`, the hints chosen
  (THREAD_NAMED's two places; others as the inventory rules)
- Test: `tests/test_library_info_tip.py` (new), the tests of each hint changed
- Ledger: every hint in library_assets/ and the Guitar Pro page, turned or kept, and why.

**Interfaces:**
- `infoTip(words, name)` → `span.info-tip` > `button.info-tip-btn` (`aria-label` `name` or "About this",
  `aria-expanded`, `aria-describedby` the words' id, `title` the words, the `info` glyph) + `span.info-tip-text`
  (`role="note"`, the words; clipped while closed, a popover while open or hovered). One document listener closes
  an open one on a press elsewhere or Escape.
- Rule for the inventory: an ⓘ for a sentence that explains how something works and is true whatever happens next;
  words for a warning, an error, a state that changes (progress, a request's outcome), a command to run, and a form's
  own label or help where the form needs it to be filled.

- [ ] **Step 1:** test_library_info_tip.py: on a served search with an iReal Pro thread not read, the "Named from
  the thread's name…" words are an ⓘ: closed, the words clipped but in the accessibility tree; hover and tap open
  them, a second tap, Escape and a tap elsewhere close; the button 44 px with a finger, light and dark.
- [ ] **Step 2:** It fails.
- [ ] **Step 3:** Implement `infoTip`; replace the hints the inventory turns.
- [ ] **Step 4:** Passes, with the tests of each hint touched.
- [ ] **Step 5:** Commit `feat(library): informational hints behind an ⓘ`.

### Task 6: The phone's title bar (android/app)

**Files:**
- Create: `android/app/src/main/kotlin/io/github/danielhp95/caracole/BarTitle.kt`
- Modify: `MainActivity.kt` (`onReceivedTitle`)
- Test: `android/app/src/test/kotlin/io/github/danielhp95/caracole/BarTitleTest.kt`; the app's device test that
  reads the bar (found by grep of `R.id.title`)

**Interfaces:**
- `object BarTitle { fun of(page: String?, url: String?, fallback: String): String }`: on the library page (`url`'s
  path `/` or `/index.html`, any query or fragment) the parts of `page` after its first "caracole" part, joined
  with " · ", else `fallback`; any other page `page` (blank: `fallback`).

- [ ] **Step 1:** BarTitleTest: "Phone · caracole · Tour D'Ær" at `/` → "Tour D'Ær"; "Phone · caracole" at `/` →
  fallback; at `/#tab=songbooks` the same; "Greensleeves · Guitar tab · caracole · X" at `/guitar?file=…` kept;
  a sheet's title kept; null → fallback.
- [ ] **Step 2:** `nix develop ./android -c gradle -p android :app:testDebugUnitTest --tests '*BarTitleTest*'` fails.
- [ ] **Step 3:** Implement; MainActivity passes `view.url` and `getString(R.string.app_name)`.
- [ ] **Step 4:** Passes; the device test updated and run in the device session (Task 8).
- [ ] **Step 5:** Commit `feat(android): the title bar says the library's name alone on the library page`.

### Task 7: Docs, AGENTS.md and screenshots

**Files:** docs/usage.md, docs/search.md, docs/phone.md, src/caracole/library_assets/AGENTS.md,
src/caracole/web/AGENTS.md, android/AGENTS.md, docs/screenshots/*.png (make.py).

- [ ] **Step 1:** grep each doc for the words changed ("‹ Song", "Play", "Stop", "Tab only", "Filter", "Sort", the
  count, "On the sites", "Fetch again", "Add to a songbook", "in use", "Phone · caracole") and write what is now.
- [ ] **Step 2:** `nix shell nixpkgs#poppler-utils nixpkgs#oxipng -c nix develop -c python docs/screenshots/make.py`;
  keep the pictures that show these parts (library, phone-library, card, guitar-pro), `git checkout` the others if
  they changed only by noise.
- [ ] **Step 3:** Commit `docs: the streamlined look` and `docs(screenshots): retaken`.

### Task 8: Gates

- [ ] Corpus: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, commit,
  `git status tests/conformance` clean.
- [ ] `nix develop -c pytest -q` green.
- [ ] `nix develop ./android -c gradle -p android test` green.
- [ ] `android/scripts/device-test.sh` one session: GuitarPageTest, the title bar's app test, and the deferred
  SyncSheetTest, EndToEndTest, PagesServedTest (both ledgers).
- [ ] `android/scripts/stop-all.sh --gradle`.
