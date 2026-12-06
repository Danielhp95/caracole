"""The library page's Sites tab, for the phone: what android/server's ``SitesTab`` makes of the phone's own records.

Two files:

- ``data/caracole/page/sites.json``: what sites.py says of each site that is no record's (``sites_static``): its key,
  its name (icons.SOURCES') and its name in a sentence (logs.provider_name), its role, its home's domain, robots.txt
  in words (Megalobiz's and gametabs.net's with their ``{pace}`` left in), the closed paths it names and how many more
  caracole's table closes (``more_paths``), its terms (gametabs.net's with its ``{since}``), how it is asked when it
  keeps no index, and the pace its robots.txt or its API asks; then the day the owner chose gametabs.net, the kept
  counts' key and version, the records each count is stamped by, the units' names for one, the files each site's
  things are and the units of the sheets' sites, and the strikes in a row that make a site one that keeps blocking.
  The phone reads it, never a retyped copy.
- ``vectors/web/sites_tab.jsonl``, after its header:
  - ``{"world": NAME, "fixture": [...]}``: a database (``helpers.corpus.dump_fixture``'s records) as one of
    ``WORLDS`` leaves it;
  - ``{"fn": "caracole.sites.sites_data", "world": NAME, "now": STAMP, "tz": "UTC", "config": {"off": [...]},
    "youtube_problem": TEXT | null, "cards": [...], "out": DATA}``: ``sites_data`` over that world at ``now`` in the
    zone ``tz``, with config.py's defaults less the providers ``off`` (``enabled`` false), YouTube's
    ``route_problem`` given as ``youtube_problem`` (the phone's is its own: Phone.youtubeProblem), and ``cards`` the
    page's songs as library_page.song_cards gives them (what ``_kept`` reads of each: ``source``, ``files`` with their
    names and sources, ``museScore``, ``versions``).

The worlds: an empty database; the catalogues alone, each site's index read in part and kept counts both current and
stale; the catalogues read whole; a library whose cards keep files of every site, with requests sent; a block and a
cooldown, errors, and three strikes of a switchable site and of one that isn't; sites turned off. No world holds the
nightly run's record (kv ``run:last``): the phone has no run, and the tab's ``run`` and each line's ``night`` are the
computer's alone (tests/conformance/unported.toml).

Regenerate with ``CARACOLE_CORPUS=write`` after a change to sites.py, and the phone's SitesReplay reads it again.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest import mock

from helpers.corpus import DATA, VECTORS, check, dump_fixture, json_document, jsonl
from helpers.zones import local_zone

from caracole import health, logs, sites
from caracole.db import connect, kv_set, kv_set_json
from caracole.icons import SOURCES
from caracole.lacuerda import LETTERS as LACUERDA_LETTERS
from caracole.lacuerda import listing_path
from caracole.ug.bands import LETTERS as UG_LETTERS

MADE_BY = "tests/test_conformance_sites_tab.py"
STATIC = DATA / "page" / "sites.json"
VECTOR = VECTORS / "web" / "sites_tab.jsonl"
FN = "caracole.sites.sites_data"
NOW = datetime(2026, 12, 6, 9, 30, tzinfo=UTC)
NO_CHORDS = "auto-chords isn't installed here"


def sites_static() -> dict[str, Any]:
    """What the phone reads of sites.py that is no record's."""
    return {
        "sites": [{
            "key": s.key, "name": SOURCES[s.key].name, "provider_name": logs.provider_name(s.key), "role": s.role,
            "domain": s.domain, "robots": s.robots, "paths": [list(p) for p in s.paths], "more": sites.more_paths(s),
            "terms": s.terms, "asked": s.asked,
            "pace_asked": sites.CRAWL_DELAY_ASKED.get(s.key, sites.API_PACE_ASKED.get(s.key)),
        } for s in sites.SITES],
        "gametabs_chosen": sites.GAMETABS_CHOSEN.isoformat(),
        "counts": {"key": sites.COUNTS, "version": sites.COUNTS_VERSION,
                   "records": {k: list(v) for k, v in sites._RECORDS.items()}},
        "one": sites._ONE,
        "files": {k: [pattern.pattern, unit] for k, (pattern, unit) in sites._FILES.items()},
        "sheets": sites._SHEETS,
        "lyrics": list(sites._LYRICS),
        "streak": health.STREAK,
    }


