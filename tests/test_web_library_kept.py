"""caracole serve keeps the library page's data between requests (web/library_kept.py), and builds it again only once
something it reads has changed: the page served is the page built afresh, byte for byte, with the requests of now."""

from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime

import pytest
from typer.testing import CliRunner

from caracole.cli import build_app
from caracole.library import song_dir, write_atomic
from caracole.library_page import WebControls, build_library_page
from caracole.overrides import add_ignore, load_overrides
from caracole.songbook import FOLDER, make_songbook, songbooks_file
from caracole.songs import update_song
from caracole.web.app import Request, WebApp
from caracole.web.jobs import JobQueue, lookup_steps
from caracole.web.library_kept import KEPT_SECONDS, KeptLibrary, fingerprint

from conftest import add_song
from test_keys import keep_sheet

HOST = "localhost:8737"
ALLOWED = frozenset({"localhost", "127.0.0.1", "::1"})
JSON_BLOCK = re.compile(r'<script type="application/json" id="songs">(.*?)</script>', re.S)


class Clock:
    """The kept page's clock, moved by hand."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def queue():
    return JobQueue(lambda args, emit: 0, limit=3)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def app(cfg, queue, clock):
    app = WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")
    app.library = KeptLibrary(clock=clock)
    return app


@pytest.fixture
def builds(monkeypatch):
    """How many times the page's data was built: its songs' cards (``song_cards``) counted."""
    from caracole import library_page

    calls = []
    real = library_page.song_cards

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(library_page, "song_cards", counted)
    return lambda: len(calls)


@pytest.fixture
def library(conn, cfg):
    """30 songs, the first found with its sheet; a songbook, Campfire, whose folder holds its ChordPro file."""
    songs = [add_song(conn, f"Artist {n}", f"Song {n}") for n in range(30)]
    keep_sheet(conn, cfg, songs[0], raw={"tonality_name": "Am"})
    update_song(conn, songs[0].id, status="found")
    make_songbook(songbooks_file(cfg.library_dir), "Campfire", ["Artist 0 - Song 0", "Artist 1 - Song 1"])
    write_atomic(cfg.library_dir / FOLDER / "Campfire" / "songbook.cho", b"{title: Song 0}\n")
    return songs


def get(app, path="/"):
    return app.handle(Request("GET", path, {"host": HOST}))


def data_of(response) -> dict:
    return json.loads(JSON_BLOCK.search(response.body.decode("utf-8")).group(1))


def card(response, song_id: int) -> dict:
    return next(c for c in data_of(response)["songs"] if c["id"] == song_id)


def moved(before: tuple, after: tuple) -> set[str]:
    """The parts of the fingerprint a write moved."""
    return {name for (name, a), (_, b) in zip(before, after, strict=True) if a != b}


def test_a_kept_page_is_byte_for_byte_the_page_built_afresh(app, conn, cfg, library, builds):
    from caracole.web.alphatab import available

    first = get(app)
    second = get(app)
    assert first.status == second.status == 200 and builds() == 1
    assert second.body == first.body
    generated = datetime.fromisoformat(data_of(first)["generated"].replace("Z", "+00:00"))
    controls = WebControls("tok", guitar=available(cfg.alphatab_dir), badge=app.library_name.badge, sync="tab",
                           lyrics_search=True, page=data_of(first)["server"]["page"])
    afresh = build_library_page(conn, cfg, load_overrides(cfg.overrides_file), generated, controls=controls)
    assert second.body.decode("utf-8") == afresh


def test_a_kept_page_says_the_requests_of_now(app, conn, cfg, library, builds):
    # Review Focus 3: the data is kept, never its requests; a request queued after it was built is on the next page.
    song = library[2]
    first = data_of(get(app))
    assert first["server"]["busy"] == [] and first["server"]["jobs"] == []
    job, _ = app.submit(f"Fetch {song.display}", song.key, lookup_steps(song.artist, song.title), fetching=True,
                        display=song.display)
    second = data_of(get(app))
    assert builds() == 1
    assert second["server"]["busy"] == [song.id] and second["server"]["active"] == 1
    assert [view["id"] for view in second["server"]["jobs"]] == [job.id]
    app.queue.run_pending()  # it ends: what it wrote is read again, and no request is left on the page
    third = data_of(get(app))
    assert builds() == 2 and third["server"]["busy"] == [] and third["server"]["jobs"] == []


def cli_config(cfg, tmp_path):
    config = tmp_path / "caracole.toml"
    config.write_text(f'library_dir = "{cfg.library_dir}"\nstate_dir = "{cfg.state_dir}"\n'
                      f'cache_dir = "{cfg.cache_dir}"\nmusic_dir = "{cfg.music_dir}"\n', encoding="utf-8")
    return config


def a_write(write, app, conn, cfg, songs, clock, tmp_path):
    """One write of each kind, by the path that makes it: what moves in the fingerprint, and how the page shows it
    (a function of the second page's response, true once it shows)."""
    if write == "database":  # another caracole's write to the database alone: a song found
        from caracole import db

        other = db.connect(cfg.db_path)
        try:
            update_song(other, songs[1].id, status="found")
        finally:
            other.close()
        return {"database"}, lambda page: card(page, songs[1].id)["status"] == "found"
    if write == "command":  # a terminal's `caracole add`: a song in the database (and wanted.txt, which no page
        # reads), and the info.json of the song with a sheet, which the pages it writes give it
        result = CliRunner().invoke(build_app(), ["--config", str(cli_config(cfg, tmp_path)), "add", "Artist 99",
                                                  "Song 99"])
        assert result.exit_code == 0, result.output
        return {"database", "folders"}, lambda page: any(c["title"] == "Song 99" for c in data_of(page)["songs"])
    if write == "queue":  # a request of serve's own queue ends (its command wrote nothing here)
        song = songs[3]
        app.submit(f"Fetch {song.display}", song.key, lookup_steps(song.artist, song.title), fetching=True)
        app.queue.run_pending()
        return {"ended"}, None
    if write == "folder":  # a file appears in a song's folder, as Syncthing or a render puts one there
        write_atomic(song_dir(cfg.library_dir, songs[0]) / "lyrics.txt", b"Words go here\n")
        return {"folders"}, lambda page: "lyrics.txt" in json.dumps(card(page, songs[0].id))
    if write == "overrides":  # overrides.toml edited: a song ignored
        add_ignore(cfg.overrides_file, songs[4].display)
        return {"overrides"}, lambda page: card(page, songs[4].id)["status"] == "ignored"
    if write == "songbooks":  # songbooks.toml edited: a songbook made
        make_songbook(songbooks_file(cfg.library_dir), "Road trip", ["Artist 5 - Song 5"])
        return {"songbooks"}, lambda page: [b["name"] for b in data_of(page)["songbooks"]["books"]] == [
            "Campfire", "Road trip"]
    if write == "songbook_folder":  # a songbook's folder written: its PDF
        write_atomic(cfg.library_dir / FOLDER / "Campfire" / "songbook.pdf", b"%PDF-1.4\n")
        return {"songbook folders"}, lambda page: "songbook.pdf" in [
            f["name"] for f in data_of(page)["songbooks"]["books"][0]["files"]]
    if write == "icons":  # a site's icon fetched
        from caracole import icons
        from helpers.icon_files import png

        icons.keep_icon(cfg.cache_dir, "ug", icons.sanitize(png(32)))
        return {"icons"}, lambda page: "src" in data_of(page)["icons"]["ug"]
    assert write == "time"  # nothing written: the kept page is too old
    clock.now += KEPT_SECONDS + 1
    return set(), None


@pytest.mark.parametrize("write", ["database", "command", "queue", "folder", "overrides", "songbooks", "songbook_folder",
                                   "icons", "time"])
def test_each_kind_of_write_builds_the_page_again(app, conn, cfg, library, builds, clock, tmp_path, write):
    first = get(app)
    before = fingerprint(cfg, app.queue.ended)
    signal, shows = a_write(write, app, conn, cfg, library, clock, tmp_path)
    assert moved(before, fingerprint(cfg, app.queue.ended)) == signal  # the write moves its own signal alone
    written = builds()  # 1, and `caracole add`'s own index.html (todo.write_pages)
    second = get(app)
    assert builds() == written + 1
    if shows is not None:
        assert not shows(first) and shows(second)
    assert get(app).body == second.body and builds() == written + 1  # and then it is kept again


def test_nothing_changed_builds_nothing_for_five_minutes(app, library, builds, clock):
    get(app)
    clock.now += KEPT_SECONDS - 1
    get(app)
    assert builds() == 1
    clock.now += 2  # 301 s after it was built
    get(app)
    assert builds() == 2


def test_the_servers_own_reads_move_nothing(app, conn, library, builds):
    # caracole serve alone: each request opens the database and closes it, which makes SQLite's WAL file anew, empty.
    conn.close()
    for _ in range(3):
        assert get(app).status == 200
    assert builds() == 1


def test_two_requests_at_once_build_once(app, library, builds, monkeypatch):
    # Review Focus 4: the second request comes while the first builds; it waits for that build and takes it.
    from caracole import library_page

    counted = library_page.song_cards
    second_asks = threading.Event()

    def slow(*args, **kwargs):
        assert second_asks.wait(10)
        threading.Event().wait(0.2)  # the second request is waiting for the build by now
        return counted(*args, **kwargs)

    monkeypatch.setattr(library_page, "song_cards", slow)
    real_kept = app.library.kept
    asked = []

    def kept(*args, **kwargs):
        asked.append(1)
        if len(asked) == 2:
            second_asks.set()
        return real_kept(*args, **kwargs)

    monkeypatch.setattr(app.library, "kept", kept)
    bodies: list[bytes] = []
    threads = [threading.Thread(target=lambda: bodies.append(get(app).body)) for _ in range(2)]
    threads[0].start()
    while not asked:
        threading.Event().wait(0.01)
    threads[1].start()
    for t in threads:
        t.join(20)
    assert builds() == 1
    assert len(bodies) == 2 and bodies[0] == bodies[1]
    assert bodies[0].endswith(b"</html>\n") and JSON_BLOCK.search(bodies[0].decode("utf-8"))


def test_a_build_that_fails_keeps_nothing(app, library, builds, monkeypatch):
    from caracole import library_page

    counted = library_page.song_cards

    def broken(*args, **kwargs):
        raise OSError("the library went away")

    monkeypatch.setattr(library_page, "song_cards", broken)
    assert get(app).status == 503  # the database can't be read, as app.db() says of an OSError
    monkeypatch.setattr(library_page, "song_cards", counted)
    assert get(app).status == 200 and get(app).status == 200 and builds() == 1


def test_the_log_line_says_kept(app, library, caplog):
    caplog.set_level(logging.INFO, logger="caracole.page_log")
    get(app)
    get(app)
    first, second = [r.getMessage() for r in caplog.records if r.name == "caracole.page_log"]
    assert not first.endswith("(kept)") and second.endswith(" s (kept)")
    held = re.compile(r": (.*); database ")
    assert held.search(first).group(1) == held.search(second).group(1) == (
        "30 songs (1 found, 29 wanted, 0 ignored; 0 in review), 1 songbook")


def test_forget_drops_the_kept_page(app, library, builds):
    get(app)
    app.library.forget()
    get(app)
    assert builds() == 2



@pytest.mark.parametrize("write", ["overrides", "review"])
def test_a_write_while_the_route_reads_before_its_build_builds_the_next_page_again(app, conn, cfg, library, builds,
                                                                                    monkeypatch, write):
    # The route reads overrides.toml, then each song's review state (``held``), before it builds: a write landing
    # just after one of those reads is in no page of this request, so the fingerprint it keeps the page under must be
    # the one of before them, and the next request builds again and shows it.
    from caracole import db
    from caracole.web import library_routes

    song = library[6]
    done = []

    def once():
        if done:
            return
        done.append(1)
        if write == "overrides":
            add_ignore(cfg.overrides_file, song.display)
        else:
            other = db.connect(cfg.db_path)
            try:
                update_song(other, song.id, match_decision="review", review=True)
            finally:
                other.close()

    if write == "overrides":
        read = app.overrides

        def overrides(*args, **kwargs):
            loaded = read(*args, **kwargs)
            once()  # overrides.toml written just after the route read it
            return loaded

        monkeypatch.setattr(app, "overrides", overrides)
    else:
        real = library_routes.review_first

        def review_first(s, overrides):
            once()  # the song's review state written as the route reads each song's
            return real(s, overrides)

        monkeypatch.setattr(library_routes, "review_first", review_first)
    first = card(get(app), song.id)
    assert first["status"] != "ignored" and first["fetchable"] is True
    second = card(get(app), song.id)
    assert builds() == 2
    if write == "overrides":
        assert second["status"] == "ignored"
    else:
        assert second["fetchable"] is False
