# AGENTS.md: library_assets/: the library page

Searching from the pages, the list, the tabs, the Sync sheet, the Songbooks tab and index.html's assets. The rules every page keeps (nothing from the network, the policy, `createElement`) are the root AGENTS.md's, "The pages caracole writes and serves".

### Searching from the pages

- **Search mode** (library.js `searchMode`, `enterSearch`, `leaveSearch`, `backFromSearch`): `body.search-mode` is on
  as the box takes the focus, or while it holds a query (`render`), served or from a file, at every width, with the ←
  at the box's left (body.html's `#leave`, "Back to your songs", the one control so named: no row over the results
  says it); a blur leaves it on. It ends with the ← (`backFromSearch`), Back, or Escape in the empty box, and nothing
  else (`leaveSearch`: the box empty, the sites' results closed, the focus out, the address written in place); × clears
  the box and keeps the focus in it, still searching (test_library_search_mode.py).
  - Entering it from the empty box pushes one entry, `{ search: 1 }` (none when the entry is search's already: a
    reload, Forward); `searchFor` pushes `{ search: n + 1 }`; the ← is `history.go(-n)` (`leaving`, so popstate then
    leaves it whatever query was under its steps), else, with no steps, `leaveSearch` in place; popstate to an entry
    with no `search` marker and no query ends it.
- **The page's history**, every script of the library page's
  (docs/superpowers/plans/2026-11-17-library-page-redesign.md, "Where the lanes meet" 1):
  - every `history.replaceState` passes `history.state`, never `null`;
  - a script that pushes an entry pushes an object with a marker of its own (tabs.js `tab`, search's `search`),
    and any entry pushed while `body.search-mode` is on also carries `search:
    (Number(history.state && history.state.search) || 0) + 1`, never `search` spread from `history.state`;
  - a `popstate` handler acts on its own marker alone, and a `pushState` that throws falls back quietly (the change
    made in place, with no step).
  - A card has no ⋯ menu since the owner's card pass of 2026-12-01 (docs/superpowers/specs/2026-12-01-card-pass.md),
    and with it went card.js's `caracoleMenus` and its history entries.
- **A pressed link is tinted until its page shows** (the page-transitions spec's D1): base.css
  `a[href]:active, a[href].pressed`, the accent at `--press` (16 % light, 24 % dark, so that a pressed tile stands 40
  or more apart in RGB from the others in either theme) laid over the link's own background as a `background-image`,
  never in its place (`[href]` so that a tile's tint outranks card.css's `.play:hover`; a lit tile, all accent, keeps
  its own); a filled `a.btn.primary` takes `--accent-hover` instead, its label readable (4.5:1 at least), but a line's
  action (rows.css `.line-action`, a primary drawn as text), which takes the tint, hovered or not (its hover sets
  its `background-color` alone); library.js's document `click` listener sets class `pressed` (`pressLink`) on a link, a
  plain click (the main button, no modifier: a new tab or window is the browser's) nothing prevented, whose address is
  another than the page's beyond its fragment (http, https or file), with no `download`, that opens here (no `target`,
  or `_self`); every `pressed` comes off at `pageshow` (the page the browser kept comes back with its classes) and
  `PRESSED_MS` (3,000 ms) on (a link the app answers natively, `/app/`, leaves the page where it is). layers.js and
  guitar.js carry the same block, as each page inlines its own scripts. base.css's rule tints serve's own pages (pages.py: no script) and the Guitar Pro page
  too. The tap highlight stays transparent (the owner's ask of 2026-11-23).
- **Your songs first, the sites when asked** (the owner's choice of 2026-11-30, docs/superpowers/specs/
  2026-11-30-library-search-tiles-pull-sync-design.md): the served bar lists your songs that match as you type and
  sends nothing, not even `/api/search` (library.js `goesToSites`); the sites' results (`state.all`, `#all=1`) come by
  hand alone, by one search button (the owner's ask of 2026-12-01: never two side by side): where the query is an
  artist of yours' name (`sameName`: case, accents and punctuation aside), their group's "More by ARTIST on the sites ›"
  (`moreOnSites`, the tail, `searchFor(name, { sites: true })`, one history step even for the same query), else "Search
  the sites for “q” ›" under your songs (`sitesLine`, `.search-sites`); and Enter; by themselves only for a link (a video's, a UG page's) or a query none of
  yours shows for (`noneOfYours`, the list's own filters), so a request still takes one search. Once asked
  (`sitesAsked`), typing over stays there until the owner leaves them (←, Escape, Back: Escape keeps the query, and no
  "‹ Your songs only" sits over them, the owner's ask of 2026-12-01, one way each). An
  artist's name pressed, or `#by=`/`#artist=`, lists your songs of theirs alone. In the sites' results every song of
  yours that matches comes first under its artist, none cut (no `MINE_SHOWN`). Offline as the browser says it (`navigator.onLine`, `markOffline`, `body.offline`), the results
  still list (the indexes are local), a line's Fetch is
  `aria-disabled`, titled "needs a network", pressing nothing, and neither LaCuerda nor YouTube is asked by itself, nor a pasted link read: each goes once the network is back (test_library_search_yours.py; other tests reach the sites by `helpers.library_search.into_sites`).
- **On device** (docs/superpowers/specs/2026-12-04-filter-on-device.md): the Filter's fifth Status (`show=device`,
  library.js `SHOWS.device`), the songs whose files hold something a tile opens (card.js `opensHere`: a sheet, a tab,
  a Guitar Pro file, a harmonica or game tab, a score; lyrics aside), never an ignored or removed one; each side's
  card lists only the files it serves now, so the page needs no other member. While it is on, `goesToSites` is false
  (nothing goes to the sites by itself, a link included) and `#all=1` is read as no; Search the sites for…, More by…,
  the empty list's button and Enter set it back to All (`toSitesByHand`, said at the foot by message.js); chosen
  while the sites' results show, it leaves them (test_library_on_device.py).
- **Enter in a search box never spends a request on a guess**:
  - Enter in your songs enters the sites' results (`/api/search`, which asks no site), and in
    them it only moves the focus to the first result;
  - the exceptions are LaCuerda, which Enter asks at once when its gate allows, and YouTube, below.
- **YouTube's first three videos** (the owner's words of 2027-01-01, and their pick A of its looks): a served library
  page's search for a song, whatever the sites have of it (never an artist's name: `youtube_search.names_an_artist`),
  asks YouTube once the query has settled on the sites' results (1.5 s; Enter at once), when `/api/search`'s `youtube`
  says `auto` (`youtube_search.gate`).
  - `POST /youtube/search`, a queued `caracole youtube --search --progress`, one yt-dlp run and the videos' thumbnails.
  - "On YouTube", under the results and above the request form (`ytBox`): a row a video, its thumbnail
    (`/youtube/thumb/<id>.jpg`, checked by `YT_THUMB`), title, channel and length, and a way out to watch it; side by
    side from 720 px. Rows of the same height keep their place from the moment a search is to go, so that nothing
    moves. Where none may go, why, one quiet line under the form (`ytNote`); nothing found says nothing.
  - The rows shown stay the very same nodes while the answer's videos are the same (`ytShowVideos`): the focus stays.
  - A row is a toggle button (`aria-pressed`, `pressVideo`): pressed, the request form opens in view with that video
    and the names read from it (its `names`), the focus staying on the row. The form's YouTube field gives its place
    to one line, the title (a link to the video) and a ×, and holds the address, out of sight, which the form's one
    Request sends. Pressed again, or ×: let go, the query's own names back.
  - A name you typed stays; an address you typed gives way to a video you press.
  - The first video picks itself only where the form opened by itself (nothing on the sites or of yours) with nothing
    typed in it, and never again for a query whose video you let go of or sent. Leaving the results, a pasted link or a
    query without that video lets go of it (`offerVideos`); nothing is sent until Request
    (test_web_page_youtube.py).
- **A YouTube video's link** typed or pasted into that box (library.js `youtubeVideo`, youtube_urls.py's shapes) is no
  query at all: no site, LaCuerda or YouTube search goes for it.
  - Its panel (`showLink`) reads `GET /api/youtube/video` (no request: what caracole knows of the video, its name read
    by song_names.py, the library's song of it).
  - For a video not read yet, it sends `POST /youtube/video` once (a queued `caracole youtube --video --progress`: one
    yt-dlp run of its metadata and its thumbnail).
  - Only its Add and make sheet sends the request form (`POST /request` with the video): nothing is downloaded
    before.
- **An Ultimate Guitar link** typed or pasted into that box (library.js `ugLink`, ug_urls.py's `read_link`: a tab's
  page or an artist's) is no query either, its panel beside the video's (`ugPanelFor`, `askUg`, `readUg`,
  `showUgLink`):
  - it reads `GET /api/ug/link` (no request), and for a page caracole hasn't read (`auto`) sends `POST /ug/link` once a
    link a page (`caracole ug --link --progress`), followed on /api/jobs, asked again once its `tab` stage is done and
    once it is over;
  - its Fetch this version posts the lookup a search's row posts, with `tab` (`caracole get --tab`); an artist's songs
    are search lines (rows.js `indexLine`);
  - `/api/search` given a link (a UG page's or a video's) answers no `unseen`, `hint`, `lacuerda_search` or `youtube`
    (search_routes.py `is_link`).
- **LaCuerda is always asked** (the owner's choice of 2026-12-28; no button and no offer asks for it), one of the two
  requests a search may bring.
  - The page sends it by itself (`POST /lacuerda/search`, a queued `caracole lacuerda --search`) once the query has
    settled, the box unchanged for 1.5 s, when `/api/search`'s `lacuerda_search` says `auto`; Enter sends it at once
    (for the query's answer on the screen, else with the answer on its way, unless Escape leaves the results first; the
    settle's timer then sends nothing).
  - By itself once a search, which lasts as long as its results stand: another query's results, or the results left
    (Escape, ←, ×), end it, and the same words typed again ask again. By Enter each time, but while one is on its way.
  - The results loaded again (a reload, Back from a song) are the same search: the tab keeps the key and the line of an
    ask that was answered (sessionStorage `caracole-lacuerda-asked`), never of one refused or failed.
  - A line under the results (rows.js `lacuerdaSearcher`, library.js `lcBox`) says how it goes, and why it waits when
    the gate says `spent`.
  - Its rows come with the search asked again once the job is over, the focus Enter moved to a result staying on it:
    test_web_page_lacuerda_search.py. What you did in the results by then stays (library.js `showSites`): a song you
    fetched keeps its own line, the songs you listed stay listed, a card stays open, the line at the top of the screen
    stays there: test_web_page_newer_answer.py.
  - An artist whose page caracole hasn't read has the same foot row as one it has, "More on LaCuerda", which reads the
    page and lists their songs in one press (`readLaCuerda`); a "Did you mean" of one opens the same way
    (test_web_page_lacuerda.py).
  - A test that drives the pages for something else passes `WebApp(searches_lacuerda=False)`, which caracole serve
    never does.
- **A row for one instrument says which**, a badge as a source has its mark, on both pages (rows.js
  `instrumentBadges`: Ukulele for UG's Ukulele Chords, Harmonica for harptabs.com's tabs, Score for a score you filed,
  Guitar, Bass… for gametabs.net's, as its game pages name them; a song's card's `instruments`, library_page.py
  `instruments_of`).
  - The Filter panel's second group is Type (body.html's `data-inst` chips, library.js `INSTRUMENTS`, `inst=` in the
    address): Chords, Tab (`guitar`), Lyrics, Ukulele, Harmonica, Score, the owner's ask of 2027-01-01 ("allow for
    filtering for type of thing. Like tab, chords, lyrics"; "Matches", with Guitar for Tab and no Lyrics, until then).
    Its keys are 85 % of a chip, the same day's ask, and a touch screen's target for each 44 px still (filter.css
    `.tonics`).
  - Its Types keep a site's songs too while the sites' results show, the owner's ask of 2026-11-22
    ("search yoko kanno while looking only for harmonica songs"): a site's song by what its rows have something for
    (library.js `rowHas`, `itemHas`: UG's chords, tabs or Ukulele Chords by its counts, LaCuerda's chords, iReal Pro's
    chart, gtptabs.com's Guitar Pro file, gametabs.net's tab by its instruments, harptabs.com's harmonica tab),
    a group's More by… rows and read offers and a title alone by what its site has (`SITE_HAS`,
    `siteKeeps`), your songs as in the list (`instOf`, a line's holds read the same way). Lyrics, Status, Key and a
    progression keep to your songs alone: a site's song has no status, and its index knows no key and no lyrics. The panel is the search bar's
    (body.html), so it opens over the results, under Filter, and stays open as you tap (the bar over the list of
    requests meanwhile, `.searchbar:has(> .filter-panel[open])`; its body, `.fbody`, the one that scrolls on a short
    window, its arrow outside it; the sheet from the bottom where less than `POPOVER_LEAST`, 240 of the text's pixels,
    would show under Filter with the bar stuck at the window's top, the same kind wherever the page is scrolled to:
    test_library_filter.py); its chips and its Show N songs count what the results show
    (`resultsHas`, `resultsShown`, drawGroups); the marks under the box count the lines shown (`foundNow`); the results'
    head says what is kept, with Show all (`keptSaid`), and what the Types hide whole is said, with Show all
    (`filteredOut`; test_web_page_search_filters.py), each giving the focus to the first result (`focusList`).
- **harptabs.com is searched as UG's index is** (`search.search_harptabs`, `/api/search`'s `harptabs_artists` and
  `harptabs`):
  - its artists, named from their page once read (harptabs_index.py);
  - and a song's tabs by an artist whose page caracole read, a song a line, the most viewed first under its "⋯"
    (rows.js `harpTabsOf`), each Fetch a lookup that keeps that tab (`harptabs`, `caracole get --harptabs`,
    `[harptabs]`);
  - a tab no page read names is a title alone, apart.
  - An artist's group ends with "More on harptabs.com · N" (`/api/artist?harptabs=`) or, for a page never read,
    the offer to read it (`POST /harptabs/artist`, `caracole harptabs --artist` queued, a job of no song's,
    `jobs.INDEX_READS`).
  - Its `looked` mark says how far its artist index has got ("harptabs.com: 1,204 of 10,428 artists", its name and
    tooltip).
- **gametabs.net's tracks of games** (`search.search_gametabs`, `/api/search`'s `gametabs`) are songs whose artist is
  their game:
  - a line in the game's group, their tabs under its "⋯" (rows.js `gameTabsOf`), each Fetch a lookup that keeps that
    tab (`gametabs`, `caracole get --gametabs`, `[gametabs]`);
  - their instruments badges, none while it is turned off;
  - its `looked` mark says how far its game pages are read ("gametabs.net: 2 of 7 games", search_routes.py
    `_gametabs_looked`).
- **iReal Pro's forum's charts and threads** (`search.search_ireal`, `search_ireal_threads`, `/api/search`'s `ireal`)
  are songs whose artist is their composer, or the by-line a thread's name gives:
  - a chart a line under its composer, "iReal Pro chart"; a thread caracole never read (`read: false`) a line under
    its by-line, "thread not read yet", and on both pages "Named from the thread's name" an ⓘ beside the "On iReal
    Pro" heading folded under its line or ⋯ (rows.js `THREAD_SAID`, `THREAD_NAMED`, `infoTip`), a song of yours on
    the same line as ever;
  - each Fetch the lookup that keeps that chart, a thread's reading it for its chart (`ireal`, the thread's address,
    `caracole get --ireal`, `[ireal]`): nothing is sent before it; a pick whose thread holds no chart of the title,
    nor one alone, says so in the sheet stage (get.py `IREAL_NONE`: "iReal Pro's forum: no chart titled “Blue” in that
    thread"), before what Ultimate Guitar, asked after it, kept;
  - a thread whose name names no by-line (no artist caracole knows ends it, or the query is in the middle of it): a
    title alone, apart, in an "iReal Pro" group, its thread to open, never a Fetch (rows.js `titleLine`,
    `TITLE_SITES`; library.js `model.threads`): a lookup needs its artist, and a wrong one would name the song and
    keep another title's chart as its sheet;
  - its `looked` mark says how far its playlists are read ("iReal Pro: 1 of 7 playlists", search_routes.py
    `_ireal_looked`).

### The search bar and the hints (the owner's picks 2.b and 6.b of 2026-12-01)

- docs/superpowers/specs/2026-12-01-streamlined-look.md: Filter and Sort are icons alone at every width (body.html
  `#filter` named and titled "Filter"/"Filter N", `#sort`'s label "Sort" and its title "Sort: " and its order, set by
  `render`; filter.css's `.bar-row .tool` rules, 44 of the text's pixels); the count is in the box at its right,
  left of ×, `p.in-count#count` (library.js `tell`: "1 / 140" `aria-hidden`, "1 of 140 songs" visually hidden, a live
  region; none while every song shows or the sites' results show; the input's right padding leaves it its own width,
  `--count-w` on `.field`; shown only where the box is 240 px wide or more, a container query, so the words typed keep
  80 px on a phone with the "+", Filter and Sort, a screen reader's alone else: test_library_filter.py); `drawBar`'s
  lines are
  hints (`say(text, marks, hint)`, `.bar-said.hinted`): the box's description alone, the row under the bar taking no
  room while you type your songs. The sites' search's words (its progress, what followed an answer, an error) still
  show; so do its marks.
- **An informational hint is an ⓘ** (rows.js `infoTip(words, name)`, rows.css `.info-tip`; guitar.js its own): a
  button named `name` ("About this"), its words a `role="note"` that describes it and is clipped until it is tapped
  open, or hovered under `(hover: hover)` alone (a finger leaves no hover: a second tap, a press elsewhere or Escape
  closes it), a 44 px target as tall as its line over a 16 px glyph, overlapping no line under it. A
  warning, an error, a state that changes, a request's outcome, a command to run and the reason a control is off keep
  their words (the ledger lists each hint and why).

### What a search says beside its results

It is rows.js's, shared by both pages:

- `countMarks`: under the box, in the bar kept at the top, what each site found:
  - your songs' count by the page's logo, then a mark of `looked`'s and a count for each site that found something, in
    `looked`'s order, its songs as the lines show them (`foundOn`; the library page's, library.js `foundNow`, with those
    More by… listed since), its name in full (`.count-name`, from 720 px), a state in a colour and a glyph, never a
    colour alone, no control;
  - then one quiet mark for every other site, whatever its state (a blocked or turned-off one is searched nowhere: its
    0 is one of them), `li.count-mark.rest`, "0 on N more", each one's name and state for a screen reader
    (`siteSaid`), its `countSaid` line and detail in its tooltip;
  - none at all, `[]`, when every count is 0, yours too.
- `fitCounts`: the names only while the row fits on one line, else the list is `short`, fitted again as the list or
  its row resizes (a `ResizeObserver` a list, its fit in the next frame).
- `drawCountMarks(list, data, yours, found)`: the row drawn, hidden when it has no mark, fitted; the one call the
  page makes for it (library.js `drawCounts`).
- `countsSaid`: the counts in words ("Nothing in your songs or the sites' indexes" when every one is 0), a site
  turned off saying nothing (the owner's choice); the line's live region and the box's description, a
  screen reader's alone once the marks said it, and where no mark shows (every count 0) the row takes no room
  (`.counts-row.counted`).
- `nothingFound`: a query that found nothing on the sites, a group of its own, last (`section.nothing`, the owner's
  pick 3B of 2026-12-19): its heading alone, "Nothing found in your songs or the site catalogues", or "… in the site
  catalogues" where songs of yours show, under "In your songs · N" (library.js `drawGroups`, `p.yours-head`).
- Under every answer, the same three things in the same order, `#found`'s:
  - the request form (request.html, `#request-box`, moved there by library.js), the one Request on the screen: open by
    itself once a query where neither your songs nor the sites have anything (`openRequest`), the focus left in the
    box; folded again by an answer that found something, unless you are in it or typed in it;
  - what asking LaCuerda came to (`lcBox`);
  - `unseen`, "Why isn't it found?", folded (`whyUnseen`, library.js `drawNotes`; tests/test_web_page_search.py).
- The library page draws a suggestion as an artist's band of its own, first, a song suggested a line in it
  (`indexLine`, or your own line), which leaves the miss's line in place (library.js `mergeSites`, `foundNothing`,
  `tailOf`); the line under the box names the first (`meantName`).

### The library page's list

- On the library page, library.js's `mergeSites` puts your songs and every index's rows under one header an artist
  and one line a song, by the two parts of the identity key (the rows' `artist_key` and `title_key`, an artist's
  `group_key`, a song's `identity` in the page's data), each line rows.js's `indexLine`.
- A removed song's line asks for it again as the request form does.
- **Getting started** (library.js `startCard`, the spec's 4.4): a card first in the list on a first start, from
  `server.start` (`library_page.start_member` on caracole serve: Look up your first song, Sync with your phone, done
  once kv holds a `sync:base:` or `sync:peer:` key; the phone's writes three, the site catalogues first), each step a
  link where `go` names one (`#…`, or the app's `/app/…`), the song's a button to the box, its circle filled when done
  (the data, a song on the page, a sync ended `done` here as the server will count it: the phone's computer step
  never by a file's import, which writes no `sync:peer:`, or the app's `window.caracoleStart.done(name)`); shown where
  the page loaded with no songs or showed it before (localStorage `caracole-start` `"shown"`), gone for good when all
  are done or Hide is pressed (`"hidden"`, the focus on the box, on a phone on the list's first thing: no search mode). "No songs yet" under it, the box saying "Search or
  add a song"; the file shows no card and keeps its wanted.txt hint (test_library_start.py).
- **Bands and folding**, by what a group holds as each draw makes it (library.js `artistGroup(artist, items, counts)`):
  - an artist of two lines or more is a 34 px band over them (`--band-h`), the group's tail under them
    (`artist.tail`, `tailOf`'s: More by… and More on…, Their songs, a page's read offered);
  - an artist of one line and nothing else (no tail, no "Did you mean", a group that names an artist: never
    harptabs.com's) folds into it (`section.artist.folded`), in the list and the results alike: its heading
    a screen reader's alone, the name in it no button, and the line's `.line-by` its overline, the name that searches
    (rows.js `indexLine`'s too, `onSearch`);
  - on a phone library.css's folded grid puts the overline over the title, `.line-title` `display: contents` (its
    `.line-plays` a direct child, card.css's seam: test_library_assets.py), the title's column keeping rows.css's
    4rem; from 720 px the flat line's columns, the title, then the overline in `by` right after it, then the status,
    its buttons, the action and the key, at its end (the owner's order; no chevron after it since 2026-11-22: below);
    Select mode's are songbooks.css's; the same rules are `section.flat .line`'s, a list sorted by title or by when they came
    folding every line;
  - where a line's buttons go, `plays-under` (library.js `placePlays`: measured in the one row, where its last button
    wraps below its first, once a line, by the list's width, the root's font size and line height (`textSize`: the
    app's pinch grows the second alone) and Select, again when the line changes or stops being folded or flat;
    batched once a frame, `placePlaysSoon`; a line of a run off the screen once its run comes near it,
    `contentvisibilityautostatechange`, `placeRuns`, never by laying the run out: below), its first row then the
    title (a folded or flat line's artist right after it), the status, the action and the key, its buttons a row of
    their own under the title, at its end, left of the key's column (library.css, songbooks.css selecting), so none
    ever pushes the key off the line:
    - a folded or flat line from 1200 px, in the 760 px list beside the pane (where the lanes meet, 12): one row while
      its buttons fit, else `plays-under`;
    - a band's line from 720 px, its title's column keeping 64 of the text's pixels: its buttons beside its title where
      they fit on one row, else `plays-under` (where they wrap in their column, and from 1200 px also where its title
      is cut), never one a row beside the title;
    - either kind's line under a progression's or a colour's filter (`lens-line`) has its parts (`.line-parts`) on a
      row of their own between its title's row and its buttons', `parts` in each template (test_library_page.py).
- **The letter slider** (library.js `letterTab`, `lettersOf`, `sortLetter`; library.css `.letter-tab`; the owner's pick
  E of 2026-12-20, which takes no room): a `role="slider"` overlay at the list's right edge, from the bar's foot to the
  window's (`--lt-top`, `--lt-right`, placed from the bar's and `.lib-main`'s boxes, never the list's), at rest a faint
  line as far down as the page is scrolled, while the page scrolls a tab with the letter at the top of the screen
  (`aria-valuetext`), back to the line 1.2 s after; dragged (pointer events, captured; `touch-action: none`), the
  finger's height picks one of the list's letters and the list jumps to its first artist or song, the tab saying
  the letter (no bubble); Up/Down, Page Up/Page Down, Home/End step it. The letters are those of the songs shown in the
  list's order, each once: the sort key's (`sortArtist`, `sortTitle`) first character upper-cased where it is a to z,
  else "#" (the page data holds no letter). Shown under the artist and title sorts alone, with no likeness, of two
  letters or more and a page more than three windows tall; never while the sites' results show. It reads no layout
  inside `#list` as the page scrolls (test_library_long.py's counts): the letter at the top is the element there
  (`elementFromPoint`; a scroll's frame that finds none there, its runs not laid out yet, reads again on the next two),
  and a jump is `scrollIntoView` of the letter's first element, again on the next two frames, once the runs around it
  are laid out (test_library_letter_tab.py). It is measured as the library is shown (`caracole:tab`), never while
  another tab hides `#library-view`.
- **The card's place**: from 1200 px a song's card is in the laptop's pane, `#card-pane` (body.html's `.lib-cols`, the
  list's `.lib-main` beside it), one at a time, never under its line; under 1200 px under its line, in one column of
  800 px from 720 px (`#library-view`, the masthead keeping the page's width) (library.js, below; library.css).
- **A progression, a colour or a likeness** keeps the list to the songs that have it, one of the three at a time
  (library.js `state.prog`, `state.colour`, `state.like`, `lensFits`, `setLens`; `#prog=`, `#colour=`, `#like=`), the
  line over the list (`#prog`, `drawProg`) saying which, and for a chip what it is often heard as ("Songs with Axis ·
  often heard as … · Show all", the owner's ask of 2026-12-09), with Show all; the search and the Filter's filters go
  with it (`kept`, `noneOfYours`):
  - a card's Harmony (the spec's 2A; card.js `harmony`, `div.harmony`, library.js `harmonyOf`), one box in place of
    Progressions and Colours: a chip a progression (`button.prog`, its `plays`, pressed `#prog=`), each of its item's
    `colours` that are chips (the page's `colours`, `progressions.colours_table`, from `colours.CHIPS` alone: a card
    whose colours are struck or unchecked shows none) a tag at its end, a button of its own beside it (`button.ctag`,
    the two in one `span.prog-pair` drawn as one chip: never a button in a button), its text the colour's name alone,
    "often heard as …" its tooltip, ", heard from the recording" in its tooltip and name on a song whose sheet is an
    auto one alone (`auto`), never in its words, pressed `#colour=<id>`; four progressions shown, those with a tag first (each group in the
    song's order) and never behind "+N"; then a chip (`button.prog.colour`) a colour no item carries (a record of an
    older caracole; its words its name alone too, the spec's call 4); then Similar songs, last. The label's tooltip,
    "Find songs that play one", only where the box holds a progression. `#colour=` typed by hand with a colour
    that is no chip (`noChip`, `progressions.colours_not_chips`; a sub-label read as its base id) shows no song and says
    why, never an error; anything else is no colour and shows every song (test_library_card.py, test_library_page.py);
  - under a progression's or a colour's filter, the card's band at its top (card.js `band`, `div.band`, library.js
    `bandOf`): "<colour> in this song" (a line a `key` of its `colourParts`, in the order of its first part) or "In
    this song" (a line an item `progFits`), each line the item's `plays` and " · <catalogue name>", then its parts as
    part chips (`a.part.sm`, "Open the sheet at <part>"), exactly `lensPartsOf(s)`, each opening
    `sheetAddress(href, every place, that place, lensWords())`; where the song has no sheet page (card.js `sheetPage`,
    the sheet tile's address as its anchor has it, rows.js `safeHref`, whose path ends in .html, else null: a PDF's or a
    site's) its names as text (`span.part.sm`). A part's name in its `span.part-text`, a long one cut with an ellipsis,
    whole in the part's `title`; a line with no words has no `p.band-prog`. No "×N". Made
    with the card (`cardFor`) and drawn again by `lensLine` as the lens changes while it is made (`placeBand`), so
    Show all takes it away; the laptop's pane shows the same card;
  - Similar songs (`button.prog.similar`, `#like=<identity>`): library.js `similar(i)`, worked out in the page and never
    stored, the spec's first step alone (no alignment): the cyclic 2- and 3-grams of a song's progressions' `steps` of
    two steps or more (a one-chord section's one step none, a song with fewer than 2 grams none), `idf(g) = log(N /
    df(g))` over the songs with grams, a song's score the sum over the grams the two share, its 12 likest above 0,
    ties by title; shown likest first, flat; the `#like=` song's set worked out once for each
    `state.like` (`likeOrder`), and every song's grams, the weights and the likeness dropped when a job's card data or
    a removal changes the songs (`forgetLikeness`, test_web_page.py). No button where it finds none; it is the Harmony
    box's last chip; its name is "Similar songs to <song>", its words in it. **Hidden**: the bug
    hunt of 2026-12-09 judged it poor on the owner's songs (a few long sheets fill most songs' top five, the sum not
    normalised for a song's grams), so `SIMILAR_OFFERED` (library.js) is false and no card shows the button or works
    out any likeness as it is drawn (test_library_card.py, whose `offering_similar` tests the page with it on); the
    weights stay as they are, never tuned unattended, and `#like=` typed by hand still shows them. Choosing a sort
    lets `#like=` go (likest first is no sort). It was built in the plan's minimal form, without a mockup the owner
    picked (the steering after Milestone 4).
  - pressing a progression's, a colour's or Similar songs' chip (`setLens`) puts the focus on the list's first line,
    as Show all does (`focusList`): the chip goes with the card it was in. A hand-typed `#colour=` that is no chip
    says why whatever filter or search is on.
  - under a progression or a colour (never a likeness), each line names the parts that play it under its title (the
    spec's 1A, docs/superpowers/specs/2026-12-10-jump-to-parts-design.md; library.js `lensLine`, `p.line-parts`,
    rows.css): `lensPartsOf(s)` (under `#prog=` the `parts` of every item `progFits`, as `playsProg` matches, merged
    in the song's order, each place once; under `#colour=` its `colourParts`; a place no whole number or a name no
    text dropped, so a record of an older caracole names none), `partsWords(parts, partCount)` ("Every part"; three
    names at most, else two and "+N"; `dir="auto"`, and on a phone its own row of the line's grid, `parts`, right
    under the title, above the artist and badges, rows.css, by the class `lens-line` lensLine sets on the line and takes
    off, no `:has()` evaluated on every line as the list scrolls). Its sheet button (card.js `aimSheet`, the path alone
    tested for ".html", never a query) opens the sheet's own page, never a PDF
    or a site's, at the first part (`sheetAddress(href, places, at, lensWords())`: `#parts=0,1,3`, `&part=` where
    `at` is not the first, `&lens=` the colour's name or the filter's numerals, `lensWords`), named "Open the sheet
    at <part>"; where every part plays it, as today. Lines are cached: `lensDrawn` (by the line's title, which a line
    drawn again has anew) draws them once a lens, and takes them off as the lens goes (test_library_page.py).
    Named `lensPartsOf`, not the plan's `partsOf`, which library.js has already (a line's parts: it and its card).
- A "Did you mean" band's "Their 7 songs on UG ›" opens that artist's group from `/api/artist`, as More by… does.
- **The picker** (library.js `makePicker`, a song in review's candidates on its card): served and free (`canPick`: a
  song in review with candidates, `reviewFree`, no request of it waiting or running, nor a removal of it queued
  or running, `server.removing`, never the five seconds with Undo), a form to `POST /review`, its
  candidates (`choiceRow`), None of these (`noneRow`) and Drop the review (`dropRow`, `.choice.drop`, "No match. Stop
  asking."), Fetch at once and Pick; else its candidates listed, on the file with the `caracole review --song` line
  (its number, `n` for none, `d` to drop the review). A review with no candidates has no picker (`unpicked`): its note
  (served, no command named: the phone, which serves the same card, has none; free, "Drop the review below if nothing
  fits."), and, served and free, a `.drop-review` form (`pick=drop`, `shown` empty) whose Drop the review posts in place
  (`postInPlace`); on the file, the note names `caracole review --song '…' --drop`.
  - An answer done (its job's card no longer `SHOWS.review`): its tag goes, and under the Status Needs review its line
    leaves the list at once. Any job that ends with the song's card no longer in review does this, not only a pick,
    None of these or Drop the review (library.js's comment at `reviewAnswered` names those three alone) (the owner's decision of 2026-12-10, "when needs review something is chosen, that the
    needs review mark disappears immediately"; library.js `reviewAnswered`, `leavesReview`), as a removed song's
    leaves (`leaveNow`: `whenFree`, its card closed first, from 1200 px the pane let go, the list drawn again by
    `render`, the lines above it where they were, the focus on it to the next line, else the one before, else the
    empty list's words); under any other Status the line stays, a line a filter now hides there until the next search
    (test_library_review_leaves.py).
- A song of yours' Look everything up again (its card's Find or make) and its LaCuerda sheet's Use (a row of its sheet tile's
  drawer, `.vrow.lc-extra`, "LaCuerda · your pick" for `lacuerdaSheet`, "LaCuerda · found by your search" for the
  search's LaCuerda row of it, only where that drawer lists no Use for that page: card.js
  `lacuerdaInDrawer`, one way each; a wanted song with no sheet tile a tile of its own, "LaCuerda's sheet") post
  `/lookup` (test_web_page_again.py).
- A line's name, a site's song's too, is its row's, which opens what the line holds and never asks a site (below), so
  that a tap a little off its Fetch never spends a request (the owner's choice of 2026-11-22).
- **An artist's name**:
  - An artist's name (a header's, a line's) searches for them as typing it would,
    served or from a file (library.js `searchFor`, a step of the browser's history, search's `{ search: n + 1 }`,
    which rows.js's `does.searchArtist` is too), which asks no site: rows.js
    `artistOf(name, onSearch, cls)`, a `button.artist.artist-search`. There is no funnel and no view of one artist's
    songs alone.
  - A viewer's artist line (sheet.html, a version's page, a songbook's song: page.py `artist_line`) is a plain link to
    `index.html#by=<name>`, which library.js's `addressed` reads as the same press, served or from a file, as it
    reads `#artist=<key>`, the one-artist view's address once, then writes its own address in its place (`cameBy`:
    Back is the sheet).
  - Your songs there keep to the Filter panel's filters (`kept`), as the list's do.

### Songs gone, and the page's tabs

- select.js knows only the songs the page was loaded with, less those gone since: a line offers Add to a songbook
  for those alone.
- Remove, the owner's ask of 2026-11-26 from the phone ("the tile should dissapear"; the line stayed until a reload,
  as tall as its open card, which a phone's app never does), and the ruling after it, one line waits:
  - through the five seconds with Undo nothing moves: the card stays open, its buttons waiting (`holdForms`), Undo on
    the line;
  - as the removal is sent its card closes (`sendRemoval`, `closeForGood`: its ⋯ menu closed, its history entry taken
    back as card.js does; from 1200 px the pane let go, `unselect`), and its line alone, one line tall, says
    "Removing", then Removed once its job is done (a song removed elsewhere and learnt of as below says Removed
    too), for `GONE_AFTER` (2 s, the timers' `gone`), then leaves (`leaveSoon`);
  - leaving, the list is drawn again by `render` (a fresh page's bands, folds, runs and counts, no removed
    song), the lines above where they were on the screen (`steady`), the focus on it given to the next line of its
    list (#list's, the results' or "Just requested"'s), else the one before, else the search box; a line under "Just
    requested" just goes;
  - what moves the page (the close at send, the leave) waits while a pointer is down and 400 ms after the last let go,
    while a finger is on the screen (touches counted apart: a pan fires `pointercancel` at once) and while the page
    scrolls (`SCROLL_SETTLE`, 180 ms with no scroll, or its `scrollend`), `PRESS_MOST` (3 s) at most from when it fell
    due (`whenFree`: pointers and touches let go of on blur, a hidden page and `lostpointercapture`);
  - a removal that fails puts the line back with its reason, its card closed, to open again;
  - a page left (`pagehide`) while a removal counts down undoes it, its line saying "Not removed" as Undo does
    (`undoneLeaving`; one already sent, `r.sent`, goes on): no removal is sent from a page nobody looks at, nor
    resumed on a page restored much later, and a showing that would load the page again holds it for that once
    (`undidLeaving`, below) (test_library_restore.py);
  - the live region says Removed once, on the line; its leaving says nothing more (`tell` writes a count only when it
    changes) (test_library_remove.py).
- **The page's foot, About this library** (`#lib-about`, body.html; library.js `summarize`, `statusLinks`,
  `showStatus`; the owner's ask of 2026-12-28, "a visual separation and a more kind of row by row structured
  information"), on every tab: a rule, its heading (`.card-label`), then `dl.about`, a row a fact as a song's card has
  its About (`factsOf`, both): Songs 145, Wanted 14, Need review 11, Ignored 3, Updated 4 Dec, 10:43, Version 0.9.9.
  A count of zero is left out, as is the version of a page an older caracole wrote (the data's `caracole`,
  build_library_page's `__version__`, beside its `generated`; the phone's page the app's version, PhonePageData's,
  never the mirror's computer's). Its numbers are library-wide, less the removed: Songs the songs the
  page has and those that arrived since (drawn under the bar), the ignored among them; wanted by `SHOWS.wanted` and
  review by `SHOWS.review` (the Filter panel's own predicates) of the songs the list can show alone (`listSongs`), so
  that a count pressed with no other filter shows that many lines: no query, Key or Type narrows them. The wanted
  and need review counts are real links (`#show=wanted`, `#show=review`, named "14 wanted" to a screen reader, a
  thumb's 44 px), whose press takes the panel's
  own path (`chooseShow`: the query kept, the Status replaced, its tag and the address as a press in the panel; the
  sites' search left, `leaveAll`, where the panel's buttons keep it), then brings the list's top into view and puts
  the focus on its first line (`focusList`); Enter does what a click does, and a click with Ctrl, Meta, Shift or Alt
  held, or of another button, is left to the browser (a new tab). It is drawn again only when its words change,
  so a link the focus rests on keeps it. `summarize` ends with `document`'s `"caracole:counts"`. The header has had no
  count since 2026-12-10 (the owner's pick; test_library_wanted_count.py).
- **A message at the foot** (message.js, message.css: the spec's 4.6): `window.caracoleMessage.say(text, label, href)`,
  one action at most, a link to this page (`#…`) or the phone's app's (`/app/…`), any other address none; it leaves
  after `SAY_FOR` (6 s; `timers.say`), held while pointed at, focused or out of sight (another tab, the app's Settings over
  the page: it shows as the page comes back); `#song=<id>` opens that song's card
  (`caracole:song`, library.js `openSong`: only the app says one, a share's answer, so the page loads again at
  `#song=<id>&open=1`, no search or filter, the card holding what was filed); the address `#song=<id>&open=1` reached
  on the page already shown (a share's notification's Open the song, `LibraryAt`) loads it again the same way; the
  tray rises above it (`body.saying`, `--say-h`), and it rises above Select's panel, drawn over it (`--pick-room`). A status region always in the page, never a `<dialog>`
  (test_library_message.py).
- **What an update leaves to do** (after.js, after.css; the owner's pick 5D of 2026-12-28,
  docs/superpowers/specs/2026-12-28-buttons-to-be-seen.md; test_library_after.py, test_web_pages_design.py): a card over
  the search box, first in `#library-view`, which covers nothing and stays until each row is done or put away. The file
  on disk has none.
  - A row each, asked by the served data: the sheets' design (`server.redraw`: `{sheets, version, here}`,
    pages_design.py, the phone's PagesDesign), Redraw posted to `/pages/redraw`; and a newer file of the site catalogues
    (`server.catalogues`: `{said}`, "1 Dec · 52 MB", the phone's alone, CataloguesCheck), Download the app's link
    `/app/catalogues`. Its heading: "After the update" with the first or with both rows, "New to download" with the
    second alone, "Your sheets" over a redraw that nothing asked for here.
  - Not now (`/pages/not-now`) puts away every row not running; the phone notes both answers.
  - A row whose job waits or runs says how far it has got over a bar (tiles.css `.how-far`, the Sync sheet's too):
    `redraw`'s view's `count` ("84 of 150", jobs_routes.redraw_progress), `catalogues`' own line ("Downloading · 31 of
    52 MB"), and the bar its one step's `done` and `total`, moving where there is no total yet. The two run side by
    side on the phone (JobQueue's `beside`), so both rows may go at once.
  - It hears of a job as `caracole:job` (library.js `track`, quiet: the tray leaves out both kinds), whoever asked: this
    page, the app (PageJob), another page, or one found running as the page loads (`server.jobs`).
  - Every end of either is said at the foot with the Journal, a first download's too, which has no row (and marks
    Getting started's step done); ends heard in one answer, or while the page is out of sight, are said together. Done, its row goes; failed, stopped or waiting for a metered network's go-ahead, it is
    offered again, and those words leave the foot as it goes again (`caracoleMessage.unsay`).
- songs.id has no AUTOINCREMENT, so the next song added may get a removed song's id:
  - library.js knows a song gone by its removal done on the page, or by a view or a card of `/jobs.json` that names
    another song's identity under its id (the view's `identity`, `jobs_routes.view`);
  - removed elsewhere, its line says Removed, the song that has the id now is new to the page, and select.js and
    songbooks.js let it go (`caracole:gone`; songbooks.js's set lists show a lookup on a line of the same identity
    alone);
  - every form that names a song by its id sends its `identity` beside it (library.js `songForm`, Remove's question
    and confirmation, a result's Get it, songbooks.js, outcome.py's next steps), and the route answers 409 when the id
    is another song's now (app.py `same_song`, the phone's `LookupForms.sameSong`; test_web_same_song.py); a finished
    job's answer kept in `app._ended` is worked out again once its id is another song's (jobs_routes.py `_still_its`).
- The page's tabs are tabs.js's (body.html's tablist, `tab-NAME` buttons, `#tab=NAME`, `window.caracoleTabs`,
  "caracole:tab"): Library, Songbooks, Sites, then Requests, served alone, then Sync, the last, on caracole serve's
  page alone (the phone's has none); from 720 px Library and Songbooks on the left, Sites, Requests and Sync on the
  right (sync.css), a phone's one row, each tab 48 px, scrolling sideways when five don't fit, ending in a fade
  (`--tabs-fade`, 32 px) while more lies past its trailing edge (`data-more="end"`, tabs.js `fade`), the tab in use
  kept whole and clear of the fade as the page opens, as the tab changes and as the row resizes (`inView`), the next
  tab's first letters under the fade at rest, the tabs' padding giving up the room where its edge would fall on the
  next one's padding (`roomForNext`, `--tab-pad`, 10 px down to 4); from 720 px
  they fit and nothing fades (test_library_tabs.py, test_sync_sheet.py, test_requests_tab.py).
- **The phone's page** (`WebControls.in_app`, `ServerControls.inApp`) ends its tab row in Sync and ⋮ (app-tools.html,
  `library_page._app_tools`, `LibraryPage.served`), 44 px each, in a grid column of their own after the tabs', so the
  row's scroll and its fade stay the tabs' alone: links to `/app/sync` and `/app/settings` ("Settings" to a screen
  reader), which the app answers itself on a tap and the server never sees (android/AGENTS.md, `AppLinks`). The
  computer's page and the file never have them.
- **Back** returns to Library from any other tab: leaving Library is one entry of tabs.js's own, `{ tab: 1 }` (with
  `search: (Number(history.state && history.state.search) || 0) + 1` beside it while `body.search-mode` is on),
  remembered as `fromLibrary` (popstate sets it again from that marker, so Forward to the step makes Library Back
  again); between the other tabs each replaces the one before; the Library tab (clicked, or reached with the
  tablist's keys) while `fromLibrary` is `history.back()` and nothing else (pressed again before popstate, the same
  Back), its focus given back once popstate shows it; the library shown by a script or a link meanwhile
  (songbooks.js's + New songbook) takes that step back too (`back()`), the library shown at once, so what the script
  does next lands on it, and popstate showing nothing again (test_songbooks_tab.py). An address that names a tab (the
  page's first, Back, Forward) shows it with no step, and a `pushState` that throws changes the tab in place
  (test_library_tabs.py).
  - Every `history.replaceState` of library.js, tabs.js, songbooks.js and sync.js passes `history.state`, never
    `null`, so an entry's marker survives the page's own address writes.
- **The Journal** (requests.js, requests.css; web/feed.py's data) is in the song card's style: a `.card-sect` a group,
  its `.card-rows` a row a request (`li.req`, its `.card-row` button opening `.req-more`). Its mark is the data's
  `about` (`MARKS`, rows.js's glyphs), its names the data's `song`, never `display` split. `folds` holds which rows
  are open: the first of Needs you and one that runs open as they are first seen so, and nothing but a tap shuts one,
  nor does an answer. The videos a YouTube search answered that don't fit (`videosOf`) come after its next step, as
  text and links made of checked addresses, each with its Use this one. One button is filled at most, the first next step of the first that needs you
  (test_requests_tab.py).
- **The Journal's files for debugging** (requests.js `exporting`, requests.css `.reqs-export`, `.req-holds`): "Export
  for debugging" the tab's last row, and a request's own, "Export" ("Export this request" to a screen reader), beside
  its Output button, whether Output is open or shut; the first with, muted, what a file holds (`HOLDS`, debug_export.py's
  words; the second's title), under each what went wrong (`.req-export-said`, never the line a refused next step writes); pressed, `POST journal/export` (`{}` or `{"job": N}`, the form token in its header), then a link
  with `download` to `GET api/journal/export?export=` clicked, as the sync's Export does: the browser saves the file,
  the phone's download listener hands it to Android's share sheet as JSON (Exports, `JOURNAL_PATH`). Its words are the
  page's own; the routes and the file are web/AGENTS.md's (journal_export_routes.py) (test_requests_tab.py).
  - The tab's first line (`p.reqs-counts`, requests.js `drawCounts`, requests.css): the wanted and need
    review counts as links, "14 wanted · 11 need review" (`caracoleLibrary.statusLinks`, fresh ones), drawn again on
    `document`'s `"caracole:counts"` when its words change, `hidden` when both are zero. A press opens the Library tab
    with that Status (library.js `showStatus`): where tabs.js took the step out of the library back
    (`caracoleTabs.show` answers `true`), the Status waits for the next `popstate`, after library.js's own handler
    restored the library's entry, its scroll and focus a frame after (past a scroll the browser may restore); a press
    while one waits replaces its Status, the last press winning (test_library_wanted_count.py).

### The Sync tab and its sheet

- One flow on both devices, written once in library_assets/ (sync.js, sync-words.js, sync-sheet.html, sync-panel.html,
  sync.css; the plan: docs/superpowers/plans/2026-11-03-sync-redesign.md §3.4–3.7, §9), served byte for byte by
  caracole serve and the phone; `WebControls.sync` says which page has what:
  - `"tab"`, caracole serve's: the Sync tab, in the song card's style (With a computer: the address remembered, Sync
    beside it, the last sync; By file: Export and Import a file, a row each) and the sheet;
  - `"sheet"`, the phone's (`ServerControls.sync`): the sheet alone, which the app's sync button opens; None, neither.
- The sheet (`<dialog id="sync-sheet">`, `data-view` what, conflict, going, done) opens from the tab's buttons and
  from the address: `#sheet=sync`, `#sheet=export`, `#sheet=import`, taken out once open; `#tab=sync` on a page with no
  Sync tab is `#sheet=sync` (outcome.py's Compare again).
- **Alone** (the phone's page alone, no Sync panel): `alone=1` beside `sheet` (the app's Settings, whose Sync, Export
  and Import a file open the sheet in a screen of their own over Settings, SyncSheetActivity) draws the sheet with nothing
  of the page (`html.sheet-alone`, sync.css: the body hidden and transparent, the sheet visible), and the sheet's close
  goes to `app/settings`, which the app answers by closing that screen. Kept in sessionStorage for the tab with the flow
  open, so a reload there (a new form token, the page shown again) stays alone: a sync on its way followed, else that
  flow opened again from its start, a file chosen again (test_sync_sheet.py).
- Its look (the owner's "All" of 2026-12-28, docs/superpowers/specs/2026-12-28-buttons-to-be-seen.md): a box of rows of the
  song card's kind (tiles.css `.card-rows`, `.card-row`, `.tile-ico`), its title over a muted line, a round × (`#sync-cancel`,
  library.css `.sheet-top`, `.sheet-x`) and one wide button (`#sync-go`, tiles.css `.wide`). Its glyphs are rows.js's
  (`data-icon` in its templates).
- **What to sync**: it compares as it opens (`POST /sync/compare`, or `/sync/import/compare` for a file), then the three
  parts, Library, Songbooks and Site catalogues, a row each with its switch and what waits in it (sync.js `waiting`): "12
  to take · 3 to give", "Newer on Desk · read today", "Up to date"; a part a file doesn't hold "Not in this file".
  - Counted as `peer_sync.in_scope` counts for `POST /sync/apply` (sync.js `inScope`, with `_removes`: a song a songbook
    lists comes along with Songbooks, counted there while Library is off, but a removal of it is the library's), a song
    removed being one change with its removal's record (`apart`), so a removal there of a song given here is never to
    take (`peer_sync.answered_by_its_song`'s rule, held to kept.jsonl's cases by test_sync_sheet.py).
  - **What changed on both** in the parts switched on is a row of its own, in amber (`#sync-both`, "2 songs changed on both",
    "You pick which version to keep"): it opens the cards of them all, to pick before Sync, and comes back to the panel,
    each pick then counted on its side; "Picked · pick again" opens them again. Sync asks only what no pick has settled.
  Pages aren't compared: where nothing differs, the phone's sheet adds that Sync still brings the pages the computer
  drew again.
  With a caracole of another schema, Site catalogues says why none goes, in the server's words (the comparison's
  `indexes_skipped`), there alone: the done view adds nothing of it, and it is no failure.
- **A card for each conflict** in those parts, "Which version to keep?": its two documents (`GET /api/sync/unit`, once a
  card; a file's read from the file) told apart by sync-words.js's `differ`, a row a side, this device's first, each with
  its Keep (`#sync-keep-here`, `#sync-keep-there`, named "Keep the version on the phone"), and Same for the other N,
  `#sync-same`, a switch the next Keep pressed applies to every conflict left. No Skip, and nothing says
  who changed what, or when. A song's auto sheet is a line of its own, "Its auto sheet" (`autoOf`, from the auto
  version's raw the document carries whole: "made on the phone from “song.mp3”, chords over LRCLIB's timed lyrics",
  "none"): its maker named by sync id as the sides are (sync.js `makersNow`: GET /api/sync's `server`, the peer's, a
  file's by its library's name; "another caracole" only with both ids known, else no maker guessed), its audio's name
  as text, control and format characters out, cut at 60 characters, the words' site the song's own found lyrics'
  where they hold the kind the sheet was laid over; no unit, digest or route changes for it.
- **The × queues nothing**, at any step before Sync goes, and forgets every side picked; Escape is the × before it and
  Done after it. Sync posts the parts and each conflict's side in one field (`POST /sync/apply`); a 409
  says the server's words and compares again, keeping, within that opening, the side of each conflict as it was.
- **A sync on its way** (the page's, or the server's `jobs` as it loads: a reload, a second tab, the phone's
  notification) is followed quietly (`caracoleLibrary.track`), never started again; the sheet opened meanwhile shows
  it: a row a part (`#sync-rows`, sync.js `drawGoing`), the one it is at with its stage's words and a bar, as full as they
  count (sync-words.js `filled`: "9 of 15 songs"), else moving; a ✓ on each that is up to date; the catalogues waiting
  for their stage. The × only hides it, and so does Escape. Once `POST /sync/apply` is sent its answer is followed
  whatever the sheet does meanwhile (`posting`).
  Over while its sheet is closed, it is said at the foot (message.js, sync.js `showJob`): its changes left on both
  sides (`W.bothSides`, kept.jsonl's `UNSETTLED`) with Choose, `#sheet=sync`, which compares afresh (the sync over
  forgotten, as Done leaves it), else its line with Journal, `#tab=requests&job=<id>`; nothing while the sheet is
  open, whose done view says it. One sayer a sync, by who started it: the phone's unattended sync (Sync on Wi-Fi, a
  pull's quiet sync; its view's `appSays`, JobSpec.appSays) is the app's to say (`SyncMessage`), followed by a page
  loaded mid-sync for all else, its end unsaid there and forgotten as Choose's is (test_sync_sheet.py).
- **One side behind** (the phone's alone, the behind spec): `server.behind` (`WebControls.behind`, `said` and
  `named`, core.sync.Behind's words; caracole serve's page never has it) puts an accent dot on the app's Sync
  (`#app-sync.behind`, its aria-label "Sync · <named>", library.js) and `said` at the sheet's top for a sync with
  the computer (`#sync-behind`, sync.js `drawWhat`); a sheet-started sync whose outcome names `behind` adds it after
  its words at the foot ("Synced. Desk's caracole is older (0.9.0). Update it."), Details opening the app's Settings
  at the computer's card where it would say Journal; Choose keeps its action (test_sync_sheet.py).
- **What it did**: "Synced with" and the other side's name, when ("Just now"), and the same rows, one for each part it
  synced (`.sync-item[data-part]`), saying what came of it ("12 taken · 3 given", "Nothing new", "Updated · 1 Dec") with
  its ✓, and opening on its lists (`.sync-list[data-kind=taken|given|kept|left|pages|indexes]`; `left`
  the units the sync left as they were, with why, never a removal whose song is here, `peer_sync.SONG_HERE`: the view's
  outcome leaves it out, `status.changes_left`, as the Journal's line and outcome count none of it, and so do the
  phone's Status, Outcomes, JobViews and `SyncOutcome.changesLeft`, its "Left as it was:" lines too, one rule,
  `Take.isChangeLeft`), closed at first; drawn from the comparison, the choices and the cards' documents the sheet sent,
  and the view's `outcome` and its `report` (§3.5), from the outcome alone for a sync the page didn't start. A file takes
  nothing: none given, and `kept` lists the versions kept here over its own. The catalogues' list says what each
  merge added, never a site's whole size as if new (sync-words.js `indexNews`,
  `newTabs`): "+231 new tabs" and "1,503,236 in all", "up to date", "1,503,236 tabs, all new here" for a side that had
  none, a fall in red; the headline the sites (each once, one taken and given too) and their new tabs, each side's apart
  when it took and gave ("+231 new here · +40 on Studio", never one sum), each row then saying which way it went
  (`went`: "taken from Studio", "given to Studio"); a side whose tabs only fell said too ("−210 tabs here · +40 on
  Studio"); a site given with nothing new "nothing new for Studio". A conflict's row, among what was taken or given, says
  whose version was kept and what of it differed, only where its side came: chosen there and taken, chosen here and given
  (a file's here once its job is done); a sync refused before any change says "Nothing taken or given". A stage that failed though the sync went on past it (the phone's indexes or
  its copy of the computer's pages, its job done; the computer's indexes, its job failed) is said in its words, its
  part alone without its ✓ (any other failure leaves every part without), the title "Synced with" where changes were taken
  or given ("Not synced with" only where none was), and its list says it (`indexes`, `pages`, "… not brought up to date"). The Journal's outcome
  agrees with that title for any sync that took or gave changes and then failed, whatever stage (the give or one of its
  pushes, the agreement, the pages, the indexes) or the server stopping it: what was shared first, then the failure
  ("Failed" where the job failed, "Synced" waiting where it is done but a stage failed, "Interrupted", which ends
  "Compare again to finish.", the action its entry offers, `INTERRUPTED_SYNC_RAN`, never Try again's; a take's and a
  pull's and a merge of the phone's index pages, which offer none, send the owner to the other side,
  `INTERRUPTED_TAKE_*`, `INTERRUPTED_PULL_*`, `INTERRUPTED_MERGE_*`), the count of what was given said once (a give
  stopped after a push counts it in its own words, "1 given in the first push of 3", so the lead then says what was
  taken alone, `_GIVEN_SO_FAR`, reading commands/peer.py's `given_so_far`); with nothing shared the failure alone
  (outcome.py `_peer_outcome`, `Outcomes.peerOutcome`). Indexes skipped for the other's database of another schema
  (the report's `indexes_skipped`, commands/peer.py's and SyncEngine's) are the catalogues' row in those words. The
  headline's tone is the one its sides share, none when they differ. Sending a file says both numbers in the size's
  unit (sync-words.js `sizeOf`, "1.5 of 2.1 GB", the phone's `Sizes.of`).
- **Export**: `GET /api/sync/sizes`, the parts with their sizes, Site catalogues off; `POST /sync/export`, then the
  file's link (`a[download]` to `api/sync/export?export=ID`), clicked once by the page: the browser saves it, the
  phone's `DownloadListener` shares it; clicked again it says the file was sent once (caracole serve answers 404
  after). **Import a file**: `#sync-file` (`accept=".caracole,.sqlite"`, the phone's picker), sent in parts of 8 MiB,
  one at a time (`POST /sync/import/open`, `/sync/import/part`, `Blob.slice`), then the sheet as a sync with the file;
  a file no Sync took (the sheet closed as it is sent or after its comparison, an upload that failed) is dropped at once
  (`POST /sync/import/drop`), so that the next one needn't wait: caracole serve stages one at a time.
- Where it departs from §3.7's words: an override's line says its value where it is a text or a list (a pin's
  address), "set" else, so that two sides holding it differently read apart; an own key names the instrument it is
  played on (", on the ukulele", version.py `instrument_words`).
- Its words are sync-words.js's (`window.caracoleSyncWords`, frozen: texts alone, never an element): sides, changes,
  numbers grouped by hand, dates in the device's time (test_sync_words.py pins them in Madrid's zone).
- Every request relative, the reads with the form token in their header; no `innerHTML`
  (test_sync_sheet.py's `FakeSync` answers §3.4's shapes, which test_web_sync.py holds to the real routes).

### The Sites tab

- sites.js draws the data's `sites`, sites.py's `sites_data` on the computer, the phone's own on the phone
  (android/server's `SitesTab`, sites.py ported and held by vectors/web/sites_tab.jsonl): in the song card's
  style, a box a group and a row a site, at every width: what your library keeps and its status, and opened, its facts
  a row each, its terms, and robots.txt in words, folded.
- Two members are the phone's alone, drawn only where present (the computer's data has neither): the document's
  `lookups` (`{today, hour}`) and each line's `lookups` (`{today, hour, perHour, unit}`: what the phone sent the site
  today, and of a lookup's hour; YouTube's `hour` null, its yt-dlp runs a day's) stand where the computer's nightly run
  is (the head's "N requests today", the opened row's fact "Asked" in place of "Last run" (never "Requests", the Journal tab's old name: tests/test_vocabulary.py),
  never "No run yet"); each line's `fresh` (when its catalogue's newest listing is from) is
  "Newest listing from …" under its catalogue's fact (test_sites_tab.py's phone-shaped tests).

### The Songbooks tab

- The library page's Songbooks tab (`#tab=songbooks`) is songbooks.js's, drawn from the data's `songbooks`
  (songbook_section.py):
  - each songbook's set list, where it plays each song as `songbook.plays_in` says it;
  - each song's Guitar Pro mark, `guitar`: a file kept, else none;
  - where a song with a setting would play without it, `home`;
  - and the setting's menus' names, the theory's, and the instruments.
- `/jobs.json` gives them again once a job is over (`jobs_routes.views`: a songbook's change, a lookup, which makes
  the songbooks its song is in again, or a removal; a LaCuerda artist's read changes none).
- library.js lends it `window.caracoleLibrary` (`track`, `showLine`, `focusOn`, and `fold`, the search's
  normalize.fold, for Add a song; and `stepList`, requests.js's) and tells it every job's view (`caracole:job`) and
  the songbooks (`caracole:songbooks`).
- **The panel of the songs picked** (select.js `.pickbar`; the owner's "All" of 2026-12-28): the Library tab's alone, over
  the list, which stays to be picked from, never dimmed; a sheet at a phone's foot (on its side too: a window lower than
  500 px), which its handle (`.pick-fold`) or Escape folds to its head, else a card in the page's lower right corner,
  from 1200 px where the song's pane is out of Select. "3 songs picked", Clear (once there is one) and a × that leaves
  the picks; a segment a songbook, the new one's first (`.pick-into`, radios of no form); its name, the request form's
  row; one wide button. The list, the letter slider and a message keep clear of it (`--pick-room`, the room it takes at
  the window's foot). Songs of yours among the sites' results are picked as the list's are.
- songbooks.js posts Select's songbook too, and gives the panel its ticks back when that make fails
  (`caracole:unmade`; the songbook stays on the tab until it is made, under its name or with those ticks under
  another, or its Forget is pressed: songbooks.js `letGo`).
- A tap on a song opens it as a card in the list (songbooks.js `makeCard`, card.css's rows). A change of where it plays
  shows at once and is sent `SETTLE` ms after the last tap, one command at a time a song (`ask`, `settle`): what is
  tapped while its command runs goes as one more once it is over, one not sent yet goes as the page or the songbook is
  left or the songbook renamed (`flush`), and a failed one is said on the song, which shows what the songbook has.
  - It sends the capo with the key and the mode (`/songbook/set`, as `caracole songbook set` keeps it), and the
    instrument once it changes (on one with no capo, the key it sounds in, with no capo to set).
  - "Use the original key" names where the song plays without its setting, the data's `home`
    (songbook_section.py `_home`, SongbookSection.kt).
  - While a card is open, the line drawn again paints its controls where they are (`openCard`), so a tap under way lands.
- Add a song looks a song the library hasn't got up first (`/songbook/add-song`: `search_routes.lookup_request`, then
  `caracole songbook add`, both or neither: `JobQueue.submit_all`).
- A change that ends seconds after its tap moves nothing on the screen: what it took away says so where it was until
  the next click or key (test_songbooks_tab.py).
- A songbook's line on the list says its counts and its day (`5 songs · 3 without a sheet`, `made 26/11/26`) a line
  each, neither able to wrap (songbooks.js `metaOf`, songbooks.css `.book-meta`; the separator between them visually
  hidden, so its text reads as one): the font's digits are proportional, so a day or a count a hundredth of a pixel
  wider wrapped the line, and a lookup that turned "3" into "2" un-wrapped it and moved every line and + New songbook
  under it. The test pins a wide day (`made_on`), never the clock's.

## index.html's assets (library_assets/)

- index.html's stylesheets, scripts and markup are the .css, .js and .html files of library_assets/, inlined byte for
  byte in the order of `library_page.STYLESHEETS`, `SCRIPTS` and `TEMPLATES`, where a new file is listed
  (test_library_assets.py).
- **Four corner radii** (stage 1f; base.css `:root`): `--radius-s` 4 px, `--radius-m` 8 px, `--radius-l` 12 px and
  `--radius-pill` 999 px, besides square and 50 %, and every button, its track or a field beside it from `--radius-b` 8 px (`--radius-b-in` 5 px inside a track; the owner's pick of 2026-12-19, "not fully round"), round alone a play button's disc, a switch, a count's badge and the scroll's pill; every stylesheet takes its radii from them, caracole serve's own pages' too (base.css inlined first).
- **The text's pixel** (base.css `--sp`, the owner's ask of 2026-11-22: on the phone a pinch that grew the text alone
  left the tiles and the chevrons as they were): the Android app's pinch sets the WebView's text zoom, which sizes the
  text and its line heights, never a length in px or rem (WebView 133, measured: `1rem` stays 16px at 200 %), so what
  sits beside the words on the library page (a song's play buttons, its Fetch, its key's column and its row's height,
  its card's tiles, chevrons and closes, an artist's band, the bar's field and Filter and Sort, the sites' marks, the
  list's estimates `--band-h`, `--line-h`, `--fold-h`) is `calc(N * var(--sp))`. `--sp` is `1rlh / 16` (`html`'s line
  height is 16px for it), at most `(100vw - 82px) / 152`, so a phone's line stays one row, its key on the screen (its
  title's least room, a button (43.2) and its key's cell (44 on a touch screen) are 152 of them; 82px the page's, an opened card's and the line's
  paddings, borders and gaps; 192 and 88px while it had its chevron; in Select mode the lists' own, `.selecting .list`
  and `#found`, at most `(100vw - 112px) / 152`, its box's 24 px and gap off the room, and Select's columns in it too,
  songbooks.css), and 1px at least from that room; never in a
  `font-size` or a `line-height`, which the zoom sizes already (a line height in it grows twice), nor where a box's height is a line height (a count's
  digits centred by the grid). The tiles' container queries are in `rlh` (24.9375rlh is 399px at the pages' own
  size). PinchTest on a device.
- **No outline around the list** (stage 1f; library.css, rows.css): a list of lines (`.groups`, `.lines`:
  index.html's list and a search's results) has no border, shadow or fill of its own,
  the page's background under it: the bands (`--raised`) and the 1 px dividers between lines, rows and groups are its
  shape, the first band as square as the others. A line's key (`.line-key`) is plain text, muted and bold,
  in no box; every song's title is semi-bold (600; a search's results' too, one weight for all), a band's name bold
  (700) in `--artist`, its count muted.
- **A long list** (stage 1e; library.js `render`, library.css `#list .cv`): what is off the screen isn't laid out.
  Each band group of `BIG_GROUP` (50) lines or fewer is a `.cv`, a larger one's lines in runs of `RUN` (40) inside its
  `.lines`, under its band; folded artists in a row, and a flat list's lines, in runs of 40 too (`div.run`, each a
  `.cv`), the last of a row `RUN_MIN` (8) or more (a shorter rest goes with the run before it), a row shorter than 8 in
  none (`runsOf`); never a line alone.
  - A `.cv` is `content-visibility: auto`, its `contain-intrinsic-size` `auto` and what it holds (`--bands`, `--lines`,
    `--folds`, by `style.setProperty`: the page's policy allows no `style` attribute in markup) times library.css's
    heights (`--band-h`, `--line-h`, `--fold-h`, by width and pointer, the means over tests/helpers/big_library.py's
    songs), each within a quarter of what it lays out to; under a progression's or a colour's filter also `--parts`
    and `--fold-parts`, its lines with a row of parts (`partsRows`, read from `lens-line`, never measured), times
    `--parts-h` and `--fold-parts-h`, so that the page is as long under a filter as it lays out to
    (test_library_long.py: the page's estimate within 8 % of its laid-out height); once laid out, as tall
    as it was; a flow root, so that an
    open card's margins never move it as its containment comes and goes (test_web_page.py's Remove: no shift).
  - Its containment clips what is painted outside it `overflow-clip-margin: 6px` out, room for a focused line's ring
    (base.css's, 2 to 5 px outside the line, as wide as its run: test_library_long.py reads its four sides' pixels).
    One that holds an open card is laid out whole
    (`.cv:has(.line-panel:not([hidden]))`), so that its containment never cuts the card's "⋯" menu or
    its shadow; the dividers' rules follow the runs (a run's first line or group keeps the one over it, but the first
    in its box); find in page finds a line off the screen.
  - What reads a line's layout reads it where the line is laid out: `placePlays` measures a line only while
    `checkVisibility({ contentVisibilityAuto: true })`, or in a run whose own box is on the screen (a list just drawn,
    whose runs on the screen the next frame would lay out anyway: placed before that frame is painted), and the others
    as their run comes near the screen (that run's lines alone, `placeRuns`, not every line again each frame of a
    scroll); reading one inside a skipped run off the screen lays it out for that read (test_library_long.py counts
    none).
  - Every line stays in the DOM: no virtualized list (the redesign's rule).
  - **The first screen first** (the page-transitions spec's D5; library.js `FIRST_SCREEN`, `fill`, drawn.js): on a
    fresh open (navigation type `navigate`, no `song=` in the address, no progression's or colour's filter, whose
    estimates read the lines), every draw before the page shows makes every group and run with what it holds, but
    draws only the first 60 lines shown and the rest of the run the last of them is in; every other line is a
    stand-in, `div.line-later` (empty, `aria-hidden`, focusable by nothing), in a run of stand-ins alone, its
    estimate its height; a folded artist of a short row (in no run) is a run of its own meanwhile (`data-later`, one
    folded artist's estimate). drawn.js shows the page and asks for `caracoleLibrary.fill()` in a task after the
    next frame (at once for a page out of sight); fill draws every line in its stand-in's place, gives the short
    rows back their artists, places the plays and sets `body[data-filled="1"]`. A reload, a Back (`back_forward`)
    or a song in the address draws whole before the page shows, so the browser puts the reader back at their place.
    A page given `window.caracoleHoldFill =
    true` before its scripts waits for `fill()` (test_library_first_screen.py). On a phone the page's height is the
    same before and after fill; with a mouse a short row's folded artist's estimate is a few px more than it lays out
    to (2 % of the 2,000-song list's height, off the screen). Measured with `big_library measure`, 2,000 songs, 390 x
    844, 4x CPU, before and after interleaved, 7 runs each (2026-12-11): `fcp_ms` 1,736 → 884, `drawn_ms` 1,414 →
    767 (medians; spread 1,648–1,916 → 788–1,032 and 1,341–1,564 → 682–898).
- **A page shown again catches up** (the page-transitions spec's D4; library.js `shownAgain`, `poll(again)`,
  `reloadOnce`; requests.js; test_library_restore.py): restored alive from the browser's back/forward cache (`pageshow`
  `persisted`, its timers and its poll frozen while it was away), it asks its requests at once, with the token of now
  (`/jobs.json?page=1`: web/AGENTS.md says what `server.page` means and does not), and the Requests tab asks too if it
  is shown, once a showing whichever of its `pageshow` and `visibilitychange` comes first (`askedShowing`, let go as
  the page is hidden or left); drawn again from the HTTP cache by a Back or Forward (navigation type `back_forward`,
  not restored), it asks the token once. It loads again (`location.reload()`, two frames on, so that the place the
  browser, or the app a frame after a restore, puts back is the one the reload keeps) where the server answers 403
  (another form token: it restarted while the page was away; never "Reload the page" said then, on the list or in the
  Requests tab, whose 403 while the showing's ask is on its way, `catchingUp()`, or a reload is under way hands the
  page to library.js's `reloadOnce`; once that ask is answered or failed, a 403 there is said as on any page) or where
  the token moved, but for a page restored alive that was left while a request it sent itself was still on its way
  (`sentHere`, the jobs it `track`ed, not those of elsewhere busy as it loaded, a redraw or a download of the
  catalogues that after.js found running among them: `found`; `ownLeft`, read at `pagehide`): that
  request moved the token, and this ask catches up with it. An end that the answer brings and no line says (`quiet`) is
  told before the page loads again, so its message goes along (message.js `carry`). Such a page misses a change from elsewhere until a later
  showing once its requests are over, when the token (its own requests moved it too) differs and it loads again; a
  page whose requests were over before it left loads again on a moved token, its own requests' or another's. Nor does
  it load again while it holds unsent text (`unsent()`): a text field of the page (an `input` of a text kind, a
  `textarea`) that the reader typed in (a trusted `input` event) and that still holds text, until its form is
  submitted (unsent again once the server refuses the request form, its text left in it: `refusedUnsent`) (the add box, a songbook's name, the Sync and lyrics forms, a YouTube link pasted in a card, the card's
  fields). A query box (`type=search`: `#q`, whose words are in the address, which a reload keeps, and songbooks.js's
  `#add-q`, in no form, which keeps its query) never counts, nor does the focus alone (a showing comes when nobody is
  mid-word). Nor while a removal its last `pagehide` undid says "Not removed" (`undidLeaving`). Such a page is shown as it is, a 403 then said in its words, and catches up at a later showing. One reload a showing: a flag of
  the page's, and the page loaded again (`reload`) asks nothing, so a server whose token moved at every answer reloads
  it once. An answer, or a reload not yet begun, that comes once the page was left again (`left`, counted at each
  `pagehide`) is let go: the next showing asks for itself. An ask that fails (no answer, a 5xx) is a poll's miss: no
  reload, nothing said. A load, a reload, the file (no `server`) and a page with no `server.page` and no request to
  follow ask nothing; `performance.getEntriesByType` missing asks nothing. `visibilitychange`'s poll goes in a task of
  its own, so a restore (its `visibilitychange` and `pageshow` in one task) asks once. Nothing here touches the
  scroll.
- **A page nobody left catches up when told to** (`caracoleLibrary.check`; test_library_restore.py, test_sync_sheet.py,
  test_web_page_audio.py): it asks its token as a page shown again does, and loads again where it moved, under the same
  rules (`reloadOnce`; a message at the foot goes along). Told by sync.js once a sync is over, as its sheet closes on it
  or as its end is said at the foot, never by the sheet alone; and by the app (`MainActivity.checkLibrary`) as its
  Settings close over the page and after a sync that ran by itself (`unasked`). Not with a dialog open, nor while a
  card's recording plays or a removal counts down (the page's going undoes it), nor, `unasked`, with a card open: such a
  page catches up at a later showing. Until 1.8.0 the
  list stayed as it was: a phone's first sync left "No songs yet".
- **A page its server can't yet vouch for asks once** (`server.check`, true, the phone's alone, never caracole
  serve's: its data read from the file a start before kept, or served while the phone's start goes on; android/AGENTS.md,
  "kept between requests"): a load (not a `back_forward` one, which asks anyway) with a token asks it as a page shown
  again does, once the page is whole (its `load`, a frame, then a task: after the rest of the list is drawn), and loads
  again once if it moved, under the same rules (`reloadOnce`). An ask of it that fails is asked again, with the
  token, in each poll until one answers (`owed`), polls going on for it alone. The page loaded again is vouched for and
  says no `check`. A message showing at the foot as the page reloads by itself (the app's catalogues' note, said as the
  page was drawn) is said again on the page loaded (message.js `carry`, the tab's sessionStorage)
  (test_library_restore.py).
- **The reader's place drawn on a restore's first frame** (the demo's glitches 1 and 2,
  .superpowers/sdd/transitions/reports/demo-glitches.md; library.js `KEPT_SCREENS`, `KEPT_MS`, `PUT_BACK_MS`,
  library.css `#list .cv.kept`; test_library_restore.py). A WebView (133, measured by the app lane on the emulator)
  shows a page its back/forward cache restored with `scrollY` still the reader's place in `pageshow`, then resets it to
  0 before the next frame, and the app's own put-back (`Places`) comes a commit later; the runs at the reader's place,
  skipped by a frame at the top (`content-visibility: auto`), would paint blank for a frame or two once back.
  - Held: at `pagehide` persisted the runs within one screen of the window take class `kept` (`content-visibility:
    visible`), none when the list has no box (another tab shown), and the place is noted (`keptY`); they lose it two
    frames after the first `scroll` that lands within a screen of that place once the page is shown again, or
    `KEPT_MS` (1 s) after its `pageshow`, not if the page was left again meanwhile. A `pagehide` not persisted holds
    none, and nothing runs at a load.
  - Put back: at `pageshow` persisted with `scrollY` above 0, the first `scroll` event or animation frame within
    `PUT_BACK_MS` (300 ms) that finds the page at 0, with no `touchstart`, `wheel`, `keydown` or `pointerdown` since,
    scrolls it back to that place, once, before that frame is painted (that scroll is the one that lets the runs go).
    A later reset is left alone, and so is a page already at its place: the app re-places a restored page only if it
    finds it at the top, so the two never fight. The device half is checked by the app lane's BackForwardCacheTest
    after the merge.
  - Cost: `pagehide`'s marking on big_library's 2,000 songs, and the long list's load numbers (big_library measure,
    2,000 songs, interleaved, 3 rounds of 3 runs, before and after): in the report of Task P5.
- **One way to each thing** (the owner's ask of 2026-12-01, docs/superpowers/specs/2026-12-01-one-way-to-do-each-thing.md:
  never two controls for one thing side by side): while a line's card is open (under it, or in the pane, its chevron
  `aria-expanded`), its `.line-plays` (card.css) and its Pick the match (rows.css) are `visibility: hidden`, their room
  kept (test_library_plays.py `test_an_open_cards_line_hides_…`); the drawer's LaCuerda row (`lacuerdaExtra`) only where the
  drawer has no Use for it (card.js `lacuerdaInDrawer`), and never under a UG `[pin]` (the default row's Default, which
  drops the pin, first); the toolbar's Clear (`#clear-filters`) hidden while
  the filters hide every song and the list's Show all is the way (library.js render); no "‹ Your songs only" (Escape
  keeps the query); "Just requested"'s lines the tray lists (from two requests, `body.with-tray`) out of sight, visually
  hidden so their live regions still speak, their controls out of the tab order meanwhile (library.js `trayTabs`,
  each tabindex kept in `data-tray-tab`), while a line the tray doesn't list (Sending…, refused, unreachable:
  `.untaken`, library.js `sendRequest`) shows under its heading (library.css; test_web_page.py's tray tests);
  a request by name sent, the form closes and its line there takes the focus; while it runs the line draws its steps
  as a bar across its foot (`.step-segs`, steps.css: done green, the one in hand amber, to come grey; the owner's pick
  5B of 2026-12-19), none while the server names no steps, with the step in hand and its place, "Chords · 3 of 6",
  which a song the library hasn't got yet has at its title's right (`.line-step`, library.js `stepTwin`), as its
  "Queued" and Cancel are;
  its sheet made (the view done, its line's tone `ready`), a tick after its title and an orange wash with the
  accent's edge (`.line.made`), and 1.4 s on the line leaves "Just requested" for its artist's songs, by title, in
  the list's band or the sites' results' group (a folded artist's band unfolded), washed until the next search; an
  artist with no band there gets one made for it in their place (`makeBand`: the owner's word of 2026-12-18, a song
  made is always under its artist). In the sites' results the groups are drawn again as of a library that has the
  song (`madeInResults`): "In your songs · N" counts it and the box says the site catalogues alone had nothing, in the
  results of the search its request was sent in (`askedIn`, `sendRequest`) or of a query that finds it, never in
  those of a search made while it was fetched. The
  list and the results are drawn from the songs the page loaded with, so the line is put back under its artist each
  time either is drawn (`rejoin`): always in the whole list and in the search it was made in, under another query of
  your songs where the query finds it, and in no other results of the sites; its controls back in the tab order as it
  leaves "Just requested" (`trayBack`). Asked for again, that line says how the new request goes, where it is, never a
  second line (`spotOf`). Its fade as it lands and its scroll
  into view only where motion is welcome (the owner's pick 3B of
  2026-12-18; steps.css, test_web_page_made.py); a songbook's "Fetch the N missing songs" from two (songbooks.js), its
  `fileLabels` never the Traditional PDF's (songbook_section.py `TRADITIONAL`), so a songbook made keeps its row; no
  Test beside Sync (sync-panel.html, its `#sync-said` the tab's own load failure alone).
- The play buttons', the sections' and the opened card's box's rules are card.css's; where the buttons sit on a line (a
  selector ending `.line-title > .line-plays`, rows.css and library.css) and the laptop's pane (`#card-pane …`,
  library.css) are lane 1's: test_library_assets.py.
- A song of yours closes to a line: its title, then, at the line's end, left of its action and its key (the owner's
  ask of 2026-11-22: "always right aligned. That is, left of the key"; rows.css's margin, library.css's columns,
  under its title where they would wrap beside it, library.js `placePlays`: Bands and folding, above), a button for
  each thing to play from, none first (card.js
  `plays`, from `things`, what the card's tiles are made of too: each a link that opens it at once, its kind's
  `glyph` (one picture, one meaning, the owner's ask of 2026-12-20: a page with a note a chord sheet, a page with ▶ a
  Guitar Pro file, a tab's strings as text writes them a text tab, a game's controller a game tab; the guitar is the
  instrument alone, and the arrow down onto a line a copy brought here alone: Fetch, a download, Export PDF; kinds.js
  copies them, test_viewer_versions.py holds the copies and one glyph a kind), inline SVG made with `createElementNS`, the one address the page names, an icon tile at every pointer (27 px with a mouse, 43.2 px on a touch screen, a tenth under 30 and 48 by the owner's ask of
  2026-11-23, there 38.4 px tall since 2026-12-06 so that two lines' tiles never touch, its target 1.2 px past its sides
  and 3 px past its top and foot there by an `::after`, `--hit` and `--hit-y`; no
  words), the marks of the sites its versions came from at its foot, how many at its corner; the lyrics none), Fetch's download glyph where it has one (rows.js `fetchIcon`, a site's
  song's Fetch too) and its key, at its end, one row on a phone and a laptop (test_library_plays.py). Its title, as
  its blank space, opens it as a card (card.js `caracoleCard`, card.css):
  - no chevron drawn, the owner's choice of 2026-11-22 ("Remove the chevron icons all together, I want to regain that
    space. I'll have it so that clicking in the name of a song or it's blank space yields the same result"): a click
    on any line's own row (rows.js, one listener for the page after `foldMore`, a line as it is now: refill's too; a
    site's song's too) presses its chevron, a button out of sight (rows.css: no column, the keyboard's and a screen
    reader's disclosure, `aria-expanded` and `aria-controls`, the line drawing its focus ring), never a click on a
    link, a button, a field or a summary in it, on what left the line as its own click was handled (Undo), in its open
    card, while Select ticks lines, or at the end of a text being selected; the line keeps the height its chevron gave its row (`--line-row`, 28 px of the text's, 24 from 720 px,
    44 for a thumb: a mark of no width in its key's cell, `.line::after`), so the long list's estimates hold and a line
    stays a thumb's target (test_library_plays.py, test_web_page_search.py's names);
  - made the first time it opens, from the song and its request as they are then (library.js `cardFor`, rows.js
    `resultRow`'s `more` a function): until then its panel, `.line-panel.song-card`, is empty and hidden, the
    chevron's `aria-controls` naming it (test_library_card_place.py);
  - its parts in the phone's order, at every width: `cardHead` (`.card-head` > `.card-head-in` > `h2.card-name`, the
    key at the line's right end, `.card-key`, a rows.js `tapTip` "Bm" in the accent whose words, "Key B minor (from
    the tab)", are its name, its hover's popover and a tap's, and `.card-close`; `aria-hidden` and the key and close
    tabindex -1 in place), then its sections, a heading each (`section`, `section.card-sect` > `p.card-label`, the sheet
    settings' look; the owner's pick of 2026-12-19, mockup B with its Add or fix split by what its rows do; one whose
    parts a request took away shows no heading, card.css): Play (the tiles); what needs you, with no heading (a
    review's picker or its note, the YouTube route's note, a LaCuerda pick, Look in the index); Find or make (a box of
    rows, `rowsOf`, `.card-rows`: Make a sheet, Lyrics under another name, its fields under its row, Look everything up
    again; then the transcription offers); Elsewhere; Your library (on one line: Songbook, which adds it to one; Remove, red); Harmony; Files
    (never info.json); About (`aboutOf`, `dl.about`, a line a fact: its other artists, the PDF's transposition, the
    lyrics' state, the day "22 Oct", its year when not this one, its whole date a tapTip's, rows.js
    `caracoleDay`/`dayLong`, the video its auto sheet's chords came from, `chordsVideo`, and every site's mark, card.js
    `sitesOf`, `.card-sites`, 22 px in its state's look, each a tapTip of its words at a 24 px pitch)
    (test_library_card_place.py); under a progression's or a colour's filter, the band first, right under the head; a
    song with no lyrics has in that row's place "Lyrics not found" muted and Search manually, its summary, which opens
    the fields (`lyricsPanel`, `details.lyrics-missing`, web/lyrics_routes.py's; the owner's pick of 2026-12-04,
    test_web_page_lyrics_search.py);
  - a sheet from the song's recording, a video or an audio file is one row, Make a sheet (library.js `makeSheet`,
    `.make-open`: its line names those offered, "From YouTube or a file"), whose dialog
    (`dialog.audio-sheet.make-sheet`, in the card so each form's line is its song's) holds Use its recording
    (`offersOwn`: one here that its auto chords weren't heard in, in the app the phone's own alone; `/audio` with
    `linked`), the video's field and Make sheet, Choose an audio file (which closes it and opens the "+"'s chooser for
    the song), "or" between them, and what the sheet is made of (`sheetWords`); where this caracole makes no chords, the
    row only keeps a file (`keepRecording`, Add a recording; `/audio` with `keep`); a step of
    history while open (`{ make: 1 }`, search's marker beside it in search mode), closed by ×, Escape, Back and a form
    sent (`postInPlace`'s `before`, so the line takes the focus) (test_web_page_youtube.py, test_web_page_audio.py);
    for any song not ignored (the owner's choice of 2026-12-04), a song with a human sheet (`hasSheet`, by its `files`)
    getting its auto chords beside it in words of their own: the row Make auto chords, its line "Beside its sheet, from
    YouTube or a file" (or the one offered), the dialog "Auto chords for <title>", its button Make auto
    chords, the buttons' names "Make auto chords of …"; after the song's own tiles, as every song's row;
  - the video its chords came from, under About by its title alone (the YouTube route's note says its words only
    where there is no auto sheet from it yet); a finger held on it copies it, as every link (viewer/hold.js, the first of `library_page.SCRIPTS`; viewer/AGENTS.md,
    "A link held"), said by message.js; the auto chords' row of an audio file copies the file's name
    (`data-copy`, card.js `autoRows`);
  - in place, its head takes no room and sticks under the search bar (`--bar-h` on `:root`, the bar's border box,
    which a ResizeObserver writes; the panel a flex column, so it sticks the whole card): shown (`head-away` on the
    card) only while the card is on the screen and the whole of its line (its title's row, a request's `.progress`
    and `.steps`) is under the bar, so it never lies over a part of the line: one IntersectionObserver over each card
    open in place and the mark at its top, `.card-top` (out of the flow, at the top of its content), whose screen
    begins under the bar (library.js `watchAway`, `cardToggled`: no layout read); its margins (library.css) leave
    the card laid out as with no head, its own place over the card's top, and let it go with the card's end; a card
    closed in place, however, scrolls its line back into view under the bar (`scrollIntoView` `nearest`,
    `scroll-margin-top` `calc(var(--bar-h) + 8px)`, `smooth()`: at once with reduced motion), and the head's close
    gives the chevron the focus (test_library_card_place.py);
  - a crossing with card.css: lane 1's head rule (library.css) reads card.css's gap between a song card's parts and
    its bottom padding as `var(--card-gap, 14px)` and `var(--card-pad-end, 14px)`, which card.css defines once, on
    `.line-panel.song-card` (the card wherever it is: its gap and padding), and its rules use. For
    Task 1d.6: `.line-panel > .card-head` (sticky, height 0) and `.card-head-in` (absolute, hidden until
    `.head-away`) aren't scoped to in place, only the head's margins are (`.line > .line-panel.song-card >
    .card-head`): the pane undoes both (`#card-pane .card-head`, `.card-head-in`: static, shown);
  - from 1200 px in the pane, `#card-pane` (library.js `selectLine`, through rows.js foldMore's `onToggle`,
    `cardToggled`): opening a line's card moves it there, the line `.selected` and `aria-current="true"` (filled with
    `color-mix(in srgb, var(--accent) 8%, var(--surface))`, never the play buttons' `--raised`, the accent along its
    edge; among a search's results, over rows.css's `#results .line.have`, at 7 points over base.css's `--have-tint`
    (16 %, dark 22 %), so it reads as the one open; no opened card's box: card.css's box, an opened
    line's, keys on `:not(.selected)`), the card's head its
    heading (out of `aria-hidden`, its close tabbable, the pane `aria-labelledby` its name), the focus on its
    `.card-name` when the chevron's click came from a key (`isTrusted`, `detail` 0); closing it, another line's opening,
    or its line no longer shown after `render` and `drawGroups` (`keepSelected`) puts it back right after the
    line's chevron, closed (`unselect`); `paneWide` (`matchMedia("(min-width: 1200px)")`) crossing down puts it back
    open (watched in place), crossing up takes the card opened last of those in place (`awayCards`' order) and closes
    the others quietly (`shut`; `toWide`, put off while another tab shows, until `caracole:tab` shows the Library);
    either way the focus on a node of the card moved is given back to it, else to the chevron (`focusAgain`); Escape
    in the pane that the card's parts left gives the focus to the line's chevron;
    a refilled selected line's new card takes its place (`placeAgain`; none, a song removed: the pane empty and as
    tall as it was); the selected line's steps listed under the head (`showSteps`, a copy of its `.steps >
    .step-list`; steps.css leaves a `.selected` line its frozen bar); a card, opened or closed, adds no history entry
    (test_library_card_place.py, test_web_page_steps.py); Select puts the pane away (songbooks.css);
  - wherever a line's card is: `cardOf(item)` (by its chevron's `aria-controls`), `itemOf(node)` (`closest("article")`,
    else `selected` for a node in the pane), `partsOf(item)` (the line, and its card when it is outside it) and
    `inItem(item, selector)`, which the forms posted in place, a removal's held buttons and focus, `paint`, the picker
    and Recently opened go through;
  - the pane's own rules, library.css's `#card-pane …` (its card's padding and gap, its head, the steps), the one way lane 1 names a card's part; what is inside the tiles is laid out by the card's
    width, never the window's (tiles.css: `.tiles` a container, `container: tiles / inline-size`, its `@container
    tiles` rules: a version's four columns from a card 560 px wide, stacked below), so the card reads the same in the
    pane's 400–480 px as under its line (test_library_card.py);
  - a tile for each thing to play from, every one alike, one row at every width (its body, its sources' marks, its
    chevron: on a touch screen 56–64 px tall from a 360 px phone, a long name wrapping at 320; 48 at most with a
    mouse; on a touch screen under 400 px no open arrow, a download's glyph kept, a mouse keeping it at any width, the
    pane's at 1200 px too; the sheet's version its rating and number alone, "★ 4.9 · Ver 3", its votes the drawer's
    (`starsOf`); its rating, `.tile-rated`, whole or not at all, and the part that goes where the line doesn't fit,
    never `.tile-ver`), its chevron opening its drawer under it, touching it (its downloads, then a part a source of its versions),
    which reads the page's data alone, never a request; the Guitar tab's and Game music tab's (and each of the
    drawer's game music tabs) open `guitar?file=<its path>` where `o.guitar` (served with alphaTab; card.js `player`,
    from the file's own href: the cards' data unchanged), else the text, which stays a download in the drawer;
  - its UG versions not kept are counted (`versions.rest`, `sheet_versions.may_keep`), and Fetch them keeps them,
    `caracole versions --keep-more`, within a lookup's budget (test_library_card.py);
  - a site's song opened is such a card too (the owner's pick of 2026-12-19,
    docs/superpowers/specs/2026-12-19-fetch-card-design.md): its line is its head, with the line's own Fetch (never a
    second one, as `askFrom` takes it away once pressed), then card.js `siteTiles` of rows.js `indexLine`'s `kinds`; a
    closed line shows its artist, its name and a glyph a kind, its counts and marks visually hidden;
  - a drawer has no ✕: the chevron that opened it, or Escape, closes it;
  - a tile's drawer is one list since the owner's card pass of 2026-12-01 (`ol.vrows`, card.js `versionRow`, built by
    `ugRows`, `lacuerdaRows`, `autoRows` and `fileRows`): each row its site's mark, its name, its note (`rowStars`
    "★ 4.85 · 12.6k", `rowShare` "87% lyrics"), the row a link (`a.ver::after` covers it), one action, Use or the ✓
    of the one in use (`inUse`), the default row's action at its right end in the same room (the owner's ask of
    2026-12-01): "✓ Default" (`inUse(said)`), or, under a `[pin]`, caracole's `pick` row's Default button
    (`asDefault(acts.clear("Default"))`, `/versions/clear`); a pin on the pick, or with it not kept, unpins from its ✓
    ("✓ Default", "✓ Unpin"); LaCuerda's rows no Use under a pin; "+N on UG" (`.drawer-rest`) with
    Fetch them; a file a row with its own ⬇; the downloads last, ⬇ chips with no lead;
  - the auto chords row (`autoRows`): no Use (no command makes an auto sheet the one in use); named by the recording it
    was heard in, with its length and mark, where that is still the song's (the card's `recording.heard`), else "Auto
    chords";
  - the song's recording is a tile of its own (docs/superpowers/specs/2026-12-27-play-the-recording-design.md), right
    after the sheet, from the card's `recording` (library_page.py `_recording`, the phone's Cards.kt: `kind`, `name`,
    `seconds`, `video`, `here`, `type`, `src`, `heard`), on the served page alone (`acts.play`): its body a button that
    plays and pauses (library.js `playRecording`: one `<audio>` for the page, `src` asked for at the first press, the
    served policy's `media-src 'self'`; it tells the tiles in the page of each play and stop (`recording`, an event), and
    a card made again finds it playing and says so), not made to play where the file
    isn't `here` or no browser plays its `type`, its line saying which; never folded away as a tile of versions is; its
    drawer the video and Remove (`acts.unrecord`, `/audio/remove`), none of a bought one (test_web_audio_play.py,
    test_web_page_audio.py). In the app one of the computer's (`on`, its name) plays too, "on Desk" until its first
    play has brought it (`here` from then on), and Remove lets go of the phone's copy, a bought one's too;
