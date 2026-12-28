# Buttons to be seen, the last dated screens, and one card after an update

The owner, 2026-12-28: "turn the button that says "Search for X on the sites" to look like an actual button from either
the tiles on a song tile or the settings. If there are still other similar looking buttons that look like text, let me
know and we'll change those too." Then, on sharing to the app: "currently it looks very messy and unprofessional I want
visual cohesión"; on the update's two questions: "Could these 2 be done in parallel?"; and on what else is old-fashioned:
"All". They picked each look below from drawings of four choices, or approved the drawing.

## The rule

**No press is words alone.** What can be pressed is a tile (a glyph in a square, its name, what it does), a row of a box,
or a button with an edge (`.btn small edge`) or raised (`.btn small soft`), each with its glyph in the accent where it
says what it does. A link inside a sentence, or to a page, stays a link. `tests/helpers/looks.py` measures it, on every
screen its tests open.

## The buttons

1. **Search the sites (1B)**: a tile, as a song's own play tile: "Search for … on the sites", "More by …".
2. **More of the sites' results (2C with 2D's colour: "Merge the row buttons of 2C with the colouring of 2D (orange
   icon)")**: a row each in one box, its glyph in the accent, the count at its end: "More by Stephen Foster · 57", "More
   on LaCuerda · 3", "Their songs on UG · 7".
3. **Clear, Clear all, Hide, Reset all (3A)**: Settings' small button, raised with a thin edge, no glyph.
4. **At a song's line: Undo, Cancel, Fetch, Pick the match (4D)**: small and soft, each with a glyph in the accent, level
   with the words beside it. The capo's Reset on a sheet is of the same kind.

## After an update (5D)

One card over the search box, first in the list, that covers nothing and stays until each of its rows is done or put
away: **After the update** with "Redraw 150 sheets · New design · no data used · Redraw" and, on the phone, "Newer site
catalogues · 1 Dec · 52 MB · Download"; **New to download** where the catalogues are alone. A row that runs says how far
it has got over its own bar. It takes the place of the question at the page's foot (the sheets' design) and of the app's
message there, said once and gone in six seconds, which the second question used to cover.

On the phone the two run at the same time. The queue ran one job at a time, so a redraw waited for the whole download.
Now the catalogues' job begins beside the queue's worker, and only its import, which writes the tables, takes the
worker's turn. A sync asked for meanwhile still waits for it: it would ask the computer for the indexes the file brings.
On the computer nothing changes: it makes its own indexes, and `caracole run` redraws nothing by itself.

## Sharing to the app (6C)

A song shared from YouTube, Spotify, Shazam or Audile, an artist's link (Spotify, Apple Music, TIDAL, a YouTube channel)
and an audio file open one kind of screen: what was shared, with its picture; your own song, or your songs of theirs,
first, then what the sites have, as tiles and rows; one wide button for what most want. A × closes it.

- An artist's link is read as a song's is, by asking its service once (a channel's needs no request: its handle is the
  name), and lists what your library and the sites have of theirs.
- A picture costs one more request, to the same service, and is then kept. Apple's answer gives an artist no picture;
  Audile and Shazam send words alone.

## The seven dated screens

Each in the song card's style (2026-12-19-card-style-screens-design.md), with fewer words and one wide button:

1. **Pick the match**: a tile a candidate, one tap keeps it; "None of these" and "Stop asking" are rows.
2. **Another version**: the version's tile, one button (Make it the default, Keep this version, Let caracole pick), and
   your default now.
3. **How it's read** (a harmonica tab): a tile a reading, its notes as it would write them, one tap takes it.
4. **What the server says** (gone, refused, not found): a glyph, one line, and a button that leads on.
5. **Sync**: a row for the library, the songbooks and the indexes, a switch each, then its progress in the same row,
   then what came of it.
6. **New songbook, songs picked**: a panel at the foot, a new songbook or one there is, its name and one button; folded
   away by its handle while you pick; on a laptop a card in the lower right corner.
7. **Backups** (the app): one box to back up and restore from a file, one for those on the phone, and the red row last.

Departures from the drawings: Clear stays in the songbook's panel; a sync's finished row opens on its list, and an index says
"read 3 Nov" rather than its size, which the comparison doesn't know; a removed song counts as one change.

## Asked in the same pass

- **"original"**, in the place of "the song's own", for the song's mode and the like.
- **About this library**: the counts, the date and the version at the page's foot as rows under a rule, as a song's About.
- **LaCuerda is always asked**: "I just want to always ask la cuerda". No button and no `--auto`; the hour's cap, the
  pace, the pause when it turns caracole back and the 30 days an answer is kept stay.

## Not changed

Routes, commands (but `--auto`), what is stored and synced, and what anything asks of a site but LaCuerda and the shared
picture. `PAGES_VERSION` is 22: the sheets have the words and buttons above.
