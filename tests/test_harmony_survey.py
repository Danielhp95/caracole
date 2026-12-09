"""The harmony survey (helpers/harmony_survey.py): the library read from caracole serve's GET routes, loopback alone."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from caracole.viewer.theory import Key
from helpers.harmony_survey import (READERS, TARGETS, FetchError, GoldSong, SurveySong, library_songs, main,
                                     read_gold, score_keys, serve_fetch)

TOM_INFO = "/Bitter%20Ruin/Tom%20Thumb/info.json"
CHO_URL = "/Bitter%20Ruin/Tom%20Thumb/sheet.cho"
INFO_URL2 = "/Burnout%20syndrome/Hikariare/info.json"
AUTO_URL = "/Burnout%20syndrome/Hikariare/sheet%20%28auto%29.cho"
UNIT_URL = "/api/peer/unit?id=song%2Fburnout-syndrome%2Fhikariare"


def _entry(path: str, url: str, unit: str | None) -> dict:
    entry = {"path": path, "url": url, "size": 1, "sha256": "0" * 64, "type": "text/plain; charset=utf-8"}
    if unit is not None:
        entry |= {"unit": unit, "digest": "1" * 64}
    return entry


MANIFEST = {"format": 1, "start": "index.html", "files": [
    _entry("index.html", "/offline/index.html", None),
    _entry("Bitter Ruin/Tom Thumb/info.json", TOM_INFO, "song/bitter-ruin/tom-thumb"),
    _entry("Bitter Ruin/Tom Thumb/sheet.cho", CHO_URL, "song/bitter-ruin/tom-thumb"),
    _entry("Bitter Ruin/Tom Thumb/sheet.html", "/Bitter%20Ruin/Tom%20Thumb/sheet.html", "song/bitter-ruin/tom-thumb"),
    _entry("Burnout syndrome/Hikariare/info.json", INFO_URL2, "song/burnout-syndrome/hikariare"),
    _entry("Burnout syndrome/Hikariare/sheet (auto).cho", AUTO_URL, "song/burnout-syndrome/hikariare"),
    _entry("_songbooks/Road/songbook.html", "/_songbooks/Road/songbook.html", "songbook/road"),
]}
HEARD = {"contract": 1, "duration": 3.0, "chords": [[0.0, 2.0, "C"]], "beats": [], "downbeats": []}


def _info(identity: str, key: str, source: str, files: list[dict]) -> bytes:
    return json.dumps({"identity_key": identity, "key": key, "key_source": source, "files": files}).encode()


def _unit(raw: dict) -> bytes:
    versions = [
        {"provider": "ug", "tab_id": "1", "kind": "chords", "raw": "{}"},
        {"provider": "auto", "tab_id": "8", "kind": "auto", "raw": json.dumps(raw)},
    ]
    return json.dumps({"format": 3, "id": "song/burnout-syndrome/hikariare", "digest": "1" * 64,
                       "unit": {"key": "burnout-syndrome/hikariare", "versions": versions}}).encode()


FILES: dict[str, object] = {
    "/api/offline": json.dumps(MANIFEST).encode(),
    TOM_INFO: _info("bitter-ruin/tom-thumb", "D minor", "chords", [
        {"name": "tab.txt", "provider": "lacuerda"}, {"name": "sheet.txt", "provider": "ug"}]),
    CHO_URL: "{title: Tom Thumb}\n[Dm]words [A7]more\n".encode(),
    INFO_URL2: _info("burnout-syndrome/hikariare", "F", "audio", [{"name": "sheet (auto).txt", "provider": "auto"}]),
    AUTO_URL: "{title: Hikariare}\n[C]la\n".encode(),
    UNIT_URL: _unit({"model": "btc_large_voca", "heard": HEARD}),
}


class FakeServe:
    """A fetch over a table of paths: bytes are the answer, an int an HTTP error of that status."""

    def __init__(self, manifest: dict, files: dict[str, object]):
        self.files = files | {"/api/offline": json.dumps(manifest).encode()}
        self.asked: list[str] = []

    def __call__(self, path: str) -> bytes:
        self.asked.append(path)
        answer = self.files.get(path, 404)
        if isinstance(answer, int):
            raise FetchError(str(answer))
        assert isinstance(answer, bytes)
        return answer


def test_it_reads_each_song_from_the_manifest_and_its_files():
    songs, skipped = library_songs(FakeServe(MANIFEST, FILES))
    assert [s.identity for s in songs] == ["bitter-ruin/tom-thumb", "burnout-syndrome/hikariare"]
    assert songs[0].key == "D minor" and songs[0].key_source == "chords" and songs[0].provider == "ug"
    assert songs[0].human.startswith("{title:") and songs[0].auto is None and songs[0].heard is None
    assert songs[1].human is None and songs[1].auto.startswith("{title: Hikariare}")
    assert songs[1].heard == HEARD and songs[1].provider is None
    assert skipped == []


def test_only_a_song_with_an_auto_sheet_is_asked_for_its_unit():
    serve = FakeServe(MANIFEST, FILES)
    library_songs(serve)
    assert [p for p in serve.asked if p.startswith("/api/peer/")] == [UNIT_URL]


def test_a_404_or_bytes_that_are_no_utf8_skip_the_song_and_say_why():  # Review Focus 5
    songs, skipped = library_songs(FakeServe(MANIFEST, {**FILES, CHO_URL: 404, INFO_URL2: b"\xff"}))
    assert songs == []
    assert skipped == [("Bitter Ruin/Tom Thumb/sheet.cho", "404"), ("Burnout syndrome/Hikariare/info.json", "not UTF-8")]


def test_an_entry_without_its_unit_is_skipped_and_the_run_goes_on():
    files = [dict(e) for e in MANIFEST["files"]]
    del files[2]["unit"], files[4]["unit"]
    songs, skipped = library_songs(FakeServe(MANIFEST | {"files": files}, FILES))
    assert skipped == [("Bitter Ruin/Tom Thumb/sheet.cho", "no unit"), ("Burnout syndrome/Hikariare/info.json", "no unit"),
                       ("song/burnout-syndrome/hikariare", "no info.json")]
    assert [s.identity for s in songs] == ["bitter-ruin/tom-thumb"] and songs[0].human is None


def test_a_unit_that_wont_read_or_an_auto_sheet_with_no_heard_gives_none():
    songs, skipped = library_songs(FakeServe(MANIFEST, {**FILES, UNIT_URL: _unit({"model": "x"})}))
    assert songs[1].heard is None and skipped == []
    songs, skipped = library_songs(FakeServe(MANIFEST, {**FILES, UNIT_URL: b"{not json"}))
    assert [s.identity for s in songs] == ["bitter-ruin/tom-thumb"]
    assert skipped == [(UNIT_URL, "not JSON")]


class _Recording(BaseHTTPRequestHandler):
    methods: set[str] = set()

    def _answer(self) -> None:
        type(self).methods.add(self.command)
        if self.path == "/away":
            self.send_response(302)
            self.send_header("Location", "http://192.0.2.1/elsewhere")
            self.end_headers()
            return
        if self.path == "/gone":
            self.send_error(404)
            return
        body = json.dumps(MANIFEST).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_HEAD = do_POST = _answer

    def log_message(self, *args: object) -> None:
        pass


def test_only_a_get_to_loopback_is_ever_sent():
    for host in ("http://192.168.1.2:8737", "http://example.org", "file:///etc/passwd"):
        with pytest.raises(ValueError, match="loopback"):
            serve_fetch(host)
    _Recording.methods = set()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Recording)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        fetch = serve_fetch(f"http://127.0.0.1:{server.server_address[1]}")
        assert json.loads(fetch("/api/offline")) == MANIFEST
        with pytest.raises(FetchError, match="404"):
            fetch("/gone")
        with pytest.raises(FetchError, match="redirect"):
            fetch("/away")
    finally:
        server.shutdown()
        server.server_close()
    assert _Recording.methods == {"GET"}


def test_a_get_that_cannot_reach_the_server_or_times_out_is_a_fetch_error(monkeypatch):
    """One song's failure skips that song: library_songs skips on FetchError, so a refused connection (URLError), a
    server that never answers (TimeoutError) and one that hangs up mid-answer (OSError) are each one."""
    import socket

    import helpers.harmony_survey as survey

    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    port = closed.getsockname()[1]
    closed.close()  # nothing listens there: the connection is refused
    with pytest.raises(FetchError):
        serve_fetch(f"http://127.0.0.1:{port}")("/api/offline")

    monkeypatch.setattr(survey, "TIMEOUT", 0.2)
    silent = socket.socket()
    silent.bind(("127.0.0.1", 0))
    silent.listen(4)  # accepts and never answers
    hangs_up = socket.socket()
    hangs_up.bind(("127.0.0.1", 0))
    hangs_up.listen(4)

    def hang_up() -> None:
        conn, _ = hangs_up.accept()
        conn.recv(65536)
        conn.close()  # read the request, answer nothing

    threading.Thread(target=hang_up, daemon=True).start()
    try:
        for listening in (silent, hangs_up):
            with pytest.raises(FetchError):
                serve_fetch(f"http://127.0.0.1:{listening.getsockname()[1]}")("/api/offline")
    finally:
        silent.close()
        hangs_up.close()


# --- Task 2: the gold set, its targets and the report -----------------------------------------------------------

BLUES = "{title: Blues}\n" + "".join(f"[{c}]la " for c in "C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split()) + "\n"
POP_G = "{title: Pop}\n{comment: Verse}\n[G]a [C]b [D]c [Em]d\n[G]a [C]b [D]c [G]d\n"
AXIS_C = "{title: Axis}\n[C]a [G]b [Am]c [F]d [C]a [G]b [Am]c [F]d [C]e\n"
SONGS = [
    SurveySong("blues/in-c", "C", "tab", "ug", BLUES, None, None),
    SurveySong("pop/in-g", "G", "tab", "ug", POP_G, None, None),
    SurveySong("pop/on-vi", "C", "tab", "ug", "{title: Six}\n[Am]a [F]b [C]c [G]d\n", None, None),
    SurveySong("pair/axis", "C", "chords", "ug", AXIS_C, AXIS_C.replace("{title: Axis}", "{title: Axis}\n{comment: auto}"),
               None),
    SurveySong("auto/only", "C", "audio", None, None, AXIS_C, None),
]
GOLD = [GoldSong("pop/in-g", Key(7, "ionian"), False, frozenset(), frozenset(), None, None)]


def test_the_gold_file_reads_each_song_and_refuses_what_it_cannot_read():
    [g] = read_gold('[[song]]\nidentity = "a/b"\nkey = "A Dorian"\ncolours = ["flat-seven"]\n')
    assert (g.key, g.colours, g.blues) == (Key(9, "dorian"), frozenset({"flat-seven"}), False)
    [h] = read_gold('[[song]]\nidentity = "c/d"\nblues = true\nsections = ["Intro", "Verse"]\nlift = 1\n')
    assert (h.key, h.blues, h.sections, h.lift, h.not_colours) == (None, True, ("Intro", "Verse"), 1, frozenset())
    assert read_gold("") == []
    with pytest.raises(ValueError, match="a/b: key"):
        read_gold('[[song]]\nidentity = "a/b"\nkey = "H minor"\n')
    with pytest.raises(ValueError, match="a/b: unknown member 'colour'"):
        read_gold('[[song]]\nidentity = "a/b"\ncolour = ["axis"]\n')
    with pytest.raises(ValueError, match="a/b: lift"):
        read_gold('[[song]]\nidentity = "a/b"\nlift = true\n')
    with pytest.raises(ValueError, match="song 1: identity"):
        read_gold('[[song]]\nkey = "C"\n')


def test_stated_keys_human_and_auto_pairs_and_the_owners_list_are_scored_apart():
    report = score_keys(SONGS, GOLD, "theory")
    # the blues read as C; a tab's C over a loop that starts on Am read as A minor: a miss
    assert report["stated"]["n"] == 3 and report["stated"]["tonic"] == 666
    assert report["stated"]["misses"] == ["pop/on-vi"]
    assert report["pairs"]["n"] == 1 and report["pairs"]["key"] == 1000
    assert report["owner"] == {"n": 1, "tonic": 1000, "major_minor": 1000, "key": 1000, "misses": []}


def test_the_keys_reader_reads_the_same_sheets_through_keys_py():
    report = score_keys(SONGS, GOLD, "keys")
    assert report["stated"]["n"] == 3 and report["owner"]["n"] == 1
    assert set(READERS) == {"theory", "keys", "read"}
    assert READERS["keys"](POP_G) == Key(7, "ionian") and READERS["theory"]("{title: none}\nwords\n") is None


def test_the_read_reader_reads_the_sheets_sections_through_keyread():
    blues = "{title: B}\n{comment: Verse}\n[C7]a [F7]b [C7]c [C7]d\n[F7]a [F7]b [C7]c [C7]d\n[G7]a [F7]b [C7]c [G7]d\n"
    assert READERS["read"](blues) == Key(0, "ionian") and READERS["read"](POP_G) == Key(7, "ionian")
    assert READERS["read"]("{title: none}\nwords\n") is None


def test_nothing_to_score_is_no_number():
    assert score_keys([], [], "theory")["owner"] == {"n": 0, "tonic": None, "major_minor": None, "key": None,
                                                     "misses": []}


def test_the_report_names_each_target_met_or_not(capsys, monkeypatch, tmp_path):
    import helpers.harmony_survey as survey

    asked = []
    monkeypatch.setattr(survey, "serve_fetch", lambda base: asked.append(base) or "a fetch")
    monkeypatch.setattr(survey, "library_songs", lambda fetch: (SONGS, [("x/info.json", "404")]))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))  # no gold file: none is fine
    out = tmp_path / "out" / "baseline.json"
    assert main(["--reader", "theory", "--serve", "fake", "--json", str(out)]) == 0
    printed = capsys.readouterr().out
    assert asked == ["fake"]
    assert "tonic 666‰ (target 900‰): below" in printed
    assert "x/info.json: 404" in printed
    written = json.loads(out.read_text())
    assert written["reader"] == "theory" and written["stated"]["tonic"] == 666 and written["owner"]["n"] == 0
    assert written["targets"] == TARGETS == {"tonic": 900, "key": 800, "major_minor": 900, "colour_precision": 800}


def test_the_gold_file_is_read_from_the_owners_config(capsys, monkeypatch, tmp_path):
    import helpers.harmony_survey as survey

    monkeypatch.setattr(survey, "serve_fetch", lambda base: None)
    monkeypatch.setattr(survey, "library_songs", lambda fetch: (SONGS, []))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "caracole").mkdir()
    (tmp_path / "caracole" / "harmony-gold.toml").write_text('[[song]]\nidentity = "pop/in-g"\nkey = "G major"\n')
    assert main(["--reader", "keys"]) == 0
    assert "owner's list, 1 song" in capsys.readouterr().out


def test_a_human_sheet_under_a_capo_is_compared_at_the_pitch_it_sounds():
    capo_g = POP_G.replace("{title: Pop}", "{title: Pop}\n{capo: 2}")  # G shapes, capo 2: it sounds in A
    heard_a = "{title: Pop}\n[A]a [D]b [E]c [F#m]d\n[A]a [D]b [E]c [A]d\n"  # the auto sheet, at concert pitch
    songs = [SurveySong("pop/capo", "G", "chords", "ug", capo_g, heard_a, None)]
    gold = [GoldSong("pop/capo", Key(9, "ionian"), False, frozenset(), frozenset(), None, None)]
    for reader in READERS:
        report = score_keys(songs, gold, reader)
        assert report["pairs"] == {"n": 1, "tonic": 1000, "major_minor": 1000, "key": 1000, "misses": []}, reader
        assert report["owner"]["key"] == 1000, reader


# Task 15: the dry run of the colours.

ROCK = "{title: Rock}\n{comment: Verse}\n[C]a [Bb]b [F]c [C]d\n[C]a [Bb]b [F]c [C]d\n" \
       "{comment: Chorus}\n[F]a [Bb]b [C]c\n[F]a [Bb]b [C]c\n"
COLOUR_SONGS = [
    SurveySong("rock/flat-seven", "C", "tab", "ug", ROCK, None, None),
    SurveySong("rock/heard", "C", "audio", None, None, ROCK, None),
    SurveySong("none/no-sheet", None, None, None, None, None, None),
    SurveySong("none/no-chord", None, None, "ug", "{title: Words}\nla la\n", None, None),
]


def test_the_survey_counts_each_song_once_per_colour():
    from helpers.harmony_survey import colour_shares

    shares = colour_shares(COLOUR_SONGS[:1], today="2026-12-09")
    assert shares["counts"]["flat-seven"] == 1  # two sections with ♭VII, one song
    assert shares == {"measured": "2026-12-09", "songs": 1, "counts": shares["counts"]}


def test_the_dry_run_reads_the_primary_sheet_and_counts_the_songs_with_one():
    from helpers.harmony_survey import colour_shares

    shares = colour_shares(COLOUR_SONGS, today="2026-12-09")
    assert shares["songs"] == 2  # a song with no sheet, or none with a chord, has no record
    assert shares["counts"]["double-plagal"] == 2 and shares["counts"]["flat-seven"] == 2
    assert list(shares["counts"]) == sorted(shares["counts"])


def test_the_owners_colours_score_precision_and_recall_per_colour():
    from helpers.harmony_survey import score_colours

    gold = [GoldSong("rock/flat-seven", None, False, frozenset({"flat-seven", "axis"}), frozenset({"blues"}), None,
                     None),
            GoldSong("rock/heard", None, False, frozenset(), frozenset({"double-plagal"}), None, None),
            GoldSong("not/in-the-library", None, False, frozenset({"axis"}), frozenset(), None, None)]
    report = score_colours(COLOUR_SONGS, gold)
    assert report["flat-seven"] == {"precision": 1000, "recall": 1000, "n": 1}
    assert report["axis"] == {"precision": None, "recall": 0, "n": 1}
    assert report["blues"] == {"precision": None, "recall": None, "n": 1}
    assert report["double-plagal"] == {"precision": 0, "recall": None, "n": 1}
    assert score_colours(COLOUR_SONGS, []) == {}


def test_a_gold_sub_label_is_scored_as_its_base_colour():
    from helpers.harmony_survey import score_colours

    gold = [GoldSong("rock/flat-seven", None, False, frozenset({"flat-seven/mixolydian"}), frozenset(), None, None),
            GoldSong("rock/heard", None, False, frozenset(), frozenset({"flat-seven/borrowed"}), None, None)]
    assert score_colours(COLOUR_SONGS, gold) == {"flat-seven": {"precision": 500, "recall": 1000, "n": 2}}


def test_write_shares_writes_the_dry_run_and_keeps_what_was_struck(capsys, monkeypatch, tmp_path):
    import helpers.harmony_survey as survey

    monkeypatch.setattr(survey, "serve_fetch", lambda base: None)
    monkeypatch.setattr(survey, "library_songs", lambda fetch: (COLOUR_SONGS, []))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    out = tmp_path / "colour_shares.json"
    out.write_text(json.dumps({"measured": None, "songs": 0, "counts": {}, "struck": {"axis": "precision 500‰"}}))
    assert main(["--reader", "read", "--write-shares", str(out)]) == 0
    written = json.loads(out.read_text())
    assert written["songs"] == 2 and written["counts"]["flat-seven"] == 2
    assert written["struck"] == {"axis": "precision 500‰"}
    assert "flat-seven 2 songs, 1000‰" in capsys.readouterr().out
    fresh = tmp_path / "new.json"
    assert main(["--write-shares", str(fresh)]) == 0
    assert json.loads(fresh.read_text())["struck"] == {}
