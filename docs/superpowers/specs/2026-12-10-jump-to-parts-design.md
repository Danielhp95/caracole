# Jump to a progression's parts: design

2026-12-10. The owner's picks on the canvas, rows 1 to 4: **1A 2A 3A 4B**, as revised that day (no arrows,
smaller part chips, one Harmony box on the card). The mockups are in `.superpowers/design/jump-to/canvas/project/`:
`L-A.dc.html` (1A), `Card-A.dc.html` (2A), `Sheet-A.dc.html` (3A), `Harmony-B.dc.html` (4B), with `caracole.css`;
`check.py` beside them renders one to a picture. They are the reference for the look; this document is the
reference for what each thing does.

## Why

The owner, of the harmony features shipped in 1.0.4: "good, but they are not as clear to use as I would like".
They asked for two things:

1. When searching for chord progressions, to "jump to" the parts of a song that have a certain progression, and
   to show it on the card and the tile.
2. In the sheet's Harmony page, to "jump to" the parts of the song that have it.

Today the library can say *which* songs play Axis and never *where*; the sheet opens at its top with nothing
marked; and the Harmony tab's rows do scroll to their section when tapped, but look like plain text.

## Goals

- Under a progression's or a colour's filter, each song's line says which parts play it, and its sheet opens
  at the first of them.
- The card says the same, each part a tap away.
- The sheet, opened so, shows the part, marks it, and steps to the next.
- The Harmony tab lists each progression once, with its parts as chips that go there.
- The card's Progressions and Colours become one box, Harmony: a progression's chip carries its colour.

## Non-goals

- New ways into the filtered list (typing "axis" or chords in the box, a Harmony group in the Filter): round 2's
  row 0, shown and not picked. Nothing here changes how a filter is reached.
- Similar songs stays hidden (`SIMILAR_OFFERED`).
- No change to which colours are found, struck or offered, nor to how a key is read.
- Songbook pages, a kept version's page and a harmonica tab's page get no marks.

## Anti-goals

- **More words.** The owner's note on round 1: "a little bit too verbose", "way too much text". Nothing here
  adds a sentence to a screen; where a choice is open, the shorter one.
- **A list that says one part and a sheet that lands on another.** What the line names is where the sheet
  opens, always.
- **A second look.** A part chip is the sheet's own section heading (small capitals, the accent), never a new
  kind of button; no arrow on it (the owner's revision).

## One new thing: a part

A **part** is one of the song's sections as its sheet's page shows them (a `section.sec`), by its place, counted
from 0 as `harmony_tables` counts them (`page._shown`: the notes before the song are no part).

A part's **name** is its heading, as written (a Chinese heading is never turned to the other script: the chips
say it as the sheet's file does). One Python function makes the names from the page's sections' headings (in
`viewer/sections.py`); the record and the sheet's data both take them from it, and the phone ports it, so no
script numbers anything and both pages say the same name for the same part. Its rules:

- Two headings are the same when their text is, trimmed and folded (`normalize.fold`: case and accents aside).
- A heading that is alone stays as written ("Bridge", "Verse 1").
- Headings that are the same are numbered in the song's order, each written as its own text then its number:
  "Chorus 1", "Chorus 2", "Chorus 3".
- Where that would give two parts one name (a sheet with "Chorus", "Chorus" and "Chorus 2"), or the heading
  already ends in a digit ("Verse 1" twice), the group's numbers go in brackets: "Chorus (1)", "Chorus (2)";
  "Verse 1 (1)", "Verse 1 (2)". Every part's name is its own.
- A section with no heading is "Section N", N its place from 1, as the Harmony tab says today.

A name is only what is shown. Which part a link opens is its place, never its name.

## Approaches

How the library learns where a progression is played, and how the sheet is told where to open.

**A. The record keeps each section's part; the address names the parts (picked).** `sheet_progressions` adds to
each record section the part it was read from and that part's name. The library's data carries, for each of a
song's progressions and colours, its parts. A link to the sheet names them in its address. The sheet marks
exactly what it is told.
- For: the line, the card and the sheet cannot disagree; the sheet needs no reading of its own.
- Against: the record and index.html's data grow a little; the phone's port follows.

**B. The address names the filter alone (`#colour=axis`); the sheet finds the parts in its own Harmony rows.**
- For: a shorter address, the same word on both pages.
- Against: the sheet's rows and the record are not the same reading. The record reads a lifted chorus or a
  bridge in a key of its own, fills a chordless chorus from an earlier one, and holds colours back on a key in
  doubt or an auto sheet; the rows do none of that. A song the list shows under Axis could open with nothing
  marked. And the list still needs the parts' names from the record, so nothing is saved.

**C. No record change: match by heading text.** The record already has each section's heading.
- Against: "Chorus" three times, played with Axis in the first and third only, can't be told apart.

A is the one that keeps the anti-goal. The owner left the how to caracole; this is caracole's call.

## The record and the library's data

