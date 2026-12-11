"""caracole/get.py: one song looked up now, its sheet readable before anything else is asked.

Every site is a fake behind ``httpx.MockTransport``, reached through
``caracole.commands._common.transport_for``: Ultimate Guitar's tab pages,
LRCLIB's ``/api/get``, LaCuerda's artist and version pages. chordpro is a fake
runner that writes a dummy PDF.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from helpers.megalobiz_site import FakeMegalobiz, record
from helpers.ug_pages import make_tab_page_html, version_dict

from caracole import db
from caracole.commands import _common
from caracole.config import load_config
from caracole.health import get_state, record_block
from caracole.overrides import load_overrides, tab_id_from_url
from caracole.songs import find_song, get_song, list_songs, update_song
from caracole.ug.index import mark_built, upsert_rows

TAB = "https://tabs.ultimate-guitar.com/tab/"
NOW = datetime(2026, 10, 19, 12, 0, tzinfo=UTC)
LINES = [
    "walking down the river road tonight", "counting every lantern on the shore",
    "the wind is singing softly in the pines", "and nobody remembers what we were",
    "hold the silver morning in your hands", "every window glowing like a promise",
    "we kept the summer folded in a letter", "until the rain forgot to say goodbye",
]
LACUERDA = Path(__file__).parent / "fixtures" / "lacuerda"


def sheet(tag: str, lines) -> str:
    rows = ["[Intro]", tag, ""]
    for line in lines:
        rows += ["[tab][ch]Am[/ch]       [ch]F[/ch]       [ch]C[/ch]", f"{line}[/tab]"]
    return "\r\n".join(rows)


class Sites:
    """Every site caracole asks, by URL; LRCLIB by artist and title. Every request is recorded."""

    def __init__(self):
        self.pages: dict[str, tuple[int, str]] = {}
        self.lyrics: dict[tuple[str, str], str] = {}
        self.lrclib_records: dict[int, str] = {}  # /api/get/{id}: a record's plain lyrics by its id
        self.megalobiz = FakeMegalobiz()  # with no record: a search finds nothing
        self.requests: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        if request.url.host == "lrclib.net":
            key = (request.url.params.get("artist_name"), request.url.params.get("track_name"))
            if request.url.path == "/api/get" and key in self.lyrics:
                record = {"id": 7, "trackName": key[1], "artistName": key[0], "albumName": "", "duration": 200.0,
                          "instrumental": False, "plainLyrics": self.lyrics[key], "syncedLyrics": None}
                return httpx.Response(200, json=record)
            if request.url.path == "/api/search":
                return httpx.Response(200, json=[])
            picked = request.url.path.removeprefix("/api/get/")
            if picked.isdigit() and int(picked) in self.lrclib_records:
                record = {"id": int(picked), "trackName": "Creep", "artistName": "Radiohead", "albumName": "",
                          "duration": 200.0, "instrumental": False, "plainLyrics": self.lrclib_records[int(picked)],
                          "syncedLyrics": None}
                return httpx.Response(200, json=record)
            return httpx.Response(404, json={"name": "TrackNotFound"})
        if request.url.host == "api.megalobiz.com":
            return self.megalobiz.handler(request)
        status, body = self.pages.get(url, (404, "<html><title>Oops! We couldn't find that page.</title></html>"))
        return httpx.Response(status, text=body)

    def ug(self) -> list[str]:
        return [u for u in self.requests if "ultimate-guitar.com" in u]

    def lrclib(self) -> list[str]:
        return [u for u in self.requests if "lrclib.net" in u]

    def megalobiz_asked(self) -> list[str]:
        return [u for u in self.requests if "megalobiz.com" in u]


@pytest.fixture
def sites(monkeypatch) -> Sites:
    s = Sites()
    monkeypatch.setattr(_common, "transport_for", lambda provider: httpx.MockTransport(s.handler))
    monkeypatch.setattr(_common, "sleep", lambda seconds: None)
    return s


def write_cfg(tmp_path: Path, extra: str = ""):
    providers = "".join(f"[providers.{p}]\ndelay = [0, 0]\nlookup_delay = [0, 0]\n{extra if p == 'ug' else ''}"
                        for p in ("ug", "lrclib", "megalobiz", "lacuerda", "gtptabs", "harptabs",
                                  "gametabs", "ireal"))
    path = tmp_path / "caracole.toml"
    path.write_text(f'data_dir = "{tmp_path}"\n{providers}', encoding="utf-8")
    return load_config(path, env={"HOME": str(tmp_path / "home")})


@pytest.fixture
def cfg(tmp_path):
    return write_cfg(tmp_path)


def creep_tab(tab_id: int, *, rating: float, votes: int = 50, artist="Radiohead", song="Creep", kind="chords"):
    slug = f"{artist.lower().replace(' ', '-')}/{song.lower().replace(' ', '-')}"
    return version_dict(tab_id, song=song, artist=artist, rating=rating, votes=votes,
                        type={"chords": "Chords", "tabs": "Tabs"}[kind], tab_url=f"{TAB}{slug}-{kind}-{tab_id}")


def serve_creep(sites: Sites, conn) -> None:
    """Radiohead's Creep in the index and on UG: 101, the best rated, charts a verse; 102 and 103 the song."""
    tabs = [creep_tab(101, rating=4.9, votes=100), creep_tab(102, rating=4.6), creep_tab(103, rating=4.2)]
    texts = {101: LINES[:2], 102: LINES, 103: LINES}
    for tab in tabs:
        others = [t for t in tabs if t is not tab]
        sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, others, content=sheet(f"sheet {tab['id']}",
                                                                                            texts[tab["id"]])))
    upsert_rows(conn, [(t["id"], "radiohead", "creep", "chords", t["tab_url"].removeprefix(TAB)) for t in tabs],
                "1", NOW)
    mark_built(conn, NOW)
    sites.lyrics[("Radiohead", "Creep")] = "\n".join(LINES)


class Progress:
    """What a lookup reports, with the UG requests sent when the sheet became readable."""

    def __init__(self, sites: Sites | None = None):
        self.sites = sites
        self.events: list[tuple] = []
        self.said: list[tuple[str, str, str]] = []  # every stage event with its detail
        self.readable_after: int | None = None

    def stage(self, name, state, detail=""):
        self.events.append(("stage", name, state))
        self.said.append((name, state, detail))

    def readable(self, files, seconds):
        self.events.append(("readable", dict(files)))
        if self.sites is not None and self.readable_after is None:
            self.readable_after = len(self.sites.ug())

    def states(self) -> dict[str, str]:
        out = {}
        for event in self.events:
            if event[0] == "stage":
                out[event[1]] = event[2]
        return out


class FakeRunner:
    """chordpro: writes a dummy PDF where it is told to, or fails on a sheet that holds ``fail``."""

    def __init__(self, fail: str | None = None):
        self.calls = 0
        self.fail = fail

    def __call__(self, cmd, **kwargs):
        self.calls += 1
        if self.fail is not None and self.fail in Path(cmd[-1]).read_text(encoding="utf-8"):
            return subprocess.CompletedProcess(cmd, 2, stdout="", stderr="chordpro: aborted\n")
        out = next(a.split("=", 1)[1] for a in cmd if a.startswith("--output="))
        Path(out).write_bytes(b"%PDF-1.4 fake")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")


def look_up(cfg, *, sites=None, runner=None, **request):
    from caracole.get import LookupRequest, look_up as run

    progress = Progress(sites)
    result = run(cfg, LookupRequest(**request), progress, runner=runner or FakeRunner(), now=NOW)
    return result, progress


@pytest.fixture
def conn(cfg):
    c = db.connect(cfg.db_path)
    yield c
    c.close()


def folder(cfg, artist, title) -> Path:
    return cfg.library_dir / artist / title


# --- the sheet first --------------------------------------------------------------------------------


def test_the_sheet_is_readable_after_one_ug_request_and_the_rest_fills_in_after(cfg, conn, sites):
    serve_creep(sites, conn)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    # One page lists every version and its rating: the best rated is kept at once, readable.
    assert progress.readable_after == 1
    first = next(e for e in progress.events if e[0] == "readable")
    assert first[1]["sheet"] == "Radiohead/Creep/sheet.txt"
    order = list(dict.fromkeys(e[1] for e in progress.events if e[0] == "stage" and e[2] == "running"))
    assert order == ["song", "match", "sheet", "pdf", "lyrics", "ug", "lacuerda", "gtptabs", "harptabs", "gametabs",
                     "pages", "songbooks"]
    assert progress.events.index(first) < progress.events.index(("stage", "lyrics", "running"))
    # Then the lyrics, and with them the sheets are scored: 102 charts the whole song.
    assert "sheet 102" in (folder(cfg, "Radiohead", "Creep") / "sheet.txt").read_text(encoding="utf-8")
    assert (folder(cfg, "Radiohead", "Creep") / "lyrics.txt").is_file()
    assert (folder(cfg, "Radiohead", "Creep") / "sheet.pdf").is_file()
    song = find_song(conn, "radiohead/creep")
    assert (song.status, song.ug_dirty, song.lyrics_status) == ("found", False, "found")
    assert len(sites.ug()) == 3 and len(sites.lrclib()) == 1
    assert result.ok and result.sheet == folder(cfg, "Radiohead", "Creep") / "sheet.txt"
    assert result.seconds_to_sheet is not None and result.seconds_to_sheet < 5
    # The song is in wanted.txt, as `caracole add` writes it, and in the library.
    assert "Radiohead - Creep" in cfg.wanted_file.read_text(encoding="utf-8")
    assert (cfg.library_dir / "index.html").is_file()


def test_a_better_sheet_found_later_is_said_to_be_readable_again(cfg, conn, sites):
    serve_creep(sites, conn)
    _, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    readable = [e for e in progress.events if e[0] == "readable"]
    assert len(readable) >= 2 and readable[-1][1].get("pdf") == "Radiohead/Creep/sheet.pdf"


def test_the_requests_of_a_lookup_count_in_its_hourly_budget(cfg, conn, sites):
    serve_creep(sites, conn)
    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    runs = {r[0] for r in conn.execute("SELECT DISTINCT run FROM events")}
    assert runs and all(run.startswith("lookup:") for run in runs)


def test_a_lookup_sends_a_few_requests_at_most_and_leaves_the_rest_for_the_night(tmp_path, sites):
    cfg = write_cfg(tmp_path, "lookup_requests = 2\n")
    c = db.connect(cfg.db_path)
    serve_creep(sites, c)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert len(sites.ug()) == 2
    assert progress.readable_after == 1 and progress.states()["ug"] == "skipped"
    assert "tonight's run" in result.details["ug"]
    song = find_song(c, "radiohead/creep")
    assert song.ug_dirty is True and song.match_decision == "accept"  # the night goes on from here
    c.close()


