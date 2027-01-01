# AGENTS.md

What a coding agent needs before changing caracole. User documentation: README.md, docs/.

## What caracole is

caracole is a Python CLI, run every night by a NixOS service, that builds, for the songs in `wanted.txt`, a private
library of:

- sing-along chord sheets (Ultimate Guitar, LaCuerda);
- lyrics (LRCLIB, then Megalobiz for timed ones, AZLyrics for plain ones where neither has any);
- PDFs (ChordPro);
- Guitar Pro files (downloaded from gtptabs.com, or filed from what the user drops into `_inbox/`);
- harmonica tabs (harptabs.com);
- chord charts of jazz standards (iReal Pro's forum), as the sheet of a song the sheet sites left with none.

For a song nobody has charted, `caracole autochords` writes a sheet from audio with local models (torch, optional):

- a purchase;
- or audio the nightly run takes from YouTube with yt-dlp (youtube.py, youtube_fetch.py), up to 50 songs a night, only
  where auto-chords is;
- or that of a video the owner pastes on the library page, made into the song's sheet at once (youtube_sheet.py);
- or an audio file the owner gives it, or the sound of a video file (video.py), `caracole audio FILE`, kept in `state_dir/audio/` (audio_store.py) and made
  into the song's sheet at once (audio_sheet.py).

The Android app (built in the `./android#ml` shell; the release on arm64 phones) makes such a sheet from an audio file
too, chords and beats heard on the phone with no words (android/: `:autochords`, `:ml`, AudioRunner, ModelsRunner; docs/autochords.md, "On
the phone").

The design lives in three files:

- `plan.md`: design v2.1, and why. Its code sketches are older than the code: its module runs
  `caracole run --config …`, which the CLI rejects (`--config` is a root option: `caracole --config FILE run`).
- `docs/superpowers/plans/2026-10-18-caracole.md`: the task plan, with amendments A1–A7 made during the build:
  A2 `wanted.txt`, A3 Chinese titles, A4 command plug-ins, A5 agent rules, A6 bare-id tabs, A7 `index.html` and
  `caracole search`.
- `docs/spike-2026-10-18.md`: what the live sites did when checked. It corrects plan.md:
  - UG's `Pro` is a public Guitar Pro file;
  - a slugged tab answers only at its slugged URL.

## Layout

In `src/caracole/`, `caracole run` (pipeline.py) runs these steps in order, each one even when an earlier one failed.

Each module's docstring says what it does and why, and each package's `__init__.py` how the package is laid out
(commands/, web/, viewer/, library_assets/, autochords/): the details live there, beside the code they describe, and
change with it.

Each folder's own details are in an AGENTS.md of its own, read with the files there:

| Folder | Its AGENTS.md |
|---|---|
| src/caracole/ | each step's modules, each step's report and the log, the modules every step shares |
| src/caracole/library_assets/ | the library page: searching, the list, the tabs, the Sync sheet, the Songbooks tab, its assets |
| src/caracole/viewer/ | the sheet's pages |
| src/caracole/commands/ | the commands, `caracole search` |
| src/caracole/web/ | caracole serve: its routes, jobs and requests |
| src/caracole/autochords/ | chords and words from audio |
| tests/ | the tests' layout, browser tests, the programs and models they need |
| nix/, docs/ | the package and module; the documents |
| android/ | the phone, module by module |

This file holds what every change needs: what caracole is, where things are, the rules for the pages, how to test
and finish a change, and the Invariants.

### The run's steps

src/caracole/AGENTS.md has a section for each step whose modules have more to say.

| Step | Modules |
|---|---|
| sync | sources.py, wanted.py (the one source of songs), songs.py |
| icons | icons.py (each source's mark) |
| index | ug/sitemap.py, ug/index.py |
| ug-directory | ug/bands.py, ug/directory.py |
| match | match.py, ug/lookup.py |
| lyrics | lyrics.py, lyrics_search.py and lyrics_pick.py (`caracole lyrics --song`: no step) |
| megalobiz | megalobiz.py, megalobiz_fetch.py |
| azlyrics | azlyrics.py, azlyrics_fetch.py |
| fetch | ug/fetch.py, ug/page.py, ug/artist.py, ug/artist_tabs.py, rank.py, coverage.py, versions.py, sheet_versions.py |
| lacuerda | lacuerda.py, lacuerda_fetch.py, lacuerda_index.py, lacuerda_search.py |
| ireal | ireal.py, ireal_fetch.py, ireal_index.py |
| scan | music.py (Music/; a song linked again, `follow_audio`: what was heard of the same bytes follows them), inbox.py (`_inbox/`), musicxml.py, audio_store.py (`tidy`) |
| gtptabs | gtptabs.py (URLs, parsing), gtptabs_fetch.py (the step) |
| harptabs | harptabs.py, harptabs_fetch.py, harptabs_index.py |
| gametabs | gametabs.py, gametabs_fetch.py, gametabs_index.py |
| youtube | youtube.py, youtube_urls.py, youtube_fetch.py, youtube_sheet.py, youtube_search.py |
| render | chordpro.py, render.py, page_workers.py, pdf_text.py, viewer/, songbook.py |
| todo | todo.py (`_todo.md`), library_page.py (`index.html`), library_assets/, songbook_section.py, song_sites.py |
| backup | backup.py |

### Rules a change there keeps

The Invariants below are the others.

#### The pages caracole writes and serves

The pages caracole writes and serves are index.html, sheet.html, songbook.html and caracole serve's own.

- **They load nothing from the network.**
  - A Content-Security-Policy allows each inline script and stylesheet by the hash of the very text inlined
    (inline.py `sha256_source`), and a page's data is a JSON block with each `<` escaped (`inline.json_block`).
  - Each carries `page_icon.LINK` in its head, which its policy allows with `img-src data:` (test_page_icon.py).
  - Their scripts build every element with `createElement` and `textContent`, never `innerHTML`, and connect to
    nothing but caracole serve.
- **A page caracole writes into the library** is served only through `app.written_pages`, and only while it holds the
  bytes caracole recorded (`files.read_written_page`).
  - A new kind goes there, with its record and its policy.
  - A kept version's page, `version-<tab>.html`, is a sheet viewer by its name, and a harmonica tab's page,
    `harmonica-N.html`, a kind of its own by its name, served as a viewer is: `app.written_page`.
  - index.html itself, recorded by `library_page.write_library_page`, only at `/offline/index.html`, with no sandbox.
- **A sheet's page loads one thing, its song's recording, and only as caracole serve sends it** (the owner's words of
  2026-12-27: docs/superpowers/specs/2026-12-27-play-the-recording-design.md).
  - The page in the library keeps an empty place for it, `#recording`, `null` (viewer/page.py `RECORDING_PLACE`), and
    its policy `media-src 'self'`: a file from disk loads nothing and shows no Play.
  - caracole serve checks the page as it checks each it serves, then fills the place (web/recording.py): the audio's
    address, keyed so that only that page can play it, and what was heard in that very audio. Nothing is written, and
    no address reaches the library. `?as=written` sends the library's own bytes, as `/api/offline` lists them.
  - The Android app's own server fills its pages and the computer's copied ones alike (`Recordings`).
- **The one page that loads its code from caracole serve is the Guitar Pro page** (`web/guitar_routes.py`,
  `guitar_page.py`: a song's kept `guitar-N.*` file, or its text tab read into alphaTex in the page by textab.js,
  drawn and played by alphaTab, made per request, nothing written into the library).
  - Served in a sandbox, it loads alphaTab's one bundle (`web/alphatab.py`: the library, its font and its SoundFont,
    from `CARACOLE_ALPHATAB_DIR`) by `<script src integrity crossorigin>`, which its policy allows by the bundle's
    SHA-256, as it does the `@font-face` stylesheet alphaTab adds (`alphatab.font_face`, pinned by
    test_web_guitar_browser.py).
  - The bundle route answers any origin.
- **The one page that hears the microphone is the tuner** (`GET /tuner`, web/tuner_page.py, the phone's `TunerPage`), at
  caracole's own origin in no sandbox, as no browser gives a sandboxed page the microphone: so it holds nothing of a
  song, loads nothing, and takes what its sheet hands it, in its address's fragment, as text. A sheet stays in its
  sandbox; the app gives the microphone to that page alone (`MicrophoneAsk`).
- **A search's videos' thumbnails**: the served library page shows the thumbnails of YouTube's videos for a search from
  caracole serve (`GET /youtube/thumb/<id>.jpg`, youtube_routes.py: a JPEG of caracole's cache, checked by
  its bytes), which its policy allows with `img-src 'self'` alone; the file on disk has none.
- **A search row's Fetch** carries what the lookup needs to reach what the row shows; a row whose tabs the lookup can't
  reach says so (tests/test_conformance_search_fetch.py).
- **The sheets' design, `PAGES_VERSION`** (viewer/page.py; docs/superpowers/specs/2026-12-04-sheet-design-version.md):
  every page caracole writes says it in its head, `<meta name="caracole-pages" content="N">`, on both sides (the phone
  reads it from the corpus). Bump it by one, by hand, in a change that alters how a sheet's, a version's, a harmonica
  tab's or a songbook's page looks or works for its reader (its layout, its controls, its words), and regenerate the
  corpus with it; never for a change of bytes alone (a fix the reader doesn't see, a refactor, a new data member no
  control reads). A bump makes the phone pass over the computer's older pages once Redraw is answered, and asks both
  sides' owners before redrawing anything (pages_design.py, PagesDesign.kt).


#### The phone agrees with the computer to the byte

tests/conformance/ is the corpus between the two (its README): `data/caracole/` the phone's runtime data (a resource
root of `:core`), `vectors/` what the Kotlin tests compare with, both written by `tests/test_conformance_*.py`,
tests/test_corpus_helpers.py and tests/test_scenario_helper.py through helpers/corpus.py (its `GENERATORS`: a test
fails when another test file calls `check`).

- What the Kotlin side ports, Python states as data in the conformance corpus
  (docs/superpowers/specs/2026-11-03-conformance-corpus.md): each `tests/test_conformance_<area>.py` builds its file
  and `helpers.corpus.check`s it against the committed one. Never edit one by hand; regenerate:
  `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_search.py tests/test_conformance_web.py tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`
  (`helpers.corpus.REGENERATE`: one process and one pass, the two writers other generators read first).
- A page's vectors hold it masked: each stylesheet or script it inlines its mark and each policy hash a mark
  (`helpers.corpus.masked`, `core.testing.Masked`), so a CSS or JS change moves no vector and leaves Gradle's tests up
  to date (each module's test task takes only the areas it reads). No header names caracole's version, the literals
  the generators read from Python tests are frozen in `tests/conformance/inputs/`, and generators draw by each case's
  name, so a case added adds its records and changes at most the batch it joins.
- A change to normalize, search, peer_sync, the schema, library_assets' data or templates, status.py or outcome.py
  regenerates the corpus in the same commit, and `nix develop ./android -c gradle -p android test` passes before it
  merges. When a Kotlin test breaks on it, the change doesn't merge: it is conformance drift, the Kotlin side's to
  follow first (the drift protocol, in the spec).
- A `SCHEMA_VERSION` or `KEY_VERSION` bump moves the phone in lockstep: migrations.json regenerated,
  `Database.SCHEMA_VERSION` and `Normalize.KEY_VERSION` bumped, `LibraryStore.ensureCurrentKeys` re-keying as
  `songs.ensure_current_keys` does, and `phone_overrides` from each entry's written name, as overrides.py keys it
  at a load.
- `:core`, `:viewer`, `:server` and `:autochords` never call a JDK or ICU text API (case, normalization, `Character` classes,
  `java.util.regex`'s own `\w` or `\s`, `Collator`): their Unicode is not Python's, and on Android it varies by
  device. They use `core.py` and its tables, held by the shared check `core.testing.ForbiddenApis` (each module's
  `ForbiddenApiTest`; an M1–3 file a later lane ports may be allowed by name, with that lane, until it does: none
  is today).
- The `autochords` area is the one whose generator needs another shell: its models' half runs, checks and is
  regenerated in `.#autochords` alone (`CARACOLE_CORPUS=write nix develop .#autochords -c pytest -q -n 0 -m
  autochords tests/test_conformance_autochords_models.py`); the default shell checks its clips and skips the rest.
  Its model outputs are bit for bit on a CPU of its meta's `cpu_capability`, and elsewhere within the gates its
  models.jsonl's meta holds. On the device it runs in the ml shell alone (`device-test.sh --area autochords`, whose
  libsoxr is `:ml`'s). The other chords-from-audio areas, `autochords-sheet`, `audio-store`, `audio-sheet` and
  `lyrics-search`, are the default shell's on both sides.
- A function the phone ports has every line run by a corpus record, or is named in tests/conformance/unported.toml
  with its reason (tests/test_corpus_coverage.py).
- What the JVM can't show, the device does: `CorpusOnDeviceTest` answers every record of the `unicode`, `keys`,
  `pinyin`, `fuzz` and `canonical` vectors under Android's runtime and ICU-backed regex (it found ICU reading a `\G`
  inside a lookaround otherwise than the JDK: py/PyRe.kt's guard after an empty match uses no `\G`).

## Development

### Running the tests

- **Before a commit**, `python3 -m tests.helpers.gates` runs what the change needs (Before a change is done, below):
  for a presentation change, the `ui` gate and screenshots, about a minute; for any other, `--targeted`. While you
  work, `nix develop -c pytest -q -m "not slow"` (about 60 s quiet, 2026-11-30). The whole suite, `nix develop -c
  pytest -q` (about 280 s quiet), and every gate run at a release (`gates --all`).
- Always through `nix develop`: its pytest has pytest-xdist. Given paths, pytest runs them in one process: pass `-n
  auto` (or `-n 4`) with more than a few files.

```
nix develop        # Python 3.14 with the dependencies, pytest, pytest-xdist, pytest-rerunfailures, chordpro, ruff, sqlite3
caracole --help    # in either shell: the checkout's src/ (PYTHONPATH), no rebuild after an edit
pytest -q                         # the whole suite, from the repo root, on up to 12 cores
pytest -q -m "not slow"           # the quick loop, under a minute
pytest -q -m "not slow" --lf -x   # what failed last time, stopping at the first failure
pytest -q tests/test_fetch.py     # given paths, pytest runs them in one process (-n auto for many)
python -m tests.helpers.shots --base main          # the pages before and after, PNGs and a contact sheet
python -m tests.helpers.shots --serve --port 8738  # the demo library of this checkout, served until Ctrl-C
nix develop .#autochords -c pytest -m autochords   # the model tests
nix develop ./android -c gradle -p android test    # the Android side: :mirror, :core, :server, :app, :e2e on the JVM
nix develop ./android#ml -c gradle -p android test # the same and :ml (the runtime built from source: once a machine)
CARACOLE_ANDROID_E2E=1 nix develop -c pytest -q -n 0 tests/test_android_e2e.py   # the phone and the computer synced
```

- `python -m tests.helpers.big_library measure [--songs N] [--src PATH] [--runs N] [--out FILE]` (in `nix develop`, from
  the repository's root): a library of 420 songs (`--songs`: 2,000 for the spec's table) built with no request
  (tests/helpers/big_library.py) and index.html's numbers on a phone (390 x 844, touch, CPU 4x slower) as JSON: the page drawn, the scroll's frames, a card opened, a
  letter typed; `--src` builds the page with another checkout's `src/`; `build DIR [--songs N]` builds the library
  alone and prints its index.html's path, to open as a file. The spec's "Measurements before building" holds the table
  the long-lists stage is judged by. `build` writes `DIR/scenario.json` (`{}`) too, so that `python -m
  tests.helpers.e2e_library serve DIR PORT --address 127.0.0.1` serves the library as a computer built before, which
  android/e2e's `PageBuildBench` syncs a phone with (`nix develop ./android -c gradle -p android :e2e:bench --tests
  '*PageBuildBench' -Pcaracole.e2e.server=http://127.0.0.1:PORT -Pcaracole.e2e.dir=DIR`): the phone's library page
  build timed part by part on the JVM, as JSON in `DIR/phone/page-build.json` (android/README.md, "Performance notes").
- tests/test_android_e2e.py, marked `android_e2e` and `slow`, is skipped unless `CARACOLE_ANDROID_E2E=1`: the goal's
  scenario (docs/android_port.md), a computer built by tests/helpers/e2e_library.py with no request and real `caracole
  serve` processes, the phone android/e2e's `PhoneScenarioTest` on the JVM, a Gradle run a phase. Its last phases
  (12, 13) are one song's sheet from audio between the two: the phone's audio job makes it chords-only
  (`RecordedChordModels`: the corpus's hearing of hearing.mp3 for that clip, the models installed by the phone's own
  job from test pins, nothing asked), a sync gives it, the computer's `caracole autochords` (stub model packages that
  raise, `Computer.without_models`) leaves it `MADE_ELSEWHERE` beside a purchase, the song's lyrics come and its
  render re-lays it, maker kept; the phone takes it, its own render re-lays nothing, and a third comparison is empty:
  no conflict, one `auto` version, one digest.
- **The device step**, the one place an emulator runs, through device-test.sh's pool of emulators, each one caller at a
  time, each stopped again by the run that started it (android/README.md, "Try it on an emulator"; "Leave nothing
  running", below):
  `nix develop ./android#emulator`, the AVD made once (`avdmanager` writes it under `~/.config/.android/avd`: give
  `ANDROID_AVD_HOME` that folder), `emulator -avd caracole -gpu host` with `LD_LIBRARY_PATH=/run/opengl-driver/lib`
  (and `QT_QPA_PLATFORM=xcb` on Wayland), a computer of its own for each test that changes the phone's library
  (`nix develop -c python -m tests.helpers.e2e_library serve DIR PORT --address 127.0.0.1`, the emulator's
  `http://10.0.2.2:PORT`; one server a folder, as caracole serve refuses a second on a state folder, so device-test.sh
  starts one computer a folder and gives every class naming it that one), `adb shell pm clear io.github.danielhp95.caracole.debug` between them, and each class alone
  with `adb -s emulator-5554 shell am instrument -w -e class io.github.danielhp95.caracole.CLASS [-e server …]
  io.github.danielhp95.caracole.debug.test/io.github.danielhp95.caracole.CaracoleTestRunner`.

- Given no paths, pytest runs on pytest-xdist workers (conftest.py: `-n auto`, at most 12, fewer on a busy machine:
  the cores its load leaves, 8 at least, so suites run at once share it; `--dist worksteal`). The load is read once, as
  the suite starts, and lags a minute behind: on 2 workers the suite took 1,292 s where 12 took 280 s.
- `-n 0` runs it in one process, as `--pdb`, `--trace`, `-s` and `-m autochords` do.
- `slow` marks a test that starts a browser (`helpers.browser.in_chromium`), chordpro or the models
  (`@pytest.mark.chordpro` and `autochords` add `slow`) or another process: mark a new one too.
- tmp_path is in /dev/shm, and stays on disk with `--basetemp` or `PYTEST_DEBUG_TEMPROOT`, or when /dev/shm is noexec
  or has less than 1 GB free (a container's).

### Before a change is done

`python3 -m tests.helpers.gates` (from the root, no nix shell) runs, at once, what the change needs since main
(`--base`), and says each gate's exit and seconds; `--list` names them, says whether the change is presentation and
why not, and the command each runs. Its `GATES` hold each one's paths; those that build android/ run one after another.

- **A presentation change** (every path a stylesheet, script or template of viewer/, library_assets/ or web/, a page
  test, docs or notes; nothing added or removed under src/: `gates.presentation_only`) runs the `ui` gate alone,
  about a minute: the smoke set (`gates.SMOKE`, test_ui_smoke.py's every page at 390 and 1920 among it), the test
  files the changed lines' classes, ids and names concern (12 at most), and `shots`, the pages before and after in
  `.superpowers/shots/<branch>/index.html`: show the owner the pictures. (Until the corpus leaves the inlined assets'
  bytes out of its page vectors, the smoke set's corpus checks fail on such a change: regenerate the corpus, and the
  change takes `--targeted`.)
- **Any other change**: `gates --targeted`, the tests named after the modules it touched and those that import a test
  or helper it touched, the corpus generators they concern (check mode; `--list` gives the command that writes them),
  the Gradle modules whose tests read what it touched, and e2e, release, auto-chords and flake where their paths say;
  the whole suite where it names no test for a change to src/ or tests/. Without `--targeted`, the full gates the
  paths ask for, the whole suite among them. An untracked file counts only under src/, tests/, android/ or nix/, or
  where a gate's paths name it.
- **A release** runs every gate: `gates --all`.

```
python3 -m tests.helpers.gates --list               # what the change needs, and why
python3 -m tests.helpers.gates                      # a presentation change: ui and shots; otherwise the full gates
python3 -m tests.helpers.gates --targeted           # a logic change: what it touched
python3 -m tests.helpers.gates --all                # a release (--list --all: each gate's command)
```

- The packages build untested (nix/package.nix `runTests ? false`: the checks on `$out` alone, in seconds: the wheel
  src/ file for file, so a new asset folder goes inside src/caracole/, and the wrapper); `nix flake check` builds `checks.package` and `checks.autochords`, the same
  packages with `runTests = true`: the suite (minus the `autochords` mark and the browser tests, no Chromium there),
  and the auto-chords tests with torch, on a tree of pyproject.toml, README.md, LICENSE, src/ and tests/ alone (a
  test that reads docs/ or android/ skips there). `module` evaluates small NixOS systems against
  nix/module-check.nix and parses their units' command lines with caracole's own CLI.
- One at a time: `nix build`, `nix build .#autochords`, `nix build .#checks.x86_64-linux.module`.
- **A branch live**, for the owner: `shots --serve --address 0.0.0.0 --allow-host lenovo` (the demo library, at once;
  8737 is the service's), or the service itself from the branch, no push (`git add` first; the flake sees tracked
  files): `sudo nixos-rebuild switch --flake ~/nix_config#lenovo --override-input caracole
  git+file:///home/dani/Projects/caracole?ref=BRANCH`, then `sudo caracole-admin render` to redraw the pages now.

### Traps

- The flake sees only files git tracks: `git add` a new file before a Nix build.
- The package builds from pyproject.toml, README.md, LICENSE, src/ and (in the checks alone, `runTests`) tests/, in a
  sandbox without network (test_nix_package.py skips itself there). A subprocess test keeps the inherited PYTHONPATH
  (`conftest.subprocess_pythonpath`): the dependencies arrive on it.
- A dependency is listed three times: pyproject.toml, flake.nix (`runtimeDeps` or `autochordsDeps`) and
  nix/package.nix.
  - It comes from nixpkgs: no pip, uv or PyPI pins.
  - Every third-party module src/ imports is listed, even one another dependency brings (click with typer);
    auto-chords' modules may import the extra's.
  - onnx, autochords/export.py's alone (the phone's graphs, which no command writes), is pyproject's `export` extra,
    in flake.nix's `autochordsTestDeps` and the auto-chords check's inputs, never in a package.
  - test_nix_package.py checks them.
- The version is in pyproject.toml and src/caracole/__init__.py; the package check compares `caracole --version` with
  pyproject's, and test_cli.py expects `caracole --version` to say `__version__`, the app's versionName too (test_version.py).
- The words nix/package.nix's installCheck greps and each unit's ExecStart are held by test_nix_words.py, which reads
  them from the Nix files: a command's words or the CLI changed fail there before `nix flake check`.
- A Nix file may set only `CARACOLE_*` variables the source reads (test_nix_package.py). A unit setting changes
  together with its expectation in nix/module-check.nix.
- A change to the NixOS module's options (nix/module.nix: one added, removed or renamed, a default or a description
  changed) updates docs/nixos.md's options table and examples in the same commit, and README.md's NixOS route where
  it shows the line; no test checks it (nix/AGENTS.md says how to check by hand).
- docs/deploy.md, the Ubuntu guide, pins by hand what Nix pins:
  - its constraints.txt is the package's versions in flake.lock's nixpkgs;
  - its CPython and deno are nixpkgs' too;
  - and its SHA-256s are nix/'s (alphaTab's and the model files', which test_nix_package.py checks, and the fonts
    nix/pdf-fonts.py makes).
  - A commit that moves flake.lock or nix/ moves deploy.md with it.
- `ruff check --select E4,E7,E9,F src tests` is clean; ruff's default rules and `ruff format --check` are not. Don't
  reformat code you aren't changing.
- Every pytest-xdist worker collects the suite itself and must find the same test ids: parametrize with nothing that
  changes between processes, such as a zip's clock-dated entries (helpers/zips.py `dated_entry`), random values or a
  set's order.

## How work is done here

- Test first: a test that fails (on the missing name or an assertion), then the code.
- **No new test pins a UI detail**: a size, a breakpoint, wording, a class, DOM order, an icon. A presentation change
  is checked by the ui gate (every page drawn, nothing thrown, no policy refused, no overflow) and by the screenshots
  the owner looks at; a test holds behaviour (what a control does, what a page sends, what the phone must match).
- **No label ends in dots**, the owner's word of 2026-12-19 ("Queued", never "Queued…"): the pages, the app and what a
  command says as it works. "…" stays where it marks a text cut short.
- **Never a live request in a test**: not to ultimate-guitar.com, lrclib.net, megalobiz.com, azlyrics.com,
  lacuerda.net, gtptabs.com or YouTube.
  - Give `PoliteClient` an `httpx.MockTransport` as `transport=`.
  - CLI tests monkeypatch `caracole.commands._common.transport_for` (and `_common.sleep`).
  - Pipeline tests pass `Services` with fake clients (`FakeGtpTabs.client` makes real ones).
  - YouTube tests run `FakeYtDlp` as `ytdlp_bin`, never a real yt-dlp: conftest.py points `CARACOLE_YTDLP_BIN` at no
    program for every test, so a command reading the real environment in `nix develop .#autochords` (torch, the model
    paths, yt-dlp on PATH) finds the route off.
  - Nothing blocks the network for the whole suite; only the package build's sandbox has none.
- **A Kotlin test never reaches the network**: every Gradle `Test` task sets `caracole.network=loopback`, under which
  `core.http.RealTransport` refuses any host but loopback and the emulator's `10.0.2.2`; the app's instrumentation
  runner, `CaracoleTestRunner`, sets it too, before `Application.onCreate`, and makes `Caracole.sitesForTests` a
  transport that refuses every site unless a test sets another. `PhoneDeps.transport` has no default: every `Phone` a
  test builds names its transport.
- **The device**: a lane's device tests run only through `android/scripts/device-test.sh` (`--area NAME` for a
  corpus area, `--app` for the app's classes, `--ml` for `:ml`'s ModelParityTest, DecoderTest and PipelineTest and the
  app's ChordsBenchTest, `--models` the models alone pushed and named to the classes (`-e models`), `--youtube` for
  `:youtube`'s YtDlpVersionTest, `CLASS[=DIR]` for its own;
  `--tcpdump FILE` the gate on caracole's own uids, iptables and ip6tables owner rules counting what the debug app and
  the test APKs send to any host but 10.0.2.2 or loopback, a control sent as the app before and after the classes each counted on its own (the counters read just before each), the chain still first in OUTPUT; it proves nothing those uids sent left, not what another
  uid sends for them (a name lookup through Android's resolver among it); the emulator's whole capture beside it as
  evidence, Wi-Fi off, each stray endpoint with its socket's uid, a failure only when it is caracole's; what goes to or from the emulator's DNS, 10.0.2.3, under a heading of its own, listed, not attributed),
  which builds first, then takes the first free emulator of a pool (`CARACOLE_EMULATORS`, 3 by default, the owner's
  choice of 2026-11-10: emulator-5554, -5556, -5558, each one caller at a time) and holds its lock (emulator-5554's
  `${CARACOLE_EMULATOR_LOCK:-${XDG_RUNTIME_DIR:-/tmp}/caracole-emulator.lock}`, the others' the same name with their
  port) while it installs and runs, and starts that emulator if it isn't up (each read-only, so several run on the one
  AVD). It builds `--ml`, `--models`, `--data` and the corpus's `autochords` area in the `ml` shell (the debug build
  with `:ml`), every other run in the default one.
- **The device set**, a release's: `android/scripts/device-set.py [--jobs N] [CLASS...]` (no nix shell) runs every
  class of app/src/androidTest the default build runs, its `SET` (each class's needs and last measured seconds; its
  `LEFT_OUT` the others, each with its reason, which tests/test_device_set.py holds complete), building once and then
  one `device-test.sh --no-build` a free pool emulator, the classes shared out longest first; one line a class at the
  end, a failure naming its log. It starts the adb server itself and stops it once every run has ended, and passes an
  interrupt to every run.
- **Leave nothing running**, the owner's rule of 2026-11-27: "Ensure that emulators are properly killed when using them
  for testing or development. same thing for gradle biuld and adb servers."
  - device-test.sh stops, as it ends on any path (a pass, a failure, an interrupt, a reader gone: an EXIT trap that
    ignores them), the emulator it started (`adb emu kill`, its process session waited for
    `CARACOLE_EMULATOR_STOP_WAIT` s, 60 by default, then killed), while it still holds that emulator's lock, so no
    caller takes a dying one; one up already is someone else's and is left up; `--keep-emulator` (or
    `CARACOLE_KEEP_EMULATOR=1`) keeps the one it started, to look at it.
    It stops the adb server it started once adb lists no device at all and no other caller holds a pool emulator,
    never one running before it nor while a phone is attached (tests/test_device_scripts.py). No adb it runs inherits
    the lock, and each adb call of a stop is bounded (`CARACOLE_ADB_TIMEOUT`, 10 s; no answer, then the kill).
    The servers it starts (a class's computer, the fake sites, the clip's server, the capture's listener) run each in a
    session of its own, stopped whole as it ends (TERM, then KILL after 5 s), and the folders it made are removed. An
    emulator left by a run that was SIGKILLed, or by a script older than this, reads as someone else's to every later
    caller and stays up until stop-all.sh runs; such a run leaves its test computers and servers running too, which
    stop-all.sh doesn't look for (its header says so).
  - `android/scripts/stop-all.sh`, at a task's end: every pool emulator whose lock is free (one another caller holds
    is left), and the adb server only when no device is listed, in any state, and no caller holds a pool lock, a line
    for each thing stopped or left (a reader gone, `| head`, cuts none of it short); this user's processes alone,
    matched by their own name and arguments. Gradle only
    with `--gradle`: `gradle --stop` stops every daemon of that version for the user, other worktrees' running builds
    among them, so it refuses while `gradle --status` calls any daemon busy (or fails, or can't say; the check and
    the stop aren't atomic); without it, it says how many run, each stopping by itself after two idle minutes.
  - android/gradle.properties' `org.gradle.daemon.idletimeout` is two minutes: a task's builds still reuse the daemon,
    and none lingers after; the Kotlin compile daemon ends with the Gradle daemon that used it.
- **The owner's phone** gets a debug build only through `android/scripts/phone-install.sh` (`-s SERIAL`, `--launch`):
  `adb install -r --user 0` of `io.github.danielhp95.caracole.debug` alone, so the phone's other user and F-Droid's
  `io.github.danielhp95.caracole` are never touched; no test runs on it.
- **Big data sets** (more than a few thousand rows) run only in a `*Bench` class of the gated `bench` task
  (`nix develop ./android -c gradle -p android bench`: a 3 GiB heap, one fork), never in `test`, which excludes them.
- `load_config` takes `env=`, and unit tests pass it. CLI tests read the real environment: clear what could leak in,
  as `OUTSIDE_SETTINGS` does in test_commands_sources.py.
- **Heavy imports** stay inside the command function: `cli.build_app` imports every module in commands/ on every
  start, and the default package has no torch.
  - `test_commands_index_match.py::test_registering_the_commands_imports_neither_the_matcher_nor_the_index` fails
    when importing `caracole.cli` loads rapidfuzz, `caracole.match` or `caracole.ug`; the
    `test_registering_the_command*` tests of fetch, lyrics, sources, autochords, youtube and transcribe do the same
    (transcribe's: no whisper, torch or librosa).
  - httpx, with the rich and pygments it brings, is a third of a start: http.py imports it inside the functions that
    use it, and `_common` makes its client class on first use (`_locked_client`).
  - `test_commands_index_match.py::test_a_command_that_sends_no_request_imports_no_http_client` fails when importing
    `caracole.cli` and reading a `[youtube]` entry (youtube_urls.py) loads httpx, rich, `caracole.http` or
    `caracole.youtube`.
  - music.py imports mutagen in `read_audio` alone, and lyrics.py (`expected_seconds`) in `_matches`: inbox.py, which
    the pages import, scores names with its `Names`, and audio_store.py and commands/audio.py read a file's tags
    inside the functions that read one (`test_audio_store.py::test_the_store_imports_no_tag_reader`,
    `test_commands_audio.py::test_registering_the_command_imports_no_tag_reader_or_model`,
    `test_music.py::test_the_pages_load_no_tag_reader`,
    `::test_the_inbox_loads_no_http_client`).
  - viewer/pinyin.py imports pypinyin in `_read` alone, and viewer/hanzi.py OpenCC in `_converter`: a page of a sheet
    with no Chinese loads neither (`test_viewer_pinyin.py::test_pypinyin_is_loaded_only_for_a_sheet_with_chinese`,
    `test_viewer_hanzi.py::test_opencc_is_loaded_only_for_a_sheet_with_chinese`).
- Branch from `main`, the default branch: each piece of work on a branch of its own, merged into `main` once it passes
  (`caracole-v1`, the default until 2026-10-27, is retired).
- Conventional commits, scoped by area: `fix(fetch): …`, `feat(lacuerda): …`, `test(commands): …`, `docs: …`,
  `build(nix): …`.
- No Claude or AI attribution anywhere: no Co-Authored-By trailer or "Generated with" line, in commits, code or docs.
- Keep docs/usage.md, docs/deploy.md, docs/install.md and docs/nixos.md in step with behaviour (commands, options, defaults, files,
  messages) in the same commit; no test checks them.
- **A release's "What's new"**, the owner's rule of 2026-12-04, changed by them on 2026-12-10: at every release of
  the app (android/README.md, "Release"), write the "What's new": what a person using the app gets in this version,
  as a short list of bullets rather than prose (the owner's word: "prefers bullet point lists over just prose"; a
  line each, begun "- ", plain text, since F-Droid shows it as typed), in plain words, 500 characters at most
  (F-Droid's limit), no commit talk. It goes to F-Droid as
  `docs/fdroid/metadata/io.github.danielhp95.caracole/en-US/changelogs/<versionCode>.txt`, written before
  `fdroid update` and committed with the release. It no longer waits for the owner to read it ("you do a good job
  at it. release with your best estimation for what's new"; until 2026-12-10 only a text they approved was
  published): say the text in the release's report. A release with none only on their word.
- A folder's own notes are its AGENTS.md (the table under Layout), which an agent reads with the folder's files:
  a change there keeps it in step, in the same commit; what every change needs stays in this file.

## Invariants

Each names where it is enforced. Don't weaken one to make a test pass.

### Politeness

Politeness (http.py, health.py, commands/_common.py), at two paces (`config.ProviderPolicy`; `_common.make_client`
picks one).

#### Bulk work

- The nightly run (its index refresh and UG's artist directory included), `caracole index build` and every command
  but `caracole get`, `caracole versions`, `caracole lacuerda --artist` and `--search`, `caracole harptabs --artist`,
  `caracole ug --link`, `caracole lyrics --song --as` and `caracole lyrics --song --pick | --record`.
- Budgets per run (`config.DEFAULT_PROVIDERS`):
  - `ug` 100 (60 until 2026-12-05, the owner's choice that day: "Increase the limit for lookup to 10, and the nightly
    to 100"), and UG's artist directory a budget of its own, `[ug_directory].budget` (25,000; below);
  - `lrclib` 200;
  - `megalobiz` 60 (a search and a record a song, `megalobiz_fetch.py`; and never more than its `per_day`, 900 a UTC
    day, every run's, command's and lookup's together, counted in `events`: `_common.within_the_day`, under its API's
    1,000 a day);
  - `azlyrics` none (`config.NO_BUDGET`, the owner's choice of 2026-10-30, the one site with none: two requests a
    song, only for a song with no lyrics, each once in 30 days; a lookup keeps its own limits);
  - `lacuerda` 30 (its sheets first, then its listings of every artist, then, once those are read whole, the pages of
    its most popular artists not read in 30 days, `lacuerda_fetch.POPULAR_PAGES` (10) at most);
  - `gtptabs` 20;
  - `harptabs` 20 requests (its sitemap, then a song's candidates, `harptabs_fetch.CANDIDATES` (8) at most, then, once
    the library has a song, artist pages with what is left, `harptabs_index.artist_pass`);
  - `gametabs` 20 requests (its sitemap index and six children, then a song's candidates, `gametabs_fetch.CANDIDATES`
    (4) at most, then, once the library has a song, game pages with what is left, `gametabs_index.game_pass`);
  - `ireal` 20 requests (its sitemap index and six children and the curated playlist, once in 30 days, then a song's
    candidates, `ireal_fetch.CANDIDATES` (3) thread pages at most, then, once the library has a song, the jazz forum's
    page and its playlists with what is left, `ireal_index.playlist_pass`);
  - `youtube` 100 yt-dlp runs (6 until 2026-11-27: the owner's choice that day, "increase youtube's song request maximum to 50
    (not 6)"; and 50 until 2027-01-01, theirs again, "Double YouTube limits for this", said of a search's three videos);
  - `ytimg` 20 requests (YouTube's image host: the thumbnails of a search's three videos, one image a video,
    youtube_search.py).
- `caracole index build`: at least 100 (`BUILD_BUDGET`, commands/index.py); and `caracole harptabs --index` and
  `caracole gametabs --index` their `--budget`, `BUILD_BUDGET` by default.
- Then `BudgetExhausted`.
- Between any two requests to a provider, a random pause from its `delay`, each a quarter of what it was before
  2026-11-03, the owner's choice that day ("wait times divided by 4"; the budgets and limits are as they were):
  - 2.5–5 s for UG, LaCuerda, gtptabs.com, harptabs.com and iReal Pro's forum (which asks no pace);
  - 0.25–0.5 s for LRCLIB;
  - 0.5–1 s for Megalobiz (0.5–0.75 s a lookup's): its API allows 30 a minute, which caracole can now go past, by
    the owner's choice (a 429 is a block, as at any site);
  - 0.25 s for gametabs.net (its robots.txt's `Crawl-delay` asks 5 s: caracole waits less, by the owner's choice);
  - none for `ytimg`: the owner's choice of 2026-10-29, a thumbnail comes right after its search, YouTube's
    3.75–7.5 s between yt-dlp runs and its last request never holding it back;
  - none for `azlyrics`, the owner's choice of 2026-10-30, at either pace.
- Everything else below binds both.

#### UG's artist directory, read at the owner's pace

- The owner's choice of 2026-11-17, in their words: "Build it, first full read, I want it to last 1h. Read every
  letter every 30 days. Second pass, all of them. Budget, enough so that I read everything in 1h. Ignore the
  politeness for this." Asked which reads the hour covers, the owner chose both: the listings and the whole second
  pass (docs/superpowers/specs/2026-11-17-ug-artist-directory-design.md, "The owner's decisions").
- So this pass alone (ug/directory.py, `caracole ug --directory`, the nightly `ug-directory` step) departs from one
  request at a time per provider, the bulk pace and UG's budget of 100: `[ug_directory]` (config.py
  `DirectoryPolicy`) gives it `concurrency` 6 requests in flight, a `delay` of [0, 0] and a `budget` of 25,000 of its
  own, about 20,000 requests in an hour, about five a second (http.py `ParallelClient`, `_common.directory_client`).
  They are caracole.toml settings, never sent to the phone (politeness.py's `settings_document` gives a lookup's
  settings alone).
- What still holds there: robots.txt (`/bands/` and `/artist/` alone, both open to `*`); caracole's own user agent;
  every 200 and 404 cached; each request an event of provider `ug` and `http:last_request:ug` moved on, in the
  caller's thread; errors never misses (a listing page cut short or unparseable an error, the pass going on from it
  the next time, never dropping an artist); a 403, a 429 or a challenge stops every worker at once (nothing more
  begun, those in flight waited for), records the block (one cooldown of `ug`, so the fetch and lookups cool too) and
  sends one alert, nothing retried around it; the lock handed to a waiting lookup between two batches, with no request
  in flight (`between`), so a lookup never waits for the hour; database writes on one connection in one thread (the
  workers fetch; the caller parses, stores and records); Ctrl-C or a stop leaves no worker running.

#### An interactive lookup

- An interactive lookup is one of:
  - `caracole get`, one song asked for just now (caracole serve's lookups run it);
  - `caracole versions --keep`, one tab page asked for now, and `--keep-more`, as many as one lookup's budget lets
    (`--choose` and `--clear` run get);
  - `caracole lacuerda --artist`, one artist's page (an artist's More on LaCuerda);
  - `caracole harptabs --artist`, one artist's page (an artist's Read page, once in 30 days);
  - `caracole ug --link`, a UG page pasted into the library page's box: a tab's page, then its artist's lists, or an
    artist's lists (ug/link.py), each list page 30 days from the cache;
  - `caracole lacuerda --search`, LaCuerda asked for what one query wants (lacuerda_search.py): the page of an artist
    it names, LaCuerda's search, or both (a request or two);
  - `caracole lyrics --song --as`, what the three lyrics sites list under a name typed (lyrics_search.py, 2–4
    requests, one client a site);
  - and `caracole lyrics --song --pick | --record`, a row of that search made its lyrics (lyrics_pick.py, 0 or 1
    request), under the lock as asked for now, as `versions --keep`.
- `caracole lacuerda --search` is always sent, by the pages by themselves, for a query LaCuerda's index doesn't answer:
  the owner's choice of 2026-12-28 ("Always ask la cuerda. We don't use this enough for us to be pinging la cuerda too
  many times"). No button asks for it, and it has no share of the hour of its own.
  - At every search, however lately the same one was asked (the owner, the same day: "ask again, even if the last
    [search] was less than 30 days ago"): nothing remembers a query asked, and its answer is never the HTTP cache's.
  - None once LaCuerda's index answers it well (`lacuerda_search.wanted`), checked again after the cached artist pages
    are stored. A song of your library is no answer: the sites are searched because the owner went on to them.
  - Its requests are a lookup's, within `lookup_requests` and `lookup_per_hour` below.
- Its clients are `make_client(..., interactive=True)`:
  - a random gap from `lookup_delay` (default 0.125–0.375 s, the owner's quarter of 2026-11-03; `[0, 0]` allowed)
    between two requests to a provider;
  - a budget of `lookup_requests` (10) requests to it for the song: 6 until Ultimate Guitar's became 10 on
    2026-12-05 (the owner's words under Bulk work), and every site's on 2026-12-06, the owner's choice that day
    ("10 for all sites"); a shared link's services keep what a share needs (below);
  - and at most `lookup_per_hour` (60) for every lookup of the last hour together (`_common.lookup_policy`, counting
    the `events` of runs named `lookup:…`), read again after each turn (`_LockedClient` in the lane: the hour, the
    day, and after the sheet its `reserve`), so two lookups at once never pass it together: what the other spent
    in its turn cuts the next request, which is never sent, one `budget` event
    (`test_commands_lane.py::test_after_a_turn_a_lookups_client_keeps_to_what_the_hour_and_the_day_leave`,
    `::test_after_the_sheet_a_turn_keeps_the_reserve_for_sheets`, `::test_the_hour_holds_for_two_lookups`).
- What follows the sheet, which the nightly run would do anyway (get.py's `ug` stage, LaCuerda for a song with a
  sheet), spends only what leaves `get.SHEETS_SHARE` (half) of that hour's requests for sheets
  (`_Lookup.after_the_sheet`), its client's `reserve` that share after a turn too; a turn's cut is said as kept for
  sheets only where the reserve made it (`kept_back`: the budget would be more without it), the hour spent whole as
  the hour's (`test_get.py::test_after_a_turn_what_follows_the_sheet_says_what_cut_it`,
  `test_commands_lane.py::test_a_turn_after_which_the_hour_is_spent_whole_is_no_reserve_kept_for_sheets`).
- Then `BudgetExhausted`: the rest waits for the nightly run.
- Nothing else is looser for a lookup, and a lookup never runs yt-dlp.

#### A shared link read by asking its service once

- The owner's choice of 2026-11-10: a link shared to the phone whose text names no song (core.share's `SharedText`), no
  words at all or none that say whose song it is (a title alone, a friend's "listen to this"), is read by asking its
  service once, one request a shared link, at a lookup's pace and nothing looser (core.share's
  `ShareLinks`, `ShareAsk`); and, their choice of 2026-12-28, an artist's link, whatever its text says:
  - Apple Music: `itunes.apple.com/lookup?id=…&country=…`, provider `itunes` (Apple documents about 20 calls a minute
    for it);
  - Spotify: the track's or the artist's page, `open.spotify.com/track/<id>` or `/artist/<id>`, provider `spotify`,
    which names the artist to caracole's own user agent (checked by hand on 2026-11-10 and 2026-12-28; its oEmbed names
    the title alone, and is unasked);
  - TIDAL: the track's or the artist's page, `tidal.com/track/<id>` or `/artist/<id>`, provider `tidal`;
  - YouTube and YouTube Music: YouTube's oEmbed, `www.youtube.com/oembed?url=…&format=json`, provider
    `youtube-oembed`, never yt-dlp's `youtube`.
- Each asks the one URL the link's id names: one request, or two for a short link (`spotify.link`,
  `spotify.app.link`, `tidal.link`), whose redirect, to another site, is its answer (a redirect whose status the
  caller accepts is never followed: http.py and core.http alike, client.jsonl's session). A YouTube channel's link
  is read with no request, its handle being the name. An album's or a playlist's link names no song, said with no
  request. Deezer's shares carry their names (its API's robots.txt is
  closed: never asked); a Navidrome or Subsonic server's link is never asked.
- **The picture at the page's head** (the owner's choice of 2026-12-28, "I approve the designs for the sharing"): one
  request more a shared link, once the page is there (its `<img>`, `GET /share/picture`): the cover or the artist's
  photo whose address the service's answer gave, from that service's own image host alone (`ShareLinks`:
  `i.scdn.co`, `resources.tidal.com`, `*.mzstatic.com`), provider `covers`; a video's thumbnail, provider `ytimg`. Kept
  once it came, and never asked for a page another site sent; Apple's answer has no artist's photo.
- Their policies (config.py, `SHARE_PROVIDERS`): no budget, no bulk work (no run or command of the computer asks
  them, pipeline.py and the to-do page's health leave them out), `lookup_requests` what a share needs (1, Spotify's
  and TIDAL's 2), within `lookup_per_hour` with every lookup's (run `lookup:share:…`), at `lookup_delay`.
- Each is switchable (`config.SWITCHABLE`, `enabled = false`, which the phone takes from the computer at a sync), on
  by default.
- The cache's answer is read first, with no request (a short link's hop, which the HTTP cache never keeps, kept beside it once
  the link was read, `ShareAsk.hops`); a block cools the service down and alerts once, an error is
  counted, and the page says either in one line over the names to type: never "this link names no song" for an error.
  A picture that doesn't come is no words at all: its shape stays.
- The share's page asks by itself only when the app or caracole's own page opened it (`Sec-Fetch-Site` none or
  same-origin); any other page's link gets its Read the link, posted with the form token (ShareRoutes.asks).
- Nothing is sent to a tab site before Fetch.

#### Either pace

- One request at a time per provider (a synchronous client, and the lock below; two lookups at once pass the lock
  between two requests, a lane client's turn coming at the start of its pause before each request but its first,
  and after one its pause runs from the other's last request and a block the other met stops it:
  `test_commands_lane.py::test_two_lookups_requests_alternate_and_a_site_sees_one_at_a_time`,
  `::test_one_lookups_block_stops_the_other_before_its_next_request`), redirect hops included; UG's artist
  directory alone has several in flight, the owner's choice above.
- A request answered with a redirect is a request sent, followed or not: `_common._SENT` and `Pace.SENT` count its
  `redirect` event in the hour's, the day's and `http:last_request:`.
- A connection that fails before any byte is sent (`httpx.ConnectError`: no address, no route) is tried again only
  by bulk work, within `_common.CONNECT_PATIENCE` (60 s) a client (`PoliteClient(connect_patience=)`): a run that
  starts as the laptop wakes, before its Wi-Fi has an address. A retry is the same request; nothing that may have
  reached the site is ever tried again.
- `PoliteClient` paces its own requests, and `_common._pause_after_last_request` its first after the last one any
  caracole sent (kv `http:last_request:<provider>`, to the fraction of a second, else `events`), as bulk work's client
  paces its next one once its process let a lookup go first (`_LockedClient._after_a_lookup`; the yt-dlp runner of
  `make_youtube` its next run, `_LockedYtDlp`, from the kv its runs move on too).
- The gap between two requests is the pace's alone: no robots.txt `Crawl-delay` adds to it (gametabs.net's asks 5 s;
  the owner chose, on 2026-10-28, that caracole does not keep it), nor an API's own rate (Megalobiz's 30 a minute;
  the owner chose, on 2026-11-03, the wait times divided by 4, quicker than that). The Sites tab says so of both
  (sites.py `CRAWL_DELAY_ASKED`, `API_PACE_ASKED`).

#### Two caracoles, each its own politeness

- A phone and a computer each keep their own limits, request counts (`events`), cooldowns, pace
  (`http:last_request:`) and the kv records that gate a request, and nothing of them crosses at a sync: the owner's
  choice of 2026-11-03 ("Don't do the polite request across 2 devices";
  docs/superpowers/specs/2026-11-03-politeness-crossing.md).
- So two caracoles at one address may together send a site more than either one's limits; each keeps every rule
  here on its own, and the phone looks songs up at the lookup pace alone, but for an automatic YouTube job's lyrics
  stage, which asks at the bulk pace and budget (The one exception is YouTube, on the phone too): each provider's own
  `budget` and `delay` (`Clients.bulk`, `InteractiveAsk(bulk=)`), under run `youtube-auto:<UTC>:<song id>` (`JobSpec
  .automatic`, `StagedSheet.AUTO_RUN`), so never within `lookup_per_hour`, and still within Megalobiz's `per_day`
  (server's AutomaticPaceTest).
- What the phone takes from the computer is its settings (provider switches, lookup settings, `[match]`, `[rank]`, the
  user agent, the library's name: `GET /api/peer/state`'s `settings`, politeness.py `settings_document`, which the
  phone keeps as kv `phone:settings`), never its politeness.

#### The site catalogues, published for a phone with no computer

- The owner's choices of 2026-11-24 (plan_host_index.md, "Decided"): the laptop's service writes a gzip of every site
  index each week (`caracole index publish`, catalogues.py, no network, no lock, no secret); the owner's own user service
  uploads it to the GitHub release `indexes` of this repo with their `gh` login (nix/publish-indexes.sh, `publish-indexes
  DIR`); the Android app downloads it with one tap (Settings, and a first-start offer when no computer is set) and merges
  it as a sync's index stage does. The public file leaves out the database's path and LaCuerda's search rows
  (`index_transfer.PUBLIC_OMIT`), and keeps the pages read (artist pages, iReal Pro's thread pages since 2026-12).
- The phone asks GitHub's REST API, never `github.com/…/releases/download/…`, whose path github.com's robots.txt closes:
  `api.github.com/repos/Danielhp95/caracole/releases/tags/indexes` (the files, their states and digests), then the
  chosen asset's address, redirected to `release-assets.githubusercontent.com`, a redirect to any other host refused.
  Two requests a download, at a tap, with caracole's own user agent; a 403 or 429 with no requests left is kept (kv
  `catalogues:not-before`) and nothing is asked before it (one more than two hours ahead of the clock passed over,
  `Catalogues.MOST_AHEAD`, `holdBack`), the job failing in `Limited`'s words, where the chord models' job waits. No
  exception to robots.txt is made.
- **A weekly look for newer ones**, the owner's choice of 2026-12-04 ("Build option 2, the light check"), told that
  the app otherwise never learns a newer file was published: once the catalogues were downloaded by a tap, the phone
  asks the release's listing by itself (`…/releases/tags/indexes`, the download's first request, and that one alone),
  at most once in 7 days, on an unmetered network, and never the file: the download still waits for a tap. It departs
  from "at a tap" for that one request. A `Limited` is kept as the download's (`catalogues:not-before`, nothing asked
  before it), an error is silent and waits for the next week, and Settings' switch turns it off (kv
  `phone:catalogues-check`, on by default). What it found is said once on the library page and in Settings
  (docs/superpowers/specs/2026-12-04-catalogues-check.md).
