# AGENTS.md: caracole's Python modules

The run's steps module by module, each step's report and the log, and the modules the steps and the commands share. The root AGENTS.md has the step table, the rules for the pages, the Development notes and the Invariants.

### ug-directory

UG's artist directory (docs/superpowers/specs/2026-11-17-ug-artist-directory-design.md, its owner's decisions above the
rest): every artist UG's letter listings name, then every bare artist's page, so that a search finds an artist UG's
sitemaps list by bare ids alone, and the fetch their page.

- ug/bands.py: a listing page read (`/bands/<letter>.htm`, `<letter><N>.htm`, `LETTERS`: `0-9` and a–z):
  `parse_listing`, each artist's id, name, slug ("" for a bare `/artist/{id}`), page, tabs and last update;
  `ListingParseError` for another listing or page than the one asked, no data, or a page cut short (fewer than 50
  before the last).
- ug/directory.py: `ug_directory` (schema 16), the pass and what it holds.
  - `directory_pass`: the listings due, each letter's first `FIRST_PAGES` first, then the letters one by one, a page
    a savepoint (`store_page`: its artists upserted, `seen_at` moved on, the letter's round in kv
    `ug:directory:letters`), a letter read again `REFRESH` (30 days) after its last whole read; then the bare
    artists' pages due (`due_bare`: never read, or their row's `tabs` or `updated_at` moved since and 30 days past),
    most tabs first, each read by ug/fetch.py's `read_artist_page` with a client that sends nothing (`_Planned`),
    whose misses the workers fetch, then the read again: no rule of the fetch's written twice.
  - A listing never removes an artist; an artist's own page's 404 does (`_gone`). A page cut short, unparseable or a
    404 for the first page is an error, the round going on from it the next time; a 404 for a later page ends the
    round there (`_end_round`: the listing lost pages since the round began).
  - `artist_page_for`: the page the directory names for an artist's keys (ug/fetch.py's `_known_artist_page` and
    `artist_is_known`, after `[artist_url]`, the learned kv and the page the artist's listed tabs name,
    `artist_tabs.artist_page`): the first key that names any, a whole name before a part, the part that is more of
    the name, the most tabs, the most popular; a key named only as a row's whole form, with no limit that rows
    holding it inside a longer word could fill. Its answers are data (vectors/lookup/ug_sheet_stages.jsonl), the
    phone's `UgDirectory.artistPageFor`.
  - `index_state` (`DirectoryState`: letters, artists, bare, read, `complete`), `letter_of`, `ensure_current_keys`
    (kv `ug:directory:keys`).
  - Its keys join `ug_artists` (the artist vocabulary) by triggers that state no conflict clause; a key goes with the
    last row of `ug_index` and `ug_directory` that has it.
- Its client is `_common.directory_client` (`make_parallel_client`: http.py's `ParallelClient`, `[ug_directory]`'s
  concurrency, delay and budget), its step `ug-directory` (pipeline.py, after the index, before match; skipped while
  the index is empty), its command `caracole ug --directory [--budget N]` (commands/ug.py, a `builds_index` word).

### lyrics