def lookups_spent(conn, provider: str, n: int) -> None:
    """``n`` requests of earlier lookups this hour, as their clients logged them."""
    from datetime import timedelta

    at = (datetime.now(UTC) - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with conn:
        conn.executemany("INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, ?, ?, ?, ?)",
                         [("lookup:2026-10-19T11:40:00Z", at, provider, f"{TAB}x-{i}", 200, "ok") for i in range(n)])


def test_half_of_the_hours_lookup_requests_are_kept_for_sheets(cfg, conn, sites):
    # An evening of songs looked up on the spot: what the nightly run would do anyway mustn't eat the sheets.
    serve_creep(sites, conn)
    lookups_spent(conn, "ug", 40)  # of 60 an hour

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.readable_after == 1 and len(sites.ug()) == 1  # the sheet, and nothing more
    assert progress.states()["ug"] == "skipped"
    assert "kept for sheets" in result.details["ug"] and "tonight's run" in result.details["ug"]
    assert find_song(conn, "radiohead/creep").ug_dirty is True  # the night goes on from here
    # Later that hour, another song still gets its sheet.
    serve_wonderwall(sites, conn)
    later, progress = look_up(cfg, sites=sites, artist="Oasis", title="Wonderwall")
    assert progress.readable_after is not None and later.sheet is not None


def test_what_follows_the_sheet_spends_only_what_leaves_half_of_the_hour_for_sheets(cfg, conn, sites):
    serve_creep(sites, conn)
    lookups_spent(conn, "ug", 28)  # 2 more, and half of the hour is spent

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert len(sites.ug()) == 2 and progress.readable_after == 1  # the sheet, then one for the rest
    assert progress.states()["ug"] == "skipped" and "kept for sheets" in result.details["ug"]


def serve_wonderwall(sites: Sites, conn) -> None:
    tab = creep_tab(201, rating=4.8, artist="Oasis", song="Wonderwall")
    sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, [], content=sheet("sheet 201", LINES)))
    upsert_rows(conn, [(201, "oasis", "wonderwall", "chords", tab["tab_url"].removeprefix(TAB))], "1", NOW)


def test_a_lookup_waits_only_the_short_gap_between_two_requests(tmp_path, sites, monkeypatch):
    path = tmp_path / "caracole.toml"
    path.write_text(f'data_dir = "{tmp_path}"\n', encoding="utf-8")  # the default paces
    cfg = load_config(path, env={"HOME": str(tmp_path / "home")})
    slept: list[float] = []
    monkeypatch.setattr(_common, "sleep", slept.append)
    c = db.connect(cfg.db_path)
    serve_creep(sites, c)
    c.close()

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert slept and max(slept) <= 0.375  # never the bulk 2.5-5 s
    assert sum(slept) <= 0.375 * len(sites.requests)


# --- its own PDF -------------------------------------------------------------------------------------

ZH_SHEET = "[Verse]\n[tab][ch]C[/ch]       [ch]G[/ch]\n这是一个合成的例子[/tab]\n"


def test_a_lookup_renders_its_own_song_alone(cfg, conn, sites, monkeypatch):
    from caracole import render
    from helpers.rendered import rendered_song

    rendered_song(conn, cfg)  # Soda Stereo - De Música Ligera, kept and rendered
    serve_creep(sites, conn)
    real, built = render.build_viewer, []

    def build_viewer(cho, **kwargs):
        built.append(cho)
        return real(cho, **kwargs)

    monkeypatch.setattr(render, "build_viewer", build_viewer)

    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert result.details["pdf"] == "made"
    assert built and all("{title: Creep}" in cho for cho in built)  # the pdf stage's and the pages'


def test_another_songs_failed_pdf_is_not_the_lookups(cfg, conn, sites):
    from caracole.db import kv_get_json
    from caracole.overrides import Overrides
    from caracole.render import render_all

    serve_creep(sites, conn)
    serve_wonderwall(sites, conn)
    runner = FakeRunner(fail="Wonderwall")  # chordpro fails on Wonderwall's sheet, every time
    look_up(cfg, sites=sites, runner=runner, artist="Oasis", title="Wonderwall")
    render_all(conn, cfg, Overrides(), runner=runner, now=datetime(2026, 10, 19, 3, 30, tzinfo=UTC))  # the night's
    nightly = kv_get_json(conn, "render:status")
    assert nightly["failed"] == ["Oasis - Wonderwall"]

    result, progress = look_up(cfg, sites=sites, runner=runner, artist="Radiohead", title="Creep")

    assert progress.states()["pdf"] == "done" and result.details["pdf"] == "made"
    assert kv_get_json(conn, "render:status") == nightly  # the to-do page still tells of the night's render


def test_a_chinese_song_elsewhere_waiting_for_a_font_is_not_the_lookups(cfg, conn, sites):
    from caracole.db import kv_get_json
    from helpers.rendered import rendered_song

    assert cfg.cjk_font is None
    rendered_song(conn, cfg, "宋冬野", "斑马斑马", content=ZH_SHEET)  # no PDF until a CJK font is set
    before = kv_get_json(conn, "render:status")
    assert "宋冬野 - 斑马斑马" in before["font_error"]
    serve_creep(sites, conn)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["pdf"] == "done" and result.details["pdf"] == "made"
    assert kv_get_json(conn, "render:status") == before


# --- your pick -----------------------------------------------------------------------------------------


def two_creeps(sites, conn):
    """Creep by Radiohead and by Stone Temple Pilots: for "Creep" alone the matcher would ask you."""
    serve_creep(sites, conn)
    stp = creep_tab(501, rating=4.0, artist="Stone Temple Pilots")
    sites.pages[stp["tab_url"]] = (200, make_tab_page_html(stp, [], content=sheet("sheet 501", LINES)))
    upsert_rows(conn, [(501, "stone-temple-pilots", "creep", "chords", stp["tab_url"].removeprefix(TAB))], "1", NOW)


def test_the_ug_song_you_pick_is_recorded_and_fetched_without_review(cfg, conn, sites):
    two_creeps(sites, conn)

    result, _ = look_up(cfg, sites=sites, artist="Stone Temple Pilots", title="Creep",
                        ug="stone-temple-pilots/creep")

    assert load_overrides(cfg.overrides_file).match == {"stone-temple-pilots/creep": ("stone-temple-pilots", "creep")}
    song = find_song(conn, "stone-temple-pilots/creep")
    assert (song.match_decision, song.match_step) == ("accept", "override")
    assert "sheet 501" in (folder(cfg, "Stone Temple Pilots", "Creep") / "sheet.txt").read_text(encoding="utf-8")


def test_the_tab_you_pick_is_pinned_and_kept(cfg, conn, sites):
    serve_creep(sites, conn)

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep", ug="radiohead/creep", tab=f"{TAB}radiohead/creep-chords-103")

    overrides = load_overrides(cfg.overrides_file)
    assert overrides.pin == {"radiohead/creep": (103,)}
    assert find_song(conn, "radiohead/creep").match_decision == "pinned"
    assert "sheet 103" in (folder(cfg, "Radiohead", "Creep") / "sheet.txt").read_text(encoding="utf-8")
    assert sites.ug()[0] == f"{TAB}radiohead/creep-chords-103"


def test_a_picked_version_replaces_only_the_pins_of_its_kind(cfg, conn, sites):
    # You pinned a chords sheet, then pick a text tab: the sheet you chose stays yours.
    from caracole.overrides import add_pin

    serve_creep(sites, conn)
    upsert_rows(conn, [(401, "radiohead", "creep", "tabs", "radiohead/creep-tabs-401")], "1", NOW)
    add_pin(cfg.overrides_file, "Radiohead - Creep", [f"{TAB}radiohead/creep-chords-102"])

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep", tab=f"{TAB}radiohead/creep-tabs-401")
    assert sorted(load_overrides(cfg.overrides_file).pin["radiohead/creep"]) == [102, 401]

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep", tab=f"{TAB}radiohead/creep-chords-103")
    assert sorted(load_overrides(cfg.overrides_file).pin["radiohead/creep"]) == [103, 401]  # chords for chords


def test_a_pick_the_index_doesnt_know_keeps_the_other_kinds_pin_by_its_address_or_keeps_every_pin(cfg, conn, sites):
    # A chords tab picked at its slugged address, newer than the index: the address names its kind, so your text
    # tab's pin stays and only your chords pin goes. A bare address nothing knows the kind of keeps every pin beside
    # the pick: an owner's choice is never dropped on a guess.
    from caracole.overrides import add_pin

    serve_creep(sites, conn)
    upsert_rows(conn, [(401, "radiohead", "creep", "tabs", "radiohead/creep-tabs-401")], "1", NOW)
    add_pin(cfg.overrides_file, "Radiohead - Creep",
            [f"{TAB}radiohead/creep-tabs-401", f"{TAB}radiohead/creep-chords-102"])

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep", tab=f"{TAB}radiohead/creep-chords-104")
    assert load_overrides(cfg.overrides_file).pin["radiohead/creep"] == (104, 401)

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep", tab=f"{TAB}9999")
    assert load_overrides(cfg.overrides_file).pin["radiohead/creep"] == (9999, 104, 401)


def test_a_pinned_tab_gone_from_ug_is_said_by_the_lookup(cfg, conn, sites):
    # Your pin of a page UG answers gone (404): it pins nothing, and the ug stage says so in its line.
    from caracole.overrides import add_pin

    serve_creep(sites, conn)
    add_pin(cfg.overrides_file, "Radiohead - Creep", [f"{TAB}radiohead/creep-chords-104"])

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert "pinned tab 104 is gone from UG" in result.details["ug"]


def test_a_lookup_reads_overrides_once_it_holds_the_lock_so_a_pin_written_while_it_waited_stays(cfg, conn, sites,
                                                                                                  monkeypatch):
    # While the lookup waits for caracole's lock, the caracole holding it pins the song's text tab: the lookup, which
    # picks a chords sheet, replaces only the pins of its kind in overrides.toml as it is once the lock is held.
    from contextlib import contextmanager

    from caracole.overrides import add_pin

    serve_creep(sites, conn)
    upsert_rows(conn, [(401, "radiohead", "creep", "tabs", "radiohead/creep-tabs-401")], "1", NOW)
    real = _common.exclusive
    waited: list[str] = []

    @contextmanager
    def exclusive(cfg_, what, **kwargs):
        if not waited:
            waited.append(what)
            add_pin(cfg.overrides_file, "Radiohead - Creep", [f"{TAB}radiohead/creep-tabs-401"])
        with real(cfg_, what, **kwargs):
            yield

    monkeypatch.setattr(_common, "exclusive", exclusive)
    look_up(cfg, sites=sites, artist="Radiohead", title="Creep", tab=f"{TAB}radiohead/creep-chords-103")
    assert waited == ["get Radiohead - Creep"]
    assert sorted(load_overrides(cfg.overrides_file).pin["radiohead/creep"]) == [103, 401]


def test_a_page_of_another_type_asked_for_as_the_tab_is_refused_and_nothing_is_written(cfg, conn, sites):
    # A Guitar Pro file's page, or a bass tab's, as its address says: its pin would pin nothing, so the lookup says
    # so before it adds or records anything.
    serve_creep(sites, conn)
    for tab in (f"{TAB}radiohead/creep-guitar-pro-301", "tabs.ultimate-guitar.com/tab/radiohead/creep-power-302?ref=x",
                f"{TAB}radiohead/creep-bass-303"):
        result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep", tab=tab)

        assert progress.states()["song"] == "failed" and sites.requests == []
        assert result.details["song"] == f"tab {tab_id_from_url(tab)} isn't chords, a tab or ukulele chords"
    assert not cfg.wanted_file.exists() and not cfg.overrides_file.exists()


