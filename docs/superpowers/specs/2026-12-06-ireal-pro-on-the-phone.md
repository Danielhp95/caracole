# iReal Pro's forum on the phone

The owner, 2026-12-06, told that the phone has no iReal Pro, so that a jazz standard only its forum charts ends "Not
on the sites" there with no word of it: **"Fix the ireal pro on phones"**.

Read as: the phone does for iReal Pro's forum what the computer does at a lookup, and what the phone does for every
other site. Today the phone has the tables (the schema), the provider (`ireal` in its config), the forum's
robots.txt rules, the `[ireal]` pick in its overrides and the words of a chart on a card; it has no index of the
forum, shows no row of it in a search, and its lookup has no stage for it (the investigation's place 19,
`.superpowers/sdd/investigations/dadi-freyr.md`).

What iReal Pro's forum is, what it answered, and every rule caracole keeps there: src/caracole/ireal.py's docstring,
ireal_fetch.py's, ireal_index.py's, and the root AGENTS.md ("iReal Pro's forum, the owner's choice"; Errors are
never misses; A search asks no site).

## What the phone gets

1. **The forum's index, from the computer.** iReal Pro's tables (`ireal_index`, the threads its sitemaps name;
   `ireal_threads` and `ireal_charts`, the thread pages caracole read and their charts' titles and composers) cross
   as every site's index does: at a sync's index stage, and in the catalogues the computer publishes
   (`index_transfer.SITES`, with the kv records that say how its rows are keyed). A thread page a phone's lookup
   read goes back to the computer at the next sync as other sites' pages do (`index_transfer.PAGES`).
   The phone never reads the forum's sitemaps or its playlists by itself: those passes are the computer's, as every
   site's listing passes are (the phone has no nightly run).
2. **Its rows in the phone's search.** `search.search_ireal` (a chart read, by title or composer) and
   `search.search_ireal_threads` (a thread known by its name alone), in the phone's `/api/search` answer as in the
   computer's, with no request (A search asks no site). The page already draws them and their Fetch.
3. **A chart as a song's sheet, at a lookup.** As the computer's `caracole get` does it (get.py's sheet stage and
   its `_ireal`; ireal_fetch.py's lookup): for a song the sheet sites left with none, the candidates
   (`ireal_fetch.CANDIDATES`, 3 thread pages at most, those already read first, from the cache), the chart that is
   the song's by the owner's rulings of 2026-11-18 (its title and a composer who is one of the song's artists, or the
   Jazz 1460 Standards' by its title alone), the best kept as the sheet (`sheet.txt`, `sheet.json`, the chart in
   Ultimate Guitar's markup, which the phone's sheet page already draws), each chart of the song a version; and a
   picked row's Fetch (`[ireal]`: that thread's page alone, the post's own address when its page isn't the first,
   each hop a request).
   Each page read goes into the phone's index (`ireal_index.read_thread`), as on the computer.

## Rules

- **Politeness, the phone's own** (Two caracoles, each its own politeness): provider `ireal` at the lookup pace
  alone, within `lookup_requests` and `lookup_per_hour`, its own cooldown, events and kv; robots.txt honoured (its
  closed paths are in the corpus's robots data already); one request at a time; a 403, a 429 or a challenge a
  block; switchable, as the computer's settings say. Nothing by itself: a thread is read at a lookup, never in a
  pass. Never its search, its members' pages, its attachments or a login.
- **Errors are never misses, and nothing asked is no miss**: a page that won't parse, a chart that won't read (when
  every chart that would be the song's won't) is an error and the song waits; a song with no candidate (the phone
  holds no index of the forum, or none names the song) asks nothing, marks nothing (`ireal:checked:` unset) and
  says so. tests/test_corpus_witness.py holds the records to it.
- **To the byte**: the chart's reader (`ireal.unscramble`, `Tune`, `chart`, `chord_name`, the names), the thread
  page's parser, the candidates, `best`, the stores, the search's rows and the lookup's words are Python's, stated as
  corpus records and replayed by the phone. tests/conformance/unported.toml's iReal Pro entries (computer-only
  today) go as each function is ported: tests/test_corpus_coverage.py then holds every line of them to a record.
  tests/test_conformance_search_fetch.py's two iReal Pro records stop being computer-only.
- **The phone's automatic YouTube pass** takes audio only for a song with no sheet at all whose sites were asked:
  iReal Pro's forum is one of those sites now, asked before it.
- **Old and new together**: a phone on this version with a computer on an older one gets no iReal Pro index and no
  error; a phone on 1.0.1 must still sync with a computer on this version, and still download and merge the
  catalogues the computer publishes once they hold iReal Pro's tables. Whoever builds the index's crossing reads
  what 1.0.1's merge does with a table it doesn't know (the code at b69e987ec) before changing what a file holds,
  and finds a way that breaks no older phone. No `SCHEMA_VERSION` or `KEY_VERSION` bump unless nothing else does.
- No JDK or ICU text API in `:core`, `:server`, `:viewer` (each module's `ForbiddenApiTest`); the thread page's
  parser uses what the other sites' ports use.

## Three lanes

- **A, the chart's reader** (no behaviour on the phone yet): ireal.py's pure parts ported, with a corpus area of
  their answers (every fixture thread page parsed, every tune read, the decoder's edge cases, the names).
- **B, the index and the search**: the crossing (sync, catalogues, a lookup's pages back), old and new together, the
  search's rows on the phone, the Sites tab's line for it.
- **C, the lookup**, after A and B: the stage, the pick, the stores, the words, the automatic pass's order, whole
  lookups as records (the scenarios', the search-fetch area's), a device case if the fake sites serve one cheaply,
  the docs (root AGENTS.md's iReal Pro section with the owner's words and date, android/AGENTS.md, docs/phone.md,
  the F-Droid listing's description if it lists the sites).

## Not built

- The forum's sitemaps and playlists read by the phone (the computer's; a phone with no computer has the published
  catalogues).
- The app's playback, its backing tracks, or opening a chart in the iReal Pro app.
