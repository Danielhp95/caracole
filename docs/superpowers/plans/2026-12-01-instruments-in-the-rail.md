# Instruments in the Rail Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Amended 2026-12-01** (the review of `fix/one-site-search`, M3), after the streamlined sheet (docs/superpowers/
> specs/2026-12-01-sites-and-sheet.md) changed the Settings panel under this plan:
> - The settings' head has no line of what is set any more (`#panel-sum` and viewer.js's `drawHead` are gone). The
>   played variant's name goes where the key and capo now go: Export PDF's title (viewer.js `exportLink`, from
>   `versionWords`), "Export PDF: B Major, Kazoo in A". Task 7's head test is rewritten so.
> - The settings are four sections (`.set`, `h3.set-head`: Key, Show, Sound, Screen). The Instrument menu is in
>   Sound: `#set-sound` > `#inst-line` (`#inst-row` with `#insts`, `#sound-row`), then `#inst-panel`. A section
>   hides when none of its rows shows, by a generic rule (viewer.js, after the volumes): a row counts unless it is
>   hidden, marked `data-hint`, or all its own parts are. A row this plan adds or leaves needs no change to that rule;
>   a hint or a screen reader's words it adds get `data-hint`.
> - Line numbers were re-anchored by the symbols each citation names, against `fix/one-site-search` at the review's
>   fixes. viewer.js's ranges did not match any commit, so they were taken from the named functions (`ownRail` and
>   `harpNow` don't exist yet: this plan adds them). Citations into files this branch didn't touch are unchanged.