- The record is read from the text the page is drawn from. Today render.py records from the sheet's text and
  draws an auto sheet made from a video from another (`viewer_text`, the same less its credit line), which can
  count one section more or less; the record now takes the page's text, so a part's place is the page's. A test
  holds it on such a sheet.
- `progressions.sheet_progressions`: each section gains `"at"` (its part, an integer) and `"part"` (that part's
  name). A section cut in two by a lift has both halves at the same part; a filled section is at its own part,
  not the one it plays again. A section of the sheet that the page shows as no part (the notes before the song)
  has neither.
- `progressions.library_progressions`: each item gains `"parts"`, the parts that play it, in the song's order, each
  once, as `[[at, name], …]`: for a section's own cycle, the sections with that key; for a progression played
  within sections, those sections; for a name's key, the sections of that name. And `"colours"`, the chip
  colours (`colours.CHIPS`, base ids, in `CHIPS`' order) of the sections that play it whole; left out when none.
- A song's data gains `"colourParts"`: `{colour id: [[at, name, key], …]}`, for its chip colours: the parts
  whose section has the colour, in the song's order, `key` that section's own cycle's key (the item of the
  song's `progressions` it plays whole).
- A song's data gains `"partCount"`, how many parts its record has with a progression, so the page can say
  "Every part".
- A record made by an older caracole has no `at`: its song's lines and card say nothing of parts and its sheet
  opens at the top, as today. The next render makes every record again (this change brings a new viewer, which
  renders every sheet).
- The phone: `viewer.progressions.Progressions` and the cards (`server/page/internal/cards/Cards.kt`) follow, to
  the byte; the corpus is regenerated. A card the phone takes from the computer carries the new members as it
  carries `progressions` and `colours`.

Size: on the owner's 143 songs this is a few bytes a progression. `tests.helpers.big_library measure` is run
before and after; the page drawn and a card opened may not get slower than its noise.

## 1A. The list under a filter

While `state.prog` or `state.colour` is on (never `state.like`):

- Each line shows, under its title, the names of the parts that play it: small capitals in the accent, as the
  sheet's headings are, joined by " · ". No icon.
- Up to three names in full ("Verse 1 · Verse 2 · Outro"); with more than three, two names and "+N" ("Verse 1 ·
  Chorus +2"), as the mockup. When every part of the song plays it: "Every part".
- For `#prog=`, the parts are those of every item of the song that `playsProg` matches (the key, or the same
  catalogue name), merged in the song's order. For `#colour=`, `colourParts[id]`.
- The line's sheet tile opens the sheet at the first part named (the address below), where the tile opens the
  sheet's own page; a tile that opens anything else (a PDF, a site's page) is as today. Its name for a screen
  reader says so ("Open the sheet at Chorus 1"). The tile looks as it does today: no arrow on it.
- The line itself still opens the card. A song whose record has no parts shows no names and opens as today.
- The line over the list ("Songs with Axis · often heard as … · Show all") is unchanged.
- A song with no sheet tile (nothing to open) shows its parts' names all the same.

## 2A. The card

**One box, Harmony**, in place of Progressions and Colours, with or without a filter:

- Label "Harmony". A chip a progression, as today (the magnifier, the numerals, pressed: `#prog=`).
- A progression with colours carries each as a tag at the chip's end ("I–V–vi–IV [Axis]"). The tag is its own
  button: pressed, `#colour=<id>`. Its tooltip and its name for a screen reader are today's colour chip's
  ("often heard as …", "heard from the recording" on a song whose sheet is an auto one). The tag's text is the
  colour's name alone: " · heard" leaves the visible text and stays in the tooltip and the name.
- Four chips, the rest behind "+N", as today; but a progression with a colour is never among the hidden ones:
  those come first, each group in the song's order.
- A colour chip of the song that no progression item carries (a record with no `at`, or an older one) is a chip
  of its own after the progressions, as today's colour chip.
- Similar songs, when offered, is the box's last chip.

**A band at the card's top, only while a filter is on and this song has parts for it:**

- Its label: "<Axis> in this song" (a colour's name), or "In this song" for a progression.
- The band's parts are exactly the line's: under a colour, `colourParts[id]`; under a progression, the parts of
  the items that match it. No part is in the band that the line does not count.
- A line a progression: its numerals as the song plays them, and its catalogue name when it has one ("I–V–vi–IV
  · the pop progression"). Under a colour, the parts are grouped by their `key`, a line each item. No "×4": the
  library's data has no repeats, and none is added for it.
- Under each, its parts as part chips (the small size, no arrow). A part chip opens the sheet at that part, with
  every part of the band marked.
- Where the song has no sheet tile, the names are text, not chips.

In the laptop's card pane (from 1200 px) the card is the same.

## The sheet's address

Three new members of the sheet's address (its `#` part), beside `t`, `mode`, `capo` and the rest:

- `parts`: the marked parts, by place, in the song's order: `parts=3,9`.
- `part`: the one to open at; left out, the first.
- `lens`: what was found, as words: a colour's name (`lens=Axis`), or a progression filter's own numerals as
  the line over the list says them (`lens=I–V–vi–IV`: the filter's, not this song's rotation of it, and never
  its catalogue name, which is longer). Shown as text only (`textContent`), cut at 40 characters.

A place that is no part of this sheet is dropped; with none left, the sheet opens as today and the three
members leave the address. They are in the address while the marks show, wherever the marks came from (the
library's link, or a part chip of the Harmony tab, which writes them in place with no new history step), so a
reload keeps them, as it keeps the key; they leave it when the marks are cleared, and are never carried to another version's link, a songbook or an
export.

## 3A. Arriving in the sheet

The viewer holds one **found set**: its words, its parts, and which one is current. It comes from the address,
or from a part chip of the Harmony tab (4B).

While there is one:

- Each of its parts is tinted (a wash of the accent behind the section: not the chorus's left rule, which
  stays), and its heading carries a tag with the set's words ("Axis"), after the heading's own text and before
  the progression's name where the numerals show it.
- On opening, the sheet scrolls to the current part, its heading under the page's top bar, with no animation;
  a step scrolls smoothly unless the reader asked for less motion (`calm`).
- A pill sits over the bottom bar: "<words> · part 1 of 2", ‹ and ›, and ✕. ‹ and › go to the part before and
  after and make it current (each dimmed and inert at its end; with one part, neither shows). ✕ clears the set:
  the tints, the tags, the pill and the address's three members.
- The pill is one line, in the bar's own surface and type. It does not show while the Harmony pane shows (its
  chips are the stepper there), and comes back when the pane closes. Over any other pane it sits on the pane's
  top edge; while a pane covers the sheet whole, it is hidden with the sheet.
- "Current" is the last part gone to, never worked out from the scroll.
- Auto-scroll, the song played along and a songbook are untouched; a sheet inside a songbook reads no `parts`.

## 4B. The Harmony tab

A row a **progression**, where today there is a row a section:

- The rows of the mode shown are grouped by their numerals as shown (the same cycle from the same chord). Two
  sections that play the same loop from another chord are two rows, as their numerals differ.
- A row, top to bottom: the numerals, with "×N" (and its variations) only where every part of the row plays it
  the same number of times; one muted line of what today's row says under its numerals (its colours' names and
  what each is often heard as, its catalogue name, what it contains, how it ends), the parts' own where they
  agree and the first part's else; the parts as part chips (the small size, no arrow); then the links, as
  today: Songs with this progression, Songs with each one it contains, Songs with each colour that is a chip.
- ▶ plays the row's first part, as today's ▶ plays its section.
- A part chip pressed: the found set becomes that row's parts, its words the row's first colour's name, else
  its numerals; that part is current, the sheet scrolls to it, and its chip is lit (filled in the accent). On a
  phone the pane stays at the height it has.
- A found set that came from the address lights the chips of its parts in whichever rows hold them.
- The rows' order is that of each one's first part.
- The key's line, the key's neck, the tempo and "No chords we can read." are unchanged.

The sheet's data gains `parts`, each part's name by place (the function above), which the chips, the pill's
names for a screen reader and the tile's name use. Nothing else in the data changes: the grouping is the
script's.

## What changes for the reader, so

- `PAGES_VERSION` goes from 9 to 10 (the sheet's Harmony tab and its marks), the corpus regenerated with it.
- index.html's card and lines change; it has no version of its own.
- docs/usage.md says the new address members and what the list, the card and the Harmony tab now show.
- The AGENTS.md of `library_assets/`, `viewer/` and `src/caracole/` follow in the same commits.

## Left to the builder

- The exact CSS, taken from the mockups' `caracole.css` (`.part`, `.part.sm`, `.band`, `.ctag`, `.sec.found`,
  `.pill`) into the pages' own stylesheets and variables, light and dark.
- The `data-f` names the Harmony tab's new controls bring the focus back to.
- How the record maps a sheet section to its part where the notes before the song take the whole first section.
- Where the pill is in the page's markup, and its place on a wide screen with the rail beside the sheet.
- The tests' shape: a browser test each for the list's names, the tile's address, the band, the tag's press, the
  sheet's marks and stepper, and the Harmony tab's chips; the record's and the names' as data in the corpus.

## Calls caracole made, for the owner to check

1. Repeated headings are numbered ("Chorus 1", "Chorus 3"), on both pages, though the sheet's own headings stay
   as written.
2. On the card, a chip's body finds songs with the progression and its tag finds songs with the colour: two
   presses in one chip.
3. A progression with a colour is shown before the "+N" cut.
4. " · heard" leaves the chip's visible text (tooltip and screen reader keep it).
5. The band shows no "×4".
6. The Harmony tab groups by the numerals as shown, not by the loop in any rotation; "×N" only where the parts
   agree.
7. In the Harmony tab a pressed part chip marks that row's parts in the sheet (tint and tag), the same marks as
   arriving from the library; the pill hides while the Harmony pane shows.
8. Ways into the filter (round 2's row 0) are left for later.
