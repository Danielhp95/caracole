# AGENTS.md: android/: the phone

The Android app and caracole's rules in Kotlin, module by module. What makes the phone agree with the computer to the byte (the corpus, the drift protocol) is the root AGENTS.md's.

## android/

The Android app and caracole's rules in Kotlin (android/README.md; the plan above). A Gradle build of its own
(`android/flake.nix`: JDK 17 headless, Gradle, the SDK), packages under `io.github.danielhp95.caracole`:

- `:mirror`: the computer's pages on the phone, as `GET /api/offline` lists them (manifest, blobs, the sync), each
  page gated by its unit (`UnitGate`, `Mirror.pageFor`).
- `:core` (plain JVM): caracole's rules, each package the port of a Python module:
  - `db/`: db.py, its migrations from `caracole/schema/migrations.json` in the bundled SQLite (sqlite-bundled 3.50.1,
    FTS5), and the phone's own tables (`phone.sql`: `phone_overrides`, `phone_songbooks`); unlike db.py, no
    `caracole.sqlite.v<N>.bak` before a migration (each version is one transaction, rolled back whole on a failure; a
    whole copy, about 400 MB with the catalogues, is one Android never lets an older APK use; the phone's own backups,
    core.backup, are its way back), and each such copy an earlier update left beside the database deleted as it opens
    (`Database.isLeftCopy`: that exact name, or one cut short, `.v<N>.bak.<12 hex>.part`, a regular file in that folder
    alone);
  - `py/`: Python's Unicode and string semantics (unicodedata 16.0.0's tables, `re`'s classes); `keys/`:
    normalize.py and library.safe_name; `pinyin/`: pypinyin; `fuzz/`: rapidfuzz-cpp;
  - `json/`: canonical.py (canonical JSON, digests) and `json.dumps`'s kv text;
  - `search/`, `ug/`, `sites/`, `lacuerda/`: search.py, ug/key_search.py, ug/artist_tabs.py, lacuerda_index.py and
    the other sites' search (iReal Pro's forum's: `IRealSearch`, `IRealIndex`, on `core.ireal`'s names; its lookup
    `IRealFetch`); `ireal/`: ireal.py's chart reader and thread pages; `names/`: song_names.py; `index/`: index_transfer.py's merge (its guards: a file of
    tables alone, read in its `sqlite_master` before any table, `trusted_schema` off while attached, kv's columns
    checked; its `progress`, `MergeProgress`, index_transfer.merge's events one for one: `planning`, each site, each
    action, `tab` after each `UG_CHUNK` of UG's sitemap rows, by `tab_id` range in one statement's order, and the
    phone's own `optimize`; `Paced`, a stage's words at most once a second, a step's first and last at once);
  - `library/`: songs.py, removal.py's rules, overrides.toml and songbooks.toml as tables, audio_store.py
    (`AudioStore`, below); `sync/`: peer_sync.py, and the phone's sync engine and peer client;
  - and milestones 4–6's, each in its section below: `http/`, `health/`, `config/`, `html/`, `lookup/`, `ug/`,
    `match/`, `lyrics/`, `lacuerda/`, `sites/`, `inbox/`, `share/`, `songbooks/`, `backup/`, `catalogues/`
    (GitHub's release of the site catalogues, below) and `models/` (the chord models' download, below).
  - testFixtures: `Corpus`, `Fixtures`, `TestDb`: how every Kotlin test reads the corpus and makes a database;
    `Masked`, a page as the corpus holds it: each file it inlines (a stylesheet or script copied from src/caracole)
    its mark, `\0asset:NAME\0`, and each hash of its policy `'sha256-\0hash\0'` (helpers.corpus.masked), so that
    an edit to a CSS or JS file moves no vector (`viewer.testing.ViewerMasked` finds a viewer page's files by its
    policy's hashes). What the masks hide is checked once a page kind: its files' list and order
    (vectors/viewer/theory_assets.jsonl, LibraryAssets' own) and that its policy's hashes are of the bytes it inlines
    (TheoryReplay, LibraryPageTest).
  - Each module's test task takes as inputs the corpus areas its replays read alone (its build.gradle.kts), and
    none but `:app`'s takes the copied CSS and JS (the root build's `normalization`): a CSS or JS edit leaves every
    other test task up to date. Never in `:app`, whose packaging tasks would leave the edit out of the APK as well:
    `checkApkPages` fails, after every build of one, an APK whose pages' files aren't src/caracole's.
- `:server` (plain JVM): web/ on the phone, on Ktor CIO at 127.0.0.1 behind a launch secret (a sheet's recording alone
  by its own key: `Route.keyed`): `http/` (app.py,
  security.py, inline.py, the message page), `files/`, `page/` (library_page.py's page, from library_assets/ copied
  byte for byte at build time), `jobs/` (jobs.py, jobs_routes.py), `routes/`, and `Assembly.kt`, the phone whole.
  Ktor comes without kotlin-reflect (its `exclude`; app/proguard-rules.pro's `-dontwarn`s name where Ktor still
  reaches for it: a module a config file names, a reload, a module given as a function reference), so `LocalServer`'s
  module stays a lambda and nothing here reflects beyond `::class.simpleName`.
- `:app`: the Android app on its own server (`Caracole.kt`: one `Phone` a process, its server on
  `http://127.0.0.1:8738`, the debug build's 8739 (`Caracole.PORT`, BuildConfig's `SERVER_PORT`), else a free port;
  the launch's secret a cookie, `caracole-launch`, set in the WebView, which loads that exact origin alone,
  `mirror.Links`); a pull down at the library page's top (`PullToSync`: the WebView in a SwipeRefreshLayout, the
  library page alone, its Library tab, at its top, no `dialog[open]`, nothing under the finger scrolled down or
  `touch-action: none`: a songbook song's grip, never once a second finger is down, a pinch's to its end:
  `PullToSync.held`), the unattended sync below (`Syncs.run(probe = false)`), its
  spinner while a sync runs (PullToSyncTest); the app has no JavaScript bridge: the page
  reaches it by `/app/sync`, `/app/settings`, `/app/catalogues` links it answers on a tap (`AppLinks`), and it reaches
  the page by an address (`LibraryAt`), by calling the page's `caracoleMessage.say` (`PageMessage`), or, as Settings
  close over the library page and after an unattended sync, by having it ask whether the library moved under it
  (`caracoleLibrary.check`, `MainActivity.checkLibrary`: it loads again only where it did; ExportImportTest); no title bar:
  the page under the status bar, whose area takes the page's own background, read after each load and each tap
  (`PageTop`), what stops the app from opening said on the opening screen (`OpeningScreen.failed`: caracole's name over a staff whose clef is its logo, a note a step, `OpeningStaff`); the tab row's
  Sync (app-tools.html's `/app/sync`), the library page's sync sheet (`LibraryAt`, `#sheet=sync`); Settings (boxes of rows under the pages' head,
  `screen_head.xml`: Computer, Offline, Reading, Your library, `/app/settings?card=computer` at the computer's, `SettingsActivity.CARD`): its Sync, alone (no Test: one way each, the owner's ask of 2026-12-01;
  a blank address said in place, `sync_no_address`), Export and Import a file open the sheet alone at theirs over
  Settings, which stays open under it (`SyncSheetActivity`, the owner's ask of 2026-12-22, Sync's too that day: a
  translucent screen, its WebView transparent and shown once the page loaded, `LibraryAt.alone`'s
  `#sheet=export&alone=1`, sync.js's alone: nothing of the page drawn but the sheet; its close goes to
  `/app/settings`, which closes that screen, as any `/app/` link does there; Back cancels the sheet as Escape does;
  no other page loads there; one at a time, singleTop and a guard in Settings; Android's question to notify, when
  not answered yet, asked first and the sheet opened once it is; a page loaded again there opens its flow again),
  the page's file input reaching Android's picker, `FileChooser`, its export the share sheet, `Exports`, in either
  screen, its copy in `Caracole.background`, so a screen closed meanwhile loses no export); Sync on Wi-Fi, that sync unattended
  (`Syncs.run`: `Phone.sync.alone`, a notification on channel `syncs` for the conflicts it left, titled "2 songs changed
  on both sides", the songs' names its text (`Syncs.conflictNames`), Choose (`#sheet=sync`) and Not now
  (`NotNowReceiver`); every notification's button takes its notification away, the screen it opens cancelling the id
  its intent names (`Answered`; Android does so for a tap of its body alone); its words, Settings'
  last sync (`Syncs.last`: the newer of the unattended outcome and the queue's newest `sync:` job over, a sheet's
  sync among them, its outcome kept across a restart in JobHistory's `phone` member (`outcome`; a done one whose outcome an older history lost says nothing), `Syncs.outcomeOf` its words; "Last sync today, 10:20 · Up to date") and the page's message (`SyncMessage`, said by `PageMessages` on the library page alone, the page saying none of it: its
  job's view `appSays`, `SyncRoutes.alone`), `Syncs.said`: "Up to date" only with nothing left and no index skipped, else what it
  took and gave, each conflict left "changed on both sides", every other unit left "not synced", and the index
  stage's words where the computer's database is of another schema (`Outcomes.indexesSkipped`), and what to do its
  one action (`Outcome.next`): Choose for conflicts (`#sheet=sync`: the sheet compares afresh and shows each), Journal
  for the rest and a failed job (`#tab=requests`: that sync's entry's Output lists each unit taken and given, then each
  unit left by its name and its why: SyncRoutes.said, Feed's step of what a request of the phone's own said,
  `Feed.SAID`; a fresh comparison wouldn't), Settings for no address (`/app/settings?card=computer`);
  a stage that failed, its words); the queue's work, a
  sync among it, in a foreground service (`SyncService`), whose line names a sync with a computer "Syncing with <its
  name>" (`Working`: the job's display, "Sync with <its name>", made a doing), a file's import its own name.
  - Its debug build is an app of its own beside F-Droid's release (`io.github.danielhp95.caracole`, the release key):
    `io.github.danielhp95.caracole.debug` (`applicationIdSuffix`, versionName `…-debug`), "Debug caracole" with an
    amber icon and a DEBUG mark (src/debug/res), its own data and port, its tests
    `io.github.danielhp95.caracole.debug.test`; the classes stay in `io.github.danielhp95.caracole` (the namespace).
    `android/scripts/phone-install.sh` builds a checkout's and installs it on a real phone (tests/test_phone_install.py).
  - A page on its way: a 3 dp bar in `@color/accent` at the top of the page area (activity_main's `page_load`, over the
    WebView, under the opening screen, `importantForAccessibility="no"`; `LoadBar`: a sliding segment, still with
    animations off). `PageLoad` says when: started at `shouldOverrideUrlLoading` where `follow` loads
    the page and isn't a fragment navigation (`PageLoad.fragmentNavigation`: to an address with a fragment, the shown
    page's; `/` from `/#q=…` loads again, as the HTML standard has it), at Back where `copyBackForwardList()`'s entry
    behind is another document (`PageLoad.sameDocument`: never over a layer, a search or a tab, one document), at
    `showLibrary`, `showSheet` (unless a fragment navigation), `showPage` and `leaveShare`, each toward its address, and
    at a main-frame `onPageStarted` no start saw begin (a script's `history.back()`, a form's POST); shown `DELAY_MS`
    (100) after its start, faded in over `FADE_MS` (100); ended at `onPageCommitVisible` or `onPageFinished` (a
    restore may send no commit) once its page began (`PageLoad.began`, its `onPageStarted`: the page left, still
    finishing, ends no load begun after it) or when it names the load's address (a navigation answered 204 or dropped:
    the WebView's `onPageFinished` of it, no `onPageStarted`), at a main-frame error, the renderer gone, a download,
    or `LIMIT_MS` (30 s). A press while the page shown is still on its way is a new load, the bar as it was. `/app/` links, files, prints and
    the web start none (`follow` answers them). PageLoadTest (JVM).
  - The WebView's back/forward cache (androidx.webkit 1.18.0, `WebSettingsCompat.setBackForwardCacheEnabled` behind
    `WebViewFeature.BACK_FORWARD_CACHE`; none of its experimental `BackForwardCacheSettings`): the library page, sent
    `private, no-cache` (`no-store` is never kept), stays alive under the page a press opened, and Back restores it
    with no request, at the reader's place. A restore sends `onPageStarted`, `doUpdateVisitedHistory` and
    `onPageCommitVisible`, never `onPageFinished`: the client's `ready` (the status bar's colours, the focus, the
    message kept for the library page) runs at `onPageFinished`, and at
    `onPageCommitVisible` for a restored page (complete already, and no main-frame request for its address since the
    last commit: `mainRequested`; of the same `onPageStarted`: `pageStarts`), so `pageReady` is true again and a
    `PageMessage` offered during the restore is said.
  - The reader's place (`Places`): where a link, Back, the share's Cancel or a page the app opens (`showPage`,
    `showLibrary`, `showSheet`) leaves a page for another document, `leaving` notes the WebView's scroll and width, the
    text size, the view's height and the page's full height by history index (a text size changed since, a pinch on
    the page above it, keeps the line at the screen's middle once the page's height has settled, y' = (y + V/2)·(H'/H)
    − V'/2 clamped to the page: `Places.Spot.at`, `Places.anchored`; the ratio of the scrollable heights, right only
    halfway down, missed by rows near either end; at the same text size the place is its pixel, a sync's rows
    never scaled; a new entry drops the places past it, as the WebView drops that forward history); a place waits for
    the page left there (another address committed at its index drops it, as does a view of another width: the screen
    turned or resized, the page reflowed, and the WebView's own restoration stands; and a page opened anew there,
    `Places.committed`: one rule, `Places.commitOf`, says at the commit what it is: no main-frame request for it,
    restored; asked for at another history entry than the last page committed, a step (placed by its navigation's
    type, `back_forward`; a restored page whose own reload asked for it before its commit was heard reads `navigate`,
    and keeps its place for that reload); asked for at the same entry, a reload, placed, or a page opened anew over
    the one shown, whose place is used up. Which of the request and the `onPageStarted` came first tells nothing: the
    emulator heard a restored page's reload's request before the restore's start, threads apart) and is used up once put back, or once the
    reader or the WebView moved the page first. `place` puts it back where that page was restored, is a
    `back_forward` load, or is a `reload` of it begun before it was put back (a reload of the page shown notes its
    place at its start, unless one still waits: a reload from its top is left at its top): WebView 133 puts a restored page at its top as it commits it
    (`AwContents.scrollContainerViewTo` from its own message, just before `onPageCommitVisible`, after the page's
    `pageshow` saw its place), and puts no place back at all on an entry its cache held and let go (a pinch, its
    timeout, memory; with the cache off the same Back kept the place). `place` waits, every 50 ms for 5 s at most,
    until the page is tall enough, and acts only while the page is where the commit left it: a touch or any scroll
    of the page (the reader's, a key's that scrolls, the page's own) ends it, never fought; the next load's start
    ends it with its place still waiting. A restored page is placed at its commit, with no round trip to the page
    first (a frame drawn at the top would mark the list's `content-visibility` runs at the place as skipped, painted
    blank after the scroll), and confirmed at `SHOWN`'s answer: put back again only if it is at the top by then. The places are not
    saved: after a recreation with its saved state (`restoreState`), Back's library is put at its place by the WebView
    itself from that state, with the cache on as off (measured, BackForwardCacheTest), and the app, holding none,
    does nothing; `backCallback` runs once the history is restored, so a Back at once goes back in it.
  - A setting the WebView sees change evicts the page (a pinch's text size: reason `masked`), so `TextPinch.set` sets
    none that is the same; Settings and the background evict nothing. The page's catching up on a restore (its jobs,
    its token) is its own (library.js, on `pageshow`). BackForwardCacheTest (a computer): the library restored alive
    from a sheet, at its place after a recreation, and a message waiting said on the restored page. PlacesTest (JVM).
  - A recording the page plays, a sheet's or a card's (the browser's own `<audio>`), and what a phone does to it:
    - paused by the app (`pauseSound`: every `<audio>` of the page, which hears of it as of its own pause) in `onStop`
      (another app in front, the screen off; not under a shade pulled down, nor in a split screen) and at
      `ACTION_AUDIO_BECOMING_NOISY` (headphones pulled out, Bluetooth gone; heard while the app is on the screen, as
      nothing sounds else). The WebView does neither by itself, and nothing starts it again but its ▶;
    - another app's sound, a call: the WebView asks Android for the audio focus itself and pauses at its loss: nothing
      of ours;
    - a page left for another is silent, the library kept alive in the back/forward cache too; the screen stays on by
      the page's own lock (viewer/screen.js), a sheet turned plays on, and so does one switched to dark, as battery
      saver does by itself (`configChanges`).
    RecordingTest (a computer with a recording: `python -m tests.helpers.demo_library DIR`), the light measured against
    the sound's clock too: 0 of 237 frames late on the emulator.
- `:viewer` (plain JVM, milestone 5): the page builder, viewer/ in Kotlin, with viewer/'s `.js`, `.css` and voicings
  copied byte for byte at build time (`copyViewerAssets`).
- `:e2e`: the end-to-end phases against a real caracole serve (`PhoneScenarioTest`, driven by
  tests/test_android_e2e.py, below), and `PageBuildBench`, a `*Bench` of `gradle :e2e:bench`: the phone's library page
  build timed part by part against a big_library computer (`python -m tests.helpers.big_library build DIR`: 420 songs;
  the README's numbers are of `--songs 2000`,
  whose `DIR/scenario.json` lets `python -m tests.helpers.e2e_library serve DIR PORT` serve it; skipped without
  `-Pcaracole.e2e.server` and `-Pcaracole.e2e.dir`; android/README.md's Performance notes, the root AGENTS.md).
- `:ml` (Android library, the chords-on-the-phone design): BTC and beat_this on ONNX Runtime 1.27.1 built from its
  source (`OrtModels`: `chords`, `beats`, a chunk at a time, `padding` the graph's mean, `RUNTIME` "onnxruntime
  1.27.1"; Gate R, the owner's "Build 1.27.1" of 2026-11-27), an `implementation` of the app, both builds (stage S,
  E33), and only in the `./android#ml` shell, whose `CARACOLE_ONNXRUNTIME` names the runtime's Maven folder: without it
  settings.gradle.kts includes no `:ml`, and the app takes src/noMl's `PhoneChords` and `PhoneExaminer` (none) for
  src/ml's, no Chords bench (`BuildConfig.CHORDS_BENCH`), and leaves out src/debugMl, src/testDebugMl and
  src/androidTestMl, so the other shells build and test the rest with no ONNX Runtime; any release packaging task
  (assemble, bundle, package, install) refuses there as the task graph is ready, before anything runs. The release carries the chord models' libraries for arm64-v8a alone (app/build.gradle.kts `releaseMlAbis`,
  `BuildConfig.ML_ABIS`; SQLite's for both): `MlChordModels.deviceProblem(carried=)` says "no chord models for this
  phone's processor" on an x86_64 phone, one that translates arm64 too (the primary ABI, `SUPPORTED_ABIS`' first, is
  the one whose libraries are installed, as `PhoneYouTube.carries` asks); `checkApkSize` (after every release build)
  fails an APK over 100 MiB.
  - The runtime: nix/onnxruntime-android.nix, with no network: nixpkgs' pin of the v1.27.1 source
    (`sha256-i2u/JnfbJ/srsZY3ATb2YsBBXEhTGhatsr3+9eHVV3M=`, cache.nixos.org's: github.com/microsoft/onnxruntime answers
    404), its CMake dependencies deps.txt's zips by SHA-256 in a local mirror; android/scripts/build-onnxruntime.sh's
    `java` (the bindings by javac, once: ORT's own Java path runs Gradle, which fetches), `native` (an ABI, arm64-v8a
    and x86_64, NDK r28c, the CPU provider alone, telemetry off: 1.27.1's is opt-in, never set; the kernels of
    android/ml/onnxruntime-ops.config's ops alone; at most 8 jobs; paths mapped, no build id, `EPOCH` its one date:
    two folders give the same bytes) and `aar` (no provider, no permission, every zip's entries sorted). No Maven AAR and
    no TelemetryInitializer to remove: `ORT_DISABLE_TELEMETRY` is still set before the first environment, for a later
    runtime (the app's `NoTelemetryTest`); `ApkScanTest` scans the AAR in the ml shell's `gradle test` (skipped,
    saying so, elsewhere) and both APKs by `gradle :app:apkScan`. Built once a machine (about ten minutes an ABI), the ml
    shell's entry roots it (`$XDG_STATE_HOME/caracole/gcroots/onnxruntime-android`), as `nix build
    ./android#onnxruntime-android -o PATH` does.
  - Its ops: android/scripts/onnxruntime-ops.sh (`--check` holds the committed list to the graphs) over `.#chord-models`'
    three graphs, as they are and as ONNX Runtime 1.27.1 (nixpkgs' python3Packages.onnxruntime at the android flake's
    pin, `./android#onnxruntime-ops-python`) optimizes them, ORT_ENABLE_ALL and ORT_ENABLE_EXTENDED, on x86_64 and on
    aarch64 under qemu-user (`./android#onnxruntime-ops-aarch64`, cache.nixos.org's aarch64 build: the phone's CPU's
    fusions), read by ORT's own tools/python. An op left out fails loudly at session load, never silently; Android's own
    arm64 build is the one thing the list was not read on, which the owner's bench on the phone checks.
  - Its sessions: no arena and no memory pattern by default (beat_this's peak RSS halved on the emulator), ORT's own
    with `arena = true`. Its `ModelParityTest` (its own test APK) holds it to vectors/autochords/models.jsonl on the
    emulator, every threshold the records' `gates`, beat_this's chunking, postprocessor and F-measure through
    `BeatThis`, which keeps no copy: it delegates to `:autochords`' `Chunks`, `Peaks` and `Scores` (`BeatThisTest`), the
    models `.#chord-models` (`./android#ml`'s `CARACOLE_CHORD_MODELS`), pushed by `device-test.sh --ml`; its test APK
    runs under AndroidJUnitRunner (no HTTP code there, so no `caracole.network=loopback`). `:ml` carries
    `caracole/autochords/` (BTC's graph, models.json), which `:core` leaves out.
  - **The Chords bench** (§9.1, Gate B0's numbers from the owner's phone, run by hand): `Bench.session` (one model on
    one thread count and arena setting: its load timed apart, then each file `passes` times back to back; the model's
    time alone, a look every second at the process's PSS and the phone's `Heat`, each run's true peak RSS or null where
    its reset didn't take; the heat guard stops it at critical; anything thrown, OOM too, its failure, an OOM known as
    one; the session written whole after each run, so whatever ends it loses only the run in flight), `BenchInputs` (the
    committed clips' records, kind `clip`; an `autochords_reference` JSON of the owner's, kind `reference`, streamed,
    its decoded samples dropped; one whose duration its mel's frames disagree with by more than 0.1 s timed by the
    mel's length and flagged, `BenchInput.lengthOf`, the report's `length_flags` and each run's `length_note`, and
    a line on the screen's log), `Heat` (thermal status from API 29, headroom from 30 at most every 10 s, the battery's
    charge counter, plugged, Battery Saver: unknown or null where the phone gives none), `BenchCodec` (a session's
    result across processes), `BenchReport.of` and `ofSessions` (`caracole-bench-<UTC>.json`: device, SoC, Android,
    runtime, app; the whole battery; each session; each run's seconds, RTF, PSS, reset and RSS peak, thermal states,
    battery change; a summary of the references with Gate B0's `speed_ok` and `memory_ok`, the clips' apart with none;
    `memory_ok` from the whole-life peaks of that setting's fresh sessions that finished every planned run, the load and
    the first run in (null with a `memory_note` where one didn't, false where one ran out of memory), the gates' limits
    in `summary.gates`, the warm runs' steady peak beside it; each session's `pid` and `fresh`; a later session's parity
    that differs from the first's in `differs`; `Parity` against the computer: BTC's frame agreement but near ties,
    fp32's logits, fp16's beats F, each file and setting once), held by `BenchReportTest` on the JVM. The app's
    src/debugMl alone has its screen (`ChordsBenchActivity`, Settings' Chords bench row under
    `BuildConfig.CHORDS_BENCH`) and its
    foreground service (`BenchService`, a special use, a partial wake lock, the screen-off round, the report saved after
    each session), in process `:bench`; each session in a fresh process, `:benchrun` (`BenchSessions.run` binds
    `BenchWorkerService` a session, its result a file, unbound and gone before the next; given up after no write for
    four times the run in flight's audio (5 minutes at least), or a minute after Stop, its last write kept and why it
    ended said (a hang or a dead process its failure, the bench going on; only Stop and the heat guard end the bench,
    `Bench.endsTheBench`, `runSessions`); its writes numbered, read by their number (`SessionWrites`), a failed rename
    its failure; Android's exit reason read for memory; what a crashed one left swept as the bench starts); the folder
    the owner picks (`BenchFolder`, the Storage Access Framework: the model files, checked by models.json's SHA-256 and
    copied into `no_backup/bench-models/`, `BenchModels`; the references; the report) and the clips as debug assets
    (`autochords/`, app/build.gradle.kts). Its whole-pipeline mode (Gate B1, the screen's Hear the songs (B1),
    `BenchService.HEARINGS`): the folder's songs and its `hearings` folder copied into `no_backup/bench-hearings/`,
    each song heard whole through `MlChordModels` (a fresh `:ml` a song, no checkpoint kept, Stop sent as its CANCEL),
    scored by `EndToEnd` (`BenchHearings`), the report's `hearings` member (`BenchReport.hearings`, `HeardSong`: each
    song's scores against the thresholds, lengths, stages, `ml_peak_mb`, and over all, no pass while a song wasn't
    heard, `not_heard`; null where it didn't run; no report file where the run threw). `ChordsBenchTest`
    (`device-test.sh --ml`) runs its sessions over the clips on the emulator, a process each, and the B1 mode over
    hearing.mp3 and hearing.m4a.
  - `android/scripts/release-check.sh` holds the release to it: onnxruntime and `:ml` on its runtime classpath (which
    names `:core`: read); ONNX Runtime's libraries for arm64-v8a and no chord models' library for x86_64 (SQLite's
    kept); classes under `ai/onnxruntime/` and of `:ml`; `caracole/autochords/`; one model file, BTC's graph, no
    weights' file; MlService in its `:ml` process; no bench name or Settings' row's words in its dex, no
    `assets/autochords/` entry, no TelemetryInitializer or bench entry in its manifest; 100 MiB at most; each APK by
    output-metadata.json's name, both built in the ml shell; the controls: the debug APK's bench and x86_64 libraries,
    `.#chord-models`' names, the runtime's AAR declaring no provider, `gradle :app:apkScan` (ApkScanTest's control
    finding each string where it would be), and native-check.sh over both APKs' runtime and libsoxr (both ABIs in
    the debug one, arm64-v8a's alone in the release). It handles
    no text: no ForbiddenApiTest.
  - Its native build (stage B1): `externalNativeBuild` of autochords/native/CMakeLists.txt for arm64-v8a and x86_64,
    NDK r28c (`ndkVersion`, the app's too, whose strip needs it; android/flake.nix's `ndkVersion` and `cmakeVersion`
    3.31.6): `libcaracole_soxr.so`, 16 KB aligned, stripped, no debug information (`-g0`), its reproducibility flags
    the CMakeLists' (§7: `-ffile-prefix-map` of the source and the binary folders, `--build-id=none`,
    `--hash-style=gnu`, `.comment` removed), `-ffp-contract=off`, every symbol but the JNI's hidden;
    `android/scripts/native-check.sh` checks the debug APK's, and `:youtube`'s `libqjs.so` (stored and aligned or,
    every build extracting its libraries since Y5.1, compressed; segments 16 KB aligned, stripped, no build path, its
    SHA-256).
  - **The decoder** (stage B1, E7): `Decoder.decode(file, into)`, audio.py `load_mono` at the file's own rate, into
    interleaved little-endian float32 written a buffer at a time, `into` deleted on any failure, every failure
    `UndecodableAudio` in words. `Decoded`: rate, frames, channels, the codec, what was trimmed, and `durationS`, the
    length music.py `read_audio` states by the computer's rule for the container (an MP4's `mdhd`, `Mp4`; a fragmented
    one's, yt-dlp's m4a on the phone, which has no FFmpeg to remux it, its fragments' length, `statedSeconds`, what the
    computer's remux of it states, yt-dlp's FixupM4a; an MP3's Xing frames less a LAME tag's delay and padding where
    mutagen reads the tag, `MpegHeader`; else the frames decoded, an MP3 that names no length's counted so). A WAV or an
    AIFF by `autochords.frontend.Pcm`, no codec; else MediaExtractor's first audio track and Android's own software
    decoder (`c2.android.*`, `softwareDecoder`), float PCM asked for (but `audio/raw`, a FLAC the extractor decodes
    itself), its output read in the encoding it names (`PcmEncoding`; one caracole doesn't read refused). Trimmed here,
    never by the codec: where the format names `encoder-delay` and `encoder-padding` the framework's codecs may trim
    them themselves (this emulator's do), so caracole takes both keys out of the codec's format and trims (`Trim`, its
    counts made the output's rate's at its first format, `Trim.at`: rescaled exactly, else the stated delay): an MP4 to
    its one media edit exactly, a fragmented one with no edit it takes (none, or a segment of 0) to its fragments'
    length, its priming kept (no box names it), as the computer's remux of it decodes (one whose fragments can't be
    read, a download cut short, refused:
    `fragmentsKeep`), an Ogg to its last page's granule less Opus's pre-skip (`Ogg`), an MP3 by the decoder's own 529
    samples (`DROPS_MP3_DELAY`, the decoders measured, any other refused: a LAME tag's delay after them, a headerless
    file's whole by a `silentFrame` first), else the delay and padding stated. Its loop is `CodecLoop` (plain code
    behind `CodecPort` and `SamplePort`: a decoder that stops is given up, a rate or a channel count that changes
    partway refused; `CodecLoopTest` on the JVM). `Mixdown.mono`, numpy's float32 mean of the channels, an array's or a
    file's. `DecoderTest` (`device-test.sh --ml`) holds it to vectors/autochords/decode.jsonl, every threshold its
    meta's `gates`: the lossless files sample for sample (a 24-bit FLAC, which Android gives as 16-bit, by the 16-bit
    gate), the lossy ones at offset 0 and SNR ≥ 60 dB whole and each second, every file's frames the computer's and its
    stated length within 2 samples (yt-dlp's two fragmented shapes, `decode-frag.m4a` and `decode-dash.m4a`, against the
    computer's remux of each: tests/fixtures/autochords/README.md); android/README.md says what it doesn't cover.
  - The whole hearing (E9), in a process of its own: `MlService` (`:ml`'s manifest, `android:process=":ml"`, not
    exported, the debug build's alone; one hearing a process, the process ended once its client lets go, a `CANCEL`
    or the unbind stopping it at its next chunk) runs `Pipeline.hear(audio, work, say)`, the computer's path step for
    step (tests/helpers/autochords_reference.py): `Decoder`, `Mixdown`, libsoxr HQ to 22,050 Hz through its stream
    where the file is at another rate (soxr's own length, beat_this's; BTC reads librosa's `ceil(n · ratio)` of it,
    `Stages.btcSamples`; beat_this's own float64 resample on the computer: the same samples at 22,050 Hz, float32's
    last bits else), then `:autochords`' `Stages` (`chords`, `beats`) over the memory-mapped pcm, no array holding the
    song. One model at a time (`Pipeline.Graphs`, `OrtGraphs`), BTC's first. Checkpoints (`:autochords`'
    `Checkpoints`, `stateDir/cache/autochords/<sha16>-c<contract>/`: `pcm.json`, `pcm.f32` (deleted once the beats
    are kept), `chords.json` (Harte labels, before common names), `beats.json`, `heard.json`), each written to a
    `.part`, forced to the disk and renamed, the folder then forced too (`Checkpoints.syncFolder` on a JVM, `Os.fsync`
    in `:ml`; quiet where refused); one that won't parse, or a pcm shorter than its meta, is made again;
    what a cut-off stage left anywhere under the folder is swept as a hearing starts. `MlChordModels` is
    `ChordModels` in the main process: `ready()` says its `device` reasons first (the app's `deviceProblem`, §8.1:
    Android 13, an ABI it carries, `LEAST_MEMORY` 5 GiB of `totalMem`, "6 GB" as phones are sold; none for the bench
    and the tests), then its `installed` judge (the app's: `ModelFiles.installed` of `stateDir/models/c1/`), or with
    none the three files (BTC's graph and weights, beat_this fp16) by models.json's sizes and SHA-256, hashed once a
    process (the bench's folder, device-test.sh's push); `runtime` is `OrtModels.RUNTIME`. `hear` asks `ready()`,
    then (`guarded`, `HearingGuardTest` on the JVM) refuses under the battery floor (`HeatRules.start` over its
    `gauge`, before any process), takes the one turn of the app's processes (`turn`, a POSIX record lock of
    `files/chords.lock`, held once a process: a second ask here refused before the file is opened, as any close of it
    would give the lock back, TurnHeldOnceAProcessTest; a job's hearing and the Chords bench's, which bind the same
    `:ml`, never at once; `BUSY` in words) and holds `caracole:chords`'s partial wake lock (its 10 minutes begun again
    each step and minute), both let go on every path and what it throws thrown as itself; waits for an earlier `:ml` to
    end (`awaitGone`: 10 s, then refused in words, `STILL_ENDING`), binds the service, sends paths over a
    `Messenger` (`MlProtocol`), polls its replies a second at a time calling `waiting`, cancels on its way out
    unanswered (the unbind ending `:ml` at its next chunk), and reads a dead process as `ChordsUnavailable`
    (`MlChordModels.DIED`). With `forgetHeard` (the app's) a song's checkpoints go once it is heard and its process
    gone; a hearing that fails keeps them for Try again, and `sweepOld` takes those a day old as the app starts; a
    bug in the process is an IllegalStateException "a bug in
    caracole: …", an OutOfMemoryError said as one, an IOException too (`MlProtocol.NO_ROOM` for a full disk, else
    `CANT_WRITE`). A cancel is asked in the decode's, the mixdown's and the resample's loops and at each reading of a
    heat waited out, as before each chunk. `HeatRules` (Heat.kt, the design's §3.4 table over a
    `Heat.Reading`, `HeatGauge` behind it, `HeatTest` on the JVM): 4 threads, 2 at moderate, headroom ≥ 0.85 or
    Battery Saver; severe waits before a stage (10 s polls, 5 minutes at most), the stage's step told again once it
    is over; critical stops at the next window batch or chunk; under 15 % and not charging refused. `Caracole.phone`
    refuses to start in the `:ml` process, by its name (`MODELS_PROCESS`, the app's `MlProcessTest` holding it to the
    manifest and `MlProtocol`). `PipelineCheckpointsTest` (JVM, the graphs faked) holds the checkpoints; `PipelineTest`
    (`device-test.sh --ml`) hears each committed clip and models.jsonl's `hearing` files (44.1 kHz stereo MP3, 48 kHz
    stereo AAC) through the process against `gates.end_to_end` (WCSR of the Harte labels, beats and downbeats F after
    the 5 s trim; the clips' frames the computer's argmax but at its margins, as many frames; each model's input the
    computer's length), kills `:ml` mid-hearing (`ChordsUnavailable`, this process still answering, the next hearing
    from `chords.json`), and checks every decode file's pcm length. `EndToEnd` is that gate as code (`Gates.of` a meta's
    `gates.end_to_end`, `Hearing` a `hearing` record, `score`, where the frames part, `overAll`: every file passing each
    gate, each score's least and its mean by length; `EndToEndTest` on the JVM). `ParityRunTest` (`device-test.sh --data
    DIR`: the folder's files pushed to `/data/local/tmp/caracole-data`, removed however the run ends; skipped with no
    `-e data`) runs it over songs outside the repository, the owner's, against autochords_reference's `--hearings`, each
    stage's time (`Pipeline.STAGES`: decode, mixdown, resample, chords, beats, told by `hear`'s `timed`,
    `MlProtocol.STAGES` and `STAGE_NANOS` in its DONE, `MlChordModels.lastStagesNanos`), `:ml`'s peak and its
    `RssAnon`/`RssFile` at the highest RSS (`PEAK_ANON_KB`, `PEAK_FILE_KB`, `lastPeakSplitKb`), the platform's encoder
    delay and padding and the decoder's trim; each song's copy and checkpoints removed in a `finally` and an `@After`,
    and the EXIT trap clears `:ml`'s test APK's data after a `--data` run.
- `:autochords` (plain JVM, stage B1): the front ends of the chords from audio, `frontend.Soxr`, `Cqt` and `Mel`;
  `Pcm`, a WAV's or an AIFF's PCM read as libsndfile reads it as float32 (`format`, then `read` a block at a time; a
  header cut short or absurd `Pcm.Unreadable`), `PcmTest` holding it to decode.jsonl's lossless files sample for
  sample; `Mp4`, `MpegHeader` and `Ogg`, what a container's boxes, first frame and last page say of its length as
  mutagen and FFmpeg read them (`ContainerLengthTest`, to the bit against decode.jsonl; an MP4's edit that runs past
  its media ends with the media, `keptFrames`, as FFmpeg's does: bounded by the sample table's total, else `mdhd`'s
  positive duration, never in a fragmented file (`mvex`) nor by a length of 0; an edit of no length is none; a
  fragmented file's `fragments`, its `moof`s' samples timed from the first `tfdt` as FFmpeg times them).
  `Cqt.logFeatures(y)` is btc.py's `cqt_features` (`[frames, 144]`, its 10 s chunks and tail rule), each chunk
  frontend.json's steps replayed: a resample by `Soxr` (librosa's length fix to `ceil(n · ratio)` and its √ratio
  scale on top, the samples kept float32), an octave's STFT in librosa 1.0's centred framing (`Stft.librosa`: only
  the slices its first and last frames read padded, numpy's reflection) times its sparse basis; `Mel.logMel(y)` is
  beat_this's `LogMelSpect` (`[1 + n / 441, 128]`, `Stft.torch`'s framing). `Fft`, radix 2 on doubles; the STFTs,
  sums and logs are float64, rounded to float32 once. `CqtTest` and `MelTest` hold them to frontend.jsonl by its
  gate; the area `autochords` (testFixtures' `AutochordsReplays`: soxr.jsonl and frontend.jsonl, the WAVs read as
  soundfile reads them) runs on the device too (`device-test.sh --area autochords`, :ml's libsoxr). `Soxr`, libsoxr 0.1.3
  over JNI (`resample(x, from, to)`, rates finite and over 0: caracole_soxr.c, python-soxr's `soxr.resample` of a
  contiguous 1-D float32 array at HQ, its `csoxr_split_ch` path), held by `SoxrTest` to vectors/autochords/soxr.jsonl
  within 1e-6, its lengths equal. libsoxr is vendored in autochords/native/soxr/ (LGPL-2.1+; nixpkgs' source, its
  `arm64-check.patch` and caracole's `aarch64.patch` applied: NEON on arm64, so the phone runs cr32s, the SIMD engine
  the vectors are made with on x86_64, where upstream's aarch64 build, python-soxr's there too, is scalar), built by the
  host's cmake and gcc (`hostSoxr`, its folder the tests' `java.library.path`) with the CMakeLists the NDK builds in
  `:ml`. `SoxrArm64Test` runs the NDK's static arm64 build of it (`arm64SoxrDriver`, soxr_driver.c) under
  qemu-aarch64 (the shell's `qemu-user`) over every record: NEON's cr32s the same bits as the vectors, the scalar cr32
  (`SOXR_USE_SIMD=0`) within 6e-7; skipped, saying why, without the NDK or qemu. No arm64 device is a test bed.
  Around the models, exactly as the computer (E8): `Labels` (btc.py's `vocabulary`, `commonName`, `spellForKey`,
  `framesToSegments`, `time`: `round(…, 3)` and the builtin sum ported, as `:autochords` depends on no `:core`; its
  tables labels.json's), `ChordSegment`, `Peaks.of` (beat_this's minimal postprocessor), `Chunks.split` and
  `aggregate` (1500 frames, border 6, `avoid_short_end`, `keep_first`) and `Scores` (`wcsr(ref, est, "majmin" |
  "tetrads")` over BTC's Harte labels, never common names, its sums numpy's pairwise ones, so mir_eval's to the bit;
  `beatF`, `f_measure` alone, and `trimBeats`; its tables scores.json's); `LabelsTest`, `PeaksTest`, `ChunksTest` and
  `ScoresTest` replay labels, peaks, chunks and scores.jsonl, which the area's replay holds on the device too.
  `ChordModels` (`ready()`, `hear(audio, onStep, waiting)`, `runtime`; viewer.autochords', named here by typealias),
  `AudioUnreadable`, `ChordsUnavailable`, `Heard` (the
  design's §4.4 `heard`: contract 1, the stated duration, `recognize`'s chords, beats, downbeats; `json`, `read` of
  that contract alone), `Labels.recognized` (`recognize`'s common names, a run joined), `Checkpoints` and `Stages`
  (`resample`, `chords`, `beats` over files, through `ChordsGraph` and `BeatsGraph`; their buffers fixed by the rates
  and the models: `Soxr.resample(file, …)`, libsoxr's stream, the one-shot's output sample for sample, SoxrTest and
  SoxrArm64Test; `Mel.logMel(n, sample, from, until)`, the whole signal's frames bit for bit, MelTest); `HeardTest`
  (recognized over models.jsonl's argmax gives its segments; checkpoints that won't parse), `StagesTest` (each
  model's length) and `StagesHeapTest` (15 minutes at 48 kHz heard in a 40 MB heap, where the old one-call resample
  runs out of memory).
- `:youtube` (Android library, stage Y0 of the phone-youtube design): yt-dlp under Chaquopy's Python, the engine and
  its process; an `implementation` of both builds since Y5.1, the release's Python, Chaquopy's assets and `libqjs.so`
  for arm64-v8a alone (`releaseYoutubeAbis`, `DropPythonAbis`). Every piece is `youtube/pins.json`'s (Chaquopy 17.2.0,
  its plugin from Maven Central in settings.gradle.kts; Python 3.13; the yt-dlp and yt-dlp-ejs wheels by URL and
  SHA-256; QuickJS-NG's source by its tag's commit and the NAR hash of its tree, never GitHub's generated archive),
  which android/flake.nix reads: the wheels fetched fixed-output into `CARACOLE_YTDLP_WHEELS`, QuickJS-NG's tree
  (`fetchFromGitHub`) into `CARACOLE_QUICKJS_SRC`, `python3.13` on PATH as Chaquopy's `buildPython`, a build without any
  of them failing, naming it (in `checkEngine`, which `:youtube`'s Chaquopy, CMake and test tasks run first, so another
  module builds without them); pip `--no-index --no-deps` from that folder alone. `caracole_ytdlp.py`: `version()`,
  `run(argv, out_path, err_path)` (`yt_dlp.main`, `sys.stdout` and `sys.stderr` line-buffered into the files, never fds
  1 and 2; one run a process; `SystemExit` its status, any other Exception its traceback in the err file and 1, never
  raised). `qjs`, QuickJS-NG's command (MIT), is youtube/native/CMakeLists.txt's: upstream's `qjs_exe` sources (`gen/`'s
  committed bytecode, no host `qjsc` step) by the NDK for both ABIs, libsoxr's reproducibility flags, 16 KB pages, a PIE
  executable named `libqjs.so`, run from the app's native library folder (`Qjs.path(context)`), which needs
  `useLegacyPackaging`, every variant's since Y5.1 (app/build.gradle.kts, and the module's test APK): every native
  library then compressed in the APK and extracted at install (the release 50.3 MB installed on arm64, Chaquopy's
  first-start copy of its assets, about 8.8 MB, on top: android/README.md's Release); yt-dlp is told of it
  alone (`--no-js-runtimes --js-runtimes quickjs:<path>`), runs it with `--script FILE` and `--help` (its version), each
  piped. `PinsTest` (JVM) holds the wheels to the pins, yt-dlp-ejs to the version yt-dlp's `METADATA` requires and
  `CARACOLE_QUICKJS_SRC` to the tag; `GlueTest` (JVM) runs the glue with the shell's python3.13 over the wheels;
  `youtube/trim.json`, cut by `TrimPython` (youtube/build.gradle.kts) as the last action of Chaquopy's asset tasks
  (so its build.json hashes what is cut, in both builds and the module's test APK; each archive rewritten in its
  own order, entries as they were, for reproducible APKs): yt-dlp's extractors but YouTube's and `extractor_modules`,
  the standard library's `stdlib` and `native` modules (Python's sqlite3 among them, yt-dlp's optional; never its
  SQLite library, which Chaquopy's AndroidPlatform loads by name as Python starts); the CJK codecs kept (the owner's
  word, 2026-12-18). `YtDlpTrimTest` (JVM) holds the archives to it and
  runs yt-dlp from them alone with the shell's python3.13 (`src/test/resources/trim_trace.py`: each phone template's
  YoutubeDL, YouTube's extractors for a watch address and a search, every module of `yt_dlp/extractor/youtube/`,
  yt-dlp-ejs's scripts, a clip downloaded through the glue), failing on a module the cut left out that an import asked
  for, but trim.json's `optional`;
  `YtDlpVersionTest` (its own test APK, `YoutubeTestRunner`: `caracole.network=loopback`; `device-test.sh --youtube`)
  Python started, `version()` the pins', yt-dlp's `--version` alone, an exception out of `main` its traceback and 1, and
  none of the standard library's modules the design leaves out (Chaquopy packages none of them; a few of trim.json's
  too). `QjsTest` (the same
  APK): qjs executable there, its `--version` the tag, a script run, and yt-dlp's `-v` (no URL: its header, exit 2)
  naming `quickjs-ng-<version>` among its runtimes. release-check.sh: the release holds Python for arm64-v8a alone
  (`libpython*`, `libchaquopy_java.so`, `lib*_python.so` and `lib*_chaquopy.so`, classes under `com/chaquo/`,
  `assets/chaquopy/`; none of them, and no Chaquopy asset, for x86_64), `:youtube`'s classes, `YtDlpService`,
  `GateService` and the `:youtube` process in its manifest, `lib/arm64-v8a/libqjs.so` alone, none of the YouTube bench,
  `extractNativeLibs="true"` with every native library compressed, and as many notices under
  `assets/licenses/youtube/` as copyLicences wrote (NoticesTest's `NOTICES`, the APKs held to them by `apkScan`); the
  debug APK the control of each.
  `android/scripts/bump-ytdlp.sh [--older] [VERSION]`, the owner's alone (the design's §7): PyPI's JSON of yt-dlp
  (VERSION's, leading zeros dropped as PyPI's, else the latest) and of the yt-dlp-ejs its wheel's `Requires-Dist`
  names, each wheel's URL `https://files.pythonhosted.org/…/<its file name>` alone (the loopback fake's own host for
  the tests), `nix-prefetch-url`ed and held to PyPI's SHA-256 and its `METADATA`, then pins.json's `ytdlp` and `ejs`
  rewritten (synced, renamed) and the steps left printed; a version not on PyPI, yanked or older than the pin (but
  with `--older`), a wheel elsewhere or of other bytes, or an answer of another shape refused, "pins.json is as it
  was"; tests/test_bump_ytdlp.py runs it against a fake PyPI on loopback (`CARACOLE_PYPI`) and a stand-in
  `nix-prefetch-url`.
  - The process (the design's §3.2): `YtDlpService` in `:youtube` takes one request a process (`TAKEN`, process-wide;
    a second refused and the process ended), each answer carrying its run's id: `argv`, and `network`, exactly
    `LOOPBACK` or `NETWORK` (`HostGate.Mode`'s names, the main process's `caracole.network` sent by the client: the
    `:youtube` process has no test runner and reads no property; anything else refused). It runs nothing once its
    client let go (still bound? before Python, the check and the run), makes the environment `Env`'s alone (the glue's
    `environ`: `HOME` `filesDir/youtube-home`, `TMPDIR` `cacheDir/youtube-tmp` swept before and after, `XDG_*` there,
    `LANG`, `PATH`; no proxy variable), and runs the argv only through the glue's `refusal`, an allowlist: read by
    yt-dlp's own option parser (an alias as what it expands to), it must be one of youtube.json's `phone_argv`
    templates as that parser reads them (`GlueRules`: the templates, their placeholders and targets through
    `YouTubeData`, the searches' two counts, a sheet's `search_results` and a suggestion's `search.results`
    (`search_counts`), the gate's `PROXY_PATTERN` and `LOOPBACK_NAMES` from `HostGate`, and the run's own two folders,
    `RunFolders`, which the request names and the service checks: in the app's storage, no link from there down): each
    option a template sets with its value or a value its placeholder's check passes, every other at the parser's
    default; under LOOPBACK the tests' forms too (`_TEST_FORMS`: `--version`, `--no-check-certificates`, `-v`,
    KillTest's one `--exec`). It kills its process once unbound. `YtDlpClient(context, mode).run(argv, timeoutS, onLine,
    waiting, folders): Ran` (`killed`, `timedOut`) binds it `BIND_AUTO_CREATE | BIND_IMPORTANT`, one run at a time in
    the process and across the app's processes (a `FileChannel` lock on `filesDir/youtube-run.lock` held for the whole
    run; one it can't take, `YtDlpNotStarted` "another run is going", nothing killed or started), each run its own stop
    (`cancel()`, `close()`, a run still waiting its turn included), follows its stderr from `cacheDir/youtube-run/`,
    redacts every gate-shaped address (`PROXY_PATTERN`, whatever option spelled it) from every line, the tail and the
    stdout (`Redact`), kills its pid on a stop (waiting for STARTED, else finding `:youtube` by its name; Android then
    kills the process's cgroup, qjs with it: KillTest; never a process-group kill, the uid's processes sharing
    zygote's), and waits until it is gone before the next; `YtDlpStopped` for a process gone unasked, `YtDlpNotStarted`
    for none started, `Refused` in the glue's words. `GateService`, in the main process, gives another process of the
    app a `HostGate` (`Mode.of(caracole.network)` there, or a test's `modeOf` seam: a test never clears that property;
    rule YOUTUBE), its `proxyArg` and its log over a Messenger (`GateService.Client`, each ask matched to its answer);
    nothing it is asked throws on its thread; a client's gates close with its close or its process's death, each gate's
    death recipient unlinked as it closes. No argv, so no secret, is logged on either side. `YtDlpServiceTest`,
    `KillTest`, `GateServiceTest` and `AcrossProcessesTest` (`device-test.sh --youtube`), `GlueRefusalTest` (JVM): the
    downloads through the gate, every refusal, the secret in no logcat line, a stop of every kind that leaves no process
    of the uid but the main one. The debug build's YouTube bench (android/README.md, "The YouTube bench"):
    `YouTubeBenchActivity` in `:ytbench` (app/src/debug, never Python there), Settings' row by class name, one session a
    process, started by a tap alone on the network (an intent's `go` under loopback only, never from Recents); its
    session `BenchRun` drives `YtDlpClient` itself, not core's runner (stamped lines, process timings, PSS, an observing
    gate, loopback targets), and holds the terms on the runner's records through the main process's `YouTubeBenchLedger`
    (`DbLedger`): each run RESERVED before its gate opens (one write: provider on, no cooldown, under its budget, 100, in
    24 h by kv `ytbench:runs` and `events` unless `DbLedger.DAY_CAP_LIFTED`, the owner's word of 2026-11-27
    (Politeness), its stamp kept; given back only for a run that never started), its `events` row written in a
    `finally`, Pace.pauseAfterLastRequest for the first pause, a block's strike and the session's stop, the gate's
    `stopped` bucket an error; the kill check on a gate that reaches 127.0.0.1 alone (GateService `OPEN_LOOPBACK`:
    LOOPBACK narrowed to HostGate's `KILL_CHECK_HOSTS`, never 10.0.2.2) on every phone, none of the day's runs spent; a
    line read less its quotes (`BenchRun.unquoted`), a search no video fits said with the artist and title it looked for
    (`noFitWords`), no second search; its report `BenchReport.of`/`summary` (BenchReportTest, YouTubeBenchTest: its
    `budget`'s `lifted` the switch's, a report without it held to the cap it kept, its `of`; its `uid_counts` "loopback
    too", TrafficStats' uid bytes counting yt-dlp's loopback legs to the gate twice and the gate's network leg once,
    about 3.1 x the gate's bytes), Gate Y0's verdict of the owner's reports `python -m tests.helpers.ytbench_gate`
    (test_ytbench_gate.py: the controller's ruling of 2026-11-27, three songs on mobile data with Start and a warm
    download, no observed session or second day needed, a session lost to the network counted for nothing and a song the
    network failed listed for nothing, a block or a failing song holding the gate until a later day's clean session on
    mobile data clears it (§3.8's trigger on Wi-Fi on two days uncleared), the warm download one on mobile data, the
    uid's bytes explained by the gate's three legs over the idle sessions alone, a session not idle set aside from them
    and named; its one shape tests/fixtures/ytbench/sample.json, which BenchReportTest holds to `BenchReport.of`); an
    observing gate only for an ask naming `:ytbench` and never under loopback (GateService `OPEN_OBSERVING`; HostGate's
    OBSERVE reaches no address that isn't public), `-v` under the network only by the request's `verbose` leave.
  - The engine (Y1.5): `PhoneDeps.youtube: YouTubeEngine?` (core.youtube: `ready()`, `process()`, `gate()`, `qjs`,
    `cacheDir`), `:youtube`'s `YtDlpEngine` in both builds (`PhoneYouTube`, src/main), null on a phone whose primary
    ABI the APK carries no Python for (`BuildConfig.YOUTUBE_ABIS`: the release's arm64-v8a alone); a device test's process in its place while
    `Caracole.youtubeForTests` is set (the engine's gate, readiness and folder kept: YouTubeEndToEndTest's yt-dlp of
    the committed clip, `device-test.sh --models --sites chords YouTubeEndToEndTest`: Ready, "chords over the lyrics",
    requests LRCLIB's and its own, the audio gone after). Settings' YouTube audio row (server's `YouTubeRow`, the
    design's §7, `BuildConfig.YTDLP_VERSION` pins.json's): no row without an engine (an x86_64 phone of the release),
    whatever `youtubeProblem` says; else "Off (the computer's settings)", "Needs the chord models", "Cooling down
    until …", "Out of date: …" (kv `youtube-outdated` of this version), or "On · N of 100 YouTube visits in the
    last 24 hours", no "yt-dlp" or version in a reader's row (core.youtube's `DayBudget.runs`, the phone's day's one count: a rolling 24 hours of `events` of `youtube`
    that ran, ok, error or blocked, never budget; no limit said); a read that fails said in the row and logged;
    YouTubeRowTest on the JVM.
    `process()` is a `ProcessYtDlp`, core's `YtDlpProcess` over `YtDlpClient`, a client of its own a run, closed with
    it: the argv the runner built, its folders read off the templates; `Ran` its exit, stdout and stderr (its first 64
    KiB, then the client's tail); `NotStarted` for nothing sent (no bind, a refusal, another process's run, a stop
    before its turn); cut off, thrown as it is (`YtDlpStopped`, a `close` or `cancel` a CancellationException, an
    interrupt an InterruptedException, the process killed first), for the runner to count and log. `gate()` a
    `GateService.gate()`, opened in the main process in the app's one mode (`GateService.gatesMode`), closed by the
    runner after each run. One run at a time with the bench's (the client's turn and file lock: a run while `:ytbench`
    runs one is `NotStarted`, "another run is going"). The client refuses (`Refused`, `NOT_OUR_GATE`) a gate-shaped
    `--proxy` that is no open gate of the app's (`HostGate.isOpen` here, `GateService` `IS_OPEN` from another process)
    before it binds, and stops a run whose thread is interrupted as `cancel` does. `YtDlpEngineTest` (`device-test.sh
    --youtube`): the real runner's download of the host's clip, its argv the template filled, the gate's log 10.0.2.2
    alone, one `events` row; a redirect to a host the gate refuses, `GateRefused` in the data's words, no strike; the
    turn held, nothing started; an interrupt and a close mid-download, cut off and counted; after each no process,
    thread, open gate or run file left, and the secret nowhere.
- Milestones 1–6 are built (docs/android_port.md's status, "Built: milestones 4 to 6"), each route a module of its
  own:
  - a sheet from a pasted video, its panel and a search's videos are `YouTubeRoutes`';
  - no declaration is left a lane's stub (`TODO("lane <id>")`); a later round that adds one names its lane so, in a
    file that lane owns;
  - the lookup reaches `PhoneRender` and `SongbookPagesImpl` through their `seam`, the real ones in `Phone`;
    `SongPages.NONE` and `SongbookPages.NONE`, a caracole that makes no page, are what the corpus's lookup replays
    run with, as get.py's words for one (`NO_PDFS`) are recorded.
- Building a `Phone` queues nothing: `Phone.start`, which the app calls once it has wired the queue's `onBusy`, queues
  the render job when the phone owes pages, and a take that owes some queues it after the sync, never inside it; then
  it starts the database's warm-up (`Database.warmUp`, in the background; no longer as the `Phone` is built).
- The app's start (`Caracole.phone`): MainActivity begins it at `onCreate`'s first line on a thread of its own
  (`EarlyStart`: `OpeningSteps.updating`, then the phone; the opening screen told each step as it comes), and sets
  the launch's cookie beside it for `Caracole.COOKIE_ORIGIN` (`http://127.0.0.1/`: a cookie is the host's, whatever
  port the server takes). Started so (`later`), the phone calls `Phone.startLater` before its server starts, and what
  can wait runs once the first page has finished loading (`Caracole.afterDraw`, from `onPageFinished`), or 10 s after
  the start whatever came (`AFTER_DRAW_MOST_MS`), once a phone (`Caracole.afterStart`): `Phone.start`, YouTube's daily
  and the catalogues' weekly WorkManager schedules, the models' checkpoint sweep, each failure logged. Any other first
  caller (a worker, a share, Settings, a device test) runs it at once, as before.
- The opening screen's upgrade check (`OpeningSteps.updating`) reads the database's own header first and walks the WAL
  only when the header is below the schema: a user_version only goes up.
- `core.catalogues` (core/catalogues/) is the one place that knows GitHub's API: `Names` reads a catalogue file's name
  (catalogues.py's, held by vectors/catalogues/), `CatalogueSource` lists the release, `choose` picks the newest `uploaded`
  file of this app's schema, `download` streams it through `GZIPInputStream` into `stateDir/cache/catalogues/`, checks
  GitHub's SHA-256 and a cap of 20 times its size or 64 MiB, the larger, and says why it can't (a newer or older schema only, no release,
  the hour's share spent, no room). server/lookups' `CataloguesRunner` merges it (`IndexTransfer.merge`), kv
  `catalogues:imported`, saying each step (`MergeProgress.words` through `Paced`). Its download runs beside the queue's
  worker (`JobSpec.beside`, below), how far it has got as numbers too (`JobContext.progress`); its import takes the
  worker's turn (`JobContext.alone`: "Downloaded · importing next" while it waits, a Stop still taken), the lookups
  queued meanwhile let go first (`yieldToQueued`), never inside the merge's write; a metered network's stop waits for the go-ahead alone
  (`PhoneKinds` CATALOGUES' `otherwise`, its `formerly` words still a wait); the file a killed import left swept as
  the phone starts (`CataloguesRunner.sweep`). It keeps the file it chose from the listing in kv `catalogues:listed`
  (`{"name", "bytes"}`), so Settings says "Download · 52 MB" before the next tap with no request of its own
  (`SiteCatalogues.sizeBefore`: the weekly look's note, then the newer of `catalogues:asking` and that, each of the app's
  schema alone, never the file imported already). A Stop (Settings' Stop, `CataloguesFlow.stop`, `JobQueue.stop`) is allowed while it downloads alone
  (`JobContext.stoppable`, off before the merge's one write): its progress throws, Download deletes the file, the
  folder is emptied, and the job ends done in `PhoneKinds.STOPPED`'s words ("Stopped: nothing was installed", a
  pause: no alert, no metered question after it). The app's Settings row, the library's Getting started card and the
  card that offers a newer file ask natively, `CataloguesFlow` (`SiteCatalogues`; both cards' `/app/catalogues`), which
  hands the library page each job it queues (`PageJob`, `caracoleLibrary.track`), so the page says how far it has got
  and its end, and marks Getting started's step done (after.js); no first-start offer. Settings opened over the library
  meanwhile follows the same job, so a question answered there is closed on the library too (`closeAnswered`). The card's data is `server.start`, `StartCard`, written on
  every page from a site's catalogue on the phone and a sync with a computer (kv `sync:peer:`).
- The weekly look for newer ones (docs/superpowers/specs/2026-12-04-catalogues-check.md, the root AGENTS.md's
  Invariant): server/lookups' `CataloguesCheck.look`, run by the app's `CataloguesWorker` (WorkManager, daily, an
  unmetered network and the battery not low, unique work `catalogues-check`, cancelled while the switch is off). It
  asks nothing with kv `phone:catalogues-check` "false", no `catalogues:imported`, kv `catalogues:looked` within 7 days
  (one ahead of the clock passed over), `catalogues:not-before` to come (holdBack's rule), a metered network or a
  catalogues job waiting or running; else it writes `catalogues:looked`, asks the release's listing alone (one request,
  never an asset) and notes this schema's newest file in kv `catalogues:newer` (`{"name", "bytes"}`) when its stamp is
  later than `SiteCatalogues.fresh` (the app's `fresh` lambda), forgetting it otherwise; an error is silent (no note,
  no alert, the note it had kept), a `Limited` kept in `catalogues:not-before`. A download that ends done and the
  switch turned off forget the note; one of another schema than the app's now, or no later than what a sync merged
  since, is read as none (`CataloguesCheck.newer`). Settings says it under the date ("Newer ones are out (1 Dec · 52 MB)",
  `catalogues_newer`, `CataloguesCheck.Newer.words`) with the switch "Look for newer ones weekly" under the row; the
  library page offers it in its card over the search box (`server.catalogues`, `{"said": "1 Dec · 52 MB"}`, after.js)
  until it is downloaded or Not now puts it away (`Phone.keepPages`, kv `catalogues:newer-said`). `phone:catalogues-check` is in OwnRecords' KEYS, the rest under `catalogues:`. CataloguesCheckTest on
  the JVM, SettingsCardsTest on the device.
- `core.models` (core/models/), the chord models on core.catalogues' code (`download(gzip = false)`, exact sizes;
  `CatalogueSource.Api`'s `tag`): `ModelFiles.carried()`, models.json's `Pins` or null (on the classpath of the
  debug build's `:ml` alone, as BTC's graph: `:core` ships neither; its tests read both), the one probe of a build
  without them; `read()` (and every default of the pins) requires them, `ModelsNotCarried` else; `installed(dir)` (a stat of each file
  against the `manifest.json` written last: no hash), `verify(dir)` (every byte hashed), `sweep`;
  `ModelsSource.fetch(http, into, onProgress)`: `into` the `Pins.folder`, `stateDir/models/c<contract>/`, written beside it
  (`.c1-<16 hex>.part`, each file fsynced, the graph copied from the app) and renamed into place, the old one put
  aside (`.old`) and deleted (a lone `.old` a kill left is put back first); one fetch at a time, the caller's
  guarantee; every refusal a `ModelsError` (or `Limited`) leaving it as it was, the files it had downloaded and
  checked kept beside it (`.c1.kept`, hashed again by the next fetch); a Content-Length other than the pin's refused
  before its body; no room for twice the download and `MARGIN`, nothing asked. ModelsSourceTest over FakeGitHub; ModelFilesTest the authors' real file
  (`CARACOLE_BTC_WEIGHTS`, android/flake.nix's), skipped without it.
- server/lookups' `ModelsRunner`, `caracole models [--metered-ok]` (`Phone.models`, `commands["models"]`): the
  download as a job of PhoneKinds' `MODELS` kind (`spec()`, key `models:`, the go-ahead's `models:go`, `join` false:
  a request while one waits or runs answered by that one; the queue's one worker and nothing else calling `fetch`
  are its "one fetch at a time"), modelled on `CataloguesRunner`: its one stage says "Asking GitHub for the chord
  models…", "Downloading the chord models · 21 of 55 MB" (its done and total the stage's progress too) and "Checking
  the chord models…" through `Paced`, then "Chord models ready · 55 MB"; a folder installed whole asks nothing; a Stop
  (Settings' Stop, `JobQueue.stop`) is allowed during `fetch` alone until its last bytes are in (`JobContext.stoppable` turned off under the queue's lock, then `stopAsked` read again: a Stop is obeyed or refused, never accepted and ignored; one accepted by a fetch with nothing left to download puts the placed files back beside the folder, `.c*.kept`), its progress throwing: the `.part` folder
  deleted, the whole files kept in `.c*.kept` as a failed fetch keeps them, nothing placed, the job done in
  `PhoneKinds.STOPPED` (a pause), and the row "Not downloaded · 55 MB" with Download again; the
  lookups queued meanwhile let go first before and after `fetch`, never between its requests; a metered network's
  stop the catalogues' own (`otherwise`, a wait), a `Limited` a wait too in its own words (the kind's `pauses`), kept
  in kv `models:not-before`; any other refusal "Not downloaded: WHY". `PhoneDeps.models` (a `ModelsSource`, this
  build's `ModelFiles.carried()` pins) is null in a build that carries none (the release's): the job is offered
  all the same and fails "Not downloaded: This build carries no chord models.", `ready()` and `remove()` say so, with
  no request. `ready()` (null, or why not) is the one answer to whether they are here: the files judge
  (`ModelFiles.installed`), never kv `models:installed`, which is a note; `folder()` where they are. `remove()`
  deletes `stateDir/models/` whole (every contract's folder, `.c*.kept`, `.part`, `.old`), no link followed, then kv
  `models:installed`, refused while a job of `USES` (the download; the chords job joins it) waits or runs; `sweep()`
  as the phone starts (ModelFiles.sweep, only beside a folder that is there: a lone `.old` is the next fetch's to put
  back). `bytes()` every file's size, `toDownload()` what a download would ask for now (ModelsSource.toDownload: the
  app's graph and a file found whole beside the folder in `.c*.kept` never counted), the metered stop's size and
  Settings' questions'. ModelsRunnerTest over FakeGitHub, ModelsTest on the device.
- Settings and Backups are drawn as the song card is (card.css), with two views (Boxes.kt): `Box`, a box with a hairline
  between its rows, and `BoxRow`, its row (box_row.xml: `android:icon`, `android:title`, `android:summary`). What a
  layout puts inside a row goes under its name when it is a text and at its end otherwise; a switch is pressed with its
  whole row. Their colours are base.css's, copied by hand into values/colors.xml and values-night/; their glyphs
  (`glyph_*.xml`) rows.js's GLYPHS where it has one.
- The app's Settings › Chords from audio (`ChordModelsRow`, SettingsActivity's row): its line from `bytes()`,
  `ready()`, `Phone.chordsProblem()` (ChordModels.phoneProblem, MlChordModels' device check: what keeps the phone
  from chords whatever the models' files) and the newest models job ("Not downloaded · 55 MB", "Downloading · 21 of 55 MB", "Ready · 55 MB on the phone", "Not
  downloaded: why", "Waiting for your go-ahead (a metered network)", the job's own metered line, there being no
  `models:asking` record); Download asks §6's question with `toDownload()`, then a metered network's ("You're on a
  metered network. Download 55 MB anyway?", `Caracole.metered` now), then queues `spec(meteredOk)`; Remove,
  unfolded by the row's chevron once the models are there, asks, then `remove()`, its refusal said in the row; the debug
  Chords bench the row after it. ChordModelsRowTest on
  the JVM; SettingsChordsTest on the device, `phone.models` asking a GitHub on loopback (`Caracole.modelsForTests`,
  CaracoleTestRunner's `MODELS_PORT` 8746), the real files device-test.sh pushed (`--models`).
- The phone's own job kinds, which Python never queues (render, inbox, backup, restore, catalogues, models), are one table with their
  words, `server/jobs/PhoneKinds.kt`, the phone's alone.
- `app/src/androidTest/` runs on a device or an emulator alone (the device step, below), under `CaracoleTestRunner`:
  `BundledSqliteTest`, `CorpusOnDeviceTest` (one test per corpus area, `core.testing.Replays`,
  `server.testing.ServerReplays` and `viewer.testing.ViewerReplays`; `-e area NAME[,NAME…]` picks some), `NoSitesTest`,
  `LocalServerTest`, `SyncSheetTest`, `ExportImportTest` and `PhoneEndToEndTest`, and
  milestones 4–6's: `LookupOfflineTest`, `NoNetworkTest`, `RealTransportOnDeviceTest`,
  `LookupOnDeviceTest` and `PagesOnDeviceTest` (with `--sites`), `PagesServedTest`, `SongbooksOnDeviceTest`,
  `VersionsPageTest`, `GuitarPageTest`, `PrintTest`, `ShareTest`, `ShareLinkTest`, `BackupsTest` and `AlertsTest`;
  and `ModelsTest` (the chord models' job against a GitHub on loopback, with pins of its own).

### core.http, core.health, core.config

- `core.http` is http.py on the phone, held to Python by `vectors/http/` (tests/test_conformance_http.py), with what
  it reads as data in `data/caracole/http/` (`robots.json`, `ROBOTS_DISALLOW`; `http.json`, http.py's other
  constants; `idna.json`, the idna package's tables and each code point's bidi class):
  - `Urls`: httpx 0.28's URL (`HttpxUrl`: its normalizing and percent-encoding, `withParams` in place of the query, a
    host not ASCII through `Idna`, the idna package's encode and decode), `resolve` its next request's URL (urljoin as
    3.14 has it); a string httpx refuses an `UrlError` named as Python's exception;
  - `Robots.disallows`; `HttpRules` (`stale`, `retryAfter` with email.utils's dates, `isChallenge`, `readOnceMore`);
  - `PoliteClient` and `CachedAnswers`: the cache as http.py lays it out (`HttpCache` under `cacheRoot`, http.py's
    `cache_root`), httpx's request headers (a URL's user and password its basic auth, carried on a redirect as httpx
    carries it), the budget, the pause for given draws, redirects, blocks, LRCLIB's 503, the breaker, each case of
    tests/test_http.py a session of `client.jsonl`; `Response.json()` reads the bytes as `json.loads` does
    (`PyJson.loads(ByteArray)`: a byte that isn't the text's encoding an error, never `text`'s U+FFFD);
  - `RealTransport`: HttpURLConnection, no redirect followed, httpx's header set, a URL httpx won't send refused with
    its UnsupportedProtocol before any socket (ws and wss asked as http and https), gzip and deflate decoded as
    httpx's decoders decode them (zlib's gzip mode: `rules.jsonl`'s `decode`), errors named as httpx's, every host but
    loopback and 10.0.2.2 refused under `caracole.network=loopback` (the host as urlsplit, OkHttp and java.net.URL
    each read it); `RoutedTransport`, a test's sites through the fake sites server (`GET {base}/fetch?url=…`).
  - What the platform does otherwise than httpx, each the owner's to decide (RealTransportChecks pins the second):
    - a connection that fails as the answer is read: the JDK's HttpURLConnection sends the GET once more by itself,
      and Android's OkHttp may on another route, so a site can see two requests for one PoliteClient counted, paced
      and budgeted;
    - Android's OkHttp writes a path's `|` and `^` percent-encoded and its `\` as `/` (httpx sends all three as they
      are; the query is left alone);
    - Android's OkHttp ungzips a body of `Content-Encoding: gzip` itself, a body it can't read failing in its own
      words (DecodingError still);
    - http.py's httpx client keeps the cookies a site sets for the client's life (a run's, a lookup's) and sends them
      back; the phone keeps none.
- core.testing's `Scenarios.replay` replays a scenario record (§3 of the M4-6 plan: the fixture, the cache, the
  answers; the result or what it raised, the requests, the rows, kv, files, events and pauses compared), and
  `RealTransportChecks` the transport against a ServerSocket on loopback (RealTransportTest on the JVM,
  RealTransportOnDeviceTest on the device).
- core.health, health.py's: `Health` (kv `provider:<name>`, read as `get_state` reads it, `PyJson.loads`, strikes
  Python's int of any size by `PyInt`'s rule, a `last_error` that isn't text written back as it was, and written as
  `kv_set_json` writes it; 24 h × 2^(k−1) + 2 h after the k-th block in a row, a running cooldown kept, its strikes
  too; Python's exceptions as the KDoc maps them, which `HealthReplay` checks by class), `EventLog` (each request's
  `events` row, nothing else) and `Strptime` (`strptime("%Y-%m-%dT%H:%M:%SZ")`, CPython 3.14's `_strptime` regex by
  hand; the text written `Stamps.stamp`'s).
- core.lookup's `Pace`, _common.py's lookup pace (`lookup_requests_used`, `lookup_policy`, `requests_today`,
  `within_the_day`, `_last_request`, its kv read as `float()` reads a text, `PyFloat`, and
  `_pause_after_last_request`), and `Clients`, `make_client(..., interactive=True)` over `PoliteClient`: the pause
  after this side's last request drawn before the client's own, kv `http:last_request:<provider>` after each request
  sent, as `f"{time.time():.3f}"` writes it (`PyFormat.fixed`). No lock, ticket or handoff on the phone.
- core.config: `PhoneConfig.read`, kv `phone:settings` over config.json's defaults, each value as config.py would
  hold it or the default (`_delay`, `_count`, the `[match]` and `[rank]` ranges), a provider the phone doesn't know
  passed over, `per_day` the stricter of the two, never lifted (`take` is crossing-phone's).
- Every count, cooldown and record is this side's own. tests/test_conformance_health.py writes vectors/health/ and
  vectors/pace/ (`HealthReplay`, `PaceReplay`).

### core.html

- The tokenizer (html-tokenizer), `core.html.internal.token`: `Preprocess` (UTF-8 with replacement, CRLF and CR to LF)
  and `Tokenizer`, the WHATWG tokenizer as lexbor 3.1.0 tokenizes for selectolax (its processing instructions, a null
  value for an attribute written with none, an empty doctype identifier a missing one in `CompatMode.of`), driven by
  the tree builder (`switchTo`, `contentFor`, `foreignContent`, asked only once the text before a `<!` came out of
  `next()`); docs/superpowers/specs/2026-11-03-html-parsing.md.
- Held by vectors/html/tokens*.jsonl (tests/test_conformance_html.py: what selectolax's tree shows lexbor's tokenizer
  decided of every fixture page, every page the fake sites build, an edge set and seeded tag soup; never a
  `<template>`'s contents, which selectolax's tree doesn't reach), which `HtmlReplay` reads through `TokensTree`, a
  small tree builder of its own (the active formatting elements reconstructed, the tokenizer's names compared as it
  gives them).
- The tree, nodes and selectors (html-tree), `core.html.internal.tree` and `.select`:
  - `TreeBuilder`, lexbor 3.1.0's tree builder ported insertion mode by insertion mode, with its tables of each tag's
    categories (`Tags`), and lexbor's own readings: `<select>` a scope with no "in select" mode, a token "in table"
    hands to "in body" never processed again, the implied end tags by name in any namespace, `sup` no breakout tag,
    text after a frameset's `</html>` read whole;
  - `Dom.kt`, lexbor's linked nodes, a template's contents a fragment no walk reaches;
  - `Selectors`, lexbor's matching of caracole's selectors: an element once for each selector of a list it matches,
    a node's search finding itself and its combinators reading the whole tree, the HTML attributes whose values match
    without case;
  - `HtmlDoc` and `HtmlNode` as selectolax's tree and nodes (`text`, `children`, `attributes`, `replaceWith`,
    `insertAfter`; a processing instruction's tag `-pi`, selectolax's None, and `iter()` `children(includeText =
    false)`: the spec's "For the site parsers");
  - `TreeBuilder`, `Tags` and `Selectors` ported from lexbor's C, with its copyright, under the vendored
    `core/html/internal/LICENSE-lexbor` (the Apache License 2.0 and lexbor's NOTICE).
- Held by vectors/html/tree*.jsonl and mutations.jsonl (tests/test_conformance_html.py's tree half: every page's
  shape, texts, the parsers' selectors and harptabs.py's `<pre>` read; the tree's edge set; selectors alone; 400 seeded
  tag-soup edits of the fixtures, by digest), which `HtmlTreeReplay` reads, the token vectors through core.html's tree
  too; the spec's one divergence, an input's duplicate `type` in a table, pinned in `TreeTest`.

### Lookups on the phone

- core.lookup's `Lookup` is get.py's `_Lookup` (`internal/LookupRun.kt`), held to it by vectors/lookup/words, asking
  and after_the_sheet (tests/test_conformance_lookup.py, `LookupReplay`):
  - its stages in get.py's order and labels (`LookupWords.STAGES`), each reported as it starts and ends;
  - the song found, or added (`LibraryStore.add`, the phone's wanted.txt line), the pages picked recorded through
    `OverrideWriters`; a refusal (ignored, a tab of a kind caracole doesn't use, a pick that can't be recorded) the song
    stage failed and the rest skipped;
  - the sheet's order (a LaCuerda pick first, an iReal Pro chart picked, Ultimate Guitar's first pass, LaCuerda when no
    sheet is kept, asked once a lookup, then iReal Pro's forum for a song its index has a candidate for), its running
    detail `SHEET_FROM`; the lyrics put together as `_then` does; what follows the sheet within
    `SHEETS_SHARE`; `_owed`; the sheet readable as `_check_readable` says it; the closing `record_ok` and kv
    `lookup:songs`.
- Each site's stage is its lane's file of core/lookup/sites/, called with a `StageContext` whose `asking` is the
  envelope or `InteractiveAsk.afterTheSheet`. A stage words its site's answer as get.py's work does and every other
  `Asked` through `LookupWords.end`; `LookupWords.NOTHING_TO_ASK` is get.py's None: in the lyrics, Megalobiz's or
  AZLyrics' nothing to ask (`_then` says what the sites before said), anywhere else `done` with no words. Nothing
  asked is no miss, as on the computer: AZLyrics with no address (`AzLyrics.unaddressed`, `LookupWords.AZ_NO_ADDRESS`),
  a LaCuerda pick its index row lists with no chords (`ToTry.listsNoChords`, `PICK_LISTS_NO_CHORDS`) mark nothing;
  harptabs.com's candidates all closed by robots.txt keep the miss, said as `HarpTabsStage.CLOSED`. A
  `SharedFolder` fails the stage in get.py's words; anything else is a bug, said in its stage and `LookupResult.bug`.
- `InteractiveAsk` is get.py's `_ask`: `_usable`'s words, a block recorded, an error counted, a spent budget worded
  the lookup's, the hour's or kept for sheets; one client a provider a lookup (`Clients.interactive`, at the lookup's
  run). A block alerts once (`Alerts.blocked`): on the phone a lookup
  alerts, where the computer's sends none, since the phone has no nightly run to tell.
- What a caracole with no ChordPro, no wanted.txt and no index.html says is get.py's too, recorded in the corpus and
  used by nothing on the computer: `ADDED` (the song stage), `NO_PDFS` (the pdf stage, skipped while `SongPages` is
  `NONE`), `PAGES_MADE` (once the phone makes the song's pages), `LIBRARY_PAGE` (the pages stage). The songbooks stage
  says "not on the phone yet" while `SongbookPages` is `NONE`.
- A lookup that starts from a search row's Fetch, an origin of rows a record (vectors/search-fetch/lookups.jsonl):
  `SearchFetchReplay` (area `search-fetch`) replays each as get.jsonl's, `SearchFetchRowsTest` (:server) holds the
  phone's `/api/search` to the rows the record's line came from; iReal Pro's two among them (`COMPUTER_ONLY` empty:
  a lookup a record holds that the phone can't make goes there, with why).
- `Lookup.run` blocks: a runner calls it inside one `Database.writeBlocking` on the queue's worker, in autocommit, so
  each event, block and kv record commits as it happens; a write inside it throws; a queue that stops stops it at its
  next stage.
- server/lookups' runners: `GetRunner` (`caracole get`, its options checked as commands/get.py checks them,
  `LookupLines` and `LookupWords.totals` its output; a refusal or a bug exits 1), `VersionsRunner` (`--keep` and
  `--keep-more` to `VersionsCommands`; `--choose` as get `--tab` at the version's address; `--clear` as `removePin`,
  then get), `LaCuerdaRunner` (`--artist`, `--search` to `LaCuerdaCommands`) and `HarpTabsRunner` (`--artist`).
  - A refused lookup's step ends with `error: Nothing fetched: ….` and a bug's with `error: a bug in caracole: …`
    (the queue writes an `error:` line for every step that fails), where the computer's says the first plainly and
    logs the second; the stage the library page's line reads says the same on both.
- A lookup command (core/lookup/sites/'s `VersionsCommands`, `LaCuerdaCommands`, `HarpTabsCommands`, `UgLinkCommands`)
  runs in `LookupJobs.context`, a `CommandContext` (the whole contract: LookupWords' section on a lookup command):
  - it says its Python's `--progress` events as `LookupWords.progressLine`s (`stageLine`, `songLine`; the queue's
    `JobCommands.progressLine` to the byte, a test checks), its job's events when it reports them
    (`JobCommands.reports`, as web/jobs.py's emit reads them), and its other lines; its last line is the one it
    returns;
  - it asks through `c.asking`, which records a block (and alerts once) and an error: a command never records
    either itself;
  - it records its own good run where its Python does: `Health.recordOk` after `Health.answeredAny` of its run
    (`Pace.lookupRunId(c.now)`), or after any request where versions_cmd.py
    counts them; the computer's lane commands count their own client's answers since lane 6
    (`PoliteClient.answered_any`, two lookups of one second sharing a run id there), the phone, one job at a time, its
    run's;
  - `versions --keep` and `--keep-more`: the runner begins the song stage and finds the song, the command says from
    `{"song": …}` on, and at its `pdf` and `pages` running events (versions_cmd.py's: a version kept, pdf then pages;
    any other outcome past its refusals, pages alone) the runner makes the song's pages and ends both stages in the
    phone's words (`NO_PDFS` while `SongPages` is `NONE`, `LIBRARY_PAGE`), the command's own ends of them unsaid
    (`LookupJobs.CommandLines`).

### The phone's own words

- The rule: a sentence of the ports' (Python's, to the byte) that is false or a dead end on a phone (the nightly run,
  `caracole index build` and other commands, overrides.toml, caracole.toml, a site that "doesn't
  list" a song a phone without its catalogue never asked about) gets the phone's own, in `server/PhoneWords.kt` and
  nowhere else: each `Swap` names the port's constant itself (never a copy of its words: a new sentence gets a
  constant in its port, its output unchanged), the phone's words, and the fact that chooses them (`Facts`: the
  site's catalogue held or not, `held`; paired with a computer, `YouTubeAuto.paired`; else always).
- The ports and their replays keep Python's words; the phone's are said at the last step: `AppConfig.words`
  (`PhoneWords.Speaker`, Assembly's) passes every route's JSON answer and every HTML page's data blocks through them,
  only the members that carry caracole's own words (`PhoneWords.carries`: `detail`, `reason`, `why`, `hint`,
  `error`, `found`, `lyrics_note`, `picked_why`, `picked_note`, `says`' and `line`'s `text`, `steps`' `name`), what they quote between “ and ” left as it is, the
  rest byte for byte; of a page's own text, the versions page's and the refusals' sentences alone; never a title, a
  name, a lyric or a library file. A line a command printed (the Journal's Output, the debugging files') is said in
  them only where it is caracole's own sentence: a stage's detail after its label, a site's index not read, or how a
  pick's or a review's line begins (`PhoneWords.printed`, `RequestsRoutes(printed = Speaker::printed)`); a search's
  rows and songs' names stay as they are. A failed request's alert too (`Speaker.line`). Two hooks
  add what a text can't: `RequestsRoutes(outcomeWords = Speaker::outcome)`, the Journal's reason for a lookup whose
  match met an empty UG catalogue or that kept no sheet on a phone holding nothing of iReal Pro's forum's index, and
  `SearchRoutes(ownWords = PhoneWords::search)`, `unseen.said`, which rows.js's "Why isn't it found?" draws in place
  of the overrides.toml entry (the computer's answer has none), and iReal Pro's mark where search_routes.py gives
  none. The debugging files' Journal keeps the ports' outcomes.
- `PhoneWordsTest` holds it: each swap is what its port says (run through the port where a test can), no port writes
  a swap's words twice (a retyped copy), no inline script or stylesheet holds them (the App would change a hashed
  script), and the phone's words through the App, the Journal and the search. tests/test_phone_swaps.py holds the
  whole set of the words that promise a nightly run ("tonight", "nightly", "the next run") in the Kotlin source, its
  data and the pages' scripts: each has a swap (tests/fixtures/phone/swaps.json) or its reason there.

### Site passes on the phone

- Ultimate Guitar's pages (ug-pages):
  - core.ug's `UgPage`, `UgArtist` and `UgLookup` are ug/page.py, ug/artist.py and ug/lookup.py: the js-store read
    through core.html and PyJson.loads, each field as Python's `float()`, `int()` and `str()` read it
    (internal/pages/`PyValues`: a list's or an object's text its repr), and half of a surrogate pair U+FFFD in every
    string, keys too (ug/page.py's `_whole`, the computer's fix too); `IndexTab` Python's, its label and its url.
  - `ArtistTabs.store`, `keepOnly`, `forget` and `backfill` (from the phone's own cache, `CachedAnswers`) write
    artist_tabs.py's rows; each page a store keeps tabs of is noted (`Reads.note`, site `ug`) for the next push to the
    computer, at the store's own time (`now`) or the read's if later, never moved back: a list stored from an older
    copy in the cache after a push is still sent.
  - A number past a Long (an id) or an Int (a version, a vote count, an artist page's number) is none where Python
    keeps it (the tab unusable, 0, the next number read), and a page nested deeper than `PyJson.MAX_DEPTH` a
    PageParseError: UG writes neither.
  - `UgPagesReplay` (area `ug-pages`) replays vectors/sites/ug_pages*.jsonl and ug_artist*.jsonl
    (tests/test_conformance_ug_pages.py).
- core.ug's `Rank`, `Coverage` and `SheetVersions`: rank.py, coverage.py and sheet_versions.py, Python's numbers and
  lists for the same inputs (versions.py's `complete` and `replaces_sheet` are `Rank`'s).
  - A score is Python's float arithmetic (`prior_mean` the builtin sum's, `Py.fsum`), a ranking a stable sort on
    Python's keys: a float as `==` and `<` compare it, ties on `(version, len(tab_id), tab_id)` in code points.
  - Coverage: its regexes through PyRegex, `str.splitlines` and `split()`, lengths in code points, `partial_ratio`
    as `Fuzz.partialRatioAlignment`, Chinese as pinyin.
  - `SheetVersions` reads the tables with sheet_versions.py's own SQL (`inLibraryOf` in four queries), a kv list's
    items as Python's `str()` makes them, `asData` in Python's member order (a record's `dumps`, json.dumps'
    text, checks it byte for byte).
  - tests/test_conformance_rank.py writes vectors/sites/ug_rank.jsonl, ug_coverage*.jsonl (every fixture sheet
    against every fixture lyrics) and ug_sheet_versions*.jsonl (over a fixture library): `RankReplay`. They are
    a share of the `sites` area every site lane writes: a record only where it can answer otherwise than another
    (a policy by the fields that differ from `RankPolicy()`'s, which its first record gives).
- UG's lookup path for a matched song (ug-fetch-sheet): core.ug's `UgFetch` (`processSong`, `keepVersion`,
  `checkedSince`, `needsArtistPage`), ug/fetch.py's for one song, never its bulk work (no fetch_songs,
  rescore_kept_sheets or handoffs), in internal/fetch/:
  - `Pages`: `_read_page` and its one more fetch past the cache, kv `ug:unreadable:<tab>` (7 days, doubling, 90 at
    most), RobotsClosed neither gone nor unreadable, a 404 a version gone, each page's versions recorded
    (`_check_links`), its artist's page learned (kv `ug:artist_url:`);
  - `Slots`: the groups rated from the lowest unrated id (a slug naming no part first), the pins and the pinned URL,
    the sheet slot (another site's sheet replaced only as `replaces_sheet` says, LaCuerda's you picked never but by a
    pin, a complete one retiring the auto sheet but one the owner asked for, `Versions.askedFor`, as LaCuerda's
    `Keeping` and iReal Pro's `Lookups` do) and the tab slot; `Beside`: the versions kept beside the sheet, beside
    a pin from the cache alone, yours, one text under one name (kv `sheet_versions:same:`);
  - `SongFetch`: `_finish` (status, `ug_dirty`, `ug_checked_at`, kv `ug:blocked:`), `_drop_undone`, `keep_version`'s
    answers; info.json is PhoneRender's (`InfoJson`, as the lookup's pdf stage makes the song's pages): the fetch
    writes none, and a song's `updated_at` is the fetch's time;
  - `ArtistPages`: the artist-page route (ug-fetch-artist's, below).
- The lookup's UG stages (core/lookup/sites/Ug.kt): `UgSheetStage`, the first pass (one versions page, one sheet
  scored, nothing kept beside it, no tab: "tab N from Ultimate Guitar"), `UgStage` the rest ("sheet N · tab M · kept
  beside it: …"), `_ug_ready`'s skips (none for a song the index can't settle whose artist's page is known,
  `ArtistRoute.artistIsKnown`), and what asking came to in `LookupWords.end`'s words; the envelope (InteractiveAsk)
  marks the song owed a fetch (`_owed`), and the frame (LookupRun) asks the ug stage within `after_the_sheet`, and
  LaCuerda after a sheet stage that kept none.
- tests/test_conformance_ug_fetch.py writes vectors/lookup/ug_sheet.jsonl and ug_keep.jsonl, scenario records, and
  ug_sheet_stages.jsonl, get.py's words for the two stages and `_ug_ready`'s answers (`UgFetchReplay`, area
  `ug-fetch`).
- UG's artist pages (ug-fetch-artist): a song the index can't place looked up on its artist's UG page, ug/fetch.py's
  route, in internal/fetch/`ArtistPages` (`processSong` calls it, as `process_song` calls `_artist_page_route`):
  - the page's address (`ArtistPages.knownArtistPage`, four places in order, as `_known_artist_page`):
    `[artist_url]`, a tab page there read once for the page it links to (kv `ug:pasted_tab:<tab>`, or what is wrong
    with it: `ArtistRoute.pastedPageProblem`); a learned one (kv `ug:artist_url:<artist key>`); the page the
    artist's listed tabs name (`ListedTabs.artistPage`); the one UG's artist directory names
    (`UgDirectory.artistPageFor`, `artist_page_for`'s namesake rules, its answers vectors/lookup/
    ug_sheet_stages.jsonl's); else `LEARN_TRIES` slugged tabs of the artist read for it; `ArtistRoute.artistIsKnown`
    counts the same places;
  - nothing asked is no check: with no address and no tab page to read, nothing is sent and nothing marked
    (`SongFetchOutcome.artistPage` `PAGE_UNKNOWN`, the stages' `LookupWords.UG_PAGE_UNKNOWN`, `ug_checked_at` left
    and the song dirty); tab pages read that named none are a check (`PAGE_UNFOUND`, `UG_PAGE_UNFOUND`), and
    Outcomes says either in those words;
  - a matched song whose index tabs are none and whose listed tabs (`ug_artist_tabs`) are some is read as its rows
    count (`SongFetch.listedKinds`): the chords list for the sheet (the ukulele list with no chords), the tabs list in
    the pass that fills the tab slot alone; one whose index tabs are some, the list of a kind its rows count and none
    of them is (the tabs list in that pass; the ukulele list beside the chords list when neither gives chords);
  - the chords list, then those its filter bar offers (the unfiltered page when a list answers 404, a 404 there a
    page gone), `artistPagesPerKind` pages a kind, 30 days from the cache (a stale copy no answer: BudgetExhausted
    once the budget is spent), every page stored for searches (`ArtistTabs.store`, `Reads.note`d for the computer);
    a block, an error or a page that won't parse raised, never a miss (no `ug:artist_page_checked:`);
  - titles as `_best_title` takes them (`TITLE_MATCH` 90, `TITLE_MARGIN` 8), a `[reject]`ed song out first, the
    match written with step `artist_page`; the lists of a song matched there, or of one whose index tabs hold no
    chords, read as its versions; `ArtistRoute.artistIsKnown` what the UG stages ask first.
- `versions --keep` and `--keep-more` (ug-fetch-artist): core/lookup/sites/`VersionsCommands`, versions_cmd.py's
  `keep` and `keep_more` through a `CommandContext` and the song's `LibraryStore` (the `[block]`, gone and "the
  sheet already" checks, `KeepRefused` its `fail`, exit 1; `keepVersion`; `_stopped`'s words; `Health.recordOk` only
  after a request; keep-more in `SheetVersions.mayKeep`'s rank order through one client, `noteUnkeepable`, "kept N of
  M"), saying its `pdf` and `pages` stages where versions_cmd.py makes the song's pages, its last line returned, which
  lane lookup's VersionsRunner says after them.
- tests/test_conformance_ug_fetch.py writes vectors/lookup/ug_artist.jsonl and commands_versions.jsonl too (the
  same `UgFetchReplay`).
- core.match's `Matcher`: match.py for a lookup's song (`matchAll`, `candidatesOf`; the ladder, `Ladder`; the index
  as it reads it, `IndexView`), each answer Python's for the same index and overrides.
  - Its scores are core.fuzz's: `ratio` and `extract`, `osaDistance` and `extractDistance` (rapidfuzz's OSA, the typo
    route's: the nearest first, then by index), and `tokenSetRatio` (music.py's names); each rounded as
    `round(score, 1)` (`Py.round`), each list sorted in code points, a range's bound U+10FFFF as one code point.
  - `matchAll` writes as `_save` does, through `Versions` (`updateSong`, `markStale`, `refreshStatus`), the candidates
    as json.dumps' text; an index not complete (no `ug:index:built_at`) records no miss and undoes nothing the ladder
    found. Last, a review of a song in `[no_review]` (`Overrides.noReview`), kept or new, is a bare not found
    (`withoutReview`, match._without_review).
  - `IndexView` loads the artist keys, the title keys and the catch-alls' songs whole only once a step reaches them: a
    song steps 1 and 2 settle loads none (MatcherTest).
  - A stored candidate may name no step (`MatchCandidate.step` null, as match._stored's `c.get("step")`):
    `candidatesOf` gives those that name a UG song.
  - The lookup's match stage (core/lookup/sites/Match.kt, `MatchStage`): `ArtistTabs.backfill` from the lookup's
    cache alone (`StageContext.cacheDir`, which the frame gives every stage whatever asking it passes; its keys made
    current first), then `matchAll` over the song, get.py's words for what it came to.
  - tests/test_conformance_match.py writes vectors/match/ (test_match.py's cases harvested, a few views over keys past
    U+FFFF, a seeded library, the stage), tests/test_conformance_fuzz.py vectors/fuzz/osa*.jsonl and
    token_set.jsonl: `MatchReplay`.
  - MatcherBench (`gradle bench`, 1.5 M rows, its own heap) times one song and its heap; a song that reaches
    title_only loads every title key, about 100 MiB on the JVM, the phone's to measure.
- core.lyrics' `Lrclib`, `Megalobiz` and `AzLyrics`: lyrics.py, megalobiz*.py and azlyrics*.py for a lookup's song,
  and their stages, get.py's `_lrclib`, `_megalobiz` and `_azlyrics` (core/lookup/sites/, its words; lane lookup's
  frame puts them together as `_then` does).
  - An answer read as json.loads reads it (PyJson: a number an int or a float as Python's, `lyrics.internal.PyValues`
    for `isinstance` and `repr`), a length `round()`ed half to even, Megalobiz's stamps as
    `f'{ms % 60000 / 1000:05.2f}'` writes them (PyFormat), AZLyrics' pages by Python's regexes over the text and
    `html.unescape` (PyHtml).
  - LRC's stamps are read in one place, library/internal/LyricsFiles.kt (any decimal digits, a minute as long as
    `int()` reads, as Python's `\d`, `int()` and `float()`, their errors past 4300 digits or a float's range too), for
    `Lyrics.fromRecord` and the files written: `lyrics.txt`,
    `lyrics.lrc` and `lyrics_json` byte for byte.
  - kv `lyrics:failed:`, `megalobiz:checked:` and `azlyrics:checked:` as Python's: an error never a miss, a song
    LRCLIB missed back to pending; Megalobiz's per-day limit is the lookup's client's (`Pace.withinTheDay`); info.json,
    the link back's, is PhoneRender's (`InfoJson`), written as the lookup's pdf stage makes the song's pages.
  - tests/test_conformance_lyrics.py writes vectors/sites/{lrclib,megalobiz,azlyrics}.jsonl (the parsers and pickers
    over tests/fixtures/) and vectors/lookup/ the same (each pass of one song as a scenario record): `LyricsReplay`.
- LaCuerda's pages and search (lacuerda-pages), core.lacuerda:
  - `LaCuerdaPages`, lacuerda.py's pages read as the computer reads them (core.html's tree, PyRegex for its regexes
    over the raw page, Python's str and int on code points): an artist page's songs, their popularity and the
    artist's name, the "aqui llega:" body, a version's sheet in UG markup, an answer of its search (every page cut
    short a `LaCuerdaParseError`), `parseLcd`, `bestAcordesVersion`, `matchTitle`, `looksSpanish`, `searchWords` and
    `searchUrl`; the listings' pages are the nightly run's alone, never read on the phone;
  - `LaCuerda`'s store writers, lacuerda_index.py's `store_songs`, `store_artist_page`, `store_search` and
    `_replace`, each noting the page it wrote (`Reads.note`: "<slug>/", or `busca.php` for an answer with rows, at
    the store's `at`), which index-push sends;
  - `LaCuerdaSearch`, lacuerda_search.py: `queryKey`, `answersWell`, `pageWanted` and `wanted` (whether the index
    answers a query, else whose page it wants read), `gate` (of `answersWell` over the route's own kept hits, or over
    the index searched now), `search`: its search's one request, past the cache, the answer stored, the count it states
    Python's int of any size; nothing remembers a query asked, so every search asks again;
  - tests/test_conformance_lacuerda_lookups.py writes vectors/sites/lacuerda_pages.jsonl and lacuerda_store.jsonl,
    vectors/lookup/lacuerda_gate.jsonl and lacuerda_search.jsonl (`LaCuerdaReplay`, area `lacuerda`).
- LaCuerda's sheets (lacuerda-sheets):
  - `LaCuerdaSheets`, lacuerda_fetch.py for a lookup's songs (`only`): `_to_try` and `mayAsk`, the artist's slugs in
    `_artist_songs`' order (a slug given first, the listings' `artistSlugs`, then `artistSlugCandidates`; a 404 or
    "aqui llega:" moving on), each page cached 30 days (a stale copy no answer once the budget is spent), your pick's
    page, `_record` and `_keep` (`sheet.json` as `json.dumps(indent=2)` and a newline, then `sheet.txt`; no
    savepoint, as Python's), `lacuerda_checked_at`, a shared folder waiting; and `readArtistPage` (its `first`, which
    Python's lacks, asked in place of the name written as a slug). The songs re-keyed first, as `list_songs` does.
    Each page stored is noted for the next push. Python's nightly parts are left out: the popular artists' pages, the
    listings pass, the handoffs, info.json;
  - core.lookup.sites' `LaCuerdaPickStage` and `LaCuerdaStage`: get.py's `lacuerda()` through the stage's asking, its
    words for what the pass came to, and `LookupWords.end`'s for what asking came to;
  - `LaCuerdaCommands`, commands/lyrics.py's `lacuerda --artist` and `--search` (with `progress`, its default, the
    search's `--progress` lines said; the last returned), the cooldown and the gate checked as Python checks them,
    the block and the error recorded by the asking, a good run by `Pace.lookupRunId`'s run, which the runner's
    asking logs under; the search asks for an artist's page and LaCuerda's search in one `ask`, in Python's order, and
    stores no cached page first (`backfill_cached`: the phone stores each page as it reads it);
  - tests/test_conformance_lacuerda_lookups.py writes vectors/lookup/lacuerda_sheets.jsonl (the pass, an artist's
    page, and get.py's stage over the record's client alone) and commands_lacuerda.jsonl (through InteractiveAsk, as
    LaCuerdaRunner asks): `LaCuerdaReplay.sheets` and `commands`, each record's `noted` the pages the phone notes.
- A song's lyrics searched under a name typed (lyrics-search, the chords-on-the-phone plan's E29): core.lookup.sites'
  `LyricsSearchCommands`, lyrics_search.py (`search`, `askAnew`, `notNow`, `stopped`, `lastLine`, `notes`, `rowFacts`,
  `askedLine`, `lastSearch`, `keptSearch`, `rowOf`; `lines`, commands/lyrics.py `_lyrics_as`'s), through a
  CommandContext's asking, LRCLIB's get a second ask of its client; its name noted by `OverrideWriters.setLyricsName`,
  kv `lyrics-search:<id>` as Python writes it; run by server/lookups' `LyricsRunner` (`lyrics --song --as`, a lookup:
  `JobCommands.isLookup`, `lyricsSearchSteps`). tests/test_conformance_lyrics_search.py writes
  vectors/lookup/lyrics_search.jsonl, `LyricsSearchReplay` over LookupScenariosReplay's world. A block alerts once, as
  every lookup's on the phone; the audio's length is the line's, its YouTube video's, else its own file's by the
  phone's examiner (`AudioStore.formatAndLength`, LyricsRunner's hook). Its read-back (`lastSearch`, `keptSearch`,
  `rowOf`, `askedLine`) is held by vectors/lookup/lyrics_kept.jsonl.
- A row of that search made the song's lyrics (lyrics-pick, E30): core.lookup.sites' `LyricsPickCommands`,
  lyrics_pick.py's song and lyrics stages (`findSong`, `cachedLrclib`: LRCLIB's record from the search's answers in
  the phone's HTTP cache, no request; `lyrics`: the files, `setLyricsRecord`, then `askAnew` and the song found in one
  savepoint), and server/lookups' `LyricsPickJob` (`lyrics --song --record --progress`, `lyricsPickSteps`, the
  queue's): its chords `Relay.onto` where the auto sheet keeps what was heard, up to date (`autochords_mtime` its
  `audio_mtime`: staged.py's UP_TO_DATE, no model), else the phone's own audio through `ChordModels`
  (`AudioRunner.keepSheet`, the audio job's keep, at the job's stamp, audio the phone took from YouTube
  (`YouTubeAudio.youtubeAudio`) kept as the YouTube job keeps it (the video's credit, `raw.youtube`, its address:
  LyricsPickYouTubeAudioTest)), else skipped in
  lyrics_pick.py's words, and where the phone hears no chords now in its own (lyrics_pick.py `PHONE_NOT_HERE`,
  `PHONE_NOT_DOWNLOADED`: no nightly run makes it later); the record noted in the lyrics' savepoint, a failure to note
  it putting the files back; pdf and pages PhoneRender's, which write info.json, so a picked record's `lyrics_from`
  follows at the pdf stage (a song with no sheet: at its next render). tests/test_conformance_lyrics_pick.py writes
  vectors/lookup/lyrics_pick.jsonl (LyricsRunnerTest). `--clear` is `LyricsPickCommands.clearPick` (lyrics_pick.py
  `clear_pick`, no request; a lyric file that can't be removed said in Python's `strerror`, a dangling link removed),
  then the song's pages; lyrics_pick.jsonl holds its clears too (each site's record that gave the lyrics, one that
  didn't, none, a file that won't go).
- The card's lyrics panel on the phone (E31): server/routes' `LyricsRoutes` (`POST /lyrics/search`, `GET
  /api/lyrics/search`, `POST /lyrics/pick`, `POST /lyrics/clear`, web/lyrics_routes.py's answers and refusals, the
  audio's length by the phone's examiner), `server.lyricsSearch` true (LibraryPage.kt);
  tests/test_conformance_lyrics_routes.py writes vectors/web/lyrics_routes.jsonl; LyricsSearchTest on the emulator
  (`device-test.sh --sites lookups LyricsSearchTest`) searches, lists, takes a record and re-lays the auto sheet.
- harptabs.com (harptabs): core.sites' `HarpTabsFetch` and `HarpTabsPages`, harptabs.py, harptabs_fetch.py for a
  lookup's song and harptabs_index.py's `read_artist`, over the index the computer's sync brings (the phone reads no
  sitemap and makes no artist pass):
  - its pages read as selectolax reads them (core.html), their JSON-LD by `PyJson.loads` (a value's `str()` as
    Python's), their counts by `PyFloat` and `PyInt`, whole as Python's int: one past SQLite's integers is its
    OverflowError only where it is written (`HarpTabsPages.sqliteInteger`), never on a page passed over;
  - a song's candidates, its artist by name forms, the most viewed kept as `harmonica-N.txt` (`Numbering`, `Kept`,
    `Versions`; info.json is PhoneRender's), kv `harptabs:checked:` and `:pick`;
  - an artist page stored (`store_artist_page`, `store_gone`), each noted for the next push (`Reads.note`, site
    `harptabs`, the page's path);
  - the lookup's harptabs stage (`HarpTabsStage`, the rest of what asking came to `LookupWords.end`'s) and
    `caracole harptabs --artist` (`HarpTabsCommands.artist`, its one line, commands/lyrics.py's words), through
    StageContext's and CommandContext's asking;
  - tests/test_conformance_harptabs.py writes vectors/sites/harptabs.jsonl, vectors/lookup/harptabs.jsonl,
    harptabs_artist.jsonl and commands_harptabs.jsonl: `HarpTabsReplay` (asking through `InteractiveAsk` over each
    record's client, each request with caracole's own user agent, the pages noted beside Python's rows).
- gametabs.net (gametabs): core.sites' `GameTabsPages` (gametabs.py's tab and game pages read through core.html,
  `parseTabPage` and `parseGamePage`) and `GameTabsFetch` (gametabs_fetch.py for a lookup's song alone, no sitemap
  or game page read), and the lookup's gametabs stage (core/lookup/sites/GameTabs.kt, get.py's words, the envelope's
  `LookupWords.end`'s).
  - A `data-tab` value as gametabs.py reads it: Python's truth and `str()` of each JSON value, its ints unbounded
    (`BigInteger`), each as the float Python makes of it (the nearest, a tie to the even one, whatever the platform's
    `BigInteger.toDouble` rounds), one too large for a float an OverflowError as `math.isfinite` raises; a version's
    votes are the views as SQLite holds them (64 bits, sqlite3's OverflowError past them).
  - Candidates by game (its slug's key, its page's name) or composer, `CANDIDATES` (4) at most, the most viewed
    first, then by path in code points; the most viewed page that fits kept as `gametab-N.txt`, a pick
    (`[gametabs]`) read alone; kv `gametabs:checked:<id>` and `:pick`, of the lookup's song alone; the game pages'
    title keys made again first (`SiteKeys.gametabsEnsureCurrentKeys`, kv `gametabs:games:keys`), as the computer's
    pass does.
  - tests/test_conformance_gametabs.py writes vectors/sites/gametabs.jsonl (the parsers over tests/fixtures/gametabs,
    helpers/gametabs_site.py's pages and an edge set; `title_key`, `game_forms`, `song_forms`, `fits`) and
    vectors/lookup/gametabs.jsonl (the pass's scenarios, each request with caracole's user agent): `GameTabsReplay`.
- iReal Pro's forum (ireal), the chart's reader (docs/superpowers/specs/2026-12-06-ireal-pro-on-the-phone.md, lane
  A): core.ireal's `IReal` (ireal.py's addresses, names and keys; `parseLink`, a chart
  link's tunes; `parseThreadPage`, a thread page through core.html) and `IRealTune` (`chart()`, `time`, `raw()`),
  and `IRealNames` (ireal_fetch.py's `artist_names`, `names_an_artist`, `composer_surnames`, `composer_fits`).
  - The reader steps over the music by code point, `unscramble`'s blocks are 50 code points, and its one error is
    `IRealParseError` in Python's words, on any input; the sitemaps' children and the forum's page are the
    computer's (unported.toml).
  - A link quoted in a post is one with a `<blockquote>` between it and the post's body (a quote above the body is
    none: Python's `_quoted` stops at the body by its `mem_id`, `HtmlNode`'s `==` the node's identity).
  - tests/test_conformance_ireal.py writes vectors/ireal/reader.jsonl (every fixture thread page, links, the token
    tour of musics, the names) and hostile.jsonl (seeded and cut input): `IRealReplay`.
- iReal Pro's forum at a lookup (ireal-lookup, the spec's lane C): core.sites' `IRealFetch`, ireal_fetch.py for a
  lookup's song over the index a sync or the catalogues bring (no sitemap or playlist read; no hand-over: the phone
  has no lock), and `IRealIndex.readThread` and `storeThreadPage` (ireal_index.py's), each page stored noted for the
  next push (`Reads.note`, site `ireal`, its path).
  - Its candidates (`CANDIDATES`, 3), the chart that is the song's (`IRealNames.composerFits`, a slug's name, the
    Jazz 1460 by its title alone), `best`, the pick (`[ireal]`, `OverrideWriters.addIreal`; a post on a later page by
    its own address, each hop a request), the versions, `sheet.json` then `sheet.txt`, kv `ireal:checked:<id>` and
    `:pick`; a song with no candidate asks nothing and marks nothing.
  - `IRealStage` is get.py's `_ireal` (`NOTHING_TO_ASK` its None; a shared folder failed in report.py's words), which
    LookupRun's sheet stage asks as get.py's `sheet` and `_sheet_from_ug` do: a chart picked first, else after
    LaCuerda; `GetRunner`'s `--ireal`, LookupForms' `ireal` field (the search row's Fetch).
  - tests/test_conformance_ireal_lookup.py writes vectors/lookup/ireal.jsonl (`IRealLookupReplay`, area
    `ireal-lookup`, each record's `noted`); whole lookups are get.jsonl's and search-fetch's.
- gtptabs.com (tab-files), core.sites' `GtpTabsPages` and `GtpTabsFetch`: gtptabs.py's and gtptabs_fetch.py's
  rules for a lookup's song, every regex PyRegex's.
  - `GtpTabsPages.parseArtistPage`: an artist page through core.html's tree, its link text collapsed as `split()`
    does, the size and upload-number regexes Python's.
  - `GtpTabsFetch.gtptabsFiles`: the pass with `refresh_index=False` (the computer's index, no sitemap read), its
    candidates (internal `GtpPass`: by the artist keys, "Last, First" and without hyphens; sorted by (-stars,
    version, id)), artist pages cached 30 days (a stale copy BudgetExhausted), three downloads at most past the
    cache, the file kept as the lowest free `guitar-N` (Kept, Versions, Numbering), kv `gtptabs:checked:` and
    `gtptabs:unusable:`, `PagesNotFiles`; never a replace or a delete; info.json is PhoneRender's.
  - `sniff` reads a Guitar Pro 7 zip's central directory as CPython's zipfile does (internal `ZipNames`: the end
    records, zip64's, cp437 and UTF-8 names, the Unicode Path field), never java.util.zip's stream; inbox-share
    reuses it.
  - `titlePage`, the Requests tab's.
  - The lookup's gtptabs stage (core/lookup/sites/GtpTabs.kt, `GtpTabsStage`) in get.py's words, the envelope's
    `LookupWords.end`.
  - tests/test_conformance_tab_files.py writes vectors/sites/gtptabs*.jsonl and lookup/gtptabs.jsonl
    (its stage records asked through InteractiveAsk with the records' clients):
    `TabFilesReplay`, area `tab-files`.
- A UG link pasted into the library page's search box (ug-link), the plan docs/superpowers/plans/2026-11-17-ug-link.md:
  - core.ug's `UgUrls.readLink` (ug_urls.py's, its `SPACES`), and `UgLinks`, ug/link.py: `known` (no request: the
    database and the phone's HTTP cache alone), `read` (a tab's page by the fetch's rules, `Pages.readTabPage`, then
    its artist's lists read whole, `ArtistPages.readArtistPage` of no song's over a `ListReading`; a cached tab whose
    artist page wasn't read within 30 days is `auto`, its lists read), `named` (the songs and names a link stands
    for, the routes' and the command's lines alike), `said`, `knownLine`, kv `ug:link-failed` (one of OwnRecords'
    records that gate a request);
  - `caracole ug --link` is core/lookup/sites/`UgLinkCommands` (commands/ug.py), run by server/lookups'
    `UgLinkRunner` in a CommandContext; it asks a tab's page and its artist's lists apart (`UgLinks.readPage`,
    `readLists`), so the envelope records a block or an error of either and tells a block once, as every lookup's on
    the phone (the computer's command tells none), one of the artist's page the read's `stopped`, never the link's
    failure;
  - server/routes' `UgLinkRoutes`, web/ug_link_routes.py: `GET /api/ug/link` and `POST /ug/link` (a job of no song's
    under `JobCommands.UG_LINK`, among `INDEX_READS`, its stages `tab` and `artist`, an artist's link the second
    alone); `/api/search` gives a pasted link no hint, no unseen and no LaCuerda gate (Found's `isLink`);
  - tests/test_conformance_ug_link.py writes vectors/web/ug_link.jsonl (read_link's shapes, both routes over each
    scene, its library folder among its records) and vectors/lookup/commands_ug_link.jsonl (scenario
    records, each page stored noted for the next push): `UgLinkReplay`, area `ug-link`.
- UG's artist directory (ug-directory), the computer's bulk work: the phone reads no listing and makes no pass, and
  takes `ug_directory` (schema 16) with UG's index at a merge.
  - core.index's `Merge` takes it as `_plan_directory` does: a row seen later its listing columns, a page read later
    its read columns, a letter's round of kv `ug:directory:letters` where it got further, no row removed; under a
    sync's clock (`notAfter`) a time the file gives after it is never newer. `newest` reads its seen, read and rounds'
    times. core.ug's `UgDirectory` is its keys (`formsText`, `artistKeyOf`, `ensureCurrentKeys`, kv
    `ug:directory:keys`, made current after a ug merge); OwnRecords keeps `ug:directory:` as an index's progress.
  - core.search's `Search.directoryArtists` (`DirectoryHit`) is search.py's `directory_artists`, and Found's
    `ug_directory` `/api/search`'s (`UgLinks.known`'s state of each artist's page, with no request; none of the
    index's hint or unseen beside it); its Read their page on UG posts `/ug/link` with the row's `url`, `UgLinkRoutes`'
    read of that artist page.
  - vectors/index/ (`IndexReplay`, area `index`), vectors/search/index.jsonl (`SearchReplay`) and
    vectors/web/api_search.jsonl (`WebReplay`).
- YouTube's rules (core.youtube; the phone-YouTube plan's Y1.2), youtube.py's phone half over
  data/caracole/youtube/youtube.json, no flag, pattern, prefix or word of yt-dlp's typed (NoLiteralsTest, HostGate.kt
  read too):
  - `YouTubeData`: `read()`, `argv` (phone_argv: a kind's template, each element filled in one pass, a value never
    read again; its refusals, `Refused`), `searchTarget`, `watchUrl`, `pattern`;
  - `Videos`: `parseSearch`, `parseVideo` and `searchQuery` (PyJson.loads, Python's `str()`, truth and `float()`, an
    `AnswerError` in a ProviderError's words, an int duration too big for a float one too, on both sides; past
    PyJson's depth, its own words, a well-formed answer too, which Python reads: parse.jsonl's `phone` record);
  - `Choose`: `refused`, why each video doesn't fit (`JobContext.refused`, `Job.videos`, the Journal's), and `choose`
    and `ranked` (`_ranked`'s key: tier, title, closeness, official, rank), in code points, names by
    core.keys.Normalize, patterns through PyRegex;
  - `Classify`: `of` (classify), `ofRun` (the exit status first), `OK_EXIT`, `OK`, `GATE` (the runner's, before both);
  - `HostGate.HostRule.YOUTUBE`: youtube.py's `PHONE_GATE` (youtube.json's `gate`: names, suffixes, port, the hosts
    reported apart, those refused by name, the refusal's words); the computer has no gate; `HostGate.isOpen`, this
    process's open gates by port and user; a NETWORK gate refused while `caracole.network` is `loopback` unless it
    names a resolver and a connector of its own (`NETWORK_UNDER_LOOPBACK`);
  - `YtDlp` (Y1.3), youtube.py's `YtDlp` over a `YtDlpProcess` (`Ran`; `NotStarted`, nothing sent): `budget` runs
    (the `budget` event once), `beforeRun`'s refusal (`RunHeldBack`: no process, nothing spent, no event), asked
    before the run's reservation and again once its pauses are over, right before its process (its slot given back),
    the pause after this side's last run (`Pace.pauseAfterLastRequest`, kv `http:last_request:youtube`) then `_pause`'s,
    the gate's `proxyArg` in every argv, one `events` row a run (`EventLog`, the computer's fields); after a run the
    gate's log first (`GateRefused`, `gate.refusal`'s words, never a block; `gate.stopped`, the gate's acceptor ended by
    a bug, an error in `gate.stopped_said`), then a timeout, the exit status and `Classify.of`: `ProviderBlocked`
    (`Health.recordBlock` at the job's start, every later run refused with no process), `VideoUnavailable`, `PassedOver`
    (a VideoUnavailable), `ExtractorOutdated` (no block); its events the computer's for every run; the gate's user and
    secret in no event, kv, exception or line (`<proxy>` in their place);
    - `YtDlpGate`, a gate a run (`gate: () -> YtDlpGate`), closed once the run's log is read, on every path;
      `YtDlpGate.keptOpen` for one gate a job, which the job closes;
    - a cooldown an earlier job recorded refuses each run before its gate (`ProviderBlocked` in youtube_sheet.py's
      words, youtube.json's `runner.cooling`): no gate, no process, no event, no strike;
    - the runner records a block itself (one strike); a caller never does, and sends the alert;
    - a run cut off by an exception (anything but `NotStarted`) is counted and logged, an `error` event and kv
      `http:last_request:youtube`, then rethrown with no secret: the computer's writes no event there, but Android
      can kill the `:youtube` process mid-run, and the day's budget and the next pause must see it;
    - `HostGate.close` never throws, keeping the caller's interrupt (set again once every thread was waited for);
  - `SearchGate` (Y1.4), youtube_search.py's gates: `gate(cfg, db, query, artist, now, routeWhy)` and
    `videoGate` (`found`, `none`, `auto`, `failed`, `spent`, `off`, their words, numbers and keys youtube.json's
    `search`: a query once in 30 days, kv `youtube-search:<key>`, its `videos`; 20 runs named `youtube-search:` an
    hour in `events`; none while `Health.isCooling`; its own failure or 3 within the hour, kv `youtube-search:failed`,
    `recordFailure`; YouTube off in PhoneConfig, or `routeWhy`, the phone's own reason it makes no sheet from a
    video), `suggestion` (/api/search's `youtube`) and `namesAnArtist` (a query that is an artist's
    name, for which none is searched);
  - `Due` (Y3.3): youtube_fetch.py's `phone_due`, `songs(db, overrides, now, paired)`: `songs_for_youtube`'s songs
    (todo.songs_to_buy's rule, core.todo's `Todo.songsToBuy`, which the cards' buy links read too) with no
    `audio_path` and no sheet kept, human or auto, none whose video's download the phone couldn't hear within
    `recheck_after_days` (kv `youtube-unheard:<id>`, `Due.UNHEARD_PREFIX`); on a paired phone the noted alone (kv
    `youtube-wanted:<id>`); the noted first, failures last;
  - `DayBudget` (Y3.3): the phone's day, `left(db, config, now)`, `PhoneConfig.provider("youtube").budget` less
    `runs`, every yt-dlp run of the last 24 hours (`events` of `youtube` decided ok, error or blocked: asked-now runs
    and the bench's too, a `budget` row none), which Settings' row and the bench's ledger count by; YtDlp's `budget`
    wins over its policy's, the caller's to give (an automatic job's the day's left);
  - `Records` (Y1.4): kv `youtube:<song id>` (`Record`), `load` and `save` as `load_record` and `_save`, the text
    byte for byte (youtube.json's `record`); a removal takes it and `youtube-wanted:<song id>`, the phone's note of a
    song for its automatic pass, and `youtube-unheard:<song id>`, the video whose download it couldn't hear (songs.py
    `_PER_SONG_KV`, SongKv.kt), and a restore keeps `youtube-search:`, `youtube-outdated` and `phone:youtube-auto` as
    they are now (OwnRecords);
  - `Thumbs` (Y2.4): youtube_search.py's thumbnail, youtube.json's `thumb` (provider `ytimg`, its address, folder,
    names, limits and frame markers): `fetch` one request through the caller's PoliteClient (robots' rules: `/sb/`
    closed), kept as `<cache>/youtube-thumbs/<id>.jpg` when `checkedJpeg` reads a JPEG, the record of its key said
    `thumb`; `get` and `read` checked again; `SearchGate.kvKey`, `forgetFailure`, `run`;
  - vectors/youtube/argv, classify, parse, choose, runs, gate, record and due.jsonl (`YouTubeReplay`, area `youtube`;
    runs.jsonl the computer's `YtDlp` over FakeYtDlp, replayed over `FakeYtDlpProcess` through a loopback HostGate),
    and video_cmd.jsonl's `checked_jpeg` records (synthetic JPEG heads, seeded edits of them).

### The Requests tab on the phone

- **Its lines** (server/jobs: `Status`, `Outcomes`, `SongFacts`, `JobViews`, `JobsRoutes`): every job's line, chips
  and outcome as status.py, outcome.py and jobs_routes.view say them, for every kind caracole serve queues and the
  phone's own:
  - a job of commands is read as caracole serve's; one of the phone's own (a run, no command) as caracole serve's of
    the same request (`Shape`): an add's or a removal's stage its one command, a staged one's stages under its title;
  - with no to-do page: status.job_line's `todo=None`, the same words with no link;
  - its song as the library has it now (`SongFacts.songOf`, jobs_routes.song_of: the sheet its card opens, review,
    the picker, ignored and a LaCuerda pick by the phone's overrides, `checked_now` by `ug_checked_at` and the
    artist page's check, read as strptime reads them, `elsewhere` from the local indexes and `Health.isCooling`);
  - what a job over came to worked out once, the queue's one answer (`SongFacts.ended(queue)`, jobs_routes'
    `_ended`), which every route that says a job's line asks, /jobs.json's and the Requests tab's alike;
  - a request queued behind a running job of the phone's own (`JobViews.behind`: a PhoneKinds' kind's, a sync's, an
    index import's, not yielding) says what it waits for, the phone's own, as Python never queues one (`queuedBehind`:
    "Queued · waits for the site catalogues to finish importing (79 %)", "Queued · after backing up the library", "Queued
    · 2 requests ahead, now the sync (Updating the indexes · …)");
  - the site catalogues' job alone runs beside the queue's worker (`JobSpec.beside`; the owner's ask of 2026-12-28, "Could
    these 2 be done in parallel?"), so a redraw, a lookup or a backup goes on while its file downloads. What writes the
    library's tables, its import, takes the worker's turn (`JobContext.alone`, a fair Mutex; `beside` false meanwhile):
    nothing else runs then, as before. Only a sync or an index import asked for after it stays behind it
    (`JobQueue.waitsFor`, `INDEXED`), as it takes the indexes the file is about to bring; what is ahead of a request, and
    the notification's "N waiting", count by that rule (`JobQueue.ahead`; JobQueueTest, JobViewsTest);
  - the catalogues' line never carries the import's count of tabs (every row of GitHub's file, none of the request's):
    its share is the stage's `done` and `total` (`JobContext.progress`, `Stage.done`), data beside the words, left out
    while there is no total;
  - PhoneKinds' kinds (render, redraw, inbox, backup, restore, take-in, catalogues, models) say §5.3's table's words, the ones their run filled in as
    their stage's detail (`context.stage(<its stage>, state, PhoneKinds.fill(…))`, done, running or failed; inbox's
    wait a done detail in `otherwise`'s words: `JobViewsTest.thePhonesOwnKindsSayTheirTablesWordsAsTheirRunFilledThemIn`),
    and the phone's index import "Merging the computer's index…", its merge's words after it (a long stage);
  - vectors/web/job_views.jsonl (the phone's own jobs), job_views_kinds.jsonl (every kind of commands in every state,
    every stage a line words running, a sync's, a take's and a merge's commands), outcome.jsonl (the same and each
    site's waits and errors, then the tables of words whole, its `tables` record) and job_views_song_of.jsonl
    (song_of over a small library a record, its fixture), written by tests/test_conformance_sync_routes.py and
    test_conformance_web.py (`JobViewsReplay`, area `job-views`).
- **Its tab** (`server/jobs/Feed.kt`, `server/routes/RequestsRoutes.kt`, `server/page/LibraryPage.kt`): the library
  page's Requests tab as caracole serve's (feed.py, jobs_routes.py, library_page.py):
  - the tab and its panel are library_page's `_requests_tab` and `_requests_panel`, exported as they are into
    data/caracole/page/requests.json (`RequestsTab`), the tab counting `ServerControls.active`;
  - `GET /requests.json` (the page's script alone, `?open=N,M`) is `Feed.feed` over the queue's snapshot: each job's
    line `JobViews.line` (its song's facts through `SongFacts.ended`, the cache /jobs.json shares, its songbook's page
    `JobsRoutes.songbookPage`), each one over `Outcomes.outcome`, the running one's `Outcomes.steps`, and the songs
    that wait for a pick (review_routes.picks_waiting: a review with candidates, `SongFacts.hasCandidates`, or a song
    the index didn't match, `search`), read apart from the lines as caracole serve reads them;
  - a database that can't be read (`RequestsRoutes.unreadable`, Python's `(sqlite3.Error, OSError)`: SQLite's own
    error, a file's, a database too new) leaves the lines saying only how the jobs went, or no picks; anything else is
    a bug, the request's error;
  - `Feed.feed` takes the outcomes and chips as `Outcome` and `Chip`, and works out one not given from the job, as
    feed.py does (an outcome from its line, the running one's chips with no facts);
  - a request of the phone's own that said something as it ran (`JobContext.say` with no step: what a sync, pressed
    or unattended, or a file's import took and gave, then its units left as they were, `SyncRoutes.said`, one
    implementation for all three) has one more step in its Output, `Feed.SAID` ("What it said"), its lines those
    words, the phone's alone: feed.py has none (a command's Output is its step's own, the comparison a line a
    difference, `_report`, `_file_report`, unbounded). A unit taken or given is said by its label as compared
    (`SyncOutcome.compared`), else its id, in commands/peer.py's words (`DONE`, `ASKED_AGAIN`, `CONFLICT_SETTLED`,
    `done_line`, `done_lines`: the lines `caracole peer sync`, `pull`, `take` and `import` print without `--progress`,
    filtered alike, `_Said.flush`), from data/caracole/sync/said.json (core.sync's `SyncSaid`, vectors/sync/said.jsonl,
    tests/test_conformance_sync_said.py): "Took Radiohead - Creep", "Gave songbook Campfire", a removal named as a
    tombstone's label names one ("Took Oasis - Wonderwall (removed)", `peer_sync.REMOVED_LABEL`), a tombstone gone
    there, its song asked for again ("Took Oasis - Wonderwall (asked for again)"), a tombstone going with its song
    said by the song's line alone, a conflict settled "…: changed on both sides" (the verb says whose side came: Took
    the other's, Gave this one's); at most `DONE_MOST` (20) a way, then
    "Took … and 312 more", so a first sync's entry stays small. A unit left is said by its label as compared
    (`SyncOutcome.labels`), else its id, in
    commands/peer.py's words, which caracole serve's sync prints in its step's Output (`LEFT`, `left_line`,
    `SyncRoutes.leftLine`): "Left as it was: Oasis - Wonderwall: changed here since compared"; a conflict the
    unattended sync left "…: changed on both sides: tap Sync to choose" (`CONFLICT_LEFT`), never as a failure;
  - the times are the phone's zone's, said as stamps.said says them, "3 Dec, 14:05", the year only when it isn't
    this one (`core.web.Dates`, its months its own table, held by vectors/web/dates.jsonl, `DatesTest`);
  - `POST /jobs/again` is jobs_routes.again over `JobQueue.again`, its view the job as the queue has it now (one the
    worker started already runs, WebApp.job_view), its refusals caracole serve's words. A request of the phone's own
    read back from the history (Android ended the app in its middle) has no run: a download, a redraw, the render job,
    a backup, a restore or a shared file's filing is made again from its kind and key (`JobQueue.remake`,
    `Phone.remade`; AssemblyTest); any other (an add, a removal, a saved copy read in) has nothing left to run
    (`JobNotRepeatable`): 409, the phone's words (`RequestsRoutes.NOT_REPEATABLE`);
  - vectors/web/requests.jsonl (feed.py's answer byte for byte under UTC and Europe/Madrid, `_ordinal`, `_ago`,
    the tab for a count, feed.py's words) and requests.json, written by tests/test_conformance_requests.py (`RequestsReplay`, area
    `requests`), with library_page.json's pages whole, the tab in them.
- **Its files for debugging** (`server/routes/JournalExportRoutes.kt`, `server/jobs/DebugExport.kt`,
  `core/debug/DebugRecords.kt`; web/journal_export_routes.py and debug_export.py): `POST /journal/export` and `GET
  /api/journal/export`, the whole Journal's file or a request's, built to the byte as caracole serve's
  (vectors/web/debug_export.jsonl, `DebugExportTest`), its `side` "phone", its `app` the whole versionName, its Journal
  `RequestsRoutes.journal`'s (every Output opened), its song's overrides `OverridesStore.songEntries` and
  `Overrides.read`'s `[artist_url]`; the form token, the launch's secret and the computer's address as SyncSettings
  keeps it put out of every string (`DebugExport.dumps`, `[left out]`). The app's download listener hands the file to
  the share sheet as JSON (`Exports.JOURNAL_PATH`, `Exports.typeOf`).
  - A job's asks (`Job.asks`, `asksDropped`, web/jobs.py's): each request its run and its commands asked, heard on its
    coroutine's thread wherever it resumes (`core.http.Asks.hearer`, a ThreadLocal JobQueue sets with
    `asContextElement` around each job's run; PoliteClient tells it each request sent, a redirect's hop each, with its
    status or TransportError's kind and its ms, and each answer read from the cache, as http.py's `_log_request` tells
    its watchers), kept in JobHistory's line once the job ran (`asks`, `asks_dropped`, history.py's;
    vectors/web/history.jsonl and queue.jsonl hold it).

### The computer's settings on the phone

- A sync's agree stage takes the computer's settings from the state it reads again there (`PeerState.settings`, `GET
  /api/peer/state`'s `settings`; a member that isn't an object is none), inside the agreement's write:
  `SyncEngine.takeSettings`, then `PhoneConfig.take`, the document whole as kv `phone:settings`, as `kv_set_json`
  writes one, replacing the last. A state with none (an older computer) leaves it as it was; a sync that stops before
  agree takes none.
- `PhoneConfig.read` lays it over config.json's defaults, value by value as config.py would hold it (`[rank]`'s
  `line_match` and `prior_votes` numbers, 82.5 too, so `RankPolicy`'s are Doubles; a provider the phone doesn't know
  passed over). Assembly reads it for each lookup's clients and the cards, and the library's `name` for every page
  of the phone's (`AppConfig.libraryName`, ShareRoutes', GuitarRoutes' and the choices' pages: `LibraryName.phone`),
  which names it after caracole's, with the Phone badge.
- The app has no title bar (the spec's 5.1): the phone's page shows the library's name nowhere, and it stays in the
  page's `<title>` (Recents, a screen reader; androidTest's GuitarPageTest).
- Beside it, in the same write, `KnownComputer.take`: the computer's name and version (the state's `name` and
  `caracole`, its "?" none) with the address the sync asked, kv `phone:computer`, replacing the last; Settings says
  it under the address typed while it is that one ("Desk · caracole 0.9.9", "Desk · an older caracole":
  `KnownComputer.at`, another address forgets it), and a restore keeps it (OwnRecords). The screen's foot says the
  app's whole versionName ("caracole 0.9.9-debug+abc1234"), selectable; the phone's library page names the app's
  without a debug build's suffix (`PhonePageData.shownVersion`, the data's `caracole`).
- **One side behind** (core.sync.Behind, the behind spec): the app's versionName and the computer's as KnownComputer
  holds it, each its leading dotted numbers, compared number by number; a computer naming none is older; one that
  can't be read, or equal ones, say nothing. Its words are Behind's alone: `said` (the sync's sentence, the Sync
  sheet's top), `line` (Settings' card, under the accent dot) and `named` (the Sync button's dot, for a screen
  reader). SyncRoutes' sync job puts `said` in its outcome as `behind` (SyncJson.outcome) the first time a sync that
  failed no stage finds that pair (`Behind.once`, kv `phone:behind-said`, kept by a restore); its two sayers add it
  after the outcome's words: the app's for an unattended sync (`Syncs.said`, Details: `SyncMessage`'s "details",
  where nothing else is to do) and sync.js's for one the sheet started. Assembly's controls give the page
  `server.behind` (`ServerControls.behind`, library_page.WebControls.behind) while the two differ.
- It is no unit: a take changes no unit's digest and no other record (SettingsTest), and the phone sends no settings
  back. Nothing of either side's politeness crosses (Two caracoles, each its own politeness, the root AGENTS.md).
- `SettingsReplay` (area `settings`) replays vectors/sync/settings.jsonl (each caracole.toml's document taken, then
  read as config.py holds it) and settings_take.jsonl (the take rule by rule), each take through `PeerState.read` and
  `SyncEngine.takeSettings`.

### Syncing on the phone

- **The rules** are peer_sync.py's, replayed (`SyncReplay`, area `sync`): `Compare`'s kept answers (`keptOf`,
  `recordKept`, `mergedKept`, `compare(kept=)`, `recordAgreement` and `recordTaken` dropping each agreed unit's, the
  base written with a `"kept"` only when it holds one; `PeerState.kept`, the state's `kept`) and `Scope`'s parts
  (`PARTS`, `partOf`, `listedSongs` through `Songbooks.entryKeys`, `inScope`, `changeOf`, `namesOf`):
  vectors/sync/kept.jsonl and scope.jsonl.
- **A songbook from a newer caracole** (R9 of the instruments design): one whose song names a part, an instrument
  or a variant the phone doesn't know is left whole, in Python's words (`Take.takeSongbook`, `settingProblem`:
  `SETTING_PARTS`, `INSTRUMENTS`, `VARIANTS`), never kept with the part dropped: the phone makes a songbook's value
  again from what it stores (`Documents.songbookValue`), so a dropped part would change its digest and the next sync
  would give the poorer copy back (take.jsonl's `songbook_newer_*`, TakeTest's "aSongbookFromANewerCaracoleIsLeftInWords").
- **When the phone agrees**: its take stage records what it took as agreed in the take's own write, right after
  `Take.applyUnits` (`SyncEngine.agreeTaken`, `Compare.recordTaken` at the computer's `now` as compared), and its
  agree stage records what the two then hold alike; so a sync that stops after its take (the give refused or cut off,
  the agree's read of the computer failing, the job cancelled) leaves what it took agreed, and a later change on the
  computer alone is the computer's (SyncEngineTest's "what a sync took stays agreed …"). The computer, which took
  nothing, records nothing; the sync still fails. A kill between the take's last unit and that record (one library
  read and one kv write) leaves those units unrecorded, as before: alike on both, they read as no difference, and
  the next sync's agree records them, unless the computer changes one meanwhile. An import records the same way in
  its take's write (`SyncFiles.recordTaken`, with the file's caracole at its `made`, of the units the file speaks for;
  none for an index export), so one cancelled or killed in its mirror stage leaves what it took agreed, and the same
  file compared again offers the rest (ImportTest's "an import cancelled in its mirror stage …").
- **The song keys' rules** (peer_sync.py's): `PeerClient.state` refuses a computer whose state names other rules
  (`PeerState.keyVersion`, `Units.otherKeys`: an `OtherKeys`, a PeerError, in `Units.OTHER_KEYS`' words), so
  `compare` and `apply`'s compare stage stop before any change (SyncRoutes: 409); Sync on Wi-Fi's probe
  (`Syncs.run`, the unattended sync's first read) ends as a failed outcome in those words at the page's foot, never the
  silence of no caracole answering (any other PeerError or SyncError there, which Settings alone says: kept as
  `Settings.unreached`, the address, when and why, until a sync reaches it, shown under the computer's card with what
  to check, never a notification or a page message); `Give.document` and `SyncFiles.export`
  say the phone's (`key_version`, Normalize.KEY_VERSION), and `SyncFiles.read` refuses a file of other rules
  (`FileError.OTHER_KEYS`, SyncFileRoutes: 409). A computer or a file that names none is read as before.
- **The engine's comparison** (`SyncEngine.compare`) carries, beside its differences, its `kind` (`"computer"` or
  `"file"`), the parts the other side `holds`, the merged `base` and `kept` answers it compared against, the songs
  either side's songbooks `listed` (each songbook difference's document asked of the computer once,
  `Scope.listedOn`), each songbook difference's two documents (`songbooks`) and the indexes (`indexes`,
  `IndexWaiting`: below; a file's, each site whose newest read differs); its hash is of the differences unscoped.
  `documents` gives a unit's two documents (a file's none of a unit it left out or of a part it doesn't hold,
  `FileSource.says`).
- **The indexes a sync takes** (`SyncEngine.newerThere`, the index stage's rule and its comparison's): each site whose
  stamp in the computer's state is later than both kv `sync:index:<computer id>` (what the phone took of that computer
  last) and kv `index:merged` (core.index's `MergedIndexes`: each site's newest read of the whole exports the phone
  merged, read over each file as its merge read it, `Merged.newest`, a site dated after the merge's `notAfter` left
  out; written by a sync's own merge, a file's indexes, the site catalogues and an index import, the later kept), never
  by the phone's own newest, which its lookups' reads move. So a sync after the catalogues or a file of the computer's
  downloads only what the computer read since. The comparison lists those (`newer` "there") and each site whose pages
  Reads noted for the next push ("here"), a site of both twice, so the Sync sheet says what the Sync does: where
  sync_routes._waiting compares newest reads, the phone answers otherwise (vectors/web/sync_routes.jsonl's scene holds
  both records, so the two answers agree).
- **Only the part it doesn't hold** of each site taken (SyncEngine.merge): `POST /peer/index/newer` with core.index's
  `Have` document (the phone's record of each sitemap but its `checked_at`, and `since`, kv `sync:cut:<computer id>`,
  `Have.CUT_KEY`: the computer's own `exported_at` of the last partial export of the cut asked that the phone merged,
  recorded only when that time is within the merge's clock bound (below), kept apart from `sync:index:`, whose stamps the phone's own pushed pages move: a page the computer read meanwhile is
  later than the cut, so it comes whatever the push did); a computer that answers 404 or 405 (older) or 413 (a
  document too large) the whole, any other refusal the stage's failure. The document is held to Python's by
  vectors/index/have.jsonl (`IndexReplay.have`, byte for byte; tests/test_conformance_index.py feeds each to
  `read_have` and to an export of the same database, which leaves out every sitemap that has validators). Once merged, the file's META `partial` is checked to be the cut asked for
  (`Have.mismatch`: every site, its `since`, nothing left out the phone lacks) and no sitemap it left out held
  otherwise (`Merged.unheld`), else the stage fails in "… isn't the part asked for" and nothing is recorded (its merge
  lost no row); else `sync:index:` and `index:merged` (the file's newest, a part's no later than the whole's) move
  on, true as after a whole export: the phone holds every row the computer held as of it. `sync:cut:` moves on only
  for a partial export of the cut asked whose `exported_at` is no later than the merge's `notAfter`: never from a
  whole export (an older computer notes no arrivals, so rows it merged with old times before its update would fall
  below that cut; the first part after the update is uncut, once), nor past the bound (a row the merge passed over
  for being dated after it would fall below the cut).
- **A computer of another schema** (its state's `schema`, `PeerState.schema`, read as an integer, none else): none
  taken and none of the pages read here given (`SyncEngine.indexesSkipped`, the index stage skipped in
  `INDEXES_NEWER`'s or `INDEXES_OLDER`'s words before anything is downloaded or pushed, the notes kept), the
  comparison listing no index and saying why (`Comparison.indexesSkipped`, `indexes_skipped`, the sheet's Site
  indexes); a state with none (a computer older than the member) asked as before. A merge's refusal names its file
  ("The computer's index export", "The file": `namingFileAs`), never its copy's path, and no class name.
- **The pages the phone's lookups read** (Reads), pushed at the index stage's end (`POST /peer/index`): their notes
  forgotten only once the computer's request that merges them (its `caracole index merge`) ends done; kept when it ends
  otherwise (the stage failed, "… didn't merge them: its Journal entry N ended failed.") or still goes at the wait's
  end (10 minutes), for the next push, which a merge there takes to the same rows. Once done, each site's stamp there
  (`GET /api/sync/indexes`) that those pages alone explain (`SyncEngine.explained`: a time no later than the newest
  page pushed of it, the computer's stamp just before the push one the phone held) goes into kv `sync:index:<computer
  id>`, so the next sync downloads no site's whole index for the phone's own pages; a stamp later than them, or one the
  phone lacked before the push (its download failed), is the computer's own reading, which the next sync takes. A
  site's pages go only to a computer whose count names the site (`SyncEngine.given`, the count asked before the export,
  once a page is noted; a computer that can't count, none of `IndexExport.CROSSED_LATER`'s, iReal Pro's forum): an
  older one's `check_pages` refuses a file holding tables it doesn't know. Those pages' notes are forgotten with the
  rest: that computer reads its own.
- **iReal Pro's forum** (2026-12, docs/superpowers/specs/2026-12-06-ireal-pro-on-the-phone.md): its index crosses as
  every site's (`Sites`' `ireal`: `ireal_index` by sitemap, `ireal_threads` and `ireal_charts` by `read_at`, kv
  `ireal:sitemaps`, `ireal:index:complete_at`, `ireal:charts:keys`, `ireal:forums` each forum by its `read_at`;
  `IndexExport.PAGES`' `ireal`), its charts' keys made current after a merge (core.sites' `IRealIndex`, whole on a
  new phone's first merge: no `fresh_kv.json` record of it). A phone of 1.0.1 merges a file that lists it as a site it
  doesn't know (its other sites taken, the catalogues job saying it holds one this version doesn't read); this phone
  merges an older computer's file, which lists none, taking nothing of it (OldAndNewTest).
- **`apply(c, choices, prefer, parts, conflicts)`**: only the differences of `parts` are taken, given or left
  (`Scope.inScope`: a part left out is never read as a removal, a song a songbook lists comes along with the
  songbooks); Library unticked skips the mirror stage, Site indexes unticked the index stage, each saying so. No stage
  is added to a network sync. `Conflicts.ASK` refuses a conflict settled neither way before any change;
  `Conflicts.LEAVE`, the unattended sync's, leaves it (`UNSETTLED`) and never refuses.
- **Its stages say how far** (`Paced`): the index stage "The computer is copying its indexes…", "Downloading the
  computer's indexes · 120 of 274 MB" (`PeerClient.index`'s `onBytes`, by Content-Length; none, "· 3.4 MB so far"),
  the merge's `MergeProgress.words`, "Tidying the database…"; a file's "Copying the file's indexes out…" first. Its
  hooks take a words callback: `mirrorRefresh: suspend (address, say) -> Unit` (Assembly's: `MirrorSync.sync`'s
  progress, "120 of 640 pages") and `pagesFromFile: (SyncFile, taken, say) -> Unit` (`SyncFileRoutes.pagesFromFile`:
  `Mirror.takeLayer`'s `progress`, "12 of 40 pages kept").
- **A song's overrides entries** are rows of phone_overrides: one a table of `OverridesStore.SONG_TABLES`, and one of
  value `true` for each of `SONG_LISTS` that holds the song (`ignore`, `no_review`: `OverrideWriters.addIgnore`,
  `addNoReview`), re-keyed alike (`Rekey.rekeyOverrides`).
- **A song's overrides entries taken** are read back inside its unit's savepoint, as `put_song_entries` reads them, an
  entry the reader refuses leaving the unit in Python's words; a `[version]` kept by its key and a `[harmonica]`
  reading by the viewer's checks, which core reaches through `OverrideChecks` (the engine's `checks`: Assembly's
  `OVERRIDE_CHECKS`, `Versions.keyVersion` and `HarpTabs.checkSpec`).
- **What it says it did** (`SyncRoutes.said`, the job's Output's step of what it said, `Feed.SAID`): a sync's, pressed or
  unattended, and an import's units taken and given, a line each by name, from what it really did
  (`SyncOutcome.taken` and `given`: a unit left is said as left alone; a file gives none, its "keep mine" taking
  nothing), then its units left ("The Requests tab on the phone" above; SyncSaidReplayTest, SyncRoutesTest,
  SyncFileRoutesTest).
- **A removal beside its song** (peer_sync's rule): `Compare.answeredByItsSong` takes out of the take each
  `removed/` unit whose song is given (a sync) or kept (an import, its answer kept beside the song's); one whose
  song's difference is left is left `Take.SONG_HERE`, never counted taken. A song the take respells is given at its
  digest as the take ended (`Applied.respelledDigests`, measured in the take's write).
- **An import** (`compareFile`, then `apply` of its comparison) is a sync with a `.caracole` file (core.sync.file,
  peer_file.py's port: `SyncFiles`, `SyncFile`, `FileSource`, `FileError` in its words, vectors/sync/file.jsonl), in
  `FILE_STAGES` (check, take, mirror, agree, index): the file read and refused whole before anything changes (another
  format, songs keyed by other rules, this library's own export, one no newer than the last sync with its caracole,
  one that can't be read whole), compared within the parts it holds
  (a part it lacks is never read as a removal), taken from as from the computer, the units taken handed to the
  `pagesFromFile` hook, the agreement kept with the file's caracole at its `made` for the units it speaks for, each
  "keep mine" remembered (`SyncFiles.recordImport`), its indexes merged; it gives nothing back.
  - Its zip is read by `Zip`, CPython 3.14's zipfile by hand (the end records, zip64's too, the central directory,
    names in UTF-8 or cp437, each member's local header, its data stored or inflated, its CRC-32 at its end), never
    java.util.zip.ZipFile, which Android refuses at open for a name with `..` or a name twice (ZipPathValidator),
    where peer_file says which member is wrong: file.jsonl's zips made by hand hold it to Python's, on the device too.
  - Its JSON members are read as `json.loads(bytes)` reads them (`SyncFiles.json`: json.detect_encoding's UTF-8,
    UTF-16 or UTF-32, lone surrogates passed).
- **The report** (`SyncOutcome.report`, the sync redesign's §3.5): with whom (`with`: name, kind, address), when,
  its parts, and each index taken or given, its first table's rows (`TabCounts`) before and after, `new` (after −
  before) and `checked` (the rows of the sitemaps and listing pages its merge took, `Merged.checked`, index_transfer's
  `SiteMerge.checked`, by the statements' own counts: no scan), commands/peer.py's `_taken_entries` and
  `_give_indexes` alike: a taken one around its merge here; a given one on the computer (`GET /api/sync/indexes`,
  `PeerClient.indexes`) before the push and after its merge job, its `checked` null (that answer doesn't say it), none
  from a computer that doesn't count them. `checked` is the rows of the sitemaps taken, read new or not, for UG and
  the sitemap sites, and for LaCuerda's artist pages and search the rows inserted, new by construction. While it
  merges the computer's indexes or a file's, a site the phone held rows of says what is newer there and the rows
  checked (`MergeProgress.Updating(held, there)`, index_transfer.MergeWords' `held` and `there` alike, `peer sync`'s and
  `peer import`'s: "Ultimate Guitar · 3 sitemaps newer on the computer · 50,000 of 117,701 tabs checked", "… newer in
  the file …"), "Importing" kept for the catalogues and a site whose table was empty.
- A phone's own export writes the file `SyncFiles.export` makes (its indexes every site's whole, `IndexFile`, as
  `caracole index export` writes them, which SyncReplay compares with Python's as data; its pages through a
  `PageSource`, server/routes/sync/MirrorPages.kt: the mirror's and its layers' pages of each unit at the digest the
  phone holds, the computer's first, and for its start page the phone's own library page's data, every card it shows,
  `MirrorPages.startPage`, so that a song taken from a file opens its sheet on a phone the export goes on to).
- **A file's pages, a layer of the mirror** (mirror/Layers.kt, `Mirror.takeLayer`, the engine's `pagesFromFile`,
  `SyncFileRoutes.pagesFromFile`): an import keeps the pages its file held of the units it took, and the file's start
  page, in `mirror/layers/<the file's caracole's id>/` (a list and blobs, each checked by its SHA-256 as it is
  written; a page the file lacks or holds otherwise than listed leaves the layer as it was), one layer a caracole, the
  newest taken first; then every layer is cut to what `PhoneGate` still serves (a unit the phone changed or removed
  since loses its pages, a layer left with none goes).
  - `pageFor` serves the computer's page while its unit is as the phone holds it, else the newest layer's of that same
    unit at that path (never a page of another unit at a path the computer gives one), else the computer's answer; a
    layer's start page is never served, and the computer's mirror sync (`cleanUp`) never touches a layer.
  - A file is anyone's to make, so a layer serves no header the file gave (`LayerPolicy`): a kind caracole serves alone
    (a page, a PDF, text, JSON, a download; any other is never kept), caracole serve's Content-Type for it, the
    phone's `nosniff` and Referrer-Policy, and a page only in a sandbox (where the file's `sandbox` holds
    `allow-scripts` and `allow-downloads` alone, as viewer_csp's, a viewer's policy the phone writes, keeping of the
    file's only its scripts' and stylesheets' hashes, nothing loaded or connected to; else `LayerPolicy.NOTHING`, one
    that runs and loads nothing): never `allow-same-origin`, which would give a file's page the phone server's origin,
    its form token and every write. A unit's page is kept only right in its folder here (`PhoneGate.folderOf`: a
    song's `Artist/Title`, a songbook's `_songbooks/<folder>`). An export carries the layer's headers on, never the
    file's.
  - The phone's page makes every card of its songs itself (server/page's PhonePageData, library_page.song_cards'
    port, vectors/web/cards_full.jsonl), linking the pages of a song's folder `pageFor` serves, a layer's too, and
    saying what no sync carries (exports, a PDF's move, the sites' misses, a purchase) as the computer's card does
    for a song the computer listed a file of at the digest the phone holds. MirrorPageData's own cards (M2–M3's: a
    layer's card read as untrusted, `fromFile`, else the minimal card) are for a page with no library to make them of.
    Each card's key comes through viewer.sheet's `KeyMemo`; PageRoutes' `afterBuild`, after each page built (a refused
    one calls nothing), is the Phone's `KeyMemo.save` to `stateDir/cache/page/keys.json` (`Phone.KEY_MEMO`), which the
    next start's Phone loads, so the first page after a start estimates no sheet it estimated before.
  - The page's data but its `server` member is kept between requests (server/page's `KeptPage`, web/library_kept.py's
    twin: member by member as JSON text, `Inline.jsonText` and `jsonMembers`, the request's own `server` member put
    in where `LibraryPage.withServer` puts it, byte for byte the page built afresh; each song's `fetchable` kept with
    it, read through the Phone's `held` in the build's read, given with the fingerprint as one argument,
    `PageRoutes.Keeping`, and no longer in `controls()`), built again once the Phone's fingerprint moves
    (`Phone.pageFingerprint`, taken before the build, no database read): `Database.writeCount` (one more as each write
    block ends, committed or not: every job's, the sync's take, a restore, the catalogues' merge, a WorkManager pass, the
    overrides and the settings), caracole.sqlite's and its `-wal`'s identity, `JobQueue.ended` (a request that ran
    ended, never one queued or started: the page's `busy` and `jobs` are each request's), the mirror's list as read
    and its file's identity, its layers' (a sync's or an import's pages), the folder of the computer's recordings kept
    here, and every folder two deep in the library (each song's, each `_songbooks/<folder>`); after
    `KeptPage.KEPT_MILLIS` (five minutes) whatever it says. Missed for those five minutes at most, as caracole serve's
    are: a file edited in place in a folder whose time doesn't
    move, and a song's own audio file appearing or going (a card's `audio.here`, Cards' `file.isFile` of the song's
    `audioPath`), which no signal sees. One build at a time: a page asked during a build waits for it and takes its
    data. A page answered from the kept data builds nothing and calls no `afterBuild`, whose error is logged
    (`caracole.page`, a warning) and never fails the page built. `Phone.forgetPages()` drops every cache in memory a
    new process's first page would not have (the kept data, MirrorPageData's pages parsed and SitesTab's counts:
    `PhonePageData.forget`) and reads the key memo again from its file (the spec's call 9: the acceptance's measure of
    a first page). `JobQueue.changes` counts every save, for the page's token.
  - The page's data is kept across the app's starts too: each build is written in the background (the newest alone)
    to `stateDir/cache/page/library.kept` (`Phone.KEPT_PAGE`, `KeptFile`: a head of the format, the stamp, the body's
    SHA-256 and each member's name and length, then the members' texts; written beside it and moved into place),
    under the Phone's stamp (`Phone.pageStamp`: what survives a process of the fingerprint, from `SURVIVES` on:
    caracole.sqlite's identity, the mirror's list file and its layers', every folder two deep in the library; with the
    app's version, `PhoneDeps.build` (the version code and install time), `PagesDesign.VERSION` and the day). A
    process's first page, nothing kept in memory, reads it once (never again after `forget`) when its stamp is the
    Phone's, and builds nothing; a file cut short, changed (its digest), of another format or another stamp is never
    served: the page is built and written again. Such data isn't `vouched`: a write to the database alone after the
    last build, by a process Android then ended, moves no part of the stamp, nor does a recording got from the computer
    (its card's `here`; a start after a sheet's first Play would build the page before showing it). Its page says
    `server.check` (true, after `page`; so does a page served while the app's start goes on, `Phone.startLater` until
    `Phone.start` is over), and library.js asks `/jobs.json?page=1` once it is whole; `PageRoutes.token` then waits for
    the start
    (`START_WAIT_SECONDS`, 10 at most) and vouches (`KeptPage.vouch`: one build under the fingerprint of now, for data
    read from the file or built under a fingerprint a write has moved since). The token is of the kept data's `basis`:
    the fingerprint it was built under; data read from the file, that fingerprint marked `FROM_FILE`; a build or a
    vouch that found the same library (`KeptPage.sameLibrary`: every member but `UNSHOWN`'s, `generated` and the Sites
    tab's `sites`, which move with the clock and a lookup's requests) keeps the basis before it, so the page served
    stays current and isn't loaded again (a write of nothing the library shows meanwhile included: the app's own kv
    record of the catalogues' note, a lookup's request an hour ago, a phone with no computer's `generated`); that page
    shows its Sites tab and its time as served until it is next loaded, the data built being what is served next and
    written to the file. One that found another library takes its own, so the page loads again, once, and the page then
    served is vouched for (no `check`); a message the app said at its foot meanwhile is said again after that reload
    (library.js `reloadOnce`, message.js `carry`). A vouch that fails keeps nothing: the token
    moves, and the page loaded again is told why (a 503). `pages:design` is noted by `Phone.startLater` (before the
    server starts) or `Phone.start`, written only when it isn't yet or is taken there (`takeDesign`, below), so what
    the start does after the first page moves no fingerprint (StartupTest: a first start's page isn't loaded again).
  - The page's headers are caracole serve's (web/AGENTS.md, library_routes.py): PageRoutes sends `Cache-Control:
    private, no-cache` (`App.LIBRARY_CACHE`; every other answer keeps `COMMON_HEADERS`' `no-store`), which the app's
    back/forward cache restores the page under (never under `no-store`), and App gives such an answer its `ETag` of
    the bytes sent, after the phone's words (`App.keptByBrowser`: `PhoneWords.Speaker` reads facts at the clock's time,
    so the words are hashed with the page), and answers a GET or HEAD whose `If-None-Match` names it 304 with those two
    headers alone (vectors/web/library_page.json's `routes`, `/ 304`). The page says its token, `server.page`
    (`KeptPage.token` of the fingerprint it was served under and `JobQueue.changes`, read before `controls()`), and
    `/jobs.json?page=1` says the token of now (JobsRoutes' `pageToken`, `PageRoutes.token`). The token means what
    caracole serve's does (web/AGENTS.md), but for data read from the kept file (above): it moves with the Phone's
    fingerprint and `JobQueue.changes` alone, never
    as the kept page is built again after `KEPT_MILLIS` nor as `guitar`, `youtube`, `audio`, `behind`, the words or
    the badge change; `GET /jobs.json?page=1` answers `{"active":N,"jobs":[…],"page":"<16 hex>"}` and walks every
    folder two deep in the library, so a page asks it once as it is shown again, never in its poll. Its text is the
    fingerprint's `toString`: each element of `pageFingerprint` must print its value (`Same` prints its identity).
    A 304 from the phone carries `Content-Length: 0`: Ktor 3.3.3 writes it on any answer of no content
    (`BaseApplicationResponse.commitHeaders`), where caracole serve sends none; Chromium takes no length from a 304
    into the page it keeps (LocalServerTest pins it). The vector's `/ 304` record is App's (and WebApp's) headers,
    before either server adds its length.
    The accepted risk is caracole serve's (web/AGENTS.md): the page, its form token in it, may sit in the WebView's
    HTTP cache, in the app's private data.
  - The page's Sites tab is the phone's own, with a mirror or none (server/page's `SitesTab`, sites.py's `sites_data`
    ported: vectors/web/sites_tab.jsonl, `SitesReplay`, run with `Side.COMPUTER`, sites.py's words; each site's words
    that are no record's from data/caracole/page/sites.json): each catalogue as the phone's tables hold it, its kept
    counts in memory by sites.py's stamp of its records (kv `sites:counts` is the computer's writer's), what the
    phone's own cards keep, its status from the phone's health records, never the computer's. `Side.PHONE` adds what
    is the phone's alone (SitesTabTest): no run, each site's `lookups` (Pace.requestsToday, Pace.lookupRequestsUsed of
    `lookup_per_hour`) and the head's, each catalogue's `fresh` (ListedIndexes.newestBySite), a lookup's pace, YouTube
    off by Phone.youtubeProblem's reasons, and the phone's own words (PhoneWords' `siteOff`, `siteKeepsBlocking`:
    a switch is the computer's, taken at a sync; `cataloguing`: "No catalogue" or "In part" where sites.py says
    "Cataloguing", a phone holding what a sync or the download gave it).
  - Layers are kept until a unit changes or the app's data is cleared; `storageBytes` counts them.
- **Export and Import a file** (server/routes/SyncFileRoutes.kt, web/sync_file_routes.py's routes on the phone:
  `GET /api/sync/sizes`, `POST /sync/export`, `GET /api/sync/export`, `POST /sync/import/open`, `/part`, `/compare`,
  `/drop`; vectors/web/sync_file_routes.jsonl, `WebReplay.syncFileRoutes`, area `web`):
  - an export (`routes/sync/Exports.kt`) is made through the database's writer (its indexes' attached file) into
    `stateDir/cache/peer/export-<16 hex>.caracole` (0700, 0600), one at a time, and sent once: taken out of the
    exports' names, its name deleted as the server opens it (`Body.FromFile`'s `once`, `open()`), one never asked for
    swept an hour after, one taken that no server opened 10 minutes after, and every one an earlier start left cleared
    as the phone starts (`Exports.clear`); a HEAD is 405;
  - an import's file (`routes/sync/Imports.kt`, peer_import.py's) is staged part by part in
    `stateDir/peer/import-<16 hex>/` (0700: `file.caracole`, `open.json`, 0600), one at a time, each hold the job's
    or a comparison's alone (one process: an in-process hold, no flock), let go as another is opened once whole or
    stopped, dropped by the page's Cancel, swept an hour after;
  - its comparison is the engine's `compareFile`, answered as `POST /sync/compare`'s (`peer.kind` `"file"`, its
    `made`, no address, the indexes it read more recently alone); SyncRoutes' `POST /sync/apply` hands a file's
    comparison to it (`SyncRoutes.files`, `FileSyncs`), which compares the file again and queues the import: kind
    `sync` under `import:<id>`, "Sync with a file from <name>", `FILE_STAGES`, the folder deleted once it ends;
  - the phone's App reads a `json` or `bytes` route's body as web/app.py does (`Route.body`, `DocumentAnswer`: the form
    token in its header, its content type, its limit, JSON by PyJson.loads); the routes declare Python's kinds and
    limits (the vectors' `limits`).
  - Where the phone answers otherwise: `indexes` of `GET /api/sync/sizes` is null, its bundled SQLite having no
    dbstat (peer_file.indexes_size's None), and an index export's comparison names no index newer in it.
- What the phone says otherwise: the report leaves out a site whose merge moved its progress records alone (no row
  taken, its count the same), as IndexTransfer's `Merged` says what changed of the merge whole (`SyncEngine.taken`).

### :viewer

- Its assets and data, `ViewerAssets` and `ViewerData`, and music theory (theory):
  - `viewer.theory` is viewer/theory.py (`Chord`, `Key`, `Theory`, Python's parameter names), its tables and
    patterns read from `data/caracole/viewer/theory.json`, which tests/test_conformance_viewer_theory.py writes from
    the module, never retyped; `Chord` a class with a data class's members, so that its `tones` are a frozen copy as
    Python's frozenset is, and every list handed out a copy (TheoryTest mutates them).
  - `ViewerAssets` reads viewer/'s files as page.py does (strict UTF-8) and names each page kind's (`Page`, held by
    vectors/viewer/theory_assets.jsonl); `ViewerData.table(module)` reads `data/caracole/viewer/<module>.json`
    (viewer_corpus.py `data_json`'s format), which shares its classpath folder with viewer/'s assets: no module's
    data is named `voicings*.json`.
  - tests/helpers/viewer_corpus.py is the seeded inputs every M5 generator reads (its docstring), the same in every
    process; an edit there regenerates the corpus (tests/test_viewer_theory.py's literals are frozen in
    tests/conformance/inputs/, as the sheet's).
- A sheet read, ChordPro and a song's key (sheet-keys): `viewer.sheet`'s `Sheets` (viewer/sheet.py: `parse`,
  `directive`, `written`, `isLegend`, `isLegendLine`, `preambleSection`, `splitPreamble`, `bars`), `SheetView`
  (page.py's reading functions that hold no HTML, below the page, so that a version's and the harp's reading need no
  page: `shown`, `drawnLines`, `writtenTexts`, `peek`, `places`, `played`, `songKey` and `viewerKey`, `givenShapes`
  and `shapesOf`), `ChordPro` (chordpro.py, with render.py's `chordProText`, `asLatin` and `needsFontFile` and
  ug/page.py's `decodeTwice`) and `MusicKeys` (keys.py: `sheetKey`, `sheetKeys`, `songKey` and `letterAlone` over the
  phone's `files` and `versions` as core.library reads them, `Kept.keptFiles` and `Versions.get`, each file read only
  as a regular file, never through a link; `SongKey`). A sheet's key is kept by what it is read from (`KeyMemo`,
  keys.py's `_memo`: `KeyMemo.SIZE` 8,192, the oldest dropped first; a human sheet's by its version, sheet.json's
  version, the tab's `tonality_name` and sheet.json's `identity`, its `fileKey()`, size and mtime in ns with no link
  followed; an auto sheet's by its version and its text file's identity), the same answer as a fresh reading
  (KeyMemoTest), and kept across the app's starts: `load` as the Phone is made and `save` after a library page build
  that added to it, `stateDir/cache/page/keys.json` under the app's version (`PhoneDeps.version`, a debug build's
  commit in it), written through Kept.writeAtomic; a file of another version, cut short or of another shape loads
  as nothing, whole.
  - Their constants and patterns exported from the modules by tests/test_conformance_viewer_sheet.py into
    data/caracole/viewer/sheet.json, a member a module, never retyped; Python's lines, whitespace and lengths
    throughout (str.splitlines, str.isspace, code points, a chord's column a display column), never Kotlin's trim or
    lines.
  - Every answer held by vectors/viewer/sheet, chordpro and musickeys (`SheetReplay`, the `sheet` area), a sheet's
    derived lists by their digest; estimate_key's sums Python's (`Py.fsum`), its correlation compared to the bit.
  - Their inputs include the string literals of tests/test_viewer_sheet.py, test_viewer_preamble.py,
    test_chordpro.py and test_keys.py as they were on 2026-12-18 (`SHEET_LITERALS`, `CHORDPRO_LITERALS`,
    `KEYS_LITERALS`), frozen in tests/conformance/inputs/: an edit to those tests moves no vector, and a case is
    added to the input file by hand.
  - Where Kotlin holds less than Python: a `{capo}` or a sheet.json capo past an Int is none; and as in Python, a
    solfège name sre's IGNORECASE reads but no table holds (`[ch]ſol[/ch]`) raises.
- Voicings, instruments, the harmonica and the winds (shapes-harp-winds): `viewer.shapes`' `Voicings` (chords-db's
  fingerings from viewer/'s own voicings.json and voicings-ukulele.json, a legend's and a `{define}`'s shapes,
  `voicingKeys`, `sheetShapes`) and `Instruments` (`INSTRUMENTS`, easy keys, each one's shapes of a chord, a page's
  `voicings` and `instruments`), `viewer.harp`'s `Harp` (the layout, the chords a harp plays, the ranking in one
  place, the tables, `holeNote`, `holeTables`), `viewer.winds`' `Winds` (the whistles' chart too, `whistleFingerings`,
  `whistleNote`) and `viewer.handpan`'s `Handpan` (`staticData`, the page's `winds.pans`, handed on as read, every
  number an integer; `name`). An instrument's `layout`, `variants` and `variant` (`Instruments.variantOf`, `named`,
  `variantsData`, `easyNames`) are instruments.json's; a version's and a setting's `variant` (`Versions.playedWords`,
  `settingProblem`), the songbooks' (`Songbooks`, `SongbookStore`, the runner's `--variant`, the routes and the
  section) and the take's (`Take.settingProblem`'s `VARIANTS`) follow Python's.
  - Their constants exported from the modules by tests/test_conformance_viewer_shapes.py: data/caracole/viewer/
    instruments.json (voicings.py's patterns too, viewer/voicings.json being chords-db's), harp.json (harmony's
    pentatonic boxes too), winds.json (harmony's `_BASS_DEGREES` too: a chord's tones in harmony's order) and
    handpan.json (its `PANS`).
  - Every answer held by vectors/viewer/voicings, instruments, harp_* and winds (`ShapesReplay`, the `shapes` area),
    a page's objects in Python's order too (a kept answer's `sha256`).
- Pinyin with tones, OpenCC and hanzi (chinese):
  - core.pinyin's data is pypinyin's in Style.TONE alone (data/caracole/pinyin/, `symbols.txt` its tone marks):
    `Pinyin.lazyPinyin(text, errors, style)` (`DEFAULT`, `IGNORE`, `EMPTY_EACH`; `TONE`, `NORMAL`), NORMAL derived as
    pypinyin's `to_normal` (`Pinyin.normal`), which M1's NORMAL vectors guard, vectors/pinyin/tone.jsonl the TONE.
  - `viewer.chinese.OpenCC` is OpenCC's algorithm as hanzi.py runs `t2s`, `tw2s` and `s2tw` without tofu-risk
    dictionaries: normalization, mmseg, the chain, groups by `short_circuit` and `union`, an IDS written whole, a
    segment ending at a NUL. Its configs are the package's as shipped (data/caracole/hanzi/opencc.json, with
    `opencc.__version__`, 1.4.0) and its dictionaries the package's opencc_dict dumps (`hanzi/<Name>.txt`): an OpenCC
    bump regenerates them, and OpenCCTest names the version it ports.
  - `Hanzi` and `ViewerPinyin` are hanzi.py's and pinyin.py's, in code points (pinyin.py's constants from
    `viewer/pinyin.json`); hanzi.py's `chordpro` is the computer's PDFs' alone. tests/test_conformance_viewer_chinese.py
    writes their data and vectors (viewer/opencc, hanzi, pinyin_page), each also read back from the data alone.
- Harmony (harmony): `viewer.harmony.Harmony`, harmony.py's chord half: `numeral` (`Numeral.text`), `relation`,
  `family`, `explain` (the numeral's tooltip line), `glossary`, `chordTones`, `soloScale`, `keyScale`, `pentatonic`
  and `goesTo` (`_goes_to`), each read as `_read` reads the chord with the one it goes to (`HarmonyChords`, function for
  function, its words harmony.py's own), its tables harmony.py's exported to data/caracole/viewer/harmony.json
  (tests/test_conformance_viewer_harmony.py, `vectors/viewer/harmony_chords.jsonl`, HarmonyReplay); its progressions
  and tables (harmony-progressions):
  - `progressions`, `progressionKey`, `nameOf`, `readTyped` (each of a list or of a string typed) and `catalogue`
    (`catalogue_keys`), `HarmonyProgressions` function for function (`_fold`, `_passes`, `_varies`, `_whole`, `_rows`,
    `_contained`, `_ending`, public for the replay), CATALOGUE, `_LOOPS` and its other tables and patterns exported to
    harmony.json too, a key's turn chosen by code point as Python compares str;
  - `HarmonyTables.tables`, harmony_tables.py's, each object in Python's insertion order (a chord's reading the one most
    of its places have, the first seen in a tie), so that `PyJson.dumps` writes `json.dumps`' bytes;
  - `vectors/viewer/harmony_progressions.jsonl` and `harmony_tables.jsonl` (a table's members by their SHA-256, a few
    kept whole);
  - `progressions(sections, key, keys)`: the i-th section read in `keys[i]` where given (a lifted part, a section in
    its own key).
- The key reader (harmony-read): `viewer.harmony.KeyReader`, viewer/keyread.py function for function (`read`,
  `readFlat`, `findLifts`, `sectionKeys`; `KeyReading`, `Lift`), weights `Long` (1 a chord, an auto sheet's
  milliseconds as `floor(seconds * 1000 + 0.5)`), its constants harmony.json's `keyread`; `Theory.estimateKey` and
  `MusicKeys.estimateWeighted` read through `readFlat`, and `Progressions.sheetProgressions` through `read` (the
  record's `lift`, `in`, `blues`, `uncertain` and the human sheet's `provider`). Its answers are
  `vectors/harmony/keyread.jsonl` (tests/test_conformance_harmony_read.py, HarmonyReadReplay, KeyReaderTest).
- A sheet's sections by their labels (harmony-read): `viewer.harmony.Sections`, viewer/sections.py function for
  function (`sectionKind`, `sectionNumber`, `fillFrom`, `songForm`, `plays`), a label folded with core's
  `Normalize.fold` and cut with ASCII tests alone, its tables harmony.json's `sections` (`_FOLDED`, the synonyms
  folded and cut, `_TIMES` and `_REPEATS` the words that make a number a repeat's; a number past a Long reads as
  `Long.MAX_VALUE`, as sections.py's does); `Progressions.sheetProgressions` keeps a section's
  `kind`, fills a chordless one by its label (`filled`) and keeps the sheet's `form`, as progressions.py does, and a
  record an older caracole wrote without them reads as before and gains them at its next `record`. Its answers are
  `vectors/harmony/sections.jsonl` (HarmonyReadReplay, SectionsTest).
- A section's harmonic colours (harmony-read): `viewer.harmony.Colours`, viewer/colours.py function for function
  (`of(sections, key, uncertain, auto, ireal, bass)` over the record's `sections` as JSON, a record of odd types read
  as no colours, never raising), its rules and tables harmony.json's `colours`; chords compared through
  `HarmonyProgressions`' `token`, `merged`, `closed` and `fits`, a section's own key's mode word through core's
  `Py.split` and `PyUnicode.lower`. `CHIPS` and `STRUCK` are read from harmony.json (colour_shares.json's dry run
  and precision check, the computer's: colours.py's `_chips` is unported); no caller passes `bass` yet, so lament and
  pedal never fire, as on the computer. Its answers are `vectors/harmony/colours.jsonl` (HarmonyReadReplay,
  ColoursTest).
- A sheet's versions and progressions (version-progressions): `viewer.version`'s `Versions`, viewer/version.py's page
  side function for function, and render.py's `own_version` (`ownVersion`); `apply_version`, a sheet's ChordPro for
  chordpro's PDF of a version, is the computer's alone.
  - `fromQuery` and `query`, a version as the viewer's address reads and writes it (Python's parse_qsl, JavaScript's
    Number(), URLSearchParams' bytes); `playedKey`, `forInstrument`, `label` and `playedLabel`; `settingProblem` in
    Python's words and reprs, of any value a form or a file gives; `inSetting`; `keyVersion` (an
    IllegalArgumentException with key_version's words, which `Overrides.read` and `OverrideWriters.addVersion` take as
    their check), `inKey`, `entry` and `KeyVersion.query` and `label`, byte for byte, as `[version]` is in a song's
    sync unit.
  - `viewer.progressions`' `Progressions`, progressions.py's: `record` (kv `render:progressions:<song id>`, json.dumps'
    text, written only when what json.loads reads there changed), `forget`, `library`, `read`, `songsWith` (the
    library's keys as they are: it re-keys none), `catalogue`, `label`, `keyWords`, which /api/search's `progression`
    reads (Found.kt).
  - Each section's part, to the byte: `at` (`SheetView.sectionPlaces`, page.section_places: its place among the
    page's sections, none for the notes before the song) and `part` (`SheetView.partNames`, from `Sections.partNames`),
    read from the text the page is drawn from (SongPass's `pages()` and `facts()` alike: an auto sheet's from a video
    without its credit's line), as render.py reads it.
  - The lean record, to the byte: a section's `steps` (`sectionSteps`), `tonic` (`sectionTonic`) and `colours`
    (`Colours.of`), and the record's `heard` for an auto sheet (`record(…, auto)`, SongPass's primary sheet when it is
    the auto one); `library`'s items `{key, plays, steps, parts, colours}`; `colours` (library_colours: a card's chips,
    Cards.kt, the computer's card's whenever the phone's record holds no chip: no record, or one with none);
    `libraryParts` (library_parts, from the record's progressions alone, `searchable`: a card's `colourParts` and
    `partCount`, Cards.kt; the computer's card's only where the card's `progressions` are the computer's too, its
    `partCount` an integer alone, else absent; a part's `at` read as Python's whole number, past a Long and `-0` as 0)
    and `songsWithColour` (any colour recorded, its `uncertain`). A
    record Milestone 3's or 4's code wrote, with none of them or odd types in them, reads as no steps and no colours
    and gains them at the next `record`. The page's `colours` and `noChip` tables are the app's own
    (data/caracole/page/empty_library.json, from colours_table and colours_not_chips: PhonePageData puts them after
    `catalogue`, whatever the mirror's computer wrote), and MirrorPageData takes a file's card's `colours` as texts.
  - Their constants and patterns exported to data/caracole/viewer/version.json (`version` and `progressions`) by
    tests/test_conformance_viewer_version.py, which writes vectors/viewer/version.jsonl and progressions.jsonl
    (`VersionReplay`, the `version` area), a batch's answers by a 16-digit digest where the viewer area is short of
    room.
  - Where Kotlin holds less than Python: a chord's index, a shape's number or a swap's root or bass past an Int, in an
    address, is dropped, and a record's song id past a Long is none.
- A harmonica tab read (harptab-read): `viewer.harptab`, harptab.py's reading half, Q for Q:
  - `Notation`, `Symbol` and the presets as data (data/caracole/viewer/harptab.json, every constant and pattern of
    harptab.py, written by tests/test_conformance_viewer_harptab.py), each notation compiled at run time into its
    tokenizer (`Tokens`, `_alt`'s order and `re.escape`'s rules, through core.py.PyRegex);
  - `HarpTabs.scan` and its passes (Scanner.kt), its columns Python's code points (`Group.col`, `digit`, `end`), the
    text UTF-16 while it runs; a notation that folds reads a symbol as its tokenizer's IGNORECASE does
    (`Notation.meaning`: an "ı" or an "İ" is its "i", `PyRegex.ignoreCase`); the legends (`legend`, `meaning`,
    `entry`); the candidates, `weighed` (Python's builtin sum, Py.fsum), `read` and `readings`; a pin's `checkSpec`
    (Python's words and its reprs), `pinned` and `specOf`; `said`, `Reading.standard`; Python's `expandtabs`,
    `swapcase` (a capital sigma by its context) and `_fold_accents` (`HarpTabText`).
  - `Scan`, `Reading`, `Prepared` and `Weighed` are the seam harptab-layout builds `parse` on.
  - `HarptabReplay` (area `harptab`) replays vectors/viewer/harptab_read.jsonl: each fixture tab, the tests' literals
    and drawn tabs in every notation, their candidates, scores, scans (whole or by digest), readings and pins, each
    pin's tab read as it says (`read(notation=)`).
- A harmonica tab laid out (harptab-layout): `HarpTabs.parse`, harptab.py's layout half, giving Python's `Tab`:
  - Layout.kt: each line's kind, the tabber's notes, the sections, a row's words under it or above it (`above`), a
    section's name beside a row or sung (`isLabel(besideRow=)`), prose and later verses, `namedKey`, `Row.trusted`,
    `Tab.readable` and `missed`;
  - Align.kt: `syllableStarts` and `align`, which answers the row with its parts (Python's sets them in place), the
    cuts weighed as `_cuts` weighs them (`math.comb` exact, the costs summed as Python's builtin sum, Py.fsum), every
    column a code point;
  - `HarptabReplay` replays vectors/viewer/harptab_layout.jsonl too: each tab of harptab_read's records and drawn
    ones, parsed and read as another reading's pin says (layout/'s small tabs whole, the rest by digest, for the
    viewer's budget), its rows' parts as lengths, its lines and words, `align` on drawn rows, and `_cuts` on drawn
    words, on ties that each of its numbers decides (`TIED_CUTS`) and on MAX_CUTS's edges.
- The sheet page (pages): `viewer.pages.SheetPage` is viewer/page.py's builder, byte for byte: `build(ViewerInputs)`
  writes `build_viewer`'s page (the data's members in Python's order, `names` kept in its place; the policy of each
  inlined file's hash, `ViewerAssets.Page.SHEET`), `viewerCsp` its header, and the frame book.py and harptab_page.py
  reuse, under Python's names (`page`, `readSong`, `songHtml`, `sheetHtml`, `preambleHtml`, `sectionHtml`, `factsHtml`,
  `footer`, `namesTable`, `zhAttr`, `artistLine`, `pdfLine`, `words`, `CONTROLS`, `LIBRARY_PAGE`).
  - What a sheet says of itself in its head's facts (`PageHtml.factsHtml` and `sheetFacts`, page.py's `facts_html`
    and `sheet_facts`: src/caracole/viewer/AGENTS.md) is built from page.json's `_TEMPO_FACT`, `_MODEL_FACT` and
    `_VIDEO_FACT`: the tempo the notes state (`SheetView.notedTempo`), whose line `SheetView.shown` leaves out of the
    notes, the model that heard an auto sheet's chords (`ViewerInputs.model`, which `Sources.auto` reads from the
    version's raw with `SheetHalf.chordModel`, autochords.json's `MODEL` and `MODEL_WORDS`: never a name typed in
    Kotlin), and the video's place.
  - `build` takes the song's `timed` lyrics (`ViewerInputs.timed`, Lyrics.syncedLines' `(seconds, text)`) and puts
    their match to the lines it draws (`SheetView.drawnLines`) last in its data, `sung`, `[ms, n or null]` each:
    `viewer.sung.Sung` is sung.py's (`lineKey`: Normalize.romanize then `nameWords`; `lines`: the longest monotone
    match by Fuzz.ratio, a time PyFormat.roundHalfEven's), its numbers page.json's `sung` (`PageConstants.SUNG_*`).
  - And an auto sheet's `heard` (`ViewerInputs.heard`, a `Heard`, and `.shift`, its lyrics' shift), before `sung`:
    `Sung.heardChords` of `AutoSheet.snapToBeats`, sung.py's `heard_chords` (each chord's start on the lyrics' clock
    and its index among the sheet's chords as written), which the page's ♪ plays along with the song; SongPass's
    auto sheet gives them from its version's raw (`Sources.heardOf`, `Sources.shiftOf`: sheet.heard_of and
    render._shift_of). With them its chart rows are timed bar by bar into `sung` (`SheetPage.chartTiming`, page.py's
    `chart_timing`: `AutoSheet.chartRows` over the timed lines plus the shift, `Py.round` to the millisecond, then
    over none, held to `SheetView.drawn`'s `ChordRow`s as `Sheets.written` writes them; `Sung.chartLines`, sung.py's
    `chart_lines`; the corpus's `chart_lines` records in pages_parts.jsonl and the `laid:` pages).
  - Its HTML and constants are page.py's, data/caracole/viewer/page.json, which tests/test_conformance_viewer_pages.py
    writes from the module (`_CONTROLS`, `_SHEET_CONTROLS`, `_VERSIONS`…, chords-db's notice, `_META_POLICY` run over
    a page's bytes read as Latin-1); its icon page/icon.json's; `build_version` is Python's alone.
  - `PagesReplay` (area `pages`): vectors/viewer/pages_parts.jsonl (the frame, function by function, and sung.py's
    `line_key`, `sung_lines` and `heard_chords`, SungTest its cases by hand), pages-1.jsonl to pages-6.jsonl (every corpus sheet's
    page with every option, as digests: the page, its body, each data member, its names) and page_whole.json (a small
    page whole, masked: the files it inlines by their marks).
  - A page record is the generator's `page_out` and `PagesReplay.out`: `masked`, the SHA-256 of the page masked
    (`ViewerMasked`), `body`
    and `names` as their SHA-256's first 16 hex digits, `data` one string of `member=digest` in the data's order (8 hex
    digits each), so that it pins the members' order too; another lane's page records take that shape.
  - A row of bars looks as on the computer (the owner's ask of 2026-12-18, src/caracole/viewer/AGENTS.md, "Bars"):
    even beat slots, every bar of a section as wide as its widest, a written line's bars on one row of the phone
    where they can be, and the closer lines and sections. All of it is viewer.css's and viewer.js's (`barWidths`),
    the files the phone's page inlines; nothing of it is Kotlin's but the cells' markup, a child a beat
    (`PageHtml.barsHtml`; SheetPageTest holds both). No device class opens a sheet with bars: the look is held in
    Chromium at a phone's size (tests/test_viewer_lines.py).
  - Printed, every viewer page is in the light palette with a 15 mm margin: viewer.css's dark palette is the screen's
    alone, under `@media screen`, both for the system's dark (`:root:not([data-theme="light"])`) and for Dark chosen (`:root[data-theme="dark"]`, written twice: test_viewer_theme.py), `@media print` sets `color-scheme: light` and `@page`
    the margin, which Android's print framework gives a WebView's page none of.
- A harmonica tab's page (harmonica-page): `viewer.pages.HarmonicaPage`, harptab_page.py's builder, byte for byte:
  `build` writes `build_harmonica_viewer`'s page on SheetPage's frame (`page`, `namesTable`, `isChinese`, `zhAttr`,
  `artistLine`, `words`, `LIBRARY_PAGE`, PageConstants' `VERSIONS` and `VERSION_LIST`; `ViewerAssets.Page.HARMONICA`),
  its data's members in Python's order (`groups` and `rows` filled as the tab is written, `versions` and `kinds` after
  `overlay`, SongPass's `renderHarmonica` passing them as render.py does), and its parts under Python's names (`overlayData`, `harpLines`, `readAs`, `footer`, `a`); and
  `viewer.harpfit.HarpFit`, harpfit.py: `pitch`, `words`, `sheetLines`, `recordFit` (PySequence.SequenceMatcher, the
  fits by share then harp), `choose` and `Choice.tabsHarp`, and render.py's `_tab_harps` as `tabHarps` (each
  `HarmonicaTab` a kept tab as render.py reads it; one it can't read, a refused pin among them, gives no harp), the
  harps a sheet's viewers start on (`harpTabs`).
  - Its constants are data/caracole/viewer/harmonica_page.json (harpfit.py's, and harptab_page.py's `_BAR`,
    `_BAR_RAW`, `_PILL`, `_SAID`…), written by tests/test_conformance_viewer_harmonica.py; its numbers as Python
    writes them (`round(q, 2)` a PyJson float; `{share:.0%}`, `{views/1000:.0f}k`, `{views/1e6:.1f}M`,
    `{rating:.1f}★` and `({q:.2f})` through PyFormat), a fact counted only where Python's `isinstance` takes it.
  - `HarmonicaPageReplay` (area `harmonica-page`): vectors/viewer/harpfit.jsonl (pitch, words, a sheet's sung lines,
    each tab's fit and choices, `_tab_harps`), harmonica_pages.jsonl (the parts, and every page as digests: the page,
    its header, tab, foot and bar, each data member, the overlay's two) and harmonica_pages_whole.jsonl (a small page
    whole, the files it inlines by name); the texts that are no fixture in harpfit_texts.jsonl.
- An auto sheet laid out (autochords-sheet): `viewer.autochords`, autochords/merge.py and align.py, function for
  function, the sheet's text byte for byte:
  - `Lrc.parse` and `parseWords` (`LrcLine`, `WordStart`) are merge.py's own LRC reader (`parse_lrc`,
    `parse_lrc_words`), never core's LyricsFiles (lyrics.py's): its patterns through PyRegex, a stamp's numbers
    `int()` and `float()` of any script's digits (PyInt, PyFloat), int()'s ValueError and a float's OverflowError
    raised as Python raises them;
  - `AutoSheet` (`build`, `snapToBeats`, `youtubeCredit`, `withPlainLyrics`, which PlainLyrics calls, `tempo`, merge.tempo,
    the song's tempo the sheet's head says, SheetHalf's `tempoLine`; internal,
    the vectors' too, `beatGrid`, `barStarts`, `wordStart`, `onWords`, `chordLine`): Python's `round`, `int()`, `statistics.median`, `bisect`, `max` and `min`
    (the first of those tied) and stable sorts by `<` (0.0 and -0.0 tied); lengths and indexes in code points, a chord
    line's columns ChordPro.displayColumns', a word's letters PyUnicode.category's;
  - `Align` (`lyricsOffset`, `Alignment`, `shiftedLrc`; internal `scored`, every candidate's `Fit` before rounding):
    `statistics.fmean` math.fsum's (`Py.mathFsum`, CPython's partials), the builtin sum `Py.fsum`, `why` and the
    stamps PyFormat's, float `divmod` CPython's, a stamp's minutes unbounded;
  - `ChordSegment`'s one home: `:autochords` names it by a typealias (it depends on `:viewer`, never the other way);
  - both modules' constants and patterns are data/caracole/viewer/autochords.json; tests/test_conformance_autochords.py
    writes it and vectors/autochords-sheet/merge.jsonl and align.jsonl (the tests' own calls, both test files'
    literals, characters past the BMP, round()'s ties, seeded hearings, each alignment's fits by digest,
    `math.fsum`), which `AutochordsReplay` (area `autochords-sheet`) replays.
- The sheet half and its re-lay (autochords-sheet): `viewer.autochords`' `Heard`, `SheetHalf` and `Relay`,
  autochords/sheet.py and sheet_lyrics.py's re-lay, so a sheet made on either device re-lays the same on both:
  - `Heard` (sheet.Heard, its one home: `:autochords` and `:ml` name it by a typealias; `duration` null where the file
    names none): `record` and `json` heard_record's, each float as Python's repr (PyJson.float), `read` and `of`
    read_heard's, as strict (an object; `contract` a number equal to 1, never a bool; `duration` there; chords
    `[number, number, text]`; a number an int or a float, NaN and the infinities as json.loads reads them, never a bool,
    a text or an int no float holds), anything else an IllegalArgumentException; the chords COMMON names, as stored;
  - `SheetHalf` (`make`: make_sheet, the song's stored lyrics given; `raw`: raw_of, its members in raw_of's order, the
    side's `Maker` given; `syncedFor`, `Timed.note`, `syncedKey`, `songLyricsKey`, `widerLines`), its constants
    sheet.py's and transcript.py's (autochords.json's `sheet`, `transcript`);
  - `Relay` (`due`: relay_due's reasons word for word; `relay`, RELAY_KEEPS kept; `relaysHere`, `madeByAnother` by kv
    `sync:id`, `notedIn`, `notedOf` over transcript.py's kv as the computer reads it; `onto`: relay_onto_sheets, one
    query for its candidates, no file read for a sheet not due, the raw and the sheet in one savepoint, info.json
    after, an unreadable `heard` left as it is; `Relayed`: the songs re-laid and those that failed, with why, as
    PhoneRender words a song's failure, a bug's "a bug in caracole: …"), every constant read from the data;
  - tests/test_conformance_autochords.py writes vectors/autochords-sheet/sheet.jsonl (make_sheet and raw_of over named
    hearings, float corners among them, × lyrics of each kind, Chinese, past the BMP, a YouTube credit, a transcript,
    nothing sung, three makers; read_heard's every refusal; relay_due's every reason and relay over raws make_sheet
    wrote; relays_here, made_by_another, Timed.note) and relay.jsonl (relay_onto_sheets over a library, three steps,
    the last writing nothing): `AutochordsReplay.sheet` and `relay`, SheetHalfTest and RelayTest.
- The phone's own pages, `PhoneRender` (phone-render): render.py's page path with no PDF, for the songs no mirror
  page serves at their unit's digest (`owed`: kv `render:<id>:phone`'s `unit` and `build` not now's), each pass
  render_all's for the song (`SongPass`: the kept versions' pages, each sheet's .cho and page, an auto sheet's beside
  the human one with no export and none of its shapes and swaps, the harmonica tabs' pages whatever came of the
  sheets, with HarpFit.tabHarps, a viewer's `guitar` from GuitarFiles, inbox.guitar_files' port, and its `kinds`,
  `_kinds_data`'s, each source's name from `page/empty_library.json`'s `icons`, `PhoneRender.sourceName`, and the
  song's timed lyrics, `_timed_lyrics`' read once a song, `lyricsFromJson` then `Lyrics.syncedLines`, none for lyrics
  it can't read, given every page of its sheets and versions), after
  `PlainLyrics` (sheet_lyrics.py, a sheet that keeps no `heard` alone), then `Relay.onto` (render_all's order:
  whoever made the sheet, whether the mirror serves the song or not, as phone_render.py's reference does; a re-lay
  moves the song's unit, its pages then the phone's; a song whose re-lay failed is in `RenderStats.failed`, its pages
  made from the sheet it has; both counted in `RenderStats.given`, render.RenderStats'), and `OwnVersions`
  (own_versions_upgraded); render.jsonl's `relaid` case holds each auto version's raw text by digest, so a phone that
  puts plain lyrics on a heard sheet fails it. Two differences, on purpose: the phone has no log, so a re-lay that
  failed by IO or a `SharedFolder` is in `RenderStats.failed` too (Python's `errors` holds bugs alone, the rest
  logged), and the lookup's pdf stage then says "failed" in the re-lay's words, its pages made (get.py says "made":
  its `render_all` passes no `errors=`); a song the mirror serves gets its
  progressions, script and info.json alone, the phone's own pages of it forgotten.
  - `WrittenPages`: kv `render:files:<id>` as render.py records it, each entry's `unit` the song unit's digest it was
    made at (Units.digestOf: an entry no pass wrote or found as written keeps its own); kv `render:<id>:phone`
    (`unit`, `build`, `script`, which `chineseSongs` reads for the cards, the phone making no PDF record); a songbook's
    kv `songbook:<folder>`.
  - `InfoJson` is library.write_info, its `render` null whatever kv `render:<id>` holds; `RenderBuild` is the app's
    version and, on the phone, the APK's `classes*.dex` and `caracole/` entries by name, size and CRC-32, so every
    APK whose code or tables changed makes the pages again (elsewhere each viewer asset and runtime data file the
    pages read, hashed, each listed and held to its folder by PhoneRenderTest).
  - `render` is the lookup's pdf stage (in its write, its `between` never the queue's), its failed detail render.py's
    log line, the phone's alone; `renderStale` the render job's, a write a song, `between` two
    (JobContext.yieldToQueued: PhoneRenderJobTest on the real queue), passing over a song a lookup made meanwhile, then
    kv `phone:render-build`; a song's pass that fails, on a bug too ("a bug in caracole"), costs the others nothing
    and is stamped all the same.
  - It works the next songs out ahead, on up to 4 threads of its own (`PhoneRender.Ahead`; `threads()`: the cores but
    two, one a 48 MB of the app's memory). There is one pass, `SongPass`, run twice: looking ahead, on a reader, it
    writes nothing and only learns what the song's pages are made of (`Made`: each answer, a page whole among them, by
    all it was asked with), built once the reader is given back; in the song's turn it reads the song again, takes each
    answer asked with the very same inputs, and works any other out itself. So a song changed meanwhile is drawn as it
    is then, and the pages and records are those of one song after another (RedrawThreadsTest, every library of
    render.jsonl). What a page is made of must all be in its key: a new input of a page goes into `ViewerInputs` or
    `TabPage`, never read beside them. A song's files are put in place one by one and its folder synced once
    (`SongPass.sync`), before its record says they are made.
  - `gradle -p android :viewer:bench --tests '*RedrawBench' -Pcaracole.redraw.dir=DIR` times a redraw of the library in
    DIR (as tests/helpers/e2e_library.py makes one) with none to six threads, and says where the job's own time goes.
  - `stale` is the start's, one query (a song this build never made, or kv `phone:render-build` not this build's);
    `afterSync` reads every song's digest, inside the sync's job, and `owe`s (that kv forgotten) what moved, as a change
    on the phone that makes no page of its song does.
  - tests/helpers/phone_render.py is the reference (render_all with `_render_sheet_pdf`, `_render_traditional` and
    `_remake_exports` making nothing, `_write_viewer` linking no PDF, `_drop_human_outputs` the phone's and no PDF's
    record read, whatever PDFs the library holds; then the phone's records and info.json);
    tests/test_conformance_viewer_render.py writes vectors/viewer/render.jsonl (fixture libraries and steps: renders, a
    file dropped, one deleted), which `RenderReplay` (area `render`) replays: the names, each pass's info.json and
    units, and every step whole.

### The phone's written pages

- `LibraryFiles` serves a page the phone wrote (a sheet's viewer, a kept version's, a harmonica tab's, a songbook's in
  `_songbooks/<folder>/`) as app.py's `_written_page` does, before the mirror's:
  - while it is the bytes WrittenPages recorded (`render:files:<id>` among the songs whose folder it is in, of those
    with a record; `songbook:<folder>`), read once, of a recorded size and SHA-256, and its unit (the song's, or the
    songbook's, `WrittenPages.songbookUnit`) is still at the digest it was made at (each entry's `unit`);
  - with `SheetPage.viewerCsp` of those very bytes (its `_NOTHING` sandbox for a page with no policy) and
    `frame-ancestors 'none'`;
  - otherwise the mirror's through PhoneGate, else a message page: 409 for a unit moved since its page was made (the
    phone's sheet.txt linked), 404 Not sent, by the page's kind, for one changed on disk;
  - a .cho it wrote the same way, as text (LibraryFilesTest).
- Its checks are made on the path, then the file is opened with no link followed and its bytes checked: the library
  is the app's own folder, which nothing but the app writes.
- `PhoneRender.afterSync`, after a take: the pages the take superseded forgotten (`forgetSuperseded`: each deleted
  while it is as written, its record's entry with it), a song's or a songbook's made at a digest its unit has moved
  from where the mirror now serves it at its digest, and a songbook's whose folder no songbook has any more; a moved
  song's page the mirror doesn't serve stays, never served, for the render job to make again.
- A removal takes the phone's written pages by their records: each `render:files:<id>` entry naming the `unit` it was
  made at, as removal.py takes a version's or a tab's page (the phone makes no PDF, so no render record names them); a
  record render.py wrote names no unit and keeps removal.py's answer (RemovalWrittenTest).
- A take that moves or respells a song's folder deletes the phone's pages of it still as written rather than moving
  them (`Removal.phonesWritten`, SongTake), so no page is left there unrecorded and a removal after it empties the
  folder (RemovalWrittenTest).
- PagesServedTest opens one in the WebView: its own policy and an opaque origin, refused once changed on disk or once
  its song's unit moves.
- **The sheets' design** (viewer/render/PagesDesign.kt, pages_design.py's; the spec of 2026-12-04): every page's head
  says `PAGES_VERSION` (PageFrame, from page.json); kv `pages:design` noted at `Phone.start` and each pass (`settle`: a
  phone with no page this design, one with pages design 1).
  - The newer page wins: PhoneRender's `served` passes over a mirror's song whose pages are older than the phone's
    design (a tie the computer's), so the phone draws its own (`forgetSuperseded` keeps it).
  - While the design is older (`pending`), a new build redraws nothing by itself (`stale`, `owed`: a song never made,
    or changed, alone); the served page's `server.redraw` (`{sheets, version, here: "phone"}`) asks in its card over the
    search box (after.js).
  - Nothing is asked where Redraw would draw nothing (`PhoneRender.takeDesign`, after a sync and at a start that would
    ask): the computer drew its sheets anew first, so the mirror's pages are all of this design and serve every song
    the phone has files of its own of. The design is taken, and the pass a new build owes follows.
  - Redraw (`PagesRoutes` `POST /pages/redraw`, Settings' Redraw sheets in Your library: `Phone.redrawPages`) queues
    the render job as PhoneKinds' `REDRAW`, which takes the design and forgets each record's build as it starts
    (`PhoneRender.redraw`), never at the tap: one cancelled in the queue leaves the question, and a render job that
    runs ends in the design it began in ("Redrawing sheets · 120 of 312", the foreground notification's bar, as a
    sync's; and as numbers, `JobContext.progress`, which the view's `JobViews.howFar` gives the page as jobs_routes'
    does: "120 of 312" in that card); Not now (`/pages/not-now`, `keepPages`) notes kv `pages:design-declined`, where
    the page asked, and the newer catalogues the card offered as put away. Neither answer waits for another job's write
    (the catalogues' import, a minute or more). A redraw asks no site (PagesDesignRoutesTest).

### Songbooks, versions and printing on the phone

- Songbooks, their entries and the Songbooks tab (songbook-writers, songbook-entries, songbook-routes):
  - core.songbooks' `Songbooks`: songbook.py's names, entries and writers over phone_songbooks
    (vectors/songbook/writers*.jsonl);
  - server/songbooks/`SongbookEntries` (songbook.py's entries, where each plays, `songs_to_get`, `with_capo`,
    `on_instrument`), `SongbookPagesImpl` (render_songbooks: each songbook's songbook.html alone, kv
    `songbook:<folder>`, no PDF nor .cho) and server/page/`SongbookSection` (the Songbooks tab's data, the page's and
    `/jobs.json`'s: PageRoutes puts it in place of the mirror's); a song whose pages are the computer's plays from the
    mirror's .cho of it (`SongbookEntries.sheetOf`); vectors/songbook/entries.jsonl and tab.jsonl;
  - the Songbooks tab's forms, server/routes/SongbookRoutes.kt: each `/songbook/*` form queued as its `caracole
    songbook` command under web/songbooks.py's key (`songbook\u001f` and the command's words; a setting's, its songbook
    and song first; Get the missing songs' render, the last lookup it follows), refused in songbook_routes.py's words
    before anything is queued (a mirror's card, a negative id: "isn't in the library any more");
    - Get the missing songs: one lookup a song (`get --no-songbooks`, SongbookEntries.songsToGet: none of a song whose
      sheet the phone or the mirror keeps) with room left for the songbook's `songbook render` after them;
    - Add a song: a song of the library's add alone, else its lookup (LookupForms.lookupRequest, whose `caracole get`
      adds it) and the add, `JobQueue.submitAll`, both or neither;
    - vectors/songbook/routes.jsonl (tests/test_conformance_songbook_routes.py, SongbookRoutesReplay): each form's
      answer, its jobs' views, and the queue's jobs, scenario by scenario;
  - the songbook runner, server/songbooks/SongbookRunner.kt: commands/songbook.py's make, add, remove, move, set,
    rename, delete and render through Songbooks in one write, a song found as the command finds one (its "Artist -
    Title", else a search one song answers well), then the songbook made again through `PhoneParts.songbooks`
    (SongbookPagesImpl), and what `_render` says of it (the songs it names missing, the files it wrote);
    - its lines and exit statuses are the command's: vectors/songbook/routes_runner.jsonl (commands/songbook.py through
      CliRunner over the tab's library, render_songbooks making nothing) and the songbooks after;
    - a message of several lines is its `error:` line, then the others; a songbook whose page can't be made is a
      `warning:` line and exit 1 with no `error:` line (typer.Exit(1): `CommandExit` with no words, which the queue
      writes none for), so the Requests tab says "Making the songbook failed." as caracole serve's does;
  - area songbook-tab (SongbookTabReplay, the routes' replays with it); SongbooksOnDeviceTest drives the tab in the
    WebView (Select's Make songbook, a song's chip, the songbook's Phone page).
- A sheet's versions and a harmonica tab's readings chosen on the phone (versions-harmonica): server/routes'
  `VersionsRoutes` and `HarmonicaRoutes`, their pages server/pages' (`VersionsPage`, `HarmonicaPage`, `Choices`).
  - `GET /versions`, `POST /versions/choose`, `/keep`, `/clear` (versions_routes.py; Fetch them, `/versions/keep-more`,
    is LookupRoutes'), and `GET /harmonica`, `POST /harmonica/pin`, `/clear` (harmonica_routes.py).
  - Each page the server's own with no script (the message pages' style and policy), reached from the sandboxed
    viewer by a plain GET (a top-level navigation: the launch's cookie is Lax), its forms posting with the form token
    (Assembly gives both modules `deps.csrf`), one that follows a request reloading every 10 s; its words, refusals
    and jobs Python's.
  - A viewer is the library's where caracole wrote it (`Choices.written`, ExportRoutes' too): the phone, which recorded
    writing it (kv `render:files:<id>`, WrittenPages), or the computer, whose page the mirror or a layer lists under the
    song's unit, as most of what a paired phone shows is; any other names no sheet (404).
  - Each post a job: under the song's key, the `versions` runner (VersionsRunner, joined as jobs.py's `_pick`); or
    under jobs.READING, the `harmonica` runner (HarmonicaRunner: harmonica_cmd.py's pin, clear and list, the pin
    checked by `HarpTabs.checkSpec` and written by `OverrideWriters.addHarmonica`, then the song rendered again
    through `PhoneParts.pages`).
  - vectors/web/versions_routes.jsonl and harmonica_routes.jsonl (tests/test_conformance_choices.py: a library a
    scene; every page whole but its stylesheet, every post's job, `caracole harmonica`'s runs), `ChoicesReplay`
    (area `choices`).
- Export PDF and Make this my version (export-print): `ExportRoutes`' `GET /export.pdf`, export_routes.py's checks
  and refusals in its words, answering `{name, label}` (download_names' name, `ExportSheet.label`) in place of a PDF.
  - A viewer is the library's where the phone recorded writing it (`WrittenPages.written`, render.written_file's kv
    `render:files:<id>`) or the mirror holds it under the song's unit (`ExportRoutes.mirrorOf`, the cards' mirror),
    the computer's pages being most of what the phone shows (PhoneRender forgets its own of a song the mirror serves).
  - `Exports` and `ExportSheet` (server/routes/ExportSheet.kt) are render.py's export half: `export_version`,
    `export_query`, `export_traditional`, `export_viewer`, `export_sheet` over `_export_source`; its sheet is the one
    the phone's viewer shows, its ChordPro PhoneRender's `.cho` byte for byte (ExportRoutesTest).
  - Making no PDF, the phone names any version the viewer's code can read, where caracole serve refuses one whose PDF
    can't be made (500).
  - `mine=1` (a GET, never a HEAD) queues `render --song=… --version=… --mine` under `export:<key>:<version>:mine`:
    the phone's one write with no form token (ExportRoutesTest posts every other without it). `RenderRunner` writes
    `ExportSheet.kept` through `OverrideWriters.addVersion` (checked by `Versions.keyVersion`), then makes the song's
    pages (PhoneParts.pages, PhoneRender: a song the mirror served gets the phone's own, its unit's digest moved) and
    the songbooks (PhoneParts.songbooks) again; plain `render`, each song in a write of its own, the queued lookups
    let go between two; `--version` alone, a PDF beside the sheet, is the computer's.
  - The app's `Printer`: the server asked in-process (`ask`, as LocalFiles asks), then `PrintManager.print(name,
    web.createPrintDocumentAdapter(name), A4)` on the WebView shown, on the UI thread; nothing kept. PrintTest, on an
    emulator alone (it stops the print spooler): Export PDF prints the viewer shown, and a refusal prints nothing.
  - vectors/web/export.jsonl, tests/test_conformance_export.py (caracole serve's route, `version_pdf` giving the label
    alone, checked against `_export_text`'s; a message's library folder `{library}`, a reader's own words on a file
    left out, `prefix`), `ExportReplay` (area `export`).

### An uncertain match reviewed on the phone

- server's `ReviewRoutes` is review_routes.py:
  - `GET /review?song=ID`, the picker's page (the Journal's Pick, a song not found's Search the
    index), pages.picker_form's markup in the message page's frame and policy (`MessagePage.html`: no script);
  - `POST /review`, its answer and the card's picker's: `caracole review --song=… --pick=…` (or `--none --seen=…`, or
    `--drop` for `pick=drop`, "Drop the review of …", whatever the candidates `shown`, the card's button of a review
    with no candidates among them; refused, 409, for a song not in review now) queued under the song's key, never
    joined (`join` false), refused while the song's own request waits or runs, but for one that gives this very answer,
    which is the answer's (a row tapped twice);
  - a pick with Fetch ticked is looked up after it by `caracole get` (the lookup Fetch now queues), in place of
    caracole serve's `caracole fetch --song` and `render --song`, which the phone hasn't: its line, while the review
    runs, the lookup's first stage's, as status.py says it of a job with a lookup ("Finding the song…");
  - the page's form token is Assembly's (`ReviewRoutes(parts, csrf)`, no default), so its Pick posts as the card's.
- server/lookups' `ReviewRunner` is commands/library.py's `_answer`, in one savepoint: `Review.accept` (`[match]`, and
  `[alias]` when `writesAlias`), `Review.reject` (the candidates seen, else every one listed, under `[reject]`) or, for
  `--drop`, `Review.drop` (the song under `[no_review]`, with or without candidates), `review` false, then
  `Matcher.matchAll` over the song and, after an `[alias]`, every song with that artist among its artists; its lines
  caracole review's but `Wrote …` (the phone writes no _todo.md or index.html).
- `Review` is review.py's rules: `searchCandidates` (core.search's `searchIndex`, less the song's `[reject]`),
  `writesAlias`, `accept`, `reject` and `drop`, and, as the cards' `Choices` ports them (library-cards), `candidatesOf`,
  `ref`, `stepWords` and the picker's choices (library_page.review_choices).
- vectors/web/review.jsonl (tests/test_conformance_review.py, `ReviewReplay`, area `review`) holds both routes, the
  rules, the command over a copy of a library, the job's line after it and a pick with Fetch it now's lines as it
  runs; ReviewRoutesTest the phone whole (its page's form posted, a pick refused while the song's request runs).

### Guitar Pro on the phone

- server.guitar's `AlphaTabBundle` is web/alphatab.py (`bundle`, `fontFace`, `load`), `GuitarPage` web/guitar_page.py
  (`style`, `script`, `policy`, `build`: the header, the ⋯ menu and the floating player as its) and routes/GuitarRoutes.kt web/guitar_routes.py: `GET
  /guitar?file=` and `GET /assets/alphatab/<name>`, caracole serve's answers (its `parse_qs`, strict and four fields at
  most; a file the phone's `files` records alone; Power Tab; past 8 MiB; a link at any step; the sheet viewer its
  folder holds), held by vectors/web/guitar.jsonl (tests/test_conformance_guitar.py, `GuitarReplay`, area `guitar`).
- :core's `GuitarFiles.of` is inbox.guitar_files, phone-render's port, the one the render, the cards, the set lists
  and the page read: N `int()`'s of any script's digits, ordered and labelled by the whole number (`wholeNumber`; an
  Int `number`, `Int.MAX_VALUE` past one, a name caracole never writes), past 4300 digits Python's ValueError.
- **The bundle in the APK**: app/alphatab.gradle.kts makes it from `CARACOLE_ALPHATAB_DIR` (android/flake.nix,
  ../nix/alphatab.nix) as `bundle` does:
  - the asset `alphatab/<name>`, beside `alphatab/licenses/` (MPL-2.0, OFL, Apache-2.0);
  - its name, integrity and CSP sources as the Java resource `caracole/web/alphatab.json`, which
    `AlphaTabBundle.installed` reads;
  - one task a variant, wired through the Android Gradle plugin's variant API reached dynamically (a script plugin
    sees none of its classes);
  - without the variable the build fails, naming it: never an APK without the bundle.
- **`AlphaTabAssets.answer`**, MainActivity's `shouldInterceptRequest`'s first: the sandboxed page's request for the
  bundle carries no launch cookie, so the app answers `GET /assets/alphatab/<name>` of the server's exact origin
  (127.0.0.1 at its port, once it listens) from its assets, with guitar_routes.asset's headers and app.py's
  (`Access-Control-Allow-Origin: *`, the script being CORS with its integrity; `text/javascript; charset=utf-8`; kept
  for good), any other name there 404; the server's own route answers only a bundle whose bytes it holds (the JVM's
  tests).
- `ServerControls.guitar` is `GuitarRoutes.available()` (the APK's bundle there), so the served library page opens a
  card's `guitarPage`; mirror's `Links` routes `/guitar?file=` as a page, a download of it the file.
- Beyond caracole serve:
  - a path the phone's library records no Guitar Pro file at, that the mirror lists as a file (a song only the
    computer's pages copied), is a 303 to the file, which the app hands to another app as before (the mirror reached
    through `PhoneParts.cards`, PhoneParts naming none);
  - a file past 8 MiB is refused before it is read, never held whole to be refused.
- A text tab: :core's `TextTabFiles.of` is inbox.text_tab_files (`tab.txt`, `gametab-N.txt`, its `label`), which
  GuitarRoutes tries after GuitarFiles (512 KiB, `MAX_TEXT`; its gone words; without a bundle a 303 to the text);
  `GuitarPage.build(kind = "text")` and `textab()`, server/build.gradle.kts copying textab.js beside guitar.js. The
  converter runs in the WebView alone: no Kotlin port, no vectors of its own. The song's tempo for it
  (guitar_routes.song_tempo): GuitarRoutes `songTempo`, the first `Sheets.parse(...).tempo` of `sheet.txt` then
  `sheet (auto).txt`, read as the tab is (no link) and as strict UTF-8, as `GuitarPage.build(tempo = N)`'s
  `data-tempo` on `#gp`.
- Tests: server.guitar's GuitarPageTest (the vector, the APK's bundle as named, the mirror's 303); the app's
  AlphaTabAssetsTest (the build's resource is the port's bundle of the same files); androidTest's GuitarPageTest (the
  APK's bytes Python's, the licences, and the page in the WebView: drawn, the font's stylesheet allowed by its hash, the
  synthesizer ready, Play and Stop, Download handed off; a game music tab converted, drawn and played, the tab as
  written beneath).

### The tuner on the phone

- server.tuner's `TunerPage` is web/tuner_page.py (`style`, `scripts`, `policy`, `build`) and routes/TunerRoutes.kt
  web/tuner_routes.py: `GET /tuner`, caracole serve's answer but for the library's name, the phone's
  (`LibraryName.phone`), held by vectors/web/tuner.jsonl (tests/test_conformance_tuner.py, `TunerReplay`, area `tuner`).
  Its files are copied beside guitar.js (server/build.gradle.kts, `copyWebAssets`).
- **The microphone**: `RECORD_AUDIO`, asked of Android as the page first asks the WebView (MainActivity's
  `onPermissionRequest`), never at a start. `MicrophoneAsk.grants` gives it to `/tuner` at the server's own origin, in
  the main page, and to nothing else: no other page, no camera beside it. A no denies the page, which says so.
- The page closes the microphone as the app goes out of sight (its `visibilitychange`) and opens it again after.
- **The home screen's button** (`TunerWidget`, res/xml/tuner_widget.xml, res/layout/tuner_widget.xml): a widget can't hear
  the microphone, so a press opens MainActivity at `/tuner`, its pending intent's extra `SharedLink.PAGE`, as a share
  does. `AskedPage` holds all an intent may ask for, the share's pages and `/tuner` with nothing after it: MainActivity is
  exported. The tuner open already stays as it is (`AskedPage.isOpen`); a screen Android had put away gets its history
  back first, so Back is the page left there. The layout never cuts its word: it sizes itself, with no code.
- Tests: TunerPageTest (server's: the vector, the hashes its policy names), MicrophoneAskTest, AskedPageTest, androidTest's
  TunerWidgetTest (the widget in a host of the test's, pressed: the tuner, and Back) and androidTest's
  TunerPageTest (Android's question answered no, then yes, by its own buttons; the microphone as Android counts it,
  open and closed; the way back; the library page refused). The emulator's microphone is silent unless it is started
  with `-allow-host-audio`: none of them hears the computer's.

### A song shared to the app

- A music app's Share of a song is `ShareLinkActivity`'s (SEND of text/plain alone, its own intent filter; files are
  ShareActivity's): its extras logged under `caracole-share` (`SharedLink.said`), then the library screen loads
  `GET /share` with them (`SharedLink.page`; MainActivity takes a share page alone from an intent, and Cancel,
  `/share/cancel`, as `leaveShare`: the history before the share, the sender in front).
- core.share's `SharedText.read`, the one place that knows each app's words, before read_names: the app (package,
  link host, words), the first link, each app's shape (`SHAPES`: Deezer's, Shazam's, SoundCloud's… as "Artist -
  Title"), else the text less its links and an app's name, with no request. Audile's may end with the album, which
  nothing in it tells: read without one first, and as with one (`Shared.less`) where only that is a song the phone
  knows (`ShareRoutes.view`). tests/fixtures/share/shares.jsonl holds each app's shapes and where they were found
  (SharedTextTest).
- A link of Apple Music's, Spotify's, TIDAL's, YouTube's or YouTube Music's whose text doesn't say whose song it is
  (none, or words read_names finds no artist in: what the service says of it, and the words where it says nothing), and an
  artist's link whatever its text says, is read by asking its service once, the owner's choices of 2026-11-10 and
  2026-12-28 (Politeness, "A shared link read by asking its service once"):
  - core.share's `ShareLinks.of`: what the link is, with no request (a song's id, an artist's, a channel's handle, a
    short link, or an album, a playlist… that names no song, said so); `answer`, what the service's answer names
    (Apple's lookup, Spotify's and TIDAL's track or artist page, YouTube's oEmbed: a video's title and channel, read by
    read_names as a pasted video's) and the address of its picture (`picture`: the service's own image host's alone), a
    page that won't parse a `ShareParseError`, never a miss;
  - `ShareAsk`: off, the cache's answer with no request and no write, else one ask through the lookup's envelope
    (`InteractiveAsk`, run `lookup:share:…`) inside one write (server's `ShareReader`), its words one line;
  - ShareLinksTest and ShareAskTest, over the services' answers to caracole of 2026-11-10 and 2026-12-28
    (tests/fixtures/itunes/, spotify/, tidal/, youtube/).
- server's `ShareRoutes` is the phone's own page, which caracole serve has none of: one look for a song's and an
  artist's, whatever app shared it (the owner's pick of 2026-12-28, 6C of
  docs/superpowers/specs/2026-12-28-buttons-to-be-seen.md), drawn by `SharePage` over `ShareView` in the message page's
  frame and policy (`MessagePage.html`: no script; `img-src 'self'` for its picture), its × `/share/cancel`:
  - **a song**: the names through `SongNames.readNames` (a link's service's too), searched as `/api/search` searches
    (`SearchRoutes.answer`), its rows on one line a song (`SongLine`, as mergeSites), the best (`best`, else the names'
    identity); what to do as wide as the page, the likeliest filled (Open its sheet, Make it from this video, Fetch its
    sheet: the library page's `POST /lookup`); "What the sites have", a tile a kind (`SongLine.kinds`, as rows.js's
    `indexLine`), each version in it to open there or to fetch (`pick(version)`); Not this song?, closed: the other
    matches, the names to type (`GET /share?artist=&title=`), what the app sent;
  - **an artist** (an artist's link, a whole text the search answers with `lead` "artist", or a name typed with no
    title): See all their songs (the library page's search), your songs of theirs that aren't among the next ("In your
    library"), their most tabbed songs over all the catalogues (`SearchRoutes.theirs`, `Found.theirs`: no request), each
    its own page like the above and its ⬇; of a name too short for that search ("U2"), fifty of them and no See all;
  - **neither**: what the share said, and the names to type.
  - **Its picture** (`SharePictures`, `GET /share/picture?link=`): a video's thumbnail (`Thumbs`), else the cover or the
    photo the service's cached answer names, asked once by the page's own `<img>` (`covers`, `ytimg`), kept in the
    HTTP cache; a gradient and a glyph (`ShareParts.hero`, page.css `.hero`) until it comes, or where it doesn't.
  - A `GET /share` asks a link's service by itself only when the browser says no other site sent it there
    (`ShareRoutes.asks`: `Sec-Fetch-Site` `none`, the app's own loadUrl of a share, or `same-origin`, a link of
    caracole's pages), the owner's choice of 2026-11-15; else (cross-site, same-site, or no header) the cache's answer
    alone, or Read the link, a form that posts the share again to `POST /share` with the form token, which asks once.
    So no other site's page makes the phone ask a service or write (the one write with no token stays `mine=1`).
  - A YouTube video shared (its link's id, `OverrideUrls.videoIdFromUrl`; with the names typed as `youtube`): Make it
    from this video (the phone-youtube design's §5.2, `SharePage.MAKE`), a form posting the library page's `POST
    /request` with your song's `song` and `identity`, where the best match is one (`SongLine.yours`), else `artist` and
    `title`, and `youtube` and the form token (YouTubeRoutes' `youtube --sheet --url` queued),
    where `YouTubeRoutes.whyNotFromVideo` offers it: the route ready (`Phone.youtubeProblem`, then a cooldown), the
    names read, the song not ignored and with no audio of its own (a human sheet no matter since the owner's choice
    of 2026-12-04: the auto sheet made beside it); first and the page's main button where no site has the song's
    sheet (`SongLine.sheetOnSites`), else second to Fetch. Otherwise no button and one hint, the route's words ("No
    sheets from YouTube here: …", "… has its own audio …", `NO_NAMES`). Nothing
    downloads before the owner presses it, a share by mistake spends no run; the names come of oEmbed still, and those
    typed are the ones the sheet is made under.
- ShareRoutesTest and SharedLinkTest on the JVM, ShareLinkTest on the device (the WebView's loadUrl of a share and a
  link of caracole's page both ask by themselves; an artist's page; the picture there, the × over it; a YouTube video's
  button or its hint).

### Files shared to the app

- `ShareActivity`: SEND and SEND_MULTIPLE of the manifest's stream types (never VIEW or text/plain); a share of mixed
  types, `*/*`, `application/*` or `audio/*`, offers caracole too, as Android matches a wildcard type against any type
  a filter names, and each file of a kind it keeps nothing of is answered Not filed (ShareTest pins both). Each file of
  EXTRA_STREAM (else the share's ClipData), one at a time, read whole while the share's grant holds, at most
  `InboxShare.MAX_BYTES` (64 MiB), with its display name and type, and staged and queued before the next is read, each
  its own line; only a `content:` address (`ShareActivity.refused`: a `file:` one could name caracole's own files, which
  its process may open; its own FileProvider shares the cache's `handoff/` alone). Its screen is a dialog over the app
  that shared (`Theme.Caracole.Share`, translucent, no recreation on a rotation, none taking the share again after its
  process went): "Filing {name}" (or "Filing 2 files") and Close while it reads and waits; each file's answer
  (`ShareAnswers`: "Filed in {song}", "Waiting for its song", "Not filed", "Filing {name}") goes where `ShareRoute`
  says, the first that takes it: that dialog while it shows (its title and text, Open the song or Open the Journal,
  Close; `ShareActivity.onScreen`), closed before it the library page when it is in front (`PageMessages.offer`, Open
  to `#song=<id>`, which loads the page again onto the card), else a notification on channel `shares`
  (`Notifications.shared`, false where notifications are refused or the channel is blocked, `Notifications.reaches`), else kept for the library page's next showing
  (`PageMessages.keep`, said by MainActivity as it comes back or its page is whole);
  Close before the answer on Android 13+ without the right to notify asks for it first, an answer that comes meanwhile
  held until the owner answers (or the screen goes) and routed then, so a grant makes it the notification; the dialog
  counts as showing only while the screen is started (ShareRouteTest on the JVM, ShareTest on the device). The notification says Filed in {song} with Open the song (`LibraryAt`'s `#song=<id>&open=1`: the card, loaded
  anew; `ShareActivity.answered`, ShareTest's); a share of several said once (`ShareAnswers.together`: "2 filed · 1
  waiting for its song", Journal, Open the Journal), each share its own notification id (`Notifications.nextShare`).
- An audio file (`AudioShare.isAudio`: an audio type but MIDI's, the manifest's 13 of §8.2 among them, or an audio
  extension under a type that says nothing) shared alone is no inbox file: its stream read once into an upload
  (`AudioRoutes.stageShared`: the store swept, `AudioStore.stage` a chunk at a time, never held whole; refused before a
  byte is read where `Phone.audioProblem` says why), then, unless the share's dialog was closed or left meanwhile (its
  answer says to share it again), the library screen opens `GET /share/audio?upload=ID`
  (ShareRoutes', `AudioSharePage`, in the look of a shared song's, no script: the file, the guess, the library's song and
  its sheet, words heard on the computer said, Make sheet the library page's `POST /audio`, Cancel `POST
  /share/audio/cancel`, the upload dropped then `/share/cancel`, which the app takes as leaving the share); opened
  again once its job kept the file (Back from the Journal), the song it is the audio of now, Open the Journal (that
  job's line) and Done, never the store's gone (`AudioRoutes.keptView`, `AudioStore.marked`); where no
  sheet is made, `?name=` and why, naming Settings; each audio file of a share of several "Share one audio file at a
  time." (ShareAudioTest, AudioSharePageTest). The page's file input that asks for audio (the "+") opens the picker on
  the audio types, and any video (`FileChooser`, `AudioShare.chooser`); a video shared to the app is no audio file.
- server's `InboxShare.share`: the file's name (core.inbox's `InboxFolder.nameFor`: its display name's last part, an
  extension from its bytes, `GtpTabsFetch.sniff`, or its type when it has none inbox.py files), staged in
  `stateDir/inbox/` (`InboxFolder`: one file a name, " (2)" before a second's extension, which parse_download_name
  drops; regular files alone, no link followed), and its filing queued, a job of PhoneKinds' inbox kind keyed
  `inbox:<name>`, run by the inbox runner (`InboxRunner`, `caracole inbox -- NAME`, as the job's own run, so its
  stage `file` says PhoneKinds' words: a command's stage events would be its output lines). A name with no
  extension inbox.py files is never staged.
- core.inbox's `Inbox.file`: inbox.py's filing of one `_inbox/` entry, in one Database.write: `parseDownloadName`;
  `match`, by identity key, then `MusicNames` (music.Names: Fuzz.ratio and tokenSetRatio) at 90 among the songs not
  ignored, a title alone only when one song fits; `_place`'s numbering (core.library's `Numbering`) and the song's
  `inbox` version; `Kept.keepFile`; `_copies` and `_again`, a lost copy put back by its bytes, a duplicate where the
  library holds one (`Inbox.held` names it), left waiting where its place holds other bytes now (`Inbox.changed` names
  it: the job fails "Not filed: … whose place holds other bytes now, and nothing is replaced", the file staged still,
  as inbox.py leaves it in `_inbox/`). MusicXML's header is never read on the phone: a score is placed by its name
  alone (the plan's §11, Q12).
- A file no song fits waits: `InboxRetry`, the phone's afterJob, queues each waiting file that fits now
  (`Inbox.fits`, read only, every song's names made once a pass, `Inbox.Candidates`) after a job that ran of kind sync,
  song or add, and after the process's first job whatever its kind (a share whose job the process's end cut short:
  Try again can't repeat a run of the phone's own), and drops after any job the files that waited 30 days
  (`InboxFolder.sweep`). A filing that failed (a `SharedFolder`, an IOException) is remembered (`InboxFolder.failed`,
  `stateDir/inbox/.failed/<name>`) and tried again after a sync, else a day on (`InboxRetry.AFTER_FAILURE`), never
  after every lookup. A file kept or put back has its song's pages made again (`PhoneParts.pages`).
- vectors/inbox/ (tests/test_conformance_inbox.py, `InboxReplay`, area `inbox`): names.jsonl (parse_download_name
  over every download name tests/test_inbox.py writes and more, music.Names' forms and scores), match.jsonl
  (`_match`), file.jsonl (one file filed over file_fixture_library.jsonl: what it came to, the rows and files it
  wrote); none filed by a MusicXML header.
- InboxTest and InboxRunnerTest on the JVM, ShareTest on the device.

### An audio file given to the phone

- core.library's `AudioStore(stateDir, examiner, sounds=)` is audio_store.py (`stateDir/audio/`, 0700, each file 0600), its
  constants, name patterns (PyRegex), record and marker members and every refusal's words and status data,
  data/caracole/library/audio_store.json (tests/test_conformance_audio_store.py): `sniff`, `displayName`, `stage`,
  `staged`, `gone`, `drop`, `sweep`, `marked`, `keep`, `adopt`, `uploaded`, `givenName`, `tidy`, `keptIn`,
  `givenFile`, `namedByAnother`, function for function, the marker written before the data's move and the record
  let go once the row names the kept file; one in-process lock (`held`), `named` called under it, never a database
  write under it (`keep`, `adopt` and `tidy`, inside a job's write, take none).
- Where it departs: `stage(input, name, named)` spools a stream into `.upload-<id>.part` (the phone's own name, which
  `sweep` lets go an hour after its last write), its SHA-256 streamed, refused as soon as it is known: NOT_AUDIO once
  its first `HEAD` bytes are in (a non-audio body past `AUDIO_MAX` is NOT_AUDIO here, TOO_BIG on the computer), at
  the first byte past `AUDIO_MAX`, NO_ROOM every MiB once the free bytes and those of the staged uploads it may let go
  (listed again at each check) are under the spooled ones and `ROOM` (needed for Python's check to pass: it refuses
  nothing Python takes; so an early NO_ROOM comes before TOO_BIG, TOO_LONG and the examiner's NOT_AUDIO, which Python
  says first); then
  exactly, under the lock after the others go (the free bytes with the spooled ones counted free, under twice them and
  `ROOM`: Python's check before its write). A refusal leaves the stream unread and open (the route drains or closes
  it); a read of 0 bytes is a broken stream, an IOException. `keep(db, song, staged)` moves a staged upload alone (a
  file of your own's copy is the computer's). `:core` reads no audio: the app's `Examiner` gives a
  file's length and tags (an MP3's its frames' count, mpeg_frames.py's, wherever not 0; each tag's values in music.py's
  key order; an M4A with no sound track thrown), the store judging the rest (the format the bytes said, a length over
  0 and finite, `MAX_SECONDS`, music._first's stripped tag); whatever it throws a refusal, but an IOException of a
  file kept on the disk.
- A video (`mayBeVideo`: video.sniff's) is spooled the same way up to `VIDEO_MAX` and handed to the app's `Sounds`, one
  at a time, which writes its sound into a second partial file, the video deleted then: that file is the upload, its
  tags the video's. `Sounds` answers null for an M4A (no picture track), read as before. Each upload has a number
  (`begin`, taken as the route starts): once one begun after it is staged, an older one stages nothing and lets go of nothing
  (`gone`), and its extraction is told to `stop`. The app's `PhoneSounds` (src/ml; src/noMl's none) copies by
  MediaExtractor and MediaMuxer, never decoding: AAC to an M4A, MP3 as frames, Opus to an Ogg (Android 10); any other is
  refused in its `CANT`, where the computer's ffmpeg makes a FLAC. `Mp4.hasPicture` tells a video from an M4A.
  PhoneSoundsTest, on a device alone: `device-test.sh --models PhoneSoundsTest`, over tests/fixtures/video/.
- A removal deletes the song's given file, none another song's row names (`LibraryStore(libraryDir, audioDir)`,
  `Removal.uploadedAudio`, `Result.audioDeleted`), and its question says so in removal.py's words
  (`AudioStore.REMOVAL_GOES`, `REMOVAL_BRIEF`); the re-keying merge keeps a file given (`Rekey.givenAudio`,
  songs._given_audio: the later `audio_mtime`, kv `audio:name:` with it).
- vectors/library/audio_store.jsonl (`AudioStoreReplay`, area `audio-store`): sniff and its two tests over every head
  test_audio_store.py builds and edges, the shown name, the patterns' matches, kept names, the record's and marker's
  texts and reads, `given_file` over trees, and `merge`; AudioStoreTest (each of a cut-off keep's states, a stage of
  100 MiB under an allocation bound) and LibraryRoutesTest's removal.

- AudioRoutes' `GET /audio/song?song=ID&v=…` is audio_routes.song_audio: the song's recording by its record
  (`audio_path`, the phone's store's or a video's sound), never a path from the request, 403 to `Sec-Fetch-Site:
  cross-site`, whole (Body.FromFile) or one `Range` of it (206, 1 MiB at
  most, sized by the bytes read; several: the whole file; a number past a Long's read as Python's int would be; 416
  past its end or what is there now, no audio type), `no-store`; 404 no song, no recording, another's mark
  (`AudioStore.markOf`), or gone before or as it is read (AudioSongRouteTest; its `measure` the tests' hook). A
  sheet's sandbox sends no cookie of the launch's: it is let in by the key its page was given (`&key=`,
  `server.files.Recordings`: recording.key_of under a secret of its own), and by nothing else: `Route.keyed`, asked by
  `App` of a GET's route where the cookie is missing, also before a body is read (`App.refusedUnread`). The library
  page's policy allows it (`media-src 'self'`, LibraryPage's `csp`); Cards.kt's `recording` is
  library_page._recording, held by the cards vectors (vectors/web/cards_full.jsonl: a video's, files given, purchases,
  each heard in its own way) and, for a given file's own length (`Recordings.lengthOf`), by PhonePageDataTest. No sync
  carries `audio_path`: a song with none on the phone shows the computer's
  (next), else, of a kind that can't be played or with no computer known, the computer's card's (`Cards.elsewhere`:
  `here` false, no `src`).
- The computer's recordings (`server.files.ComputersRecordings`; the owner's ask of 2026-12-27, "for android too"):
  - what the computer has is read of its library page as the mirror holds it (`MirrorPageData.computerCards`: its
    card's `recording`, whatever the phone did to the song since), and asked of the computer last synced with
    (`KnownComputer.last`) at the address typed now, which its network may have changed since. No sync brings a
    recording, and none leaves the phone;
  - on the song's card it has the phone's own address (`audio/song?song=<the phone's id>&v=<the computer's mark>`), `on`
    (the computer's name) and `here` once a copy is kept, which moves the page's fingerprint (the folder's identity);
  - the first request for it, a card's by `v` or a sheet's by `key`, gets it whole (`copy`: 4 s to connect, once however
    many ask meanwhile, checked by status, type and length, moved into place), then is answered as any other; 503
    where it doesn't come. The computer is asked by its own mark, so one changed since the sync is refused there;
  - kept in `cache/recordings/` as `<song id>-<mark><ext>`: a page's key is of the mark, never of the file, so its
    address is the same before and after. Gone by Remove (AudioRunner's `letGoCopy`), and after a sync where no card
    names it any more (`tidy`, none while the computer's page can't be read; one whose file is gone there for now, its
    drive not mounted, is named still, and its copy plays);
  - a sheet plays the recording its beats were heard in: the phone's own by `heardIn`, the computer's where its card's
    `heard` is the digest the phone's auto version names (`heardThere`); with neither, its own first. `from`, the
    computer's name, is in the block until a copy is kept (player.js says it while it comes);
  - its card's `seconds` is the song's length, not the file's (but a video's), so no lyrics are laid by it before the
    file is here;
  - ComputersRecordingsTest, AssemblyTest.theComputersRecordingIsPlayedFromItsCardKeptAndLetGoOf.
- A sheet's page, the phone's own or the computer's (LibraryFiles' `sent`), goes out with its song's recording in its
  empty place, as web/recording.py's `filled` puts it (`Recordings.filled`): the keyed address, type and name; then
  viewer.follow's `Recorded.of`, the length and the lyrics' shift (`_shift`), and `Follow`, web/follow.py function for
  function over AutoSheet's grid and bars, Sung's match and Theory's chords, reading the sheet back from the page's
  bytes (`drawnOf`; of its sections and data alone, `sheetOf`, the rest four fifths of it), so that the computer's page
  is followed as the phone's is. Only what was heard in this very file is followed (`heardIn`: its SHA-256 the auto
  version's `audio_sha16`, whoever heard it). Whatever goes wrong is logged and the page sent as written.
  vectors/viewer/follow.jsonl (`FollowReplay`, area `follow`), vectors/web/recording.jsonl (`RecordingReplay`, area
  `recording`), LibraryFilesTest.
- A sheet gets an MP3 with an MP4's head (`Mp3`, web/mp3.py's twin), so that its clock is right after a jump; its card
  gets the file itself. vectors/web/mp3.jsonl (`RecordingReplay`), AudioSongRouteTest.

### A sheet from an audio file on the phone

- server/lookups' `AudioRunner`, `caracole audio --progress --upload=ID --song="A - T"` (`commands["audio"]`,
  `JobCommands.audioSheetSteps`, key `audio:<song key>`), audio_sheet.py's job on the queue's worker, its stages,
  lines and outcome the computer's (Status, Outcomes' `AUDIO_STEPS`), its words audio_sheet.py's, youtube_sheet.py's,
  staged.py's, transcript.py's and commands/audio.py's from data/caracole/library/audio_sheet.json
  (tests/test_conformance_audio_sheet.py). Before any stage, as the command: `Phone.audioProblem()`
  (`AudioRunner.problemOf`, the one answer for the job and E24's routes: no `PhoneDeps.chords`, `LibraryPage.
  AUDIO_PROBLEM`; the models not installed, `ModelsRunner.ready()`, "the chord models aren't downloaded (Settings ›
  Chords from audio)"; else `ChordModels.ready()`'s own words) refuses "caracole makes no sheet from an audio file
  here: …", exit 1; the upload read as the command reads it (its staged record, or the kept file its marker names),
  the store's refusal exit 2 (400) or 1, the disk's "can't read the upload: …" exit 1. `--song` is required: the
  routes always give it.
- The recording alone, as the command does each: `--linked` in the upload's place (the sheet from the recording the
  song has here: a song with none refused by `StagedSheet.known` before one is added; of a video's sound the sheet
  credits the video, `StagedSheet.video`), `--only-keep` (the stages song, audio and pages, no models asked for, so any
  phone does it; no `--progress`: its stages are lines, `AudioRunner.Lines`) and `--remove` (`AudioStore.letGo` of a
  given file, `YouTubeAudio.letGo` of a video's sound, with no "none" under `[youtube]`: a sync would carry it to the
  computer, whose recording stays, and the automatic pass takes only a song with no sheet). `AudioRunner.keepSheet` is
  the one keep of a sheet, the staged jobs' and the lyrics pick's. audio_sheet.jsonl holds the first two to Python's.
- song (found or `LibraryStore.add` with the file's album and length, that length in whole seconds as the computer's
  song holds it, its wanted.txt line's (`StagedSheet.findSong`; audio_sheet.jsonl's file not of whole seconds), get.py's `ADDED`; refused ignored, a human
  sheet no refusal since the owner's choice of 2026-12-04: the auto sheet made beside it, `AudioRunner.notOurs`'
  `beside`, the readable files the auto sheet's), audio (`AudioStore.keep`, `adopt` by the marker, "has this file's audio already" once done), lyrics
  (core.lookup's `Lookup.lyrics`: the lookup's three stages alone, LRCLIB and Megalobiz asked with the audio's length,
  `StageContext.length`, at the lookup pace and in get.py's words, where the computer's job asks at the bulk pace in
  youtube_sheet.py's: by design), vocals and words skipped (a site's words or verdict, `SITES_ANSWERED`, in the
  offer's words, "not transcribed: its lyrics are found", "not transcribed: has a human sheet" for a song with one,
  `transcript.HUMAN`; else, missing or pending after a site's error, "not
  transcribed here: the phone hears no words", `transcript.PHONE`; "no vocals"),
  chords, pdf and pages (get.py's `NO_PDFS`/`PAGES_MADE`, `LIBRARY_PAGE`, staged.py re-exporting them).
- chords: the queued lookups go first (`yieldToQueued`), the song read again and still the job's (not ignored, its
  `audio_path` the file kept, else a refusal that ends the job; a human sheet kept meanwhile no refusal); a sheet already made of this audio
  is up to date or re-laid (`Relay.onto`); else `ChordModels.hear` holding no write, `yieldToQueued` every second;
  read again; then in one write `SheetHalf.make` and run.py's `_keep` (the song's one auto version, `refreshStatus`,
  info.json, `autochords_mtime` last; info.json failing after the keep fails the stage "the sheet was kept (…), but
  its info.json couldn't be written", `autochords_mtime` set, so it isn't heard again, and pdf, pages and the readable
  sheet go by the sheet kept, never by the chords stage's state), the maker the phone's (`made_on` "phone", kv
  `sync:id`, `ModelsRunner.names()`, models.json's names, `ChordModels.runtime`, kv `audio:name:`, the file's sha16).
  Failures: `AudioUnreadable` "audio the phone can't read: …", `ChordsUnavailable` in its words, a bug laying out "a
  bug in caracole: …"; each exit 1, nothing recorded against the song (no `autochords:failed:`: the phone tries again
  at Try again).
- The queue's yield passes over a lookup of the running job's own song (`JobCommands.songOfJob`, jobs.song_of_job:
  a song never has two jobs running): it waits for the job's end. `ModelsRunner.USES` holds `audio:`, so the models'
  remove is refused while a sheet waits or runs; the hearing itself holds the files (`ModelsRunner.holding`, a read
  lock that `remove` must take for writing, AudioRunner's `hold`) and asks `Phone.audioProblem()` again under it, so
  a remove after the job was queued fails its chords "the chord models aren't downloaded …". What `waiting` throws
  (the queue's stop) propagates through `hear` as itself, never as `ChordsUnavailable`: the job ends as the queue's
  stop, its audio kept, no sheet. `ChordModels.forget(audio)`, once the sheet is kept and never before: `:ml`'s
  checkpoints go then (MlChordModels, `forgetHeard`; the sheet kept only once its `autochords_mtime` is written, the
  keep's last write), so a keep that fails leaves them and Try again hears nothing again; `forget` never throws (what
  letting go throws logged, the folder left); a job refused after a whole hearing (the song ignored or its audio
  replaced meanwhile) never calls it, so its folder waits for the day-old sweep and MlChordModels' entry of it stays for the
  process's life; the start's sweep (`sweepOld`) takes those a day old under the hearings' one turn, none while it is
  held.
- `ChordModels`, `AudioUnreadable` and `ChordsUnavailable` live in :viewer's viewer.autochords (`:autochords` names
  them by typealias): :server, which the release ships, never depends on `:autochords`, whose `caracole/autochords/`
  data release-check.sh keeps out of the release.
- The phone notes no transcript or nothing-sung verdict of its own: `Relay.notedOf` of its own audio is the empty
  `Noted`, which is `notedIn` of a phone-made raw (it holds neither), so the computer's re-lay of a phone-made sheet
  is the phone's.
- The app's chords (E22): `PhoneDeps.chords` is `PhoneChords.of` (src/ml's, both builds of the ml shell: `:ml`'s
  `MlChordModels` over the folder the models' job installs, `forgetHeard`, the device's reasons with this APK's ABIs,
  `BuildConfig.ML_ABIS`; src/noMl's, a build without `:ml`: null, and `audioProblem()` says auto-chords isn't on the
  phone); `PhoneDeps.models` is its default (`ModelFiles.carried()`: `:ml`'s pins). `PhoneChords.sweep` after
  `Phone.start` (`Caracole.afterStart`), a failure logged (`guarded`). A device test sets `PhoneChords.anyPhoneHearsForTests` (the emulator's
  2 GB) and `Caracole.examinerForTests`.
  ChordsEndToEndTest (`device-test.sh --models --sites chords
  ChordsEndToEndTest`; `--models` pushes the models with none of `:ml`'s classes) installs the pushed models through
  the models' job (copied into `stateDir/models/.c1.kept/`, hashed again by `ModelsSource.fetch`, nothing asked, the
  real manifest written), stages hearing.mp3 through `Phone.audio`, queues its job on the real queue against
  fake_sites' `chords` (LRCLIB timing the clip's song): Ready, "chords over the lyrics", the sheet's `heard` back to
  Harte labels at B1's WCSR and beats F against models.jsonl's hearing, LRCLIB's requests alone, the maker's members,
  the checkpoints gone; `:ml` killed mid-job (long.wav) fails the chords in `DIED`'s words, the library page
  answering; and `hear`'s contract on the real process (what `waiting` throws, as itself; `BUSY`).
- `Phone.audio` (`AudioStore(stateDir, PhoneDeps.examiner)`, by default `NO_EXAMINER`, which reads no file); `tidy`
  runs as the phone starts and after a sync's take, a write of its own, never under `held`.
- The app's examiner, `PhoneExaminer`, a build with `:ml`'s (src/ml, beside `:autochords`, an implementation then;
  src/noMl's refuses every file, its routes refusing first anyway): its length `:autochords`' `AudioLengths` by
  the format the store gives (a spool has no extension): an MP3's `MpegFrames` count (mpeg_frames.py's port) where
  its first frame names none, else `MpegHeader`'s; an M4A's sound track's `mdhd` (`Mp4.Track.sound`: none with no
  sound track, refused); FLAC's STREAMINFO; `Ogg`; `Pcm`. Its tags Android's (MediaMetadataRetriever: artist, then
  album artist, title, album; none where it can't read them). A known divergence, kept: a WAV's and an AIFF's ID3
  chunk, which mutagen reads on the computer, Android doesn't, so their guess comes from the file's name (the
  dialog's fields are editable). AudioLengthsTest holds each length to the computer's store's over
  vectors/web/audio_routes.jsonl's `examine` records, to the bit; AudioRoutesOnDeviceTest the real one.
- server/routes' `AudioRoutes(parts, store, problem)`, web/audio_routes.py's three routes: `POST /audio/upload`
  (`Route(spool = true)`: App hands its answer the body as a stream, a test's bytes wrapped, refused 413 by its
  Content-Length past the limit; LocalServer streams it from the socket, never whole in the heap, 413 in server.py's
  words before reading a body past it, a body ended short of its Content-Length a 400 in server.py's words ("That
  body is shorter than it said it was."), never a whole upload, and an answer that left it unread says `Connection:
  close`, CIO dropping the rest, never reading it as a request; a chunked one past the limit is drained uncapped,
  behind the launch secret), `POST /audio`, `POST /audio/drop`, in their words and statuses (the store's
  refusals; `NOT_HERE` with `Phone.audioProblem()`'s reason; a song with a sheet or ignored; `WAITS`); the store's
  `held` from what Make sheet and a drop read of the queue to what they change, an upload's `named`
  (`JobCommands.uploadsNamed`, jobs.uploads_named) read under it; `sweep` at each upload; the route closes the
  stream on every end. A song by name is the job's to add (the phone writes no wanted.txt, so its note is none).
  `namesOf` is audio_sheet.names_of (`bareName`: pathlib's stem, music.py's track number). `server.audio`
  (`ServerControls.audio`, `Phone.audioProblem()`): `audio_member`'s shape, `ok` true with `AUDIO_MAX` and
  `too_big`, `VIDEO_MAX` and `video_too_big`, where it is null. vectors/web/audio_routes.jsonl (tests/test_conformance_audio_routes.py, area `web`; each step's `keys` its
  answer's members in Python's order, `out` being written with sorted keys):
  each route over scenes of one library (a sheet, ignored, a purchase, YouTube's audio, a file given), the computer's
  reader's reads recorded for the phone's fake examiner, the routes' limits, `audio_member` where it makes sheets,
  and `examine` over the fixtures; `WebReplay.audioRoutes` (AudioRoutesReplay), AudioRoutesTest, LibraryPageTest,
  LocalServerTest's spooled bodies.
- vectors/lookup/audio_sheet.jsonl (`AudioSheetReplay`, area `audio-sheet`): Python's job with fake models over the
  fake lyrics sites, replayed through AudioRunner with a fake ChordModels answering the record's `heard`; compared
  apart: the lyrics stage's words, a failing hearing's chords words, the events' runs, the pauses, the maker's side,
  the kv the phone never writes, and `provider:lrclib` where LRCLIB errs (the lookup's envelope records the error, the
  job's bulk pass none); and a phone-made sheet re-laid alike on both sides. AudioRunnerTest through the
  real queue.

### A sheet from a YouTube video on the phone

- server/lookups' `YouTubeSheetRunner`, `caracole youtube --sheet --progress [--url=URL] --song="A - T"`
  (`commands["youtube"]`, key `youtube:<song key>`), youtube_sheet.py's job: `StagedSheet`, the stages it shares with
  `AudioRunner` (song, lyrics, vocals, words, chords, pdf, pages: one class, `AudioRunner` and it its subclasses), its
  audio stage youtube_fetch.py's `_one` for the song; its words youtube_sheet.py's constants from
  data/caracole/library/youtube_sheet.json (tests/test_conformance_youtube_sheet.py), the rest audio_sheet.json's.
  Before any stage `Phone.youtubeProblem()` (`YouTubeSheetRunner.problemOf`: YouTube off in the computer's settings,
  `AudioRunner.problemOf`'s reasons, no `PhoneDeps.youtube`, `YouTubeEngine.ready()`) refuses "caracole makes no sheet
  from YouTube here: …", exit 1.
- song: found or added (a song by name added with the album and length its request named, `JobSpec.song` read as
  `JobContext.adds`, never the argv, as wanted.txt's line keeps them on the computer: `_the_song(album=,
  duration_ms=)`, so LRCLIB is asked with that length), refused with audio of its own (an upload of `AudioStore`'s, or an `audio_path` that isn't its
  `youtube:` record's: `_still_ours`) or `[youtube]` "none" with no video given, never for a human sheet in a job asked
  for now (the owner's choice of 2026-12-04: the auto sheet made beside it), an automatic job still refusing any sheet
  (`HAS_SHEET`, Due.songs' rule); `--url` noted under `[youtube]`
  (`OverrideWriters.addYoutube`, overrides.py's `add_youtube`, vectors/library/overrides_writes.jsonl).
- audio: `YouTubeAudio.sweep` first; the video's audio kept already, done; cooling, skipped in the runner's words;
  else through core.youtube's `YtDlp` over the engine's process (its budget PhoneConfig's `youtube`, the product's,
  never the bench's lifted cap; its pauses; one run at a time; a block recorded by the runner alone, the job sending
  `Alerts.blocked`), the database reached a write a touch (`YtDlp.Writes`), its pauses and its process's wait
  (`YouTubeSheetRunner.Yielding`, the run on a thread of its own) letting the queued lookups go first each second; the
  pasted video, else the search's pick (`Choose.choose` past `skip`), into `cache/youtube/.part-<id>-…/`, then moved to
  `<id>-<video>.m4a` and linked, and where it is the very sound the song's auto sheet was heard in (its SHA-256 the
  version's `audio_sha16`: a sheet made while the phone still deleted it) its `autochords_mtime` with it, so nothing
  is heard again. A video that can't be had (unavailable, or `PassedOver`: no m4a stream) is unusable
  pasted and into `skip` searched, the stage failed; a run never started (`NotSent`: the bench's run going) a wait in
  the phone's words, counted against nothing; yt-dlp out of date (`ExtractorOutdated`) or the gate's refusal
  (`GateRefused`), a host's problem, the stage failed in their words, a wait, counted against nothing; a run the
  phone cut off (`RunCutOff`: the `:youtube` process gone unasked) an error, counted against nothing; any other error
  counted against the video (the data's `network` pattern aside, the gate's tunnel that couldn't connect, 502 or 504,
  among it), given up at `give_up_after`; a stop of the queue closes the process (`ProcessYtDlp.close`) and keeps
  nothing. A download the decoder refuses fails the chords "audio the phone can't read: …", noted (kv
  `youtube-unheard:<id>`: the video, when, the words) so the automatic pass never takes that video again within 30
  days once the sweep lets its audio go; a sheet kept forgets the note (YouTubeUnheardTest).
- chords as `AudioRunner`'s, credited to the video (`AutoSheet.youtubeCredit`), the version's `raw.youtube` and
  `url` the video's, the maker the phone's with no `audio_name`; the decoded length said beside yt-dlp's (the job's
  Output and the `caracole.youtube` log). The audio stays, the song's recording (the owner's word of 2026-12-27), while
  the song has a sheet, human or auto; a download no sheet was made of `YouTubeAudio.KEPT_FOR` (3 days), one a file
  given replaced until the next sweep, at the next job and as the phone starts (a file a song links that its record
  doesn't name aged by its own time); its folder `stateDir/cache/youtube/`, the app's files folder, not Android's
  cacheDir, which may be cleared under a song that links it; the recording's Remove (`YouTubeAudio.letGo`: file,
  `audio_path`, `audio_mtime`, the record's `audio`) and the song's removal delete it (`LibraryStore.youtubeDir`,
  removal.py's `youtube_audio`).
- vectors/lookup/youtube_sheet.jsonl (`YouTubeSheetReplay`, area `youtube-sheet`): Python's job over FakeYtDlp, fake
  models and the fake lyrics sites, replayed through the runner with a `Plan` of the record's yt-dlp (its runs
  compared) and `at_yield` written at the chords' yield alone; compared apart: AudioSheetReplay's (YouTube's last run,
  `http:last_request:youtube`, both runners keep, compared); the done line's requests (`out.sent`, commands/youtube.py's `sent_words`); no model run where Python's sheet was up
  to date. Its records hold the error ladder (a network error, a counted one, a third failure pasted and searched).
  YouTubeSheetRunnerTest through the real queue; YouTubeAudioTest the sweep and the removal.
- server/lookups' `YouTubeVideoRunner`, `caracole youtube --video=URL|ID [--progress]` (commands/youtube.py's `_video`
  and `_thumbnails`; `YouTubeRunners` sends `--video` to it, every other `youtube` line to the sheet's), a job of no
  song's: a link that names no video exits 2; `SearchGate.videoGate` first (read within 30 days, YouTube off in the
  computer's settings in the computer's words, `Phone.youtubeProblem()`, cooling, the hour's 20, a failure lately),
  then one yt-dlp run (budget 1, run `youtube-search:video:<id>:<time>`, `Yielding`, a write a touch), its record
  kept and its failure forgotten (a block the runner's, its alert the job's; an error `Health.recordError` and
  `recordFailure`; `NotSent` counted against nothing), then the thumbnail through `Clients.named` (the provider's own
  policy and the run's name, as `make_client`'s bulk client: `ytimg`'s budget 20, no pause), its own block, cooldown
  and alert. Its words youtube.json's `video_cmd` (commands/youtube.py's constants). vectors/youtube/video_cmd.jsonl
  (`YouTubeVideoReplay`, area `youtube-video`): the command over FakeYtDlp and a fake i.ytimg.com, replayed with the
  record's answers; apart, `http:last_request:`, `songs:key_version` and the events' times. Its run's ladder and the
  thumbnail are `YouTubeAsk`'s, which the search's shares.
- server/lookups' `YouTubeSearchRunner`, `caracole youtube --search=QUERY [--progress]` (commands/youtube.py's
  `_search`; `YouTubeRunners` sends `--search` to it, and refuses it with `--video`, exit 2), a job of no song's: the
  query's words joined by one space; no word, or `Phone.youtubeProblem()`, not searched; `SearchGate.gate` first
  (searched within 30 days, cooling, the hour's 20 shared with the pasted videos' reads, a failure lately; on any
  network, as it was asked for now: only an automatic job waits for Wi-Fi, `YouTubeSheetRunner.METERED`), then one run
  for youtube.json's `search.results` videos (`YouTubeAsk.ask`: budget 1, run `youtube-search:<time>`), those that
  aren't live kept under `youtube-search:<key>` with the query (or none), then a thumbnail each
  (`YouTubeAsk.thumbnails`: one missing or failing goes on to the next, a block or a spent budget stops the rest). Its
  words youtube.json's `search_cmd`
  and `video_cmd`. vectors/youtube/search_cmd.jsonl (`YouTubeSearchReplay`, area `youtube-search`), replayed as the
  video's.
- server/routes' `YouTubeRoutes`, web/youtube_routes.py on the phone: `POST /youtube` (`youtube --sheet --progress
  --url=… --song=…` queued under `youtube:<key>`, a song by its id and `identity` or by name, the job adding one the
  library hasn't, its album and length on the spec (`JobSpec.song`): no wanted.txt, so no note; asked again while it
  waits, that job the answer), `POST /request` with `youtube` handed to it by LibraryRoutes,
  `GET /api/youtube/video` (no request: the gate, the video read, the name guessed by `SongNames.readNames`, the
  library's song by its record, its `[youtube]` or the name), `POST /youtube/video` (`youtube --video` queued under
  `youtube-search:video:<id>` when `auto`), `POST /youtube/search` (`youtube --search` queued under
  `youtube-search:<key>` when its gate, whether it names an artist read as /api/search reads it, says `auto`), `GET /youtube/thumb/<id>.jpg` (`Thumbs.read`, a policy that runs
  nothing); /api/search's `youtube` (Found, `SearchRoutes.YouTubeAsked`: `Phone.youtubeProblem()`, read
  before the search's own read; each video's `names` by `SongNames.videoNames`, the answer's own read with the first
  one's title and channel, `SongNames.readNames`' `video`, song_names.py's rule 5), whose rows library.js draws and
  which sends nothing; refused as caracole serve
  refuses, `Phone.youtubeProblem()` its reason ("No sheets from YouTube here:
  …"); form routes, so App's cross-origin check and token hold. `server.youtube` `{ok, why, off}` and the request
  form's YouTube field where ok (`ServerControls.youtube`: `Phone.youtubeOffered()`, the design's §5.6, YouTube
  cooling down after the problem's reasons, `YouTubeRoutes.COOLING`), its line "its lyrics from the lyrics sites"
  (library_page.py's `_request_form(hears=)`: the lyrics heard from the video only where `server.transcribe.hears`,
  never on the phone, whose `transcribe.why` is "No lyrics site has its words. The computer hears them from its own
  audio of this song.", `LibraryPage.TRANSCRIBE_PROBLEM`; library.js says so in Make sheet's title too). vectors/web/youtube_routes.jsonl (`WebReplay.youtubeRoutes`,
  YouTubeRoutesReplay: each answer's member order too, the song the job adds against wanted.txt's line there),
  library_page.json's cases with `youtube` (the field drawn, a why).

### Alerts and backups on the phone

- **Alerts** (the app's `AndroidAlerts`, core.health's `Alerts`, Caracole's from the phone's start), notifications on
  the `alerts` channel:
  - each titled by what happened, without the app's name (Android prints it above), with a text and one button
    (`AndroidAlerts.post`'s action);
  - `blocked`: InteractiveAsk's block of a lookup, once a lookup, titled "<provider name> blocked caracole"
    (`LookupWords.NAMES`), its text "Nothing is asked of it until <the cooldown's end>", Open Sites (`LibraryAt`
    "sites"); once a cooldown, the cooldown
    posted kept in the app's preferences (`AndroidAlerts.PREFS`), so a second block of the same cooldown posts none. On
    the computer a lookup sends none; the phone has no nightly run to tell;
  - `failed`: a job that failed (Assembly's `afterJob`, through `JobQueue.onEnd`) while no screen of the app's is
    started (the activities' lifecycle; one started before the alerts were made counts by the process's importance
    until a screen stops), titled by its line (`JobViews.line`), its text the job's display, Open the Journal
    (`LibraryAt` "journal"); `outdated`, "YouTube audio out of date", Open Settings;
  - nothing posted without the right to notify (`areNotificationsEnabled`); AlertsTest on the device.
- **Backups** (core.backup, `Backups`): the take's backup made public, with labels (`by-hand`, `daily`,
  `before-sync`, `before-restore`: the one a restore's `backupFirst` makes in its write, of the library as it was, so
  it can be undone; with no room for it, restored all the same with no way back, `Restored.undoable` false and the
  job's line saying so, the owner's choice of 2026-12-20; made only once the restore's checks pass, taking an older
  one's place only once the tables came back and deleted again when the restore changed nothing, none for a restore
  run again after `PartlyRestored`, so refused or retried restores never rotate out the way back), the newest `KEEP` (3) of each label, SQLite's quick check before a copy takes an old one's place, none
  made without twice the room (`freeSpace`), `stateDir/backups/<label>-<UTC time>.sqlite`:
  - the library's tables (`BackupTables.TABLES`: songs, versions, files, removed, kv and the phone's), the index tables
    empty, and the library's kept files by SHA-256 in `stateDir/backups/blobs/`, each read once and checked as it is
    copied, shared between backups and gone with the last that names it (`sweep`); a file that can't be read or no
    longer holds its row's bytes is never kept as them (`Backup.missing` counts those a backup lacks, its job's line
    says so), and a blob that can't be written makes no backup;
  - `Take.backupBeforeSync(db, stateDir, now, store)` is the `before-sync` one, its store required, so every take keeps
    the files too (an older app's before-sync copies hold the tables alone);
  - `delete(stateDir, names)`: the owner's Delete and Delete all, under the rotate/sweep lock: only a backup's name
    of the folder (no path, no `..`), a regular file never a link, each deleted unless an export or restore holds it
    (`Deleted.held`), then the blobs no backup names any more swept (none while a backup is being made); `Deleted`
    says what went and the bytes freed; while a library is partly restored (`RESTORING`), nothing: every backup held,
    nothing swept, as a restore run again needs them;
  - `exportTo`: one zip of the copy and `blobs/<sha256>`, `exportName` its name, refused for a backup that lacks a
    blob; a backup being exported or restored is never rotated out nor its blobs swept until its export or restore
    ends (held from start to end), and no sweep deletes anything while a backup is being made (`making`), whatever
    ends beside them (a take-in, another backup);
  - `takeIn`: such a zip (from this phone or another) taken in as a backup labelled `from-a-file` (`FROM_FILE`, never
    one `make` takes; named by the copy's own time, its newest `KEEP` kept), then restored as any backup is: read
    whole into a staging folder of its own (`backups/.take-<hex>.part/`, swept by the next take-in or backup unless
    live), its members one copy named as a backup is and `blobs/<64 hex>` alone (a member's name never a path),
    each blob checked by its SHA-256, the copy's quick check, its schema `restorable`, its kept files exactly the
    blobs, `takeInMax` read at most (`SyncFiles.IMPORT_MAX`) and `takeInMembers` members (200,000), none without
    twice its size free where the provider says it, and none staged past leaving `TAKE_IN_ROOM` (128 MiB) free,
    checked as each member starts and every 4 MiB; otherwise `NotABackupFile` in words, the folder as it was; placed
    under the rotate/sweep lock; its zip stream closed as it ends, the caller's stream left open (`exportTo`'s too);
  - `restore(database, lib, file)`: in one write, this side's own records read (`OwnRecords.document`), the tables put
    back exactly, and those records written over them (`OwnRecords.putBack`), one savepoint; then each kept file whose
    bytes its file doesn't hold written from its blob, each kept file of before that the backup doesn't name deleted
    while it holds its row's bytes, each song's lyrics files as its row has them (`Restored`: written, removed);
  - a backup of an older schema (an earlier release's) restored from a copy of it brought through the pending
    migrations first (`BackupTables.migratedCopy`: migrations.json's, as the database runs them, `.part` beside it,
    deleted after; the backup itself untouched; a migration that fails changes nothing); one of a newer schema, or of
    none, refused ("is no backup of this caracole's (schema N, not M)"); `Backup.schema` its `user_version`, which
    the Backups screen's line names where it isn't the phone's (`BackupRows.schemaSaid`: older, newer, or none),
    its Restore offered only where `Backups.restorable` (the restore's own rule) takes it (`BackupRows.canRestore`);
    a backup made next sweeps what a killed copy left, a `.part` and its `-journal`, `-wal`, `-shm`;
  - refused whole, nothing changed, unless every kept file the backup names is held by its file now or by its blob,
    checked by its SHA-256 (`NotRestorable`), and every path of the rows is a place in the library (no link); a write
    that fails after the tables came back is `PartlyRestored` ("restore it again"), so no restore leaves a row naming
    bytes no file holds;
  - `OwnRecords`: what a restore keeps as it is now (Politeness's "Two caracoles, each its own politeness"): `provider:`,
    `http:last_request:`, the global records that gate a request (`gtptabs:unusable:`, `ug:artist_url:`,
    `ug:pasted_tab:`, `ug:unreadable:`, `youtube-search:`, `youtube-outdated`, `phone:youtube-auto`, `youtube-runs` and
    the bench's `ytbench:runs`, the day's yt-dlp runs), `sync:` (so a
    restored library is the phone's change at the next sync: §11 Q11's default), `phone:settings`, `phone:schema`, the
    index push's notes and every index's progress records, what the whole exports it merged read (`index:merged`,
    which a sync asks the computer by), the site catalogues' (`catalogues:`: the file the index
    tables took last, GitHub's ask-again time, a download waiting for a go-ahead, the offer made, the weekly look's
    time, note and the file the page said: a restore never touches those tables, so a tap after one says Up to date
    exactly when they hold the newest file) and `phone:catalogues-check`, the weekly look's switch, the chord
    models' (`models:`: what was installed, a note beside files no backup holds and a restore never touches, and
    GitHub's ask-again time), and each song's
    records that gate a request (`SONGS`:
    `megalobiz:checked:` and the other 30-day checks, iReal Pro's `ireal:checked:` among them,
    `ug:artist_page_checked:`, `youtube-unheard:`) by the song's identity key; the rest of kv, and the songs' own
    columns, are the library's. BackupsTest's `everyIndexsProgressRecordAndEverySongsRecordHasADecision` holds every
    site's index records (index_transfer.SITES' kv) among the kept, and every per-song record (songs._PER_SONG_KV)
    in `SONGS` or named the library's there: a new one fails it until it is decided;
  - BackupsTest on the JVM.
- **The jobs**: server/lookups' `BackupRunner`, `backup --label LABEL` and `backup --restore NAME` (a name in
  `stateDir/backups/` alone, a `before-restore` backup made first at the runner's clock), run as jobs of the phone's own (`backup(label)`, `restore(backup)`: PhoneKinds' backup
  and restore kinds, their words JobViews'), so on the queue's one worker, never beside a lookup's write or the
  catalogues' import (their download may still be on its way: it writes nothing); a restore
  owes every page again in its savepoint (`owePages`: each `render:<id>:phone` and `phone:render-build` forgotten, and
  the backup's `pages:design` with its Not now, as all are drawn in this build's design),
  and the phone then reloads the mirror, forgets the search's answers and queues the render job, after one done or one
  failed once its tables came back, wherever it was asked (`Phone.afterRestore`: the Backups screen, the Journal's Try
  again). Meanwhile written-pages' gating serves none of the phone's pages whose bytes or
  unit the restored records no longer match, a songbook's as a song's, until the render job makes them again, its
  songbooks' through `SongbookPagesImpl.renderOwn` (BackupRunnerTest). A saved copy is taken in as a third job,
  `takeIn(name, key, open)`, PhoneKinds' take-in kind (no command line: the document opened as it runs), its
  outcome the backup's name (`BackupRunner.takenIn`), so it is serialized with makes, restores and syncs' backups and
  outlives the screen.
- **The app**: `BackupsActivity` (Settings' Backups row, under the pages' head; the owner's "All" of 2026-12-28): a box of
  what can be done, Back up now with when the last one was made (`BackupRows.last`, Settings' row's words: of those the
  phone made, `lastMade`, never a file's), Restore from
  a file and How backups work (a dialog), then every backup in one list, On this phone, newest first whatever its
  kind, which its line says (`labelOf`), a row a backup: Restore (`RESTORE_TAG`),
  asked first, and its ⋯ (`MENU_TAG`), Save a copy through `ACTION_CREATE_DOCUMENT` (`application/zip`), none for
  a backup missing files, and Delete (asked first: `Backups.delete` off the main thread, not a job: it holds the
  backups' own lock, and leaves a backup an export or restore holds; awaited in `Caracole.background`, the companion's
  `deleting`, so the screen that comes back after a rotation says it and lists the backups as they are), a
  `before-restore` one too; Delete all backups
  under the list while there are any it deletes (`BackupRows.deleteAll`: every backup but `before-restore`'s, the way
  back from a restore, kept, the owner's choice of 2026-12-22; asked first, with what they take in all, a kept file
  counted once, `Backups.takes`, as beside the list's head), the status
  line saying what went, was freed and was kept; Restore from a file (`restore_file`) through `ACTION_OPEN_DOCUMENT` (`ZIPS`), the file
  taken in as the take-in job, awaited in `Caracole.background` (the companion's `taking`, so the screen that comes
  back after a rotation awaits it too, and asks its Restore; one left, not turned, forgets it), listed as From a file and
  its Restore asked at once (How backups work says the two ways to a new phone, that or Settings' Export and Import a file:
  `allowBackup` stays false); a backup by hand and a restore awaited the same way (the companion's `asking`: the last
  thing asked alone is said again by the screen that comes back); `BackupWorker`, the daily backup, a periodic
  WorkManager job while the phone is idle and its battery isn't low, which queues the backup and waits for it, kept
  scheduled by `AndroidAlerts` at each start (the one start-time hook the app gives this lane). BackupsTest on the
  device.