**Goal:** Every instrument's own picture lives in the viewer's rail (and the phone's sheet), never in Settings; the
tin whistle, the low whistle and a D Kurd 10 handpan join the flute and the recorder there; an instrument may come
in variants (a whistle's key) through one mechanism; and guitar, ukuleles, piano and harmonica draw exactly as
today.

**Architecture:** The registry (instruments.js) gains one hook, `rail(view, pane, ui)`: overlay.js's first tab is
the instrument played's own drawing when its script registers one, else the necks as today. An `Instrument` may
declare `variants` (the whistles' keys); the pages keep the one chosen in `var=` and one localStorage record, a
songbook entry in `variant`, a `Version` in `variant`. The handpan has none: its one pan is the entry of
handpan.py's `PANS` its `layout` names, a row a tone field (note, angle, distance), from which handpan.js draws
it. Python keeps every table (winds.py, new handpan.py), shared ones in the page's static block; the Kotlin port
and the regenerated corpus land with each data or asset change.

**Tech Stack:** Python 3.14 (frozen dataclasses, functools caches), vanilla JS (createElement/createElementNS,
textContent), Chromium browser tests (tests/helpers/browser.py, viewer_pages.py), Kotlin `:viewer`, `:core`,
`:server`, the conformance corpus (tests/helpers/corpus.py).

**Spec:** `/home/dani/Projects/caracole/.superpowers/instruments/design.md` (its "Owner's decisions" and "Review
rulings" sections are binding). Task 1 copies it and this plan into `docs/superpowers/`.

**R6, settled (controller, 2026-12-01):** the tin whistle's A and B♭ are the makers' pitches, below the D whistle:
A4 (69) and B♭4 (70) (Generation B♭, Susato A); the other tin whistle keys are octave 5.

## Global Constraints

- One branch, `feat/instruments-rail`, off `main` once `fix/one-site-search` has merged; a commit a task;
  conventional commits scoped `viewer`, `songbook`, `sync`, `pdf`, `android`, `test`, `docs`; no AI attribution.
- Shared laptop: one heavy job at a time (one pytest run or one Gradle run, never both); no emulator; after a
  Gradle run `android/scripts/stop-all.sh --gradle`.
- Commands (each task names which it runs):
  - `T <ids>`: `nix develop -c pytest -q -n 0 <ids>`
  - `GUARD`: `nix develop -c pytest -q -n 0 tests/test_viewer_instruments_guard.py`
  - `CORPUS`: `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py`, then
    `git status --short tests/conformance` to read which files moved
  - `KOTLIN`: `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`
  - `SUITE`: `nix develop -c pytest -q` (the gate before each commit)
- viewer.js, winds.js and handpan.js compute no music theory: every note, fingering and name is the page's data.
  Two lookups are theirs by ruling R5: a variant's `bottom` added to a relative table's pitch class
  (`(tonic − bottom) mod 12`), and a pan's note lit when its pitch class is one of a chord's or a scale's.
  handpan.js's drawing is its own too: where a field sits, from its row's angle and distance, and how big, from
  its place between the pan's lowest and highest fields (Task 16).
- Every element made with `createElement`/`createElementNS` and `textContent`; nothing loaded; no key bound on the
  document; every `history.replaceState` passes `history.state`.
- The guard (Task 1) passes untouched at every task. No edit to overlay.js's `fretboard`, `neck`, `neckLabels`,
  `topFret`, `keyNeck`, `guitarPane`, `nearestPosition`, `wheel`, `harpChart`, `harpPane`. viewer.css: additions
  only, every rule of today's file verbatim (rules a change leaves unused stay: `.wl-row .hp`, `.wl-text`,
  `.wd-tabs*`).
- New CSS under one prefix a family: the winds' `wd-` (never `wr-`), the handpan's `pan-`; in the rail, sizes in
  `calc(N * var(--nk))`, text in em; a control 44 px at least on a touch screen. An own pane uses none of the
  classes overlay.js listens for (`nk`, `hw-harp`, `ov-change`, `nk-hide`, `ov-close`, `ov-handle`).
- `Instrument` gains three fields, after `tab`, in this order: `layout: str = ""`, `variants: tuple[Variant, ...] =
  ()`, `variant: str = ""` (the default variant's id). No `rail` field (the registry's `rail` hook alone says an
  instrument draws its tab) and no `keys` field. `entries()` keeps every member where it is and appends, after
  `tuning` and `near`: `layout` when set, `variant` when it has variants.
- `Variant(id: str, label: str, name: str, bottom: int | None = None)`: `label` its chip, `name` the words after
  the instrument's name ("in C": "Tin whistle in C"), `bottom` a whistle's lowest note as it sounds.
- The variant mechanism, the one way: address `var=<id>` (only while the instrument played has variants and the
  one chosen is not its default, or the song's own version names one); localStorage `caracole-viewer-variant`,
  JSON `{"<instrument id>": "<variant id>"}`; songbooks.toml member `variant`; `Version.variant` and
  `Setting.variant` (None: none named, which a label and a PDF read as the default and a page as the player's
  own). An id the instrument lacks is none named, everywhere a page or an address reads one; in songbooks.toml
  and a sync unit it is refused in words.
- Variants (ASCII names, as the viewer names keys), the whistles' alone:
  - `whistle`: `c` 72, `d` 74, `eb` 75, `f` 77, `g` 79, `a` 69, `bb` 70; labels C, D, Eb, F, G, A, Bb; names
    "in C" … "in Bb"; default `d`.
  - `low-whistle`: `c` 60, `d` 62, `eb` 63, `e` 64, `f` 65, `g` 67; default `d`.
- The handpan has **no variants** (owner's decision 6): no 9-note pan, no chips, no `var=`, no songbook `variant`,
  no `--variant`. `inst=handpan&var=…` names no variant, and a setting's `variant` beside `instrument = "handpan"`
  is refused as beside the flute.
- The handpan is **D Kurd 10** alone: `HANDPAN.layout == "d-kurd-10"`, the entry of `handpan.PANS` it reads. Ding
  D3 (50), in the centre. Each tone field is a row of (note, angle, distance), mirrored as the owner's own pan:
  the angle in degrees clockwise from the far side (0° farthest, 180° nearest the player, 90° the player's
  right, 270° their left), the distance from the centre in hundredths of the shell's radius (decision 6's 0.73
  is 73). Three integers a row: the static block holds no decimal, so Python and Kotlin have none to format
  apart, and the page divides by 100. A later pan is new rows.

  | Note | A3 | B♭3 | C4 | D4 | E4 | F4 | G4 | A4 | C5 |
  |---|---|---|---|---|---|---|---|---|---|
  | MIDI | 57 | 58 | 60 | 62 | 64 | 65 | 67 | 69 | 72 |
  | Angle | 180 | 226 | 130 | 270 | 90 | 310 | 56 | 354 | 22 |
  | Distance | 73 | 73 | 71 | 75 | 79 | 79 | 79 | 80 | 79 |

  The higher the note, the smaller its field: from A3's size down to 0.62 of it at C5 (Task 16's rule).
- A PDF and an export name the handpan the same always: "Handpan D Kurd 10", "handpan D Kurd 10".
- The whistles' chart is design.md §4.2's table, by semitones above the bottom note, 0 to 24, cited there row by
  row; `EASY["whistle"] = ((0, 5), (2, 9))` is relative to the variant's bottom; `EASY["d-kurd"] = ((5,), (2,))`.
- Key-independent tables go in the page's static block, the data's `winds` member (one block a songbook):
  `whistle`, `variants`, `pans`. No per-song member is added (`whistleFits`, `panForms`, `panKeys` do not exist).
- A new viewer module or script goes in `page.BUILD_FILES`; a new script in page.py's and book.py's script
  tuples and `ViewerAssets.Page.SHEET` and `.SONGBOOK`, right after `winds.js`.
- A change to viewer/*.js, *.css, a viewer module, songbook.py, peer_sync.py or library_assets/ regenerates the
  corpus in the same commit, and `KOTLIN` passes before the commit.
- docs/usage.md follows behaviour in the same commit (the `inst` list, `var`, songbooks.toml's `variant`,
  `caracole songbook set --variant`).
- These pass untouched at every task: tests/test_viewer_overlay.py, test_viewer_overlay_sheet.py,
  test_viewer_harp.py, test_viewer_necks.py, test_viewer_bar.py, test_viewer_harptab_page.py and every test not
  named in "Existing tests edited on purpose".

## Existing tests edited on purpose

Every other existing test passes as it is. Each edit lands in the task named, with the assertion given.

| Test | Task | Its new assertion |
|---|---|---|
| test_viewer_harmony_tab.py `test_on_an_instrument_with_no_neck_the_keys_neck_heads_the_guitar_tab_not_harmony` | 4 | renamed `test_the_keys_neck_heads_harmony_but_on_the_piano_where_it_heads_the_guitars_necks`; guitar and piano as they are; a third case, the kazoo with its own tab: `[None, "In the key of A (from the sheet).", "G scale"]` |
| test_viewer_winds_page.py `PANEL`, `open_on` | 5, 6 | Task 5 adds `RAIL` (PANEL's reads on `#necks .inst-panel`) and `open_rail`; Task 6 deletes `PANEL` and `open_on` |
| … `test_the_flute_row_fingers_the_keys_scale_and_each_chords_notes` | 5 | renamed `test_the_flute_tab_fingers_the_keys_scale_and_each_chords_notes`; same assertions read from `RAIL` at 1280 px; plus tabs `["Flute", "Harmonica", "Harmony"]` |
| … `test_the_recorder_reads_the_same_notes_in_baroque_or_german_fingering` | 5 | same assertions from `RAIL` |
| … `test_no_sideways_scroll_at_390_px_with_each_row_open` | 5, 6 | Task 5: Flute and Recorder read with the phone's sheet open (`#necks[data-sheet]`), Harmonica still in Settings; Task 6: renamed `…_with_each_sheet_open`, the Harmonica part gone |
| … `test_the_rows_sit_in_the_settings_rail_on_a_laptop` | 5, 6 | renamed `test_the_flute_tab_sits_in_the_rail_on_a_laptop`: every `#necks .inst-panel *` right edge ≤ `#necks`'s; the card assertion kept; Task 6 drops the Harmonica loop |
| … `test_a_songbooks_song_on_the_flute_reads_the_one_block_of_fingerings` | 5 | reads `RAIL` after `open_rail` |
| … `test_the_settings_offer_the_harmonica_the_flute_and_the_recorder` | 9 | `[c[0] for c in seen["chips"]][5:8] == ["Harmonica", "Flute", "Recorder"]` |
| … `test_the_harmonica_row_lists_each_chord_on_the_harp_chosen` | 6 | deleted; `test_a_harp_tapped_on_the_circle_is_the_one_the_card_the_strip_and_the_sound_follow` takes its place |
| … `test_the_harmonica_row_links_each_of_the_songs_harmonica_tabs_page_and_its_text` | 6 | deleted: the links are the versions list's Harmonica group (test_viewer_versions.py); a songbook's song never carried `harmonicaTabs` (book.py), so no songbook loses one |
| test_viewer_harptab_browser.py `test_served_with_no_storage_the_screens_choices_go_to_the_tabs_page_and_back` | 6 | the sheet built with `kinds=` naming the tab (test_viewer_versions.py `TWO_TABS`' shape); the link followed is the versions list's Harmonica row; the three hrefs asserted unchanged |
| test_viewer_panels.py `test_the_instrument_and_the_strum_share_a_line_and_its_own_rows_follow_it` | 6 | renamed `test_the_instrument_and_the_strum_share_a_line_and_no_instrument_adds_rows`; on baritone and harmonica alike the line assertions, and `document.getElementById('inst-panel') === null` |
| … `test_the_instrument_is_a_select_that_switches_the_instrument` | 9, 16 | its `names` literal gains "Tin whistle", "Low whistle" (9), "Handpan" (16) |
| test_viewer_instruments_page.py `NAMES` | 9, 16 | the same three names appended |
| … `test_the_settings_offer_each_instrument_the_viewer_draws_the_guitar_first` | 9 | `["false", "true"] + ["false"] * (len(NAMES) - 2)` |
| … `test_an_instrument_a_script_registers_is_offered_then_drawn_by_it` | 6 | `REGISTER` loses `panel`; `on[2]` reads `document.getElementById('inst-panel') === null` and is asserted `True` |
| test_viewer_sound.py `test_the_notes_of_a_voicing_on_any_tuning_and_a_pianos_as_they_are` | 10, 17 | voices end `…, "recorder", "whistle", "low-whistle"` (10), then `"handpan"` (17) |
| … `test_the_synthesis_is_a_script_of_its_own_inlined_and_hashed_before_the_viewers` | 16 | `scripts == [screen, strum, overlay, instruments, winds, handpan, layers, kinds, viewer]`, the policy line with `handpan`'s hash after `winds`' |
| test_viewer_book.py `test_the_policy_allows_exactly_its_scripts_and_styles` | 16 | `len(scripts) == 9` |
| test_viewer_instruments.py `test_the_instruments_the_viewer_offers_in_its_menus_order` | 8, 15 | the list gains `("whistle", "Tin whistle", "wind")`, `("low-whistle", "Low whistle", "wind")` (8), `("handpan", "Handpan", "pan")` (15); capo `[True] * 4 + [False] * (len(INSTRUMENTS) - 4)`; sounds `[0] * 7 + [12] + [0] * (len(INSTRUMENTS) - 8)`; voices from the 6th: reed, flute, recorder, whistle, low-whistle, then handpan |
| … `test_a_page_carries_the_instruments_and_their_shapes_for_its_chords` | 8, 15 | `set(data["easy"]) == {"ukulele", "baritone", "whistle"}` (8), plus `"d-kurd"` (15) |
| test_conformance_viewer_shapes.py `instruments_constants`, `test_the_data_reads_back_as_the_modules_hold_it`, `winds_constants`, `winds_records`, `DATA` | 2, 8, 15 | the three fields exported, `variants` a list of objects read back as `Variant`s (2); the whistle's constants and records (8); `"handpan"` in `DATA` and its vectors (15) |
| test_conformance_viewer_version.py `version_row`, `setting_of`, the query and setting inputs | 11 | a version row ends with its variant; a setting row is `[key, mode, capo, instrument, variant]` |
| test_conformance_viewer_pages.py `pieces` | 16 | `("handpan.js", page._handpan())` after winds.js |
| test_pdf_text.py `on` (the helper) | 14 | its `pdf_text(…)` call passes `variant=version.variant` |
| test_conformance_sync.py `TAKES`, the `dense` fixture | 12, 13 | a setting with a variant in `dense` (12); three skew cases (13) |
| Kotlin `InstrumentsTest.theInstrumentsTheViewerOffersInItsMenusOrder` | 8, 15 | ids, capo, sounds and voices as the Python test |
| Kotlin `TakeTest.aSongbooksSettingIsCheckedAsCheckSettingChecksIt` | 8, 12, 15 | the `banjo` message lists the instruments of the day; variant cases (12); the handpan takes no variant (15) |

## Review Focus

- **The rail hidden, then shown, on an instrument's own tab** (`#inst=…&necks=0`, then the bar's button): the own
  tab is drawn, never an empty pane or the guitar's necks. Task 3,
  `test_the_rail_comes_back_on_the_own_tab`.
- **A sheet with no key on a wind or the handpan**: the tab draws its head and a hint, no scale, no chord, no
  exception, and the Harmonica tab still opens. Tasks 9 and 16,
  `test_a_sheet_with_no_key_draws_a_whistle_tab_with_no_scale`, `…_a_handpan_tab_with_no_notes_lit`.
- **A songbook going from a song on its own instrument or variant to the next**: the next song is on the
  player's, with or without storage. Tasks 5 and 7, `test_a_songbook_goes_from_a_song_on_the_flute_to_the_guitars_necks`,
  `test_a_songbook_song_on_its_own_variant_opens_on_it_and_the_next_on_the_players`.
- **A variant kept for one instrument while another is played, or an id nobody has** (the tin whistle's `g` kept,
  the low whistle chosen; `var=zz`; `var=c` on the guitar; `var=d` on the handpan, which has none): each
  instrument its own, anything unknown the default, the address then naming none. Tasks 7, 9 and 16,
  `test_an_unknown_variant_in_the_address_or_the_browser_is_the_default`,
  `test_a_variant_belongs_to_its_instrument`, `test_the_low_whistle_keeps_its_own_key`,
  `test_the_handpan_has_no_chips_and_a_var_in_its_address_names_none`.
- **A script's `rail` hook that throws**: the pane is empty, the other tabs open, the page goes on. Task 3,
  `test_a_rail_hook_that_throws_leaves_an_empty_pane_and_the_other_tabs`.
- **The phone's sheet at 390 px on each new tab**: no sideways scroll, and chips 44 px where the tab has any (the
  handpan's has none). Tasks 5, 9, 16, `test_no_sideways_scroll_at_390_px_…`.
- **A chord tone the pan holds under another name** (F♯'s A♯ is the pan's B♭3): lit, never said to be lacking; a
  chord is "not on the pan" only when none of its tones is (B: B, D♯, F♯). Tasks 15 and 16,
  `test_a_chord_says_the_tones_the_pan_lacks`,
  `test_a_chords_card_lights_every_octave_of_its_notes_and_says_what_the_pan_lacks`.

## File structure

| File | Responsibility after this plan |
|---|---|
| src/caracole/viewer/instruments.py | `Instrument` (+ `layout`, `variants`, `variant`), `Variant`, `variant_of`, `named`, `variants_data`, the three new instruments, `EASY` (+ `whistle`, `d-kurd`), `easy_names` |
| src/caracole/viewer/winds.py | + the whistles' chart by offset, `whistle_note`, `whistle_fingerings`, the static block's `whistle` |
| src/caracole/viewer/handpan.py (new) | `Pan` (its name, its ding, a row a field: note, angle, distance), `PANS` (D Kurd 10), `pan_notes`, `chord_on_pan`, `key_on_pan`, `static_data`, `pdf_lines` |
| src/caracole/viewer/version.py | `Version.variant`, `Setting.variant`, `played_words` (a variant's name, or a pan's), `setting_problem(…, variant)` |
| src/caracole/viewer/overlay.js | the first tab's dispatch on `guitar.own`; the rail's and the sheet's names |
| src/caracole/viewer/viewer.js | `ownRail`, `guitarTab`'s own form, `harpNow`, the variant state, `view.harp`, `view.variant`; no `#inst-panel` |
| src/caracole/viewer/winds.js | harmonica (card on `view.harp`), flute, recorder, whistles: `rail`, `diagram`, `notes`; no `panel` |
| src/caracole/viewer/handpan.js (new) | the handpan: `rail`, `diagram`, `notes`; the pan drawn from its rows, no chips |
| src/caracole/viewer/book.js, harptab.js | carry `var` (and `pvar`, the player's) |
| src/caracole/viewer/strum.js | voices `whistle`, `low-whistle`, `handpan` (kind `ring`) |
| src/caracole/songbook.py, songbook_section.py, commands/songbook.py, web/songbooks.py, library_assets/songbooks.js, peer_sync.py | a setting's `variant` |
| src/caracole/pdf_text.py, render.py | a PDF's instrument with its variant, or its pan; the handpan's lines |
| android `:viewer` Instruments.kt, Winds.kt, Handpan.kt (new), Versions.kt, PageData.kt, ViewerAssets.kt; `:core` Songbooks.kt, Take.kt; `:server` SongbookEntries.kt, SongbookRunner.kt, SongbookRoutes.kt, SongbookSection.kt, ExportSheet.kt | the same, field for field |
| tests/helpers/kazoo.py (new) | a test instrument with its own tab and variants, registered as the page loads |
| tests/test_viewer_instruments_guard.py, tests/helpers/viewer_guard.py, tests/fixtures/viewer/guard/ (new) | the guard |

Below, `…/viewer/` is `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/`, `…/core/` and
`…/server/` likewise, and their tests under `src/test/kotlin/…`.

---

### Task 1: The guard on today's guitar, ukuleles, piano and harmonica

Before any change to the viewer: R3's guard, written from `main` as it is.

**Files:**
- Create: `docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md` (design.md),
  `docs/superpowers/plans/2026-12-01-instruments-in-the-rail.md` (this plan)
- Create: `tests/helpers/viewer_guard.py`, `tests/test_viewer_instruments_guard.py`,
  `tests/fixtures/viewer/guard/<scene>.json` (one a scene), `tests/fixtures/viewer/guard/viewer.css`,
  `tests/fixtures/viewer/guard/entries.json`

**Interfaces:**
- Produces: `helpers.viewer_guard.capture(b: Browser, selector: str) -> dict`: `{"html": [lines], "styles":
  [text], "rows": [[x, y, w, h, style]…]}` of the element and every element under it: `html` its `outerHTML` cut
  into lines at each `><`; a row an element in document order, its `getBoundingClientRect()` relative to the
  root's, to 2 decimals, and the index of its style; a style `font-family|font-size|font-weight|font-style|
  line-height|color|background-color|fill|stroke|stroke-width|opacity|display|visibility` of `getComputedStyle`.
- Produces: `helpers.viewer_guard.held(name: str, got: dict) -> None`: writes `fixtures/viewer/guard/<name>.json`
  when `CARACOLE_VIEWER_GUARD=write`, else asserts `got` equals it, naming the first line or row that differs; a
  missing fixture fails.
- Produces: `SCENES`, each `(name, build, address, size, steps, roots)`:

| Scene | Page | Address, size | Steps | Roots |
|---|---|---|---|---|
| `guitar` | test_viewer_instruments_page.py `SONG` | 1280×800 | strip shown; card of chord 3 open | `#necks`, `#strip`, `#diagram` |
| `guitar-harmonica`, `guitar-harmony` | same | 1280×800 | that tab pressed | `#necks` |
| `guitar-picked` | same | 1280×800 | `#necks .nk [role=radio][data-p="1"]` of the first chord clicked; card of chord 0 open | `#necks`, `#strip`, `#diagram` |
| `guitar-harp-picked` | same | 1280×800 | Harmonica tab; `.hw-harp[data-i="1"]` clicked | `#necks` |
| `ukulele`, `ukulele-low-g`, `baritone` | same | `#inst=<id>`, 1280×800 | strip; card of chord 3 | `#necks`, `#strip`, `#diagram` |
| `piano`, `piano-harmony` | same | `#inst=piano`, 1280×800 | strip, card; then Harmony | `#necks`, `#strip`, `#diagram` |
| `harmonica`, `harmonica-harps` | same | `#inst=harmonica`, 1280×800 | strip, card of chord 3; then the Harmonica tab | `#necks`, `#facts`, `#strip`, `#diagram` |
| `no-key`, `no-key-harps` | test_viewer_harmony_tab.py `NO_KEY` | 1280×800 | first tab; Harmonica tab | `#necks` |
| `songbook` | `build_songbook` of `SONG` twice, `#song-1` | 1280×800 | strip | `#necks`, `#strip` |
| `harptab`, `harptab-guitar` | test_viewer_harptab_browser.py `with_sheet` | 1400×1000 | as opened; Guitar tab | `#necks` |
| `phone`, `phone-harmonica` | `SONG` | 390×844 | `#necks-open` clicked; Harmonica tab | `#necks` |

- [ ] **Step 1: Copy the two documents into `docs/superpowers/`** (design.md whole, this plan whole).

- [ ] **Step 2: Write `tests/helpers/viewer_guard.py` and the tests**

```python
@in_chromium
@pytest.mark.parametrize("scene", SCENES, ids=lambda s: s.name)
def test_the_guitar_the_ukuleles_the_piano_and_the_harmonica_draw_as_before(tmp_path, scene):
    with scene.opened(tmp_path) as b:
        scene.steps(b)
        held(scene.name, {root: capture(b, root) for root in scene.roots})


def test_viewer_css_keeps_every_rule_it_had():
    # Comments and blank lines aside, the lines of the file as it was are, in order, lines of the file now.
    then, now = rule_lines(GUARD / "viewer.css"), iter(rule_lines(page.HERE / "viewer.css"))
    for line in then:
        assert any(line == other for other in now), line   # `any` consumes: a subsequence


def test_the_instruments_of_before_keep_every_member_of_their_entry():
    now = {e["id"]: e for e in instruments.entries(set())}
    for then in json.loads((GUARD / "entries.json").read_text(encoding="utf-8")):
        assert list(now[then["id"]].items())[:len(then)] == list(then.items()), then["id"]
```

- [ ] **Step 3: Write the fixtures from the untouched tree**

Run: `cp src/caracole/viewer/viewer.css tests/fixtures/viewer/guard/viewer.css`, write `entries.json` as
`json.dumps(instruments.entries(set()), indent=1)`, then `CARACOLE_VIEWER_GUARD=write GUARD`.
Expected: one JSON a scene, about 1.5 MB in all.

- [ ] **Step 4: Run it as a check**

Run: `GUARD` twice. Expected: PASS both times (the captures are the same from run to run).

- [ ] **Step 5: See it bite, then undo**

Change `.nk-name`'s `font-weight: 700` to `600` in viewer.css; run `GUARD`: `guitar` FAILS naming a style, and
`test_viewer_css_keeps_every_rule_it_had` FAILS naming the line. `git checkout src/caracole/viewer/viewer.css`;
`GUARD` passes.

- [ ] **Step 6: Commit** `test(viewer): pin how the guitar, the ukuleles, the piano and the harmonica draw`

The module's docstring says the rule: the fixtures are written again only in a commit that changes no file of
`src/caracole/viewer/`, or on purpose, with the change named in the commit's message.

### Task 2: An instrument's layout and variants, on both sides

**Files:**
- Modify: `src/caracole/viewer/instruments.py` (dataclasses, `FLUTE`, `RECORDER`, `entries`, helpers, docstring),
  `src/caracole/viewer/page.py:607` (the static block), `…/viewer/shapes/Instruments.kt`,
  `…/viewer/pages/internal/PageData.kt`
- Test: `tests/test_viewer_instruments.py`, `tests/test_conformance_viewer_shapes.py`, Kotlin `InstrumentsTest`

**Interfaces:**
- Produces (Python): `Variant` and the three `Instrument` fields (Global Constraints); `FLUTE.layout == "flute"`,
  `RECORDER.layout == "recorder"`;
  `variant_of(inst: Instrument, id: str | None) -> Variant | None` (that id's; the default's for None or an id it
  lacks; None for an instrument with none);
  `named(inst: Instrument, id: str | None = None) -> str` ("Tin whistle in C"; the name alone with no variants);
  `variants_data() -> dict[str, list[list[Any]]]` (`{inst.id: [[id, label, name, bottom], …]}` for each
  instrument that has any, in the menu's order, a fresh copy);
  `data["winds"]["variants"] = instruments.variants_data()` after `"harps"`.
- Produces (Kotlin): `data class Variant(val id: String, val label: String, val name: String, val bottom: Int? =
  null)`; `Instrument(…, val tab: String = "", val layout: String = "", val variants: List<Variant> = emptyList(),
  val variant: String = "")`; `Instruments.variantOf(inst, id): Variant?`, `named(inst, id = null): String`,
  `variantsData(): JsonObject`; `PageData`'s `winds` gains `variants` after `harps`.
- instruments.json: each instrument's `layout`, `variants` (`[{"id", "label", "name", "bottom"}]`), `variant`.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_instruments.py)

```python
KAZOO = Instrument("kazoo", "Kazoo", "kazoo", capo=False, variant="b",
                   variants=(Variant("a", "A", "in A", 69), Variant("b", "B", "in B", 71)))

def test_an_instrument_may_name_its_layout_and_its_variants():
    assert (FLUTE.layout, RECORDER.layout, GUITAR.layout) == ("flute", "recorder", "")
    assert GUITAR.variants == () and GUITAR.variant == ""
    assert [f.name for f in dataclasses.fields(Instrument)][-4:] == ["tab", "layout", "variants", "variant"]

def test_a_variant_asked_by_an_id_the_instrument_lacks_is_its_default():
    assert variant_of(KAZOO, "a").bottom == 69 and variant_of(KAZOO, None).id == "b"
    assert variant_of(KAZOO, "zz").id == "b" and variant_of(GUITAR, "a") is None
    assert (named(KAZOO, "a"), named(KAZOO), named(GUITAR)) == ("Kazoo in A", "Kazoo in B", "Guitar")

def test_an_entry_appends_its_layout_and_its_default_variant(monkeypatch):
    monkeypatch.setattr(instruments, "INSTRUMENTS", (*INSTRUMENTS, KAZOO))
    by = {e["id"]: e for e in entries(set())}
    assert list(by["flute"])[-1] == "layout" and by["flute"]["layout"] == "flute"
    assert "layout" not in by["guitar"] and "variant" not in by["guitar"]
    assert list(by["kazoo"])[-1] == "variant" and by["kazoo"]["variant"] == "b" and "variants" not in by["kazoo"]

def test_the_static_block_lists_each_instruments_variants(monkeypatch):
    assert data_of(build_viewer(SHEET))["winds"]["variants"] == variants_data() == {}
    monkeypatch.setattr(instruments, "INSTRUMENTS", (*INSTRUMENTS, KAZOO))
    assert variants_data() == {"kazoo": [["a", "A", "in A", 69], ["b", "B", "in B", 71]]}
    assert data_of(build_viewer(SHEET))["winds"]["variants"] == variants_data()
```

Kotlin, `InstrumentsTest.anInstrumentNamesItsLayoutAndItsVariants`: `Instruments.FLUTE.layout == "flute"`,
`Instruments.GUITAR.variants.isEmpty()`, `Instruments.variantsData() == JsonObject(emptyMap())`.

- [ ] **Step 2:** `T tests/test_viewer_instruments.py` → the four FAIL (`Variant` not defined).
- [ ] **Step 3: Implement** both sides; the conformance generator exports the three fields and reads them back.
- [ ] **Step 4:** `T tests/test_viewer_instruments.py tests/test_conformance_viewer_shapes.py`, `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS` (instruments.json, instruments.jsonl, pages-*.jsonl, page_whole.json,
  songbook_pages.jsonl, render.jsonl move), `KOTLIN` → PASS; `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): an instrument may name its layout and its variants`

### Task 3: The rail's first tab is the instrument played's own

**Files:**
- Create: `tests/helpers/kazoo.py`, `tests/test_viewer_rail_instruments.py`
- Modify: `src/caracole/viewer/overlay.js:492-630` (`rail`: `draw`, `headOf`, `unmark`; the header comment),
  `src/caracole/viewer/instruments.js:21-46` (the header documents `rail`),
  `src/caracole/viewer/viewer.js:1419-1428,1489-1509` (`ownRail`, new, beside `guitarTab`; `drawNecks`)

**Interfaces:**
- Produces (helper): `helpers.kazoo.kazoo(monkeypatch, *, rail=True, variants=False, throws=False) ->
  Instrument`: adds a kazoo (`Instrument("kazoo", "Kazoo", "kazoo", capo=False)`; with `variants`, Task 2's two
  variants, `variant="b"`, `easy="kazoo-keys"` and `EASY["kazoo-keys"] = ((0, 5), (2, 9))`) to
  `instruments.INSTRUMENTS` and `version.INSTRUMENTS`, and appends its registration to what
  `page._winds` and `book._winds` return, so it is registered as the page loads, hashed in the page's policy. Its
  `rail` fills the pane with `p.kz-rail` ("Kazoo at <shift> · <n> chords"), `p.kz-var` (the variant's name, ""
  for none), `div.chips[data-f="var"]` (a `button[data-var]` a variant of `view.data.winds.variants.kazoo`, the
  one played `aria-pressed="true"`, its click `ui.setVariant(id)`) and `button.kz-again[data-f="kz"]` (its click
  counts in `window.kzDrawn` and calls `ui.again()`); its `diagram` and `notes` are test_viewer_instruments_page.py
  `REGISTER`'s.
- Produces (JS): registry part `rail(view, pane, ui)`, `ui = {again(): void, setVariant(id: string): void}`
  (`setVariant` a no-op until Task 7). `page.guitar()` may return `{own: true, inst, name, full, draw(pane)}`:
  overlay.js then sets `pane.dataset.inst = inst` and calls `draw(pane)` in `guitarPane`'s place; the tab is named
  `name`, its id still `guitar`. A fretted pane gets no `data-inst`.
- Produces (JS): with an own tab the rail's `aria-label`, `#necks-toggle`'s title, `#necks-open`'s title and the
  sheet's `aria-label` are `full + " and harps"`, and Hide's `"Hide " + full` lowered at its first letter `+
  " and harps"`; otherwise "Chord necks", "Necks and harps", "Hide necks" as today.
- viewer.js: `ownRail()` is the registered parts when they have a `rail` function, else null; `guitarTab()`
  returns the own form then (`name` the entry's `tab`, `full` its `name`), else exactly today's object; a `rail`
  that throws leaves the pane empty.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_rail_instruments.py; `DESKTOP`, `SONG`, `CAPO_2`,
  `choose`, `RAIL` from test_viewer_instruments_page.py)

```python
PANE = """(() => { const p = document.querySelector('#necks .ov-pane'); return {
  tabs: [...document.querySelectorAll('#necks [role=tab]')].map((t) => t.textContent), tab: p.dataset.tab,
  inst: p.dataset.inst === undefined ? null : p.dataset.inst, necks: p.querySelectorAll('svg.neck').length,
  own: p.querySelector('.kz-rail') ? p.querySelector('.kz-rail').textContent : null,
  named: document.getElementById('necks').getAttribute('aria-label'),
  hide: (document.querySelector('#necks .nk-hide') || {getAttribute: () => null}).getAttribute('aria-label') }; })()"""

def test_an_instrument_whose_script_draws_the_rail_has_the_first_tab(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
    assert seen["tabs"] == ["Kazoo", "Harmonica", "Harmony"] and seen["tab"] == "guitar"
    assert seen["inst"] == "kazoo" and seen["own"] == "Kazoo at 2 · 4 chords" and seen["necks"] == 0

def test_a_fretted_pane_carries_no_data_inst(tmp_path, monkeypatch):          # guitar: inst None, necks > 0
def test_an_instrument_whose_script_draws_no_rail_keeps_the_guitars_necks(tmp_path, monkeypatch):
    kazoo(monkeypatch, rail=False)   # tabs ["Guitar", "Harmonica", "Harmony"], strings all 6, inst None
def test_ui_again_draws_the_tab_again_and_keeps_the_focus(tmp_path, monkeypatch):
    # focus .kz-again, click it: window.kzDrawn went up by one, document.activeElement is .kz-again again
def test_switching_instruments_keeps_the_first_tab_shown_and_its_focus(tmp_path, monkeypatch):
    # focus #necks-tab-guitar; choose Kazoo, Guitar, Kazoo: the selected tab's id stays "necks-tab-guitar",
    # its text reads "Kazoo", "Guitar", "Kazoo"
def test_the_rail_comes_back_on_the_own_tab(tmp_path, monkeypatch):
    # "#inst=kazoo&necks=0": #necks hidden; click #necks-toggle: PANE["own"] == "Kazoo at 0 · 8 chords"
def test_a_rail_hook_that_throws_leaves_an_empty_pane_and_the_other_tabs(tmp_path, monkeypatch):
    kazoo(monkeypatch, throws=True)  # pane.childElementCount == 0, 3 tabs; the Harmonica tab shows .hw
def test_the_rail_and_the_sheet_are_named_for_what_they_hold(tmp_path, monkeypatch):
    # kazoo, 1280: named "Kazoo and harps", hide "Hide kazoo and harps", #necks-toggle title "Kazoo and harps";
    # 390, after #necks-open: its title and the dialog's aria-label "Kazoo and harps";
    # guitar: "Chord necks", "Hide necks", "Necks and harps" as today
def test_on_a_phone_the_sheet_opens_on_the_own_tab(tmp_path, monkeypatch):
    # 390×844, #necks-open: PANE["own"] set, document.documentElement.scrollWidth == 390
```

- [ ] **Step 2:** `T tests/test_viewer_rail_instruments.py` → FAIL (tabs `["Guitar", …]`).
- [ ] **Step 3: Implement.** In overlay.js `draw`: `if (ui.tab === "guitar") { if (guitar && guitar.own) {
  pane.dataset.inst = guitar.inst; guitar.draw(pane); } else guitarPane(pane, guitar); }`; the names come from one
  `const held = guitar && guitar.own ? guitar.full + " and harps" : null` read by `draw`, `headOf` and `unmark`.
- [ ] **Step 4:** the new file, `GUARD`, `T tests/test_viewer_overlay.py tests/test_viewer_overlay_sheet.py
  tests/test_viewer_necks.py tests/test_viewer_instruments_page.py` → PASS.
- [ ] **Step 5:** `CORPUS` (pages-*, page_whole.json, harmonica_pages*.jsonl, songbook_pages.jsonl, render.jsonl),
  `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the rail's first tab is the instrument played's own, drawn by its script`

### Task 4: On an own tab, the guitar's key neck heads Harmony (R1)

**Files:**
- Modify: `src/caracole/viewer/viewer.js:1350-1374,2651-2731` (`harmonyPane` and the comments that say where the
  key's neck goes)
- Test: `tests/test_viewer_harmony_tab.py:163-175`, `tests/test_viewer_rail_instruments.py`

**Interfaces:**
- Consumes: `ownRail()`, `helpers.kazoo.kazoo`.
- Produces: `harmonyPane` draws `overlay.keyNeck(keySpec(necks.s, necks.it))` when `data.keyScale && (necks.played
  || ownRail())`: on an own tab `necksAt()` is the guitar at its capo. The piano and the harmonica keep the key's
  neck at the head of the Guitar tab, none on Harmony.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_viewer_harmony_tab.py: the test renamed, its guitar and piano cases as they are, plus
def test_the_keys_neck_heads_harmony_but_on_the_piano_where_it_heads_the_guitars_necks(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    ...
    assert found["guitar"] == [None, "In the key of G (from the sheet).", "G scale"]
    assert found["piano"] == ["G scale", "In the key of A (from the sheet).", None]
    assert found["kazoo"] == [None, "In the key of A (from the sheet).", "G scale"]   # the guitar's, at its capo

# tests/test_viewer_rail_instruments.py
def test_on_an_own_tab_harmonys_key_neck_is_the_guitars_six_strings(tmp_path, monkeypatch):
    # CAPO_2, #inst=kazoo, Harmony tab: '#harmony .kn svg' has 6 '.nk-string';
    # its aria-label == "Em scale, tonic E marked"; the Pentatonic chip pressed renames it
    # "Em minor pentatonic, tonic E marked"
```

- [ ] **Step 2:** both → FAIL (`found["kazoo"][2] is None`).
- [ ] **Step 3: Implement** the one condition; rewrite the three comments.
- [ ] **Step 4:** `T tests/test_viewer_harmony_tab.py tests/test_viewer_rail_instruments.py`, `GUARD` (its
  `piano-harmony` scene holds the piano) → PASS.
- [ ] **Step 5:** `CORPUS`, `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): on an instrument's own tab the guitar's key neck heads Harmony`

### Task 5: The flute and the recorder draw in the rail

**Files:**
- Modify: `src/caracole/viewer/winds.js:229-362` (`wind(id)`: `panel` becomes `rail`; `fingeringOf`,
  `fingering` read `view.instrument.layout`), `src/caracole/viewer/viewer.css` (additions),
  `src/caracole/viewer/instruments.py` (the docstring's `tab` line), `docs/usage.md`
- Test: `tests/test_viewer_winds_page.py`, `tests/test_viewer_rail_instruments.py`

**Interfaces:**
- Consumes: `rail(view, pane, ui)`.
- Produces: the pane of the Flute and Recorder tabs, today's Settings block moved with its classes:
  `div.inst-panel` > `p.wd-head` (the entry's `about`), `div.wd-line` (Note names; `span.chips[data-f="wd-names"]`,
  chips `data-wind-chip="names-letters|names-solfege"`), on the recorder `div.wd-line` (Fingering;
  `data-f="wd-system"`, `recorder-baroque|recorder-german`), `div.wd-part` (`p.wd-title`, `div.wd-tones`),
  `ul.wl` > `li.wl-row.wd-row[data-chord]`, and with no key `p.hint` "No key, so no scale to finger.". A chip's
  click keeps the choice and calls `ui.again()`. Settings draw nothing for a wind (`#inst-panel` hidden).
- CSS added: `.necks .inst-panel { padding: calc(6px * var(--nk)) 0; }`, `.necks .inst-panel svg.wd { width:
  calc(26px * var(--nk)); }`, `.wd-head { flex-basis: 100%; margin: 0; color: var(--muted); font-size: .85em; }`.

- [ ] **Step 1: Write the failing tests** (the renamed ones of the table above, and)

```python
RAIL = PANEL.replace("document.getElementById('inst-panel')", "document.querySelector('#necks .inst-panel')")

def open_rail(b: Browser, name: str) -> None:
    choose(b, name)
    b.js("document.querySelector('#panel [data-close]').click()")
    if b.js("!document.getElementById('necks-open').hidden"):
        b.click("#necks-open")                      # below 1200 px: the phone's sheet
    assert b.wait("document.querySelector('#necks .inst-panel') !== null")

def test_the_settings_show_no_chart_on_a_wind(tmp_path):
    # Flute, then Recorder: #inst-panel hidden and childElementCount 0

# tests/test_viewer_rail_instruments.py
@pytest.mark.parametrize(("name", "tab"), [("Flute", "Flute"), ("Recorder", "Recorder")])
def test_the_wind_tabs_fit_at_1200_px(tmp_path, name, tab):
    # TABS_FIT == [[tab, True], ["Harmonica", True], ["Harmony", True]], and each tab's scrollWidth <= clientWidth
def test_a_songbook_goes_from_a_song_on_the_flute_to_the_guitars_necks(tmp_path):
    # two BookSongs, the first start="inst=flute": #song-1 tabs[0] == "Flute";
    # location.hash = "song-2": tabs[0] == "Guitar", svg.neck drawn
```

  In `test_the_flute_tab_fingers_the_keys_scale_and_each_chords_notes` the reads are `b.js(RAIL)` after
  `open_rail(b, "Flute")` at `**DESKTOP`; `letters["title"] == ["G scale"]`, the scale and tones against
  `fingered(FLUTE, …)`, `focused == "names-solfege"` and the kept chips exactly as today.

- [ ] **Step 2:** `T tests/test_viewer_winds_page.py tests/test_viewer_rail_instruments.py` → the edited and new
  ones FAIL (`#necks .inst-panel` is null).
- [ ] **Step 3: Implement.** The harmonica's `panel`, `line` and `again` stay until Task 6.
- [ ] **Step 4:** the two files, `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS`, `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the flute and the recorder draw in the rail, not in Settings`

### Task 6: The harmonica's harp is the rail's; nothing draws in Settings

**Files:**
- Modify: `src/caracole/viewer/viewer.js:788-803,846-882,1472-1488,2587-2599` (`view`, `drawInstruments`, `harpNow`,
  `chooseHarp`, `soundsNow`), `src/caracole/viewer/winds.js:3-36,56-227` (harmonica; the header comment),
  `src/caracole/viewer/instruments.js:21-46`, `src/caracole/viewer/page.py:1015,1136` (`#inst-panel` gone)
- Test: `tests/test_viewer_winds_page.py`, `tests/test_viewer_panels.py:484-521`,
  `tests/test_viewer_instruments_page.py:451-483`, `tests/test_viewer_harptab_browser.py:332-368`

**Interfaces:**
- Produces: `harpNow(): number | null` in viewer.js, `harmonicaTab`'s rule moved: null with no key or no harps
  for the mode, else `harpAt` when a harp was tapped, else `data.harpTabs[0]`, else `data.harps[mode][0][1]`,
  else 0; `harmonicaTab().chosen` is it. `view.harp` is it. `soundsNow()` ends `+ "|" + harpNow()`.
- Produces: `chooseHarp(offset)` draws the necks, then the strip and an open card when `partsOf()` is set.
- Produces (winds.js): the harmonica's `diagram` and `notes` play the harp `view.harp` (an offset; null: no
  picture). Its line `p.hp-harp` is `harpKeys[(tonic + offset) % 12] + " harp, " + ordinal + " position"`, and
  from the 3rd position on `", " + mode` where `data.harpRing`'s entry has one: the rule for an offset the
  header's list lacks, and the same words as today for one it has. `harmonica.panel`, `tabs`, `chosen`, the
  module's `harpAt`, `line`, `again` and the `panel` part of the registry are gone.
- The default harp changes on purpose, for a song with a kept harmonica tab alone: the card, the strip and the
  sound start on the tab's harp, as the rail does, where they started on the header line's first.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_winds_page.py)

```python
def test_no_instrument_draws_in_the_settings(tmp_path):
    # Harmonica, Flute, Recorder in turn: document.getElementById('inst-panel') === null
def test_a_harp_tapped_on_the_circle_is_the_one_the_card_the_strip_and_the_sound_follow(tmp_path):
    # SONG, "#inst=harmonica", DESKTOP; Harmonica tab; click '.hw-harp[data-offset="5"]'; card of D7:
    assert card == ["minor", "draw", "4-6", [4, 5, 6], "draw 4–6 (as Dm, minor substitute)", "C harp, 2nd position"]
    assert bare == [[p.kind, None if p.holes is None else "%d-%d" % p.holes] for p in on_c]   # harp.play(…, 0)
    assert heard == " ".join(f"{440 * 2 ** ((m - 69) / 12):.2f}" for m in harp.layout(0).draw[3:6])
def test_a_harp_the_header_doesnt_list_is_named_by_its_place_on_the_circle(tmp_path):
    # click '.hw-harp[data-offset="3"]' (the 4th position): '.hp-harp' == "Bb harp, 4th position, aeolian",
    # '.hp-text' == "not on this harp" for D7
def test_with_a_harmonica_tab_the_card_starts_on_the_tabs_harp(tmp_path):
    # build_viewer(SONG, harmonica=[{"name": "harmonica-1.txt", "href": "harmonica-1.txt", "harp": 0}]),
    # "#inst=harmonica": '.hp-harp' == "C harp, 2nd position"  (it was "G harp, 1st position")
```

  `test_a_chords_card_and_the_strip_show_its_holes` and `test_with_a_capo_the_harmonica_plays_the_key_the_song_sounds_in`
  pass untouched; the edits of the table above land here.

- [ ] **Step 2:** the files above → the new and edited ones FAIL.
- [ ] **Step 3: Implement.** `harpAt` and `harpNow` are declared above `view()`.
- [ ] **Step 4:** the four test files, `GUARD` (the Harmonica tab's scenes), `T tests/test_viewer_sound.py
  tests/test_viewer_harp.py tests/test_viewer_header.py` → PASS.
- [ ] **Step 5:** `CORPUS` (data/caracole/viewer/page.json moves with `#inst-panel`; pages-*, page_whole.json),
  `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the harmonica's harp is the rail's, and no instrument draws in Settings`

### Task 7: One variant mechanism in the pages

**Files:**
- Create: `tests/test_viewer_variants.py`
- Modify: `src/caracole/viewer/viewer.js:62-91,226-268,776-803,846-882,2827-2838` (state, `save`, `screenChoices`,
  `view`, `drawInstruments`, `exportLink` and `versionWords` at 270-300 and 600-610 for the variant's name, Reset all), `src/caracole/viewer/book.js:52-66,122-129,173-196`,
  `src/caracole/viewer/harptab.js:122`, `src/caracole/viewer/instruments.js` (header), `docs/usage.md`

**Interfaces:**
- Consumes: `data.winds.variants`, each entry's `variant`, `helpers.kazoo.kazoo(monkeypatch, variants=True)`.
- Produces (viewer.js): `state.variant` (by instrument id; never in the per-song record's reading);
  `variantNow(): [id, label, name, bottom] | null` (the one chosen for the instrument played, else its default);
  `setVariant(id)` (by hand: kept in `caracole-viewer-variant`, `render()`, then
  `document.dispatchEvent(new CustomEvent("caracole:variant", {detail: {inst, variant}}))`, `variant` null for
  the default; `setInst` dispatches it too, for the instrument chosen);
  `view.variant`: `{id, label, name, bottom}` frozen, or null; `ui.setVariant`.
- At load, for the instrument played: the address's `var` when the instrument has it, by `choiceOf`'s rule
  against the kept record's entry (on a reload or Back the browser's wins); then, where `startInst` is applied,
  the `var` the song's `start` names for it. Reset all puts back the start's, else leaves the player's.
- `save()` keeps `var` as Global Constraints say; `chosen` also holds when `startVar !== null` and the variant
  played is another. `screenChoices` sets `var` under the same rule. `soundsNow()` ends with the variant's id.
- Easy keys: with a variant whose `bottom` is an integer, each `[tonic, name]` of the table is read as
  `at = (tonic + bottom) mod 12`, named `data.keyNames[mode][at]`; the hint names the instrument with the
  variant's name ("…on the kazoo in A."). Export PDF's title names it too ("Export PDF: B Major, Kazoo in A"; the
  settings' head line is gone, amended 2026-12-01).
- book.js: `SCREEN` gains `"var"`; `playerVar` beside `player`, read from `pvar` where the address has one (an
  empty one: the default), else from `var`; on a song with an instrument of its own, wherever `notePlayer` writes
  `player` it writes `pvar` too (empty for the default), and a step from that song carries `var = playerVar` as
  it carries `inst = player`, `pvar` leaving the address with `player`; `caracole:variant` sets `playerVar`.
- harptab.js carries `"var"` with `py`, `trad`, `inst`.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_variants.py; `VAR = "document.querySelector('#necks
  .kz-var').textContent"`, `KEPT = "localStorage.getItem('caracole-viewer-variant')"`)

```python
def test_the_default_variant_is_played_and_the_address_names_none(tmp_path, monkeypatch):
    # "#inst=kazoo": VAR == "in B", location.hash == "#inst=kazoo"
def test_a_variant_chosen_is_kept_for_every_page_and_in_the_address(tmp_path, monkeypatch):
    # click [data-var=a]: VAR "in A", hash "#inst=kazoo&var=a", KEPT '{"kazoo":"a"}',
    # activeElement.dataset.var == "a"; another song's page opened at "#inst=kazoo": "in A", "var=a" in its hash
def test_on_a_reload_the_browsers_variant_wins_over_the_address(tmp_path, monkeypatch):
    # open "#inst=kazoo&var=a" (named: "in A"); click b; set the hash back to var=a; reload: "in B"
def test_an_unknown_variant_in_the_address_or_the_browser_is_the_default(tmp_path, monkeypatch):
    # "#inst=kazoo&var=zz": "in B", "var" not in hash; KEPT set to '{"kazoo":"zz"}', reload: "in B"
def test_a_variant_belongs_to_its_instrument(tmp_path, monkeypatch):
    # KEPT '{"kazoo":"a"}', "#var=a" on the guitar: no "var" in the hash; choose Kazoo: "in A", "var=a"
def test_served_in_its_sandbox_the_address_keeps_the_variant(tmp_path, monkeypatch):
    # test_served_in_its_sandbox_the_address_keeps_the_instrument's pattern: after reload, hash "#inst=kazoo&var=a"
def test_reset_everything_keeps_the_players_variant(tmp_path, monkeypatch):
def test_easy_keys_are_counted_from_the_variants_lowest_note(tmp_path, monkeypatch):
    # SONG (in C), kazoo in B (71): the Easy row's chips are B, E (ionian); in A (69): A, D;
    # '#easy-hint' == "Keys that sit well on the kazoo in A. Each transposes the song there."
def test_export_pdfs_title_names_the_variant(tmp_path, monkeypatch):  # '#export, #export-fold' title ends ", Kazoo in A"
def test_a_link_to_another_page_of_the_song_and_the_export_take_the_variant_on(tmp_path, monkeypatch):
    # from a file: '#export-cmd' contains "inst=kazoo&var=a"; a versions list link's href ends "inst=kazoo&var=a"
@pytest.mark.parametrize("where", ["file", "served"])
def test_a_songbook_song_on_its_own_variant_opens_on_it_and_the_next_on_the_players(tmp_path, monkeypatch, where):
    # test_the_song_after_one_on_its_own_instrument_is_on_the_players_again's pattern: three songs, the second
    # start="t=0&inst=kazoo&var=b"; on song 1 the player chooses Kazoo, then A; song 2: "in B", its hash holding
    # "var=b", "player=kazoo" and "pvar=a", and the same after a reload; song 3: "in A", "var=a" in the hash,
    # neither "player" nor "pvar"; back on song 1: "in A"
def test_a_served_songbook_carries_the_variant_from_song_to_song(tmp_path, monkeypatch):
    # no start: "#song-1=&inst=kazoo&var=a", then song 2: "in A", "var=a" in the hash
def test_a_harmonica_tabs_page_takes_the_variant_back_to_its_sheet(tmp_path):
    # harmonica-1.html#inst=whistle&var=c: 'a.back' href ends "inst=whistle&var=c" (no script reads it there)
```

- [ ] **Step 2:** `T tests/test_viewer_variants.py` → FAIL (`var` never written).
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** the file, `T tests/test_viewer_instruments_page.py tests/test_viewer_songbook_browser.py
  tests/test_viewer_harptab_browser.py tests/test_viewer_necks.py`, `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS`, `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): an instrument's variant, kept as the instrument is`

### Task 8: The whistles' chart and keys, on both sides

The whistles are in the data and the Songbooks tab's menu from here, and drawn from Task 9: until then a page
set on one opens on the guitar (the viewer offers an instrument only once a script draws it).

**Files:**
- Modify: `src/caracole/viewer/winds.py` (chart, functions, `fingering_data`, docstring with the sources of
  design.md §4.2), `src/caracole/viewer/instruments.py` (`WHISTLE`, `LOW_WHISTLE`, `EASY`, `easy_names`),
  `src/caracole/library_assets/sync-words.js:186-187`, `src/caracole/commands/songbook.py:181-184` (the help),
  `…/viewer/winds/Winds.kt`, `…/viewer/shapes/Instruments.kt`, `…/core/sync/Take.kt:258-259`, `docs/usage.md`
- Test: `tests/test_viewer_winds.py`, `tests/test_viewer_instruments.py`,
  `tests/test_conformance_viewer_shapes.py`, Kotlin `WindsTest`, `InstrumentsTest`, `TakeTest`

**Interfaces:**
- Produces (winds.py): `WHISTLE_HOLES = ("L1", "L2", "L3", "R1", "R2", "R3")`; `WHISTLE_HARD = 24`;
  `_WHISTLE_CHART: tuple[tuple[str, ...], ...]` (25 entries, design.md §4.2, the standard fingering first, `" +"`
  overblown); `Fingering.over: bool = False`, and `text` ends `"+"` when it is;
  `whistle_fingerings(offset: int) -> list[Fingering]` (none outside 0 to 24);
  `whistle_note(bottom: int, pc: int) -> int` (the lowest note at or above `bottom` of that pitch class);
  `fingering_data()["whistle"] == {"holes": [...], "chart": [[text, …] × 25], "hard": 24}`, after `"solfege"`.
- Produces (instruments.py): `WHISTLE = Instrument("whistle", "Tin whistle", "wind", capo=False,
  voice="whistle", easy="whistle", tab="Whistle", layout="whistle", variants=…, variant="d", about="Tin whistle,
  six holes, in the key you choose: its lowest note names it.")`; `LOW_WHISTLE = Instrument("low-whistle", "Low
  whistle", "wind", capo=False, voice="low-whistle", easy="whistle", layout="whistle", variants=…, variant="d",
  about="Low whistle: the tin whistle's fingerings, lower, in the key you choose.")`, both after `RECORDER`;
  `EASY["whistle"] = ((0, 5), (2, 9))`;
  `easy_names(inst: Instrument, variant: str | None = None) -> list[str]`: the table's easy major keys then its
  minor ones by name, counted from the variant's `bottom` where it has one (`["D", "G", "Em", "Bm"]`).
- sync-words.js `INSTRUMENTS` gains `whistle: "tin whistle", "low-whistle": "low whistle"`; Take.kt's
  `INSTRUMENTS` the two ids.
- Kotlin: `Winds.whistleFingerings(offset)`, `Winds.whistleNote(bottom, pc)`, `fingeringData()`'s `whistle`;
  `Instruments.easyNames(inst, variant)`; all from winds.json and instruments.json.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_winds.py)

```python
def test_the_tin_whistles_keys_and_the_low_whistles():
    assert [(v.id, v.label, v.name, v.bottom) for v in WHISTLE.variants] == [
        ("c", "C", "in C", 72), ("d", "D", "in D", 74), ("eb", "Eb", "in Eb", 75), ("f", "F", "in F", 77),
        ("g", "G", "in G", 79), ("a", "A", "in A", 69), ("bb", "Bb", "in Bb", 70)]
    assert [(v.id, v.bottom) for v in LOW_WHISTLE.variants] == [
        ("c", 60), ("d", 62), ("eb", 63), ("e", 64), ("f", 65), ("g", 67)]
    assert WHISTLE.variant == LOW_WHISTLE.variant == "d"

@pytest.mark.parametrize(("offset", "texts"), [
    (0, ["xxxxxx"]), (1, ["xxxxxh"]), (2, ["xxxxxo"]), (3, ["xxxxho"]), (4, ["xxxxoo"]), (5, ["xxxooo"]),
    (6, ["xxhooo"]), (7, ["xxoooo"]), (8, ["xhoooo"]), (9, ["xooooo"]), (10, ["oxxooo", "hooooo"]),
    (11, ["oooooo", "ooooox"]), (12, ["oxxxxx+"]), (14, ["xxxxxo+"]), (20, ["xhoooo+"]), (22, ["hooooo+"]),
    (23, ["oooooo+", "ooooox+"]), (24, ["oxxxxx+"])])
def test_the_whistles_chart_by_semitones_above_its_lowest_note(offset, texts):
    assert [f.text for f in whistle_fingerings(offset)] == texts

def test_the_second_octave_is_the_first_overblown_but_its_tonic_and_its_flat_seventh():
    for offset in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11):
        assert whistle_fingerings(offset + 12)[0].text == whistle_fingerings(offset)[0].text + "+"
    assert whistle_fingerings(22)[0].chart == "h--|--- +"    # the half hole, never -2-|---

def test_a_note_below_the_lowest_or_past_two_octaves_has_no_fingering():
    assert whistle_fingerings(-1) == whistle_fingerings(25) == []

def test_a_note_is_placed_at_or_above_the_whistles_lowest():
    assert (whistle_note(74, 2), whistle_note(74, 0), whistle_note(72, 0), whistle_note(62, 7)) == (74, 84, 72, 67)

def test_a_whistle_plays_well_in_its_own_key_the_fourth_above_and_their_relative_minors():
    assert easy_names(WHISTLE) == ["D", "G", "Em", "Bm"] and easy_names(WHISTLE, "c") == ["C", "F", "Dm", "Am"]
    assert easy_names(LOW_WHISTLE, "g") == ["G", "C", "Am", "Em"]

def test_the_fingering_data_carries_the_whistles_chart_once():
    w = fingering_data()["whistle"]
    assert w["holes"] == list(WHISTLE_HOLES) and w["hard"] == 24 and len(w["chart"]) == 25
    assert w["chart"][10] == ["oxxooo", "hooooo"]

def test_what_the_instruments_add_to_every_page_is_small():
    data = data_of(build_viewer(IN_G))
    assert len(json.dumps(data["winds"], separators=(",", ":"))) < 5_000
    assert not {"whistleFits", "panForms", "panKeys"} & set(data)
```

  Kotlin: `WindsTest.theWhistlesChartIsWindsPys` (the `whistle_fingerings_of` and `whistle_notes_of` records
  `winds_records` gains), `InstrumentsTest.aWhistlePlaysWellInItsOwnKey`; the two literal edits of the table.

- [ ] **Step 2:** `T tests/test_viewer_winds.py tests/test_viewer_instruments.py tests/test_sync_words.py` → FAIL.
- [ ] **Step 3: Implement** both sides.
- [ ] **Step 4:** the three files, `T tests/test_conformance_viewer_shapes.py`, `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS` (instruments.json, winds.json, instruments.jsonl, winds.jsonl, version.jsonl,
  songbook/tab.jsonl, web/library_page.json, pages-*, page_whole.json, songbook_pages.jsonl, render.jsonl),
  `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the whistles' chart by offset, and the keys they come in`

### Task 9: The whistles drawn: the rail, the card, the strip

**Files:**
- Modify: `src/caracole/viewer/winds.js` (the whistle's holes, `fingeringOf`, `notesOf`, `scaleOf`, the key
  chips, registration), `src/caracole/viewer/viewer.css` (additions), `src/caracole/viewer/instruments.py`
  (`LOW_WHISTLE.tab`, Step 3), `docs/usage.md`
- Test: `tests/test_viewer_winds_page.py`, `tests/test_viewer_rail_instruments.py`,
  `tests/test_viewer_instruments_page.py:36,93`, `tests/test_viewer_panels.py:459`

**Interfaces:**
- Consumes: `view.variant`, `ui.setVariant`, `data.winds.whistle`, `data.easy.whistle`.
- Produces: for `layout === "whistle"`, a chord's root is `bottom + (root − bottom) mod 12` and each tone that
  plus its step of `windForms`; the scale starts at `bottom + (tonic − bottom) mod 12`; a note's fingering is
  `chart[note − bottom][0]`, none outside the chart. `svg.wd` draws six holes (`data-key` L1 to R3; a half hole
  `path.wd-half`), `text.wd-over` "+" where the fingering ends "+", `data-fingering` the chart's text,
  `data-note` the note as it sounds. A tone with no fingering: its name and `span.wd-out` "out of range"; one at
  `hard` or above: `span.wd-out` "hard".
- Produces: the tab's `div.wd-line` "Key": `span.chips[data-f="var"]`, a chip a variant
  (`data-wind-chip="var-<id>"`, its label, `aria-pressed`), `small` "fits" on each whose table holds the song's
  key: some `[t]` of `data.easy.whistle[mode]` equals `(tonic − bottom) mod 12`; none with no key.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_winds_page.py; `SONG` is in G)

```python
def whistled(bottom: int, notes: list[int]) -> list[list]:
    return [[n, found[0].text if (found := whistle_fingerings(n - bottom)) else None] for n in notes]

def test_the_whistle_tab_fingers_the_keys_scale_on_six_holes(tmp_path):
    # Tin whistle, DESKTOP: tabs ["Whistle", "Harmonica", "Harmony"]; RAIL["scale"] notes and fingerings ==
    assert scale == [[79, "xxxooo"], [81, "xxoooo"], [83, "xooooo"], [84, "oxxooo"], [86, "oxxxxx+"],
                     [88, "xxxxxo+"], [90, "xxxxoo+"], [91, "xxxooo+"]]
    # each svg has 6 [data-key] holes; the overblown ones a '.wd-over' reading "+"
def test_a_whistle_key_chosen_in_the_rail_refingers_every_note(tmp_path):
    # click [data-wind-chip="var-g"]: scale fingerings ["xxxxxx", "xxxxxo", "xxxxoo", "xxxooo", "xxoooo",
    # "xooooo", "oooooo", "oxxxxx+"], first note 79; hash "#inst=whistle&var=g"; focus on the chip pressed
def test_the_whistles_that_play_the_songs_key_well_are_marked(tmp_path):
    assert fits == {"C": "", "D": "fits", "Eb": "", "F": "", "G": "fits", "A": "", "Bb": ""}
def test_each_chords_notes_are_fingered_from_the_whistles_lowest(tmp_path):
    # every row == whistled(74, [whistle_note(74, chord.root) + s for s in chord_steps(chord)])
def test_a_note_past_two_octaves_is_named_with_no_chart_and_the_top_one_is_hard(tmp_path):
    # a sheet with [C9] and [C#m9] on the D whistle: C9's last tone (offset 24) '.wd-out' == "hard";
    # C#m9's last (offset 25): no '[data-key]' in its svg, '.wd-out' == "out of range"
def test_a_whistles_card_and_strip_show_its_notes(tmp_path):
    # "#inst=whistle": the card of Em: svg.wd data-fingering == whistled(74, [76, 79, 83]); strip '.wd-names' "E G B"
def test_a_sheet_with_no_key_draws_a_whistle_tab_with_no_scale(tmp_path):
    # NO_KEY: tabs ["Whistle", "Harmonica"]; no '.wd-part', no '.wd-row', no "fits";
    # '.hint' == "No key, so no scale to finger."; the Harmonica tab then shows '.hw-none'
def test_the_low_whistle_keeps_its_own_key(tmp_path):
    # KEPT '{"whistle":"g"}': Low whistle chosen: "var" not in hash, the scale's first note 67 ("xxxooo")
def test_no_sideways_scroll_at_390_px_on_the_whistle_sheet(tmp_path):
    # the sheet open on Tin whistle: scrollWidth == 390; every '#necks .chip' at least 44 px tall
```

  `test_the_wind_tabs_fit_at_1200_px` gains `("Tin whistle", "Whistle")` and `("Low whistle", "Low whistle")`.

- [ ] **Step 2:** the file → FAIL ("Tin whistle" is not in the menu).
- [ ] **Step 3: Implement**, then settle the low whistle's tab: run `T
  "tests/test_viewer_rail_instruments.py::test_the_wind_tabs_fit_at_1200_px"`; if the `Low whistle` case fails
  (the name wider than its tab), set `LOW_WHISTLE.tab = "Low wh."` and that case's expected tab to `"Low wh."`.
- [ ] **Step 4:** the files of this task, `T tests/test_viewer_instruments_page.py tests/test_viewer_panels.py`
  (their `NAMES` cases run on the whistles too), `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS`, `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the tin whistle and the low whistle, fingered in the key you choose`

### Task 10: The whistles heard

**Files:**
- Modify: `src/caracole/viewer/strum.js:86-98` (`VOICES` and the comment above it)
- Test: `tests/test_viewer_sound.py`

**Interfaces:**
- Produces: `VOICES.whistle` (kind `blow`, `gap: 0.12`, `breath: 0.04`, `vibrato: 0`, brighter than the
  recorder: five partials) and `VOICES["low-whistle"]` (kind `blow`, `gap: 0.12`, `attack: 0.08`, softer: four
  partials), after `recorder`. The notes are the whistle's own (`sounds` 0).

- [ ] **Step 1: Write the failing tests**

```python
@in_chromium
def test_a_whistles_chord_sounds_note_after_note_at_its_keys_pitch(tmp_path):
    # a sheet in G with [G] and [D], "#inst=whistle", tap [G]: dataset.heard == "783.99 987.77 1174.66"
    # (G5 B5 D6); "#inst=low-whistle": "392.00 493.88 587.33" (G4 B4 D5);
    # tap [D]: "587.33 739.99 880.00" on the D whistle (D5 F#5 A5), and with "&var=g" "1174.66 1479.98 1760.00"
    # (D6 F#6 A6: the first D at or above G5)
```

  and the voices list of the table above.

- [ ] **Step 2:** → FAIL (the voices list). **Step 3:** implement. **Step 4:** `T tests/test_viewer_sound.py`,
  `GUARD` → PASS. **Step 5:** `CORPUS`, `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the whistles' voices`

### Task 11: A version and a setting carry the variant

**Files:**
- Modify: `src/caracole/viewer/version.py:69-128,142-163,205-224,296-378` (`Version`, `Setting`, the address,
  the label, `setting_problem`, `in_setting`), `…/viewer/version/Versions.kt` (and its `Version`),
  `…/core/songbooks/Songbooks.kt:29-30` (`Setting`)
- Test: `tests/test_viewer_version.py`, `tests/test_conformance_viewer_version.py`, Kotlin `VersionsTest`

**Interfaces:**
- Produces: `Version(…, inst: str | None = None, variant: str | None = None)`, hashed with it;
  `Setting(key, mode, capo, instrument, variant=None)`, true when any part is set;
  `played_words(v: Version) -> str`: `instrument_words` of the instrument, then, where it has variants, a space
  and the variant's name ("tin whistle in D" for none named); `instrument_words(inst)` is unchanged;
  `_label` ends `played_words(v)`; `version_from_query` reads `var` for the `inst` of the same address (None for
  an id it lacks or no such instrument; the default's id is kept, as named); `version_query` writes `var` after
  `inst`;
  `setting_problem(key=None, mode=None, capo=None, instrument=None, variant=None)`, two new answers:
  `f"variant goes with an instrument that has variants ({ids}), got instrument {instrument!r}"` and
  `f"variant must be one of {ids} for {instrument}, got {variant!r}"`;
  `in_setting`: the setting's variant with its instrument (None where it names none), else the own version's;
  another instrument drops the own version's variant. `KeyVersion`, `key_version` and `version_entry` keep no
  variant. A songbook's song that names its variant so starts its page there (`var=` in its `start`), whatever
  variant the player keeps; one that names the instrument alone starts on the player's.
- Kotlin: `Version(…, val inst: String? = null, val variant: String? = null)`, `Setting(…, val variant: String?
  = null)`, `Versions.playedWords(v)`, `settingProblem(key, mode, capo, instrument, variant = null)`.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_version.py)

```python
def test_a_version_reads_and_writes_its_variant_after_its_instrument():
    v = version_from_query("inst=whistle&var=c")
    assert (v.inst, v.variant) == ("whistle", "c") and version_query(v) == "inst=whistle&var=c"

@pytest.mark.parametrize("query", ["inst=whistle&var=zz", "var=c", "inst=flute&var=c", "inst=guitar&var=c",
                                   "inst=low-whistle&var=a"])
def test_an_unknown_variant_or_one_with_no_such_instrument_is_none(query):
    assert version_from_query(query).variant is None and "var" not in version_query(version_from_query(query))

def test_a_version_on_an_instrument_with_variants_names_the_one_it_plays():
    assert version_label(Version(inst="whistle", variant="c"), G, 0) == "G Major, tin whistle in C"
    assert version_label(Version(inst="whistle"), G, 0) == "G Major, tin whistle in D"       # none named: its default
    assert version_label(version_from_query("inst=whistle&var=d"), G, 0) == "G Major, tin whistle in D"
    assert played_label(Version(inst="low-whistle", variant="g"), None, 0) == "As written, low whistle in G"
    assert version_label(Version(inst="flute"), G, 0) == "G Major, flute" and instrument_words(WHISTLE) == "tin whistle"

def test_a_setting_may_name_a_variant_of_its_instrument():
    assert setting_problem(instrument="whistle", variant="c") is None
    assert setting_problem(variant="c").startswith("variant goes with an instrument that has variants (whistle, low-whistle")
    assert setting_problem(instrument="flute", variant="c").endswith("got instrument 'flute'")
    assert setting_problem(instrument="whistle", variant="zz") == \
        "variant must be one of c, d, eb, f, g, a, bb for whistle, got 'zz'"
    assert setting_problem(instrument="whistle", variant=1).endswith("got 1")

def test_a_setting_plays_the_song_on_its_variant():
    assert in_setting(Version(), Setting(instrument="whistle", variant="c"), G, 0) == Version(inst="whistle", variant="c")
    assert in_setting(Version(), Setting(instrument="whistle"), G, 0) == Version(inst="whistle")
    own = Version(inst="whistle", variant="c")
    assert in_setting(own, Setting(capo=0), G, 0).variant == "c"
    assert in_setting(own, Setting(instrument="low-whistle"), G, 0) == Version(inst="low-whistle")

def test_my_version_keeps_no_variant():
    entry = version_entry(Version(inst="whistle", variant="c"), "{key: G}\n[G]la [C]la [D]la\n", key=G, capo_sheet=0)
    assert "inst=whistle" in entry and "var" not in entry
    assert key_version("key=G&inst=whistle&var=c").inst == "whistle"
```

- [ ] **Step 2:** → FAIL (`Version` takes no `variant`). **Step 3:** implement both sides; the generator's rows
  as the table above says. **Step 4:** `T tests/test_viewer_version.py tests/test_conformance_viewer_version.py
  tests/test_songbook.py tests/test_render.py -m "not slow"` → PASS.
- [ ] **Step 5:** `CORPUS` (data/caracole/viewer/version.json, version.jsonl), `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): a version and a setting name the variant of their instrument`

### Task 12: A song's variant in a songbook

**Files:**
- Modify: `src/caracole/songbook.py:133,334-370,417` (`_SETTING_KEYS`, `check_setting`, `_song_of`, `_item`, the
  words that list a song's parts), `src/caracole/peer_sync.py:464-473` (`songbook_value`),
  `src/caracole/songbook_section.py:84,183-197`, `src/caracole/commands/songbook.py:176-213,356-360`,
  `src/caracole/web/songbooks.py:191-226`, `src/caracole/library_assets/songbooks.js:240-245,796-861`,
  `…/core/songbooks/Songbooks.kt:346-363`, `…/core/sync/Take.kt:233-282`,
  `…/server/songbooks/SongbookEntries.kt:83`, `…/server/songbooks/SongbookRunner.kt:151-180,329-344,384`,
  `…/server/routes/SongbookRoutes.kt:279-320`, `…/server/page/SongbookSection.kt:83,166`, `docs/usage.md`
- Test: `tests/test_songbook.py`, `tests/test_commands_songbook.py`, `tests/test_songbook_section.py`,
  `tests/test_songbooks_tab.py`, `tests/test_web_songbooks.py`, `tests/test_peer_sync.py`,
  `tests/test_viewer_songbook_browser.py`, the songbook and sync generators, Kotlin `TakeTest`

**Interfaces:**
- Consumes: Task 11's `Setting.variant`, `setting_problem`, `played_words`.
- Produces: songbooks.toml `{ song = "…", instrument = "whistle", variant = "c" }`, its members written in the
  order song, key, mode, capo, instrument, variant; `check_setting(key=None, mode=None, capo=None,
  instrument=None, variant=None, *, where=…)`; `songbook_value` gives `variant` after `instrument` when set (a
  songbook with none keeps its value, so its digest);
  `caracole songbook set NAME SONG --variant V`: with `--instrument` naming another instrument than the old one
  and no `--variant`, the old variant goes; alone, it is the old instrument's;
  the tab's `instruments` rows `[id, name, capo, [[variant id, variant name], …]]`, and `at["variant"]`: the id
  played (the default's when none is named; null for an instrument with none);
  the chip's form: after Instrument, a menu named for the instrument chosen (`select[name=variant]`, its options
  the variants' names), only while that instrument has variants, rebuilt as the instrument changes on its
  default; it posts `variant` and, with it, `instrument`, when either changed;
  `POST /songbook/set` reads `variant` and queues `--variant V` after `--instrument I`;
  the command's `_setting_line` and the route's job title say "on the tin whistle in C".
- Kotlin: the same in `Songbooks.stored` and `book`, `Take.SETTING_PARTS` and `settingProblem` (each
  instrument's variant ids beside `INSTRUMENTS`), `SongbookRunner` (`--variant` in `VALUED`), the route and the
  section.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_songbook.py
def test_a_song_may_name_the_variant_of_its_instrument(tmp_path):
    # load '{ song = "A - B", instrument = "whistle", variant = "c" }': Setting(instrument="whistle", variant="c");
    # set_song_setting writes 'instrument = "whistle", variant = "c"' in that order, comments kept
@pytest.mark.parametrize(("entry", "why"), [
    ('variant = "c"', "variant goes with an instrument that has variants"),
    ('instrument = "flute", variant = "c"', "variant goes with an instrument that has variants"),
    ('instrument = "whistle", variant = "zz"', "variant must be one of c, d, eb, f, g, a, bb for whistle")])
def test_a_variant_its_instrument_lacks_is_refused_in_words(tmp_path, entry, why):   # SongbookFileError, match=why
def test_a_songbooks_song_on_a_variant_starts_its_page_there(conn, cfg):  # _start(entry).endswith("inst=whistle&var=c")

# tests/test_commands_songbook.py
def test_set_variant_keeps_it_beside_the_instrument(...):
    # set --instrument whistle --variant c: the file has both; stdout "…: on the tin whistle in C";
    # "In the songbook: G Major, tin whistle in C"
def test_another_instrument_drops_the_variant(...):       # then --instrument flute: no 'variant' in the file
def test_a_variant_alone_is_the_songs_instruments(...):   # then --instrument whistle; --variant g: variant = "g"
def test_a_variant_no_instrument_takes_is_refused(...):   # --variant c on a guitar song: exit 1, "variant goes with"

# tests/test_songbook_section.py
def test_each_instrument_lists_its_variants_and_a_song_says_the_one_it_plays(conn, cfg):
    rows = {r[0]: r for r in data["instruments"]}
    assert rows["guitar"] == ["guitar", "Guitar", True, []] and rows["whistle"][3][0] == ["c", "in C"]
    assert at["inst"] == "whistle" and at["variant"] == "c"       # and "d" for a whistle song naming none

# tests/test_songbooks_tab.py (browser)
def test_a_songs_chip_offers_the_variants_of_its_instrument(...):
    # Instrument "Tin whistle": a menu labelled "Tin whistle" with "in C" … "in Bb", "in D" chosen;
    # "in C" then Play here posts instrument=whistle&variant=c; Instrument "Guitar": no select[name=variant]

# tests/test_web_songbooks.py
def test_the_setting_form_queues_the_variant(...):   # argv ends [..., "--instrument", "whistle", "--variant", "c", …]
# and ({"song": …, "instrument": "whistle", "variant": "zz"}, 400, "variant must be one of") in the refusals' cases

# tests/test_peer_sync.py
def test_a_songbooks_variant_is_part_of_its_unit_and_one_with_none_keeps_its_value(…):
    assert songbook_value(plain) == {"name": "Campfire", "songs": [["A - B", {"instrument": "ukulele"}]]}
    assert songbook_value(whistled)["songs"][0][1] == {"instrument": "whistle", "variant": "c"}
    # a take of the second writes 'variant = "c"' into songbooks.toml and the unit's digest is the other side's

# tests/test_viewer_songbook_browser.py
def test_a_songbook_song_set_on_a_whistle_in_c_opens_on_it_and_the_next_on_the_players(tmp_path):
    # BookSong(start="inst=whistle&var=c"), then one with none, the player on the guitar: song 1's key chip C
    # pressed; song 2: tabs[0] == "Guitar"
```

  Kotlin `TakeTest`: `{"instrument": "whistle", "variant": "c"}` makes a setting; `{"variant": "c"}` and
  `{"instrument": "whistle", "variant": "zz"}` answer Python's two messages.

- [ ] **Step 2:** → FAIL. **Step 3:** implement both sides.
- [ ] **Step 4:** the test files above → PASS.
- [ ] **Step 5:** `CORPUS` (songbook/{writers,writers_entries,entries,tab,routes,routes_runner}.jsonl and their
  fixtures, sync/{values,documents,take}.jsonl with `dense`, web/library_page.json, viewer/songbook_pages.jsonl),
  `KOTLIN`, `SUITE`; then `CARACOLE_ANDROID_E2E=1 nix develop -c pytest -q -n 0 tests/test_android_e2e.py`.
- [ ] **Step 6: Commit** `feat(songbook): a song's variant of its instrument, in the file, the tab and a sync`

### Task 13: A caracole that doesn't know an instrument or a variant leaves the songbook, in words (R9)

Keeping the unit and dropping the unknown part is not safe: the phone makes a songbook's value again from what
it stores (`Documents.songbookValue`), so its digest would no longer be the computer's, the take would record no
agreement, and the next sync would give the phone's poorer copy back. So the unit is left, with why; the released
phone does this today (`Take.takeSongbook`), and this task pins it on both sides.

**Files:**
- Modify: `tests/test_conformance_sync.py:398` (`TAKES`), `docs/usage.md` (the sync's "left as it was" cases),
  `android/AGENTS.md` (Syncing on the phone)
- Test: `tests/test_peer_sync.py`, `tests/test_commands_peer.py`, Kotlin `TakeTest`

**Interfaces:**
- Consumes: `apply_units`, `Take.applyUnits`; no code changes unless a test below fails.
- Produces: three cases of take.jsonl under the rule "whole or nothing: a document the take can't read left":
  `songbook_newer_part`, `songbook_newer_instrument`, `songbook_newer_variant`.

- [ ] **Step 1: Write the tests**

```python
# tests/test_peer_sync.py
@pytest.mark.parametrize(("parts", "why"), [
    ({"instrument": "ukulele", "tuning": "dgbe"}, "its entry can't be read (TypeError"),
    ({"instrument": "theremin"}, "a setting: instrument must be one of guitar, ukulele"),
    ({"instrument": "whistle", "variant": "zz"}, "a setting: variant must be one of c, d, eb")])
def test_a_songbook_from_a_newer_caracole_is_left_in_words_and_nothing_of_it_is_kept(conn, cfg, parts, why):
    # this side holds the songbook "Campfire" with one plain song; the other's has that song with `parts`,
    # and a new songbook "Other" beside it
    assert done.left == [("songbook/campfire", ANY)] and done.left[0][1].startswith(why)
    assert done.taken == ["songbook/other"]
    assert songbooks_file(cfg.library_dir).read_text() == before_but_for_other
    assert library_state(conn, overrides, books)["songbook/campfire"].digest == digest_before

# tests/test_commands_peer.py
def test_a_songbook_this_caracole_cant_read_is_left_said_and_the_sync_ends_well(...):
    # exit 0; stdout has "Left as it was: songbook Campfire: a setting: instrument must be one of"
```

  Kotlin `TakeTest.aSongbookFromANewerCaracoleIsLeftInWords`: the same three, `left` with Python's words, the
  stored songbook as it was, `Units.libraryState(db)`'s digest of it unchanged.

- [ ] **Step 2:** run them. Expected: PASS at once where the code already refuses (the instrument, the unknown
  part); a failure is a bug to fix in `_apply` or `takeSongbook` before going on.
- [ ] **Step 3:** `CORPUS` (sync/take.jsonl and its three fixtures), `KOTLIN` (SyncReplay), `SUITE`.
- [ ] **Step 4: Commit** `test(sync): a songbook from a newer caracole is left as it was, in words`

### Task 14: A whistle's PDF and export name its key

**Files:**
- Modify: `src/caracole/pdf_text.py:117-190,246-280` (`pdf_text`, `_instrument_lines`, the docstring),
  `src/caracole/render.py:1308-1331,1368-1382,1839-1853` (`on_the_guitar`, `export_version`,
  `ExportSheet.entry`, `_version_text`), `…/server/routes/ExportSheet.kt:61-72,116-125`, `docs/usage.md`
- Test: `tests/test_pdf_text.py`, `tests/test_render.py`, `tests/test_web_export.py`,
  `tests/test_songbook_render.py`, `tests/test_conformance_export.py`

**Interfaces:**
- Consumes: `Version.variant`, `instruments.named`, `instruments.easy_names`.
- Produces: `pdf_text(…, instrument=GUITAR, variant: str | None = None, diagrams=True)`: the subtitle names
  `named(instrument, variant)`; for a wind with variants the lines start `"Plays well in C, F, Dm, Am"`, then
  the scale line; `_version_text` passes `v.variant`;
  `on_the_guitar(v)` drops the variant with the instrument; `export_version`: an address naming `inst` and none
  of the version is the own version on that instrument and the variant it names;
  `ExportSheet.entry(v)` is the entry of `v` without its variant, on both its paths.
- An export is named by its label: `sheet (G Major, tin whistle in C).pdf`, and two whistle keys keep two
  records. Kotlin `ExportSheet.label`, `entry` and `Exports.version` alike.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_pdf_text.py
def test_a_whistles_pdf_names_its_key_and_the_keys_it_plays_well_then_the_scale():
    lines = on("whistle", variant="c").splitlines()
    assert "{subtitle: The Placeholders · Tin whistle in C · Key A}" in lines and "{diagrams: off}" in lines
    assert lines[lines.index("Plays well in C, F, Dm, Am") + 1] == "A major scale: A B C# D E F# G# A"
    assert "Plays well in D, G, Em, Bm" in on("whistle").splitlines()
    assert "{subtitle: The Placeholders · Low whistle in D · Key A}" in on("low-whistle").splitlines()

# tests/test_render.py
def test_an_export_on_a_whistle_is_named_for_its_key_and_two_keys_keep_two_files(conn, cfg, ...):
    # render_version of Version(inst="whistle", variant="c") and of Version(inst="whistle"):
    # "sheet (G Major, tin whistle in C).pdf", "sheet (G Major, tin whistle in D).pdf"; two entries in the record,
    # the first's "query" ending "inst=whistle&var=c"
def test_an_exports_address_carries_the_variant():
    assert export_version("inst=whistle&var=c", Version(t=2)) == Version(t=2, inst="whistle", variant="c")
def test_the_songs_own_pdf_is_the_guitars_whatever_the_variant():
    assert on_the_guitar(Version(t=1, inst="whistle", variant="c", at={0: 1})) == Version(t=1)
def test_make_this_my_version_keeps_no_variant(conn, cfg, ...):
    # ExportSheet.entry(Version(inst="whistle", variant="c")) holds no "var", for a sheet with a key and one without

# tests/test_web_export.py
def test_the_pdf_of_a_whistle_in_c_downloads_named_for_it(app, conn, cfg, printed):
    # GET /export.pdf?sheet=…&inst=whistle&var=c: Content-Disposition names "… (G Major, tin whistle in C).pdf"

# tests/test_songbook_render.py
def test_a_songbooks_song_on_a_whistle_in_c_prints_its_key(conn, cfg, ...):   # its PDF text has "Tin whistle in C"
```

- [ ] **Step 2:** → FAIL. **Step 3:** implement both sides; `test_conformance_export.py` gains a whistle case.
- [ ] **Step 4:** the files above (`-m "not slow"`, then the `chordpro` ones once) → PASS.
- [ ] **Step 5:** `CORPUS` (web/export.jsonl, viewer/render.jsonl), `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(pdf): a whistle's PDF and its export name the key it is in`

### Task 15: The D Kurd 10 handpan's notes and where they sit, on both sides

The one pan (owner's decision 6), with no variants. In the data and the Songbooks tab's menu from here, drawn
from Task 16.

**Files:**
- Create: `src/caracole/viewer/handpan.py`, `tests/test_viewer_handpan.py`, `…/viewer/handpan/Handpan.kt`, its
  `HandpanTest.kt`
- Modify: `src/caracole/viewer/instruments.py` (`HANDPAN`, `EASY`, `named`), `src/caracole/viewer/version.py`
  (`played_words`), `src/caracole/viewer/page.py:194-214,607` (`BUILD_FILES`, the static block),
  `src/caracole/library_assets/sync-words.js:186-187`, `src/caracole/commands/songbook.py:181-184`,
  `…/viewer/shapes/Instruments.kt`, `…/viewer/version/Versions.kt`, `…/viewer/pages/internal/PageData.kt`,
  `…/core/sync/Take.kt`, `tests/test_conformance_viewer_shapes.py`, `docs/usage.md`
- Test: also `tests/test_viewer_instruments.py`, `tests/test_viewer_version.py`,
  `tests/test_songbook_section.py`, Kotlin `InstrumentsTest`, `VersionsTest`, `TakeTest`

**Interfaces:**
- Consumes: `Instrument.layout`, `named`, `variants_data`, `entries` (Task 2); `played_words`,
  `version_from_query`, `setting_problem` (Task 11); the Songbooks tab's `instruments` rows (Task 12);
  `winds.chord_steps`.
- Produces (handpan.py): `@dataclass(frozen=True) class Pan: name: str; ding: int; fields: tuple[tuple[int, int,
  int], ...]`: a row a tone field, low to high, its note, its angle and its distance in hundredths of the shell's
  radius (Global Constraints);
  `PANS: dict[str, Pan]` with one entry, `"d-kurd-10"`: `Pan("D Kurd 10", 50, …)` and the nine rows of Global
  Constraints' table;
  `pan_notes(pan) -> list[int]` (the ding, then the fields' notes);
  `chord_on_pan(pan, chord: Chord) -> tuple[list[int], list[int]]`: the pan's notes whose pitch class is one of
  the chord's tones, low to high, and the chord's steps (`winds.chord_steps`) it has no note for;
  `key_on_pan(pan, key: Key) -> tuple[list[int], list[int]]`: the same of the key's scale;
  `static_data() -> dict[str, dict[str, Any]]`: `{id: {"name", "ding", "fields": [[note, angle, distance], …]}}`,
  every number an integer, a fresh copy;
  `data["winds"]["pans"] = handpan.static_data()` after `"variants"`. Docstring: the makers' listings of
  design.md §4.3 and the date read, the owner's photo of 2026-12-01 for where the fields sit, the angle's and the
  distance's meaning. No `under` notes: no pan shipped has any.
- Produces (instruments.py): `HANDPAN = Instrument("handpan", "Handpan", "pan", capo=False, voice="handpan",
  easy="d-kurd", layout="d-kurd-10", about="Handpan in D Kurd 10, seen from above as it sits on your lap: the
  ding in the centre, A3 nearest you, Bb3 lower left, A4 farthest, C5 just right of it; the higher the note, the
  smaller its field.")`, last, with no `variants`; `EASY["d-kurd"] = ((5,), (2,))`;
  `named(inst, id=None)`: for an instrument of kind `pan`, its name, then the name of `handpan.PANS[inst.layout]`,
  whatever `id` is asked ("Handpan D Kurd 10"). instruments.py imports handpan.py, which imports theory.py and
  winds.py alone.
- Produces (version.py): `played_words(v)` ends with that pan's name for a `pan` ("handpan D Kurd 10"), so a
  label and an export's name say it; `instrument_words(HANDPAN)` stays "handpan".
- sync-words.js `INSTRUMENTS` gains `handpan: "handpan"`; Take.kt's `INSTRUMENTS` the id, and no variant ids for
  it.
- Kotlin: `object Handpan { fun staticData(): JsonObject; fun name(id: String): String }` from
  `ViewerData.table("handpan")`, the table handed on as `Winds.fingeringData()` hands its own, every number in
  it an integer (no Double is read or printed); `Instruments.named` and `Versions.playedWords` add the pan's name
  as Python's do; `PageData`'s `winds` gains `pans` after `variants`.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_handpan.py)

```python
IN_D_MINOR = "{title: T}\n{artist: A}\n{key: Dm}\n[Dm]la [Gm]la [C]la [E7]la [F#]la [B]la\n"
PAN = PANS["d-kurd-10"]
ROWS = {note: (angle, distance) for note, angle, distance in PAN.fields}

def right(note: int) -> float:      # how far to the player's right a field's centre is, the shell's radius 1
    return ROWS[note][1] / 100 * math.sin(math.radians(ROWS[note][0]))

def far(note: int) -> float:        # how far from the player, the ding at 0
    return ROWS[note][1] / 100 * math.cos(math.radians(ROWS[note][0]))

def test_the_handpan_is_d_kurd_10_alone_a_d3_ding_and_a3_to_c5_in_d_minor():
    assert list(PANS) == ["d-kurd-10"] and (PAN.name, PAN.ding) == ("D Kurd 10", 50)
    assert PAN.fields == ((57, 180, 73), (58, 226, 73), (60, 130, 71), (62, 270, 75), (64, 90, 79),
                          (65, 310, 79), (67, 56, 79), (69, 354, 80), (72, 22, 79))
    assert all(type(n) is int for row in PAN.fields for n in row)      # hundredths: no decimal reaches a page
    assert pan_notes(PAN) == [50, 57, 58, 60, 62, 64, 65, 67, 69, 72]
    assert {n % 12 for n in pan_notes(PAN)} == {(2 + s) % 12 for s in SCALES["aeolian"]}

def test_the_fields_sit_mirrored_as_on_the_owners_pan():
    assert right(58) < 0 < right(60)                                   # Bb3 on the left, C4 on the right
    assert min(ROWS, key=far) == 57                                    # A3 the nearest (on the axis: no side)
    assert sorted(ROWS, key=far)[-2:] == [72, 69]                      # C5, then A4: the farthest pair,
    assert right(69) < 0 < right(72)                                   # either side of the axis
    assert abs(far(62)) < 1e-9 and abs(far(64)) < 1e-9                 # D4 level with E4 and the ding,
    assert right(62) < 0 < right(64)                                   # D4 on the left
    assert far(67) < far(65) < far(67) + 0.1                           # F4 a little above G4

def test_a_chord_lights_every_note_of_the_pan_that_plays_one_of_its_tones():
    assert chord_on_pan(PAN, parse_chord("Dm")) == ([50, 57, 62, 65, 69], [])
    assert chord_on_pan(PAN, parse_chord("Gm")) == ([50, 58, 62, 67], [])
    assert chord_on_pan(PAN, parse_chord("C")) == ([60, 64, 67, 72], [])

def test_a_chord_says_the_tones_the_pan_lacks():
    assert chord_on_pan(PAN, parse_chord("E7")) == ([50, 62, 64], [4, 7])
    assert chord_on_pan(PAN, parse_chord("F#")) == ([58], [0, 7])      # its A# is the pan's Bb3
    assert chord_on_pan(PAN, parse_chord("B")) == ([], [0, 4, 7])      # B, D# and F#: none on the pan

def test_d_minor_and_f_major_are_whole_on_the_pan_and_e_major_has_two_of_its_seven():
    for key in (Key(2, "aeolian"), Key(5, "ionian"), Key(7, "dorian")):
        assert key_on_pan(PAN, key) == (pan_notes(PAN), [])
    assert key_on_pan(PAN, Key(4, "ionian")) == ([57, 64, 69], [2, 4, 7, 9, 11])

def test_the_handpans_easy_keys_are_f_major_and_d_minor():
    assert easy_keys("d-kurd")["ionian"] == [[5, "F"]] and easy_keys("d-kurd")["aeolian"] == [[2, "Dm"]]

def test_the_static_block_carries_the_pan_once_and_a_copy():
    assert static_data() == {"d-kurd-10": {"name": "D Kurd 10", "ding": 50,
                                           "fields": [list(row) for row in PAN.fields]}}
    static_data()["d-kurd-10"]["fields"].append([0, 0, 0])
    assert len(static_data()["d-kurd-10"]["fields"]) == 9
    assert data_of(build_viewer(IN_D_MINOR))["winds"]["pans"] == static_data()
    assert "." not in json.dumps(static_data()["d-kurd-10"]["fields"])

# tests/test_viewer_instruments.py
def test_the_handpan_reads_one_pan_and_has_no_variants():
    assert (HANDPAN.layout, HANDPAN.variants, HANDPAN.variant) == ("d-kurd-10", (), "")
    entry = {e["id"]: e for e in entries(set())}["handpan"]
    assert list(entry)[-1] == "layout" and entry["layout"] == "d-kurd-10" and "variant" not in entry
    assert "handpan" not in variants_data()
    assert named(HANDPAN) == named(HANDPAN, "d-kurd-9") == "Handpan D Kurd 10"

# tests/test_viewer_version.py
def test_a_version_on_the_handpan_always_names_d_kurd_10_and_takes_no_variant():
    assert version_label(Version(inst="handpan"), Key(2, "aeolian"), 0) == "D Minor, handpan D Kurd 10"
    assert instrument_words(HANDPAN) == "handpan"
    v = version_from_query("inst=handpan&var=d-kurd-10")
    assert (v.inst, v.variant) == ("handpan", None) and version_query(v) == "inst=handpan"
    assert setting_problem(instrument="handpan") is None
    assert setting_problem(instrument="handpan", variant="d-kurd-10") == \
        "variant goes with an instrument that has variants (whistle, low-whistle), got instrument 'handpan'"

# tests/test_songbook_section.py
def test_the_handpans_row_offers_no_variant(conn, cfg):
    assert {r[0]: r for r in data["instruments"]}["handpan"] == ["handpan", "Handpan", False, []]
```

  and Task 8's `test_what_the_instruments_add_to_every_page_is_small` still passes (under 5,000 bytes).
  Kotlin: `HandpanTest.thePanIsHandpanPys` (handpan.jsonl's `static_data`, byte for byte),
  `InstrumentsTest.theHandpanIsNamedForItsPan`, `VersionsTest` on version.jsonl's handpan rows, and in `TakeTest`
  `{"instrument": "handpan"}` makes a setting while `{"instrument": "handpan", "variant": "d-kurd-10"}` answers
  Python's message above.

- [ ] **Step 2:** → FAIL (no module `handpan`). **Step 3:** implement both sides; `DATA["handpan"]` exports
  `PANS`; handpan.jsonl holds `static_data`. **Step 4:** `T tests/test_viewer_handpan.py
  tests/test_viewer_instruments.py tests/test_viewer_version.py tests/test_songbook_section.py
  tests/test_viewer_winds.py tests/test_viewer_book.py tests/test_sync_words.py`, `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS` (handpan.json, handpan.jsonl, instruments.*, version.jsonl, songbook/tab.jsonl,
  web/library_page.json, the pages), `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the D Kurd 10 handpan's notes and where they sit`

### Task 16: The handpan drawn: the rail, the card, the strip

The look is the mockup's, which the owner approved
(`/home/dani/Projects/caracole/.superpowers/instruments/mockup/index.html`, gitignored: its `PAN` rows and its
`panSvg`); the numbers below are its, at a width of 120, so this task needs no other copy of it.

**Files:**
- Create: `src/caracole/viewer/handpan.js`, `tests/test_viewer_handpan_page.py`
- Modify: `src/caracole/viewer/page.py:194-214,265-269,391` (`BUILD_FILES`, `_handpan()` beside `_winds()`, the scripts),
  `src/caracole/viewer/book.py:24,106,156`, `src/caracole/viewer/viewer.css` (additions),
  `…/viewer/ViewerAssets.kt:26,31`, `tests/test_conformance_viewer_pages.py:658-661`, `docs/usage.md`
- Test: also `tests/test_viewer_instruments_page.py:36`, `tests/test_viewer_panels.py:459`,
  `tests/test_viewer_sound.py:113-127`, `tests/test_viewer_book.py:240`

**Interfaces:**
- Consumes: `data.winds.pans[view.instrument.layout]` (`{name, ding, fields: [[note, angle, distance], …]}`, the
  distance in hundredths of the shell's radius), `data.windForms`, `windChords`, `windAlts`, `data.tones`,
  `data.keyScale`. Neither `view.variant` nor
  `ui.setVariant`: the handpan has no variants, and its pane no control.
- Produces: `window.caracoleInstruments.register("handpan", {diagram, rail, notes})`.
  A pan is `svg.pan[role=img][data-pan="d-kurd-10"]` (the entry's `layout`), viewBox `0 0 120 120`, drawn as the
  mockup's `panSvg` draws it at 120:
  - `circle.pan-shell` at (60, 60), `r` 56.4;
  - a `g.pan-note[data-note][data-role]` a note, the ding's `circle.pan-ding` at (60, 60), `r` 12;
  - a field's `ellipse.pan-field`, of its row `[note, a, d]`, the page dividing its hundredths by 100:
    `cx = 60 + 56.4·(d/100)·sin a`, `cy = 60 − 56.4·(d/100)·cos a` (0° is the top, the far side; clockwise, so
    270° is the left: the pan is mirrored by its rows, never by the script), `rx = 11.4·s` along the ring and
    `ry = 9.6·s` toward the centre, `transform="rotate(a cx cy)"`, each number written with 2 decimals;
  - `s`, a field's size: `1 − 0.38·(note − low)/(high − low)`, `low` and `high` the pan's lowest and highest
    fields' notes: 1 at A3, 0.62 at C5;
  - in each `g`, `text.pan-name`, the note's name in the key shown, centred on `(cx, cy + 2.4)`, its
    `font-size` `6.6·√s` (the ding's 7.2), heavier where the note is lit.
  Roles: `root` (the chord's root, or the key's tonic), `on` (another of its notes), `off`.
  A note is lit when its pitch class is one of the chord's (`root + step` of its `windForms` entry) or of the
  scale's (`tonic + step` of `data.keyScale[mode]`).
  The tab: `div.inst-panel` > `p.wd-head` (the entry's `about`), `section.pan-key` (`p.pan-fit`, then the pan
  with the key lit), `section.pan-chord[data-chord]` a chord (`p.pan-title`, the pan, `p.pan-lacks`), and with
  no key `p.hint` "No key, so no notes to light.". No chips and no `data-f` group: nothing in it takes the focus.
  `p.pan-fit`: `"<key>: every note on the pan"`, else `"<key>: <n> of 7 on the pan · no <names>"`.
  `p.pan-lacks`: empty for a chord whole on the pan, `"no G#, B"` for the tones it lacks (their names in
  `data.tones`), `"not on the pan"` when it lights none.
  `diagram`: the card's is the chord's pan with its `p.pan-lacks`; the strip's (`bare`) the pan alone, no names.
  `notes`: the lit notes, low to high.
- CSS added, under `pan-`, the mockup's: `svg.pan` holds the shell's two colours, `--shell: #d9d4cb` and
  `--shell-edge: #958e82`, dark `#34312e` and `#6b665f` under each of viewer.css's two dark selectors; the shell
  filled `var(--shell)` and edged `var(--shell-edge)`; a field `off` `var(--surface)` edged `var(--shell-edge)`,
  `on` `var(--accent-soft)` edged `var(--accent)`, `root` `var(--accent)` with `var(--on-accent)` letters;
  `.necks .pan-key svg.pan { width: calc(200px * var(--nk)); }` (230 px in the rail, 200 in the phone's sheet),
  `.necks .pan-chord svg.pan { width: calc(104px * var(--nk)); }`, the card's pan 150 px wide.

- [ ] **Step 1: Write the failing tests** (tests/test_viewer_handpan_page.py; `IN_D_MINOR` and `PAN` from
  test_viewer_handpan.py, `KEPT` from test_viewer_variants.py;
  `LIT = "[...root.querySelectorAll('.pan-note:not([data-role=off])')].map((n) => n.dataset.note | 0)"`;
  `FIELDS`, a `[note, cx, cy, rx, ry]` for each `#necks .pan-key .pan-field`, numbers read from its attributes
  and the note from its `g`'s `data-note`; `SHELL` and `DING`, the `r` of that pan's two circles)

```python
def test_the_settings_offer_the_handpan_last(tmp_path):
def test_the_handpan_tab_draws_the_pan_with_the_keys_notes_lit_and_says_the_fit(tmp_path):
    # tabs ["Handpan", "Harmonica", "Harmony"]; 'svg.pan' data-pan "d-kurd-10"; '.pan-key .pan-note' data-note ==
    # [50, 57, 58, 60, 62, 64, 65, 67, 69, 72], none "off", 50 and 62 "root"; '.pan-fit' == "Dm: every note on the pan"
def test_a_key_the_pan_lacks_notes_of_says_how_many_and_which(tmp_path):
    # a sheet in E: '.pan-fit' == "E: 2 of 7 on the pan · no F#, G#, B, C#, D#"; lit == [57, 64, 69]
def test_a_chords_card_lights_every_octave_of_its_notes_and_says_what_the_pan_lacks(tmp_path):
    # each '.pan-chord': lit == chord_on_pan(PAN, chord)[0]; Dm lit [50, 57, 62, 65, 69], lacks "";
    # C lit [60, 64, 67, 72]; E7 lit [50, 62, 64], lacks "no G#, B"; F# lit [58] (its A# is the pan's Bb3);
    # B lit [], lacks "not on the pan"; the card of E7 open: the same lit notes and "no G#, B"
def test_the_pan_is_drawn_mirrored_as_the_owners_d_kurd_10(tmp_path):
    at = {note: (cx, cy) for note, cx, cy, _, _ in fields}
    assert at[58][0] < 60 < at[60][0]                                 # Bb3 on the left, C4 on the right
    assert max(at, key=lambda n: at[n][1]) == 57                      # A3 the nearest: the lowest drawn
    assert sorted(at, key=lambda n: at[n][1])[:2] == [69, 72]         # A4, then C5: the farthest pair,
    assert at[69][0] < 60 < at[72][0]                                 # either side of the axis
    assert at[62][1] == at[64][1] == 60 and at[62][0] < 60 < at[64][0]   # D4 level with E4 and the ding
    assert at[65][1] < at[67][1]                                      # F4 a little above G4
    for note, a, d in PAN.fields:                                     # each where its row says, d in hundredths
        assert at[note] == pytest.approx((60 + 56.4 * d / 100 * math.sin(math.radians(a)),
                                          60 - 56.4 * d / 100 * math.cos(math.radians(a))), abs=0.01)
def test_every_field_is_inside_the_shell_and_none_overlaps_another_or_the_ding(tmp_path):
    assert (shell, ding) == (56.4, 12)
    round_ = {note: (cx, cy, max(rx, ry)) for note, cx, cy, rx, ry in fields}   # a field, as a circle round it
    for note, (cx, cy, r) in round_.items():
        out = math.hypot(cx - 60, cy - 60)
        assert out + r <= shell and out - r > ding, note
    for (a, (ax, ay, ar)), (b, (bx, by, br)) in itertools.combinations(round_.items(), 2):
        assert math.hypot(ax - bx, ay - by) > ar + br, (a, b)
def test_the_higher_the_note_the_smaller_its_field(tmp_path):
    wide = [rx for _, _, _, rx, _ in sorted(fields)]
    assert wide == sorted(wide, reverse=True) and len(set(wide)) == 9
    assert wide[0] == 11.4 and wide[-1] / wide[0] == pytest.approx(0.62, abs=0.005)
    assert all(ry / rx == pytest.approx(9.6 / 11.4, abs=0.005) for _, _, _, rx, ry in fields)
def test_a_transposition_lights_other_notes_and_never_moves_the_pan(tmp_path):
    # '#t-up': every note's data-note and its centre as before; the lit ones differ
def test_the_handpan_has_no_chips_and_a_var_in_its_address_names_none(tmp_path):
    # "#inst=handpan&var=d": the ten notes drawn; no '[data-var]', no '.chip' in '#necks .inst-panel';
    # "var" not in location.hash; KEPT is None
def test_easy_keys_move_a_song_in_e_minor_onto_the_pan(tmp_path):
    # the Easy row's "Dm" chip pressed: '.pan-fit' == "Dm: every note on the pan"
def test_a_sheet_with_no_key_draws_a_handpan_tab_with_no_notes_lit(tmp_path):
    # NO_KEY: tabs ["Handpan", "Harmonica"]; no '.pan-key', no '.pan-chord'; '.hint' as above; no exception
def test_no_sideways_scroll_at_390_px_on_the_handpan_sheet(tmp_path):     # scrollWidth 390
def test_the_handpan_tab_fits_at_1200_px(tmp_path):                       # TABS_FIT, "Handpan"
def test_a_songbook_carries_the_pans_once(tmp_path):                      # build_songbook: '"pans"' once
def test_the_handpans_script_is_inlined_after_the_winds(tmp_path):
    # in a sheet and a songbook: right after winds.js, hashed in the policy, in BUILD_FILES; none of
    # "innerHTML", "fetch(", "XMLHttpRequest", "import(", "eval(", "new Function" in it
```

  In the three drawing tests `fields`, `shell` and `ding` are `b.js(FIELDS)`, `b.js(SHELL)` and `b.js(DING)` on
  `IN_D_MINOR` at `#inst=handpan`, `**DESKTOP`.

- [ ] **Step 2:** → FAIL. **Step 3:** implement; the four edits of the table above.
- [ ] **Step 4:** the files of this task, `T tests/test_viewer_layers.py tests/test_viewer_winds.py`, `GUARD` →
  PASS.
- [ ] **Step 5:** `CORPUS` (theory_assets.jsonl, pages-*, pages_parts.jsonl, page_whole.json,
  songbook_pages.jsonl, render.jsonl), `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the D Kurd 10 handpan, drawn in the rail`

### Task 17: The handpan heard

**Files:**
- Modify: `src/caracole/viewer/strum.js` (`VOICES`, a `ring` kind beside `pluck`, `strike`, `blow`, the export,
  the header)
- Test: `tests/test_viewer_sound.py`

**Interfaces:**
- Produces: `window.caracoleSound.ring(hz, rate, seconds, voice) -> Float32Array`: a struck steel note, partials
  at 1, 2 and 3 times `hz`, each dying away, about 3 s to fall 60 dB; `VOICES.handpan = {kind: "ring", gap:
  0.16, …}`, last.

- [ ] **Step 1: Write the failing tests**

```python
@in_chromium
def test_a_handpan_chord_rings_its_notes_low_to_high(tmp_path):
    # IN_D_MINOR, "#inst=handpan", tap [Dm]: dataset.heard == "146.83 220.00 293.66 349.23 440.00"
@in_chromium
def test_a_handpan_note_is_in_tune_and_rings_on(tmp_path):
    # the measure of test_a_piano_note_is_in_tune_and_dies_away… on caracoleSound.ring(220, 44100, 1.0):
    # abs(cents) < 5; late > early * 0.05; last < 0.02
```

  and the voices list of the table above.

- [ ] **Step 2:** → FAIL. **Step 3:** implement. **Step 4:** `T tests/test_viewer_sound.py`, `GUARD` → PASS.
- [ ] **Step 5:** `CORPUS`, `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(viewer): the handpan's voice`

### Task 18: The handpan's PDF and export

**Files:**
- Modify: `src/caracole/viewer/handpan.py` (`pdf_lines`), `src/caracole/pdf_text.py:246-280` (the `pan`
  branch, the docstring), `tests/test_conformance_export.py`, `docs/usage.md`
- Test: `tests/test_pdf_text.py`, `tests/test_render.py`

**Interfaces:**
- Consumes: `PANS`, `chord_on_pan`, `instruments.named` and `played_words` with the pan's name (Task 15),
  `pdf_text(…, variant=)` and `export_version` (Task 14).
- Produces: `handpan.pdf_lines(pan: Pan, key: Key | None, readable: Mapping[str, Chord]) -> list[str]`: the pan
  (`"Handpan D Kurd 10: D3 · A3 Bb3 C4 D4 E4 F4 G4 A4 C5"`, the ding, then the fields, named in the key's
  spelling), a line a chord (`"Dm: D3 A3 D4 F4 A4"`; `"E7: D3 D4 E4 · no G#, B"`; `"B: not on the pan"`), then
  an empty line. `_instrument_lines` gives them for kind `pan`, of `handpan.PANS[instrument.layout]`, whatever
  variant is asked: no diagrams, no song config.
- The subtitle and the export's name are Task 15's already ("Handpan D Kurd 10", "handpan D Kurd 10"); this task
  pins them where a PDF is made.

- [ ] **Step 1: Write the tests**

```python
# tests/test_pdf_text.py
ON_THE_PAN = "{title: T}\n{artist: A}\n{key: Dm}\n[Dm]la [Gm]la [C]la [E7]la [B]la\n"

def test_a_handpans_pdf_names_the_pans_notes_and_each_chords_on_it():
    lines = on("handpan", ON_THE_PAN).splitlines()
    assert "{diagrams: off}" in lines and "##config: json" not in lines
    at = lines.index("Handpan D Kurd 10: D3 · A3 Bb3 C4 D4 E4 F4 G4 A4 C5")
    assert lines[at + 1:at + 7] == ["Dm: D3 A3 D4 F4 A4", "Gm: D3 Bb3 D4 G4", "C: C4 E4 G4 C5",
                                    "E7: D3 D4 E4 · no G#, B", "B: not on the pan", ""]
    assert any(line.startswith("{subtitle: A · Handpan D Kurd 10 · ") for line in lines)

def test_a_handpans_pdf_is_the_same_whatever_variant_is_asked():
    assert on("handpan", ON_THE_PAN, variant="d-kurd-9") == on("handpan", ON_THE_PAN)

# tests/test_render.py
def test_an_export_on_the_handpan_is_always_named_handpan_d_kurd_10(conn, cfg, ...):
    # render_version of Version(inst="handpan"): "sheet (D Minor, handpan D Kurd 10).pdf", its record's "query"
    # ending "inst=handpan"; export_version("inst=handpan&var=d-kurd-9", Version()) == Version(inst="handpan"):
    # the same file, one record
@pytest.mark.chordpro
def test_chordpro_makes_a_pdf_of_a_song_on_a_whistle_and_on_the_handpan(conn, cfg, ...):
    # render_version for inst=whistle&var=c and inst=handpan: each file exists and is a PDF ("%PDF" its first bytes)
```

- [ ] **Step 2:** the first pdf_text test FAILS (no line of the pan's); the other three PASS at once on Task 15's
  names: they are pins. **Step 3:** implement; `test_conformance_export.py` gains a handpan case.
- [ ] **Step 4:** the two files (`-m "not slow"`, then the `chordpro` test) → PASS.
- [ ] **Step 5:** `CORPUS` (web/export.jsonl), `KOTLIN`, `SUITE`.
- [ ] **Step 6: Commit** `feat(pdf): a handpan's song names the pan's notes and each chord's`

### Task 19: How to add an instrument, and the gates

**Files:**
- Modify: `src/caracole/viewer/AGENTS.md` (the rail's bullets: the first tab the instrument played's, the key's
  neck, the names; "Settings kept for every page at once": the variant; a new section "Instruments, and how to
  add one", design.md §7; the guard), `src/caracole/AGENTS.md` (pdf_text.py and songbook.py), `android/AGENTS.md`
  (`:viewer`'s Handpan, the variant in the songbooks and the take), `tests/AGENTS.md` (the guard and when its
  fixtures are written again), `docs/usage.md` and `docs/sheets.md` (the instruments offered; the whistles'
  variants; the handpan, D Kurd 10 and no variant), `src/caracole/viewer/__init__.py` (handpan.py, handpan.js)

- [ ] **Step 1: Write the sections.** "How to add an instrument" has the two paths: another instrument or
  variant of a family is one row of `INSTRUMENTS` (its `layout`, `variants`, `tab`, `voice`, an `EASY` table),
  one row of the family's table (another pan: its `Pan` in `PANS`, a row a field of note, angle and distance,
  and the `layout` that names it), its tests, a corpus regeneration and no Kotlin change; a new family is a Python
  module, a script that registers `diagram`, `notes`, `rail`, its place in `BUILD_FILES` and the three script
  lists, a voice, CSS under its own prefix, its Kotlin port with its exporter and vectors, and
  `pdf_text._instrument_lines`'s branch.
- [ ] **Step 2: The gates, one after another:** `SUITE`; `KOTLIN`; `CARACOLE_ANDROID_E2E=1 nix develop -c pytest
  -q -n 0 tests/test_android_e2e.py`; `nix flake check`; then `android/scripts/stop-all.sh --gradle`.
- [ ] **Step 3: Commit** `docs(viewer): instruments in the rail, and how to add one`

---

## Order and merges

Tasks run 1 to 19 on the one branch, each on the one before. The branch can merge into `main` whole, or at any of
these points, each leaving nothing half shown:

| Point | After task | What `main` then has |
|---|---|---|
| M1 | 1 | the guard alone |
| M2 | 6 | the owner's first ask: the flute and the recorder in the rail, one harp, nothing in Settings |
| M3 | 10 | the whistles, their key the player's (no songbook or PDF names it yet) |
| M4 | 14 | the whistle's key in songbooks, a sync, exports and PDFs |
| M5 | 19 | the handpan, the docs |

Never merge between 7 and 10, between 11 and 14 or between 15 and 19: an instrument would be in a menu and not
drawn, or a variant kept and not printed. The handpan is in the Songbooks tab's menu from Task 15, drawn from 16,
heard from 17 and printed from 18; Task 19 owes its docs and the gates. It keeps no variant, yet stays after M4:
its names and its PDF read Tasks 11 and 14 (`played_words`, `pdf_text(…, variant=)`), and its tests Task 12's
rows.

## Self-review

Run again on 2026-12-01, after the owner's decision 6 was written into the tasks.

- **Spec coverage.** Owner's decisions: 1 (three tabs, the instrument played first) Tasks 3, 5; 2 (the
  harmonica's row leaves Settings, one harp) Task 6; 3 (whistles in several keys, kept, in a songbook, on the
  PDF, on the phone) Tasks 7 to 14; 4 as decision 6 replaces it, and design.md §4.3: D Kurd 10 alone and no
  variants (Global Constraints, Tasks 15, 16, 18: `layout` names the one pan, `var=` and a setting's `variant`
  are refused it), mirrored, each field by its angle and distance (Global Constraints' table; Task 15 on the
  rows, Task 16 on what is drawn), smaller as the note rises (Task 16), "Handpan D Kurd 10" and "handpan D Kurd
  10" always (Tasks 15, 18); 5 (the handpan's Easy keys) Tasks 15, 16. Decision 6's test is two: Task 15's
  `test_the_fields_sit_mirrored_as_on_the_owners_pan` (B♭3 left, C4 right, A3 nearest, A4 and C5 the farthest
  pair either side of the axis, D4 level with E4, F4 a little above G4) and Task 16's three on the drawn pan (the
  same of its centres; every field inside the shell and none overlapping another or the ding; the sizes).
  Rulings: R1 Task 4; R2 the table "Existing tests edited on purpose"; R3 Task 1; R4 the order (the fields in
  Task 2 before the test instrument of Tasks 3 and 7; the whistles in data, drawing, sound; songbooks apart from
  PDF and export); R5 Tasks 2, 7, 8, 12 (the one variant mechanism, now the whistles' alone) and 15, 16 (the pan
  lit by pitch class, its rows in the static block); R6 Global Constraints and Task 8, with the open point
  above; R7 Task 8 and design.md §4.2; R8 Tasks 11, 14 (the whistles) and 15, 18 (the handpan: decision 6 leaves
  no variant for R8's "the 9 by default" to choose, and its name is always the one); R9 Task 13; R10: the
  entries' order and the guard (Tasks 1, 2), no `tab` or `_SAID` row that says nothing (Tasks 5, 8), three
  fields (Global Constraints), one CSS prefix, no `ui.focusKey` (Task 3: `ui` is `again` and `setVariant`, the
  focus by `data-f`), `data-inst` on own panes alone (Task 3), the axis exception (Task 15: A3, on the axis, is
  asked for no side), "2 of 7" (Tasks 15, 16), the PDF's every octave (Task 18), the rail's names (Task 3), the
  songbooks' harmonica links (the table), the low whistle's tab (Task 9), the default harp (Task 6), the vectors
  (each task's Step 5), SongbookPage.kt (no new block: the static block stays `winds`; Tasks 2, 15).
- **What the rework dropped or corrected.** Dropped: the 9-note pan, the handpan's two `Variant`s and their
  chips, its `var=` and kept record, "the 9 by default" in its PDF and export, the alternation test, the `header`
  part of its registration (no task said what it showed). Corrected: "F#: not on the pan" was false by the
  design's own rule (F♯'s A♯ is the pan's B♭3); the chord with no note on the pan is B, here and in design.md
  §4.3. No task emptied, so none is renumbered.
- **The coordinator's rulings on the rework (2026-12-01).** The pitch-class rule stands: an A♯ lights B♭3, and B
  is the chord with no note on the pan (Tasks 15, 16, 18). `HANDPAN.layout = "d-kurd-10"` names the pan (Task
  15). handpan.js computes a field's size from the rows, as the mockup does (Task 16). Distances are integers,
  hundredths of the shell's radius, so the static block holds no decimal and the page divides by 100 (Global
  Constraints' table, Task 15's rows and tests, Task 16's geometry). design.md marks decision 4, R8's "the 9 by
  default" and §8's question 4 as superseded by decision 6.
- **Step scan.** Each test step names its tests and the values they pin; each code step its signatures. The
  drawing steps (Tasks 5, 9, 16) fix the DOM a test reads and leave the layout to the implementer within the
  CSS rules of Global Constraints; Task 16 also fixes the pan's geometry, which three tests read.
- **Type consistency.** `Variant(id, label, name, bottom)`; `variant_of`, `named`, `variants_data`,
  `easy_names` (instruments.py); `view.variant`, `view.harp`, `ui.again`, `ui.setVariant`, `variantNow`,
  `harpNow`, `ownRail` (viewer.js); `Version.variant`, `Setting.variant`, `played_words` (version.py);
  `whistle_fingerings`, `whistle_note` (winds.py); `Pan(name, ding, fields)`, `PANS`, `pan_notes`,
  `chord_on_pan`, `key_on_pan`, `static_data`, `pdf_lines` (handpan.py); the page's `data.winds.pans[<layout>]`
  with `fields` rows of `[note, angle, distance]`, three integers, the distance in hundredths (Global
  Constraints, Tasks 15, 16); Kotlin `Handpan.staticData`, `Handpan.name`:
  one spelling each, in every task that uses them.
- **Review Focus.** Each of its seven lines names the test and the task that owns it.
- **Proportion.** The plan is a little over twice the design's length, for nineteen tasks; its code blocks are test
  names, their pinned values and signatures, no function body.
