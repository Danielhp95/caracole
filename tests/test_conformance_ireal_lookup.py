"""iReal Pro's forum at a lookup, for the phone (docs/superpowers/specs/2026-12-06-ireal-pro-on-the-phone.md, lane C):
ireal_fetch.py's pass for one song and get.py's iReal Pro part of the sheet stage, replayed by the Kotlin port's
``core.sites.IRealFetch`` and ``core.lookup.sites.IRealStage`` (``core.testing.replays.IRealLookupReplay``).

**The world.** Each record a phone's database (``phone_schema``) holding iReal Pro's forum's index as the computer's
sync brings it: ``ireal_index``, the threads its sitemaps name (``World.index``), and, for a thread the computer read,
its page stored (``ireal_threads``, ``ireal_charts``: ``World.read``) and that page in the phone's HTTP cache (the
record's ``cache``), as a sync's pages come; its overrides as ``phone_overrides`` rows; its settings (kv
``phone:settings``) where a case turns the site off. Every request carries caracole's own user agent (``agent``).

**Vectors** (``vectors/lookup/ireal.jsonl``), a header, then scenario records (tests/helpers/scenario.py ``record``):

- ``fn`` ``caracole.ireal_fetch.ireal_sheets``: the pass as a lookup asks it (``kw.only`` the song's id,
  ``refresh_index=False``: the phone reads no sitemap); ``out.result`` its stats (``tried``, ``errors``,
  ``budget_exhausted``, ``failures`` each ``[song id, the error's class, its message]``, ``sitemaps``, ``kept``,
  ``missing``, ``shared`` the number of songs a shared folder held back), or ``raises``;
- ``fn`` ``caracole.get._Lookup._ireal``: get.py's iReal Pro part of the sheet stage through its envelope
  (``_Lookup.asking``), ``out.result`` its ``[state, detail]``, or null for None (nothing to ask: no client made, no
  request, no mark).

Each record's ``noted`` is what the phone writes and Python doesn't: each thread page ``ireal_index.store_thread_page``
stored, kv ``phone:read:ireal:<path>`` at the stamp it was stored at (core.index.Reads), for the next push to the
computer.

Stamps: songs.py's clock is ``ADDED`` while a world is made and the record's ``now`` while it runs; keep_file's
``created_at``, SQLite's clock, is the record's ``now`` once checked to be a time of that form now (what the phone's
``Kept.keepFile`` is given).
``write_info`` (info.json) is the phone's pages' (PhoneRender): no pass writes it here.

Regenerate with ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_ireal_lookup.py``.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from helpers.corpus import FIXTURES, VECTORS, check, fixture_ref, jsonl, phone_schema
from helpers.ireal_site import BASE, JAZZ_1460, RICHARDSON, THAD_JONES, link
from helpers.scenario import record

MADE_BY = "tests/test_conformance_ireal_lookup.py"
LOOKUP = VECTORS / "lookup" / "ireal.jsonl"

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
STAMP = "2026-12-06T12:00:00Z"
ADDED = "2026-11-01T00:00:00Z"
READ = datetime(2026, 11, 20, 3, 30, tzinfo=UTC)  # when the computer read the thread pages a sync brought
LATELY = "2026-11-20T12:00:00Z"  # less than 30 days before NOW
LONG_AGO = "2026-10-20T12:00:00Z"  # more than 30 days before NOW
HTML = [["content-type", "text/html; charset=utf-8"]]
_STAMPED = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
PHONE_READ = "phone:read:"  # core.index.Reads.READ

BASIE = "threads/groove-merchant.5000/"  # a thread named for the title alone
LATER = "threads/groove-merchant-thad-jones.9518/page-2"
FIXTURE = {THAD_JONES: "ireal/thread_groove-merchant-thad-jones.9518.html",
           RICHARDSON: "ireal/thread_groove-merchant-jerome-richardson.14294.html",
           JAZZ_1460: "ireal/thread_jazz-1460-standards.12753.html"}


def ok(body: Any, status: int = 200) -> dict[str, Any]:
    return {"status": status, "headers": HTML, "body": body if isinstance(body, dict) else {"text": body}}


def fixture(path: str) -> dict[str, Any]:
    return ok(fixture_ref(FIXTURE[path]))


GONE = ok("<html><body>Not found</body></html>", 404)


def page(path: str, title: str, posts: list[tuple[int, list[str]]]) -> str:
    """A small thread page as the forum's markup holds one: its canonical address, its forum, its title and a post
    each of ``posts``, ``(post id, chart links)``."""
    articles = "".join(
        f'<article class="message message--post" data-content="post-{n}"><div class="message-body">'
        + "".join(f'<a href="{html.escape(u, quote=True)}">a chart</a>' for u in links) + "</div></article>"
        for n, links in posts)
    return (f'<html><head><link rel="canonical" href="{BASE}/{path}"></head><body><div class="p-breadcrumbs">'
            f'<a href="/forums/jazz.6/">Jazz</a></div><h1 class="p-title-value">{html.escape(title)}</h1>{articles}'
            "</body></html>")


def chart(title: str, composer: str, music: str = "[T44Bb7   |Eb7   |Bb7   Z ", key: str = "Bb") -> str:
    return link([(title, composer, "Medium Swing", key, music)])


@contextmanager
def clock(stamp: str = ADDED) -> Iterator[dict[str, str]]:
    """songs.py's clock at ``stamp`` (``ADDED`` while a world is made, the record's now as it runs), and no info.json
    (the phone's pages'); each thread page stored noted as the phone notes it."""
    from caracole import ireal_index

    real = ireal_index.store_thread_page
    noted: dict[str, str] = {}

    def store(conn, page, now):
        real(conn, page, now)
        noted[f"{PHONE_READ}ireal:{page.path}"] = now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    with mock.patch("caracole.songs.utc_now_iso", lambda: stamp), \
            mock.patch("caracole.ireal_fetch.write_info", lambda *a, **k: None), \
            mock.patch.object(ireal_index, "store_thread_page", store):
        yield noted


def rows_of(o, written: dict[str, str]) -> list[dict[str, str]]:
    """The phone's ``phone_overrides`` rows of ``o`` (phone.sql), each written as its song's display."""
    from caracole import canonical as c
    from caracole.overrides import SONG_TABLES, song_entries

    rows = []
    for key in sorted({k for t in SONG_TABLES for k in getattr(o, t)} | set(o.ignore)):
        entries = song_entries(o, key)
        for table in (*SONG_TABLES, "ignore"):
            if table in entries:
                rows.append({"tbl": table, "key": key, "written": written.get(key, key),
                             "value": c.dumps(entries[table])})
    return sorted(rows, key=lambda r: (r["tbl"], r["key"]))


def stats_of(s) -> dict[str, Any]:
    return {"tried": s.tried, "errors": s.errors, "budget_exhausted": s.budget_exhausted,
            "failures": [[song.id, type(e).__name__, str(e)] for song, e in s.failures],
            "sitemaps": s.sitemaps, "kept": s.kept, "missing": s.missing, "shared": len(s.shared)}


class World:
    """A phone's library with iReal Pro's forum's index from the computer."""

    def __init__(self, tmp: Path, name: str, *, index: tuple[str, ...] = (), read: tuple[str, ...] = (),
                 toml: str = ""):
        from caracole import db
        from caracole.config import load_config

        self.dir = tmp / name
        self.dir.mkdir(parents=True)
        self.library = self.dir / "library"
        self.library.mkdir()
        (self.dir / "caracole.toml").write_text(
            f'library_dir = "{self.library}"\nstate_dir = "{self.dir / "state"}"\n'
            f'cache_dir = "{self.dir / "cache"}"\n{toml}', encoding="utf-8")
        self.cfg = load_config(self.dir / "caracole.toml", env={"HOME": str(self.dir / "home")})
        self.conn = db.connect(self.dir / "caracole.sqlite")
        phone_schema(self.conn)
        self.overrides = None
        self.written: dict[str, str] = {}
        self.cache: dict[str, Any] = {}
        self.n = 0
        self.index(*index, *read)
        for path in read:
            self.read(path)

    def index(self, *paths: str) -> None:
        """Threads the computer's sitemaps named."""
        from caracole.ireal import page_url, parse_page_url

        rows = [parse_page_url(page_url(p)) for p in paths]
        self.conn.executemany("INSERT OR REPLACE INTO ireal_index (path, thread, slug, key, sitemap) "
                              "VALUES (?, ?, ?, ?, 'sitemap-1')", [r for r in rows if r is not None])

    def read(self, path: str, body: str | None = None) -> None:
        """A thread page the computer read: stored in the index and kept in the phone's HTTP cache, as a sync brings
        them."""
        from caracole import ireal, ireal_index

        text = body if body is not None else (FIXTURES / FIXTURE[path]).read_text("utf-8")
        ireal_index.store_thread_page(self.conn, ireal.parse_thread_page(text, ireal.page_url(path)), READ)
        ireal_index.ensure_current_keys(self.conn)  # its keys' version, which the sync brings with them
        self.cache[f"GET {BASE}/{path}"] = {"status": 200, "fetched_at": "2026-11-20T03:30:00Z",
                                            "body": ({"text": body} if body is not None
                                                     else fixture_ref(FIXTURE[path]))}

    def song(self, artist: str, title: str):
        from caracole.normalize import identity_key
        from caracole.songs import get_song, upsert_song

        with clock():
            song_id, _ = upsert_song(self.conn, artists=[artist], title=title, album=None, duration_ms=None,
                                     isrc=None, source="wanted", source_id=identity_key(artist, title),
                                     added_at=ADDED)
        song = get_song(self.conn, song_id)
        self.written[song.key] = song.display
        return song

    def kv(self, key: str, value: str) -> None:
        from caracole.db import kv_set

        kv_set(self.conn, key, value)

    def pick(self, song, url: str) -> None:
        from caracole.overrides import add_ireal

        self.edit(lambda path: add_ireal(path, song.display, url))

    def edit(self, write) -> None:
        """overrides.toml written by one of overrides.py's writers (``write(path)``); the phone's rows of it follow."""
        from caracole.overrides import load_overrides

        path = self.dir / "overrides.toml"
        write(path)
        self.overrides = load_overrides(path)
        self.conn.execute("DELETE FROM phone_overrides")
        for row in rows_of(self.overrides, self.written):
            self.conn.execute("INSERT INTO phone_overrides (tbl, key, written, value) VALUES (?, ?, ?, ?)",
                              (row["tbl"], row["key"], row["written"], row["value"]))

    def settings(self) -> None:
        """The config's settings as the phone keeps them (kv ``phone:settings``)."""
        from caracole.politeness import settings_document

        self.kv("phone:settings", json.dumps(settings_document(self.cfg)))

    def keep(self, song, *, provider: str, tab_id: str, name: str = "sheet.txt", data: bytes = b"a sheet\n",
             kind: str = "chords", raw: dict | None = None) -> None:
        """A sheet the song keeps already."""
        from caracole.library import keep_file
        from caracole.versions import SHEET_KINDS, set_picks, upsert_version

        version = upsert_version(self.conn, provider=provider, tab_id=tab_id, song_id=song.id, slot="sheet",
                                 kind=kind, rating=0.0, votes=0, version=1, label=None, url=f"https://x/{tab_id}",
                                 raw=raw or {}, now=ADDED)
        keep_file(self.conn, self.library, song=song, version_id=version, name=name, data=data, rank=1)
        set_picks(self.conn, song.id, SHEET_KINDS, [version])
        self.conn.execute("UPDATE files SET created_at = ?", (ADDED,))

    def run(self, fn: str, case: str, song, answers: dict[str, dict[str, Any]], *, budget: int = 6,
            now: datetime = NOW) -> dict[str, Any]:
        from caracole.config import DEFAULT_USER_AGENT
        from caracole.get import LookupRequest, Progress, _Lookup
        from caracole.ireal_fetch import ireal_sheets
        from caracole.overrides import Overrides
        from caracole.songs import get_song

        def call(made):
            if fn.endswith("ireal_sheets"):
                return stats_of(ireal_sheets(self.conn, made["ireal"], self.library, self.cfg.rank, now,
                                             overrides=self.overrides, only={song.id}, refresh_index=False))
            lk = _Lookup(self.cfg, LookupRequest(song.artist, song.title), Progress(), runner=None, now=now,
                         clock=lambda: 0.0)
            lk.conn, lk.song, lk.overrides = self.conn, get_song(self.conn, song.id), self.overrides or Overrides()
            lk.clients = dict(made)
            out = lk._ireal()
            return list(out) if out is not None else None

        self.n += 1
        with clock(now.strftime("%Y-%m-%dT%H:%M:%SZ")) as noted:
            made = record(self.conn, self.library, fn=fn, case=case, call=call, kw={"only": [song.id]}, now=now,
                          clients={"ireal": {"budget": budget, "delay": [0.0, 0.0]}},
                          answers={f"GET {BASE}/{p}": a for p, a in answers.items()},
                          cache={"ireal": self.cache} if self.cache else None, cache_dir=self.dir / f"cache-{self.n}")
        done = made.get("out") or made["after"]
        _stamped(done, made["fixture"], now)
        self.conn.execute("UPDATE files SET created_at = ? WHERE created_at != ?", (ADDED, ADDED))
        done["noted"] = dict(sorted(noted.items()))
        made["agent"] = DEFAULT_USER_AGENT
        return made

    def close(self) -> None:
        self.conn.close()


