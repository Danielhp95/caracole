"""A push from another caracole (the phone's), staged by caracole serve (peer_push.py, web/peer_routes.py): a push
opened with the files it names (POST /peer/push/new), each file this side lacks sent and checked by its SHA-256
(POST /peer/push/file), its ids checked before any path is built of them, at most two open at once, one left an
hour deleted; its document read back as ``caracole peer take`` reads it (``StagedSource``); and this side's site
indexes streamed to another caracole (GET /api/peer/index).

The pushes go through a real WebApp on a socket in a thread, as the phone sends them."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import sqlite3
import stat
import time
from urllib.parse import urlencode

import pytest
from conftest import add_song

from caracole import db, peer_push
from caracole import peer_sync as sync
from caracole.library import keep_file
from caracole.versions import upsert_version
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts

from test_web_server import Recorder, running

NOW = "2026-11-03T00:00:00Z"
PHONE = "0123456789abcdef"  # the phone's sync id
OTHER = "fedcba9876543210"  # another caracole's
JSON = "application/json"
BYTES = "application/octet-stream"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Served:
    """caracole serve on a socket, asked as the phone asks it: JSON and bytes with the form token in a header."""

    def __init__(self, app: WebApp):
        self.app = app
        self.server = running(app)

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def ask(self, method: str, path: str, body: bytes | None = None, *, kind: str | None = None,
            token: str | None = "tok", **headers: str) -> tuple[int, dict, bytes]:
        sent = {"Accept": JSON} | ({"Content-Type": kind} if kind else {}) | (
            {"X-Caracole-Form-Token": token} if token is not None else {}) | headers
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=30)
        try:
            conn.request(method, path, body=body, headers=sent)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def new(self, files: list[str], *, sender: str = PHONE, **fields) -> tuple[int, dict]:
        doc = {"format": sync.FORMAT, "from": sender, "files": files} | fields
        status, _, body = self.ask("POST", "/peer/push/new", json.dumps(doc).encode(), kind=JSON)
        return status, json.loads(body)

    def drop(self, push, *, sender=PHONE, **options) -> tuple[int, dict]:
        status, _, body = self.ask("POST", "/peer/push/drop", json.dumps({"push": push, "from": sender}).encode(),
                                   kind=JSON, **options)
        return status, json.loads(body)

    def file(self, push: str, sha256: str, data: bytes, **options) -> tuple[int, dict]:
        status, _, body = self.ask("POST", "/peer/push/file?" + urlencode({"push": push, "sha256": sha256}), data,
                                   kind=BYTES, **options)
        return status, json.loads(body)


@pytest.fixture
def served(cfg):
    app = WebApp(cfg, JobQueue(Recorder()), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    serving = Served(app)
    yield serving
    serving.close()


def a_kept_file(cfg, conn, data: bytes = b"[Am]Creep"):
    song = add_song(conn, "Radiohead", "Creep")
    vid = upsert_version(conn, provider="ug", tab_id="101", song_id=song.id, slot="sheet", kind="chords",
                         rating=4.5, votes=10, version=1, label=None, url="https://u/101", raw={"x": 1}, now=NOW)
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet.txt", data=data, rank=1)
    return song


def pushes(cfg) -> list[str]:
    folder = cfg.state_dir / "peer"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


# --- a push opened ----------------------------------------------------------------------------------------------


def test_a_push_opens_a_private_folder_and_needs_the_files_this_side_has_no_readable_copy_of(served, cfg, conn):
    a_kept_file(cfg, conn, b"[Am]Creep")
    before = sorted(p.relative_to(cfg.library_dir) for p in cfg.library_dir.rglob("*"))
    new = sha(b"[C]A new sheet")
    status, answer = served.new([sha(b"[Am]Creep"), new, new])
    assert status == 200 and answer["need"] == [new]
    push = answer["push"]
    assert len(push) == 16 and int(push, 16) >= 0
    folder = cfg.state_dir / "peer" / f"push-{push}"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700 and stat.S_IMODE(folder.parent.stat().st_mode) == 0o700
    assert sorted(p.relative_to(cfg.library_dir) for p in cfg.library_dir.rglob("*")) == before  # nothing there

    # a kept file changed on a synced device since is no copy of what was kept
    (cfg.library_dir / "Radiohead" / "Creep" / "sheet.txt").write_bytes(b"changed")
    assert served.new([sha(b"[Am]Creep")])[1]["need"] == [sha(b"[Am]Creep")]


def test_a_push_new_that_isnt_one_is_refused(served, cfg, conn):
    good = sha(b"x")
    for doc in ({"format": sync.FORMAT + 1, "from": PHONE, "files": []},
                {"format": sync.FORMAT, "from": "phone", "files": []},
                {"format": sync.FORMAT, "from": PHONE.upper(), "files": []},
                {"format": sync.FORMAT, "from": PHONE, "files": [good.upper()]},
                {"format": sync.FORMAT, "from": PHONE, "files": [good[:-1]]},
                {"format": sync.FORMAT, "from": PHONE, "files": good},
                {"format": sync.FORMAT, "from": PHONE},
                [good]):
        status, _, body = served.ask("POST", "/peer/push/new", json.dumps(doc).encode(), kind=JSON)
        assert status == 400 and "error" in json.loads(body), doc
    own = sync.own_id(conn)
    status, answer = served.new([], sender=own)
    assert status == 400 and "this same caracole" in answer["error"]
    assert pushes(cfg) == []


def test_a_push_is_written_with_the_form_token_in_its_header_from_no_other_site(served, cfg):
    doc = json.dumps({"format": sync.FORMAT, "from": PHONE, "files": []}).encode()
    status, _, body = served.ask("POST", "/peer/push/new", doc, kind=JSON, token="old")
    assert status == 403 and json.loads(body)["reload"] is True
    status, _, _ = served.ask("POST", "/peer/push/new", doc, kind=JSON, **{"Sec-Fetch-Site": "cross-site"})
    assert status == 403
    status, _, _ = served.ask("POST", "/peer/push/new", b"csrf=tok", kind="application/x-www-form-urlencoded")
    assert status == 415
    assert pushes(cfg) == []


def test_at_most_two_pushes_are_here_at_once_and_one_left_an_hour_is_deleted(served, cfg):
    first, second = served.new([])[1]["push"], served.new([], sender=OTHER)[1]["push"]
    status, answer = served.new([], sender="00000000000000ff")
    assert status == 409 and "two" in answer["error"].lower()
    folder = cfg.state_dir / "peer" / f"push-{first}"
    hours_ago = time.time() - 2 * 3600
    for path in (folder, folder / "files", folder / peer_push.NEW):
        os.utime(path, (hours_ago, hours_ago))
    status, answer = served.new([])
    assert status == 200 and pushes(cfg) == sorted([f"push-{second}", f"push-{answer['push']}"])


def test_pushes_sent_and_not_taken_yet_count_as_here_too(served, cfg):
    # a push sent waits for its take, its files staged (2 GiB at most): two of them refuse a third, until one is taken
    for _ in range(2):
        push = served.new([])[1]["push"]
        (cfg.state_dir / "peer" / f"push-{push}" / peer_push.DOCUMENT).write_text("{}", encoding="utf-8")
    status, answer = served.new([])
    assert status == 409 and "taken" in answer["error"]
    peer_push.remove(cfg.state_dir / "peer" / f"push-{push}")  # its take over
    assert served.new([])[0] == 200


def test_a_push_left_an_hour_goes_as_another_push_sends_a_file_and_as_the_server_starts(served, cfg, monkeypatch):
    from caracole.web import server

    data = b"a file"
    left, going = served.new([], sender=OTHER)[1]["push"], served.new([sha(data)])[1]["push"]
    hours_ago = time.time() - 2 * 3600

    def leave(push):
        folder = cfg.state_dir / "peer" / f"push-{push}"
        for path in (folder, folder / "files", folder / peer_push.NEW):
            os.utime(path, (hours_ago, hours_ago))

    leave(left)
    assert served.file(going, sha(data), data)[0] == 200  # no push opened
    assert pushes(cfg) == [f"push-{going}"]

    leave(going)

    class Stopped:  # caracole serve, stopped at once: it sweeps as it starts
        server_address = ("127.0.0.1", 0)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    monkeypatch.setattr(server, "make_server", lambda app, address, port: Stopped())
    import threading

    thread = threading.Thread(target=server.serve, args=(served.app, "127.0.0.1", 0),
                              kwargs={"announce": lambda line: None})
    thread.start()
    thread.join(10)
    assert pushes(cfg) == []


def test_a_push_never_sent_is_dropped_at_once_by_whoever_opened_it_and_one_sent_never(served, cfg):
    push = served.new([sha(b"x")])[1]["push"]
    folder = cfg.state_dir / "peer" / f"push-{push}"
    doc = json.dumps({"push": push, "from": PHONE}).encode()
    assert served.ask("POST", "/peer/push/drop", doc, kind=JSON, token="old")[0] == 403
    assert served.ask("POST", "/peer/push/drop", doc, kind=JSON, **{"Sec-Fetch-Site": "cross-site"})[0] == 403
    assert served.ask("POST", "/peer/push/drop", b"x" * (64 * 1024), kind=JSON)[0] == 413
    status, answer = served.drop(push, sender=OTHER)
    assert status == 400 and answer["error"] == "That push was opened by another caracole."
    for bad in ("../../../etc", push.upper(), push[:-1], "", None, 7):
        status, answer = served.drop(bad)
        assert status == 400 and "16 hex" in answer["error"], bad
    assert served.drop(push, sender="phone")[0] == 400
    assert folder.is_dir()

    assert served.drop(push) == (200, {"dropped": push})
    assert not folder.exists() and pushes(cfg) == []
    assert served.drop(push) == (404, {"error": "No such push is open here."})

    # one whose document was taken (its take waits or runs) is no push never sent
    sent = served.new([])[1]["push"]
    (cfg.state_dir / "peer" / f"push-{sent}" / peer_push.DOCUMENT).write_text("{}", encoding="utf-8")
    status, answer = served.drop(sent)
    assert status == 409 and "sent" in answer["error"] and pushes(cfg) == [f"push-{sent}"]

    # a link named as a push is none: never followed, nothing deleted through it
    elsewhere = cfg.state_dir / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / peer_push.NEW).write_text(json.dumps({"from": PHONE, "files": [], "need": []}), encoding="utf-8")
    (cfg.state_dir / "peer" / "push-00000000000000aa").symlink_to(elsewhere)
    assert served.drop("00000000000000aa")[0] == 404
    assert (elsewhere / peer_push.NEW).exists()


def test_a_senders_new_push_lets_go_of_its_push_never_sent_never_one_sent_nor_another_senders(served, cfg):
    first = served.new([])[1]["push"]
    others = served.new([], sender=OTHER)[1]["push"]
    again = served.new([])[1]["push"]  # the phone's retry: its first push, never sent, goes
    assert pushes(cfg) == sorted([f"push-{others}", f"push-{again}"])
    assert first not in {others, again}

    (cfg.state_dir / "peer" / f"push-{again}" / peer_push.DOCUMENT).write_text("{}", encoding="utf-8")
    status, answer = served.new([])  # its push sent waits for its take: kept, and two are here
    assert status == 409 and pushes(cfg) == sorted([f"push-{others}", f"push-{again}"])
    assert served.drop(others, sender=OTHER)[0] == 200
    status, answer = served.new([])
    assert status == 200 and pushes(cfg) == sorted([f"push-{again}", f"push-{answer['push']}"])


def test_a_push_that_cant_be_staged_says_so_never_that_the_database_cant_be_read(served, cfg, conn):
    (cfg.state_dir / "peer").write_text("not a folder", encoding="utf-8")
    status, answer = served.new([])
    assert status == 503 and "Couldn't open the push" in answer["error"] and "database" not in answer["error"]


def test_a_push_a_take_holds_is_never_deleted_however_old(cfg):
    opened = peer_push.new_push(cfg.state_dir, sender=PHONE, files=[], need=[], own=None)
    folder = cfg.state_dir / "peer" / f"push-{opened.push}"
    (folder / peer_push.DOCUMENT).write_text("{}", encoding="utf-8")
    hours_ago = time.time() - 30 * 3600
    for path in (folder, folder / "files", folder / peer_push.NEW, folder / peer_push.DOCUMENT):
        os.utime(path, (hours_ago, hours_ago))
    with peer_push.held(folder):
        peer_push.sweep(cfg.state_dir)
        assert folder.is_dir()
    peer_push.sweep(cfg.state_dir)
    assert not folder.exists()
    with pytest.raises(peer_push.PushError, match="gone"), peer_push.held(folder):
        pass


# --- its files ----------------------------------------------------------------------------------------------------


def test_a_needed_file_is_staged_once_its_bytes_are_what_its_sha256_says(served, cfg):
    data = b"\x00guitar pro\xff" * 1000
    push = served.new([sha(data)])[1]["push"]
    assert served.file(push, sha(data), b"other bytes") == (400, {"error": "Those bytes aren't the file of that "
                                                                          "SHA-256."})
    assert served.file(push, sha(data), data) == (200, {"ok": True})
    staged = cfg.state_dir / "peer" / f"push-{push}" / "files" / sha(data)
    assert staged.read_bytes() == data and stat.S_IMODE(staged.stat().st_mode) == 0o600
    assert served.file(push, sha(data), data) == (200, {"ok": True})  # again: as it was
    other = b"not named"
    status, answer = served.file(push, sha(other), other)
    assert status == 400 and "doesn't need" in answer["error"]
    assert sorted(p.name for p in staged.parent.iterdir()) == [sha(data)]


def test_a_bad_push_id_or_sha256_is_refused_before_any_path_is_built(served, cfg, monkeypatch):
    built = []
    folder = peer_push._folder
    monkeypatch.setattr(peer_push, "_folder", lambda state_dir, push_id: built.append(push_id) or folder(
        state_dir, push_id))
    push = served.new([sha(b"x")])[1]["push"]
    built.clear()
    for push_id, sha256 in (("../../../etc", sha(b"x")), (push.upper(), sha(b"x")), (push[:-1], sha(b"x")),
                            (push + "0", sha(b"x")), (push, "../" + sha(b"x")[3:]), (push, sha(b"x").upper()),
                            (push, ""), ("", sha(b"x")), (push + "\n", sha(b"x")), (push, sha(b"x") + "\n")):
        status, answer = served.file(push_id, sha256, b"x")
        assert status == 400 and "error" in answer, (push_id, sha256)
    assert built == []
    status, _, body = served.ask("POST", "/peer/push/file?sha256=" + sha(b"x"), b"x", kind=BYTES)
    assert status == 400 and built == []
    sent = json.dumps(a_push_document({}, [])).encode()  # the push itself, sent to a push of no id
    for push_id in ("../../../etc", push.upper(), push[:-1], "", push + "%0A"):
        status, _, body = served.ask("POST", "/peer/push?push=" + push_id, sent, kind=JSON)
        assert status == 400 and "16 hex" in json.loads(body)["error"], push_id
    assert built == []
    # a push of 16 hex that isn't open
    assert served.file("f" * 16, sha(b"x"), b"x")[0] == 400


def test_a_file_too_long_is_refused_unread_and_a_push_past_its_bytes_is_refused(served, cfg, monkeypatch):
    big = sha(b"big")
    push = served.new([big, sha(b"12345"), sha(b"123456")])[1]["push"]
    conn = http.client.HTTPConnection("127.0.0.1", served.server.server_address[1], timeout=10)
    try:  # 64 MiB and a byte, claimed: answered at once, unread
        conn.putrequest("POST", f"/peer/push/file?push={push}&sha256={big}")
        conn.putheader("Content-Type", BYTES)
        conn.putheader("Content-Length", str(64 * 1024 * 1024 + 1))
        conn.endheaders()
        assert conn.getresponse().status == 413
    finally:
        conn.close()
    monkeypatch.setattr(peer_push, "PUSH_MAX", 10)
    assert served.file(push, sha(b"12345"), b"12345") == (200, {"ok": True})
    status, answer = served.file(push, sha(b"123456"), b"123456")
    assert status == 400 and "2 GiB" in answer["error"]


def test_a_push_sent_already_takes_no_more_files(served, cfg):
    push = served.new([sha(b"x")])[1]["push"]
    (cfg.state_dir / "peer" / f"push-{push}" / peer_push.DOCUMENT).write_text("{}", encoding="utf-8")
    status, answer = served.file(push, sha(b"x"), b"x")
    assert status == 400 and "sent" in answer["error"]


# --- its document, as caracole peer take reads it ----------------------------------------------------------------


def a_push_document(units: dict, take: list) -> dict:
    return {"format": sync.FORMAT, "from": PHONE, "name": "Phone", "caracole": "0.1.0", "at": NOW,
            "units": units, "take": take}


def test_a_push_document_is_read_back_whole_and_refused_when_it_isnt_one():
    digest = "d" * 64
    doc = a_push_document({"song/radiohead/creep": {"label": "Radiohead - Creep", "digest": digest}},
                          [{"id": "song/radiohead/creep", "expected": None, "digest": digest,
                            "unit": {"key": "radiohead/creep"}},
                           {"id": "song/estopa/tu-calorro", "expected": "e" * 64, "digest": None, "unit": None}])
    push = peer_push.read_push_document(doc)
    assert push.sender == PHONE and push.name == "Phone" and push.version == "0.1.0" and push.at == NOW
    assert push.units["song/radiohead/creep"].digest == digest
    assert [(t.id, t.expected, t.digest, t.unit) for t in push.take] == [
        ("song/radiohead/creep", None, digest, {"key": "radiohead/creep"}),
        ("song/estopa/tu-calorro", "e" * 64, None, None)]

    def broken(**change):
        return a_push_document(doc["units"], doc["take"]) | change

    entry = doc["take"][0]
    for bad in (broken(format=sync.FORMAT + 1), broken(**{"from": "phone"}), broken(at=None),
                broken(at="yesterday"), broken(units=[]),
                broken(units={"nonsense": {"label": "x", "digest": digest}}), broken(take={}),
                broken(take=[entry, entry]),  # a unit twice
                broken(take=[entry | {"digest": None}]),  # a document with no digest
                broken(take=[entry | {"unit": None}]),  # a digest with no document
                broken(take=[entry | {"digest": "f" * 64}]),  # another digest than its state gives it
                broken(take=[entry | {"expected": 3}]), broken(take=[entry | {"id": "nonsense"}]),
                broken(take=[{"id": "song/x", "expected": None, "digest": None, "unit": None}] * 1 + ["x"]),
                "nonsense"):
        with pytest.raises(peer_push.PushError):
            peer_push.read_push_document(bad)


def test_a_push_whose_songs_are_keyed_by_other_rules_is_refused_and_one_that_says_none_is_read_as_before():
    from caracole import normalize

    doc = a_push_document({}, [])
    assert peer_push.read_push_document(doc).take == ()  # an older caracole's push says no key version
    assert peer_push.read_push_document(doc | {"key_version": normalize.KEY_VERSION}).take == ()
    assert peer_push.read_push_document(doc | {"key_version": None}).take == ()
    for other in (normalize.KEY_VERSION + 1, normalize.KEY_VERSION - 1, str(normalize.KEY_VERSION), [2], True):
        with pytest.raises(peer_push.PushError) as refused:
            peer_push.read_push_document(doc | {"key_version": other})
        assert (str(refused.value), refused.value.status) == (sync.OTHER_KEYS, 409), other


def test_the_files_a_push_names_are_its_song_documents_kept_files():
    doc = a_push_document({}, [
        {"id": "song/a/b", "expected": None, "digest": None, "unit": None},
        {"id": "songbook/campfire", "expected": None, "digest": None, "unit": None}])
    assert peer_push.read_push_document(doc).files() == set()
    song = {"versions": [{"files": [{"name": "sheet.txt", "sha256": "1" * 64, "kept_rank": 1}]},
                         {"files": [{"name": "guitar-1.gp5", "sha256": "2" * 64, "kept_rank": None}]}]}
    units = {"song/a/b": {"label": "a - b", "digest": "d" * 64}}
    doc = a_push_document(units, [{"id": "song/a/b", "expected": None, "digest": "d" * 64, "unit": song}])
    assert peer_push.read_push_document(doc).files() == {"1" * 64, "2" * 64}
    for versions in ([{"files": [{"name": "x", "sha256": "nope"}]}], "x", [{"files": "x"}]):
        doc["take"][0]["unit"] = {"versions": versions}
        with pytest.raises(peer_push.PushError):
            peer_push.read_push_document(doc).files()


def test_a_staged_source_gives_each_unit_and_each_file_staged_or_kept_here(served, cfg, conn):
    a_kept_file(cfg, conn, b"[Am]Creep")
    sent = b"[C]sent with the push"
    push = served.new([sha(b"[Am]Creep"), sha(sent)])[1]["push"]
    assert served.file(push, sha(sent), sent)[0] == 200
    folder = cfg.state_dir / "peer" / f"push-{push}"
    units = {"song/a/b": {"label": "a - b", "digest": "d" * 64}}
    doc = a_push_document(units, [{"id": "song/a/b", "expected": None, "digest": "d" * 64, "unit": {"key": "a/b"}},
                                  {"id": "song/c/d", "expected": "e" * 64, "digest": None, "unit": None}])
    source = peer_push.StagedSource(folder, peer_push.read_push_document(doc), conn, cfg.library_dir)
    assert source.unit("song/a/b") == {"key": "a/b"}  # as /api/peer/unit's "unit"
    assert source.unit("song/c/d") is None  # given as gone there
    with pytest.raises(sync.PeerError):  # not given at all: a take leaves it, never takes it as gone
        source.unit("song/nowhere")
    assert source.file("a/b", "sheet.txt", sha(sent)) == sent
    assert source.file("a/b", "sheet.txt", sha(b"[Am]Creep")) == b"[Am]Creep"  # kept here already
    with pytest.raises(sync.PeerError):
        source.file("a/b", "sheet.txt", sha(b"never sent"))
    (folder / "files" / sha(sent)).write_bytes(b"changed since")
    with pytest.raises(sync.PeerError):
        source.file("a/b", "sheet.txt", sha(sent))


# --- the site indexes, streamed ----------------------------------------------------------------------------------


def test_the_indexes_are_streamed_from_a_temporary_export_merged_into_another_database(served, cfg, conn, tmp_path):
    from datetime import UTC, datetime

    from caracole import index_transfer
    from conftest import migrated_database

    from test_index_transfer import ug_listed, ug_sitemap

    at = datetime(2026, 10, 28, 3, 30, tzinfo=UTC)
    ug_sitemap(conn, "tabs-1.xml", ["radiohead/creep-chords-4169", "eagles/hotel-california-chords-46190"], at)
    ug_listed(conn, ["tabs-1.xml"], at)
    status, headers, body = served.ask("GET", "/api/peer/index", token=None)
    assert status == 200 and headers["Content-Type"] == "application/vnd.sqlite3"
    assert int(headers["Content-Length"]) == len(body) and body.startswith(b"SQLite format 3\x00")
    assert list((cfg.cache_dir / "peer").iterdir()) == []  # the export gone once sent
    assert stat.S_IMODE((cfg.cache_dir / "peer").stat().st_mode) == 0o700

    (tmp_path / "phone").mkdir()
    fetched = tmp_path / "phone" / "index.sqlite"
    fetched.write_bytes(body)
    phone_db = tmp_path / "phone" / "caracole.sqlite"
    phone_db.write_bytes(migrated_database())
    phone = db.connect(phone_db)
    try:
        merged = index_transfer.merge(phone, fetched, state_dir=tmp_path / "phone" / "state",
                                      now=datetime(2026, 11, 3, tzinfo=UTC))
        assert merged.changed
        assert phone.execute("SELECT COUNT(*) FROM ug_index").fetchone()[0] == 2
    finally:
        phone.close()

    # some sites alone
    status, _, body = served.ask("GET", "/api/peer/index?sites=harptabs,gametabs", token=None)
    assert status == 200
    fetched = tmp_path / "some.sqlite"
    fetched.write_bytes(body)
    with sqlite3.connect(fetched) as file:
        sites = json.loads(file.execute("SELECT value FROM caracole_export WHERE key = 'sites'").fetchone()[0])
        tables = {name for (name,) in file.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert sites == ["harptabs", "gametabs"] and "ug_index" not in tables
    status, _, body = served.ask("GET", "/api/peer/index?sites=ug,nowhere", token=None)
    assert status == 400 and "nowhere" in json.loads(body)["error"]


def test_another_sites_page_reads_no_index(served):
    status, _, _ = served.ask("GET", "/api/peer/index", token=None, **{"Sec-Fetch-Site": "cross-site"})
    assert status == 403


def test_the_indexes_are_copied_taking_no_lock_and_asking_no_site(served, monkeypatch):
    from caracole.commands import _common

    def never(*args, **kwargs):
        raise AssertionError("the indexes' copy asked a site, or took the lock")

    monkeypatch.setattr(_common, "make_client", never)
    monkeypatch.setattr(_common, "exclusive", never)
    status, _, body = served.ask("GET", "/api/peer/index", token=None)
    assert status == 200 and body.startswith(b"SQLite format 3\x00")


def test_one_copy_of_the_indexes_is_out_at_a_time_and_a_head_makes_none(served, cfg, monkeypatch):
    from caracole import index_transfer
    from caracole.web import peer_routes

    made = []
    export = index_transfer.export
    monkeypatch.setattr(index_transfer, "export", lambda *a, **k: made.append(1) or export(*a, **k))
    status, headers, body = served.ask("HEAD", "/api/peer/index", token=None)
    assert status == 405 and headers["Allow"] == "GET" and made == []

    response = peer_routes.index(served.app, type("Asked", (), {"method": "GET"})(), {})  # sent to no one yet
    try:
        status, _, body = served.ask("GET", "/api/peer/index", token=None)
        assert status == 503 and "Another copy of the site catalogues" in json.loads(body)["error"] and made == [1]
    finally:
        response.stream.close()
    assert served.ask("GET", "/api/peer/index", token=None)[0] == 200


def test_a_copy_a_killed_process_left_is_deleted_an_hour_after(served, cfg):
    folder = cfg.cache_dir / "peer"
    folder.mkdir(parents=True)
    old, new = folder / "index-0123456789abcdef.sqlite.aa.part", folder / "index-fedcba9876543210.sqlite"
    for path in (old, new):
        path.write_bytes(b"half")
    hours_ago = time.time() - 2 * 3600
    os.utime(old, (hours_ago, hours_ago))
    assert served.ask("GET", "/api/peer/index", token=None)[0] == 200
    assert sorted(p.name for p in folder.iterdir()) == [new.name]


def test_an_index_that_cant_be_made_leaves_nothing_behind(served, cfg, monkeypatch):
    from caracole import index_transfer

    def failing(conn, path, sites=None, *, now):
        path.write_bytes(b"half")
        raise index_transfer.TransferError(f"can't write {path}: disk full")

    monkeypatch.setattr(index_transfer, "export", failing)
    status, _, body = served.ask("GET", "/api/peer/index", token=None)
    assert status == 503 and "disk full" in json.loads(body)["error"]
    assert list((cfg.cache_dir / "peer").iterdir()) == []


# --- a push sent, and caracole peer take ---------------------------------------------------------------------------


@pytest.fixture
def pair(tmp_path, monkeypatch):
    """The computer (a library of its own, its caracole serve on a socket) and the phone (another, which pushes to
    it as the phone does, through ``peer_push.Pusher``); the songs taken are rendered by a recorder, not chordpro."""
    from test_commands_peer import Side

    computer, phone = Side(tmp_path / "computer"), Side(tmp_path / "phone")
    server = running(computer.app)
    pusher = peer_push.Pusher(f"http://127.0.0.1:{server.server_address[1]}")
    rendered = []
    monkeypatch.setattr("caracole.render.render_all", lambda conn, cfg, overrides, **kw: rendered.append(
        set(kw.get("song_ids") or ())))
    yield computer, phone, pusher, rendered
    pusher.close()
    server.shutdown()
    server.server_close()
    computer.conn.close()
    phone.conn.close()


def comparison(phone, pusher):
    """The phone's comparison with the computer, as it makes one: (the computer's state, the differences)."""
    state = pusher.state(sync.make_id(phone.conn))
    base = sync.merged_base(sync.base_of(phone.conn, state.server), state.base)
    return state, sync.compare(phone.units(), state.units, base)


def push_all(phone, pusher, state, found, **options):
    """The phone gives the computer every difference, as compared."""
    from caracole.overrides import Overrides, load_overrides
    from caracole.songbook import load_songbooks, songbooks_file

    overrides = load_overrides(phone.cfg.overrides_file) if phone.cfg.overrides_file.exists() else Overrides()
    books = load_songbooks(songbooks_file(phone.cfg.library_dir))
    return peer_push.push_units(
        pusher, phone.conn, phone.cfg, overrides, books, {d.id: d.theirs.digest if d.theirs else None for d in found},
        own=sync.make_id(phone.conn), at=state.now, name="Phone", version="0.1.0",
        compared_here={d.id: d.mine.digest if d.mine else None for d in found}, **options)


def take_queued(computer, *, progress_lines=None):
    """The take caracole serve queued, run as its queue would run it: through the command line."""
    from test_commands_peer import run

    job = computer.app.queue.snapshot()[0]
    (step,) = job.steps
    assert list(step.args[:4]) == ["peer", "take", "--progress", "--"]
    result = run(computer, *step.args)
    if progress_lines is not None:
        from caracole.get import read_progress_line

        progress_lines += [e for e in map(read_progress_line, result.output.splitlines()) if e is not None]
    return job, result


def test_a_push_is_taken_by_caracole_peer_take_and_both_sides_then_agree(pair):
    from caracole.removal import plan_removal, remove_song
    from caracole.songbook import load_songbooks, make_songbook, songbooks_file
    from caracole.songs import find_song, removed_song

    computer, phone, pusher, rendered = pair
    creep = phone.song("Radiohead", "Creep", sheet=b"[Am]Creep, from the phone")
    make_songbook(songbooks_file(phone.cfg.library_dir), "Campfire", ["Radiohead - Creep"])
    gone = phone.song("Oasis", "Wonderwall", sheet=b"[Em]Wonderwall", version=None)
    remove_song(phone.conn, phone.cfg, plan_removal(phone.conn, phone.cfg, gone))
    wonderwall = computer.song("Oasis", "Wonderwall", sheet=b"[Em]Wonderwall", version=None)

    state, found = comparison(phone, pusher)
    assert {d.id for d in found} == {f"song/{creep.key}", "songbook/campfire", f"removed/{gone.key}",
                                     f"song/{gone.key}"}
    pushed = push_all(phone, pusher, state, found)
    assert pushed.left == () and set(pushed.given) == {d.id for d in found}
    assert len(pushes(computer.cfg)) == 1  # sent, waiting for its take
    job, result = take_queued(computer, progress_lines=(events := []))
    assert result.exit_code == 0, result.output
    assert job.display == "Changes from Phone" and job.song_key == f"peer-push:{sync.own_id(phone.conn)}"
    assert [(e["stage"], e["state"]) for e in events if "stage" in e and e["state"] != "running"] == [
        ("check", "done"), ("take", "done"), ("render", "done"), ("agree", "done")]
    assert sorted((e["id"], e["outcome"]) for e in events if e.get("event") == "unit") == sorted(
        (d.id, "taken") for d in found)

    assert find_song(computer.conn, creep.key) is not None and find_song(computer.conn, wonderwall.key) is None
    assert removed_song(computer.conn, gone.key) is not None
    assert [b.texts for b in load_songbooks(songbooks_file(computer.cfg.library_dir))] == [("Radiohead - Creep",)]
    assert (computer.cfg.library_dir / "Radiohead" / "Creep" / "sheet.txt").read_bytes() == b"[Am]Creep, from the phone"
    assert rendered == [{find_song(computer.conn, creep.key).id}]
    assert pushes(computer.cfg) == []  # the push's folder, gone once taken
    assert list(computer.cfg.state_dir.joinpath("backups").iterdir())  # the database backed up first

    # the phone agrees as it ends its sync: by the computer's state now, at its clock
    after = pusher.state(sync.own_id(phone.conn))
    sync.record_agreement(phone.conn, after.server, phone.units(), after.units, after.now)
    assert computer.units() == phone.units()
    on_computer = sync.base_of(computer.conn, sync.own_id(phone.conn))
    on_phone = sync.base_of(phone.conn, sync.own_id(computer.conn))
    for unit_id, unit in phone.units().items():
        assert on_computer[unit_id][0] == on_phone[unit_id][0] == unit.digest
    assert comparison(phone, pusher)[1] == []


def test_a_takes_render_stage_says_how_many_of_the_songs_taken_it_has_reached(pair, monkeypatch):
    # A take of many songs renders for minutes: its render stage says which of them it is at ("12 of 20 songs"),
    # which the Sync sheet and the request's line show while it runs (status.LONG_STAGES).
    computer, phone, pusher, _ = pair
    phone.song("Radiohead", "Creep", sheet=b"[Am]Creep")
    phone.song("Oasis", "Wonderwall", sheet=b"[Em]Wonderwall")

    def render_all(conn, cfg, overrides, *, song_ids=(), on_song=None, **kw):
        assert on_song is not None
        songs = sorted(song_ids)
        for n, song_id in enumerate(songs, 1):
            on_song(n, len(songs), None)

    monkeypatch.setattr("caracole.render.render_all", render_all)
    state, found = comparison(phone, pusher)
    push_all(phone, pusher, state, found)
    _, result = take_queued(computer, progress_lines=(events := []))
    assert result.exit_code == 0, result.output
    assert [(e["state"], e["detail"]) for e in events if e.get("stage") == "render"] == [
        ("running", ""), ("running", "1 of 2 songs"), ("running", "2 of 2 songs"), ("done", "")]


def test_a_unit_changed_on_the_computer_since_the_comparison_is_left_as_it_is(pair):
    from caracole.overrides import add_version, load_overrides, override_key

    computer, phone, pusher, _ = pair
    song = phone.song("Oasis", "Wonderwall", version="key=Em&capo=2")
    computer.song("Oasis", "Wonderwall", version="key=Em&capo=0")
    state, found = comparison(phone, pusher)
    add_version(computer.cfg.overrides_file, "Oasis - Wonderwall", "key=G&capo=0")  # changed on the computer since
    push_all(phone, pusher, state, found)
    _, result = take_queued(computer, progress_lines=(events := []))
    assert result.exit_code == 0, result.output
    assert [e for e in events if e.get("event") == "unit"] == [
        {"event": "unit", "id": f"song/{song.key}", "outcome": "left", "why": sync.CHANGED_HERE}]
    assert load_overrides(computer.cfg.overrides_file).version == {override_key("Oasis - Wonderwall"): "key=G&capo=0"}


def push_document(phone, pusher, found, **change):
    """A push document of every difference, as the phone writes one, changed so."""
    from caracole.overrides import load_overrides
    from caracole.songbook import load_songbooks, songbooks_file

    overrides = load_overrides(phone.cfg.overrides_file)
    books = load_songbooks(songbooks_file(phone.cfg.library_dir))
    units = phone.units()
    take = [{"id": d.id, "expected": d.theirs.digest if d.theirs else None,
             "digest": units[d.id].digest if d.id in units else None,
             "unit": (sync.unit_document(phone.conn, phone.cfg, overrides, books, d.id) or {}).get("unit")}
            for d in found]
    return {"format": sync.FORMAT, "from": sync.own_id(phone.conn), "name": "Phone", "caracole": "0.1.0",
            "at": NOW, "units": {u.id: {"label": u.label, "digest": u.digest} for u in units.values()},
            "take": take} | change


def test_a_push_is_refused_for_a_document_its_digest_isnt_a_file_never_sent_or_a_bad_id(pair):
    computer, phone, pusher, _ = pair
    song = phone.song()
    state, found = comparison(phone, pusher)
    me = sync.own_id(phone.conn)
    push, need = pusher.push_new(me, [])  # names no file: the sheet is never sent

    def send(push_id, doc, token="tok"):
        conn = http.client.HTTPConnection("127.0.0.1", int(pusher.address.rsplit(":", 1)[1]), timeout=30)
        try:
            conn.request("POST", f"/peer/push?push={push_id}", json.dumps(doc).encode(), {
                "Content-Type": JSON, "Accept": JSON, "X-Caracole-Form-Token": token})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    doc = push_document(phone, pusher, found)
    status, answer = send(push, doc)
    assert status == 400 and "never came" in answer["error"]
    other = push_document(phone, pusher, found)
    other["take"][0]["unit"]["names"]["album"] = "Pablo Honey"  # not what its digest says
    assert send(push, other)[1]["error"].endswith("its document isn't what its digest says.")
    assert send(push, doc, token="old") == (403, {"error": "Older than the server, or not from it. Read its form "
                                                           "token again and retry.", "reload": True})
    for bad in ("../" + push[3:], push.upper(), "", "f" * 16):
        assert send(bad, doc)[0] == 400, bad
    assert computer.app.queue.snapshot() == [] and not (
        computer.cfg.state_dir / "peer" / f"push-{push}" / peer_push.DOCUMENT).exists()

    push2, need2 = pusher.push_new(me, [sha(b"[Am]Creep")])
    assert need2 == [sha(b"[Am]Creep")]
    pusher.push_file(push2, need2[0], b"[Am]Creep")
    assert send(push2, doc)[0] == 200  # sent whole
    assert send(push2, doc)[1]["error"] == "That push is sent already."
    assert find_job(computer).song_key == f"peer-push:{me}" and song.key in json.dumps(doc)


def test_a_push_whose_songs_are_keyed_by_other_rules_is_refused_before_its_take_is_queued_and_never_taken(pair):
    from caracole import normalize

    from test_commands_peer import run

    computer, phone, pusher, rendered = pair
    phone.song()
    state, found = comparison(phone, pusher)
    me = sync.own_id(phone.conn)
    before = computer.units()
    push, _ = pusher.push_new(me, [sha(b"[Am]Creep")])
    pusher.push_file(push, sha(b"[Am]Creep"), b"[Am]Creep")
    other = push_document(phone, pusher, found, key_version=normalize.KEY_VERSION + 1)
    with pytest.raises(sync.PeerError) as refused:
        pusher.push(push, other)
    assert str(refused.value) == f"{pusher.address} answered 409: {sync.OTHER_KEYS}"
    folder = computer.cfg.state_dir / "peer" / f"push-{push}"
    assert computer.app.queue.snapshot() == [] and not (folder / peer_push.DOCUMENT).exists()

    # A push staged as sent all the same (by a caracole serve of before, say) is refused by its take, which takes
    # nothing of it.
    (folder / peer_push.DOCUMENT).write_text(json.dumps(other), encoding="utf-8")
    result = run(computer, "peer", "take", "--progress", "--", str(folder))
    assert result.exit_code == 1 and sync.OTHER_KEYS in result.output
    assert '"stage":"check","state":"failed"' in result.output
    assert computer.units() == before and rendered == [] and not (computer.cfg.state_dir / "backups").exists()

    # The push a caracole sends says the rules its songs are keyed by.
    push_all(phone, pusher, state, found)
    (sent,) = [p for p in pushes(computer.cfg) if (computer.cfg.state_dir / "peer" / p / peer_push.DOCUMENT).exists()]
    document = json.loads((computer.cfg.state_dir / "peer" / sent / peer_push.DOCUMENT).read_text(encoding="utf-8"))
    assert document["key_version"] == normalize.KEY_VERSION


class Failing:
    """A transport to the computer's caracole serve that answers as it does but for the paths of ``fails``, each a
    network that drops (``httpx.ConnectError``) or a status."""

    def __init__(self, app, **fails):
        self.app, self.fails, self.asked = app, fails, []

    def __call__(self, request):
        import httpx

        from caracole.web.app import Request

        path = request.url.path
        self.asked.append((request.method, path))
        failing = self.fails.get(path)
        if failing == "drops":
            raise httpx.ConnectError("the Wi-Fi dropped", request=request)
        if isinstance(failing, int):
            return httpx.Response(failing, json={"error": "Not now."})
        answer = WebApp.finish(self.app.handle(Request(request.method, request.url.raw_path.decode(),
                                                       dict(request.headers), request.content)))
        return httpx.Response(answer.status, headers=answer.headers, content=answer.body)


def test_a_push_that_fails_after_it_is_opened_is_dropped_there_and_its_error_is_the_one_said(pair):
    import httpx

    computer, phone, _, _ = pair
    phone.song(sheet=b"[Am]Creep, from the phone")
    failing = Failing(computer.app, **{peer_push.FILE_PATH: 503})
    with peer_push.Pusher("http://127.0.0.1:8737", transport=httpx.MockTransport(failing)) as pusher:
        state, found = comparison(phone, pusher)
        for _ in range(3):  # each push it opens goes as it fails: none holds a slot there
            with pytest.raises(sync.PeerError, match="answered 503"):
                push_all(phone, pusher, state, found)
            assert pushes(computer.cfg) == []
        assert ("POST", peer_push.DROP_PATH) in failing.asked

        # a drop that fails too (the server gone) never hides why the push failed
        failing.fails = {peer_push.FILE_PATH: "drops", peer_push.DROP_PATH: "drops"}
        with pytest.raises(sync.PeerError, match="stopped answering: the Wi-Fi dropped"):
            push_all(phone, pusher, state, found)
        (left,) = pushes(computer.cfg)  # left open: the next push of the phone's lets go of it
        failing.fails = {}
        pushed = push_all(phone, pusher, state, found)
        assert pushed.job and pushes(computer.cfg) != [left] and len(pushes(computer.cfg)) == 1


def test_a_push_of_songs_keyed_by_other_rules_refused_lets_go_of_what_it_opened(pair, monkeypatch):
    import types

    computer, phone, pusher, _ = pair
    phone.song()
    state, found = comparison(phone, pusher)
    monkeypatch.setattr(peer_push, "normalize", types.SimpleNamespace(KEY_VERSION=10 ** 6))  # the pusher's alone
    with pytest.raises(sync.PeerError, match=f"answered 409: {sync.OTHER_KEYS}"):
        push_all(phone, pusher, state, found)
    assert pushes(computer.cfg) == [] and computer.app.queue.snapshot() == []


def find_job(side):
    (job,) = side.app.queue.snapshot()
    return job


def test_a_second_push_while_the_first_waits_to_be_taken_is_refused_and_stays_open(pair):
    computer, phone, pusher, _ = pair
    phone.song()
    state, found = comparison(phone, pusher)
    first = push_all(phone, pusher, state, found)
    with pytest.raises(sync.PeerError, match="being taken already"):
        push_all(phone, pusher, state, found)
    assert [job.id for job in computer.app.queue.snapshot()] == [first.job]
    (waiting,) = pushes(computer.cfg)  # the first, whose take waits: the second, refused, was dropped
    assert (computer.cfg.state_dir / "peer" / waiting / peer_push.DOCUMENT).exists()

    # nor can its sender drop the first, whose take is queued
    assert not pusher.push_drop(waiting.removeprefix("push-"), sync.own_id(phone.conn))
    assert pushes(computer.cfg) == [waiting]


def test_a_take_is_given_a_push_of_this_state_folder_alone_and_deletes_no_other(pair, tmp_path):
    from test_commands_peer import run

    computer, phone, pusher, _ = pair
    elsewhere = tmp_path / "elsewhere" / "push-0123456789abcdef"
    elsewhere.mkdir(parents=True)
    (elsewhere / peer_push.DOCUMENT).write_text("{}", encoding="utf-8")
    for given in (str(elsewhere), str(computer.cfg.state_dir), "push-0123456789abcdef",
                  str(computer.cfg.state_dir / "peer" / "push-0123456789ABCDEF")):
        result = run(computer, "peer", "take", "--", given)
        assert result.exit_code == 2, (given, result.output)
    assert elsewhere.is_dir()

    opened = pusher.push_new(sync.make_id(phone.conn), [])[0]  # open, never sent: no take of it
    result = run(computer, "peer", "take", "--", str(computer.cfg.state_dir / "peer" / f"push-{opened}"))
    assert result.exit_code == 1 and "That push is gone" in result.output
    assert pushes(computer.cfg) == [f"push-{opened}"]


def test_a_takes_progress_is_its_jobs_stages_and_units(cfg):
    from caracole.get import progress_line

    lines = [progress_line({"stage": "check", "state": "running", "detail": ""}),
             progress_line({"stage": "check", "state": "done", "detail": "2 changes from Phone"}),
             progress_line({"stage": "take", "state": "running", "detail": ""}),
             progress_line({"event": "unit", "id": "song/a/b", "outcome": "taken", "why": ""}),
             progress_line({"event": "unit", "id": "song/c/d", "outcome": "left", "why": "changed here since"}),
             progress_line({"stage": "take", "state": "done", "detail": "took 1, left 1"}),
             "From Phone: Took 1 change."]

    def runner(args, emit):
        for line in lines:
            emit(line)
        return 0

    queue = JobQueue(runner)
    job, _ = queue.submit("Changes from Phone", "peer-push:" + PHONE,
                          [("Taking 2 changes", ("peer", "take", "--progress", "--", "/x/push-" + "0" * 16))],
                          display="Changes from Phone", join=False)
    assert [(s["name"], s["state"]) for s in job.as_json()["steps"]] == [
        ("check", "waiting"), ("take", "waiting"), ("render", "waiting"), ("agree", "waiting")]
    queue.run_pending()
    done = queue.job(job.id).as_json()
    assert [(s["name"], s["state"]) for s in done["steps"]] == [
        ("check", "done"), ("take", "done"), ("render", "skipped"), ("agree", "skipped")]
    assert done["units"] == [["song/a/b", "taken", ""], ["song/c/d", "left", "changed here since"]]
    assert done["commands"][0]["state"] == "done"
    assert queue.job(job.id).steps[0].output == ["From Phone: Took 1 change."]


def entry(unit_id, words=0, files=()):
    """A unit a push gives, as push_units makes one, its document ``words`` characters long."""
    return {"id": unit_id, "expected": None, "digest": sha(unit_id.encode()),
            "unit": None if words is None else {"words": "x" * words, "versions": [{"files": [
                {"name": f"f-{n}", "sha256": f, "kept_rank": 0} for n, f in enumerate(files)]}]}}


HEADER = {"format": sync.FORMAT, "from": PHONE, "name": "Phone", "caracole": "0.1.0", "key_version": 1, "at": NOW,
          "units": {}, "take": []}


def test_a_give_is_cut_into_pushes_each_within_the_other_sides_limits_a_song_with_its_tombstone():
    # 700 songs of some 24 KB of document each: 16 MiB passed, as a first sync of a whole library passes it.
    take = [entry(f"song/band/song-{n}", 24_000) for n in range(700)]
    take.insert(350, entry("removed/band/song-349", None))  # its tombstone beside a song of that key
    pushes, left = peer_push._cut(HEADER, take, {}, {}, PHONE)
    assert left == [] and len(pushes) == 2
    assert [e["id"] for batch in pushes for e in batch] == [e["id"] for e in take]  # in order, each once
    for batch in pushes:
        assert len(peer_push._json({**HEADER, "take": batch})) <= peer_push.DOCUMENT_MAX
        assert ("song/band/song-349" in {e["id"] for e in batch}) == ("removed/band/song-349" in
                                                                       {e["id"] for e in batch})
    # a push is as full as it can be: one more entry and its document would pass the limit
    first = pushes[0]
    more = pushes[1][0]
    assert len(peer_push._json({**HEADER, "take": [*first, more]})) > peer_push.DOCUMENT_MAX


def test_a_unit_that_alone_passes_what_a_push_carries_is_left_with_why():
    big, many = sha(b"big"), [sha(str(n).encode()) for n in range(3)]
    take = [entry("song/a/too-long", peer_push.DOCUMENT_MAX), entry("song/b/heavy", 10, [big]),
            entry("song/c/one", 10, many[:1]), entry("song/d/two", 10, many[1:2]), entry("song/e/three", 10, many[2:])]
    sizes = {big: peer_push.PUSH_MAX + 1} | {f: peer_push.PUSH_MAX // 2 + 1 for f in many}
    files_of = {e["id"]: {f["sha256"] for v in e["unit"]["versions"] for f in v["files"]} for e in take}
    pushes, left = peer_push._cut(HEADER, take, files_of, sizes, PHONE)
    assert left == [("song/a/too-long", peer_push.TOO_LONG), ("song/b/heavy", peer_push.TOO_HEAVY)]
    assert [[e["id"] for e in batch] for batch in pushes] == [["song/c/one"], ["song/d/two"], ["song/e/three"]]


def test_a_push_new_naming_more_files_than_it_takes_is_cut_too():
    take = [entry(f"song/a/s-{n}", 10, [sha(f"{n}-{k}".encode()) for k in range(5)]) for n in range(6)]
    files_of = {e["id"]: {f["sha256"] for v in e["unit"]["versions"] for f in v["files"]} for e in take}
    pushes, left = peer_push._cut(HEADER, take, files_of, {}, PHONE, new_max=1000)  # some 13 files named a push/new
    assert left == [] and [len(batch) for batch in pushes] == [2, 2, 2]
    for batch in pushes:
        named = sorted(set().union(*(files_of[e["id"]] for e in batch)))
        assert len(peer_push._json({"format": sync.FORMAT, "from": PHONE, "files": named})) <= 1000


def test_an_interrupt_after_a_push_is_opened_lets_go_of_it_there_then_goes_on(pair, monkeypatch):
    # Ctrl-C while a push's files go: the push is dropped there at once, and the interrupt is never swallowed.
    computer, phone, pusher, _ = pair
    phone.song(sheet=b"[Am]Creep, from the phone")
    state, found = comparison(phone, pusher)
    dropped = []
    drop = pusher.push_drop
    monkeypatch.setattr(pusher, "push_file", lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    monkeypatch.setattr(pusher, "push_drop", lambda push, sender: dropped.append(push) or drop(push, sender))
    with pytest.raises(KeyboardInterrupt):
        push_all(phone, pusher, state, found)
    assert len(dropped) == 1 and pushes(computer.cfg) == []


def test_a_drop_is_asked_once_within_a_few_seconds_never_after_reading_the_state_again(monkeypatch):
    import httpx

    asked = []

    def handler(request):
        asked.append((request.method, request.url.path, request.extensions.get("timeout")))
        return httpx.Response(403, json={"error": "Older than the server.", "reload": True})

    with peer_push.Pusher("http://127.0.0.1:8737", transport=httpx.MockTransport(handler)) as pusher:
        pusher.token = "tok"
        assert pusher.push_drop("0123456789abcdef", PHONE) is False
    ((method, path, timeout),) = asked  # no state read for a fresh token, no second ask
    assert (method, path) == ("POST", peer_push.DROP_PATH)
    assert set(timeout.values()) == {peer_push.DROP_TIMEOUT} and peer_push.DROP_TIMEOUT <= 5


def test_a_take_without_progress_says_each_unit_it_took_a_removal_once_as_one(pair):
    """A push holding a removal (the song gone on the phone, its tombstone with it): ``caracole peer take`` by hand
    says it once, as a removal, as the phone's Journal says it (commands/peer.py's done_lines)."""
    from caracole.removal import plan_removal, remove_song

    from test_commands_peer import run

    computer, phone, pusher, _ = pair
    creep = phone.song("Radiohead", "Creep")
    gone = phone.song("Oasis", "Wonderwall", sheet=b"[Em]Wonderwall", version=None)
    remove_song(phone.conn, phone.cfg, plan_removal(phone.conn, phone.cfg, gone))
    computer.song("Oasis", "Wonderwall", sheet=b"[Em]Wonderwall", version=None)
    state, found = comparison(phone, pusher)
    push_all(phone, pusher, state, found)
    (job,) = computer.app.queue.snapshot()
    (step,) = job.steps
    result = run(computer, *[a for a in step.args if a != "--progress"])
    assert result.exit_code == 0, result.output
    said = sorted(line.strip() for line in result.output.splitlines() if line.startswith("  Took "))
    assert said == ["Took Oasis - Wonderwall (removed)", f"Took {creep.display}"], result.output
