# Where "14 wanted" lives: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The count of wanted songs leaves the library page's header for a line at the list's foot ("**145** songs ·
14 wanted · 11 need review · 3 ignored") and the Journal tab's first line ("14 wanted · 11 need review"), each count a
link that sets the Filter's Status.

**Architecture:** library_assets alone, which caracole serve and the phone's app serve byte for byte. library.js's
`summarize` draws the foot line and exposes the two links to requests.js through `window.caracoleLibrary`; a link
takes the Filter panel's own path (`chooseShow`, factored out of the Status buttons' click handler); tabs.js's `show`
says when it took a step back, so a link pressed in the Journal applies its Status after Back lands. The corpus's
page vector is regenerated in each commit.

**Tech Stack:** plain JS and CSS in `src/caracole/library_assets/`; pytest browser tests (`helpers.browser`,
Chromium); the conformance corpus; Gradle `:server:test`.

**Spec:** `docs/superpowers/specs/2026-12-10-wanted-count-design.md` (the authority). The owner's pictures:
`/home/dani/Projects/caracole/.superpowers/design/wanted/mocks/b-phone.png`, `b-desk.png` (the foot line);
`c-phone.png` (the Journal's line where it sits; its words are replaced by the spec's two links, no "Show them").

## Global Constraints

- Work only in `/home/dani/Projects/caracole/.claude/worktrees/wanted-count`, branch `feat/wanted-count`; never push,
  never merge; check `git merge-base HEAD main` is on local main's history first.
- Every heavy job under the lane's lock: `flock -w 3000 /run/user/1000/caracole-heavy.lock nice -n 19 <command>`
  (Gradle, the corpus regeneration, the gates, any pytest of more than three files or with workers). One to three
  named test files need no lock. Never `android/scripts/stop-all.sh`, never `gradle --stop`, no emulator.
- Tests through `nix develop -c pytest …` from the worktree root; Gradle through `nix develop ./android -c gradle -p
  android …`. Never a live request in a test.
- Elements by `createElement` and `textContent`, never `innerHTML`; real links (`<a href>`), 44 px tall to a finger.
- Exact words: "N songs" / "1 song" (the number in `<b>`), "N wanted", "1 needs review" / "N need review",
  "N ignored", joined by " · "; a count of zero left out; "N ignored" plain text; no line for a library with no song.
  The Journal's line: the two links alone, "N wanted · N need review"; no line when both are zero.
- The Filter panel's Status row stays as it is; the "Wanted" and "Needs review" tags on a song's line are untouched.
- `PAGES_VERSION` stays (the library page is no sheet page).
- The corpus is never edited by hand: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py
  tests/test_corpus_helpers.py tests/test_scenario_helper.py`, under the lock, in the same commit as the asset change.
- `src/caracole/library_assets/AGENTS.md` and `docs/usage.md` kept in step in the same commit.
- Conventional commits scoped by area (`feat(library): …`); no Claude/AI attribution of any kind.

## Review Focus

1. A link pressed in the Journal: tabs.js takes the step out of the library back (`history.back()`), and library.js's
   `popstate` handler then restores the Status the library's entry had. The Status chosen must survive that Back
   (Task 2's test waits for the step back to land before it reads the Status).
2. A link pressed while a query is in the box or another Status is on: the query stays, the Status is replaced, the
   tag above the list says Wanted, as a press in the Filter panel does (Task 1's test from `#q=muse` and `#show=found`).
3. A keyboard: a link reached with Tab and pressed with Enter does what a click does, and the focus lands on the list's
   first line, not on nothing (Task 1).