def test_a_song_the_matcher_isnt_sure_of_says_so_and_still_gets_its_lyrics(cfg, conn, sites):
    two_creeps(sites, conn)
    sites.lyrics[("Somebody", "Creep")] = "\n".join(LINES)

    result, progress = look_up(cfg, sites=sites, artist="Somebody", title="Creep")

    assert find_song(conn, "somebody/creep").match_decision == "review"
    assert progress.states()["sheet"] == "skipped" and "pick" in result.details["sheet"]
    assert sites.ug() == [] and progress.states()["lyrics"] == "done"


def test_a_lookup_asks_megalobiz_for_timed_lyrics_lrclib_has_none_of(cfg, conn, sites):
    # LRCLIB has Creep's lyrics plain; Megalobiz has them timed: the song's lyrics are Megalobiz's.
    from caracole.lyrics import lyrics_from_json

    serve_creep(sites, conn)
    sites.megalobiz.records.append(record(lrc_id=5, title="Creep", artist="Radiohead", duration=None))

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["lyrics"] == "done"
    assert result.details["lyrics"] == "found; timed lyrics from Megalobiz"
    assert [u.split("?")[0].rsplit("/", 1)[-1] for u in sites.megalobiz_asked()] == ["search", "5"]
    lyrics = lyrics_from_json(get_song(conn, find_song(conn, "radiohead/creep").id).lyrics_json)
    assert (lyrics.provider, lyrics.url) == ("megalobiz", "https://megalobiz.com/lrc/5/creep")


def test_a_lookup_whose_lyrics_megalobiz_lacks_keeps_lrclibs(cfg, conn, sites):
    serve_creep(sites, conn)
    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert result.details["lyrics"] == "found; Megalobiz has no timed ones"
    assert len(sites.megalobiz_asked()) == 1


def test_a_megalobiz_error_in_a_lookup_leaves_lrclibs_lyrics_and_no_miss(cfg, conn, sites):
    serve_creep(sites, conn)
    sites.megalobiz.failing["search"] = 502
    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert progress.states()["lyrics"] == "done" and result.ok
    assert result.details["lyrics"].startswith("found; Megalobiz failed (megalobiz: 502")
    assert "502" in get_state(conn, "megalobiz").last_error


def test_a_lookup_that_skips_megalobiz_for_its_cooldown_leaves_no_lyrics_missing(cfg, conn, sites):
    # LRCLIB misses the song, Megalobiz is cooling down and is never asked, AZLyrics misses too: Megalobiz answered
    # no miss, so the song waits for its lyrics (pending), never missing.
    record_block(conn, "megalobiz", NOW, "megalobiz: 429")
    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert sites.megalobiz_asked() == []
    assert any("azlyrics.com" in u for u in sites.requests)  # AZLyrics is still asked
    assert get_song(conn, result.song_id).lyrics_status == "pending"


def test_a_lookup_whose_megalobiz_answers_a_miss_leaves_the_lyrics_missing(cfg, conn, sites):
    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert len(sites.megalobiz_asked()) == 1
    assert get_song(conn, result.song_id).lyrics_status == "missing"


def test_a_lookup_waiting_for_the_lock_says_where_it_is_let_in(cfg, conn, sites):
    # Shown on the lookup page while it waits: behind auto-chords it is let in between two songs, not in a pause.
    import fcntl
    import os
    import threading

    from caracole.get import LookupRequest
    from caracole.get import look_up as run

    serve_creep(sites, conn)
    details: list[str] = []
    waiting = threading.Event()

    class Heard(Progress):
        def stage(self, name, state, detail=""):
            super().stage(name, state, detail)
            if name == "song" and state == "running" and detail:
                details.append(detail)
                waiting.set()

    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(cfg.state_dir / _common.LOCK_NAME, os.O_RDWR | os.O_CREAT)
    fcntl.flock(fd, fcntl.LOCK_EX)
    os.write(fd, b"4242 autochords\n")
    done: list = []
    thread = threading.Thread(target=lambda: done.append(
        run(cfg, LookupRequest(artist="Radiohead", title="Creep"), Heard(sites), runner=FakeRunner(), now=NOW)))
    thread.start()
    try:
        assert waiting.wait(10)
    finally:
        os.close(fd)
        thread.join(30)
    assert done and done[0].sheet is not None
    [said] = details
    assert "pid 4242: autochords" in said
    assert "a fetch goes first at its next pause" in said


# --- another lookup in the lane --------------------------------------------------------------------------


def test_a_lookup_passes_a_turn_before_each_stage_never_inside_one(cfg, conn, sites, monkeypatch):
    # Another lookup in the lane goes first between two stages, and in a client's pause: never in a transaction.
    from caracole.get import LookupRequest
    from caracole.get import look_up as run

    serve_creep(sites, conn)
    heard: list = []
    turns: list[bool] = []  # whether the lookup's connection was in a transaction at each turn

    def turn(cfg_, conn_=None) -> bool:
        heard.append("turn")
        turns.append(conn_.in_transaction)
        return False  # nobody waits in the lane

    class Heard(Progress):
        def stage(self, name, state, detail=""):
            super().stage(name, state, detail)
            heard.append((state, name))

    monkeypatch.setattr(_common, "pass_turn", turn)
    result = run(cfg, LookupRequest(artist="Radiohead", title="Creep"), Heard(sites), runner=FakeRunner(), now=NOW)

    assert result.sheet is not None
    for name in ("match", "sheet", "pdf", "lyrics", "ug", "lacuerda", "gtptabs", "harptabs", "gametabs", "pages",
                 "songbooks"):
        assert heard[heard.index(("running", name)) - 1] == "turn", name
    assert heard.count("turn") > 11  # and before each request but a client's first
    assert not any(in_transaction for in_transaction in turns)


def test_a_lookup_asks_the_lyrics_sites_under_the_songs_lyrics_name(cfg, conn, sites):
    # [lyrics]' `as`: LRCLIB and Megalobiz are asked under it, with no album, and the stage says so.
    from caracole.overrides import set_lyrics_name

    serve_creep(sites, conn)
    set_lyrics_name(cfg.overrides_file, "Radio Head - Creep (Official Video)", "Radiohead - Creep")

    result, progress = look_up(cfg, sites=sites, artist="Radio Head", title="Creep (Official Video)")

    assert [httpx.URL(u).params["artist_name"] for u in sites.lrclib()] == ["Radiohead"]
    assert [httpx.URL(u).params.get("artist") for u in sites.megalobiz_asked()] == ["Radiohead"]
    assert result.details["lyrics"] == "under “Radiohead - Creep”: found; Megalobiz has no timed ones"
    assert get_song(conn, result.song_id).lyrics_status == "found"


def test_a_lookup_says_the_name_once_when_every_site_missed_under_it(cfg, conn, sites):
    from caracole.overrides import set_lyrics_name

    set_lyrics_name(cfg.overrides_file, "Radio Head - Creep (Official Video)", "Radiohead - Creep")
    result, _ = look_up(cfg, sites=sites, artist="Radio Head", title="Creep (Official Video)")
    assert result.details["lyrics"] == ("under “Radiohead - Creep”: LRCLIB has none; Megalobiz has no timed ones; "
                                        "AZLyrics has none")


@pytest.mark.parametrize("record", ["lrclib:9", "megalobiz:5", "azlyrics:radiohead/creep"])
def test_a_picked_record_within_its_30_days_isnt_asked_and_says_so(cfg, conn, sites, record):
    from caracole.overrides import set_lyrics_record

    from conftest import add_song

    song = add_song(conn, "Radiohead", "Creep")
    update_song(conn, song.id, lyrics_status="missing", lyrics_at="2026-10-10T00:00:00Z")
    set_lyrics_record(cfg.overrides_file, song.display, record)
    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    said = record.replace(":", " ", 1)
    assert result.details["lyrics"] == f"the record you picked isn't asked now: {said}"
    assert sites.lrclib() == [] and sites.megalobiz_asked() == [] and not any("azlyrics" in u for u in sites.requests)


def test_a_lookup_keeps_the_record_you_picked_and_asks_no_other_site(cfg, conn, sites):
    # A Megalobiz record picked: that record alone, one request; LRCLIB (cooling down here) and AZLyrics are passed
    # over, never said.
    from caracole.overrides import set_lyrics_record

    sites.megalobiz.records.append(record(lrc_id=5, title="Creep", artist="Radiohead", duration=None))
    record_block(conn, "lrclib", NOW, "lrclib: 429")
    set_lyrics_record(cfg.overrides_file, "Radiohead - Creep", "megalobiz:5")

    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert result.details["lyrics"] == "the record you picked: megalobiz 5"
    assert sites.lrclib() == [] and [u.rsplit("/", 1)[-1] for u in sites.megalobiz_asked()] == ["5"]
    assert not any("azlyrics.com" in u for u in sites.requests)
    assert get_song(conn, result.song_id).lyrics_status == "found"


def test_a_lookup_says_the_record_you_picked_is_gone(cfg, conn, sites):
    from caracole.overrides import set_lyrics_record

    set_lyrics_record(cfg.overrides_file, "Radiohead - Creep", "lrclib:9")

    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert result.details["lyrics"] == "the record you picked is gone: lrclib 9"
    assert [httpx.URL(u).path for u in sites.lrclib()] == ["/api/get/9"]
    assert sites.megalobiz_asked() == [] and not any("azlyrics.com" in u for u in sites.requests)
    assert get_song(conn, result.song_id).lyrics_status == "missing"


def test_a_picked_lrclib_record_gone_stays_missing_and_is_asked_again_past_the_cache_after_30_days(cfg, conn, sites):
    # A picked record is final: Megalobiz, cooling down, would never be asked about the song, so it puts nothing back
    # to pending. The song stays missing with its time, and 31 days later LRCLIB is sent a real request for the
    # record, never the cached 404 read again with no request.
    from datetime import timedelta

    from caracole.get import LookupRequest, look_up as run
    from caracole.overrides import set_lyrics_record

    set_lyrics_record(cfg.overrides_file, "Radiohead - Creep", "lrclib:9")
    record_block(conn, "megalobiz", NOW, "megalobiz: 429")

    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert get_song(conn, result.song_id).lyrics_status == "missing"
    sites.lrclib_records[9] = "\n".join(LINES)
    later = run(cfg, LookupRequest(artist="Radiohead", title="Creep"), Progress(sites), runner=FakeRunner(),
                now=NOW + timedelta(days=31))
    assert [httpx.URL(u).path for u in sites.lrclib()] == ["/api/get/9", "/api/get/9"]
    assert later.details["lyrics"] == "the record you picked: lrclib 9"
    assert get_song(conn, result.song_id).lyrics_status == "found"


