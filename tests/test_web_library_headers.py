"""The library page's headers on caracole serve (library_routes.py): the page alone may be kept by the browser
(``private, no-cache``), with a strong ETag of its bytes and a 304 for a page asked again unchanged, and it says its
token (``server.page``), which ``/jobs.json?page=1`` says too, so that a page shown from a cache can tell it is old."""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from caracole import db
from caracole.songs import update_song
from caracole.web.app import Request, WebApp
from caracole.web.jobs import JobQueue, lookup_steps
from caracole.web.library_kept import page_token
from caracole.web.library_routes import LIBRARY_CACHE

from conftest import add_song

HOST = "localhost:8737"
ALLOWED = frozenset({"localhost", "127.0.0.1", "::1"})
JSON_BLOCK = re.compile(r'<script type="application/json" id="songs">(.*?)</script>', re.S)
SCRIPT = {"accept": "application/json", "sec-fetch-site": "same-origin", "x-caracole-form-token": "tok"}


@pytest.fixture
def app(cfg):
    return WebApp(cfg, JobQueue(lambda args, emit: 0, limit=3), allowed=ALLOWED, csrf="tok")


@pytest.fixture
def songs(conn):
    return [add_song(conn, "Radiohead", "Creep"), add_song(conn, "Muse", "Hysteria")]


def get(app, path="/", method="GET", **headers):
    return app.handle(Request(method, path, {"host": HOST, **headers}))


def header(response, name):
    values = [v for k, v in response.headers if k.lower() == name.lower()]
    return values[0] if values else None


def token_of_page(response) -> str:
    return json.loads(JSON_BLOCK.search(response.body.decode("utf-8")).group(1))["server"]["page"]


def token_of_jobs(app) -> str:
    response = get(app, "/jobs.json?page=1", **SCRIPT)
    assert response.status == 200
    answer = json.loads(response.body)
    assert list(answer) == ["active", "jobs", "page"]
    return answer["page"]


def test_the_library_page_alone_may_be_kept_by_the_browser(app, conn, cfg, songs):
    from caracole.library import song_dir
    from helpers.rendered import rendered_song

    sheet = rendered_song(conn, cfg)
    written = "/" + str((song_dir(cfg.library_dir, sheet) / "sheet.html").relative_to(cfg.library_dir))
    assert get(app, written).status == 200
    assert LIBRARY_CACHE == "private, no-cache"
    for path in ("/", "/index.html"):
        page = get(app, path)
        assert page.status == 200
        assert [v for k, v in page.headers if k == "Cache-Control"] == ["private, no-cache"]  # one, and exactly so
        tag = header(page, "ETag")
        assert re.fullmatch(r'"[0-9a-f]{32}"', tag)
        assert tag == f'"{hashlib.sha256(page.body).hexdigest()[:32]}"'
        # its order: the page's own headers, then every answer's (the phone's App the same: the vector's)
        assert [k for k, _ in page.headers][:4] == ["Content-Type", "Content-Security-Policy", "Cache-Control", "ETag"]
    # Every other answer keeps no-store: a script's reads, another page, a sheet caracole wrote (in its sandbox), the
    # Guitar Pro page's route, the offline page, a peer's read, the icon, nothing at all.
    for other, headers in (("/jobs.json", SCRIPT), ("/requests.json", SCRIPT), ("/api/jobs", {}),
                           ("/review?song=1", {}), ("/lookup", {}), (written, {}), ("/guitar?file=x", {}),
                           ("/offline/index.html", {}), ("/api/peer/state", {"sec-fetch-site": "same-origin"}),
                           ("/favicon.ico", {}), ("/nowhere", {})):
        answer = get(app, other, **headers)
        assert header(answer, "Cache-Control") == "no-store", other
        assert header(answer, "ETag") is None, other
        # a page's validator never makes another answer a 304
        assert get(app, other, **headers, **{"if-none-match": "*"}).status != 304, other


def test_a_matching_if_none_match_is_a_304_with_no_body(app, songs):
    page = get(app)
    tag = header(page, "ETag")
    for asked in (tag, f'W/{tag}', f'"0", {tag}', "*"):
        for method in ("GET", "HEAD"):
            again = get(app, method=method, **{"if-none-match": asked})
            assert again.status == 304, (asked, method)
            assert again.body == b""
            assert header(again, "Cache-Control") == "private, no-cache" and header(again, "ETag") == tag
            assert header(again, "Content-Type") is None
            assert [k for k, _ in again.headers][:2] == ["Cache-Control", "ETag"]
    for asked in ('"0"', tag.strip('"'), f'"{tag}"', ""):  # another, unquoted, quoted twice, empty: the page
        assert get(app, **{"if-none-match": asked}).body == page.body, asked


def test_a_page_whose_bytes_differ_is_never_a_304(app, conn, songs, cfg):
    # The page's per-request part (the requests of now, the form token) is in its bytes, and so in its ETag.
    first = get(app)
    tag = header(first, "ETag")
    song = songs[0]
    app.submit(f"Fetch {song.display}", song.key, lookup_steps(song.artist, song.title), fetching=True,
               display=song.display)
    busy = get(app, **{"if-none-match": tag})
    assert busy.status == 200 and header(busy, "ETag") != tag
    restarted = WebApp(cfg, JobQueue(lambda args, emit: 0, limit=3), allowed=ALLOWED, csrf="another")
    restarted.library = app.library  # the data kept, as before: only the form token differs
    assert get(restarted, **{"if-none-match": header(busy, "ETag")}).status == 200


def test_the_page_and_jobs_json_say_one_token_until_something_changes(app, conn, cfg, songs):
    page = get(app)
    token = token_of_page(page)
    assert re.fullmatch(r"[0-9a-f]{16}", token)
    assert token_of_jobs(app) == token and token_of_page(get(app)) == token
    # A request queued: both move, and agree again.
    song = songs[0]
    app.submit(f"Fetch {song.display}", song.key, lookup_steps(song.artist, song.title), fetching=True,
               display=song.display)
    queued = token_of_jobs(app)
    assert queued != token and token_of_page(get(app)) == queued
    # A database write (another caracole's): both move.
    other = db.connect(cfg.db_path)
    try:
        update_song(other, songs[1].id, status="found")
    finally:
        other.close()
    written = token_of_jobs(app)
    assert written not in (token, queued) and token_of_page(get(app)) == written
    # /jobs.json without ?page=1 says no token
    assert "page" not in json.loads(get(app, "/jobs.json", **SCRIPT).body)


def test_the_token_is_the_fingerprints_and_the_queues_changes():
    fingerprint = (("database", (1, 2, 3)), ("ended", 0))
    token = page_token(fingerprint, 4)
    assert token == hashlib.sha256(repr((fingerprint, 4)).encode("utf-8")).hexdigest()[:16]
    assert page_token(fingerprint, 5) != token and page_token((("ended", 1),), 4) != token