- The upload script keeps the release a prerelease (made one, or marked one, at each run: `/releases/latest` never
  answers a prerelease, and the phone reads the tag), and uploads again a file GitHub lists with no digest, which
  can't be checked, once it is deleted; one listed otherwise than the sidecar says is never replaced. `caracole index
  publish` refuses a clock that reads earlier than the last file's minute, `--force` or not, and the Keep rule
  prunes by the higher of the uploader's schema and the newest one the names hold (catalogues.py, src/caracole/AGENTS.md).
- "caracole itself sends it nowhere" (the exports, src/caracole/AGENTS.md) stays true: caracole writes the public file and never
  uploads it; the owner's user service does.

#### The chord models, downloaded at a tap

- The design's §6 (android-autochords): the phone's chords from audio need two models' files it downloads once, at
  a tap, on core.catalogues' code (core.models' `ModelsSource`), with caracole's own user agent: beat_this's float16
  graph, converted here and re-hosted in this repo's GitHub release `models` (a prerelease, as `indexes`; beat_this is
  MIT, "code and published weights"), and BTC's checkpoint, never re-hosted: its authors' own file, unchanged, from
  their repository (jayg996/BTC-ISMIR19 at nix/autochords.nix's commit), beside the APK's BTC graph, which reads it
  at its offsets. The release is published by the owner, never by caracole ("caracole itself sends it nowhere").
- Three requests a download, all to api.github.com: `/repos/Danielhp95/caracole/releases/tags/models` (the release
  listed), its asset's address (`Accept: application/octet-stream`, its one redirect followed to
  `release-assets.githubusercontent.com` alone, any other host refused, as the catalogues' hop: by the computer's
  rule a redirect answered is a request sent, so four exchanges), and `/repos/jayg996/BTC-ISMIR19/git/blobs/<sha>`
  (`Accept: application/vnd.github.raw+json`, answered by the API itself, a redirect refused). A file already there
  whole is asked for again never; an install whole, nothing at all. A 403 or 429 with no requests left is the
  catalogues' `Limited`, its time (`until`) handed back for the caller to keep; a plain 403 (GitHub's secondary
  limit, a block) "Try again later", never a file gone. Each file exactly its pinned size and SHA-256
  (data/caracole/autochords/models.json), or nothing installed.
- robots.txt, checked by hand on 2026-11-27: api.github.com and release-assets.githubusercontent.com answer 404, no
  rules (tests/fixtures/github/); github.com's, which closes `/*/releases/download/`, is never asked.
- A download is a job of the phone's own (server/lookups' `ModelsRunner`), queued by a tap alone: never by itself, one
  at a time. A `Limited` keeps GitHub's time in kv `models:not-before`, and nothing is asked before it (one more than
  two hours ahead of the clock passed over, `Catalogues.MOST_AHEAD`): the job ends as a wait in `Limited`'s
  words. On a metered network it asks nothing and waits for the go-ahead given in Settings, as the catalogues do
  (`--metered-ok`, a job of its own key). Once the folder is judged whole, kv `models:installed` (`{"contract",
  "files", "bytes", "when"}`, kv_set_json's text) notes it; both records are the phone's own, kept by a restore
  (OwnRecords' `models:`).

#### Turning a provider off

- Only a provider in `config.SWITCHABLE` (`megalobiz`, `azlyrics`, `gtptabs`, `harptabs`, `gametabs`,
  `ireal`, `youtube`, `ytimg`, and a shared link's `itunes`, `spotify`, `tidal`, `youtube-oembed`, `covers`) can be turned off
  (`enabled = false`): then it gets no client and its step is skipped (`ytimg` off: a search's videos without
  their thumbnails; a shared link's service off: the phone's share page says so, and asks it nothing; `covers` off: that
  page without its cover or photo).

#### Blocks

- A 403, a 429 or a challenge page raises `ProviderBlocked`:
  - the client sends nothing more that run;
  - `health.record_block` cools the provider down for 24 h × 2^(k−1) + 2 h after the k-th block in a row (so the next
    nightly run is always skipped);
  - one ntfy alert goes out for the first block of a streak alone (`health.alerts`: k == 1, the owner's choice of
    2026-11-15), never one a song, titled with `logs.provider_name` (the run's step, or `_common.alert_block` in a
    command, `caracole fetch --song` from serve's review page too; a lookup sends none); the blocks after it are
    said on the summary and the pages alone;
  - from the third in a row (`health.STREAK`) the Sites tab and the to-do page's health table say the site keeps
    blocking caracole, and how to turn a switchable one off (sites.py `keeps_blocking_words`, `status_of`);
  - and nothing retries or works around it (no proxies).
- A block a lookup met while bulk work let it go first is that work's too: its client sends nothing more
  (`_LockedClient._after_a_lookup`; the yt-dlp runner runs nothing more, `_LockedYtDlp`), and `record_block` adds no
  strike for a cooldown that began after its caller did, as `record_ok` clears none
  (`test_commands_common.py::test_bulk_work_sends_nothing_more_to_a_site_that_blocked_a_lookup_it_let_go_first`,
  `::test_yt_dlp_runs_nothing_more_once_a_job_it_let_go_first_was_blocked_by_youtube`).
  So is one the other lookup in the lane met at its turn: one block, one strike
  (`test_commands_lane.py::test_one_lookups_block_stops_the_other_before_its_next_request`).

#### robots.txt

- No URL robots.txt closes is asked for, or followed to (`http.ROBOTS_DISALLOW`, `robots_disallows`):
  - not UG's `/search.php` (matching is local, against the sitemap index), `/tab/download`, `/tab/print?` or
    `/download/public/`;
  - nor gtptabs.com's `/ru/` (half of its sitemaps), `/search/` or `/storage/` (an artist's "Download all" archive);
  - nor harptabs.com's `/search`, `/api/` or `/*?*_rsc=`;
  - nor gametabs.net's `/api/`, `/tabs?*` (its filters) or `/preparing-tab-file-download` (every attachment, behind a
    login);
  - nor azlyrics.com's `/search/`, `/suggest/`, `/song/` or `/lyricsdb/` (tests/fixtures/azlyrics/robots.txt);
  - nor forums.irealpro.com's `/search/`, `/login/`, `/register/`, `/members/`, `/whats-new/`, `/misc/`, `/find-new/` or
    `/account/` (tests/fixtures/ireal/robots.txt, 2026-11-18);
  - nor i.ytimg.com's `/sb/`;
  - nor, for a link shared to the phone, itunes.apple.com's `/*/lookup?`, `/search*` and `/WebObjects/*`,
    open.spotify.com's `/embed/`, `/download/` and `/local/`, spotify.link's and spotify.app.link's `/_r/`, or
    www.youtube.com's `/results`, `/youtubei/`, `/api/` and the rest of its `User-agent: *` group (tidal.com's and
    tidal.link's close nothing, nor do the three hosts of `covers`).
- A rule's `$` ends it (`/*.php$`).
- A host's rules are the `User-agent: *` group of its live robots.txt (tests/fixtures/gtptabs/,
  tests/fixtures/harptabs/robots.txt, tests/fixtures/gametabs/robots.txt and
  tests/fixtures/youtube/ytimg-robots.txt, checked by hand on 2026-10-29; tests/fixtures/itunes/, spotify/, tidal/
  and youtube/www-robots.txt on 2026-11-10; spotify/images-robots.txt on 2026-12-28).
- LaCuerda's robots.txt is empty, and so are LRCLIB's and Megalobiz's API hosts' (none; megalobiz.com's, whose favicon
  caracole asks, closes only accounts and editors: tests/fixtures/megalobiz/robots.txt).

#### A search asks no site

- A search (`caracole search`, `/api/search`) reads the local indexes alone, `lacuerda_index` among them, asks no site
  and takes no lock (`test_web_app.py::test_a_search_asks_no_site_and_takes_no_lock`).
- iReal Pro's forum's threads its sitemaps name are found by their names alone (`search.search_ireal_threads`), with
  no request: a thread is read only by the Fetch the owner presses on its line, a lookup with its `[ireal]` pick
  (`test_web_app.py::test_the_search_gives_irealpros_threads_known_by_their_names_alone_guessed_by_the_query`).
- The exceptions are YouTube's first three videos for a search, under YouTube's exception below, and LaCuerda, which is always
  asked (lacuerda_search.py; the owner's choice of 2026-12-28, An interactive lookup above):
  - as a queued job at the lookup pace (`caracole lacuerda --search`), for what the query wants
    (`lacuerda_search.wanted`): the page of an artist it lists whom the query names and caracole hasn't read, all of
    whose songs come with it; its search (`/busca.php`) for the songs that leaves; and the page of a name its listings
    don't reach yet;
  - sent by the page itself once the query has settled, or at once by Enter, only when its gate allows
    (`lacuerda_search.gate`, read with no request):
    - a word of four letters;
    - LaCuerda's index not answering it well already;
    - no cooldown;
    - the hour's lookups;
  - by itself once a search, and by Enter each time: the same words searched again are asked again; the results loaded
    again (a reload, Back from a song opened from them) are the same search;
  - an artist's page is the HTTP cache's for 30 days, a search's answer never.
- An artist's songs come from their page, read at most once in 30 days: on LaCuerda by the press that opens them, with
  nothing more to press.

#### The one exception is YouTube

- The one exception is YouTube, the owner's explicit choice for their own songs (a handful a night at first; up to 25
  since 2026-11-27 and 50 since 2027-01-01, the budget's 100 runs): its robots.txt closes `/results` and `/youtubei/` to crawlers, and yt-dlp
  uses both, against its terms too.
- Provider `youtube` (youtube.py) is the one place caracole runs yt-dlp, and only on these terms, for:
  - a song with no human sheet (`todo.songs_to_buy`);
  - or one the owner names with the video to take (`caracole youtube --song`, and its `--sheet`, which the library
    page's Make a sheet queues as a command: the owner chooses the video and starts it from the page; any song not
    ignored, whatever sheet or audio it has, since the owner's choice of 2026-12-04 ("allow making a sheet from audio
    for all songs" and, asked whether from a YouTube video too, "I want that for both ways. The new sheet would
    indeed live besides it as auto chords"): the auto sheet beside the human one, which stays the song's sheet. Until
    that day only a song with no human sheet and no purchase linked. Nothing caracole does by itself is widened by
    it: the nightly step and the phone's own pass keep their terms, and a search's videos are
    only shown; `youtube_sheet.py`);
  - or the first three videos of a search on the served library page, the owner's explicit choice of 2027-01-01 ("When
    searching for a song. If online, search for the top 3 YouTube videos based on the title. Double YouTube limits for
    this. The idea behind this is to not need to exit caracole when wanting to find a song."); the first alone, by
    their choice of 2026-10-29, until then (`youtube_search.py`, `caracole youtube --search`, a queued job, never
    `caracole get`):
    - one run, metadata alone (`ytsearch3:`, `--flat-playlist --dump-single-json`, the query after `--`, `make_youtube`'s
      pauses and lock);
    - each one's thumbnail from `i.ytimg.com/vi/<id>/hqdefault.jpg` (a `PoliteClient` of provider `ytimg`, right after the
      search with no pause, one request a video, cached forever, its own cooldown and alert, so that a block of either never
      cools the other, kept in `cache_dir` once `checked_jpeg` reads a JPEG);
    - for a song's name, whatever sheets the sites have (only where they had none until 2027-01-01), never for an
      artist's (`names_an_artist`);
    - a query once in 30 days (kv `youtube-search:<key>`, which keeps the videos for the page);
    - at most `SEARCHES_PER_HOUR` (20; 10 until 2027-01-01) an hour (`events`, runs named `youtube-search:`);
    - none while YouTube cools down, none of a query that failed within the hour, none for the hour once three did;
    - on the phone the same, on its own records, on any network (the owner's "If online"; on Wi-Fi alone until
      2027-01-01): what waits for Wi-Fi is the audio the phone takes by itself (below);
  - or the metadata of a video pasted into that box, the owner's explicit choice of 2026-10-29
    (`caracole youtube --video`, `youtube_search.read_video`):
    - `--skip-download --flat-playlist --dump-single-json` of the video's plain address after `--`, never a download;
    - under the same gate keyed `video:<id>`, the hour's 20 shared with the searches;
    - its thumbnail as theirs.
- And only where auto-chords can make chords of it (`youtube_fetch.route_problem`: the packages, both model files,
  yt-dlp; the default package never runs it).
- How it runs:
  - within the budget, one run at a time;
  - a pause from `delay` (3.75–7.5 s) between two runs (`YtDlp._pause`, and `_common._pause_after_last_request` via
    `make_youtube`), and yt-dlp's own pauses inside one (`--sleep-requests 0.5`, `--sleep-interval 2.5` to
    `--max-sleep-interval 5` before a download), each a quarter of what it was before 2026-11-03, the owner's choice;
  - `--retries 0`;
  - audio alone (`-x`), never a playlist, the song's name after `--`, arguments a list and never a shell;
  - no cookies, login, config files, plugins (PO-token providers among them) or remote code (`--ignore-config`,
    `--no-cookies`, `--no-cookies-from-browser`, `--no-plugin-dirs`, `--no-remote-components`);
  - an environment of its own (`ytdlp_env`: what a program needs, no `CARACOLE_*` variable);
  - a stop or Ctrl-C stops its process group too;
  - a bot check, an HTTP 429 or 403, a rate limit or a captcha is `ProviderBlocked`, honoured like any block
    (tests/test_youtube.py).
- The debug build's YouTube bench (android/README.md, "The YouTube bench"), a few songs by hand on the owner's phone,
  keeps these terms on the phone's records, but for one: its cap of YouTube's budget (100 yt-dlp runs in any 24 hours,
  50 before 2027-01-01, 6 before 2026-11-27) is lifted while the feature is developed, the owner's choice of 2026-11-27 ("ignore the run
  limits while developing this feature. as connection is patchy"; `DbLedger.DAY_CAP_LIFTED`, `false` puts it back):
  the run count alone, every run still reserved, counted and reported; the pause, one run and one session at a time, a
  block and its cooldown, no retry, the provider's switch, the gate's hosts and three songs a session stay. Nothing
  else's budget changes (`YtDlp`'s, PhoneConfig's `youtube`, the computer's).
- **On the phone too**, the owner's choice of 2026-11-26, answering the YouTube-on-Android study's seven questions: "1.
  yes, 2. yes. 3. automatic is okay, 4 It's okay 5. acceptable, 6. I would 7. I don't want to go further with "ask the
  computer route"". The exception holds on the phone on the computer's terms: the same arguments and block patterns,
  read from the corpus's `data/caracole/youtube/youtube.json` (never retyped), and the same budget and pauses, counted
  on the phone apart (Two caracoles, each its own politeness, below). yt-dlp, its challenge scripts and QuickJS-NG are
  pinned in the APK (`android/youtube/pins.json`) and run in the app's `:youtube` process, in both builds, the release's
  on an arm64 phone alone (an x86_64 one says "this phone's caracole has no yt-dlp"); nothing updates itself, and a fix
  comes with a caracole release (`android/scripts/bump-ytdlp.sh`). yt-dlp presents itself as its default clients do (an
  official app's: a TV's, a Vision Pro's); nothing solves BotGuard or mints a PO token. Every run is given the app's
  loopback gate (`HostGate`) as its `--proxy` and is refused without it (`YtDlpService`); the gate allows YouTube's own
  hosts and refuses Google's attestation host by name, and the app's bytes are measured against the gate's: a check and
  a measurement, not a wall. Audio alone is chosen by format (`-f bestaudio[ext=m4a]`), with no FFmpeg. A pasted video's
  title and thumbnail are read as it is pasted (`YouTubeVideoRunner`); nothing is downloaded before the owner asks, for
  a video pasted, shared or named on a card (`YouTubeRoutes`, `YouTubeSheetRunner`), on any network, but by the
  automatic pass below.
- The phone takes audio by itself ("automatic is okay"; and of its default: "1. yes and allow that setting"): at most
  the provider's budget (100) of yt-dlp runs in any 24 hours, every run of the phone's counted (`DayBudget`: `events`
  and the runs reserved before their gate opens, the bench's too, as one set); only on an unmetered network, checked
  before each run (`YouTubeSheetRunner.METERED`, "waiting for Wi-Fi", after its pauses too, the song left noted;
  the job then ends, its later stages skipped in those words, no lyrics site asked: `StagedSheet.stopAfter`), and
  while the battery isn't low; only for a song with no sheet at all whose sites were asked (`Due.songs`, and the job
  again as it reads the song at each stage, `YouTubeSheetRunner.HAS_SHEET`); only once the chord models are
  on it. After a lookup that left its song "Not on the sites" (kv `youtube-wanted:<id>`, `Phone.onNoSheet`; on a
  paired phone, those songs alone), and daily while charging on a phone that has not synced with a computer in 14 days
  (`YouTubeAuto.paired`, the app's `YouTubeWorker`: `youtube-soon`, `youtube-daily`); a pass stops at 8 minutes, at
  fewer than 2 runs left, at a block or at out of date, and one that stops with songs it hadn't tried, for a reason
  that passes by itself (8 minutes, a metered network, the queue full, a cooldown, the day's runs), asks for another
  (`YouTubeAuto.again`, appended to `youtube-soon`; the switch turned back on asks for one where a noted song is due);
  out of date is two runs yt-dlp can't read (classify's `outdated`) on two
  different videos within 24 hours set kv `youtube-outdated` `{version, at, reason}` for the app's yt-dlp
  (`core.youtube.Outdated`, `youtube-outdated:hits`; a pass-over never notes one), until that version changes or 7
  days pass, said in Settings, the job's audio stage and outcome ("YouTube changed what yt-dlp 2026.11.23 reads:
  caracole's next release brings a fix") and one alert a version; a job asked for now still runs, warning first.
  Its jobs are `JobSpec.automatic`: their budget the day's runs
  left, quiet (`Job.quiet`: no failed alert; a block's alert still once a cooldown), and their lyrics stage at the
  bulk pace and budget, under a run of its own (`youtube-auto:`), never within `lookup_per_hour`. Settings' switch
  "Find audio on YouTube by itself" (kv `phone:youtube-auto`, on by default) turns the pass alone off. A sheet from a
  video you paste or share is asked for now, on any network, and made from that video: a waiting automatic job of the
  song takes its command (`--url`) in its place, a running one is no answer to it, which queues behind it
  (`JobQueue.submitLocked`, `JobCommands.namesNoVideo`). No route asks the computer to do it.
- YouTube's oEmbed for a link shared to the phone (provider `youtube-oembed`, the owner's choice of 2026-11-10) is no
  yt-dlp run and no part of this exception: one request a video, robots.txt honoured (its `/oembed` is open).
- Everything else keeps honouring robots.txt; widen nothing here without the owner, and copy it to no other site.

#### iReal Pro's forum, the owner's choice

- The owner's go of 2026-11-18, after a probe and a smoke test (22 requests, caracole's own user agent, 6 s apart, no
  block): "Go for adding ireal forum as a new source", for jazz standards, "as ultimate guitar and la-cuerda are not
  great with them".
- Its terms (`/help/terms/`) say nothing of bots, scraping or reading: "You retain copyright over the Content", and no
  one may "submit or link to any Content which … risks copyright infringement"; no `/ai.txt` or `/llms.txt`. So it is
  no exception; caracole keeps every rule above there, its robots.txt (no Crawl-delay) among them.
- Provider `ireal` (ireal.py, ireal_fetch.py, ireal_index.py) keeps a chart as the sheet of the songs of wanted.txt and a
  lookup's song alone, the sheet sites having none: never a thread for a song nobody asked for, and its playlists'
  thread pages, which robots.txt allows, read for their charts' titles and composers, each once in 30 days, never a
  mirror. Never its search, its members' pages, its attachments or a login.
- On the phone too, the owner's word of 2026-12-06, "Fix the ireal pro on phones": a lookup's chart as the computer's,
  on the phone's own politeness (a lookup's pace and limits, its cooldown), from the index a sync or the catalogues
  bring; the phone reads no sitemap or playlist (core.sites.IRealFetch).
- The iReal Pro app is paid; the forum's charts are free to anyone, and caracole draws its own chord grid, none of the
  app's paid parts (its backing tracks, its playback): no paywall is worked around.

#### The second exception: a site whose terms forbid automated access, where the owner chose it

- A site's terms against bots, scrapers or copying do not stop caracole at a site the owner chose, named below with
  its terms; the owner's rule, for any site they name here.
- Everything else above binds caracole there, as at every site:
  - robots.txt honoured (its disallowed paths; its `Crawl-delay` is not kept);
  - caracole's own user agent;
  - the paces and budgets;
  - one request at a time;
  - never a login, a file behind one, or an API robots.txt closes;
  - a 403, a 429 or a challenge a block (`ProviderBlocked`, the cooldown, one alert);
  - and nothing worked around (no other user agent, cookies, login, proxies, API keys or captcha).
- The exception is what is kept, never how it is asked for.
- A site joins it by the owner's choice alone, never by analogy.

##### harptabs.com

- Its site terms (2004) say no one may "use, copy, or distribute any portion" of it, and its API's terms ask that its
  tabs not be bulk-mirrored, yet caracole keeps tabs from it.
- Provider `harptabs` (harptabs.py, harptabs_fetch.py) keeps them for the songs of wanted.txt and a lookup's song:
  - never a tab page for a song nobody asked for and never a mirror (its sitemap, then the pages of a song's
    candidates, `CANDIDATES` at most, each read once and cached);
  - one tab a song, privately, in the library;
  - robots.txt honoured (it closes `/search`, `/api/`, `/*?*_rsc=` and more);
  - the bulk pace and budget above, a lookup's at the lookup pace.
- Its artist pages, which robots.txt allows, are read for the names of their tabs alone, never a tab, so that a
  search finds its tabs by artist as UG's index does, the owner's ask (harptabs_index.py: every artist the sitemap
  lists, once in 30 days, at the bulk pace and within a budget; an artist's Songs, one page at the lookup pace).
- An artist's tabs past the 30 a page renders are the site's API's, which caracole never asks for.
- caracole sends harptabs.com its own user agent, as every site
  (`test_harptabs_fetch.py::test_caracole_asks_with_its_own_user_agent`): asked by hand on 2026-10-27 (robots.txt,
  the sitemap and two tab pages: all 200, the sitemap after one Cloudflare 530, an error), it answers it.
- A block there is any site's (`test_pipeline.py::test_a_harptabs_block_cools_it_down_and_marks_no_song`).
- An export (`caracole peer export`, the Sync tab's Export, the phone's) holds what this site gave too, to share as the
  owner likes: the owner's choice of 2026-11-03 ("ignore the privacy, share everything"); caracole itself sends it
  nowhere.

##### gametabs.net

- Its terms (updated 2026-05-25) forbid "Using automated means (bots, scrapers, etc.) to access or collect data from
  the Service without Our express written permission"; the owner chose to read it anyway on 2026-10-28, knowing
  them.
- Its robots.txt allows tab and game pages and the sitemaps, closes `/api/`, `/tabs?*`, the pages behind a login
  (`/preparing-tab-file-download`, every attachment's download, among them) and more, and asks a `Crawl-delay` of
  5 s, which caracole does not keep: its pace is four requests a second (`config.DEFAULT_PROVIDERS`, a quarter of a
  second apart since the owner's choice of 2026-11-03), far quicker than it asks.
- Provider `gametabs` (gametabs.py, gametabs_fetch.py, gametabs_index.py) keeps the text tab each tab page shows to
  anyone, never an attachment (Guitar Pro, MIDI, PDF: a login's), for the songs of wanted.txt and a lookup's song
  alone:
  - never a tab page for a song nobody asked for and never a mirror (its sitemaps, then the pages of a song's
    candidates, `CANDIDATES` at most, each read once and cached);
  - one tab a song, privately, in the library.
- Its game pages, which robots.txt allows (`?page=N` too, which its sitemap lists), are read for each tab's
  composers and instruments alone, never a tab, so that a song is found by its composer, the owner's ask
  (gametabs_index.py: every page the sitemaps list, once in 30 days, at the bulk pace and within a budget).
- Asked by hand on 2026-10-28 with caracole's own user agent (robots.txt, the sitemap index, a child, three game
  pages and two tab pages), it answered each with 200 from a plain nginx; caracole asks it so
  (`test_gametabs_fetch.py::test_caracole_asks_with_its_own_user_agent`).
- A block there is any site's (`test_pipeline.py::test_a_gametabs_block_cools_it_down_and_marks_no_song`).
- An export (`caracole peer export`, the Sync tab's Export, the phone's) holds what this site gave too, to share as the
  owner likes: the owner's choice of 2026-11-03 ("ignore the privacy, share everything"); caracole itself sends it
  nowhere.

##### azlyrics.com

- Each lyrics page says, in a comment above the text, "Usage of azlyrics.com content by any third-party lyrics
  provider is prohibited by our licensing agreement", and it has no terms page caracole found (its `/copyright.html`
  is a DMCA policy, silent on bots); the owner chose to read it anyway on 2026-10-30, knowing that notice.
- Its robots.txt allows artist and lyrics pages and closes its search, so that provider `azlyrics` (azlyrics.py,
  azlyrics_fetch.py) keeps the plain lyrics of the songs of wanted.txt and a lookup's song alone:
  - only where LRCLIB and Megalobiz left none;
  - reached from the artist's page by their name: two requests a song, each cached, no letter page, no index, never
    a mirror;
  - privately in the library, with a link back to the page wherever caracole credits them.
- No pause and no budget, the owner's choice (Bulk work, above).
- caracole sends it its own user agent (`test_azlyrics_fetch.py::test_caracole_asks_with_its_own_user_agent`).
- Its block page is a 200, which `http.is_challenge` knows by its words and the client never caches
  (`test_azlyrics_fetch.py::test_its_block_page_is_never_kept_in_the_cache`), a block as at any site
  (`test_pipeline.py::test_an_azlyrics_block_cools_it_down_and_marks_no_song`).
- An export (`caracole peer export`, the Sync tab's Export, the phone's) holds what this site gave too, to share as the
  owner likes: the owner's choice of 2026-11-03 ("ignore the privacy, share everything"); caracole itself sends it
  nowhere.

##### Spotify and TIDAL, for a link shared to the phone

- Spotify's User Guidelines forbid "crawling" or "scraping", "whether manually or by automated means, or otherwise
  using any automated means (including bots, scrapers, and spiders), to view, access or collect information", and
  TIDAL's Content Guidelines, part of its terms, say the same in the same words (both as a web search quoted them on
  2026-11-10); the owner chose on 2026-11-10 that the phone reads one of their track pages for a link shared to it
  (A shared link read by asking its service once, above), and, told these terms the same day, kept both on ("don't
  turn tidal and spotify off").
- One page a shared link (its short link's hop besides), at a lookup's pace, robots.txt honoured (both open their
  track pages), cached; only the song's two names are read of it, for the share page and a lookup the owner taps.
- Apple's lookup is its documented public API and YouTube's oEmbed a public endpoint for any client; YouTube's terms
  forbid automated access but for search engines by its robots.txt, with its permission or as the law permits, so
  its oEmbed is asked by the same choice of the owner's, one request a video.

#### The cache

- Every accepted 200 and 404 is cached forever, in `cache_dir/http/<provider>/`.

### Errors are never misses

- A block, a spent budget, an HTTP or network error, or a page that won't parse (`PageParseError`,
  `GtpTabsParseError`, `LaCuerdaParseError`, `LrclibParseError`, `MegalobizParseError`, `AzLyricsParseError`,
  `HarpTabsParseError`, `GameTabsParseError`) never makes a song not found, its lyrics missing or its Guitar Pro file
  or harmonica tab a miss: the song waits for the next run.
  - http.py, pipeline.py, provider_pass.py, ug/fetch.py, lyrics.py, megalobiz_fetch.py, azlyrics_fetch.py,
    lacuerda_fetch.py, gtptabs_fetch.py, harptabs_fetch.py, gametabs_fetch.py.
  - `test_pipeline.py::test_ug_block_cools_down_and_never_marks_not_found`,
    `test_fetch.py::test_parse_error_is_not_a_miss`, `test_gtptabs_fetch.py::test_a_spent_budget_is_no_miss`.
- A cached answer that won't parse is asked for once more, past the cache, before it is an error, so a bad night isn't
  replayed every night after: `http.read_once_more` for LRCLIB, LaCuerda, harptabs.com, gametabs.net and gtptabs.com,
  ug/fetch.py's `_get_page` for UG
  (`test_lyrics_pending.py::test_a_cached_answer_that_isnt_json_is_asked_for_once_more`).
- LRCLIB's 503 is its ServerOverloaded, busy, never a miss:
  - `PoliteClient` asks once more after its `Retry-After` (seconds or a date, 30 s at most, within the budget and the
    pace; a host of `http.RETRY_AFTER_503` alone), waited out whole when bulk work let a lookup go first in it
    (`_wait_out`, `test_commands_common.py::test_lrclibs_retry_after_is_waited_out_whole_though_a_lookup_went_first_in_it`);
  - and a second 503, or one without it, is an error
    (`test_lyrics_pending.py::test_a_503_from_get_is_an_error_and_the_song_waits_never_missing`).
- A song's lyrics are missing only once every site asked answered a miss:
  - LRCLIB's miss;
  - then Megalobiz's (a search with no result that fits, or a record gone, 404), which asks again after 30 days; an
    error, a block or a spent budget there (`provider_pass.each_song`'s `on_cut`) puts a song LRCLIB missed back to
    pending, and a song LRCLIB failed on is never missing whatever Megalobiz answers (`test_megalobiz_fetch.py::test_an_error_on_a_song_lrclib_missed_puts_it_back_to_pending`);
  - AZLyrics the same way, after Megalobiz, its miss a 404 or a page that doesn't list the song
    (`test_azlyrics_fetch.py::test_an_error_on_a_song_the_others_missed_puts_it_back_to_pending`).
- On gtptabs.com only an artist page that answered without a candidate is a miss, asked about again after 30 days.
- On harptabs.com only candidates that all answered, none by the song's artist (or gone, 404), asked about again after
  30 days (harptabs_fetch.py, `test_harptabs_fetch.py::test_a_page_that_wont_parse_is_an_error_never_a_miss`).
- On gametabs.net only candidates that all answered, none whose page is the song's title of its game or composer (or
  gone, 404), asked about again after 30 days (gametabs_fetch.py,
  `test_gametabs_fetch.py::test_a_page_that_wont_parse_is_an_error_never_a_miss`); and of its game pages only one that
  answers 404 loses its tabs (gametabs_index.py).
- On iReal Pro's forum only candidates that all answered, none holding a chart that is the song's (or gone, 404),
  asked about again after 30 days (ireal_fetch.py,
  `test_ireal_fetch.py::test_a_page_that_wont_parse_is_an_error_never_a_miss`); and of its playlists only a page that
  answers 404 loses its charts (ireal_index.py).
- On YouTube only a search that answered without a video that fits (youtube_fetch.py,
  `test_youtube_fetch.py::test_an_error_is_no_miss_and_the_song_waits_for_the_next_run`).
- Of LaCuerda's listings only a page that answers 404 loses its artists, never one that errs or won't parse
  (`test_lacuerda_index.py::test_a_page_that_wont_parse_is_an_error_and_its_artists_stay`).
- A page of LaCuerda's search its server cut short (its table or list not closed, its script's arrays missing or
  disagreeing, fewer rows than it counts) is a `LaCuerdaParseError`, never "no results":
  - it records nothing asked (`test_lacuerda.py::test_an_answer_cut_short_is_a_parse_error_never_no_results`), so the
    query goes again the next time it is looked for
    (`test_commands_lyrics.py::test_lacuerda_search_that_failed_goes_again_the_next_time_it_is_asked`).
- Nothing asked is no miss: a stage that sent a site no request and read no answer of it records no check and no
  miss for it, and says the site wasn't asked and why. The site's answer is one read in the pass (network or cache),
  its own listing in a local index, or its robots.txt closing the address (tests/test_corpus_witness.py).
- A block or a spent budget exits 0; a bug exits 1, which fires the unit's ntfy alert.

### Slugged tabs only at their slugged URL

- **Slugged tabs only at their slugged URL**, as UG answers 404 for them at `/tab/{id}`: the index keeps each tab's
  sitemap path (`ug_index.path`), from which ug/page.py `page_url` and ug/lookup.py `IndexTab.url` and `tab_url_for`
  build it.
- **Bare-id tabs** (a tenth of UG's, and every tab of an artist with an accented or non-Latin name) are found on the
  artist's UG page (ug/artist.py, the `artist_page` route in ug/fetch.py; every list read kept for searches,
  ug/artist_tabs.py), `/artist/<name>_<id>` or `/artist/<id>` (`overrides.artist_page_address`):
  - its URL from `[artist_url]`, or learned from a tab page into kv `ug:artist_url:<artist key>`, or named by UG's
    artist directory (ug/directory.py `artist_page_for`);
  - an `[artist_url]` tab page is read once, through the run's client, for the page it links to: kv
    `ug:pasted_tab:<tab id>`;
  - one that won't parse waits as any tab page does, kv `ug:unreadable:<tab id>`.
- `test_fetch.py::test_slugged_tabs_fetched_at_their_slugged_url`,
  `::test_bare_id_chords_of_a_matched_song_come_from_its_artist_page`, tests/test_live_banma.py.

### Guitar Pro: gtptabs.com's downloads and the inbox, never Ultimate Guitar's

- The index keeps UG's chords, text tabs and ukulele chords alone (ug/sitemap.py `KEEP_TYPES`): a Guitar Pro or Power
  Tab file's tab is counted by type and left out, so no song matches one and no page, search, count or link shows one
  (`test_index.py::test_guitar_pro_and_power_tab_files_are_counted_by_type_and_left_out`).
- ug/page.py gives UG's `Pro` and `Power` types no kind (`KINDS`: chords, tabs, ukulele), so ug/fetch.py never rates,
  records or picks such a version, never reads an artist page's lists of them, and a `[pin]` of one pins nothing
  (`test_fetch.py::test_a_pin_ultimate_guitar_answers_with_a_guitar_pro_page_pins_nothing`,
  `::test_artist_page_kinds_fill_the_tab_slot_and_its_guitar_pro_lists_are_never_read`).
- `caracole get --tab` refuses a page whose address names another type before writing anything
  (`test_get.py::test_a_page_of_another_type_asked_for_as_the_tab_is_refused_and_nothing_is_written`).
- inbox.py files what the user drops into `_inbox/` by its name, for any song not ignored, as the song's lowest free
  `guitar-N`, under its own `inbox` version of the file's kind (`test_inbox.py::test_files_into_song_by_name`).
- Official and non-public versions are never used.
- gtptabs_fetch.py downloads from `/tabs/download/{id}.html` alone, never logged in:
  - one file for a song with no Guitar Pro or Power Tab file in `files` (filed or downloaded, deleted since or not);
  - and keeps it only when `gtptabs.sniff` reads a Guitar Pro or Power Tab header: as the lowest `guitar-N` no file
    holds (`inbox.guitar_number`), with its version (provider `gtptabs`).
  - It never replaces or deletes a file (`test_gtptabs_fetch.py::test_a_song_with_a_guitar_pro_file_gets_no_other`,
    `::test_a_number_a_file_in_the_folder_holds_is_never_reused`).

### Scores are the inbox's

- inbox.py files a score the user drops into `_inbox/` (`SCORE_EXTENSIONS`) as `score-N.<ext>`, never as
  `sheet.pdf`, under the song's one `inbox` version of kind `score`; caracole asks no site for one.
- A MusicXML header is read with `musicxml.header`, up to the part list only.

### Chinese is compared as pinyin

- Chinese is compared as pinyin (`normalize.romanize`, with pypinyin) in match.py, coverage.py, music.py, search.py,
  library_page.py, ug/fetch.py, ug/artist_tabs.py (its forms) and lacuerda_index.py (whose keys are pinyin).
- Identity keys also fold Traditional characters to Simplified.
- Where a name caracole didn't write meets yours (UG's artist pages and slugs, LaCuerda's listings, purchases' tags,
  downloads), it is compared by `normalize.name_forms`, which also gives the parts of a name in two scripts ("Song
  Dongye (宋冬野)"); forms are for comparing and never make a key.
- **A key changed**: a change to `clean_title`, `slug_key` or `identity_key` that can change a key bumps
  `normalize.KEY_VERSION`: `songs.ensure_current_keys`, run before songs are looked up, listed or added, then re-keys
  them once and merges those that now share a key.
  - It re-keys `songs` and the tombstones of removed songs (`removed`, `songs._rekey_removed`) only.
  - `ug_index` keys change when a sitemap is parsed again.
  - The keys of a table site_index.py fills (`gtptabs_index`, `harptabs_index`, `gametabs_index`)
    at its next refresh, which parses every sitemap again, an unchanged one from the cache
    (`test_gtptabs_fetch.py::test_new_keys_read_the_sitemaps_again_even_when_they_are_unchanged`).
  - `harptabs_index`'s, after a change to how harptabs.py keys a slug alone (`harptabs.joined`: a tab's
    `can-t-help-…` is `cant-help-…`), from the paths it holds, with no request, before the step, a lookup or the
    artist pages' pass (`harptabs_fetch.ensure_current_keys`, `ROW_KEYS`).
  - `lacuerda_index` keys are made again from the names it stores, with no request
    (`lacuerda_index.ensure_current_keys`, at its next refresh or store).
  - So are `ug_artist_tabs`' keys and forms (`artist_tabs.ensure_current_keys`, at its next store or backfill, which
    the match step and every lookup call).
  - And `gametabs_game_tabs`' title keys from their titles (`gametabs_index.ensure_current_keys`, before the step, a
    lookup or a game pass), and `ireal_charts`' from theirs (`ireal_index.ensure_current_keys`, before a pass or a
    store); `ireal_index`'s are its sitemaps', made again with them.
- Name new per-song kv keys `<prefix><song id>` (or `<prefix><song id>:<more>`) and add the prefix to
  `songs._PER_SONG_KV`, so a merge or a removal deletes them (`songs.delete_song_kv`).

### A removed song stays removed until you ask for it again

- `caracole remove` (removal.py):
  - takes the song's lines out of wanted.txt first, and stops before anything else when the file can't be read;
  - then, in one savepoint, leaves its tombstone (`songs.mark_removed`: table `removed`, its key, name and source ids)
    and deletes its record (versions and files cascade), its per-song kv and its lines' `wanted:first_seen:`;
  - then the files caracole wrote.
- `songs.upsert_song`, the one way a song is added, is given wanted.txt lines alone (`caracole add`, the web page, a
  line typed):
  - a line for a removed song asks for it again, so its tombstone (found by source id or by key) goes and the song
    comes back new;
  - or the line finds the song of that key the library has (after a re-keying).
- Nothing else may create a song
  (`test_removal.py::test_the_next_sync_brings_nothing_back_until_you_ask_for_the_song_again`,
  `test_songs.py::test_a_wanted_line_brings_a_removed_song_back_as_new`).

### Schema changes go through db.py

- Bump `SCHEMA_VERSION` and add the script to `_MIGRATIONS`.
- A trigger states no conflict clause: an upsert's `DO UPDATE` aborts on a conflict in any trigger it fires, whatever
  `OR IGNORE` says, so a trigger looks up what it would repeat (schema 14,
  `test_index.py::test_a_tab_renamed_to_a_new_key_of_words_the_index_knows_is_stored`).
- `_migrate` copies an existing database to `caracole.sqlite.v<N>.bak` (`VACUUM INTO`, under a name of its own, then
  renamed), then runs each script in one `BEGIN IMMEDIATE` transaction with its `PRAGMA user_version` (a script never
  begins or commits one itself).
- One connection migrates at a time, of every thread and process (an flock on `caracole.sqlite.migrating`, the version
  read again under it:
  `test_db.py::test_connections_opened_at_once_migrate_once_and_each_opens_the_database`).
- A newer database raises `DatabaseTooNew`, and `_common.open_db` exits 2 (tests/test_db.py).
- Writes that apply whole or not at all go in `db.savepoint(conn, name)`, which nests in a caller's: the connection is
  in autocommit mode, where `with conn:` opens no transaction
  (`test_db.py::test_a_savepoint_undoes_its_whole_block_and_nests`, tests/test_versions.py).

### overrides.toml and songbooks.toml

- **overrides.toml** is written only through the `add_*` functions of overrides.py: tomlkit, so the user's comments
  and layout survive, then `library.write_atomic`.
- It is read only as a regular file (`test_overrides.py::test_writers_preserve_comments_and_roundtrip`).
- So is **songbooks.toml**, through the writers of songbook.py (`make_songbook`, `add_to_songbook`, ...): a file that
  won't parse is a `SongbookFileError`, which stops the songbooks and nothing else
  (`test_songbook.py::test_writers_keep_comments_and_layout`,
  `test_songbook_render.py::test_a_broken_songbooks_file_is_an_error_that_stops_nothing_else`).

### The library is synced

- Syncthing and every device can write to it.
- Read a file there with `library.read_regular` (or `open_regular`: no symbolic link followed, regular files only):
  - `dir_fd=` for a name in a folder opened without following a link, as inbox.py reads `_inbox/`;
  - `read_text` for its text, any failure the caller's error naming the file, as overrides.py and songbook.py read
    theirs;
  - `read_json` for its JSON, where whatever a device wrote is a ValueError at worst, never the RecursionError that
    would stop a pass over every song, as it is an `OverridesError` or a `SongbookFileError` in overrides.toml or
    songbooks.toml.
- Write one with `library.write_atomic`: a random temporary name opened exclusively, then a rename. Never `mkstemp`,
  whose mode 0600 hides files from Syncthing.
- Nothing private or bulky goes there: the database, the lock, caracole serve's request history (`requests.jsonl`,
  0600), the HTTP cache, the audio taken from YouTube (`cache_dir/youtube/`, youtube_fetch.py) and the audio files you
  give caracole (`state_dir/audio/`, audio_store.py) stay in `state_dir` and `cache_dir`, and chordpro works on a copy
  in a 0700 folder under the cache (render.py).
  tests/test_library_safety.py.
- A removal deletes only what caracole wrote in the song's folder, by name, through descriptors opened with
  `O_NOFOLLOW` from the library down, and names everything it leaves:
  - `removal._caracoles`: kept files, the outputs of a kept sheet (its Traditional PDF among them) or of a render
    record, its exports, a version's or a harmonica tab's page `render:files:` records, LRCLIB's lyrics, info.json;
  - it never touches Music/, and deletes the song's audio taken from YouTube from the cache and the audio file you
    gave it from `state_dir/audio/` (tests/test_removal.py).

### One caracole at a time

- `_common.exclusive` holds an flock on `state_dir/caracole.lock`, re-entrant within a process, and the clients of
  `make_client` and the yt-dlp runner of `make_youtube` hold it until closed.
- Every command that asks UG, LRCLIB, LaCuerda, gtptabs.com or YouTube for pages or writes the library
  takes it.
- `search`, `match --dry-run`, `index stats`, `remove --list`, `songbook list`, `songbook show`, `versions` (the list
  alone), `backup --list`, `index export` and `peer export` (one read transaction each) only read and never wait;
  `backup --delete` and `--delete-all` take it, as `backup` does.
- `add` writes its wanted.txt line first, and a `--lacuerda` pick (overrides.toml is in the library) only once it holds
  the lock, failing when the lock file can't be opened
  (`test_commands_sources.py::test_add_with_lacuerda_writes_no_pick_without_caracoles_lock`).
- `review` and `remove` take it only after their questions (commands/library.py, commands/remove.py), so the nightly
  run never waits for an answer (`test_commands_lock.py::test_review_never_holds_the_lock_while_it_waits_for_you`,
  `::test_remove_never_holds_the_lock_while_it_asks`).

#### A lookup never waits behind a whole nightly run, and still never writes beside it

- `exclusive(..., interactive=True)` announces it in `state_dir/caracole.lock.waiting/`:
  - a file per waiting process, touched every `TICKET_BEAT` s while it tries for the lock, and dropped once it holds
    it;
  - one its process left, or untouched for `TICKET_STALE` s, a lookup killed while it waited, no longer counts.
- Lookups take the lock in the lane (`exclusive(..., lane=True)`, which implies `interactive`): `caracole get`
  (get.py `_Lookup.run`), `ug --link` (commands/ug.py `_read`), `lacuerda --search` and `--artist`, `harptabs
  --artist` and `lyrics --song --as` (commands/lyrics.py), the six
  (`test_commands_lock.py::test_lookups_take_the_lock_in_the_lane_what_the_owner_asked_for_now_as_a_lookup_and_bulk_work_neither`):
  - a shared flock of `state_dir/caracole.lock.lane` (`LANE_NAME`) from before they ask for the lock until they let
    go of it (`_release`), so a lookup run in a process that goes on, or whose acquire was interrupted, leaves it;
  - their tickets named `lane.<time.time_ns(), 20 digits>.<pid>` (`LANE_TICKET`), taken oldest first, a ticket
    trying for the lock only at the head of the lane (`lane_tickets`: a dead one dropped at once, a stale one passed
    over), one deleted from under its lookup made again under its own name, in its place;
  - their turns (`pass_turn`): a lane process holding the lock, at a turn point (a lane client's pause before each
    request but its first, and between two of a lookup's stages), in no transaction, when a lane ticket waits,
    writes its own (the newest), lets go, takes the lock back when its ticket heads the lane, writes its record back
    and counts a handoff (`handoffs()`), so whatever reads again after a handoff reads again after a turn; killed or
    interrupted as it waits, it leaves no ticket and writes no record, and the next in the lane takes the lock;
  - `caracole get` passes a turn before each stage (`_Lookup._turn`, never inside one), and after a turn, there or in
    a client's pause, reads overrides.toml and its song again (`_Lookup.handed`, `overrides_since`), so its
    index.html shows a tab the other pinned; its good run is what its own clients were answered
    (`PoliteClient.answered_any`), never another lookup's errors under the same second's run id
    (`test_get.py::test_a_lookup_passes_a_turn_before_each_stage_never_inside_one`,
    `::test_after_a_turn_a_lookup_reads_overrides_and_its_song_again`,
    `::test_a_lookups_good_run_is_its_own_clients_not_another_lookups_of_the_same_second`); a song that left the library
    at a turn (another caracole took it out, or merged it into one of the same name) ends it as a refusal, its song
    stage saying so and the stages left skipped, never a bug (`_Lookup._left`,
    `::test_a_song_that_left_the_book_at_a_turn_ends_the_lookup_in_its_song_stages_words`);
  - `ug --link` passes a turn between a tab's page and its artist's lists (its `stage` callback, as the artist stage
    starts after a tab's), and reads overrides.toml again after it (`overrides_since`); the others only in their
    client's pauses. What each reads before a request and writes after it: LaCuerda's search checks its gate (asked,
    answered, the hour) and sends its first request, its client's first, in one turn; its second, the search after an
    artist's page or the page after the search, comes after its client's pause, where a turn may pass, and each stores
    what it read as it reads it (two lookups of one query at once may both ask: a request more, never a wrong answer);
    `ug --link`'s `known` decides only before its first request, and kv `ug:link-failed` is read and written
    after its last, with no turn between; `lacuerda --artist` and `harptabs --artist` store each page as they read it.
    Each one's good run is its own client's (`PoliteClient.answered_any`)
    (`test_commands_ug.py::test_a_ug_link_takes_a_turn_between_its_tab_page_and_its_artists_lists`,
    `::test_a_ug_links_good_run_is_its_own_clients`,
    `test_commands_lyrics.py::test_a_lacuerda_search_checks_its_gate_and_sends_in_one_turn`,
    `::test_a_lacuerda_artist_pages_good_run_is_its_own_clients`,
    `test_commands_harptabs.py::test_an_artist_pages_good_run_is_its_own_clients`);
  - two lookups of one song, one from a terminal beside serve's, interleave their writes to it by turns (serve never
    runs two jobs of a song): accepted (the spec's part 3);
  - a caracole that isn't in the lane, once it has the lock, lets go of it while the lane holds anyone and waits for
    it to empty, holding nothing (`_lane_empty`, `_wait_lane_empty`; asked now, announced, polling); a lock its
    process holds already is taken again of the outer one's kind;
  - a waiting lookup's `on_wait` is told whom it waits for after `WAIT_SAID` (1 s), its warning at once
    (test_commands_lane.py).
- `caracole versions --keep`, `--keep-more` and `--clear` (which writes overrides.toml under it) wait so too, and
  `--choose` through get; so do `caracole lyrics --song --pick`, `--record` and `--clear` (lyrics_pick.py).
- So does everything else caracole serve queues that the owner asked for just now, so a lookup queued behind it in
  serve's one-at-a-time queue never waits behind the whole run either: `add`, `remove`, `review`, `fetch --song`,
  `render --song` (and `--redraw`, `--not-now`), `youtube --song` (`--sheet`, `--none`), `youtube --search` and `--video`, `transcribe` and `audio`
  (`test_commands_lock.py::test_lookups_take_the_lock_in_the_lane_what_the_owner_asked_for_now_as_a_lookup_and_bulk_work_neither`,
  `test_commands_audio.py::test_it_takes_the_lock_as_asked_for_now`,
  `test_web_jobs.py::test_a_lookup_queued_behind_an_add_never_waits_behind_the_whole_nightly_run`).
  - A process holding the lock as asked for now hands it to the lane's lookups alone (`hand_over`), at its hand-over
    points (a yt-dlp pause, a YouTube sheet, an audio file's sheet and a transcription before each of vocals, words
    and chords (`test_transcribe_job.py::test_the_lock_goes_to_a_waiting_lookup_before_each_long_stage`,
    `test_youtube_sheet.py::test_the_lock_goes_to_a_waiting_lookup_before_vocals_words_and_chords`), `fetch --song`'s
    pauses, `peer sync --push`'s wait for each push's take but the last: `commands/peer.py` `_handing_over`, a poll
    a second, so the lock goes a second at most without a hand-over point there), taking the gate only if it is free
    (held, it is the bulk work that let it in), and waits with a ticket
    of its own, written before it lets go, to
    take it back once the lane is empty; so bulk work that let it in gives it back at its next pause
    (`test_commands_lane.py::test_a_queue_job_lets_a_lookup_go_first_in_its_pause_and_gets_the_lock_back`,
    `::test_a_nightly_run_that_let_a_queue_job_in_gives_it_back_at_its_next_pause`). Another caracole asked for now
    usually waits for its end: one waiting while this one is away (a terminal's `caracole remove`, a `caracole-admin`
    command) may take the lock first once the lane is empty, as tickets outside the lane keep no order.
  - The phone has no lock and no nightly run, so its queue needs none of this.
- Every changing `caracole songbook` command (make, add, remove, move, set, rename, delete, render:
  commands/songbook.py) waits the same way, as a songbook is asked for now
  (`test_commands_songbook.py::test_a_change_waits_for_the_nightly_run_as_a_lookup_does_never_for_its_whole_run`).

#### Bulk work hands the lock over

- Bulk work hands the lock over (`_common.hand_over`, never inside a transaction): it lets go of the flock, takes it
  back last, once the lane is empty and no lookup waits (`HANDOFF_TAKE` bounding only a ticket nobody takes, never
  the lane's work: `test_commands_lane.py::test_the_nightly_run_takes_the_lock_back_only_once_the_lane_is_empty`),
  counts the handoff (`_common.handoffs()`), and goes on.
- That count is how everything below learns a lookup went first (a client's block and pace checks, the re-reads of
  songs and overrides.toml): it is the one way to let go of the lock mid-work.
- It hands it to lookups alone: meanwhile it holds the flock of `state_dir/caracole.lock.handoff`, and a caracole that
  isn't a lookup lets go of a lock it took during a handoff and waits for it to end (`_common._take_outside_handoffs`),
  so a `caracole-admin` command waiting for the run takes the lock after it, never in its middle
  (`test_commands_common.py::test_the_nightly_run_hands_the_lock_to_a_lookup_alone_never_to_another_command_waiting`).
- No deadlock: bulk work alone blocks holding a flock, its gate: on the lane's flock (`_wait_lane_empty`, the lane's
  work, however long), and then on the lock once the lane is empty. What the owner asked for now tries the gate
  without waiting, a lane lookup polls for the lock, and a `caracole-admin` command holds nothing while it waits.
- It does so in two places:
  - Its clients, and the yt-dlp runner of `make_youtube` between two runs, spend each pause looking for a waiting
    lookup (every `HANDOFF_SLICE` s), then pause a whole `delay` again
    (`test_commands_common.py::test_the_youtube_steps_pauses_hand_the_lock_to_a_waiting_lookup_too`).
  - Work that sends no request does it between two songs (a `between` callback): `autochords_pending`
    (commands/autochords.py) and `render_all` (pipeline.py's render step, commands/render.py). `render_all` has
    several songs in hand, their pages being built by its workers: it asks between two whether a lookup waits
    (`waiting`, `_common.hand_over_due`), and then finishes those in hand before it lets go
    (`test_render_workers.py::test_a_pass_has_no_song_in_hand_as_it_hands_the_lock_over_and_asks_only_when_one_waits`).
  - UG's artist directory's client, which has no pause, between two batches of its requests, none in flight
    (ug/directory.py, the client's `between`: a block the lookup met is its too).
- A bulk caller holding state across a handoff re-reads it after one:
  - its clients and the yt-dlp runner of `make_youtube` read the provider's cooldown and its last request again
    (`_LockedClient._after_a_lookup`, `_LockedYtDlp`);
  - ug/fetch.py `fetch_songs` reads each song and overrides.toml again (`_Handoffs`; a song a lookup fetched mid-turn
    is fetched again next run);
  - lacuerda_fetch.py `lacuerda_sheets` reads each song and overrides.toml again and passes over a song no longer to
    try (`_Lookups`; after a handoff within a song's turn, it records what LaCuerda answered only for a song still to
    try with the pick the turn asked for:
    `test_lacuerda_fetch.py::test_a_tab_a_lookup_pinned_during_the_songs_own_turn_is_never_replaced`);
  - gtptabs_fetch.py checks a song still has no file before its turn;
  - every pass through provider_pass.py (LRCLIB, Megalobiz, AZLyrics, gtptabs.com, harptabs.com, gametabs.net,
    YouTube) reads each song again just before its turn (`as_now`), passing over one removed or no longer due
    (`test_megalobiz_fetch.py::test_a_song_a_sync_removed_in_the_passs_pause_is_passed_over`,
    `test_youtube_fetch.py::test_a_song_a_lookup_kept_a_human_sheet_for_in_the_passs_pause_is_left_alone`), and the
    three lyrics passes `[lyrics]` too (lyrics.py `Turns`), keeping an answer of a turn a pick or a clear came in only
    for a song still asked so; YouTube `[youtube]` likewise, dropping what it downloaded for a song given another
    recording, declined or removed in its own turn's pauses (youtube_fetch.py `_one`,
    `test_youtube_fetch.py::test_a_file_you_give_a_song_during_its_own_turn_stays_its_recording`);
  - and `autochords_pending` and `render_all` read each song after and overrides.toml again (`render_all` after a
    hand-over in its re-lay of auto sheets too, before any PDF);
  - what comes after reads overrides.toml again too (`_common.overrides_since`): the run's next steps,
    `StepContext.read_overrides_again`; the songbooks and pages of `caracole render` and `autochords`; the pages of
    `caracole fetch`, `youtube`, `icons` and commands/lyrics.py's `_provider_pass`.
  - `test_lacuerda_fetch.py::test_a_tab_a_lookup_pinned_during_an_earlier_step_is_never_replaced_by_lacuerda`,
    `test_commands_common.py::test_the_nightly_run_hands_the_lock_to_a_lookup_during_its_pause`,
    `test_autochords_run.py::test_a_lookup_waiting_for_the_lock_takes_it_between_two_songs`.

#### `serve` never takes it

- It reads like `search` and appends to wanted.txt like `add`, and runs every other change as a `caracole` command in
  a child process, since the lock is re-entrant within a process and its threads would share it: one at a time in the
  queue, and up to `LANE` lookups beside it, which take turns with the lock (web/jobs.py; `CaracoleRunner` keeps a
  process a running command, and `JobQueue.stop` ends them all, each request `INTERRUPTED`, a command asked after it
  starting none; a command hears that SIGTERM as Ctrl-C, cli.py `stop_as_ctrl_c`, so its cleanup stops the yt-dlp
  or demucs-rs it started).
- A removal too, `caracole remove --yes`, once the line's five seconds with Undo are over (the library page's script;
  without it, a page of its own), having asked what goes (`removal.plan_removal`, which only reads, and
  `removal.brief`); its job's song key is `remove:<key>` (`jobs.REMOVING`), so it never joins the song's add or fetch.
- Beyond wanted.txt, the one thing it writes is its own request history, `state_dir/requests.jsonl`
  (web/history.py), no table of caracole.sqlite:
  - a file no command reads or writes, whose one writer is caracole serve's queue, under the queue's own lock
    (`JobQueue._save`), so it needs caracole's lock no more than wanted.txt does, and the database keeps its rule that
    every change to it is a caracole command's;
  - a line a request appended in one write as it changes;
  - written again whole (a temporary file, synced, renamed over it) when it starts and when it grows past three lines
    a request kept or `MAX_BYTES`;
  - a line it can't read skipped;
  - the last `jobs.KEEP` (100) requests of `DAYS` (30) read back, the next ids after theirs, one that waited or ran
    then `INTERRUPTED`, as is one the server ends as it stops (`JobQueue.stop`): over, Try again queues it
    (test_web_history.py);
  - and, so that its one writer is one server's, the empty file `state_dir/serve.lock`, serve's own flock, never
    caracole.lock (commands/serve.py `_the_one_server`): held from before the history is read until serve stops, a
    second `caracole serve` of the same state folder refusing to start in words while it is, gone with a killed
    process (`test_commands_serve.py::test_a_second_server_on_the_same_state_folder_refuses_to_start_while_the_first_runs`).
- It also writes, for the phone's sync alone, and nothing else: a push's staging folder (`state_dir/peer/push-<id>/`,
  0700, its files checked by their SHA-256, deleted once `caracole peer take` is over or an hour after, or a push never
  sent at once, dropped by its pusher, `POST /peer/push/drop`, or let go of as its sender opens another); a
  temporary index export for `GET /api/peer/index` and `POST /peer/index/newer`'s part of it (`cache_dir/peer/`,
  `index-<16 hex>.sqlite`, one read transaction, no lock, one at a time, deleted once open to be sent; one a killed
  process left swept an hour after, with `peer_push.sweep_copies`' copies, as the next one is made); and the index
  pages a phone's lookups read, `POST /peer/index`'s export of them
  (`state_dir/peer/index-<16 hex>.sqlite`, 0600, at most `peer_push.INDEX_OPEN` waiting, read before its 202 as an
  export of pages alone of this caracole's version, `index_transfer.check_pages`, deleted when it isn't, then
  `caracole index merge --delete --progress` queued, which deletes it once merged or refused (the phone forgets those
  pages only once that request ends done), and `--delete` deletes a refused file of that staging alone, never one
  named by hand; one an hour old no waiting request names is swept, `peer_push.sweep_indexes`).
- And for Export and Import a file (sync_file_routes.py), nothing else: an export's file
  (`cache_dir/peer/export-<16 hex>.caracole`, 0600, one made at a time, its units from one read transaction and its
  indexes from one of their own, no lock; one waits to be sent at most, the one before it deleted as the next is made;
  deleted once it is open to be sent, or an hour after if never asked, a part a killed process left swept only while
  no export is made); and a file to import's staging folder (`state_dir/peer/import-<16 hex>/`, peer_import.py:
  0700, its `file.caracole` and `open.json` 0600, one at a time, each part 8 MiB at most and the next one, 8 GiB in
  all), deleted once its import has taken it with nothing left, refused at its comparison or its import (it can't be
  read whole, another format, this library's own export, its songs keyed by other rules, a document of it unreadable,
  nothing newer in it), dropped (`POST /sync/import/drop`), let go as another is opened when no request names it and
  it is whole or its upload stopped (`peer_import.let_go`, `STOPPED`), or an hour after its last part, unless an
  import holds it; every other end of an import keeps it, its hold let go and its hour run from that end
  (`peer_import.kept`), for the page's Compare again: `STALE`, a `--choose` of no difference, a unit left, its indexes
  not merged, this library unreadable, a "Go on?" answered no, a bug.
- And for a sheet from an audio file (audio_routes.py), nothing else: an uploaded video's folder while its sound is
  taken out of it (`cache_dir/video-<16 hex>/`, video.py: 0700, its files 0600, the video 1 GiB at most, refused where
  the disk would keep less than `audio_store.ROOM` free, one extraction at a time), deleted as the request ends however
  it ends, and as serve stops, its extraction ended (`video.serving`), held by an flock meanwhile, and one a killed
  process left, which nothing holds, swept as serve starts and as the next one is made (`video.sweep`: a folder is made
  and locked, and folders swept, under an flock of `cache_dir` itself; `caracole audio FILE` makes such a folder too,
  for the sound alone); and an upload staged in `state_dir/audio/`
  (audio_store.py: 0700, `.upload-<16 hex><ext>` and its `.upload-<id>.json` 0600, one no job names at a time, 128 MiB
  at most, of a video its sound alone; an upload begun before the newest staged stages nothing and
  lets go of nothing), which `caracole audio --upload` moves into place as the song's audio, dropped (`POST /audio/drop`), let go
  as another is staged, or swept an hour after unless a waiting or running job names it; nothing is served back from
  the folder. Everything else stays a queued command's.
- The copies of the indexes the queued `peer sync` and `peer import` work on are theirs, in `cache_dir/peer/`
  (`sync-indexes-`, `give-indexes-`, `import-indexes-<12 hex>.sqlite`, an export's `.part` and SQLite's `-journal`,
  `-wal` and `-shm` beside them): deleted once merged or given, and, one a killed command left, swept an hour after
  its last write (`peer_push.sweep_copies`: those names alone, regular files, no link followed) as either command
  starts and as `GET /api/peer/index` comes, never while its command holds it (`peer_push.holding_copy`, an flock
  from the end of its download, its export or its copy out of the file until its merge or upload is over, gone
  with a killed process).

### wanted.txt is the one source of songs

- `sources.sync_sources` syncs it alone, and a song's album, duration, ISRC and variant are what its line says now,
  kept in its record alone (`songs.upsert_song`;
  `test_songs.py::test_a_song_keeps_what_its_line_says_in_its_own_record_alone`).
- wanted.py's writers: `append_wanted` (a line added), `remove_wanted` (a song's lines taken out) and
  `retime_wanted`, autochords/remeasure.py's alone: a song's length rewritten on each of its lines that is byte for
  byte what `format_line` writes with the length caracole once guessed for an MP3 that names none (`caracole audio`'s
  line, or a hand-typed one the very same), the rest of the file as it was; it reports only the lines it wrote. So
  the re-check, once, may correct a line's length, and the record follows it as from any line; the song's sync unit
  then changes and goes to the other side at the next sync.
