# AGENTS.md: viewer/: the sheet's pages

What a sheet's page is made from, music theory, the bar, the rail, layers and Back, the settings kept for every page.

## viewer/

- **What a page is made from** is `page.BUILD_FILES`, hashed into `page.build_version`: a module the viewer comes to
  import goes there (test_viewer_book.py checks).
- **The recording's place**: a sheet's page ends its data with `page.RECORDING_PLACE`, the block `recording`, `null`,
  exactly once, and its policy carries `media-src 'self'` (`_page`'s `media`; no other page has either). It is never
  written into the library filled: caracole serve fills it as it sends the page (web/recording.py), and so does the
  app's server (`Recordings`), so a file from disk finds `null` (test_viewer_recording_place.py, test_web_recording.py).
- **The sheets' design**: `page.PAGES_VERSION`, in every page's head by `_page` (`pages_meta`, after the referrer,
  before the policy; PageFrame.kt alike), read back by `pages_version` (1 for a page without it); the root AGENTS.md
  says when to bump it (test_pages_design.py).
- **Music theory**:
  - theory.py, harmony.py and `voicings.voicing_keys` keep their answers, so `Chord` and `Key` stay frozen with every
    field compared, and a list handed out is a copy (test_viewer_theory.py, test_viewer_harmony.py).
  - harmony.py's docstring holds the rules where music theory reads a chord two ways (B♭ in C is borrowed from C
    minor; D in C is V/V only going to G; C7 in C is V7/IV only going to an F that is no dominant seventh): change a
    rule there and in its test.
  - keyread.py is the one key reader (the harmonic sections plan, Milestone 2): the tonic first (its cadences, the
    Aeolian bVI-bVII-i and bVII-bVI-i among them, where the song starts and ends, and twice the weight its major or
    minor key holds, which read a minor song or loop begun on its bVI or bVII as minor, not a Lydian bVI or a
    Mixolydian bVII; in eighths of a weight, so a chord weighing 1 or 1000 reads the same key), then its mode among the
    seven, a blues pass (dominant sevenths on two of I, IV and V, their major or open chords three quarters of the
    weight, the I never minor: a turnaround's ii7 and secondary dominants, or a minor blues, are none), lifts of +1 and +2 found before any key work (each ending where the music comes back down; a
    two-chord sequence a step up is none), a section's own key only when its tonic holds it whole and a quarter of it lies outside the song's key (a chorus on vi, IV or ii of the same notes has none), and the margin (never negative) and doubt (`10 * margin < score`), in whole numbers with fixed tie-breaks so the phone
    can read the same key to the byte; its docstring holds the scoring (test_viewer_keyread.py). theory.estimate_key
    (one section, a weight of 1 a chord) and keys.py's `estimate_key` read through it: there is no other estimator.
    `harmony.progressions(..., keys=)` reads a section in a key of its own (a lift's, a bridge's).
  - sections.py reads a section's label as its kind (`KINDS`, or a letter `A`-`D`) and number (Milestone 3), through
    `SYNONYMS` in every language the owner's library has, folded with `normalize.fold` and cut into words with ASCII
    tests alone (no Unicode class, so the phone cuts every label the same); a phrase of `MODIFIERS` ("final") is
    a kind only in a label with no other ("Final Chorus" a chorus, "Final" the outro); a label it doesn't know (a musical's
    singer, "ODYSSEUS") is None, kept by its caller (test_viewer_sections.py). A number before an attached x
    ("2x") or the word "vez", "veces" or "times" (`_REPEATS`) is a repeat's, not the section's; one past a Long is
    9223372036854775807, as the phone reads it, never `int()` of a long run. A synonym joins the table only when it
    plainly names a kind: a singer's name never does. `fill_from` gives a chordless section of a known kind the
    first earlier one of its kind with chords (number 1 or none), `song_form` the form ("AABA", "ABAC" from the
    letters, an Ending 2 playing again the letter before its Ending 1; "12-bar" from a section's name) and `plays`
    a loop's repeats across the song; progressions.py writes them into the record. `part_names` names each
    section, a part, from its heading (its docstring's "A part's name"): as written when alone, numbered where it
    repeats ("Chorus 1", "chorus 2"), in brackets where the heading ends in a digit or a plain name would meet
    another part's ("Chorus (1)"), "Section N" with none; one name a part, the library's and the sheet's. The phone's
    `viewer.harmony.Sections` ports it whole (harmony.json's `sections`, `vectors/harmony/sections.jsonl`).
  - colours.py finds a section's harmonic colours (Milestone 4): `COLOURS` is the rules as data, one row each
    (its kind, its patterns as numerals, its mode, what it needs, its name, `heard_as` and `source` copied from the
    spec's colour table, test_viewer_colours.py checks they are there); `colours_of(sections, key, uncertain=,
    auto=, ireal=, bass=)` reads the record's sections in the viewer's key (a section's `in` in its own), a colour
    only where its loop is played twice across the song (`sections.plays` by the sections' `key`), the longest match
    winning, key colours held back while `uncertain`, none of the bass or extensions on an auto sheet, `JAZZ` alone
    on an iReal chart; a rule that turns on a chord's third (a `chord`, `ending` or `pair` rule, a modal shuttle)
    needs it written, so a sus or power chord borrows nothing; in a minor key its V and vii° are the key's for the
    chromatic steps (`_MINOR_OWN`), and a chord written ° or ø takes no part in P, L or R; a deceptive cadence is
    never a loop's seam nor in a section on its own last chord; borrowed is Ionian's alone (a rule's `mode` may name
    one mode); the ♭VII's V is one written with its third in the song's own key. The bass rules (lament, pedal) need
    `bass`, which no caller passes (None or no list is none): they never fire. Every
    rule has a positive test and a near miss a chord away; a record of odd types reads as no colours, never raising.
    A new rule copies its source and how it is heard from the spec, never invents them.
    `CHIPS`, the colours the library page offers, are read from colour_shares.json beside it, the dry run's
    measure of the owner's library (tests/helpers/harmony_survey.py `--write-shares`): a colour found in 20‰ to
    250‰ of the songs (`LOW_PERMILLE`, `HIGH_PERMILLE`), none of its `struck` ones, each struck with its reason
    after a precision check by hand under 800‰ (the plan's Task 15; its reason and numbers are the struck entry). A new
    dry run rewrites the counts and keeps `struck`; a colour is unstruck only by a new precision check.
    progressions.py writes each section's colours into the record whatever `CHIPS` holds (`caracole search --colour`
    finds any; `SHARES`, the file as read, gives a struck colour's reason); the page's chips are `CHIPS` alone.
    A sheet's Harmony tab says each section's colours too (harmony_tables.py: each mode's `progressions` row's
    tenth, read in that mode's key with no doubt, auto sheet or iReal Pro chart, which the page can't know, none
    struck; the data's `colours` their names and "often heard as"), the owner's ask of 2026-12-09.
    The phone's `viewer.harmony.Colours` ports `colours_of` whole and reads `CHIPS` and the shares (their `struck`)
    from harmony.json's `colours` (`vectors/harmony/colours.jsonl`): a new rule, table or dry run regenerates the
    corpus.
  - version.py names and shapes every chord as viewer.js does, so a PDF made in a version is what the viewer shows
    (test_viewer_version.py compares the two in Chromium).
  - viewer.js computes no music theory: a chord's numeral, its line, its notes, its solo scale and the key's scale are
    looked up in harmony_tables.py's tables, whose texts name notes as the page names them in the key shown
    (test_viewer_numerals.py checks them against harmony.py on every transposition).
  - Nor does harptab.js: a hole's note on any harp is harp.py's `hole_tables` (`hole_note`), its name
    `theory.spelling`'s, a group's effects the data's (`groups[i][2].fx`, which `drawGroup` draws again), how the tab
    was read Python's words (test_viewer_harp.py, test_viewer_harptab_page.py, test_viewer_harptab_notation.py).
- **A sheet's lines** (page.py `_line_html`): a chord-only line that writes bars (`sheet.BAR`) is a row of
  `span.barcell`s, each chord's beats from `sheet.bars` (`BEATS` a bar, shared evenly). It is still one
  `p.l.chords`, so the data's `pinyin` keeps its lines. A word a chord falls inside (`_glued`) is one `span.word`,
  which wraps whole; a line's columns are `p.l .s, p.l .w`, nested or not (viewer.js `fit()`, viewer.css's pinyin
  rules), never its children (test_viewer_lines.py).
- **A sung line too long for its column** (the owner's asks of 2026-12-18; viewer.js `fit()`, viewer.css; the
  sheet's alone, not a harmonica tab's): `fit()` tries it closer, that line alone (`.close`: its letters and words;
  then `.closer`: a step smaller too), keeping a step only where it puts the line on one row, so a chord never wraps
  to sit under the words of the row before; one that still wraps hangs its next rows 1.5 em in under its first
  (padding and a negative `text-indent`, reset inside its columns), and a next row with no chord keeps no chords' row
  (`.w.bare`, not on a line with readings): the line reads as one (test_viewer_lines.py). A line whose columns, at
  the closest step's smaller text and spacing (`mayClose`, its `CLOSEST_*` the stylesheet's `.close` and `.closer`),
  could never run on one row is not tried: each try lays its words out again, and a phone's song of long lines took
  15 times as long (test_viewer_toolbar_overlay.py).
- **Bars** (the owner's pick of 2026-12-18, the design canvas's option D, and their words on its first draft, "off by
  one"; test_viewer_lines.py's bar tests):
  - a cell's children are its beats (a chord, a mark or a dot each: `_bars_html` writes nothing else in one, and
    viewer.js adds nothing), which viewer.css lays as a grid, a track a child, each the bar's width over its beats
    (`1fr`), every mark at the start of its slot, a chord as a dot: from a chord to its first dot is as far as from a
    dot to the next, and the last dot keeps a whole beat before the bar line. A name too long for its slot widens its
    own alone (a track's least is its content), never wrapping;
  - the cells are at their own width, never stretched over the line, every bar of a section as wide as its widest:
    viewer.js `barWidths()`, first in `fit()` (so at every render, each trial column of `layout()`, a resize, a
    preamble unfolded: another key or numerals beside the names measure again), writes `--bar-w` on the rows' parent
    (a section, or the notes before the song), in em of their text. At ease a beat's slot is `BEAT_EM`'s 1.5 em, or
    the section's widest name with .45 em after it (2.25 em at most; a longer name has its own slot); the bars are
    at ease where the column has the room, and closer, down to each beat at its own width, where that keeps a
    written line's bars and its repeat marks on one row (the owner's first rule for a phone: never a line's bars over
    two rows where they can fit); where even that doesn't, the section is `.snug` (its names .75 em, its dots
    closer) if a line more then stays whole; a line of more bars than the column holds wraps between cells, into rows
    as even as they come, each row's first bar line under the one above (every cell is drawn over the one before it
    by a bar line's width, which the line's padding gives back);
  - without the script (and printed from a page whose script never ran) a bar is 7 em, or as wide as its names need;
    printed, the widths are the screen's last, in em;
  - `.sheet.measure` (`widest()`) reads a row of bars with its bars at their closest (`--bar-min`, which
    `barWidths()` writes beside `--bar-w`): the least it runs unwrapped, so columns may be narrower than four bars at
    ease; `layout()` then fits each trial column of a song with bars (`fitIn`), whose bars follow the column's width;
    and `mayShowWhole()` counts a row of bars at its own line height (1.2), lower than a line of text;
  - a row's cells are as tall as each other (`align-items: stretch`, `min-height`), a bar of chords alone as one with
    dots, their marks centred in them; the playing bar's cell (`.barcell.at`) and its filling bar are positioned
    pseudo-elements, no tracks of the grid.
- **A sheet's spacing** (the same pick): sections and the notes before the song .7 em apart, two lines .22 em (a
  wrapped line's rows still touch: D3's rule at a smaller distance, on a phone too, the owner's word that the tighter
  spacing reach the app), two rows of bars .15 em, a row of bars and a line .4 em; the harmonica tab's page keeps
  its own (1.05 em, .12 em).
- **strum.js**, inlined before viewer.js (and in a songbook), is the one place a page makes sound:
  - a plucked-string synthesis into AudioBuffers, no sample, worklet or request;
  - an AudioContext only on a tap (`navigator.userActivation`), suspended when the page is hidden or silent, resumed
    on the next tap.
  - `caracoleSound.play` is what a part that plays chords in sequence calls (its header documents it; the Harmony
    tab's ▶ does), never another synthesis (test_viewer_sound.py, test_viewer_harmony_tab.py).
  - It times a progression on the context's clock alone (a strum it comes to late moves the rest on, never two
    crammed together).
  - Every stop (■, another ▶ or strum, the Harmony pane left, the page hidden or left) leaves no note to begin and no
    timer of it, even when the notes cut tell they ended late.
  - A sound asked while the context wakes plays only if nothing was asked after it, and a context woken for nothing
    sleeps again.
  - test_viewer_sound.py's `SCHEDULE` records each note and timer the page makes, and plays a slow device on demand
    (a resume held, `ended` events late).
- **The head's facts** (page.py `facts_html`'s `dl.facts`, viewer.js `drawFacts`; harptab_page.py's `p.facts`, its
  parts `span.fact`, " · " before each but the first in a `span.sep`, HarmonicaPage.kt `harpLines`): each fact whole on
  its line, wrapping between them; a dot only between two on one line, never at a line's start or end (viewer.css:
  each fact's dot in a `--sep` of room before it, the box starting that room left of the head's edge and clipping it,
  so a line's first dot is cut away; the sheet, a songbook's song and a harmonica tab).
- **What a sheet says of itself, in the head's facts** (page.py `facts_html` and `sheet_facts`, PageHtml.kt
  `factsHtml`; test_viewer_sheet_facts.py, test_viewer_credit.py). The owner's asks of 2026-12-18: three lines under
  the head (a notice's band, the video's credit, "Tempo: 136 bpm" as the sheet's first line) made "1 line, instead of
  3", "Chords from <model_name>" in the notice's place, then no line of their own at all, "every pixel above the song
  counts": the head as short as it can be.
  - The row's order: Key, Capo, Tuning (how the song is played, which viewer.js `drawFacts` draws again at every
    change), then the sheet's own, as written and kept by the script (`SHEET_FACTS`): `div.fact.tempo` ("Tempo 136
    bpm"), `div.fact.notice` ("Chords from BTC"), `div.fact.credit#credit` (the video).
  - The tempo is the one the notes before the song state (`noted_tempo`). Their line that states it is left out of
    the notes the page draws (`_shown`, `_tempo_line`, `_without`: no notes at all where it was their only one), on
    the page alone: the ChordPro text keeps "Tempo: 136 bpm", and with it the PDF, a songbook's PDF, the Guitar Pro
    page's tempo and `sheet.parse_sheet`'s `tempo`. A tempo stated in the song (no notes before it) stays its line
    there, and the facts say none.
  - The model is the one that heard an auto sheet's chords, as its version's raw names it (autochords/sheet.py
    `chord_model`: `models["chords"]` less its hash, else `model`, in `MODEL_WORDS`' words or as recorded), which
    render.py hands the page (`build_viewer(model=)`, never in the inputs a page is held by); a raw that names none,
    and a songbook's song (read from its .cho), say this build's own, `MODEL`, the one place it is written. The phone
    reads `MODEL` and `MODEL_WORDS` from the corpus (`SheetHalf.chordModel`).
  - The video's fact is filled by viewer.js: its `dt` YouTube's mark, its `dd` the title's link and `span.by` (a
    dash and `span.channel`). It never wraps and never takes a row of its own while 9em of it fit: what doesn't fit
    is cut with an ellipsis, the channel first, then the title (the link's `title` says both whole). The link is a
    thumb's target, 44 px tall, by padding and margins that cancel out; the facts' clip reaches 12 px over and under
    their box for it.
  - Below 600 px the row is two at most for the usual key and tuning: the channel isn't shown and the tempo goes
    without its label (kept for a screen reader). A long key line ("Em shapes · sounds F#m (+2)") can make a third.
  - From 1200 px, on a screen, the facts are on the toolbar's row, right of the tools (and the byline where the row
    has room for it whole and `FACTS_LEAST` more) (layers.js `toolbar()` puts
    the head's `dl.facts` last in `.bar-in`; viewer.css), while that row is `FACTS_ROOM` (1000) px wide at least: on
    one row or two within the tools' height, a third cut away, so the toolbar keeps its 56 px (`--toolbar`). Every
    fact is seen somewhere: where a fact lent would be cut away or run past the row's end (`factsSeen`), the byline
    goes back to the head first, then the facts (kept so at that row width and those words, so another `place()`
    moves nothing to and fro; `drawFacts` calls `place()` as their words change). On a narrower row (a rail open beside the song), below 1200 px, and for print (the bar isn't printed) they are back
    at the end of their head. A harmonica tab's page (`p.facts`) is left as it was.
  - None of it is part of `article.sheet`: nothing of it is in what `layout()` measures (the owner's word: it takes
    none of the song's room), so a song chooses the same columns with and without it.
- **Versions**: kinds.js (`window.caracoleKinds`, inlined on a sheet's page after layers.js and before viewer.js, which
  attaches it with its layers and `carry`, its `vAddress`, and on a harmonica tab's page before harptab.js) draws, from a sheet viewer's data `versions`
  (sheet_versions.as_data, with each entry's `this` and the one's provider, `sheet`) and `kinds` (render.py
  `_kinds_data`), the version line on the artist's line, no box (page.py `byline`, `.byline`: "Chords · Ver 3 of 13 ·
  ★ 4.86 (408)") with an icon a kind the
  song keeps and how many, and the list it opens; no ‹ ›, the list opens each kept version (test_viewer_versions.py);
  the songbook has neither.
  - The list's place: on a phone a sheet from the bottom, docked on the bar as the settings are (one of `DOCKED`);
    from 900 px a popover under the line, never a rail (no `data-panel`: the song's column stays), beside the settings
    or the key list: kinds.js's `place()` calls layers.js's `placeUnder(list, #ver-now)` (its `--pop-top` and
    `--pop-left`, 6 px under the line's box, at its left, in the page's coordinates, so it scrolls with the page),
    which viewer.js's `place()` calls as a layer opens or closes and the window resizes.
  - The popover keeps 8 px within the window less the rails (the room body's padding leaves them: `data-necks`,
    `data-panel`), as wide as fits there (`--pop-room`), and ends above the bar (`--pop-y`, its top in the window as
    placed, in viewer.css's `max-height` with `--foot`), so its own scroll reaches its last row on a short window;
    its head (its ×) is sticky at every width (test_viewer_versions.py's short window, rails and resize tests).
  - The list is a tile a kind (`#kind-groups`, `section.kind-group[data-kind]`, its `h3`'s button `.kind-head` opening
    its `.kind-rows`, this page's kind open at first), in the song card's look (viewer.css's copies of
    library_assets/tiles.css's `.tile-*`, `.card-label`, `.card-rows`): Chords first (`#ver-items`: every version UG
    has, or the chord sheet alone, the one being read tinted; a row's end ✓ Default on the song's sheet, Use where
    caracole serve can make it that, Default on caracole's pick while a `[pin]` chooses another, Keep on one not kept;
    `#ver-acts` under them holds what no row can offer, from a file the commands to copy), then each other kind in the card's
    order, a row each named as the card names it, a tap from the list: a harmonica tab's page with `carry`, a Guitar
    Pro file caracole serve draws its `/guitar?file=` page (served alone), a text tab and a game music tab their
    `/guitar?file=` page too (served alone; a server with no alphaTab sends it on to the text), each with screen.js
    `carry`'s hash (the theme, the minutes; the bare address in `data-guitar`, written again by `links()`, as the
    settings' rows by viewer.js `guitarLinks`), any other file the file itself; this page's own row tinted,
    `aria-current`, no link. Where it has a Guitar Pro group it is the one way to a song's Guitar Pro
    files, the settings with no Guitar Pro row; on a page whose list has none (an auto sheet kept beside a human one:
    no `kinds`, render.py) the settings' row (page.py `_GUITAR_ROW`, `lists_guitar`; SheetPage.kt `listsGuitar`,
    from the kept `guitar` and `guitarDownload` data) is: one way, never two and never none (the owner's ask of
    2026-12-01).
  - Its icons are the library card's: `GLYPHS`, rows.js's drawings copied (with its `check`, the tick), and
    `GLYPH_OF`, card.js's glyph of each kind, no two kinds one glyph: a library lane that redraws a glyph, or draws
    a kind with another, changes kinds.js too (test_viewer_versions.py
    `test_the_sheets_glyphs_are_the_librarys_and_each_kind_has_its_own`).
- **The parts it was opened at** (the spec's 3A, docs/superpowers/specs/2026-12-10-jump-to-parts-design.md): the
  data's `parts` (page.py `part_names_of`, right after `shapes`; PageData.kt alike) names each section by its place;
  viewer.js holds one found set, `found` (`{ words, parts, at }`, never in `state` nor the browser's storage), read once
  from the address outside a songbook (`foundOf`: `parts` places below `data.parts.length`, each once, in the song's
  order, `part` the current one's place, else the first, `lens` its words cut at 40 code points; none left, none) and
  changed by `setFound(next, scroll)`. While it is set: each of its parts' `section.sec` is `found` (a wash of the
  accent drawn by a shadow, so no line moves; a chorus's rule stays) and its heading a `span.found-tag` of its words
  (`textContent`) before `.prog-of`; the page opens with the current part's heading at the window's top, no animation
  (a reload or Back/Forward into it, `performance`'s navigation type, keeps the marks and the part, and goes to the
  part only where nothing put the reader back: at once where the entry it loads at has `history.scrollRestoration`
  "manual", read as the script starts (`restored`: a layer's, layers.js, which Back from a page a layer's link opened
  loads in a WebView with no page cache); else once the load has settled (`load`, then two frames) if the page is
  still at its top (Firefox restores nothing on a reload of a page served with a sandbox and COOP) and no hand of the
  reader's came first (`reveal.touched`); test_viewer_found.py),
  a step smooth unless `calm`; `#found-pill` (`.pill.found-pill`, made in the script right before `#sheet`: fixed on
  the screen, it comes in the document where a keyboard meets it before the song, after the toolbar from 1200 px,
  never after the whole sheet; `data-controls`): "<words> · part i of n", ‹ and › (`#found-before`, `#found-next`: "The part before: <name>", "The
  next part: <name>", `aria-disabled` and inert at their end, the focus kept there, hidden with one part) and ×
  (`#found-clear`, "Clear the marks", the focus then on the current part's heading); its words a polite live region;
  over the bar, on a docked pane's top edge (`html[data-dock]`), from 1200 px at the window's foot over the song's
  column; the page's foot keeps its room while it shows (`html[data-found]`'s `--pill`); hidden below 1200 px while the
  scroll's pill shows (from 1200 px both show), while the Harmony pane shows (`:has`) and over the whole-screen
  Instruments sheet. `save()` keeps `parts` (its commas raw, `parts=0,1,3`), `part` (only past the first) and `lens`
  (only with words) while it is set and drops them when it isn't; `vAddress` and the export's address never carry them (test_viewer_found.py).
- **What moved**: viewer.js's `moved()`, how far the chords shown moved from the sheet as written by your hand (the
  shapes' move on an instrument that takes a capo, so a sheet's capo taken off is "no capo · +2"; the transposition
  alone on one that takes none), is the one count the bar's key and the header's Key say: the bar's key says the
  key's short name with the move in brackets ("Bb (+2)", "Am") over the mode in a word, or over the capo's words while
  the capo differs from the sheet's (`keyShort`; a sheet with no key, Transpose over `changes()`)
  (test_viewer_bar.py, test_viewer_header.py), and the key list marks (`mod12(moved())`). The bar's − and +
  (`#t-down`, `#t-up`) and the key list are the ways to transpose (the owner's ask of 2026-12-01: one way
  each); the key list's key as written and Reset all the ways back (the settings have no Transpose since the owner's
  pick of 2026-12-01, docs/superpowers/specs/2026-12-01-sites-and-sheet.md).
- **The Tuner** (page.py `_CONTROLS`' `a#tuner`, left of Instruments; viewer.js `tunerLink`): a link to `/tuner`, the
  page of its own that may hear the microphone (web/AGENTS.md), written hidden and shown where the page is served alone.
  Its fragment carries the page's address with its choices (`from`, the tuner's ‹ back), the tuning of the instrument
  the sheet is drawn for, as the facts say it, and the screen's choices. A harmonica tab's page, whose bar is its own
  (harptab_page.py), has none. A page that has loaded its recording isn't kept by the browser, so a press with the
  player open leaves its place in the history's state (`caracolePlayed`), and the page come back to stands the player
  there, paused (player.js `stand`; test_viewer_player.py).
- **The bar in larger text**: the app's pinch draws the text alone larger, and the bar's boxes are in pixels, so the
  word under an icon grows one and a half times at most, and not at all on a phone with Play (viewer.css `.bw`'s zoom:
  `--grown`, how much larger the text is drawn, as a root line tells, and `--most`).
- **A chord's card** (page.py `#card`, viewer.js `drawCard`; the owner's pick of 2026-12-01, 6 G): its head (the
  chord, Circle & keyboard an icon, ×); `#alts`, one row of `button.alt`s, the chord as written first (`.written`),
  then each alternative, each a small diagram of its first shape (an instrument's own picture where `drawnBy` gives
  one; its name alone where neither), the one shown `aria-pressed` and ringed, its picture `#diagram`, "2 of 4" under its name
  (`.count`); a tap on another picks it (`pick`), a tap on the one shown its next shape, round to the first
  (`keepAt`), each heard (`hear`); the arrows move the focus along the row, one Tab stop; `#shape-note`; Use (Play …
  for every …); `#card-notes`, the notes and the solo scale on one line, their intervals and the scale's notes in
  titles. On a phone every card is as tall as what it holds, the notes line right under the shapes (no 320 px kept for
  a chord box since the owner's ask of 2026-12-04, and no empty line for a hidden Play … for every …), at most
  75 % of the screen, past which it scrolls whole (test_viewer_panels.py, test_viewer_shapes.py, test_viewer_sound.py,
  test_viewer_instruments_page.py).
- **The settings** (page.py `_CONTROLS`' `#panel`; test_viewer_panels.py): the head (Settings, then Hide controls,
  `_FULL_OPEN`, and on a sheet Export PDF, `_EXPORT_ROW`, icons named and titled, Export's title the version in words,
  `exportLink`; then ×), four sections under small headings (`.set`, `h3.set-head`: Text, Key, Show (Strum volume
  last, `#sound-row`, its label `#vol-lab`), Screen); the head and the heading in view stay as the rows scroll
  (sticky, `--panel-head`: viewer.js `panelHead`, the head's height, as the panel opens and on resize); a
  section none of whose rows shows hidden (viewer.js, after the volumes); Text first, one line (`#text-line`: the
  size's A−, `#fs-now` and A+ at the left, the theme's Auto, Light and Dark at the right, no label but the heading,
  each button 44 px; Export's command box goes before it, `_SHEET_CONTROLS`), so ⋯ shows on every sheet, on one with no chords Text, Screen and Show's rows for the words alone (Key's rows,
  the chord names, Role colours, All chord shapes and Strum volume hidden: test_viewer_bar.py); Mode a menu (`#mode-pick`, the song's marked
  "· original", what the mode sounds like its title and description); Role colours' legend in its title and
  description (`#roles-said`); the Guitar Pro row (`_GUITAR_ROW`) in Show after `_GUITAR_AFTER` (`_with_guitar`,
  SheetPage.kt `withGuitar`); Reset all at the foot. The instruments plan edits this panel: keep it plain.
- **The key list** (page.py `_KEY_LIST`, `#key-list`): the bar's key is a button (`#key-now`, `aria-expanded`;
  disabled on a sheet with no key) that opens the twelve keys in the mode played, `data.keyNames`' names from the
  chords as written on this instrument (`writtenAt()`: the sheet's capo folded in on one with no capo), the first
  `.key-as` "· as written" across its row; `chooseKey(k)` transposes there the nearest way (`step`, the capo kept),
  then closes it. Under its head `#key-from` says where the sheet's key came from ("The sheet's key Am, from the
  tab", hidden where `key.from` is ""), which the head's Key line no longer says. A layer in `DOCKED` and `rails`; book.js's `busy()` keeps the arrows with it; the harmonica tab's
  page has none (test_viewer_key_list.py). A button being no live region, `#key-status` (page.py, beside
  `#scroll-status`, outside the bar) says the key's line as − and + move it (viewer.js `sayKey`: not on load, nor
  while the settings' outputs or the key's own name say it; test_viewer_bar.py).
- **The rail of necks** (from 1200 px) is the overlay, overlay.js's:
  - each chord of a neck's pane a `.nk`: its name and beside it the line of its shapes' frets (`.nk-chord`,
    `.nk-legend`: "tab open 3 5", muted, the one played in the text's colour; the owner's pick of 2026-12-01),
    each fret word with a dot of its shape's colour (`.nk-sw`), the dots parting the words where " · " did; the shape
    in use solid, the others faint,
    each a radio named in full (`neckLabels`: "2 · fret 3"), one Tab stop a chord and the arrows from shape to shape,
    then its neck, whose dots a tap picks too (test_viewer_necks.py). `.nk-head` is the rail's own sticky head;
  - its top two choices, Sheet for (the instrument the sheet is drawn for: `state.inst`) and Showing (the pane open:
    `showing`, the page's alone, reset to the sheet's instrument by each page and by a new Sheet for), every
    instrument, then Harmony; a harmonica tab's page Showing alone, Harmonica and Guitar (test_viewer_overlay.py).
    An entry's little icon is overlay.js's (`ICONS`, `iconOf`: currentColor, `aria-hidden`, a word under those that
    share one, `MARK_OF`; the guitar's, ukulele's and harmonica's rows.js's paths; the owner's ask of 2026-12-04).
    Each a row of one box (`.ov-choice`), its name, the one chosen's (`.ov-val`), and a radio group of icons
    (`#necks-sheet-for`, `#necks-showing`, `.ov-seg`, an entry's id its `data-id`, its name its `aria-label`), or of
    names where there are two, one Tab stop, the arrows going round; scrolled sideways on the phone's sheet;
    overlay.js's `page` is `menus()`, `setSheetFor`, `setShowing`, `instrument(id)`. An instrument's pane is its own
    drawing where its script registers ``rail`` (the winds, the whistles, the handpan: viewer.js `instrumentPane`,
    `viewFor(it)` where that instrument would play the song, `shiftFor`, overlay.js `draw`, the pane marked
    `data-inst`), else its necks; the piano's pane: its key's scale on a keyboard (`keyKeys`), dots as on the neck,
    then a grid of the chords' keyboards (viewer.js `pianoPane`, each the inversion the card picked where the piano is
    Sheet for, the grid picking nothing, every keyboard C4 to B5, `PIANO_WINDOW`, so one size, two a row on a phone,
    under each its name in bold and its notes muted, `toneWords`; no left hand: a position is the right hand's notes
    alone, instruments.py `piano_positions`, so what is heard is what is drawn; a piano chord's card two a row too,
    "Root position", "1st inversion" its line; the owner's pick of 2026-12-04:
    test_viewer_necks.py, test_viewer_instruments_page.py); a shape picked on necks other than
    the played instrument's is the rail's alone (`railAt`, by instrument); the rail, the sheet and the bar's buttons
    are named Instruments, its Hide "Hide instruments", whatever it holds, and a ``rail`` that throws leaves an empty
    pane (test_viewer_rail_instruments.py);
  - Harmony (D12 B), a sheet's with a key (viewer.js `hasHarmony`, where the settings' Harmony row was: no Harmony
    panel, no row), is the page's own pane, overlay.js's `page.harmony(pane)`, drawn on each draw while it shows
    (`harmonyPane`: `#harmony-key`, the key's neck, which then leaves the sheet's instrument's pane where the necks are
    the instrument played's, `necksAt().played`, or that pane is an instrument's own drawing (the guitar's neck at its capo,
    ruling R1), else stays heading the guitar's necks, `#tempo-row`, `#progs`: a row a progression (the spec's 4B),
    `li.prog` a group of the mode's rows whose numerals as shown agree, in the order of each group's first part
    (`data-n`, the part its ▶ plays: `drawPlaying` keys the row by it), "×N" only where every part's repeats and
    variations agree; its parts by name, `button.part` (`data-part`, its place; named by `partName`, the data's
    `parts`), then `.prog-brief`, its name, colours and ending in short; a chip a chord, `.prog-ch`, the chord as the
    page shows it (`label`) with its numeral `.pn`, the one playing `.on`, past `LONG_CYCLE` (16) folded (`.over`);
    and `.prog-fold`, which unfolds `.prog-more` (kept while the page is open, `unfolded`): `.prog-about`, the first
    part's colours, `.prog-colour` "Axis · often heard as …" each, then `.prog-what`, its name, what it contains and
    how it ends, and its songs. A part's button does `setFound` the row's parts (its words
    the first colour's name, else the numerals joined by "–", cut at 40 code points as `lens` is: `wordsOf`), that one current, "jump", the pane left as it is: a
    chip of the current part again only goes back there; `drawPartChips` (drawn with the marks) lights, by
    `aria-pressed`, every chip whose part is in the found set, whichever row holds it, and the current one's
    `aria-current` (underlined, not told by colour alone); a songbook's song marks nothing, its chips only go there, with
    no `aria-pressed`; and Songs with each colour the library offers as a chip, `.prog-col`, `#colour=`), each
    control with a `data-f` the
    focus comes back to, its sizes the rail's `--nk` times the phone's (text in em, targets and room in
    `calc(… * var(--nk))`); leaving it (`setShowing`, another pane; `close(necksEl)`; `showNecks(false)`; `drawNecks()`
    drawing no Harmony pane while one plays) stops every sound, as the panel's ✕ did (`stopPlaying(true)`), and while
    one plays `#harmony[data-playing]` keeps a songbook's arrows (book.js `busy()`; test_viewer_harmony_tab.py,
    test_viewer_sound.py, test_viewer_songbook_browser.py);
  - its tempo (`#tempo-row`, `state.bpm`, `BPM`'s 40–200) starts at the song's where the sheet states one (sheet.py
    `_TEMPO`: a line alone, "Tempo: 120 bpm", an auto sheet's head's, merge.tempo of the beats heard; the data's
    `tempoSheet`, `sheetTempo`), else at 80; a kept `bpm` counts only where the record's `tempo` is the sheet's now
    (none, or the same), so a sheet that came to state one starts there; its words say "the song's" while it is
    (`tempoWords`, test_viewer_harmony_tab.py, test_viewer_reload.py);
  - viewer.js and harptab.js hand it what they look up, and Harmonica's notes, scales and harps are harp.py's tables,
    by steps above the tonic as the song sounds, a transposition moving every harp and a capo none
    (test_viewer_harp.py, test_viewer_overlay.py, test_viewer_harptab_browser.py).
- **Below 1200 px** the bar's neck (`necks-open`, after the key) slides it up as the phone's sheet (the page's
  `sheet()`, `data-sheet` half or full: its handle and ✕ for Hide), a dialog not modal and, in viewer.js, one of the
  layers docked on the bar (`--dock`):
  - each page opens with it closed, Scroll leaves it at half, the rail's Hide and the bar's `necks-toggle` don't touch it
    (test_viewer_overlay_sheet.py);
  - its handle (the head's whole strip, `touch-action: none`) is dragged as well as tapped (overlay.js, the owner's
    ask of 2026-12-04): the sheet's height inline while a finger moves it (`data-drag`), let go at the nearer of half
    and whole, closed a third of the half height or more below half or flicked down (`FLICK`, 0.5 px a ms), whole
    flicked up; it settles in a 180 ms animation of its height (none with reduced motion) and only then tells the page
    (`grow()`, `close()`), so `dock()` measures it at rest; where the finger lets go counts as its last move (a
    browser hands moves over once a frame, so a quick flick is no tap); its tests stamp each touch with its time
    (`Finger`), so a loaded machine never slows a flick into a drag; a moved finger's `touchmove` is prevented, so the browser
    starts no fling that would eat the next tap; a tap, Enter and Space toggle as before (test_viewer_overlay_sheet.py);
  - one control each (D11): the rail's button, `necks-toggle`, takes the neck's place after the key from 1200 px, and
    the strip of shapes has no button in the bar, ⋯'s All chord shapes (`strip-toggle`) its one switch
    (test_viewer_bar.py);
  - the strip of shapes shows by default here (`stripShown()`: `state.shapes`, null until a hand presses the switch,
    then true or false, kept per song; from 1200 px the rail holds the shapes and the strip waits for its switch),
    above the song's first section (test_viewer_strip.py).
- **A link held** (hold.js, inlined on every viewer page before its own script, and on the library page:
  `library_page.SCRIPTS`' `../viewer/hold.js`, the phone's LibraryAssets.kt `inFolder`): a finger held 500 ms, not moved
  more than 10 px, copies another site's address ("Link copied"), a file's name ("Name copied": its address is this
  caracole's own) or what a `[data-copy]` says, and neither follows it nor opens the browser's menu; a link about
  caracole is left alone, and a mouse's right click keeps its menu. Refused as the hold is reached, the copy is made
  again as the finger lifts; said only once made, in `#held-say` here (test_hold_to_copy.py).
- **Layers and Back**: layers.js (`window.caracoleLayers`, inlined on every viewer page before its own script) keeps
  a page's layers in the browser's history, one entry each while it is open, marked `history.state.caracoleLayer`
  (its depth, from 1), so Back closes the one on top and leaves the page only once none is open:
  - viewer.js's stack (`layers`, `{el, opener, nested}`, the last on top; `open`, `close`, `closeAll`, `topLayer`)
    says how many are open after each change (`restack()`: `layerHistory.sync(layers.length)`); a Back that takes k
    entries off closes the k on top and writes the page's address again (`save()`), and a layer the page closes itself
    (Escape, ×) takes its entry off with the address it wrote meanwhile (layers.js carries it down);
  - every `history.replaceState` in viewer/'s scripts passes `history.state`, never `null`, so an entry keeps its
    depth through what the page writes into its address;
  - below 900 px one layer at a time (opening one closes every other, but for a `nested` one, opened over another and
    leaving it open); from 900 px the rails (`rails`: the settings, the key list) one at a time, a card and the
    versions list beside them;
    `DOCKED` (panel, card, vList, necksEl, keyList) docks at the foot on a phone, the top one of them
    (`dock()`); a sheet has no Aa box (no `sizes` layer): its text size and theme are the settings' Text line;
  - a harmonica tab's page (harptab.js) has `"more"` (More's Text line, `#more`, `#sizes`), `"sheet"` (the necks' sheet), `"list"` (the versions
    list) and `"full"`: `layers`, `openLayer(name, opener)`, `closeLayer(name, refocus)`, one at a time below 900 px;
    from 900 px the list and the sheet open together, either over the other (the sheet closing full screen, the list
    opening over it); More's box giving way to the sheet and the list at every width, the top of the sheet and the
    list docked on a phone (`topDocked`, `docked`, `dock`, `restack`), Escape closing the top one; its More, a small
    box with the Text line (no settings panel); its bar's harp says the harp over its position alone (`#harp-why`,
    "1st position": why the harp, "with the record", is the header's), whole from 360 px ("12th position", the
    name's box reaching over − and +'s empty sides, a touch let through to them), below 340 px its short form
    ("12th pos.", aria-hidden, the long one a screen reader's), and a line's ▶ shares a `span.word` with the
    line's last column (harptab_page.py `_row_html`, HarmonicaPage.kt `rowHtml`), so it never wraps alone;
  - `history.scrollRestoration` is `manual` from a layer's entry on, so a step down leaves the song scrolled where it
    is, and `auto` again once the page is back at its own entry, for a reload;
  - a history that refuses entries (a `pushState` that throws) turns it off: the layers open and close as before,
    and Back leaves the page (test_viewer_layers.py);
  - the ‹ to the library (`a.back` without `data-sheet`: the sheet, a kept version, a songbook and its contents, a
    harmonica tab with no sheet) goes back in the history when the library is the page behind (pages 11;
    test_viewer_back.py), so the library comes back as it was left, scrolled, on its tab, with its search. layers.js
    itself listens for a plain click on one (a document listener: a songbook's contents run no viewer) and calls
    its own `leave(link)`, which prevents the link when it goes back: `history.go(-(pushed + from +
    1))`, past every layer's entry and the page's own, once a go of the page's own on its way has come (a layer a press
    outside closed), nothing settled meanwhile. The page's entries are marked in their state: the one a link loaded it
    at (`navigate`) `caracoleFrom` 0 and `caracoleReferrer` (the `document.referrer` it heard), an entry its fragment
    made (a songbook's next song, marked at its `popstate`, before book.js's `hashchange` loads the page again) one
    more, the referrer carried, a layer's entry its page's (test_viewer_layers.py's `FIRST`).
    `caracoleLayers.behind(link)`: `history.length` above 1 and that referrer (else `document.referrer`) the link's
    page, origin and path, a folder's `index.html` its folder, so `/` and `/index.html` the same, query and fragment
    left out. The link is followed at once where it isn't behind, the history is off or the entry is unmarked (a page
    opened by its address, from index.html's file, which sends no referrer, or a sandboxed page loaded again: Chromium
    keeps neither its state nor its referrer through a reload, so a songbook turned to another song there follows its
    link, where Firefox goes back); and after `LEAVE_MS` (500 ms) where the go took the page nowhere (no entry behind in
    the tab: `history.length` counts those ahead too), unless a `beforeunload` or `pagehide` said it is on its way out
    (a slow server), the layers' history going on as before; that `beforeunload` listener takes itself off as it is
    heard (or at `pagehide`), so the page left keeps none, which would keep it out of Firefox's back/forward cache. A served page in its sandbox keeps its referrer
    (`Referrer-Policy: same-origin`). The harmonica tab's ‹ to its chord sheet (`data-sheet`) stays a link: it carries
    the reader's choices in its address.
- **A pressed link is tinted until its page shows** (the page-transitions spec's D1): viewer.css
  `a[href]:active, a[href].pressed`, the accent at `--press` (16 % light, 24 % dark, a token in each palette's copy)
  laid over the link's own background as a `background-image` (`[href]` so that it outranks a hover); a filled
  `a.btn.primary` takes `--accent-hover` instead, its label readable; the ‹ takes the
  tiles' radius while pressed (`.back:is(:active, .pressed)`, guitar.css's `.gp-back` the same);
  layers.js's document `click` listener (before the ‹'s) sets class `pressed` on a link, a plain click nothing
  prevented (the main button, no modifier), whose address is another than the page's beyond its fragment (http, https
  or file), with no `download`, that opens here (no `target`, or `_self`), and `pressLink` on the ‹ its own listener
  takes back in the history; every `pressed` comes off at
  `pageshow` (a page the browser kept comes back with its classes) and `PRESSED_MS` (3,000 ms) on (a link the app
  answers natively leaves the page where it is). library.js and guitar.js keep the same rule on theirs. The tap
  highlight stays transparent (the owner's ask of 2026-11-23).
- **From 1200 px the bar is a toolbar** under the song's title (D13 C; test_viewer_toolbar_overlay.py), for viewer.js and
  harptab.js alike through layers.js's `toolbar(bar, head, busy)` (`{ wide, place(), edge(), room(pill, docked), wake() }`, neither
  script holding a copy):
  - `place()` puts `#bar` right after `head()` (`.page > header.head`; a songbook's shown song's own, `#sheet`'s
    parent's `:scope > header.head`) while `wide` (`TOOLBAR`, `(min-width: 1200px)`), back where the page wrote it
    (before `#pill`) while narrow, the focus kept on the control that had it: at load, and as `wide` changes; the tab
    order changes with it (the toolbar right after the title);
  - viewer.css's `@media screen and (min-width: 1200px)` block: sticky at the window's top once the title scrolls
    away, on the page's background, `z-index` 6 (over the song, under every layer and popover), a row of buttons in the
    phone's order, none pushed to the end, 56 px tall (`--toolbar`); `--foot` is the safe area alone there, and
    `html:not([data-full])`'s `scroll-padding-top` keeps what is brought into view below it; the bar's
    `html[data-panel]` inset is below 1200 px alone;
  - the key's pill keeps its floor (`min-width` 172 px: − and + at 44, the key at three quarters of "Ab mixolydian"),
    and where a rail on either side leaves `.bar-in` (a container, `toolbar`) under 44 rem (five tools with their
    words, the key at its floor: 701 px), the tools are their icons alone, their words visually hidden, still their names;
  - **an overlay** (the owner's ask of 2026-12-18): the song's columns keep no room for it (`songRoom()` is the window
    less the foot alone). In its place under the title (the page at its top) it always shows; stuck over the song it
    rests (`bar[data-idle]`: `.bar-in` faded and lifted, reduced motion a fade alone, the pointer let through)
    `IDLE_MS` (2.5 s) after the last scroll, pointer move, wheel or touch, and wakes at the next, never while the
    pointer is over it, a control of it has the focus (a click's too: resting, Enter would press an unseen tool), a menu of it is open (a control
    `aria-expanded`) or the page's `busy()` (a layer open); `wake()` as autoscroll pauses or ends. A touch that
    wakes it is the song's: `bar[data-waking]` lets the pointer through until `WAKING_MS` (400 ms) after the finger
    lifts, so the tap's click never lands on a tool that faded in under it. `room()`'s top is
    0 while it shows nothing (resting, asleep, full screen). Below 1200 px the bar at the foot is as it was (it slides
    away as you read down and back on a scroll up or a tap: the owner's overlay already, and no columns there);
  - the head's byline (artist, the version line, the kinds kept) is lent the toolbar's row too, between the tools and
    the facts, while the row has the room for the tools, the byline on one line and `FACTS_LEAST` (240) px more,
    back under the title on a narrower row, as the facts are; from 1200 px the row reaches right past the song's
    column to the room's right edge less `REACH_EDGE` (24) px, a `margin-right` of `--reach`, which `place()` measures
    (the body's box between the rails; the body observed, so a rail's coming or going moves it: a container query unit
    on the body kept a stale width in Firefox, and the row ran past the window), so a song in one column has
    the one-row head too (`lend()`; a sheet's and a harmonica tab's page alike);
  - it never slides away (the scroll handlers slide the bar below 1200 px alone); while autoscroll counts down and runs
    it is `bar[data-asleep]` (`visibility: hidden`, its room kept: viewer.js `dock()`, harptab.js `showScroll()`, at
    every width, where below 1200 px viewer.js hides the bar and harptab.js slides it, harptab.js's `showScroll()`
    again as the window crosses 1200 px), and `edge()` writes `--toolbar-bottom` on `<html>`, only when it changes (on
    scroll, resize and full screen's coming and going too), which puts the pill under it;
  - a card or a numeral's tooltip goes above its chord only where it clears the toolbar while it is stuck to the
    window's top (`place()`, `placeTip()`: `barFoot()` the ceiling, else the window's top: a card may cover the unstuck
    toolbar's pills while it is open; the window's foot the floor, `barTop()`); full screen hides it as the bar
    (`data-controls`), its handle staying at the window's foot.
- **The foot** (page.py `_footer`, harptab_page.py's, PageHtml.kt and HarmonicaPage.kt) is the files' links alone (the
  PDF's; on a harmonica tab's page, where the tab came from too), and a sheet with no PDF has none: the owner's ask of
  2027-01-01 took chords-db's credit, its licence and "Private page" off it. MIT asks that chords-db's notice go with
  every copy of its shapes, and each page holds some: so the whole notice is in the file, in a comment after the foot,
  seen by no reader (test_viewer.py). docs/usage.md credits chords-db to the reader.
- **The song's end**: `.page`'s padding is the bar's room (`--foot`), which `layout()` measures columns against (from
  1200 px the toolbar, an overlay, keeps none), and the pill's while it shows (`--pill`) below 1200 px alone: from 1200 px
  the pill sits under the toolbar, its room the toolbar's at the top (`room()`), and `html[data-pill]`'s `--pill` is
  0 there, so a song laid out again while it shows keeps its columns; the half screen of
  over-scroll is `.page::after`, never in it, and print drops it.
- **The line being sung** (viewer.js `lightSung`, viewer.css `.l.sung`; test_viewer_sung_browser.py): while autoscroll
  is on, the line of `songLines` (the lines `pinyin` reads) that the data's `sung` names at the lyrics' clock:
  - `sungClock`, in ms (`at`, and `since`, null while it stands): `run()` starts it once the count-in is over
    (`goClock`), `standClock` stands it in `pauseScroll` and `countdown` (Scroll pressed again while it runs) and while
    the page is hidden, which draws no frames (`visibilitychange`; it goes on once shown, never while hidden), the line
    lit staying; `endScroll` puts it back at 0, none lit; the line lit is the last timed line's at or before it, none
    before the first, nor for one sung nowhere (null);
  - a tap on a timed line's words, never its chords (whose card opens), while autoscroll is on sets it at the line's
    first time (`timeOf`); a finger pauses the scroll as ever, a mouse click pauses nothing; the scroll's speed is its
    own;
  - a band behind the line, `--sung` (light `#fdf1e4`, dark `#2f2418`, in both dark copies), a box shadow past its
    edges, so nothing on the line moves and a Chinese line keeps its columns with pinyin; its words and chords 4.5:1
    on it; no transition; none on paper (`@media print`);
  - none without `sung` (no timed lyrics, too few lines met) nor in a songbook, whose data carries no lyrics.
- **The recording played** (player.js, inlined after hold.js on a sheet's page alone; viewer.js attaches it, "the
  recording"; test_viewer_player.py; docs/superpowers/specs/2026-12-27-play-the-recording-design.md):
  - Play (`#play`, page.py `_with_player`, right before Scroll, whose disc it takes) shows only where `#recording`
    holds a recording this browser plays; it opens `#player` at the window's foot, playing at once. Play and Scroll are
    one or the other, each ending what the other began, as is a strum's sound (`stopPlaying`);
  - the clock is the `<audio>` element's `currentTime`, never a tempo or a count of its own, so the beat lit is the last
    one heard at or before it, however uneven the beats and the bars;
  - it is asked every frame only from `SOON` ms before the next change (a beat, a second, what `host.frame` answers: the
    sheet's next line or step) and while the page glides. In between a timer waits (`look`) and nothing is drawn: a
    frame for each of the screen's, the whole song long, is a phone's battery;
  - `#beats`: two rows of cells, the row played and the next, whole bars of the song's usual length in each
    (`rowsOf`), named by the sheet's own key, capo and transposition (`host.name`); none on a sheet that is a chart
    itself (`host.charted`), whose own cells light. A press on a cell, or the slider, goes there;
  - nothing is loaded before Play (`preload="none"`), nothing kept after × (`src` taken away); a recording gone or
    unreachable is said (`GONE`) and Play tries it again; none of its beats known says so, with the way to the song's
    card (`recording.makes`);
  - one the app's server has to get from the computer first (`recording.from`, its name) says so in the strip's place
    until it sounds (`loadedmetadata`), and, where it doesn't come, that: the server answers once it has it;
  - its height is `--player` on `<html>`, which `--foot` holds, so the bar, the pills, the panels and the song's end
    all stand on it; the bar slides away as it starts and is back, on top of it, once it pauses. A press on the player
    or on a line it goes to is no tap on the page: it leaves the bar away. Any other tap shows it, for `HANDS_OFF` ms;
  - a pause it wasn't asked for (earphones pulled out, the phone's own) pauses it as asked.
- **The sheet follows its recording** (viewer.js, "the recording"; test_viewer_follow.py; the times are
  web/follow.py's, test_web_follow.py), all of it by the player's clock, `heardAt`:
  - the line sung lights as autoscroll's does (`lightSung`, by `played`, the block's `lines`, in place of `SUNG`), a
    chorus the sheet writes once each time it is sung; a chart's bar in its darker cell, its beat filled (`.sounding`,
    `sounding()`); a line's own chord, only where the block's `marks` say it is the one heard. No filling bar: the beats
    say it;
  - a chart's cells are drawn again, once, as the page opens (`drawBars`), each with the beats its bar was heard to
    have in place of the four page.py draws, up to `BAR_MOST`; played again with other counts, a bar's slots are gone
    through as evenly as they come;
  - the chord sounding is on a card over the player's edge (`#player-card`, `drawAlongCard`, the pill's too), while it
    plays and no pane is docked: one the sheet writes nowhere has its shape where the sheet has a chord of its kind;
  - the page glides (`glide`, `aim`): the line sung a third of the way down the room left, up as well as down, `LEAD`
    ms ahead; in columns only once the line is out of sight, and `layout()` leaves the player's height out of the song's
    room (`songRoom`), so a song in columns stays laid out as it is when Play is pressed; where no line has a time,
    evenly from the song's start to its end; a song all in sight stays;
  - a page moved by hand stays where it is put, the music playing on, until `HANDS_OFF` ms after the last touch; a
    place chosen (a press on a line, a chart's beat, the strip, the slider) is followed at once, and so is the song
    after the window took another width: the browser scrolls as a phone turns, no hand does;
  - each section is a stacking context (`.sec`'s `isolation`), so a light that moves in one paints that one again and
    not the whole song: half of what the page's thread does while it plays;
  - `gliding()` says the page moves by itself: such a scroll neither brings the bar back below 1200 px nor wakes the
    toolbar above it (layers.js `toolbar`'s fourth argument);
  - a chord tapped while it plays opens its card in silence (`hearable`); Harmony's ▶ pauses it (`playSection`).
- **Playing along** (viewer.js, after the line being sung; test_viewer_heard_browser.py, test_viewer_sung.py; the
  owner's choices of 2026-12-06): an auto sheet's chords as they were heard, the data's `heard` (page.py
  `build_viewer`'s `heard` and `shift`: sung.py `heard_chords` of merge.py `snap_to_beats`, `[[ms, c or null], …]` on
  the lyrics' clock, before `sung`), strummed in time with the song while autoscroll runs:
  - the pill's ♪ (`#pill-along`, after its first button), shown only where the data has them and sound is on
    (`alongCan`: strum.js, the volume above Off), `aria-pressed` while it is on (`state.along`, kept for the sheet in
    its record alone), and the pill's number then the tempo (`drawSpeed`, "bpm" under it), which its − and + set
    (`setBpm`, Harmony's `state.bpm` too); none on a human sheet's, a version's page or a songbook;
  - the chord sounding on a small card just above the pill (the owner's pick of 2026-12-07, 2.C: `#along-card`, the
    pill's last child, absolute, so the pill never moves; right-aligned with it, its surface, border and shadow,
    14 px corners; from 1200 px under it): its name large in the accent (`#along-chord`, `label` of `current`) and its
    shape on the instrument played as the strip draws it (`#along-shape`, a `.diagram` of the instrument's kind:
    `drawnBy`, else `diagram` of `state.at`'s shape); hidden at a rest and while nothing plays (`drawAlongCard`,
    from `onChord` and `drawAlong`); no chord name in the pill;
  - a bar under the line lit while the chords play (3.B: `lightSung`, `.l.sung[data-along]::after`, 4 px, the
    wash's width, `--accent-soft` track, `--accent` fill to `--along`): from its timed line's time to the next one's
    (the last's to `SUNG_END()`) on the lyrics' clock, so at the rate played; a beat at a time with reduced motion
    (`calm`); never while scrolling alone, paused or on paper;
  - each chord its own beats at the sheet's tempo (`sheetTempo`, else 80), from where the lyrics' clock is
    (`startAlong`), a strum a beat (strum.js `play`, a chord's own `beats`), begun by the tap that starts the count-in,
    after its rest; the sound leads: each chord as it begins sets `sungClock` at its time heard, and the clock moves
    at the tempo played over the tempo heard (`sungClock.rate`, `rateClock`);
  - whatever pauses or ends the scroll stops it as asked (`stopAlong`: a finger on the page, a card, ❚❚, ×); a sound
    asked elsewhere (Harmony's ▶, a chord tapped) or the page hidden ends it unasked, which pauses the scroll; ▶
    resumes it through the count-in; a tap on a timed line's words takes it there;
  - while it plays the line lit is brought a third of the way down the window, never back up (the frame, in place of
    `pace()`), and the song's end waits for its last chord (`SUNG_END()`, `run`'s end test).
- **An auto sheet's chart rows lit** (the owner's picks of 2026-12-07, 4.B and 5.B; test_viewer_sung.py,
  test_viewer_heard_browser.py's chart tests): page.py `_with_chart` merges into `sung` an entry a bar of each line of
  bars (`chart_timing`: merge.py `chart_rows`, the layout run again over `heard`, over the timed lyrics plus `shift`
  to the millisecond, then over none; the first whose rows are the sheet's `ChordRow`s as written, in order; else
  nothing; sung.py `chart_lines`: a row `x3` its bars three times, a break inside a bar dropped, a whole chart over
  plain lyrics its rows alone, `[end, null]` after a row where nothing starts within a bar, the median bar). viewer.js
  `lightSung` washes the row as any line and marks the bar playing (`cellOf`: the entry's place in its row's run,
  modulo its `.barcell`s) `.barcell.at`, a `--accent-soft` cell of `--radius-s` corners (its `::before`, the cell its own
  stacking context over the wash); while ♪ plays the filling bar is that cell's (`.barcell.at[data-along]::after`,
  4 px, a track a shade darker), never the line's; none on paper. Nothing is stored: no raw, relay or input changes.
- **No page takes a key** (the owner's choice of 2026-11-22, for Vimium: "Remove the keybindings that caracole takes
  entirely", D16 B's pedal map among them; test_viewer_keys.py, test_web_page_search.py's slash test,
  test_web_guitar_browser.py): no viewer page (a sheet, a version's, a songbook, a harmonica tab's), the library page or
  the Guitar Pro page binds a key on the document. Space, Enter, the page keys, the arrows and letters are the
  browser's (and Vimium's): a page turner's pedal scrolls the page as the browser does, a scroll by hand that pauses
  autoscroll (viewer.js's frame); Home and End pause it at once, their key still the browser's. Only caracole's own
  controls keep theirs: a focused chord's or hole's Space, a dialog's Escape and Tab, an open layer's or panel's
  Escape, a widget's arrows (the rail's shapes and harps, a segmented control, the tablist, a select), the search box's Enter, ↓ and Escape.
  screen.js `steer`: a pointer's press on the bar's `#scroll` or a pill button takes no focus (`pointerdown` and
  `mousedown` prevented, the click as ever), so that no button the bar hides holds the next key; `#scroll` gives the
  pill's `#go` the focus only when it had it as it was pressed (the keyboard's own press). A songbook goes from song to
  song by its pagers' and its contents' links and a swipe; no key changes the version.
- **Columns** (from 1100 px, on the screen alone, viewer.css) only where the whole song shows
  that way, its end in the last column (`layout()`): the fewest that do, two to five (`MOST_COLUMNS`), each at least
  the song's widest line (`widest()`: each `.sec > .l` and `.tab` as wide as its content, `.sheet.measure`, after
  `fit()`) within `COLUMN_EM`, 16 em at least and 18 em asked at most (a song of long lines wrapping, the owner's
  narrower columns, D8, the owner's ask of 2026-11-18; 24 em until their pick of 2026-12-18, so that a song like
  "The Other Side Of Paradise" reads in five on their laptop at 110 %); at the reader's own text size, never a
  smaller one, spread across the window with 1 % of the room each side (5 %, then 2 %, until the owner's picks of
  2026-12-18), the room over widening the columns (`column-count`), the gap narrower from three (20 px, 32 px until
  2026-12-18; a chorus's rule, 14 px left of its column, stays clear of the column before); `data-columns` says how many, which viewer.css keys on (`:not([data-columns="1"])` the wide
  page, a rule a count); else one column, `--fs` + 3 px, as a harmonica tab's page (no `data-columns`). A trial
  count's `fit()` runs in one column that wide (`fitIn`), never in balanced columns.
  A count is laid out only where the song's height doesn't rule it out (`mayShowWhole()`: its lines, each on one
  row at the columns' size, within `MOST_COLUMNS` windows, read from the one column as it stands; then `never(n)`:
  its height in one column at that size within `n` windows), each on the safe side (`TALL_SURE`, `BREAK_EM`): a
  browser lays columns out slowly (Firefox: 60 to 80 ms a count for 150 lines) and `layout()` runs at every render,
  so a long song never leaves one column, and the page is in columns only while a count is measured.
  - The song laid out anew (another text size or key, the phone turned, columns tried) leaves the line a third of the
    way down the window where it is (`keepPlace`, in `render()` and `layout()`; test_viewer_bar.py): no browser keeps
    the place by itself through all of that;
  - Autoscroll reads a song in columns in place (viewer.js `columnsEnd`, test_viewer_scroll.py's columns tests): each
    frame goes no further than brings `#sheet`'s top to the top of `toolbar.room()` (the key map's cap in columns),
    never back up, nor past the page's end; there it pauses "Paused · end of song", as one column does at the page's
    end (`moving()` false: the screen back to its minutes, the bar back, the loop stopped), at once for a song with no
    `sung`, else once the lyrics' clock passes `SUNG_END` (the last entry's time where it is `[ms, null]`, LRCLIB's
    empty stamp at the lyrics' end; else the last's and the timed lines' median gap, 3 s at least), running and
    lighting lines until then.
- **Full screen** (the sheet viewer's) is one of those layers, its element the handle (page.py `_HANDLE`,
  `button.handle#handle`, after the pill): `open(handle, opener)` sets `html[data-full="on"]`, which hides every
  element marked `data-controls` (the bar; a new control that full screen hides is marked so, nothing else changes),
  `.facts` and `.why` (viewer.css, the screen's alone), and `railOn()` and `drawNecks()` read it (the rail and the
  necks' sheet gone, the song in the width they leave):
  - opened by the settings' Hide controls (`_FULL_OPEN`, `#full-open`, an icon in their head) or a double tap beside
    the song: layers.js `doubleTap(root, skip, then)` (two clicks within `DOUBLE_MS` 350 ms and `DOUBLE_PX` 30 px,
    neither inside `skip` by the click's dispatched path, a keyboard's never) with `MARGIN_SKIP`, the song's own
    elements and the controls, which the harmonica page extends with its own (one selector, in layers.js); the
    double tap said in a hint where it can be read, `#full-hint` (the settings' Screen; the harmonica page's More,
    its one way to full screen), always shown there, nothing kept of it;
  - closed by the handle, Escape or Back; a double tap while `data-full` is set does nothing; on a phone a layer opened
    over it takes its place (the controls back), from 900 px one opens over it; it pauses no scroll
    (test_viewer_full_screen.py).
- **The rail is sized** by viewer.css's `--nk` (1.15: the owner's 15 % over the first 300 px), its width, padding,
  text and targets alike.
- **Settings kept for every page at once**:
  - **The necks**: whether the rail shows (`state.necks`) is the one setting kept for every page at once:
    - localStorage `caracole-viewer-necks`;
    - and `necks=0` in the address, which book.js's `carryScreen` takes on to a songbook's next address, for its
      sandbox with no storage, as a link to another of the song's pages does (a version's in the list, a harmonica
      tab's and its ‹ back to the sheet, viewer.js `screenChoices`, the view's `carry`, harptab.js `backToSheet`);
    - with its Hide and the bar's button in step (test_viewer_necks.py).
  - **Pinyin**: so is the settings' Pinyin (`state.py`, off at first: localStorage `caracole-viewer-pinyin`, `py=1` in
    the address, which `carryScreen` takes on too), each Chinese character's reading over it, between its chord and
    it:
    - pinyin.py reads them at render time (pypinyin in context, a Traditional sheet in Simplified characters through
      normalize.py's table, its 著 as 着 but in a word Simplified writes with 著) into the data's `pinyin`, a reading
      per character of each `section.sec > p.l`;
    - viewer.js draws each as a `<ruby>`, its row of the line kept by every column, so a chord stays over its
      character's column, on or off, at 390 px too (test_viewer_pinyin.py).
  - **Chinese characters**: so are the settings' Chinese characters, Simplified or Traditional, a segmented control
    right above Pinyin, where Pinyin's row shows (`state.trad`, Simplified at first: localStorage
    `caracole-viewer-hanzi`, `trad=1` in the address, which `carryScreen` takes on too):
    - hanzi.py converts every text the sheet writes in its words (page.py `_written_texts`: its lines, the notes
      before the song and their peek, the sections' labels, its tabs) at render time with OpenCC, word by word (发 發
      or 髮), into the data's `hanzi`, `simplified` and `traditional` by the text;
    - a sheet is written in the script most of its own characters are, and shows as written in it: a Traditional
      sheet's Simplified is `tw2s`'s, a Simplified one's Traditional `s2tw`'s;
    - each a character for a character (one of another length made again a character at a time), which viewer.js cuts
      where the page cut the text, each reading over the character shown;
    - and the song's title, its artist's name and the page's title, each judged alone (`hanzi.names`), in a
      `song-names` block on a page whose sheet is Chinese (page.py `names_table`, `is_chinese`), each element that
      shows one marked with it as written (`zh_attr`, `data-zh`):
      - sheet.html's and a version's header;
      - a songbook's contents, pagers and headings (book.js draws them on its contents, viewer.js on a song);
      - a harmonica tab's page's heading (harptab.js reads the choice kept, no row);
      - the library page's lines and artist headers, by each card's `hanzi` (library_page.py, a song whose sheet's PDF
        record names its `script`: `render.chinese_songs`), library.js reading the choice kept
        (test_viewer_hanzi.py, test_library_page_hanzi.py).
  - **The Instrument**: so is the Instrument (`state.inst`, the guitar at first: localStorage
    `caracole-viewer-instrument`, `inst=` in the address while it is another, which `carryScreen` takes on too):
    - a songbook song's own version may name one, where it starts, and the songs after it on the player's (the one it
      came with, or the last chosen there by hand: book.js `player`), which never moves the song;
    - every instrument's shapes are instruments.py's, per root in the data's `voicings` (viewer.js looks them up);
    - one with no capo (the piano) names the chords as they sound (viewer.js `capoNow`, version.py `for_instrument`);
    - chosen by the rail's Sheet for, no settings menu, which offers only what the page draws, an instrument of
      another kind once its script registers it (instruments.js documents that API); book.js hears its change as
      the player's;
    - test_viewer_instruments.py, test_viewer_instruments_page.py, test_viewer_sound.py.
  - **The variant**: so is the variant of an instrument that comes in several (a whistle's key: the data's
    `winds.variants`, each entry's `variant` its default), by instrument (`state.variant`, never in a song's own
    record): localStorage `caracole-viewer-variant` (`{"whistle": "c"}`), and `var=` in the address while it isn't
    the default or the song's own version names one, which `carryScreen`, `screenChoices` and harptab.js take on; an
    id the instrument lacks is its default. Its pane's chips set it (`ui.setVariant`), `view.variant` hands it to the
    script, the easy keys count from its lowest note, Export PDF's title names it; a songbook's song on its own
    variant starts there and the songs after it on the player's (book.js `playerVar`, `pvar=`)
    (test_viewer_variants.py).
  - **A numeral's tooltip**: so is the view of a numeral's tooltip (the chord's notes on a twelve-note circle,
    or tiles over a keyboard: localStorage `caracole-viewer-tipview`, the circle with none):
    - it draws only what `tones` (with each note's pitch class) and `keyScale` give;
    - a chord's card opens it too, by its chord, with the chords' names alone (its Circle & keyboard, viewer.js
      `tipDraws`): test_viewer_numerals.py.
  - **The theme**: so is the settings' Text line's theme, Auto, Light or Dark (screen.js, `html[data-theme]` `light` or `dark`, none
    for Auto, the system's; viewer.css's palette on screen, paper light):
    - localStorage `caracole-viewer-theme` (`auto`, `light`, `dark`), and `theme=` in the address while it isn't Auto,
      which `carryScreen` and `screenChoices` take on (`caracoleScreen.carry`);
    - applied by screen.js in the head, before the body is drawn (no other palette painted first on a slow phone), so
      a songbook's contents follow it too; Reset all leaves it;
    - the library page is not affected (test_viewer_theme.py).
  - **Keeping the screen on**: so, last, are the minutes the screen stays on after the last touch (D18 C), More's Keep
    the screen on (`#awake-row`: `#awake-down`, `#awake-at` "Off" or "10 min", `#awake-up`; Off to 60 by 5, 10 by
    default, `caracoleScreen.MINUTES`); the harmonica tab's page has no control and follows them:
    - localStorage `caracole-viewer-awake`, and `awake=` in the address while they aren't 10 (`awake=0` for Off), which
      `carryScreen` and `screenChoices` take on (`caracoleScreen.carry`); Reset all leaves them;
    - screen.js is the one place a page asks for a screen wake lock (`awake(moving)`, called by viewer.js and
      harptab.js with their `moving()`, unguarded; its `sync()` again wherever autoscroll starts, pauses or ends):
      wanted while the page shows and it moves by itself or the minutes haven't passed since the last `touchstart`,
      `pointerdown`, `keydown`, `wheel` or `scroll` (captured, passive) or the page shown again, `performance.now()`
      the one clock, one timeout for when they run out; asked again when the page shows again after the browser let
      go of it (its `release` event); `html[data-awake="1"]` while one is held;
    - never through `navigator.permissions.query`, whose answer Android's WebView gets wrong ("denied" while it grants
      the lock); a request refused is asked again at the next touch, key or wheel, never a scroll
      (test_viewer_awake.py, its fakes helpers/viewer_pages.py's `WAKE_LOCK`, `LONG_TIMERS`, `DENIED`).

## Instruments, and how to add one

The instruments design (docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md) and its plan: every
instrument's own picture is in the rail (and the phone's sheet), never in Settings; an instrument may come in
variants through one mechanism (the whistles' keys); the guitar, the ukuleles, the piano and the harmonica draw as
they did.

- **The owner's picks of 2026-12-04** ("5A. 6A.", docs/superpowers/specs/2026-12-04-handpan-harmonica-drag.md), each
  look in one place to change: the handpan's pane lists its chords in `div.pan-grid`, two a row, each its name in bold,
  its pan as wide as its column up to 150 px and its line muted, left-aligned (viewer.css's `.pan-grid` rules alone;
  test_viewer_handpan_page.py); a chord on the harp is winds.js `holes()` alone, two rows of ten square boxes, draw on
  top, blow below, the holes played filled in their breath's colour as the pane has them (`--away`, the accent), the
  card's numbered under them, the strip's not, and the card's one line at its top, `legend` (an optional part of an
  instrument, instruments.js, drawn by viewer.js `legendBy` across the top of `#alts`, `.alt-legend`: the arrows go
  along its `.alt`s alone): "top row: draw", "bottom row: blow" with a swatch each (test_viewer_winds_page.py).

- **Another instrument or variant of a family** (another ukulele tuning, an alto recorder, another whistle key,
  another handpan scale): one row of instruments.py's `INSTRUMENTS` (its `kind`, `layout`, `variants` and
  `variant`, `voice`, `sounds`, `tab` only where its name is too long for the rail at 1200 px, an `EASY` table if
  useful), or a `Variant` row of one; one row of the family's table (a chart in winds.py; another pan, a `Pan` in
  handpan.py's `PANS`, a row a field of note, angle and distance in hundredths, and the `layout` that names it);
  its tests (the family's, test_viewer_instruments.py's list, the menus' names in the page tests, test_pdf_text.py);
  sync-words.js's words and Take.kt's ids for a new instrument (`INSTRUMENTS`), and for a new variant its id in
  Take.kt's `VARIANTS` (:core reads no viewer data; the take's vectors hold both whistles' lists); a corpus
  regeneration, and no Kotlin change beyond those: the data is read from the JSON. usage.md's instrument list.
- **A new family** (a kalimba, a bagpipe): all of the above, plus a Python module (its tables, its static data,
  its PDF lines), its place in page.py (`BUILD_FILES`, the static block), a script registering `diagram`, `notes`
  and `rail` (instruments.js documents them: no `panel`, nothing draws in Settings) in page.py's, book.py's and
  `ViewerAssets.kt`'s script lists and RenderBuild's assets, a strum.js voice, CSS under its own prefix (the winds'
  `wd-`, the handpan's `pan-`; in the rail sizes in `calc(N * var(--nk))`, text in em, a control 44 px on a touch
  screen; none of the classes overlay.js listens for), a Kotlin port of what the pages read with its exporter and
  vectors, and `pdf_text._instrument_lines`'s branch.
- The scripts compute no music theory: every note, fingering and name is the page's data, but for a variant's
  `bottom` added to a relative table's pitch class and a pan's note lit by pitch class (ruling R5), and a pan's
  drawing from its rows.