def test_after_a_turn_the_lyrics_stage_keeps_to_the_lyrics_table_read_again(cfg, conn, sites, monkeypatch):
    # The other lookup in the lane names the song's lyrics at its turn: this one asks under that name.
    from caracole.overrides import set_lyrics_name

    serve_creep(sites, conn)
    monkeypatch.setattr(_common, "_handoffs", _common.handoffs())  # put back as it was after the test
    turns: list[int] = []

    def turn(cfg_, conn_=None) -> bool:
        turns.append(1)
        if len(turns) != 2:
            return False
        _common._handoffs += 1
        set_lyrics_name(cfg.overrides_file, "Radio Head - Creep", "Radiohead - Creep")
        return True

    monkeypatch.setattr(_common, "pass_turn", turn)

    look_up(cfg, sites=sites, artist="Radio Head", title="Creep")

    assert [httpx.URL(u).params["artist_name"] for u in sites.lrclib()] == ["Radiohead"]


def test_after_a_turn_a_lookup_reads_overrides_and_its_song_again(cfg, conn, sites, monkeypatch):
    # At its turn, the other lookup in the lane pins its own song's tab and changes this song's row: what this one
    # does next keeps to the row as it is now, and its index.html shows the other's pin.
    from caracole.get import _Lookup
    from caracole.overrides import add_pin, override_key
    from caracole.songs import update_song

    from conftest import add_song

    serve_creep(sites, conn)
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, ug_dirty=False)
    monkeypatch.setattr(_common, "_handoffs", _common.handoffs())  # put back as it was after the test
    turns: list[int] = []

    def turn(cfg_, conn_=None) -> bool:
        turns.append(1)
        if len(turns) > 1:
            return False
        _common._handoffs += 1  # the other lookup had the lock, and wrote as its own lookup does
        add_pin(cfg.overrides_file, "Oasis - Wonderwall", [f"{TAB}oasis/wonderwall-chords-4169"])
        update_song(conn, creep.id, ug_dirty=True)
        return True

    seen_dirty: list[bool] = []
    real_match = _Lookup.match

    def match(self):
        seen_dirty.append(self.song.ug_dirty)
        return real_match(self)

    written: list = []

    def write_pages(conn_, cfg_, overrides, now):
        written.append(overrides)

    monkeypatch.setattr(_common, "pass_turn", turn)
    monkeypatch.setattr(_Lookup, "match", match)
    monkeypatch.setattr("caracole.todo.write_pages", write_pages)

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert seen_dirty == [True]  # the match stage read the song's row again
    assert written and written[-1].pin[override_key("Oasis - Wonderwall")] == (4169,)  # index.html's overrides


def test_a_lookups_good_run_is_its_own_clients_not_another_lookups_of_the_same_second(cfg, conn, sites):
    # Two lookups started in one second share a run id: the other's errors are never this one's, which UG answered.
    from datetime import timedelta

    from caracole.commands._common import lookup_run_id

    record_block(conn, "ug", NOW - timedelta(days=10), "403")  # one strike, its cooldown long over
    serve_creep(sites, conn)
    stamp = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.executemany("INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, ?, ?, ?, ?)",
                     [(lookup_run_id(NOW), stamp, "ug", f"{TAB}theirs-{i}", 502, "error") for i in range(50)])

    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert result.sheet is not None and sites.ug()  # UG answered this lookup
    assert get_state(conn, "ug").strikes == 0


def test_what_follows_the_sheet_sets_its_ug_clients_reserve(cfg, conn, sites, monkeypatch):
    # What the reserve does after a turn is test_commands_lane.py's test_after_the_sheet_a_turn_keeps_the_reserve_for_sheets.
    import math

    from caracole.get import SHEETS_SHARE

    serve_creep(sites, conn)
    clients: dict = {}
    real = _common.make_client

    def make_client(cfg_, conn_, provider, run_id, **kwargs):
        clients[provider] = real(cfg_, conn_, provider, run_id, **kwargs)
        return clients[provider]

    monkeypatch.setattr(_common, "make_client", make_client)

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert clients["ug"].reserve == math.ceil(cfg.provider("ug").lookup_per_hour * SHEETS_SHARE)
    assert clients["lrclib"].reserve == 0  # the lyrics are no part of what follows the sheet


@pytest.mark.parametrize("theirs, said", [
    (30, "half this hour's 60 asks of Ultimate Guitar are spent; the rest is kept for sheets"),
    (59, "no more asks of Ultimate Guitar this hour (60 spent)"),
], ids=["its share for sheets", "the whole hour"])
def test_after_a_turn_what_follows_the_sheet_says_what_cut_it(cfg, conn, sites, monkeypatch, theirs, said):
    # The other lookup in the lane spends UG's hour in the turn the ug stage's client gives it before its first
    # request: the half left for sheets is said as kept for sheets, the whole hour spent as the hour's.
    serve_creep(sites, conn)
    monkeypatch.setattr(_common, "_handoffs", _common.handoffs())  # put back as it was after the test
    running: list[str] = []
    turned: list[int] = []

    class Heard(Progress):
        def stage(self, name, state, detail=""):
            super().stage(name, state, detail)
            if state == "running":
                running.append(name)

    def turn(cfg_, conn_=None) -> bool:
        if running[-1:] != ["ug"] or turned:
            return False
        turned.append(1)
        _common._handoffs += 1
        at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.executemany("INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, ?, ?, ?, ?)",
                         [("lookup:2026-11-18T12:00:00Z", at, "ug", f"{TAB}theirs-{i}", 200, "ok")
                          for i in range(theirs)])
        return True

    monkeypatch.setattr(_common, "pass_turn", turn)
    from caracole.get import LookupRequest
    from caracole.get import look_up as run

    result = run(cfg, LookupRequest(artist="Radiohead", title="Creep"), Heard(sites), runner=FakeRunner(), now=NOW)

    assert turned and len(sites.ug()) == 1  # the sheet's, and the ug stage's first never sent
    assert result.states["ug"] == "skipped"
    assert result.details["ug"] == f"{said}; tonight's run does the rest"


@pytest.mark.parametrize("at", ["pdf", "ug"], ids=["between two stages", "in a client's pause"])
def test_a_song_that_left_the_book_at_a_turn_ends_the_lookup_in_its_song_stages_words(cfg, conn, sites, monkeypatch,
                                                                                         at):
    # At a turn the song left the library (another caracole merged it into a song of the same name, or removed it): the
    # lookup says so in its song stage and skips the rest, a refusal, never a bug, whether the turn came between two
    # stages (after the pdf stage) or in a client's pause inside one (the ug stage's).
    from caracole.get import STAGES, LookupRequest
    from caracole.get import look_up as run

    serve_creep(sites, conn)
    monkeypatch.setattr(_common, "_handoffs", _common.handoffs())  # put back as it was after the test
    running: list[str] = []

    class Heard(Progress):
        def stage(self, name, state, detail=""):
            super().stage(name, state, detail)
            if state == "running":
                running.append(name)

    def turn(cfg_, conn_=None) -> bool:
        if running[-1:] != [at] or not list_songs(conn):
            return False
        _common._handoffs += 1  # the other caracole had the lock, and took the song out
        conn.execute("DELETE FROM songs")
        return True

    monkeypatch.setattr(_common, "pass_turn", turn)

    result = run(cfg, LookupRequest(artist="Radiohead", title="Creep"), Heard(sites), runner=FakeRunner(), now=NOW)

    assert result.bug is None
    assert result.refused == ("Radiohead - Creep left the library during this fetch (removed, or merged into a song of "
                              "the same name)")
    assert result.states["song"] == "failed" and result.details["song"] == result.refused
    names = [name for name, _ in STAGES]
    after = names[names.index(at) + 1:]
    assert all(result.states[name] == "skipped" for name in after) and not set(after) & set(running)
    assert [result.states[name] for name in names[1:names.index(at)]] == ["done"] * (names.index(at) - 1)


# --- errors are never misses ---------------------------------------------------------------------------


def test_a_block_cools_ug_down_and_the_lookup_goes_on(cfg, conn, sites):
    serve_creep(sites, conn)
    sites.pages[f"{TAB}radiohead/creep-chords-101"] = (403, "Forbidden")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert get_state(conn, "ug").cooldown_until is not None
    assert progress.states()["sheet"] == "skipped" and progress.states()["lyrics"] == "done"
    assert progress.states()["ug"] == "skipped"
    song = find_song(conn, "radiohead/creep")
    assert (song.match_decision, song.ug_dirty) == ("accept", True)
    assert result.ok  # a block is no bug


def test_a_site_cooling_down_is_left_alone(cfg, conn, sites):
    serve_creep(sites, conn)
    record_block(conn, "ug", datetime.now(UTC), "403")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert sites.ug() == [] and progress.states()["sheet"] == "skipped"
    assert "Waiting out" in result.details["sheet"]


def test_a_server_error_leaves_the_song_for_the_night(cfg, conn, sites):
    serve_creep(sites, conn)
    sites.pages[f"{TAB}radiohead/creep-chords-101"] = (500, "oops")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["sheet"] == "failed" and result.ok
    assert find_song(conn, "radiohead/creep").match_decision == "accept"
    # As in a nightly step, the error ends UG's part: the lookup asks it nothing more.
    assert sites.ug() == [f"{TAB}radiohead/creep-chords-101"] and progress.states()["ug"] == "skipped"


def test_a_lookup_ug_answered_nothing_but_errors_keeps_its_strikes(cfg, conn, sites):
    # Two blocks in a row, the second's cooldown over: the next block cools UG down for 98 hours. A lookup
    # UG answers with nothing but errors is no good run, as a nightly run of nothing but errors isn't.
    from datetime import timedelta

    record_block(conn, "ug", NOW - timedelta(days=10), "403")
    record_block(conn, "ug", NOW - timedelta(days=7), "403")
    serve_creep(sites, conn)
    sites.pages[f"{TAB}radiohead/creep-chords-101"] = (500, "oops")

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    state = get_state(conn, "ug")
    assert (state.strikes, state.last_ok) == (2, None)
    assert get_state(conn, "lrclib").last_ok == NOW  # LRCLIB answered the lookup: a good run of its own


PINKPOP = ("Creep, live at the Pinkpop festival in Landgraaf, the Netherlands, on the fifth of June nineteen ninety six, "
           "in the encore, take")