def _stamped(done: dict[str, Any], before: list[dict[str, Any]], now: datetime) -> None:
    """keep_file's ``created_at``, SQLite's clock: each files row it wrote holds a time of that form now, recorded as
    the record's ``now``, the time the phone's writer is given."""
    old = {r["row"]["id"]: r["row"]["created_at"] for r in before if r.get("table") == "files"}
    for row in done["rows"].get("files", []):
        if old.get(row["id"]) == row["created_at"]:
            continue
        stamp = row["created_at"]
        assert _STAMPED.fullmatch(stamp), stamp
        at = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        assert abs(datetime.now(UTC) - at) < timedelta(minutes=5), stamp
        row["created_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")


PASS = "caracole.ireal_fetch.ireal_sheets"
STAGE = "caracole.get._Lookup._ireal"


def scenarios(tmp: Path) -> list[dict[str, Any]]:  # noqa: PLR0915 (one case after another)
    made: list[dict[str, Any]] = []
    n = iter(range(1000))

    def world(**kw: Any) -> World:
        return World(tmp, f"w{next(n)}", **kw)

    # Candidates from the index: the thread named for the song's artist read, its latest post's chart the sheet.
    w = world(index=(THAD_JONES, RICHARDSON))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a thread its slug names the artist of: read, its latest post's chart the sheet, every "
                            "chart of the song a version", song, {THAD_JONES: fixture(THAD_JONES)}))
    made.append(w.run(PASS, "the chart kept: nothing more is asked", song, {}, now=NOW + timedelta(hours=1)))
    w.close()

    # A thread named for someone else after the title is never read; the title alone's is, its chart by its composer.
    w = world(index=(THAD_JONES, RICHARDSON, BASIE))
    song = w.song("Count Basie", "Groove Merchant")
    made.append(w.run(PASS, "the composer rule: a thread of the title alone read, its chart by someone else a miss; "
                            "threads named for others never read", song,
                      {BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Jones Thad")])]))}))
    made.append(w.run(PASS, "a miss within 30 days asks nothing", song, {}, now=NOW + timedelta(days=29)))
    made.append(w.run(PASS, "a miss due again after 30 days: the thread read holds none of its charts, so no candidate is "
                            "left and nothing is asked or marked", song, {}, now=NOW + timedelta(days=31)))
    w.close()

    # A thread the computer read, from the phone's cache with no request.
    w = world(read=(JAZZ_1460,))
    song = w.song("Ella Fitzgerald", "Misty")
    made.append(w.run(PASS, "the Jazz 1460's chart by its title alone, from the cache with no request", song, {}))
    w.close()
    w = world(read=(THAD_JONES,))
    song = w.song("Count Basie", "Groove Merchant")
    made.append(w.run(PASS, "a thread read, its charts by someone else: no candidate, nothing asked", song, {}))
    w.close()
    w = world(read=(JAZZ_1460,), index=(THAD_JONES,))
    w.cache.clear()  # the page the computer read is no longer in the phone's cache
    song = w.song("Bill Evans", "Autumn Leaves")
    made.append(w.run(PASS, "a thread read whose page the cache lost: asked again, not stored again", song,
                      {JAZZ_1460: fixture(JAZZ_1460)}))
    w.close()

    # Nothing asked is no miss.
    w = world()
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "no index of the forum: nothing asked, nothing marked", song, {}))
    made.append(w.run(STAGE, "the stage: no index of the forum, nothing to ask", song, {}))
    w.close()
    w = world(index=(RICHARDSON, "threads/misty-erroll-garner.3861/"))
    song = w.song("Thad Jones", "Blue Monk")
    made.append(w.run(PASS, "a title no thread names: nothing asked, nothing marked", song, {}))
    w.close()

    # The thread gone, a 404: a miss once it answered.
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a thread gone: stored gone, a miss", song, {THAD_JONES: GONE}))
    w.close()

    # Picks.
    w = world(index=(THAD_JONES,))
    song = w.song("Count Basie", "Groove Merchant")
    w.pick(song, f"{BASE}/{THAD_JONES}")
    made.append(w.run(PASS, "the thread you picked, read alone, its chart kept whoever its composer is; its :pick",
                      song, {THAD_JONES: fixture(THAD_JONES)}))
    made.append(w.run(PASS, "the pick kept: nothing more is asked", song, {}, now=NOW + timedelta(hours=1)))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Count Basie", "Groove Merchant")
    w.pick(song, f"{BASE}/{THAD_JONES}post-99001")
    made.append(w.run(PASS, "a pick of a post on a later page: its own address asked, each hop a request, and its "
                            "page read out of the index", song, {
                                f"{THAD_JONES}post-99001": {"status": 301, "headers": [["location", f"{BASE}/{LATER}"]],
                                                            "body": {"text": ""}},
                                THAD_JONES: fixture(THAD_JONES),
                                LATER: ok(page(LATER, "Groove Merchant - Thad Jones", [
                                    (99001, [chart("Groove Merchant", "Jones Thad", "[T44Bb7   |Eb7   Z ")])]))}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Count Basie", "Groove Merchant")
    w.pick(song, f"{BASE}/{THAD_JONES}post-99002")
    made.append(w.run(PASS, "a pick of a post gone: a miss once its address answered", song, {
        THAD_JONES: fixture(THAD_JONES), f"{THAD_JONES}post-99002": GONE}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Count Basie", "Groove Merchant")
    w.pick(song, f"{BASE}/{THAD_JONES}post-99003")
    made.append(w.run(PASS, "a post's address that leads to a page without it: an error, never a miss", song, {
        THAD_JONES: fixture(THAD_JONES),
        f"{THAD_JONES}post-99003": {"status": 301, "headers": [["location", f"{BASE}/{RICHARDSON}"]],
                                    "body": {"text": ""}},
        RICHARDSON: fixture(RICHARDSON)}))
    w.close()
    w = world(read=(JAZZ_1460,))
    song = w.song("Someone", "Not In It")
    w.pick(song, f"{BASE}/{JAZZ_1460}")
    made.append(w.run(STAGE, "the stage: a pick whose thread holds no chart of the title, nor one alone", song, {}))
    w.close()

    # Errors are never misses.
    w = world(index=(BASIE,))
    song = w.song("Count Basie", "Groove Merchant")
    made.append(w.run(PASS, "every chart that would be the song's won't read: an error, never a miss", song, {
        BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Basie Count", "T4")])]))}))
    w.close()
    w = world(index=(BASIE,))
    song = w.song("Count Basie", "Groove Merchant")
    made.append(w.run(PASS, "a chart that won't read beside one that does: passed over", song, {
        BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Basie Count", "T4")]),
                                                  (8, [chart("Groove Merchant", "Basie Count")])]))}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a page that won't parse: an error, never a miss", song, {
        THAD_JONES: ok("<html><body><h1>Oops! We ran into some problems.</h1></body></html>")}))
    w.close()
    w = world(read=(THAD_JONES,))
    w.cache[f"GET {BASE}/{THAD_JONES}"]["body"] = {"text": "<html><body>cut sh"}
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a cached page that won't parse is asked for once more, and read", song, {
        THAD_JONES: fixture(THAD_JONES)}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a server error leaves the song for the next run", song, {
        THAD_JONES: ok("<html><body>Bad Gateway</body></html>", 502)}))
    w.close()
    blocked = {"status": 429, "headers": [["content-type", "text/plain"]], "body": {"text": "Too Many Requests"}}
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a block propagates and marks nothing", song, {THAD_JONES: blocked}))
    w.close()
    w = world(index=(BASIE, "threads/groove-merchant.5001/"))
    song = w.song("Count Basie", "Groove Merchant")
    made.append(w.run(PASS, "a spent budget ends the pass, no miss", song, {
        BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Jones Thad")])]))}, budget=1))
    w.close()

    # The songs that want no chart, and a chart the library lost.
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.keep(song, provider="ug", tab_id="101")
    made.append(w.run(PASS, "a song with a human sheet is never asked", song, {}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.keep(song, provider="auto", tab_id="auto", name="sheet (auto).txt", kind="auto")
    made.append(w.run(PASS, "a song with an auto sheet alone is asked, the chart kept beside it", song, {
        THAD_JONES: fixture(THAD_JONES)}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.keep(song, provider="ireal", tab_id="9518/38106/1", data=b"a chart\n")
    w.kv(f"ireal:checked:{song.id}", LATELY)
    from caracole.library import song_dir

    (song_dir(w.library, song) / "sheet.txt").unlink()
    made.append(w.run(PASS, "a kept chart the library lost is asked about again and written again", song, {
        THAD_JONES: fixture(THAD_JONES)}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.kv(f"ireal:checked:{song.id}", "not a time")
    made.append(w.run(PASS, "a checked record that is no time is older than any", song, {
        THAD_JONES: fixture(THAD_JONES)}))
    w.close()

    # A chart by the artist in hand: the next candidate is never read.
    w = world(index=(THAD_JONES, BASIE))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a chart by one of the song's artists in hand: the next candidate never read", song,
                      {THAD_JONES: fixture(THAD_JONES)}))
    w.close()

    # The forum sends a page where robots.txt closes: no page, nothing kept; the answer a miss.
    login = {"status": 303, "headers": [["location", f"{BASE}/login/"]], "body": {"text": ""}}
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(PASS, "a thread sent where robots.txt closes: no page, a miss", song, {THAD_JONES: login}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Count Basie", "Groove Merchant")
    w.pick(song, f"{BASE}/{THAD_JONES}post-99004")
    made.append(w.run(PASS, "a post's address sent where robots.txt closes: the first page's charts alone, none of "
                            "the post", song, {THAD_JONES: fixture(THAD_JONES), f"{THAD_JONES}post-99004": login}))
    w.close()

    # A pick never replaces a sheet you chose on another site; an ignored song and a title with no key ask nothing.
    from caracole.overrides import add_ignore, add_lacuerda, add_pin

    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.keep(song, provider="ug", tab_id="101")
    w.edit(lambda path: add_pin(path, song.display, ["https://tabs.ultimate-guitar.com/tab/101"]))
    w.pick(song, f"{BASE}/{THAD_JONES}")
    made.append(w.run(PASS, "a pick never replaces a UG tab you pinned: nothing asked", song, {}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.keep(song, provider="lacuerda", tab_id="thad_jones/groove_merchant-2", kind="acordes")
    w.edit(lambda path: add_lacuerda(path, song.display, "https://acordes.lacuerda.net/thad_jones/groove_merchant"))
    w.pick(song, f"{BASE}/{THAD_JONES}")
    made.append(w.run(PASS, "a pick never replaces a LaCuerda sheet you picked: nothing asked", song, {}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.keep(song, provider="ug", tab_id="102")
    w.pick(song, f"{BASE}/{THAD_JONES}")
    made.append(w.run(PASS, "a pick replaces a UG sheet you didn't pin", song, {THAD_JONES: fixture(THAD_JONES)}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.edit(lambda path: add_ignore(path, song.display))
    made.append(w.run(PASS, "an ignored song is left alone", song, {}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "?")
    made.append(w.run(PASS, "a title with no key: no candidate, nothing asked", song, {}))
    w.close()

    # A chart whose words cover the song's lyrics is complete: the auto sheet goes.
    from caracole.lyrics import Lyrics

    w = world(index=(BASIE,))
    song = w.song("Count Basie", "Groove Merchant")
    w.keep(song, provider="auto", tab_id="auto", name="sheet (auto).txt", kind="auto")
    w.conn.execute("UPDATE songs SET lyrics_status = 'found', lyrics_json = ? WHERE id = ?",
                   (Lyrics(plain="Count Basie Medium Swing", synced=None, instrumental=False, duration=None,
                           lrclib_id=None).to_json(), song.id))
    made.append(w.run(PASS, "a chart that covers the song's lyrics (its by-line, here) retires the auto sheet", song, {
        BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Basie Count")])]))}))
    w.close()
    w = world(index=(BASIE,))
    song = w.song("Count Basie", "Groove Merchant")
    w.keep(song, provider="auto", tab_id="auto", name="sheet (auto).txt", kind="auto", raw={"asked": True})
    w.conn.execute("UPDATE songs SET lyrics_status = 'found', lyrics_json = ? WHERE id = ?",
                   (Lyrics(plain="Count Basie Medium Swing", synced=None, instrumental=False, duration=None,
                           lrclib_id=None).to_json(), song.id))
    made.append(w.run(PASS, "a chart that covers the song's lyrics leaves an auto sheet the owner asked for", song, {
        BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Basie Count")])]))}))
    w.close()

    # A chart that would go where another song keeps its sheet: kept nowhere, the song waits (a shared folder).
    from caracole.library import MAX_NAME_BYTES

    long = "Groove Merchant " + "x" * MAX_NAME_BYTES
    w = world(index=(BASIE,))
    other = w.song("Count Basie", long + " one")
    w.keep(other, provider="ug", tab_id="103")
    song = w.song("Count Basie", long + " two")
    w.pick(song, f"{BASE}/{BASIE}")
    one = {BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Basie Count")])]))}
    made.append(w.run(PASS, "a chart picked that would go where another song keeps its sheet: kept nowhere, the song "
                            "waits", song, one))
    w.close()
    w = world(index=(BASIE,))
    other = w.song("Count Basie", long + " one")
    w.keep(other, provider="ug", tab_id="103")
    song = w.song("Count Basie", long + " two")
    w.pick(song, f"{BASE}/{BASIE}")
    made.append(w.run(STAGE, "the stage: a chart that would go where another song keeps its sheet", song, one))
    w.close()

    # The charts' keys made again after a change to caracole's keys, with no request.
    w = world(read=(JAZZ_1460,))
    w.conn.execute("UPDATE ireal_charts SET title_key = 'stale'")
    w.conn.execute("DELETE FROM kv WHERE key = 'ireal:charts:keys'")
    song = w.song("Ella Fitzgerald", "Misty")
    made.append(w.run(PASS, "the charts' title keys made again from their titles first", song, {}))
    w.close()

    # The stage's words: what the pass came to, and what the envelope says.
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(STAGE, "the stage: a chart kept", song, {THAD_JONES: fixture(THAD_JONES)}))
    w.close()
    w = world(index=(BASIE,))
    song = w.song("Count Basie", "Groove Merchant")
    made.append(w.run(STAGE, "the stage: no chart of it there", song, {
        BASIE: ok(page(BASIE, "Groove Merchant", [(7, [chart("Groove Merchant", "Jones Thad")])]))}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(STAGE, "the stage: a block, its cooldown recorded", song, {THAD_JONES: blocked}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(STAGE, "the stage: an error, recorded", song, {
        THAD_JONES: ok("<html><body>Bad Gateway</body></html>", 502)}))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(STAGE, "the stage: the lookup's asks spent", song, {}, budget=0))
    w.close()
    w = world(index=(THAD_JONES,))
    song = w.song("Thad Jones", "Groove Merchant")
    w.kv("provider:ireal", json.dumps({"cooldown_until": "2026-12-07T12:00:00Z", "consecutive_blocks": 1,
                                       "consecutive_errors": 0, "last_ok": None, "last_error": None}))
    made.append(w.run(STAGE, "the stage: the forum cooling down, nothing asked", song, {}))
    w.close()
    w = world(index=(THAD_JONES,), toml="[providers.ireal]\nenabled = false\n")
    w.settings()
    song = w.song("Thad Jones", "Groove Merchant")
    made.append(w.run(STAGE, "the stage: the forum turned off, nothing asked", song, {}))
    w.close()
    return made


@pytest.fixture(scope="module")
def made(tmp_path_factory) -> list[dict[str, Any]]:
    return scenarios(tmp_path_factory.mktemp("ireal-lookup"))


def test_the_lookup_vectors(made):
    check(LOOKUP, jsonl(made, corpus="lookup", made_by=MADE_BY))


def test_the_vectors_are_the_same_on_another_run(made, tmp_path):
    assert scenarios(tmp_path) == made


def _done(r: dict[str, Any]) -> dict[str, Any]:
    return r.get("out") or r["after"]


def test_the_cases_come_to_what_they_say(made):
    by = {r["case"]: r for r in made}
    first = _done(by["a thread its slug names the artist of: read, its latest post's chart the sheet, every chart of "
                     "the song a version"])
    assert first["result"]["kept"] == 1 and first["requests"] == [f"GET {BASE}/{THAD_JONES}"]
    assert sorted(f["name"] for f in first["rows"]["files"]) == ["sheet.json", "sheet.txt"]
    assert first["noted"] == {f"{PHONE_READ}ireal:{THAD_JONES}": STAMP}
    cached = _done(by["the Jazz 1460's chart by its title alone, from the cache with no request"])
    assert cached["result"]["kept"] == 1 and cached["requests"] == [] and cached["read_cached"]
    assert cached["noted"] == {}
    for case in ("no index of the forum: nothing asked, nothing marked",
                 "a title no thread names: nothing asked, nothing marked",
                 "a thread read, its charts by someone else: no candidate, nothing asked"):
        done = _done(by[case])
        assert done["result"]["tried"] == 0 and done["requests"] == [] and done["kv"] == {}, case
    assert _done(by["the stage: no index of the forum, nothing to ask"])["result"] is None
    assert _done(by["the stage: a chart kept"])["result"] == ["done", "chart kept from iReal Pro"]
    assert _done(by["the stage: a pick whose thread holds no chart of the title, nor one alone"])["result"] == [
        "skipped", "iReal Pro's forum: no chart titled “Not In It” in that thread"]
    assert by["a block propagates and marks nothing"]["raises"]["type"] == "ProviderBlocked"
    assert _done(by["a spent budget ends the pass, no miss"])["result"]["budget_exhausted"]
    for case in ("every chart that would be the song's won't read: an error, never a miss",
                 "a page that won't parse: an error, never a miss",
                 "a post's address that leads to a page without it: an error, never a miss"):
        done = _done(by[case])
        assert done["result"]["failures"] and not any(k.startswith("ireal:checked:") for k in done["kv"]), case
