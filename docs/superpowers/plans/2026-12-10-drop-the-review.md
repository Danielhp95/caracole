# Drop the Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Execution (decided):** a fresh subagent per task, on Opus 5.5 at medium effort, then a reviewer of that task, then the
next. No execution-method question.

**Goal:** A third answer to a song's review, "Drop the review": `[no_review]` in overrides.toml, after which the
matcher never puts the song in review again, on the computer and on the phone, from `caracole review`, the served
picker, the card of a review with no candidates and the review page.

**Architecture:** `[no_review] songs = [...]`, read and written exactly as `[ignore]` is, carried with the song's
entries at a sync. `match_all` turns any result that would be a review of such a song into a bare not found, after it
has decided whether the stored match stays, so a stored review on a partial index is dropped too. The answer is
`caracole review --song … --drop` (and the key `d`), which serve's `POST /review` queues for `pick=drop`. The Kotlin side
follows in each task: the overrides rows, `Matcher.matchAll`, `ReviewRunner`, `ReviewRoutes`, `Commands.reviewSteps`.

**Tech Stack:** Python 3.14 (tomlkit, typer), plain JavaScript in `library_assets/`, Kotlin in `:core` and `:server`,
the conformance corpus.

**Spec:** `docs/superpowers/specs/2026-12-10-drop-the-review-design.md`

All paths are relative to the worktree, `/home/dani/Projects/caracole/.claude/worktrees/drop-review`. Every command
runs from there; nothing touches `/home/dani/Projects/caracole` or another worktree.

## Global Constraints

- Test first; never a live request in a test; Python tests through `nix develop -c pytest …`; a browser test is
  `slow`.
- Targeted tests per task (the files each task names, the conformance generators it regenerates, the Gradle tasks of
  the modules it touches). The whole set of gates runs once, in Task 5.
- Heavy jobs (any Gradle run, the corpus regeneration, the gates, a pytest run of more than three files or with
  workers) go through `flock -w 3000 /run/user/1000/caracole-heavy.lock nice -n 19 <command>`. Written below as
  `HEAVY <command>`. No task runs `android/scripts/stop-all.sh` or `gradle --stop`; no emulator.
- The corpus regeneration, written below as `REGEN`, is
  `HEAVY env CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_*.py tests/test_corpus_helpers.py tests/test_scenario_helper.py`.
  The Kotlin check, `GRADLE`, is `HEAVY nix develop ./android -c gradle -p android :core:test :server:test`.
- overrides.toml is written only through an `add_*`/`put_*` function of overrides.py (tomlkit, comments and layout
  kept, `library.write_atomic`), read only as a regular file.
- The phone agrees to the byte: a change to overrides, match, review, library_assets or the queue's steps regenerates
  the corpus in the same commit, and its Kotlin follows in the same task with `GRADLE` passing. No JDK/ICU text API in
  `:core` or `:server`. Every line of match.py's new branch is run by a corpus record
  (`tests/test_corpus_coverage.py`).
- Pages build elements with `createElement`/`textContent`, never `innerHTML`; a policy changes only by hashes.
- `PAGES_VERSION` stays. No `SCHEMA_VERSION` or `KEY_VERSION` change (`phone_overrides` has no check on `tbl`).
- The spec's words exactly: **"Drop the review"**, **"No match. Stop asking."**, `[no_review]`, key `d`, `--drop`.
- docs/usage.md and each touched folder's AGENTS.md change in the same commit as the behaviour. Conventional commits
  scoped by area; no AI attribution anywhere.

## The plan's calls (where the spec left a choice)

1. **The table's shape** is `[ignore]`'s: `[no_review]` holds one key, `songs`, a list of "Artist - Title" (a single
   string read too); any other key is an error. In `song_entries` it is `"no_review": true`, as `ignore` is. Both lists
   go through one constant, `overrides.SONG_LISTS = ("ignore", "no_review")` (Kotlin `OverridesStore.SONG_LISTS`).
