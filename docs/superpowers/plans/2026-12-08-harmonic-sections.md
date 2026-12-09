# Harmonic Sections, Key Reading and Colour Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Read each song's key with its mode, blues and lifts. Split each sheet into named sections. Find a section loop's harmonic colours. Let the library filter by colour and find similar songs. Every step is measured against the owner's library before it ships.

**Architecture:** There are six milestones in the spec's order. Each one is a branch of its own, mergeable alone. Measurement is a developer tool that reads caracole serve's existing GET routes and computes with the checkout's code. Three new pure modules in `viewer/` (`keyread.py`, `sections.py`, `colours.py`) and one in `autochords/` (`form.py`) are written in whole numbers with fixed tie-breaks. The phone ports them function for function: their constants go into `harmony.json` and their answers into a new corpus area, `harmony-read`. The kv record `render:progressions:<id>` gains only the members that carry something.

**Tech Stack:** Python 3.14 (standard library only in the new modules), Kotlin in `:viewer` and `:server`, the conformance corpus, and plain JavaScript in `library_assets/`.

**Spec:** `docs/superpowers/specs/2026-12-08-harmonic-sections.md` (section 5, the six steps, with every fix in section 4).

All paths are relative to `/home/dani/Projects/caracole`.

## Global Constraints

- Test first. Run Python through `nix develop -c pytest …`. The whole suite must pass before each commit (`nix develop -c pytest -q`). Before a merge, run `python3 -m tests.helpers.gates`.
- Kotlin parity lands in the same branch before its merge: `nix develop ./android -c gradle -p android test -x testReleaseUnitTest`. When the corpus or `android/` is touched, also run `CARACOLE_ANDROID_E2E=1 nix develop -c pytest -q -n 0 tests/test_android_e2e.py`.
- Never edit the corpus by hand. Regenerate it with `CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`, and run it twice when a generator reads a file another one writes.
- `:core`, `:viewer`, `:server` and `:autochords` never call JDK or ICU text APIs. Labels are folded with caracole's own `fold` (core's port) and never with `lowercase()`.
- A ported function has every line run by a corpus record, or it is named in `tests/conformance/unported.toml`. The new modules join `MODULES` in `tests/test_corpus_coverage.py`, and their generator joins `GENERATORS`.
- Scoring is in whole numbers only. Weights are integers: one per chord on a sheet; for audio, `floor(seconds * 1000 + 0.5)` ms in both languages. Ties break in a fixed order. No float is compared anywhere in the new modules.
- A colour needs its section's folded loop played at least twice across the song. Sections that share the loop's key count together, and filled sections count.
- A chip ships only when its share of songs is between 20‰ and 250‰ inclusive. The shares come from the dry run's data file, never from guesses.
- Colours from an auto sheet are marked heard. An auto sheet gets no colour that needs the bass or chord extensions (BTC has no slash chords and no 9ths).
- Lifts of +1 and +2 are found before any key scoring. A section has a key of its own only when the new tonic holds the whole section.
- A key is uncertain when `10 * margin < score`. While it is uncertain, no colour that depends on the key is raised; loop-name colours still are.
- iReal Pro sheets get named schemas only (ii–V chains, tritone substitution, backdoor, circle, blues) plus the song-form tags AABA, ABAC and 12-bar.
- LinkSeg is out of scope. Its ONNX output is float and CPU-dependent, so it cannot be byte-equal on the phone, and phase 12–13 of the e2e test expects one auto version with one digest. A computer-only label would make the two sides' auto sheets differ. It also needs an audio front end the phone's `:ml` doesn't have.
- `PAGES_VERSION` (viewer/page.py, now 8) goes to 9 only in Milestone 3b, when auto sheets start writing their sections. The key reader is a silent fix: pages re-render through `BUILD_FILES`.
- Conventional commits scoped by area (`feat(viewer)`, `feat(android)`, `test(harmony)`, `docs`). No Claude or AI attribution anywhere.
- Keep `docs/usage.md` and each touched folder's AGENTS.md in step, in the same commit.
- The owner's library is read only through GETs to caracole serve. The survey refuses any host but loopback and sends nothing but GET.

## Review Focus

1. **A sheet with no chord, only N.C., one chord, or every chord diminished.** `read_key` returns None, or a reading with no lift. No colour, no crash. (Task 3)
2. **Section labels in other cases, scripts and forms** ("CORO 2:", "Chorus x2", "2nd Verse", "[サビ]", "ODYSSEUS"). The labels are recognised, or kept as unknown, never dropped. (Task 8)
3. **An auto sheet in 3/4, or with downbeats that drift.** Bars are used only where they are regular, otherwise the chord string. No section starts inside a bar. (Task 11)
4. **A record written by an older caracole, or by a device, with none of the new members or with odd types.** It reads as no colours, no steps and no lift, and the page draws as before. (Task 17)
5. **The survey meets a 404, a non-UTF-8 `.cho` or a manifest entry without `unit`.** The song is skipped and counted with its reason, and the run goes on. (Task 1)

## File Structure

| File | Responsibility |
|---|---|
| `tests/helpers/harmony_survey.py` (new) | Reads serve's files and scores the gold set and colour shares. A developer tool, `python -m tests.helpers.harmony_survey` |
| `src/caracole/viewer/keyread.py` (new) | The one key reader: tonic, then mode, blues, lifts, section keys, margin |
| `src/caracole/viewer/theory.py`, `src/caracole/keys.py` | `estimate_key` becomes a thin view of `keyread.read_key` in both files |
| `src/caracole/viewer/harmony.py` | `progressions(..., keys=)` takes per-section keys |
| `src/caracole/viewer/sections.py` (new) | Label kinds (multilingual), fill by label, song form |
| `src/caracole/autochords/form.py` (new) | An auto sheet's parts: bar cells, regularity, repeat letters, names |
| `src/caracole/autochords/merge.py`, `autochords/sheet.py` | Section headers written, `raw["sections"]`, re-lay once |
| `src/caracole/viewer/colours.py` (new) | `COLOURS` rules as data, `colours_of`, `CHIPS` from the shares file |
| `src/caracole/viewer/colour_shares.json` (new) | The dry run's counts, committed by the owner's run |
| `src/caracole/progressions.py` | The lean record, the card's `colours`, `songs_with_colour` |
| `src/caracole/library_assets/library.js`, `card.js` | `#colour=`, the colour chips, `#like=` (similar songs) |
| `tests/test_conformance_harmony_read.py` (new) | Area `harmony-read`: `vectors/harmony/*.jsonl` |
| `tests/test_conformance_viewer_harmony.py` | `harmony.json` gains `keyread`, `sections`, `colours` |
| `android/viewer/.../viewer/harmony/KeyReader.kt`, `Sections.kt`, `Colours.kt` (new) | Ports of the three modules |
| `android/viewer/.../viewer/autochords/Form.kt` (new), `AutoSheet.kt`, `Relay.kt` | Port of `form.py` and the layout change |
| `android/viewer/.../viewer/progressions/Progressions.kt`, `android/server/.../server/page/MirrorPageData.kt` | The record, the card's `colours` and the page's `colours` |

**Ported or not.** All of `keyread.py`, `sections.py`, `form.py` and `colours.py` is ported, except `colours._chips`. That one is named in `unported.toml` as `[[computer_only]]` with module `viewer/colours.py` and this why: "CHIPS is data: the phone reads it from harmony.json; the dry run that measures it runs on the computer (tests/helpers/harmony_survey.py)". The survey and the gold scorer live in `tests/helpers/` and are not ported.

---

## Milestone 1: Measure before building (branch `feat/harmony-measure`)

It is mergeable alone: a developer tool, with no change to the product.

### Task 1: Read the library from caracole serve

**Files:**
- Create: `tests/helpers/harmony_survey.py`
- Test: `tests/test_harmony_survey.py`

**Interfaces:**
- Produces:
  - `Fetch = Callable[[str], bytes]`
  - `serve_fetch(base: str) -> Fetch`: GET only, and a `ValueError` for any host but `127.0.0.1`, `::1` or `localhost`.
  - `@dataclass(frozen=True) SurveySong(identity: str, key: str | None, key_source: str | None, provider: str | None, human: str | None, auto: str | None, heard: dict | None)`
  - `library_songs(fetch: Fetch) -> tuple[list[SurveySong], list[tuple[str, str]]]`: the songs, and what was skipped as `(path, why)`.
- The routes used:
  - `GET /api/offline`: the manifest.
  - Each entry whose path ends in `info.json`, `sheet.cho` or `sheet (auto).cho`, by its `url`.
  - `GET /api/peer/unit?id=<unit>` for songs with an auto sheet: the auto version's `raw` JSON gives `heard`.

- [ ] **Step 1: Write the failing tests**

```python
def test_it_reads_each_song_from_the_manifest_and_its_files(): ...
    songs, skipped = library_songs(FakeServe(MANIFEST, FILES))
    assert [s.identity for s in songs] == ["bitter-ruin/tom-thumb", "burnout-syndrome/hikariare"]
    assert songs[0].key == "D minor" and songs[0].key_source == "chords" and songs[0].provider == "ug"
    assert songs[0].human.startswith("{title:") and songs[0].auto is None
    assert songs[1].heard == {"contract": 1, "duration": 3.0, "chords": [[0.0, 2.0, "C"]], "beats": [], "downbeats": []}
    assert skipped == []

def test_a_404_or_bytes_that_are_no_utf8_skip_the_song_and_say_why():
    songs, skipped = library_songs(FakeServe(MANIFEST, {**FILES, CHO_URL: 404, INFO_URL2: b"\xff"}))
    assert [why for _, why in skipped] == ["404", "not UTF-8"]

def test_only_a_get_to_loopback_is_ever_sent():
    with pytest.raises(ValueError, match="loopback"):
        serve_fetch("http://192.168.1.2:8737")
    assert FakeServe.methods_seen == {"GET"}
```

