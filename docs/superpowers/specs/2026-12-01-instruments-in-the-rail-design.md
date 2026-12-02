# The sheet viewer's instruments: how they work, and a general model

Status: design, 2026-12-01, with the owner's decisions and the review's rulings of that day. Read-only study of
`main`'s viewer as checked out on `fix/one-site-search` (another agent's branch; nothing here touches it).
Companion plan: `plan-final.md` beside this file (`plan.md` is the draft the review read).

The owner's ask: the flute (and the recorder) show their information in the **Settings** panel by accident; move them
into the **rail** (the left side on a laptop, the bar's neck sheet on a phone) "with the rest of the
instrumentations", without changing how the guitar, the ukuleles and the harmonica look there; add the **tin
whistle** and the **low whistle**; add a **handpan in D Kurd**; make adding an instrument one well-defined job.

## Owner's decisions (2026-12-01)

1. **No guitar necks while playing the flute, a whistle or the handpan**: three rail tabs, the instrument played first,
   then Harmonica, then Harmony (§3.4).
2. **The harmonica's row leaves Settings**: one harp choice, the rail's; the card and the strip follow it (§2, §3.5).
3. **Whistles in several keys now**: a key selector for the tin whistle and for the low whistle; one six-hole chart
   relative to the whistle's key; the key kept as the player's, in localStorage, the address and a songbook entry,
   named on the PDF, ported to Kotlin (§4.2; the lists of keys as ruling R6 corrects them).
4. **Handpan**: D Kurd 9 and D Kurd 10 as a chip choice in its tab; B♭3 to the right of A3 (§4.3).
   (Superseded by decision 6: D Kurd 10 alone, mirrored.)
5. **Handpan Easy keys** in Settings (D minor, F major), moving a song onto the pan in one tap (§4.3).

**Owner's decision 6 (2026-12-01, after the mockup), superseding decision 4's pan choice and placement:** the handpan
is always **D Kurd 10** (ding D3; A3 B♭3 C4 D4 E4 F4 G4 A4 C5, the tenth note C5): no 9-note pan, no "9 notes · 10
notes" chips, so the handpan has **no variants** (no `var=`, no songbook `variant`, no `--variant` for it; the
variant mechanism serves the whistles alone). The pan is **mirrored**: B♭3 to the **left** of A3. Angles, degrees
clockwise from the far side (0° farthest, 180° nearest, 90° the player's right, 270° the left). The places follow the
owner's photo of a D Kurd 10 (2026-12-01), as (angle, distance from the centre as a fraction of the shell's
radius): A3 (180, 0.73), B♭3 (226, 0.73), C4 (130, 0.71), D4 (270, 0.75), E4 (90, 0.79), F4 (310, 0.79), G4 (56,
0.79), A4 (354, 0.80), C5 (22, 0.79); the ding in the centre. A3 nearest the player, B♭3 lower left, D4 level with E4 and the ding and F4 a little above G4 (the owner, 2026-12-01: D4, B♭3 and F4 moved down from the photo), A4 farthest
and just left of the axis, C5 just right of it. The higher the note, the smaller its field (A3's size down to about
0.6 of it at C5). Stored as data (`PANS`: note, angle, distance), so a later pan is new rows. The test: B♭3 on the
left, C4 on the right; A3 the nearest; A4 and C5 the farthest pair, either side of the axis; every field inside the
shell and none overlapping another or the ding. PDF and export say
"Handpan D Kurd 10" / "handpan D Kurd 10" always.

## Review rulings (2026-12-01)

The controller's rulings on the review of the first draft, binding, and how this design carries each.

- **R1, the key's neck.** The draft said the Harmony tab "still heads with the guitar's key neck" on the flute.
  False: viewer.js draws it on Harmony only where the necks are the instrument played's (`necksAt().played`,
  viewer.js l. 2603–2604), else at the head of the Guitar tab (l. 1400), which an own tab no longer has. Ruling:
  where the first tab is an instrument's own drawing, the **guitar's key neck heads the Harmony tab**, at the
  guitar's capo, as for a fretted instrument played. The piano and the harmonica keep today's (§3.4).
- **R2, "unchanged tests".** The draft's list of tests that would pass untouched was wrong in several places. The
  plan names every existing test it edits on purpose, with its new assertion; everything else passes as it is (§5).
- **R3, the guard.** A hash of the DOM is not enough. The guard stores the HTML itself, and the box and the
  computed style of every element, of the rail's tabs, the card, the strip, the header's harmonica line, a
  harmonica tab's page, a songbook and a sheet with no key, on the guitar, the ukuleles, the piano and the
  harmonica, and after a shape and a harp were picked; and viewer.css keeps every rule it has, verbatim (§5).
- **R4, order.** A field lands before the test instrument that needs it; the whistles land as data with its
  Kotlin, then drawing, then sound; songbooks apart from PDF and export (the plan).
- **R5, one variant mechanism.** An instrument may declare `variants`; one address parameter, `var=`; one
  localStorage record keyed by instrument; one songbook member, `variant`; the precedence the instrument's own
  choice has today. A whistle's easy keys and fits come from one relative table; the handpan lights by pitch
  class in the page; tables that no key changes go in the page's static block (§3.2, §3.6, §4.2, §4.3). This
  replaces the draft's `keys` field, `wkey=`, `pan=`, per-key easy tables, `whistleFits`, `panForms`, `panKeys`
  and the registry's `easy(view)` hook.
- **R6, the keys.** Low whistle: C, D, E♭, E, F, G, all in octave 4 (G is G4, 67); no low A or B♭. Tin whistle:
  C, D, E♭, F, G in octave 5, and A and B♭ the makers' pitches below the D whistle, A4 (69) and B♭4 (70)
  (controller, 2026-12-01). D the default of both (§4.2).
- **R7, two fingerings.** The second octave's C natural is the half hole (the Woodwind Fingering Guide's
  tw_bas_2 gives no other); `-2-|---` only if another source read gives it, and none did. B♭ is the whistle's
  own half hole, never the fife's `1-3|1--` (§4.2's table, a source a row).
- **R8, exports.** The viewer's Export link and the PDF carry the variant; an export's name says it ("sheet (G
  Major, tin whistle in C).pdf", "… handpan D Kurd 10"), on both sides; a PDF on the handpan is on the variant
  chosen, the 9 by default (superseded by decision 6: D Kurd 10 alone, mirrored) (§3.6, §4.2, §4.3).
