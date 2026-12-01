# One way to do each thing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the ten redundant controls the owner chose, each time keeping the one way that stays working.

**Architecture:** Each removal is a small edit to the page that draws the control (viewer/page.py and viewer.js; the
library page's library_assets/; the Sync tab; the phone's Settings), test-first in the browser tests that cover that
page. The phone serves the same assets byte for byte, so the conformance corpus is regenerated once all page changes
are in and the Kotlin side follows (the drift protocol). `POST /sync/test` goes on both sides once neither Test calls
it.

**Tech Stack:** Python 3.14, plain JS/CSS/HTML assets, Chromium browser tests (helpers/browser.py), Kotlin/Android.

**Spec:** docs/superpowers/specs/2026-12-01-one-way-to-do-each-thing.md

## Global Constraints

- "Every change keeps the other way working; a removed control's tests are changed to the one that stays, never just deleted."
- No `innerHTML`; every `history.replaceState` passes `history.state`.
- library_assets/, viewer/ and sync changes regenerate the corpus (`CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`) and `nix develop ./android -c gradle -p android test` passes.
- Docs in step: docs/usage.md, docs/search.md, docs/phone.md, docs/sheets.md and the folder AGENTS.md files.
- No AI attribution; conventional commits scoped by area.
- One heavy job at a time; long output to files in the workspace.

## Review Focus

