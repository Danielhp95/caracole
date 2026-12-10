# The Guitar Pro page's bar: the tempo's words, text size and theme — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan
> task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Execution is decided: a fresh subagent per task, on
> Opus 5.5 at medium effort, then a reviewer, in the worktree `.claude/worktrees/gp-bar` (branch
> `feat/guitar-pro-bar`).

**Goal:** The Guitar Pro page's Tempo says "Tempo" and "96 bpm · 100%" (the bpm following the cursor), and More opens
Settings in the chord sheet's form: the tab's size (75–200 %) and the theme (Auto, Light, Dark), kept in the page's
address and carried between a song's sheet and its tab.

**Architecture:** Everything lives in the page's own files (web/guitar_page.py's markup, guitar.js, guitar.css) plus
one tiny head script inlined by guitar_page.py (`THEME_HEAD`) that sets `html[data-theme]` from `#theme=` before the
body is drawn. More stays the `<details id="gp-more">` it is; its content becomes a Settings panel. The choices live in
the address's hash (the sandbox has no storage), written with `history.replaceState`. The sheet viewer's links to
`/guitar?file=…` carry `caracoleScreen.carry`'s hash. The phone's `GuitarPage.kt` follows the markup and policy to the
byte in the same task as each Python change.

**Tech Stack:** Python 3.14 (html strings), plain browser JS, CSS, alphaTab 1.8.4 (the bundle at
`$CARACOLE_ALPHATAB_DIR/alphaTab.min.js` inside `nix develop`), pytest + Chromium (helpers.browser), Kotlin (`:server`).

**Spec:** `docs/superpowers/specs/2026-12-10-guitar-pro-bar-design.md` (read it whole; this plan argues from it).

