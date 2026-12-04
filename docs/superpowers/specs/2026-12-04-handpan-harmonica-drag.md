# The handpan two a row, the harmonica's chords on two rows, and a sheet you can drag

The owner, 2026-12-04, on 1.0.0 on their phone: "for the handpan I want to have 2 chords side to side, as there's
space currently, instead of just 1 column. For harmonica. Currently to show chords it just shows a single row and
it says either blow or draw. I want two rows, top row is draw, bottom is blow. And for the instrument sheet, i don't
want it only that tapping toggles a longer / shorter menu, I want to be able to drag it too, that's more intuitive".

Pictures of today's screens: `.superpowers/sdd/eye/panes-now/` in the main checkout (pane-handpan-full.png,
card-harmonica.png, pane-harmonica-full-1.png, card-handpan.png).

## 1. The handpan's pane: its chords two a row

- Showing: Handpan lists the sheet's chords under the key's big pan, each its name, a small pan and its line ("no B,
  F#"), one a row today, the right half of the sheet empty.
- The owner's pick of 2026-12-04 ("5A", "two a row, name above", from drawn alternatives): the chords go two a row;
  each cell is the chord's name in bold on top, then its pan as wide as the column allows up to about 150 px (today's
  is about 100), then its line ("no B, F#") in the muted colour under it, all left-aligned as the pane has them today.
  Not the card's centred layout with the name under, and not three a row. The key's big pan and the words above it
  are unchanged.
- A handpan chord's card already shows its shapes two a row: unchanged.

## 2. The harmonica: a chord on two rows, draw above blow

- Where the sheet is drawn for the harmonica, a chord's picture (the strip above the song, the chord's card, and
  anywhere else that picture is drawn) is one row of the ten holes today, the chord's holes filled, with "draw 4–6"
  or "blow 1–3" said under it.
- The owner's pick of 2026-12-04 ("6A", "two rows of boxes, two chords a row", from drawn alternatives): a chord's
  picture is two rows of ten small square boxes, **the draw row on top and the blow row under it**, the chord's
  holes filled in the row they are played in: a draw chord's in the blue the Instruments pane uses for draw, a blow
  chord's in the accent (rust) it uses for blow, the other boxes empty with their thin border. In the card the hole
  numbers 1 to 10 sit under the two rows, small and muted, and the chords stay two a row as today.
- Under each picture the words stay as they are ("draw 4–6", "draw 4–6 (as Bm)", "not on this harp", then the harp's
  line, then the name): they say what the rows show, for a screen reader too.
- At the card's top, one small muted line with two colour swatches says which row is which: "top row: draw" and
  "bottom row: blow" (in place of naming each row at its left: two chords a row leave no room).
- The strip above the song shows the same two rows at its small size, no numbers, no words.
- Not the comb-and-circles drawing of the pane, and the words are not dropped. The pane's order (the draw notes
  above the comb, the blow notes below) and its two colours are the ones the strip and the card now use.
- A chord that is not on the harp: both rows empty, as its one row is today.

## 3. The Instruments sheet: dragged as well as tapped

- On a phone's width (under 1200 px, where Instruments is a sheet from the bottom), the sheet's handle can be
  dragged: the sheet's top follows the finger, between the bar and the whole screen. Let go, it settles at the
  nearer of its two heights, half and whole; dragged well below half (a third of the half height or more) or flicked
  down, it closes, as ✕ does. A flick up from half goes to whole.
- A tap on the handle still takes it from half to whole and back, and Enter or Space on it too: nothing a keyboard
  or a screen reader does changes.
- The place to grab is the handle's whole strip across the sheet's top, 44 px tall at least. While it is dragged the
  song behind does not scroll and no text is selected; with reduced motion asked for, it settles with no animation.
- Its two heights stay what they are for everything else (the song's end coming up above the sheet, a reload, Back,
  Escape, the bar's button). The chord's card and the settings are not sheets of this kind: unchanged.

## Constraints

- These change how the sheet's pages look and work: `PAGES_VERSION` goes from 3 to 4 (the root AGENTS.md says
  when), so a phone asks before redrawing.
- The phone agrees with the computer to the byte: the corpus regenerated, the Kotlin port following any data that
  changes.
- The pages' rules (no innerHTML, CSP hashes, nothing from the network), 44 px targets.
