# The Sites tab and the sheet, streamlined (2026-12-01)

The owner: "Do a similar streamlining part for the sites pages and the sheet pages." Mockup
https://claude.ai/artifact/F2UXkzfD5DVREq4WVjTBEv (local copy .superpowers/streamline/pages2/index.html). The owner's
picks: "1 today, but grouped by type, 2 today, 3 today, 4 today, 5.a. 7.b", then "6.G".
Binding. Branch `fix/one-site-search`, after the card pass.

## 1. The Sites tab's list: today's table, grouped by type

- Today's columns and rows as they are, under headings by what each site gives: **Chord sheets** (UG, LaCuerda,
  iReal Pro), **Tabs** (gtptabs, harptabs, gametabs), **Lyrics** (LRCLIB, Megalobiz, AZLyrics), **Scores**
  (MuseScore), **Audio** (YouTube). A heading row a group, spanning the table, in the table's header style; the column
  header stays once at the top. A site in two kinds (UG: sheets and text tabs) sits under its main one.
- The phone's Sites tab follows (library_assets is copied: corpus, Kotlin).

## 2–4. Unchanged

The Sites summary chips, the sheet's header (version pill, Tuning/Capo/Key), the sheet's phone bar: as today.

## 5. The sheet's Settings panel: option A

- Four small headings: **Key** (Capo, Mode), **Show** (Chords / + Numerals / Numerals, Role colours, All chord shapes),
  **Sound** (instrument, volume), **Screen** (Keep the screen on).
- **Mode** becomes a menu (a select) instead of seven chips, its current mode named in it.
- **Role colours**' legend (home, away, pull) moves into the switch's tooltip and accessible description.
- **Hide controls** and **Export PDF** become icon buttons in the panel's head, beside ✕ (named and titled "Hide
  controls", "Export PDF"; Export keeps what it does today, the key in its tooltip).
- The panel's subtitle ("A Minor · Guitar") and Transpose's read-out row go (the bar shows the key); **Reset all**
  stays at the foot. Where the transposition's Reset lived (the read-out row, the one-way pass), it moves: Reset all
  covers it, or the bar's key list keeps a Reset (builder's call, ledgered: one way, never zero).
- Where the Guitar Pro row shows (a page with no version list's Guitar Pro group), it stays a row under Show, or an icon
  in the head (builder's call).
- The instruments plan (feat/instruments-rail) later edits this panel: keep its structure plain for it.

## 7. The rail's shapes under each chord: option B

- No chips: the frets as one muted line beside the chord's name ("open · 2 · 5 · 7"), the shape shown first in the
  text's colour; a tap on a shape on the neck picks it (as the chips did), and a keyboard reaches each shape (the line's
  frets are buttons, or the neck's shapes are focusable): keep the existing tests' behaviour, moved.

## 6. The chord card: option G, alternatives as diagrams

The owner likes today's card but finds it "a bit janky and too verbose to move around". G:
- **One row of small diagrams**: the written chord first (ringed, bold name), then every alternative today's chips
  list (G7, Gadd9, Gsus4, …), each drawn as a small chord diagram on the instrument played (its first shape), its
  name under it; the row wraps, nothing runs off the edge.
- **Tap a diagram to use it** (what tapping an alternative chip does today: the card shows and sounds it); **tap the one
  shown again for its next shape** ("2 of 4" said for a screen reader and as a small count under it), cycling back to
  the first. Arrows and "1 of 4" go; a keyboard: arrow keys move along the row, Enter/Space uses or cycles.
- No "Alternatives" heading, no "as written" (the written chord is the first, ringed); Circle & keyboard becomes an
  icon in the card's head beside ✕ (named and titled); the notes and the solo scale share one line ("G · B · D ·
  **G Mixolydian**", the scale's notes in its tooltip).
- On an instrument with no shapes (piano, harmonica, the winds, the handpan later), each diagram is that instrument's
  own picture where it has one, else the chord's name alone as today.
- The phone's card and the desktop's alike.

## Rules and done

AGENTS.md's; the viewer's pages are the phone's too (SheetPage.kt, the corpus); viewer/AGENTS.md and docs/sheets.md
in step; tests first; screenshots retaken (sheet, harmony, phone-chord, sites).