- **R9, an older caracole.** A songbook unit that names an instrument or a variant a caracole doesn't know is
  **left as it was, in words**, never kept with the unknown part dropped: the phone makes a songbook's value again
  from what it stores, so a part dropped would change its digest, the take would record no agreement, and the
  next sync would give the poorer copy back. The released phone and computer already refuse so (§6.9).
- **R10, the rest.** `entries()` keeps its members' order and appends (§3.2); no `tab` or `_SAID` row that says
  what the name already says; three new fields, counted once; one CSS prefix a family (`wd-`, `pan-`); `ui` has
  no `focusKey` (§3.5); `data-inst` on an own pane alone; the handpan's field on the axis is on neither side;
  "E major: 2 of 7"; a PDF's chord line names every octave it lights, the ding too; the rail and the sheet are
  named for what they hold (§3.4); a songbook never carried the harmonica's tab links, so it loses none (§2); the
  low whistle's tab is "Low whistle" if it fits at 1200 px, else "Low wh."; the harmonica's default harp changes
  for a song with a kept tab, and is pinned (§2); the plan lists the vectors each task regenerates; the
  songbook's page needs no new hoisted block (§3.6).

---

## 1. How instruments work today

An instrument is the player's choice, not the song's: switching never moves the song, each instrument just draws its
own picture of the same chord names. It touches five layers. The table is the map; the sections after it give detail.