- [ ] **Step 2:** Run `nix develop -c pytest -q tests/test_harmony_survey.py`. Expected: FAIL (`No module named 'helpers.harmony_survey'`).
- [ ] **Step 3: Implement** `serve_fetch`, `SurveySong` and `library_songs` in `tests/helpers/harmony_survey.py`. Use `urllib.request` with `method="GET"` and a 10 s timeout. Read the provider from `info.json`'s first `files[]` entry whose name is `sheet.txt`. The docstring says what it reads and that it writes nothing.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit: `git add tests/helpers/harmony_survey.py tests/test_harmony_survey.py && git commit -m "test(harmony): a survey that reads the library from caracole serve's GET routes, loopback alone"`

### Task 2: The gold set, its targets and the baseline report

**Files:**
- Modify: `tests/helpers/harmony_survey.py`
- Modify: `tests/AGENTS.md` (a line on the tool)
- Test: `tests/test_harmony_survey.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) GoldSong(identity: str, key: Key | None, blues: bool, colours: frozenset[str], not_colours: frozenset[str], sections: tuple[str, ...] | None, lift: int | None)`
  - `read_gold(text: str) -> list[GoldSong]`: a `ValueError` naming the entry for an unknown member or for a key that `theory.parse_key` can't read.
  - `TARGETS = {"tonic": 900, "key": 800, "major_minor": 900, "colour_precision": 800}`, in per mille.
  - `READERS: dict[str, Callable[[str], Key | None]]`: in this milestone `{"theory": …, "keys": …}`. `"read"` is added in Task 6.
  - `score_keys(songs, gold, reader: str) -> dict`, with members `"stated"`, `"pairs"`, `"owner"`. Each has `{"n", "tonic", "major_minor", "key"}` in per mille, plus `"misses": [identity, …]`.
  - `main(argv: list[str]) -> int`, with the options `--serve URL` (default `http://127.0.0.1:8737`), `--gold PATH` (default `$XDG_CONFIG_HOME/caracole/harmony-gold.toml`; none is fine), `--reader NAME` and `--json OUT`.
- The gold file lives in the owner's config folder, never in the library and never in the public repository, and is TOML:

```toml
[[song]]
identity = "artist-key/title-key"   # info.json's identity_key
key = "A Dorian"                    # any text theory.parse_key reads: "C major", "E Mixolydian"
blues = false                       # optional
colours = ["flat-seven"]            # optional, ids of colours.COLOURS
not_colours = ["borrowed"]          # optional
sections = ["Intro", "Verse", "Chorus"]  # optional
lift = 1                            # optional
```

- [ ] **Step 1: Write the failing tests**

```python
def test_the_gold_file_reads_each_song_and_refuses_what_it_cannot_read():
    [g] = read_gold('[[song]]\nidentity = "a/b"\nkey = "A Dorian"\ncolours = ["flat-seven"]\n')
    assert (g.key, g.colours, g.blues) == (Key(9, "dorian"), frozenset({"flat-seven"}), False)
    with pytest.raises(ValueError, match="a/b: key"):
        read_gold('[[song]]\nidentity = "a/b"\nkey = "H minor"\n')

def test_stated_keys_human_and_auto_pairs_and_the_owners_list_are_scored_apart():
    report = score_keys(SONGS, GOLD, "theory")
    assert report["stated"]["n"] == 2 and report["stated"]["tonic"] == 500  # the blues read as F: a miss
    assert report["stated"]["misses"] == ["blues/in-c"]
    assert report["pairs"]["n"] == 1 and report["owner"]["n"] == 1

def test_the_report_names_each_target_met_or_not(capsys):
    assert main(["--reader", "theory", "--serve", "fake"]) == 0
    assert "tonic 500‰ (target 900‰): below" in capsys.readouterr().out
```

- [ ] **Step 2:** Run the tests. Expected: FAIL on the missing names.
- [ ] **Step 3: Implement** `read_gold`, `score_keys` and `main`.
  - "Stated" is a song whose `key_source == "tab"` and which has a human sheet. Its tonic and major/minor are compared with the reader's reading of the human `.cho`'s chords (`parse_sheet(cho).chords` through `parse_chord(strict=False)`).
  - "Pairs" are songs with both sheets: the reading of the human sheet against the reading of the auto sheet.
  - "Owner" is the gold file: tonic plus mode.
  - Major/minor maps ionian, lydian and mixolydian to major, and the other modes to minor.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Owner step (not a commit).** The owner runs `nix develop -c python -m tests.helpers.harmony_survey --reader theory --json .superpowers/harmony/baseline-theory.json` and the same with `--reader keys`, then confirms or changes `TARGETS`. On 2026-12-08 the live library had 110 human sheets, 23 auto sheets and only 2 songs with both, so the stated keys and the owner's list carry the gold set.
- [ ] **Step 6:** Commit: `git commit -am "test(harmony): the gold set (stated keys, human and auto pairs, the owner's list), its targets, and the two estimators' baseline"`

**Milestone check:** the gate passes, and the baseline numbers are written in the merge message.

---

## Milestone 2: One key reader that knows modes, blues and lifts (branch `feat/key-reader`)

### Task 3: Tonic first, then mode, blues, margin

**Files:**
- Create: `src/caracole/viewer/keyread.py`
- Test: `tests/test_viewer_keyread.py`

**Interfaces:**
- Produces (in `keyread.py`):
  - `Weighted = tuple[Chord, int]`
  - `MODE_ORDER = ("ionian", "aeolian", "mixolydian", "dorian", "lydian", "phrygian", "locrian")`
  - `BLUES_SHARE = (3, 4)`
  - `LIFT_STEPS = (1, 2)`
  - `LIFT_LEAST = 4`
  - `@dataclass(frozen=True) Lift(section: int, at: int, steps: int)`: `at` is an index into that section's chords as given.
  - `@dataclass(frozen=True) KeyReading(key: Key, blues: bool, score: int, second: Key | None, margin: int, fit: int, lifts: tuple[Lift, ...] = (), sections: tuple[Key | None, ...] = ())`, with the property `uncertain -> bool`, which is `10 * margin < score`.
  - `read_key(sections: Sequence[Sequence[Weighted]]) -> KeyReading | None`

- [ ] **Step 1: Write the failing tests**

```python
CASES = [  # one section, a weight of 1 a chord -> (tonic, mode, blues)
    ("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7", (0, "ionian", True)),
    ("Dm7 G Dm7 G Dm7 G Dm7 G", (2, "dorian", False)),
    ("C G Am F C G Am F", (0, "ionian", False)),
    ("G F C G G F C G", (7, "mixolydian", False)),
    ("Am G Am G Am G", (9, "aeolian", False)),
    ("Em D C D Em D C D", (4, "aeolian", False)),
    ("Am F C G Am F C G", (9, "aeolian", False)),
    ("Am Dm E7 Am", (9, "aeolian", False)),
    ("Am D Am D", (9, "dorian", False)),
    ("C D C D", (0, "lydian", False)),
    ("C Bb F C", (0, "mixolydian", False)),
    ("E A E B7 A E", (4, "ionian", False)),
]

@pytest.mark.parametrize("names, want", CASES)
def test_the_tonic_then_its_mode(names, want):
    r = read_key([[(parse_chord(n), 1) for n in names.split()]])
    assert (r.key.tonic, r.key.mode, r.blues) == want

def test_the_score_margin_and_doubt_are_whole_numbers():
    blues = read_key([[(parse_chord(n), 1) for n in "C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split()]])
    assert (blues.score, blues.margin, blues.uncertain) == (31, 16, False)
    vamp = read_key([[(parse_chord(n), 1) for n in "C F C F C F".split()]])
    assert (vamp.key, vamp.score, vamp.margin, vamp.uncertain) == (Key(5, "ionian"), 16, 1, True)

def test_weights_count_as_long_as_the_chord_sounds():
    rows = [("Am", 1000), ("C", 20000), ("G", 4000), ("F", 4000), ("C", 20000)]
    assert read_key([[(parse_chord(n), w) for n, w in rows]]).key == Key(0, "ionian")

def test_nothing_to_read_is_none():  # Review Focus 1
    assert read_key([]) is None and read_key([[]]) is None
    assert read_key([[(parse_chord("Bdim"), 1)]]).fit == 0
```

- [ ] **Step 2:** Run `nix develop -c pytest -q tests/test_viewer_keyread.py`. Expected: FAIL (no module).
- [ ] **Step 3: Implement `read_key`.** It imports `theory` and `harmony` at the top; nothing imports it at module level. `W` is the total weight; `s` runs over sections, with `W_s` each section's weight. A chord's third is "M" (interval 4), "m" (interval 3) or none. The scoring, which the tests don't fully determine:

