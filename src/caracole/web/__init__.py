"""``caracole serve``: the library page over HTTP, with a form to request songs.

A small server from the standard library (``http.server``), in these parts:

- security.py: the host names it answers to (a guard against DNS rebinding),
  the cross-origin check every write passes, and the form token. There is no
  sign-in: whoever can reach the server may use it.
- files.py: the library's files, opened without following a link, and only
  the kinds caracole keeps there; and the pages caracole wrote there (the
  sheet viewers, a kept version's among them, and the songbooks' pages), only
  while each is still as written.
- jobs.py: the queue and the lookups' lane. A request runs the ``caracole``
  command line in child processes: the queue's one request at a time (``caracole
  add``, a review's pick, ``caracole remove``, a sheet from a YouTube video, a
  song's lyrics transcribed from its audio, a sheet from an audio file...),
  and beside it up to three of the lane's (``caracole get``, a pasted UG link,
  LaCuerda's search, an artist's page), which start at once unless their song
  has a job in the queue and take turns with caracole's lock. Each takes the
  lock and keeps the pause after the last request any caracole sent, as it does
  from a terminal, so the server is never more aggressive than the CLI.
- history.py: the requests kept across a restart, ``state_dir/requests.jsonl``,
  the queue's own file: a line a request each time it changes, read back when
  the server starts, what waited or ran then interrupted.
- status.py: the one line a request shows on its song's card, read from its
  job's steps and, once it is over, from the song's state; outcome.py: the
  Requests tab's own view of it, the running one's steps and a finished
  one's outcome, reason and next step.
- app.py: the router, as a function from a request to a response, what
  every route shares (the answers' shapes, ``Refused``, the database, the
  queue) and the checks every request passes; server.py puts it on a socket.
  Each area's routes are a module: library_routes.py (the library page,
  requests, Fetch now), review_routes.py (the picker), jobs_routes.py (the
  library page's Requests tab, /requests.json: feed.py; its Cancel and Try again, /jobs.json, /api/jobs),
  journal_export_routes.py (the Journal's debugging files, the whole Journal's and a request's: debug_export.py),
  search_routes.py (search as you type, lookups, LaCuerda's pages read and its own search), remove_routes.py, songbook_routes.py,
  export_routes.py (a sheet's PDF in the version its viewer was left in,
  downloaded at once; Make this my version),
  versions_routes.py (one of Ultimate Guitar's versions of a song's sheet made
  the one, or kept beside it), harmonica_routes.py (how a harmonica tab is
  read: the readings caracole weighs, one pinned in overrides.toml),
  guitar_routes.py (a song's Guitar Pro file
  drawn and played in the browser: guitar_page.py, with alphaTab's bundle,
  alphatab.py), tuner_routes.py (the tuner a sheet's bar opens, the one page
  that hears the microphone: tuner_page.py), offline_routes.py (``/api/offline``, what caracole's Android
  app copies of the library to read it offline: every file the library page
  caracole wrote links to, as the server sends each), peer_routes.py
  (``/api/peer/``, this library's units for another caracole to compare and
  take, and ``POST /peer/pull``, its units taken: peer_sync.py), sync_routes.py (the Sync tab: another
  caracole's library compared with this one, and ``caracole peer sync`` queued with your choices),
  sync_file_routes.py (Export, this library's ``.caracole`` file made and sent once, and Import a file, one sent
  here in parts and staged for ``caracole peer import``: peer_file.py, peer_import.py), youtube_routes.py (a
  song's auto sheet from a YouTube video pasted on the library page: ``caracole
  youtube --sheet`` queued), transcribe_routes.py (a YouTube song's lyrics transcribed from its audio, its sheet
  made again over them: ``caracole transcribe`` queued) and audio_routes.py (an audio file uploaded, staged by
  audio_store.py, and its song's auto sheet: ``caracole audio --upload`` queued).
  pages.py: the pages it writes itself (a song's picker, another version, how a harmonica tab is read, Remove's
  question, errors): a × that leads back, the page's title and, for a library that isn't the usual one, its badge
  (library_name.py), over a song card's parts (parts.py: a heading, tiles, rows, forms; the library page's own
  styles, library_assets/page.css), with no script.
- recording.py: a sheet's page sent with its song's recording in the empty place it keeps, and follow.py: the beats,
  chords and lines the page follows it by, from what was heard in it.
- songbooks.py: the songbook forms, each queued as its ``caracole songbook``
  command (songbook_routes.py). Each songbook's page is one of the pages
  caracole wrote that app.py's ``written_pages`` serves.

The server itself never takes caracole's lock. It reads the database, as
``caracole search`` does, and writes only wanted.txt, as ``caracole add`` does
before it waits for the lock, and its own request history (history.py), which
no command reads or writes.
"""
