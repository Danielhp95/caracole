# A search result's card, before it is fetched

**Why.** A result you opened but hadn't fetched was a loose pile of buttons ("Chords 1 of 3", "on UG"), unlike the card
of a song you have; and its closed line gave its counts more room than its artist and name.

**Goals.** The opened result reads as a song's card does; the closed line says the artist and the song first.
**Not goals.** Ratings before a fetch (the sites' indexes hold none); any new request to a site.

## Approaches

- A: the tiles alone, with one button row under them. B: a card with its own head and tiles. C: one list of versions.
  The owner picked B.
- B1 to B3: B with separate tiles, with pill buttons in the head, or with a column of buttons on a laptop (refused: "I
  don't want the laptop to have 2 columns where one of them is just those two buttons"). Picked: B2's buttons, B1's tiles.
- B4 to B6: that pair, laid out three ways. Picked: B4, with B6's "23 versions on 3 sites".

## As decided by the owner

- The head: the artist over the song, as a closed line on the phone, and Fetch. "23 versions on 3 sites" on the Versions heading's line,
  never between the two names.
- A tile a kind, one column at every width, its chevron opening its versions: each ↗ (look at it there) and Fetch.
- No "Add for tonight": never used. `caracole add` still leaves a song to the nightly run.
- The closed line: the artist and the song, then a quiet glyph a kind; no counts, no instrument badges, no sites' marks
  (a screen reader still hears them, and the glyphs' tooltip says them).
- On a laptop the artists start at one place, down the list. A long name goes on a second line rather than being cut.
- No ✕ in any tile's drawer: the chevron closes it.

## Left to the builder

Sizes, spacing and the glyphs; a kind with one version has its ↗ and Fetch in its tile; gtptabs.com's tile opens its page.