```
blues tonics: t where dominant-7th chords (4 and 10 in intervals, not 11) sit on ≥2 of {t, t+5, t+7}
              and 4·(weight of chords rooted on {t, t+5, t+7}) ≥ 3·W. Candidates: those, else 0..11.
              (Bug hunt, 2026-12-09: only chords there with a major third or none count, and no chord
              rooted t is minor; see "The bug hunt's blues pass" after Milestone 5's steering.)
score(t) = 2·R + 2·A + V + IV + Σ_s (W_s if s's first chord root == t) + (W_s // 4 if s's last chord root == t)
  R  = weight of chords rooted t that are not diminished (3 and 6 without 7)
  A  = weight of chords rooted t right after a chord rooted t+7 with a major third
  V  = weight of chords rooted t+7 with a major third;  IV = weight of chords rooted t+5
best tonic: max by (score, song's first chord root == t, -t)
mode: ionian for a blues; else, among MODE_ORDER modes whose tonic third matches the
      thirds of chords rooted t (none: all), max by (fit, -MODE_ORDER.index); fit(m) = weight of chords
      harmony._holds(Key(t, m), chord); KeyReading.fit = 1000·fit // W
second: the runner-up tonic's key (its mode chosen the same way); margin = score − its score
```

- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(viewer): keyread.read_key, the tonic first then its mode among seven, a blues pass, the margin and doubt in whole numbers"`

### Task 4: Lifts found before any key work

**Files:**
- Modify: `src/caracole/viewer/keyread.py`
- Test: `tests/test_viewer_keyread.py`

**Interfaces:**
- Produces: `find_lifts(sections: Sequence[Sequence[Weighted]]) -> tuple[Lift, ...]`. `read_key` calls it first and scores the lifted chords transposed down by their accumulated steps.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_last_chorus_a_semitone_up_is_a_lift_not_a_new_key():
    names = "C G Am F C G Am F Db Ab Bbm Gb Db Ab Bbm Gb".split()
    r = read_key([[(parse_chord(n), 1) for n in names]])
    assert r.lifts == (Lift(0, 8, 1),) and r.key == Key(0, "ionian")

def test_a_lift_of_a_whole_section_and_a_tone():
    verse, chorus = "C G Am F C G Am F".split(), "D A Bm G D A Bm G".split()
    assert find_lifts([[(parse_chord(n), 1) for n in verse],
                       [(parse_chord(n), 1) for n in chorus]]) == (Lift(1, 0, 2),)

def test_a_bridge_on_other_chords_is_no_lift():
    assert find_lifts([[(parse_chord(n), 1) for n in "C G Am F C G Am F Dm Em F G".split()]]) == ()
```

- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement `find_lifts`.**
  - Tokens are `(root, third)`, with repeats of one chord held once.
  - For each section `s` in order, and each start `p` from 0 (`p == 0` only for `s > 0`) up to `len − LIFT_LEAST`: the run `held[p:]` folds to its shortest whole period (`harmony._period` on tokens), or to the whole run.
  - It is a lift of `d` in `LIFT_STEPS` (tried in that order) when the run's cycle, shifted down by `d`, is a rotation of an earlier section's folded cycle, or of `held[:p]`'s cycle played at least once whole.
  - The first `(s, p, d)` found wins. The scan goes on after it with the lifted chords counted as transposed down.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(viewer): lifts of a semitone or a tone found before the key is read, the lifted chords read transposed back"`

### Task 5: A key for a section only when its tonic holds the whole section

**Files:**
- Modify: `src/caracole/viewer/keyread.py`
- Test: `tests/test_viewer_keyread.py`

**Interfaces:**
- Produces: `section_keys(sections: Sequence[Sequence[Weighted]], song: Key, lifts: tuple[Lift, ...]) -> tuple[Key | None, ...]`, filled into `KeyReading.sections`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_bridge_wholly_in_another_key_has_its_own():
    verse = [(parse_chord(n), 1) for n in "C Am F G C Am F G".split()]
    bridge = [(parse_chord(n), 1) for n in "Eb Cm Ab Bb Eb Cm Ab Bb Eb".split()]
    assert read_key([verse, bridge, verse]).sections == (None, Key(3, "ionian"), None)

def test_two_borrowed_chords_are_no_modulation():
    verse = [(parse_chord(n), 1) for n in "C Am F G C Ab Bb C".split()]
    assert read_key([verse]).sections == (None,)
```

- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement `section_keys`.** A section that is not lifted, and has at least `LIFT_LEAST` held chords, takes `read_key([section]).key` only when all of the following hold:
  - its tonic differs from the song's;
  - the reading is certain;
  - its first or last chord's root is that tonic;
  - the section's own score exceeds the song tonic's score on that section by at least a tenth of it.

  Otherwise the section's entry is None.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(viewer): a section read in its own key only when its tonic holds it whole"`

### Task 6: Replace both estimators; record lifts, section keys and doubt