# --- the worlds -----------------------------------------------------------------------------------------------------


def _ug(conn, *rows):
    conn.executemany("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                     "VALUES (?, ?, ?, 'Chords', ?, '2026-10-01T00:00:00Z', '')", rows)


def _directory(conn, *rows):
    conn.executemany("INSERT INTO ug_directory (artist_id, name, slug, letter, artist_key, forms, seen_at, read_at) "
                     "VALUES (?, ?, ?, ?, ?, '[]', '2026-11-20T10:00:00Z', ?)", rows)


def _lacuerda(conn, *rows):
    conn.executemany("INSERT INTO lacuerda_index (path, artist_slug, artist, artist_key, title, title_key, songs, page) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, 'tabs/e/index0.html')", rows)


def _gtptabs(conn):
    conn.executemany("INSERT INTO gtptabs_index (path, artist_path, artist_key, title_key, base_key, sitemap) "
                     "VALUES (?, 'e/eagles', 'eagles', ?, ?, 'sitemap1.xml')",
                     [("tabs/1", "hotel california", "hotel california"),
                      ("tabs/2", "hotel california", "hotel california"), ("tabs/3", "desperado", "desperado")])
    kv_set_json(conn, "gtptabs:sitemaps", {"sitemap1.xml": {"rows": 3, "checked_at": "2026-11-30T03:00:00Z"}})


def _musescore(conn):
    conn.executemany("INSERT INTO musescore_index (page_id, path, title_key, sitemap) VALUES (?, ?, ?, 's1.xml')",
                     [(1, "song/a-1", "hotel california"), (2, "song/a-2", "hotel california"),
                      (3, "song/b-3", "desperado")])
    kv_set_json(conn, "musescore:sitemaps", {"s1.xml": {"rows": 3, "checked_at": "2026-11-29T03:00:00Z"}})


def _harptabs(conn):
    conn.executemany("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap.xml')",
                     [("tab/1/piano-man", "tab", 1, "piano man"), ("tab/2/piano-man", "tab", 2, "piano man"),
                      ("tab/3/heart-of-gold", "tab", 3, "heart of gold"),
                      ("artist/1/billy-joel", "artist", 1, "billy joel"),
                      ("artist/2/neil-young", "artist", 2, "neil young")])
    conn.execute("INSERT INTO harptabs_artists (path, page_id, key, name, tabs, read_at) "
                 "VALUES ('artist/1/billy-joel', 1, 'billy joel', 'Billy Joel', 2, '2026-10-28T03:00:00Z')")
    kv_set_json(conn, "harptabs:sitemaps", {"sitemap.xml": {"rows": 5, "checked_at": "2026-11-28T03:00:00Z"}})


def _gametabs(conn):
    conn.executemany("INSERT INTO gametabs_index (path, kind, game, slug, page, key, slug_key, sitemap) "
                     "VALUES (?, ?, ?, ?, 1, ?, ?, 'tabs.xml')",
                     [("tabs/hollow-knight/main-theme", "tab", "hollow-knight", "main-theme", "main theme",
                       "main theme"),
                      ("tabs/hollow-knight/main-theme-108", "tab", "hollow-knight", "main-theme-108", "main theme",
                       "main theme 108"),
                      ("tabs/celeste/resurrections", "tab", "celeste", "resurrections", "resurrections",
                       "resurrections"),
                      ("games/hollow-knight", "game", "hollow-knight", "", "", ""),
                      ("games/celeste", "game", "celeste", "", "", "")])
    conn.execute("INSERT INTO gametabs_games (path, game, name, tabs, read_at) "
                 "VALUES ('games/celeste', 'celeste', 'Celeste', 1, '2026-10-28T03:00:00Z')")
    kv_set_json(conn, "gametabs:sitemaps", {"tabs.xml": {"rows": 5, "checked_at": "2026-11-27T03:00:00Z"}})


def _ireal(conn):
    conn.executemany("INSERT INTO ireal_index (path, thread, slug, key, sitemap) VALUES (?, ?, ?, ?, 's1.xml')",
                     [("threads/jazz-1460-standards.12753/", 12753, "jazz-1460-standards", "jazz 1460 standards"),
                      ("threads/autumn-leaves.200/", 200, "autumn-leaves", "autumn leaves"),
                      ("threads/blue-bossa.201/", 201, "blue-bossa", "blue bossa")])
    conn.executemany("INSERT INTO ireal_threads (path, thread, title, forum, charts, read_at) VALUES (?, ?, ?, ?, ?, ?)",
                     [("threads/jazz-1460-standards.12753/", 12753, "Jazz 1460 Standards", "forums/jazz.6/", 3,
                       "2026-11-26T03:00:00Z"),
                      ("threads/autumn-leaves.200/", 200, "Autumn Leaves", "forums/jazz.6/", 1,
                       "2026-11-26T03:05:00Z")])
    conn.executemany("INSERT INTO ireal_charts (page, post, place, title, title_key) VALUES (?, ?, ?, ?, ?)",
                     [("threads/jazz-1460-standards.12753/", 1, 0, "Autumn Leaves", "autumn leaves"),
                      ("threads/jazz-1460-standards.12753/", 1, 1, "Blue Bossa", "blue bossa"),
                      ("threads/jazz-1460-standards.12753/", 1, 2, "Solar", "solar"),
                      ("threads/autumn-leaves.200/", 1, 0, "Autumn Leaves", "autumn leaves")])
    kv_set_json(conn, "ireal:forums", {"forums/jazz.6/": {"read_at": "2026-11-26T02:00:00Z",
                                                         "sticky": ["threads/real-book.300/"]}})
    kv_set_json(conn, "ireal:sitemaps", {"s1.xml": {"rows": 3, "checked_at": "2026-11-26T01:00:00Z"}})


def _catalogues(conn) -> None:
    """Every site's index read in part: UG's sitemaps two of three, its directory's listings five letters of 27;
    LaCuerda's listings one letter; the site_index sites with no ``complete_at``; kept counts current for MuseScore
    (so its figures are the kept ones, not the table's), stale for gtptabs.com, and of another shape for gametabs.net."""
    _ug(conn, (1, "eagles", "hotel california", "tabs1.xml"), (2, "eagles", "hotel california", "tabs1.xml"),
        (3, "eagles", "desperado", "tabs2.xml"), (4, "soda stereo", "de musica ligera", "tabs2.xml"))
    kv_set_json(conn, "ug:index:listed", ["tabs1.xml", "tabs2.xml", "tabs3.xml"])
    kv_set_json(conn, "ug:sitemaps", {"tabs1.xml": {"indexed_at": "2026-11-30T03:00:00Z"},
                                      "tabs2.xml": {"indexed_at": "2026-12-01T03:00:00Z"}})
    _directory(conn, (10, "Eagles", "eagles", "e", "eagles", ""), (11, "Кино", "", "0-9", "кино", ""),
               (12, "宋冬野", "", "0-9", "宋冬野", "2026-11-21T10:00:00Z"))
    kv_set_json(conn, "ug:directory:letters", {
        letter: {"pages": 3, "artists": 120, "started": "2026-11-20T09:00:00Z", "next": 4,
                 "done": "2026-11-20T09:30:00Z"} for letter in UG_LETTERS[:5]})
    _lacuerda(conn, ("estopa/", "estopa", "Estopa", "estopa", "", "", 30),
              ("extremoduro/", "extremoduro", "Extremoduro", "extremoduro", "", "", 1200),
              ("estopa/tu_calorro", "estopa", "Estopa", "estopa", "Tu Calorro", "tu calorro", 0),
              ("estopa/como_camaron", "estopa", "Estopa", "estopa", "Como Camarón", "como camaron", 0),
              ("extremoduro/so_payaso", "extremoduro", "Extremoduro", "extremoduro", "So Payaso", "so payaso", 0))
    kv_set_json(conn, "lacuerda:index:pages", {listing_path("e"): {"pages": [], "checked_at": "2026-11-30T04:00:00Z"}})
    _gtptabs(conn)
    _musescore(conn)
    _harptabs(conn)
    _gametabs(conn)
    _ireal(conn)
    # The counts kept: MuseScore's for its records as they are now, gtptabs.com's for records since changed (counted
    # again), gametabs.net's of a shape it isn't (counted again).
    kv_set_json(conn, sites.COUNTS, {
        "musescore": {"stamp": sites._stamp(conn, "musescore"), "counts": [7, 9]},
        "gtptabs": {"stamp": "0" * 64, "counts": [70, 90]},
        "gametabs": {"stamp": sites._stamp(conn, "gametabs"), "counts": [1, 2]},
    })


def _whole(conn) -> None:
    """The catalogues read whole: UG's index built and its directory's every listing read, two of three bare artists'
    pages read; LaCuerda's listings and every site_index site complete."""
    _catalogues(conn)
    kv_set_json(conn, "ug:sitemaps", {"tabs1.xml": {}, "tabs2.xml": {}, "tabs3.xml": {}})
    kv_set(conn, "ug:index:built_at", "2026-12-01T03:00:00Z")
    kv_set_json(conn, "ug:directory:letters", {
        letter: {"pages": 1, "artists": 2, "started": "2026-11-20T09:00:00Z", "next": 2, "done": "2026-11-20T09:30:00Z"}
        for letter in UG_LETTERS})
    _directory(conn, (13, "Leonard Cohen", "", "l", "leonard cohen", "2026-11-22T10:00:00Z"))
    kv_set_json(conn, "lacuerda:index:pages", {listing_path(letter): {"pages": []} for letter in LACUERDA_LETTERS})
    kv_set(conn, "lacuerda:index:complete_at", "2026-12-01T04:00:00Z")
    for site in ("gtptabs", "musescore", "harptabs", "gametabs", "ireal"):
        kv_set(conn, f"{site}:index:complete_at", "2026-12-01T05:00:00Z")
    conn.execute("INSERT INTO harptabs_artists (path, page_id, key, name, tabs, read_at) "
                 "VALUES ('artist/2/neil-young', 2, 'neil young', 'Neil Young', 1, '2026-10-29T03:00:00Z')")
    conn.execute("INSERT INTO gametabs_games (path, game, name, tabs, read_at) "
                 "VALUES ('games/hollow-knight', 'hollow-knight', 'Hollow Knight', 2, '2026-10-29T03:00:00Z')")


def _events(conn, *rows) -> None:
    conn.executemany("INSERT INTO events (run, at, provider, url, status, decision, message) "
                     "VALUES (?, ?, ?, '', 200, ?, NULL)", rows)


def _library(conn) -> None:
    """Requests sent, each site's last at another time: today's, yesterday's, last year's; and UG's sitemaps all read,
    its directory's listings not yet (its progress the listings')."""
    kv_set_json(conn, "ug:sitemaps", {"tabs1.xml": {}, "tabs2.xml": {}, "tabs3.xml": {}})
    _events(conn, ("lookup:2026-12-06T09:00:00Z", "2026-12-06T09:00:01Z", "ug", "ok"),
            ("lookup:2026-12-06T09:00:00Z", "2026-12-06T09:00:04Z", "ug", "redirect"),
            ("lookup:2026-12-05T20:00:00Z", "2026-12-05T20:00:02Z", "lrclib", "ok"),
            ("youtube-auto:2026-12-05T21:00:00Z:7", "2026-12-05T21:00:03Z", "megalobiz", "not_found"),
            ("lookup:2025-06-01T10:00:00Z", "2025-06-01T10:00:03Z", "gametabs", "blocked"),
            ("lookup:2026-12-06T08:00:00Z", "2026-12-06T08:00:00Z", "youtube", "ok"))


def _blocks(conn) -> None:
    """MuseScore cooling down after a block; Ultimate Guitar with errors since its last good answer; gtptabs.com
    blocked three times in a row and cooling down; LaCuerda blocked three times in a row, its wait over, not asked
    since; harptabs.com blocked once, its wait over, then answered."""
    health.record_block(conn, "musescore", NOW - timedelta(hours=1), "challenge page")
    health.record_ok(conn, "ug", NOW - timedelta(days=1))
    health.record_error(conn, "ug", NOW - timedelta(hours=2), "HTTP 502")
    for days in (40, 20, 0):
        health.record_block(conn, "gtptabs", NOW - timedelta(days=days, hours=1), "HTTP 403")
    for days in (60, 40, 20):
        health.record_block(conn, "lacuerda", NOW - timedelta(days=days), "HTTP 429")
    health.record_block(conn, "harptabs", NOW - timedelta(days=5), "HTTP 429")
    health.record_ok(conn, "harptabs", NOW - timedelta(days=1))
    _catalogues(conn)


@dataclasses.dataclass(frozen=True)
class World:
    name: str
    build: Callable[[Any], None]
    off: tuple[str, ...] = ()
    youtube_problem: str | None = NO_CHORDS
    cards: tuple[dict[str, Any], ...] = ()
    nows: tuple[datetime, ...] = (NOW,)


def card(source=None, files=(), muse=(), versions=None) -> dict[str, Any]:
    """A song's card as library_page.song_cards gives it, with what sites_data reads of it."""
    return {"source": source, "files": [{"name": n, "source": s} for n, s in files],
            "museScore": [{"href": f"https://musescore.com/{h}"} for h in muse], "versions": versions}


CARDS = (
    card("ug", [("sheet.html", "ug"), ("lyrics.lrc", "lrclib"), ("guitar-1.gp5", "gtptabs"),
                ("harmonica-1.txt", "harptabs")],
         muse=["song/a-1", "song/a-2"], versions={"list": [{"id": 1}, {"id": 2}, {"id": 3}]}),
    card("ug", [("sheet.html", "ug"), ("lyrics.txt", "megalobiz"), ("guitar-1.gp5", "gtptabs"),
                ("guitar-2.gpx", "gtptabs")], versions={"list": [{"id": 4}]}),
    card("lacuerda", [("sheet.html", "lacuerda"), ("lyrics.txt", "azlyrics"), ("gametab-1.txt", "gametabs"),
                      ("gametab-2.txt", "gametabs"), ("guitar-1.gp", "inbox")], muse=["song/b-3"]),
    card("ireal", [("sheet.html", "ireal"), ("lyrics.lrc", "megalobiz"), ("lyrics.txt", "megalobiz")]),
    card("youtube", [("sheet.html", "youtube"), ("harmonica-1.txt", "inbox"), ("harmonica-2.pdf", "harptabs")]),
    card(None, [("lyrics.lrc", "lrclib")]),
    card(None, []),
)

WORLDS = (
    World("empty", lambda conn: None),
    World("catalogues", _catalogues),
    World("whole", _whole, youtube_problem=None),
    World("library", lambda conn: (_catalogues(conn), _library(conn)), cards=CARDS,
          nows=(NOW, datetime(2027, 1, 2, 12, 0, tzinfo=UTC))),
    World("blocks", _blocks, cards=CARDS[:1], nows=(NOW, NOW + timedelta(days=3))),
    World("off", lambda conn: (_catalogues(conn), _library(conn)), off=("megalobiz", "gametabs", "youtube", "ireal"),
          cards=CARDS[:3]),
)


def _config(cfg, off: tuple[str, ...]):
    return dataclasses.replace(cfg, providers={
        name: dataclasses.replace(p, enabled=False) if name in off else p for name, p in cfg.providers.items()})


def _stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def records(tmp_path: Path, cfg) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for world in WORLDS:
        conn = connect(tmp_path / world.name / "caracole.sqlite")
        try:
            world.build(conn)
            found.append({"world": world.name, "fixture": dump_fixture(conn)})
            config = _config(cfg, world.off)
            cards = [json.loads(json.dumps(c)) for c in world.cards]
            for now in world.nows:
                with local_zone("UTC"), mock.patch("caracole.youtube_fetch.route_problem",
                                                   lambda _cfg, p=world.youtube_problem: p):
                    out = sites.sites_data(conn, config, cards, now)
                found.append({"fn": FN, "world": world.name, "now": _stamp(now), "tz": "UTC",
                              "config": {"off": list(world.off)}, "youtube_problem": world.youtube_problem,
                              "cards": cards, "out": out})
        finally:
            conn.close()
    return found


def test_sites_json_is_what_sites_py_says_of_each_site():
    check(STATIC, json_document(sites_static(), corpus="data/page/sites", made_by=MADE_BY))


def test_sites_tab_jsonl_is_sites_data_over_each_world(tmp_path, cfg):
    check(VECTOR, jsonl(records(tmp_path, cfg), corpus="web/sites_tab", made_by=MADE_BY))


def test_the_worlds_show_what_each_status_and_figure_says(tmp_path, cfg):
    said = {(r["world"], r["now"]): r["out"] for r in records(tmp_path, cfg) if r.get("fn") == FN}

    def line(world, key, now=NOW):
        return next(s for s in said[(world, _stamp(now))]["list"] if s["key"] == key)

    assert said[("empty", _stamp(NOW))]["totals"] == {"sites": len(sites.SITES), "indexed": 0, "kept": 0}
    assert all(s["night"] is None for r in said.values() for s in r["list"])
    assert all(r["run"] is None for r in said.values())
    assert line("catalogues", "ug")["progress"] == {"done": 2, "of": 3, "what": "sitemaps read"}
    assert line("catalogues", "musescore")["indexed"]["songs"] == 7  # the kept count, its records unchanged
    assert line("catalogues", "gtptabs")["indexed"]["songs"] == 2  # counted again
    assert line("catalogues", "gametabs")["indexed"]["songs"] == 2  # counted again
    assert line("catalogues", "ug")["status"]["state"] == "indexing"
    assert line("whole", "ug")["progress"] == {"done": 2, "of": 3, "what": "bare artists' pages read"}
    assert {line("whole", k)["status"]["state"] for k in ("lacuerda", "gtptabs", "musescore", "youtube")} == {"ok"}
    assert line("catalogues", "youtube")["status"] == {"state": "off", "label": "Off", "detail": NO_CHORDS}
    assert line("blocks", "musescore")["status"]["state"] == "cooling"
    assert line("blocks", "ug")["status"] == {"state": "errors", "label": "Errors", "detail": "HTTP 502"}
    assert "has blocked caracole 3 times in a row" in line("blocks", "gtptabs")["status"]["detail"]
    assert "enabled = false" in line("blocks", "gtptabs")["status"]["detail"]
    lacuerda = line("blocks", "lacuerda")["status"]
    assert lacuerda["state"] == "errors" and "3 times in a row" in lacuerda["detail"] and "enabled" not in lacuerda["detail"]
    assert line("blocks", "musescore", NOW + timedelta(days=3))["status"]["state"] == "errors"
    assert line("off", "megalobiz")["status"] == {"state": "off", "label": "Off",
                                                  "detail": "[providers.megalobiz] enabled = false"}
    assert line("library", "ug")["progress"] == {"done": 5, "of": 27, "what": "listings read whole"}
    assert line("library", "ug")["last"] == "6 Dec, 09:00"
    assert line("library", "gametabs")["last"] == "1 Jun 2025, 10:00"
    kept = {s["key"]: s["kept"] for s in said[("library", _stamp(NOW))]["list"]}
    assert kept["gtptabs"]["count"] == 3 and kept["harptabs"]["count"] == 1 and kept["gametabs"]["count"] == 2
    assert kept["megalobiz"] == {"count": 2, "unit": "lyrics", "songs": 2, "detail": "1 of them timed"}
    assert kept["ug"]["detail"] == "+ 2 other versions kept beside them"
