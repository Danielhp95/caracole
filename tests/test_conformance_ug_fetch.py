"""UG's lookup path, for the phone's lanes ug-fetch-sheet (core.ug's ``UgFetch.processSong`` and ``keepVersion``,
``internal/fetch/``) and ug-fetch-artist (the artist-page route, ``ArtistRoute`` and ``internal/fetch/ArtistPages``;
``VersionsCommands``) to replay: scenario records (tests/helpers/scenario.py, the corpus spec's "Scenario records")
of ``ug/fetch.py``'s ``process_song`` and ``keep_version``, and of versions_cmd.py's ``keep`` and ``keep_more``, over
a fake Ultimate Guitar.

**The world.** One song, "Soda Stereo - Persiana Americana", matched to ``soda-stereo/persiana-americana`` with ten
synthetic lyric lines, and the offline index's tabs of it, whose pages (helpers/ug_pages.py, at their slugged URLs)
each list the other versions of their type: chords 101 (every line), 102 (half of them, the best rated), 103 (nine
lines, an acoustic slug), 104 and 105 (listed alone), the text tabs 201 and 202, and versions rated low that
``keep_version``'s cases ask for. The real page of tests/fixtures/ug/tab_chords.html, by fixture reference, is a pin's
sheet, so that ``sheet.json`` is UG's raw in UG's key order, its floats as ``repr`` writes them.

**Vectors** (``vectors/lookup/``):

- ``ug_sheet.jsonl``: ``{fn: "caracole.ug.fetch.process_song", case, fixture, kw: {song, passes}, now, clients,
  cache, answers, out | raises + after}``: each pass of ``passes`` (``{guitar, max_pages_per_group,
  guitar_pages_per_group, versions, rank}``, ``rank`` every field of ``RankPolicy`` by Python's names) is
  ``process_song(FetchContext(…), song, guitar=…)`` in turn, through one client, as a lookup's sheet stage then its
  ug stage ask (get.py ``_fetch_context``: the first pass ``max_pages_per_group`` 1, ``scored_sheets`` 1,
  ``versions`` False); ``out.result`` each pass's ``SongFetchOutcome``.
- ``ug_sheet_stages.jsonl``: get.py's words for the two UG stages: ``{fn: "caracole.get._Lookup._sheet_from_ug"`` or
  ``"….ug", kw: {outcome}, out}``, what the sheet stage (``[state, detail]``) and the ug stage (its detail) say a pass
  that came to ``outcome`` (``{sheet, tab, kept_versions}``) did; and ``{fn: "caracole.get._Lookup._ug_ready", kw:
  {song, index, kv, overrides}, out}``, why Ultimate Guitar has nothing to fetch for a song (None: it has), its
  artist known as ``artist_is_known`` knows it (``song``'s artists, the offline index's artist keys, kv, and
  overrides.toml's ``alias`` and ``artist_url``).
- ``ug_keep.jsonl``: ``{fn: "caracole.ug.fetch.keep_version", case, fixture, kw: {song, tabs, pass}, …}``:
  ``keep_version`` of each of ``tabs`` in turn (a context of its own each, ``pass`` as above), over a library the
  lookup filled, through one client: each of its answers (kept, same, held, sheet, gone, unreadable, closed, no text,
  unknown), ``out.result`` the list of them.

- ``ug_artist.jsonl``: ``process_song`` records as ``ug_sheet.jsonl``'s, of a song the index can't place (not found:
  "Soda Stereo - Té Para Tres", whose tabs UG lists by bare ids) looked up on its artist's page
  (``www.ultimate-guitar.com/artist/soda_stereo_2946``): the page learned from a slugged tab of another of their songs
  (``LEARN_TRIES`` at most) or pasted under ``[artist_url]`` (a tab page read once, kv ``ug:pasted_tab:<tab>``, and
  what it leads to when it leads nowhere), the chords list then the lists its filter bar offers, read until the title's entries end and
  ``artist_pages_per_kind`` pages at most, 30 days from the cache (a stale copy no answer once the budget is spent),
  the unfiltered page when a list answers 404, a page gone; titles as ``_best_title`` takes them (``TITLE_MATCH``,
  ``TITLE_MARGIN``), ``[reject]``; and a matched song whose index tabs hold no chords. Each record also carries
  ``noted``, the artist pages a store kept tabs of, each at the lookup's time or its read's where later (what the phone
  notes for its next push to the computer, kv ``phone:read:ug:<page>``, which Python doesn't), ``artist_known`` (``artist_is_known`` before
  the pass) and ``paste_problem`` (``pasted_page_problem`` after it, a pair or null).
- ``commands_versions.jsonl``: ``{fn: "caracole.versions_cmd", case, fixture, kw: {song, turns}, …}``: each turn
  (``{command: "keep", tab}`` or ``{command: "keep_more", tab: null}``) run in turn with ``progress`` on, as caracole
  serve queues them, through the record's client (each command's own count of requests, the cache, pace and events
  shared), its pages standing still (``render_all``, ``write_pages``: the phone's runner makes them at the ``pdf`` and
  ``pages`` stages' running events); ``out.result`` each turn's ``{"lines"}`` (``phone_lines``: what the phone's
  ``VersionsCommands`` says, its last line last, the library's folder written ``{library}``) or ``{"error"}``, a
  refusal's words (``_common.fail``).

The overrides of a case (pins, ``[block]``, ``[lacuerda]``, ``[artist_url]``, ``[reject]``) are written to an
overrides.toml with overrides.py's writers and read back by ``load_overrides``; the fixture carries them as the phone
holds them, ``phone_overrides`` rows (``tbl``, the key, the name written, the canonical JSON of the value as
``overrides.song_entries`` gives it, an ``[artist_url]``'s its page), which ``Overrides.read`` reads.

Stamps: songs.py's clock (``utc_now_iso``) is the record's ``now`` while the world is made and each pass runs.
library.keep_file stamps ``created_at`` with SQLite's clock, which no record can fix: a ``files`` row a pass wrote is
checked to hold a time of that form now, then recorded as the record's ``now``, the time the phone's
``Kept.keepFile`` is given (tests/test_conformance_library_writes.py's rule). ``write_info`` (info.json) is the
viewer's, M5's: no pass writes it here (``ug.fetch.write_info`` stands still), as the phone writes none.

Regenerate with ``CARACOLE_CORPUS=write`` (tests/conformance/README.md).
"""

from __future__ import annotations

import dataclasses
import json
import re
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator
from unittest import mock

import httpx
import pytest

from helpers.corpus import VECTORS, check, fixture_ref, jsonl, phone_schema
from helpers.scenario import record
from helpers.ug_pages import make_artist_page_html, make_tab_page_html, version_dict

MADE_BY = "tests/test_conformance_ug_fetch.py"
LOOKUP = VECTORS / "lookup"
SHEET = LOOKUP / "ug_sheet.jsonl"
STAGES = LOOKUP / "ug_sheet_stages.jsonl"
KEEP = LOOKUP / "ug_keep.jsonl"
ARTIST_ROUTE = LOOKUP / "ug_artist.jsonl"
VERSIONS_CMD = LOOKUP / "commands_versions.jsonl"

NOW = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
STAMP = "2026-11-03T12:00:00Z"
ADDED = "2026-10-01T00:00:00Z"
STAMP_SHAPE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
TAB = "https://tabs.ultimate-guitar.com/tab/"
SODA_URL = "https://www.ultimate-guitar.com/artist/soda_stereo_2946"
ARTIST, TITLE = "Soda Stereo", "Persiana Americana"
ARTIST_KEY, SONG_KEY = "soda-stereo", "persiana-americana"
DISPLAY = f"{ARTIST} - {TITLE}"
HTML = [["content-type", "text/html; charset=utf-8"]]
UG_TYPES = {"chords": "Chords", "tabs": "Tabs", "pro": "Pro", "official": "Official"}

# Synthetic lyrics: ten distinct lines, in two stanzas.
LINES = [
    "walking down the river road tonight",
    "counting every lantern on the shore",
    "the wind is singing softly in the pines",
    "and nobody remembers what we were",
    "hold the silver morning in your hands",
    "every window glowing like a promise",
    "we kept the summer folded in a letter",
    "until the rain forgot to say goodbye",
    "carry me across the sleeping valley",
    "where the paper boats are waiting still",
]
LYRICS = "\n".join(LINES[:5]) + "\n\n" + "\n".join(LINES[5:])

# UG's 404 page has no js-store; a page that won't parse (a maintenance page) has none either.
NOT_FOUND = "<!DOCTYPE html>\n<html><head><title>Oops! We couldn't find that page.</title></head><body></body></html>\n"
UNREADABLE = "<!DOCTYPE html>\n<html><head><title>Maintenance</title></head><body>Back soon</body></html>\n"

# The passes a lookup makes (get.py ``_fetch_context``): the sheet stage's, then the ug stage's.
FIRST = {"guitar": False, "max_pages_per_group": 1, "guitar_pages_per_group": 1, "versions": False, "scored_sheets": 1}
REST = {"guitar": True, "max_pages_per_group": 3, "guitar_pages_per_group": 1, "versions": True, "scored_sheets": 3}


# --- the world ------------------------------------------------------------------------------------------------


def slugged(tab_id: int, kind: str = "chords", song: str = SONG_KEY) -> str:
    return f"{TAB}{ARTIST_KEY}/{song}-{kind}-{tab_id}"


def sheet_markup(tag: str, lines: list[str]) -> str:
    """A chords-over-lyrics sheet in UG markup; the line ``tag`` tells which version it is."""
    rows = ["[Intro]", tag, ""]
    for line in lines:
        rows += ["[tab][ch]Am[/ch]       [ch]F[/ch]       [ch]C[/ch]", f"{line}[/tab]"]
    return "\r\n".join(rows)


def tab_markup(tag: str) -> str:
    return "\r\n".join(["[Riff]", tag, "[tab]e|-----0-----|", "B|---1---1---|[/tab]"])


@dataclasses.dataclass
class Version:
    """One version of the world's song as UG lists it, and its page's text (None: a page with no text)."""

    tab_id: int
    kind: str = "chords"
    rating: float = 4.5
    votes: int = 10
    number: int = 1
    content: str | None = None
    url: str | None = None  # its tab_url: by default its slugged page
    extra: dict[str, Any] = dataclasses.field(default_factory=dict)

    def listed(self) -> dict[str, Any]:
        return version_dict(self.tab_id, type=UG_TYPES[self.kind], version=self.number, rating=self.rating,
                            votes=self.votes, song=TITLE, artist=ARTIST, song_id=67624,
                            tab_url=self.url or slugged(self.tab_id, self.kind), **self.extra)


