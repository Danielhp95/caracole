# Moving between pages: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A press that loads another page is answered at once (a tint on the page, a bar in the app), and leaving a
sheet brings the library back quickly and at the reader's place: a cheap library page on both servers, ‹ going back
in history, the WebView's back/forward cache, and the library's first screen first.

**Architecture:** Three lanes in three worktrees, merged in the order S, P, A. Lane S (servers) keeps each sheet's key
by what it reads and the library page's data between requests, on caracole serve and the phone's server, and sends the
library page `private, no-cache` with an ETag and a token. Lane P (pages) changes only library_assets/, viewer/ and the
Guitar Pro page's script and styles, which both sides serve byte for byte. Lane A (app) adds the native bar, the
back/forward cache behind a spike, and the acceptance probe.

**Tech Stack:** Python 3.14 (caracole serve), plain JS and CSS (the pages), Kotlin (android :core, :viewer, :server,
:e2e, :app), pytest with Chromium (`helpers.browser`), Gradle, the conformance corpus, the emulator through
`android/scripts/device-test.sh`.

**Spec:** `docs/superpowers/specs/2026-12-11-page-transitions-design.md` (the authority; its "Planner's calls" are
the controller's to rule on). The evidence: `/home/dani/Projects/caracole/.superpowers/research/2026-12-11-transitions.md`
(§N below), its probes in `/home/dani/Projects/caracole/.superpowers/sdd/transitions/scratch/`.

## Global Constraints

- Every agent keeps `/home/dani/Projects/caracole/.superpowers/sdd/transitions/rules.md` (the shared laptop's lock,
  the emulator, servers, deletions, no live request, no subagents). Each lane works in its own worktree, cut from
  `feat/page-transitions`, on its own branch (suggested: `feat/transitions-servers`, `-pages`, `-app`); never push,
  never merge.
- Heavy jobs only under `flock -w 3000 /run/user/1000/caracole-heavy.lock nice -n 19 <command>`: every Gradle run,
  every device-test.sh run, a corpus regeneration, a pytest run of more than three files or with workers, a browser
  script over a minute (`big_library measure`). Below, `LOCK` stands for that prefix.
- Tests through `nix develop -c pytest …` from the worktree's root; Gradle through `nix develop ./android -c gradle -p
  android …`. Never a live request in a test.
- The pages: no network, elements by `createElement`/`textContent`, never `innerHTML`; `-webkit-tap-highlight-color`
  stays `transparent` (the owner's ask of 2026-11-23).
- `PAGES_VERSION` goes 10 → 11 once, in Task P1, and nowhere else.
- The corpus is never edited by hand: `LOCK env CARACOLE_CORPUS=write nix develop -c pytest -q -n 0
  tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`, in the same commit as the
  change that moves it, then `LOCK nix develop ./android -c gradle -p android :server:test :viewer:test`; a Kotlin
  failure there is conformance drift: stop and report.
- Exact values: the bar 3 dp, `@color/accent`, shown 100 ms after its start, fading in over 100 ms, a 30 s safety
  stop; the kept page 300 s at most (`KEPT_SECONDS`, `KEPT_MILLIS`); the key memo 8,192 entries (`MEMO_SIZE`,
  `KeyMemo.SIZE`); the library page's `Cache-Control: private, no-cache`; the `pressed` class 3 s at most; the first
  screen 60 lines (`FIRST_SCREEN`).
- caracole serve writes nothing new: the kept page and the key memo are in memory. The phone's one new file is
  `stateDir/cache/page/keys.json`.
- Docs in the same commit as the behaviour: docs/usage.md where a user sees it, each touched folder's AGENTS.md,
  android/README.md for the app. Conventional commits scoped by area; no Claude or AI attribution anywhere.
- Lane files (a lane touches no other lane's files; the shared ones below say who owns what):

  | Lane | Files |
  |---|---|
  | S | src/caracole/keys.py, library_page.py, inline.py, page_log.py, web/{library_kept.py (new), library_routes.py, app.py, jobs.py, jobs_routes.py, AGENTS.md}; tests/helpers/big_library.py; tests/test_keys_memo.py, test_web_library_kept.py, test_web_library_headers.py (new), test_big_library.py, test_conformance_library_page.py; android/core db/Database.kt; android/viewer sheet/{MusicKeys.kt, KeyMemo.kt (new)}; android/server page/{PageRoutes.kt, LibraryPage.kt, KeptPage.kt (new)}, jobs/{JobQueue.kt, JobsRoutes.kt}, Assembly.kt, its Inline; android/e2e PageBuildBench.kt (new); their tests |
  | P | src/caracole/viewer/{layers.js, viewer.js, harptab.js, viewer.css, harptab.css, page.py, AGENTS.md}; src/caracole/web/{guitar.js, guitar.css}; src/caracole/library_assets/{base.css, library.css, library.js, requests.js, drawn.js, AGENTS.md}; tests/test_viewer_back.py, test_pressed_tint.py, test_library_first_screen.py, test_library_restore.py (new), test_pages_design.py, test_library_page.py |
  | A | android/app/** (MainActivity.kt, PageLoad.kt and LoadBar.kt (new), activity_main.xml, build.gradle.kts, androidTest classes); android/scripts/device-set.py |
  | shared | docs/usage.md: P alone. android/AGENTS.md: S its server and :viewer sections, A its app section. android/README.md: S and A each their own section ("Performance notes" is S's in S1 and A's in A4: A4 adds below S1's lines). src/caracole/web/AGENTS.md: S, but for its Guitar Pro page bullet, P's. tests/conformance/vectors/**: generated; S6 and P1–P3 each regenerate theirs; at P's merge the controller regenerates on the merged tree. |

- Waits: P4 starts once S is merged into `feat/page-transitions` (it reads S6's `server.page` and `?page=1`); A3
  starts at once if the spike restores the library with `no-store`, else once S is merged; A4 starts once S and P are
  merged. Each waiting task rebases its lane onto `feat/page-transitions` first.

## Review Focus

1. **Back over a layer is no page load.** A Back that closes a sheet's settings or a chord's card (a same-document
   entry) must start no bar and reload nothing: Task A1's `backOverALayerStartsNoBar` and `PageLoadTest`'s
   same-document cases.
2. **‹ from a sheet opened on another tab or under a search.** The library was at `/#tab=songbooks` or `/#q=muse`;
   the referrer has no fragment, so ‹ must still go back, and the library come back on that tab, with that search:
   Task P1's `test_back_returns_to_the_tab_and_search_it_left`.
3. **A kept page while requests run.** The kept data must never carry an old request's `busy` or `jobs`: Task S4's
   `test_a_kept_page_says_the_requests_of_now`.
4. **Two pages asked at once** (a laptop and a phone's browser on one caracole serve): one build, both answers whole:
   Task S4's `test_two_requests_at_once_build_once`.
5. **A page restored after its server restarted** (caracole serve restarted while the sheet showed; its form token
   is another): the restored page reloads once, never says the server can't answer: Task P4's
   `test_a_restored_page_whose_server_restarted_reloads_once`.

---

## Lane S: servers (D2)

### Task S1: Where the phone's build goes

**Files:**
- Modify: `tests/helpers/big_library.py` (`build` writes `folder/scenario.json` as `{}`, so that
  `python -m tests.helpers.e2e_library serve DIR PORT` serves it; its docstring says so)
- Modify: `tests/test_big_library.py`
- Create: `android/e2e/src/test/kotlin/io/github/danielhp95/caracole/e2e/PageBuildBench.kt`
- Modify: `android/README.md` ("Performance notes": the numbers)

**Interfaces:**
- Produces: the bench's line `PageBuildBench: {json}` with `songs`, `sync_s`, `build_ms` (the median of 3 warm
  `PageRoutes.library()`, its first, cold, as `build_cold_ms`), `data_ms` (`PhonePageData.data`), `keys_ms`
  (`MusicKeys.songKey` over every song), `keys_share` (`keys_ms / data_ms`), `mirrored_cold_ms`, `mirrored_ms`,
  `folders_ms` (listing every song's folder), `dumps_ms` (`PyJson.dumps` of the data), `served_ms`
  (`LibraryPage.withServer` and `served`), and `top`: the 15 methods most sampled during one `data` call (a
  `jdk.jfr.Recording` of `jdk.ExecutionSample` every 10 ms, read back with `RecordingFile`), each with its share.
- Produces for S3: the gate. `keys_share >= 0.40` → S3 is built; below, S3 is skipped and the lane's report names
  what the numbers do.

- [ ] **Step 1: Test first.** In `tests/test_big_library.py`, `test_the_built_library_can_be_served_as_a_computer`:
  `build(tmp_path / "big", songs=20)` leaves `tmp_path / "big" / "scenario.json"` reading `{}`, and
  `helpers.e2e_library.Computer(tmp_path / "big")` reads its config. Run `nix develop -c pytest -q
  tests/test_big_library.py`: FAIL (no scenario.json).
- [ ] **Step 2:** Write it in `build`; the test passes.
- [ ] **Step 3: The bench.** `PageBuildBench` (a `*Bench`, so `bench` alone runs it) takes the computer's address
  and a home folder from the system properties tests/test_android_e2e.py passes the :e2e tests (read that file for
  their names; without them, skipped with that said), syncs a `ScenarioPhone` there once (a home already synced is
  reused), then measures as above, printing the line and writing it to `home/page-build.json`. Each measure is of
  the public calls named; nothing is added to main code for it.
- [ ] **Step 4: Run it.** `LOCK nix develop -c python -m tests.helpers.big_library build
  /home/dani/Projects/caracole/.superpowers/sdd/transitions/scratch/s1-big` (2,000 songs; the folder must not exist), start
  `nix develop -c python -m tests.helpers.e2e_library serve DIR PORT --address 127.0.0.1` on a free port in the
  background, run `LOCK nix develop ./android -c gradle -p android :e2e:bench --tests '*PageBuildBench'` with the
  properties, then stop the server. Expected: the line, `songs` 2000.
- [ ] **Step 5:** android/README.md, "Performance notes": a paragraph with the date, the emulator-free JVM's numbers,
  `keys_share`, and the gate's answer. Commit:

```bash
git add tests/helpers/big_library.py tests/test_big_library.py android/e2e/src/test/kotlin/io/github/danielhp95/caracole/e2e/PageBuildBench.kt android/README.md
git commit -m "test(e2e): PageBuildBench, where the phone's library page build goes, over big_library's 2,000 songs"
```

### Task S2: The computer's key memo

**Files:**
- Modify: `src/caracole/keys.py` (`_human_key`, `_auto_key`; the module's docstring, a paragraph on the memo)
- Create: `tests/test_keys_memo.py`

**Interfaces:**
- Produces (keys.py): `MEMO_SIZE = 8192`; `_identity(path: Path) -> tuple[int, int, int] | None` (`os.stat(path,
  follow_symlinks=False)`'s `st_ino`, `st_size`, `st_mtime_ns`; None where it can't be read);
  `_memo(name: tuple, compute: Callable[[], SongKey | None]) -> SongKey | None` (an insertion-ordered dict, the
  oldest dropped past `MEMO_SIZE`, under a `threading.Lock`; None is kept too); `forget_memo() -> None`.
- The human sheet's name: `("human", human.version_id, doc.version_id or None, raw's "tonality_name" as given or
  None, _identity(library_dir / doc.path) or None)`, taken after the named-with-its-mode shortcut, around the
  `_markup` read and `sheet_key`; the auto sheet's: `("auto", auto.version_id, _identity(library_dir / auto.path))`,
  after its `heard` shortcut.

- [ ] **Step 1: Write the failing tests** (`conn`, `cfg` fixtures; a song kept with a sheet.json whose
  `tonality_name` is "A" over Am G F E, as test_keys.py keeps one; `forget_memo()` in an autouse fixture):

```python
def test_a_sheets_key_is_estimated_once_until_its_sheet_changes(conn, cfg, monkeypatch):
    calls = counting(monkeypatch, keys, "sheet_key")
    first = song_key(conn, cfg.library_dir, song)
    assert song_key(conn, cfg.library_dir, song) == first and calls() == 1
    rewrite_sheet_json(cfg, song, chords=("C", "F", "G"))   # library.write_atomic: a new inode
    assert song_key(conn, cfg.library_dir, song) == SongKey("C", "tab") and calls() == 2

def test_a_new_tonality_is_estimated_again(...)              # upsert_version with tonality_name "C": calls() == 2
def test_an_auto_sheets_estimate_is_kept_by_its_file(...)   # estimate_key counted; the auto sheet rewritten: 2
def test_the_memo_keeps_at_most_its_size(...)               # MEMO_SIZE monkeypatched to 2, three songs: the first again
def test_the_memo_answers_as_a_fresh_estimate(conn, cfg):   # big_library.build(..., songs=40): every song_key equal
                                                            # with the memo forgotten before each and kept across
```

- [ ] **Step 2:** `nix develop -c pytest -q tests/test_keys_memo.py`: FAIL (`forget_memo` missing).
- [ ] **Step 3:** Implement the names above.
- [ ] **Step 4:** `nix develop -c pytest -q tests/test_keys_memo.py tests/test_keys.py`, then
  `nix develop -c pytest -q -n 0 tests/test_conformance_library_page.py`: PASS, no vector changed.
- [ ] **Step 5:** Commit `perf(keys): a sheet's key kept by what it is read from, its file's identity and its version's word`.

### Task S3: The phone's key memo, kept across a start (only if S1's gate says so)

**Files:**
- Create: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/sheet/KeyMemo.kt`,
  `android/viewer/src/test/kotlin/io/github/danielhp95/caracole/viewer/sheet/KeyMemoTest.kt`
- Modify: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/sheet/MusicKeys.kt` (`humanKey`,
  `autoKey`), `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/Assembly.kt` (load at the Phone's
  start, save after a page build), `.../server/page/PageRoutes.kt` (`afterBuild`), its test
- Modify: `android/AGENTS.md` (the :viewer keys bullet; the server's page bullet)

**Interfaces:**
- Produces: `object KeyMemo { const val SIZE = 8192; fun get(name: String, compute: () -> SongKey?): SongKey?;
  fun identity(file: File): String?; fun load(file: File, version: String); fun save(file: File, version: String):
  Boolean; fun clear() }`. `identity`: `Files.readAttributes(path, BasicFileAttributes::class.java, NOFOLLOW_LINKS)`'s
  `fileKey()`, `size()`, `lastModifiedTime().to(NANOSECONDS)` joined by `:`; null where it can't be read. Names as
  S2's, joined by `\u0000`. The file: `{"version": V, "keys": {name: {"key": K, "source": S} | null}}`, written to a
  temporary name beside it and renamed; one of another version, or unreadable, loads as empty; `save` writes only
  when entries were added since the last `load` or `save`, and answers whether it wrote.
- Produces: `PageRoutes(..., afterBuild: () -> Unit = {})`, called after each page built; Assembly passes
  `{ KeyMemo.save(File(deps.stateDir, "cache/page/keys.json"), deps.version) }` and calls `KeyMemo.load` with the
  same as the Phone is made.

- [ ] **Step 1: Failing tests** in KeyMemoTest: `aSheetsKeyIsEstimatedOnceUntilItsFileChanges` (a temp library with
  one kept sheet; `MusicKeys.songKey` twice, a counting `compute` through `KeyMemo.get` seen once; the file replaced
  by a rename: twice), `theFileRoundTripsUnderItsVersion`, `anotherVersionOrAnUnreadableFileLoadsEmpty`,
  `atMostSizeEntries`, `saveWritesOnlyWhatIsNew`. In PageRoutesTest: `aBuildSavesTheMemoAndAStartReadsIt`.
- [ ] **Step 2:** `LOCK nix develop ./android -c gradle -p android :viewer:test --tests '*KeyMemoTest'`: FAIL.
- [ ] **Step 3:** Implement. KeyMemo uses no JDK text API (the shared `ForbiddenApis` check): names are built by
  concatenation alone.
- [ ] **Step 4:** `LOCK nix develop ./android -c gradle -p android :viewer:test :server:test`: PASS (every keys
  replay of the corpus too).
- [ ] **Step 5:** Commit `perf(viewer): a sheet's key kept by its file's identity, and kept across the app's starts`.

### Task S4: caracole serve keeps the library page's data

**Files:**
- Modify: `src/caracole/inline.py`, `src/caracole/library_page.py` (`build_library_page` split; `assemble_page`),
  `src/caracole/page_log.py`, `src/caracole/web/app.py` (`WebApp.library`), `src/caracole/web/jobs.py`
  (`JobQueue.changes`), `src/caracole/web/library_routes.py` (`library`)
- Create: `src/caracole/web/library_kept.py`, `tests/test_web_library_kept.py`
- Modify: `src/caracole/web/AGENTS.md` (the library page's route), `src/caracole/AGENTS.md` (library_page in the todo
  step, if it describes `build_library_page`)

**Interfaces:**
- Produces (inline.py): `json_text(data: Any) -> str` (what `json_block` puts between its tags: compact,
  `ensure_ascii=False`, each `<` as `<`); `json_members(members: Sequence[tuple[str, str]]) -> str` (an object
  of those members, each value already `json_text`; equal to `json_text(dict(...))`); `json_block` uses `json_text`.
- Produces (library_page.py), `build_library_page` keeping its signature and its bytes:
  - `page_data(conn, cfg, overrides, now, *, served: bool, held: frozenset[int] = frozenset(), youtube=None, note=None)
    -> dict[str, Any]`: every member but `server`, in the page's order; with `served`, each song's `fetchable`.
  - `server_member(conn, cfg, overrides, controls: WebControls) -> dict[str, Any]`: today's `data["server"]`.
  - `with_server(data: Mapping[str, Any], server: Mapping[str, Any]) -> dict[str, Any]`: `server` put before
    `songbooks`, as today.
  - `assemble_page(data: Mapping[str, Any] | str, controls, *, problem, library_name, hears=False)`: a `str` is the
    JSON already written by `json_text`/`json_members`.
- Produces (library_kept.py): `KEPT_SECONDS = 300`; `fingerprint(cfg: Config, conn: sqlite3.Connection, changes: int)
  -> tuple` (the spec's table: caracole.sqlite's and `-wal`'s `(st_ino, st_size, st_mtime_ns)` or None,
  overrides.toml's and songbooks.toml's, each song folder's and each `_songbooks/<folder>`'s `st_mtime_ns`, the icons
  folder's, and `changes`); `@dataclass(frozen=True) class Kept: fingerprint: tuple; at: float; members:
  tuple[tuple[str, str], ...]; songs: int; held: str`; `class KeptLibrary(clock: Callable[[], float] =
  time.monotonic)` with `kept(fingerprint: tuple, build: Callable[[], dict[str, Any]], note: PageBuild) -> Kept`
  (one build at a time under a lock: a request that comes during a build waits for it and takes it when its
  fingerprint is the same) and `forget() -> None`; `payload(kept: Kept, server: Mapping[str, Any]) -> str`.
- Produces: `JobQueue.changes: int`, one more at each `submit` and each `_save`; `PageBuild.reused(kept: Kept)`: the
  log line as today, its held text the kept one's, ending "(kept)".

- [ ] **Step 1: Failing tests** in `tests/test_web_library_kept.py`, through `WebApp` as test_web_app.py makes one
  (a `FakeCaracole`-free `handle(Request("GET", "/", headers))`), 30 songs, `song_cards` counted by monkeypatch:

```python
def test_a_kept_page_is_byte_for_byte_the_page_built_afresh(app, conn, cfg): ...
    # two GETs; the second's body == build_library_page(conn, cfg, overrides, now, controls=same) with `generated`
    # the first's; song_cards counted once
def test_a_kept_page_says_the_requests_of_now(app, ...):   # a job submitted between the two GETs: its song in
    # server.busy and server.jobs of the second page, song_cards still counted once (Review Focus 3)
@pytest.mark.parametrize("write", ["database", "queue", "folder", "overrides", "songbooks", "songbook_folder",
                                   "icons", "time"])
def test_each_kind_of_write_builds_the_page_again(app, ..., write): # GET, the write, GET: counted twice, and where
    # the write shows (a status, a file's line, an ignore) the second page shows it
def test_nothing_changed_builds_nothing_for_five_minutes(...)      # the clock at 299 s: once; at 301 s: twice
def test_two_requests_at_once_build_once(...)                       # two threads, a build slowed by a monkeypatched
    # song_cards that waits on an Event: counted once, both bodies whole and equal (Review Focus 4)
def test_the_log_line_says_kept(caplog, ...)
```

  And in tests/test_inline.py (or the file that tests `json_block`): `json_members` equals `json_text` of the same
  dict, `<` escaped, for a member holding `</script>`.
- [ ] **Step 2:** `nix develop -c pytest -q tests/test_web_library_kept.py`: FAIL (no module).
- [ ] **Step 3:** Implement the names above; the route: overrides and `held` as today, `fingerprint`, `kept`, then
  `assemble_page(payload(kept, server_member(...)), controls, ...)`.
- [ ] **Step 4:** `LOCK nix develop -c pytest -q tests/test_web_library_kept.py tests/test_web_app.py
  tests/test_web_page.py tests/test_library_page.py tests/test_page_log.py`, and `nix develop -c pytest -q -n 0
  tests/test_conformance_library_page.py`: PASS, no vector changed.
- [ ] **Step 5:** web/AGENTS.md: the route's bullet says what is kept, the fingerprint's table and the 5 minutes, and
  that serve writes nothing for it. Commit `perf(web): the library page's data kept between requests until anything it reads changes`.

### Task S5: The phone keeps the library page's data

**Files:**
- Modify: `android/core/src/main/kotlin/io/github/danielhp95/caracole/core/db/Database.kt` (`writeCount`), its test
- Create: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/page/KeptPage.kt`,
  `android/server/src/test/kotlin/io/github/danielhp95/caracole/server/page/KeptPageTest.kt`
- Modify: `.../server/page/PageRoutes.kt`, `.../server/page/LibraryPage.kt`, the server's `Inline`,
  `.../server/jobs/JobQueue.kt` (`changes`), `.../server/Assembly.kt` (the fingerprint, `forgetPages`),
  `PageRoutesTest.kt`
- Modify: `android/AGENTS.md` (the server's page bullet)

**Interfaces:**
- Consumes: S4's shape (members as text, `server` spliced before `songbooks`), S3's `KeyMemo.clear()` (if S3 was built).
- Produces: `Database.writeCount: Long` (one more as each write block ends, committed or not); `JobQueue.changes: Long`;
  `Inline.jsonText(e: JsonElement): String`, `Inline.jsonMembers(members: List<Pair<String, String>>): String`;
  `LibraryPage.serverMember(controls: ServerControls): JsonObject`, `LibraryPage.withFetchable(data: JsonObject, held:
  Set<Long>): JsonObject` (`withServer` = both, unchanged in its output), `LibraryPage.served(payload: String,
  controls, libraryName): String`; `class KeptPage(val clock: () -> Long = System::currentTimeMillis)` with
  `fun kept(fingerprint: List<Any?>, build: () -> JsonObject): Kept`, `fun forget()`, `data class Kept(val
  fingerprint: List<Any?>, val at: Long, val members: List<Pair<String, String>>)`, `companion { const val KEPT_MILLIS
  = 300_000L; fun payload(kept: Kept, server: JsonObject): String }`; `PageRoutes(..., fingerprint: (Db) -> List<Any?>,
  held: (Db) -> Set<Long>, kept: KeptPage = KeptPage(), afterBuild: () -> Unit = {})` with `fun forget()`;
  `Phone.forgetPages()` (`forget()` and `KeyMemo.clear()`: the caches a new process starts without, the persisted
  memo kept; for A4's probe).
- The phone's fingerprint: `writeCount`, the database's and its WAL's identity (as `KeyMemo.identity`), the mirror's
  manifest digest and each layer's, each song folder's mtime, `queue.changes`.

- [ ] **Step 1: Failing tests:** KeptPageTest `aKeptPayloadIsTheBytesOfThePageBuiltAfresh` (PyJson of
  `withServer(data, controls)` vs `payload`), `aNewFingerprintBuildsAgain`, `fiveMinutesAtMost`, `forgetBuildsAgain`;
  PageRoutesTest `nothingChangedBuildsNothing`, `eachKindOfWriteBuildsItAgain` (a database write, a file in a song's
  folder, the mirror's manifest changed, a job's state changed, the clock), `aKeptPageSaysTheRequestsOfNow`;
  DatabaseTest `eachWriteCountsOne` (a rolled-back write too).
- [ ] **Step 2:** `LOCK nix develop ./android -c gradle -p android :core:test --tests '*DatabaseTest' :server:test
  --tests '*KeptPageTest' --tests '*PageRoutesTest'`: FAIL.
- [ ] **Step 3:** Implement; `controls()`'s `held` read through the same `held(db)` the kept build uses.
- [ ] **Step 4:** `LOCK nix develop ./android -c gradle -p android :core:test :server:test`: PASS (the library page's
  vectors among them).
- [ ] **Step 5:** Commit `perf(server): the phone keeps its library page's data between requests until anything it reads changes`.

### Task S6: The library page's headers, its ETag and its token, on both sides

**Files:**
- Modify: `src/caracole/library_page.py` (`WebControls.page`), `src/caracole/web/library_kept.py` (`page_token`),
  `src/caracole/web/library_routes.py`, `src/caracole/web/jobs_routes.py`, `src/caracole/web/app.py` (if the token
  needs the app), `tests/test_conformance_library_page.py` (a record with `page` set)
- Create: `tests/test_web_library_headers.py`
- Modify (Kotlin): `LibraryPage.kt` (`ServerControls.page`), `PageRoutes.kt`, `JobsRoutes.kt`, `Assembly.kt`
  (`controls()`), `PageRoutesTest.kt`, `JobsRoutesTest.kt`
- Regenerate: `tests/conformance/vectors/web/library_page.json`
- Modify: `src/caracole/web/AGENTS.md`, `android/AGENTS.md`

**Interfaces:**
- Produces: `library_routes.LIBRARY_CACHE = "private, no-cache"`; the library page's headers `Cache-Control:
  LIBRARY_CACHE` and `ETag: "<the body's SHA-256, its first 32 hex digits>"`; a GET whose `If-None-Match` names it
  is answered 304 with those two headers and no body. Every other answer keeps `no-store` (app.py's `_COMMON_HEADERS`,
  App.kt's `COMMON_HEADERS`, unchanged).
- Produces: `library_kept.page_token(fingerprint: tuple, changes: int) -> str` (SHA-256 of `repr((fingerprint,
  changes))`, its first 16 hex digits); the phone's the same of its fingerprint list. `WebControls.page: str | None =
  None` and `ServerControls.page: String? = null`, written as `server.page` right after `lyricsSearch` when set; the
  served page sets it. `GET /jobs.json?page=1` adds `"page": <the token now>` after `jobs` (both sides).
- Consumed by: P4.

- [ ] **Step 1: Failing tests** (`tests/test_web_library_headers.py`):

```python
def test_the_library_page_alone_may_be_kept_by_the_browser(app):
    page = get(app, "/")
    assert header(page, "Cache-Control") == "private, no-cache" and re.fullmatch(r'"[0-9a-f]{32}"', header(page, "ETag"))
    for other in ("/jobs.json", "/requests.json", "/review?song=1", "/Artist/Title/sheet.html", "/nowhere"):
        assert header(get(app, other, script=True), "Cache-Control") == "no-store"
def test_a_matching_if_none_match_is_a_304_with_no_body(app): ...
def test_the_page_and_jobs_json_say_one_token_until_something_changes(app, conn): ...
    # server.page == /jobs.json?page=1's page; a job submitted: both move; a database write: both move
```

  Kotlin: PageRoutesTest `theLibraryPageAloneMayBeKept`, `aMatchingIfNoneMatchIs304`; JobsRoutesTest
  `pageOneSaysTheTokenOfNow`.
- [ ] **Step 2:** Run the Python file and the two Kotlin classes: FAIL.
- [ ] **Step 3:** Implement on both sides.
- [ ] **Step 4:** Regenerate the corpus (Global Constraints' command); only `vectors/web/library_page.json` changes;
  `LOCK nix develop ./android -c gradle -p android :server:test`: PASS.
- [ ] **Step 5:** web/AGENTS.md and android/AGENTS.md: the headers, why (bfcache, a 304, a Back from the HTTP cache),
  the token. Commit `feat(web): the library page sent private, no-cache with its ETag and its token, on both sides`.

### Task S7: Lane S's checks

- [ ] `nix develop -c ruff check --select E4,E7,E9,F src tests`: clean.
- [ ] `LOCK nix develop -c pytest -q tests/test_keys.py tests/test_keys_memo.py tests/test_web_library_kept.py
  tests/test_web_library_headers.py tests/test_web_app.py tests/test_web_page.py tests/test_library_page.py
  tests/test_big_library.py tests/test_page_log.py` and the corpus check (`LOCK nix develop -c pytest -q -n 0
  tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`): PASS.
- [ ] `LOCK nix develop ./android -c gradle -p android :core:test :viewer:test :server:test :e2e:compileTestKotlin`:
  PASS.
- [ ] The report says what was not run (the whole suite, `:app`, the device) and S1's gate.

---

## Lane P: pages (D1's tint, D3, D5, D4's page side)

### Task P1: ‹ goes back when the library is the page behind

**Files:**
- Modify: `src/caracole/viewer/layers.js` (`history(back)` gains `leave`; `behind(link)`; its header comment),
  `viewer.js` (the sheet, a version, a songbook: `a.back`), `harptab.js` (`a.back` without `data-sheet`),
  `src/caracole/web/guitar.js` (`a.gp-back`), `src/caracole/viewer/page.py` (`PAGES_VERSION = 11`, its comment line
  "11: a sheet's ‹ goes back to the library behind it (2026-12-11)")
- Create: `tests/test_viewer_back.py`
- Modify: `tests/test_pages_design.py` (11)
- Regenerate: the corpus (viewer pages, harmonica, songbook, guitar vectors and page.json)
- Modify: `src/caracole/viewer/AGENTS.md`, the Guitar Pro bullet of `src/caracole/web/AGENTS.md`, `docs/usage.md`
  ("What the page shows" near "The ‹ back to the library"; the harmonica tab's ‹ row; the Guitar Pro page's header)

**Interfaces:**
- Produces (layers.js): `caracoleLayers.behind(link: HTMLAnchorElement): boolean`: `history.length > 1`, and
  `document.referrer`'s origin and path equal the link's (`/` and `/index.html` the same), query and fragment left
  out. `history(back)` returns `{ sync(count), leave(link) }`: `leave` answers false when `!behind(link)` or the
  history is off; else `history.go(-(pushed + 1))` and true. Each page's script: `a.back`'s click calls `leave` and
  `preventDefault`s when it answers true.
- guitar.js has no layers: the same comparison in a few lines of its own, then `history.back()`.

- [ ] **Step 1: Failing tests** (`tests/test_viewer_back.py`, through caracole serve as test_web_page.py's `serve`
  fixture does; 60 songs so the list scrolls, one with a rendered sheet, a harmonica tab and a Guitar Pro file;
  clicks by `Browser.click`, a real input event):

```python
def test_back_returns_to_the_library_at_the_readers_place(serve, ...):
    page.open(url); page.js("window.scrollTo(0, 2400)"); y = page.js("window.scrollY")
    page.click(SHEET_TILE); page.wait("location.pathname.endsWith('/sheet.html')")
    page.click("a.back")
    assert page.wait("location.pathname === '/'") and page.js("window.scrollY") == y
    assert page.js("performance.getEntriesByType('navigation')[0].type") == "back_forward"
def test_back_closes_the_layers_first_in_one_press(...)          # Aa open, then a chord's card: one press, the library
def test_back_returns_to_the_tab_and_search_it_left(...)         # from /#q=pine and from /#tab=songbooks (Review Focus 2)
def test_a_sheet_opened_on_its_own_follows_its_link(...)         # opened by address: ‹ navigates ('navigate')
def test_the_harmonica_tabs_back_to_its_sheet_stays_a_link(...)  # data-sheet: 'navigate', its choices in the address
def test_the_guitar_pro_pages_back_goes_back(...)                # @pytest.mark.skipif without alphaTab, as test_web_guitar_browser.py
def test_a_sheet_opened_from_the_file_page_follows_its_link(...) # file://: no referrer
```

- [ ] **Step 2:** `nix develop -c pytest -q tests/test_viewer_back.py`: FAIL.
- [ ] **Step 3:** Implement; `PAGES_VERSION = 11`; test_pages_design.py expects 11.
- [ ] **Step 4:** `LOCK nix develop -c pytest -q tests/test_viewer_back.py tests/test_viewer_layers.py
  tests/test_pages_design.py tests/test_web_guitar_browser.py`: PASS. Regenerate the corpus; then
  `LOCK nix develop ./android -c gradle -p android :viewer:test :server:test`: PASS.
- [ ] **Step 5:** Docs as listed (usage.md: "‹ takes you back to the library where you left it when you came from
  it; otherwise it opens the library."). Commit `feat(viewer): a sheet's ‹ goes back to the library behind it, at your place (pages 11)`.

### Task P2: A pressed link is tinted until its page shows

**Files:**
- Modify: `src/caracole/library_assets/base.css`, `src/caracole/viewer/viewer.css`, `harptab.css` (where the harmonica
  page doesn't inline viewer.css's rules), `src/caracole/web/guitar.css`; `library_assets/library.js`,
  `viewer/layers.js`, `web/guitar.js` (the click listener)
- Create: `tests/test_pressed_tint.py`
- Regenerate: the corpus
- Modify: `library_assets/AGENTS.md`, `viewer/AGENTS.md`, `docs/usage.md` (one sentence where the library page's
  lines are described)

**Interfaces:**
- The rule, in each stylesheet: `a[href]:active, a.pressed { background-color: color-mix(in srgb, var(--accent) 12%,
  transparent); }` (guitar.css and harptab.css with their own `--accent`, viewer.css's values).
- The listener (one delegated `click` on `document`, bubbling, in each script): a link with `href` whose URL differs
  from the page's beyond its fragment, with no `download` and no `target`, and a click not `defaultPrevented`, gets
  class `pressed`; every `pressed` is taken off on `pageshow` and 3,000 ms after it was set.
- Rides P1's `PAGES_VERSION` 11 (both reach main in one merge).

- [ ] **Step 1: Failing tests:** `test_a_pressed_link_is_tinted_until_its_page_shows` (library page, a sheet, the
  Guitar Pro page: `CSS.forcePseudoState` `:active` on a line's tile gives the tint's computed colour; a click a
  window listener then prevents gives `pressed`, gone after 3.2 s and at a dispatched `pageshow`);
  `test_a_fragment_or_download_link_is_never_pressed`; `test_the_tap_highlight_stays_transparent` (computed
  `-webkit-tap-highlight-color` is `rgba(0, 0, 0, 0)` on each page); `test_serves_own_pages_tint_on_active` (a
  message page, pages.py's: `:active` alone, no script).
- [ ] **Step 2:** `nix develop -c pytest -q tests/test_pressed_tint.py`: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** The test file, then `LOCK nix develop -c pytest -q tests/test_page_calm.py tests/test_library_page.py
  tests/test_viewer_layers.py`: PASS. Regenerate the corpus; `LOCK … gradle -p android :viewer:test :server:test`: PASS.
- [ ] **Step 5:** Commit `feat(pages): a link you press is tinted until its page shows`.

### Task P3: The library's first screen first (D5)

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`render`'s first draw; `FIRST_SCREEN`; `fill`),
  `library.css` (the gate's comment, kept), `drawn.js` (its comment)
- Create: `tests/test_library_first_screen.py`
- Regenerate: the corpus
- Modify: `src/caracole/library_assets/AGENTS.md` (the long list's notes, with the before and after numbers)

**Interfaces:**
- `FIRST_SCREEN = 60`. On a load whose navigation type is `navigate` and whose address names no song or card to
  open, the first draw makes every run of the list (`.cv`, with its `--bands`/`--lines`/`--folds` estimates, so the
  page's height and the A–Z strip are whole) and fills the lines of the first `FIRST_SCREEN` shown; drawn.js then
  shows the page; the rest is filled in a later task (`setTimeout(fill, 0)`), after which `document.body.dataset.filled
  = "1"`. A `reload`, a `back_forward`, or an address naming a song draws whole before the page shows (the reader's
  place). A page given `window.caracoleHoldFill = true` before its scripts waits for `window.caracoleLibrary.fill()`
  (the tests' hold).

- [ ] **Step 1: Measure before** (the lane's worktree as it is):
  `LOCK nix develop -c python -m tests.helpers.big_library measure --runs 5 --out /home/dani/Projects/caracole/.superpowers/sdd/transitions/p3-before.json`,
  and one performance profile of the load (Chromium's `Profiler` through `helpers.browser`, 4×): if `render`'s line
  drawing is under 30 % of the time to `drawn`, stop here and report the numbers (the spec's stop).
- [ ] **Step 2: Failing tests:**

```python
def test_a_fresh_open_shows_its_first_screen_before_the_rest(tmp_path, ...):  # 300 songs, the hold set
    assert not drawing and lines_drawn == 60 and first_line_visible and current_tab == "library"
    assert request_form_closed and a_to_z_letters == letters_of_the_whole_list
    page.js("window.caracoleLibrary.fill()"); assert page.wait("document.body.dataset.filled === '1'")
def test_after_the_fill_the_list_is_the_list_drawn_whole(...)   # GROUPS (test_library_page.py's) of a staged open
                                                                # == of a reload, which draws whole
def test_a_reload_draws_whole_and_keeps_the_place(...)
def test_a_song_in_the_address_draws_whole_and_opens_its_card(...)  # #song=<the last song's id>
def test_the_songbooks_tab_left_open_shows_first(...)            # #tab=songbooks: the Songbooks tab, never the library
```

  test_library_page.py's `test_the_page_waits_unseen_for_its_scripts_and_shows_without_them_all_the_same` stays as it
  is and passes.
- [ ] **Step 3:** `nix develop -c pytest -q tests/test_library_first_screen.py`: FAIL. Implement.
- [ ] **Step 4:** `LOCK nix develop -c pytest -q tests/test_library_first_screen.py tests/test_library_page.py
  tests/test_library_long.py tests/test_library_tabs.py tests/test_web_page.py`: PASS.
- [ ] **Step 5: Measure after** (the same command, `p3-after.json`). Pass: `fcp_ms` at least 30 % and 300 ms lower,
  `drawn_ms` no more than 5 % higher. Otherwise: revert the task's code, keep nothing, report both files' numbers.
- [ ] **Step 6:** Regenerate the corpus; `LOCK … gradle -p android :server:test`: PASS. AGENTS.md with the numbers.
  Commit `perf(library): the page shows its bar and first screen before the rest of the list`.

### Task P4: A restored or cache-shown library catches up (after S is merged)

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`pageshow`), `requests.js` (`pageshow` `persisted`)
- Create: `tests/test_library_restore.py`
- Modify: `src/caracole/library_assets/AGENTS.md`
- Regenerate: the corpus

**Interfaces:**
- Consumes: S6's `server.page` and `GET /jobs.json?page=1` → `{"active", "jobs", "page"}`.
- On `pageshow` with `persisted`: the jobs polled now (as `visibilitychange` does), the Requests tab asked if shown; a
  poll answered 403 (another server's token) reloads the page once (`sessionStorage`-free: a flag on the page).
- On a load whose navigation type is `back_forward` and not `persisted`, with `server.page` set:
  `jobs.json?page=1` asked once; its `page` differing from `server.page` → `location.reload()`. A page with no
  `server.page` (the file, an older server) asks nothing.

- [ ] **Step 1: Failing tests** (Chromium through `serve`; for the cache-shown case `Browser(args=
  ("--disable-features=BackForwardCache",))`):
  `test_a_page_shown_again_from_the_cache_reloads_when_the_library_changed` (a song's status changed while the sheet
  showed: after Back the navigation becomes `reload` and the line shows it);
  `test_a_page_shown_again_with_nothing_changed_stays` (stays `back_forward`, `/jobs.json?page=1` asked once);
  `test_a_restored_page_asks_its_jobs_at_once` (bfcache on; a job ended while away: its line done within one QUICK
  poll); `test_a_restored_page_whose_server_restarted_reloads_once` (the app's csrf changed while away: one reload,
  no "can't answer" line; Review Focus 5); `test_the_file_page_asks_nothing`.
- [ ] **Step 2:** Run: FAIL. **Step 3:** Implement. **Step 4:** `LOCK nix develop -c pytest -q
  tests/test_library_restore.py tests/test_web_page.py tests/test_requests_tab.py`: PASS; regenerate the corpus;
  `LOCK … gradle -p android :server:test`: PASS.
- [ ] **Step 5:** Commit `feat(library): a library page shown again catches up with its requests, and reloads when it is behind`.

### Task P5: Lane P's checks

- [ ] `ruff check --select E4,E7,E9,F src tests` clean; `LOCK nix develop -c pytest -q` over every file P1–P4 named,
  plus `tests/test_viewer_*.py` and `tests/test_library_*.py`; the corpus check; `LOCK … gradle -p android
  :viewer:test :server:test`: PASS. The report names what was not run (the whole suite, the device).

---

## Lane A: app (D1's bar, D4, the acceptance)

### Task A1: The bar

**Files:**
- Create: `android/app/src/main/kotlin/io/github/danielhp95/caracole/PageLoad.kt`, `LoadBar.kt`,
  `android/app/src/test/kotlin/io/github/danielhp95/caracole/PageLoadTest.kt`,
  `android/app/src/androidTest/kotlin/io/github/danielhp95/caracole/PageLoadBarTest.kt`
- Modify: `MainActivity.kt` (the starts and ends), `res/layout/activity_main.xml` (`@+id/page_load` above the
  SwipeRefreshLayout, under the root's padding), `android/scripts/device-set.py` (`SET`: `"PageLoadBarTest":
  ((COMPUTER,), None)`), `android/AGENTS.md` (the app's section), `android/README.md` (a short section "Moving
  between pages")

**Interfaces:**
- `class PageLoad(clock: () -> Long, post: (delayMs: Long, run: () -> Unit) -> Unit, show: () -> Unit, hide: () ->
  Unit)`: `fun start()`, `fun started()` (an `onPageStarted`: starts one only when none runs), `fun end()`;
  `companion { const val DELAY_MS = 100L; const val FADE_MS = 100L; const val LIMIT_MS = 30_000L; fun
  sameDocument(a: String?, b: String?): Boolean }` (equal once each loses its fragment). A start while one runs
  changes nothing; `show` is called `DELAY_MS` after a start still running; `hide` at `end` or `LIMIT_MS`.
- `class LoadBar(view: View)`: `show()` (fade in over `FADE_MS`; the segment slides as OpeningScreen's shine,
  `ValueAnimator`; static where `ValueAnimator.areAnimatorsEnabled()` is false), `hide()`.
- MainActivity: `start()` in `shouldOverrideUrlLoading` when `follow` answers false and the URL is not
  `sameDocument` with `web.url`; in the Back callback and `onBackPressed` when `copyBackForwardList()`'s previous
  item is not `sameDocument` with the current; in `showLibrary`, `showSheet`, `showPage`, `leaveShare`. `started()` in
  `onPageStarted`. `end()` in `onPageCommitVisible`, `onPageFinished`, `onReceivedError` and `onReceivedHttpError`
  for the main frame, `onRenderProcessGone`.

- [ ] **Step 1: Failing JVM tests** (`PageLoadTest`, a fake clock and `post`): `showsAfterTheDelayAndHidesAtTheEnd`,
  `aQuickLoadNeverShows` (end at 60 ms), `aSecondStartChangesNothing`, `stopsAtThirtySeconds`,
  `startedStartsOnlyWhenNoneRuns`, `sameDocumentIgnoresTheFragmentAlone` (`/x#a` and `/x#b` same; `/x` and `/y` not;
  `/` and `/index.html` not: the server answers both, the WebView loads each).
- [ ] **Step 2:** `LOCK nix develop ./android -c gradle -p android :app:testDebugUnitTest --tests '*PageLoadTest'`:
  FAIL. **Step 3:** Implement PageLoad, LoadBar, the layout, MainActivity.
- [ ] **Step 4: The device test** `PageLoadBarTest` (a computer, as SyncSheetTest has one): `aSheetsPressShowsTheBarWithin150Ms`
  (a line's sheet tile pressed by injected down and up: the bar's view visible within 150 ms of the up, gone once
  the sheet's `onPageCommitVisible` came), `backShowsTheBar`, `backOverALayerStartsNoBar` (the sheet's Aa opened,
  Back: never visible over 500 ms; Review Focus 1), `settingsStartsNoBar` (`/app/settings`). Run
  `LOCK android/scripts/device-test.sh PageLoadBarTest` with the computer device-set.py gives a `COMPUTER` class
  (read its runner for the arguments): PASS. Record its `Time:` in `SET`.
- [ ] **Step 5:** Docs; commit `feat(app): a thin bar at the top while a page is on its way`.

### Task A2: The back/forward cache spike (go or no-go)

**Files:** none committed. Notes: `/home/dani/Projects/caracole/.superpowers/sdd/transitions/spike-bfcache.md`.

- [ ] **Step 1:** In the worktree, add `androidx.webkit:webkit` (the newest stable release at least two weeks old) to
  app/build.gradle.kts; read the AAR's API (`javap` on its classes.jar in Gradle's cache): the exact names of the
  back/forward cache setting and its feature constant, and any opt-in annotation. Note them.
- [ ] **Step 2:** A throwaway androidTest `BfcacheSpikeTest` (MainActivity set the setting where supported): the
  library, scrolled; a real tap on a sheet tile; Back; read through `evaluateJavascript` `pageshow`'s `persisted`
  (an `addEventListener` the test adds before leaving), `performance.getEntriesByType('navigation')[0]` and its
  `notRestoredReasons`, `scrollY`; which of `onPageStarted`, `onPageCommitVisible`, `onPageFinished` came. The same
  from a harmonica tab and the Guitar Pro page. Twice: the library page's headers as main's (`no-store`), and with
  PageRoutes' header patched locally to `private, no-cache`.
- [ ] **Step 3:** `LOCK android/scripts/device-test.sh BfcacheSpikeTest` (with a computer, as A1): 3 tries a case.
- [ ] **Step 4:** Revert everything (`git checkout -- android`, the throwaway class deleted with `python3 -I -c
  "import os; os.remove('<path>')"`): `git status --short` empty. The notes: the API, the matrix, the callbacks.
- [ ] **Step 5: The verdict, in the report:** go when every try of the three pages restored the library under at
  least one header; which header; which callbacks a restore sends. No-go stops A3.

### Task A3: The setting (on a go)

**Files:**
- Modify: `android/app/build.gradle.kts` (`implementation("androidx.webkit:webkit:<the spike's version>")` beside
  core-ktx, with a comment: "The back/forward cache: Back to a library kept alive (MainActivity)"),
  `MainActivity.kt`, `android/scripts/device-set.py` (`SET`)
- Create: `android/app/src/androidTest/kotlin/io/github/danielhp95/caracole/BackForwardCacheTest.kt`
- Modify: `android/AGENTS.md`, `android/README.md` ("Moving between pages")

**Interfaces:**
- MainActivity: the setting set as the WebView is made, behind `WebViewFeature.isFeatureSupported(<the spike's
  constant>)`; the pending message (`pendingMessage`) said on a restore as on a load (in whichever callback the spike
  found a restore sends). Credit: none beyond the declaration (no AndroidX library is in NoticesTest or ApkScanTest;
  the controller's `release-check.sh` gate covers the packaging).

- [ ] **Step 1: The device test first:** `theLibraryComesBackAliveFromASheet`, `…FromAHarmonicaTab`,
  `…FromTheGuitarProPage` (each: `persisted` true and `scrollY` kept), `aMessageWaitingIsSaidOnTheRestoredPage`.
  `LOCK android/scripts/device-test.sh BackForwardCacheTest`: FAIL.
- [ ] **Step 2:** Implement. **Step 3:** The same run: PASS; `LOCK … gradle -p android :app:testDebugUnitTest`: PASS.
- [ ] **Step 4:** Commit `feat(app): the WebView keeps the library alive under a sheet (back/forward cache)`.

### Task A4: The acceptance probe (after S and P are merged)

**Files:**
- Create: `android/app/src/androidTest/kotlin/io/github/danielhp95/caracole/TransitionsTest.kt`
- Modify: `android/scripts/device-set.py` (`LEFT_OUT["TransitionsTest"] = "the page-transitions acceptance: a
  2,000-song computer synced first (about 7 minutes), then five timed runs of each move: device-test.sh
  TransitionsTest=DIR, DIR from python -m tests.helpers.big_library build DIR"`), `android/README.md` ("Performance
  notes": how to run it; the numbers are the controller's run)

**Interfaces:**
- Consumes: A1's bar view (`R.id.page_load`), S5's `Phone.forgetPages()`, the app's Phone as `Caracole` exposes it.
- Measures, 5 runs each, and prints one JSON line `TransitionsTest: {...}` and asserts the spec's targets: the bar's
  time from the up (or the Back key, or `onPageStarted` for ‹ by history); leaving a sheet, a harmonica tab and the
  Guitar Pro page by ‹ and by Back, restored and not (the WebView's bfcache off for the second, by the setting), the
  time to the library's first paint and `scrollY` against before; the first page's `responseStart − requestStart`
  after `forgetPages()`; the first page after a change (a song's status written), reported only.

- [ ] **Step 1:** Write it; run it against the computer A1 used (`LOCK android/scripts/device-test.sh
  TransitionsTest`): it runs and prints its line (a small library's numbers say nothing of the targets).
- [ ] **Step 2:** Commit `test(app): TransitionsTest, the page-transitions acceptance on a 2,000-song library`.
- [ ] **Step 3 (the controller, on merged main):** `python -m tests.helpers.big_library build DIR`;
  `LOCK android/scripts/device-test.sh TransitionsTest=DIR`; the numbers into android/README.md.

### Task A5: Lane A's checks

- [ ] `LOCK nix develop ./android -c gradle -p android :app:testDebugUnitTest`: PASS; `nix develop -c pytest -q
  tests/test_device_set.py`: PASS; `android/scripts/stop-all.sh` (without `--gradle`) at the end. The report names
  the spike's verdict, every emulator started and stopped, and what was not run.

---

## After the three merges (the controller)

- The corpus regenerated on the merged tree at P's merge, then at A's if anything moved.
- The whole gates (`python3 -m tests.helpers.gates --all`), the device set (`android/scripts/device-set.py`), A4's
  Step 3, and `android/scripts/release-check.sh` for the new dependency.
