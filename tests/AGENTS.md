# AGENTS.md: tests/

How the tests are laid out, browser tests, and the programs and models they need. Running them and the gates before a merge are the root AGENTS.md's (Development).

## `tests/`

- Named after what they cover (test_fetch.py is ug/fetch.py's), and `test_commands_*.py` for the CLI.
- conftest.py has the `conn` and `cfg` fixtures (every directory under `tmp_path`, in /dev/shm if it will do; `conn`
  copies a database migrated once per process), `add_song` and `subprocess_pythonpath`.
- tests/helpers/ holds what the tests share, a module each, whose docstring says what it gives and how
  (`from helpers.<module> import ...`); look there before writing another:
  - fake sites behind a real `PoliteClient`, a fake yt-dlp, synthetic files, a song rendered;
  - a PDF's text where it is drawn (pdf_pages.py), a wait for caracole's lock seen, Chromium (Browser tests, below).
- test_harness.py tests what makes the suite fast.
- helpers/harmony_survey.py is a developer tool, no test's helper: `python -m tests.helpers.harmony_survey --reader
  NAME [--json OUT]` reads the owner's library from caracole serve (GETs to loopback alone, writing nothing there) and
  scores a key reader against the keys tabs state, the songs with a human and an auto sheet, and the owner's list
  (`$XDG_CONFIG_HOME/caracole/harmony-gold.toml`, never in the repository), each against `TARGETS`; the pairs and the
  owner's keys compared as they sound (a human sheet's reading raised by its capo), the stated ones as the shapes
  (docs/superpowers/plans/2026-12-08-harmonic-sections.md, Milestone 1). `--write-shares
  src/caracole/viewer/colour_shares.json` is the colours' dry run (`colour_shares`: of the songs with a record, how
  many each colour is found in, on the primary sheet as render reads it, `song_colours`), keeping the file's
  `struck`; the report also scores the colours against the owner's `colours`/`not_colours` (`score_colours`).
- helpers/textab_measure.py is a developer tool and test_web_textab_measure.py's helper: `python -m
  tests.helpers.textab_measure [--src DIR_OR_FILE ...] [--out FILE]` (in `nix develop`, Chromium) writes the guitar
  tracks of Guitar Pro files or alphaTex as ASCII tab in four spacings, converts each with textab.js and scores the
  rhythm read against the score (notes and bars of the right length, onset error); none given, the made-up
  `measure-*.alphatex` of fixtures/textab, whose floors test_web_textab_measure.py holds. Run it on the owner's
  `guitar-N.*` files by hand, and never commit what it says of them.
- test_conformance_search_fetch.py holds every origin of a search's rows to its Fetch (the corpus area
  `search-fetch`): a new table /api/search reads fails it until a record starts a lookup from its row
  (helpers/search_rows.py, rows.js's pick in Python, pinned by test_web_page_search_fetch.py).
- test_conformance_ireal.py writes the corpus area `ireal`: iReal Pro's chart reader (every fixture tune, a token tour
  of musics by its stated rule, hostile input from a seeded generator) and its thread pages, for core.ireal;
  test_conformance_ireal_lookup.py its lookup (vectors/lookup/ireal.jsonl), for core.sites.IRealFetch.
- fixtures/ holds samples of what each site answers (real response shapes, trimmed) and synthetic lyrics, sheets and
  files; fixtures/audio/ the MP3s whose length a reader guesses wrong and three every reader agrees on, written once by
  its make.sh with FFmpeg (no test runs it).

## What the corpus runs of the phone's ports

- test_corpus_coverage.py (slow, about 30 s) runs its `GENERATORS` in one child process, in check mode, under
  `sys.monitoring` (helpers/corpus_lines.py), and fails for a function of its `MODULES` with a line no record runs that
  tests/conformance/unported.toml doesn't name: a `[[computer_only]]` group (functions the phone has no port of, and
  why), `[unreachable."<module>"]` (`{ unrun = N, why }`, lines no record can reach or the phone has no port of) or `[not_yet_swept."<module>"]`
  (`N`, a debt). A number is exactly what is unrun, so it only goes down; the failure prints each entry as it should
  read.
- A new branch in a ported function gets the record that runs it (the phone then replays it); only a line none can
  reach is listed. A new module the phone ports joins `MODULES`, a generator that runs it `GENERATORS`.

## Browser tests

- A test that opens a page in Chromium is marked `@in_chromium` (or has it as its module's `pytestmark`,
  `helpers.browser.CHROMIUM_MARKS`): slow, skipped without Chromium, and run again, twice at most, before it fails
  (pytest-rerunfailures' `flaky`: a page on real time on a loaded machine now and then misses a wait it passes alone;
  the summary counts each rerun). A test that fails, passes and fails again under load still needs its fix.
- One that opens a page unmarked fails (`helpers.browser.require_in_chromium`).
- A browser test asserts what the page does, never how it looks (the owner's ask of 2026-12-18): what a control posts
  or queues, what is never sent to a site, the page's data, state kept across a reload, keyboard reach and focus. No
  size, width, fit, touch target, contrast, theme, radius, ellipsis, row count, animation, element order, icon,
  tooltip or wording: a page's look is checked by eye. test_page_scripts.py reads every page script for markup put in
  from a text, text run as code, and (the sheet's and the Guitar Pro page's) requests.
- It opens pages through:
  - helpers/browser.py, `dump_dom` (the DOM once the page's script ran, its timers on virtual time, in one Chromium
    per process and a fresh context per page) or `Browser` (a page on real time, to type, press keys, click and touch,
    in a browser context of its own of another Chromium the process's Browsers share, `_Driven`); each Chromium
    is the zone's it started in (TZ, read once), so a module run in UTC (conftest.py `_in_utc`) gets one of its own
    (tests/test_helpers_browser_zone.py);
  - or helpers/chromium.py, for a page whose policy refuses a test's script.
- None of them resolves a host name (`helpers.browser.NO_LOOKUPS`), and the other browser helpers in tests/helpers/
  build on them.
- A test that drives a page on real time (`Browser`) waits for the state it needs, never a fixed time: its workers
  share the machine with eleven others.
  - `Browser.wait`: an expression that throws while the page still loads is not true yet; once the page has loaded,
    it raises at once.
  - After a step that loads the page again (a reload, a songbook's next song), it waits for the new document, not the
    one before it (`window.before`, as `Browser.open` does for an address).
- The library page caracole serve serves asks /jobs.json every 1.5 s and counts Remove's five seconds:
  - `WebApp(timers=...)` shortens both for such a test (test_web_page.py's `QUICK`);
  - and caracole serve never sets it, so the page users get carries no timers (`WebControls.timers`).

## The instruments guard

- test_viewer_instruments_guard.py holds how the guitar, the ukuleles, the piano and the harmonica draw: nineteen
  scenes (the rail's panes, the strip, a card, the header's facts, a songbook, a harmonica tab's page, the phone's
  sheet), each root's HTML, boxes and computed styles (helpers/viewer_guard.py) against tests/fixtures/viewer/guard/,
  viewer.css's rules as they were, and the instruments' entries of before, each member in its place.
- Its fixtures are written again (`CARACOLE_VIEWER_GUARD=write nix develop -c pytest -q -n 0
  tests/test_viewer_instruments_guard.py`) only in a commit that changes no file of src/caracole/viewer/, or on
  purpose, with the change named in the commit's message.

## Programs and models the tests need

- Both shells set `CARACOLE_CJK_FONT` to the packages' font, `CARACOLE_PDF_FONTS` to their PDF fonts
  (nix/pdf-fonts.nix), and `CARACOLE_ALPHATAB_DIR` to alphaTab (nix/alphatab.nix).
- `.#autochords` adds torch, beat-this, librosa, openai-whisper and onnx, and for the tests alone onnxruntime and
  mir-eval (its image tests off: their baselines fail against this nixpkgs' matplotlib), and sets `CARACOLE_BTC_WEIGHTS` and
  `CARACOLE_BEAT_CHECKPOINT` to the files nix/autochords.nix fetches, and `CARACOLE_WHISPER_MODEL` and
  `CARACOLE_DEMUCS_MODEL` to Whisper large-v3 and HTDemucs (about 3.1 GB, fetched on a first build); both
  auto-chords shells put `demucs` on PATH: `.#autochords` the `cpu` build of demucs-rs (backend fixed at compile
  time; 712 s for a 149 s song), `.#autochords-cuda` nixpkgs' own wgpu build (the GPU, about 35 s). The suite points
  `CARACOLE_DEMUCS_BIN` at no program (tests/conftest.py), as it does yt-dlp's.
- `.#autochords-cuda` is that on `pkgsCuda` (flake.nix): a second nixpkgs whose python takes torch, torchaudio,
  torchvision and triton from the `-bin` packages, package-wide (one dependency on the CPU torch and buildEnv meets two
  torch builds). The unfree CUDA packages it admits are `cudaUnfree`, a list found by evaluating, not
  `allowUnfree`; a new torch-bin dependency that refuses to evaluate for its license is one more name there.
  torchaudio-bin does not bring torchcodec, so it is listed in the extra. `packages.autochords-cuda` is the package.
  The shell sets `CARACOLE_TORCH_CUDA=1`, as that package's wrapper does (`nix/`, package.nix's `cudaTorch`).
- Tests that need a real program or model skip without it:

| Needs | Tests | Set by |
|---|---|---|
| `chordpro` on PATH, or `CARACOLE_CHORDPRO_BIN` | the tests marked `chordpro`: real PDFs | both shells |
| `CARACOLE_CJK_FONT`: one `.ttf` or `.otf` with CJK glyphs | Chinese PDFs | both shells |
| `CARACOLE_PDF_FONTS`: Adwaita's four files (`helpers.fonts.PDF_FONTS`) | the real PDFs in Adwaita Sans (test_render.py, test_render_all.py, test_songbook_render.py: their fonts, and the glyphs embedded), the two-column estimates in its widths, test_pdf_fonts.py's Adwaita test | both shells |
| `CARACOLE_ALPHATAB_DIR`: alphaTab's three files (`helpers.guitar.alphatab_dir`) | test_web_guitar_browser.py: the Guitar Pro page in Chromium | both shells |
| `pdftotext` on PATH, or `CARACOLE_PDFTOTEXT` | the PDFs' text in test_render_all.py (fewer checks without it, no skip) | neither: `nix shell --inputs-from . nixpkgs#poppler-utils` |
| torch, librosa, beat_this, and `CARACOLE_BTC_WEIGHTS` with `CARACOLE_BEAT_CHECKPOINT`, or `CARACOLE_MODELS_DIR` (searched for `btc_model_large_voca.pt` and `final0.ckpt`) | the tests marked `autochords` | `.#autochords` |
| those and onnx, onnxruntime and mir_eval | test_autochords_export.py's and test_conformance_autochords_models.py's tests marked `autochords` | `.#autochords` |
| `CARACOLE_BTC_MAJMIN_WEIGHTS`, or `btc_model.pt` under `CARACOLE_MODELS_DIR` | `test_the_major_minor_model_loads_too` | neither |
| `ffmpeg` on PATH | `test_btc_reads_aac_from_the_itunes_store` | neither |
| `chromium` on PATH | the tests marked `@in_chromium` (Browser tests, above): the pages caracole writes and serves, in a real browser | neither |