VERSIONS = {v.tab_id: v for v in [
    Version(101, rating=4.5, votes=50, number=1, content=sheet_markup("version 101", LINES)),
    Version(102, rating=4.9, votes=200, number=2, content=sheet_markup("version 102", LINES[:5])),
    Version(103, rating=4.7, votes=30, number=3, content=sheet_markup("version 103", LINES[:9]),
            url=slugged(103, song=f"{SONG_KEY}-acoustic")),
    Version(104, rating=4.2, votes=5, number=4, content=sheet_markup("version 104", LINES)),
    Version(105, rating=1.0, votes=1, number=5, content=sheet_markup("version 104", LINES)),  # 104's very text
    Version(107, rating=1.0, votes=1, number=7, content=tab_markup("tab 202")),  # the text tab 202's text
    Version(108, rating=1.0, votes=1, number=8, content=sheet_markup("version 108", LINES[:2])),
    Version(109, rating=1.0, votes=1, number=9, content=sheet_markup("version 109", LINES[:2])),
    Version(110, rating=1.0, votes=1, number=10, content=sheet_markup("version 110", LINES[:2])),
    Version(111, rating=1.0, votes=1, number=11, content=sheet_markup("version 111", LINES[:2])),
    Version(201, kind="tabs", rating=4.6, votes=40, number=1, content=tab_markup("tab 201")),
    Version(202, kind="tabs", rating=4.8, votes=90, number=2, content=tab_markup("tab 202")),
]}
# The versions the sheet's cases list (the rest are keep_version's).
CORE = {k: VERSIONS[k] for k in (101, 102, 103, 104, 108, 201, 202)}
OFFICIAL = Version(9001, kind="official", rating=4.9, votes=900, url=f"{TAB}{ARTIST_KEY}/{SONG_KEY}-official-9001")
# The index's tabs of the song: (tab id, song key, type). 104 and the rest are listed on the pages alone.
INDEX = [(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords"), (103, f"{SONG_KEY}-acoustic", "chords"),
         (201, SONG_KEY, "tabs"), (202, SONG_KEY, "tabs")]


def page_of(tab_id: int, *, versions: dict[int, Version] | None = None, content: str | None | bool = True,
            type_: str | None = None) -> str:
    """The tab page of ``tab_id``: its own tab and the other versions of its type, UG's Official among them."""
    versions = versions or CORE
    own = versions[tab_id]
    tab = own.listed()
    if type_ is not None:
        tab["type"] = type_
    others = [v.listed() for v in versions.values() if v.kind == own.kind and v.tab_id != tab_id]
    if own.kind == "chords":
        others.append(OFFICIAL.listed())
    text = own.content if content is True else content
    return make_tab_page_html(tab, others, content=text, artist_url=SODA_URL)


def ok(body: Any) -> dict[str, Any]:
    return {"status": 200, "headers": HTML, "body": body}


def answer_of(tab_id: int, **kw: Any) -> tuple[str, dict[str, Any]]:
    v = VERSIONS[tab_id]
    return f"GET {v.url or slugged(tab_id, v.kind)}", ok(page_of(tab_id, **kw))


def answers_of(*tab_ids: int, versions: dict[int, Version] | None = None) -> dict[str, dict[str, Any]]:
    return dict(answer_of(t, versions=versions) for t in tab_ids)


def cached(answers: dict[str, dict[str, Any]], fetched_at: str = "2026-11-03T11:00:00Z") -> dict[str, Any]:
    """Answers as the HTTP cache holds them."""
    return {"ug": {r: {"status": a["status"], "fetched_at": fetched_at, "body": a["body"]} for r, a in answers.items()}}


@contextmanager
def clock() -> Iterator[None]:
    """songs.py's clock at the record's ``now``, and no info.json (the viewer's, M5's)."""
    with mock.patch("caracole.songs.utc_now_iso", lambda: STAMP), \
            mock.patch("caracole.ug.fetch.write_info", lambda *a, **k: None):
        yield


def canonical(value: Any) -> str:
    from caracole import canonical as c

    return c.dumps(value)


class World:
    """A library of one song, its database, its overrides.toml and its offline index."""

    def __init__(self, tmp: Path, name: str, *, index: list[tuple[int, str, str]] | None = None,
                 artist: str = ARTIST, title: str = TITLE, match: tuple[str, str] = (ARTIST_KEY, SONG_KEY),
                 lyrics: str | None = LYRICS):
        from caracole import db
        from caracole.lyrics import Lyrics
        from caracole.normalize import identity_key
        from caracole.songs import update_song, upsert_song

        self.dir = tmp / name
        self.dir.mkdir(parents=True)
        self.conn = db.connect(self.dir / "caracole.sqlite")
        phone_schema(self.conn)
        self.library = self.dir / "library"
        self.library.mkdir()
        self.overrides_file = self.dir / "overrides.toml"
        self.display = f"{artist} - {title}"
        self.records = 0
        with clock():
            self.song_id, _ = upsert_song(self.conn, artists=[artist], title=title, album=None, duration_ms=213000,
                                          isrc=None, source="wanted", source_id=identity_key(artist, title),
                                          added_at=ADDED)
            fields: dict[str, Any] = {"match_decision": "accept", "match_step": "exact", "match_score": 100.0,
                                      "match_artist_key": match[0], "match_song_key": match[1],
                                      "matched_at": ADDED, "ug_dirty": True}
            if lyrics is not None:
                found = Lyrics(plain=lyrics, synced=None, instrumental=False, duration=213.0, lrclib_id=7)
                fields |= {"lyrics_status": "found", "lyrics_json": found.to_json(), "lyrics_at": ADDED}
            update_song(self.conn, self.song_id, **fields)
        for tab_id, song_key, kind in INDEX if index is None else index:
            path = f"{match[0]}/{song_key}-{kind}-{tab_id}" if song_key else ""
            self.conn.execute(
                "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                "VALUES (?, ?, ?, ?, 'last', ?, ?)", (tab_id, match[0], song_key or match[1], kind, ADDED, path))

    @property
    def song(self):
        from caracole.songs import get_song

        return get_song(self.conn, self.song_id)

    def overrides(self):
        from caracole.overrides import load_overrides

        return load_overrides(self.overrides_file)

    def write_overrides(self, edit) -> None:
        """``edit(path)`` writes overrides.toml with overrides.py's writers; the phone's rows of it follow."""
        edit(self.overrides_file)
        self.conn.execute("DELETE FROM phone_overrides")
        for row in rows_of(self.overrides(), self.display):
            self.conn.execute("INSERT INTO phone_overrides (tbl, key, written, value) VALUES (?, ?, ?, ?)",
                              (row["tbl"], row["key"], row["written"], row["value"]))

    def context(self, client, spec: dict[str, Any]):
        from caracole.config import RankPolicy
        from caracole.ug.fetch import FetchContext

        return FetchContext(conn=self.conn, client=client, overrides=self.overrides(),
                            rank=dataclasses.replace(RankPolicy(), scored_sheets=spec["scored_sheets"]),
                            library_dir=self.library, now=NOW, max_pages_per_group=spec["max_pages_per_group"],
                            guitar_pages_per_group=spec["guitar_pages_per_group"], versions=spec["versions"])

    def settle(self) -> None:
        """The files' ``created_at`` at the record's ``now`` (SQLite's clock wrote them)."""
        self.conn.execute("UPDATE files SET created_at = ?", (STAMP,))

    def run(self, passes: list[dict[str, Any]], pages: dict[str, dict[str, Any]]) -> None:
        """``passes`` of ``process_song`` before a case, through a client answering ``pages``: the library a lookup
        left."""
        from caracole.ug.fetch import process_song

        with self.client(pages) as client, clock():
            for spec in passes:
                process_song(self.context(client, spec), self.song, guitar=spec["guitar"])
        self.settle()

    def keep(self, tab_id: int, pages: dict[str, dict[str, Any]]) -> str:
        from caracole.ug.fetch import keep_version

        with self.client(pages) as client, clock():
            said = keep_version(self.context(client, REST), self.song, tab_id)
        self.settle()
        return said

    @contextmanager
    def client(self, pages: dict[str, dict[str, Any]]):
        from caracole import config
        from caracole.http import PoliteClient

        def handler(request: httpx.Request) -> httpx.Response:
            a = pages.get(f"GET {request.url}")
            if a is None:
                return httpx.Response(404, content=NOT_FOUND.encode())
            return httpx.Response(a["status"], headers=[tuple(h) for h in a.get("headers", [])],
                                  content=a["body"].encode("utf-8"))

        client = PoliteClient("ug", dataclasses.replace(config.DEFAULT_PROVIDERS["ug"], budget=100, delay=(0.0, 0.0)),
                              self.dir / "setup-cache", user_agent=config.DEFAULT_USER_AGENT,
                              transport=httpx.MockTransport(handler), sleep=lambda s: None, clock=lambda: 0.0,
                              wall_clock=lambda: NOW)
        try:
            yield client
        finally:
            client.close()

    def record(self, fn: str, case: str, call, kw: dict[str, Any], answers: dict[str, dict[str, Any]],
               cache: dict[str, Any] | None = None, budget: int = 6) -> dict[str, Any]:
        self.records += 1
        with clock():
            made = record(self.conn, self.library, fn=fn, case=case, call=call, kw=kw, now=NOW,
                          clients={"ug": {"budget": budget, "delay": [0.0, 0.0]}}, answers=answers, cache=cache,
                          cache_dir=self.dir / f"cache-{self.records}")
        _stamped(made)
        done = made.get("out") or made["after"]
        made["answers"] = {r: a for r, a in made["answers"].items() if r in done["requests"]}  # what was asked alone
        self.settle()
        return made

    def process(self, case: str, passes: list[dict[str, Any]], answers: dict[str, dict[str, Any]],
                cache: dict[str, Any] | None = None, budget: int = 6) -> dict[str, Any]:
        from caracole.config import RankPolicy
        from caracole.ug.fetch import process_song

        def call(clients):
            return [process_song(self.context(clients["ug"], spec), self.song, guitar=spec["guitar"])
                    for spec in passes]

        def written(spec: dict[str, Any]) -> dict[str, Any]:
            rank = dataclasses.asdict(dataclasses.replace(RankPolicy(), scored_sheets=spec["scored_sheets"]))
            return {k: v for k, v in spec.items() if k != "scored_sheets"} | {"rank": rank}

        return self.record("caracole.ug.fetch.process_song", case, call,
                           {"song": self.song_id, "passes": [written(p) for p in passes]}, answers, cache, budget)

    def keep_record(self, case: str, tabs: list[int], answers: dict[str, dict[str, Any]],
                    cache: dict[str, Any] | None = None) -> dict[str, Any]:
        """``keep_version`` of each of ``tabs`` in turn, through one client, each with a context of its own."""
        from caracole.config import RankPolicy
        from caracole.ug.fetch import keep_version

        spec = {k: v for k, v in REST.items() if k != "scored_sheets"} | {
            "rank": dataclasses.asdict(RankPolicy())}
        return self.record("caracole.ug.fetch.keep_version", case,
                           lambda clients: [keep_version(self.context(clients["ug"], REST), self.song, t)
                                            for t in tabs],
                           {"song": self.song_id, "tabs": tabs, "pass": spec}, answers, cache, budget=10)

    def close(self) -> None:
        self.conn.close()


def rows_of(o, display: str) -> list[dict[str, str]]:
    """The phone's ``phone_overrides`` rows of ``o``, whose one song is ``display``, as the phone holds overrides.toml
    (phone.sql): the song tables (and ``ignore``) by identity key, ``artist_url`` by the artist's key (written
    under the name the entry is), ``block`` by tab id."""
    from caracole.overrides import SONG_TABLES, song_entries

    rows = []
    keys = sorted({k for t in SONG_TABLES for k in getattr(o, t)} | set(o.ignore))
    for key in keys:
        entries = song_entries(o, key)
        for table in (*SONG_TABLES, "ignore"):
            if table in entries:
                rows.append({"tbl": table, "key": key, "written": display, "value": canonical(entries[table])})
    for artist, page in o.artist_url.items():
        rows.append({"tbl": "artist_url", "key": artist, "written": o.artist_url_names.get(artist, artist),
                     "value": canonical(page)})
    for tab in sorted(o.block):
        rows.append({"tbl": "block", "key": str(tab), "written": str(tab), "value": canonical(True)})
    return sorted(rows, key=lambda r: (r["tbl"], r["key"]))


def _stamped(made: dict[str, Any]) -> None:
    """keep_file's ``created_at``, SQLite's clock: each ``files`` row a pass wrote holds a time of that form now,
    recorded as the record's ``now``; a table whose rows are then as before is no change."""
    done = made.get("out") or made["after"]
    rows = done["rows"]
    if "files" not in rows:
        return
    before = [r["row"] for r in made["fixture"] if r.get("table") == "files"]
    old = {r["id"]: r for r in before}
    for row in rows["files"]:
        was = old.get(row["id"])
        if was is not None and was["created_at"] == row["created_at"]:
            continue
        stamp = row["created_at"]
        assert STAMP_SHAPE.fullmatch(stamp), stamp
        at = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        assert abs(datetime.now(UTC) - at) < timedelta(minutes=5), stamp
        row["created_at"] = STAMP
    if rows["files"] == before:
        del rows["files"]


# --- process_song's cases ---------------------------------------------------------------------------------------


def two_passes(tmp: Path) -> list[dict[str, Any]]:
    """A lookup's two passes: the sheet stage's (one versions page, one sheet scored, nothing kept beside it), then
    the ug stage's (the rest scored, kept beside the sheet, which a complete one replaces; the auto sheet retired;
    the tab slot)."""
    from caracole.library import keep_file
    from caracole.versions import set_picks, upsert_version

    made = []
    for name, raw, case in (
            ("two-passes", {"model": "btc"}, "the auto sheet retired"),
            ("two-passes-asked", {"model": "btc", "asked": True}, "the auto sheet the owner asked for left in place")):
        w = World(tmp, name)
        try:
            auto = upsert_version(w.conn, provider="auto", tab_id=str(w.song_id), song_id=w.song_id, slot="sheet",
                                  kind="auto", rating=0, votes=0, version=1, label=None, url="file:///audio.m4a",
                                  raw=raw, now=ADDED)
            keep_file(w.conn, w.library, song=w.song, version_id=auto, name="sheet (auto).txt", data=b"Am F C\n",
                      rank=1)
            set_picks(w.conn, w.song_id, ("auto",), [auto])
            w.settle()
            made.append(w.process(f"a lookup's sheet pass, then the rest: versions kept beside, the tab, {case}",
                                  [FIRST, REST], answers_of(101, 102, 103, 104, 201, 202)))
        finally:
            w.close()
    return made


def pins(tmp: Path) -> list[dict[str, Any]]:
    """Pins: the pasted bare address of a slugged tab read at its slugged page, a pin UG answers 404 for and a Guitar
    Pro file's pin pin nothing, a blocked pin is none; the pinned sheet keeps the top versions beside it from the
    cache alone (no request), and the tab slot goes on unpinned."""
    from caracole.overrides import add_block, add_pin

    w = World(tmp, "pins")
    try:
        def edit(path):
            add_pin(path, DISPLAY, [f"{TAB}101", f"{TAB}102", f"{TAB}999", f"{TAB}301"])
            add_block(path, 101)

        w.write_overrides(edit)
        pro = version_dict(301, type="Pro", song=TITLE, artist=ARTIST, tab_url=f"{TAB}301")
        answers = answers_of(102, 201, 202) | {
            f"GET {TAB}999": {"status": 404, "headers": HTML, "body": NOT_FOUND},
            f"GET {TAB}301": ok(make_tab_page_html(pro, [], content=None, meta={"fileExtension": ".gp5"})),
        }
        made = [w.process("pins: a bare address read at the slugged page, a 404 and a Guitar Pro page pin nothing, "
                          "a blocked pin is none; the versions beside it from the cache alone",
                          [REST], answers, cache=cached(answers_of(103, 104)))]
    finally:
        w.close()
    w = World(tmp, "pin-own-page", index=[(85053, "", "chords")], title="De Música Ligera",
              match=(ARTIST_KEY, "de-musica-ligera"))
    try:
        w.write_overrides(lambda path: add_pin(path, f"{ARTIST} - De Música Ligera", [f"{TAB}85053"]))
        page = {f"GET {TAB}85053": ok(fixture_ref("ug/tab_chords.html"))}
        made.append(w.process("a pin's sheet is UG's own page: its raw in UG's order, its floats as repr",
                              [REST], page))
    finally:
        w.close()
    return made


def rating(tmp: Path) -> list[dict[str, Any]]:
    """Rating pages: the lowest unrated id first, a slug naming no part before one that does, a stale version read
    again, ``max_pages_per_group`` pages of the type at most."""
    from caracole.versions import STALE, upsert_version

    versions = {
        105: Version(105, rating=4.0, votes=3, content=sheet_markup("an intro", LINES[:1]), extra={"part": "intro"},
                     url=slugged(105, song=f"{SONG_KEY}-intro")),
        110: Version(110, rating=4.6, votes=40, content=sheet_markup("version 110", LINES)),
        111: Version(111, rating=4.8, votes=60, content=sheet_markup("version 111", LINES[:6])),
        112: Version(112, rating=4.1, votes=8, content=sheet_markup("version 112", LINES[:9])),
    }
    w = World(tmp, "rating", index=[(105, f"{SONG_KEY}-intro", "chords"), (110, SONG_KEY, "chords"),
                                    (111, SONG_KEY, "chords"), (112, SONG_KEY, "chords")])
    try:
        stale = upsert_version(w.conn, provider="ug", tab_id="110", song_id=w.song_id, slot="sheet", kind="chords",
                               rating=3.0, votes=2, version=1, label=None, url=slugged(110), raw={"id": 110},
                               now=ADDED)
        w.conn.execute("UPDATE versions SET gone = ? WHERE id = ?", (STALE, stale))
        intro = versions[105].listed()
        answers = {f"GET {slugged(110)}": ok(page_of(110, versions={k: v for k, v in versions.items() if k != 105})),
                   f"GET {slugged(105, song=f'{SONG_KEY}-intro')}": ok(make_tab_page_html(
                       intro, [], content=versions[105].content, artist_url=SODA_URL)),
                   f"GET {slugged(111)}": ok(page_of(111, versions={k: v for k, v in versions.items() if k != 105})),
                   f"GET {slugged(112)}": ok(page_of(112, versions={k: v for k, v in versions.items() if k != 105}))}
        spec = FIRST | {"max_pages_per_group": 2, "scored_sheets": 2}
        return [w.process("rating pages: the lowest unrated id first, a slug naming no part before one that does, a "
                          "stale version read again", [spec], answers)]
    finally:
        w.close()


def yours(tmp: Path) -> list[dict[str, Any]]:
    """The versions you kept: one the scoring passed over kept beside the sheet from the cache, one with no page
    there whose files stay as they are."""
    w = World(tmp, "yours")
    try:
        pages = answers_of(101, 102, 103, 104, 201, 202)
        w.run([FIRST, REST], pages)
        assert w.keep(108, answers_of(108)) == "kept"
        from caracole.db import kv_set_json
        from caracole.sheet_versions import yours_key

        kv_set_json(w.conn, yours_key(w.song_id), ["101", "108"])
        cache = cached(answers_of(101, 102, 103, 104, 201, 202))
        return [w.process("yours: one kept beside the sheet from the cache, one with no page there held as it is",
                          [REST], {}, cache=cache)]
    finally:
        w.close()


def unreadable(tmp: Path) -> list[dict[str, Any]]:
    """A cached page that won't parse, fetched again and still not: noted, asked for again after 7 days, doubling to
    90; due, it is asked again; not due, nothing is sent; the song stays dirty, never a miss."""
    from caracole.db import kv_set_json

    bad = {"status": 200, "headers": HTML, "body": UNREADABLE}
    made = []
    for name, record_, answer, case in [
        ("unreadable-first", None, bad, "a cached page that won't parse, nor fetched again: asked again in 7 days"),
        ("unreadable-again", {"until": "2026-11-02T12:00:00Z", "strikes": 1, "error": "ug: x"}, bad,
         "due again and still unreadable: twice as long"),
        ("unreadable-most", {"until": "2026-11-01T00:00:00Z", "strikes": 4, "error": "ug: x"}, bad,
         "unreadable a fifth time: 90 days at most"),
        ("unreadable-waits", {"until": "2026-11-05T00:00:00Z", "strikes": 1, "error": "ug: x"}, None,
         "not due yet: nothing is sent, the song stays dirty"),
        ("unreadable-read", {"until": "2026-11-02T00:00:00Z", "strikes": 2, "error": "ug: x"},
         answer_of(101)[1], "due and read at last: the note goes"),
    ]:
        index = [(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords")]
        w = World(tmp, name, index=index)
        try:
            if record_ is not None:
                kv_set_json(w.conn, "ug:unreadable:101", record_)
            versions = {k: VERSIONS[k] for k in (101, 102)}
            answers = {f"GET {slugged(102)}": ok(page_of(102, versions=versions))}
            if answer is not None:
                answers[f"GET {slugged(101)}"] = (answer if answer is bad
                                                  else ok(page_of(101, versions=versions)))
            cache = cached({f"GET {slugged(101)}": bad})
            made.append(w.process(case, [REST], answers, cache=cache))
        finally:
            w.close()
    return made


def closed(tmp: Path) -> list[dict[str, Any]]:
    """robots.txt: a version UG moved where robots.txt closes is passed over (neither gone nor unreadable, the song
    checked clean), and listed versions at closed links are never recorded."""
    versions = {k: VERSIONS[k] for k in (101, 102)} | {
        113: Version(113, rating=4.0, votes=4, url=f"{TAB}download/113"),
        114: Version(114, rating=4.0, votes=4, url=f"{TAB}track/{SONG_KEY}-chords-114"),
    }
    w = World(tmp, "closed", index=[(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords")])
    try:
        answers = {f"GET {slugged(101)}": ok(page_of(101, versions=versions)),
                   f"GET {slugged(102)}": {"status": 301, "headers": [["location", f"{TAB}print?id=102"]],
                                           "body": ""}}
        return [w.process("a version UG moved where robots.txt closes is passed over; closed links never recorded",
                          [REST], answers)]
    finally:
        w.close()


def gone(tmp: Path) -> list[dict[str, Any]]:
    """UG answers 404: a recorded version is gone, and an id the index alone knows gets a row to say so."""
    versions = {k: VERSIONS[k] for k in (101, 102, 103)}
    w = World(tmp, "gone", index=[(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords"), (106, SONG_KEY, "chords")])
    try:
        answers = {f"GET {slugged(101)}": ok(page_of(101, versions=versions)),
                   f"GET {slugged(102)}": ok(page_of(102, versions=versions)),
                   f"GET {slugged(106)}": {"status": 404, "headers": HTML, "body": NOT_FOUND},
                   f"GET {versions[103].url}": {"status": 404, "headers": HTML, "body": NOT_FOUND}}
        return [w.process("a 404 marks a version gone, and gives an id the index alone knows a row", [REST], answers)]
    finally:
        w.close()


def stopped(tmp: Path) -> list[dict[str, Any]]:
    """A block raises (nothing marked), and so does a spent budget, with what came before kept."""
    made = []
    w = World(tmp, "blocked", index=[(101, SONG_KEY, "chords")])
    try:
        made.append(w.process("a block raises: nothing is marked", [REST],
                              {f"GET {slugged(101)}": {"status": 403, "headers": HTML, "body": "Forbidden"}}))
    finally:
        w.close()
    w = World(tmp, "spent")
    try:
        made.append(w.process("a spent budget raises, what came before kept", [REST],
                              answers_of(101, 102, 103), budget=2))
    finally:
        w.close()
    return made


def other_site(tmp: Path) -> list[dict[str, Any]]:
    """Another site's sheet stays when UG's covers no more of the lyrics, and LaCuerda's you picked whatever UG's."""
    from caracole.library import keep_file
    from caracole.overrides import add_lacuerda
    from caracole.versions import set_coverage, set_picks, upsert_version

    made = []
    for name, pick, index, case in [
        ("lacuerda-stays", False, [(102, SONG_KEY, "chords")],
         "another site's complete sheet stays: UG's covers no more"),
        ("lacuerda-picked", True, [(101, SONG_KEY, "chords")],
         "LaCuerda's sheet you picked stays, whatever UG's"),
    ]:
        w = World(tmp, name, index=index)
        try:
            lc = upsert_version(w.conn, provider="lacuerda", tab_id="soda_stereo/persiana_americana-1",
                                song_id=w.song_id, slot="sheet", kind="acordes", rating=4.0, votes=3, version=1,
                                label=None, url="https://acordes.lacuerda.net/soda_stereo/persiana_americana.shtml",
                                raw={"title": TITLE}, now=ADDED)
            set_coverage(w.conn, lc, 0.7 if pick else 1.0)
            keep_file(w.conn, w.library, song=w.song, version_id=lc, name="sheet.txt", data=b"LaCuerda's sheet\n", rank=1)
            set_picks(w.conn, w.song_id, ("acordes",), [lc])
            if pick:
                w.write_overrides(lambda path: add_lacuerda(
                    path, DISPLAY, "https://acordes.lacuerda.net/soda_stereo/persiana_americana"))
            w.settle()
            versions = {k: VERSIONS[k] for k, _, _ in index}
            answers = {f"GET {slugged(t)}": ok(page_of(t, versions=versions)) for t, _, _ in index}
            made.append(w.process(case, [REST], answers))
        finally:
            w.close()
    return made


def left_over(tmp: Path) -> list[dict[str, Any]]:
    """What a fetch leaves behind it: a tab you have blocked since goes with nothing to replace it (the block
    remembered), and the files of a match undone go, with no request."""
    from caracole.overrides import add_block
    from caracole.songs import update_song
    from caracole.versions import mark_stale

    made = []
    only = {101: VERSIONS[101]}
    pair = {101: VERSIONS[101], 201: VERSIONS[201]}
    w = World(tmp, "blocked-since", index=[(101, SONG_KEY, "chords"), (201, SONG_KEY, "tabs")])
    try:
        w.run([REST], answers_of(101, 201, versions=pair))
        w.write_overrides(lambda path: add_block(path, 201))
        made.append(w.process("a tab you have blocked since goes, nothing replacing it, the block remembered",
                              [REST], answers_of(101, versions=pair)))
    finally:
        w.close()
    w = World(tmp, "undone", index=[(101, SONG_KEY, "chords")])
    try:
        w.run([REST], answers_of(101, versions=only))
        with clock():
            update_song(w.conn, w.song_id, match_decision="review", match_step="exact", match_artist_key=None,
                        match_song_key=None, match_candidates=[{"artist_key": "soda-stereo-tribute",
                                                                "song_key": SONG_KEY, "score": 80.0, "step": "exact"}])
            mark_stale(w.conn, w.song_id, "ug")
        made.append(w.process("a match undone loses what it kept, with no request", [REST], {}))
    finally:
        w.close()
    return made


def ukulele(tmp: Path) -> list[dict[str, Any]]:
    """Your pin of a ukulele version is your choice of sheet: UG's own page (tests/fixtures/ug/tab_ukulele.html), its
    meta (the capo) in sheet.json."""
    from caracole.overrides import add_pin

    page = f"{TAB}vance-joy/riptide-ukulele-1391193"
    w = World(tmp, "ukulele-pin", artist="Vance Joy", title="Riptide", match=("vance-joy", "riptide"),
              index=[(1391193, "riptide", "ukulele")])
    try:
        w.write_overrides(lambda path: add_pin(path, "Vance Joy - Riptide", [page]))
        return [w.process("a ukulele pin chooses the sheet: UG's own page, its meta kept", [REST],
                          {f"GET {page}": ok(fixture_ref("ug/tab_ukulele.html"))})]
    finally:
        w.close()


def variant(tmp: Path) -> list[dict[str, Any]]:
    """A song whose title names a variant ("(Acústico)", ``title_variant``): the versions UG labels so (an acoustic
    recording, ``is_acoustic``) rank before the rest, in the sheet's scoring, the versions kept beside it and the tab
    slot alike, though rated lower."""
    versions = {k: VERSIONS[k] for k in (101, 102, 201, 202)} | {
        104: dataclasses.replace(VERSIONS[104], extra={"is_acoustic": True}),
        201: dataclasses.replace(VERSIONS[201], extra={"is_acoustic": True}),
    }
    w = World(tmp, "variant", title=f"{TITLE} (Acústico)", index=[
        (101, SONG_KEY, "chords"), (102, SONG_KEY, "chords"), (104, SONG_KEY, "chords"), (201, SONG_KEY, "tabs"),
        (202, SONG_KEY, "tabs")])
    try:
        assert w.song.variant == "acoustic"
        return [w.process("a variant in the title: the versions of that label rank first, in each slot",
                          [FIRST, REST], answers_of(101, 102, 104, 201, 202, versions=versions))]
    finally:
        w.close()


def links_elsewhere(tmp: Path) -> list[dict[str, Any]]:
    """A page whose versions all link off UG's tab pages (``_check_links``): UG's links changed shape, an error that
    raises, never "no versions"."""
    elsewhere = "https://www.ultimate-guitar.com/contribution/correct/"
    versions = {t: dataclasses.replace(VERSIONS[t], url=f"{elsewhere}{t}") for t in (101, 102)}
    w = World(tmp, "links-elsewhere", index=[(101, SONG_KEY, "chords")])
    try:
        return [w.process("no version on the page links to a tab page: a parse error, never no versions", [REST],
                          {f"GET {slugged(101)}": ok(page_of(101, versions=versions))})]
    finally:
        w.close()


# A title longer than a folder's name holds (library.MAX_NAME_BYTES): two songs of it make one folder.
LONG = ("Concierto de Aranjuez para guitarra y orquesta, segundo movimiento, adagio, en la versión que tocaba la "
        "banda en sus conciertos de mil novecientos ochenta y siete")


def shared_folder(tmp: Path) -> list[dict[str, Any]]:
    """Two songs whose titles agree up to a folder name's length: the sheet the fetch would keep goes where the
    other song keeps its own (``SharedFolder``), so nothing is written over it and the pass raises."""
    from caracole.library import keep_file, song_dir
    from caracole.normalize import identity_key
    from caracole.songs import get_song, upsert_song
    from caracole.versions import upsert_version

    w = World(tmp, "shared-folder", title=f"{LONG}, part two", index=[(101, SONG_KEY, "chords")])
    try:
        with clock():
            other_id, _ = upsert_song(w.conn, artists=[ARTIST], title=f"{LONG}, part one", album=None,
                                      duration_ms=None, isrc=None, source="wanted",
                                      source_id=identity_key(ARTIST, f"{LONG}, part one"), added_at=ADDED)
            other = get_song(w.conn, other_id)
            assert song_dir(w.library, other) == song_dir(w.library, w.song)
            mine = upsert_version(w.conn, provider="inbox", tab_id="part-one", song_id=other_id, slot="sheet",
                                  kind="chords", rating=0, votes=0, version=1, label=None, url="file:///part-one",
                                  raw={}, now=ADDED)
            keep_file(w.conn, w.library, song=other, version_id=mine, name="sheet.txt", data=b"[Am]part one\n",
                      rank=1)
        w.settle()
        return [w.process("a sheet that would go where another song keeps its own: SharedFolder, nothing written "
                          "over it", [REST], answers_of(101, versions={101: VERSIONS[101]}))]
    finally:
        w.close()


def closed_pin(tmp: Path) -> list[dict[str, Any]]:
    """A pin you pasted at its slugged address, which robots.txt closes (UG files the band Track's tabs under
    /tab/track/): the tab is nowhere caracole may read it, so it pins nothing and nothing is asked of it; the sheet
    is the unpinned one."""
    from caracole.overrides import add_pin

    w = World(tmp, "closed-pin", index=[(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords")])
    try:
        w.write_overrides(lambda path: add_pin(path, DISPLAY, [f"{TAB}track/{SONG_KEY}-chords-102"]))
        versions = {k: VERSIONS[k] for k in (101, 102)}
        return [w.process("a pin at a slugged address robots.txt closes pins nothing, and nothing is asked of it",
                          [REST], answers_of(101, 102, versions=versions))]
    finally:
        w.close()


def slots_more(tmp: Path) -> list[dict[str, Any]]:
    """The slots' rarer turns: a version UG links at an address urllib can't parse (no tab page); a version beside the
    sheet whose text is the sheet's, listed with the sheet's page; a version kept beside before and blocked since,
    dropped; a pinned text tab; your versions, one UG no longer lists and one whose cached page won't parse (held);
    the versions kept beside an undone match, gone with it; a song of pins alone, with no match; a tab page by a pair
    of artists, which teaches neither's page."""
    from caracole.db import kv_set_json
    from caracole.overrides import add_block, add_pin
    from caracole.sheet_versions import yours_key
    from caracole.songs import update_song
    from caracole.versions import mark_stale

    made = []
    bad = dataclasses.replace(VERSIONS[104], url=f"https://[tabs.ultimate-guitar.com/tab/{ARTIST_KEY}/x-chords-104")
    w = World(tmp, "unparsable-link", index=[(101, SONG_KEY, "chords")])
    try:
        made.append(w.process("a version UG links at an address urllib can't parse: no tab page, passed over", [REST],
                              answers_of(101, versions={101: VERSIONS[101], 104: bad})))
    finally:
        w.close()
    same = {k: VERSIONS[k] for k in (104, 105)}
    w = World(tmp, "beside-the-sheets-text", index=[(104, SONG_KEY, "chords"), (105, SONG_KEY, "chords")])
    try:
        made.append(w.process("a version beside the sheet whose text is the sheet's: not kept, listed with the sheet's "
                              "page", [REST], answers_of(104, 105, versions=same)))
    finally:
        w.close()
    two = {k: VERSIONS[k] for k in (101, 102)}
    w = World(tmp, "kept-then-blocked", index=[(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords")])
    try:
        pages = answers_of(101, 102, versions=two)
        w.run([REST], pages)
        w.write_overrides(lambda path: add_block(path, 102))
        made.append(w.process("a version kept beside the sheet and blocked since: its files go", [REST], pages))
    finally:
        w.close()
    three = {k: VERSIONS[k] for k in (101, 102, 103)}
    w = World(tmp, "sheet-takes-a-versions-text", index=[(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords"),
                                                       (103, f"{SONG_KEY}-acoustic", "chords")])
    try:
        w.run([REST], answers_of(101, 102, 103, versions=three))
        w.write_overrides(lambda path: (add_block(path, 101), add_block(path, 102)))
        made.append(w.process("a new sheet whose text a version kept beside holds: that version's files go", [REST],
                              dict([answer_of(103, versions=three, content=VERSIONS[102].content)])))
    finally:
        w.close()
    pair = {k: VERSIONS[k] for k in (101, 201)}
    w = World(tmp, "tab-pin", index=[(101, SONG_KEY, "chords"), (201, SONG_KEY, "tabs")])
    try:
        w.write_overrides(lambda path: add_pin(path, DISPLAY, [slugged(201, "tabs")]))
        made.append(w.process("a pinned text tab fills the tab slot", [REST], answers_of(101, 201, versions=pair)))
    finally:
        w.close()
    w = World(tmp, "yours-held")
    try:
        pages = answers_of(101, 102, 103, 104, 201, 202)
        w.run([FIRST, REST], pages)
        assert w.keep(108, answers_of(108)) == "kept"
        kv_set_json(w.conn, yours_key(w.song_id), ["108", "999"])
        cache = cached(pages | {f"GET {slugged(108)}": ok(UNREADABLE)})
        made.append(w.process("yours: one UG no longer lists, one whose cached page won't parse held as it is",
                              [REST], {}, cache=cache))
    finally:
        w.close()
    w = World(tmp, "undone-beside", index=[(101, SONG_KEY, "chords"), (102, SONG_KEY, "chords")])
    try:
        w.run([REST], answers_of(101, 102, versions=two))
        with clock():
            update_song(w.conn, w.song_id, match_decision="review", match_step="exact", match_artist_key=None,
                        match_song_key=None, match_candidates=[{"artist_key": "soda-stereo-tribute",
                                                                "song_key": SONG_KEY, "score": 80.0, "step": "exact"}])
            mark_stale(w.conn, w.song_id, "ug")
        made.append(w.process("a match undone loses the versions it kept beside the sheet too", [REST], {}))
    finally:
        w.close()
    w = World(tmp, "pins-alone", index=[(101, SONG_KEY, "chords")])
    try:
        w.write_overrides(lambda path: add_pin(path, DISPLAY, [slugged(101)]))
        with clock():
            update_song(w.conn, w.song_id, match_decision="pinned", match_step=None, match_score=None,
                        match_artist_key=None, match_song_key=None)
        made.append(w.process("a song of pins alone, with no match: its pin the sheet", [REST],
                              answers_of(101, versions={101: VERSIONS[101]})))
    finally:
        w.close()
    duo = dataclasses.replace(VERSIONS[101], extra={"artist_name": f"{ARTIST} (feat. Andrea Echeverri)"})
    w = World(tmp, "a-pair", index=[(101, SONG_KEY, "chords")])
    try:
        made.append(w.process("a tab page by a pair of artists teaches neither's page", [REST],
                              answers_of(101, versions={101: duo})))
    finally:
        w.close()
    return made


def sheet_records(tmp: Path) -> list[dict[str, Any]]:
    return [*two_passes(tmp), *pins(tmp), *rating(tmp), *yours(tmp), *unreadable(tmp), *closed(tmp), *gone(tmp),
            *stopped(tmp), *other_site(tmp), *left_over(tmp), *ukulele(tmp), *variant(tmp), *links_elsewhere(tmp),
            *shared_folder(tmp), *closed_pin(tmp), *slots_more(tmp)]


# --- the two stages' words --------------------------------------------------------------------------------------


def _lookup(conn, song, overrides):
    """get.py's ``_Lookup`` of ``song`` over ``conn``, as its stages find them."""
    from caracole import config, get

    lk = get._Lookup(config.Config.__new__(config.Config), get.LookupRequest(song.artist, song.title), get.Progress(),
                     runner=None, now=NOW, clock=lambda: 0.0)
    lk.conn, lk.song, lk.overrides = conn, song, overrides
    return lk


# The outcomes a pass may come to, as the two stages word them.
OUTCOMES = [
    {"sheet": 102, "tab": None, "kept_versions": []},
    {"sheet": None, "tab": None, "kept_versions": []},
    {"sheet": 103, "tab": 202, "kept_versions": [104, 102]},
    {"sheet": 103, "tab": None, "kept_versions": [104]},
    {"sheet": None, "tab": 202, "kept_versions": []},
    {"sheet": None, "tab": None, "kept_versions": [102]},
    # The artist's page needed and not read: no address known, nothing asked; or the tab pages read named none.
    {"sheet": None, "tab": None, "kept_versions": [], "artist_page": "unknown"},
    {"sheet": None, "tab": None, "kept_versions": [], "artist_page": "unfound"},
    {"sheet": None, "tab": 202, "kept_versions": [], "artist_page": "unfound"},
]

# ``_ug_ready``'s cases: the song (its decision, candidates and artists), the offline index's artist keys, kv and
# overrides.toml's [alias] and [artist_url], which artist_is_known reads with the artists.
READY = [
    ("matched", {"match_decision": "accept"}, [], {}, {}),
    ("pinned", {"match_decision": "pinned"}, [], {}, {}),
    ("a review of UG songs", {"match_decision": "review",
                              "match_candidates": [{"artist_key": ARTIST_KEY, "song_key": SONG_KEY, "step": "exact"}]},
     [ARTIST_KEY], {}, {}),
    ("a review of the steps that never accept, its artist unknown",
     {"match_decision": "review", "match_candidates": [{"step": "title_only"}, {"step": "catch_all"}]}, [], {}, {}),
    ("a review of the steps that never accept, its artist in the index",
     {"match_decision": "review", "match_candidates": [{"step": "title_only"}]}, [ARTIST_KEY], {}, {}),
    ("not found, nothing known of its artist", {"match_decision": "not_found"}, ["los-prisioneros"], {}, {}),
    ("not found, its artist in the index", {"match_decision": "not_found"}, [ARTIST_KEY], {}, {}),
    ("not found, its artist's page learned", {"match_decision": "not_found"}, [],
     {f"ug:artist_url:{ARTIST_KEY}": SODA_URL}, {}),
    ("not found, an empty page learned is none", {"match_decision": "not_found"}, [],
     {f"ug:artist_url:{ARTIST_KEY}": ""}, {}),
    ("not found, its artist under an alias in the index", {"match_decision": "not_found"}, ["soda"], {},
     {"alias": {ARTIST_KEY: ["soda"]}}),
    ("not found, its artist's page pasted", {"match_decision": "not_found"}, [], {},
     {"artist_url": {ARTIST_KEY: SODA_URL}}),
    ("not found, a tab page pasted not read yet", {"match_decision": "not_found"}, [], {},
     {"artist_url": {ARTIST_KEY: f"{TAB}101"}}),
    ("not found, a tab page pasted that leads to no artist page", {"match_decision": "not_found"}, [],
     {"ug:pasted_tab:101": json.dumps({"problem": "it doesn't link to its artist's page"})},
     {"artist_url": {ARTIST_KEY: f"{TAB}101"}}),
    ("not found, a tab page pasted that leads to its page", {"match_decision": "not_found"}, [],
     {"ug:pasted_tab:101": json.dumps({"artist_url": SODA_URL})}, {"artist_url": {ARTIST_KEY: f"{TAB}101"}}),
    ("not found, its second artist in the index",
     {"match_decision": "not_found", "artists": [ARTIST, "Gustavo Cerati"]}, ["gustavo-cerati"], {}, {}),
    ("not found, a name in Chinese, its pinyin in the index",
     {"match_decision": "not_found", "artists": ["宋冬野"]}, ["song-dong-ye"], {}, {}),
    ("not found, a name in two scripts, one of its forms in the index",
     {"match_decision": "not_found", "artists": ["Song Dongye (宋冬野)"]}, ["宋冬野"], {}, {}),
]


def stage_records(tmp: Path) -> list[dict[str, Any]]:
    """get.py's words for the two UG stages: what the sheet stage (``_sheet_from_ug``'s UG pass) and the ug stage
    say a pass came to, and ``_ug_ready``'s answer for a song (why Ultimate Guitar has nothing to fetch for it, or
    None), its artist known as ``artist_is_known`` knows it."""
    from caracole import db
    from caracole.normalize import identity_key
    from caracole.overrides import Overrides
    from caracole.songs import get_song, update_song, upsert_song
    from caracole.ug.fetch import SongFetchOutcome

    records: list[dict[str, Any]] = []
    for outcome in OUTCOMES:
        done = SongFetchOutcome(1, outcome["sheet"], outcome["tab"], 3, settled=True,
                                kept_versions=outcome["kept_versions"], artist_page=outcome.get("artist_page", ""))
        lk = _lookup(None, mock.Mock(id=1), Overrides())
        lk._ug_ready = lambda: None
        lk._kept_sheet = lambda: object()  # a sheet kept: the stage says what UG gave, LaCuerda not asked
        lk.asking = lk.after_the_sheet = lambda provider, work: work(None)
        lk._fetch_context = lambda client, *, first: None
        with mock.patch("caracole.ug.fetch.process_song", lambda ctx, song, guitar=True: done), \
                mock.patch("caracole.songs.get_song", lambda conn, song_id: mock.Mock(id=song_id)):
            sheet = lk._sheet_from_ug()
            rest = lk.ug()
        records.append({"fn": "caracole.get._Lookup._sheet_from_ug", "case": f"the sheet pass came to {outcome}",
                        "kw": {"outcome": outcome}, "out": list(sheet)})
        records.append({"fn": "caracole.get._Lookup.ug", "case": f"the ug pass came to {outcome}",
                        "kw": {"outcome": outcome}, "out": rest})
    for i, (case, song_fields, index, kv, written) in enumerate(READY):
        conn = db.connect(tmp / f"ready-{i}.sqlite")
        try:
            phone_schema(conn)
            for n, artist_key in enumerate(index):
                conn.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                             "VALUES (?, ?, 'a-song', 'chords', 'last', ?, '')", (7 + n, artist_key, ADDED))
            for k, v in kv.items():
                conn.execute("INSERT INTO kv (key, value) VALUES (?, ?)", (k, v))
            artists = song_fields.get("artists", [ARTIST])
            with clock():
                song_id, _ = upsert_song(conn, artists=artists, title=TITLE, album=None, duration_ms=None, isrc=None,
                                         source="wanted", source_id=identity_key(artists[0], TITLE), added_at=ADDED)
                update_song(conn, song_id, match_decision=song_fields["match_decision"],
                            match_candidates=song_fields.get("match_candidates", []))
            song = get_song(conn, song_id)
            overrides = Overrides(alias={k: tuple(v) for k, v in written.get("alias", {}).items()},
                                  artist_url=written.get("artist_url", {}))
            said = _lookup(conn, song, overrides)._ug_ready()
        finally:
            conn.close()
        records.append({"fn": "caracole.get._Lookup._ug_ready", "case": case,
                        "kw": {"song": {"artist": song.artist, "artists": list(song.artists),
                                        "match_decision": song.match_decision,
                                        "match_candidates": song.match_candidates},
                               "index": index, "kv": kv, "overrides": written}, "out": said})
    return records + directory_records(tmp)


# UG's artist directory's namesakes, as its letter listings name them: (id, name, slug, place, tabs).
NAMESAKES = [
    (530789, "Daði Freyr", "", 3, 19),
    (634073, "Song Dongye (宋冬野)", "", 7, 43),
    (634074, "Song Dongye (宋冬野) & Friends", "", 1, 90),
    (90, "Toto", "toto", 4, 300),
    (91, "Toto", "toto_2", 1, 12),
    (13474, "Kino", "kino_2", 1, 41),
    (13473, "Kino", "kino_3", 1, 41),
    (13472, "Kino", "kino", 2, 41),
    (274, "Simon & Garfunkel", "simon_garfunkel", 9, 210),
    (275, "Paul Simon", "paul_simon", 5, 160),
    # A short name, "Adu" (阿杜's pinyin), of a higher id than more than 200 names that hold it inside a word.
    *((20_000 + n, f"Madura{n:03d}", f"madura{n:03d}", n, 2) for n in range(201)),
    (900_000, "Adu", "", 2, 40),
]
# ``artist_page_for``'s cases: the keys asked (ug/fetch.py ``artist_keys``' order) and what each shows.
PAGE_FOR = [
    ("an artist the directory names by their key", ["dadi-freyr"]),
    ("an artist it doesn't name", ["los-prisioneros"]),
    ("no key at all", []),
    ("the first key that names any wins over a later one", ["paul-simon", "simon-garfunkel"]),
    ("a whole name before one that holds it as a part", ["song-dongye-宋冬野", "宋冬野"]),
    ("of two that hold it as a part, the one it is more of", ["宋冬野"]),
    ("of namesakes, the most tabs", ["toto"]),
    ("of namesakes alike in tabs, the listing's first place, then the lowest id", ["kino"]),
    ("a key written together meets a hyphenated one", ["simongarfunkel"]),
    ("a key inside a word of a name names none", ["kin"]),
    ("a short name among more than 200 that hold it inside a word", ["adu"]),
]


def directory_records(tmp: Path) -> list[dict[str, Any]]:
    """ug/directory.py ``artist_page_for``'s answers over one directory of namesakes (``NAMESAKES``), as the fetch
    asks it last for an artist's page (``_known_artist_page``): the first key that names any, a whole name before a
    part, the larger share of the name, the most tabs, then the listing's place, then UG's id. One record: ``kw.rows``
    the directory's rows as stored (each column), ``kw.keys`` each case's keys, ``out`` each case's answer."""
    from caracole import db
    from caracole.ug import directory
    from caracole.ug.bands import ListedArtist, ListingPage

    conn = db.connect(tmp / "directory.sqlite")
    try:
        phone_schema(conn)
        # The index knows Simon & Garfunkel's slug: their row is filed under its key (``artist_key_of``).
        conn.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) VALUES "
                     "(9, 'simon-garfunkel', 'the-boxer', 'chords', 'last', ?, '')", (ADDED,))
        with clock():
            for artist_id, name, slug, place, tabs in NAMESAKES:
                named = ListedArtist(artist_id, name, slug, directory.page_address(artist_id, slug), tabs, None)
                directory.store_page(conn, ListingPage("t", place, 1, 1, (named,)), seen_at=LATELY, started=LATELY,
                                     now=NOW)
                conn.execute("UPDATE ug_directory SET place = ? WHERE artist_id = ?", (place, artist_id))
        columns = ("artist_id", "name", "slug", "letter", "place", "tabs", "updated_at", "artist_key", "forms",
                   "seen_at")
        rows = [dict(zip(columns, r)) for r in conn.execute(
            f"SELECT {', '.join(columns)} FROM ug_directory ORDER BY artist_id").fetchall()]
        return [{"fn": "caracole.ug.directory.artist_page_for", "case": "; ".join(case for case, _ in PAGE_FOR),
                 "kw": {"rows": rows, "keys": [keys for _, keys in PAGE_FOR]},
                 "out": [directory.artist_page_for(conn, keys) for _, keys in PAGE_FOR]}]
    finally:
        conn.close()


# --- keep_version's answers -------------------------------------------------------------------------------------


def keep_records(tmp: Path) -> list[dict[str, Any]]:
    """keep_version over a library a lookup filled (the sheet 103, 104 and 102 beside it, the tab 202): each of its
    answers in turn, in one library, so that each finds what the ones before kept."""
    bad = {"status": 200, "headers": HTML, "body": UNREADABLE}
    no_text = ok(page_of(111, versions=VERSIONS, content=None, type_="Pro"))
    turns = [
        (101, answers_of(101, versions=VERSIONS), {}),  # kept
        (105, answers_of(105, versions=VERSIONS), {}),  # same: its text is 104's, kept beside: 104's page shows it
        (107, answers_of(107, versions=VERSIONS), {}),  # held: its text is the tab's, which no page shows
        (103, {}, answers_of(103, versions=VERSIONS)),  # sheet: it is the sheet already (its page from the cache)
        (108, {f"GET {slugged(108)}": {"status": 404, "headers": HTML, "body": NOT_FOUND}}, {}),  # gone
        (109, {f"GET {slugged(109)}": bad}, {f"GET {slugged(109)}": bad}),  # unreadable, cached and fetched again
        (110, {f"GET {slugged(110)}": {"status": 302, "headers": [["location", f"{TAB}download/110"]], "body": ""}},
         {}),  # closed: UG moved its page where robots.txt closes
        (111, {f"GET {slugged(111)}": no_text}, {}),  # no text: its page is another type's, with none
        (201, {}, {}),  # unknown: a text tab is no sheet's version
        (999, {}, {}),  # unknown: a tab the song has no version of
    ]
    w = World(tmp, "keep")
    try:
        w.run([FIRST, REST], answers_of(101, 102, 103, 104, 201, 202, versions=VERSIONS))
        answers = {r: a for _, given, _ in turns for r, a in given.items()}
        cache = cached({r: a for _, _, held in turns for r, a in held.items()})
        return [w.keep_record("each answer in turn: kept, same, held, sheet, gone, unreadable, closed, no text, "
                              "unknown", [t for t, _, _ in turns], answers, cache)]
    finally:
        w.close()


# --- the artist-page route (A6) ---------------------------------------------------------------------------------

ARTIST_ID = 2946
TEA, TEA_KEY = "Té Para Tres", "te-para-tres"
TEA_DISPLAY = f"{ARTIST} - {TEA}"
LONG_AGO = "2026-09-24T12:00:00Z"  # forty days before the record's now: past an artist page's 30 days
LATELY = "2026-10-29T12:00:00Z"  # five days before it: within them
# The index's tab of another song of the artist, whose page teaches the artist page.
OTHER = [(101, SONG_KEY, "chords")]


def listed(tab_id: int, *, kind: str = "chords", title: str = TEA, rating: float = 4.5, votes: int = 10,
           number: int = 1, **extra: Any) -> dict[str, Any]:
    """A tab of the artist as UG lists it on its artist page and its tab pages: a bare ``/tab/{id}``."""
    return version_dict(tab_id, type=UG_TYPES[kind], version=number, rating=rating, votes=votes, song=title,
                        artist=ARTIST, song_id=77, tab_url=f"{TAB}{tab_id}", **extra)


def bare_page(tab: dict[str, Any], content: str | None, others: list[dict[str, Any]] = (), *,
              artist_url: str | None = SODA_URL) -> str:
    return make_tab_page_html(tab, list(others), content=content, artist_url=artist_url)


def artist_list(tabs: list[dict[str, Any]], *, page: int = 1, pages: int = 1,
                types: tuple[str, ...] = ("Chords", "Tabs")) -> str:
    """One page of one of the artist's lists, its filter bar offering ``types``."""
    return make_artist_page_html(ARTIST_ID, ARTIST, tabs, page=page, pages=pages, types=list(types))


def list_url(kind: str | None = None, page: int = 1) -> str:
    from caracole.ug.artist import artist_page_url

    return artist_page_url(SODA_URL, kind=kind, page=page)


def got(url: str, body: str, status: int = 200) -> tuple[str, dict[str, Any]]:
    return f"GET {url}", {"status": status, "headers": HTML, "body": body}


def missing(url: str) -> tuple[str, dict[str, Any]]:
    return got(url, NOT_FOUND, 404)


# The song's versions on the artist page: two chords, a text tab; another song's chords around them.
TEA_CHORDS = [listed(501, rating=4.8, votes=30, number=1), listed(502, rating=4.1, votes=4, number=2)]
TEA_TAB = listed(601, kind="tabs", rating=4.6, votes=12)
BEFORE = listed(503, title="Persiana Americana")  # listed before the song's title: sorted by title
AFTER = listed(504, title="Zoom")
TEA_PAGES = {501: sheet_markup("version 501", LINES), 502: sheet_markup("version 502", LINES[:6]),
             601: tab_markup("tab 601")}


def tea_answers(*tab_ids: int) -> dict[str, dict[str, Any]]:
    """The bare tab pages of the song's versions."""
    tabs = {t["id"]: t for t in [*TEA_CHORDS, TEA_TAB]}
    out = {}
    for t in tab_ids:
        others = [o for o in tabs.values() if o["type"] == tabs[t]["type"] and o["id"] != t]
        out.update([got(f"{TAB}{t}", bare_page(tabs[t], TEA_PAGES[t], others))])
    return out


def teaching() -> dict[str, dict[str, Any]]:
    """The other song's slugged tab page, which links the artist page."""
    return dict([got(slugged(101), page_of(101, versions={101: VERSIONS[101]}))])


def artist_world(tmp: Path, name: str, *, index: list[tuple[int, str, str]] | None = None,
                 title: str = TEA) -> "World":
    """The artist's song the index can't place (not found), the index holding ``index`` (by default the artist's other
    song's tab)."""
    from caracole.songs import update_song

    w = World(tmp, name, index=OTHER if index is None else index, title=title)
    with clock():
        update_song(w.conn, w.song_id, match_decision="not_found", match_step=None, match_score=None,
                    match_artist_key=None, match_song_key=None, match_candidates=[])
    return w


@contextmanager
def noting(noted: dict[str, str]) -> Iterator[None]:
    """Each artist page a store keeps tabs of, at the store's own time (the lookup's, ``STAMP``) or the read's where
    that is later, never moved back: what the phone notes for its next push to the computer (core.index.Reads, kv
    ``phone:read:ug:<page>``; ArtistTabs.store), which Python doesn't."""
    from caracole.ug import artist_tabs

    real = artist_tabs.store

    def store(conn, page, name, tabs, *, read_at):
        kept = real(conn, page, name, tabs, read_at=read_at)
        at = max(read_at, STAMP)
        if kept and at > noted.get(page, ""):
            noted[page] = at
        return kept

    with mock.patch.object(artist_tabs, "store", store):
        yield


def route(w: "World", case: str, passes: list[dict[str, Any]], answers: dict[str, dict[str, Any]],
          cache: dict[str, Any] | None = None, budget: int = 6) -> dict[str, Any]:
    """``process_song`` passes of a song the artist's page settles, recorded as ``process`` records them, with what the
    phone notes (``noted``), whether the artist's page could be found before (``artist_known``, ``artist_is_known``)
    and the pasted page's problem after (``paste_problem``, ``pasted_page_problem``)."""
    from caracole.ug.fetch import artist_is_known, pasted_page_problem

    known = artist_is_known(w.conn, w.song, w.overrides())
    noted: dict[str, str] = {}
    with noting(noted):
        made = w.process(case, passes, answers, cache, budget)
    made["noted"] = noted
    made["artist_known"] = known
    with clock():
        problem = pasted_page_problem(w.conn, w.song, w.overrides())
    made["paste_problem"] = list(problem) if problem is not None else None
    return made


def learned(tmp: Path) -> list[dict[str, Any]]:
    """A lookup's two passes of a song the index can't place: its artist's page learned from a slugged tab of another
    of their songs (kv ``ug:artist_url:``), the chords list then the tabs list its filter bar offers, read until the
    title's entries end; the match written (step ``artist_page``); the second pass reads the lists again from the
    cache (30 days), then the slots."""
    w = artist_world(tmp, "learned")
    try:
        answers = teaching() | dict([
            got(list_url("chords"), artist_list([BEFORE, *TEA_CHORDS, AFTER])),
            got(list_url("tabs"), artist_list([TEA_TAB])),
        ]) | tea_answers(501, 502, 601)
        made = [route(w, "a song the index can't place, found on its artist's page learned from another of their tabs",
                      [FIRST, REST], answers)]
    finally:
        w.close()
    # Four slugged tabs of other songs of the artist: LEARN_TRIES of them read, oldest first, none teaching the page.
    others = [(301, "cuando-pase-el-temblor", "Cuando Pase el Temblor"), (302, "de-musica-ligera", "De Música Ligera"),
              (303, "nada-personal", "Nada Personal"), (304, "zoom", "Zoom")]
    w = artist_world(tmp, "learn-tries", index=[(t, key, "chords") for t, key, _ in others])
    try:
        answers = dict([missing(slugged(301, song="cuando-pase-el-temblor"))] + [
            got(slugged(t, song=key), bare_page(listed(t, title=title), sheet_markup(f"version {t}", LINES),
                                                artist_url=None if t < 304 else SODA_URL))
            for t, key, title in others[1:]])
        made.append(route(w, "LEARN_TRIES slugged tabs at most: three teaching no artist page (one gone), the fourth "
                             "never read; not found, checked", [REST], answers))
    finally:
        w.close()
    return made


def pasted(tmp: Path) -> list[dict[str, Any]]:
    """A tab page you pasted under [artist_url], read once for the artist page it links to (kv ``ug:pasted_tab:``),
    a bare address of a slugged tab read at its slugged page; a list whose filter bar offers chords alone; and the
    pages a pasted tab page leads nowhere: gone, closed to caracole, linking no artist page, unreadable."""
    from caracole.overrides import add_artist_url

    made = []
    for name, url, answer, case in [
        ("pasted", slugged(101), teaching(), "a tab page pasted under [artist_url] read once for its artist page"),
        ("pasted-bare", f"{TAB}101", teaching(), "a bare address pasted is read at the slugged page"),
    ]:
        w = artist_world(tmp, name)
        try:
            w.write_overrides(lambda path, url=url: add_artist_url(path, ARTIST, url))
            answers = answer | dict([got(list_url("chords"), artist_list(TEA_CHORDS, types=("Chords",)))]) | \
                tea_answers(501, 502)
            made.append(route(w, case, [REST], answers))
        finally:
            w.close()
    bad = {"status": 200, "headers": HTML, "body": UNREADABLE}
    for name, answers, cache, case in [
        ("paste-gone", dict([missing(slugged(101))]), None, "a pasted tab page UG answers 404 for: no artist page"),
        ("paste-closed", {f"GET {slugged(101)}": {"status": 301, "headers": [["location", f"{TAB}print?id=101"]],
                                                   "body": ""}}, None,
         "a pasted tab page UG moved where robots.txt closes: no artist page"),
        ("paste-unlinked", dict([got(slugged(101), bare_page(VERSIONS[101].listed(), VERSIONS[101].content,
                                                             artist_url=None))]), None,
         "a pasted tab page that links no artist page"),
        ("paste-unreadable", {f"GET {slugged(101)}": bad}, cached({f"GET {slugged(101)}": bad}),
         "a pasted tab page that won't parse, cached or fetched again: asked again in 7 days"),
    ]:
        w = artist_world(tmp, name, index=[])  # no tab of the artist's to learn the page from instead
        try:
            w.write_overrides(lambda path: add_artist_url(path, ARTIST, slugged(101)))
            made.append(route(w, case, [REST], answers, cache))
        finally:
            w.close()
    return made


def lists(tmp: Path) -> list[dict[str, Any]]:
    """The artist's lists: read whole across their pages; cut short by ``artist_pages_per_kind``, the song left as it
    was; a cached list within 30 days asks nothing, one past them is no answer once the budget is spent; a list that
    answers 404 sends caracole to the unfiltered page, whose filter bar names the lists there are; a page gone."""
    from caracole.overrides import add_artist_url
    from caracole.ug import artist_tabs as listed_tabs
    from caracole.ug.lookup import remember_artist_url
    from caracole.ug.page import parse_version

    made = []

    def pasted_page(w):
        w.write_overrides(lambda path: add_artist_url(path, ARTIST, SODA_URL))

    w = artist_world(tmp, "straddling")
    try:
        pasted_page(w)
        answers = dict([got(list_url("chords"), artist_list([BEFORE, TEA_CHORDS[0]], pages=2)),
                        got(list_url("chords", 2), artist_list([TEA_CHORDS[1], AFTER], page=2, pages=2)),
                        got(list_url("tabs"), artist_list([TEA_TAB]))]) | tea_answers(501, 502, 601)
        made.append(route(w, "the title straddling two pages of the list: both read, then the tabs list", [REST],
                          answers))
    finally:
        w.close()
    w = artist_world(tmp, "cut-short")
    try:
        pasted_page(w)
        pages = [artist_list([listed(510 + n, number=n)], page=n, pages=5) for n in (1, 2, 3)]
        answers = {f"GET {list_url('chords', n)}": ok(pages[n - 1]) for n in (1, 2, 3)}
        made.append(route(w, "a list cut short by the pages a kind may read: the song as it was, unchecked", [REST],
                          answers))
    finally:
        w.close()
    w = artist_world(tmp, "cached")
    try:
        pasted_page(w)
        lists_ = dict([got(list_url("chords"), artist_list(TEA_CHORDS, types=("Chords",)))])
        made.append(route(w, "a list cached within 30 days asks nothing", [REST], tea_answers(501, 502),
                          cache=cached(lists_, fetched_at=LATELY)))
    finally:
        w.close()
    w = artist_world(tmp, "stale")
    try:
        pasted_page(w)
        lists_ = dict([got(list_url("chords"), artist_list(TEA_CHORDS, types=("Chords",)))])
        made.append(route(w, "a list cached past 30 days is no answer once the budget is spent", [REST], {},
                          cache=cached(lists_, fetched_at=LONG_AGO), budget=0))
    finally:
        w.close()
    w = artist_world(tmp, "no-chords-list")
    try:
        pasted_page(w)
        answers = dict([missing(list_url("chords")), got(list_url(), artist_list([BEFORE, TEA_TAB], types=("Tabs",))),
                        got(list_url("tabs"), artist_list([TEA_TAB], types=("Tabs",)))]) | tea_answers(601)
        made.append(route(w, "a chords list that answers 404: the unfiltered page names the lists there are", [REST],
                          answers))
    finally:
        w.close()
    w = artist_world(tmp, "page-gone")
    try:
        with clock():
            remember_artist_url(w.conn, ARTIST_KEY, SODA_URL)
            listed_tabs.store(w.conn, SODA_URL, ARTIST, [parse_version(BEFORE)], read_at=LONG_AGO)
        answers = dict([missing(list_url("chords")), missing(list_url())])
        made.append(route(w, "an artist page gone: its learned address and its listed tabs forgotten, the song checked",
                          [REST], answers))
    finally:
        w.close()
    return made


def titles(tmp: Path) -> list[dict[str, Any]]:
    """Titles: a fuzzy title (rapidfuzz ratio of 90 at least) leading the next by 8 is the song's; two closer than
    that are none; a UG song you rejected for the song drops out, its page's other titles still competing; a title
    the page doesn't list leaves the song not found, checked."""
    from caracole.overrides import add_artist_url, add_reject

    made = []
    for name, tabs, reject, case in [
        ("fuzzy", [listed(521, title="Te Para Dos"), listed(522, title="Te Para Tre")], None,
         "a fuzzy title leading the next by 8 is the song's"),
        ("fuzzy-close", [listed(523, title="Tea Para Tres"), listed(524, title="Te Para Tre")], None,
         "two fuzzy titles closer than 8 are none: not found, checked"),
        ("rejected", [listed(525, title="Te Para Tre"), *TEA_CHORDS], f"{ARTIST_KEY}/{TEA_KEY}",
         "a UG song you rejected drops out, the page's other titles still competing"),
        ("absent", [BEFORE, AFTER], None, "a title the page doesn't list: not found, checked"),
    ]:
        w = artist_world(tmp, name)
        try:
            def edit(path, reject=reject):
                add_artist_url(path, ARTIST, SODA_URL)
                if reject is not None:
                    add_reject(path, TEA_DISPLAY, [reject])

            w.write_overrides(edit)
            tea = {t["id"]: t for t in tabs}
            answers = dict([got(list_url("chords"), artist_list(tabs, types=("Chords",)))])
            for t in tabs:
                if t["song_name"] not in ("Persiana Americana", "Zoom"):
                    others = [o for o in tea.values() if o["id"] != t["id"]]
                    answers.update([got(f"{TAB}{t['id']}", bare_page(t, sheet_markup(f"version {t['id']}", LINES),
                                                                     others))])
            made.append(route(w, case, [REST], answers))
        finally:
            w.close()
    return made


def matched(tmp: Path) -> list[dict[str, Any]]:
    """A matched song whose index tabs hold no chords (bare ids): its own text tab's page teaches the artist page,
    whose chords list gives the sheet's candidates."""
    w = World(tmp, "own-tabs", index=[(201, SONG_KEY, "tabs")])
    try:
        own = {201: VERSIONS[201]}
        answers = answers_of(201, versions=own) | dict([
            got(list_url("chords"), artist_list([listed(531, title=TITLE), listed(532, title=TITLE, number=2)],
                                                types=("Chords",))),
        ])
        chords = [listed(531, title=TITLE), listed(532, title=TITLE, number=2)]
        for t in chords:
            answers.update([got(f"{TAB}{t['id']}", bare_page(t, sheet_markup(f"version {t['id']}", LINES),
                                                             [o for o in chords if o is not t]))])
        return [route(w, "a matched song with no chords in the index: its own tab teaches the page, the chords list "
                         "the sheet", [REST], answers)]
    finally:
        w.close()


def errors(tmp: Path) -> list[dict[str, Any]]:
    """What is never a miss on the artist's page (errors are never misses): a list UG blocks, one that fails, one
    that won't parse, and a teaching tab that fails, each raised with nothing checked; a list UG moves where robots.txt
    closes, which ends it unread (the unfiltered page then names the lists there are); and an artist whose page can't
    be found, a pasted tab page that led nowhere and no tab of theirs in the index, asked nothing."""
    from caracole.overrides import add_artist_url

    made = []
    closed = {"status": 301, "headers": [["location", "https://www.ultimate-guitar.com/search.php?search_type=title"]],
              "body": ""}
    for name, answers, case in [
        ("list-blocked", dict([got(list_url("chords"), "Forbidden", 403)]),
         "a chords list UG blocks: raised, nothing checked, the song as it was"),
        ("list-failed", dict([got(list_url("chords"), "Server error", 500)]),
         "a chords list that fails (500): an error raised, never a miss"),
        ("list-unreadable", dict([got(list_url("chords"), UNREADABLE)]),
         "a chords list that won't parse: an error raised, never a miss"),
        ("list-closed", {f"GET {list_url('chords')}": closed} | dict([
            got(list_url(), artist_list([BEFORE, TEA_TAB], types=("Tabs",))),
            got(list_url("tabs"), artist_list([TEA_TAB], types=("Tabs",)))]) | tea_answers(601),
         "a chords list UG moves where robots.txt closes ends unread: the unfiltered page names the lists there are"),
    ]:
        w = artist_world(tmp, name)
        try:
            w.write_overrides(lambda path: add_artist_url(path, ARTIST, SODA_URL))
            made.append(route(w, case, [REST], answers))
        finally:
            w.close()
    w = artist_world(tmp, "teaching-failed")
    try:
        made.append(route(w, "a slugged tab that fails as it would teach the artist's page: raised, nothing learned",
                          [REST], dict([got(slugged(101), "Server error", 500)])))
    finally:
        w.close()
    w = artist_world(tmp, "unknown-artist", index=[])
    try:
        from caracole.db import kv_set_json

        w.write_overrides(lambda path: add_artist_url(path, ARTIST, slugged(101)))
        with clock():
            kv_set_json(w.conn, "ug:pasted_tab:101", {"artist_url": None, "problem": "UG answers 404 for it",
                                                      "at": LATELY})
        made.append(route(w, "an artist whose pasted tab page led nowhere and whom the index doesn't list: their page "
                             "unknown, nothing asked, nothing checked", [REST], {}))
    finally:
        w.close()
    w = artist_world(tmp, "nothing-known", index=[])
    try:
        made.append(route(w, "an artist nothing names a page for and no tab teaches: nothing asked, nothing checked",
                          [REST], {}))
    finally:
        w.close()
    return made


# UG's artist directory names the page (ug/directory.py ``artist_page_for``): Daði Freyr's, the owner's report of
# 2026-12-05. UG lists every tab of an artist whose name has a letter outside ASCII by a bare id, so the index has no
# row of theirs, and their page by its number alone, which only UG's letter listings name.
DADI, DADI_ID, DADI_KEY = "Daði Freyr", 530789, "dadi-freyr"
DADI_URL = f"https://www.ultimate-guitar.com/artist/{DADI_ID}"
DADI_LIST = f"{DADI_URL}?filter=chords"
DIRECTORY_ALONE = "UG's directory alone"  # in the case of each record whose artist's page nothing else names


def dadi_listed(tab_id: int, title: str, *, rating: float = 4.5, votes: int = 10, kind: str = "Chords"
                ) -> dict[str, Any]:
    return version_dict(tab_id, type=kind, rating=rating, votes=votes, song=title, artist=DADI, song_id=tab_id,
                        tab_url=f"{TAB}{tab_id}")


DADI_CHORDS = [dadi_listed(3635354, "10 Years"), dadi_listed(3756575, "Somebody Else Now", rating=4.74, votes=15),
               dadi_listed(3022190, "Think About Things", rating=4.8, votes=120)]
DADI_TABS = [dadi_listed(4410001, "Sabada", kind="Tabs", rating=4.2, votes=4),
             dadi_listed(3756580, "Somebody Else Now", kind="Tabs", rating=4.5, votes=3)]
DADI_UKULELE = [dadi_listed(4410002, "Whole Again", kind="Ukulele Chords", rating=4.6, votes=8)]
DADI_TABS_LIST = f"{DADI_URL}?filter=tabs"
DADI_UKULELE_LIST = f"{DADI_URL}?filter=ukulele"


def dadi_chords_list() -> str:
    return make_artist_page_html(DADI_ID, DADI, DADI_CHORDS, path=f"/artist/{DADI_ID}", types=["Chords"])


def dadi_list(tabs: list[dict[str, Any]]) -> str:
    """One of their lists, its filter bar offering chords, tabs and ukulele chords."""
    return make_artist_page_html(DADI_ID, DADI, tabs, path=f"/artist/{DADI_ID}",
                                 types=["Chords", "Tabs", "Ukulele Chords"])


DADI_LISTS = {DADI_LIST: lambda: dadi_list(DADI_CHORDS), DADI_TABS_LIST: lambda: dadi_list(DADI_TABS),
              DADI_UKULELE_LIST: lambda: dadi_list(DADI_UKULELE)}


def dadi_page(tab_id: int) -> tuple[str, dict[str, Any]]:
    """The bare page of one of their tabs, which links their page."""
    tab = next(t for t in [*DADI_CHORDS, *DADI_TABS, *DADI_UKULELE] if t["id"] == tab_id)
    markup = tab_markup(f"tab {tab_id}") if tab["type"] == "Tabs" else sheet_markup(f"version {tab_id}", LINES)
    return got(f"{TAB}{tab_id}", make_tab_page_html(tab, [], content=markup, artist_url=DADI_URL))


def dadi_answers(tab_id: int) -> dict[str, dict[str, Any]]:
    """Their chords list, at their page's bare address, and the bare page of one of its tabs."""
    return dict([got(DADI_LIST, dadi_chords_list()), dadi_page(tab_id)])


def dadi_world(tmp: Path, name: str, title: str, key: str, *, listed_tabs: bool = False, named: bool = True,
               lists: tuple[str, ...] = ()) -> "World":
    """A song of theirs matched to ``dadi-freyr/<key>`` in a library whose index lists no tab of theirs; with
    ``named``, UG's artist directory naming their page (``directory.store_page``: a bare address, no slug); with
    ``listed_tabs``, the tabs of their chords list as an index merge brings a phone them (``ug_artist_tabs``, what a
    search lists), and of each of ``lists`` (``DADI_LISTS``' addresses) too; the page itself never in this caracole's
    HTTP cache. No ``[artist_url]``, no kv ``ug:artist_url:``."""
    from caracole.ug import artist_tabs, directory
    from caracole.ug.artist import parse_artist_page
    from caracole.ug.bands import ListedArtist, ListingPage

    w = World(tmp, name, index=[], artist=DADI, title=title, match=(DADI_KEY, key))
    with clock():
        if named:
            artist = ListedArtist(DADI_ID, DADI, "", DADI_URL, 19, None)
            directory.store_page(w.conn, ListingPage("d", 1, 1, 1, (artist,)), seen_at=LATELY, started=LATELY,
                                 now=NOW)
        pages = [(DADI_LIST, dadi_chords_list())] if listed_tabs else []
        for url in lists:
            pages.append((url, DADI_LISTS[url]()))
        for url, html in pages:
            page = parse_artist_page(html.encode("utf-8"), url=url)
            artist_tabs.store(w.conn, DADI_URL, page.name, page.tabs, read_at=LATELY)
    return w


def not_found(w: "World") -> None:
    from caracole.songs import update_song

    with clock():
        update_song(w.conn, w.song_id, match_decision="not_found", match_step=None, match_score=None,
                    match_artist_key=None, match_song_key=None, match_candidates=[])


def directory(tmp: Path) -> list[dict[str, Any]]:
    """An artist whose page only UG's artist directory names (``_known_artist_page``'s and ``artist_is_known``'s last
    resort, ``directory.artist_page_for``): a lookup's two passes of a song matched to the keys a search's row picks,
    none of its tabs in the index, whose chords list gives the sheet; and a song the index can't place, found on that
    page."""
    made = []
    w = dadi_world(tmp, "directory-matched", "Somebody Else Now", "somebody-else-now", listed_tabs=True)
    try:
        made.append(route(w, f"a matched song with no tab in the index, its artist's page named by {DIRECTORY_ALONE}: "
                             "the chords list the sheet", [FIRST, REST], dadi_answers(3756575)))
    finally:
        w.close()
    w = dadi_world(tmp, "directory-route", "Think About Things", "think-about-things")
    try:
        not_found(w)
        made.append(route(w, f"a song the index can't place, found on its artist's page named by {DIRECTORY_ALONE}",
                          [REST], dadi_answers(3022190)))
    finally:
        w.close()
    return made


def listed_records(tmp: Path) -> list[dict[str, Any]]:
    """A song a search's row picks whose tabs the index doesn't hold and an artist page's listed tabs do
    (``ug_artist_tabs``): its page the one those tabs name, with no directory row (``_known_artist_page``'s third
    place); the lists of the kinds its rows count read, the tabs list in the pass that fills the tab slot alone
    (``_listed_kinds``); an artist's page read from a pasted link, then one of their songs fetched; nothing naming the
    page (nothing asked, nothing checked: ``PAGE_UNKNOWN``); and the owner's songs of 2026-12-05, which a pass that
    asked nothing marked checked, fetched at the next lookup."""
    from caracole.db import kv_set
    from caracole.songs import update_song
    from caracole.ug import link as ug_link
    from caracole.ug_urls import read_link

    made = []
    w = dadi_world(tmp, "listed-matched", "Somebody Else Now", "somebody-else-now", listed_tabs=True, named=False)
    try:
        made.append(route(w, "a matched song with no tab in the index, its artist's page named by its listed tabs "
                             "alone: the chords list the sheet", [FIRST, REST], dadi_answers(3756575)))
    finally:
        w.close()
    w = dadi_world(tmp, "listed-route", "Think About Things", "think-about-things", listed_tabs=True, named=False)
    try:
        not_found(w)
        made.append(route(w, "a song the index can't place, found on its artist's page named by their listed tabs "
                             "alone", [REST], dadi_answers(3022190)))
    finally:
        w.close()
    lists_of = {url: dict([got(url, f())]) for url, f in DADI_LISTS.items()}
    w = dadi_world(tmp, "listed-chords-and-tab", "Somebody Else Now", "somebody-else-now",
                   lists=(DADI_LIST, DADI_TABS_LIST))
    try:
        made.append(route(w, "a picked song whose listed tabs count chords and a text tab: the chords list for the "
                             "sheet, then the tabs list and the tab in the pass that fills the tab slot",
                          [FIRST, REST], lists_of[DADI_LIST] | lists_of[DADI_TABS_LIST] |
                          dict([dadi_page(3756575), dadi_page(3756580)])))
    finally:
        w.close()
    w = dadi_world(tmp, "listed-tab-alone", "Sabada", "sabada", lists=(DADI_LIST, DADI_TABS_LIST))
    try:
        made.append(route(w, "a picked song whose listed tabs count a text tab alone: no list in the sheet pass, the "
                             "tabs list and the tab in the next", [FIRST, REST],
                          lists_of[DADI_TABS_LIST] | dict([dadi_page(4410001)])))
    finally:
        w.close()
    w = dadi_world(tmp, "listed-ukulele", "Whole Again", "whole-again", lists=(DADI_LIST, DADI_UKULELE_LIST))
    try:
        made.append(route(w, "a picked song whose listed tabs count ukulele chords alone: the ukulele list, its "
                             "sheet", [FIRST, REST], lists_of[DADI_UKULELE_LIST] | dict([dadi_page(4410002)])))
    finally:
        w.close()
    w = dadi_world(tmp, "pasted-link", "Think About Things", "think-about-things", named=False)
    try:
        link = lists_of[DADI_LIST] | lists_of[DADI_TABS_LIST]
        with w.client(link) as client, clock():
            ug_link.read(w.context(client, REST), read_link(DADI_URL), lambda *said: None)  # caracole ug --link
        w.settle()
        made.append(route(w, "an artist's page read from a pasted link, then one of their songs picked: the lists "
                             "from the cache, the tab at its page", [FIRST, REST], dict([dadi_page(3022190)]),
                          cache=cached(link, fetched_at=LATELY)))
    finally:
        w.close()
    w = dadi_world(tmp, "nothing-names", "Somebody Else Now", "somebody-else-now", named=False)
    try:
        made.append(route(w, "a picked song whose artist's page nothing names and no tab teaches: UG asked nothing, "
                             "nothing marked checked, the song still owed", [FIRST, REST], {}))
    finally:
        w.close()
    w = dadi_world(tmp, "owners-state", "Im Not Bitter", "im-not-bitter", listed_tabs=True)
    try:
        with clock():
            update_song(w.conn, w.song_id, match_step="override", ug_dirty=False, ug_checked_at=LATELY)
            kv_set(w.conn, f"ug:artist_page_checked:{w.song_id}", LATELY)
        bitter = dadi_listed(5160763, "Im Not Bitter")
        chords = make_artist_page_html(DADI_ID, DADI, [*DADI_CHORDS, bitter], path=f"/artist/{DADI_ID}",
                                       types=["Chords"])
        page = make_tab_page_html(bitter, [], content=sheet_markup("version 5160763", LINES), artist_url=DADI_URL)
        made.append(route(w, "the owner's song of 2026-12-05, matched by a search row's pick and marked checked by a "
                             "pass that asked nothing: fetched at the next lookup", [FIRST, REST],
                          dict([got(DADI_LIST, chords), got(f"{TAB}5160763", page)])))
    finally:
        w.close()
    return made


def cut_short(base: str, artist_id: int, artist: str, path: str | None = None) -> dict[str, dict[str, Any]]:
    """The first three pages of five of an artist's chords list: more than a kind may read (``artist_pages_per_kind``)."""
    from caracole.ug.artist import artist_page_url

    def tab(n: int) -> dict[str, Any]:
        return version_dict(540 + n, type="Chords", song=f"Song {n}", artist=artist, tab_url=f"{TAB}{540 + n}")

    return {f"GET {artist_page_url(base, kind='chords', page=n)}": ok(make_artist_page_html(
        artist_id, artist, [tab(n)], page=n, pages=5, path=path, types=["Chords"])) for n in (1, 2, 3)}


def matched_lists(tmp: Path) -> list[dict[str, Any]]:
    """What the lists of a matched song's artist do to it (``_artist_page_versions``): its own text tab teaching no
    page and no other tab of the artist's in the index, a check of a pass that read a tab page; a chords list cut short
    by the pages a kind may read, the song left as it was (for a song with no chords in the index, a song found on its
    artist's page before, and a search row's pick); its artist's page gone; an unfiltered page UG moves where
    robots.txt closes, which offers no list; a teaching tab UG moves where it closes, passed over."""
    from caracole.overrides import add_artist_url
    from caracole.songs import update_song

    made = []
    unlinked = {f"GET {slugged(201, 'tabs')}": ok(make_tab_page_html(VERSIONS[201].listed(), [],
                                                                    content=VERSIONS[201].content))}
    w = World(tmp, "own-tab-teaches-none", index=[(201, SONG_KEY, "tabs")])
    try:
        made.append(route(w, "a matched song with no chords in the index whose own tab links no artist page: no page, "
                             "checked, the tab kept", [REST], unlinked))
    finally:
        w.close()
    w = World(tmp, "own-tab-cut-short", index=[(201, SONG_KEY, "tabs")])
    try:
        made.append(route(w, "a matched song with no chords in the index, its chords list cut short: the song as it "
                             "was", [REST], answers_of(201, versions={201: VERSIONS[201]}) |
                          cut_short(SODA_URL, ARTIST_ID, ARTIST)))
    finally:
        w.close()
    w = World(tmp, "own-tab-page-gone", index=[(201, SONG_KEY, "tabs")])
    try:
        made.append(route(w, "a matched song with no chords in the index, its artist's page gone: forgotten, checked, "
                             "the tab kept", [REST], answers_of(201, versions={201: VERSIONS[201]}) |
                          dict([missing(list_url("chords")), missing(list_url())])))
    finally:
        w.close()
    w = artist_world(tmp, "found-before-cut-short", index=[])
    try:
        with clock():
            update_song(w.conn, w.song_id, match_decision="accept", match_step="artist_page", match_score=100.0,
                        match_artist_key=ARTIST_KEY, match_song_key=TEA_KEY)
        w.write_overrides(lambda path: add_artist_url(path, ARTIST, SODA_URL))
        made.append(route(w, "a song found on its artist's page before, its lists read again and cut short: the song "
                             "as it was", [REST], cut_short(SODA_URL, ARTIST_ID, ARTIST)))
    finally:
        w.close()
    w = dadi_world(tmp, "listed-cut-short", "Somebody Else Now", "somebody-else-now", lists=(DADI_LIST,))
    try:
        made.append(route(w, "a picked song whose listed tabs count chords, its chords list cut short: the song as it "
                             "was", [FIRST], cut_short(DADI_URL, DADI_ID, DADI, path=f"/artist/{DADI_ID}")))
    finally:
        w.close()
    w = artist_world(tmp, "unfiltered-closed")
    try:
        w.write_overrides(lambda path: add_artist_url(path, ARTIST, SODA_URL))
        closed = {"status": 301, "headers": [["location", "https://www.ultimate-guitar.com/search.php?q=x"]],
                  "body": ""}
        made.append(route(w, "a chords list that answers 404 and an unfiltered page UG moves where robots.txt closes: "
                             "no list offered, not found, checked", [REST],
                          dict([missing(list_url("chords"))]) | {f"GET {list_url()}": closed}))
    finally:
        w.close()
    w = artist_world(tmp, "teaching-closed")
    try:
        made.append(route(w, "a slugged tab UG moves where robots.txt closes as it would teach the artist's page: "
                             "passed over", [REST], {f"GET {slugged(101)}": {
                                 "status": 301, "headers": [["location", f"{TAB}print?id=101"]], "body": ""}}))
    finally:
        w.close()
    return made


def mixed_records(tmp: Path) -> list[dict[str, Any]]:
    """A song the index holds a tab of (slugged) whose artist's page lists a kind none of its index tabs is (bare ids):
    the list of that kind read too, as ``_listed_kinds`` counts it: the tabs list in the pass that fills the tab slot,
    beside the index's chords; the ukulele chords list beside the chords list for a song whose index holds a text tab
    alone."""
    lists_of = {url: dict([got(url, f())]) for url, f in DADI_LISTS.items()}

    def slugged(w: "World", tab_id: int, title: str, key: str, kind: str) -> dict[str, Any]:
        path = f"{DADI_KEY}/{key}-{kind}-{tab_id}"
        w.conn.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                       "VALUES (?, ?, ?, ?, 'last', ?, ?)", (tab_id, DADI_KEY, key, kind, ADDED, path))
        tab = version_dict(tab_id, type=UG_TYPES[kind], rating=4.0, votes=5, song=title, artist=DADI, song_id=tab_id,
                           tab_url=f"{TAB}{path}")
        markup = tab_markup(f"tab {tab_id}") if kind == "tabs" else sheet_markup(f"version {tab_id}", LINES)
        return dict([got(f"{TAB}{path}", make_tab_page_html(tab, [], content=markup, artist_url=DADI_URL))])

    made = []
    w = dadi_world(tmp, "mixed-tab", "Somebody Else Now", "somebody-else-now", named=False,
                   lists=(DADI_LIST, DADI_TABS_LIST))
    try:
        own = slugged(w, 3756599, "Somebody Else Now", "somebody-else-now", "chords")
        made.append(route(w, "a picked song the index holds chords of, its text tab a bare id its artist's page lists: "
                             "the index's chords for the sheet, then the tabs list and the tab in the pass that fills "
                             "the tab slot", [FIRST, REST],
                          own | lists_of[DADI_TABS_LIST] | dict([dadi_page(3756580)])))
    finally:
        w.close()
    w = dadi_world(tmp, "mixed-tab-cut-short", "Somebody Else Now", "somebody-else-now", named=False,
                   lists=(DADI_LIST, DADI_TABS_LIST))
    try:
        from caracole.ug.artist import artist_page_url

        own = slugged(w, 3756599, "Somebody Else Now", "somebody-else-now", "chords")
        tabs = {f"GET {artist_page_url(DADI_URL, kind='tabs', page=n)}": ok(make_artist_page_html(
            DADI_ID, DADI, [dadi_listed(4420000 + n, f"Song {n}", kind="Tabs")], page=n, pages=5,
            path=f"/artist/{DADI_ID}", types=["Chords", "Tabs"])) for n in (1, 2, 3)}
        made.append(route(w, "a picked song the index holds chords of, its tabs list cut short by the pages a kind may "
                             "read: the sheet kept, the song left dirty", [REST], own | tabs))
    finally:
        w.close()
    w = dadi_world(tmp, "mixed-ukulele", "Whole Again", "whole-again", named=False,
                   lists=(DADI_LIST, DADI_UKULELE_LIST))
    try:
        own = slugged(w, 4410099, "Whole Again", "whole-again", "tabs")
        made.append(route(w, "a picked song the index holds a text tab of alone, its ukulele chords a bare id its "
                             "artist's page lists: the chords and ukulele chords lists, the ukulele chords its sheet",
                          [FIRST, REST],
                          own | lists_of[DADI_LIST] | lists_of[DADI_UKULELE_LIST] | dict([dadi_page(4410002)])))
    finally:
        w.close()
    return made


def artist_records(tmp: Path) -> list[dict[str, Any]]:
    return [*learned(tmp), *pasted(tmp), *lists(tmp), *titles(tmp), *matched(tmp), *errors(tmp), *directory(tmp),
            *listed_records(tmp), *matched_lists(tmp), *mixed_records(tmp)]


# --- caracole versions --keep and --keep-more -------------------------------------------------------------------


class KeepRefused(Exception):
    """A keep's refusal (``_common.fail``): the version isn't one the song may keep, its words. The phone's
    ``VersionsCommands.KeepRefused``."""


class _Turn:
    """The record's client as one command's own (``make_client``'s): its requests counted from the command's start,
    and closing it leaves it open for the next command, so the record's turns share its cache, pace and events."""

    def __init__(self, client):
        self._client = client
        self._start = client.requests_made

    def __getattr__(self, name):
        return getattr(self._client, name)

    @property
    def requests_made(self) -> int:
        return self._client.requests_made - self._start

    def close(self) -> None:
        pass


class _Open:
    """The world's connection, which a command's ``closing(open_db(cfg))`` leaves open."""

    def __init__(self, conn):
        self._conn = conn

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def close(self) -> None:
        pass


PROGRESS = "caracole-progress: "


def phone_lines(lines: list[str], library: Path) -> list[str]:
    """The lines a keep prints that the phone's ``VersionsCommands`` says, in the phone's order: the runner (lane
    lookup's VersionsRunner) says the song stage's start and ends the command (``done``), and says the command's last
    line, which it returns, once it has returned, after the ``pdf`` and ``pages`` stages (at whose running events the
    runner makes the pages); no ``Viewer:`` line, the phone's viewer a page it serves. The library's folder is written
    ``{library}``."""
    out = []
    for line in lines:
        if line.startswith(PROGRESS):
            event = json.loads(line[len(PROGRESS):])
            if "done" in event or (event.get("stage") == "song" and event.get("state") == "running"):
                continue
        elif line.startswith("Viewer: "):
            continue
        out.append(line.replace(str(library), "{library}"))
    last = max((i for i, line in enumerate(out) if not line.startswith(PROGRESS)), default=None)
    if last is not None:
        out.append(out.pop(last))
    return out


def versions_record(w: "World", case: str, turns: list[tuple[str, int | None]], answers: dict[str, dict[str, Any]],
                    cache: dict[str, Any] | None = None, budget: int = 10) -> dict[str, Any]:
    """``versions_cmd.keep`` (``("keep", tab)``) and ``keep_more`` (``("keep_more", None)``) of the world's song in
    turn, each with ``progress`` on (caracole serve's), through the record's client (``_Turn``), at the record's now:
    each turn's lines (``phone_lines``), or the refusal that ended it (``{"error"}``). Its pages are the runner's:
    ``render_all`` and ``write_pages`` stand still."""
    import types

    from caracole import config, versions_cmd
    from caracole.config import RankPolicy

    cfg = types.SimpleNamespace(rank=RankPolicy(), library_dir=w.library, overrides_file=w.overrides_file,
                                provider=lambda name: config.DEFAULT_PROVIDERS[name])

    def refuse(message, code=1):
        raise KeepRefused(message)

    def call(clients):
        done = []
        for command, tab in turns:
            lines: list[str] = []
            with mock.patch.object(versions_cmd, "load_ovr", lambda cfg: w.overrides()), \
                    mock.patch.object(versions_cmd, "exclusive", lambda *a, **k: nullcontext()), \
                    mock.patch.object(versions_cmd, "open_db", lambda cfg: _Open(w.conn)), \
                    mock.patch.object(versions_cmd, "make_client", lambda *a, **k: _Turn(clients["ug"])), \
                    mock.patch.object(versions_cmd, "utcnow", lambda: NOW), \
                    mock.patch.object(versions_cmd, "write_pages", lambda *a, **k: None), \
                    mock.patch.object(versions_cmd, "fail", refuse), \
                    mock.patch("caracole.render.render_all", lambda *a, **k: None), \
                    mock.patch("typer.echo", lines.append):
                try:
                    if command == "keep":
                        versions_cmd.keep(cfg, w.display, tab, progress=True)
                    else:
                        versions_cmd.keep_more(cfg, w.display, progress=True)
                except KeepRefused as e:
                    done.append({"error": str(e)})
                    continue
            done.append({"lines": phone_lines(lines, w.library)})
        return done

    kw = {"song": w.song_id, "turns": [{"command": c, "tab": t} for c, t in turns]}
    return w.record("caracole.versions_cmd", case, call, kw, answers, cache, budget)


def keep_world(tmp: Path, name: str) -> "World":
    """The library a lookup left (keep_records'): the sheet 103, 104 and 102 beside it, the tab 202."""
    w = World(tmp, name)
    w.run([FIRST, REST], answers_of(101, 102, 103, 104, 201, 202, versions=VERSIONS))
    return w


def versions_records(tmp: Path) -> list[dict[str, Any]]:
    """``caracole versions --keep`` and ``--keep-more`` as caracole serve runs them, over the library a lookup left:
    keep's every answer and refusal in turn; a block, then the cooldown; keep-more through one client, a version it
    can't keep noted (``note_unkeepable``), until a block or the lookup's budget; and nothing left to keep."""
    from caracole.config import RankPolicy
    from caracole.overrides import add_block
    from caracole.sheet_versions import in_library
    from caracole.versions import mark_gone

    def answer(tab_id: int, status: int, body: str) -> dict[str, dict[str, Any]]:
        return {f"GET {slugged(tab_id)}": {"status": status, "headers": HTML, "body": body}}

    made = []
    w = keep_world(tmp, "keep-turns")
    try:
        w.write_overrides(lambda path: add_block(path, 110))
        with clock():
            mark_gone(w.conn, next(v.version_id for v in in_library(w.conn, w.song_id, RankPolicy())
                                   if v.tab_id == "111"))
        w.settle()
        answers = answers_of(101, 105, 107, versions=VERSIONS) | answer(108, 404, NOT_FOUND) | \
            answer(109, 500, "Server error")
        # The refusals first: a page read lists 111 again, which UG then has.
        turns = [("keep", 111), ("keep", 999), ("keep", 110), ("keep", 101), ("keep", 103), ("keep", 104),
                 ("keep", 105), ("keep", 107), ("keep", 108), ("keep", 109)]
        made.append(versions_record(w, "keep's answers in turn: refused (gone, not listed, blocked), kept, the sheet, "
                                       "kept already, the same text, held, gone now, failed", turns, answers))
    finally:
        w.close()
    w = keep_world(tmp, "keep-blocked")
    try:
        made.append(versions_record(w, "a keep UG blocks: the cooldown it began, then neither command asks",
                                    [("keep", 101), ("keep_more", None), ("keep", 105)],
                                    answer(101, 403, "Forbidden")))
    finally:
        w.close()
    w = keep_world(tmp, "keep-more-blocked")
    try:
        answers = answers_of(101, 105, 107, versions=VERSIONS) | answer(108, 403, "Forbidden")
        made.append(versions_record(w, "keep-more in rank order through one client: kept, the same text, held "
                                       "(noted), then a block", [("keep_more", None)], answers))
    finally:
        w.close()
    w = keep_world(tmp, "keep-more-spent")
    try:
        made.append(versions_record(w, "keep-more until the lookup's budget is spent, then again with none left",
                                    [("keep_more", None), ("keep_more", None)], answers_of(101, versions=VERSIONS),
                                    budget=1))
    finally:
        w.close()
    w = World(tmp, "keep-more-none", index=[(101, SONG_KEY, "chords")])
    try:
        w.run([REST], answers_of(101, versions={101: VERSIONS[101]}))
        made.append(versions_record(w, "keep-more with nothing left to keep sends nothing", [("keep_more", None)],
                                    {}))
    finally:
        w.close()
    return made


# --- the tests --------------------------------------------------------------------------------------------------


def every_file(tmp: Path) -> dict[Path, str]:
    (tmp / "stages").mkdir(parents=True)
    return {SHEET: jsonl(sheet_records(tmp / "sheet"), corpus="lookup/ug_sheet", made_by=MADE_BY),
            STAGES: jsonl(stage_records(tmp / "stages"), corpus="lookup/ug_sheet_stages", made_by=MADE_BY),
            KEEP: jsonl(keep_records(tmp / "keep"), corpus="lookup/ug_keep", made_by=MADE_BY),
            ARTIST_ROUTE: jsonl(artist_records(tmp / "artist"), corpus="lookup/ug_artist", made_by=MADE_BY),
            VERSIONS_CMD: jsonl(versions_records(tmp / "versions"), corpus="lookup/commands_versions",
                                made_by=MADE_BY)}


@pytest.fixture(scope="module")
def made(tmp_path_factory) -> dict[Path, str]:
    return every_file(tmp_path_factory.mktemp("ug-fetch"))


@pytest.mark.parametrize("path", [SHEET, STAGES, KEEP, ARTIST_ROUTE, VERSIONS_CMD], ids=lambda p: p.name)
def test_the_vector_is_what_ug_fetch_does(made, path):
    check(path, made[path])


def test_the_vectors_are_the_same_on_another_run(made, tmp_path):
    assert every_file(tmp_path) == made


def _records(text: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in text.splitlines()[1:]]


def test_every_answer_of_keep_version_is_recorded(made):
    [turns] = _records(made[KEEP])
    assert turns["out"]["result"] == ["kept", "same", "held", "sheet", "gone", "unreadable", "closed", "no text",
                                      "unknown", "unknown"]


def test_the_lookups_passes_ask_as_get_py_does(made):
    two = next(r for r in _records(made[SHEET]) if r["case"].startswith("a lookup's sheet pass"))
    first, rest = two["out"]["result"]
    assert (first["settled"], first["tab"], first["kept_versions"]) == (True, None, [])
    assert rest["kept_versions"] and rest["tab"] == 202 and rest["sheet"] != first["sheet"]
    assert two["out"]["library"]["Soda Stereo/Persiana Americana/sheet (auto).txt"] is None
    files = {f["name"] for f in two["out"]["rows"]["files"]}
    assert {"sheet.txt", "sheet.json", "tab.txt", "tab.json"} <= files
    assert any(n.startswith("version-") and n.endswith(".json") for n in files)


def test_the_unreadable_notes_double_to_ninety_days(made):
    key = "ug:unreadable:101"
    out = {r["case"]: r.get("out") or r["after"] for r in _records(made[SHEET])}
    first = out["a cached page that won't parse, nor fetched again: asked again in 7 days"]
    noted = [json.loads(out[case]["kv"][key]) for case in (
        "a cached page that won't parse, nor fetched again: asked again in 7 days",
        "due again and still unreadable: twice as long", "unreadable a fifth time: 90 days at most")]
    assert [(n["until"], n["strikes"]) for n in noted] == [
        ("2026-11-10T12:00:00Z", 1), ("2026-11-17T12:00:00Z", 2), ("2027-02-01T12:00:00Z", 5)]
    waits = out["not due yet: nothing is sent, the song stays dirty"]
    assert key not in waits["kv"] and not any("chords-101" in r for r in waits["requests"])
    assert out["due and read at last: the note goes"]["kv"][key] is None
    song = first["rows"]["songs"][0]
    assert (song["ug_dirty"], song["ug_checked_at"]) == (1, None)


def test_a_block_a_spent_budget_a_parse_error_and_a_shared_folder_raise_as_the_phone_must(made):
    raised = {r["case"]: r["raises"]["type"] for r in _records(made[SHEET]) if "raises" in r}
    assert sorted(raised.values()) == ["BudgetExhausted", "PageParseError", "ProviderBlocked", "SharedFolder"]


def test_every_body_is_a_text_or_a_fixture_reference(made):
    for text in (made[SHEET], made[KEEP], made[ARTIST_ROUTE], made[VERSIONS_CMD]):
        for r in _records(text):
            for entry in [*r["answers"].values(), *r["cache"].get("ug", {}).values()]:
                assert set(entry["body"]) <= {"text", "fixture"}


def test_the_new_cases_come_to_what_they_say(made):
    out = {r["case"]: r for r in _records(made[SHEET])}
    acoustic = out["a variant in the title: the versions of that label rank first, in each slot"]["out"]["result"]
    assert (acoustic[1]["sheet"], acoustic[1]["tab"]) == (104, 201)
    links = out["no version on the page links to a tab page: a parse error, never no versions"]["raises"]
    assert links["type"] == "PageParseError" and "links to a tab page" in links["message"]
    shared = out["a sheet that would go where another song keeps its own: SharedFolder, nothing written over it"]
    assert shared["raises"]["type"] == "SharedFolder" and not shared["after"]["library"]
    pin = out["a pin at a slugged address robots.txt closes pins nothing, and nothing is asked of it"]
    assert not any("/track/" in r for r in pin["out"]["requests"]) and pin["out"]["result"][0]["sheet"] is not None


def test_the_stages_words_cover_every_answer_of_ug_ready(made):
    said = {r["case"]: r["out"] for r in _records(made[STAGES]) if r["fn"] == "caracole.get._Lookup._ug_ready"}
    from caracole.get import NOT_IN_INDEX

    assert said["matched"] is None and said["not found, nothing known of its artist"] == NOT_IN_INDEX
    assert said["not found, a tab page pasted that leads to no artist page"] == NOT_IN_INDEX
    assert said["not found, an empty page learned is none"] == NOT_IN_INDEX
    assert said["a review of UG songs"].startswith("not sure which UG song")
    known = [c for c, s in said.items() if c.startswith("not found") and s is None]
    assert len(known) == 9, known


def test_a_song_found_on_its_artists_page_is_matched_there(made):
    found = [r for r in _records(made[ARTIST_ROUTE])
             if "out" in r and r["out"]["result"][-1]["settled"] and not r["out"]["result"][-1]["artist_page"]
             and "tabs list cut short" not in r["case"]]  # the sheet kept, the song left as it was for the tab
    assert len(found) >= 6
    for r in found:
        song = r["out"]["rows"]["songs"][0]
        [before] = [f["row"] for f in r["fixture"] if f.get("table") == "songs"]
        step = before["match_step"] if before["match_decision"] == "accept" else "artist_page"  # a match stands
        assert (song["match_decision"], song["match_step"]) == ("accept", step), r["case"]
        assert r["out"]["kv"].get("ug:artist_page_checked:1") == STAMP, r["case"]
        assert r["noted"] or "page gone" in r["case"], r["case"]  # every list stored is noted for the computer


def test_at_most_learn_tries_slugged_tabs_are_read_to_learn_the_artists_page(made):
    from caracole.ug.fetch import LEARN_TRIES

    out = {r["case"]: r for r in _records(made[ARTIST_ROUTE])}
    tries = next(r for case, r in out.items() if case.startswith("LEARN_TRIES slugged tabs at most"))["out"]
    assert len(tries["requests"]) == LEARN_TRIES == 3
    assert not any(r.endswith("zoom-chords-304") for r in tries["requests"])
    assert tries["kv"].get("ug:artist_page_checked:1") == STAMP
    assert not any(k.startswith("ug:artist_url:") for k in tries["kv"])
    assert "songs" not in tries["rows"]  # the song as it was: not found


def test_a_pasted_tab_page_is_read_once_and_what_it_led_to_kept(made):
    out = {r["case"]: r for r in _records(made[ARTIST_ROUTE])}
    read = out["a tab page pasted under [artist_url] read once for its artist page"]
    assert json.loads(read["out"]["kv"]["ug:pasted_tab:101"]) == {"artist_url": SODA_URL, "problem": None,
                                                                   "at": STAMP}
    problems = {r["paste_problem"][1] for r in out.values() if r["paste_problem"]}
    assert {"UG answers 404 for it", "robots.txt closes it to caracole", "it doesn't link to its artist's page"} <= \
        problems
    for r in out.values():
        if r["paste_problem"]:  # no verdict: the song wasn't looked for
            assert "ug:artist_page_checked:1" not in (r.get("out") or r["after"])["kv"], r["case"]


def test_a_list_is_read_as_far_as_the_pages_a_kind_may_read_and_a_stale_one_is_no_answer(made):
    out = {r["case"]: r for r in _records(made[ARTIST_ROUTE])}
    short = out["a list cut short by the pages a kind may read: the song as it was, unchecked"]["out"]
    assert len(short["requests"]) == 3 and "ug:artist_page_checked:1" not in short["kv"]
    stale = out["a list cached past 30 days is no answer once the budget is spent"]
    assert stale["raises"]["type"] == "BudgetExhausted" and stale["after"]["requests"] == []
    assert out["a list cached within 30 days asks nothing"]["out"]["requests"] == [f"GET {TAB}501", f"GET {TAB}502"]


def test_an_error_on_the_artists_page_is_raised_never_a_miss(made):
    out = {r["case"]: r for r in _records(made[ARTIST_ROUTE])}
    raised = {case: r["raises"]["type"] for case, r in out.items() if "raises" in r}
    assert raised == {
        "a list cached past 30 days is no answer once the budget is spent": "BudgetExhausted",
        "a chords list UG blocks: raised, nothing checked, the song as it was": "ProviderBlocked",
        "a chords list that fails (500): an error raised, never a miss": "ProviderError",
        "a chords list that won't parse: an error raised, never a miss": "PageParseError",
        "a slugged tab that fails as it would teach the artist's page: raised, nothing learned": "ProviderError",
    }
    for case in raised:
        after = out[case]["after"]
        assert "ug:artist_page_checked:1" not in after["kv"], case
        assert "songs" not in after["rows"], case  # the song as it was: neither matched nor not found anew
        assert not any(k.startswith("ug:artist_url:") for k in after["kv"]), case
    closed = out["a chords list UG moves where robots.txt closes ends unread: the unfiltered page names the lists "
                 "there are"]["out"]
    assert closed["requests"][:2] == [f"GET {list_url('chords')}", f"GET {list_url()}"]
    assert f"GET {list_url('tabs')}" in closed["requests"] and closed["result"][-1]["settled"]


def test_an_artist_whose_page_cant_be_found_is_asked_nothing(made):
    out = {r["case"]: r for r in _records(made[ARTIST_ROUTE])}
    unknown = [r for r in out.values() if not r["artist_known"]]
    assert {r["case"] for r in unknown} == {
        "an artist whose pasted tab page led nowhere and whom the index doesn't list: their page unknown, nothing "
        "asked, nothing checked",
        "an artist nothing names a page for and no tab teaches: nothing asked, nothing checked",
        "a picked song whose artist's page nothing names and no tab teaches: UG asked nothing, nothing marked "
        "checked, the song still owed"}
    for r in unknown:
        assert r["out"]["requests"] == [], r["case"]
        assert "ug:artist_page_checked:1" not in r["out"]["kv"], r["case"]  # nothing asked is no check
    by_case = {r["case"][:12]: r for r in unknown}
    assert by_case["an artist wh"]["paste_problem"] == [slugged(101), "UG answers 404 for it"]
    assert [p["artist_page"] for p in by_case["an artist no"]["out"]["result"]] == ["unknown"]
    picked = by_case["a picked son"]["out"]
    assert [p["artist_page"] for p in picked["result"]] == ["unknown", "unknown"]
    assert "songs" not in picked["rows"]  # neither ug_checked_at moved nor ug_dirty cleared: still owed


def test_an_artist_whose_page_ugs_directory_alone_names_is_read_there(made):
    named = [r for r in _records(made[ARTIST_ROUTE]) if DIRECTORY_ALONE in r["case"]]
    assert [r["out"]["result"][-1]["sheet"] for r in named] == [3756575, 3022190]
    for r in named:
        fixture = r["fixture"]
        assert [f["row"]["artist_id"] for f in fixture if f.get("table") == "ug_directory"] == [DADI_ID], r["case"]
        assert not [f for f in fixture if f.get("table") in ("ug_index", "phone_overrides")], r["case"]
        assert not [f for f in fixture if str(f.get("kv", "")).startswith("ug:artist_url:")], r["case"]
        assert r["artist_known"] is True, r["case"]
        assert r["out"]["requests"][:2] == [f"GET {DADI_LIST}", f"GET {TAB}{r['out']['result'][-1]['sheet']}"]
        assert r["noted"] == {DADI_URL: STAMP}, r["case"]


def test_a_picked_song_its_artists_page_lists_is_read_there_the_lists_of_the_kinds_its_rows_count(made):
    records = _records(made[ARTIST_ROUTE])

    def asked(prefix: str) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
        [r] = [r for r in records if r["case"].startswith(prefix)]
        assert r["artist_known"] is True, r["case"]
        return r["out"]["requests"], r["out"]["result"], r

    requests, result, r = asked("a matched song with no tab in the index, its artist's page named by its listed")
    assert requests == [f"GET {DADI_LIST}", f"GET {TAB}3756575"] and result[-1]["sheet"] == 3756575
    assert not [f for f in r["fixture"] if f.get("table") == "ug_directory"]
    requests, result, _ = asked("a song the index can't place, found on its artist's page named by their listed")
    assert result[-1]["sheet"] == 3022190
    requests, result, _ = asked("a picked song whose listed tabs count chords and a text tab")
    assert requests == [f"GET {DADI_LIST}", f"GET {TAB}3756575", f"GET {DADI_TABS_LIST}", f"GET {TAB}3756580"]
    assert (result[-1]["sheet"], result[-1]["tab"]) == (3756575, 3756580)
    requests, result, _ = asked("a picked song whose listed tabs count a text tab alone")
    assert requests == [f"GET {DADI_TABS_LIST}", f"GET {TAB}4410001"] and result[0]["requests"] == 0
    assert (result[-1]["sheet"], result[-1]["tab"]) == (None, 4410001)
    requests, result, _ = asked("a picked song whose listed tabs count ukulele chords alone")
    assert requests == [f"GET {DADI_UKULELE_LIST}", f"GET {TAB}4410002"] and result[0]["sheet"] == 4410002
    requests, result, _ = asked("a picked song the index holds chords of, its text tab a bare id")
    slugged = f"GET {TAB}{DADI_KEY}/somebody-else-now-chords-3756599"
    assert requests == [slugged, f"GET {DADI_TABS_LIST}", f"GET {TAB}3756580"]  # no chords list: the index gives them
    assert (result[0]["sheet"], result[0]["tab"], result[-1]["sheet"], result[-1]["tab"]) == (3756599, None, 3756599,
                                                                                              3756580)
    requests, result, _ = asked("a picked song the index holds a text tab of alone, its ukulele chords")
    assert requests == [f"GET {DADI_LIST}", f"GET {DADI_UKULELE_LIST}", f"GET {TAB}4410002",
                        f"GET {TAB}{DADI_KEY}/whole-again-tabs-4410099"]
    assert (result[-1]["sheet"], result[-1]["tab"]) == (4410002, 4410099)
    requests, result, r = asked("an artist's page read from a pasted link")
    assert requests == [f"GET {TAB}3022190"] and result[-1]["sheet"] == 3022190  # its lists from the cache
    assert not [f for f in r["fixture"] if f.get("table") == "ug_directory"]
    requests, result, r = asked("the owner's song of 2026-12-05")
    [song] = [f["row"] for f in r["fixture"] if f.get("table") == "songs"]
    assert (song["ug_checked_at"], song["ug_dirty"]) == (LATELY, 0)
    assert requests[:2] == [f"GET {DADI_LIST}", f"GET {TAB}5160763"] and result[-1]["sheet"] == 5160763
    assert r["out"]["rows"]["songs"][0]["ug_checked_at"] == STAMP


def test_artist_page_for_picks_among_namesakes_as_its_rules_say(made):
    [record] = [r for r in _records(made[STAGES]) if r["fn"] == "caracole.ug.directory.artist_page_for"]
    base = "https://www.ultimate-guitar.com/artist/"
    assert record["out"] == [f"{base}530789", None, None, f"{base}paul_simon_275", f"{base}634073", f"{base}634073",
                             f"{base}toto_90", f"{base}kino_3_13473", f"{base}simon_garfunkel_274", None,
                             f"{base}900000"]


def test_keep_and_keep_more_say_what_versions_cmd_says(made):
    records = {r["case"]: r for r in _records(made[VERSIONS_CMD])}
    turns = records["keep's answers in turn: refused (gone, not listed, blocked), kept, the sheet, kept already, the "
                    "same text, held, gone now, failed"]["out"]["result"]
    assert [t.get("error", "")[:20] for t in turns[:3]] == ["Ultimate Guitar no l", "Tab 999 isn't one of",
                                                            "Tab 110 is under [bl"]
    last = [t["lines"][-1] for t in turns[3:]]
    assert last[0].startswith("Kept tab 101 beside ") and last[0].endswith("/version-101.txt")
    assert last[-1].startswith("UG failed (ug: 500")
    more = records["keep-more until the lookup's budget is spent, then again with none left"]["out"]["result"]
    assert more[0]["lines"][-1].endswith("; 6 more not kept: ask again.")
    assert more[1]["lines"][-1].endswith("Nothing kept. Ask again later.")
    for r in records.values():
        for turn in (r.get("out") or r["after"])["result"]:
            for line in turn.get("lines", []):
                event = json.loads(line[len(PROGRESS):]) if line.startswith(PROGRESS) else {}
                assert "done" not in event and (event.get("stage"), event.get("state")) != ("song", "running"), line
                assert not line.startswith("Viewer: ")
            assert not turn.get("lines", ["said"])[-1].startswith(PROGRESS)  # the last line, the runner's to say


def _pages_made(turn: dict[str, Any]) -> list[str]:
    """The stages of a turn whose running events have the phone's runner make the song's pages."""
    events = [json.loads(line[len(PROGRESS):]) for line in turn.get("lines", []) if line.startswith(PROGRESS)]
    return [e["stage"] for e in events if e.get("stage") in ("pdf", "pages") and e["state"] == "running"]


def test_the_songs_pages_are_made_where_versions_cmd_makes_them(made):
    records = {r["case"]: r for r in _records(made[VERSIONS_CMD])}
    turns = records["keep's answers in turn: refused (gone, not listed, blocked), kept, the sheet, kept already, the "
                    "same text, held, gone now, failed"]["out"]["result"]
    # kept, the sheet, kept already, the same text, held, gone now, failed
    assert [_pages_made(t) for t in turns[3:]] == [["pdf", "pages"], [], [], ["pages"], ["pages"], ["pages"], []]
    more = records["keep-more until the lookup's budget is spent, then again with none left"]["out"]["result"]
    assert [_pages_made(t) for t in more] == [["pdf", "pages"], []]
    blocked = records["keep-more in rank order through one client: kept, the same text, held (noted), then a block"]
    assert [_pages_made(t) for t in blocked["out"]["result"]] == [["pdf", "pages"]]
    none = records["keep-more with nothing left to keep sends nothing"]["out"]["result"]
    assert [_pages_made(t) for t in none] == [[]]
