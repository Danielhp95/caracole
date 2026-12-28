# AGENTS.md: commands/

One module per area, and `caracole search`.

## `commands/`

- One module per area, each with `register(app)`, which `cli.build_app` finds by itself (A4: add a module, never edit
  cli.py).
- `_common.py` holds what they share (config, the database, the lock, clients at either pace, pages, `fail`, `warn`,
  `song_named`): use it rather than another copy.
- A command's logic lives in a module outside commands/, imported inside the command's function (Heavy imports,
  below):
  - get.py is `caracole get`, one song looked up now:
    - the run's steps for that song alone, sheet first, at the lookup pace;
    - then its `songbooks` stage: the songbooks of songbooks.toml that list the song, `songbook.songbooks_listing`,
      made again by `render_songbooks(only=…)`, then `write_pages` again once one was, as `caracole songbook render`
      writes the pages after;
    - `--progress`, a JSON line per event, for caracole serve.
  - versions_cmd.py is `caracole versions`: a song's UG chords versions listed from sheet_versions.py with no request.
    - `--keep`: one tab page at the lookup pace, `ug.fetch.keep_version`, noted as yours in
      `sheet_versions.kept_by_you`.
    - `--keep-more`: the versions `sheet_versions.may_keep` gives, kept so in rank order through one client until the
      lookup's budget or the hour's is spent, those it can't keep noted (`note_unkeepable`) and never read again.
    - `--choose`: get's `--tab`.
    - `--clear`: `overrides.remove_pin` then get.
  - harmonica_cmd.py is `caracole harmonica`: how each of a song's harmonica tabs is read and the readings weighed,
    with no lock.
    - `--as` and `--symbol`, `--clear`: `overrides.add_harmonica`, then the song rendered again, under the lock,
      waiting as a lookup does.
  - lacuerda_search.py is `caracole lacuerda --search`: LaCuerda's own search, one query, one request at the lookup
    pace.
  - ug/link.py is `caracole ug --link` (commands/ug.py): a UG page pasted, read at the lookup pace; ug/directory.py
    is `caracole ug --directory`: UG's artist directory, bulk work at the pace the owner chose for it.
  - youtube_sheet.py is `caracole youtube --sheet`: a song's auto sheet from a YouTube video now, at the bulk pace: a
    command, never a lookup.
  - audio_sheet.py is `caracole audio` (commands/audio.py): a song's auto sheet from an audio file the owner gives it,
    or from the recording it has (`--linked`), now; asked for now, never a lookup. `--only-keep` keeps the file as the
    song's recording and makes no sheet; `--remove` lets go of the recording (`_remove`: a file given, or a video's
    sound as `youtube --none` does, `youtube_fetch.decline`; never a purchase). Neither needs a model.
  - transcribe_job.py is `caracole transcribe` (commands/transcribe.py): a song's lyrics transcribed from its YouTube
    audio, its sheet made again; asked for now, never a lookup, and asking no site.
  - review.py, search.py, removal.py and songbook.py are `caracole review`, `search`, `remove` and `songbook`.

### search.py