def test_a_sheet_that_would_go_where_another_songs_is_says_so_and_waits(cfg, conn, sites):
    # Two takes whose titles agree for longer than a folder's name keeps: one folder, where the first keeps its sheet.
    from conftest import add_song

    from caracole.library import keep_file, song_dir
    from caracole.normalize import clean_title, slug_key
    from caracole.versions import upsert_version

    one = add_song(conn, "Radiohead", f"{PINKPOP} one")
    vid = upsert_version(conn, provider="ug", tab_id="1", song_id=one.id, slot="sheet", kind="chords", rating=5,
                         votes=1, version=1, label=None, url=f"{TAB}1", raw={}, now="2026-10-01T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=one, version_id=vid, name="sheet.txt", data=b"take one", rank=1)
    song = slug_key(clean_title(f"{PINKPOP} two"))
    tab = version_dict(301, song=f"{PINKPOP} two", artist="Radiohead", tab_url=f"{TAB}radiohead/{song}-chords-301")
    sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, [], content=sheet("take two", LINES)))
    upsert_rows(conn, [(301, "radiohead", song, "chords", tab["tab_url"].removeprefix(TAB))], "1", NOW)
    mark_built(conn, NOW)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title=f"{PINKPOP} two")

    two = next(s for s in list_songs(conn) if s.title.endswith("take two"))
    assert song_dir(cfg.library_dir, two) == song_dir(cfg.library_dir, one) and two.id != one.id
    assert result.ok and progress.states()["sheet"] == "failed"  # no bug: it waits, as after a site's error
    assert "sheet.txt isn't kept: " in result.details["sheet"] and "shares its folder" in result.details["sheet"]
    assert (song_dir(cfg.library_dir, one) / "sheet.txt").read_bytes() == b"take one"


# --- the other sites -------------------------------------------------------------------------------------


def test_a_spanish_song_ug_has_no_sheet_for_gets_lacuerdas_at_once(cfg, conn, sites):
    sites.pages["https://acordes.lacuerda.net/soda_stereo/"] = (200, (LACUERDA / "artist.html").read_text("utf-8"))
    sites.pages["https://acordes.lacuerda.net/soda_stereo/de_musica_ligera-3.shtml"] = (
        200, (LACUERDA / "version.html").read_text("utf-8"))
    upsert_rows(conn, [(7, "oasis", "wonderwall", "chords", "oasis/wonderwall-chords-7")], "1", NOW)
    mark_built(conn, NOW)

    result, progress = look_up(cfg, sites=sites, artist="Soda Stereo", title="De Música Ligera")

    readable = next(e for e in progress.events if e[0] == "readable")
    assert progress.events.index(readable) < progress.events.index(("stage", "lyrics", "running"))
    assert (folder(cfg, "Soda Stereo", "De Música Ligera") / "sheet.txt").is_file()
    assert progress.states()["lacuerda"] in ("done", "skipped")


LC = "https://acordes.lacuerda.net/"
CAMARON_2 = LC + "estopa/como_camaron-2.shtml"


def serve_como_camaron(sites: Sites, conn) -> None:
    """Estopa's Como Camarón: on Ultimate Guitar, whose sheets chart the whole song, and LaCuerda's version 2."""
    tabs = [creep_tab(201, rating=4.9, artist="Estopa", song="Como Camaron"),
            creep_tab(202, rating=4.5, artist="Estopa", song="Como Camaron")]
    for tab in tabs:
        others = [t for t in tabs if t is not tab]
        sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, others, content=sheet(f"sheet {tab['id']}", LINES)))
    upsert_rows(conn, [(t["id"], "estopa", "como-camaron", "chords", t["tab_url"].removeprefix(TAB)) for t in tabs],
                "1", NOW)
    mark_built(conn, NOW)
    sites.lyrics[("Estopa", "Como Camarón")] = "\n".join(LINES)
    sites.pages[CAMARON_2] = (200, (LACUERDA / "version.html").read_text("utf-8"))


def test_the_lacuerda_sheet_you_pick_is_the_sheet_first_and_stays(cfg, conn, sites):
    from caracole.overrides import LaCuerdaPick

    serve_como_camaron(sites, conn)

    result, progress = look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", lacuerda=CAMARON_2)

    # The version you picked, before Ultimate Guitar is asked anything: its page alone.
    readable = next(e for e in progress.events if e[0] == "readable")
    assert sites.requests[0] == CAMARON_2 and progress.events.index(readable) < progress.events.index(
        ("stage", "lyrics", "running"))
    here = folder(cfg, "Estopa", "Como Camarón")
    assert (here / "sheet.txt").read_text(encoding="utf-8").startswith("Intro:")
    assert load_overrides(cfg.overrides_file).lacuerda == {"estopa/como-camaron": LaCuerdaPick("estopa", "como_camaron", 2)}
    assert "[lacuerda]" in result.details["song"] and "LaCuerda" in result.details["sheet"]
    # Ultimate Guitar's sheets, which chart the lyrics better, replace nothing: the pick stays.
    assert progress.states()["ug"] == "done" and len(sites.ug()) >= 1
    assert (here / "sheet.txt").read_text(encoding="utf-8").startswith("Intro:")
    assert progress.states()["lacuerda"] == "skipped"  # asked already, for the sheet
    assert find_song(conn, "estopa/como-camaron").status == "found" and result.ok


def test_a_lacuerda_pick_lacuerda_cant_answer_now_leaves_the_sheet_to_ultimate_guitar(cfg, conn, sites):
    serve_como_camaron(sites, conn)
    record_block(conn, "lacuerda", datetime.now(UTC), "HTTP 403")

    result, progress = look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", lacuerda=CAMARON_2)

    assert CAMARON_2 not in sites.requests
    assert "sheet 20" in (folder(cfg, "Estopa", "Como Camarón") / "sheet.txt").read_text(encoding="utf-8")
    song = find_song(conn, "estopa/como-camaron")
    assert song.lacuerda_checked_at is None  # an error is never a miss: the nightly run asks for the pick
    assert "estopa/como-camaron" in load_overrides(cfg.overrides_file).lacuerda and result.ok
    assert result.details["sheet"].startswith("Waiting out LaCuerda")  # said where it's looked for


def test_a_lacuerda_pick_that_fails_says_so_where_the_sheet_ultimate_guitar_gave_is_said(cfg, conn, sites):
    serve_como_camaron(sites, conn)
    sites.pages[CAMARON_2] = (500, "<html>down</html>")

    result, progress = look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", lacuerda=CAMARON_2)

    assert CAMARON_2 in sites.requests
    sheet_said = result.details["sheet"]
    assert sheet_said.startswith("LaCuerda failed (") and sheet_said.endswith("tab 201 from UG")
    assert progress.states()["lacuerda"] == "failed" and "LaCuerda failed (" in result.details["lacuerda"]
    assert find_song(conn, "estopa/como-camaron").lacuerda_checked_at is None and result.ok  # no miss


def test_a_gtptabs_error_says_what_the_site_did_as_the_lyrics_stage_does(cfg, conn, sites):
    serve_creep(sites, conn)
    radiohead = "tabs/18/radiohead.html"
    conn.execute("INSERT INTO gtptabs_index VALUES (?, ?, 'radiohead', '', '', 'sitemapGoogle1.xml')",
                 (radiohead, radiohead))
    sites.pages[f"https://gtptabs.com/{radiohead}"] = (502, "<html>Bad gateway</html>")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert f"https://gtptabs.com/{radiohead}" in sites.requests
    assert progress.states()["gtptabs"] == "failed"
    assert result.details["gtptabs"].startswith("gtptabs.com failed (gtptabs: 502")
    assert "502" in get_state(conn, "gtptabs").last_error and result.ok  # an error, as at night: never a miss
    assert get_song(conn, find_song(conn, "radiohead/creep").id).status == "found"


def harptabs_index(conn, *rows) -> None:
    """harptabs.com's index as the nightly run reads its sitemap: (path, kind, id, key) rows."""
    conn.executemany("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap')",
                     rows)


def test_a_lookup_keeps_a_harmonica_tab_from_the_index_the_nightly_run_keeps(cfg, conn, sites):
    from helpers.harptabs_site import tab_page

    serve_creep(sites, conn)
    harptabs_index(conn, ("artist/9/radiohead", "artist", 9, "radiohead"), ("tab/700/creep", "tab", 700, "creep"))
    sites.pages["https://www.harptabs.com/tab/700/creep"] = (200, tab_page("Creep", "Radiohead", key="G"))

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["harptabs"] == "done" and result.details["harptabs"] == "harmonica tab kept"
    assert "https://www.harptabs.com/sitemap.xml" not in sites.requests  # the sitemap is the nightly run's
    assert (folder(cfg, "Radiohead", "Creep") / "harmonica-1.txt").is_file()
    data = (folder(cfg, "Radiohead", "Creep") / "sheet.html").read_text(encoding="utf-8")
    assert ('"harmonicaTabs":[{"name":"harmonica-1.txt","href":"harmonica-1.txt","page":"harmonica-1.html",'
            '"key":"G"}]') in data
    # and its page, beside it, made by the lookup's render as the nightly run's would
    assert "<title>Creep · harmonica tab</title>" in (folder(cfg, "Radiohead", "Creep") / "harmonica-1.html").read_text(
        encoding="utf-8")


def test_a_lookup_with_the_harptabs_tab_you_picked_keeps_it_and_records_the_pick(cfg, conn, sites):
    from helpers.harptabs_site import tab_page

    from caracole.overrides import HarpTabsPick

    serve_creep(sites, conn)
    picked = "https://www.harptabs.com/tab/701/creep-intro"  # in no index: the pick alone names it
    sites.pages[picked] = (200, tab_page("Creep (Intro)", "radiohead", key="G", body="-4 5\nintro\n"))

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep", harptabs=picked)

    assert progress.states()["harptabs"] == "done" and result.details["harptabs"] == "harmonica tab kept"
    assert "[harptabs] https://www.harptabs.com/tab/701/creep-intro" in result.details["song"]
    assert load_overrides(cfg.overrides_file).harptabs == {"radiohead/creep": HarpTabsPick(701, "creep-intro")}
    assert (folder(cfg, "Radiohead", "Creep") / "harmonica-1.txt").read_text(encoding="utf-8") == "-4 5\nintro\n"
    assert [u for u in sites.requests if "harptabs" in u] == [picked]


def test_a_lookup_that_keeps_a_harmonica_tab_for_a_song_with_no_sheet_makes_its_page_too(cfg, conn, sites):
    # Ultimate Guitar has no sheet of the song: the tab's page is the song's one page, made by the lookup as the
    # nightly run's render would, not left for the night.
    from helpers.harptabs_site import tab_page

    upsert_rows(conn, [(7, "oasis", "wonderwall", "chords", "oasis/wonderwall-chords-7")], "1", NOW)
    mark_built(conn, NOW)
    picked = "https://www.harptabs.com/tab/702/juke"
    sites.pages[picked] = (200, tab_page("Juke", "Little Walter", key="E", body="-4 5\nla la\n"))

    result, progress = look_up(cfg, sites=sites, artist="Little Walter", title="Juke", harptabs=picked)

    here = folder(cfg, "Little Walter", "Juke")
    assert progress.states()["harptabs"] == "done" and not (here / "sheet.txt").exists()
    assert (here / "harmonica-1.txt").is_file()
    assert "<title>Juke · harmonica tab</title>" in (here / "harmonica-1.html").read_text(encoding="utf-8")


def test_a_lookup_of_a_song_harptabs_com_has_nothing_for_asks_it_nothing(cfg, conn, sites):
    serve_creep(sites, conn)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["harptabs"] == "skipped" and not [u for u in sites.requests if "harptabs" in u]


