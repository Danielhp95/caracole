# Ten screens in the song card's style

The owner, 2026-12-19, on the song card and the fetch card: "I want to bring this aesthetic and design to other parts of
the app that may be lacking or are still not great compared to this." They picked each screen below from drawings.

## The style

What the song card and the fetch card already do (library_assets/card.css, rows.css, base.css): reuse their classes and
tokens, never a second copy.

- Small uppercase headings (`.card-label`), a muted count at the right where one helps.
- Content in borderless boxes of rows (`.card-rows`, `.card-row`, `.tile`): a glyph square, a bold name, a short muted
  line, one thing at the end (a switch, a button, a chevron). Hairlines between rows, no border round a box.
- A song is its artist in small capitals over its title, its key at the right.
- One accent-filled pill at most a screen; what removes is in red, last.
- What is selected is the dark accent tint with accent text, never white.
- Few words. No ✕ where a chevron closes. Touch targets 44px. Dark and light themes, 390px to 1920px.

## Approaches

Two or three drawings a screen, the owner picking by letter. Screens are built in five lanes, each with its own files,
rather than one after another or as one shared component set first: the card's classes already exist.

## The screens

1. **An open songbook (1A).** PDF, Phone and ChordPro are three tiles under the name; rename and delete behind "…".
   A song is a row (grip, number, artist over title, key); a tap opens it as a card in the list: Key and Capo as
   − value + steppers, Instrument as a switch, "Use the song's own key", "Remove from this songbook" in red. A change
   applies at once: no Play here, no Cancel. A tap on the key's name offers the modes. "Add a song" is a row at the end.
2. **Phone Settings and Backups (2A).** Boxes of rows under Computer, Offline, Reading, Your library. Backups: Back up
   now at the top, then By hand, Daily, Before a sync, a row a backup with Restore; its other actions stay reachable.
3. **Nothing found, and Request (3B).** Under "Nothing found", three tiles: "Request it by name", open, holding Artist
   and Song as rows, Fetch it now as a switch and Request; "Ask LaCuerda"; "Why isn't it found?". Album and length stay
   reachable, folded.
4. **Journal (4D).** Needs you (what failed, opened, with Try again and Output), Now (with Cancel), Today, Earlier. A row
   is a glyph, artist over title, status over time, a chevron; a tap opens it. Export for debugging is the last row.
5. **Just requested (5B).** A box under "Just requested": artist over title, the stage in words, Cancel, and a thin
   bar of the job's stages.
6. **Versions on a sheet (6A).** The song card's tiles and version rows: ✓ Default, Use, the open one tinted.
7. **Instruments and Harmony (7G: 7A with chords and numerals).** A box with "Sheet for" and "Showing" as switches,
   every instrument the panel has today among them; then Scale; then Progressions: tempo, and for each section a play
   button, its name, how it ends, and its chords as chips, each the chord with its numeral, the one playing filled.
   Songs with this progression behind the row's chevron. The diagrams themselves don't change.
8. **Sync (8C).** "With a computer": one box, the address and Sync on one line. "By file": Export and Import as rows.
9. **A songbook's own page (9A).** PDF and ChordPro as two tiles under the name, then the songs as rows, key at the right.
10. **Sites (10C).** A box a kind of site; a row is the site's mark, its name and what it has, the number kept from it over its status,
    a chevron. Opened, its facts are rows, name at the left and value at the right; what robots.txt closes is folded.

## Not changed

What any control does, beyond what is said above; routes; commands; what is stored. Nothing a screen offers today is
lost: what a drawing leaves out stays reachable and is named in the lane's report.

## Left to the builder

Names, markup, how a folded part is drawn, the states the drawings don't show (empty, running, failed, offline).