4. While the sites' results take the list's place (`body.searching-all`) the foot line goes with the list (Task 1).
5. A count that changes while the Journal shows (a song removed, a review settled): the Journal's line follows the foot
   (Task 2's test removes a song on the Library tab, then reads the Journal).

---

## Decisions this plan makes (the spec left them open)

- **Where the numbers come from.** Library-wide, the songs the page has plus those that arrived since it loaded
  (`songs.concat(arrived)`), less the removed (`counted`), as `summarize` counts today; wanted by `SHOWS.wanted`,
  review by `SHOWS.review` (the Filter panel's own predicates); ignored by `status === "ignored"`; songs by their
  number (ignored ones included, as the box's placeholder counts them). They equal the panel's Status numbers when no
  query, Key or Matches narrows the panel, and unlike the panel's they do not shrink with a query.
- **Who builds what.** `summarize` (library.js) builds the foot line every time it runs, which is already every change
  the page hears (load, a song's card again, a song added, removed, its review settled); it ends by dispatching
  `document` event `"caracole:counts"`. The two links are built by one function, `statusLinks()`, used by the foot
  and, through `window.caracoleLibrary.statusLinks`, by requests.js.
- **A link's press** (`showStatus(show)`): when the Library tab isn't shown, `window.caracoleTabs.show("library")`; if
  that took a step back (Task 2's `show` returns `true`), the rest waits for the next `popstate` (`{ once: true }`,
  registered after library.js's own handler, so it runs after it); then `chooseShow(show)`, `window.scrollTo(0, 0)`,
  `focusList()` (as `setLens` does). `preventDefault` on the click, so tabs.js's document handler leaves it.
- **The links' address** is `#show=wanted` / `#show=review`: opened in a new tab it opens the library with that Status
  (library.js `addressed` reads `show`).
- **Accessible name**: the link's words ("14 wanted", "11 need review"); `title` "Show the wanted songs" / "Show the
  songs that need review". The line itself is a plain `<p>` (no live region: the in-box count already speaks).
- **Placement**: the foot line is the last child of `.lib-main` (after the `<noscript>`), so it belongs to the
  Library tab and sits right above `footer.footer`; the footer's 40 px top margin drops to 0 while the line shows.
- **The file page** (no server) shows the foot line and its links work the same; it has no Journal tab, so no
  Journal line.
- **The masthead's grid** keeps its columns; the `sum` area becomes `.` on a laptop and the phone's second row goes.

## File map

| File | Change |
|---|---|
| `src/caracole/library_assets/body.html` | `#summary` removed; `<p class="lib-foot" id="lib-foot" hidden></p>` after `<noscript>` in `.lib-main` |
| `src/caracole/library_assets/library.js` | `summarize` draws the foot; `statusLinks`, `chooseShow`, `showStatus`; `"caracole:counts"`; `caracoleLibrary.statusLinks` |
| `src/caracole/library_assets/tabs.js` | `show` returns whether it took a step back (Task 2) |
| `src/caracole/library_assets/requests.js` | `p.reqs-counts`, first in the panel (Task 2) |
| `src/caracole/library_assets/library.css`, `filter.css`, `sync.css`, `requests.css` | `.summary`/`.stat`/`sum` gone; `.lib-foot`, `.status-link`, `.reqs-counts` |
| `tests/test_library_wanted_count.py` | new: the foot (Task 1), the Journal's line (Task 2) |
| `tests/test_web_page.py`, `tests/test_library_remove.py`, `tests/test_library_page.py` | every `#summary .stat` read rewritten |
| `tests/conformance/vectors/web/library_page.json` | regenerated, never by hand |
| `src/caracole/library_assets/AGENTS.md`, `docs/usage.md` | kept in step |

---

### Task 1: The foot line, and the header's pill gone

**Files:**
- Modify: `src/caracole/library_assets/body.html:17` (`#summary`), `:110-113` (`.lib-main`'s end)
- Modify: `src/caracole/library_assets/library.js` (`summarize` near 3354; the Status buttons' handler near 4215)
- Modify: `src/caracole/library_assets/library.css` (lines 9-15, 22, 44-45, 60, 63, 76-78, 210), `filter.css:121`,
  `sync.css:189-191`
- Create: `tests/test_library_wanted_count.py`
- Modify: `tests/test_web_page.py` (COUNTS near 1036; 1132, 1170/1187, 1249/1265, 1295, 1410),
  `tests/test_library_remove.py` (188, 358-362), `tests/test_library_page.py` (ONE_BAR near 3958, 3985)
- Regenerate: `tests/conformance/vectors/web/library_page.json`
- Modify: `src/caracole/library_assets/AGENTS.md` ("The page's last line" bullet), `docs/usage.md` (the list of songs)

**Interfaces:**
- Produces (library.js, inside its IIFE):
  - `chooseShow(show: string): void`: the Status buttons' click body (`state.show = show`, On device's `leaveAll`
    branch, `render()`, `save()`); the panel's buttons call it.
  - `statusLinks(): Node[]`: fresh nodes, `a.status-link` for wanted then review (each `href="#show=…"`,
    `data-status="wanted|review"`, `title` as decided, a click listener that `preventDefault`s and calls
    `showStatus`), joined by a `" · "` text node; `[]` when both are zero.
  - `showStatus(show: "wanted" | "review"): void`, as decided above (Task 1's version: no tab handling yet; Task 2
    adds it).
  - `summarize()` fills `#lib-foot` and ends with `document.dispatchEvent(new CustomEvent("caracole:counts"))`.
- Markup of a foot with everything: `<p class="lib-foot" id="lib-foot"><b>145</b> songs · <a class="status-link"
  href="#show=wanted" data-status="wanted" title="Show the wanted songs">14 wanted</a> · <a class="status-link"
  href="#show=review" data-status="review" title="Show the songs that need review">11 need review</a> · 3 ignored</p>`.

- [ ] **Step 1: Write the failing tests** in `tests/test_library_wanted_count.py` (`pytestmark = CHROMIUM_MARKS`; a
  `counted` fixture writing the file page with `build_library_page(conn, cfg, overrides, NOW)`: Radiohead – Creep
  found; Oasis – Wonderwall and Muse – Hysteria wanted; Soda Stereo – De Música Ligera found with `review=True`;
  Nirvana – Lithium found and ignored through `Overrides(ignore=…)`; a `laptop` fixture, `Browser` 1280×900, as
  test_library_on_device.py has them). `FOOT = "document.getElementById('lib-foot')"`,
  `LINKS = "[...document.querySelectorAll('#lib-foot a.status-link')].map((a) => [a.textContent, a.getAttribute('href')])"`.

```python
def test_the_foot_counts_the_songs_and_the_header_has_no_count(counted, laptop):
    laptop.open(counted.as_uri())
    assert laptop.js("document.getElementById('summary')") is None
    assert laptop.js(f"{FOOT}.textContent") == "5 songs · 2 wanted · 1 needs review · 1 ignored"
    assert laptop.js(f"{FOOT}.querySelector('b').textContent") == "5"
    assert laptop.js(LINKS) == [["2 wanted", "#show=wanted"], ["1 needs review", "#show=review"]]
    # right above "Updated by caracole …", in the Library tab's panel
    assert laptop.js(f"{FOOT}.getBoundingClientRect().bottom <= "
                     "document.getElementById('updated').getBoundingClientRect().top")
    assert laptop.js(f"document.getElementById('library-view').contains({FOOT})")
    laptop.js("document.body.classList.add('searching-all')")  # the sites' results take the list's place
    assert laptop.js(f"getComputedStyle({FOOT}).display") == "none"


@pytest.mark.parametrize(("songs", "said"), [
    (["wanted"], "1 song · 1 wanted"),
    (["review", "review"], "2 songs · 2 need review"),
    (["found"], "1 song"),
    ([], None),  # no line
])
def test_the_words_for_one_and_for_many(conn, cfg, tmp_path, songs, said):
    # each "review" a found song with review=True; the page dumped with helpers.browser.dump_dom
    ...
    assert (None if foot_hidden else foot_text) == said


def test_a_link_sets_the_status_as_the_filter_panel_does_and_brings_the_list_to_the_top(counted, laptop):
    laptop.open(counted.as_uri())
    laptop.js("window.scrollTo(0, document.body.scrollHeight)")
    laptop.click("#lib-foot a[data-status=wanted]")
    assert laptop.js("document.querySelector('#filter-panel [data-show=wanted]').getAttribute('aria-checked')") == "true"
    assert laptop.js("location.hash") == "#show=wanted"
    assert laptop.js(TITLES) == ["Hysteria", "Wonderwall"]
    assert laptop.js("window.scrollY") == 0
    assert laptop.js("document.getElementById('list').contains(document.activeElement)")
    assert laptop.js(f"{FOOT}.textContent") == "5 songs · 2 wanted · 1 needs review · 1 ignored"  # library-wide
    laptop.click("#lib-foot a[data-status=review]")
    assert laptop.js(TITLES) == ["De Música Ligera"] and laptop.js("location.hash") == "#show=review"


def test_a_link_keeps_the_query_and_replaces_the_status_by_click_or_enter(counted, laptop):
    laptop.open(counted.as_uri() + "#q=muse&show=found")
    laptop.js("document.querySelector('#lib-foot a[data-status=wanted]').focus()")
    laptop.press("Enter")
    assert laptop.wait("location.hash === '#q=muse&show=wanted'")
    assert laptop.js(TITLES) == ["Hysteria"]
    assert "Wanted" in laptop.js(TAGS) and "Found" not in laptop.js(TAGS)
    assert laptop.js("document.getElementById('list').contains(document.activeElement)")


def test_on_a_phone_the_header_is_one_row_and_each_link_a_thumbs_target(counted, tmp_path):
    # Browser 390x844 mobile=True
    # every child of .masthead.lib ends within the tab row: max(child.bottom) - tabs.bottom <= 1
    # each a.status-link's height >= 44; document.scrollingElement.scrollWidth <= 390
    ...
```

  (`TITLES`, `TAGS` as test_library_on_device.py defines them; `Browser.press("Enter")`, `click`, `wait` and `js` are
  helpers/browser.py's.)

- [ ] **Step 2: Rewrite the tests that read `#summary .stat`** to read the foot's links:
  - test_web_page.py `COUNTS`: `summary: …"#summary .stat"…` becomes
    `foot: Array.from(document.querySelectorAll("#lib-foot a.status-link")).map((a) => a.textContent)`; its comment
    says "the foot line" for "the masthead". Each `counts["summary"]`/`"summary": [...]` becomes `"foot"` with the same
    values (`["12 wanted"]`, `["1 wanted"]`); the two inline probes (near 1170, 1249) likewise; the `stats` probe near
    1410 becomes `document.getElementById('lib-foot').textContent` (its `after == before` stays).
  - test_library_remove.py: `before["foot"] == ["36 wanted"] and counts["foot"] == ["35 wanted"]`; `page.js(COUNTS)["foot"]
    == ["1 wanted"]`.
  - test_library_page.py `ONE_BAR`: `stats` becomes `foot: document.getElementById("lib-foot").textContent, summary:
    document.getElementById("summary") === null`; the test asserts `bar["foot"] == "3 songs · 1 wanted" and
    bar["summary"]`, and its comment no longer says the header's numbers say what needs attention.

- [ ] **Step 3: Run them to see them fail**

  Run: `nix develop -c pytest -q tests/test_library_wanted_count.py`
  Expected: FAIL (`#lib-foot` is null; `#summary` exists).

- [ ] **Step 4: Implement**
  - body.html: delete line 17's `<ul class="summary" …>`; add the `<p class="lib-foot" id="lib-foot" hidden></p>`.
  - library.js: `chooseShow` (the Status buttons call it), `statusLinks`, `showStatus`, and `summarize` filling
    `#lib-foot` (`hidden` when the library has no song) in place of `#summary`, then `"caracole:counts"`; its comment
    says what the line is and that its numbers are the panel's predicates, library-wide.
  - library.css: delete `.summary` (line 10), `.masthead.lib .summary` (44-45), `.stat` and `.stat b` (76-78); the
    masthead's areas: `"app name tabs ."` (laptop), the phone's `"app name tabs"` one row, with app-tools `"app name
    tabs tools ."` and the phone's `"app name tabs tools"`; the comment above the grid no longer names the numbers.
    Add: `.lib-foot { margin: 40px 0 0; color: var(--muted); font-size: .95rem; font-variant-numeric: tabular-nums; }`,
    `.lib-foot b { color: var(--text); font-weight: 650; }`, `.status-link { display: inline-flex; align-items: center;
    min-height: 44px; color: var(--accent); font-weight: 650; text-decoration: none; }` with `:hover` underlined and
    `:focus-visible` outlined in `var(--focus)`, `#library-view:has(.lib-foot:not([hidden])) ~ .footer { margin-top: 0; }`,
    and `.searching-all .lib-foot` joins line 210's `display: none` rule.
  - filter.css: delete line 121. sync.css (under 380 px): `"app ." "tabs tabs"` and `"app ." "name tabs"`; its
    comment no longer names the summary.

- [ ] **Step 5: Run the new and the rewritten tests**

  Run (one file each, no lock): `nix develop -c pytest -q tests/test_library_wanted_count.py`,
  `nix develop -c pytest -q tests/test_library_page.py -k one_bar`,
  `nix develop -c pytest -q tests/test_web_page.py tests/test_library_remove.py`
  Expected: all pass.

- [ ] **Step 6: Docs in step**
  - library_assets/AGENTS.md: a bullet before "The page's last line": **The list's foot** (`#lib-foot`, library.js
    `summarize`, `statusLinks`, `showStatus`): the words, the zero rules, where the numbers come from (library-wide,
    `SHOWS.wanted`/`SHOWS.review`), a link's press (`chooseShow`, the panel's path; top of the list; focus), 44 px,
    hidden under `searching-all`, no header count since 2026-12-10 (test_library_wanted_count.py).
  - docs/usage.md, "#### The list of songs": a paragraph: at the list's foot a line counts your songs, "145 songs ·
    14 wanted · 11 need review · 3 ignored"; press "14 wanted" or "11 need review" to filter the list by that Status,
    as the Filter panel does; a count of zero is left out.

- [ ] **Step 7: Regenerate the corpus** (under the lock, long timeout):

  Run: `flock -w 3000 /run/user/1000/caracole-heavy.lock nice -n 19 env CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`
  Expected: passes; `git status --short tests/conformance` lists `tests/conformance/vectors/web/library_page.json`
  alone. Anything else changed: stop and report.

- [ ] **Step 8: The phone's server tests** (under the lock):

  Run: `flock -w 3000 /run/user/1000/caracole-heavy.lock nice -n 19 nix develop ./android -c gradle -p android :server:test`
  Expected: BUILD SUCCESSFUL. A failure is conformance drift: stop and report.

- [ ] **Step 9: Commit**

```bash
git add src/caracole/library_assets/{body.html,library.js,library.css,filter.css,sync.css,AGENTS.md} docs/usage.md \
  tests/test_library_wanted_count.py tests/test_web_page.py tests/test_library_remove.py tests/test_library_page.py \
  tests/conformance/vectors/web/library_page.json
git commit -m "feat(library): the wanted count leaves the header for a line at the list's foot, its counts links to the Status"
```

### Task 2: The Journal's first line

**Files:**
- Modify: `src/caracole/library_assets/tabs.js` (`show`, near 116-136; its header comment), `requests.js` (near
  110-120), `requests.css`, `library.js` (`showStatus`; `window.caracoleLibrary` near 6389)
- Modify: `tests/test_library_wanted_count.py`
- Regenerate: `tests/conformance/vectors/web/library_page.json`
- Modify: `src/caracole/library_assets/AGENTS.md` ("The Journal's files for debugging" bullet), `docs/usage.md` (the
  Journal, near "Export for debugging")

**Interfaces:**
- Consumes: Task 1's `statusLinks(): Node[]`, `showStatus(show)`, the `"caracole:counts"` event.
- Produces:
  - `window.caracoleTabs.show(name, options): boolean`: `true` when it took the step out of the library back
    (`history.back()` on its way: a `popstate` will follow), else `false`.
  - `window.caracoleLibrary.statusLinks(): Node[]`.
  - Markup: `<p class="reqs-counts"><a class="status-link" …>2 wanted</a> · <a class="status-link" …>1 needs
    review</a></p>`, the first child of `#requests`, before `.reqs-export`; `hidden` when `statusLinks()` is `[]`.

- [ ] **Step 1: Write the failing tests** in `tests/test_library_wanted_count.py`, served (`serve`, `FakeCaracole`,
  `QUICK`, `press_remove` from test_web_page; `cards` from helpers), a `Browser` 390×844 `mobile=True`; songs: Radiohead
  – Creep found with `review=True`; Oasis – Wonderwall and Muse – Hysteria wanted.

```python
def test_the_journals_first_line_is_the_foots_two_links(serve, cfg, conn, tmp_path):
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url + "#tab=requests")
        line = "document.querySelector('#requests .reqs-counts')"
        assert page.wait(f"{line} !== null && !{line}.hidden")
        assert page.js(f"{line} === document.getElementById('requests').firstElementChild")
        assert page.js(f"{line}.nextElementSibling.classList.contains('reqs-export')")
        assert page.js(f"{line}.textContent") == "2 wanted · 1 needs review"
        assert all(h >= 44 for h in page.js(f"[...{line}.querySelectorAll('a')].map((a) => a.getBoundingClientRect().height)"))
        page.click("#requests .reqs-counts a[data-status=review]")
        # the step out of the library taken back, and the Status kept after Back lands
        assert page.wait("window.caracoleTabs.current() === 'library' && !(history.state && history.state.tab) "
                         "&& location.hash === '#show=review'")
        assert page.js("document.querySelector('#filter-panel [data-show=review]').getAttribute('aria-checked')") == "true"
        assert page.js(TITLES) == ["Creep"] and page.js("document.getElementById('requests').hidden") is True


def test_the_journals_line_follows_a_change_and_goes_when_nothing_is_wanted(serve, cfg, conn, tmp_path):
    # Hysteria removed on the Library tab (press_remove, wait for 'Removed'), then #tab=requests shown by its tab:
    # the line says "1 wanted · 1 needs review". A second page with one found song alone: .reqs-counts is hidden.
    ...
```

- [ ] **Step 2: Run them to see them fail**

  Run: `nix develop -c pytest -q tests/test_library_wanted_count.py -k journal`
  Expected: FAIL (`.reqs-counts` is null).

- [ ] **Step 3: Implement**
  - tabs.js: `show` returns `stepBack` (a boolean); the header comment says so.
  - library.js: `showStatus` as decided (the tab, the `popstate` wait when `show` returns `true`, then the Task 1
    body); `statusLinks` added to `window.caracoleLibrary`.
  - requests.js: `const counts = el("p", "reqs-counts")`, drawn by `drawCounts()` (`counts.replaceChildren(...)` of
    `lib.statusLinks()`, `hidden` when empty; nothing when `lib` or `lib.statusLinks` is missing), put first:
    `panel.append(counts, exportBox(...), status, empty, groupsBox)`; drawn once at start and on `document`'s
    `"caracole:counts"`. Its header comment names the line.
  - requests.css: `.reqs-counts { margin: 0 0 4px; color: var(--muted); }`.

- [ ] **Step 4: Run the tests**

  Run: `nix develop -c pytest -q tests/test_library_wanted_count.py`, then `nix develop -c pytest -q
  tests/test_requests_tab.py -k "export or journal"` and `nix develop -c pytest -q tests/test_library_tabs.py`
  Expected: all pass.

- [ ] **Step 5: Docs in step**
  - library_assets/AGENTS.md, the Journal's bullet: its first line (`.reqs-counts`, requests.js `drawCounts`), the
    foot's two links (`caracoleLibrary.statusLinks`), redrawn on `"caracole:counts"`; a press opens the Library tab
    with that Status after tabs.js's step back lands (`caracoleTabs.show` returns `true`).
  - docs/usage.md, before "**Export for debugging**": "The tab's first line counts the songs wanted and those that
    need review, "14 wanted · 11 need review"; each opens the Library with that Status. It goes when both are zero."

- [ ] **Step 6: Regenerate the corpus** (Task 1 Step 7's command, under the lock). Expected: only
  `tests/conformance/vectors/web/library_page.json` changed.

- [ ] **Step 7: The phone's server tests** (Task 1 Step 8's command, under the lock). Expected: BUILD SUCCESSFUL.

- [ ] **Step 8: Commit**

```bash
git add src/caracole/library_assets/{tabs.js,requests.js,requests.css,library.js,AGENTS.md} docs/usage.md \
  tests/test_library_wanted_count.py tests/conformance/vectors/web/library_page.json
git commit -m "feat(library): the Journal's first line, the wanted and review counts, each opening the Library with that Status"
```

### Last step: the targeted checks

- [ ] `python3 -m tests.helpers.gates --list` (no lock: it names and stops). Expected for these paths: `pytest`,
  `gradle`, `e2e` (tests/conformance/), `flake` (src/).
- [ ] By the owner's rule for small lanes (targeted tests; the full gates run at a release), run on the final tree:
  the new file and every rewritten one (`tests/test_library_wanted_count.py`, `tests/test_web_page.py`,
  `tests/test_library_remove.py`, `tests/test_library_page.py` under the lock since that is more than three files:
  `flock -w 3000 /run/user/1000/caracole-heavy.lock nice -n 19 nix develop -c pytest -q tests/test_library_wanted_count.py tests/test_web_page.py tests/test_library_remove.py tests/test_library_page.py tests/test_requests_tab.py tests/test_library_tabs.py tests/test_library_dates.py tests/test_library_filter.py`),
  the corpus check (`flock … nix develop -c pytest -q -n 0 tests/test_conformance_library_page.py`), and Task 2's
  `:server:test` run stands for Gradle (no asset changed after it).
- [ ] Say in the report what was not run: the whole suite, the `gradle` gate's other modules, `e2e` and `flake`.
- [ ] `ruff check --select E4,E7,E9,F src tests` clean.
