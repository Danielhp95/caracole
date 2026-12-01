# Your songs first, tiles first, pull to sync: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A search shows your songs alone until you ask for the sites (per artist or for the query), with none of yours
cut once the sites come; a card's tiles come first; on the phone a pull down at the library page's top runs the quiet
sync.

**Architecture:** The library page already has two modes, `state.all` false (your songs, filtered locally) and true
(the sites' results, /api/search). Typing stops switching to the second; new controls switch on purpose. The card is
reordered in `cardFor`. The app wraps its WebView in a `SwipeRefreshLayout` whose refresh calls
`Syncs.run(context, probe = false)`.

**Tech Stack:** library_assets/ JS and CSS (no framework, `createElement` only, no `innerHTML`), pytest with Chromium
(`helpers.browser`), Kotlin/Android (androidx.swiperefreshlayout).

**Spec:** docs/superpowers/specs/2026-11-30-library-search-tiles-pull-sync-design.md

## Global Constraints

- One branch off `main`, `feat/search-yours-first`; conventional commits scoped by area; no AI attribution anywhere.
- Pages load nothing from the network; elements by `createElement`/`textContent`; every `history.replaceState` passes
  `history.state`; a pushed entry carries `search: n + 1` while `body.search-mode` is on (AGENTS.md, "The page's
  history").
- No page binds a key on the document (the box's own Enter, ↓, Escape stay).
- Exact copy: "More by ARTIST on the sites ›", "Search the sites for “QUERY” ›", "‹ Your songs only",
  "needs a network", bar line "Your songs only · Enter searches the sites too".
- library_assets changed ⇒ corpus regenerated (`CARACOLE_CORPUS=write nix develop -c pytest -q -n 0
  tests/test_conformance_*.py`) and `nix develop ./android -c gradle -p android test` passes, same branch.
- One heavy job at a time on the laptop; stop emulators, adb and Gradle daemons after use
  (`android/scripts/stop-all.sh`).
- Docs in step: AGENTS.md ("Searching from the pages", the card's parts order), docs/search.md, docs/phone.md.

## Review Focus

1. A query that matches yours only through a removed song or one hidden by the Status filter: no song of yours shows,
   so it enters the sites at once (the count used is what the list shows, `shown`, not `matching`). Test in Task 2.
2. Reload or Back onto `#q=x&all=1`: the sites' view comes back as it was; onto `#q=x` alone: your songs only, no
   /api/search sent. Test in Task 2.
3. Tapping an artist's name (a header's or a line's): your songs of theirs, no sites, as typing their name does now;
   "More by…" is the one way that brings the sites for them. Test in Task 3.
4. An artist of yours with many songs (more than the old 5) in the sites' view: all drawn, in their artist's band,
   before any site row of that artist and before any other artist's band. Test in Task 4.
5. The pull while the filter panel or the sync sheet (`dialog[open]`) is open, or on a sheet's page: no sync, spinner
   gone. Test in Task 7.

---

### Task 1: A card's tiles first

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`cardFor`, ~2266: build `card.tiles(...)` right after
  `cardHead`, before `factsOf`; the `claimed` set still filled before Files reads it)
- Modify: `tests/test_library_card_place.py` (`test_a_cards_parts_come_in_the_phones_order`)
- Modify: `AGENTS.md` (the card's parts: "`cardHead` (…), the tiles, the facts, what needs you, the foot (…)"; and
  library.js's comment over `cardFor`)

- [ ] **Step 1:** Change the test's expectations: `found["parts"] == ["card-head", "tiles", "facts", "foot",
  "card-sites", "find-elsewhere", "progressions"]`; `missing["parts"]` unchanged (no tile).
- [ ] **Step 2:** Run `nix develop -c pytest -q -n 0 tests/test_library_card_place.py -k phones_order`; expect FAIL on
  the order.
- [ ] **Step 3:** Move the tiles in `cardFor`; update the comment and AGENTS.md.
- [ ] **Step 4:** Run the test file and `tests/test_library_card.py`; expect PASS.
- [ ] **Step 5:** Commit `feat(library): a card's tiles come right after its head`.

### Task 2: Typing searches your songs; the sites by asking

**Files:**
- Modify: `src/caracole/library_assets/library.js` (the input listener ~5227, `searchFor` ~3415, `drawBar` ~3816,
  `addressed` ~2863, `enterAll`, `render`)
- Modify: `src/caracole/library_assets/library.css` (`.search-sites` line, as a group tail's link style)
- Create: `tests/helpers/library_search.py`
- Create: `tests/test_library_search_yours.py`
- Modify: the browser tests that reached the sites by typing (see Step 6)

**Interfaces:**
- Produces: `searchFor(name, { sites = false } = {})` (sites: enter the sites' results for `name`); `noneOfYours(q)
  -> boolean` (no song of yours the list would show for `q`: `counted`, `SHOWS[state.show]`, the key/inst/prog
  filters, as `render`'s `shown`); the line `p.search-sites > button` drawn last in `#list` while `state.q` and
  `!state.all` and served and `typedEnough`; helper `into_sites(page, query)` (type `query` into `#q`, then click
  `.search-sites button` if `!document.body.classList.contains('searching-all')`, then wait for
  `#found[data-query=normal(query)]`).

- [ ] **Step 1: Write the failing tests** in `tests/test_library_search_yours.py` (fixtures as
  test_web_page_search.py's `live`, `browser`, `library`, `sites`):
  - `test_typing_lists_your_songs_alone_and_asks_no_search`: library Eagles–Hotel California, index has Eagles songs;
    type "eagles"; `#list` shows Hotel California, `body.searching-all` absent, `asked.queries() == []` after 2 s of
    virtual quiet (wait 2000 ms real), bar status "Your songs only · Enter searches the sites too", one
    `.search-sites button` reading `Search the sites for “eagles” ›`.
  - `test_search_the_sites_line_and_enter_enter_the_sites`: clicking it ⇒ `searching-all`, `asked.queries()[-1] ==
    "eagles"`, the address has `all=1`; Escape back; Enter in the box does the same.
  - `test_a_query_none_of_yours_match_searches_the_sites_at_once`: type "wonderwall" (none of yours) ⇒
    `searching-all` with no click. Also a query matched only by a song hidden by Status "Wanted" ⇒ enters too.
  - `test_the_address_keeps_which_view`: open `#q=eagles` ⇒ yours, no query sent; `#q=eagles&all=1` ⇒ sites' view.
- [ ] **Step 2:** Run the file; expect FAIL (typing enters the sites today).
- [ ] **Step 3: Implement.** The input listener sets `state.all` to `youtubeVideo(q) || linked(q) ||
  (searchesAsYouType(q) && noneOfYours(q))` when not already in the sites' results, and keeps `state.all` while in
  them (leaving only when `!sitesCan`, as now). `searchFor(name)` no longer enters the sites unless `sites` or
  `noneOfYours(name)`. `drawBar`'s served, matched case says "Your songs only · Enter searches the sites too"
  (already its words). `render` appends the `.search-sites` line after the groups/flat list; its click is `enterAll()`.
  `addressed`: `all=1` restores the sites' view as now.
- [ ] **Step 4:** Run the file; expect PASS.
- [ ] **Step 5:** Write `tests/helpers/library_search.py` (`into_sites`, docstring saying why it exists).
- [ ] **Step 6:** Run `nix develop -c pytest -q tests/test_web_page_search.py tests/test_web_page_search_filters.py
  tests/test_web_page_lacuerda_search.py tests/test_web_page_lacuerda.py tests/test_web_page_harptabs.py
  tests/test_web_page_youtube.py tests/test_web_page_ug_link.py tests/test_library_search_mode.py
  tests/test_library_page.py`. For each failure that typed a query with songs of yours and expected the sites'
  results, use `into_sites` (or each module's `search` helper calling it); a test whose point was "typing searches the
  sites" (`test_typing_lists_your_songs_and_the_indexes_without_enter`) is rewritten to reach them by the line and
  renamed. No assertion about the sites' content is weakened.
- [ ] **Step 7:** Run the same set; expect PASS.
- [ ] **Step 8:** Commit `feat(library): a search lists your songs alone until you ask for the sites`.

### Task 3: "More by ARTIST on the sites" under each artist of yours

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`render`'s by-artist loop ~3241: while searching, served,
  `!state.all`, each group gets a tail; `artistGroup` already takes `tail` and then doesn't fold)
- Modify: `tests/test_library_search_yours.py`

**Interfaces:**
- Consumes: `searchFor(name, { sites: true })` (Task 2).
- Produces: `div.group-tail.more-sites > button` "More by ARTIST on the sites ›" (ARTIST as `shownName`).

- [ ] **Step 1: Failing tests:**
  - `test_each_artist_of_yours_ends_with_more_by_on_the_sites`: library has Eagles (2 songs) and Radiohead (1); type
    "e" … use "hotel" matching one Eagles song: its group has the tail with the exact copy; not on the file page; not
    when sorted by title (flat list).
  - `test_more_by_searches_that_artist_on_the_sites`: click it ⇒ box holds "Eagles", `searching-all`,
    `asked.queries()[-1] == "Eagles"`, one history step (Back returns to "hotel", your songs only).
  - `test_an_artists_name_pressed_lists_your_songs_of_theirs_alone` (Review Focus 3).
- [ ] **Step 2:** Run; FAIL.
- [ ] **Step 3:** Implement: the tail button calls `searchFor(name, { sites: true })`.
- [ ] **Step 4:** Run the new file and test_library_bands.py, test_library_card_place.py; PASS.
- [ ] **Step 5:** Commit `feat(library): more by an artist of yours on the sites`.

### Task 4: Every song of yours before the sites', and the way back

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`drawGroups` ~4431: `shown = mine`, drop `MINE_SHOWN` and the
  `allMine` button; the results head gets `button.yours-only` "‹ Your songs only" calling `leaveAll(true)`)
- Modify: `tests/test_library_search_yours.py`, and any test asserting "All N of your songs"

- [ ] **Step 1: Failing test** `test_every_song_of_yours_comes_before_the_sites`: 8 songs of yours by one artist and 3
  of theirs in the index; `into_sites(browser, artist)`; `LINES` (test_web_page_search.py's query) gives that band's 8
  "yours" lines, then the 3 site lines; no "All 8 of your songs" text; `.yours-only` returns to your songs with the
  query kept.
- [ ] **Step 2:** Run; FAIL (5 shown).
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** `grep -rn "of your songs\"" tests/` and fix tests asserting the old button; run the Task 2 set; PASS.
- [ ] **Step 5:** Commit `feat(library): the sites' results list every song of yours first`.

### Task 5: Offline: no Fetch, nothing sent by itself

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`body.offline` toggled from `navigator.onLine` at start and on
  `online`/`offline`; `getIt`/`askFrom("lookup", …)` refuse while offline, saying "needs a network" on the line;
  LaCuerda's settle timer and `ytEnter`/YouTube's settle send nothing while offline; Ask LaCuerda disabled)
- Modify: `src/caracole/library_assets/rows.css` (`body.offline` Fetch buttons dimmed, `aria-disabled="true"` set by
  the script, the title "needs a network")
- Modify: `tests/test_library_search_yours.py`

- [ ] **Step 1: Failing tests** (Chromium's offline emulation through the CDP `Network.emulateNetworkConditions`, or
  overriding `navigator.onLine` and dispatching `offline`, whichever `helpers.browser.Browser` supports; the test says
  which): `test_offline_the_sites_view_still_lists_and_fetch_is_disabled`: `into_sites` works (the page's own server
  is reachable), every site line's Fetch `aria-disabled="true"` with title "needs a network", a click posts nothing
  (`queue.snapshot() == []`); `online` again ⇒ enabled.
- [ ] **Step 2:** Run; FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run; PASS.
- [ ] **Step 5:** Commit `feat(library): offline, a site's Fetch waits for a network`.

### Task 6: The corpus, the phone's tests, docs

**Files:**
- Modify: `tests/conformance/vectors/web/*.json(l)` (regenerated, never by hand)
- Modify: `AGENTS.md` ("Searching from the pages": search mode's typing rule, "More by", the line, no `MINE_SHOWN`,
  offline), `docs/search.md`

- [ ] **Step 1:** `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`; then the same
  without `CARACOLE_CORPUS`; PASS.
- [ ] **Step 2:** `nix develop ./android -c gradle -p android test`; PASS (fix Kotlin drift if a library-page vector
  test breaks, the Kotlin side following).
- [ ] **Step 3:** Docs; `nix develop -c pytest -q` (whole suite); PASS.
- [ ] **Step 4:** Commit `docs: your songs first in a search; corpus regenerated`.

### Task 7: Pull down to sync (the app)

**Files:**
- Modify: `android/app/build.gradle.kts` (`implementation("androidx.swiperefreshlayout:swiperefreshlayout:1.1.0")`)
- Modify: `android/app/src/main/res/layout/activity_main.xml` (the `WebView` inside a `SwipeRefreshLayout`
  `@+id/pull`, same size)
- Create: `android/app/src/main/kotlin/io/github/danielhp95/caracole/PullToSync.kt`
- Modify: `MainActivity.kt` (wire it; spinner from `Caracole.status`)
- Create: `android/app/src/test/kotlin/io/github/danielhp95/caracole/PullToSyncTest.kt`
- Create: `android/app/src/androidTest/kotlin/io/github/danielhp95/caracole/PullToSyncDeviceTest.kt`
- Modify: `docs/phone.md`, android/README.md (a line)

**Interfaces:**
- Produces: `object PullToSync { fun mayPull(url: String?, origin: String?, canScrollUp: Boolean): Boolean;
  const val OPEN_LAYER_JS: String }`. `mayPull` is true only for the library page (same origin as the phone's
  server, path `/` or `/index.html`, any fragment or query) not scrolled (`!canScrollUp`). `OPEN_LAYER_JS` evaluates
  to `true` when `document.querySelector('dialog[open]')` is there.
- MainActivity: `pull.setOnChildScrollUpCallback { _, _ -> !PullToSync.mayPull(web.url, origin, web.canScrollVertically(-1)) }`;
  `setOnRefreshListener`: `web.evaluateJavascript(OPEN_LAYER_JS)` → open: `isRefreshing = false`; else
  `scope.launch { Syncs.run(applicationContext, probe = false); pull.isRefreshing = false }`; and while
  `Caracole.status` is `SyncState.Running`, `isRefreshing` stays true. Colours from `@color/` the bar uses.

- [ ] **Step 1: Failing JVM test** `PullToSyncTest`: library `/` and `/#q=x&all=1` at the server's origin, not
  scrolled ⇒ true; scrolled ⇒ false; `/Eagles/Hotel%20California/sheet.html`, `/guitar?file=…`, `/share`, another
  origin, null ⇒ false.
- [ ] **Step 2:** `nix develop ./android -c gradle -p android :app:testDebugUnitTest --tests '*PullToSyncTest'`; FAIL.
- [ ] **Step 3:** Implement `PullToSync`, the layout, MainActivity.
- [ ] **Step 4:** Run it; PASS.
- [ ] **Step 5: Device test** `PullToSyncDeviceTest` (Espresso `swipeDown()` on `R.id.pull` with a computer from
  `tests.helpers.e2e_library serve`): one sync job queued (`phone.queue` snapshot holds one kind `sync`), the bar's
  status shows its outcome; with `#sheet=sync` open, a pull queues none. Run via
  `android/scripts/device-test.sh --app PullToSyncDeviceTest=DIR`; PASS; then `android/scripts/stop-all.sh`.
- [ ] **Step 6:** Docs; commit `feat(android): pull down on the library to sync`.