def gametabs_index(conn, *paths: str) -> None:
    """gametabs.net's index as the nightly run reads its sitemaps: a game's page and its tabs, by their paths."""
    from caracole.gametabs import parse_page_url, page_url

    conn.executemany("INSERT INTO gametabs_index (path, kind, game, slug, page, key, slug_key, sitemap) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, 'sitemap_1')", [parse_page_url(page_url(p)) for p in paths])


def test_a_lookup_keeps_a_tab_of_game_music_from_the_index_the_nightly_run_keeps(cfg, conn, sites):
    from helpers.gametabs_site import tab_page

    upsert_rows(conn, [(7, "oasis", "wonderwall", "chords", "oasis/wonderwall-chords-7")], "1", NOW)
    mark_built(conn, NOW)
    gametabs_index(conn, "tabs/hollow-knight", "tabs/hollow-knight/resting-grounds-2")
    page = "https://gametabs.net/tabs/hollow-knight/resting-grounds-2"
    sites.pages[page] = (200, tab_page("Hollow Knight", "Resting Grounds", body="E|--0--|\nmine\n"))

    result, progress = look_up(cfg, sites=sites, artist="Hollow Knight", title="Resting Grounds")

    assert progress.states()["gametabs"] == "done" and result.details["gametabs"] == "game music tab kept"
    assert "https://gametabs.net/sitemap.xml" not in sites.requests  # the sitemaps are the nightly run's
    assert [u for u in sites.requests if "gametabs" in u] == [page]
    here = folder(cfg, "Hollow Knight", "Resting Grounds")
    assert (here / "gametab-1.txt").read_text(encoding="utf-8") == "E|--0--|\nmine\n"
    assert "gametab-1.txt" in (cfg.library_dir / "index.html").read_text(encoding="utf-8")


def test_a_lookup_with_the_gametabs_tab_you_picked_keeps_it_and_records_the_pick(cfg, conn, sites):
    from helpers.gametabs_site import tab_page

    from caracole.overrides import GameTabsPick

    serve_creep(sites, conn)
    picked = "https://gametabs.net/tabs/actraiser/fillmore"  # in no index: the pick alone names it
    sites.pages[picked] = (200, tab_page("Actraiser", "Fillmore", body="e|--12--|\n"))

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep", gametabs=picked)

    assert progress.states()["gametabs"] == "done" and result.details["gametabs"] == "game music tab kept"
    assert "[gametabs] https://gametabs.net/tabs/actraiser/fillmore" in result.details["song"]
    assert load_overrides(cfg.overrides_file).gametabs == {"radiohead/creep": GameTabsPick("actraiser", "fillmore")}
    assert (folder(cfg, "Radiohead", "Creep") / "gametab-1.txt").read_text(encoding="utf-8") == "e|--12--|\n"
    assert [u for u in sites.requests if "gametabs" in u] == [picked]


def test_a_lookup_of_a_song_gametabs_net_has_nothing_for_asks_it_nothing(cfg, conn, sites):
    serve_creep(sites, conn)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["gametabs"] == "skipped" and not [u for u in sites.requests if "gametabs" in u]


def test_the_sheet_stage_says_which_site_it_asks(cfg, conn, sites):
    # caracole serve's line and its Sheet step follow it (status.py, outcome.py): LaCuerda, for the pick, then
    # Ultimate Guitar, which LaCuerda's failure leaves the sheet to; a sheet Ultimate Guitar alone is asked for says
    # Ultimate Guitar, once it asks it.
    from caracole.get import SHEET_FROM

    serve_como_camaron(sites, conn)
    sites.pages[CAMARON_2] = (500, "<html>down</html>")

    result, progress = look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", lacuerda=CAMARON_2)

    running = [detail for name, state, detail in progress.said if name == "sheet" and state == "running"]
    assert running == ["", SHEET_FROM["lacuerda"], SHEET_FROM["ug"]] and result.ok
    serve_creep(sites, conn)
    _, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    running = [detail for name, state, detail in progress.said if name == "sheet" and state == "running"]
    assert running == ["", SHEET_FROM["ug"]]


def test_the_match_stage_says_a_song_the_index_lacks_in_the_words_caracole_serve_reads(cfg, conn, sites):
    # caracole serve's Match step reads it as "Match · not on UG" (outcome.py).
    from caracole.get import MATCH_NOT_FOUND

    result, _ = look_up(cfg, sites=sites, artist="Nobody", title="Nothing At All")

    assert result.details["match"].startswith(MATCH_NOT_FOUND)


def test_a_tab_you_pinned_on_ultimate_guitar_is_said_to_be_kept_over_a_lacuerda_pick(cfg, conn, sites):
    serve_como_camaron(sites, conn)
    look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", tab=f"{TAB}estopa/como-camaron-chords-202")
    sites.requests.clear()

    result, progress = look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", lacuerda=CAMARON_2)

    assert CAMARON_2 not in sites.requests  # the pin wins: LaCuerda is asked nothing
    assert "sheet 202" in (folder(cfg, "Estopa", "Como Camarón") / "sheet.txt").read_text(encoding="utf-8")
    said = "your pinned UG tab is kept over your LaCuerda pick"
    assert result.details["sheet"].startswith(said) and said in result.details["lacuerda"]
    assert "this month" not in result.details["lacuerda"]


def test_a_new_pick_is_asked_for_at_once_however_lately_lacuerda_answered_for_the_song(cfg, conn, sites):
    from caracole.songs import update_song

    from conftest import add_song

    serve_como_camaron(sites, conn)
    song = add_song(conn, "Estopa", "Como Camarón")
    update_song(conn, song.id, lacuerda_checked_at="2026-10-19T03:00:00Z")  # a miss last night

    look_up(cfg, sites=sites, artist="Estopa", title="Como Camarón", lacuerda=CAMARON_2)

    assert CAMARON_2 in sites.requests
    assert (folder(cfg, "Estopa", "Como Camarón") / "sheet.txt").read_text(encoding="utf-8").startswith("Intro:")


def test_an_existing_song_is_looked_up_without_a_new_line_in_wanted_txt(cfg, conn, sites):
    from conftest import add_song

    serve_creep(sites, conn)
    add_song(conn, "Radiohead", "Creep")  # its line taken off wanted.txt since: the song stays

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert not cfg.wanted_file.exists()
    assert [s.display for s in list_songs(conn)] == ["Radiohead - Creep"]
    assert get_song(conn, find_song(conn, "radiohead/creep").id).status == "found"


def test_a_song_ignored_in_overrides_toml_is_not_looked_up(cfg, conn, sites):
    serve_creep(sites, conn)
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text('[ignore]\nsongs = ["Radiohead - Creep"]\n', encoding="utf-8")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert sites.requests == [] and progress.states()["song"] == "failed"
    assert "ignore" in result.details["song"]


def test_the_lookup_is_noted_for_a_nightly_run_it_went_before(cfg, conn, sites):
    from caracole.db import kv_get_json

    serve_creep(sites, conn)
    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert kv_get_json(conn, "lookup:songs") == [find_song(conn, "radiohead/creep").id]


def test_progress_lines_are_json_a_server_can_read():
    from caracole.get import PROGRESS_PREFIX, progress_line, read_progress_line

    line = progress_line({"stage": "sheet", "state": "done", "detail": "tab 101"})
    assert line.startswith(PROGRESS_PREFIX)
    assert read_progress_line(line) == {"stage": "sheet", "state": "done", "detail": "tab 101"}
    assert read_progress_line("Sheet: Radiohead/Creep/sheet.txt") is None
    assert read_progress_line(PROGRESS_PREFIX + "{not json") is None
    assert json.loads(line[len(PROGRESS_PREFIX):]) == {"stage": "sheet", "state": "done", "detail": "tab 101"}


def test_a_song_you_removed_is_asked_for_again_by_a_lookup(cfg, conn, sites):
    # caracole remove left its tombstone; `caracole get` writes its wanted.txt line, which always asks again.
    from caracole.removal import plan_removal, remove_song

    serve_creep(sites, conn)
    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    remove_song(conn, cfg, plan_removal(conn, cfg, find_song(conn, "radiohead/creep")))
    assert find_song(conn, "radiohead/creep") is None and "Creep" not in cfg.wanted_file.read_text(encoding="utf-8")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["song"] == "done" and result.sheet is not None
    assert find_song(conn, "radiohead/creep") is not None
    assert "Radiohead - Creep" in cfg.wanted_file.read_text(encoding="utf-8")


@pytest.mark.parametrize("how", ["cooldown", "block", "error"])
def test_a_clean_song_whose_lookup_ug_cut_short_is_owed_a_fetch_by_the_nightly_run(cfg, conn, sites, how):
    # A card's Fetch now on a song fetched before (clean: nothing new to fetch at night). A cooldown, a block
    # or an error leaves it to the nightly run, as `caracole fetch --song` does: marked to fetch, so the
    # card's "Not fetched yet" waits for something.
    from caracole.songs import update_song

    from conftest import add_song

    serve_creep(sites, conn)
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="accept", match_step="exact", match_artist_key="radiohead",
                match_song_key="creep", ug_dirty=False, ug_checked_at="2026-10-01T00:00:00Z")
    if how == "cooldown":
        record_block(conn, "ug", datetime.now(UTC), "HTTP 403")
    for url in [u for u in sites.pages if "ultimate-guitar.com" in u]:
        sites.pages[url] = (403, "Forbidden") if how == "block" else (500, "Oops") if how == "error" else sites.pages[url]

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["sheet"] in ("skipped", "failed")
    assert get_song(conn, creep.id).ug_dirty is True


def test_a_clean_song_whose_ug_stage_the_sheets_share_skips_is_owed_a_fetch_by_the_nightly_run(cfg, conn, sites):
    # Half the hour's requests to UG are spent: what follows the sheet is left for tonight's run, which is then owed
    # the song's fetch, as any other cut owes it.
    from caracole.songs import update_song

    from conftest import add_song

    serve_creep(sites, conn)
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="accept", match_step="exact", match_artist_key="radiohead",
                match_song_key="creep", ug_dirty=False, ug_checked_at="2026-10-01T00:00:00Z")
    lookups_spent(conn, "ug", 30)  # of 60 an hour: none left for what follows the sheet

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["ug"] == "skipped" and "kept for sheets" in result.details["ug"]
    assert get_song(conn, creep.id).ug_dirty is True


# --- a song a search found on an artist page ------------------------------------------------------


