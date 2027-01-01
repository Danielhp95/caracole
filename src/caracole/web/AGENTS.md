# AGENTS.md: web/: caracole serve

Routes by area, the router, what keeps other sites out, jobs and requests.

## `web/`

`caracole serve` (commands/serve.py).

### Routes by area

- **library_routes.py** is the library page, `GET /` and `/index.html` (library_page.py), its data kept between
  requests (library_kept.py, the page-transitions spec's D2):
  - What is kept: the page's data but its `server` member (`library_page.page_data`: the cards, `fetchable` among
    them, the songbooks, the sites), as JSON text member by member (`Kept`, `inline.json_text`); each request writes
    its page around it with its own `server` member (`server_member`: the form token, `busy`, `active`, `removing`,
    `jobs` and the rest, read now) put in before `songbooks` (`payload`, `inline.json_members`): byte for byte the page
    `build_library_page` gives as of the kept data's `generated`, the requests of now, never an older request's. The
    route still calls `build_library_page`, with `keep` (`KeptLibrary.kept` under the fingerprint of now), so a test
    that wraps it wraps the served page.
  - Built again when its `fingerprint`, taken first in the route (before overrides.toml and the songs' review state
    are read), moved: caracole.sqlite's and its `-wal`'s inode, size
    and mtime (an empty `-wal` counts as none: serve's own connections make it anew; but when another caracole's
    close leaves its `-wal` full while one of serve's connections is open, serve's later close checkpoints it into
    caracole.sqlite and deletes it, a second move with nothing new: one more build), overrides.toml's and
    songbooks.toml's, each song folder's (`library/<artist>/<title>`) and each `_songbooks/<folder>`'s inode and mtime,
    the icons folder's identity, and `JobQueue.ended`, the queue's requests ended (a request queued or started moves
    nothing; `JobQueue.changes` counts every change saved); and used `KEPT_SECONDS` (300 s) at most whatever it says,
    for what depends on the time, an edit in place no folder's mtime shows, a purchase's audio file added to or
    deleted from Music/ by hand (a card's `audio.here`), and yt-dlp or the model files installed or gone
    (`youtube_fetch.route_problem`, the cards' YouTube offers).
  - One build at a time (`KeptLibrary`): a request that comes during one waits and takes it; a build that fails keeps
    nothing. Its log line, from the kept build's, ends "(kept)" (page_log.py `PageBuild.reused`).
  - serve writes nothing for it: in memory, gone with the process (tests/test_web_library_kept.py).
  - Its headers, the page's alone (tests/test_web_library_headers.py): `Cache-Control: private, no-cache`
    (`LIBRARY_CACHE`) in place of app.py's `no-store`, and a strong `ETag`, the first 32 hex digits of the body's
    SHA-256; a GET or HEAD whose `If-None-Match` names it (or `*`, weak or strong) is a 304 with those two headers and
    no body (`kept_by_browser`), sent with no Content-Length (server.py). Why: `no-store` kept Chromium's back/forward
    cache from restoring the page after a sheet (`response-cache-control-no-store`; the app's WebView restored it 12
    times of 12 under `no-cache`, never under `no-store`), and now a Back the cache let go shows it from the HTTP cache,
    or asks again with its ETag and gets a 304. Everything of the request (the form token, `busy`, `jobs`, `active`,
    the token below) is in the page's bytes, so in its ETag: a 304 only for the very bytes held, and a server
    restarted since (another form token) answers the page whole. Every other answer keeps `no-store`.
  - Its token, `server.page` (`library_kept.page_token`: SHA-256 of the fingerprint it was served under and
    `JobQueue.changes`, read before the requests, its first 16 hex digits), and `/jobs.json?page=1`'s `page`, the
    token of now (jobs_routes.py): a page shown from the HTTP cache with no request can tell it is behind and load
    again. For lane P (library.js), what the token is: a mark of what the page's data is read from (the fingerprint) and of the queue's changes (a
    request queued, started, ended or cancelled), nothing more. It does **not** move when the kept page is built
    again after its 300 s with the fingerprint unchanged, nor when what lies outside the fingerprint changes (`guitar`,
    `youtube`, `audio`, the badge, the time-dependent buy list and Sites tab): a page whose token is current may still
    differ in those. The route: `GET /jobs.json?page=1`, the page's script's alone (the form token in
    `X-Caracole-Form-Token`, as every `/jobs.json`), answers `{"active": N, "jobs": [...], "page": "<16 hex>"}`, e.g.
    `{"active":0,"jobs":[],"page":"3f9c1a0b7d2e4c58"}` (without `page=1`, no `page`). Each one takes the fingerprint
    afresh, an `lstat` of every song folder: a page asks it once as it is shown again, never in its poll.
  - The accepted risk: under `private, no-cache` the page, its form token in it, may sit in the browser's private HTTP
    cache (on disk), where `no-store` kept it out. Accepted because the token lives only as long as the process; shared
    caches keep nothing (`private`) and CORP, COOP, frame-ancestors and X-Frame-Options are unchanged, so another
    origin can't read the page, and a no-cors fetch can't send `If-None-Match` (no 304/200 oracle); any LAN client
    could always GET the page and its token with no sign-in, so the one new reader is someone who can already read the
    browser's profile; and the page holds no peer or Sync secret (`server_member` has none).
- **guitar_routes.py** is the Guitar Pro page and alphaTab's bundle (alphatab.py):
  - the page: guitar_page.py, guitar.js, guitar.css: a header as the sheet viewer's (`.gp-back` ‹ to the song:
    `history.back()` when the library is the page behind, the referrer the page's entry was first loaded with (kept in
    its state, `caracoleFrom` 0 and `caracoleReferrer`, as layers.js marks a viewer page's) the link's page, origin and
    path, `/` and `/index.html` the same, and `history.length` above 1; the link where it isn't, and where the Back took
    the page nowhere within `LEAVE_MS` (500 ms) with no `beforeunload` or `pagehide` (its `beforeunload` listener off
    again as it is heard, so the page left keeps none); test_viewer_back.py; a link
    pressed, the ‹ among them, tinted until its page shows: base.css's rule and guitar.js's `pressed`, as
    library_assets/AGENTS.md says it), the title,
    and `.gp-sub`, the artist and the file on one line, `.by` `.sep` `.file`, the artist cut short with an ellipsis,
    never the file, and no library's name, which the `<title>` and the icon keep; `.gp-sheet` at its right, in
    `nav.gp-acts`, written only for a song with a sheet), and one bar at the foot in the sheet viewer's form
    (`#gp-foot`, the clean design of 2026-12-03, docs/superpowers/specs/2026-12-03-clean-design-before-1.0.md section
    3), six tools, an icon over a word each: `#play` (the viewer's `i-play`/`i-pause` in the accent's disc, its word
    and title Play or Pause), `#tempo-open` (its value, "100%", over Tempo: the slider `#tempo` in `#tempo-panel`, named
    by its word `#tempo-w`, and `output#tempo-now`, "96 bpm · 100%" (`#tempo-bpm`, `#tempo-pct`, the slider's
    `aria-valuetext` "96 bpm, 100%"): guitar.js `sayTempo`, the tempo in force at the cursor's tick in alphaTab's
    `tickCache` (else `score.tempo`), moved by `playerPositionChanged`; the % alone for a text tab whose textab.js
    `tempo` is null, neither it nor its song's sheet stating one; under it, made by guitar.js, `#count-in` and
    `#metronome`, `aria-pressed` switches setting alphaTab's `countInVolume` and `metronomeVolume`), `#tracks-open`
    (Tracks: `dialog#tracks-sheet`, hidden for one track), `#gp-loop` (Loop, made by guitar.js once the score is read,
    a popover as View: `#loop-mode`'s `#loop-off`, `#loop-song` (`isLooping`) and `#loop-bars` (`playbackRange` from
    `#loop-from`'s bar to `#loop-to`'s in `tickCache.masterBars` (`rangeOf`: From's first play, or the play the cursor
    or a drag is in, to To's first play after it, ending 50 ticks short as alphaTab's own selection; a From never
    played the nearest bar that is, a To never played after it the last bar between that is, the numbers saying so,
    nothing played Off), and `isLooping`; `#loop-here`, From here, Bars of the cursor's bar, `barAt(tickPosition)`,
    and the three after it, at most to the end), drawn with `highlightPlaybackRange` (one beat to itself takes it away
    for good; `markBars` marks it again after each drawing, of beats that drawing holds, as alphaTab throws for a beat
    not drawn, another track's once the tracks shown change);
    a mouse's drag across the score, alphaTab's own selection (`enableUserInteraction`; mouse events alone, so no drag
    on a touch screen), becomes the loop in whole bars on `beatMouseUp` (one made before the player was ready, at
    `playerReady`), and a plain click, which alphaTab takes as
    clearing its range, keeps a bars loop, the seek kept inside it; enabled at `playerReady`; `.on` on its details
    while a loop is on), `#gp-view` (`#view`, Tab only or Score and tab) and `#gp-more`, which holds `section#gp-settings`
    (Settings, `#gp-settings-x` its ×): Text, the tab's size (`#smaller`, `output#size-now`, `#bigger`: 75 to 200 % of
    the scale the page draws at, `aria-disabled` at its ends) and the theme (`#theme`: `#theme-auto`, `-light`, `-dark`,
    `aria-pressed`, `html[data-theme]`, theme.css holding base.css's palettes under it), then File, the file
    (`#gp-file`) and `#stop` (Back to the start: alphaTab's Pause stops where it is). The choices live in the hash, the
    sandbox having no storage: `size` (none at 100), `theme` (none for Auto), `countin` and `metronome` (`1` while
    on), written in place by guitar.js `keep`
    (`history.replaceState`, every other member kept), read at the start, a value it doesn't know Auto or 100 %; the
    theme set before the body by `guitar_page.THEME_HEAD`, an inline head script allowed by its hash (the phone's
    `GuitarPage.THEME_HEAD` the same text); `a.gp-sheet` carries `theme` and `awake` back to the sheet (what screen.js
    `carry` writes); a new size or theme keeps the bar in view (`keepPlace`: the first bar in view, alphaTab's
    `boundsLookup`, put back where it was after the `postRenderFinished` of the last drawing the presses asked for,
    counted by `asked` and `over`, alphaTab's own drawings on a resize, which its `resize` event announces, left out by
    `queued`; the reader's own wheel, touch move or scrolling key while one is owed lets the place go, but a key a
    focused control takes as its own: Space on a button, a summary or a link, the arrows, Home and End on a range).
    Under 1200 px Tempo, View and More open a panel, a popover or a sheet over the bar, one at a time (Settings over the
    tab, never growing the bar); from 1200 px (the viewer's wide break) the bar is one row of buttons holding the slider
    and the track chips (`#tracks`, each muted on its own with `changeTrackMute`, one row scrolling sideways in its own
    box, the track shown brought into it by its `scrollLeft`). Play scrolls nothing: alphaTab's `ScrollMode` stays Off,
    and guitar.js `follow` (on `playedBeatChanged`) scrolls the window only when the bar played leaves the room between
    its top and the foot;
  - guitar.js `mend` patches alphaTab 1.8.4's canvas, which drew a part black when it began in the colour the last
    part ended in and cut the header's first line, so an alphaTab upgrade re-checks it: test_web_guitar_browser.py
    reads the header's pixels;
  - a song's kept Guitar Pro files are `inbox.guitar_files`, which library_page.py (`guitarPage`),
    songbook_section.py (a set list's `guitar`) and render.py (the viewer's `guitar`) read too;
  - a song's kept text tabs too (`inbox.text_tab_files`: `tab.txt` of kind `tabs`, `gametab-N.txt` of kind
    `gametab`), "Guitar tab" or "Game music tab N", tried after `guitar_files`, at most `MAX_TEXT` (512 KiB), "That tab
    is gone from the library…" when gone, any other path "Not a tab file"; without alphaTab a text tab's `/guitar` is a
    303 to its text (a Guitar Pro file's still the 503). Its page is `build_page(kind="text")`: `data-kind="text"` on
    `#gp`, and `data-tempo="N"` there when a sheet of the song states a tempo (`guitar_routes.song_tempo`:
    `sheet.txt`, then `sheet (auto).txt`, read as `read_library_file` reads; a Guitar Pro file's page has none),
    which guitar.js hands `convert` as `options.tempo`; More's "Text" with no `download`, the same scripts, textab.js (`window.caracoleTextab.convert`, the
    converter: no DOM, no alphaTab; test_web_textab.py over tests/fixtures/textab's made-up tabs) inlined before
    guitar.js, both in the policy by hash. guitar.js converts it (`data-textab`, the counts), hands the alphaTex's
    bytes to `ScoreLoader.loadScoreFromBytes`, and adds `details#as-written` under the score, `#gp-note` (where no
    rhythm line, all or part: guessed from the spacing, or even eighths where `spaced` is short of it; an ⓘ at the end of the file's line, `infoTip`, its words its button's
    description) and `#gp-left` (the parts `skipped`, in words under the header, the details then open);
    nothing readable or refused, `data-player="none"` and no API made. textab.js reads one meter for the tab (the
    header's "Time signature: 6/8" and the like, else 4/4) and a bar with no rhythm line's lengths from its spacing
    (the columns between onsets scaled to fill the meter, or, where padding ends a bar sooner than its gaps
    (`--0---2---3---5--`), the first note (or a rest it enters after) to the last plus its commonest gap, on a grid of
    32nds, triplets where they fit clearly better (three even notes in half a bar of 4/4 quarter-note triplets), tied where no one length holds a note; a pickup or half bar from the
    tab's steady scale; a bar that fits nothing as even eighths; a rhythm line only where it has about a letter a beat, never a chord's name
    or a mark or two over a riff; an empty bar between two bars of notes a bar of rest), a timed bar's `\ts` from its notes' length in 192nds
    (alphaTab plays a bar for its time signature's length; a triplet `{tu 3}` from a `|-3-|` bracket, a grace note
    `{gr}` of none), the tuning from the commonest block size (lines named with their octave, `E2|`, those notes; `A E C
    G` a ukulele's, its G above its C; `G D A E` a bass's, an octave below a guitar's), the tempo from a "BPM", "Tempo", "♩ =", "q=" or "120 bpm" line before the first
    block, else `convert`'s `options.tempo`, else 90, repeats from `x2`, `*` dots and `|:` `:|`, a block indented alike line by line (four lines or more, by spaces or tabs) past its indent, sections from `[name]` and plain
    labels, bends to a fret, one-ended slides, ghost notes and palm mute; one line of dashes alone beside a block of
    named or barred lines, between two, or alone, is a rule and no staff line, and among a block's lines its empty
    string (right against a plain block, a rule where the block is a line longer than the tab's others, or seven
    lines); it leaves out a block a line it can't read would shift or whose names aren't the tuning's, and counts as left out
    four staff-like lines or more in a row it reads none of (named, or a bar line in dashes and frets mostly; never a
    chord chart, lyrics, a count or prose; no block: a header after them still holds). Its rules in full
    are its header's.
- **tuner_routes.py** is the tuner, `GET /tuner`, which a sheet's bar opens (docs/superpowers/specs/
  2026-12-31-tuner-design.md):
  - a page of its own because a sheet is served in a sandbox, whose origin no browser gives the microphone; this one is
    at caracole's own origin, in none. So it holds nothing of a song and nothing another site wrote: what the sheet
    hands it is in the fragment, read as text (`from`, followed only within caracole's origin; `tuning`; `theme`);
  - tuner_page.py (`style`, `scripts`, `policy`, `build_page`, the phone's `TunerPage`), tuner.html, tuner.css (`tn-`,
    after pages.PAGE_STYLE: not listening, the page is a message as pages.message_page writes one, page.css's `.msg`),
    tuner_pitch.js (`window.caracolePitch`: `detector`, a window's pitch by McLeod's normalized square difference,
    followed while the note rings, the strings that ring on under it taken out; `ear`, the note shown, how far off, in
    tune once held; numbers alone, no DOM) and tuner.js (the microphone and the page; `html[data-tuner]` names each
    state, its header lists them);
  - its look, "Line and bars", the owner's pick of five (docs/superpowers/specs/2027-01-01-seven-updates-design.md, "The
    look"): the sheet's tuning in the head, the note, a word or two in a pill, and the chart. How far off a note is is its
    height alone: no number of cents, the owner's word ("i will literally never use it"). In tune is the accent, never
    green;
  - the chart: high is up, 270 cents from top to bottom (both drawings' viewBox, tuner.js's `EDGE`, tuner.css's
    `--semitone` and `.tn-bars`: one change, four places), the sound at `NOW` of its width (tuner.css's `.tn-dot` and the
    trail's gradient too), drawn between two readings, so a reading late. An equalizer's bars stand along its right edge:
    they come out for the sound while it rings and go back as it dies away. Less motion asked for, the dot moves alone:
    no trail, the bars at rest. The note's name stands large at the start of its line, between its neighbours' small
    ones: the owner missed it there ("we have the note in the visualizer, but not on the one we want");
  - A is 440 Hz, always, and nothing may set another: the owner's word of 2026-12-31 ("don't even allow for other
    frequencies");
  - the microphone is open only while the page is shown and for 2 minutes with no note, one at most, its sound heard and
    dropped. Listen asks again wherever a press could help, and the page does by itself as it is shown again, but where
    it was refused;
  - a change to tuner_pitch.js is judged on real recordings too, by hand: test_web_tuner_pitch.py's sounds are made ones
    (helpers/tuner.py), and a made string is kinder than a real one in a room.
- **youtube_routes.py** is `POST /youtube` (and the request form's YouTube video, `POST /request` with `youtube`): a
  song's auto sheet from the video pasted; refused 409 for a song ignored or with audio of its own, never for a human
  sheet since the owner's choice of 2026-12-04 (the auto sheet made beside it; a card's `youtubeSheet` not ignored, no
  purchase).
  - `caracole youtube --sheet --progress` queued under `jobs.YOUTUBE_SHEET` and the song's key (never joining its
    lookup), its stages its line's steps (status.py, outcome.py `YOUTUBE_STEPS`).
  - Offered only where `youtube_fetch.route_problem` says it can be made, the request form saying why not otherwise
    (library_page.py `server.youtube`, a card's `youtubeSheet`).
  - `POST /youtube/search`: a search's first three videos (`caracole youtube --search --progress`, `jobs.YOUTUBE_SEARCH`,
    among `INDEX_READS`), and `GET /youtube/thumb/`, a video's thumbnail.
  - `GET /api/youtube/video` and `POST /youtube/video`: a video pasted into the library page's search box
    (`caracole youtube --video --progress`).
- **transcribe_routes.py** is `POST /transcribe` (`song`, `identity`): a song's lyrics transcribed from its own
  audio, its auto sheet made again over them; and `GET /transcribe`, read-only, for the page's script alone
  (`script_only`, as /jobs.json): the served `server.transcribe` member as of now, `library_page.transcribe_member`,
  the one function the page is built with too.
  - `caracole transcribe --progress --song=…` queued under `jobs.TRANSCRIBE` and the song's key (`transcribe_steps`,
    titled "Lyrics from the audio: Artist - Title"), never joining its lookup nor a lookup it, one at a time a song
    (pressed again, the job waiting or running is the answer), and the queue's, never the lane's, so two songs' run
    one after the other; its view the song's (`kind` "song"), its stages its line's steps (status.py `STAGE_LINES`
    vocals and words, outcome.py `TRANSCRIBE_STEPS`), Ready once its chords stage made the sheet, as a YouTube
    sheet's.
  - Refused 409 where it can't run (`youtube_fetch.transcribe_reason`, "No lyrics transcribed here: …") and for a
    song not offered one (`transcript.why_not_offered`, in the command's words "… isn't offered a transcription: …").
  - `force=1` (Transcribe anyway) queues `--force`, refused as `why_not_offered(anyway=True)` says; `none=1` (Not
    sung: chords only) `--none`, titled "Not sung, chords only: Artist - Title", refused as
    `transcript.why_not_unsung` says ("… can't be said not sung: …"); both, 400.
  - Offered only on the served page, from served-only data: library_page.py `server.transcribe` (`transcribe_member`:
    `ok`, `why`, `songs`, `nothing` and `unsung` (Transcribe anyway, heard nothing or the owner's mark, its hint "You
    said it isn't sung.") and `transcribed` (Not sung: chords only), all four `transcript.offers` when `ok`, `time`
    `transcribe_time` when `ok`, else `[]` and `""`, and `hears`, `ok` with `[autochords] transcribe` on, which the
    dialogs' lines read; the phone's LibraryPage.kt the same shape, `hears` false), the cards' own data
    unchanged (the phone writes the same cards, and its member says it can't); library.js `transcribeOffer` (and
    `overrideOffer`, Transcribe anyway or Not sung) on a card, and requests.js on the newest request that ended Ready of
    a song offered one (matched by `display`, the name a song's requests go by, none while a request of it waits or
    runs), through `caracoleLibrary`'s `offeredSong`, `transcribeHint` and `transcribing`; asked for, neither offers it
    while its request waits or runs.
  - Where `ok` is false, `transcribeOffer` is `heardElsewhere`: a song not ignored with an auto sheet (`auto`) and
    lyrics `missing` has one hint line, `p.hint.transcribe-elsewhere`, `why` as it is, no button; the phone's `why`
    (LibraryPage.kt `TRANSCRIBE_PROBLEM`) says where its words are heard: "No lyrics site has its words. The computer
    hears them from its own audio of this song." (test_web_page_transcribe.py, PhonePageDataTest).
  - Read again live, never left to a reload (library.js `readTranscriptions`, one GET at a time): once a song's job the
    page follows is over (`offerAfter`) or a request the Journal saw waiting or running is over
    (`caracoleLibrary.requestOver`), when the song is offered one of the four or may be (`mayBeOffered`: its card's
    lyrics `missing` and `youtubeSheet` or `auto`), and only where `server.transcribe.ok`; each song whose offer changed
    has its card made again where it was made (`cardAgain`, `refill`), and requests.js draws its answer again
    ("caracole:transcribe"). So a sheet from a video that found no lyrics offers it at once (the sheet's lyrics stage
    asks LRCLIB, Megalobiz and AZLyrics, each noting its miss), a transcription that failed on the GPU offers it again,
    and one made from a terminal meanwhile no more.
- **audio_routes.py** is an audio file uploaded from the library page, made into its song's auto sheet:
  - `POST /audio/upload?name=` (a `bytes` route that spools, `Route.spool`: the route reads the socket itself, a `Body`,
    what it leaves unread dropped by server.py for `DRAIN` seconds at most once it is answered; `audio_store.VIDEO_MAX`,
    1 GiB, one body, an audio file's 128 MiB the store's to hold: the form token in its header, the cross-origin check,
    refused unread past it): the bytes staged, a video's sound in its place, taken out within the request and stopped
    once its client is gone (`Body.gone`) (an end of input alone is no client gone: `_gone` sends the answer's first
    byte, which a closed connection resets) or an upload begun after it is staged (`audio_store.begin`, as the route starts) (`audio_store.stage`, `named` the uploads
    the waiting and running jobs name, `jobs.uploads_named`, so a new one lets go of every other; `sweep` first), the
    answer its id, name (a name to show alone), size, format, length, tags, the song they name (`guess`,
    audio_sheet.py `names_of`) and the library's song of it (`song`: `has_sheet`, `sheet`, and `audio`, "purchase",
    "youtube", "upload" or null, so the dialog says what the file replaces; sent from a card with `song` and
    `identity`, that song, whatever the file names: 404 none, 409 another's identity, before anything is staged); each
    `AudioError` its status and words. A file staged and then not used (a refused Make sheet, a Cancel whose upload had
    already arrived, the page left) is let go by the next upload or the hour's sweep.
  - `POST /audio` (`upload`, and `song` with `identity`, or `artist` and `title`, written to wanted.txt first with the
    file's album and length): `caracole audio --progress --upload=<id> --song=…` queued under `jobs.AUDIO_SHEET` and the
    song's key (`audio_sheet_steps`, by the id, never a path), "Sheet from an audio file: Artist - Title", the queue's,
    never joining its lookup nor a lookup it; asked again while one waits or runs, that one is the answer and the
    second file is dropped; its view the song's, its steps outcome.py `AUDIO_STEPS`, Ready as a YouTube sheet's.
    Refused 409 ignored (a purchase or YouTube's audio never: the owner's decision of 2026-11-25; nor a human sheet,
    the auto sheet made beside it, the owner's of 2026-12-04), 400 or 404 an upload not staged. `linked=1`: the sheet
    from the recording the library's song has, no upload (`--linked`, under `AUDIO_SHEET` too; 409 with none).
    `keep=1`: the upload only kept as the song's recording (`--only-keep`, `jobs.AUDIO_KEEP`, no stages, "Recording
    kept"), wherever chords are made or not.
  - `POST /audio/remove` (`song`, `identity`): the recording let go of (`--remove`, `jobs.AUDIO_REMOVE`, no stages,
    "Recording removed"); 409 with none, or one bought (`audio_store.BOUGHT`).
  - `POST /audio/drop` (JSON `{"upload"}`): deleted now, 409 while a job names it.
  - 409 for "+"'s upload and Make sheet where this caracole makes no chords ("No sheets from audio files here: …",
    `audio_reason`); a card's upload is taken there, as it may be only kept.
  - Make sheet and a drop hold the store's lock (`audio_store.held`, an RLock) from what they read of the queue to what
    they change; an upload reads the file first and then the jobs' uploads under it (`stage`'s and `sweep`'s `named`, a
    function called under the lock), so an upload from another tab never lets go of a file Make sheet is queueing, and
    no route waits for another's file to be read
    (`test_web_audio.py::test_an_upload_from_another_tab_while_make_sheet_queues_never_lets_go_of_its_file`,
    `::test_an_upload_holds_the_store_only_to_read_the_jobs_uploads_and_let_go_of_the_others`).
  - The page's side (library.js `audioDialog`, `audioSheet`; filter.css): where library_page.py's `server.audio`
    (`audio_member`: `ok`, `why`, `limit`, `too_big` the route's words for a file past it, `video_limit` and `video_too_big` a video's, 0 with no ffmpeg: the
    page then offers and names audio files alone; `limit` over 0 also where no chords are made: a card still keeps a file
    as the song's recording; the phone's LibraryPage.kt
    the same from `Phone.audioProblem()`) says so, the bar's
    "+" (`#add-audio`, before Filter, and its hidden `#audio-file`, made by the script alone: none on the file, nor on
    a phone that makes none) and a file dropped on the Library while it shows open `dialog#audio-sheet` (a sheet from the bottom under
    720 px, sliding up there alone): XHR's upload, sent as `application/octet-stream` (a File's own type is refused
    415), its count `aria-hidden` beside the live region, which says only its start and its outcome; a file past
    `limit` refused unsent in `too_big`'s words; of several files the first, the dialog saying so; a file dropped on
    the open dialog a new choice; the guess in Artist and Title, the library's song and what the file replaces; its
    hint, and the line of a card's Make a sheet, saying the words heard from the file only where `server.transcribe.hears` (never
    the phone); Make sheet through `sendRequest`, the request form's own path (the line under the bar, `track`), as is
    Only keep it (`keep`; for a song of the library's alone, while the names are its); Cancel
    or Escape `POST /audio/drop`. A card's Make a sheet's Choose an audio file (not ignored, a human sheet, a purchase or YouTube's
    audio no matter: the cards' data unchanged; a human sheet by its `files` words the row Make auto chords) opens it for that song, its names not to edit, and
    posts its `songForm` in place (`song`, `identity`, `upload`; `form.audio-sheet`, a class the dialog shares, whose
    box filter.css gives `dialog.audio-sheet` alone), its upload sent with the song so the dialog says what that song's
    audio is; its transcription offers read again as after a YouTube sheet (`offerAfter`). The served page never lets a
    drop load another page (library.js `keepDrops`): a file dropped where nothing takes it, or a link or text outside a
    field, is taken and nothing done; into a field a drop is the browser's. test_web_page_audio.py.
- **audio_routes.py**'s `GET /audio/song?song=ID&v=…` (`song_audio`, the owner's card pass of 2026-12-01): a song's
  recording, read-only, for its card's Recording tile (library.js `playRecording`, one `<audio>`, the served page's
  policy `media-src 'self'`): the file its record names (`audio_path`), never a path from the request, `v=` the mark of
  the card's address (audio_store.py `mark_of`: the row's path and time), 404 for another's; a video's sound among
  them since 2026-12-27 (the owner: "press play and have the audio of the video"; never before, the review of
  2026-12-01); 403 to another site's page (`Sec-Fetch-Site: cross-site`: its `<audio>` neither plays the files nor
  learns which songs have audio); its audio type (`audio_store.AUDIO_TYPES`), `Accept-Ranges: bytes`, 206 for one
  `Range` (`RANGE_MOST`, 1 MiB, at most; several: the whole file), sized by the bytes read; 416, with no audio type,
  past its end or past what is there now; 404 no song, no recording or its file gone, before or as it is read;
  `Cache-Control: no-store`; nothing written, the audio never in the library.
  - `&key=`: a sheet's sandbox makes its request another site's (`cross-site`, no cookie, no referrer: tried in Chromium
    and Firefox 162), so the page is sent with a key (recording.py `key_of`: an HMAC of the song, its file's path, time
    and size under `WebApp.secret`, made as the server starts). With it the audio goes wherever it is asked from, with
    `Cross-Origin-Resource-Policy: cross-origin`, without which both browsers give a sandboxed page nothing; any other
    key 404, so a page never plays a recording given since under the beats of the one before.
  - The phone's AudioRoutes answers the address alike (AudioSongRouteTest; test_web_audio_play.py the computer's), where
    the key also stands for the launch's cookie, which a sandbox doesn't send (`Recordings`, `Route.keyed`).
- **ug_link_routes.py** is a UG link pasted into the library page's box: `GET /api/ug/link` (ug/link.py `known`, no
  request and no lock: its state, the tab's names, its artist's page, `guess`, the library's `song`, `hits` as
  /api/search's `index` items) and `POST /ug/link` (`caracole ug --link --progress` queued under `jobs.UG_LINK`, among
  `INDEX_READS`, its stages `UG_LINK_STAGES`, when the state is `auto`; 409 known, other or gone, 429 not now).
- **lyrics_routes.py** is a song's lyrics looked up under a name the owner types, for the card's panel (library.js
  `lyricsPanel`, below):
  `POST /lyrics/search` (`song`, `identity`, `artist`, `title`: `caracole lyrics --song --as` queued under
  `jobs.LYRICS_SEARCH`, the lane's, a lookup the owner presses, never sent by the page by itself; 202 `{job, url, as}`,
  `as` the name the command reads from the fields joined, lyrics_search.py `typed_name`, never the fields as typed;
  pressed again, the search on its way, its `as` that one and `said` naming it when another was typed), `GET
  /api/lyrics/search?song=` (no request, no lock, no write: `[lyrics]`' `as` and `picked`, `picked_why`
  (`transcript.picked_without_lyrics`), the audio's `length`, the kept search however old, `lyrics_search.last_search`,
  past its week the name and the day alone, no row, `line` None; the song's `lyrics` and, pending under its `as` with
  no record, `lyrics_note` ("Its lyrics are asked for again under “…”, tonight or at a lookup."); with `card=1` its
  card as `/jobs.json` gives one;
  its `as`, the `length` its rows were scored against, rows each with `far` (`lyrics_search.far`) and `facts` (its
  line as the command lists it, `row_facts`), `asked` (`asked_line`: the name it asked under and when), `said`, `state`,
  `instrumental`, `pickable`, `notes` (`lyrics_search.notes`, the command's lines of each site with no rows) and
  `line`, its last line's words, `lyrics_search.last_line`; and `picked_note`, the card's sentence of the record
  picked), `POST /lyrics/pick` (`record`, a row of the kept
  search within its week, 409 "Search again: …" else; its site on; `caracole lyrics --record --progress` under
  `jobs.LYRICS_PICK`; another record while a pick waits or runs refused 409 in words, never dropped) and `POST
  /lyrics/clear` (`caracole lyrics --clear` under `jobs.LYRICS_CLEAR`; 409 nothing to clear); each 404 no song, 409
  `same_song`, 409 ignored (test_web_lyrics_routes.py). The phone answers the four alike (server/routes'
  `LyricsRoutes`, vectors/web/lyrics_routes.jsonl, WebReplay.lyricsRoutes), its searches, picks and clears run by
  LyricsRunner.
  - The card's panel (library.js `lyricsPanel`, card.css `details.lyrics-search`) is served where the data's
    `server.lyricsSearch` is true (`WebControls.lyrics_search`, which library_routes.py sets; last in the member, the
    phone's LibraryPage.kt `true` at the same place; the cards' own data unchanged), for a song not ignored with no
    request of it waiting or running (`freeToAsk`): open in what needs you, before `transcribeOffer`, for a song with
    lyrics `missing` (the lyrics sites before Whisper), else folded right under the foot, a part of its own. Opened
    it reads the GET once; only its Search (or Enter in its fields) posts `/lyrics/search`, never the card opening,
    typing or a timer. The search, a job of no song's, is followed on `/api/jobs/N` (`followSearch`, kept by song id
    in `lyricsSearches`, so a card drawn again meanwhile follows it), its live line (`p.lyrics-said`, a status
    region kept in the accessibility tree while empty) "Asking LRCLIB, Megalobiz and AZLyrics under “…”", then the
    GET read again and drawn with its words as given, none composed on the page but its controls' and the search's
    progress: `search.line`, `search.asked`, `picked_note`, `search.notes` (lyrics_search.py `notes`, the command's
    own lines) and each row's `facts`. Its form is the pasted
    link's (`.link-form`, `.f`), its rows the drawer's version rows (`ol.vrows`, `.vrow`, `.ver`, `.stars`, `.note`,
    `.vbtns`, `.inuse`, `.cur`), its notes `.hint` lines; a long list grows the card (from 1200 px the pane scrolls).
    A busy button is `aria-disabled` (`busyWith`), never `disabled`, so the focus a key gave it stays; a card drawn
    again while its panel held the focus gives it to the same control (`lyricsFocus`, `lyricsRefocus` in `refill`,
    for the line being drawn again alone: another song's touches no focus).
    Use these lyrics and Clear the pick post in place (`postHere`: the focus to the song's line, the panel hidden,
    the line following the job, a refusal said in the panel's line), and once that job is over the offers are read
    again (`lyricsJobs`, `readTranscriptions`). A search it followed over, it reads the GET with `card=1`: a song the
    search asked anew (its `lyrics` changed: missing, pending now) has its card drawn again (`songAgain`, as a job's
    view's card is, the focus kept by `refill`) and the offers read again, so Transcribe the lyrics goes with no
    reload. A search over 7 days old lists no rows, its asked line alone (test_web_page_lyrics_search.py).
- **journal_export_routes.py** is the Journal's debugging files (debug_export.py; the spec
  docs/superpowers/specs/2026-12-05-journal-debug-export.md): `POST /journal/export` (a `json` route, `{"job": N}` a
  request's, `{}` the whole Journal's, made in one read transaction, no lock, no request, nothing written; 404 a request
  the queue doesn't hold, 400 a `job` that isn't a whole number) and `GET /api/journal/export?export=` (the file once,
  an attachment, kept in memory an hour at most, one at a time; a HEAD 405, as the sync's export answers it).
  - The whole Journal's: the head (`format`, `made`, `side`, `caracole`, `app`, `schema`, `keys`, `design`), `sites`,
    `library`, `requests` (each `request` and `asks`); a request's: the head, `sites`, `library`, `request`, `asks`,
    `song`, `known` (`KNOWN`, its tables by name, 200 rows each, `more` past them). `request.journal` is the request as
    feed.py draws it, Output opened (`jobs_routes.journal`, `/requests.json`'s, with every id opened).
  - `asks` is `Job.asks`: each request a command asked for, `caracole --asks` (cli.py, hidden; `CaracoleRunner` adds it),
    which prints http.py's `watching` (every `PoliteClient._log_request`: sent with its status or error's kind and ms,
    or read from the cache) as `{"ask": …}` progress lines, which `JobQueue._run` keeps out of the output for every
    command (`Job.heard_ask`, the first `ASKS_KEPT`, the rest `asks_dropped`), and history.py keeps (`asks`,
    `asks_dropped`, written once the job ran: a line of before says none, `"said": false`).
  - `debug_export.dumps` puts each secret given (the form token; the phone's launch secret and the computer's address)
    out of every string, `[left out]`; no header is in a file (test_web_debug_export.py).
  - The phone's JournalExportRoutes and DebugExport build the same bytes for the corpus's world
    (tests/test_conformance_debug_export.py, vectors/web/debug_export.jsonl; the world tests/helpers/debug_world.py).
- **pages_routes.py** is the library page's answers to the sheets' design question (`server.redraw`, pages_design.py;
  asked in library_assets/after.js's card):
  `POST /pages/redraw` queues `caracole render --redraw --progress` (`REDRAW`, "Redraw the sheets": its one stage,
  jobs.py's `REDRAW_STAGES`, says "Redrawing sheets · N of M" as the phone's does, and the numbers, `done` and
  `total`, kept as its `Stage`'s; its view, kind `redraw` (`jobs_routes.redraw_progress`), carries one step with them
  and `count`, "N of M", which the page says where it asked), `POST /pages/not-now`
  `caracole render --not-now` (`NOT_NOW`), each one at a time, the queue's, as asked for now
  (test_web_pages_design.py); the phone's PagesRoutes answers both, Not now there written at once.
- **recording.py** puts a song's recording into its sheet's page as `WebApp._written_page` sends it
  (`WrittenPage.fills`: sheet.html, sheet (auto).html and a kept version's page; never a songbook's, a harmonica tab's
  or index.html), in the empty place the page keeps, and nowhere else: the page is read and checked first, and its
  policy is of the bytes in the library.
  - Its block (the module's docstring) carries the audio's keyed address, type, name and length, and web/follow.py's
    beats, bars, chords, lines and marks.
  - What was heard is followed only in the very audio it was heard in (`_heard_in`: the file's SHA-256 against the
    record's `audio_sha16`, whoever heard it), and a line lights only where the song's timed lyrics are known to be of
    that recording (`_shift`). Otherwise the page plays without them: nothing is guessed.
  - The recording is an extra: whatever goes wrong with it is logged and the page sent as written.
  - test_web_recording.py; the phone's `Recordings` and viewer.follow's `Recorded` are held to it by
    vectors/web/recording.jsonl (test_conformance_recording.py, a scene a page).
- **mp3.py**: a sheet gets an MP3 with an MP4's head, its bytes otherwise the file's (`song_audio`). An MP3 names no
  frame's place, so a browser guesses after a jump, and the light stayed up to 0.75 s off in Chromium, 7 to 24 s in
  Firefox. The card and the phone that copies it get the file itself. test_web_mp3.py (ffprobe reads every frame at its
  time); the phone's `Mp3` is held to it by vectors/web/mp3.jsonl.
- **follow.py** is what the page follows the recording by, from what was heard (`raw["heard"]`) and the page's own
  chords and lines: pure (no database, no file), so that test_web_follow.py tries it on beats of every kind.
  - The beats and bars are the sheet's (autochords/merge.py's grid and bar starts, called), each at the time it was
    heard: never a tempo, so uneven beats and bars of 1 to 5 are followed as they are.
  - A heard chord is named as the sheet writes it (`offset`, `_named`), and a sheet's own chord lights only on a line
    whose chords are the ones heard while it is sung (`marks_of`).
  - The phone's viewer.follow `Follow` is this module function for function: vectors/viewer/follow.jsonl
    (test_conformance_follow.py), whose seeded songs show every rule, two of them picked for the rarest.
- **offline_routes.py** is `GET /api/offline`, the manifest caracole's Android app copies the library by (read-only:
  each file the written index.html links to, as it is in the library, its bytes' SHA-256 and its headers; a sheet's page
  by an address ending in `?as=written`, since a browser is sent it filled, recording.py; test_web_offline.py).
- **peer_routes.py** is `GET /api/peer/state`, this library's units for another caracole to compare, with the schema
  its database is at (`schema`), what it agreed on with the asker and the answers its imports of the asker's files
  kept (`kept`), the settings a phone takes (`settings`, politeness.py) and the form token (no wider than a
  page's, which any client that reaches the server reads, for a sync's `POST /peer/pull`); `GET /api/peer/unit` and `/api/peer/file` (peer_sync.py, read-only, as
  `/api/offline` is); and `POST /peer/pull`, `caracole peer pull` queued as any change (test_web_peer.py).
  - A push, the phone's (peer_push.py): `POST /peer/push/new`, `/peer/push/file` and `/peer/push`, `json` and `bytes`
    routes with the form token in their header, then `caracole peer take --progress DIR` queued; `POST
    /peer/push/drop` (`{"push", "from"}`, the token in its header) deletes a push never sent, asked by the caracole
    that opened it, as a send is (`peer_push.drop`: 404 none, 409 once its document was taken, its take queued).
  - `GET /api/peer/index[?sites=]`: this library's site indexes as `caracole index export` writes them, a SQLite file
    streamed from a temporary export (`cache_dir/peer/`), one at a time.
  - `POST /peer/index/newer`: the part of them the phone doesn't hold (`index_transfer.export(have=)`), a `json`
    route (the form token, `HAVE_MAX` 1 MiB) that is a read: what the body says is data (`index_transfer.read_have`,
    400 in its words), compared with this side's records alone, nothing written but the temporary export, no lock;
    streamed as the whole is, one copy at a time. The phone asks it first (PeerClient.indexNewer, its document
    core.index.Have) and the whole on a 404 or 405 (an older computer) or a 413 (its document too large) alone,
    any other refusal (a 400 among them) its index stage's failure.
- **sync_routes.py** is the library page's Sync tab (its label Share; library_assets/sync.js, sync-tab.html,
  sync-panel.html), the sync redesign's §3.4.1:
  - `GET /api/sync`: this caracole, its `device` (`computer`, the phone's `phone`), its songs and songbooks counted;
  - `POST /sync/compare`: one `GET /api/peer/state`, then a `GET /api/peer/unit` for each songbook that differs and
    the other has; compared with the kept answers (`peer_sync.merged_kept`), as `peer sync` compares; each
    difference's `names`, `change`, `part` and `with` (`peer_sync.names_of`, `change_of`, `part_of`,
    `listed_songs` of both sides' songbooks), `songbooks` (both documents of each that differs), `indexes` (the sites
    newer on either side; none with a caracole of another schema, `indexes_skipped` saying why, null else); kept 10
    minutes (`Compared`, its `found` for a Sync's scope: one kept without it has every conflict it proposes chosen
    first);
  - `GET /api/sync/unit` (script only): a kept comparison's unit, both documents, the other's asked now, an import's
    read from its staged file (`sync_file_routes.file_unit`, as the phone's `SyncEngine.documents` reads a file's);
  - `GET /api/sync/indexes`: each site's newest read and tabs (`index_transfer.newest`, `tab_counts`), which the
    phone, a client, reads;
  - `POST /sync/apply`: `parts` (`parts_of`; none sent, all three), a conflict of those parts (`peer_sync.in_scope`)
    with no side refused, then `caracole peer sync --push [--parts=…] --compared HASH --choose=…` queued, a job of
    kind `sync`.
  - No `POST /sync/test`: Sync's comparison says what Test said of an address (one way each, the owner's ask of
    2026-12-01).
  - The phone's server/routes/SyncRoutes.kt answers the five alike (SyncJson; vectors/web/sync_routes.jsonl, under
    UTC, which `WebReplay.syncRoutes` replays with the other side's `peer_units`), but its `device` `phone` and the
    computer's `kind` `computer`; `alone(address)` the unattended sync (the three
    parts, `Conflicts.LEAVE`, none queued while one with that address waits or runs).
- **sync_file_routes.py** is the sync's Export and Import a file: `GET /api/sync/sizes` (what an export would hold:
  the library's bytes, its songbooks, the indexes' bytes by SQLite's dbstat, `peer_file.indexes_size`, and their
  tabs), `POST /sync/export` (`peer_file.export_file` of the parts named into `cache_dir/peer/`, one at a time) and
  `GET /api/sync/export` (that file once, an attachment named `peer_file.file_name`, streamed); `POST
  /sync/import/open` and `/sync/import/part` (a file sent in parts, `json` and `bytes` routes with the form token in
  their header, staged by peer_import.py for `caracole peer import`), `POST /sync/import/compare` (the staged file
  read whole and compared as `caracole peer import` compares it, `sync_routes.comparison_answer`, kept as a
  `Compared` of source `import:<id>`, kind `file`, holding the file's parts; refused in peer_file.py's words and
  deleted) and `POST /sync/import/drop`.
  - `POST /sync/apply` on that comparison reads the staged file again (409 `STALE` once this library moved) and queues
    `caracole peer import --yes --progress [--parts=…] --compared HASH --choose=… -- FOLDER` under `import:<id>`, a
    job of kind `sync` (`status.PEER_KINDS`), "Sync with a file from <name>".
  - `caracole peer sync`'s index stage gives a site read more recently here through these routes
    (peer_import.py `Uploader`: open, parts, compare, apply of the indexes alone, then `peer_push.wait_for`), and
    takes one read more recently there (`peer_sync.Peer.index`, then `index_transfer.merge`), each counted for its
    report (`{"event": "report"}`, `jobs.Job.report`, `jobs_routes.peer_outcome`'s `report`).
  - The phone's SyncFileRoutes answers alike (vectors/web/sync_file_routes.jsonl, its routes' limits among them).
- **review_routes.py** is a song in review's picker, `GET /review?song=ID` (pages.picker_form: its candidates, None of
  these and Drop the review, `.choice.drop`, "No match. Stop asking.", the last two not for a song not found's search
  hits), and its answer, `POST /review`: `pick` a candidate (`--pick`, with `fetch` fetched after it), `none` (`--none
  --seen`, the candidates `shown` the song's now) or `drop` (`DROP`: `review_steps(display, drop=True)`, "Drop the
  review of …", no fetch, `shown` unread, so a review with no candidates takes it, the card's `.drop-review` button);
  a drop of a song not in review now (matched since, or not found) is the 409 "needs no review now", an ignored song's
  the 409 "Ignored", and an answer waits for the song's own request (409, a link to it), but for one that gives this
  very answer, which is the answer's: a row tapped twice (`_gives`). The phone's ReviewRoutes answers alike
  (vectors/web/review.jsonl).

### The router

- web/__init__.py names its parts, and web/app.py's docstring the modules of routes and the checks every request
  passes.
- app.py is the router and what every route shares (`Request`, `Response`, the answers' shapes, `WebApp.db()`,
  `.overrides()`, `.submit()`, `.queued()`).
- A route lives in its area's `*_routes.py`, as a `Route` in its `ROUTES`, which the router gathers from every such
  module, and a line of its docstring (test_web_app.py checks both): neither a new route nor a new module of them
  changes app.py.
- A route declares its body's kind and limit (`Route(..., body="form"|"json"|"bytes", limit=bytes)`): server.py asks
  `app.body_limit` before it reads a body (16 KiB for an unknown path); a `json` or `bytes` route needs the
  cross-origin check and the `X-Caracole-Form-Token` header, a form route its `csrf` field.
- A route refuses with `pages.Refused`, which `WebApp.handle` answers as the message page, or to the page's script as
  JSON: every refusal as data.

### What keeps other sites out

- Every `/api/` read is refused to another site's fetch (`security.own_page_read`), and every write passes
  security.py's cross-origin check and carries the form token.
- **The one exception is Make this my version from Export PDF**, the owner's explicit choice:
  - `GET /export.pdf?…&mine=1` (export_routes.py), a plain link the sandboxed viewer follows, queues
    `caracole render --song --version --mine` with no form token and no cross-origin check.
  - A site could change a song's saved version with a link of its own; nothing is lost (Reset or another version
    undoes it), and the host-name check holds for it as for every request.
  - Widen it to nothing else without the owner (security.py,
    `test_web_export.py::test_mine_is_a_plain_link_with_no_token_but_the_host_check_still_holds`).
- There is no sign-in, by the owner's choice: no access token, no cookie, no secret; whoever can reach the server may
  use it, so it is for a network they trust (a LAN, a tailnet).
- What keeps other sites' pages out is the host-name check (DNS rebinding), the cross-origin check, the form token and
  `own_page_read`, with Referrer-Policy `same-origin` (header and every page's meta tag), so that a form a phone posts
  over plain HTTP carries its Origin (`test_web_server.py::test_a_phone_on_the_lan_cancels_a_request`).

### Jobs and requests

- **One caracole serve a state folder**: requests.jsonl has one writer, so `caracole serve` holds an flock of its own,
  `state_dir/serve.lock` (commands/serve.py `_the_one_server`, never caracole.lock), from before its history is read
  until it stops, and a second one of the same state folder refuses to start in words; the lock goes with a killed
  process (`test_commands_serve.py::test_a_second_server_on_the_same_state_folder_refuses_to_start_while_the_first_runs`).
- Beyond a wanted.txt line, every change runs as a `caracole` command queued in jobs.py (One caracole at a time,
  the root AGENTS.md): in the queue, one at a time, or in the lookups' lane (`jobs.lane_of`: a lookup, a pasted UG link,
  LaCuerda's search, an artist's page, a song's lyrics searched under a name, `lyrics --as`), up to `LANE` (3) at once
  on workers of their own (`caracole-lane-N`), started at once unless the song has a job in the queue. The queue's
  worker starts a job only while no lane job runs or waits, a lane worker the first lane job whose song has no job
  running (`JobQueue._take`, which `_next` wraps; `jobs.song_of_job`, Make this my version's and a harmonica reading's
  jobs the song's too, and a lyrics search's, `LYRICS_SEARCH`, no song's everywhere else, among `INDEX_READS`): a song
  never has two jobs running, a lyrics search, its pick (`LYRICS_PICK`, `lyrics --record --progress`, the queue's and
  the song's, `song_key_of`, joining no lookup), the pick taken back (`LYRICS_CLEAR`, `lyrics --clear`, the queue's and
  the song's, no stages) and its transcription never at once
  (`test_web_jobs.py::test_a_lyrics_search_and_a_pick_or_transcription_of_one_song_never_run_at_once`), and its own
  job keeps its order (`test_web_jobs.py::test_a_songs_own_job_keeps_its_order`,
  `::test_a_lookup_asked_while_the_songs_own_change_waits_or_runs_goes_into_the_queue_behind_it`). A queued one's
  line counts what it waits for (`jobs.ahead`: a lookup the lane's before it, any other every one before it and every
  lookup), and the Journal says its place among those queued in its own place, the queue's next "Queued · next,
  after the lookups" while a lane job runs or waits (feed.py `AFTER_LOOKUPS`), every running one under Now in the
  order they were asked (feed.py; test_web_feed.py); with no lane, as one queue, the phone's, to the byte.
- The one line a request shows is status.py's, read from the job's steps and the song's state, never from which
  commands ran: a step's label is that line while it runs ("Adding to the library").
- The library page's Requests tab (its label Journal), its last, says that line its own way (outcome.py): `#tab=requests`,
  library_assets/requests.js, drawn from `/requests.json`: web/feed.py; no page of its own, every link and redirect to
  a request is `/#tab=requests&job=N`, status.py `details_href`.
  - Its first group, Needs you, holds the failed requests (their outcome's tone) that still have a next step, newest
    first, until a later request with the same `song_key` is done without failing; then they are their day's. An
    interrupted one is its day's. Each request says what it is `about` (feed.py `ABOUT`; the phone's own kinds
    `Feed.OWN_ABOUT`) and its `song`, artist and title apart, from its command's words or the library, or none.
  - Its finished requests keep their steps (feed.py `_finished`, `"steps"` right after `"reason"`): a lookup's, a
    sheet from a YouTube video's, a transcription's, a sheet from an audio file's or a lyrics pick's that started
    (`outcome.lists_steps`; the phone's
    `Outcomes.listsSteps`, whose `RequestsRoutes` hands `Feed.feed` their chips), never one cancelled before it ran
    nor a request of other commands.
  - A sheet's search that found no video that fits: its progress line `{"event": "videos", "videos": […]}`
    (commands/get.py `_Lines.refused`, youtube.py `refused`) is `Job.videos` (`jobs.videos_of`, `VIDEOS_KEPT` at most,
    an entry with no video's id passed over), history.py's `videos` (written only when known, so a line of before
    reads as none known), and feed.py's `videos` after `steps`: what is said and each video, its address made of its
    id, with Use this one, `POST /youtube` with the song and the address, as a card's Make a sheet posts.
  - The four staged jobs over one song (staged.py: a sheet from a YouTube video, `YOUTUBE_STEPS`; a transcription,
    `TRANSCRIBE_STEPS`; a sheet from an audio file, `AUDIO_STEPS`, the YouTube sheet's, its Audio step naming no site;
    a lyrics pick, `LYRICS_PICK_STEPS`, Song, Lyrics, Chords and PDF, its Lyrics step naming the record's site) share
    outcome.py's rules, each given its own stages (`_staged`, a `Staged`: its steps, the stage of its words that may
    wait, the stage whose words its Ready says, the chords or the pick's lyrics, and the step that names a site and
    which): `_staged_steps`, `_staged_holds` (Ready: what that stage says, the sheet's chords or the lyrics a pick took
    and what they replaced, or why its words wait; a YouTube sheet whose lyrics were done but whose heard words failed:
    "Chords only, no lyrics: the words couldn't be heard here (why)."; a YouTube sheet's one Words step is its vocals
    and words stages) and `_staged_stopped` (Not made yet, a pick's Not kept: the first stage after the song's that
    stopped it).
  - A lyrics search (`LYRICS_SEARCH`, no stages) says its step's label while it runs, then its last line's words as
    LaCuerda's search's (`_artist_read`: Searched, Nothing found, Not searched with Try again; cut at its first "; "
    or " (" outside a “quoted” name, `_cut`, Status.kt's `cut`, so "(Live)" in the name is said whole); a lyrics pick
    (`LYRICS_PICK`) is Ready once its lyrics stage kept them, its chords skipped but for no new lyrics said after what
    it took ("… No audio to make an auto sheet from."), else Not kept: a wait or an error with Try again, a record
    gone (`lyrics_pick.NO_LYRICS_NOW`, status.py `record_gone`) missing with none; failed after the keep it says so in
    the command's last line ("Lyrics kept; the job failed after: …", `lyrics_pick.KEPT_FAILED_AFTER`, status.py
    `_kept_failed`), and interrupted after it "Lyrics kept." before the stop; that pick taken back (`LYRICS_CLEAR`, no
    stages) says its step's label while it runs, then its command's one line ("Cleared the record you picked for …",
    `lyrics_pick.CLEARED`, status.py `cleared`; outcome Cleared and the rest of it), and for a song with no record
    picked "Nothing to clear: …" (`lyrics_pick.NOTHING_TO_CLEAR`), an answer, never a failure; Status.kt and
    Outcomes.kt alike.
- The library page's lines read only its steps (`outcome.progress`: while a lookup runs, once it has run a second
  (`BAR_AFTER`), its line, a song's or a result's row, is a bar of them, library.js `showLine`'s `barred`: a segment
  a step, `segsOf`, then the step in hand, its site and `count`, `stepWords`, "Sheet · Ultimate Guitar · 3 of 7",
  what a screen reader hears; while a nightly run holds the library, the view's `waits`, "Waiting for the library · 1 of
  7", that step drawn waiting, `waitsIn`; ended otherwise than Ready, its words, and under them that bar frozen,
  `drawSteps`' `.step-bar`, a picture for a screen reader, named by every step and its state; and the list of the
  steps, `stepList`, also `window.caracoleLibrary.stepList`, the one function that draws one (a line a step: its
  mark, name, site and what it found; once over, the skipped ones folded into one last line), shown in the frozen
  bar's place while the song's card is open, following a running lookup under its bar), never the rest: a finished
  one's outcome, a reason from its stages and its song's state (never made up: Not on the sites says UG has no
  chords only once the fetch asked it, `SongFacts.asked_ug`), and its next step.
  - Its steps are every one the lookup has from its start, a step whose every stage ended skipped kept in its place
    (`skipped`), so the total only rises; a sync's, a take's and a request of commands still leave a skipped one out.
  - `at` and `count` ("3 of 7") are the step in hand (`outcome._in_hand`): while it runs the running step, else the
    first waiting, else the last; once over the first that failed, else none; the bar shows them while the request
    runs, and the frozen bar once it is over. `doing`, right after them, while that step's running stage is a long
    one that says what it does (status.py `LONG_STAGES`, `doing`: a YouTube sheet's audio and chords, a
    transcription's vocals, words and chords; the number first, nothing the step's name says, "1:20 of 3:45", "~12
    min", "2 of ~12 min"), which `stepWords` says after the count (`.step-doing`, in the room the step and its place
    leave, `flex: 1 1 0`; under 400 px its bar's place a screen reader's alone, `.step-count` clipped, and its own
    " · " left out, `.step-sep`, so 320 px shows it whole; for the eye alone, `aria-hidden`, changed in place on the
    same bar, `sayDoing`, so the line's live region never reads each of Whisper's windows). status.py's line says
    every long stage's words after its own ("Transcribing the lyrics · 1:20 of 3:45"), a sync's or an import's
    `index`, the phone's `mirror`, an index `merge` and a take's or an import's `render` too, which have no bar,
    their line the Journal's and the tray's ("Making pages of what was taken · 12 of 20 songs"); the phone's
    `Status.LONG_STAGES` and `Outcomes.progress` alike. `waits`, true, while that step's running stage waits for the
    book (`outcome._waits_for_the_book`: its detail begins as status.py's `_WAITING`, the test `_stage_line` makes
    for "Waiting for the library"; the phone's `Outcomes.waitsForTheBook`, by the same rule though it takes no lock).
  - Each step (`outcome.Chip`, `{name, site, state, found}`) names its site in full (`site`, `outcome.SITE_NAMES`
    of its tag: "Ultimate Guitar", "LaCuerda", "YouTube"; a tag it lacks as it is) and what it found (`found`,
    `outcome._found`: its stages done in their words, one failed in the outcome's words where they parse, else in
    its own, joined by " · "; nothing for a plain, a skipped or a waiting step, nor from a stage the server cut
    off, whose words are what it said while it ran); a sync's, a take's and a command's step has neither.
  - Nothing for a request's first second (`outcome.BAR_AFTER`, decided by the server, so a reload agrees): no steps
    until it has run one at the view's `now` (one a `/jobs.json` answer, `jobs_routes.views`, the phone's
    `JobsRoutes`), and none ever for one over within it, frozen or not.
- Cancel takes a request that hasn't started out of the queue (`JobQueue.cancel`, a lookup waiting for a slot in the
  lane among them, never one that runs, with the jobs `submit_all` queued `together` with it), keeping it in the
  history as over ("cancelled"), so a page that follows it hears it ended.
- Try again queues a finished one's steps again (a removal's asks its question again).
- **A sandboxed viewer reaches a form** only through a GET page of the server's own, whose form posts with the token:
  - `/versions` (versions_routes.py: Make it the default, Keep and Let caracole pick,
    `caracole versions --choose`, `--keep` and `--clear`, with `--progress`: the job's stages, a lookup's for
    `--choose` and `--clear`, which run `caracole get`), each a job under the song's key, which jobs.py's `_pick` joins
    as a lookup's `--tab`;
  - and `/harmonica` (harmonica_routes.py: a harmonica tab's readings, each pinned, or Back to our guess,
    `caracole harmonica --as` or `--clear`), linked from the tab's page by harptab.js when served, each job under
    `jobs.READING`, the song's change as Make this my version's `EXPORTING` is (status.py, jobs_routes.py).
- What a done job came to is read from the song's state and overrides.toml again (`caracole get` exits 0 on a block or
  a spent budget, the sheet unchanged), after the job itself: one that ends in between is shown running, and the page
  looks again.
- **Its Export PDF is no page**: `GET /export.pdf` (export_routes.py) renders the version in this process (render.py
  `version_pdf`, in a private folder under the cache) and answers it as an attachment, writing nothing into the
  library and recording nothing, with no lock and no queue.
  - With `mine=1` (the exception above) it queues Make this my version too, under the song's key (`jobs.EXPORTING`,
    `jobs.MINE`).
  - The viewer's Export PDF is a link to it, which its sandbox may download (`viewer_csp`: `allow-downloads`, nothing
    else added), the page staying where it is.
  - On a version whose music differs from the song's own (key, mode, capo, swaps, shapes: viewer.js `musicOf`; never
    a reading setting nor the instrument, the player's), a modal dialog asks first, Make mine
    (`mine=1`), Download only or Cancel (test_viewer_panels.py, test_web_server.py's download in the real sandbox).
