# Nothing asked is no miss, at every site; and three checks so the class cannot come back unseen

The owner, 2026-12-05, of the fetch that failed on the phone with no request sent to Ultimate Guitar: "Check if this
issue is affecting other parts of the code and harden not only them, but our exposure to them in the future."

Built on the investigation, `.superpowers/sdd/investigations/dadi-freyr.md` in the main checkout (its sections "The
same fault elsewhere" and "Hardening", whose numbering of places and of checks this spec uses), and on the first
spec, `2026-12-05-ug-songs-found-and-not-fetched.md`, which fixed Ultimate Guitar's part (places 1 to 6 and 8) and
must be merged before this is begun.

The class, in the investigation's words: a route has no address to ask a site at, because the address sits in a
table or a record that route doesn't read, so it asks nothing and then ends with the marks and the words of a site
that answered "none". Three faces: (a) a search row offers what its Fetch cannot reach; (b) a check or a miss is
marked, and said, with no answer behind it; (c) the computer gained a source and the phone's port never followed,
because no corpus record runs it.

Two lanes, which share no source file: **A**, the rule at the other sites and its check (face b); **B**, the two
checks that hold the phone to the computer and a search row to its Fetch (faces c and a).

## The rule (root AGENTS.md, Errors are never misses, one more item)

**Nothing asked is no miss.** A stage that sent a site no request and read no answer of it records no check and no
miss for it, and says that the site wasn't asked and why.

What counts as the site's answer:

- an answer read in this pass, from the network or from caracole's cache of that site;
- the site's own listing held in a local index (its sitemap, its listing of an artist): the words then say what the
  site lists, never that it was asked now;
- the site's robots.txt closing the address: the words say the site closes it.

## Lane A: the other sites

Each place is proven by a failing test before it is changed (the investigator read most of these, and ran few).

- **13, AZLyrics, an artist's name with no ASCII letter or digit** (`azlyrics.artist_url` gives no address): today
  no request, kv `azlyrics:checked:<song>` set, and it counts as AZLyrics's miss. After: no mark; AZLyrics is not
  among the sites asked for that song, and its stage says it wasn't asked and why. The song's lyrics are `missing`
  once every site that could be asked answered a miss (LRCLIB's and Megalobiz's), as the invariant says of the
  sites asked. Nothing asks about it again at a cost: no request is ever sent for it.
- **14, a LaCuerda pick whose index row says it has no chords version**: today no request, `lacuerda_checked_at`
  set, and for 30 days "your LaCuerda pick waits: asked this month already". After: no mark (nothing was asked; the
  index is looked at again at no cost, and the pick is fetched the night its row has chords), and the words say what
  LaCuerda lists for the pick.
- **17's corner, harptabs.com and gametabs.net, a song whose every candidate robots.txt closes**: the mark stays
  (the site's own file is its answer), and the words say the site closes those pages. A test pins it. The first
  spec's builder ruled the same for a UG tab robots.txt closes.
- **22, YouTube** (the nightly pass, the phone's automatic pass), which the investigation did not check: sweep both
  for a miss or a "no video" recorded with no yt-dlp run behind it (the route off, a metered network, the day's runs
  spent, a cooldown), each shown by a test. Fix what is found by the rule; nothing of YouTube's terms in the root
  AGENTS.md changes (no run added, no budget, no pause).
- **9, the directory's choice among namesakes**: pin with a test what a lookup does and says when the page the
  directory chose doesn't list the song, typed by name. Change nothing there; report what it does.
- **7** (a song Ultimate Guitar's sitemap index doesn't list, its artist unknown) stays: the index is UG's own
  listing and "Not in UG's catalogue under this name" says so.
- **19** (the phone has no iReal Pro) is left, and said to the owner as open.

**Check 2, a check needs a witness** (tests/test_corpus_witness.py; Python alone, the phone replays the same records
to the byte). Over every scenario record of the corpus's lookup area: for each mark the record's pass wrote
(`songs.ug_checked_at`, `songs.lacuerda_checked_at`, a `lyrics_status` gone `missing`, kv
`ug:artist_page_checked:`, `gtptabs:checked:`, `harptabs:checked:`, `gametabs:checked:`, `ireal:checked:`,
`megalobiz:checked:`, `azlyrics:checked:`), the record shows a request to that site, an answer of it read from the
cache in that pass, or one of the two other answers above, named by the record's case in a short list of exceptions
with its reason. The marks are one table in the test: a new site adds a line, and a mark the table doesn't know
fails the test. The investigator's rough form is `dadi-freyr-scripts/witness.py`; the real one counts an answer the
pass read from the cache, not the cache's seed, and lays a `missing` at the door of the site that answered last.

In code, where it is cheap: the function that writes a mark takes the answer that proves it, so a branch with no
answer cannot call it (as the first spec's `_taught_none` does for UG).

## Lane B: the phone is held to every line it ports; a search row to its Fetch

**Check 1, the corpus runs what the phone ports** (tests/test_corpus_coverage.py, tests/conformance/unported.toml).
It runs the lookup-side corpus generators (the investigation lists the 17; in check mode, in one child process,
under `sys.monitoring`: `dadi-freyr-scripts/corpus_lines.py`, 13 s as measured) and fails when a function of the
modules the phone ports has a line no record runs, unless unported.toml names it:

- a whole function the phone has no port of (the nightly pass, the handoffs, the CLI), with its reason;
- or a ported function with lines no record can reach, with how many and why: a number that may only go down, so a
  new branch in a ported function fails the test the day it is written, as a74ddbb8c's would have.

The modules: every one the phone's lookup ports, and every module those call (the gap that hid this bug was one
call down): ug/fetch.py, ug/directory.py, ug/link.py, ug/lookup.py, ug/artist.py, ug/artist_tabs.py, ug/page.py,
get.py, match.py, lyrics.py, lyrics_search.py, lyrics_pick.py, megalobiz_fetch.py, azlyrics_fetch.py,
lacuerda_fetch.py, lacuerda_search.py, gtptabs_fetch.py, harptabs_fetch.py, gametabs_fetch.py, web/outcome.py,
web/status.py, and what the builder finds the Kotlin side ports beside them (android/AGENTS.md names each port).

**The first fill is the sweep the owner asked for.** For every line of a function the phone ports that no record
runs today (the investigation's table names the first: `process_song`'s ukulele sheet with no pin,
`_artist_page_versions`' page learned from another tab and its page gone, `get.find_song`'s UG pick, ug/link.py's
`read` and `said`, gametabs.net's `_Index.candidates`), add the record that runs it. The phone then replays it: a
record the phone fails is a drift found. Fix the Kotlin with it, in the same commit as its record (the drift
protocol), and list each drift found in the report, with what a person would have seen. Only a line no record can
reach is listed instead.

**Check 3, what a search row offers, its Fetch asks for** (tests/test_conformance_search_fetch.py; the phone's
replay beside `LookupScenariosReplay`). Whole lookups that start from a search's answer: the world, the
`/api/search` answer, the fields the page posts for that row's Fetch (one Python helper that mirrors rows.js's
`pick`, pinned to it by one browser test of the page), the lookup, and one property for all: the lookup asked the
row's site at the row's address or its artist's page and kept what the row counted (a sheet for "chords n", a tab
for "tabs n"), or its words say what is missing.

- An origin a record: a slugged index tab; bare ids with the directory's row; bare ids with the listed tabs alone; a
  text tab alone; ukulele chords alone; an artist read from a pasted link; LaCuerda's index and its search rows;
  harptabs.com's index and its artist pages' tabs; gametabs.net's index and its game pages; gtptabs.com (whose
  Fetch carries names alone: place 16, unchecked until now); iReal Pro on the computer.
- A guard lists the tables search.py reads and fails for one with no record, so a new origin of rows cannot come
  without its lookup.
- A row whose Fetch falls short is a bug found: fix it on both sides, or, where the fix is the owner's to choose,
  make the row say what its Fetch can't reach and report it.

**The corpus's budget**: raise an area's only by what these records need, and say by how much and for which.

## Root AGENTS.md, three short additions

- Errors are never misses: the rule above, with its three kinds of answer and tests/test_corpus_witness.py.
- The phone agrees with the computer to the byte: "A function the phone ports has every line run by a corpus
  record, or is named in tests/conformance/unported.toml with its reason (tests/test_corpus_coverage.py)."
- The pages' rules: "A search row's Fetch carries what the lookup needs to reach what the row shows; a row whose
  tabs the lookup can't reach says so (tests/test_conformance_search_fetch.py)."

## Not built here

- Check 4 (a phone on the public catalogues alone, in the e2e: minutes a run): proposed to the owner once 1 to 3
  are in, as the check that they were enough.
- A word on the phone that iReal Pro's forum is asked by the computer alone (19).