- search.py reads the local indexes alone, never a site:
  - UG's sitemap index and the artist pages caracole read (ug/artist_tabs.py);
  - gtptabs.com's, LaCuerda's, harptabs.com's (its sitemap's and the artist pages read,
    harptabs_index.py) and gametabs.net's tables (its sitemaps' and the game pages read, gametabs_index.py);
  - iReal Pro's forum's charts of the thread pages read (`search_ireal`, ireal_index.py), a chart's title by one
    composer a hit, the composer its artist; and the threads its sitemaps name that caracole never read, by their
    names alone (`search_ireal_threads`, `ThreadHit`, the owner's rulings of 2026-11-18), a possible match:
    - a slug that begins with the query's key first, then, for a query of two words or more, one it ends (a
      composer's threads), then one that holds every word of it, each the oldest first, `THREAD_ROWS` (8) at most;
      a query of no word of three letters or more (an article aside: "1", "i", "so", "the") none, and one with a
      shorter word only those it begins;
    - a name once (by its slug's key), never a thread read (its charts stand for it), nor one a chart hit is again
      (`_charted`: its slug begins with the chart's title and the words after it hold its composer's: the Jazz 1460's
      standards; a composer spelled otherwise stays);
    - its by-line, after the query's words that begin it, the longest run of its last words that is an artist caracole
      knows (`_KnownArtists`: a composer of the charts read, by his words, even of one word; of two words or more,
      Ultimate Guitar's `ug_artists` or your library's), the words before it the title, less a last "by"
      ("misty-roses-tim-hardin" is Misty Roses by Tim Hardin); for a query that ends it, the query; none known, or the
      query in the middle, its words a title alone;
  - the tombstones of removed songs (`search_removed`: never `lead` or `best`, shown with the `caracole add` line that
    brings one back, and in `/api/search`'s `removed`, which the library page shows with Add again);
  - UG's artist directory (`directory_artists`, ug/directory.py's table): an artist the query names whole whose page
    caracole hasn't read and whom the index has no row of (`DirectoryHit`), `/api/search`'s `ug_directory` (with the
    requests reading their page takes at most and ug/link.py's state of it), a group on the library page whose tail,
    as "+ N more" is (library.js `tailOf`, `ugOffer`, never the heading), offers Read
    their page on UG, pressed by hand alone (rows.js `readArtistPage`'s `ugPage`: `POST /ug/link`);
  - the words of the UG index's artists' names (`ug_artists_fts` and its vocabulary `ug_artist_words`, schema 8, kept
    by triggers on `ug_index` and, schema 16, `ug_directory`, a key going with its last row):
    - an artist by a word of their name, `ArtistHit.part`, bounded by `WORD_LETTERS` and `WORD_ARTISTS` (LaCuerda's
      by `lacuerda_index.WORD_ARTISTS`), placed before a small namesake by `_with_parts`, leading by `_part_leads`
      and, against LaCuerda's, `lacuerda_leads`;
    - and `suggest_artists`, the artists spelled close to a query nothing matches well, UG's, LaCuerda's and
      harptabs.com's ranked together;
  - the words of every row of `ug_index` (`ug_index_fts`, schema 12, its content `ug_index`'s own, kept by triggers on
    `ug_index`) and of every key (`ug_key_words`, kept by a trigger on `ug_keys`, which only grows; read once a
    process, then only the words added since, `_Vocabulary`):
    - `suggest_titles`, the songs whose titles are spelled close to such a query, an artist's words beside them
      maybe, UG's, LaCuerda's and harptabs.com's, a song on several once, under its artist (`Suggestion.title`,
      `.hits`);
    - `suggestions` ranks both kinds together (a tab as `TAB_SONGS` of an artist's songs, `_cut`), `/api/search`'s
      `suggest` (a song's `title`, its row on each site, `song`, your song's row, `library`), the pages' "Did you
      mean".
- `gtptabs_songs` counts an artist's songs on gtptabs.com (an artist row's `gtptabs` in `/api/search`, the "Guitar
  Pro 12" of their header).
- `--progression` reads progressions.py's records alone, your songs only (`songs_with`).
- `--colour ID` too (`songs_with_colour`): any id of `colours.COLOURS` or the ♭VII's two sub-labels (`colour_ids`,
  from `colours.SUB_LABELS`, whose heading a sub-label's search names: "Your songs with ♭VII, borrowed"), an unknown
  one a usage error listing them; for an id that is no chip it says first why (`progressions.colours_not_chips`:
  `colours.SHARES`' struck reason, too rare or too common on your songs with its count for one the dry run counted,
  else "not checked on your songs").
- Its prefilter reads ug/key_search.py (`rows_like`: the keys' trigram index), which must find exactly what a `LIKE`
  scan of `ug_index` finds
  (`test_search.py::test_the_prefilter_finds_through_the_key_index_what_a_scan_of_every_row_finds`):
  - except that a pattern in more than `KEYS_PER_PATTERN` keys (a common word) brings in its shortest keys and those
    every pattern is in (`::test_a_common_word_brings_in_its_shortest_keys_and_those_every_word_is_in`).