- A card opened while a request of its song runs: the line's progress/steps stay visible; only `.line-plays` and the line's Pick the match hide (Task 3 asserts the request line is untouched by the rule: the selectors name those two alone).
- Opening and closing a card must not change the line's height (the long list's estimates): hidden by `visibility`, never `display` (Task 3's height test).
- A songbook whose missing count drops from 2 to 1 after a Fetch: the "Fetch the missing songs" form is greyed in place, never moved (Task 5's test).
- The Sync tab with a blank address: Sync stays disabled; with an address nothing answers at, the sheet says "No answer at <address>…" (Task 9's test).
- The phone's Settings with a blank address: Sync says SyncError.NoAddress's words where Test said them, and opens nothing (Task 10).

---

### Task 1: Viewer: Transpose once, on the bar

**Files:**
- Modify: `src/caracole/viewer/page.py` (`_CONTROLS`' `#t-row`: drop `#down` and `#up`; the row keeps its label, Reset and `#shift`)
- Modify: `src/caracole/viewer/viewer.js` (the `$("down")`/`$("up")` listeners go; `#t-down`, `#t-up`, `#key-now` stay)
- Modify: viewer.css only if the lone output needs it
- Test: `tests/test_viewer_panels.py`, `tests/test_viewer_bar.py`, and every test that clicks `#up`/`#down` (test_viewer.py, test_viewer_book.py, test_viewer_header.py, test_viewer_layers.py, test_viewer_layout.py, test_viewer_songbook_browser.py, test_web_server.py): they click `#t-up`/`#t-down` instead.

Decision (spec's "builder's choice"): Settings keeps the Transpose row as a read-out (the key's words, `#shift`) with its Reset (`#reset-t`); its − and + go.

- [ ] Step 1: In test_viewer_panels.py add `test_settings_transpose_has_no_stepper_its_reset_stays`: `build_viewer(MINOR)` has no `id="down"` and no `id="up"`, has `id="reset-t"` and `<output id="shift">`; in Chromium, `#t-up` twice then the panel's `#reset-t` shows and resets (`#shift .d` back to its first words). Change test_viewer_bar.py:146's `wanted` to drop `'id="up"'` and assert it absent.
- [ ] Step 2: Run them: FAIL (`id="up"` present).
- [ ] Step 3: Edit page.py and viewer.js; switch every `#up`/`#down` click in the tests above to `#t-up`/`#t-down` (the bar's, same `step()`).
- [ ] Step 4: `nix develop -c pytest -q -n 4 tests/test_viewer*.py tests/test_web_server.py` → PASS.
- [ ] Step 5: Commit `fix(viewer): transpose on the bar alone; Settings keeps its read-out and Reset`.

### Task 2: Viewer: Guitar Pro in the version list alone

**Files:**
- Modify: `src/caracole/viewer/page.py` (drop `_GUITAR_ROW`, `_with_guitar`, its docstrings), `src/caracole/viewer/viewer.js` (the guitar-row block)
- Modify: `android/viewer/.../pages/SheetPage.kt` (`withGuitar`), `.../internal/PageConstants.kt` (`GUITAR_ROW`)
- Modify: `tests/test_conformance_viewer_pages.py` (no `_GUITAR_ROW`)
- Test: `tests/test_viewer.py`, `tests/test_web_guitar.py`, `tests/test_web_guitar_browser.py`, `tests/test_viewer_full_screen.py`, `tests/test_web_offline.py`; `android/app/src/androidTest/.../EndToEndTest.kt` (its Guitar Pro link read from the version list instead)

Decision: data members `guitar` and `guitarDownload` stay (render.py and the Kotlin SongPass hand them; a separate cleanup).

- [ ] Step 1: Tests: a page built with `guitar=("guitar-1.gp5",)` has no `id="guitar-row"`; the served page's Guitar Pro link is the version list's Guitar Pro row (`#kind-groups [data-kind=guitar] a`, `/guitar?file=…`), test_web_guitar_browser.py's link read there.
- [ ] Step 2: Run: FAIL.
- [ ] Step 3: Remove the row (Python, Kotlin, the conformance generator's list).
- [ ] Step 4: Run the tests above → PASS.
- [ ] Step 5: Commit `fix(viewer): Guitar Pro files in the version list alone`.

### Task 3: Library card: no play buttons nor Pick the match on a line whose card is open

**Files:**
- Modify: `src/caracole/library_assets/card.css` (or library.css for the pane's `.selected`)
- Test: `tests/test_library_plays.py` (new test), `tests/test_library_card_place.py`

Rule: `.line:has(> .line-panel.song-card:not([hidden])) > .line-title .line-plays`, `.line.selected .line-plays`, and the same for `.line-pick`: `visibility: hidden` (keeps the line's height and takes them off the tab order).

- [ ] Step 1: Test `test_an_open_cards_line_hides_its_play_buttons_and_pick_and_keeps_its_height` at 390 and 1280 px: before opening, `.line-plays` visible; opened, its `checkVisibility({visibilityProperty: true})` false and the line's row height unchanged (±0.5 px); closed again, visible. A wanted song whose match needs picking: its `.line-pick` hidden while the card is open, shown once closed.
- [ ] Step 2: Run: FAIL.
- [ ] Step 3: Add the CSS.
- [ ] Step 4: Run test_library_plays.py, test_library_card_place.py, test_library_card.py → PASS.
- [ ] Step 5: Commit `fix(library): an open card's line shows neither its play buttons nor Pick the match`.

### Task 4: Card: LaCuerda's sheet kept from the drawer

**Files:**
- Modify: `src/caracole/library_assets/card.js` (export `drawerUsesLaCuerda(s, url)`: the sheet tile shows (primary sheet human or auto), no UG `[pin]`, and a non-`sheet` entry of `lacuerdaVersions` has `href === url`)
- Modify: `src/caracole/library_assets/library.js` `againActions`: "Use LaCuerda's sheet" only when `!drawerUsesLaCuerda(s, lacuerdaOf(s))`
- Test: `tests/test_web_page_again.py`

- [ ] Step 1: Tests: a found song whose `lacuerdaSheet` is its `lacuerdaVersions`' first: the card's foot has no "Use LaCuerda's sheet", the drawer's "Use this one" posts `/lookup` with that `lacuerda`; a song whose LaCuerda sheet came from the search alone (not in `lacuerdaVersions`): the foot keeps it.
- [ ] Step 2: Run: FAIL on the first.
- [ ] Step 3: Implement.
- [ ] Step 4: Run test_web_page_again.py, test_library_card.py → PASS.
- [ ] Step 5: Commit `fix(library): LaCuerda's sheet kept from its drawer; the foot only where the drawer can't`.

### Task 5: Songbooks: "Fetch the missing songs" from two

**Files:** Modify `src/caracole/library_assets/songbooks.js` (`toGet >= 2` offers it; under 2 an existing form is spent in place); Test `tests/test_songbooks_tab.py`

- [ ] Step 1: Test: a songbook with one missing song shows no `form.get-missing`, its row's Fetch stays; with two, "Fetch the 2 missing songs".
- [ ] Step 2: FAIL. Step 3: implement. Step 4: test_songbooks_tab.py PASS. Step 5: commit `fix(songbooks): Fetch the missing songs only for two or more`.

### Task 6: Library: one "clear filters" when they hide every song

**Files:** Modify `src/caracole/library_assets/library.js` (`#clear-filters` hidden while the list shows its "Show all" for filters hiding everything); Test `tests/test_library_filter.py`

- [ ] Step 1: Test: filters that hide every song: "Show all" in `#list`, `#clear-filters` hidden, each tag's × stays; filters that leave some: Clear shown.
- [ ] Step 2: FAIL. Step 3: implement (a flag set where render draws that Show all, applied after drawTags). Step 4: PASS. Step 5: commit `fix(library): one way to clear filters that hide every song`.

### Task 7: Search: no "‹ Your songs only"

**Files:** Modify `src/caracole/library_assets/library.js` (`allMine` row and its `.yours-only` button go), its CSS if any; `docs/search.md`; Test `tests/test_library_search_yours.py`

- [ ] Step 1: Test: in the sites' results no `.yours-only`; Escape leaves them keeping the query (what the old test did by the button).
- [ ] Step 2: FAIL. Step 3: implement. Step 4: test_library_search_yours.py, test_library_search_mode.py PASS. Step 5: commit `fix(library): Escape and ← leave the sites' results; no Your songs only`.

### Task 8: Requests: the tray or "Just requested", never both

**Files:** Modify library.css (`body.with-tray #requested { display: none }`); Test `tests/test_web_page.py` or the tray's test file

- [ ] Step 1: Test with two lookups running (a slow fake runner): first assert as current behaviour both `#requested` and `#tray` render (the confirmation); the test asserts `#requested` not rendered while `#tray` shows, then with one request left `#requested` shows.
- [ ] Step 2: FAIL. Step 3: CSS. Step 4: PASS. Step 5: commit `fix(library): one list of your requests at a time`.

### Task 9: Sync tab: no Test; `POST /sync/test` gone on both sides

**Files:**
- Modify: `src/caracole/library_assets/sync-panel.html` (no `#sync-test`; `#sync-tested` stays for the tab's own load failure), `sync.js` (Test's code), `src/caracole/web/sync_routes.py` (`/sync/test`, `test`, `tested_words` if unused)
- Modify: `android/server/.../routes/SyncRoutes.kt` (the route and `tested`), `core/.../sync/SyncEngine.kt` (`tested` if only the route used it), their tests, WebReplay's replay; `tests/test_conformance_sync_routes.py`
- Test: `tests/test_web_sync.py`, `tests/test_sync_sheet.py`

- [ ] Step 1: Tests: the tab has no `#sync-test`; `POST /sync/test` is 404; Sync for an address nothing answers at: the sheet says "No answer at <address>".
- [ ] Step 2: FAIL. Step 3: implement both sides. Step 4: PASS (Python); Kotlin in Task 11. Step 5: commit `fix(sync): Sync alone says whether the other caracole answers; no Test`.

### Task 10: Phone Settings: no Test

**Files:** `android/app/src/main/res/layout/activity_settings.xml`, `values/strings.xml`, `SettingsActivity.kt`, `Syncs.kt` (`tested` → `noAddress(context)`), androidTest using Test (EndToEndTest)

- [ ] Step 1: JVM test (app's) `Syncs.noAddress` says SyncError.NoAddress's words; layout has no `R.id.test`.
- [ ] Step 2: FAIL. Step 3: implement: Sync with a blank address says those words in the result line; Done on the keyboard does nothing more. Step 4: `gradle :app:testDebugUnitTest` PASS. Step 5: commit `fix(android): Settings' Sync alone; no Test`.

### Task 11: Docs, AGENTS, corpus and gates

- [ ] Docs: usage.md (Transpose row, Guitar Pro tab row, Use LaCuerda's sheet, Clear, Just requested, Fetch the missing songs, Test), search.md, phone.md, sheets.md; AGENTS.md (root, library_assets/, viewer/, web/, android/) lines naming these controls.
- [ ] Corpus: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py` → commit; `git status tests/conformance` clean.
- [ ] `nix develop -c pytest -q` → all pass; `nix develop ./android -c gradle -p android test` → BUILD SUCCESSFUL; device tests (SyncSheetTest, Settings, EndToEndTest's viewer parts, PagesServedTest) via android/scripts/device-test.sh; `android/scripts/stop-all.sh --gradle`.
- [ ] Commit `docs: one way to do each thing` and `test(conformance): regenerate`.
