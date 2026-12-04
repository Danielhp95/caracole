# A design pass: the card's sheet-making, two lines of words, and the piano on a phone

The owner's asks of 2026-12-04, and their picks among the mockups of the design canvas "caracole design pass: card
and piano" (private artifact https://claude.ai/artifact/YLgBv9czBjccfwXp3E7CCq; the pictures of today's screens are
in `.superpowers/sdd/eye/design-pass/`).

Why: the card's sheet-making part "doesn't look elegant" (a field, then two grey buttons stacked), two lines say more
than they need, and on a phone the piano's chords are too small to read.

## 1. Making a sheet on a card: option C, one button and a sheet

- Where the card offers a sheet from a YouTube video and/or from an audio file (library.js `youtubeSheet`,
  `audioSheet`: the same conditions as today), it shows ONE row instead: a button "Make a sheet", its line under
  it naming what is offered ("From a YouTube video or an audio file"; only one of the two when only one is: "From a
  YouTube video", "From an audio file"), a round "+" mark at its left in the accent's soft colour.
- Tapped, a sheet rises from the bottom (on a computer's width: the same dialog, centred, as the "+" audio dialog
  is): its title "Make the sheet of <title>", ×; "From a YouTube video", its field ("Paste a YouTube link") and
  **Make sheet** (primary); a rule with "or"; **Choose an audio file** (with a note's icon), which opens the file
  chooser and then today's audio flow for that song; under them, the line today's titles carry: "Chords from the
  audio, lyrics from the lyrics sites. A few minutes." (and the slow-transcription words where they apply today).
- What each posts, and the song's line following the job, is unchanged; the sheet closes as the job starts.
  Escape, Back and × close it (the page's layers). Mockup: board C of row 1.

## 2. Lyrics not found: option B

- A song whose lyrics are missing shows, where the fold "No lyrics found. Look them up under another name" was, a
  row: "Lyrics not found" in the muted colour, and at its right a button "Search manually" (a magnifier icon).
  Tapped, the same Artist and Title fields open under the row, as the fold opened them.
- A song with lyrics keeps its fold, "Lyrics under another name", unchanged. The chip "no lyrics found" is not this
  and stays.

## 3. The auto sheet from YouTube: option A, without the channel

- The line (library_page.py `_YOUTUBE_NOTES[CHORDS]`, library.js `youtubeNote`) says "Auto sheet from YouTube", and on
  its own line under it the video's link, its label the video's title alone (no channel), "↗" after it; no title
  known: its address. The other states' words are unchanged.
- **Holding the link copies its address** (the owner's ask): a long press on it (touch; about half a second, the
  finger not moved) copies the video's address to the clipboard, says "Link copied" in the page's message at the foot,
  and does not open the link or the browser's own menu; a tap still opens it. On a computer, a mouse's right click
  keeps the browser's own menu (which copies). Done for this link alone.

## 4. The piano on a phone: option B

- The piano's pane (Showing: Piano, viewer.js `pianoPane`) and a piano chord's card show their chords **two a row**
  on a phone's width; a wider screen may keep more a row, at least as wide each.
- Every chord keyboard spans the **same two octaves, C4 to B5**, the chord in root position or the inversion picked
  in that window (the scale's keyboard on top already spans two octaves: unchanged).
- **No left hand**: the bass below the right hand (instruments.py `BASS`, the "left-hand bass") is dropped from the
  drawings, from the words ("· B in the bass, left hand" goes: the card's line becomes "Root position", "1st
  inversion", …), from instruments.py's description ("a left-hand bass"), and from what is played when a chord is
  tapped, so the sound is what is drawn (the owner was told and did not object). A slash chord's bass note, which is
  part of the chord's name, is played in the right hand where it fits the window, else left out of the drawing.
- Under each chord keyboard: its name in bold, then its notes in the muted colour ("Bm  B · D · F#").
- Mockup: board B of row 3 and the last board (the card).

## 5. The guitar chord's card

The owner's ask of the same day: "Get rid of the blank band above the notes line of the guitar chords."

- On a phone (under 900 px; from 900 px the card is a popover beside its chord, unchanged), a fretted instrument's
  card (data-kind "strings") no longer holds 320 px: it is as tall as what it holds, its
  rows of shapes, then right under them the shape's note, Play … for every … where it shows, and the notes line,
  at the card's normal gap. Play … for every … keeps no empty line while it is hidden (viewer.css, `.card .actions`
  with nothing shown). On a phone it may take up to 75 % of the screen, past which it scrolls whole, as another
  instrument's card (the piano's, a flute's, a whistle's, the handpan's) already does.
- Between two chords it changes height only as their rows of shapes differ (test_viewer_instruments_page.py,
  `test_a_guitar_chords_card_on_a_phone_has_its_notes_right_under_its_shapes`, at 390 x 844).
- It rides on the same design bump as the rest of this pass (`PAGES_VERSION` 3).

## 6. Instrument icons in the two menus

The owner's ask of the same day: "for the 'showing' and 'sheets' on the instrument page. I want to show little
instrument icons. that'd be cute".

- In the Instruments sheet's and the rail's two menus, "Sheet for" and "Showing", and the harmonica tab page's one
  Showing (the same overlay.js), a small icon of the entry chosen sits before its name: 16 px at least, about the
  text's height, inline SVG stroked in the text's colour (the accent, as the name), built with createElementNS,
  `aria-hidden` (the name beside it says it). overlay.js `ICONS`, `iconOf`.
- One icon an entry: the guitar, the ukulele (the three ukuleles), the piano (a keyboard's front), the flute (a tube
  across, its holes), the recorder (upright, its beak and bell), the whistle (upright and straight: the tin and the
  low), the handpan (from above: rim, dome, notes), the harmonica, and Harmony a Roman numeral, IV. The guitar's, the
  ukulele's and the harmonica's are the library card's paths (rows.js, as kinds.js copies them; a test holds them
  equal).
- The opened list stays the phone's native menu, its text alone.
- Room: the two menus stay on one line where they were (a 360 px phone's "Sheet for: Guitar" beside "Showing:
  Harmonica"): the icons 16 px, the menus 8 px apart, their spaces a pixel narrower. In the rail from 1200 px the two
  menus beside Hide had no room for two icons (about 50 px short): there they show their names alone; a harmonica
  tab's page, one menu, keeps its icon. Ruling, the owner's to overturn.
- Seen at 16 px (`.superpowers/sdd/eye/design-pass/after/menus/`): the guitar, ukulele, piano, flute, handpan,
  harmonica and IV read at once; the recorder and the whistle read as narrow tubes, told apart by the recorder's bell,
  less at a glance than the others.
- Test: test_viewer_instruments_page.py `test_the_instruments_menus_show_a_little_icon_of_the_one_chosen`. It rides
  on `PAGES_VERSION` 3.

## Constraints

- These change how the sheet's pages look: the sheets' design number (`PAGES_VERSION`, the design-version spec of
  the same day) goes up by one with them, so a phone asks before redrawing.
- The phone agrees with the computer to the byte: the corpus regenerated, Kotlin following any data that changes
  (instruments.py's tables).
- The pages' rules (no innerHTML, CSP hashes, nothing from the network), 44 px targets, the app's words.