**Files:**
- Modify: `src/caracole/viewer/theory.py:416-464` (`estimate_key`; `_key_score` deleted)
- Modify: `src/caracole/keys.py:182-229` (`estimate_key`; `_PROFILES`, `_correlation`, `TONIC_SHARE` and `EDGE` deleted), and `INFO_VERSION` 4 → 5
- Modify: `src/caracole/viewer/harmony.py:1241-1267` (`progressions(..., keys=())`)
- Modify: `src/caracole/progressions.py:102-136` (`sheet_progressions(cho, key, key_source=None, provider=None)`)
- Modify: `src/caracole/render.py:1770-1779` (pass the human sheet's provider)
- Modify: `tests/helpers/harmony_survey.py` (`READERS["read"]`)
- Modify: `docs/usage.md` (the guessed key may name a mode; blues; a lifted chorus), `src/caracole/AGENTS.md` (keys.py, progressions.py), `src/caracole/viewer/AGENTS.md` (Music theory)
- Test: `tests/test_viewer_theory.py`, `tests/test_keys.py`, `tests/test_progressions.py`

**Interfaces:**
- Consumes: `read_key` and `KeyReading` (Tasks 3–5).
- Produces:
  - `theory.estimate_key(chords: list[Chord]) -> Key | None`: the reading's key, any of the seven modes, with a weight of 1 a chord.
  - `keys.estimate_key(chords) -> str | None`: a `str` is a weight of 1000; `(name, seconds)` becomes `floor(seconds*1000+0.5)`. Names are read by `parse_chord(name, strict=False)`. It gives None when `fit < 600`. Major/minor as in Task 2; the spelling as before (the chords' own spelling wins).
  - `harmony.progressions(sections, key, keys: Sequence[Key | None] = ())`: the i-th section is read in `keys[i]` when that is given and not None.
  - The record gains these members:
    - on a section: `"lift": n` on the part after a lift, which is split off as its own section with the same label and read in the song key plus `n`; `"in": "E♭ major"` on a section read in its own key;
    - at the top: `"uncertain": true` and `"blues": true`, each only when so.

    Section keys apply only when the reading's tonic equals the key the viewer reads the sheet in.

- [ ] **Step 1: Write the failing tests**

```python
# test_viewer_theory.py
def test_a_blues_is_read_on_its_own_tonic():
    assert estimate_key([parse_chord(n) for n in "C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split()]) == Key(0, "ionian")
    assert estimate_key([parse_chord(n) for n in "Dm7 G Dm7 G".split()]) == Key(2, "dorian")

# test_keys.py
def test_one_reader_for_tabs_and_audio():
    assert estimate_key("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split()) == "C"
    assert estimate_key("Em D C D".split()) == "E minor"
    assert estimate_key([("Am", 1.0), ("C", 20.0), ("G", 4.0), ("F", 4.0), ("C", 20.0)]) == "C"

# test_progressions.py
LIFTED = "{title: X}\n{comment: Chorus}\n[C]a [G]b [Am]c [F]d [C]a [G]b [Am]c [F]d\n[Db]a [Ab]b [Bbm]c [Gb]d [Db]a [Ab]b [Bbm]c [Gb]d\n"
def test_a_lifted_chorus_reads_as_the_same_numerals_a_semitone_up():
    found = sheet_progressions(LIFTED, None)
    first, lifted = found["sections"]
    assert found["key"] == "C major" and "uncertain" not in found
    assert first["numerals"] == lifted["numerals"] == ["I", "V", "vi", "IV"]
    assert lifted["lift"] == 1 and "lift" not in first
```

- [ ] **Step 2:** Run `nix develop -c pytest -q tests/test_viewer_theory.py tests/test_keys.py tests/test_progressions.py`. Expected: the new tests fail. Note every old estimate assertion that changes answer, and in the commit message say why each changed (the blues read as C, for one).
- [ ] **Step 3: Implement** the signatures above. `theory.estimate_key` imports `keyread` inside the function (harmony imports theory). `READERS["read"]` is `lambda cho: read_key(...)` over `parse_sheet` sections.
- [ ] **Step 4:** Run `nix develop -c pytest -q`. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -am "feat(viewer): one key reader for every sheet and for audio, in place of both estimators; a lifted part and a section in its own key in the record; keys.py's INFO_VERSION 5"`

### Task 7: The corpus and the phone follow

**Files:**
- Create: `tests/test_conformance_harmony_read.py` (area `harmony-read`: `vectors/harmony/keyread.jsonl`, with records `read_key_of` over the CASES, the seeded sections of `viewer_corpus.progressions()` and sheets, and every lift and section-key case)
- Modify: `tests/test_conformance_viewer_harmony.py` (`constants()` gains `"keyread": {"MODE_ORDER", "BLUES_SHARE", "LIFT_STEPS", "LIFT_LEAST"}`; `progressions_of` records gain `keys`)
- Modify: `tests/conformance/budget.json` (`"harmony": 600000`), `tests/test_corpus_coverage.py` (`MODULES += ("viewer/keyread.py",)`, `GENERATORS += "harmony_read"`)
- Create: `android/viewer/src/main/kotlin/io/github/danielhp95/caracole/viewer/harmony/KeyReader.kt`, `android/viewer/src/testFixtures/kotlin/io/github/danielhp95/caracole/viewer/testing/replays/HarmonyReadReplay.kt` (area `harmony-read`, registered in `ViewerReplays.kt`), `android/viewer/src/test/kotlin/io/github/danielhp95/caracole/viewer/harmony/KeyReaderTest.kt`
- Modify: `Theory.kt` (`estimateKey` delegates), `MusicKeys.kt` (`estimateWeighted` delegates, ms as `floor(x*1000.0+0.5).toLong()`), `harmony/Progressions.kt` (`keys`), `progressions/Progressions.kt` (`record`'s `lift`, `in`, `uncertain`, `blues`, `provider`), `render/internal/SongPass.kt:418` (provider), `android/AGENTS.md` (Harmony)

**Interfaces:**
- Produces (Kotlin):
  - `KeyReader.read(sections: List<List<Pair<Chord, Int>>>): KeyReading?`
  - `KeyReader.findLifts(...)`
  - `KeyReader.sectionKeys(...)`
  - `data class KeyReading` and `data class Lift`, mirroring Python.

- [ ] **Step 1:** Write the generator with `check()` and the replay test `KeyReaderTest` (`HarmonyReadReplay.replay(misses)`; no misses).
- [ ] **Step 2:** Run `CARACOLE_CORPUS=write …` twice, then `nix develop ./android -c gradle -p android :viewer:test --tests '*KeyReaderTest*'`. Expected: FAIL (`KeyReader` unresolved).
- [ ] **Step 3: Implement `KeyReader.kt`** function for function, its constants from `ViewerData.table("harmony")["keyread"]`, `Long` weights.
- [ ] **Step 4:** Run the gradle gate, the coverage test (`nix develop -c pytest -q tests/test_corpus_coverage.py`) and the e2e. Expected: PASS, with no unported entry for `keyread.py`.
- [ ] **Step 5:** Commit: `git commit -m "feat(android): KeyReader, the key reader to the byte; Theory.estimateKey and MusicKeys.estimateWeighted read through it; the corpus regenerated, area harmony-read"`

**Milestone check (owner):** run the survey with `--reader read`, and beside it with `--reader theory` and `--reader keys` (the flat readers the page, info.json and auto sheets ship, `keyread.read_flat`). Merge only when `stated.tonic` and `owner.key` meet the targets for each, or when the owner accepts the numbers.

### Milestone 2's minor round (2026-12-08)

The milestone check found the new reader below the two it replaced. Of the 57 songs whose tab states a key, it read fewer tonics right: the theory path 666‰ and the keys path 649‰, against the old 754‰ and 719‰. The owner chose to hold the merge for one measured round on minor keys. Every number below comes from the same cached copy of the library. The old estimators are run from `git archive fa95731cd`, in a process of their own.

- **What was found:** most misses were songs whose first chord is bVI, IV, V or vi. The reader took that chord's root for the tonic, as a mode on the same notes (bVI as Lydian, V as Mixolydian). A minor song's own cadences (bVII–i, bVI–bVII–i, iv–i, v–i) earned nothing, while its bIII and bVI earned V–I credit.
- **What was kept:**
  - A tonic's score adds twice the weight its major or minor scale holds (`HELD = 2`, through `harmony._holds`).
  - A minor chord reached by the Aeolian cadence (bVI and bVII both, in either order, then i) counts as a V–I arrival does.
  - Scores are counted in eighths of a weight (`EIGHTHS = 8`), so a weight of 1 and a weight of 1000 read the same key.
- **Measured and rejected, with the tonic on the theory path:**
  - crediting v–i and iv–i: 631‰;
  - any major bVII–i: 789‰, but 41 of 44 shapes;
  - the old profile correlation picking the tonic: 754‰, but 34 of 40 shapes;
  - a profile term added to the score: at most 771‰;
  - `HELD` counted once, three or four times: it broke shapes.
- **Result, live (tonic / major-minor):**
  - theory path 807 / 859, against the old 754 / 842;
  - keys path 789 / 842, against the old 719 / 807;
  - `read_key` by sections 701 / 807, up from 596 / 736.
  - Every one of the 44 `SHAPES` rows reads as expected.
  - Ren and Jorge Rivera-Herrans are 45 of the 57 songs. Without them (12 songs), the theory path reads 916‰ and both old paths read 833‰.
- **Known gaps:**
  - A Phrygian i–bII–bIII sheet reads as Phrygian by sections but as major on the flat path.
  - Three songs the old theory path read right are now missed: puppeteer, crutch and everybody-drops.
  - For a sheet with a capo, the survey's truth goes through the estimate it judges.

---

## Milestone 3: Sections from each source's own evidence (branch `feat/sections`)

### Task 8: Section labels in every language the library has

**Files:**
- Create: `src/caracole/viewer/sections.py`
- Test: `tests/test_viewer_sections.py`

**Interfaces:**
- Produces:
  - `KINDS = ("intro", "verse", "pre-chorus", "chorus", "post-chorus", "bridge", "solo", "instrumental", "interlude", "break", "drop", "outro", "coda", "tag", "ending")`
  - `LETTERS = ("A", "B", "C", "D")`
  - `SYNONYMS: dict[str, str]`, as written: English, Spanish (verso, estrofa, coro, estribillo, precoro, pre-coro, puente, interludio, final), Portuguese (refrão, ponte, pré-refrão), French (couplet, refrain, pont), Italian (strofa, ritornello), German (strophe, zwischenspiel), Japanese (aメロ, a-melo, bメロ, b-melo, サビ, sabi, 大サビ, cメロ, イントロ, 間奏, アウトロ), Chinese (主歌, 副歌, 前奏, 间奏, 間奏, 尾奏, 桥段, 橋段, 导歌).
  - `_FOLDED`: the same table built with `normalize.fold`.
  - `section_kind(label: str | None) -> str | None`
  - `section_number(label: str | None) -> int | None`

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("label, kind, number", [
    ("Verse 2", "verse", 2), ("2nd Verse", "verse", 2), ("CORO 2:", "chorus", 2), ("Chorus x2", "chorus", None),
    ("Estribillo", "chorus", None), ("Pré-Refrão", "pre-chorus", None), ("サビ", "chorus", None),
    ("Aメロ", "verse", None), ("副歌", "chorus", None), ("Middle 8", "bridge", None),
    ("A", "A", None), ("Ending 1", "ending", 1), ("ODYSSEUS", None, None), (None, None, None)])
def test_a_label_is_its_kind_and_number(label, kind, number):  # Review Focus 2
    assert (section_kind(label), section_number(label)) == (kind, number)
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - A single capital `A`–`D` is checked before folding.
  - Then fold the label, take the longest synonym phrase among its words, and drop `xN`, ordinals and punctuation.
  - The number is the first run of ASCII digits, except one after `x`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(viewer): sections.section_kind, a section's label read as its kind in every language the library has, an unknown one kept"`

### Task 9: Fill by label, group by loop, song forms; into the record

**Files:**
- Modify: `src/caracole/viewer/sections.py`, `src/caracole/progressions.py` (`sheet_progressions`), `docs/usage.md`, `src/caracole/AGENTS.md`
- Test: `tests/test_viewer_sections.py`, `tests/test_progressions.py`

**Interfaces:**
- Produces:
  - `fill_from(sections: Sequence[tuple[str | None, bool]]) -> list[int | None]`: `(label, has chords)` in, and for a chordless section with a known kind, the index of the first earlier section of that kind (and number 1 or none) with chords.
  - `song_form(labels: Sequence[str | None], names: Sequence[str | None]) -> str | None`: `"12-bar"` when any section is named "the 12-bar blues" whole. Otherwise `"AABA"` or `"ABAC"` when the letters, with `Ending 2` repeating the letter before its `Ending 1`, and Intro, Coda and Ending left out, are exactly those.
  - The record gains these members:
    - on a section: `"kind"` when known; `"filled": true` on a section that takes another's chords;
    - at the top: `"form"` when found.
  - Repeats across the song: `plays(loop key) = Σ repeats of the sections with that key`, which Task 14 reads.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_chordless_verse_2_plays_verse_1():
    assert fill_from([("Verse 1", True), ("Chorus", True), ("Verse 2", False), ("ODYSSEUS", False)]) == [None, None, 0, None]

def test_the_forms():
    assert song_form(["A", "Ending 1", "Ending 2", "B", "A"], [None] * 5) == "AABA"
    assert song_form(["A", "B", "A", "C"], [None] * 4) == "ABAC"
    assert song_form(["Verse"], ["the 12-bar blues"]) == "12-bar"
    assert song_form(["Verse", "Chorus"], [None, None]) is None

def test_a_filled_section_is_recorded_with_its_kind():
    found = sheet_progressions(CHO + "{comment: Verse 2}\nwords alone\n", None)
    filled = found["sections"][-1]
    assert (filled["section"], filled["kind"], filled["filled"], filled["numerals"]) == ("Verse 2", "verse", True, ["vi", "IV", "I", "V"])
```

- [ ] **Step 2:** Run. Expected: FAIL. Update `test_a_sheets_sections_are_read_as_numerals_in_the_key_of_its_viewer`'s dict with `"kind": "verse"`.
- [ ] **Step 3: Implement.** `sheet_progressions` keeps sections with no chords, fills them with `fill_from`, and reads `ireal`'s `[A]`/`[Ending 1]` labels as they are written (ireal.py is unchanged).
- [ ] **Step 4:** Run the suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -am "feat(viewer): a section with no chords plays the one its label names; song forms AABA, ABAC and 12-bar in the record"`

### Task 10: The phone follows the sections

**Files:**
- Modify: `tests/test_conformance_harmony_read.py` (`vectors/harmony/sections.jsonl`: every label of `viewer_corpus.sheets()`, the table, `fill_from` and `song_form` cases), `tests/test_conformance_viewer_harmony.py` (`"sections": {"KINDS", "LETTERS", "_FOLDED"}`), `tests/test_corpus_coverage.py` (`MODULES += ("viewer/sections.py",)`)
- Create: `android/viewer/.../viewer/harmony/Sections.kt`, `SectionsTest.kt`
- Modify: `progressions/Progressions.kt` (`kind`, `filled`, `form`), `android/AGENTS.md`

- [ ] **Step 1:** Add the records, regenerate, and add `SectionsTest` replaying `sections.jsonl`.
- [ ] **Step 2:** Run `gradle … :viewer:test --tests '*SectionsTest*'`. Expected: FAIL.
- [ ] **Step 3: Implement `Sections.kt`.** `sectionKind(label: String?): String?`, `sectionNumber`, `fillFrom`, `songForm`. Folding goes through core's `Normalize.fold`.
- [ ] **Step 4:** Run the gates and the e2e. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(android): Sections, a label's kind, fill and form to the byte; the corpus regenerated"`

### Milestone 3b: Auto sheets write their sections (branch `feat/auto-sections`)

Recommended as a later plan of its own. It changes every auto sheet's bytes on both sides, the e2e scenario's sheet, the re-lay and `PAGES_VERSION`, so it deserves its own review. Its tasks are given here at the level of files, interfaces and tests.

### Task 11: Parts from repeats, in whole numbers

**Files:**
- Create: `src/caracole/autochords/form.py`
- Test: `tests/test_autochords_form.py`

**Interfaces:**
- Produces:
  - `MIN_UNITS = 2`, `MAX_UNITS = 16`, `PART_COST = 4`, `MOST_OCCURRENCES = 8`, `REGULAR_TENTHS = 9`
  - `bar_cells(segs: Sequence[ChordSegment], bars: Sequence[float]) -> list[str]`: each bar's chords as `merge._chart` reads them, `"N.C."` a symbol.
  - `regular(bars: Sequence[float], grid: Sequence[float]) -> bool`: at least 9 bars in 10 have the median beat count.
  - `units(segs, bars, grid) -> tuple[list[str], list[float]]`: bar cells where regular, else the chord string (merged runs, N.C. a symbol), with each unit's start time.
  - `letters(symbols: Sequence[str]) -> list[tuple[int, int, str]]`: covers every unit, letters in the order first seen; a filler run is `"-"`.
  - `names(parts: list[tuple[int, int, str]], starts: list[float], lines: Sequence[tuple[float, str]]) -> list[str]`
- The algorithm:

```
match(a, b, L): mismatches of symbols[a:a+L] vs symbols[b:b+L] ≤ L // 8
occ(i, L): greedy count of non-overlapping j ≠ i, j ascending, with match(i, j, L), at most MOST_OCCURRENCES
best[p] = max(best[p+1] (a filler unit), max over L in MIN_UNITS..MAX_UNITS with occ ≥ 1 of best[p+L] + L·occ − PART_COST)
ties: the longer L, then a part over a filler. A part takes the letter of the first earlier part of the same L it matches.
names: no lyrics at all → letters ("A", "B"); else the letter whose parts hold the most sung lines whose words recur in two of
its parts is "Chorus", other letters with sung lines "Verse", a letter played once after the first Chorus with lines "Bridge",
a part with no line before the first sung part "Intro", after the last "Outro", else "Instrumental".
```

- [ ] **Step 1: Write the failing tests**

```python
def test_verse_chorus_by_repeats():
    s = list("aaaabbbbaaaabbbbccbbbb")
    assert [l for _, _, l in letters(s)] == ["A", "B", "A", "B", "C", "B"]

def test_a_waltz_or_drifting_downbeats_fall_back_to_the_chord_string():  # Review Focus 3
    assert regular(BARS_3_4_THEN_4_4, GRID) is False
    syms, starts = units(SEGS, BARS_3_4_THEN_4_4, GRID)
    assert syms == ["C", "G", "Am", "F", "C", "G", "Am", "F"] and all(t in [s.start for s in SEGS] for t in starts)

def test_lyrics_vote_and_none_gives_letters():
    assert names(PARTS, STARTS, LINES) == ["Intro", "Verse", "Chorus", "Verse", "Chorus", "Bridge", "Chorus", "Outro"]
    assert names(PARTS, STARTS, []) == ["A", "B", "A", "B", "C", "B"]
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement** as specified.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(autochords): form.py, an auto sheet's parts from its repeats in whole numbers, named by the lyrics' votes"`

### Task 12: `build_sheet` writes the parts, and sheets re-lay once

**Files:**
- Modify: `src/caracole/autochords/merge.py` (`_body`, `_synced_body`, `_chart`'s callers), `src/caracole/autochords/sheet.py` (`raw_of` adds `"sections"`; `_relay_due` returns "made before its sections were written" when it is missing), `src/caracole/viewer/page.py` (`PAGES_VERSION = 9`), `docs/usage.md`, `docs/autochords.md`, `src/caracole/autochords/AGENTS.md`
- Test: `tests/test_autochords_merge.py`, `tests/test_autochords_sheet.py`

**Interfaces:**
- `build_sheet` unchanged in signature.
- Each part's name heads its first line: `[Verse]`, `[Chorus]`, or a letter with no lyrics. A chart block takes its part's name in place of `[Intro]`/`[Instrumental]`/`[Outro]`. A sheet with no lyrics splits `[Chords]` at its parts.
- `raw["sections"]` holds the names in order.

- [ ] **Step 1:** Write the failing tests:
  - `test_a_synced_sheet_heads_its_verses_and_choruses`: the expected text, with `[Verse]` before the first sung line and `[Chorus]` before the repeated block;
  - `test_a_sheet_without_sections_in_its_raw_is_relaid_once` (`relay_due(...) == "made before its sections were written"`).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Bump `PAGES_VERSION` to 9, with its comment line "9: an auto sheet's sections named (2026-12)".
- [ ] **Step 4:** Run the suite. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -am "feat(autochords): an auto sheet writes its verses and choruses, each heard sheet laid out again once; PAGES_VERSION 9"`

### Task 13: The phone's auto sheet to the byte

**Files:**
- Create: `android/viewer/.../viewer/autochords/Form.kt`, `FormTest.kt`
- Modify: `AutoSheet.kt` (`body`, `syncedBody`), `SheetHalf.kt` (raw), `Relay.kt` (`due`); `tests/test_conformance_harmony_read.py` (`vectors/harmony/form.jsonl`); `tests/test_corpus_coverage.py` (`MODULES += ("autochords/form.py",)`); `android/AGENTS.md`

- [ ] **Step 1:** Add the records and regenerate the corpus (`merge.jsonl`, `sheet.jsonl`, `relay.jsonl` and the pages change).
- [ ] **Step 2:** Run gradle `:viewer:test`. Expected: FAIL.
- [ ] **Step 3: Implement** the port.
- [ ] **Step 4:** Run the gates and the e2e: one auto version, one digest. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(android): an auto sheet's sections on the phone to the byte (Form, AutoSheet, Relay.due); the corpus regenerated"`

### Steering after Milestone 3 (2026-12-09)

The owner was away and left every decision to the session. After Milestone 3, a plan check (Fable 5.2) and the session decided the following.

- **What Milestone 3 measured** on the cached library:
  - 1009 sections in 130 songs, 721 of them with a kind;
  - 4 filled sections, in 3 songs;
  - no song form at all: the library's three iReal charts each write a repeated A only once.
  - So fills and forms add little today.
- **Milestones 3b and 6 are deferred** to later plans of their own, as recommended above.
  - 3b rewrites every auto sheet on both sides and bumps `PAGES_VERSION`.
  - 6 names new two-chord loops on every sheet's Harmony pane.
  - Task 14 reads the record's sections from Tasks 6 and 9. An auto sheet's sections keep the labels it writes today.
- **Task 14's interface:** `colours_of(sections, key: Key, *, uncertain: bool, auto: bool, ireal: bool, bass=()) -> list[list[str]]`.
  - The key is the viewer's key that `sheet_progressions` numbers the sheet in: a stated key, or the reader's.
  - A section with its own key (`in`) is read in that key's mode.
  - `uncertain` is the record's own doubt condition (ours, the key guessed, and `reading.uncertain`), so the colours and the record never disagree.
  - The plan's tests use `Key` values, and `uncertain=True` in place of `replace(C, margin=0)`.
  - Plays are summed with `sections.plays` over the sections that share a `key`. A filled section counts as a play.
- **The bass rules** (`lament`, `pedal`) stay as rows with `needs="bass"`.
  - No caller passes bass in this plan, so they never fire.
  - Unit tests and corpus records cover them, and they never become chips.
  - The docstring and AGENTS.md say so.
- **Every rule gets a near-miss test**: a loop that almost matches and must not.
- **Task 15's owner step is the session's.**
  - The dry run on the cached library (`.superpowers/sdd/harmonic-sections/minor/songs.pickle`) writes the measured `colour_shares.json`.
  - Each colour whose share is from 20‰ to 250‰ then gets a precision check. Its matched songs and sections are listed in `.superpowers/harmony/colour-hits.md`, and each hit is judged right or wrong against the spec's table.
  - A colour under 800‰ precision is struck. Its reason goes in the shares file's `"struck"` member, which `_chips` leaves out.
  - The plan check advised leaving `CHIPS` empty until the owner measures them. The session overrides that, because the owner delegated the decision and asked for the colours to ship.
- **Milestone 5's limits:**
  - Colours are written on the record's sections whatever `CHIPS` holds, so `caracole search --colour` works for every colour.
  - Cards and the page's colours table show only `CHIPS`.
  - No `PAGES_VERSION` bump: only index.html changes.
  - A record written by Milestone 3's code reads cleanly, and gains steps, colours and `heard` at the next render, on both sides.
  - Similar songs ships in the plan's minimal form, noted as shipped without a mockup the owner picked.
  - The corpus is regenerated twice where the library_assets fixtures change.
- **The harmony corpus area's budget** is raised deliberately for colours.jsonl. Its records are kept to each rule, its near miss and the corpus sheets.

---

## Milestone 4: Colours from the folded loop (branch `feat/colours`)

### Task 14: The colour rules as data

**Files:**
- Create: `src/caracole/viewer/colours.py`
- Test: `tests/test_viewer_colours.py`

**Interfaces:**
- Consumes:
  - `KeyReading` (Task 3);
  - the record's sections (Tasks 6 and 11), each with `numerals`, `repeats`, `key`, `kind`, `filled`;
  - `harmony._token`, `_merged`, `_closed`, `relation`.
- Produces:
  - `@dataclass(frozen=True) Rule(id: str, kind: str, pattern: tuple[str, ...], mode: str, needs: str | None, name: str, heard_as: str, source: str)`. `kind` is one of `loop`, `run`, `chord`, `pair`, `falls`, `ending`, `quality`, `bass`, `count`, `blues`. `mode` is `major`, `minor` or `any`. `needs` is `key`, `bass`, `extension` or None.
  - `COLOURS: tuple[Rule, ...]`
  - `JAZZ = frozenset({"ii-v-chain", "tritone-sub", "backdoor", "circle", "blues"})`
  - `colours_of(sections: Sequence[dict], reading: KeyReading | None, *, auto: bool, ireal: bool, bass: Sequence[Sequence[int | None]] = ()) -> list[list[str]]`: for each section, its colour ids in `COLOURS` order. `"flat-seven/mixolydian"` and `"flat-seven/borrowed"` are the ♭VII colour's sub-labels.
- The rows are the spec's section 3 table: `flat-seven` (chord ♭VII major, major; mixolydian when no section loop holds V, borrowed otherwise), `double-plagal`, `extended-plagal`, `aeolian-shuttle`, `aeolian-cadence`, `dorian-shuttle`, `lydian-shuttle` (I–II, the II not going to V), `lament` (bass 0 ♭7 ♭6 5, needs bass), `andalusian`, `minor-iv`, `borrowed` (♭III ♭VI ♭VII iv ii° v in major), `picardy`, `doo-wop`, `axis`, `hopscotch`, `royal-road`, `circle` (4 roots falling a fifth), `chromatic-mediant`, `neo-riemannian`, `secondary-dominant`, `tritone-sub`, `backdoor`, `ii-v-chain`, `deceptive`, `retrogression`, `colour-chords` (needs extension), `pedal` (needs bass), `blues`.
  - Each row's `source` and `heard_as` are copied from the spec's table. `heard_as` starts "often heard as".
  - Overlaps: the longest run wins, as `harmony._contained` does. A `run` counts only when it repeats or ends the section.
  - Coltrane changes are left out: no rule tells key centres a third apart from chords alone without local keys.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_colour_needs_its_loop_played_twice():
    once = [{"numerals": ["I", "♭VII", "IV", "I"], "repeats": 1, "key": "I IV ♭VII"}]
    twice = [dict(once[0], repeats=2)]
    assert "double-plagal" not in colours_of(once, C, auto=False, ireal=False)[0]
    assert "double-plagal" in colours_of(twice, C, auto=False, ireal=False)[0]

def test_two_sections_with_one_loop_count_together():
    s = {"numerals": ["i", "♭VII", "♭VI", "♭VII"], "repeats": 1, "key": "i ♭VI ♭VII ♭VII"}
    assert "aeolian-shuttle" in colours_of([s, dict(s, filled=True)], Am, auto=False, ireal=False)[1]

def test_flat_seven_says_mixolydian_without_a_V_and_borrowed_with_one():
    assert colours_of([loop("I ♭VII IV I", 2)], C, auto=False, ireal=False)[0][:1] == ["flat-seven/mixolydian"]
    assert "flat-seven/borrowed" in colours_of([loop("I ♭VII V I", 2)], C, auto=False, ireal=False)[0]

def test_an_auto_sheet_has_no_bass_or_extension_colour_and_doubt_keeps_key_colours_back():
    assert "colour-chords" not in colours_of([loop("Imaj7 vi9 IVmaj7 V", 2)], C, auto=True, ireal=False)[0]
    assert colours_of([loop("I ♭VII IV I", 2)], replace(C, margin=0), auto=False, ireal=False)[0] == ["double-plagal"]

def test_jazz_gets_named_schemas_alone():
    assert set(colours_of([loop("ii V I vi", 2)], C, auto=False, ireal=True)[0]) <= JAZZ
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Tokens come from `_merged`; loops are matched in every rotation of `_closed`.
  - Plays are summed over sections that share a `key`.
  - `needs == "key"` rules are skipped while `reading.uncertain`.
  - For `auto`, rows with `needs` of `bass` or `extension` are skipped.
  - For `ireal`, only `JAZZ` applies.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(viewer): colours.py, harmonic colours from each section's folded loop played twice, as rules stated as data"`

### Task 15: Dry run of the colours; CHIPS from its shares

**Files:**
- Modify: `tests/helpers/harmony_survey.py` (`colour_shares(songs) -> dict`, `--write-shares PATH`), `src/caracole/viewer/colours.py` (`SHARES_FILE`, `LOW_PERMILLE = 20`, `HIGH_PERMILLE = 250`, `_chips(shares: dict) -> tuple[str, ...]`, `CHIPS`)
- Create: `src/caracole/viewer/colour_shares.json` (committed as `{"measured": null, "songs": 0, "counts": {}}` until the owner's run)
- Test: `tests/test_viewer_colours.py`, `tests/test_harmony_survey.py`

**Interfaces:**
- `colour_shares` gives `{"measured": "YYYY-MM-DD", "songs": N, "counts": {base id: songs}}`.
- `_chips` gives the base ids with `LOW_PERMILLE ≤ 1000·count // songs ≤ HIGH_PERMILLE`, in `COLOURS` order.
- The gold scorer adds `"colours": {id: {"precision", "recall", "n"}}`, measured against the owner's `colours`/`not_colours`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_chip_ships_between_two_and_twenty_five_percent():
    assert _chips({"songs": 200, "counts": {"axis": 60, "flat-seven": 30, "lament": 3, "blues": 4}}) == ("flat-seven", "blues")
    assert _chips({"songs": 0, "counts": {}}) == ()

def test_the_survey_counts_each_song_once_per_colour():
    assert colour_shares(SONGS)["counts"]["flat-seven"] == 1
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `CHIPS = _chips(json.loads(files("caracole.viewer").joinpath("colour_shares.json").read_text("utf-8")))`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Owner step.** Run `python -m tests.helpers.harmony_survey --reader read --write-shares src/caracole/viewer/colour_shares.json`. Commit the file and the report's colour precision per chip; a chip below the colour target is struck by the owner's word in the commit.
- [ ] **Step 6:** Commit: `git commit -m "feat(viewer): the colours' shares of your songs measured by the dry run, CHIPS those between 2% and 25%"`

### Task 16: The phone follows the colours

**Files:**
- Modify: `tests/test_conformance_viewer_harmony.py` (`"colours": {"COLOURS", "JAZZ", "CHIPS", "shares"}`), `tests/test_conformance_harmony_read.py` (`vectors/harmony/colours.jsonl`: every rule with its near miss, the corpus sheets' records), `tests/test_corpus_coverage.py` (`MODULES += ("viewer/colours.py",)`), `tests/conformance/unported.toml` (the `_chips` group under File Structure)
- Create: `android/viewer/.../viewer/harmony/Colours.kt`, `ColoursTest.kt`

- [ ] **Steps 1–5:** As in Task 10: records, a failing replay, the port (`Colours.of(sections, reading, auto, ireal, bass)`, `CHIPS` read from data), the gates and the e2e. Commit: `feat(android): Colours to the byte, CHIPS read from harmony.json; the corpus regenerated`

---

## Milestone 5: A lean record and "similar to this song" (branch `feat/colour-filter`)

### Steering after Milestone 4 (2026-12-09)

A plan check (Fable 5.2) after Milestone 4, and the session, decided the following.

- **What Milestone 4 measured** on the owner's 130 songs with a record:
  - Six colours ship as chips, each judged right on every hit checked: aeolian-shuttle 61‰, andalusian 30‰, axis 53‰,
    royal-road 23‰, circle 46‰, colour-chords 192‰.
  - Six are struck, with reasons in `colour_shares.json`: flat-seven and borrowed (0‰ precision), neo-riemannian
    (90‰), chromatic-mediant (277‰), deceptive (350‰) and retrogression (750‰ of four hits).
  - Most wrong hits come from a misread key: the tab's stated key wrong (thunder-bringer, diazepam), or the reader
    wrong (suffering, i-cant-help-but-wonder). Mending the key reader for these is a later plan; until then the modal
    chips stay struck.
- **Task 16b, before Milestone 4 merges**, mends the rule flaws the precision check found, test first, each with a hit
  and a near miss:
  1. In a minor mode, V and vii° count as in the key for chromatic-mediant (`M M`) and for P/L/R, and a chord
     written with ° or ø takes no part in P/L/R.
  2. deceptive fires on no V→vi across the cycle's seam of a section played round, nor in a section whose first chord
     is vi.
  3. The ♭VII sub-label's `with_v` needs the V's third written (`_want("V", True)`), and reads only the sections in
     the song's own key (no `in`).
  4. aeolian-cadence and backdoor need the key (`needs="key"`).
  5. borrowed fires only in Ionian, or leaves out chords diatonic in the section's mode.
  6. `bass=None` reads as no bass.
  7. A test that every id in `struck` is a colour id; `score_colours` folds a gold sub-label to its base id.
  8. The two long lines rewrapped.
  - Then the dry run again (`--write-shares`, serve's GETs), every struck entry kept, a test that `CHIPS` is unchanged;
    the corpus regenerated; Gradle's `:viewer:test` run, since Milestone 4's reviewer ran none.
- **Task 17:**
  - `caracole search --colour ID` takes any id in `COLOURS` and refuses an unknown one, listing the ids.
    - For an id outside `CHIPS` it says first, in one line, why: the struck reason from `colour_shares.json`, or "not
      checked on your songs".
    - A base id finds its sub-labels (`flat-seven` finds `flat-seven/borrowed`); a full sub-label matches exactly.
    - A song whose record is uncertain is listed with "key uncertain".
    - docs/usage.md says all of this.
  - `steps` is pinned before the code, in the docstring and in tests, as the phone ports it to the byte:
    - from the section's folded cycle, the chords its `key` is made from;
    - a slash chord's root is the chord's, not the bass;
    - the third is read strictly, `?` for sus and power chords, as `_Want.strict`;
    - a one-chord section gives `"0M"` (its one step, to itself);
    - the smallest rotation compares the space-joined strings by code point, with a test where `10` and `2` would
      sort otherwise as numbers.
  - `tonic` is absent when no chord is rooted on the tonic, or when it equals `numerals`.
  - A filled section carries the steps of the section it plays.
  - `library_progressions` items always carry `steps` (`""` when none), and the existing test_progressions and
    conformance expectations of `{key, plays}` change in the same commit.
- **Task 18:**
  - The chip test is built around a shipped chip: Song A and Song C play the axis loop, the chip is COLOURS' name for
    `axis`, and the hash is `#colour=axis`. `CHIPS` is never monkeypatched: the fixtures and the phone read the
    committed harmony.json.
  - A card whose only colours are struck or unmeasured shows no chip.
  - `#colour=<a struck id>` typed by hand shows an empty list and a line saying why, never an error.
  - A `heard` song gets "heard" in its chip's label.
  - `similar(i)` passes over items whose `steps` is `""` and songs with fewer than 2 grams; with nothing similar, there
    is no Similar songs button.
- **Task 19:**
  - `"colours" to ::isTexts` on MirrorPageData's CARD, and `steps` taken on each progressions item.
  - A Kotlin test that a record Milestone 3's or 4's code wrote (no steps, colours or heard, or odd types in them)
    reads as a new one and gains them at the next `record()`.
  - A mirror test that a card from an older computer (no `colours`) shows no chips. App 1.0.3 already drops a card
    member it doesn't know (`CARD[name] ?: continue`), so a new computer is safe with the old phone.
  - The corpus regenerated twice; the full Gradle gate and the e2e before the merge; no `PAGES_VERSION` bump, the
    commit saying only index.html changes.
- **Milestones 3b and 6 stay deferred**; the bass rules, colours on the Harmony pane and `/api/search` by colour stay
  left out.
- **The bug hunt** renders the owner's real library through the new code (the cached pickle and serve's GETs):
  - no record raises, and every card's chips are within `CHIPS`;
  - index.html's size and `big_library measure` on 2,000 songs show no regression from `steps` and `colours`;
  - Similar songs is checked by hand on ten real songs, and its button hidden if they are poor, never tuned unattended.
- **The release's "What's new":** the plan check advised stopping at a build ready to publish. The session overrides
  it: the owner said, in their own words, "push to fdroid, use your best guess for 'what's new'", which is the word
  AGENTS.md's rule allows.

### Task 17: The lean record

**Files:**
- Modify: `src/caracole/progressions.py` (`sheet_progressions`, `library_progressions`, `songs_with_colour`, `colours_table`), `src/caracole/library_page.py:483` (`"colours": colours_table()`), `src/caracole/commands/search.py` (`--colour ID`), `docs/usage.md`
- Test: `tests/test_progressions.py`, `tests/test_commands_search.py`

**Interfaces:**
- The record's members:
  - on a section: `"colours": [...]` when there are any; `"steps": "2m 8M 7M 7M"`, the cyclic steps `(root[i+1]−root[i]) mod 12` plus the target's third (`M`, `m`, `?`), turned to its smallest rotation by code point; `"tonic": [...]`, the numerals turned to start on the first chord rooted on the tonic, present only when that differs from `numerals`;
  - at the top: `"heard": true` for an auto sheet.
- `library_progressions` items become `{"key", "plays", "steps"}`, and a card gains `"colours": [base ids in CHIPS]`.
- `colours_table() -> dict[str, dict[str, str]]` gives `{id: {"name", "heard_as"}}` for `CHIPS`.
- `songs_with_colour(conn, colour: str) -> list[Playing]`.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_section_keeps_its_steps_and_its_loop_turned_to_the_tonic():
    verse = sheet_progressions(CHO, None)["sections"][0]
    assert verse["steps"] == "2m 8M 7M 7M" and verse["tonic"] == ["I", "V", "vi", "IV"]

def test_a_record_an_older_caracole_left_has_no_colours_and_no_steps(conn, cfg):  # Review Focus 4
    kv_set_json(conn, f"{KV}1", {"key": "C major", "sections": [{"key": "I V", "numerals": ["I", "V"], "colours": 7, "steps": None}]})
    assert library_progressions(conn)[1] == [{"key": "I V", "plays": "I–V", "steps": ""}]
    assert songs_with_colour(conn, "axis") == []
```

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Records are read as data: members of the wrong type are none.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -am "feat(library): the lean record, colours per loop, the key-free steps and the loop turned to its tonic; caracole search --colour"`

### Task 18: The library page: `#colour=`, colour chips, `#like=`

**Files:**
- Modify: `src/caracole/library_assets/library.js` (`state.colour`, `#colour=`, `state.like`, `#like=<identity>`, `similar(i)`), `card.js` (`colourChips(items)` beside `progressions`, the title "often heard as …", "heard" in the label for a `heard` song; the Similar songs button), `rows.css`, `src/caracole/library_assets/AGENTS.md`, `docs/usage.md`
- Test: `tests/test_library_card.py`, `tests/test_library_page.py` (`@in_chromium`)

**Interfaces:**
- `similar(i)`:
  - For the cyclic 2- and 3-grams of each card's `progressions[].steps`, `idf(g) = Math.log(N / df(g))`.
  - `score(i, j) = Σ idf` over the grams i and j share.
  - It gives the top 12 songs with a score above 0, ties by title.
  - It computes in the page only, never stored.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_colour_chip_filters_to_the_songs_that_play_it(conn, cfg, tmp_path):
    colour_library(conn, cfg)
    seen = attribute_of(run(conn, cfg, tmp_path, COLOURS_JS), "data-colours")
    assert seen["chips"] == ["Mixolydian ♭VII"] and seen["hash"] == "#colour=flat-seven"
    assert seen["shown"] == ["Song A", "Song C"]

def test_similar_songs_rank_by_shared_rare_steps(conn, cfg, tmp_path):
    seen = attribute_of(run(conn, cfg, tmp_path, LIKE_JS), "data-like")
    assert seen["shown"][:2] == ["Song C", "Song B"] and "Song D" not in seen["shown"]
```

- [ ] **Step 2:** Run `nix develop -c pytest -q tests/test_library_card.py tests/test_library_page.py -k "colour or similar"`. Expected: FAIL.
- [ ] **Step 3: Implement.** Elements are made with `createElement`/`textContent` only.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `git commit -am "feat(library): colour chips that find your songs with that colour, and similar songs worked out in the page"`

### Task 19: The phone follows the record and the page

**Files:**
- Modify: `progressions/Progressions.kt` (`record`, `library`, `songsWithColour`), `server/page/MirrorPageData.kt` (`"colours" to ::isTexts` on a card; the page's `colours`), `PhonePageData.kt`, `tests/test_conformance_viewer_version.py` (`progressions.jsonl`), `tests/test_conformance_library_page.py`, `tests/test_conformance_cards.py`, `android/AGENTS.md`

- [ ] **Steps 1–5:** As in Task 10. Commit: `feat(android): the lean record and the cards' colours on the phone; the corpus regenerated`

### Steering after Milestone 5 (2026-12-09)

A plan check (Fable 5.2) after Milestone 5, and the session, decided the following.

- **Task 16b** mended the rules; the dry run again moved three struck colours into the chip band (chromatic-mediant
  23‰, deceptive 61‰, neo-riemannian 30‰). They stay struck: unstriking them needs a new precision check, by the owner
  or a later session, never unattended. CHIPS is unchanged.
- **Task 19b, before Milestone 5 merges**, folded into the bug hunt as its first step, test first, the phone following:
  1. `library_progressions` (and `Progressions.library`) fills in an item's `steps` when a later section plays as its
     whole loop a key first met inside a longer section.
  2. `similar()` takes grams only from steps of at least two tokens: a one-chord section makes no song similar.
  3. The `#like=` song and its similar set are worked out once per `state.like`, and the page's grams, weights and
     likeness are dropped when a job's card data or a removal changes the songs.
  4. A Colours box holding only the Similar songs button has the label "Similar".
  5. An unstruck colour outside CHIPS that the dry run counted says it is too rare (or too common) on your songs, with
     its count; "not checked on your songs" is for a colour never counted.
  6. The struck reasons of chromatic-mediant, deceptive and neo-riemannian add that the rule was mended on 2026-12-09
     and waits for a new check by hand.
  7. flat-seven's sub-label ids are one tuple in colours.py, which `colours_of` and `caracole search --colour` both
     read; a sub-label's heading names it ("♭VII, borrowed", "♭VII, Mixolydian").
  8. The corpus generators pass an auto item's `auto`, and test_conformance_cards.py's fields include `colours`.
  - Left as they are: the deceptive first-chord guard, `_MINOR_OWN`'s token match, and Cards.kt's fallback (the
    ledger and android/AGENTS.md say it falls back whenever the phone's record holds no chip).
- **The bug hunt** adds to the steering after Milestone 4:
  - every record of the owner's cached library made on both sides alike, every card's chips within CHIPS, no steps of
    an odd shape;
  - app 1.0.3's MirrorPageData reading the new computer's page data (its top-level `colours` and `noChip`, items'
    `steps`, cards' `colours`) drops what it doesn't know and refuses nothing;
  - `big_library measure` on 2,000 songs with `#like=` open, against main;
  - Similar songs judged by hand on ten real songs after fixes 1 and 2, its button hidden if they are poor;
  - five real sheets' Harmony panes compared with main's.
- **The merge**: feat/colours fast-forwarded to Task 16b's head and merged first, then feat/colour-filter; the merge
  says only index.html's cards and tables change, so `PAGES_VERSION` stays.
- **The release's "What's new"** names only what shipped: colour chips on a card, finding your songs by a colour,
  keys read better. Not Similar songs, hidden by the bug hunt (judged poor on the owner's songs). Nothing of auto
  sheets' sections or the catalogue's names.


### The bug hunt's blues pass (2026-12-09)

- **What was found:** the blues pass counted every chord rooted on t, t+5 and t+7, whatever its third. A turnaround,
  C A7 Dm7 G7 looped, read as a blues in D (its Dm7 the I, its G7 and A7 the IV and V); G E7 Am7 D7 as one in A; an
  AABA chart whose bridge is E7 A7 D7 G7 as "D major", its A sections "in C major"; a minor blues (Am7 … A7 … Dm7 …
  E7) as A major. This plan brought it; it was never released.
- **What was kept:** only chords there with a major third or none (a power chord) count toward the three quarters,
  as colours.py's blues rule reads them, and a blues tonic has no minor chord on it. A minor blues is so no blues: it
  reads in its minor, its mode by its tonic's chords as any reading's (A Aeolian). Its I is minor, which the pass's
  Ionian could never hold.
- **Left as it reads:** Dm7 G7 Cmaj7 A7 looped, begun on its ii7, reads D Dorian, no blues: the start of a loop
  played whole counts its whole weight, as the Dorian vamp "Dm7 G" pinned in `SHAPES` needs.
- **A 12-bar in power chords alone** (A5 D5 E5) reads in A Ionian but is no blues: the pass asks for two dominant
  sevenths. With a seventh turnaround (E7 D7) it is one.
- **Measured** on the cached library (minor/songs.pickle; 57 stated, 2 pairs), as tonic / major-minor / key, before
  (30b8cf8b0) and after:
  - theory 807/859/807, unchanged;
  - keys 789/842/789, unchanged;
  - read 701/807/701, unchanged;
  - pairs unchanged.
- **The one song whose key changed:** french-bossa-nova's auto sheet (Em Am B, B7). It read E major as a blues; it
  now reads E Aeolian, which is right.
- **The colours dry run** gave shares byte for byte the same. CHIPS and the six struck colours are unchanged.
- **Picardy:** an `ending` rule takes no last chord written as a secondary chord (V7/iv), as I7 going round to iv.

---

## Milestone 6: The catalogue grows (branch `feat/catalogue-colours`; could be its own small plan)

### Task 20: Every entry keeps its source and an "often heard as" line

**Files:**
- Modify:
  - `src/caracole/viewer/harmony.py:183` (`CATALOGUE` rows become `(name, numerals, source, heard_as)`);
  - the new rows: `the hopscotch progression` (IV V vi I, loop), `the Lydian shuttle` (I II, loop), `the Dorian shuttle` (i IV, loop), `the minor blues` (i iv i v iv i);
  - `FORMS = (("AABA", source, heard_as), ("ABAC", …), ("12-bar", …))`;
  - `LIFTS = (("the truck driver's gear change", (1, 2), 'Wikipedia, "Truck driver\'s gear change"', heard_as),)`;
  - `src/caracole/library_assets/card.js` (a progression chip's title adds `heard_as`), `src/caracole/library_page.py` (the catalogue's `heard_as`), `docs/usage.md`.
- Modify: `HarmonyData.kt` (reads the fourth member), `tests/test_conformance_viewer_harmony.py` (`CATALOGUE`, `FORMS`, `LIFTS`)
- Test: `tests/test_viewer_harmony.py`, `tests/test_progressions.py`

- [ ] **Step 1:** Write the failing tests:
  - `test_every_catalogue_row_has_a_source_and_a_line_of_how_it_is_heard` (`all(src and heard.startswith("often heard as") for _, _, src, heard in CATALOGUE)`);
  - `test_the_new_loops_are_named_in_any_turn` (`name_of("II I") == "the Lydian shuttle"`);
  - `test_a_lifted_song_and_a_form_are_findable` (`read_progression("gear change").name == "the truck driver's gear change"`).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `read_progression` reads `FORMS` and `LIFTS` names; `songs_with` matches a record's `form` and `lift`.
- [ ] **Step 4:** Run the suite, regenerate the corpus, and run the gradle gate and the e2e. Expected: PASS.
- [ ] **Step 5:** Commit twice:
  - `feat(viewer): the catalogue with how each is often heard, the hopscotch, the Lydian and Dorian shuttles, the minor blues, song forms and lifts`
  - `feat(android): the catalogue's fourth member read; the corpus regenerated`

---

## Left out (stated, not tasks)

- Colours in a sheet's own Harmony pane. That would bump `PAGES_VERSION` again; a later plan.
- Alignment reranking and chord embeddings for "similar" (spec section 4, point 11).
- `/api/search` by colour (`Found.kt`). The CLI and the page have it.
- Local ii–V key areas for iReal sheets: the plan takes the spec's other option, named schemas only.

### Calls for the owner to check

1. The survey reads caracole serve, not the library on disk. It uses `/api/offline`, the listed `info.json` and `.cho` files, and `/api/peer/unit` for what was heard. It lives in `tests/helpers/` and is run with `python -m`; it is not a `caracole` command.
2. The gold file goes in `$XDG_CONFIG_HOME/caracole/harmony-gold.toml`, outside the public repository. Songs whose sheet states its key (`key_source` "tab") are a gold set for tonic and major/minor. Only 2 songs keep both a human and an auto sheet today.
3. The targets are a tonic right in 90% of songs, tonic and mode in 80%, major/minor in 90%, and colour precision 80% per chip. They are mine; confirm or change them in Task 2.
4. The key-reader formula and its weights (Task 3). They were checked by hand on the twelve pinned cases. "C F" vamps read as F with the key marked uncertain.
5. The library's key filter and `info.json` stay major/minor. The mode lives in the progressions record and on the sheet page. A blues reads as major with a `blues` flag; families are unchanged.
6. The key reader is a silent fix with no `PAGES_VERSION` bump. Only Milestone 3b bumps it, to 9. Reviewer's note: a sheet's Harmony pane shows the key and the numerals, and both change for blues and modal songs (a blues in C stops saying F). By AGENTS.md's rule ("a change that alters how a sheet's page looks or works for its reader") that may need its own bump in Milestone 2. The owner decides.
7. A chordless "Verse 2" takes Verse 1's chords and counts toward "played twice".
8. Without lyrics, auto sheets are labelled `[A]`/`[B]` and never Verse/Chorus.
9. The ♭VII colour is stored as `flat-seven/mixolydian` or `flat-seven/borrowed`, one chip.
10. Coltrane changes are left out of the colours.
11. Milestones 3b and 6 are recommended as their own later plans.
12. Until the owner commits `colour_shares.json`, no colour chip ships.
13. Similar songs use the key-free steps rather than the numerals, so they still work when a key is wrong.

## Critical files
- /home/dani/Projects/caracole/src/caracole/viewer/harmony.py
- /home/dani/Projects/caracole/src/caracole/progressions.py
- /home/dani/Projects/caracole/src/caracole/viewer/theory.py
- /home/dani/Projects/caracole/src/caracole/autochords/merge.py
- /home/dani/Projects/caracole/tests/test_conformance_viewer_harmony.py