| Layer | Where | What |
|---|---|---|
| The list | `viewer/instruments.py` `INSTRUMENTS` | each instrument's id, name, kind, tuning, capo, where its shapes live, easy keys, voice, `sounds`, `about`, rail `tab` name |
| Its music data | `voicings.py` (+ `voicings*.json`), `instruments.py` (ukulele, piano), `harp.py` (harmonica), `winds.py` (flute, recorder) | shapes, holes, fingerings, as tables computed in Python |
| The page's data | `viewer/page.py` (`build_viewer`, around l. 596–605) | `voicings`, `instruments`, `easy`, `harp*`, `wind*`, `winds` data members |
| Drawing | `instruments.js` (box, keyboard, the registry), `winds.js` (harmonica, flute, recorder), `overlay.js` (rail / phone sheet), `viewer.js` (settings, card, strip, rail wiring), `harptab.js` (a harmonica tab's page), `strum.js` (sound) | everything on screen and in the speaker |
| Elsewhere | `version.py` (`Version`, `Setting`, `setting_problem`, `for_instrument`, `instrument_of`, `instrument_words`), `pdf_text.py` (`instrument_config`, `_instrument_lines`), `songbook.py` / `songbook_section.py` (a set list's instrument), `peer_sync.py` (a songbook's unit), `library_assets/sync-words.js` (an own key's instrument), Android `:viewer`, `:core`, `:server` | PDFs, songbooks, a sync, the phone |

### 1.1 The list: `instruments.py`

`Instrument` (frozen dataclass): `id`, `name`, `kind`, `tuning` (MIDI per string, box order), `capo`, `shapes`
(prefix in the page's `voicings`: `""` guitar, `"ukulele:"`, `"piano:"`), `easy` (name of an `EASY` table),
`voice` (strum.js voice), `sounds` (semitones it sounds above what it reads: recorder 12), `offset` (baritone 5),
`about` (the menu's title), `tab` (short rail name: "Baritone", "Ukulele"; "" for the name).

`INSTRUMENTS = (GUITAR, UKULELE, UKULELE_LOW_G, BARITONE, PIANO, HARMONICA, FLUTE, RECORDER)`, the menu's order.

`kind` is the switch everything else dispatches on:

- `"strings"`: drawn by the viewer itself as a chord box (`instruments.js box`) and as necks in the rail;
- `"keys"`: drawn by the viewer itself as a keyboard strip (`instruments.js keyboard`);
- anything else (`"harmonica"`, `"wind"`): drawn only by a script that **registers** it
  (`window.caracoleInstruments.register(id, parts)`); viewer.js offers it in the menu only once registered
  (`drawn()`, viewer.js l. 211).

`entries(fingerings)` is what the page carries as `data.instruments`: `id, name, kind, capo, shapes, offset, easy,
voice, sounds, about, tab`, then `tuning` for a fretted one and `near` for a ukulele.
`chord_shapes(inst, chord, shift)` is the Python twin of viewer.js `shapesOf` (used by version.py for PDFs).
`EASY` / `easy_keys` give the settings' Easy keys row (ukulele, baritone).

### 1.2 Each family's music data

- **Fretted** (`voicings.py`, `voicings.json` from chords-db, `voicings-ukulele.json`): positions
  `[frets, fingers, base fret, barres]` per quality, per root. `instruments.page_voicings` adds the ukulele's and the
  piano's (`piano_positions`, root + 2 inversions + a left-hand bass) under their prefixes.
- **Harmonica** (`harp.py`): Richter layout in every key, positions by the circle of fifths, `play` (what a chord
  is on a harp: whole, triad, minor substitute, none), `choices` (harps for a song), and `tables(key, mapped, alts)`:
  `harpKeys`, `harps[mode]` (each `[position, offset, label]`), `harpForms` (each form's entry on the 12 harps, by
  offset), `harpChords`, `harpAlts`, and the rail's `harpRing` (the 12 harps, each `[offset, ordinal, mode]`),
  `harpHoles`, `harpScales`, `harpOutside`, `harpNotes`, `harpAltNotes`; `layouts()` each harp's notes (for sound).
- **Winds** (`winds.py`): `Wind(name, low, high, sounds, easy, keys, systems)`; `FLUTE` (C4–C7, 14 keys, Boehm),
  `RECORDER` (C4–D6, sounds +12, 9 holes, baroque/German). Fingerings are hand-written charts from the Woodwind
  Fingering Guide (wfg.woodwind.org, checked 2026-10-27), parsed into a state per key: `x` covered, `o` open, `h` half.
  `chord_steps` (a chord's tones as steps above its root, harmony.py's order, 11ths/13ths an octave down, ≤ 15),
  `scale_notes`, `fit` (a melody's octave), `fingering_data()` (same on every page) and
  `tables(chords, key, mapped, alts)` → `windForms`, `windChords[mode][i]`, `windAlts[mode][i][j]`.
  The steps are key-independent: the page finds a note as `winds.low + root pc as shown + step` (C4–B4 root).

The rule behind all of it (viewer/AGENTS.md, "viewer.js computes no music theory"): Python computes every answer
per root or per harp, the scripts only look them up at the shift the song is played at.

### 1.3 The page's data members (`page.py`)

```
data["voicings"]    = voicings.page_voicings(...) | instruments.page_voicings(...)
data["instruments"] = instruments.entries(needed)
data["easy"]        = {table: instruments.easy_keys(table) for table in instruments.EASY}   # with a key
data.update(harp.tables(key, mapped_by_mode, alts_by_mode))
data.update(winds.tables(chords, key, mapped_by_mode, alts_by_mode))
data["winds"]       = {**winds.fingering_data(), "harps": harp.layouts()}                 # every page
```

`winds` is the page's **static block**: the same on every page, and one block for a whole songbook (book.py pops
`voicings`, `easy` and `winds` out of each song's data into one block each; `SongbookPage.kt` alike). Measured on
tests/fixtures/chordpro/legend_sheet.cho: `winds` 2,500 bytes, `instruments` 1,970, `easy` 976; the harmonica's
and the winds' tables with `winds`, 11,182 of the 16,000 `test_what_the_tables_add_to_a_page_is_small` allows.

`page.BUILD_FILES` lists every file a page is made from (hashed into `build_version`, so pages re-render when one
changes). A new module or script **must** be added there (test_viewer_book.py checks imports).

Inlined scripts, in order (page.py l. 389; book.py l. 156; Kotlin `ViewerAssets.kt` l. 26/31):
`strum.js, overlay.js, instruments.js, winds.js, layers.js, kinds.js, viewer.js` (a songbook: `book.js` first, no
`kinds.js`). A harmonica tab's page (`harptab_page.py`) inlines `strum.js, overlay.js, layers.js, kinds.js` and
its own `harptab.js`, with **no** instruments.js/winds.js.

### 1.4 Drawing

**`instruments.js`** (`window.caracoleInstruments`): `box(position, title, bare)`, `keyboard(position, title, bare,
span)`, `register(id, parts)`, `registered(id)`. `parts` (all optional): `header(view)` a line under the Key line;
`diagram(view, chord, bare)` the card's and strip's picture; **`panel(view, box)` the instrument's own row in the
Settings panel**; `notes(view, chord)` MIDI notes a tap sounds. `view` = `{data, instrument, mode, shift, key, names,
chords, carry}` (viewer.js `view()`, l. 755).

**`winds.js`** registers three instruments: `harmonica` (header: the harps for the song; diagram: ten holes, the run
lit; **panel**: Harp chips, one row per chord with its holes, the song's harmonica tab links; notes) and `flute`,
`recorder` via `wind(id)` (diagram: the chord's notes, each with an SVG fingering chart, `FLUTE`/`RECORDER` key
coordinates; **panel**: Note names A–G/Do–Si chips, the recorder's Baroque/German chips, the key's scale fingered,
each chord's notes fingered; notes). Its preferences: localStorage `caracole-viewer-winds`
(`{names, recorder}`), redraw via the `caracole:instruments` event.

**`overlay.js`** (`window.caracoleOverlay`: `NECKS`, `keyNeck`, `rail(aside, page)`) draws the rail (≥ 1200 px) and
the phone's sheet (below) from a `page` object: `first`, `guitar()`, `harmonica()`, `harmony(pane)`, `left`, `pick`,
`chooseHarp`, `hide`, `sheet`, `grow`, `close`. The tabs are **hard-wired**: `tabsOf` builds
`[["guitar", guitar.name], ["harmonica","Harmonica"]]` (+ `"harmony"`), and `draw` dispatches
`guitarPane | page.harmony | harpPane`. Each draw puts the focus back on the control it was on, found by the
`data-f` of the group it sits in. CSS: `viewer.css` `.necks …`, `--nk: 1.15`, `--necks: calc(300px * var(--nk))`
(345 px wide).

**`viewer.js`** wires it (l. 1377–1500): `necksOf()` = the instrument played if `kind === "strings"`, **else the
guitar**; `guitarTab()` builds the Guitar tab's model (name `it.tab || it.name`; `strings` 4 or 6; the key's neck
at its head unless Harmony has it); `harmonicaTab()` builds the Harmonica tab's from `data.harp*` at the song as it
sounds; `harpAt` is the harp tapped on the circle, an **offset** above the tonic. Settings (`drawInstruments`,
l. 813): the Instrument `<select id="insts">`, `capo-row`, `easy-row`, and **`#inst-panel` filled by
`parts.panel`**. `partsOf()` returns the registered parts for any kind not strings/keys; `drawnBy`, `notesBy`,
`headerLine` use them.

**`harptab.js`** (a harmonica tab's page) calls `overlay.rail` with `first: "harmonica"` and its own `guitar()`
(null with no sheet); its links carry `py`, `trad` and `inst` from its address (l. 122).

**`strum.js`** (`window.caracoleSound`): `VOICES` = `guitar`, `ukulele`, `piano`, `reed`, `flute`, `recorder`; kinds
`pluck` (Karplus–Strong), `strike` (piano partials), `blow` (winds, `gap` between notes).

### 1.5 How the instrument is chosen and kept

viewer.js `state.inst`: localStorage `caracole-viewer-instrument`, `inst=<id>` in the address while not the guitar
(`screenChoices`; book.js `SCREEN` and `carryScreen`, l. 178; kinds.js's links; harptab.js), read by `choiceOf`: a
link's address wins, but on a reload or Back the browser's kept choice does. A song's own version may name one
(its `start`): the page opens there when its address names no version, and book.js keeps the player's own beside it
(`player=`) to go back to at the next song. Offered only if `drawn()`.

A songbook entry may name one: songbooks.toml `{ song = …, instrument = "ukulele" }`, read by songbook.py
`check_setting` through **`viewer/version.py`'s `Setting` and `setting_problem`** (l. 318, 335; Kotlin
`Versions.settingProblem`, with a copy of its words in `:core`'s `Take.settingProblem`, which `:core` can't
import), placed by `in_setting`. `version.for_instrument` folds the capo for an instrument with `capo=False`.
The library page's Songbooks tab gets `[[id, name, capo]]` for every instrument (`songbook_section.py` l. 84).

### 1.6 PDFs (`pdf_text.py`)

`instrument_config(inst)`: chordpro `##config: json` with a fretted instrument's `tuning`, or the piano's keyboard
(`KEYBOARD`). `_instrument_lines(inst, key, chords, …)`: the harmonica's harps and each chord's holes; a `"wind"`'s
key's scale ("G major scale: G A B C D E F# G"); a fretted instrument's frets as text when not drawn. The subtitle
names the instrument (l. 150). An export is named and recorded by its version's label (`version_label`:
"G Major, capo 2, ukulele"; render.py `render_version`, `_ExportText.name`).

### 1.7 The Android port ("the phone agrees with the computer to the byte")

`…/viewer/shapes/Instruments.kt` (`Instrument` field for field, `INSTRUMENTS` and `EASY` read from the corpus's
instruments.json), `harp/Harp.kt`, `winds/Winds.kt`, `version/Versions.kt`, `pages/internal/PageData.kt` (the same
data members), `pages/SongbookPage.kt` (the same hoisting), `ViewerAssets.kt` (the inlined scripts' order);
`:core` `songbooks/Songbooks.kt` (`Setting`, how phone_songbooks stores a song's parts), `sync/Take.kt` (a songbook
unit taken, its setting checked); `:server` `SongbookEntries`, `SongbookRunner`, `SongbookRoutes`,
`SongbookSection`, `ExportSheet`. The constants are **exported from Python** into
`tests/conformance/data/caracole/viewer/{instruments,harp,winds,version}.json`, and every answer is held by
vectors (`vectors/viewer/{instruments,voicings,harp_*,winds,version}.jsonl`; whole pages by `pages-*.jsonl`,
`page_whole.json`, `songbook_pages.jsonl`, `render.jsonl`, which inline the JS, so any `.js` or `.css` change
regenerates them; `vectors/songbook/*`, `vectors/sync/*`, `vectors/web/{library_page.json,export.jsonl}`).

---

## 2. Why the flute shows in Settings

The registry's only place for an instrument's own big drawing is `parts.panel(view, box)`, and viewer.js puts it in
`#inst-panel`, a `<div>` **inside the Settings panel** under the Instrument menu (page.py l. 1127; viewer.js
`drawInstruments`, l. 840–848). `winds.js`'s `wind(id).panel` fills it with the Note names chips, the recorder's
fingering chips, the key's scale fingered and every chord's notes fingered.

The rail cannot take it because `overlay.js` knows exactly two instrument tabs and no hook: `tabsOf` hard-codes
`guitar` and `harmonica`, and on any non-fretted instrument viewer.js's `necksOf()` falls back to the **guitar's**
necks.

The same is true of the **harmonica** when it is the instrument played: its `panel` also fills Settings (Harp chips,
each chord's holes, tab links), duplicating the rail's Harmonica tab with a **separate harp choice**: winds.js
keeps the harp chosen by its **position** (`harpAt`, l. 69, 111–113), among the harps the header lists
(`data.harps[mode]`), the first by default; viewer.js keeps the rail's by its **offset** above the tonic
(l. 1411, 1427), among all twelve on the circle, and by default the harp the song's harmonica tab plays on, else
the first listed. So the card can show one harp while the rail shows another. Decided (owner, decision 2): the
row leaves Settings, and the card, the strip and the sound follow the rail's harp. Two things follow:

- **A harp the header doesn't list.** The card names the harp by `data.harpRing`: its key, then its ordinal and
  "position", then its mode from the 3rd position on ("B♭ harp, 4th position, aeolian"), the very words the card
  has today for a listed harp ("G harp, 1st position", "C harp, 2nd position"); its run is `harpForms[f][offset]`,
  which every form has for all twelve.
- **The default harp changes** where a song keeps a harmonica tab: the card starts on the tab's harp, as the rail
  does, where it started on the header's first. Pinned by a test, said in the docs.

The row's links to the song's harmonica tabs are the versions list's already (kinds.js: a row a tab, to its page,
with the screen's choices). A songbook has no versions list, and never had the links either: book.py gives a song
no `harmonicaTabs`.

---

## 3. The general model

### 3.1 Principles

1. **One registry, one hook a drawing place.** An instrument's script registers `parts`; the viewer asks it for
   its card/strip picture (`diagram`), its sound (`notes`), its header line (`header`), and now its **rail tab**
   (`rail`). There is no settings hook for drawings any more: Settings keeps only the Instrument menu, capo and Easy
   keys (all data-driven), never an instrument's chart.
2. **Python computes, scripts look up** (unchanged), with the two lookups ruling R5 gives the page: a variant's
   lowest note added to a relative table's pitch class, and a pan's note lit by its pitch class.
3. **Families, not instruments, own code.** A new instrument of an existing family, or a new variant of one, is a
   data row; a new family is a Python module + a JS script + a Kotlin port.
4. **Fretted and harmonica stay as they are** where they are today: the overlay's existing code paths
   (`guitarPane`, `harpPane`, `neck`, `wheel`, `harpChart`) are not edited, only called through a dispatcher.

### 3.2 What an instrument declares (Python, `instruments.py`)

`Instrument` keeps every field it has and gains **three**, after `tab`:

| Field | Meaning | Values |
|---|---|---|
| `layout: str = ""` | the family table's entry it reads: a wind's fingering chart, the handpan's pan | `"flute"`, `"recorder"`, `"whistle"` (both whistles), `"d-kurd-10"`; `""` for every other |
| `variants: tuple[Variant, ...] = ()` | the variants the player chooses among | the whistles' keys; none for every other, the handpan too (decision 6) |
| `variant: str = ""` | its default variant's id | `"d"` for each whistle |

`Variant(id, label, name, bottom=None)`: `id` in the address and songbooks.toml; `label` its chip ("C"); `name`
the words after the instrument's name ("in C": "Tin whistle in C"); `bottom` a whistle's lowest note as it sounds
(MIDI), None where a variant moves no pitch. The handpan has no variants (decision 6): its `layout` names its one
pan in handpan.py's `PANS`, whose name a PDF and an export put after the instrument's ("Handpan D Kurd 10").

No `rail` field: an instrument draws its own tab when its script registers a `rail` hook, which is the one thing
the page can act on. No `keys` field: variants replace it.

`entries()` keeps every member where it is and **appends**, after `tuning` and `near`: `layout` when set, `variant`
(the default's id) when it has variants. So the guitar's, the ukuleles', the piano's and the harmonica's entries
are byte for byte today's. The variants themselves are in the static block (§3.6).

A family decides **what a chord shows**:

| Family | A chord | The key | Transposition / capo | Rail tab |
|---|---|---|---|---|
| strings | positions on a box and neck | key neck (scale / pentatonic) | capo kept; shapes move | necks (unchanged) |
| keys | keyboard positions | — | capo folded in | none: guitar necks (unchanged) |
| harmonica | holes on a harp | harp chart for the key | capo folded; harp follows key | Harmonica (unchanged; fixed tab) |
| wind | each tone's fingering | the key's scale fingered | capo folded; notes move | **its own tab** (new) |
| pan | the pan's notes that play its tones lit; missing tones said | the key's scale on the pan | capo folded; the pan does **not** transpose: other notes light | **its own tab** (new) |

### 3.3 Where it lives

```
Python   viewer/instruments.py     Instrument (+ layout, variants, variant), Variant, variant_of, named,
                                   variants_data, WHISTLE, LOW_WHISTLE, HANDPAN, EASY (+ whistle, d-kurd), easy_names
         viewer/winds.py           the whistles' chart by offset, whistle_note, whistle_fingerings, fingering_data()
         viewer/handpan.py  (new)  Pan, PANS, chord_on_pan, key_on_pan, static_data, pdf_lines
         viewer/version.py         Version.variant, Setting.variant, played_words, setting_problem(…, variant)
         viewer/page.py            the static block (+ whistle, variants, pans); BUILD_FILES; the scripts
         songbook.py, songbook_section.py, commands/songbook.py, web/songbooks.py, peer_sync.py   a setting's variant
         pdf_text.py, render.py    the instrument named with its variant; the handpan's lines
JS       instruments.js            registry: + rail, − panel
         overlay.js                the first tab dispatched to the page's own drawer; the names
         viewer.js                 ownRail, the variant state, view.harp, view.variant; no #inst-panel
         winds.js                  flute, recorder, whistles: rail, diagram, notes; the harmonica on view.harp
         handpan.js (new)          handpan: rail, diagram, notes
         book.js, harptab.js       carry var (book.js: pvar, the player's)
         strum.js                  + voices whistle, low-whistle, handpan (kind ring)
         viewer.css                additions only: .necks .inst-panel …, .wd-…, .pan-…
         library_assets/songbooks.js, sync-words.js   the chip's variant menu; the instruments' words
Kotlin   :viewer Instruments.kt, Winds.kt, Handpan.kt (new), Versions.kt, PageData.kt, ViewerAssets.kt
         :core   Songbooks.kt, Take.kt        :server SongbookEntries, SongbookRunner, SongbookRoutes,
                                                      SongbookSection, ExportSheet
```

### 3.4 How the rail picks its tabs

Today: `[Guitar-slot, Harmonica, Harmony]`, Guitar-slot = necks of the fretted instrument played, else the guitar's.

New: **the first slot is the instrument played**:

- fretted played → its necks (unchanged: "Guitar", "Ukulele", "Baritone");
- an instrument whose script registers `rail` (flute, recorder, whistles, handpan) → **its own tab**, named by
  `tab` ("Flute", "Recorder", "Whistle", "Low whistle" or "Low wh.", "Handpan");
- anything else (piano, harmonica) → the guitar's necks, as today.

Then `Harmonica` (always, unchanged), then `Harmony` (unchanged). Three tabs stay three.

**The key's neck** (R1): on Harmony where the necks are the instrument played's (today), **and** where the first
tab is an own drawing: there the guitar's, at the guitar's capo. On the piano and the harmonica it heads the
Guitar tab, as today.

**The names** (R10). On an own tab the rail holds no necks, so the rail's `aria-label`, the two bar buttons'
titles and the sheet's dialog name are "<the instrument's name> and harps" ("Flute and harps", "Low whistle and
harps"), and Hide's "Hide flute and harps". On every other instrument they stay "Chord necks", "Necks and harps",
"Hide necks".

API change, `overlay.rail(aside, page)`: `page.guitar()` may return `{own: true, inst, name, full, draw(pane)}` in
place of a necks model. In `draw`: an own model sets `pane.dataset.inst` and calls `draw(pane)`; any other goes to
`guitarPane` and gets **no** `data-inst`. The tab id stays `"guitar"`, so `aside.id + "-tab-guitar"`, `first`,
`left` and the focus rule behave as now. `guitarPane`, `harpPane` and `tabsOf` are not edited. harptab.js's page
is untouched (its `guitar()` never returns `own`).

### 3.5 The registry, after

```
register(id, parts)   parts, each optional:
  header(view)                 a line under the Key line ("" none)                 [unchanged]
  diagram(view, chord, bare)   the card's/strip's picture, or null                 [unchanged]
  notes(view, chord)           MIDI notes a tap sounds, or null                    [unchanged]
  rail(view, pane, ui)         the rail's first tab while this instrument is played; fills ``pane``
                               (empty at each call); ui = {again(), setVariant(id)}: again() draws
                               the page again, setVariant keeps another variant; each group of
                               controls carries a data-f, by which overlay.js puts the focus back;
                               a throw leaves the pane empty                        [new]
  panel(view, box)             gone, for the winds and the harmonica alike; #inst-panel leaves page.py
```

`ui` has no `focusKey`: the focus rule is overlay.js's `data-f`, as for its own controls. `view` gains `harp` (the
rail's harp, its offset above the tonic as it sounds; null with no key) and `variant` (`{id, label, name,
bottom}` of the variant played, null for an instrument with none).

### 3.6 Variants: one mechanism (R5)

A variant is the player's, like the instrument: the whistle they own. The whistles alone have any (decision 6:
the handpan is one pan, with none).

- **In the page.** viewer.js keeps the variant chosen by instrument: localStorage `caracole-viewer-variant`,
  `{"<instrument id>": "<variant id>"}`; the address's `var=<id>`, written only while the instrument played has
  variants and the one played is not its default (or the song's own version names one), and carried wherever
  `inst` is: viewer.js `screenChoices`, book.js `SCREEN` and `carryScreen`, harptab.js's list, kinds.js's links,
  the Export link. Read as `inst` is (`choiceOf`: a link's wins, on a reload or Back the browser's). A song's own
  version may name one (`var=` in its `start`), applied with its instrument; book.js keeps the player's beside it
  (`pvar=`, as `player=`) and goes back to it at the next song. An id the instrument lacks, in the address or the
  browser, is the default; a `var` for another instrument than the one played is ignored. Reset all leaves it.
- **The static block.** `data.winds.variants = {instrument id: [[id, label, name, bottom], …]}`,
  `data.winds.whistle` (the chart) and `data.winds.pans`: once a page, once a songbook, with no new hoisted block
  (book.py and `SongbookPage.kt` already hoist `winds`). No table by key or by song is added.
- **Easy keys.** An instrument's `EASY` table is absolute (the ukulele's, the handpan's) unless its variant has a
  `bottom`: then its tonics count from the bottom's pitch class, and the page reads each as `(tonic + bottom) mod
  12`, named from `data.keyNames`. One table, `EASY["whistle"] = ((0, 5), (2, 9))`, serves every whistle.
- **Versions and settings** (version.py). `Version.variant` and `Setting.variant`, None where none is named (a
  label and a PDF then read the default, a page the player's own). `var` is read for the `inst` of the same
  address. A version's label names it: "G Major, tin whistle in C", and "tin whistle in D" with none named, so two
  exports on two whistles never share a name. A setting's variant goes with its instrument: refused in words
  without one, on an instrument with none, or with an id the instrument lacks. The song's own version
  (`[version]`, `KeyVersion`, Make this my version) keeps the instrument and **no** variant: which whistle is the
  player's.
- **Songbooks.** `{ song = "…", instrument = "whistle", variant = "c" }`; `caracole songbook set --variant`;
  the Songbooks tab's chip, a menu named for the instrument after the Instrument menu; the unit's value gives
  `variant` after `instrument` when set, so a songbook without one keeps its digest. A song that names its variant
  starts its page there whatever the player keeps; one that names the instrument alone starts on the player's.

---

## 4. The new instruments

### 4.1 Flute and recorders, moved to the rail

Same data, same fingerings, same SVGs, and the same block: today's Settings content moves into the rail's pane
under a `div.inst-panel`, with its classes (`wd-line`, `wd-part`, `wd-title`, `wd-tones`, `wl`, `wl-row`,
`wd-row`), so viewer.css's rules for them go on applying. Top to bottom:

1. a head line, the instrument's `about` ("Concert flute, as the song sounds: …");
2. chips: Note names A–G / Do–Si; on the recorder, Fingering Baroque / German (kept in `caracole-viewer-winds`);
3. **the key's scale**, each note fingered, titled "G scale";
4. **a row per chord**, each tone fingered;
5. with no key, a hint: "No key, so no scale to finger."

The card and the strip keep `diagram`. Settings: the Instrument menu alone. In the rail the 26×88 chart is
`calc(26px * var(--nk))` wide; the phone's sheet draws the same pane.

### 4.2 Tin whistle and low whistle, in several keys

Two instruments, family `wind`, `layout="whistle"`, each with its keys as variants (R6), `easy="whistle"`,
`sounds` 0 (a whistle is named by the note all six holes covered sound, and reads at pitch):

| Instrument | Variants (id: lowest note) | Default |
|---|---|---|
| `whistle`, "Tin whistle", tab "Whistle" | `c` C5 72, `d` D5 74, `eb` E♭5 75, `f` F5 77, `g` G5 79, `a` A4 69, `bb` B♭4 70 | `d` |
| `low-whistle`, "Low whistle" | `c` C4 60, `d` D4 62, `eb` E♭4 63, `e` E4 64, `f` F4 65, `g` G4 67 | `d` |

(The open point of R6: `a` and `bb` are, by the makers, A4 69 and B♭4 70.)

**One chart, relative to the key.** Every whistle fingers alike: a fingering stands for a number of semitones above
the lowest note. Holes `L1 L2 L3 | R1 R2 R3`, a digit covered, `-` open, `h` half, ` +` overblown. The Woodwind
Fingering Guide writes the D whistle D4 to C♯5, D5 to C♯6 and D6 up (an octave under its sound); by offset the
octave no longer matters. Read on 2026-12-01:

| Offset | On a D whistle | Chart, the standard first | Source |
|---|---|---|---|
| 0 | D | `123\|123` | WFG tw_bas_1 |
| 1 | D♯ | `123\|12h` | WFG tw_bas_1 |
| 2 | E | `123\|12-` | WFG tw_bas_1 |
| 3 | F | `123\|1h-` | WFG tw_bas_1 |
| 4 | F♯ | `123\|1--` | WFG tw_bas_1 |
| 5 | G | `123\|---` | WFG tw_bas_1 |
| 6 | G♯ | `12h\|---` | WFG tw_bas_1 |
| 7 | A | `12-\|---` | WFG tw_bas_1 |
| 8 | B♭ | `1h-\|---` | WFG tw_bas_1 (its other, `1-3\|1--`, is "for six-hole fifes": left out) |
| 9 | B | `1--\|---` | WFG tw_bas_1 |
| 10 | C | `-23\|---`, then `h--\|---` | WFG tw_bas_1: the half hole is its basic one, `-23\|---` "for tin whistle or fife in D"; Wikipedia, "Tin whistle": the cross-fingered flat seventh is "the most effective and most used cross fingering", so it comes first |
| 11 | C♯ | `---\|---`, then `---\|--3` | WFG tw_bas_1 (`---\|--3`: "better balance (tin whistle)") |
| 12 | D′ | `-23\|123 +` | WFG tw_bas_2 |
| 13 to 21 | D♯′ to B′ | offsets 1 to 9, ` +` | WFG tw_bas_2 |
| 22 | C′ | `h--\|--- +` | WFG tw_bas_2, its only fingering (R7) |
| 23 | C♯′ | `---\|--- +`, then `---\|--3 +` | WFG tw_bas_2 |
| 24 | D″ | `-23\|123 +` | WFG tw_bas_3, whose fingerings "may or may not work on all tin whistles": drawn "hard" |

Left out, with why: `-2-|---` for C′ (no source read gives it); `-23|1--` (conical bores); `-2-|123`, `-2-|12-`,
`---|123` (fifes); `123|123 +` for D′ (not in the chart). Nothing above offset 24.

**What the key changes.** With the whistle's lowest note `b`:

- a note `n`, as the song sounds, is fingered `chart[n − b]`, none outside 0 to 24 ("out of range");
- **a chord**: its root at the lowest note at or above `b` of its pitch class, then winds.py's `chord_steps`
  (the `windForms` the flute reads);
- **the key's scale**: from the tonic at the lowest at or above `b`, so always in range;
- **easy keys**: a whistle in `k` plays easily the major keys `k` and `k+5` and the minor keys `k+2` and `k+9`
  (a D whistle: D, G, Em, Bm), read from the one relative table (§3.6);
- **which whistles fit the song**: a variant fits when `(tonic − b) mod 12` is in that table for the mode. The
  tab's Key chips, in the variants' order, mark each that does with "fits"; none is chosen for the player.

**The tab**: the flute's block, with a Key line of chips in place of the recorder's Fingering line, six-hole
charts, a "+" over an overblown note, "hard" under one at offset 24.

**Sound**: strum.js voices `whistle` (blow, brighter than the recorder, breath 0.04, gap 0.12) and `low-whistle`
(softer, attack 0.08). **PDF**: the subtitle names it ("… · Tin whistle in C · Key G"), then "Plays well in C, F,
Dm, Am", then the key's scale line. **Export**: "sheet (G Major, tin whistle in C).pdf".

### 4.3 Handpan in D Kurd 10

**The scale**, from makers' listings (Sela, Schlagwerk, Nebula, Meinl Sonic Energy, Lark in the Morning, Thomann)
and the owner's own pan (decision 6):

- **D Kurd 10**, the one pan: ding **D3**, tone fields **A3 B♭3 C4 D4 E4 F4 G4 A4 C5**: D natural minor, all seven
  notes; below A3 only the ding, and the tenth note, C5, on top.
- No 9-note pan, and no bottom-note pan ("9+2", "9+3", which vary by maker): none is shipped, and the data has no
  field for bottom notes until one is.
- So the handpan has **no variants**: no "9 notes · 10 notes" chips, no `var=`, no songbook `variant`, no
  `--variant`; the variant mechanism (§3.6) serves the whistles alone. Its `layout`, `d-kurd-10`, names its pan
  among handpan.py's `PANS`.

**Physical arrangement** (top view, the pan on the player's lap): the ding in the centre, the tone fields round
it, **mirrored**: B♭3 to the **left** of A3. Where a field sits varies by maker, so it is data, a row a field: its
**angle**, degrees clockwise from the far side (0° farthest, 180° nearest the player, 90° the player's right, 270°
their left), and its **distance** from the centre, in hundredths of the shell's radius (decision 6's 0.73 is 73:
integers, so the static block holds no decimal for Python and Kotlin to format apart; the page divides by 100).
The rows follow the owner's photo of a D Kurd 10 (2026-12-01), D4, B♭3 and F4 moved down from it:

| Note | A3 | B♭3 | C4 | D4 | E4 | F4 | G4 | A4 | C5 |
|---|---|---|---|---|---|---|---|---|---|
| Angle | 180 | 226 | 130 | 270 | 90 | 310 | 56 | 354 | 22 |
| Distance | 73 | 73 | 71 | 75 | 79 | 79 | 79 | 80 | 79 |

A3 is nearest the player, B♭3 lower left and C4 lower right; D4 is level with E4 and the ding; F4 sits a little
above G4; A4 is farthest, just left of the axis, and C5 just right of it. **The higher the note, the smaller its
field**: from A3's size down to about 0.6 of it at C5 (the mockup's rule: 1 at the lowest field, 0.62 at the
highest, by even steps a semitone). A later pan is new rows.

Tests check that B♭3 is on the left and C4 on the right; that A3 is the nearest; that A4 and C5 are the farthest
pair, either side of the axis; that D4 is level with E4; and that every field is inside the shell and none
overlaps another field or the ding. **A field on the axis (A3) is on neither side** (R10).

**A chord on a handpan** is the set of the pan's notes whose pitch class is one of the chord's tones:

- every such note is **lit**, in every octave (Dm: D3, A3, D4, F4, A4), the root's in the accent;
- the tones the pan lacks are **said**: "no G#, B"; a chord with no note on it, "not on the pan".

**The key**: the tab's head shows the pan with the key's scale lit and says the fit: "Dm: every note on the pan",
"Gm: 6 of 7 on the pan · no Eb", "E: 2 of 7 on the pan · no F#, G#, B, C#, D#". Keys whole on the pan are its
modes; `EASY["d-kurd"]` is F major and D minor, for the Easy keys row.

**Transposition / capo**: the pan cannot transpose. Moving the song changes which notes light; the capo is folded
in.

**Data** (R5): handpan.py's `PANS` in the static block alone (`data.winds.pans`: each pan's name, its ding and a
row a field: note, angle, distance in hundredths, three integers); the handpan's entry names its pan by its
`layout`. The page lights by pitch
class from what it already has: a chord's steps (`windForms`) on its root, the scale's (`keyScale`) on the tonic,
the names from `data.tones`. `chord_on_pan` and `key_on_pan` say the same in Python, for the PDF and for the tests
the page is held to.

**Drawing** (`handpan.js`, as the mockup's `panSvg`): an SVG top view: the shell, the ding in the centre, each
tone field an ellipse at its angle and distance, lying along the ring, sized by its pitch, its name inside. The
tab: head, the key's pan and its fit, a pan a chord; no chips. The card: the chord's pan and what it lacks; the
strip: the pan alone.

**Sound**: voice `handpan`, a new kind `ring`: a struck steel note, partials at 1 : 2 : 3 decaying over about
3 s, the notes one after another (gap 0.16) from low to high.

**PDF** (R8, R10): no diagrams; "Handpan D Kurd 10: D3 · A3 Bb3 C4 D4 E4 F4 G4 A4 C5", then a line a chord, every
octave it lights: "Dm: D3 A3 D4 F4 A4", "Gm: D3 Bb3 D4 G4", "C: C4 E4 G4 C5", "E7: D3 D4 E4 · no G#, B", "B: not
on the pan" (F# is on it: its A♯ is the pan's B♭3). The subtitle names it "Handpan D Kurd 10". **Export**:
"sheet (D Minor, handpan D Kurd 10).pdf". Both always: there is no other pan to ask for.

---

## 5. Keeping guitar, ukulele and harmonica exactly as they are

- No edit to `overlay.js`'s `fretboard`, `neck`, `neckLabels`, `topFret`, `keyNeck`, `guitarPane`,
  `nearestPosition`, `wheel`, `harpChart`, `harpPane`; `draw`, `headOf` and `unmark` change only to dispatch on
  `guitar.own` and to name the rail.
- viewer.css: **additions only**; every rule of today's file stays, verbatim, the few a change leaves unused too.
- viewer.js `guitarTab()` returns the same object as now whenever no `rail` hook is registered for the instrument
  played.
- **The guard** (R3), written from today's code before any change, and held through every task: for each scene
  (the guitar's three tabs, the strip and a card; the same after a shape was picked, and a harp; each ukulele; the
  piano and its Harmony tab; the harmonica played, with its header line; a sheet with no key; a songbook's song; a
  harmonica tab's page; the phone's sheet), the `outerHTML` of each root, and for every element under it its box
  and its computed font, colours, fill and stroke. Plus viewer.css's rules, and the entries of the eight
  instruments of today, each member where it was.
- **Tests edited on purpose** (R2): the plan's table names each with its new assertion: the flute's, the
  recorder's and the harmonica's Settings rows in test_viewer_winds_page.py, the link the harmonica's row gave
  test_viewer_harptab_browser.py, `#inst-panel` in test_viewer_panels.py and test_viewer_instruments_page.py, the
  key's neck in test_viewer_harmony_tab.py, and the lists of instruments, voices and scripts that grow. Every
  other test passes untouched.

---

## 6. Risks

1. **Byte parity with the phone.** Every `.js`/`.css` edit moves every page's vectors; every data change needs its
   Kotlin port in the same commit, and `gradle test` green before it.
2. **`BUILD_FILES`** and the three script lists (page.py, book.py, `ViewerAssets.kt`) must name handpan.js;
   three tests that list the scripts are edited with it.
3. **Copies of the instrument list outside the viewer**: sync-words.js's words (held by test_sync_words.py),
   `:core` `Take.kt`'s ids (held by the take's vectors once a case names an unknown instrument), the help of
   `caracole songbook set`, docs/usage.md.
4. **Page size**: nothing by key or by song is added; the static block grows by the whistle's chart, the variants
   and one pan, kept under 5,000 bytes by a test.
5. **Rail width**: three tabs at 345 px; "Low whistle" is measured, and shortened to "Low wh." if it doesn't fit.
6. **Existing users on `inst=flute`**: their pages show the flute in the rail and nothing in Settings: the
   intended change; nothing to migrate.
7. **The harmonica's default harp** changes for a song with a kept tab (§2): pinned.
8. **Data correctness**: the whistle's fingerings and where a pan's fields sit vary by maker; both are data: a
   source a row for the whistle, the owner's own D Kurd 10 for the pan.
9. **An older caracole at a sync** (R9). A songbook whose song names `variant`, or an instrument the other side
   doesn't know, is left as it was there: "Left as it was: songbook Campfire: a setting: instrument must be one
   of …" (or "its entry can't be read (…)" for the part itself), the sync going on and ending well, the songbook
   offered again at each sync until that side is updated. A `[version]` kept by its key that names such an
   instrument leaves its song the same way. In a page, an instrument or a variant it doesn't know is the guitar,
   or the default. Nothing is lost on either side.
10. **Between tasks** an instrument is in the data and the Songbooks tab's menu one commit before it is drawn;
    the plan says where the branch may merge.

---

## 7. How to add an instrument (to become a section of `src/caracole/viewer/AGENTS.md`)

**Same family** (another ukulele tuning, an alto recorder, another whistle key, another handpan scale):

1. `instruments.py`: an `Instrument(...)` row in `INSTRUMENTS` (menu order), or a `Variant` row of one: `kind` the
   family, `layout` the family table's entry, `variants` and `variant` if the player picks among several, `voice`,
   `sounds`, `tab` only where the name is too long for the rail, an `EASY` table if useful.
2. The family module's table: a chart in winds.py, a `Pan` in handpan.py, a tuning for strings.
3. Tests: the family's unit tests, test_viewer_instruments.py's list, the menus' names in the page tests,
   test_pdf_text.py; sync-words.js's words and `Take.kt`'s ids for a new instrument.
4. Regenerate the corpus; the Kotlin replays pass with no Kotlin change beyond those ids (the data is read from
   the JSON).
5. Docs: usage.md's instrument list.

**New family** (kalimba, bagpipe): all of the above, plus a Python module (its tables, its static data, its PDF
lines), its place in page.py (`BUILD_FILES`, the static block), a script registering `diagram`, `notes`, `rail`
(and `header`) in page.py's, book.py's and `ViewerAssets.kt`'s lists, a strum.js voice, CSS under its own prefix,
a Kotlin port of what the pages read with its exporter and vectors, and `pdf_text._instrument_lines`'s branch.

---

## 8. Questions put to the owner (all answered)

(Answered 2026-12-01: see "Owner's decisions" at the top. Kept here for the record.)

1. **On the flute (whistle, handpan), should the rail still offer the guitar's necks?** A fourth tab does not fit
   the 345 px rail. **Decided: three tabs, the instrument played first.**
2. **Should the harmonica's row leave Settings too?** **Decided: yes; the card follows the harp chosen on the
   rail's circle; the rail's Harmonica tab is untouched.**
3. **Whistle keys:** D only, or a key selector? **Decided: a selector, for both whistles.**
4. **Which handpan:** **Decided: D Kurd 9 and 10 as a chip in the Handpan tab, the 9 first, B♭3 to the right.**
   (Superseded by decision 6: D Kurd 10 alone, mirrored.)
5. **The handpan and Easy keys:** **Decided: yes, D minor and F major.**

Sources read for the new instruments: Woodwind Fingering Guide, tin whistle in D
(https://www.wfg.woodwind.org/tinwhistle/tw_bas_1.html, …/tw_bas_2.html, …/tw_bas_3.html, read 2026-12-01);
Wikipedia, "Tin whistle" (a whistle is named by its lowest note; a D whistle's range, D5 to D7; it plays D and G
major easily; the cross-fingered flat seventh; "+" for the second octave); handpan scales from makers' listings:
Sela 10-note (https://www.sweetwater.com/c1371--Sela_10-note_Handpans), Sela D Kurd 9+3
(https://www.thomannmusic.com/sela_sehp203_harmony_d_kurd_93.htm), Nebula D Kurd 10
(https://www.thomannmusic.com/nebula_handpans_d_kurd_10_bronze_02.htm), Schlagwerk D-Minor Kurd 9/10
(https://www.schlagwerk.com/en/product/handpan-d-minor-kurd-9-notes/), instruments-du-monde handpan scale guide
(https://instruments-du-monde.com/en-us/blogs/handpan/handpan-scale), Lark in the Morning D Kurd 10
(https://larkinthemorning.com/products/handpan-in-d-kurd-tuning-10-note).