2. **Where the drop is applied:** in `match_all`, after `_keeps_stored`, never in `match_song`: a stored review that
   a partial index keeps is dropped too, and the stored candidates, the review flag, the to-do page and every count
   then read the same not found. The result is `MatchResult("not_found", None, None, None, None)`, no candidates.
3. **An ignore wins** over `[no_review]` (the ladder's `ignored` comes first and is no review).
4. **`POST /review` with `pick=drop`** does not check `shown` (the drop settles the review whatever its candidates are
   now); it needs the song in review (`song.review`) and not ignored, else the existing 409 "needs no review now".
   It queues `review_steps(display, drop=True)`, titled `Drop the review of {display}`, `fetching=False`; `fetch` is
   ignored.
5. **The CLI's words:** the line `{display}: under [no_review], its review dropped`; the counts line
   `accepted A, pinned P, ignored I, rejected R, dropped D, skipped S`; `_now`'s not-found line follows as for None
   of these. The interactive prompt offers `(d)rop the review` after `(n)one of these`, with or without candidates.
   The run's summary needs no new count: a dropped song is a song not found.
6. **Usage errors:** `--drop` with `--pick` or `--none` exits 2, `--drop answers alone: not with --pick or --none`;
   without `--song` the existing message becomes `--pick, --none and --drop answer for one song: name it with --song`.
7. **GET /review** of a review with no candidates keeps its refusal as it is; the card's button is that case's
   answer (spec call 3).
8. **A removal** leaves overrides.toml as it does today (no entry of any table is taken out by `caracole remove`);
   the Python re-keying needs nothing (keys come from the written name at each load); the phone's
   `Rekey.rekeyOverrides` re-keys `no_review` rows as `ignore` ones.

## Older sides at a sync (no compat shim)

- A song unit carries `"no_review": true` in its `overrides`. An app on 1.0.4 taking it refuses it in
  `OverridesStore.putSongEntries` ("'A - T': unknown table(s) no_review"): that one unit is left, rolled back whole,
  the rest of the sync taken; it is offered and left again at every sync until the phone is updated. An older
  computer taking such a unit from a new phone leaves it the same way (`put_song_entries`' OverridesError). An older
  caracole reading an overrides.toml that holds `[no_review]` (the same library under two caracoles) can't read the
  file at all: "unknown table(s): no_review", the nightly run's to-do page leading with it, exit 2.
- Nothing softer without a shim: leaving the table out of units would keep the drop off the phone, against the spec.
  The owner accepted this; the release's What's new says it (Task 5).

## Review Focus

1. **A drop on a partial index**: `_keeps_stored` keeps the stored review; the song must still leave review, its
   candidates emptied. (Task 2)
2. **The undo**: the line deleted by hand, the next match reviews the song again. (Task 2)
3. **A hand-written entry**: `[no_review] songs = "A - T"` (a string), or the song written another way; it reads, and
   `add_no_review` neither duplicates it nor fails. (Task 1)
4. **A drop posted after the page went stale**: the song was matched since (accepted now) or its request is running:
   refused, nothing queued. (Task 4)
5. **A review with no candidates**: `--drop` works where `--none` refuses, and the card's button posts it. (Tasks 3, 4)

---

### Task 1: `[no_review]` in overrides.toml, on both sides

**Files:**
- Modify: `src/caracole/overrides.py` (module docstring's table list, `_TABLES`, `Overrides`, `_parse`, new
  `_read_no_review`, `_only_key`'s docstring, new `add_no_review`, `SONG_LISTS`, `song_entries`, `put_song_entries`)
- Modify: `src/caracole/peer_sync.py` (docstring line naming `[ignore]` among a unit's entries: name `[no_review]` too)
- Modify: `android/core/src/main/kotlin/io/github/danielhp95/caracole/core/library/Overrides.kt` (`noReview`,
  `TABLES`, `hasTable`, `checkSong`'s tables, `parse`), `OverridesStore.kt` (`SONG_LISTS` in place of `IGNORE`,
  `songEntries`, `putSongEntries`, `SONG_TABLES_IN`), `OverrideWriters.kt` (`addNoReview`),
  `internal/Rekey.kt` (`no_review` rows re-keyed as `ignore`'s)
- Modify: `tests/test_conformance_overrides.py` (`written_names`, `rows_of`, `toml_of`, `fields`, `_reads_back`, the
  read fixtures, write records, `test_every_writer_and_reader_is_in_the_vectors`),
  `android/core/src/testFixtures/.../replays/OverridesReplay.kt` (`no_review` field, `add_no_review` dispatch)
- Test: `tests/test_overrides.py`, `tests/test_overrides_put.py`
- Docs: `docs/usage.md` (overrides.toml's table list near "[ignore]       # songs caracole leaves alone", the
  "[ignore] takes only songs" paragraph, the table of which command writes which), `src/caracole/AGENTS.md`
  (peer_sync's units line), `android/AGENTS.md` (the overrides rows)

**Interfaces:**
- Produces: `Overrides.no_review: frozenset[str]` (song keys); `add_no_review(path: Path, display: str) -> None`;
  `SONG_LISTS: tuple[str, ...] = ("ignore", "no_review")`; `song_entries(...)["no_review"] is True` for such a song.
  Kotlin: `Overrides.noReview: Set<String>`, `OverrideWriters.addNoReview(db: Db, display: String)`,
  `OverridesStore.SONG_LISTS: List<String>`; a row `("no_review", key, display, "true")`.

- [ ] **Step 1: Write the failing tests** in `tests/test_overrides.py` and `tests/test_overrides_put.py`

```python
def test_no_review_is_read_as_ignore_is_and_add_no_review_keeps_your_comments(tmp_path):
    path = tmp_path / "overrides.toml"
    path.write_text('# mine\n[no_review]\nsongs = "Soda - Persiana Americana"  # by hand\n', encoding="utf-8")
    assert load_overrides(path).no_review == frozenset({"soda/persiana-americana"})
    add_no_review(path, "SODA - Persiana americana")  # the same song, written another way
    add_no_review(path, "Radiohead - Creep")
    text = path.read_text(encoding="utf-8")
    assert "# mine" in text and "# by hand" in text and text.count("Persiana") == 1
    assert load_overrides(path).no_review == frozenset({"soda/persiana-americana", "radiohead/creep"})

def test_a_key_other_than_songs_in_no_review_is_an_error(tmp_path):
    path = tmp_path / "overrides.toml"
    path.write_text('[no_review]\nsong = ["A - B"]\n', encoding="utf-8")
    with pytest.raises(OverridesError, match=r"\[no_review\]"):
        load_overrides(path)

# tests/test_overrides_put.py
def test_a_songs_dropped_review_crosses_with_its_entries_and_comes_out_with_them(tmp_path):
    here, there = tmp_path / "a.toml", tmp_path / "b.toml"
    add_no_review(here, "Radiohead - Creep")
    entries = song_entries(load_overrides(here), "radiohead/creep")
    assert entries == {"no_review": True}
    put_song_entries(there, "Radiohead - Creep", entries)
    assert load_overrides(there).no_review == frozenset({"radiohead/creep"})
    put_song_entries(there, "Radiohead - Creep", {})
    assert load_overrides(there).no_review == frozenset()
```

- [ ] **Step 2: Run them, expect FAIL** (`ImportError: add_no_review`)

Run: `nix develop -c pytest -q -n 0 tests/test_overrides.py tests/test_overrides_put.py`

- [ ] **Step 3: Implement** `_read_no_review(data) -> frozenset[str]` (as `_read_ignore`, `_only_key(t, "no_review",
  "songs", '["Artist - Title", ...]')`), `add_no_review(path, display) -> None` (as `add_ignore`), and `SONG_LISTS`
  driving `song_entries`' and `put_song_entries`' list branches (the unknown-table check, the append/remove, the
  read-back filter `k not in SONG_LISTS or v`). Then the Kotlin side to the same shape: `OverridesStore.SONG_LISTS`
  replaces `IGNORE` in `songEntries`/`putSongEntries`/`SONG_TABLES_IN`; `Overrides.parse` reads
  `noReview = of("no_review").mapTo(LinkedHashSet()) { it.key }`; `checkSong` uses `SONG_TABLES + SONG_LISTS`;
  `Rekey` matches `in OverridesStore.SONG_TABLES, in OverridesStore.SONG_LISTS`.

- [ ] **Step 4: Extend the overrides corpus**: `test_conformance_overrides.py` treats `no_review` wherever it treats
  `ignore` as a song list (the five helpers named above), adds `no_review` to a read fixture (one as a string, one as a
  list), adds write records `("add_no_review", "a new song", {"display": "Blur - Song 2"})` and
  `("add_no_review", "a song dropped already, written another way", {"display": "Nobody - Nothing"})`, and names
  `add_no_review` in `test_every_writer_and_reader_is_in_the_vectors`. OverridesReplay reads `no_review` and dispatches
  `add_no_review` to `OverrideWriters.addNoReview`.

- [ ] **Step 5: Run** the two test files (PASS), then `REGEN`, then
  `nix develop -c pytest -q -n 0 tests/test_conformance_overrides.py tests/test_peer_sync.py` (PASS: the vectors are
  what overrides.py does, and a sync's song unit still reads back), then `GRADLE` (PASS).

- [ ] **Step 6: Docs**: usage.md's table list gains `[no_review]   # songs whose review you dropped: never in review
  again`, a paragraph beside `[ignore]`'s ("`[no_review]` takes only `songs = [...]`, as `[ignore]` does. caracole
  review's Drop the review writes it. Delete a song's line to undo it: the next match reviews the song again if it
  would."), and `[no_review]` in the "written by `caracole review`" row; the AGENTS.md lines named above.

- [ ] **Step 7: Commit**

```bash
git add src/caracole/overrides.py src/caracole/peer_sync.py tests/test_overrides.py tests/test_overrides_put.py \
  tests/test_conformance_overrides.py tests/conformance android/core docs/usage.md src/caracole/AGENTS.md android/AGENTS.md
git commit -m "feat(overrides): [no_review], the songs whose review you dropped, read and written as [ignore], on both sides"
```

### Task 2: The matcher drops the review

**Files:**
- Modify: `src/caracole/match.py` (module docstring: a paragraph after `[reject]`'s; `match_all`; new `_without_review`)
- Modify: `android/core/src/main/kotlin/io/github/danielhp95/caracole/core/match/Matcher.kt` (`matchAll`, its doc)
- Modify: `tests/test_conformance_match.py` (`OVERRIDE_FIELDS` and `overrides_json` gain `no_review`; the seeded world
  holds a song in `[no_review]` whose ladder reviews it, and one whose stored review a partial-index stage keeps),
  `android/core/src/testFixtures/.../replays/MatchReplay.kt` (reads `no_review`)
- Test: `tests/test_match.py`
- Docs: `docs/usage.md` (the matcher's rules near "UG songs you rejected for a song under `[reject]` are never offered
  again"), `android/AGENTS.md` (the matcher's port, one line)

**Interfaces:**
- Consumes: `Overrides.no_review` (Task 1), Kotlin `Overrides.noReview`.
- Produces: `_without_review(song: Song, new: MatchResult, overrides: Overrides) -> MatchResult`: `new` unless the
  song's key is in `overrides.no_review` and `new.decision == "review"`, then `MatchResult("not_found", None, None,
  None, None)`. `match_all` calls it after the keep decision and saves the result (the song leaves `kept`). Kotlin
  `Matcher.matchAll` the same, a private `withoutReview`.

- [ ] **Step 1: Write the failing tests** in `tests/test_match.py` (helpers `index`, `POLICY`, `add_song` as the file has)

```python
def test_a_dropped_review_is_not_found_with_no_candidates_and_never_in_review(conn):
    from caracole.ug.fetch import needs_artist_page

    index(conn, (1, "ana-gabriel", "rayando-el-sol", "chords"), (2, "pablo-alboran", "rayando-el-sol", "chords"))
    s = add_song(conn, "Maná", "Rayando el Sol")
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True
    [change] = match_all(conn, Overrides(no_review=frozenset({s.key})), POLICY)
    song = get_song(conn, s.id)
    assert (song.match_decision, song.review, song.status, song.match_candidates) == ("not_found", False, "wanted", [])
    assert change.new.decision == "not_found" and needs_artist_page(song)
    index(conn, (3, "jesse-joy", "rayando-el-sol", "chords"))  # a new cover later: still no review
    match_all(conn, Overrides(no_review=frozenset({s.key})), POLICY)
    assert get_song(conn, s.id).review is False

def test_a_dropped_review_still_takes_an_exact_match_a_match_a_pin_and_yields_to_ignore(conn):
    index(conn, (1, "radiohead", "creep", "chords"))
    s = add_song(conn, "Radiohead", "Creep")
    drop = frozenset({s.key})
    match_all(conn, Overrides(no_review=drop), POLICY)
    assert get_song(conn, s.id).match_decision == "accept"           # call 1
    match_all(conn, Overrides(no_review=drop, match={s.key: ("radiohead", "creep")}), POLICY)
    assert get_song(conn, s.id).match_step == "override"              # call 2
    match_all(conn, Overrides(no_review=drop, ignore=drop), POLICY)
    assert get_song(conn, s.id).status == "ignored"

def test_a_stored_review_a_partial_index_keeps_is_dropped_and_the_line_taken_out_reviews_it_again(conn):
    # build the review on a complete index, then mark the index partial (as test_review_on_a_partial_index does)
    ...
    match_all(conn, Overrides(no_review=frozenset({s.key})), POLICY)
    assert (get_song(conn, s.id).match_decision, get_song(conn, s.id).review) == ("not_found", False)
    # complete again, the line deleted: reviewed again
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True
```

The third test builds its partial index the way `test_commands_library.py::test_review_on_a_partial_index_saves_no_song_as_not_found`
does; the `...` is that setup, nothing else.

- [ ] **Step 2: Run, expect FAIL** (the song is still `review`, its candidates kept)

Run: `nix develop -c pytest -q -n 0 tests/test_match.py -k "dropped or partial_index_keeps"`

- [ ] **Step 3: Implement** `_without_review` and its call in `match_all`; docstring: "A song in `[no_review]`
  (Drop the review) is never a review: what would be one is not found, with no candidates." Kotlin `Matcher.matchAll`
  the same.

- [ ] **Step 4: Run** `tests/test_match.py` (PASS), `REGEN`, then
  `nix develop -c pytest -q -n 0 tests/test_conformance_match.py tests/test_corpus_coverage.py` (PASS: the new branch
  is run by a record), then `GRADLE` (PASS).

- [ ] **Step 5: Commit** `feat(match): a song whose review you dropped is never in review again, its stored review on a partial index too`

### Task 3: The answer: `caracole review`'s `d` and `--drop`, on both sides

**Files:**
- Modify: `src/caracole/review.py` (docstring's answers; new `drop`; `ReviewStats.dropped`, `changed`;
  `review_songs`' prompt and `d`)
- Modify: `src/caracole/commands/library.py` (module docstring; `_counts`; `_answer(cfg, display, pick, seen, *,
  drop: bool = False)`; `review_cmd`'s `--drop` and its usage errors)
- Modify: `src/caracole/web/jobs.py` (`review_steps(display, *, pick=None, seen=(), drop=False)`)
- Modify: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/lookups/ReviewRunner.kt` (`Asked`
  gains `drop`; `answer`; `Review.drop`; the counts line), `server/jobs/Commands.kt` (`reviewSteps(..., drop: Boolean
  = false)`)
- Modify: `tests/test_conformance_review.py` (the fixture's `SONGS` and `OVERRIDES` unchanged; new `caracole review`
  cases: `--drop` of a review with candidates, of one with none, `--drop --pick=1` refused, `--drop` of a song that
  needs none), `tests/test_conformance_queue.py` (a `review_steps(..., drop=True)` record),
  the replays `ReviewReplay.kt` and the queue's replay where they dispatch arguments
- Test: `tests/test_review.py`, `tests/test_commands_library.py`
- Docs: `docs/usage.md` (the answers table gains `| d | Drops the review: no match, and caracole stops asking. The
  song goes under [no_review] and is looked for as any song not found, on its artist's UG page too. Offered with or
  without candidates. |`, the prompt line, a `--drop` example and bullet), `src/caracole/commands/AGENTS.md` if it
  lists review's options, `android/AGENTS.md` (`ReviewRunner`'s answers)

**Interfaces:**
- Consumes: `add_no_review` (Task 1); `match_all`'s drop (Task 2).
- Produces: `review.drop(conn: sqlite3.Connection, cfg: Config, song: Song) -> None` (`add_no_review`, then
  `update_song(conn, song.id, review=False)`); `ReviewStats.dropped: int`; `review_steps(display, drop=True) ==
  [("Noting your answer in overrides.toml", ("review", f"--song={display}", "--drop"))]`. Kotlin `Review.drop(db, song)`,
  `Commands.reviewSteps(display, drop = true)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_review.py
def test_drop_the_review_writes_no_review_and_nothing_else_with_or_without_candidates(conn, cfg):
    s = review_song(conn)
    bare = add_song(conn, "Radiohead", "Creep")
    update_song(conn, bare.id, review=True, match_decision="review", match_candidates=[])
    script = Script("d", "d")
    stats = review_songs(conn, cfg, script.io(), rematch=lambda: None)
    o = load_overrides(cfg.overrides_file)
    assert o.no_review == frozenset({s.key, bare.key}) and not (o.reject or o.ignore or o.match)
    assert stats.dropped == 2 and stats.changed
    assert get_song(conn, s.id).review is False and get_song(conn, s.id).status == "wanted"
    assert set(script.prompts) == {"Pick 1-2, (n)one of these, (d)rop the review, (p)in a URL, (i)gnore, (s)kip, (q)uit: ",
                                   "Pick (d)rop the review, (p)in a URL, (i)gnore, (s)kip, (q)uit: "}

# tests/test_commands_library.py (in_review, SONG, overrides_text, free as the file has)
def test_review_song_drop_writes_no_review_and_the_song_is_not_found(tmp_path):
    conn, sid = in_review(tmp_path)
    result = run(tmp_path, "review", "--song", SONG, "--drop")
    assert result.exit_code == 0, result.output
    assert f'[no_review]\nsongs = ["{SONG}"]' in overrides_text(tmp_path)
    assert f"{SONG}: under [no_review], its review dropped" in result.output
    assert "accepted 0, pinned 0, ignored 0, rejected 0, dropped 1, skipped 0" in result.output
    song = get_song(conn, sid)
    assert (song.match_decision, song.review, song.status) == ("not_found", False, "wanted")
    assert "caracole goes on looking for it" in result.output and free(tmp_path)

@pytest.mark.parametrize("args,message", [
    (["--drop", "--pick", "1"], "--drop answers alone: not with --pick or --none"),
    (["--drop", "--none"], "--drop answers alone: not with --pick or --none"),
])
def test_review_drop_with_another_answer_is_refused(tmp_path, args, message):
    in_review(tmp_path)
    result = run(tmp_path, "review", "--song", SONG, *args)
    assert result.exit_code == 2 and message in result.output

def test_review_drop_without_a_song_is_refused(tmp_path):
    result = run(tmp_path, "review", "--drop")
    assert result.exit_code == 2
    assert "--pick, --none and --drop answer for one song: name it with --song" in result.output
```

Also update the existing assertions on the counts line (`"accepted 1, pinned 0, ignored 0, rejected 0, skipped 0"` →
`"…, rejected 0, dropped 0, skipped 0"`) and on the prompt in `tests/test_review.py` and `tests/test_commands_library.py`.

- [ ] **Step 2: Run, expect FAIL**

Run: `nix develop -c pytest -q -n 0 tests/test_review.py tests/test_commands_library.py`

- [ ] **Step 3: Implement** `review.drop`, the `d` branch (offered whatever the candidates), `ReviewStats.dropped`,
  `_counts`, `--drop` (`typer.Option(False, "--drop", help="With --song: no candidate is the song, and caracole
  stops asking. Writes it under \\[no_review].")`), `_answer`'s drop branch (same lock, same "doesn't need review"
  refusal, `changed = {song.id}`), `review_steps(drop=True)`; the Kotlin `Asked`/`answer`/`Review.drop`/counts line
  and `Commands.reviewSteps` to the same words.

- [ ] **Step 4: Run** the two files (PASS), `REGEN`, then
  `nix develop -c pytest -q -n 0 tests/test_conformance_review.py tests/test_conformance_queue.py` (PASS), then
  `GRADLE` (PASS).

- [ ] **Step 5: Docs** as listed, then **Commit** `feat(review): Drop the review, d and --drop, writes [no_review] and settles the review, on the phone too`

### Task 4: The served pages: the picker's row, the review page's, the card of a review with no candidates

**Files:**
- Modify: `src/caracole/web/review_routes.py` (module docstring; `review`: `pick == "drop"` per call 4, before the
  `offered is None` refusal; `DROP = "drop"`)
- Modify: `src/caracole/web/pages.py` (`picker_form`: a row after None of these, not for search hits; its hint)
- Modify: `src/caracole/library_assets/library.js` (new `dropRow()` beside `noneRow()`, appended in `makePicker`
  after it; `canPick`'s job check shared as `reviewFree(s)`; `unpicked(s)`: served and `reviewFree(s)`, a form
  `songForm("drop-review", "/review", s)` with hidden `pick=drop` and `shown=""` and a button "Drop the review"
  (`title` "No match. Stop asking."), posted with `postInPlace`; on the file, the note names
  `caracole review --song "A - T" --drop`; the read-only picker's file hint gains ", or `d` to drop the review"; the
  form's last hint "Fetch at once asks UG for the song picked; None of these and Drop the review fetch nothing.")
- Modify: `android/server/src/main/kotlin/io/github/danielhp95/caracole/server/routes/ReviewRoutes.kt` (`review`
  and `form`, to pages.py's words and markup)
- Modify: `tests/test_conformance_review.py` (`GET /review` of a song with candidates now shows the drop row;
  `POST /review` cases `pick=drop` with candidates, with none, of a song not in review, of a song not found; a
  `POST /review, run` of `pick=drop`); `tests/test_conformance_library_page.py` regenerates `library_assets.json`
- Test: `tests/test_web_app.py`, `tests/test_library_page.py`
- Docs: `docs/usage.md` (serve's picker paragraph near "None of these runs `--none` with the candidates you saw":
  "Drop the review runs `--drop`: no match, and the song is never in review again. A song in review with no
  candidates has a Drop the review button on its card."), `src/caracole/web/AGENTS.md`,
  `src/caracole/library_assets/AGENTS.md` (the picker), `android/AGENTS.md` (`ReviewRoutes`' `POST /review`)

**Interfaces:**
- Consumes: `review_steps(display, drop=True)` (Task 3).
- Produces: the form field `pick` with value `drop`; the job title `Drop the review of {display}`; the radio row
  `.choice.drop` named "Drop the review", its hint "No match. Stop asking."; the card's form `.drop-review`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_web_app.py (in_review, post, SHOWN, add_song, queue as the file has)
@pytest.mark.parametrize("candidates", [True, False])
def test_drop_the_review_queues_review_drop_and_fetches_nothing(app, conn, queue, candidates):
    creep = in_review(conn)
    if not candidates:
        update_song(conn, creep.id, match_candidates=[])
    assert post(app, "/review", {"song": str(creep.id), "pick": "drop", "shown": "", "fetch": "1"}).status == 303
    job = queue.snapshot()[0]
    assert [s.args for s in job.steps] == [("review", "--song=Radiohead - Creep", "--drop")]
    assert not job.fetching and job.title == "Drop the review of Radiohead - Creep"

def test_drop_the_review_of_a_song_matched_since_is_refused(app, conn, queue):
    settled = add_song(conn, "Oasis", "Wonderwall")
    update_song(conn, settled.id, match_decision="accept", review=False)
    response = post(app, "/review", {"song": str(settled.id), "pick": "drop", "shown": SHOWN})
    assert response.status == 409 and "needs no review now" in shown(response) and queue.snapshot() == []
```

In `tests/test_library_page.py` (browser, `slow`, beside
`test_the_served_page_picks_a_candidate_with_a_form_in_place_of_review_first`):

```python
@pytest.mark.slow
def test_the_served_picker_offers_drop_the_review_and_a_review_with_no_candidates_has_its_button(conn, cfg, tmp_path):
    # a song in review with candidates, and one with none; the page served
    ...
    form = re.search(r'<form[^>]*action="/review"[^>]*>(.*?)</form>', card, re.S).group(1)
    assert 'value="drop"' in form and "Drop the review" in form and "No match. Stop asking." in form
    assert form.index('value="none"') < form.index('value="drop"')
    bare = cards.card_of(dom, "Nothing Close")
    assert re.search(r'<form[^>]*class="drop-review"[^>]*action="/review"', bare)
    assert 'name="pick" value="drop"' in bare and "Drop the review" in bare
    on_file = ...  # the same library opened as a file
    assert 'caracole review --song "' in on_file and "--drop" in on_file and "/review" not in on_file
```

The `...` lines are the existing tests' own setup (`render_served`/the file page) in that file; nothing else.

- [ ] **Step 2: Run, expect FAIL**

Run: `nix develop -c pytest -q -n 0 tests/test_web_app.py -k drop` and
`nix develop -c pytest -q -n 0 tests/test_library_page.py -k drop_the_review`

- [ ] **Step 3: Implement** the route, `picker_form`'s row (`_choice("drop", "Drop the review", "No match. Stop
  asking.", cls="choice drop")`), library.js's `dropRow`, `reviewFree`, the card's form and the file's words; the
  Kotlin `ReviewRoutes` to the same.

- [ ] **Step 4: Run** the two tests and `tests/test_web_page.py` (PASS), `REGEN`, then
  `nix develop -c pytest -q -n 0 tests/test_conformance_review.py tests/test_conformance_library_page.py tests/test_conformance_web.py`
  (PASS), then `GRADLE` (PASS).

- [ ] **Step 5: Docs** as listed, then **Commit** `feat(web): Drop the review on the picker, the review page and the card of a review with no candidates, on the phone too`

### Task 5: The gates

**Files:** none changed unless a gate fails (then the fix goes in the task's area, with its test).

- [ ] **Step 1: Run** `HEAVY python3 -m tests.helpers.gates --out /home/dani/Projects/caracole/.claude/worktrees/drop-review/.superpowers/gates`
  Expected: every gate it runs exits 0 (the suite, the Android unit tests, the e2e if it names it).
- [ ] **Step 2:** If one fails, fix it in a commit of its area (`fix(<area>): …`) and run the gates again.
- [ ] **Step 3:** Report the gates' lines. The release that ships this says in its What's new, in the owner's words
  to be approved: "- Drop the review: a song with no match stops asking" (the phone needs this release before it
  syncs with a computer that used the option).
