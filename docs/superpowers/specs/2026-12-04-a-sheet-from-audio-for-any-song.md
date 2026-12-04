# A sheet from audio for any song

The owner, 2026-12-04, on 1.0.0: "allow making a sheet from audio for all songs, currently that's not possible".
Asked whether that is for both ways, an audio file and a YouTube video (the YouTube exception of the root AGENTS.md
is widened only on the owner's word): "I want that for both ways. The new sheet would indeed live besides it as auto
chords."

## Today

- The card offers Make a sheet only to a song with no sheet of its own. From a YouTube video: no human sheet, not
  ignored, no audio of its own (youtube_sheet.py: `HAS_SHEET`, `IGNORED`, `OWN_AUDIO`; the page's `youtubeSheet`).
  From an audio file: no human sheet, not ignored (audio_sheet.py; library.js `audioSheet`); audio of its own is no
  refusal there, the file given replaces it.
- caracole already keeps auto chords beside a human sheet (`sheet (auto).html` beside `sheet.html`, the card's "Auto
  chords" row), for a song with a purchase.

## The rule now

- **Any song that is not ignored** can have its auto sheet made, from an audio file or from a YouTube video the
  owner chooses, whatever it has already.
- **A song with a human sheet**: the auto sheet is made **beside it**. The human sheet stays the song's sheet in
  everything (its card's first tile, what a songbook takes, the exports, the versions); the auto sheet is the
  card's "Auto chords" row and its own page, as for a purchase today.
- **A song with audio of its own** (a purchase linked, a file given earlier), from a YouTube video: allowed too,
  and the video chosen is the audio its auto sheet is made from, from then on, as a file given already is
  (audio_sheet.py's rule: "a file you give a song is its audio whatever it has"). If that cannot be made true
  without more than a small change to how auto-chords chooses a song's audio, do not guess: build the rest, keep
  `OWN_AUDIO`'s refusal for that one case, and say in the report what it would take.
- **An ignored song** is still refused, in the words it has.
- **A song that has an auto sheet already**: making another replaces it, as today.
- **Nothing caracole does by itself changes**: the nightly YouTube step (songs with no human sheet), the phone's own
  pass (songs with no sheet at all), a search's suggested video (a query with no sheet on the sites) keep their
  terms. Only what the owner starts by hand, with the video or file they choose, is widened (the root AGENTS.md,
  "The one exception is YouTube", says so in their words).

## On the card and in the dialog

- Every song not ignored shows the row where this caracole makes such sheets (as today's conditions on the server:
  the chord models, yt-dlp, the routes on), and none while a request of the song waits or runs.
- A song with no sheet: as today, "Make a sheet" and its line ("From a YouTube video or an audio file"), the dialog
  "Make the sheet of <title>", **Make sheet**.
- A song that has a sheet: the row says **Make auto chords**, its line "Beside its sheet, from a YouTube video or
  an audio file" (one of the two named when only one is offered); the dialog "Auto chords for <title>", its button
  **Make auto chords**, and the line under them as today. It sits after the song's own tiles: the sheets a song has
  stay the top of its card.
- The request form's YouTube field and the "+" audio dialog, naming a song the library has with a sheet: the same
  rule, no refusal for the sheet.
- After it is made, the card's "Auto chords" row opens it, as for a purchase's.

## Both sides

- The computer and the phone keep the same rule (the phone's YouTubeSheetRunner and AudioRunner, its page data's
  `youtubeSheet`, its card): the corpus regenerated, the Kotlin side following.

## Constraints

- Politeness is untouched: the same yt-dlp terms, budget, pauses, one run at a time; a lookup still never runs
  yt-dlp.
- No word of a refusal that stays is changed. The docs (docs/autochords.md, docs/usage.md, docs/phone.md) say the
  new rule where they said the old.
