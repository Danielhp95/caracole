# A streamlined look (2026-12-01)

The owner: "on the Alpha tab pages, instead of saying play and pause with words, I want you to change those to be a
play icon and a pause icon … I want the looks of caracole to be a little bit more streamlined … make this feel modern
and less verbose in terms of text." Options were shown as mockups (artifact "Streamlining caracole",
https://claude.ai/artifact/ANtcjM3KRN2kEaxy91Grtw); the owner's picks: "1.c but the chips include the instrumentation
(i.e. 6 strings). 2.b, 3.a. 4 today. 5.a 6.b". Binding.

## 1. The Guitar Pro page (web/guitar_page.py, guitar.js, guitar.css; the phone's GuitarPage.kt in step): option C

- Header as the sheet viewer's: a ‹ icon back to the song (in place of "‹ Song"), the title, artist line; at the right
  a Sheet icon (where the song has a viewer) and ⋯ (a menu holding Download, or "Text" for a text tab, and the Tab /
  Score choice).
- Tracks as chips under the header, each with its speaker (mute) and its name **with its instrument detail as today**
  ("Melody · 6 strings"); the chip shows the track, pressed while shown; the phone's track sheet stays for narrow
  screens if the chips don't fit (the builder keeps today's narrow behaviour, restyled as chips).
- The player floats at the foot, like the sheet viewer's pill: Play/Pause one round icon button (the viewer's own
  `i-play`/`i-pause` paths, aria-label and title "Play"/"Pause"), the tempo slider and its %, Stop as an icon if it
  still earns its place (else Pause + back-to-start: builder's call, said in the ledger), Tab/Score as one small icon
  toggle there or in ⋯ (builder's call, one place only).
- No words on controls; every icon has an accessible name and a tooltip. Targets 44 px. Light and dark.

## 2. The library's search bar (library_assets): option B

- Filter and Sort icon-only at every width (their names in aria-label and title; the sort's current order in the
  tooltip, "Sort: Artist A–Z").
- The count ("1 / 140") inside the search box at its right edge; no hint line under the bar (the one search button under
  your songs says what Enter does; the box's own description keeps the words for screen readers).
- Nothing left under the bar while typing (the marks row of a sites' search stays: it is results, not a hint).

## 3. A song's card (library_assets/card.js, card.css, library.js): option A

- The facts line becomes chips: the key ("Am"; where it came from, "from the tab", in the chip's title), the lyrics'
  state when it needs one ("lyrics pending"), the day added as "22 Oct" (the year when not this year).
- A tile's second line keeps the rating and the version only ("★ 4.8 · Ver 1"); "in use" and other words go to the
  drawer.
- The foot's buttons are icons (Fetch again ⟳, Add to a songbook, ⋯), each with aria-label and title; "On the sites"
  shows only the sites that have the song, as small marks beside the foot (no heading); the rest stays in ⋯ or the
  drawer.

## 4. The sheet viewer's header: unchanged.

## 5. The phone's title bar (android/app MainActivity): option A

- On the library page the bar says the library's name alone ("Tour D'Ær"), no "Phone · caracole ·"; on other pages the
  page's own title as today. The page's <title> may keep its words (a browser tab's); only the app bar changes.

## 6. Hint and status sentences: option B

- Informational hints (not warnings, errors, or a request's outcome) become a small ⓘ button whose tap (and hover)
  shows the sentence in a popover; the words stay in the accessibility tree. Examples: "Even eighths: this tab gives no
  rhythm", "N parts of the tab are left out…" (this one keeps its words: it says something is missing), the search
  bar's former hint, the sites' "named from the thread's name". Warnings, errors, a job's outcome and the Journal keep
  their words.
- The builder lists every hint it turned into an ⓘ and every one it kept as words, with why, in the ledger.

## Rules and done

AGENTS.md's: pages load nothing from the network; no innerHTML; the phone agrees with the computer to the byte
(library_assets and the Guitar Pro page: regenerate the corpus, the Kotlin side passes); docs and screenshots in step
(docs/screenshots/make.py retakes them: retake the ones that show these parts); tests first; one heavy job at a time.
Gates: the whole suite, corpus regenerated and clean, gradle test, GuitarPageTest and any app test the title bar touches
via device-test.sh, stop-all.sh --gradle.