def serve_song_dongye(sites: Sites, conn, cfg) -> None:
    """宋冬野 on UG, listed only by bare ids: their artist page (pasted under [artist_url]), its chords and tabs
    lists, and the sheets of 斑马斑马 and 董小姐; LRCLIB's lyrics of both. The index has another artist."""
    from helpers.ug_pages import (BANMA_TRADITIONAL_LINES, BANMA_UG, DONG_XIAOJIE_LINES, SONG_DONGYE_URL,
                                  song_dongye_chords, song_dongye_page_html, song_dongye_sheet, song_dongye_tab)

    from caracole.ug.artist import artist_page_url

    sites.pages[artist_page_url(SONG_DONGYE_URL, kind="chords")] = (200, song_dongye_page_html(song_dongye_chords(
        t4180894=(4.8, 120), t4689017=(4.6, 40), t3016223=(4.7, 90), t3204647=(4.1, 9))))
    sites.pages[artist_page_url(SONG_DONGYE_URL, kind="tabs")] = (200, song_dongye_page_html(
        [song_dongye_tab(5000001, "安和桥 Anhe Bridge", type="Tabs")]))
    for tab_id, title, lines in ((4180894, BANMA_UG, BANMA_TRADITIONAL_LINES), (4689017, BANMA_UG, BANMA_TRADITIONAL_LINES),
                                 (3016223, "董小姐", DONG_XIAOJIE_LINES), (3204647, "董小姐", DONG_XIAOJIE_LINES)):
        sites.pages[f"{TAB}{tab_id}"] = (200, make_tab_page_html(song_dongye_tab(tab_id, title), [],
                                                                 content=song_dongye_sheet(lines),
                                                                 artist_url=SONG_DONGYE_URL))
    sites.lyrics[("宋冬野", "斑马斑马")] = "\n".join(BANMA_TRADITIONAL_LINES)
    sites.lyrics[("宋冬野", "董小姐")] = "\n".join(DONG_XIAOJIE_LINES)
    upsert_rows(conn, [(1, "radiohead", "creep", "chords", "radiohead/creep-chords-1")], "1", NOW)
    mark_built(conn, NOW)
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text(f'[artist_url]\n"宋冬野" = "{SONG_DONGYE_URL}"\n', encoding="utf-8")


def test_a_song_a_search_found_on_an_artist_page_is_looked_up_there_from_the_learned_address(cfg, conn, sites):
    from caracole.search import find_index

    serve_song_dongye(sites, conn, cfg)
    look_up(cfg, sites=sites, artist="宋冬野", title="斑马斑马")
    cfg.overrides_file.write_text("", encoding="utf-8")  # the page is known now only as caracole learned it

    hit = find_index(conn, "董小姐").songs[0]
    assert (hit.artist, hit.title, hit.url) == ("宋冬野", "董小姐", f"{TAB}3016223")
    before = len(sites.ug())
    result, progress = look_up(cfg, sites=sites, artist=hit.artist, title=hit.title)

    song = find_song(conn, "宋冬野/董小姐")
    assert (song.status, song.match_step) == ("found", "artist_page") and result.sheet is not None
    # The artist page's lists come from the cache, and no tab page is read to learn where the page is.
    assert sites.ug()[before:] and set(sites.ug()[before:]) <= {f"{TAB}3016223", f"{TAB}3204647"}


def test_a_lookup_fills_the_artist_pages_tabs_from_the_cache_once_with_no_request(cfg, conn, sites):
    # A database from before those tabs were kept: the cache holds the lists, and any lookup reads them.
    from caracole.db import kv_delete
    from caracole.search import find_index
    from caracole.ug.artist_tabs import BACKFILL_KEY

    serve_song_dongye(sites, conn, cfg)
    look_up(cfg, sites=sites, artist="宋冬野", title="斑马斑马")
    conn.execute("DELETE FROM ug_artist_tabs")
    kv_delete(conn, BACKFILL_KEY)
    record_block(conn, "ug", NOW, "HTTP 429")  # even while Ultimate Guitar cools down
    before = len(sites.ug())

    look_up(cfg, sites=sites, artist="Nobody", title="Nothing")

    assert sites.ug()[before:] == []
    assert find_index(conn, "董小姐").songs[0].url == f"{TAB}3016223"


def test_picking_a_sheet_the_index_doesnt_know_keeps_the_text_tab_you_pinned(cfg, conn, sites):
    # 宋冬野's 斑马斑马, all bare ids: you pinned its lesser-rated text tab, then pick its other chords version. The
    # index knows neither, but the song's versions and its artist page do: your text tab's pin stays, and so does
    # tab.txt.
    from helpers.ug_pages import BANMA_UG, SONG_DONGYE_URL, song_dongye_page_html, song_dongye_tab

    from caracole.ug.artist import artist_page_url

    serve_song_dongye(sites, conn, cfg)
    tabs = [song_dongye_tab(5000002, BANMA_UG, type="Tabs", rating=4.9, votes=80),
            song_dongye_tab(5000003, BANMA_UG, version=2, type="Tabs", rating=3.0, votes=2)]
    sites.pages[artist_page_url(SONG_DONGYE_URL, kind="tabs")] = (200, song_dongye_page_html(
        [song_dongye_tab(5000001, "安和桥 Anhe Bridge", type="Tabs"), *tabs]))
    for tab in tabs:
        riff = f"[tab]e|-----0-----3-----|\nB|---1---1-------1-|[/tab]\ntab {tab['id']}"
        sites.pages[f"{TAB}{tab['id']}"] = (200, make_tab_page_html(tab, [], content=riff, artist_url=SONG_DONGYE_URL))
    look_up(cfg, sites=sites, artist="宋冬野", title="斑马斑马", tab=f"{TAB}5000003")
    tab_txt = folder(cfg, "宋冬野", "斑马斑马") / "tab.txt"
    assert "tab 5000003" in tab_txt.read_text(encoding="utf-8")

    look_up(cfg, sites=sites, artist="宋冬野", title="斑马斑马", tab=f"{TAB}4689017")

    assert sorted(load_overrides(cfg.overrides_file).pin["宋冬野/斑马斑马"]) == [4689017, 5000003]
    assert "tab 5000003" in tab_txt.read_text(encoding="utf-8")


# --- the songbooks the song is in -------------------------------------------------------------------


def _books(cfg, **books):
    from caracole.songbook import make_songbook, songbooks_file

    for name, songs in books.items():
        make_songbook(songbooks_file(cfg.library_dir), name, songs)


def test_a_song_fetched_now_remakes_the_songbooks_it_is_in_and_no_other(cfg, conn, sites):
    from conftest import add_song

    serve_creep(sites, conn)
    add_song(conn, "Soda Stereo", "De Música Ligera")
    _books(cfg, Campfire=["Radiohead - Creep"], Other=["Soda Stereo - De Música Ligera"])

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert result.ok
    assert (cfg.library_dir / "_songbooks" / "Campfire" / "songbook.html").is_file()
    assert not (cfg.library_dir / "_songbooks" / "Other").exists()
    assert ("songbooks", "running", "Campfire") in progress.said  # caracole serve's "Remaking songbook Campfire…"
    assert ("songbooks", "done", "Campfire remade") in progress.said


def test_the_library_page_is_written_after_the_songbooks_a_lookup_made_again(cfg, conn, sites):
    import re

    serve_creep(sites, conn)
    _books(cfg, Campfire=["Radiohead - Creep"])

    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    # index.html shows the songbook as it is now: made, with its files to open, not "not made yet".
    page = (cfg.library_dir / "index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'<script type="application/json" id="songs">(.*?)</script>', page, re.S).group(1))
    book = next(b for b in data["songbooks"]["books"] if b["name"] == "Campfire")
    assert "songbook.html" in {f["name"] for f in book["files"]}, book
    assert book["changed"] is not None and book["missing"] == 0, book


def test_a_lookup_told_to_leave_the_songbooks_remakes_none(cfg, conn, sites):
    serve_creep(sites, conn)
    _books(cfg, Campfire=["Radiohead - Creep"])

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep", songbooks=False)

    assert result.ok
    assert not (cfg.library_dir / "_songbooks").exists()
    assert not [s for s in progress.said if s[0] == "songbooks" and s[1] == "running" and s[2]]  # no names: none made
    assert any(s[0] == "songbooks" and s[1] == "skipped" for s in progress.said)


def test_a_song_in_no_songbook_remakes_none(cfg, conn, sites):
    serve_creep(sites, conn)
    _books(cfg, Other=["Soda Stereo - De Música Ligera"])

    _, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert ("songbooks", "skipped", "in no songbook") in progress.said
    assert not (cfg.library_dir / "_songbooks").exists()


def test_a_broken_songbooks_file_is_said_and_stops_nothing(cfg, conn, sites):
    serve_creep(sites, conn)
    path = cfg.library_dir / "songbooks.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[[songbook\nbroken", encoding="utf-8")

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert result.ok and result.refused is None
    assert (folder(cfg, "Radiohead", "Creep") / "sheet.pdf").is_file()
    state, detail = next((s, d) for n, s, d in progress.said if n == "songbooks" and s != "running")
    assert state == "skipped" and "can't read songbooks.toml" in detail


def test_a_songbook_that_cant_be_made_is_said_and_the_lookups_sheet_stands(cfg, conn, sites):
    serve_creep(sites, conn)
    _books(cfg, Campfire=["Radiohead - Creep"])

    from helpers.songbooks import FakeChordPro

    # chordpro fails in the songbook's folder alone (its input holds Creep's sheet); the song's own PDF is made. The
    # songbook's folder is songbook.py's private_dir under the cache, never a checkout's path that holds "/songbook-"
    songbook_fails, other = FakeChordPro(fail=("Creep",)), FakeRunner()
    songbooks_work = str(cfg.cache_dir / "songbook-")
    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep",
                               runner=lambda cmd, **kw: (songbook_fails if songbooks_work in " ".join(cmd) else other)(
                                   cmd, **kw))

    state, detail = next((s, d) for n, s, d in progress.said if n == "songbooks" and s != "running")
    assert state == "failed" and "Campfire" in detail
    assert result.ok and progress.states()["pdf"] == "done"  # the song's own sheet and PDF are the lookup's
    assert (folder(cfg, "Radiohead", "Creep") / "sheet.pdf").is_file()


def test_a_songbook_waiting_for_a_font_is_skipped_and_the_lookup_goes_on(cfg, conn, sites):
    from helpers.rendered import rendered_song

    assert cfg.cjk_font is None
    serve_creep(sites, conn)
    rendered_song(conn, cfg, "宋冬野", "斑马斑马", content=ZH_SHEET)
    _books(cfg, Campfire=["Radiohead - Creep", "宋冬野 - 斑马斑马"])

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    state, detail = next((s, d) for n, s, d in progress.said if n == "songbooks" and s != "running")
    assert state == "skipped" and "songbook PDF of Campfire" in detail
    assert result.ok


def test_a_second_identical_lookup_finds_the_songbook_up_to_date(cfg, conn, sites):
    serve_creep(sites, conn)
    _books(cfg, Campfire=["Radiohead - Creep"])
    look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    html = cfg.library_dir / "_songbooks" / "Campfire" / "songbook.html"
    before = (html.read_bytes(), html.stat().st_mtime_ns)

    _, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert ("songbooks", "done", "Campfire up to date") in progress.said
    assert (html.read_bytes(), html.stat().st_mtime_ns) == before