- lyrics.py: LRCLIB.
  - `Lyrics.provider` and `.url`: who answered and the page to link back to.
  - `fits` and `another_version`: the matching rules another site's picker keeps.
    An artist fits by its key's ratio (85), by a whole name (`_artist_names`: the keys and `name_forms` of the
    name and of each artist it lists, features or names before its band, "Prince and the Revolution", a leading
    Spanish article dropped), or by a key of two words or more running inside the other's (`_words_inside`), never by
    one name inside another letter by letter, nor a one-word name inside a longer one ("Heart and Soul Orchestra").
  - kv `lyrics:failed:`: the songs LRCLIB failed on.
  - `[lyrics]` (`Overrides.lyrics`, each pass's `picks=`, AZLyrics' `lyrics=`), the three sites alike: `asked_as`, the
    name asked under (its `as`, cleaned: NFC, control characters out, `ASKED_MOST` characters, with no album; one that
    cleans to nothing no name); `picked_record` and `picked_due`, a record picked final: only its site asks, for it
    alone (`fetch_lrclib_record`, `/api/get/{id}`; Megalobiz's `fetch_record`; AZLyrics' page), while the song is
    pending, or missing for 30 days; that record gone its lyrics missing, logged ("the record you picked is gone"),
    and asked past the cache from then on (Megalobiz's and AZLyrics' kv `checked:`, which an error leaves; LRCLIB's
    `lyrics_at`, an error leaving the song missing). A record wins over an `[azlyrics]` page, which wins over `as`.
    An entry on a song already missing waits for its 30 days. Without it, every request is what it was.
  - Every caller hands the passes `overrides.lyrics` (pipeline.py's three steps, commands/lyrics.py, get.py,
    youtube_sheet.py; the phone's three lookup stages `ctx.overrides.lyrics`), a lookup the table read again after a
    turn. A lookup's and a YouTube sheet's lyrics stage with a record picked on Megalobiz or AZLyrics asks that site
    alone (the frame's short cut, LookupRun.kt `lyrics` alike), and get.py's put-back to pending (Megalobiz skipped
    for its cooldown) never touches a song with a record: no other site concerns it. Their words: `said_under`, the
    name said once, first, when a site was asked under `as` ("under “A - T”: LRCLIB has none; …"; the frame's,
    LookupRun.kt by `StageContext.askedUnderName`; `PAGE_NAMED` after AZLyrics' words for an `[azlyrics]` page while a
    name holds), `picked_said` ("the record you picked: lrclib 9", "… is gone: …", "… isn't asked now: …", an LRCLIB
    record within its 30 days too). A song with a record and no lyrics is never heard (transcript.py
    `picked_without_lyrics`).
  - After a hand-over in a pass's client's pauses (a pick, a clear or a search of the owner's let in), the three
    passes read `[lyrics]` again, one rule: lyrics.py's `Turns` (each pass's `reload_overrides=`, every caller's;
    provider_pass.py `Reread`): before each song's turn (`due`), and after it, an answer of a turn a hand-over came
    in kept only for a song still due with the entry the turn asked under (`answered`), an error's put-back to
    pending or LRCLIB's `lyrics:failed:` only for a song still asked so (`still_asked`); so a pick stays final and
    a cleared record is never asked (the pass tests' `helpers/handing_over.py`).
- lyrics_search.py: `caracole lyrics --song X --as "A - T"` (commands/lyrics.py `_lyrics_as`, the typed text read by
  song_names.py's `read_names`, each part cleaned as `as` is), an interactive lookup in the lane: the name written as
  `as` first (`set_lyrics_name`; the song's own name takes it out), then `search_lyrics` asks each site once by a
  lookup's client of its own: LRCLIB's `/api/search` (its query kept, `Search.lrclib`), `/api/get` only when no record
  of it fits (`pick_candidate` over the records with lyrics), Megalobiz's search, AZLyrics' artist page (none for a
  name with no Latin letter): 2–4 requests, each through the cache for `PICKABLE_FOR` and asked again past it once
  older (`max_age`, a cached 404 alike; the passes read the same addresses with no age: a fresher copy is theirs
  too); LRCLIB's search rows kept when its get then fails or is cut. Rows (`Row`: `record`, site,
  names, album, length, timed, `best`, `fits`), the best fit first (LRCLIB's `pick_candidate`, else `pick_result`, else
  `pick_song`), then those that fit, then the rest, `MOST_ROWS` (40); an instrumental or empty record counted, never
  listed; a record only by an id the site answered, of `[lyrics]`' shape (`overrides.LYRICS_RECORD_IDS`), checked as
  it is read and again from kv. Each site's `state` (`STATES`: rows, none, off, cooling, spent, blocked, failed) and
  its words (`said`), never a miss, the others listed; `last_line`: "Searched: " rows, "Nothing found: " every site
  asked answered none (a site off isn't asked: left out), "Not searched: " a site cooling, spent, blocked or failing.
  A block at any of a site's requests is its strike, with no good run recorded over it. Kept in kv `lyrics-search:<song id>` (`KV`, in `songs._PER_SONG_KV` and SongKv.kt; no unit's,
  never crossing to the phone), replaced by the next search, never under an id another song took meanwhile;
  `kept_search` gives it for `PICKABLE_FOR` (7 days), `row_of` a record's row; past it `last_search(now)` gives the
  name and the day alone, no row, and the nightly lyrics step (pipeline.py `_lyrics`) keeps only those
  (`sweep_searches`: one scan of kv, no request, a record that won't read deleted). A search's and a pick's length of
  the audio is one rule (`audio_length`: the line's, else the video's, else the file's; staged.py `_audio_length`),
  their off and cooling words one (`not_now`). It changes no stored lyrics; a new name
  resets the question (`ask_anew(renamed=True)`, right after the entry's write: for a song pending or missing alone,
  kv `lyrics:failed:`, `megalobiz:checked:` and `azlyrics:checked:` deleted and `pending` with no `lyrics_at`; found
  lyrics or an instrumental verdict keep their state and stamps), so no transcription is offered before every site
  answered under it. A pick (any state: a verdict yields to it) and a clear reset through the same function. Its
  words for what stopped an ask are `stopped` (`whose`, `why`), the pick's too.
- lyrics_pick.py: `caracole lyrics --song X --pick N | --record SITE:ID` (commands/lyrics.py `_lyrics_pick`), a
  `StagedRun` (`_Pick`, `STAGES` song, lyrics, chords, pdf, pages) under the lock as asked for now, never in the
  lane; its client a lookup's (`make_client(..., interactive=True)`), 0 or 1 request:
  - song: by its identity key, the row of its `kept_search` (`--pick` its Nth, `--record` one of its rows: never a
    record from the argument alone); refused not in the library, ignored, no search, one over a week, not listed;
  - lyrics: LRCLIB's from the search's cached answers (`/api/search`, its `/api/get`; `CachedAnswers`, no request),
    else `fetch_lrclib_record`; Megalobiz's `fetch_record`, AZLyrics' `fetch_azlyrics(page=)`. None now: skipped,
    nothing kept; off, cooling, spent, blocked: skipped, an error: failed (lyrics_search.py `stopped`'s words,
    `whose="this pick's"`, a block's reason said), each with no change to the song, its `[lyrics]` or its kv (errors
    are never misses), the command exiting 0. Kept, in this order: `write_lyrics`, then `set_lyrics_record` (`as`
    kept: before the savepoint, so a failure to note it keeps nothing; a pick cut off between them is picked again,
    as no pass asks a found song's record), then in one savepoint `ask_anew`, found, and the auto sheet made due where the words changed
    (`autochords_mtime` cleared, as new audio clears it: run.py `_skip_reason`, so a sheet made before its
    `lyrics_key` is remade too; never for a sheet that keeps `heard`, `_models_remake`), then info.json; the
    files or overrides.toml failing puts the files back
    (`_put_back`), changes nothing else and fails the job (`_fail`, exit 1);
  - chords (§4.5): a sheet that keeps `heard`, of the audio the song has now (`relays_here`), laid out again over
    the words picked, in seconds, no model, whatever auto-chords' state (staged.py `_relaid`, "chords over the
    lyrics"); else skipped "no new lyrics", "its sheet is a site's: …", "no audio to make an auto sheet from" or
    "auto-chords isn't here (…); tonight's run makes it again" (`youtube_fetch.autochords_problem`; a chart takes
    plain words at the PDF's render meanwhile, sheet_lyrics.py); else `_after_a_lookup`, then `_autochords_sheet`,
    which makes the sheet or makes it again (models imported only then); pdf: `render_all` whenever it keeps any
    sheet, a failure the job's (`_fail`); pages.
  - `clear_pick`, `--clear`: `overrides.clear_lyrics_record` (`as` kept), the lyrics that record gave dropped (files,
    `lyrics_json`, the auto sheet due, or re-laid as its chords alone by the render after it where it keeps `heard`),
    `ask_anew`, no request, under the lock as asked for now; exit 1 with no record;
    a lyric file that can't be removed is said, the clear standing.
  - A search's reset, a pick or a clear changes the song unit's `lyrics_status`, `lyrics_json` and `lyrics_at`
    (peer_sync.py `SONG_COLUMNS`) and its `[lyrics]` entry: a sync carries them; the kv it deletes is no unit's.
    On the phone, the search, `--record` and `--clear` run (android/'s "Lookups on the phone").

### megalobiz

- megalobiz.py: Megalobiz's public API: its search and a record read, `pick_result`; `MegalobizParseError`.
- megalobiz_fetch.py: the step.
  - The songs LRCLIB left, missing, failed on or plain only: `songs_to_ask`.
  - A miss: kv `megalobiz:checked:`, asked again after 30 days; a record of stamps with no words is one (`fetch_record`):
    it never replaces the song's lyrics.
  - An error puts a song LRCLIB missed back to pending, and so does a lookup that skips it for its cooldown, unless
    AZLyrics then finds the lyrics (get.py `lyrics`, LookupRun.kt `lyrics`).
  - The link back its fair use asks: info.json's `lyrics_from` and the card's Lyrics tile, `library.lyrics_from`.
- Also in `caracole lyrics`, a lookup and a sheet from a YouTube video.

### azlyrics

- azlyrics.py: its pages read:
  - an artist's address from their name, `artist_url`;
  - their page's songs, `parse_artist`, `pick_song`;
  - a lyrics page, `parse_lyrics`;
  - `AzLyricsParseError`.
- azlyrics_fetch.py: the step.
  - The songs still with no lyrics, missing or failed on by LRCLIB: `songs_to_ask`.
  - Two requests a song, no index and no list of artists.
  - `[azlyrics]`: a page named, one request.
  - A miss: kv `azlyrics:checked:`, asked again after 30 days.
  - A name that gives no address (`azlyrics.artist_url` None: another script) is never asked and nothing marked
    (`unaddressed`); a lookup's lyrics stage says so, get.py's `AZ_NO_ADDRESS`.
  - An error puts a song LRCLIB missed back to pending.
  - The link back as Megalobiz's: `library.LYRICS_PAGES`.
- Also in `caracole lyrics`, a lookup and a sheet from a YouTube video.

### match

- match.py: the ladder (`match_song`, `match_all`). A `[pin]`'s UG song (`_pin_keys`), whose other slot the fetch
  fills under it: `[match]`, else the song the index files a pin under, else the one an artist page caracole read
  files it under (`ug_artist_tabs`, `IndexView.listed_keys`), else the song the pinned page itself names, as the
  fetch recorded it among the song's versions (`IndexView.page_names`: its raw `artist_name`, `song_name` and
  `song_id`): the song's own match when the page is a version of that UG song, by UG's song id
  (`IndexView.song_ids_of`: those of the song's versions the index or an artist page files under its keys) or else
  by its names, unless `[reject]` names it; else the page's names' slug keys. A pin none of them names yet (a page
  caracole never read, or one gone or never readable, which is never recorded) keeps the song's match unless
  `[reject]` names it: the fetch reads the page, and the next match keeps the match or moves to the page's song (a
  correcting pin keeps the wrong text tab one run more). Choosing a version never costs the song its text tab, nor
  a text tab its sheet: `get._other_pins` groups a pin by the index's type, else the song's recorded version's kind,
  else an artist page's type, else the type its slugged address names; it replaces only the pins known to be of the
  pick's group, and keeps every pin beside a pick whose group nothing knows (a bare address caracole hasn't read).

### fetch

- ug/fetch.py: UG's chords and text tabs, and its Ukulele Chords as the sheet of a song with no chords there:
  `UKULELE_KINDS`, `sheet_group`.
  - An artist's page (`_known_artist_page`, `artist_is_known`): `[artist_url]`, kv `ug:artist_url:`, the page the
    artist's listed tabs name (`artist_tabs.artist_page`), UG's directory (`directory.artist_page_for`), in that
    order; else up to `LEARN_TRIES` of their tab pages read for it.
  - A matched song whose tabs the index doesn't hold and `ug_artist_tabs` does (a search row's pick of bare ids) is
    read as its rows count (`_listed_kinds`): the chords list for the sheet (the ukulele list with no chords), the
    tabs list in the pass that fills the tab slot alone. One the index does hold reads the list of a kind its rows
    count and none of its index tabs is: the tabs list in that pass; the ukulele list beside the chords list when
    neither gives chords.
  - `fetch_songs`' songs are read again after a handoff, and one nothing makes due left out; `asked` (`caracole
    fetch --song`) fetches its song whatever a handoff left due.
  - Nothing asked is no check: with no address and no tab page to read, nothing is sent, kv
    `ug:artist_page_checked:` and `ug_checked_at` stay as they were and the song stays dirty
    (`SongFetchOutcome.artist_page` `PAGE_UNKNOWN`; get.py's `UG_PAGE_UNKNOWN`); tab pages read that named none are a
    check (`PAGE_UNFOUND`, `UG_PAGE_UNFOUND`), web/outcome.py saying either in those words.
- ug/page.py: tab pages; `KINDS`, the types caracole uses: chords, tabs, ukulele.
- ug/artist.py: artist pages.
- ug/artist_tabs.py: the tabs of every artist page read, kept for searches: `ug_artist_tabs`, schema 7.
- ug/fetch.py's `read_tab_page` and `read_artist_page`: a tab page and an artist page's lists read by the fetch's
  rules, of no song's, which a song's fetch and ug/link.py share.
- ug/link.py: a UG link pasted into the library page's box (docs/superpowers/plans/2026-11-17-ug-link.md):
  - `known`, what caracole knows of its page, the database and the HTTP cache alone: its state (`found`, `auto`,
    `cooling`, `spent`, `failed`, kv `ug:link-failed` of the hour, `other`, `gone`), the tab's names, its artist's
    page, the song's keys;
  - `read`, `caracole ug --link`'s: the tab's page, its artist's page learned and its lists read, or an artist's
    lists; a budget, a block or an error after the tab's page no failure of the link.
- rank.py, coverage.py, versions.py (`auto_version_of`: a song's one auto sheet version, whatever its tab id).
- sheet_versions.py: a song's UG chords versions in rank order, or its ukulele chords ones when its sheet is one
  (`sheet_kind`, `group_of`).
  - The one and those kept beside it as `version-<tab>.txt`, `.json`, `.html`: the versions the fetch scores,
    written by ug/fetch.py's `_keep_beside` with no request more, a pinned sheet's from the cache alone.
  - `in_library`: the list as the library holds it; and `in_library_of`: many songs' in a few queries, the library
    page's.
  - `may_keep`: those a keep may still keep, the page's count of the rest.
  - `as_data`: the pages' JSON.

### lacuerda

- lacuerda.py: URLs, parsing, its search's pages.
- lacuerda_fetch.py: the sheets.
  - `may_ask`: the songs LaCuerda may have, for the step and the to-do page.
  - `lists_no_chords`: a song you picked whose index row names no chords version is not asked for and nothing is
    marked; a lookup says get.py's `LACUERDA_LISTS_NO_CHORDS` until a page read again lists one.
  - `popular_pages`: the most popular artists' pages once the listings are read whole.
- lacuerda_index.py: its listings of every artist, for searches.
  - `backfill_cached`: the artist pages the HTTP cache holds.
  - `store_search`: what its search answered.
- lacuerda_search.py: LaCuerda asked for what a search wants, always (the owner's choice of 2026-12-28), one query at
  the lookup pace, `caracole lacuerda --search`.
  - `wanted`: whether its index answers a query already, else whose page the query wants read (`page_wanted`: an artist
    its index names, or a name its listings don't reach yet).
  - `gate`: whether the pages may send it, `auto` or `spent`; `search`: its search's one request, past the HTTP cache.
    Nothing remembers a query asked: every search asks again.

### ireal

iReal Pro's forum, forums.irealpro.com (XenForo), the owner's choice of 2026-11-18 (Politeness, the root AGENTS.md):

- ireal.py: URLs, its sitemaps' threads (`IndexRow`, a slug's key `slug_key_of`, which a title's key begins:
  `begins_with`, words alone), a title's key (`title_key`: "Girl From Ipanema, The" is "The Girl From Ipanema", a
  leading article dropped), and:
  - a thread page read (`parse_thread_page`: its title, forum, posts, each post's charts, a link quoted in a reply
    never the reply's) and the jazz forum's page (`parse_forum_page`: its sticky threads, the playlists);
  - a chart link read (`parse_link`, `irealb://` and the older `irealbook://`, a playlist's name last; `unscramble`,
    the documented scramble, its own inverse);
  - a tune's chart as a sheet in UG's markup (`Tune.chart`): bars four a line between bar lines, which the sheet's
    page draws as cells (5c, viewer/sheet.py `bars`), a section, an ending or the coda a `[label]`, notes (comments, To
    Coda, a time) a line under theirs after a blank one, `x` and `r` the bars before written out, an empty bar the last
    chord before it held on (after an opening bar line and before a closing one too), an alternative chord and the
    app's layout marks left out; chords named as sheets name them (`chord_name`: C^7 Cmaj7, D-7 Dm7, Bh7 Bm7b5, the
    app's own `C*-^*`); the composer first name first (`composer_name`);
  - a tune that reads no chord, or more than `UNREAD_MOST` characters that read as nothing (a link cut short inside a
    block leaves its end scrambled), is `IRealParseError`, the one error the decoder raises on any input (the review's
    fuzz: random music and every cut of the real pages' tunes; "T4", a time of one digit at the music's end, once an
    IndexError).
- ireal_index.py: the thread pages read into `ireal_threads` and `ireal_charts` (schema 17, a composer's folded key
  `composer_key` for searches), and `playlist_pass`: the sitemaps when due, the curated Jazz 1460 Standards
  (`ireal.JAZZ_1460`) first, the jazz forum's page (`ireal.PLAYLIST_FORUMS`, kv `ireal:forums`), its sticky threads,
  each again after 30 days, a thread's first page alone; `index_state`; `ensure_current_keys` (kv
  `ireal:charts:keys`). A page's `read_at` is when the site answered it: `read_thread` stores a copy from the cache
  only where the index lacks it, at its fetch's time, so a song's read of a playlist from the cache never puts off
  the playlist's next read (test_ireal_fetch.py, the review's sequence).
- ireal_fetch.py: the step, `ireal_sheets`.
  - Its songs: no human sheet kept (after UG and LaCuerda; one with an auto sheet alone among them), not asked in 30
    days (kv `ireal:checked:`), a candidate in the index (never a request); a kept chart the library lost written
    again.
  - A chart is the song's (`_matching`) only when it is titled as the song is and one of its artists is the chart's
    composer or the name its thread's slug gives after the title (`composer_fits`, `names_an_artist`, words in any
    order: "Jones Thad"), or it comes from the Jazz 1460 Standards (`ireal.JAZZ_1460`), where the title alone is
    enough ("Bill Evans - Autumn Leaves"); the jazz forum's other playlists (practice exercises, fusion, gypsy jazz…)
    need the composer as any thread does; an `[ireal]` pick always counts. The rulings of 2026-11-18, after a title
    alone gave "Ren - Patience" Guns N' Roses' chart and "Jorge Rivera-Herrans - Open Arms" Journey's
    (test_ireal_fetch.py `NAMESAKES`).
  - A song's artists (`artist_names`, the re-review's ruling of 2026-11-18): each artist whole, by its
    `normalize.name_forms`; and each one a line names among several, between " / ", " & ", ", ", " and ", " with ",
    " feat. " or " ft. " (any case), a whole name when it is two words or more ("Thad Jones / Count Basie", "Thad Jones &
    Mel Lewis"), a surname alone when it is one, meeting a composer's first word as iReal Pro writes them, last name
    first (`composer_surnames`), or a slug's last word, never a suffix (jr, sr, ii, iii, iv): "Simon & Garfunkel" is
    Paul Simon's, "Sam & Dave" no Dave Brubeck's, "Harry Connick, Jr." no Grover Washington Jr.'s; "Hall & Oates" is
    Jim Hall's, and "Crosby, Stills, Nash & Young" Victor Young's, a title and a surname both matching (accepted).
  - `candidates`: the pages read that hold a chart of the song (the cache's, no request), then the threads whose slug
    names one of the song's artists after the title, then those of the title alone, the oldest first, never one that
    names someone else, `CANDIDATES` (3) pages at most; none more once a chart whose composer is the song's artist is
    in hand.
  - A chart is read only once it is the song's (`_charts_of`): one that won't is passed over, logged, and only when
    every chart that would be the song's won't is the song's turn that `IRealParseError`, never a miss.
  - Every chart of the song a version (provider `ireal`, kind `chords`, tab id `<thread>/<post>/<place>`); the best
    (`best`: the artist's composer, the curated playlist's, a thread naming its composer, the oldest thread, its
    latest post) the sheet, `sheet.txt` and `sheet.json` (its `tune` as the link gave it), its version's
    `tonality_name` the tune's key; its coverage scored as any sheet's, so UG's or LaCuerda's sheet with words replaces
    it (`versions.replaces_sheet`), unless `[ireal]` picked it (ug/fetch.py `_sheet_slot`, lacuerda_fetch.py
    `_charted`).
  - `[ireal]`: a chart you picked (a thread, `#post-N` its post, a later page's `…/page-K#post-N` that post; written
    as the post's own address, `…/post-N`, `IRealPick.url`, Picks.kt alike, as a later page's chart links), kept in
    place of any sheet but a UG `[pin]` or a `[lacuerda]` pick; a post its thread's first page doesn't hold is found
    by asking its own address, which the forum redirects to its page (`_post_page`, each hop a request), read out of
    the index; a later page's address alone names no chart (overrides.py, Addresses.kt).
  - After a lookup its client let go first, overrides.toml read again (`reload_overrides`, as LaCuerda's pass does):
    before the next song, and a song whose turn a handoff came in kept only while it still is one to try with the
    pick the turn read.
- Its step `ireal` (pipeline.py, after lacuerda); in a lookup, the sheet stage's last resort (get.py `_ireal`: after
  UG's and LaCuerda's, its pick `--ireal` first, "from iReal Pro" its running detail, `SHEET_FROM`), no stage of its
  own; its command `caracole ireal [--index] [--budget N]` (commands/lyrics.py); `search.search_ireal`, the charts
  of the threads read, and `search.search_ireal_threads`, the threads its sitemaps name that caracole never read, by
  their names alone (`/api/search`'s `ireal`, those `read: false` after the charts, and its mark last in `looked`,
  both once its index holds a thread read or the sitemaps' threads, search_routes.py `_ireal_read`); a card's site
  mark once it was asked or gave the chart (song_sites.py); its mark `IR`.
- Its index crosses as every site's (`index_transfer.SITES`' `ireal`, docs/superpowers/specs/2026-12-06-ireal-pro-on-the-phone.md):
  `ireal_index` by sitemap, `ireal_threads` and `ireal_charts` a thread page at a time by `read_at` (a partial
  export's `_TIMED`), kv `ireal:sitemaps`, `ireal:index:complete_at`, `ireal:charts:keys` and `ireal:forums` (each
  forum's page taken where the file read it later); a thread page a lookup read goes back as other sites' pages do
  (`PAGES`: `ireal_threads.path`, `ireal_charts.page`). The phone reads neither its sitemaps nor its playlists: the
  computer's, or the published catalogues'. `newest` leaves it out of an older caracole's file, which holds none of its
  tables. A song's chart, its versions and `[ireal]` travel in its unit. A lookup with nothing to ask there
  (`ireal_fetch.wants_a_chart`, no request, no client, no kv) says and writes nothing of it.
- The phone's lookup asks it as get.py does (core.sites.IRealFetch, core.lookup.sites.IRealStage):
  tests/test_conformance_ireal_lookup.py writes vectors/lookup/ireal.jsonl (the pass for one song and `_ireal`'s
  words), and its whole lookups are get.jsonl's and search-fetch's; the nightly pass's hand-overs and its sitemaps stay
  the computer's (unported.toml).
- Its search's rows (`search_ireal`, `search_ireal_threads`, the answer's `ireal` and its mark) are the phone's too
  (core.sites.IRealSearch; the search corpus's `sites` and `titles` fixtures hold its index, read in part and whole).

### harptabs

- harptabs.py: URLs, and:
  - its sitemap's rows (a tab's key with a contraction's end joined to its word, `joined`, which `title_keys` meets);
  - a tab page read;
  - an artist page read: its name, the tabs it says they have and the 30 it lists, `parse_artist_page`;
  - `song_title`, `song_key`: the song a tab's title names;
  - what the site answered caracole's probe.
- harptabs_fetch.py: the step.
  - A song's candidates by title, its artist confirmed on the page, the most viewed kept as `harmonica-N.txt`,
    provider `harptabs`, kind `harmonica`.
  - `inbox.harmonica_files`, which library_page.py and render.py read: the viewer's data `harmonicaTabs`, each with
    its `page`, `inbox.harmonica_page`.
  - A song whose every candidate (or pick) robots.txt closes asks nothing and is a miss, its file the answer;
    `closed_to_caracole` makes the lookup say so, get.py's `HARPTABS_CLOSED`. gametabs.net's rules close no tab path
    (test_gametabs_fetch.py pins it).
- harptabs_index.py: its artist pages read into `harptabs_artists` and `harptabs_artist_tabs`, schema 11, for
  searches.
  - `artist_pass`: the step's with what its budget leaves and `caracole harptabs --index`'s; your songs' artists
    first, each page again after 30 days, resumed across runs.
  - `read_artist`: one page now, `caracole harptabs --artist`.
  - `index_state`: how far it has got.

### gametabs

- gametabs.py: URLs, and:
  - its sitemaps' rows (a slug's number, `main-theme-108`, one more tab of a title, `IndexRow.key`, never part of
    it, `slug_key` the whole slug's);
  - a tab page read: its `data-tab` JSON, else its microdata, and its `<pre>`;
  - a game page read: each tab's composers and instruments, 50 a page, the site's instruments by its shuffle
    dialog's names.
- gametabs_fetch.py: the step.
  - A song's candidates by title, of a game or a composer its artist is (`game_forms`: "Hollow Knight OST" is the
    game).
  - The most viewed agreeing page kept as `gametab-N.txt`, provider `gametabs`, kind `gametab`, opened as text as
    UG's `tab.txt` is.
  - `[gametabs]`: a tab you picked.
- gametabs_index.py: its game pages read into `gametabs_games` and `gametabs_game_tabs`, schema 13, for composers.
  - `game_pass`: the step's with what its budget leaves and `caracole gametabs --index`'s; your songs' games first,
    each page again after 30 days, resumed across runs.
  - `index_state`.

### youtube

- youtube.py: running yt-dlp; and the phone's half, which the computer never runs: `phone_argv` (`PHONE_DOWNLOAD_ARGS`,
  m4a by its format alone, QuickJS, the gate as `--proxy`; no run of a target but a video's plain address, a value
  holding a NUL, an empty search or download folder) and `classify` (`CLASSIFY_STEPS`: `_OUTDATED`,
  `PHONE_PASS_OVER` on the ERROR line, out of date after a broken solver's warning, `_DEGRADED`), the corpus's
  youtube/youtube.json. Both sides read the block, unavailable and status patterns with yt-dlp's echoes of the
  query (the target less `SEARCH_TARGET`) taken out of stderr (`unechoed`): where it is quoted (`ECHO_QUOTE`, its
  ERROR lines' `query "<query>"`) or makes a whole line with a prefix of yt-dlp's (`ECHO_LINES`, -v's), never
  elsewhere, so a "Captcha" in a song's name is no block and a query "bot" never hides a bot check; a bare echo
  elsewhere would be a false block, never a block hidden (tests/test_conformance_youtube.py). `choose` reads a song's artist forms in `name_forms`'
  order, the whole name first (`_Names.artist_slugs`, a tuple, never a set), so `choose` is the same under any hash
  seed (a featuring artist's video was accepted or dropped by a set's order); a duration no float holds (an int
  past one, in a search's, a video's or a download's answer) is an answer error in the words of an answer that isn't
  JSON (`_duration`), never a bug.
  - A censored word of a title is read as the song's (`_Names.uncensored`, `_CENSORED`, `_fits`: one mark a letter,
    `CENSORED_LEAST` letters, one mark in `CENSORED_PER_MARK`, never an artist's word), in the picker alone:
    normalize's keys know nothing of it.
  - `refused` says why each video of a search doesn't fit, by `_refusal`, the one reading of the rules, which
    `_ranked` takes its videos by; `youtube_pass(on_refused=)` gives them when none fits, from the answer already read.
- youtube_urls.py: a video's address.
- youtube_fetch.py: the step.
  - The audio taken stays the song's, for its sheet to play (the owner's words of 2026-12-27: "press play and have the
    audio of the video"), also once it has a human sheet: `tidy` lets go of it only when `[youtube]` says "none", when
    a purchase or a file given took its place, or when the song is gone. Nothing more is asked of YouTube for it.
  - `song_states`: where each song stands for the pages: `todo.write_pages` asks once and hands it to both, a
    one-song card asks of its song alone.
  - `songs_for_youtube` passes over a song whose auto sheet another caracole made and no pass here would make again
    (`left_elsewhere`, autochords/run.py `left_as_made_elsewhere`: R3), unless it is chords alone, no site has the
    words and words heard here would replace it (R5, the words still to hear): its audio would be for nothing. `caracole
    youtube --song` refuses such a song too (commands/youtube.py `_one_song`, `MADE_THERE`), pointing at `--sheet`.
  - `phone_due(conn, overrides, now, paired=)`: the songs a phone takes the audio of by itself (its automatic pass),
    within `songs_for_youtube`: no audio of their own, no sheet at all (either side's); none whose video's download the
    phone couldn't hear within 30 days (kv `youtube-unheard:<id>`, `UNHEARD_PREFIX`, until another video is given); on a
    paired phone only those it noted (kv `youtube-wanted:<id>`, `WANTED_PREFIX`); the noted first, failures last. Held
    by vectors/youtube/due.jsonl (fixture libraries, tests/test_conformance_youtube.py), which core.youtube's port
    replays.
- youtube_sheet.py is no step but `caracole youtube --sheet`: one song's auto sheet from a video now.
  - Its stages song, audio, lyrics, vocals, words, chords, pdf, pages (`STAGES`), reported as a lookup's (staged.py's
    `StagedRun`).
  - LRCLIB asked with the audio's length.
  - Its vocals and words are `HearsWords`' (transcribe_job.py, below), the owner's "transcribed by default"
    (2026-11-25): only after the lyrics stage, and only where every lyrics site missed (`_why_not_heard`:
    `why_not_offered`, "not transcribed: …"), `[autochords] transcribe` is on (`TURNED_OFF`) and this caracole can
    transcribe (`transcribe_reason`, "not transcribed here: …"); a site's words or instrumental verdict
    (`SITES_ANSWERED`) said first, whatever this caracole can do, the controller's ruling of 2026-11-25 (on a
    caracole that can't transcribe, a sheet whose lyrics were found would read as a fault); `make_sheet(hears=)` True
    passes over the setting and the machine (tests), False is off. After each hand-over the song still one for YouTube
    (`_still_ours`: `_unignored`, and no audio of its own, bought or given, else a refusal; a human sheet no refusal
    since the owner's choice of 2026-12-04, the auto sheet made beside it: `_Sheet.BESIDE`, `autochords_pending`'s
    `beside`, the job's readable files the auto sheet's, `get.readable_files(auto=True)`; the nightly passes keep
    to songs with no human sheet) and still offered (else that stage skipped, the chords over the lyrics a lookup found).
    `WORDS_FAIL_THE_JOB` false: a failure to hear fails its own stage alone, the chords made chords-only, the command
    exiting 0, the song still offered Transcribe the lyrics; audio Whisper can't load filed nothing against the chords
    ("Whisper can't read the audio": auto-chords' own reader, the one the vocals read the mix with, gives its verdict as
    the chords are made), noted as Whisper's alone (`transcribe:unreadable:`), offered no transcription until it
    changes; nothing sung is the words' done "nothing sung was heard (why)".
  - `autochords_pending(only=)`, once, after the words: run.py `_generate` hands sheet.py's `make_sheet` the
    transcript; before it, the audio still the one the vocals separated (`_same_audio`) where they ran.
  - caracole serve's sheet from a YouTube video runs it (web/youtube_routes.py).
- audio_sheet.py is no step either but `caracole audio FILE` (commands/audio.py): one song's auto sheet from an audio
  file the owner gives it now, the YouTube sheet's `_Sheet` with its download swapped for keeping the file
  (`_AudioSheet`, `make_audio_sheet`, `AudioRequest`).
  - Its stages song, audio ("Your audio file"), lyrics, vocals, words, chords, pdf, pages (`STAGES`): the song found or
    added as the YouTube sheet's (`_Sheet._the_song`, a new line with the file's album and length, so LRCLIB is asked
    with it), refused ignored alone (`_still_ours` is `_unignored`: an upload always wins, the owner's decision of
    2026-11-25, so a purchase or YouTube's audio is no refusal; nor, since 2026-12-04, a human sheet, the auto sheet
    made beside it); the audio stage
    `audio_store.keep` (a file of your own copied, `--upload ID` a staged upload moved), saying which audio it replaces
    as the song's source, "has this file's audio already" for the same file; lyrics, vocals, words and chords the
    YouTube sheet's, the lyrics sites first, the words heard only once every one missed.
  - `AudioRequest.linked` (`--linked`): the sheet from the recording the song has, nothing kept or replaced, refused
    for a song with none before wanted.txt is touched. `only_keep` (`--only-keep`): the stages song, audio and pages
    alone (`_KeptAudio`, `KEEP_STAGES`), with no model.
  - `names_of`: a file's song, its artist and title tags (the title `song_names.clean`ed), else its name less its
    extension and track number (music.py `_TRACK_PREFIX`) through `read_names`, else that name as the title alone.
  - The command reads the file first (`audio_store.examine`, an upload's staged record) and refuses, before the lock,
    what isn't audio it reads, as it refuses a caracole that makes no chords (`youtube_fetch.autochords_problem`:
    neither YouTube nor yt-dlp needed); a file that names no artist with no `--song` exits 2.
  - Of a video the file read is its sound, taken out of it before the lock (`audio_store.given`, video.py), kept under
    the video's name (`AudioRequest.name`).
  - caracole serve's "+" runs it (web/audio_routes.py), `--upload ID`.
  - A moved upload leaves its marker, `.upload-<id>.kept` (0600, the kept file's name and the song's id), written
    before the data's move; the staged record goes only once the song's row names the kept file. So the same job
    again (Try again after the Audio stage: a lyrics site's wait, the chords failing, Interrupted; or a run cut off)
    goes on by its marker (`audio_store.marked`): the staged data still there, the move done; moved and the row not
    written, `adopt` (that exact name, for that song, else "gone"); all done, "has this file's audio already" while
    the song's `audio_path` is the file the marker names. An upload gone with no marker (lost before its keep: a
    waiting job Interrupted, its staged file swept or let go by another upload), or whose file is no longer the song's
    (a later upload kept since), is refused "That upload is gone…" (commands/audio.py `_given_already`, audio_sheet.py
    `audio`). `stage` and `sweep` never take a marked id for a staged upload no job names; `sweep` lets a marker go,
    with what is left of its upload, `MARKED` (the Journal's 30 days, web/history.py `DAYS`: Try again can't come
    later) after its keep, and before that only once the kept file it names and its staged data are both gone and no
    waiting or running job names its id (a marker is written before the move: one with its data still staged is a keep
    under way or cut off), so a cut-off keep can be finished for 30 days; `tidy` spares the file a
    marker of an unfinished keep names (`_live_kept`).
  - No kept file is deleted while another song's row names it (`audio_store._named_by_another`, one query): not by
    `keep` replacing a song's file, nor by a removal, whose plan then names no audio of yours to delete.
  - A song merged into another (songs.py `_merge`, `_given_audio`) keeps a file given: the merged song's audio is
    `other`'s when it is one and `keep`'s isn't (over a purchase's link, YouTube's audio or none), and of two the one
    given last (the later `audio_mtime`), the older deleted by the next `tidy`. The file keeps its name, the other
    song's id in it: `kept_in`, `uploaded`, `tidy` and removal's `uploaded_audio` go by `audio_path`, never by that id
    (`audio_store.given_file` tells a given file with no config: a kept file's name in a folder named `audio`).
  - The name a file was given under (an upload's as sent, a file of your own's: `audio_store._display_name`'s) is kv
    `audio:name:<song id>` (`NAME_KEY`, `given_name`), written by `keep` (and `adopt`) as the song's row names the
    file, replaced by the next file given, gone with the song (`songs._PER_SONG_KV`, SongKv.kt) and with its file at a
    merge (`_given_audio`); the auto sheet's raw names it (`audio_name`); no sync carries it (not `CARRIED_KV`).
- transcribe_job.py is no step either but `caracole transcribe`: a song's lyrics transcribed from its own audio,
  then its auto sheet made again over them (`make_transcript`).
  - Its stages song, vocals, words, chords, pdf, pages (`STAGES`), reported as a lookup's (staged.py's `StagedRun`).
  - Only a song `transcript.why_not_offered` offers one, by its identity key, never added to wanted.txt; read again
    after each hand-over (`hand_over` before vocals, words and chords), checked still offered before vocals, words
    and chords (its transcript kept no refusal before the chords), and its audio still the one vocals separated
    before words and chords (`_same_audio`), else a refusal.
  - Its own audio's transcript kept with no auto sheet over it (the chords failed or were cut off: Try again), the
    job goes straight to the chords (`_sheet_to_make`, run.py `_skip_reason`, guarded as `_due` guards it: a record
    that won't read a refusal in its words), neither model run again.
  - Refused or failed at the chords, its words kept (`TranscribeResult.transcript_kept`, set as the chords begin,
    taken back for a song that left the library): the command's "Transcript kept; no sheet made: …" (a refusal "… needs
    no sheet over its transcript now: …", `_still_due_its_sheet`; a failure auto-chords'), and "Transcript and sheet
    kept: …" for a bug after the sheet was made.
  - Each long stage says what it does as it runs (staged.py `_doing`, a running event each change): the vocals the
    minutes demucs-rs has run against about how long it takes here (hearing.py `_separating`, separate.py's
    `on_tick`, `CPU_PACE`, `GPU_PACE`), the words Whisper loading then how far it has heard the mix (hearing.py
    `_heard`, transcribe.py's `on_progress` off Whisper's own progress bar), the chords auto-chords' steps (run.py
    `on_step`, `STEPS`), as a YouTube sheet's audio (a video searched for, then its download: youtube_fetch's
    `on_download`) and chords do too; status.py's `LONG_STAGES` put them on the line and the bar.
  - Its vocals and words stages are `HearsWords`' (a mixin for a job of stages, on autochords/hearing.py's `Hearing`,
    below): the job says whether it hears the song (`_why_not_heard`: here, its transcript kept already, vocals
    skipped "transcribed already") and checks the song after each hand-over (`_still_to_hear`: None to go on, a skip
    of that stage in its words, or a refusal; here, still offered else a refusal);
    `WORDS_FAIL_THE_JOB`, true here, makes a failure to hear and nothing sung fail the job, else they end their
    stage alone (nothing sung done "nothing sung was heard (why)"); audio Whisper can't load fails it in words that
    say what to do.
  - The owner's word over caracole's (`TranscribeRequest(force, none)`, `--force`, `--none`): `force`, "it is sung",
    offers the song by `why_not_offered(anyway=True)` (nothing sung, caracole's or the owner's word, and Whisper's
    refusal of the audio passed over) and hears it with hearing.py's `anyway`; `none`, "it isn't sung", only for a
    song with its own audio's transcript kept (`transcript.why_not_unsung`), vocals skipped "you said nothing is
    sung", words done "transcript dropped" (`drop_transcript`: kv `transcribe:none:` `by` "you", for that audio
    alone, so neither the nightly pass nor a sheet from a video hears it again until `force` or a new file, a new
    start; no new kv prefix, and it never crosses to the phone), then the chords alone, said as the owner's word,
    never as nothing heard: the sheet's note `transcript.NOT_SUNG`, raw `not_sung_by` "you" beside `heard_nothing`,
    the chords stage's `youtube_sheet.HOLDS["said"]` (outcome.py passes the chords' words through), the card's
    `unsung` (Transcribe anyway, "You said it isn't sung.") apart from `nothing`.
  - Nothing sung, by words.py's rule (no sung span or under `MIN_SUNG_S` of them: Whisper isn't run; too few words
    kept, under `MIN_WORDS` or `MIN_WORDS_A_MINUTE`), is noted with why, and the job fails "no singing heard".
  - The stem in hearing.py's work folder under `cache_dir`, gone with the job.
  - caracole serve's Transcribe the lyrics runs it (web/transcribe_routes.py).
- youtube_search.py is `caracole youtube --search`: a search's first three videos and their thumbnails, offered on
  the library page (`gate`, `names_an_artist`, `checked_jpeg`). Each video's own "Artist - Title" is
  `song_names.video_names`'s: the one typed for a fan's upload of it, another artist's song theirs (`_anothers`).
  - And `caracole youtube --video`: a pasted video's metadata (`video_gate`, `read_video`, `song_of_video`).
- A pasted video's "Artist - Title" is song_names.py's, from its title and channel.

### render

- **chordpro.py**: UG markup to ChordPro; a chord-only line keeps its bar lines, as `[*|]` marks (`sheet.BAR`, which
  the page reads).
- **render.py**: PDFs.
  - **The sheets' design** (pages_design.py): `render_all` notes kv `pages:design` first (`settle`: a library with
    no page takes this design, one with pages design 1); while it is older than `PAGES_VERSION` (`pending`), a page
    still as written whose inputs are unchanged (`_held`, kv `render:<id>:pages`: the SHA-256 of what each viewer and
    harmonica page was built from; a page with none noted is kept and noted) is kept as it is; `caracole render
    --redraw` takes this design (`accept`), `--not-now` notes it declined (test_render_design.py). A songbook's
    songbook.html is held so too (songbook.py `_make_files`' `hold`, its record's `held`: its inputs but the assets;
    the phone's SongbookPagesImpl alike); its PDF and .cho, chordpro's, follow their inputs as before.
  - **Several songs at once** (page_workers.py; tests/test_render_workers.py): a pass over 16 songs or more builds
    its pages in up to 6 processes of its own, one a core, several songs in hand (`_Hand`), each begun and then
    finished in the pass's order (`_Turn`: `begin`, `then`, `page`).
    - One thread has the database, the lock and the library's files: a worker is given all a page is built of,
      pickled, and answers its text. So what a page is built of is read as its turn begins, never in `build_viewer`.
    - What it writes, records, counts and logs is what it is with none (`workers=0`, a few songs', one core's): a
      call a worker can't make (it raises, it dies) is made again in the pass, whose error it then is.
    - Whatever a page is built with is plain data and functions a module names, which pickle; anything else costs a
      pass its speed alone.
    - Stopped (Ctrl-C, a bug), it puts and records the pages already built and leaves the others as they were.
  - **First steps**: `render_all` puts lyrics on a chart made before `heard` was kept (sheet_lyrics.py
    `lyrics_onto_sheets`), then lays a sheet that keeps it out again over other words (`relay_onto_sheets`, its
    `between`), both counted in `RenderStats.given`, then renders as ever, those songs' PDFs and pages with the rest.
  - **Chinese sheets**: a Chinese sheet's (`page.written_script`) in Simplified characters, and in Traditional ones
    beside it, `songs.TRADITIONAL_PDFS` (`sheet (Traditional).pdf`, `sheet (auto, Traditional).pdf`).
    - `_render_traditional`, kv `render:<id>:trad`, gone with its sheet's Chinese.
    - The printed text converted as the viewer converts the page (`hanzi.chordpro`, `_in_script`), the .cho as
      written.
    - An export in the characters its viewer showed, `trad=1` (`export_traditional`, its label ", Traditional").
    - songbook.py's `songbook (Traditional).pdf` for a songbook with a Chinese song.
  - **The record of what the sheet plays** (`_note_progressions`, progressions.py below) is read from the text the
    page is drawn from (`viewer_text or text`: an auto sheet's from a video without its credit's line), so that each
    section's part (`at`) is the page's (test_render_all.py
    `::test_an_auto_sheet_from_youtube_records_its_parts_as_its_page_draws_them`, which pins that the page and the
    record agree, not the change: the credit's line never makes a section of its own).
  - **Kept versions**: a viewer page alone for each version kept beside the sheet, `version-<tab>.html` from its
    `.json`, with no Export PDF (an export is the one's), recorded in `render:files:` and dropped once the version
    leaves.
  - **Harmonica tabs**: a page for each harmonica tab kept, `harmonica-N.html` beside its `.txt` (how, below),
    recorded in `render:files:` and dropped once the tab leaves or its text is gone (test_render_harmonica.py,
    test_viewer_harptab_browser.py).
  - **What every viewer of the song carries**:
    - `versions`, `sheet_versions.as_data` with `sheet`, the one's provider, `pinned`, whether a `[pin]` chooses it
      (`sheet_versions.sheet_pins`, what `caracole versions --clear` takes out), and `this` on each entry, true on the
      page's own, and `coverage`, the share of the lyrics it has (none unknown);
    - `kinds`, right after it, what else the song keeps to play from, as its library card names it (`_kinds_data`):
      its sheet's kind (`sheet`, `ukulele`: `sheet_versions.sheet_kind`) and page, then its Guitar Pro, text tab,
      harmonica, game music and score files, a group a kind in the card's order, each item's label with its source as
      `icons.SOURCES` names it ("Guitar Pro 1 · gtptabs", none for the inbox), a Guitar Pro file's `browser` and
      `download`, a harmonica tab's `page` (`_SCORE_FORMATS`, library_page.py's, test_render_kinds.py); none on an
      auto sheet beside a human one;
    - `guitar`, the song's kept Guitar Pro files caracole serve shows in the browser (`inbox.guitar_files`),
      linked from its version list's Guitar Pro group, or, on a page whose list has none (an auto sheet beside a
      human one), from the settings' Guitar Pro tab row (page.py `lists_guitar`);
    - and `sung`, its data's last member, the song's timed lyrics (`_timed_lyrics`: its stored LRC, lyrics.py
      `synced_lines`, read once a song; none for lyrics that can't be read) matched to that page's own lines
      (viewer/sung.py), on sheet.html, sheet (auto).html and each `version-<tab>.html` alike; none where they meet too
      few lines. Except that an auto sheet made over a transcript (its version's `raw["lyrics_source"]` is
      `"transcript"`) lights by that transcript's LRC, `raw["transcript"]` (`_auto_sheet`, `_Sheet.timed`), and no other
      page does: the song's own lyrics stay none while they're missing. Remade over a site's lyrics, the sheet loses
      the keys and lights by those.
  - **Exports**: `render_version`, an export: the PDF in a viewer's version of the sheet `export_viewer` names, the
    human one else the auto one, on the instrument its `inst=` names (`export_version`; `sheet (A Major, piano).pdf`),
    while `sheet.pdf` is the guitar's (`on_the_guitar`).
    - Listed under PDF exports in its line's ⋯ on index.html, where Sheet versions lists the UG versions kept beside
      the sheet (`sheet_versions.in_library`, library_page.py `_versions_data`).
  - **The song's own version**: `own_version`, the song's own on one of its sheets, overrides.toml's `[version]`:
    - kept by the key it plays in, as Make this my version writes it (`ExportSheet.entry`, `key=Gm&mode=dorian&capo=0`:
      the key of the shapes in the mode the sheet's chords are read in, a mode only where one was chosen, shapes by
      their frets);
    - which each sheet takes by a songbook setting's rule, its chords read in the notes of its own key, so a replaced
      sheet plays in that key, and one that reads the same chords in the relative key, or names the parallel one for
      them (`version._fitting`), plays them;
    - or, written before, a `t=` move from the sheet, which Make this my version, asked again, keeps by its key.
    - `own_versions_upgraded`, at the start of `render_all` and `render_songbooks`, rewrites once
      (kv `keys:own_versions`, through `overrides.add_version`) an entry kept by a major letter alone on a sheet now
      read minor, in the minor key that plays it where it did.
  - `version_pdf`: `render_version`'s PDF as bytes, made in a private folder and written nowhere (caracole serve's
    Export PDF, a download).
  - **The chordpro plumbing songbook.py shares**:
    - `run_chordpro`, a run's errors as `RenderError`s;
    - `private_dir`, the 0700 folder chordpro works in;
    - `pdf_font`, the font a text needs;
    - and `written_entry`, the one reading of a file written's record.
- **pdf_text.py**: each PDF's own text.
  - `names`: the theory edition's chord names: each chord and its numeral, or the numerals alone in a chart with no
    diagrams, with a legend from `harmony.glossary`.
  - Its two columns end level, at a section, by `line_heights` and `column_height`: chordpro's layout in caracole's
    style, chordpro-style.json's sizes and the PDF fonts' widths (pdf_fonts.py), which test_render.py pins to the
    real chordpro's pages in the built-in fonts and in Adwaita's.
  - On another instrument, a version's text with a song config of its own, `##config: json`:
    - `instrument_config`: a ukulele's `tuning`, so its four strings take each `{define}`; the piano's keyboard,
      `KEYBOARD`, a `{define: X keys …}` of the viewer's first position, `version.define_keys`;
    - the harmonica's harps and each chord's holes (harp.py `header_line`, `play`), the winds' scale (a whistle's
      after the keys it plays well in, from its key: `variant`, `instruments.easy_names`), or the handpan's notes and
      each chord's on it (handpan.py `pdf_lines`), in place of diagrams;
    - the instrument named with its variant or its pan (`instruments.named`: "Tin whistle in C", "Handpan D Kurd
      10");
    - the instrument and its folded capo under the title;
    - the rows of diagrams `column_height` counts read from that config.
  - One chordpro run draws one number of strings, chordpro 6.050.7's tuning being global, so a songbook draws its
    most common one and writes the others' shapes as frets, `diagrams=False`.
- **viewer/**: sheet.html, songbook.html, and:
  - **version.py**: a viewer's version applied to a sheet in Python, and where a key plays a sheet.
    - `Setting`: key, mode, capo, instrument.
    - `in_setting`: the setting's key as the key of the shapes played (on an instrument with no capo, the key it
      sounds in), its mode and capo.
    - A `Version`'s `inst`: the viewer's `inst=`, which `apply_version` shapes for (a ukulele's frets, the piano's
      keys, none for the harmonica and the winds) and `played_key`, `version_label` and `played_label` fold the capo
      in for ("A Major, piano").
    - `KeyVersion`: a `[version]` kept by its key, its swaps and shapes by their chords' names: `key_version` reads
      one, `version_entry` writes one, `in_key` plays it on any sheet.
  - **harmony.py**: what each chord does in its key on top of theory.py:
    - Roman numerals, relations, families, glossary lines, chord tones, solo scales;
    - progressions named from its `CATALOGUE` (each row with its source; a row of `_LOOPS` from any of its chords,
      the others from their first; a cycle a section plays whole, or `contains`, the ones played within a longer
      section, within each pass of one played round) and their endings;
    - a section's repeats folded round a pass that varies them (`_fold`);
    - `progression_key` for searching, `name_of` and `read_typed` for numerals typed.
  - **harmony_tables.py**: its answers as the tables a viewer's data carries, per mode, each text naming notes
    written for every transposition, for viewer.js to look up.
  - **strum.js**: a chord's shape strummed in Web Audio, `window.caracoleSound`, each instrument's voice.
  - **screen.js**: the screen's choices kept for every viewer page (the theme, the minutes the screen stays on), the
    key map (`keys`, below) and the screen kept on (`awake`, below), `window.caracoleScreen`, inlined in the head of
    every viewer page (`_page`'s `head_scripts`, the Kotlin frame's
    `headScripts`), so the theme is the page's before its body is drawn; at start-up it touches the root, the address,
    storage and the navigation alone, and what needs the body waits for DOMContentLoaded or reads what the page's
    script gave it (it looks up no element of its own, test_viewer_theme.py; at key time it walks the sheet's lines it
    was given; it listens to the page only once `awake` is called); no script guards it.
  - **overlay.js**: the rail of a wide screen, Guitar (the necks), Harmonica (the circle of fifths, the key on the
    harp chosen, each chord's holes, the slim bar) and, on a sheet with a key, Harmony (the page's own pane, viewer.js
    `harmonyPane`: the key's neck, each progression with its parts as chips), and narrower the phone's sheet,
    `window.caracoleOverlay`, which viewer.js and harptab.js draw with what they look up.
  - **harp.py**: the Richter harmonica:
    - its layout in every key, positions by Wikipedia's circle-of-fifths numbering;
    - the overlay's tables by steps above the tonic (`ring`, `holes`, `key_scales`, `outside`, `chord_steps`);
    - the chords a harp plays (`play`: whole, as its triad, a minor substitute, or not);
    - and the harps for a song (`choices`, `header_line`), ranked by one rule in one place (`candidates`,
      `CHORD_FIT`, `TONIC_WEIGHT` and `ranking`): a major key's 1st position, then its 2nd, the owner's; any other
      mode by the chords each plays.
  - **winds.py**: the flute's and the soprano recorder's fingerings (baroque and German), a melody's octave (`fit`),
    a key's scale and a chord's notes as they read them.
  - harp.py and winds.py, each with its `tables` in a viewer's data, for **winds.js**, which registers the Harmonica,
    the Flute and the Recorder with instruments.js:
    - the harmonica's line in the header's facts (Harmonica: the harps for the song), a chord's holes on the card and
      the strip, its settings row (a harp of the line chosen, each chord on it, the song's `harmonicaTabs` linked);
    - the winds' fingerings of a chord's notes and their row (A–G or Do–Si, the recorder's baroque or German, the
      key's scale);
    - the notes heard in strum.js's `reed`, `flute` and `recorder` voices.
  - **instruments.py**: the instruments the viewer draws chords for, `INSTRUMENTS` (guitar, ukulele high and low G,
    baritone, piano, harmonica, flute, recorder: tuning, capo or none, where its shapes are, easy keys):
    - the ukuleles' shapes from chords-db (voicings-ukulele.json, filed by the guitar's keys, the baritone's a fourth
      lower);
    - the piano's computed (`piano_positions`: root position and two inversions, the right hand alone in C4 to B5, a slash chord's bass under it where it fits);
    - `chord_shapes`, what the viewer shows a chord on one;
    - and version.py's `for_instrument`, the capo folded in on one that takes none.
  - **instruments.js**: their box and keyboard and `window.caracoleInstruments`, where another instrument's script
    registers its drawing, a line of the header's facts and a settings row.
  - **sung.py**: the song's timed lyrics (an auto sheet over a transcript: that transcript's) matched to the sheet's lines, the data's `sung`, `[[ms, n or null], …]`
    (`sung_lines`; n indexes page.py `_drawn_lines`, the lines `pinyin` reads):
    - top to bottom, the most lines paired, each as early as it can be: a chorus the sheet writes once lit the first
      time alone;
    - two lines meet by `line_key` (normalize.py `name_words`, accents, case and punctuation folded; a line that
      holds Chinese by its pinyin first, `romanize`, as coverage.py compares: either script, 妳 for 你, a tabber's
      spaces) at rapidfuzz's `ratio` `LINE_MATCH` (80) or more, rapidfuzz imported in `sung_lines` alone, pypinyin
      only for a line with Chinese;
    - fewer than `MIN_LINES` (4), or than `MIN_SHARE` (half) of the sheet's lines with words, lights nothing (None);
    - a time from 0 to under `MAX_SECONDS` (a day) alone, `round(seconds * 1000)` half to even.
- **songbook.py**: songbooks.toml: a song is a string, or a table with its own `Setting`, `instrument` and its
  `variant` (a whistle's key) among its parts (`caracole songbook set --instrument`, `--variant`, the Songbooks
  tab's chip; `_run_strings`, the strings its PDF draws); a variant its instrument lacks is refused in words, and a
  songbook unit naming one this caracole doesn't know is left by a sync (R9).
  - `SongbookSong`, `Songbook.songs`, `.texts`.
  - `set_song_setting`, and `with_capo`, the capo a key or a mode `caracole songbook set` gives plays at now, so a
    replaced sheet keeps the key it sounds in, and `on_instrument`, the key and capo `--instrument` alone takes to
    keep the pitch, songbooks.js's menus' rule.
  - Its files play each song through `apply_version`, never chordpro's `{transpose}`, where `in_setting` puts it,
    the rest the song's `own_version`.
  - `plays_in`: that in words, "key unknown, as written" for a sheet with no key that a setting or the song's own key
    can't take.

### render: a harmonica tab's page

`harmonica-N.html` comes of `_render_harmonica`, whatever came of the sheet's PDF:

- viewer/harptab_page.py `build_harmonica_viewer`, page.py's `_page` with viewer.css and harptab.css, screen.js in
  its head, and strum.js, overlay.js, layers.js, kinds.js, hold.js and harptab.js after its body.
- **Its version line and list**, the sheet's viewer's (page.py `_VERSIONS` after the artist line, `_VERSION_LIST`
  after the pill; kinds.js): render.py passes `versions=_on_page(listed, None)` (no `this`) and the song's `kinds`,
  its data's last members after `overlay`. The line names its kind and which of its kind's pages it is ("Harmonica ·
  Tab 1 of 2", kinds.js's `hereIn`), its icons the sheet's; the list's Chords group the sheet's, none of it this
  page, and this tab ticked in its group. harptab.js attaches it with its `"list"` layer (`openLayer`, `closeLayer`,
  `inSight`), `carry` the screen's choices as the ‹ back to the sheet takes them (`screenChoices`), `sheetPath` the song's
  sheet's path in the library, none for a song with no sheet, so served its versions are kept and chosen on the
  song's sheet; on a phone the list docks (`.top`, `data-dock="version-list"`), from 900 px a popover
  (test_viewer_versions.py's section "a harmonica tab's page", test_render_kinds.py).
- **harptab.py reads the tab**, its holes over syllables in the sheet's `.s` columns:
  - a notation is data (`Notation`, its `Symbol`s: a mark, its meaning, before, after, around or between holes;
    `PRESETS` signs, brackets, letters, signs after, barrett, the commonest first);
  - its tokenizer compiled from it (`scan(notation=)`);
  - the tab read under each candidate and the best kept by Q = P × T (`read`, `Reading`: the share of its lines of
    holes explained, times the share of holes `harp.hole_note` plays; ties to the commoner, `MARGIN` for a less
    common one, `TAB_Q`);
  - a legend of `SYM = meaning` lines one more candidate and a weight, never an order (`legend`, `LEGEND_WEIGHT`);
  - the harp chip harptabs.com's page names (`inbox.HarmonicaFile.harp`, `parse(harp=)`: Chromatic is the text as
    written, Diatonic one more candidate, `STAR_BENDS`);
  - `DOTS` where a dot comes before a hole;
  - `parse(notation=)` a reading pinned, drawn whatever its Q (`pinned`, a pin of overrides.toml's `[harmonica]`: a
    preset, "legend", or a table, `check_spec`; `readings`, every reading weighed, best first, `spec_of` the pin of
    each);
  - what a notation can't read: a group of kind "unread" in place, never dropped;
  - the tabber's words in a line of holes: one of kind "words" (`Scan.prose`, `Scan.explained`: a row with its words
    aside, `is_row`);
  - a row under `ROW_TRUST` (`Row.trusted`): its text as written; a tab not `Tab.readable`: all of it;
  - a row's words: the line by it no section's name (`_is_label(beside_row=)`: "End of the road" is sung) and no line
    of holes (`Scan.holey`), the line above it in a tab whose words above fit its rows better, syllables to holes
    (`_above`, `Row.above`);
  - the page's "Read as" line: `Reading.symbols`, none for `Reading.standard` (harptabs.com's own key, guessed: its
    familiar legend), its source a link served to caracole serve's `/harmonica` (harptab.js; a standard tab's or one
    shown as written, "Change how it's read" at its foot).
- **harpfit.py** chooses the harp it starts on, with the record by the sheet's chords, else the tab's words,
  harptabs.com's key, the song's key, a C harp, `Choice.why` (`tabs_harp`, the record's or the words', the overlay's
  "the tab's", which `_tab_harps` gives the sheet's viewers, page.py `harpTabs`).
- **Its overlay**: Harmonica first, its harp the page's both ways, Guitar the sheet as written, harptab_page.py
  `_overlay_data`.
- **The bar**: the bar's harp −/+, Notes, a hole tapped and a line's ▶ in strum.js's reed voice, every note looked up
  in harp.py's `hole_tables`.

### todo

- todo.py: `_todo.md`; its Artists to find on Ultimate Guitar gone once UG's artist directory has read every listing
  whole, and meanwhile only the artists whose listing it hasn't (ug/directory.py `index_state`, `letter_of`).
- library_page.py: `index.html`.
- library_assets/.
- songbook_section.py: its Songbooks tab's data.
- song_sites.py: which sites have each song, had nothing or weren't asked yet: its card's marks, rows.js
  `siteMarks` (card.js `sitesOf`).

### backup

- backup.py: a whole copy of the database, `VACUUM INTO` on the run's connection, into `state_dir/backups/`.
  - Checked by `PRAGMA quick_check` before it takes an old one's place.
  - The newest `KEEP` (3) of each label kept (the nights', a merge's, a sync's); none made and none deleted without
    room (`needed`, `Skipped`).
  - The one step that waits for a run no step of which failed, and a copy failing its check fails the run.
  - `caracole backup` (commands/backup.py) makes one by hand, and `index merge` one before it changes anything.
  - `caracole backup --delete NAME` and `--delete-all` delete copies at the owner's ask (`backup.delete`, under the
    lock): a copy's name alone (`_NAME`), a regular file of the folder opened with `O_NOFOLLOW` (the folder too), no
    link followed or deleted; any other name deletes nothing (`NotACopy`, exit 1).

## Each step's report, and the log

- Each step returns a `report.StepResult` (what it did, counted; the songs a provider's error left, with the error;
  what needs the user), which report.py turns into the run's summary on stdout and ntfy: a new step plugs in by
  returning one.
- The log goes to stderr, set up once by the root callback (logs.py: `-v`, `-vv`, `-q`, journal priorities; under
  systemd, the information of `JOURNAL_INFO`'s loggers too at the default verbosity: page_log.py's, pipeline.py's
  step lines and `caracole.progress`'s; `logs.level`; `clears_first`, a live line taken off stderr before a record).
- While it goes, the run says where it is (pipeline.py `_run`): "[6/19] lyrics" as a step starts, "[6/19] lyrics:
  <status> (1 min 2 s)" as it ends, one line for a step that doesn't run; between them its `Ticker` (progress.py,
  `StepContext.ticker`) says how far the step is, its last word the unit's status line (`_last_word`).

## Shared by the steps and the commands

| Module | What for |
|---|---|
| config.py | caracole.toml and directories, and no secret (ntfy is a topic's URL alone); `name`, what the pages call the library (`Config.library_name`: else its folder's name); `[ug_directory]` (`DirectoryPolicy`: UG's artist directory's concurrency, delay and budget, politeness that never crosses to the phone) |
| index_transfer.py | `caracole index export` and `merge` (below) |
| catalogues.py | `caracole index publish DIR`: every site's index as one public gzip, `indexes-s<schema>-<UTC minute>.sqlite.gz`, its sidecar `published.json` and the Keep rule (`name_for`, `read_name`, `publish`, `kept`), each step told as it goes (`Progress`: the export, each table's rows by `index_transfer.export`'s `copied` and `omitting`, the check, the gzip's bytes read), which commands/index.py's `_Publishing` says through progress.py's `Console` (a terminal's live line at most four times a second, a journal's line a quarter); `index_transfer.PUBLIC_OMIT` leaves out the database's path and LaCuerda's search rows, and a file holding a path of this machine is refused (`_no_paths`: a value with this config's folders, the home folder, the database or `/nix/store/` in it, or beginning with a machine root, `ROOTS`; a name that merely begins with "/" is a site's); a clock that reads earlier than the last file's minute is refused too (`publish(after=)`, the sidecar's last publication), which `--force`, passing the rows' guard alone, never passes; the Keep rule's publishing schema is the higher of the uploader's and the newest the names hold, so an uploader built before a schema bump never prunes what a service after it keeps |
| peer_sync.py | two caracoles compared and synced, unit by unit (below) |
| canonical.py | canonical JSON: one text, so one digest, for a value in Python and in Kotlin (`dumps`, `digest`, `read`, `stored_hash`; docs/superpowers/specs/2026-11-03-canonical-json.md); the standard library alone |
| peer_push.py | a push: the units another caracole (the phone) gives this one, staged by caracole serve, taken by `caracole peer take` (below) |
| peer_file.py | a library in a `.caracole` file: `caracole peer export` writes one, `caracole peer import` syncs with one (below) |
| peer_import.py | a file to import, staged part by part in `state_dir/peer/import-<id>/` (peer_file.py, below) |
| politeness.py | the settings the computer gives the phone at a sync (`settings_document`: caracole.toml's name, the user agent, each provider's switch and lookup settings, `[match]`, `[rank]`), never its politeness (Two caracoles, each its own politeness, the root AGENTS.md); the standard library alone |
| service.py | whether this machine runs caracole as a service (below) |
| db.py | the schema, migrations, `kv`, `savepoint` (atomic writes on the autocommit connection); an upgrade, and a wait for another caracole's, said on the progress log (`caracole.progress`, never under -q) |
| http.py | `PoliteClient`, robots rules, cached answers (`stale`, `read_once_more`; `cached` and `CachedAnswers` read the cache alone, sending nothing); `ParallelClient`, PoliteClient's rules with several requests in flight (`get_many`; each request cleared one at a time under a lock, `_claim`; the events held and drained into the caller's thread, `drain`): UG's artist directory's alone; `watching`, a hearer of each request this process's clients ask for (`Ask`: sent with its status or error's kind and ms, or read from the cache), which `caracole --asks` (cli.py, hidden, caracole serve's runner's) prints as progress lines for the Journal's debugging files |
| health.py | cooldowns, `events` |
| normalize.py | keys, pinyin, `name_forms`; `name_words`, `holds_run` and `PINYIN_PARTIAL_SCALE`, Chinese in pinyin only as whole words, for search.py and lacuerda_index.py |
| song_names.py | the artist and the title a free text names, the one parser of it (below) |
| inline.py | what a page holds inline: a script or a style by its hash, a JSON data block; the standard library alone |
| video.py | a video file's sound, taken out with ffmpeg for the audio store alone (`sound_of`, its docstring the rules: codecs copied or made FLAC, one cut short refused, one run at a time, killed at its time or once its client is gone); its folder in the cache (`folder`, `sweep`); `programs` None with no ffmpeg |
| pdf_fonts.py | the fonts every PDF is set in (below) |
| page_log.py | the library page's line in the log, one a build (below) |
| page_icon.py | caracole's logo (docs/logo/) drawn in SVG, its black and its copper traced by docs/logo/trace.py: every page's tab (`LINK`, a `data:` URI for a page's head; `SVG`, caracole serve's `/favicon.ico`) and bar (`mark`); the standard library alone |
| library_name.py | which library a page shows (below) |
| overrides.py | overrides.toml (`[harmonica]`: a tab's reading pinned, `add_harmonica`, checked by viewer/harptab.py `check_spec`; `[lyrics]`: the name a song's lyrics are asked under and the record picked, `LyricsPick`, `LyricsRecord` (`site:id`, a site of `LYRICS_RECORD_IDS` and an id of its shape alone), `set_lyrics_name`, `set_lyrics_record`) |
| ug_urls.py | UG's addresses as an address bar shows them, the one reading of them: overrides.py's (`ug_path`, `pin_url`, `artist_page_address`) and a pasted link's (`read_link`), which library.js's `ugLink` mirrors (helpers/ug_links.py's shapes); the standard library alone |
| library.py | song folders, safe file access in the synced library |
| download_names.py | the name a kept file downloads under ("Eagles - Hotel California (2).gp5"): web/app.py's `Content-Disposition`, the `download` of index.html's and the viewer's links; the standard library alone (the viewer imports it) |
| notify.py | ntfy |
| mpeg_frames.py | an MP3's length counted from its frames (`count`, `counted_length`), for one whose first frame names none (no Xing/Info frame count, no VBRI), where mutagen and libsndfile guess the size over the first frame's bitrate: ID3v2 at the start, ID3v1 and APE at the end left out, junk between frames (and within `FIRST_WITHIN`, 64 KiB, after the ID3v2 tags) passed over, each frame's samples over its own rate (a stream that changes its rate, version or layer counted through), about 0.4 µs a frame (4 ms for a four-minute CBR song); music.py `read_audio` and audio_store.py `_read` take it in place of mutagen's (`scan_music` once a file: kv `music:frames`, `FRAMES_KEY`, each headerless MP3's length by its path, size and mtime, the files gone leaving it), autochords/audio.py `load_mono` checks libsndfile's decode by it; the standard library alone |
| site_index.py | a site's sitemaps into a table, resumed across runs; one that answers cut short, before its closing `</urlset>` or `</sitemapindex>`, an error that leaves the table as it was, never fewer rows |
| stamps.py | how caracole stores a time and shows one (below) |
| provider_pass.py | one song at a time through a provider (`each_song`, `PassStats`): the lyrics, LaCuerda, gtptabs.com and YouTube passes share its ladder of errors that are never misses, and name the songs an error left (`failures`); each song read again before its turn (`as_now`, `again`), and what a pass holds of overrides.toml after a hand-over (`Reread`) |
| keys.py | a song's musical key and where it came from (below) |
| removal.py | `caracole remove` and the web page's Remove; the tombstones it leaves are songs.py's |
| audio_store.py | the audio files you give caracole for a song, in `state_dir/audio/` (0700, each file 0600): an upload staged by its 16-hex id (`stage`, `staged`, `drop`, `sweep`, one no job names at a time), a song's own `<song id>-<sha256 16 hex><ext>` (`keep`, `uploaded`; its digits read from the name, `given_sha16`), what no song names deleted (`tidy`, the scan step's), and one the owner takes back (`let_go`, `caracole audio --remove`); what any song's recording is called (`recording_name`); the format from the bytes (`sniff`, `FORMATS`), then mutagen's read, imported inside (a file of your own's too, `examine`), an MP3's length its frames' where its first frame names none (mpeg_frames.py), the 30 minutes judged by it, a song gone a refusal of `keep`'s; an upload always wins, the owner's decision of 2026-11-25: `keep` replaces a purchase (its file in Music/ stays) or YouTube's audio, and `music.scan_music(uploads=)` links no purchase over it |
| sites.py | the library page's Sites tab's data (below) |
| progress.py | a command's output: a live line on a terminal, plain lines elsewhere, fitted in display columns of the stream's own width; `Ticker` (`ticker()`), what long work is doing as it goes: a live line on stderr on a terminal at the default verbosity alone, off for good once a write fails, a `caracole.progress` line a minute, the unit's status line (`systemd_status`, sd_notify `STATUS=`, where `$NOTIFY_SOCKET` is set); `Requests`, a client's requests against its budget (`make_client(ticker=)`, `make_youtube(ticker=)`, its runs with no time left); `Counted`, work of a known size (`directory_pass(progress=)`, `render.rendering`); a staged job by hand (`caracole transcribe`, `youtube --sheet`) its long stages' running details on one (commands/get.py `_Lines(ticker=)`, none with `--progress`, nor for `caracole get`); they only count, never pace |
| staged.py | a job of stages over one song, each reported as a lookup's stages are, run in order under the lock as asked for now (`StagedRun`: `_run`, `stage`, `_fail`, `_after_a_lookup`, `_song_again`, `_refuse`; the stages both jobs end with, `_autochords_sheet`, `pdf`, `pages`; `StagedResult`; the command's last lines, `_common.staged_end`): youtube_sheet.py's (and audio_sheet.py's, a subclass of its), transcribe_job.py's and lyrics_pick.py's (`_audio_length`, the song's audio's length, theirs) |
| progressions.py | each song's progressions (below) |

### index_transfer.py

- `caracole index export` and `merge` (commands/index.py).
- **Export**: every site's index (`SITES`: its tables and the kv records of its progress) into a new SQLite file, in
  one read transaction, with its `caracole_export` table (format, schema, sites).
- **A partial export** (`export(have=)`, `POST /peer/index/newer`: the phone's take of the computer's indexes alone;
  a `peer sync` between computers and `.caracole` files keep whole exports): for an asker that says what it holds
  (`read_have`, data from another device: `Have`, its record of each sitemap it holds but its `checked_at`, and
  `since`, the computer's own `exported_at` of the last export of its the asker merged, null for none), each site's
  sitemaps (LaCuerda's listing pages) whose record differs from the asker's or that it lacks, each with all of its
  rows (`SITEMAPPED`, by `_unchanged` over the site's fields: a site_index.py record's etag, date, rows and keys;
  UG's etag, date, rows and `indexed_at`, its record having no keys; a listing page's etag, date, rows, pages, total
  and `gone`), LaCuerda's artist pages' and search's rows whole (no time), the rows of the tables read a row or a page
  at a time (`_TIMED`: UG's artist pages' tabs and directory, harptabs.com's artist pages, gametabs.net's game pages,
  iReal Pro's forum's thread pages, each page with all its tabs or charts) read or seen at or after `_bound` (`since` less `SINCE_MARGIN`, an hour, for a read
  stamped before an export's snapshot and stored after it; and earlier, to the earliest time of their rows, for each
  merge here since that took rows of those tables, kv `index:arrived`, `ARRIVED_KEY`, this side's own: a phone's
  pushed pages, another caracole's, a file's, whose times are another clock's; every row with no `since`: a
  catalogue's stamp is no bound), and the kv records whole; META's `partial` says what it was cut by (`{site:
  {since, from, same}}`). `merge(arrivals=)` notes the arrivals (kv `index:arrived`, at most `ARRIVALS_KEPT` a site,
  the oldest two made one); the phone, which makes no export, and the corpus's merges note none. An arrival reaches a
  phone only once its gate opens (the computer's `newest` for the site later than what the phone holds, the phone's
  `newerThere`), as before partial exports. A `since` later than this side's clock as it exports is none (every row,
  once). Times are compared as text, as the merge compares them (`_TIMED`: UTC "Z" stamps; one of another offset by
  its digits). The risk accepted, for one owner's NTP-synced computer: after its clock steps back by more than
  `SINCE_MARGIN`, pages stamped between the stepped-back time and the cut less an hour reach the phone only once read
  again. `read_have`'s count (`HAVE_SITEMAPS`) never refuses a body the route's 1 MiB lets through (a sitemap named
  in 6 bytes at the least), so its 413 is the one size refusal.
- **Old and new together**: a merge takes the sites it knows of a file's META `sites` and leaves any other's tables
  alone (the phone's 1.0.1 alike, which the catalogues job says as a site it doesn't read), so a site joins `SITES`
  with no schema bump; a phone gives a site's pages only to a computer whose `GET /api/sync/indexes` names it
  (core.sync's `given`), as an older one's `check_pages` refuses a file holding tables it doesn't know.
- **Merge**: such a file into the database under the lock:
  - refused whole (`TransferError`, status 2) for another schema or other columns, or META `sites` that aren't a
    list of names (the phone's merge alike; `POST /peer/index` then 400, the file unstaged), its words naming a copy caracole
    keeps (a sync's download, a staged export or import) as the file it is, never by its path, wherever they reach the
    Journal or the Sync sheet (`refusal_words`: "The other side's file of site catalogues", "The file", "The file of site catalogues");
  - else per site what the file read more recently:
    - a sitemap or LaCuerda listing page by its record's time (UG's rows upserted as a refresh stores them, its new
      tabs' songs marked); a site_index.py sitemap or a listing page whose record differs only there (a re-check
      found it unchanged: its etag, date, rows and keys alike, or a listing's etag, date, rows, pages and total,
      `_unchanged`) its record alone, no row written and no site of a sync's report;
    - of a partial export, a sitemap its META's `partial` says it left out (`_left`, refused whole when it can't be
      read) never read as gone: neither its rows nor its record taken unless the database's record says it holds
      those rows already (`_held`; the phone's Merged.unheld names the others, after which the sync records nothing
      as held);
    - harptabs.com's artist, gametabs.net's game and iReal Pro's thread pages by `read_at`; iReal Pro's playlist
      forums' records (kv `ireal:forums`) each by its `read_at`, never back;
    - UG's artist pages' tabs a row at a time;
    - UG's artist directory (`ug_directory`): a row seen later in a listing (`seen_at`) its listing columns, a page
      read later (`read_at`) its read columns, a listing's round in kv `ug:directory:letters` where it got further
      (`_round`: its last whole read, its round's start, its next page), never back; no row is removed;
    - LaCuerda's artist pages and search rows only where the database has none;
  - progress records move on, never back;
  - backed up first (backup.py, `before-merge`) only when a row changes (one that moves records alone makes no
    backup, the copy being there to undo rows), so a second merge writes nothing;
  - each index's `ensure_current_keys` after, whole where the file's keys record differs;
  - its progress, `merge(progress=, backing_up=)`, which the phone's merge mirrors: `progress(site, action, done,
    total)` once before it plans (`("", PLANNING, 0, sites)`), and once anything changes, `backing_up()`, then
    `(site, "", i, sites)` before each site, one that changes nothing too, `(site, noun, 0, n)` before each action,
    and `("ug", UG_TABS, rows taken, rows)` after each chunk of UG's sitemap rows, a statement for each `UG_CHUNK`
    (50,000) by `tab_id` range, in one statement's order and savepoint, so its rows come out the same (the index
    corpus with `UG_CHUNK` 1 unchanged); `MergeWords` the words (`peer sync`'s and `peer import`'s with `held`, the
    sites this side holds rows of, `held()`, and `there`: "gtptabs.com · 1 sitemap newer in the file", UG's "… tabs
    checked"), commands/index.py `Merging` where they go (`index merge`'s stderr or `--progress` detail; `peer
    sync`'s and `peer import`'s `index` stage), stderr's by the ticker's rules (`merge_console`: `progress.live_here`,
    quiet at -q; a live line taken off before a log record, `logs.clears_first`; any write that fails, a broken pipe,
    a terminal gone, a stream closed, the last it tries).

### peer_sync.py

- Two caracoles synced: `caracole peer diff`, `sync`, `pull` and `new-id` (commands/peer.py); the design is
  docs/superpowers/specs/2026-10-31-phone-server-sync-design.md.
- **Units** (`library_state`): a library cut into units, each taken whole:
  - `song/<key>`: its names, decisions, versions, kept files' hashes and every overrides.toml entry about it
    (`overrides.song_entries`: `SONG_TABLES`, and `SONG_LISTS`, `[ignore]` and `[no_review]`, as `true`);
  - `removed/`, `songbook/`, `alias/`, `artist_url/`, `block/`;
  - never what caracole makes of one, nor what a lookup finds again.
- Each unit's `digest` is its canonical JSON's SHA-256 (canonical.py's `digest`), a version's raw record and a song's
  lyrics hashed canonicalized (`stored_hash`), so the phone's Kotlin gets the same digest of the same record.
  - A version's raw record is hashed without what `VOLATILE_RAW` names for its provider (`stored_hash`'s `without`):
    UG's ratings and votes, the owner's choice of 2026-11-03 ("Don't count them for the sync"); the version's JSON
    kept beside a UG sheet or tab (`sheet.json`, `tab.json`, `version-<tab>.json`) holds neither
    (ug/fetch.py `KEPT_WITHOUT`, the phone's `Slots.keepText` alike), so a tab read on both sides on two days is no
    conflict (`test_fetch.py::test_a_tab_read_on_two_days_is_kept_alike_and_is_one_song_to_a_sync`). A JSON kept
    before that holds them until the fetch keeps it again.
- **FORMAT 3** (`FORMAT`) is of every document a side answers (the state, a unit, a push) and of the base each keeps
  (`{"format": 3, "units": …}`): a base of another format reads as none, so the first sync after a format bump
  compares as a first sync (no shim). FORMAT 2's digests hashed UG's ratings and votes.
- **The state document** (`state_document`) says who its side is with the schema its database is at (`schema`,
  `db.SCHEMA_VERSION`, after `caracole`; `PeerState.schema`, an integer or none): a sync with a caracole of another
  asks for no index either way, before any download (`sync_routes.indexes_skipped`: `INDEXES_NEWER`,
  `INDEXES_OLDER`; the phone's `SyncEngine.indexesSkipped`), since each side's merge refuses the other's export; the
  units sync as ever. A state that says none is an older caracole's, its indexes asked for as before.
- **The song keys' rules**: units are named by identity keys, so two caracoles that key songs by different rules (a
  `normalize.KEY_VERSION` bump on one side alone) would read each song the upgraded side re-keyed as removed and a new
  one. The state document, the push document and a `.caracole` file's manifest say their side's (`key_version`), and
  one of other rules (`other_keys`, as `!=` compares it) is refused before anything changes, in `OTHER_KEYS`' words:
  `Peer.state` raises `OtherKeys` (`peer diff`, `sync`, `pull`: exit 1; the Sync tab's Test and compare: 409), a push
  is refused at `POST /peer/push` (409) and by `caracole peer take` (exit 1), a file at `read_file`
  (`peer_file.OTHER_KEYS`; the Sync tab's import compare 409, `peer import` exit 2); no base is re-keyed, and FORMAT
  stays 3. A document that says none is an older caracole's, read as before:
  the one gap, which closes only once both sides are updated.
- **Both** (`schema` and `key_version`, each side's state and a file's manifest): other key rules refuse the whole
  comparison as the state or the file is read (`Peer.state`, the phone's `PeerClient.state`; `read_file`, the
  phone's `SyncFiles.read`), so with both differing it is that refusal alone that is said; another schema alone
  leaves the units to sync and the indexes skipped.
- **Comparing** (`compare`): three ways, against the base.
  - The base is each side's agreements with that peer (kv `sync:base:<peer id>`: a digest or None, and when),
    recorded by `record_agreement` at the end of every pull, and merged with the peer's by the later
    (`merged_base`).
  - Whatever took it, what a take made this side's is recorded as agreed as that take ends (`record_taken`: each
    unit taken that this side now holds at the digest taken, or lacks as the other does, its kept answer dropped; no
    other unit touched, none agreed writing nothing), before anything after it: a pull or a sync with the peer at its
    clock as the take began, `peer take` with the pusher at the push's `at`, an import with the file's caracole at its
    `made` (`peer_file.record_taken`, of the units the file speaks for; none for an index export). So one stopped
    after its take (a give refused or cut off, the agree's read of the peer failing, a render that raises or is
    killed) leaves what it took agreed, and a later change on one side alone is that side's, never a conflict; the
    other side, which took nothing, records nothing, and `merged_base` reads this side's later record from either
    side. What a sync meant to give, and what any of them left, stay as they were; the command still fails
    (test_commands_peer.py
    `::test_what_a_sync_took_stays_agreed_when_its_give_fails_so_a_later_change_there_alone_is_theirs`,
    `::test_a_take_of_a_push_whose_render_fails_keeps_what_it_took_agreed_with_its_sender`). The same file imported
    again after an import killed so leaves its taken units out (`newer_than`: agreed at its `made`) and is refused as
    no newer only when nothing else is left to take; a "keep mine" the kill lost (kept at the agree) is a conflict
    again, so the file is still offered (test_commands_peer_file.py
    `::test_an_import_killed_after_its_take_keeps_what_it_took_agreed_and_its_file_still_offers_the_rest`,
    `::test_a_file_an_import_killed_after_its_take_took_whole_is_no_newer_the_next_time`).
  - A unit changed on one side is that side's; on both, differently, a `CONFLICT` (`decide`: as chosen, else
    `--prefer`, else left).
- **The remembered answer**: an import's "keep mine", kept beside the base (`record_kept`, `kept_of`: its `"kept"`,
  `{unit: [digest here, digest there, when]}`, at the file's `made`), since a file can't take this side's version.
  - `state_document(kept=)` carries those kept for the asker (`"kept"`, no member unless given; `PeerState.kept`),
    which `GET /api/peer/state` serves from sync-exchange on; `merged_kept` takes, a unit at a time, the latest of
    each side's agreement and kept answer, an agreement on a tie, the other's swapped.
  - `compare(..., kept=)`: a unit changed on neither side since is the chooser's (`KEPT_HERE`, `KEPT_THERE`), never
    a conflict asked again; changed on the chooser's side alone, the chooser's still, in the usual words; changed on
    the other side, whose version still lacks the one kept, a `CONFLICT` (`_since_kept`), never taken unasked: left
    by a sync with no `--prefer` and by the phone's unattended one (`Conflicts.LEAVE`).
  - An agreement (`record_agreement`, given each side's whole state) drops the answer of each unit it agrees on,
    both sides' alike or both lacking it, and a base with none is written as before.
- **Parts** (`PARTS`: library, songbooks, indexes; `part_of`, by a unit's kind; no unit is of the indexes):
  - `in_scope` keeps a unit of a part asked for, or a song a songbook lists while the songbooks are (`listed_songs`:
    by any cut of an entry's "Artist - Title", `songbook.entry_keys`), which comes along to a side that lacks it and
    is never removed (a removal given, taken or asked, the library's, is left out);
  - with a file's `holds`, a unit the file lacks of a part it doesn't hold is never read as removed;
  - `change_of`: what each side did since the base (new, changed, gone); `names_of`: a song's names from its label.
- Both are written for the phone, `vectors/sync/kept.jsonl` and `scope.jsonl` (tests/test_conformance_sync_kept.py),
  which sync-core ports.
- **Ids**: each side's id is kv `sync:id`, made by schema 15 for every database, so caracole serve answers one
  without writing; `new_id` gives a copied database another.
- `Peer` is the other's caracole serve over HTTP, never a site.
- **Taking** (`apply_units`), under the lock: each unit read whole (`unit_document`) and refused when it is no longer
  as compared.
  - A song through its wanted.txt line and `sync_wanted` (the one way a song is added), then its record's
    `SONG_COLUMNS`, versions, kept files checked by SHA-256 (`song_file`), `CARRIED_KV`, lyrics files and
    `overrides.put_song_entries`.
  - A document whose digest checks out but whose shapes this library can't read is left, whole, in the same words on
    both sides (`_check_storable`, `_names_of`; SongTake.kt): a raw record that isn't a JSON object, match candidates
    that aren't a list of objects, a tab id that isn't text, a rating, votes or coverage that isn't a number, names
    beyond a song's or a duration past 64 bits, a carried record under another song's id (its key past the id
    neither empty nor `:…`); a songbook unit whose document's name keys to another songbook. An `ArithmeticError`
    leaves its unit too, never the take (take.jsonl's `shapes_unreadable`, `songbook_named_elsewhere`).
  - A song gone there is removed as `caracole remove` does.
  - A tombstone there whose song the owner settled here (given in a sync, kept at an import) is part of that answer
    (`answered_by_its_song`, on `decide`'s lists): neither taken nor left; in a sync the song given clears the other
    side's tombstone and the agree records both lacking it, and an import remembers its answer with the song's
    (`kept_answers`), so the same file is then no newer. Only while its song's difference is left unsettled (the
    unattended sync, no `--prefer`, a skip) is it left, `SONG_HERE` ("its song is here: its removal there is not
    taken"), never said taken, nothing agreed of it, and shown again at the next sync.
  - The songs the take respells as it writes a song's artist (`Applied.respelled`) come with their digest as it ended
    (`respelled_digests`, the phone's `respelledDigests`): `peer sync` gives one in its give at that digest (its push's
    `compared_here`, `--here`'s pull line), the change being the sync's own; any change after the take (a lookup's,
    once the lock is let go of, or in a hand-over between two pushes) still leaves it `CHANGED_HERE`.
  - `songbook.put_songbook`, `overrides.put_alias`, `put_artist_url`, `put_block`.
  - Then each command that takes (`peer pull`, `sync`, `take`, `import`), after a backup (`before-sync`), records what
    it took as agreed (`record_taken`, above), and renders the songs taken, the songbooks and the pages, songbooks.toml
    read once for the record and its agree (`_songbooks`).
- **Giving** a side what it takes, two ways: `caracole peer sync --here` asks the other to pull (`POST /peer/pull`),
  and `--push` pushes (peer_push.py `Pusher`), as the phone, which serves nothing to the network, always does. Either
  failing fails the sync (exit 1) before its agree; what its take recorded stays.
- **A push** (peer_push.py): `POST /peer/push/new` names the files its units keep by their SHA-256, `POST
  /peer/push/file` sends each one this side needs, `POST /peer/push` the document, checked against each unit's digest;
  then `caracole peer take DIR` takes its units from the staging folder as a pull takes a peer's, and deletes it.
  A push that fails after `push/new` (a file or its document refused, a network that drops) is let go of there at once:
  the pusher (`push_units`, the phone's SyncEngine give) posts `POST /peer/push/drop`, its own failure never hiding
  why the push failed; and a sender's next `push/new` lets go of its push never sent (`new_push`): one open push a
  sender, so no failed push holds one of the `OPEN` (2) slots for the hour; an interrupt (Ctrl-C, the phone's job
  cancelled) drops it too (`BaseException`, `NonCancellable`), then goes on; a drop is asked once, within
  `DROP_TIMEOUT` (5 s; the phone's `DROP_TIMEOUT_MS`), never after reading the state again for a token.
  - A give goes in as many pushes as the other side's limits ask (`push_units`, `_cut`; the phone's `Give.cut`), one
    at a time, each followed to its take's end (`between`, `wait_for`) before the next is opened: each document within
    `DOCUMENT_MAX` (16 MiB), each `push/new` within `NEW_MAX` (1 MiB), each push's files within `PUSH_MAX` (2 GiB), a
    song and its tombstone in one push; each take agrees on what it took as it ends. A push that fails stops the give
    there (`PushStopped`): the pushes before it stay taken and agreed, the rest isn't given, and the error says how
    far it got ("Couldn't give them 700: 350 given in the first push of 2; then push 2 of 2: … The pushes taken there
    stay taken; the next sync gives the rest."), the last push's wait too; the units left before the push it stopped
    at are said all the same (`PushStopped.left`).
  - `peer sync --push` holds caracole's lock through each wait but the last's (the last's lock let go of, as ever),
    so no nightly run starts between two pushes of one give; each of those waits is a hand-over point (`between`'s
    `wait_for` sleeps through `_handing_over`: `_common.hand_over` between two polls, its connection in no
    transaction). After a wait in which the lock went to a lookup (`handoffs()` moved), this side's state is read
    again (`again`: overrides.toml by `overrides_since`, songbooks.toml) and each unit still to push whose digest moved
    since it was compared is left (`CHANGED_HERE`), for the next sync, the pushes after it carrying that state
    (`test_commands_peer.py::test_a_lookup_waiting_for_the_lock_gets_it_while_the_give_waits_between_two_pushes`,
    `::test_a_unit_a_lookup_changed_while_the_give_waited_is_left_changed_here_never_pushed_stale`). The phone, with
    no lock, waits as before.
  - Left out of a give, with why, never sent to be refused: a song with a kept file past `FILE_MAX` (64 MiB) in the
    export's words (peer_file's `TOO_BIG`, the phone's FileError's), a unit that alone passes a document
    (`TOO_LONG`) or a push's files (`TOO_HEAVY`). Left, not failed, and not agreed.
  - The phone's limits are PeerClient's constants (`PUSH_NEW_MAX`, `PUSH_DOCUMENT_MAX`, `MAX_FILE`, `PUSH_MAX`), held to
    the routes' by `vectors/sync/push.jsonl` (tests/test_conformance_sync_push.py: the limits, the words, `_cut`'s
    cases; GiveTest). On its take the phone takes no kept file past `MAX_FILE`: refused by its Content-Length before a
    byte is read, or, an answer with no length, once its bytes pass it, the song left "score-1.pdf is over 64 MiB: the
    phone takes no file that big" (PeerClient.file); a Content-Length lower than what is sent is read no further than
    it says, whose bytes then aren't the file's ("… changed since compared").

### peer_file.py

- A library in a `.caracole` file: `caracole peer export FILE` writes one, `caracole peer import SOURCE` syncs this
  library with one as if its caracole were here (commands/peer.py); the design is
  docs/superpowers/specs/2026-11-03-sync-redesign-design.md, the layout docs/superpowers/plans/2026-11-03-sync-redesign.md
  §3.3.
- **The file** (`FORMAT` 1): a zip of what a sync reads from the other side, its members in order:
  - `caracole.json`, the manifest (the caracole, schema and sync format that made it, the rules its songs are keyed
    by, `key_version`, the library's id and name, `made`, its parts, its counts, its indexes' sites);
  - `state.json` (`peer_sync.state_document` of its units), `bases.json` (every base it keeps), `units.jsonl` (each
    unit's document), `files/<sha256>` (each kept file once);
  - with the library, `pages.json` and `pages/<sha256>`, the pages made of its units (`offline_routes.library_pages`:
    `GET /api/offline`'s manifest cut to them), so a phone that takes a song opens its sheet: each page's bytes
    once, none for a page that is a kept file (held once, under `files/`), so a page is read from `pages/`, else
    `files/` (`FileSource.page`);
  - with the indexes, `indexes.sqlite` (`index_transfer.export`).
  - Its parts (`peer_sync.PARTS`): the library whole, the songbooks with the songs they list (`listed_songs`), the
    indexes. JSON deflated, blobs stored and copied by the MiB, every member dated `made`.
  - Its units read in one read transaction and its indexes in their own (`index_transfer.export`'s), state.json
    naming their newest read as indexes.sqlite holds it; each page read once, one no longer as its manifest says
    left out; taking no lock; written under a name of its own and renamed, never over a file.
  - A song whose kept file changed since caracole kept it, or is past `FILE_MAX`, is left out (`Made.left`, with
    why: `CHANGED`, `TOO_BIG`), its state still naming it, so the file never reads as having lost it.
  - `file_name`: download_names' cleaning of the library's name, then `-dd-mm-yy.caracole`.
- **Reading** (`read_file`, `SyncFile`): the manifest first, then every name in the layout, each once, each blob at
  most `FILE_MAX` (64 MiB), each JSON member `JSON_MAX`, the whole `IMPORT_MAX` (8 GiB); the indexes held only at this
  database's schema; an index export (`index_transfer.META`) a file of the indexes alone, with no id.
  - `check_whole` reads every member through before an import takes anything (its CRC, each blob its SHA-256, each
    document its state's digest, each kept file a song names and each page pages.json lists held): a file that can't
    be read whole is refused whole.
- **Refusals**, in the owner's words and the phone's alike, the whys caracole's own (`NOT_A_FILE`, `OTHER_FORMAT`,
  `OTHER_KEYS`, `OWN_EXPORT`, `OLDER`, `UNREADABLE`): `read_file` refuses a manifest of songs keyed by other rules
  (`peer_sync.other_keys`; one naming none read as before); `check_importable` refuses a library's own export;
  `newer_than` (in `compare_file`) leaves out each unit agreed on or answered with the file's caracole at or after its
  `made`, and refuses a file with nothing left to take (no difference this side would take, no index read more
  recently) and no newer than this side's last sync with its caracole (its base's latest time, the kept answers'
  included), so an import of some parts, or one that left a unit, leaves the rest of the same file to take.
- **An import is a sync with the file**:
  - `compare_file`: this side's base for the file's caracole merged with the one the file keeps for this side, and the
    answers both remembered (`peer_sync.merged_kept`), within the parts the file holds (`in_scope(holds=)`);
  - `FileSource`, the take's `UnitSource`, so `apply_units` takes a file's units as a peer's: a unit of a part it holds
    that its state lacks is one its caracole hasn't got (a removal, against the base); one it names without a document,
    or of a part it doesn't hold, a `PeerError`, left, never a removal;
  - `record_import`: what the two agree on, stamped `made`, of the units the file speaks for alone (`speaks_for`: of a
    part it holds, or that it carries), every other unit's base as it was; then each "keep mine" (`kept_answers`)
    remembered (`peer_sync.record_kept`), a file taking nothing back; none for an import of the indexes alone, so the
    same file's library may still be imported after.
  - commands/peer.py's `peer import` takes a staged folder only once its file is whole (`peer_import.whole`), and
    exits 2 for a file refused or an option it can't take (a `--choose` of no difference), 1 for `STALE`, a "Go on?"
    answered no, overrides.toml or songbooks.toml unreadable, nothing taken for want of a backup, its indexes not
    merged or a bug, else 0, never 1 for a unit left (no failure, as a sync's: the Journal's "Synced · 1 change left as
    it was", the phone's words, its staged file still kept); with `--progress` its report comes whatever it took.
- **peer_import.py**: an upload staged part by part, `state_dir/peer/import-<16 hex>/` (0700: `file.caracole` and
  `open.json`, 0600), one at a time, each part 8 MiB at most and the next one, 8 GiB in all; one untouched an hour is
  swept unless `held`; `staged_folder` checks the folder `peer import` is given, which it deletes once the file is
  refused or taken with nothing left, and keeps for a comparison again else (`STALE`, a unit left), its hour from
  then (`kept`).
- `peer sync --parts` and `peer import --parts`: the parts of a sync, a difference outside them neither taken, given
  nor said; a sync compares with the kept answers, so a unit kept here at an import is given there at the next one.
  - `peer sync --compared HASH` applies the comparison its hash names: with the kept answers (`peer diff`'s, and
    caracole serve's Sync tab's, sync_routes.py `_compared`), or without them, a comparison made before them
    (commands/peer.py `_Compared.named`).
- Written for the phone: `vectors/sync/file.jsonl`, `vectors/sync/files/*.caracole` (`full`, `songbooks`, `indexes`,
  `left`) and the fixtures `file_conflict` and `file_indexed` (tests/test_conformance_sync_file.py), which the Kotlin
  sync ports: an export, a file read and refused, a unit taken from one, an import.

### service.py

- Whether this machine runs caracole as a service: its marker, `/etc/caracole/service` (`MARKER`, a few lines of TOML
  naming its `state_dir` and `library_dir`), which nix/module.nix and deploy.md's Ubuntu steps write, and
  `CARACOLE_SERVICE_FILE` another, which conftest.py points at no file for every test.
- `elsewhere`: the service when a caracole with no config named (no `--config`, no `CARACOLE_CONFIG`) would use
  another database than its. Then, unless the root `--home`:
  - `_common.load_cfg` refuses a command that builds an index (`builds_index=`, its words: run, index build and
    refresh and publish (but `publish --kept`, which reads no config), gtptabs, harptabs, gametabs, ireal and lacuerda `--index`, ug `--directory`) with status 2;
  - and any other says `warning` once before it writes (`_common.warn_elsewhere`, as it first takes the lock, or as
    add and serve write first).
- The standard library alone.

### song_names.py

- The artist and the title a free text names, the one parser of it (`read_names`: its rules in order, cleaned first
  by `clean`, a video's channel by `clean_channel`; a known artist, a one-word artist of your library only once
  credible).
  - Two parts, each its own words (`_own`: less its CJK title groups, 【】《》「」『』〈〉, else the first one's
    content), then, where no mark parts the text, its first title group the title (`_bracketed`: "米津玄師
    MV「Lemon」", "《孤勇者》陈奕迅"; words before it that begin with the channel or a known artist and go on the title
    instead; its artist's loose tail cut as `clean`'s, `_loose_at`, an artist after it less a leading "by"), before a
    known artist, the channel's song and a search's first video's.
  - A bracket of a version's or a tag's words alone (`_TAGS`: "【Live】", "【翻唱】") is never a title: leading the text
    or a part it goes (`_untagged`), after the song's words it stays as written.
  - A 「」 or 『』 quote is a lyric when it has a space between two CJK characters, is longer than `LYRIC_CHARS`, or
    ends as a sentence (`_lyric`, `_lyric_unless_named`), unless it is alone once the video's groups go (`_alone`);
    one that ends so, or a long one of Latin words alone, is a title after an artist known whole (`_decoration`,
    `_whole_artist`: the channel's name or a known artist; `clean` knows none).
- Every path that turns text into a name uses it:
  - `/api/search`'s `names` (with YouTube's first video for the query) and each of its videos' own (`video_names`),
    which the library page's request form fills in, the picked video's over the query's, each field until you type
    into it (no page splits a text itself: test_web_page_names.py);
  - a pasted video's guess (youtube_routes.py `pasted_video`);
  - `/request` and `/lookup` given one text, `q` (library_routes.py `named_form`);
  - `caracole add TEXT` and `caracole get TEXT` (`_common.read_song_text`; ARTIST TITLE, two arguments, are never
    read).

### pdf_fonts.py

- The fonts every PDF is set in (`pdf_fonts`, `CARACOLE_PDF_FONTS`): a folder of `regular`, `bold`, `italic` and
  `mono` (`in_folder`).
- What `metrics` reads of each: the characters it has and their widths as ChordPro's PDF library counts them, which
  render.py's `pdf_font` (a letter the regular font lacks brings in the CJK font, for the words alone:
  `fonts_options`, `PDF_FONT_ELEMENTS`) and pdf_text.py's layout read.
- Without the folder, ChordPro's built-in fonts, as before.
- The standard library alone.

### page_log.py

- The library page's line in the log, one a build (`PageBuild`: caracole serve's at `/`, library_routes.py, with the
  host; `todo.write_pages`'s `index.html`): its songs found, wanted, ignored and in review, its songbooks, the
  database's path, size and time, how long it took.
- A page caracole serve served from the data it kept (web/library_kept.py): the kept build's songs and songbooks, this
  request's time, ending "(kept)" (`PageBuild.reused`).
- A page with no songs, or a database that can't be opened or read: a warning that says what tells why, the page
  answered as ever:
  - the database before and after the build opened it, its owner, WAL, schema version and `songs` rows read straight
    from it, read-only;
  - the folders, the process's uid and gid.
- Information the journal keeps by default (logs.py `JOURNAL_INFO`): `journalctl -u caracole-web | grep 'library page'`
  (test_page_log.py).

### library_name.py

- Which library a page shows (`LibraryName`): its name after caracole's in the header and the tab's title of
  index.html and every page caracole serve writes itself (pages.py; guitar_page.py's on the
  file's line under its title, its header the sheet viewer's: `WebApp.library_name`).
- On caracole serve's alone, a badge for a library that isn't the owner's usual one, with the logo on its colour
  (`scratch_badge`, once at start):
  - `caracole serve --label`, else `SCRATCH` for a config file, library folder or state folder in a temporary folder;
  - never the NixOS or Ubuntu service's /var/lib/caracole nor a library run by hand at home: test_library_name.py;
  - never on the written index.html, a viewer or a songbook's page.
- On the Android app's page, `WebControls.in_app` (`ServerControls.inApp`, set by Assembly): no name row, its own
  bar names the library; the title still does.
- The standard library alone.

### stamps.py

- How caracole stores a time (ISO 8601 UTC to the second, a naive time is UTC) and shows one: `shown`, in UTC, where
  a command says it (the to-do page, a command's output, logs); `said` and `said_day`, "3 Dec, 14:05" and "3 Dec" in
  the server's zone, the year only when it isn't now's, in a sentence a page shows (the Journal, the Sites tab, a
  song's marks, a refusal), the pages' one form (rows.js `caracoleSaid`); the phone's `core.web.Dates` is held to
  them by vectors/web/dates.jsonl.
- A stored time missing or unreadable is older than any (`before`).
- The standard library alone.

### keys.py

- A song's musical key and where it came from.
- A key named by its letter alone (UG's `A`, a sheet's `Key: A`, LaCuerda's `Tono: La`) is its parallel minor where
  the sheet's chords say so, one rule for every reader:
  - `theory.bare_key`: their key is that minor, or has its notes, or the minor's a capo lower, and neither major's, or
    is the relative minor of the letter's major, that minor (`C` over Am F C G Am, A minor), and no chord plays that
    tonic major, A or A7;
  - keys.py reads sheet.json's capo, page.py's `_song_key` a sheet's `{key}` by `theory.named_key` and trusts a
    keys.py source's key as given.
- Hotel California's `A`, capo 2, is A minor, sounding B minor (test_keys.py, test_viewer_theory.py).
- A sheet's key is kept in memory by everything it is read from (`_memo`, `MEMO_SIZE` 8,192): the versions, the
  `tonality_name`, the file's identity (`_identity`: inode, size, mtime in ns, no link followed), so caracole serve's
  library page estimates each sheet once (test_keys_memo.py). A key that comes to read anything else puts it in the
  memo's name. A key read from a file that had no identity (missing as it was asked) or couldn't be read whole (an
  I/O error) is never kept: the next asking reads again (a link or bytes that aren't JSON or UTF-8 are what the file
  is, kept). A song with no sheet asks no file; a human sheet with no sheet.json, none either.
- `estimate_key` reads through `viewer.keyread.read_flat`, the one key reader's reading of chords with no sections
  (theory.estimate_key reads through it too, a chord weighing 1): a name weighs 1000, a heard chord its milliseconds (`floor(seconds * 1000 + 0.5)`, as the phone counts
  them); Ionian, Lydian and Mixolydian say major, the other modes minor; a reading whose mode holds less than
  `MIN_FIT` (600) thousandths gives none. `INFO_VERSION` 5 rewrote every info.json once for it.

### sites.py

- The library page's Sites tab's data (`sites_data`, its `data["sites"]`):
  - each site's role, robots.txt in words with the closed paths worth naming (each in `http.ROBOTS_DISALLOW` but
    YouTube's), its terms note;
  - what its index holds, what your library keeps from it, last night's requests (kv `run:last`) and its status
    (`status_of`, which todo.py's health table reads too).
- Read with no request.
- The phone ports it (android/server's `SitesTab`): a change to what it computes regenerates
  tests/test_conformance_sites_tab.py's `vectors/web/sites_tab.jsonl` and `data/caracole/page/sites.json` (its words
  that are no record's), and tests/test_corpus_coverage.py measures it (`refresh_counts` and the run's summary are
  the computer's alone, tests/conformance/unported.toml).

### progressions.py

- Each song's progressions, read by render.py as it renders the song's sheet (its human one, else its auto one:
  `test_progressions.py::test_a_song_that_keeps_both_sheets_is_found_by_its_human_sheet_never_the_auto_one`) into
  kv `render:progressions:<song id>` (`record`; harmony.py's `progressions` and `progression_key`).
- So that these read one row a song, never a sheet:
  - index.html's data (each song's `progressions`, the page's `catalogue`);
  - `#prog=` (any rotation of it, made the key by library.js's `progKeyOf` as `progression_key` makes one);
  - `/api/search`'s `progression`;
  - and `caracole search --progression`.
- `read_progression`: numerals or a catalogue name typed.
- A named progression stands for every reading of its name (the pop progression in a major key and in its relative
  minor) and finds a section that plays it within it (a record's `contains`).
- `sheet_progressions` reads the sheet's sections with `keyread.read_key` (a weight of 1 a chord) too, and the
  record gains a member only where it carries something: the part of a section after a lift is a section of its
  own, same heading, read in the key `lift` semitones up (`"lift": n`); a section in a key of its own is read in it
  (`"in": "Eb major"`) and the record says `"blues": true`, both only where the reading's tonic is the viewer's;
  `"uncertain": true` where the viewer's key is that reading's guess (page.py `GUESSED`) in doubt; `"provider"`,
  the human sheet's (render.py passes it; none for an auto sheet).
- Sections (viewer/sections.py): each recorded section names its `"kind"` where its heading has one (a kind of
  `sections.KINDS`, or a chart's letter); a section with no chords whose heading's kind an earlier section with
  chords has (number 1 or none: `sections.fill_from`) plays that section's parts again, lifts and own keys with
  them, `"filled": true`; and the record's `"form"` is `sections.song_form`'s ("AABA", "ABAC", "12-bar") of the
  sections with chords or filled. The key is read from the chords as written: a filled section adds none to
  `read_key`. A chordless section of no kind, or none earlier to play, is left out as before.
- Each section's part: `"at"`, its place among the sections its page shows (`page.section_places`: the notes before
  the song, `page._shown`'s, are no part and have neither member), and `"part"`, that place's name
  (`page.part_names_of`, `sections.part_names`), right after `"section"`; a lifted section's halves share one `at`,
  and a filled section has its own, never its source's.
- An older record gains these members at the next render pass: render.py records the primary sheet each pass
  (`_note_progressions`, written only when it changed), whatever its bytes
  (`test_progressions.py::test_a_record_an_older_caracole_wrote_gains_the_new_members_at_the_next_render_its_sheet_unchanged`).
- The lean record (the harmonic sections plan, Milestone 5), each member only where it carries something: a section's
  `"steps"` (`section_steps`, pinned in its docstring for the phone's port: the folded cycle's roots and written
  thirds, `(root[i+1] - root[i]) mod 12` then the next chord's third, the smallest rotation of the joined text by
  code point), `"tonic"` (`section_tonic`: the numerals turned to their first chord on the tonic, only where that
  differs) and `"colours"` (viewer/colours.py `colours_of`, with the record's own doubt, `auto` and iReal Pro);
  `"heard": true` for an auto sheet (render.py passes `auto`).
  - Read as data: a `colours` that is no list of texts, or a `steps` that is no text, is none
    (`::test_a_record_an_older_caracole_left_has_no_colours_and_no_steps`).
  - index.html's data: each progression's `steps` ("" for one within a section or an older record; an item first
    met within a section takes those of a later section that plays it whole), each song's
    `colours` that are chips (`library_colours`, `colours.CHIPS`' order), the page's `colours` (`colours_table`).
  - Each progression's `parts`, `[[at, name], …]` (every section that gave the item: its own cycle, one played within
    it, a name's key's; `[]` for a record with no part), and its `colours`, the chips of the sections that play it
    whole (left out where none); each song's `colourParts` (`{chip: [[at, name, key], …]}`, each part once, a lifted
    part's first half that has it giving its `key`) and `partCount` (its parts with a progression), from
    `library_parts`, which reads the record's progressions alone (`_searchable`: a part held on one chord counts for
    neither, so "Every part" is reachable and a colour's key is an item of the song's), on the cards of songs whose
    record names a part alone (absent, never empty). A part is a section's whole-number `at` (never a bool, never
    below 0) with a text `part`; any other is none (`_part`,
    test_progressions.py `::test_a_record_with_no_parts_gives_none`).
  - `songs_with_colour` (`caracole search --colour`): any colour recorded, chip or not; a base id finds its
    sub-labels; each song says whether its key is in doubt (`Playing.uncertain`).
