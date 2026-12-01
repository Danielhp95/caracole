# One way to do each thing (2026-12-01)

The owner, on seeing "More by Undertale on the sites" right above "Search the sites for “his theme”": "I only want one
search button. … search across code for other redundancies in terms of being able to do the same thing in two
different ways and having these two ways be like next to each other, because that's not something that I want. I want
simplicity." The search buttons are done (commit 43120fb8: More by… only when the query is an artist's name, else
Search the sites). An audit then listed eleven more; the owner chose ten to remove (keep: the caracole logo and the
"Library" link on caracole serve's own pages). These rulings override any older note in AGENTS.md that kept a pair on
purpose (the viewer's "keep their Guitar Pro row beside the list's group" among them).

Branch `fix/one-site-search`. Every change keeps the other way working; a removed control's tests are changed to the
one that stays, never just deleted.

## The ten

1. **Viewer: Transpose twice.** Settings' "Transpose" stepper (− 0 +, `#down`, `#up`: viewer/page.py ~1100-1104) goes;
   the bar's − key + (`#t-down`, `#key-now`, `#t-up`) and the key list stay. Settings keeps a Reset of the
   transposition (the row's Reset, or folded into the key list: builder's choice, said in the docs). Capo stays in
   Settings.
2. **Viewer: Guitar Pro tab twice.** Settings' "Guitar Pro tab" row (viewer.js ~413-430) goes; the version list's
   Guitar Pro group stays. Remove the AGENTS.md note that kept the pair.
3. **Card: play buttons and tiles.** While a line's card is open (in place, or the line `.selected` beside the pane from
   1200 px), the line's play buttons (`.line-plays`) are hidden; the tiles stay. Closed, the line shows them as now.
   Keep the line's height steady (the long list's estimates; no layout shift when a card opens: test as the page's
   other no-shift tests do).
4. **Card: LaCuerda's sheet twice.** The foot's "Use LaCuerda's sheet" (library.js ~1312-1316) goes; the sheet tile's
   drawer's "Use this one" on a LaCuerda row stays. Where the drawer would show no LaCuerda row (no LaCuerda version
   kept beside the sheet), check the foot's button was the only way: if so, keep the foot's button in that case alone
   (one way, never two side by side).
5. **Card: Pick the match twice.** The line's "Pick the match" (library.js ~2117-2125) is hidden while its card is
   open; the card's picker stays. Closed, the line keeps it (it opens the card at the picker).
6. **Songbooks: one missing song.** "Fetch the missing song(s)" (songbooks.js ~503) shows only when 2 or more songs are
   missing; each row's own Fetch stays.
7. **Library: two "clear filters".** When the filters hide every song, the list's "Show all" stays and the tags row's
   "Clear" (`#clear-filters`) hides in that state; each tag's × stays. The Filter panel's own "Clear all" stays (a
   separate dialog).
8. **Search: ‹ Your songs only vs ←.** "‹ Your songs only" (`.yours-only`, library.js ~4585) goes; the box's ← and
   Escape stay (Escape leaves the sites' results keeping the query, as now). Update docs/search.md and tests.
9. **Requests listed twice.** On the Library tab, "Just requested" and the tray ("N of M requests to go") both list
   running requests. Confirm by rendering (a browser test with two requests running) before changing. Then keep one at
   a time: the tray only while it shows (2+ requests), "Just requested" otherwise; the Journal link stays wherever one
   of them shows.
10. **Sync: Test next to Sync.** "Test" goes, on the computer's Sync tab (sync-panel.html, sync.js, `POST /sync/test` if
    nothing else uses it: keep the route if the phone's Settings or another caller needs it) and in the phone's
    Settings › Sync (the native row's Test button). Sync's comparison sheet stays and is where a wrong address or a
    caracole not answering is said (check it says so as clearly as Test did: the address, "No answer from …"). A blank
    address's words move to Sync. Keep the phone and the computer in step (sync_routes / SyncRoutes, the vectors: the
    drift protocol).

## Rules

The project's AGENTS.md files (no innerHTML; the page's history rules; the phone agrees with the computer to the byte:
library_assets changes regenerate the corpus and the Kotlin side passes; docs in step; no AI attribution). Tests
first. One heavy job at a time.

## Done means

Each of the ten done test-first or ruled out with a ledgered reason; docs (docs/usage.md, docs/search.md,
docs/phone.md, docs/sheets.md where they name these controls) and the folder AGENTS.md files in step; gates green:
`nix develop -c pytest -q`; corpus regenerated and committed with a clean `git status tests/conformance`;
`nix develop ./android -c gradle -p android test`; device tests the changes touch (Settings' sync row, SyncSheetTest,
viewer pages) via android/scripts/device-test.sh; android/scripts/stop-all.sh --gradle.