**The look to copy:** `/home/dani/Projects/caracole/.superpowers/design/gp-bar/mock.py` (its `CSS`, `WORD`,
`BPM_FIRST`, `STACK`, `TEXT_LINE`, `SHEET(show=False)`) and the pictures in
`/home/dani/Projects/caracole/.superpowers/design/gp-bar/mocks/`: `t-c-phone.png`, `t-c-desk.png` (tempo),
`s-c-phone.png` (Settings on a phone), `s-b-desk.png` (the laptop's panel: copy it **without** its Show section),
`s-a-light-phone.png` (the score at 125 % in Light). Read them; they are outside the worktree, read-only.

## Global Constraints

- Test first; never a live request in a test. Tests run from the worktree root through `nix develop -c pytest …`.
  Browser tests are `slow` already (the module's `CHROMIUM_MARKS`); a new browser test goes in
  tests/test_web_guitar_browser.py and gets the same marks.
- A small change: targeted tests only — tests/test_web_guitar.py, tests/test_web_guitar_browser.py,
  tests/test_conformance_guitar.py, tests/test_web_textab.py, and in Task 3 tests/test_viewer_versions.py and
  tests/test_viewer_panels.py; Gradle `:server:test`. No full gates. Shared laptop: one heavy job at a time, Gradle
  under `nice -n 19`, and `android/scripts/stop-all.sh --gradle` after it.
- The Guitar Pro page invariant (AGENTS.md): served in a sandbox, its policy by hashes; scripts build elements with
  `createElement`/`textContent`, never `innerHTML`; no storage. The policy changes only by the page's own scripts' and
  stylesheet's hashes (and the one new head script's). Nothing new is loaded.
- `GuitarPage.kt` follows `guitar_page.py` to the byte. The corpus is regenerated in the same commit as the Python
  change: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`;
  then `nice -n 19 nix develop ./android -c gradle -p android :server:test` passes in the same task. Never edit a
  corpus file by hand. No JDK/ICU text API in `:server` (none is needed: only string constants change).
- `PAGES_VERSION` does not change. The Guitar Pro page isn't written into the library; the viewer's links gaining a
  `#theme=` (Task 3) is "a change of bytes alone": the sheet's reader sees no new control, layout or words
  (the plan's call, agreeing with the caller's reading).
- docs/usage.md and src/caracole/web/AGENTS.md change in the same commit as the behaviour they describe (the module
  docstrings of guitar_page.py and guitar.js too).
- Conventional commits, `feat(web): …` (Task 3: `feat(viewer): …`); no AI attribution of any kind.
- The spec's words exactly: "Tempo"; "96 bpm · 100%" (a middle dot with a space each side); its value for a screen
  reader "96 bpm, 100%"; "Settings"; "Text"; "A−" (U+2212) and "A+"; "Auto", "Light", "Dark"; "File"; "Download" (a
  text tab's "Text"); "Back to the start"; sizes 75, 100, 125, 150, 175, 200 %; the address `#theme=light` /
  `#theme=dark` (none for Auto), `#size=125` (none at 100); the panel 400 px wide from 1200 px.

## Review Focus

1. **An address it doesn't know** (`#theme=blue&size=130&awake=15`, `#size=abc`, a hash `%`-garbled): ignored — Auto
   and 100 %, no error — and the next write keeps what it doesn't own (`awake=15`) and drops the bad `theme`/`size`.
   Test in Task 2.
2. **A+ pressed three times in a row before a redraw ends**: the score ends drawn at the last size (175 %), the output
   says "175%", nothing stuck at an intermediate scale. Test in Task 2.
3. **A theme chosen, then the system's scheme flips** (Light chosen, the OS goes dark): the page and the score stay
   light (the redraw on `prefers-color-scheme` reads the tokens, which `html[data-theme]` holds). Test in Task 2.
4. **A phone at 200 %**: alphaTab's Page layout wraps the bars to the width; the page never scrolls sideways
   (`scrollWidth <= 390`), and the bar's height is unchanged. Test in Task 2.
5. **The slider moved while the cursor is in a bar of another tempo**: the bpm is that bar's tempo times the new %,
   rounded (60 × 55 % = "33 bpm · 55%"), not the file's first tempo. Test in Task 1.

---

### Task 1: The tempo's words and its bpm

**Files:**
- Modify: `src/caracole/web/textab.js` (`tempoOf`, `convert`'s result)
- Modify: `src/caracole/web/guitar_page.py` (`_FOOT_HEAD`'s tempo panel; the module docstring)
- Modify: `src/caracole/web/guitar.js` (the tempo handler, a `sayTempo`, the position listener; its header comment)
- Modify: `src/caracole/web/guitar.css` (the word and the output; the stacked panel under 1200 px)
- Modify: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt` (`FOOT_HEAD`)
- Modify: `docs/usage.md` (the Guitar Pro page's paragraph, near "**Tempo** (the slider, 50 to 125 %)"),
  `src/caracole/web/AGENTS.md` (the guitar_routes.py bullet: `#tempo-open`…)
- Test: `tests/test_web_textab.py`, `tests/test_web_guitar.py`, `tests/test_web_guitar_browser.py`; corpus
  `tests/conformance/vectors/web/guitar.jsonl` regenerated

**Interfaces:**
- Consumes: nothing new.
- Produces: `window.caracoleTextab.convert(text, title)` returns, besides `tex`, `beats`, `blocks`, `timed`,
  `skipped`, a `tempo` member: the tempo the tab states (30–300) or `null` where it states none (the converter then
  writes its own 90). Markup ids `#tempo-w` (the word), `#tempo-bpm`, `#tempo-pct` (inside `output#tempo-now`).

**The tempo panel's markup** (exact; the phone copies it byte for byte), replacing today's `#tempo-panel` line pair:

```html
<div class="gp-panel" id="tempo-panel"><label class="tempo" for="tempo"><span class="gp-tempo-w" id="tempo-w">Tempo</span><input type="range" id="tempo" min="50" max="125" step="5" value="100" title="Tempo" aria-labelledby="tempo-w">
<output id="tempo-now" for="tempo"><span id="tempo-bpm"></span><span id="tempo-pct">100%</span></output></label></div>
```

(`aria-labelledby` keeps the slider's name "Tempo" now that the label also holds the bpm.) `#tempo-open` and
`#tempo-val` ("100%" over Tempo) don't change.

**alphaTab 1.8.4, as found in the bundle** (`alphaTab.min.js`; grep the names):
- `api.playerPositionChanged.on((e) => …)`: `e.currentTick` (tick shift already taken off). It fires while playing and
  also at a seek: `set tickPosition` builds the event on the main side and triggers it before posting to the worker,
  so a click on the score, Back to the start (`api.stop()`) and `api.tickPosition = n` all fire it. Its
  `e.originalTempo` is **not** used: at a seek it is the last position's, stale.
- `api.tickCache` (a `MidiTickLookup`, there once the MIDI is made): `.masterBars`, an array in playback order of
  `MasterBarTickLookup`s, each with `start`, `end` (ticks), `masterBar`, and `tempoChanges`, a non-empty array of
  `{tick, tempo}` (the bar's entering tempo first when its first automation isn't at its start), and a getter
  `tempo` (= `tempoChanges[0].tempo`).
- `score.tempo`: `masterBars[0].tempoAutomations[0].value`, else 120 — "the file's first tempo".

- [ ] **Step 1: Write the failing tests**

In tests/test_web_textab.py, extend `test_a_tempo_line_before_the_first_block_is_the_tempo`'s parametrize with whether
the tab states it, and assert:

```python
    assert out["tempo"] == (tempo if stated else None)   # ("BPM- 127", 127, True) … ("bpm 29", 90, False)
```

In tests/test_web_guitar.py, `test_the_foot_is_the_sheets_bar_five_tools_in_order` gains:

```python
    assert '<span class="gp-tempo-w" id="tempo-w">Tempo</span>' in foot
    assert 'aria-labelledby="tempo-w"' in foot
    assert '<output id="tempo-now" for="tempo"><span id="tempo-bpm"></span><span id="tempo-pct">100%</span></output>' in foot
```

In tests/test_web_guitar_browser.py (the synthetic file is `\tempo 96`), a module constant `TEMPOS`, alphaTex of one
guitar track, four bars, `\tempo 120` in the head and a bar-level `\tempo 60` opening bar 3, and:

```python
def test_tempo_says_its_word_and_the_bpm_beside_the_slider(served, tmp_path):
    # phone: open #tempo-open; desk (1280x800): in the bar
    assert page.js("document.getElementById('tempo-now').textContent") == "96 bpm · 100%"
    assert page.js("getComputedStyle(document.getElementById('tempo-w')).display") != "none"
    assert accessible_names(page, "#tempo") == ["Tempo"]
    assert page.js("document.getElementById('tempo').getAttribute('aria-valuetext')") == "96 bpm, 100%"
    # slider to 75 (input event):
    assert page.js("document.getElementById('tempo-now').textContent") == "72 bpm · 75%"
    assert page.js("document.getElementById('tempo-val').textContent") == "75%"
    # the % muted, the bpm in the text's colour:
    assert page.js("getComputedStyle(document.getElementById('tempo-pct')).color") == <the --muted token's rgb>
    assert page.js("getComputedStyle(document.getElementById('tempo-bpm')).color") == <the --text token's rgb>
    # phone: "Tempo" and the words on one line, the slider below at the panel's full width
    assert word_top == words_top and slider_top > words_bottom
    # desk: the bar's height unchanged (63 px with its line) and the words on one line
    assert page.js("document.getElementById('gp-foot').getBoundingClientRect().height") == pytest.approx(63, abs=1)

def test_the_bpm_follows_the_bar_the_cursor_is_in(cfg, conn, tmp_path):   # served_from_tex(TEMPOS)
    assert page.js("window.caracoleGuitar.score.masterBars[2].tempoAutomations[0].value") == 60  # the fixture's own
    assert page.js("document.getElementById('tempo-now').textContent") == "120 bpm · 100%"   # nothing played yet
    page.js("window.caracoleGuitar.tickPosition = window.caracoleGuitar.tickCache.masterBars[2].start")
    assert page.wait("document.getElementById('tempo-now').textContent === '60 bpm · 100%'", 15)
    # slider to 55 (Review Focus 5)
    assert page.js("document.getElementById('tempo-now').textContent") == "33 bpm · 55%"
    page.click("#gp-more > summary"); page.click("#stop")   # Back to the start
    assert page.wait("document.getElementById('tempo-now').textContent === '66 bpm · 55%'", 15)

@pytest.mark.parametrize("head, said", [("BPM- 127\n", "127 bpm · 100%"), ("", "100%")])
def test_a_text_tab_says_its_bpm_only_where_it_states_one(cfg, conn, tmp_path, head, said):  # serving_text
    assert page.js("document.getElementById('tempo-now').textContent") == said
    # with none: aria-valuetext "100%", #tempo-bpm empty and not displayed
```

Update the existing `test_tempo_opens_its_slider_over_the_bar_and_says_its_value`: its `'75%'` on `#tempo-now`
becomes `'72 bpm · 75%'` (line ~404 reads `tempo-now`; `tempo-val` stays "75%").

- [ ] **Step 2: Run them and see them fail**

Run: `nix develop -c pytest -q -n 0 tests/test_web_textab.py tests/test_web_guitar.py tests/test_web_guitar_browser.py -k "tempo or bpm or foot"`
Expected: FAIL (`KeyError: 'tempo'`, the markup assertions, the words "100%").

- [ ] **Step 3: Implement**

- textab.js: `tempoOf` gives both the tempo written and whether the tab said it; `convert` returns
  `tempo: <the stated bpm> | null` in both its returns (`null` too for `beats === 0`). Its header comment says so.
- guitar_page.py: the markup above; docstring's Tempo sentence says the word and "96 bpm · 100%".
- guitar.js: one `sayTempo()` writes `#tempo-bpm` ("96 bpm", or empty), `#tempo-pct` (" · 100%" after a bpm, else
  "100%"), `#tempo-val`, `#tempo-open`'s title (as today), and the slider's `aria-valuetext` ("96 bpm, 100%" or
  "100%"). The bpm is `Math.round(tempo * percent / 100)` where `tempo` is the tempo in force at the cursor's tick:
  in `api.tickCache.masterBars`, the lookup with `start <= tick < end` (the last one when past the end), its last
  `tempoChanges` entry with `tick <= ` the cursor's; with no `tickCache` yet, `score.tempo`. **The plan's call:** the
  tempo in force at the cursor rather than strictly "the bar's": they agree for every bar of one tempo, and a bar that
  changes tempo midway says the new one from that beat. Called from the slider's `input`, from
  `api.playerPositionChanged` (only when the text would change), and once as the score loads. No bpm (the % alone)
  for a text tab whose `read.tempo === null`; **the plan's call:** a text tab that states its tempo ("BPM- 127") shows
  its bpm, as the spec's call 2 reads ("a text tab with no tempo of its own shows the % alone").
- guitar.css, from mock.py's CSS: `.gp-tempo-w` (muted, .84rem, 600, nowrap) from 1200 px; under 1200 px the panel's
  label wraps (`flex-wrap: wrap`), the word in the text's colour at .9rem filling the line's left, `#tempo-now` at
  its right, the slider `order: 3; flex: 1 1 100%` (mock `STACK`); `#tempo-now` nowrap; `#tempo-bpm:empty` not
  displayed; `#tempo-bpm:not(:empty) + #tempo-pct` muted at weight 500. The chips keep their box (no change to
  `.gp-tracks`).
- GuitarPage.kt: `FOOT_HEAD` takes the same two lines.
- docs/usage.md: "**Tempo** (the slider, 50 to 125 %, beside it the tempo it plays at, "96 bpm · 100%": the bar
  being played's tempo, the % alone for a text tab that names none)". web/AGENTS.md's `#tempo-open` clause names
  `#tempo-now`'s bpm, `tickCache` and `playerPositionChanged`.

- [ ] **Step 4: Run the tests, regenerate the corpus, run the phone's**

Run: `nix develop -c pytest -q tests/test_web_textab.py tests/test_web_guitar.py tests/test_web_guitar_browser.py`
Expected: PASS.
Run the corpus command (Global Constraints), then `nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py`:
PASS. Then `nice -n 19 nix develop ./android -c gradle -p android :server:test`: BUILD SUCCESSFUL; then
`android/scripts/stop-all.sh --gradle`.

- [ ] **Step 5: Commit**

```bash
git add src/caracole/web/textab.js src/caracole/web/guitar_page.py src/caracole/web/guitar.js src/caracole/web/guitar.css \
  android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt docs/usage.md \
  src/caracole/web/AGENTS.md tests/test_web_textab.py tests/test_web_guitar.py tests/test_web_guitar_browser.py tests/conformance
git commit -m "feat(web): the Guitar Pro page's tempo says its word and the bpm it plays at"
```

---

### Task 2: Settings in More: the tab's size and the theme, kept in the address

**Files:**
- Modify: `src/caracole/web/guitar_page.py` (`THEME_HEAD`, `policy`, `build_page`'s head, `_FOOT_HEAD`/`_FOOT_TAIL`'s
  More; the docstring)
- Modify: `src/caracole/web/guitar.js` (Settings: open/close, size, theme, the address, the Sheet icon's href)
- Modify: `src/caracole/web/guitar.css` (`.gp-settings` and its parts; the two `html[data-theme]` palettes)
- Modify: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt` (`THEME_HEAD`,
  `policy`, `build`'s head, `FOOT_HEAD`/`FOOT_TAIL`)
- Modify: `docs/usage.md`, `src/caracole/web/AGENTS.md`
- Test: `tests/test_web_guitar.py`, `tests/test_web_guitar_browser.py`; corpus regenerated

**Interfaces:**
- Consumes: Task 1's markup (untouched here).
- Produces: `guitar_page.THEME_HEAD: str` and `GuitarPage.THEME_HEAD` (identical); the page's address members
  `theme` ("light" | "dark") and `size` ("75" | "125" | "150" | "175" | "200"); the ids below. Task 3 relies on the
  page reading `#theme=` and on `a.gp-sheet`'s href carrying it.

**`THEME_HEAD`** (exact; the phone's constant is the same text), inlined as `<script>{THEME_HEAD}</script>\n` right
after the `alphaTabStyle` line, before `</head>`, and allowed in `policy`'s `script-src` by
`sha256_source(THEME_HEAD)`, between the bundle's source and textab's:

```js
(()=>{try{const t=new URLSearchParams(location.hash.slice(1)).get("theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t;}catch(e){}})();
```

**The plan's call:** a constant, not a new .js file, so the phone needs no new copied asset, resource or corpus
function (the `policy` and `build_page` records cover it), and not screen.js, which brings localStorage and the wake
lock this page has no use for.

**More's content** (exact), replacing `<div class="gp-menu">` … `</div></details>` inside `details#gp-more`;
`{file_link}` is written where it is today:

```html
<section class="gp-settings" id="gp-settings" aria-labelledby="gp-settings-title">
<header class="gp-settings-head"><h2 id="gp-settings-title">Settings</h2><button type="button" class="gp-x" id="gp-settings-x" aria-label="Close" title="Close">×</button></header>
<div class="gp-set" role="group" aria-labelledby="gp-set-text"><h3 class="gp-set-head" id="gp-set-text">Text</h3><div class="gp-text-line">
<span class="gp-size" role="group" aria-label="Tab size"><button type="button" id="smaller" aria-label="Smaller tab" aria-disabled="false">A−</button><output id="size-now">100%</output><button type="button" id="bigger" aria-label="Bigger tab" aria-disabled="false">A+</button></span>
<span class="gp-seg" id="theme" role="group" aria-label="Theme"><button type="button" id="theme-auto" aria-pressed="true">Auto</button><button type="button" id="theme-light" aria-pressed="false">Light</button><button type="button" id="theme-dark" aria-pressed="false">Dark</button></span>
</div></div>
<div class="gp-set" role="group" aria-labelledby="gp-set-file"><h3 class="gp-set-head" id="gp-set-file">File</h3>
{file_link}
<button type="button" class="gp-menu-item" id="stop" disabled>Back to the start</button>
</div>
</section></details>
```

**The plan's call:** More stays the `<details>` it is (`#gp-more > summary` is what tests/test_web_guitar_browser.py
and the app's androidTest GuitarPageTest press; the one-open-at-a-time code already handles it); its content is the
panel. The ids are the chord sheet's own (`smaller`, `bigger`, `theme-auto|light|dark`; `size-now` for its
`fs-now`), the names say "tab" where the sheet's say "text" (the size is the score's, not the words').

**Behaviour (guitar.js):**
- **Close:** ×, Escape inside it, a press outside it, More again. × and Escape give the focus back to More's
  summary. **The plan's call:** a press outside leaves the focus where the press put it, as View's menu and Tempo's
  panel do today (moving it to More after a press on a track chip would take the chip's focus away). A press inside
  (A−, a theme) never closes it. `#gp-file` and `#stop` close it as today.
- **Size:** `SIZES = [75, 100, 125, 150, 175, 200]`. `look()` sets `display.scale` to the base (0.8 under 600 px, 1
  from there, as today) times `size / 100`. A press: A− / A+ step one size; at an end the button is
  `aria-disabled="true"` and a press does nothing (no redraw); `#size-now` says "125%". Then `keepPlace()` and
  `redraw()`. Rapid presses: the size changes at each press, `redraw` reads it, and the last redraw's scale is the
  last size (Review Focus 2).
- **Keeping the bar in view (`keepPlace`):** before the redraw, note the first master bar whose box's bottom is below
  the window's top (`api.renderer.boundsLookup.staffSystems[].bars[]`, each `.index` and `.visualBounds` {x, y, w, h}
  in the surface's pixels; the surface is `#score .at-surface`, as `follow` reads it) and its top's offset in the
  window; after the redraw (`api.postRenderFinished`, found in the bundle; check `boundsLookup.isFinished` there), find
  it again with `boundsLookup.findMasterBarByIndex(index)` and `window.scrollTo` so its top is where it was (clamped
  to 12 px under the window's top), with no smooth scroll. Nothing kept while the page hasn't scrolled.
- **Theme:** `theme` starts as `html.dataset.theme || "auto"`. A press sets or deletes `html.dataset.theme`, marks
  `aria-pressed`, and calls `redraw()` (the score's colours are the tokens', `colours()`). The `prefers-color-scheme`
  listener stays.
- **The address (`keep()`):** after any choice, `params = new URLSearchParams(location.hash.slice(1))` (an address it
  can't read: empty params), `theme` set or deleted, `size` set or deleted (none at 100), every other member kept as it
  came; `history.replaceState(history.state, "", params.toString() ? "#" + params : location.pathname + location.search)`
  in a try. At start-up `size` is read from the hash: one of `SIZES` or 100. A theme other than light/dark: Auto
  (THEME_HEAD sets none).
- **The Sheet icon:** `a.gp-sheet`'s href is its markup's (read once) plus `#theme=<theme>` while the theme isn't
  Auto, rewritten at each theme choice. The theme alone (the spec: "carries its own back (`#theme=`)").

**guitar.css:**
- The panel, from mock.py's `.mk-sheet` and the pictures: under 1200 px fixed at the foot (`left: 0; right: 0;
  bottom: var(--gp-foot)`), radius 20px at its top corners, no bottom border; from 1200 px `right: 16px; width:
  400px; bottom: calc(var(--gp-foot) + 8px)`, radius 16px. No backdrop. The head (h2 1.1rem, × 44 px muted), the
  section heads (`.mk-h`: 12.5px, 700, uppercase, letter-spacing .04em), the Text line (stepper left, segments right,
  `justify-content: space-between`), the stepper (`.mk-size`: 44 px buttons, output min-width 58px, borders), the
  segments (`.mk-seg`: track `--sunk`, pressed `--raised` with an inset `--border-strong` line), File's rows as
  `.gp-menu-item` today. `[aria-disabled="true"]` muted with no hover. Every target 44 px.
- **Palettes (the plan's call):** `:root[data-theme="light"]` holds base.css's light palette whole and
  `color-scheme: light`; `:root[data-theme="dark"]` base.css's dark palette whole and `color-scheme: dark` (both
  outrank base.css's `@media (prefers-color-scheme: dark) :root`). Whole copies, so no token the page or a later
  rule reads is left on the system's; a test holds them equal to base.css.

- [ ] **Step 1: Write the failing tests**

tests/test_web_guitar.py:

```python
def test_the_theme_is_read_in_the_head_by_a_script_its_policy_allows(app, conn, cfg, fake_alphatab):
    html = …
    assert f"<script>{guitar_page.THEME_HEAD}</script>\n</head>" in html
    assert sha256_source(guitar_page.THEME_HEAD) in guitar_page.policy(at)   # and in the served header

def test_more_is_settings_text_then_file(app, conn, cfg):
    more = foot.split('id="gp-more"', 1)[1].split("</details>", 1)[0]
    assert '<h2 id="gp-settings-title">Settings</h2>' in more
    assert [m for m in re.findall(r'<h3 class="gp-set-head" id="[^"]+">([^<]+)</h3>', more)] == ["Text", "File"]
    assert re.findall(r'<button type="button" id="(smaller|bigger)"', more) == ["smaller", "bigger"]
    assert '>A−<' in more and '>A+<' in more and '<output id="size-now">100%</output>' in more
    assert re.findall(r'id="theme-(\w+)" aria-pressed="(\w+)">(\w+)<', more) == [
        ("auto", "true", "Auto"), ("light", "false", "Light"), ("dark", "false", "Dark")]
    assert more.index('id="gp-file"') < more.index('id="stop"') and 'class="gp-menu"' not in more

def test_each_theme_holds_base_css_s_palette_whole():
    # every --token of base.css's :root (light) and its dark @media block is in guitar.css's
    # :root[data-theme="light"] / :root[data-theme="dark"] with the same value, and nothing else
```

The existing markup tests split More on `</details>`, which stays, and keep passing. In the browser module,
`test_more_holds_the_file_and_back_to_the_start` reads `#gp-more .gp-menu`: make it `#gp-settings`.
`test_more_holds_the_file_and_closes_as_a_menu_does` keeps passing as written (its Escape, press outside and `#stop`).

tests/test_web_guitar_browser.py (PHONE and 1280×800 where the spec says; the existing `WATCH` for violations):

```python
@pytest.mark.parametrize("size", [PHONE, {"width": 1280, "height": 800}], ids=["phone", "wide"])
def test_more_opens_settings_and_it_closes_as_the_spec_says(served, tmp_path, size):
    page.click("#gp-more > summary")
    box = <#gp-settings's rect>
    # phone: left 0, right 390, bottom == #gp-foot's top; wide: width 400, right == 1280 - 16, bottom <= foot top - 8
    page.click("#bigger"); assert page.js("document.getElementById('gp-more').open") is True   # a press inside
    page.click("#gp-settings-x"); assert open is False and activeElement is the summary
    # reopen, Escape: closed, focus on the summary; reopen, click #score: closed; reopen, summary again: closed
    # one at a time: View opening closes it
    assert page.js("window.caracoleViolations") == []

def test_a_size_redraws_the_score_and_keeps_the_bar_in_view(cfg, conn, tmp_path):
    # served_from_tex of a module constant LONG: one guitar track, \tempo 96, 24 bars of :4 0.1 2.1 3.1 0.1; PHONE
    # scroll so bar 12's top is ~100 px under the window's top; note rendered count
    page.click("#gp-more > summary"); page.click("#bigger")
    assert page.wait("Number(document.documentElement.dataset.rendered) > before", 30)
    assert page.js("window.caracoleGuitar.settings.display.scale") == pytest.approx(0.8 * 1.25)
    assert page.js("document.getElementById('size-now').textContent") == "125%"
    assert 0 <= bar12_top_after < foot_top    # the bar still in view
    assert page.js("location.hash") == "#size=125"
    # the page's words keep their size: h1's computed font-size unchanged
    # A− back to 100: hash "" (none at 100); to 75: #smaller aria-disabled "true", a press draws nothing more

def test_a_phone_at_200_never_scrolls_sideways(served, tmp_path):   # Review Focus 4
    # #size=200 in the address: size-now "200%", scale 1.6, scrollWidth <= 390, #gp-foot height 63±1

def test_three_presses_end_at_the_last_size(served, tmp_path):   # Review Focus 2
    # click #bigger three times without waiting: wait for the redraws to settle; scale == 1.75 (desk), "175%"

@pytest.mark.parametrize("scheme, theme", [("dark", "light"), ("light", "dark")])
def test_a_theme_chosen_wins_over_the_system_s_in_the_page_and_the_score(served, tmp_path, scheme, theme):
    # emulate `scheme`; open url + "#theme=" + theme
    assert page.js("document.documentElement.dataset.theme") == theme       # before the body: THEME_HEAD
    text, surface, _ = header_text(page)   # dark on light for "light", light on dark for "dark", contrast >= 4.5
    assert pressed(page, "#theme button") == [<"true" on theme-<theme>>]

def test_pressing_a_theme_redraws_at_once_and_holds_the_system_s_flip(served, tmp_path):   # Review Focus 3
    # system light; press Dark: data-theme "dark", a redraw, header light on dark, hash "#theme=dark",
    # a.gp-sheet's href ends "#theme=dark" (a song with a sheet: rendered_song as in the sheet-viewer test);
    # Light then the system goes dark: the header stays dark on light after the redraw;
    # Auto: no data-theme, hash "", the Sheet's href has no hash

def test_the_address_keeps_the_choices_across_a_reload_and_ignores_what_it_doesnt_know(served, tmp_path):
    # open url + "#theme=blue&size=130&awake=15": no data-theme, "100%", aria-pressed on Auto   (Review Focus 1)
    # press A+: location.hash == "#awake=15&size=125"
    # press Dark, reload: data-theme "dark", "125%", scale 1.25 (desk), pressed Dark; history.length unchanged by choices
```

- [ ] **Step 2: Run them and see them fail**

Run: `nix develop -c pytest -q -n 0 tests/test_web_guitar.py tests/test_web_guitar_browser.py -k "settings or theme or size or 200 or presses or address or more"`
Expected: FAIL (`AttributeError: THEME_HEAD`, no `#gp-settings`).

- [ ] **Step 3: Implement** as above in guitar_page.py, guitar.js, guitar.css, and GuitarPage.kt (`THEME_HEAD` a
`const val` of the same text — a raw string has no `$` to escape — inlined at the same place; `policy` adds
`${Inline.sha256Source(THEME_HEAD)}` at the same place; `FOOT_HEAD`/`FOOT_TAIL` take the new More). The docstrings
of guitar_page.py and guitar.js say Settings, its parts, the address and the head script. docs/usage.md: More opens
**Settings**: Text (A−, the size, A+: 75 to 200 % of the tab's size; Auto, Light, Dark) and File (Download or Text,
Back to the start), the choices kept in the page's address. web/AGENTS.md: `#gp-more` holds `#gp-settings`
(`#smaller`/`#bigger`/`#size-now`, `#theme`), `THEME_HEAD`, the hash members, `keepPlace`.

- [ ] **Step 4: Run the tests, regenerate the corpus, run the phone's**

Run: `nix develop -c pytest -q tests/test_web_guitar.py tests/test_web_guitar_browser.py` → PASS. The corpus command,
then `nix develop -c pytest -q -n 0 tests/test_conformance_guitar.py` → PASS. Then
`nice -n 19 nix develop ./android -c gradle -p android :server:test` → BUILD SUCCESSFUL;
`android/scripts/stop-all.sh --gradle`.

- [ ] **Step 5: Commit**

```bash
git add src/caracole/web/guitar_page.py src/caracole/web/guitar.js src/caracole/web/guitar.css \
  android/server/src/main/kotlin/io/github/danielhp95/caracole/server/guitar/GuitarPage.kt docs/usage.md \
  src/caracole/web/AGENTS.md tests/test_web_guitar.py tests/test_web_guitar_browser.py tests/conformance
git commit -m "feat(web): the Guitar Pro page's More opens Settings: the tab's size and the theme, kept in its address"
```

---

### Task 3: The sheet's links to its tab carry the theme

**Files:**
- Modify: `src/caracole/viewer/kinds.js` (`itemTo`'s two `/guitar?file=` addresses; `links()`)
- Modify: `src/caracole/viewer/viewer.js` (the Settings' Guitar Pro rows, ~line 515; the address writer that calls
  `kinds.links()`, ~line 343)
- Modify: `docs/usage.md` (one sentence), `src/caracole/viewer/AGENTS.md` if it describes these links (check)
- Test: `tests/test_viewer_versions.py`, `tests/test_viewer_panels.py`, `tests/test_web_guitar_browser.py`; corpus
  regenerated (viewer pages inline these scripts)

**Interfaces:**
- Consumes: Task 2's page reading `#theme=`; `window.caracoleScreen.carry(params)` (screen.js: sets `theme` while not
  Auto and `awake` while not 10; returns params).
- Produces: every `/guitar?file=…` link on a viewer page (the version list's Guitar Pro, text tab and game music tab
  rows; the Settings' Guitar Pro rows) is `"/guitar?file=" + encoded + ("#" + carried, when not empty)`, rewritten
  whenever the page's other links are (`kinds.links()` and the address writer).

**The plan's call:** the links take `caracoleScreen.carry`'s hash whole, as the spec names it, so `awake=N` rides
along; the Guitar Pro page ignores it and keeps it in its address (Task 2's `keep`). The links mark their bare
address in `data-guitar` so `links()` can write them again (they are not `a[data-page]`, which `links()` writes with
the sheet's own carry: that one carries the text size and the rail, which the Guitar Pro page doesn't read).

- [ ] **Step 1: Write the failing tests**

tests/test_viewer_versions.py, `test_served_guitar_pro_opens_in_the_browser_and_versions_keep_through_caracole_serve`
(Auto: the hrefs stay as they are, no `#`), and a new one:

```python
@in_chromium
def test_served_guitar_pro_links_carry_the_theme_chosen(tmp_path):
    # served, press Aa's Dark (#theme-dark), then read GROUPS again
    assert groups["guitar"][0][1] == "/guitar?file=Artist%2FTitle%2Fguitar-1.gp5#theme=dark"
    assert groups["tab"][0][1] == "/guitar?file=Artist%2FTitle%2Ftab.txt#theme=dark"
    # Auto again: no '#'
```

tests/test_viewer_panels.py near line 595: with Dark chosen, the Settings row's href ends `#theme=dark`.

tests/test_web_guitar_browser.py, extend `test_the_served_sheet_viewer_offers_the_guitar_pro_tab_in_its_version_list`:
on the sheet, choose Dark before opening the list; the link's href is `… + "#theme=dark"`; after the click
`document.documentElement.dataset.theme == "dark"` on the Guitar Pro page and `a.gp-sheet`'s href ends `#theme=dark`;
clicking it lands on the sheet with `html[data-theme="dark"]`. And in `test_the_served_library_page_opens_it`, the
card's link to the Guitar Pro page has no `#` (a tab opened from the library starts at Auto and 100 %).

- [ ] **Step 2: Run them and see them fail**

Run: `nix develop -c pytest -q -n 0 tests/test_viewer_versions.py tests/test_viewer_panels.py tests/test_web_guitar_browser.py -k "guitar or theme"`
Expected: FAIL (hrefs without `#theme=dark`).

- [ ] **Step 3: Implement** in kinds.js and viewer.js as the Interfaces say; viewer.js's `guitarLinks()` (or the
rows' rewrite) is called beside `kinds.links()` in the address writer, so a theme pressed rewrites them at once.
docs/usage.md's Guitar Pro paragraph: "A served sheet's link to it carries the sheet's theme, and its Sheet icon
carries the tab's back; from the library it opens at Auto and 100 %."

- [ ] **Step 4: Run the tests, regenerate the corpus, check the phone**

Run: `nix develop -c pytest -q tests/test_viewer_versions.py tests/test_viewer_panels.py tests/test_web_guitar_browser.py` → PASS.
The corpus command; then `git status tests/conformance` names what moved. Run
`nice -n 19 nix develop ./android -c gradle -p android :server:test` (add `:viewer:test` when anything outside
`vectors/web/` moved) → BUILD SUCCESSFUL; `android/scripts/stop-all.sh --gradle`. `PAGES_VERSION` untouched.

- [ ] **Step 5: Commit**

```bash
git add src/caracole/viewer/kinds.js src/caracole/viewer/viewer.js docs/usage.md tests/test_viewer_versions.py \
  tests/test_viewer_panels.py tests/test_web_guitar_browser.py tests/conformance
git commit -m "feat(viewer): a sheet's links to its Guitar Pro page carry the theme chosen"
```
