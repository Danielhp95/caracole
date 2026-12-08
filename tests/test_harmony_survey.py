"""The harmony survey (helpers/harmony_survey.py): the library read from caracole serve's GET routes, loopback alone."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from helpers.harmony_survey import FetchError, library_songs, serve_fetch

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

