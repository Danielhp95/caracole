# Your songs first, tiles first, pull to sync

The owner's asks of 2026-11-30, three of four (the fourth, more out of a guitar tab than its text, is brainstormed
apart). One branch off `main`, one commit a part.

## 1. Search: your songs first, the sites when asked

**Why.** Searching "Jorge Rivera-Herrans" to see what of his the library holds showed five of the owner's songs, then
the sites' many: the question "what do I have?" drowned. The owner chose (option A of three, mockups shown): your songs
alone by default, "more by this artist" at the end; it must work offline; and in the sites' view none of your songs is
cut before the sites' rows come.

**What changes** (library.js, rows.js, library.css; both pages, as the library page is one, served by caracole serve and
the phone):

- Typing no longer enters the sites' results by itself (`searchesAsYouType` stops setting `state.all`). The bar filters
  your songs, asking nothing, as the page opened as a file does. Its line says "Your songs only · Enter searches the
  sites too" (served).
- Exceptions that still enter them at once: a pasted YouTube video's or UG link (no query, as now); and a query of
  three letters or more (`typedEnough`) that none of your songs match: nothing of yours to hide, so a request still
  takes one search.
- Once in the sites' results by your hand (a "More by…", "Search the sites for…", Enter), typing stays there until you
  leave them (←, Escape, Back, "‹ Your songs only"), as now.
- Served, each artist group of your songs the filter shows ends with a line, "More by ARTIST on the sites ›": the
  artist's name searched (`searchFor`, its history step) and the sites' results entered. Under the last group, "Search
  the sites for “q” ›", which Enter is too. Neither on the file page (it can search no site; its line stays).
- In the sites' results every one of your songs that matches is drawn, under its artist, before that artist's sites'
  rows: `MINE_SHOWN` (5) and its "All N of your songs" button go. A line "‹ Your songs only" over the results leaves
  them.
- Nothing asks a site before the sites' results are entered: /api/search (a local read), LaCuerda's search and
  YouTube's suggestion are all asked from there alone, as today; so a plain search of your songs spends nothing.

**Offline.** On the phone /api/search reads the phone's own indexes, so the whole flow works with no network. Where
the browser says it is offline (`navigator.onLine` false, followed by its `online`/`offline` events), a site's Fetch
and Ask LaCuerda are disabled with "needs a network", and LaCuerda's search and YouTube's suggestion aren't sent by
themselves. The phone's WebView follows the phone's network.

**Tests and docs.** The browser tests that type to reach the sites (test_web_page_search.py,
test_web_page_lacuerda_search.py, the filter, suggestion, UG link and YouTube tests) enter the sites as the page now
does; new ones: typing shows yours alone and sends no /api/search; "More by…" lists all of an artist's songs of yours
then the sites'; no match enters at once; offline disables Fetch. AGENTS.md's "Searching from the pages" and
docs/search.md say the new rule. library_assets changed: the corpus regenerated and the Android tests run.

## 2. A card's tiles first

**Why.** The sheets, tabs and files are what a card is opened for; they sit below its facts and what needs you.

**What changes** (library.js `cardFor`): the tiles come right after the card's head, then the facts, what needs you
(picker, YouTube and audio sheets, the lyrics search, Transcribe…), the foot and the rest as now. A card with no tile
is as before. test_library_card_place.py's order and AGENTS.md's ("its parts in the phone's order") follow.

## 3. Pull down to sync (the phone)

**Why.** The usual mobile gesture for "bring this up to date".

**What changes** (android/app): the WebView in a `SwipeRefreshLayout` (androidx.swiperefreshlayout, one dependency,
in app/build.gradle.kts and the build's pins). A pull, on the library page alone, scrolled to its top, with no dialog
or layer open, runs the unattended sync, `Syncs.run(context, probe = false)`, Sync on Wi-Fi's own: the spinner while it
runs, then the bar's line as now ("Up to date…", "…: tap Sync to choose", or why it failed; no address set says so,
pointing at Settings). A sync already running: the spinner follows it, nothing more queued (`alone`'s null). The
page tells the app whether a pull may start (scrolled to the top, nothing open) through the bridge it already has or
`canScrollVertically`, the plan's to choose. A viewer page never pulls to sync. Tested on the JVM where it can be
(the gate), and on the emulator (a pull runs one sync).

## Approaches considered (search)

- **A, chosen:** your songs, then a way into the sites (per artist and for the query); the page's existing two modes,
  the smallest change, and nothing sent before asked.
- B: everything searched, the sites' songs folded per artist: still sends LaCuerda's and YouTube's by themselves, more
  drawing.
- C: a Library | Everywhere switch: a sticky mode, no per-artist way in, one more control on a tight bar.

## Calls made for the owner to check

- No match of yours enters the sites at once.
- It applies to the computer's page too.
- Offline disables Fetch rather than letting it fail.
- The pull runs the quiet sync, never the sheet.
