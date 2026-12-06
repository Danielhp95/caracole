# An auto sheet plays at its song's tempo

The owner, 2026-12-06: "For the songs that we create the auto-chords. given that we have (1) the original length of
the audio and (2) The beats model, are we computing the actual tempo of the song and setting it as the default, so
that if the user presses play they hear the chord progression as if it was from the actual song? (chordify style).
Plan and implement this".

## Today

- autochords/merge.py `build_sheet` takes beat_this's beats and downbeats, fills them into a grid (`_beat_grid`),
  measures the beat (`_period`) and the bar, and lays the chords out bar by bar; the tempo it measured is thrown away.
- The sheet's page plays a section's progression (Harmony tab, viewer.js `playSection`, strum.js `play`) a chord a
  bar of four at `state.bpm`, which starts at `BPM.start` (80) or the reader's last saved value, for every sheet.
- So an auto sheet plays at 80 whatever the song's tempo.

## What changes

1. **The tempo measured.** `build_sheet` works out the song's tempo from the beat grid it already builds: 60 / the
   median beat period, rounded to a whole bpm, folded into the viewer's range (40–200: halved or doubled until in
   it). None when fewer than two beats were found (no line written; never the 120 of `DEFAULT_BEAT` passed off as
   heard).
2. **The tempo kept in the sheet.** One line in the sheet's head (after the song's name and source lines, before the
   body), in the words a human sheet on Ultimate Guitar uses for it, which render.py reads as it reads a sheet's
   capo; the sheet's data gains `tempoSheet` (as `capoSheet`). A human sheet that states a tempo the same way gets it
   too, for free.
3. **The tempo the default.** On a sheet with `tempoSheet`, Play starts at that tempo; the reader's − and + still
   change it for that sheet. The reader's saved tempo stays the default for sheets without one. The Harmony tab's
   tempo row says when it is the song's ("bpm · the song's · 1 chord a bar", or the builder's shorter words).
4. **Sheets made before.** An auto sheet re-laid from what was heard (render.py's re-lay, autochords `remeasure`,
   the stored hearing) gains its line with no model run; a re-lay is what brings it to existing songs.
5. **On the phone too**, to the byte: its auto sheet (android `:viewer` AutoSheet.kt, the phone's audio job) writes
   the same line from the same beats, and its sheet page reads it; corpus records state the tempo of each beat grid
   the `autochords-sheet` area already holds, and the page's data.

## Rules

- `PAGES_VERSION` bumped by one (viewer/page.py): Play's default changes for the reader.
- Corpus regenerated both commands' ways; tests/test_corpus_coverage.py, witness and budget green.
- No model, request or new dependency; no JDK/ICU text API in `:core`, `:server`, `:viewer`.
- docs/autochords.md and the viewer's AGENTS.md say it.

## Not built

- Chords timed as the recording plays them, a chord for its own beats rather than a chord a bar (Chordify's
  timeline), and playing in step with the audio: a later step if the owner wants it.