def test_a_lookup_asks_azlyrics_for_a_song_the_others_lack(cfg, conn, sites):
    from helpers.azlyrics_site import SONG, artist_page, lyrics_page

    from caracole.lyrics import lyrics_from_json

    serve_creep(sites, conn)
    sites.lyrics.clear()
    page = artist_page().replace("Pomme Lyrics", "Radiohead Lyrics").replace("mononoke</a>", "Creep</a>")
    sites.pages["https://www.azlyrics.com/r/radiohead.html"] = (200, page)
    sites.pages[f"https://www.azlyrics.com{SONG}"] = (200, lyrics_page())

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert progress.states()["lyrics"] == "done"
    assert result.details["lyrics"].endswith("lyrics from AZLyrics")
    lyrics = lyrics_from_json(get_song(conn, find_song(conn, "radiohead/creep").id).lyrics_json)
    assert (lyrics.provider, lyrics.url) == ("azlyrics", f"https://www.azlyrics.com{SONG}")
    assert len([u for u in sites.requests if "azlyrics.com" in u]) == 2


def test_a_lookup_azlyrics_has_nothing_for_says_so(cfg, conn, sites):
    serve_creep(sites, conn)
    sites.lyrics.clear()
    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert result.details["lyrics"].endswith("AZLyrics has none")
    assert find_song(conn, "radiohead/creep").lyrics_status == "missing"


def test_a_lookup_of_a_name_azlyrics_has_no_address_for_says_it_wasnt_asked(cfg, conn, sites):
    # Nothing asked is no miss: no request, no kv azlyrics:checked:, and the stage says why
    from caracole.azlyrics_fetch import CHECKED
    from caracole.db import kv_get
    from caracole.get import AZ_NO_ADDRESS

    result, _ = look_up(cfg, sites=sites, artist="宋冬野", title="斑马斑马")
    song = get_song(conn, result.song_id)
    assert not [u for u in sites.requests if "azlyrics.com" in u]
    assert kv_get(conn, f"{CHECKED}{song.id}") is None
    assert result.details["lyrics"] == f"LRCLIB has none; Megalobiz has no timed ones; {AZ_NO_ADDRESS}"
    assert song.lyrics_status == "missing"  # the sites that could be asked all answered a miss


def test_an_azlyrics_error_in_a_lookup_leaves_the_song_waiting_never_missing(cfg, conn, sites):
    serve_creep(sites, conn)
    sites.lyrics.clear()
    sites.pages["https://www.azlyrics.com/r/radiohead.html"] = (502, "Bad Gateway")
    result, _ = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")
    assert "502" in get_state(conn, "azlyrics").last_error
    assert find_song(conn, "radiohead/creep").lyrics_status == "pending"
    assert result.details["lyrics"]


def test_a_lookup_that_finds_lyrics_puts_them_on_the_auto_sheets_page(cfg, conn, sites):
    from conftest import add_song
    from helpers.azlyrics_site import POMME

    from caracole.autochords import ChordSegment, build_sheet
    from caracole.autochords.run import _keep
    from caracole.library import song_dir

    mark_built(conn, NOW)
    song = add_song(conn, "pomme", "mononoke")
    _keep(conn, cfg, song, build_sheet([ChordSegment(0.0, 4.0, "C")], title="mononoke", artist="pomme"), "none", None,
          "2026-10-30T13:42:00Z")
    sites.pages.update({f"https://www.azlyrics.com{path}": (200, page) for path, page in POMME.items()})

    result, _ = look_up(cfg, sites=sites, artist="pomme", title="mononoke")

    assert result.ok and result.details["lyrics"].endswith("lyrics from AZLyrics")
    folder = song_dir(cfg.library_dir, song)
    assert "Des mots inventés" in (folder / "sheet (auto).txt").read_text(encoding="utf-8")
    assert "Des mots inventés" in (folder / "sheet (auto).html").read_text(encoding="utf-8")


def test_the_words_of_a_caracole_with_no_pdfs_are_get_pys_own_and_the_computer_says_none():
    """The phone has no ChordPro, no wanted.txt and no index.html to write: the words its lookup says for them are
    get.py's (the conformance corpus records them, vectors/lookup/words.jsonl), and a lookup on the computer says none
    of them."""
    from caracole import get

    words = (get.ADDED, get.NO_PDFS, get.PAGES_MADE, get.LIBRARY_PAGE)
    assert all(isinstance(w, str) and w and w == w.strip() for w in words)
    assert len(set(words)) == len(words)
    source = Path(get.__file__).read_text(encoding="utf-8")
    for name in ("ADDED", "NO_PDFS", "PAGES_MADE", "LIBRARY_PAGE"):
        assert source.count(name) == 1, f"get.py uses {name}: it is the phone's alone"


def ireal_index(conn, *paths: str) -> None:
    """iReal Pro's forum's index as the nightly run reads its sitemaps: its threads, by their paths."""
    from caracole.ireal import page_url, parse_page_url

    conn.executemany("INSERT INTO ireal_index (path, thread, slug, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap-1')",
                     [parse_page_url(page_url(p)) for p in paths])


def test_a_lookup_of_a_standard_the_sheet_sites_lack_keeps_its_chart_from_irealpro(cfg, conn, sites):
    from helpers.ireal_site import BASE, THAD_JONES, fixture

    ireal_index(conn, THAD_JONES)
    sites.pages[f"{BASE}/{THAD_JONES}"] = (200, fixture("thread_groove-merchant-thad-jones.9518.html"))

    result, progress = look_up(cfg, sites=sites, artist="Thad Jones", title="Groove Merchant")

    # The sheet stage: neither UG nor LaCuerda has it, so it asks iReal Pro's forum.
    assert progress.states()["sheet"] == "done" and result.details["sheet"] == "chart kept from iReal Pro"
    assert [u for u in sites.requests if "irealpro" in u] == [f"{BASE}/{THAD_JONES}"]  # no sitemap: the night's
    here = folder(cfg, "Thad Jones", "Groove Merchant")
    assert "| [ch]Bb7[/ch] | [ch]Eb7[/ch]" in json.loads((here / "sheet.json").read_text(encoding="utf-8"))["content"]
    assert result.sheet == here / "sheet.txt"  # readable at once, before the lyrics are asked
    assert (here / "sheet.pdf").is_file()


def test_a_lookup_with_the_chart_you_picked_on_irealpro_records_the_pick(cfg, conn, sites):
    from helpers.ireal_site import BASE, THAD_JONES, fixture

    from caracole.overrides import IRealPick

    sites.pages[f"{BASE}/{THAD_JONES}"] = (200, fixture("thread_groove-merchant-thad-jones.9518.html"))
    picked = f"{BASE}/{THAD_JONES}#post-23346"  # in no index: the pick alone names it

    result, progress = look_up(cfg, sites=sites, artist="Thad Jones", title="Groove Merchant", ireal=picked)

    assert result.details["sheet"] == "chart kept from iReal Pro"
    assert f"[ireal] {BASE}/{THAD_JONES}post-23346" in result.details["song"]  # the post's own address
    assert load_overrides(cfg.overrides_file).ireal == {
        "thad-jones/groove-merchant": IRealPick("groove-merchant-thad-jones", 9518, 23346)}


@pytest.mark.parametrize(("artist", "thread", "page", "kept"), [
    ("Jerome Richardson", "RICHARDSON", "thread_groove-merchant-jerome-richardson.14294.html", "14294/48070/1"),
    ("Thad Jones", "THAD_JONES", "thread_groove-merchant-thad-jones.9518.html", "9518/38106/1")])
def test_a_thread_rows_fetch_keeps_its_chart_of_a_song_new_to_the_library(cfg, conn, sites, artist, thread, page, kept):
    # A search's row of a thread known by its name alone (search.search_ireal_threads): its Fetch is this lookup, the
    # thread's address with no post as the pick, of a song the library hasn't got, the index holding no thread read.
    # The thread's one page read, its chart of the title kept (Thad Jones's latest post of two), and the pick recorded.
    from helpers import ireal_site
    from helpers.ireal_site import BASE, fixture
    from test_search import ireal_sitemaps

    from caracole.library import kept_files
    from caracole.versions import get_version

    ireal_sitemaps(conn)
    conn.commit()
    url = f"{BASE}/{getattr(ireal_site, thread)}"
    sites.pages[url] = (200, fixture(page))

    result, progress = look_up(cfg, sites=sites, artist=artist, title="Groove Merchant", ireal=url)

    assert progress.states()["sheet"] == "done" and result.details["sheet"] == "chart kept from iReal Pro"
    assert [u for u in sites.requests if "irealpro" in u] == [url]
    assert "added to wanted.txt, line" in result.details["song"] and f"[ireal] {url}" in result.details["song"]
    [song] = [s for s in list_songs(conn) if s.title == "Groove Merchant"]
    tabs = {f.name: get_version(conn, f.version_id).tab_id for f in kept_files(conn, song.id)}
    assert tabs == {"sheet.json": kept, "sheet.txt": kept}


def test_a_chart_you_picked_that_its_thread_doesnt_hold_says_so_in_the_sheet_stage(cfg, conn, sites):
    # A thread of two charts of another title: the pick keeps none, and the sheet stage says so in iReal Pro's
    # forum's words, never Ultimate Guitar's, whose index has nothing of the song either.
    from helpers.ireal_site import BASE, link, thread_page

    path = "threads/blue-moon-richard-rogers.20000/"
    ireal_index(conn, path)
    conn.commit()
    sites.pages[f"{BASE}/{path}"] = (200, thread_page("Blue Moon - Richard Rogers", [
        (61, [link([("Blue Moon", "Rodgers Richard", "Ballad", "Eb", "[*AT44Eb^7   |C-7 F7 Z ")])]),
        (62, [link([("Blue Moon", "Rodgers Richard", "Ballad", "C", "[*AT44C^7   |A-7 D7 Z ")])])], path=path))

    result, progress = look_up(cfg, sites=sites, artist="Moon Richard Rogers", title="Blue", ireal=f"{BASE}/{path}")

    assert progress.states()["sheet"] == "skipped"
    assert result.details["sheet"] == "iReal Pro's forum: no chart titled “Blue” in that thread"


def test_a_song_no_thread_names_asks_irealpro_nothing_and_marks_nothing(cfg, conn, sites):
    # Nothing asked is no miss: the index names threads of other titles alone, so no candidate, no client, no request,
    # no ireal:checked: mark, and the sheet stage says Ultimate Guitar's words, none of the forum's.
    from helpers.ireal_site import RICHARDSON, THAD_JONES

    from caracole.db import kv_get

    ireal_index(conn, THAD_JONES, RICHARDSON)
    conn.commit()

    result, progress = look_up(cfg, sites=sites, artist="Thad Jones", title="Blue Monk")

    [song] = [s for s in list_songs(conn) if s.title == "Blue Monk"]
    assert not [u for u in sites.requests if "irealpro" in u] and "ireal" not in result.requests
    assert kv_get(conn, f"ireal:checked:{song.id}") is None
    assert "iReal" not in result.details["sheet"]


def test_a_lookup_of_a_song_with_a_sheet_asks_irealpro_nothing(cfg, conn, sites):
    serve_creep(sites, conn)

    result, progress = look_up(cfg, sites=sites, artist="Radiohead", title="Creep")

    assert "ireal" not in progress.states() and not [u for u in sites.requests if "irealpro" in u]
    assert "ireal" not in result.requests  # nothing to ask: no client made
