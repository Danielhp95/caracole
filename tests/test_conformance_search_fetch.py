"""What a search row offers, its Fetch asks for (docs/superpowers/specs/2026-12-05-nothing-asked-is-no-miss.md, Lane B,
Check 3): whole lookups that each start from a search's answer, for the phone to replay as it replays every whole
lookup (core.testing.replays.SearchFetchReplay, over LookupScenariosReplay's world).

**A record** (``vectors/search-fetch/lookups.jsonl``), a world of test_conformance_lookup_scenarios.py's (its database
with the phone's tables, its library, an offline Ultimate Guitar index and whatever rows the origin needs), then:

- ``origin``: where the row came from, and ``tables``, the tables of the search it is read from (``ORIGINS``);
- ``query`` and ``search``: ``/api/search``'s answer to the query over the world (search_routes.py ``_found_for``,
  LaCuerda's search and YouTube's off: no request goes for either), its members the page makes its lines of
  (``search_rows.MEMBERS``);
- ``line`` (the line's identity key, ``artist_key/title_key``) and ``posted``: the fields the library page posts for
  that line's Fetch (``helpers.search_rows``, rows.js's ``indexLine`` in Python, pinned to the page by
  tests/test_web_page_search_fetch.py), the form token aside;
- the lookup those fields ask for (``kw.request``, as search_routes.py ``lookup_request`` hands them to ``caracole
  get``), recorded as test_conformance_lookup_scenarios.py records ``caracole get`` (``World.record``: the same
  ``fixture``, ``kw``, ``now``, ``cache``, ``answers``, ``leaves_out`` and ``out``, in the phone's words);
- ``computer_only``, for a record the phone passes over, why (iReal Pro's forum: the phone has none).

**The property, every record** (``reached``): the lookup asked the row's site at the row's address or its artist's
page, and kept what the row counted (a sheet for "chords n" or "ukulele n", a tab for "tabs n", LaCuerda's sheet, a
harmonica tab, a game's tab, a Guitar Pro file, iReal Pro's chart); else the record is one of ``SHORT``, a named
exception with the choice it waits on (the owner's: more requests, or a row that says less), its words held as they
are. The one today: a song the index lists with chords alone, its text tab a bare id its artist's page lists.

**The guard**: every table ``/api/search`` reads (search.py's ``FROM`` and ``JOIN``, and SQLite's authorizer over each
record's search) is one of ``ORIGINS``, each with a record, or of ``NOT_ROWS``, with why it gives no line a Fetch:
a new origin of rows comes with its lookup.

Regenerate with ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_search_fetch.py``.
"""

from __future__ import annotations

import dataclasses
import json
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from helpers import search_rows
from helpers.corpus import FIXTURES, VECTORS, check, fixture_ref, jsonl
from test_conformance_lookup_scenarios import (
    ADDED,
    EARLIER,
    GAME,
    GAME_FIRST,
    GAME_RESTING,
    GTP_JOEL,
    GTP_PIANO,
    HARP_JOEL,
    INDEX,
    JSON,
    LACUERDA,
    LAKE_URL,
    LANTERN,
    NOW,
    RIVER,
    TAB,
    UG_TYPES,
    Sites,
    Version,
    World,
    clock,
    hollow_knight_sites,
    lrclib_record,
    ok,
    piano_man_sites,
    river_sites,
    status,
    tab_markup,
    tab_page,
)
from test_conformance_ug_fetch import (
    DADI,
    DADI_ID,
    DADI_LIST,
    DADI_LISTS,
    DADI_TABS_LIST,
    DADI_UKULELE_LIST,
    DADI_URL,
    dadi_page,
)

MADE_BY = "tests/test_conformance_search_fetch.py"
LOOKUPS = VECTORS / "search-fetch" / "lookups.jsonl"

# The tables /api/search reads a song's line from, and the records that start from each (by ``origin``).
ORIGINS: dict[str, tuple[str, ...]] = {
    "ug_index": ("ug-index", "ug-mixed"),
    "ug_artist_tabs": ("ug-listed", "ug-directory", "ug-text-tab", "ug-ukulele", "ug-link", "ug-mixed"),
    "ug_directory": ("ug-directory",),
    "lacuerda_index": ("lacuerda-index", "lacuerda-search"),
    "harptabs_artist_tabs": ("harptabs-artist",),
    "gametabs_index": ("gametabs-index",),
    "gametabs_games": ("gametabs-game",),
    "gametabs_game_tabs": ("gametabs-game",),
    "gtptabs_index": ("gtptabs",),
    "ireal_charts": ("ireal-chart",),
    "ireal_threads": ("ireal-chart",),
    "ireal_index": ("ireal-thread",),
}
# The tables it reads that give no line a Fetch of their own, and why.
DERIVED = "kept by ug_index's triggers from its rows: the same songs and artists, the same pick (ug-index's record)"
NOT_ROWS: dict[str, str] = {
    "songs": "your own songs: a line of yours posts its id, Fetch again (tests/test_web_page_again.py)",
    "versions": "your own songs' versions, their cards' tiles",
    "files": "your own songs' files, their cards' tiles",
    "removed": "a song you removed: Add again posts wanted.txt's line, no site's row",
    "kv": "the gates' and the indexes' states (LaCuerda's search, the directory's pass, how far an index is read)",
    "events": "the hour's requests, for LaCuerda's search's gate",
    "musescore_index": "MuseScore's pages, titles alone: a page to open, never a Fetch (rows.js titleLine)",
    "harptabs_index": "harptabs.com's sitemap: a tab no read page names is a title alone, never a Fetch; its artists "
                      "a group whose page is offered to read (POST /harptabs/artist)",
    "harptabs_artists": "harptabs.com's artists: a group's name and the offer to read their page, no line",
    "ug_artists": DERIVED, "ug_artists_fts": DERIVED, "ug_artists_fts_idx": DERIVED, "ug_artist_words": DERIVED,
    "ug_key_words": DERIVED, "ug_keys": DERIVED, "ug_keys_fts": DERIVED, "ug_keys_fts_idx": DERIVED,
    "ug_index_fts": DERIVED, "ug_index_fts_idx": DERIVED,
    "_ug_like": "a temporary table of the search's own (ug/key_search.py), of ug_index's keys",
    "sqlite_temp_master": "SQLite's own",
    "sqlite_master": "SQLite's own",
}
# A row whose Fetch falls short of what it shows, by its record's case: (the choice it waits on, the ug stage's words
# as they are now, which name nothing missing). Each is the owner's to choose, and reported; a fix takes it off.
MIXED = ("a song the index lists with chords alone, a text tab of it at a bare id on its artist's page: the sheet, "
         "the tab never asked")
SHORT: dict[str, tuple[str, str]] = {
    MIXED: ("the row counts the listed text tab (tabs 1) but the lookup rates the index's tabs alone, as it does for "
            "any song the index holds: reading the artist's tabs list too (ug/fetch.py process_song, SongFetch.kt), "
            "one request more, or the row not counting a kind its Fetch won't read",
            "sheet 101 · kept beside it: tab 102"),
}
COMPUTER_ONLY = "the phone has no iReal Pro: its index never crosses (index_transfer.SITES), its search lists none"


# --- a record -------------------------------------------------------------------------------------------------


def search(w: World, query: str, tables: set[str] | None = None) -> dict[str, Any]:
    """``/api/search``'s answer to ``query`` over the world, the tables it read added to ``tables``."""
    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue
    from caracole.web.search_routes import _found_for

    def runner(args, emit):  # nothing runs: the queue is never started
        raise AssertionError(f"a search ran {args}")

    w.cfg.state_dir.mkdir(parents=True, exist_ok=True)
    app = WebApp(w.cfg, JobQueue(runner), allowed=frozenset({"localhost"}), csrf="tok", searches_lacuerda=False,
                 searches_youtube=False)
    read: set[str] = set()

    def authorize(action: int, a: str | None, *_: Any) -> int:
        if action == sqlite3.SQLITE_READ and a:
            read.add(a)
        return sqlite3.SQLITE_OK

    w.conn.set_authorizer(authorize)
    try:
        answer = _found_for(app, w.conn, query)
    finally:
        w.conn.set_authorizer(None)
    if tables is not None:
        tables |= read
    return json.loads(json.dumps({k: answer[k] for k in search_rows.MEMBERS if k in answer}))


def from_search(w: World, case: str, origin: str, query: str, line: str, sites: Sites, *,
                computer_only: str | None = None, tables: set[str] | None = None) -> dict[str, Any]:
    """The lookup the Fetch of ``line`` in ``query``'s answer asks for, recorded (the module's docstring)."""
    answer = search(w, query, tables)
    item = search_rows.lines(answer).get(line)
    assert item is not None, (case, line, sorted(search_rows.lines(answer)))
    form = search_rows.fetch_form(item)
    assert form is not None, case
    made = w.record(case, search_rows.request_of(form), sites)
    head = {"origin": origin, "tables": [t for t, o in ORIGINS.items() if origin in o], "query": query,
            "search": answer, "line": line, "posted": form}
    if computer_only:
        head["computer_only"] = computer_only
    return {**head, **made}


def lrclib(artist: str, title: str, **kw: Any) -> Sites:
    return Sites(lrclib_get=ok(lrclib_record(artist, title, 213.0), JSON), **kw)


# --- the worlds -----------------------------------------------------------------------------------------------


def ug_index(tmp: Path, tables: set[str]) -> dict[str, Any]:
    w = World(tmp, "ug-index")
    try:
        return from_search(w, "a song of the offline index, its tabs at their slugged pages: the sheet and the tab",
                           "ug-index", "calla lake river road", "calla-lake/river-road", river_sites(), tables=tables)
    finally:
        w.close()


def ug_mixed(tmp: Path, tables: set[str]) -> dict[str, Any]:
    """River Road, its chords in the index (101, 102) and its text tab only on its artist's page, a bare id (203):
    the search counts both (``IndexHit.page``), the lookup reads the index's."""
    from caracole.ug import artist_tabs
    from caracole.ug.artist import parse_artist_page
    from helpers.ug_pages import make_artist_page_html

    river = {**{t: v for t, v in RIVER.items() if v.kind == "chords"},
             203: Version(203, "tabs", 4.6, 40, 1, tab_markup("tab 203"), f"{TAB}203")}
    listed = [v.listed() for v in river.values()]

    def page(kind: str) -> str:
        return make_artist_page_html(5150, "Calla Lake", [t for t in listed if t["type"] == UG_TYPES[kind]],
                                     types=["Chords", "Tabs"])

    w = World(tmp, "ug-mixed", index=[r for r in INDEX if r[0] != 201])
    try:
        for kind in ("chords", "tabs"):
            read = parse_artist_page(page(kind).encode("utf-8"), url=f"{LAKE_URL}?filter={kind}")
            artist_tabs.store(w.conn, LAKE_URL, read.name, read.tabs, read_at=EARLIER)
        sites = river_sites()
        sites.ug = {v.url: ok(tab_page(river, t)) for t, v in river.items()}
        sites.ug |= {f"{LAKE_URL}?filter={kind}": ok(page(kind)) for kind in ("chords", "tabs")}
        return from_search(w, MIXED, "ug-mixed", "calla lake river road", "calla-lake/river-road", sites,
                           tables=tables)
    finally:
        w.close()


def ug_listed(tmp: Path, tables: set[str]) -> dict[str, Any]:
    from caracole.ug import artist_tabs
    from caracole.ug.artist import parse_artist_page
    from helpers.ug_pages import make_artist_page_html

    listed = [v.listed() for v in LANTERN.values()]

    def page(kind: str) -> str:
        return make_artist_page_html(5150, "Calla Lake", [t for t in listed if t["type"] == UG_TYPES[kind]],
                                     types=["Chords", "Tabs"])

    w = World(tmp, "ug-listed")
    try:
        for kind in ("chords", "tabs"):
            read = parse_artist_page(page(kind).encode("utf-8"), url=f"{LAKE_URL}?filter={kind}")
            artist_tabs.store(w.conn, LAKE_URL, read.name, read.tabs, read_at=EARLIER)
        sites = river_sites(lrclib_get=ok(lrclib_record("Calla Lake", "Paper Lantern", 198.0), JSON))
        sites.ug |= {f"{LAKE_URL}?filter={kind}": ok(page(kind)) for kind in ("chords", "tabs")}
        sites.ug |= {v.url: ok(tab_page(LANTERN, t)) for t, v in LANTERN.items()}
        return from_search(w, "a song only the tabs listed on its artist's page name, bare ids: that page's chords "
                              "list and tabs list, the sheet and the tab", "ug-listed", "calla lake paper lantern",
                           "calla-lake/paper-lantern", sites, tables=tables)
    finally:
        w.close()


def dadi_world(tmp: Path, name: str, *, named: bool, lists: tuple[str, ...]) -> World:
    """Daði Freyr's songs, every tab a bare id the index has no row of: UG's directory naming their page (``named``),
    and the tabs of each of ``lists`` (their page's lists) as caracole read them (``ug_artist_tabs``)."""
    from caracole.ug import artist_tabs, directory
    from caracole.ug.artist import parse_artist_page
    from caracole.ug.bands import ListedArtist, ListingPage

    w = World(tmp, name)
    with clock(ADDED):
        if named:
            listed = ListedArtist(DADI_ID, DADI, "", DADI_URL, 19, None)
            directory.store_page(w.conn, ListingPage("d", 1, 1, 1, (listed,)), seen_at=EARLIER, started=EARLIER,
                                 now=NOW)
        for url in lists:
            read = parse_artist_page(DADI_LISTS[url]().encode("utf-8"), url=url)
            artist_tabs.store(w.conn, DADI_URL, read.name, read.tabs, read_at=EARLIER)
    return w


def dadi_sites(title: str, *tab_ids: int, lists: tuple[str, ...] = ()) -> Sites:
    sites = lrclib(DADI, title)
    sites.ug |= {url: ok(DADI_LISTS[url]()) for url in lists}
    for tab_id in tab_ids:
        said, answer = dadi_page(tab_id)
        sites.ug[said.split(" ", 1)[1]] = answer
    return sites


def ug_directory(tmp: Path, tables: set[str]) -> dict[str, Any]:
    w = dadi_world(tmp, "ug-directory", named=True, lists=(DADI_LIST, DADI_TABS_LIST))
    try:
        return from_search(w, "a song of an artist UG lists by bare ids, UG's directory naming their page beside "
                              "the tabs it lists: its chords and its tab", "ug-directory",
                           "dadi freyr somebody else now", "dadi-freyr/somebody-else-now",
                           dadi_sites("Somebody Else Now", 3756575, 3756580, lists=(DADI_LIST, DADI_TABS_LIST)),
                           tables=tables)
    finally:
        w.close()


def ug_text_tab(tmp: Path, tables: set[str]) -> dict[str, Any]:
    w = dadi_world(tmp, "ug-text-tab", named=False, lists=(DADI_LIST, DADI_TABS_LIST))
    try:
        return from_search(w, "a song whose listed tabs count a text tab alone: the tabs list, the tab",
                           "ug-text-tab", "dadi freyr sabada", "dadi-freyr/sabada",
                           dadi_sites("Sabada", 4410001, lists=(DADI_LIST, DADI_TABS_LIST)), tables=tables)
    finally:
        w.close()


def ug_ukulele(tmp: Path, tables: set[str]) -> dict[str, Any]:
    lists = (DADI_LIST, DADI_TABS_LIST, DADI_UKULELE_LIST)
    w = dadi_world(tmp, "ug-ukulele", named=False, lists=lists)
    try:
        return from_search(w, "a song whose listed tabs count ukulele chords alone: the ukulele list, its sheet",
                           "ug-ukulele", "dadi freyr whole again", "dadi-freyr/whole-again",
                           dadi_sites("Whole Again", 4410002, lists=lists), tables=tables)
    finally:
        w.close()


def ug_link(tmp: Path, tables: set[str]) -> dict[str, Any]:
    """An artist's page read from its link pasted into the search box (``caracole ug --link``, before the case, its
    answers gone from the cache): their songs a search then lists."""
    from caracole.commands import ug
    from caracole.ug_urls import read_link
    from helpers.scenario import record_lookup

    lists = (DADI_LIST, DADI_TABS_LIST, DADI_UKULELE_LIST)
    w = dadi_world(tmp, "ug-link", named=False, lists=())
    try:
        pages = dadi_sites("Think About Things", lists=lists)
        record_lookup(w.cfg, fn="caracole.commands.ug._read", now=NOW, answers=pages,
                      call=lambda: ug._read(w.cfg, read_link(DADI_URL), progress=False))
        shutil.rmtree(w.cfg.cache_dir / "http", ignore_errors=True)
        return from_search(w, "a song of an artist whose page was read from its link pasted: the chords list, the "
                              "sheet", "ug-link", "dadi freyr think about things", "dadi-freyr/think-about-things",
                           dadi_sites("Think About Things", 3022190, lists=lists), tables=tables)
    finally:
        w.close()


DML = f"{LACUERDA}soda_stereo/de_musica_ligera"


def lacuerda_listed(tmp: Path, tables: set[str]) -> dict[str, Any]:
    from caracole import lacuerda_index

    w = World(tmp, "lacuerda-index")
    try:
        lacuerda_index.store_artist_page(w.conn, "soda_stereo", (FIXTURES / "lacuerda/artist.html").read_text("utf-8"))
        sites = lrclib("Soda Stereo", "De Música Ligera",
                       pages={f"{DML}-3.shtml": ok(fixture_ref("lacuerda/version.html")),
                              f"{LACUERDA}soda_stereo/": ok(fixture_ref("lacuerda/artist.html"))})
        return from_search(w, "a song of LaCuerda's index, from its artist's page caracole read: its sheet",
                           "lacuerda-index", "soda stereo de musica ligera", "soda-stereo/de-musica-ligera", sites,
                           tables=tables)
    finally:
        w.close()


def lacuerda_searched(tmp: Path, tables: set[str]) -> dict[str, Any]:
    from caracole import lacuerda, lacuerda_index

    w = World(tmp, "lacuerda-search")
    try:
        lacuerda_index.store_search(w.conn, lacuerda.parse_search((FIXTURES / "lacuerda/search.html").read_text(
            "utf-8")))
        sites = lrclib("Los Imaginarios", "Corazón de Tiza",
                       pages={f"{LACUERDA}imaginarios/corazon_de_tiza.shtml": ok(fixture_ref("lacuerda/version.html")),
                              f"{LACUERDA}imaginarios/": ok(fixture_ref("lacuerda/artist.html"))})
        return from_search(w, "a song LaCuerda's own search answered: its sheet", "lacuerda-search",
                           "los imaginarios corazon de tiza", "imaginarios/corazon-de-tiza", sites, tables=tables)
    finally:
        w.close()


def harptabs_artist(tmp: Path, tables: set[str]) -> dict[str, Any]:
    from caracole import harptabs, harptabs_index

    w = World(tmp, "harptabs-artist")
    try:
        w.indexed("harptabs", HARP_JOEL)
        page = harptabs.parse_artist_page((FIXTURES / "harptabs/artist_1178_billy-joel.html").read_text("utf-8"),
                                          url=HARP_JOEL)
        harptabs_index.store_artist_page(w.conn, "artist/1178/billy-joel", page, NOW)
        sites = lrclib("billy joel", "piano man",
                       pages={"https://www.harptabs.com/tab/25/piano-man": ok(
                           fixture_ref("harptabs/tab_25_piano-man.html"))})
        return from_search(w, "a harmonica tab an artist's page caracole read lists: that tab", "harptabs-artist",
                           "billy joel piano man", "billy-joel/piano-man", sites, tables=tables)
    finally:
        w.close()


def gtptabs(tmp: Path, tables: set[str]) -> dict[str, Any]:
    w = World(tmp, "gtptabs")
    try:
        w.indexed("gtptabs", GTP_JOEL, GTP_PIANO)
        sites = piano_man_sites()
        return from_search(w, "a song of gtptabs.com's index, its Fetch the names alone: its artist's page, the "
                              "Guitar Pro file", "gtptabs", "billy joel piano man", "billy-joel/piano-man",
                           Sites(lrclib_get=sites.lrclib_get, pages=sites.pages), tables=tables)
    finally:
        w.close()


def game_sites() -> Sites:
    """Hollow Knight's Resting Grounds: its two tabs, each answering (the second's page at the first's address too)."""
    sites = hollow_knight_sites()
    sites.pages[GAME_FIRST] = ok(fixture_ref("gametabs/tab_hollow-knight_resting-grounds-2.html"))
    return sites


def gametabs_indexed(tmp: Path, tables: set[str]) -> dict[str, Any]:
    w = World(tmp, "gametabs-index")
    try:
        w.indexed("gametabs", GAME, GAME_FIRST, GAME_RESTING)
        return from_search(w, "a track of gametabs.net's sitemaps, no game page read: its first tab",
                           "gametabs-index", "hollow knight resting grounds", "hollow-knight/resting-grounds",
                           game_sites(), tables=tables)
    finally:
        w.close()


def gametabs_game(tmp: Path, tables: set[str]) -> dict[str, Any]:
    from caracole import gametabs, gametabs_index

    w = World(tmp, "gametabs-game")
    try:
        w.indexed("gametabs", GAME, GAME_FIRST, GAME_RESTING)
        page = gametabs.parse_game_page((FIXTURES / "gametabs/game_hollow-knight.html").read_text("utf-8"), url=GAME)
        gametabs_index.store_game_page(w.conn, "tabs/hollow-knight", page, NOW)
        return from_search(w, "a track of a game page caracole read: its most viewed tab", "gametabs-game",
                           "hollow knight resting grounds", "hollow-knight/resting-grounds", game_sites(),
                           tables=tables)
    finally:
        w.close()


GROOVE = "https://forums.irealpro.com/threads/groove-merchant-thad-jones.9518/"


def ireal_world(tmp: Path, name: str) -> World:
    w = World(tmp, name, index=[*INDEX, (401, "thad-jones", "a-child-is-born", "chords",
                                          "thad-jones/a-child-is-born-chords-401")])
    w.indexed("ireal", GROOVE)
    return w


def ireal_sites() -> Sites:
    """The thread, and the one tab of Thad Jones's the index lists, gone (a song the index can't place is looked for
    on its artist's page, which their slugged tabs teach)."""
    sites = lrclib("Thad Jones", "Groove Merchant",
                   pages={GROOVE: ok(fixture_ref("ireal/thread_groove-merchant-thad-jones.9518.html"))})
    sites.ug[f"{TAB}thad-jones/a-child-is-born-chords-401"] = status(404, "<html><body>Not found</body></html>")
    return sites


def ireal_chart(tmp: Path, tables: set[str]) -> dict[str, Any]:
    from caracole import ireal, ireal_index

    w = ireal_world(tmp, "ireal-chart")
    try:
        page = ireal.parse_thread_page((FIXTURES / "ireal/thread_groove-merchant-thad-jones.9518.html").read_text(
            "utf-8"), url=GROOVE)
        ireal_index.store_thread_page(w.conn, page, NOW)
        return from_search(w, "a chart of an iReal Pro thread caracole read: kept as the sheet", "ireal-chart",
                           "groove merchant thad jones", "thad-jones/groove-merchant", ireal_sites(),
                           computer_only=COMPUTER_ONLY, tables=tables)
    finally:
        w.close()


def ireal_thread(tmp: Path, tables: set[str]) -> dict[str, Any]:
    w = ireal_world(tmp, "ireal-thread")
    try:
        return from_search(w, "an iReal Pro thread its sitemaps name, never read, by an artist caracole knows: the "
                              "thread read, its chart the sheet", "ireal-thread", "groove merchant",
                           "thad-jones/groove-merchant", ireal_sites(), computer_only=COMPUTER_ONLY, tables=tables)
    finally:
        w.close()

BUILDERS = (ug_index, ug_mixed, ug_directory, ug_listed, ug_text_tab, ug_ukulele, ug_link, lacuerda_listed,
            lacuerda_searched, harptabs_artist, gametabs_indexed, gametabs_game, gtptabs, ireal_chart, ireal_thread)


def every_record(tmp: Path) -> tuple[list[dict[str, Any]], set[str]]:
    tables: set[str] = set()
    return [build(tmp, tables) for build in BUILDERS], tables


# --- the property ---------------------------------------------------------------------------------------------


def _site(posted: dict[str, str], item: dict[str, Any]) -> str:
    """The site the line's Fetch is for: its pick's, else the row's whose names it carries."""
    for pick in ("ug", "lacuerda", "ireal", "harptabs", "gametabs"):
        if pick in posted:
            return pick
    return "gtptabs" if item.get("gtptabs") else "lacuerda"


def _addresses(site: str, posted: dict[str, str], row: dict[str, Any]) -> tuple[str, ...]:
    """The addresses the lookup may ask the row's site at: the row's own, or its artist's page."""
    if site == "ug":
        return (row.get("url") or "", *(t["url"] for t in row.get("tabs") or []),
                "https://www.ultimate-guitar.com/artist/")
    if site == "gtptabs":
        page = row["url"]
        return (page, page.rsplit("/", 1)[0] + ".html", "https://gtptabs.com/tabs/download/")
    if site == "lacuerda":
        url = posted.get("lacuerda") or row["url"]
        return (url, url.rsplit("/", 1)[0] + "/")
    return (posted[site].split("#", 1)[0],)


def _wants(site: str, row: dict[str, Any]) -> set[tuple[str, str]]:
    """What the row counts, as the (provider, slot) of the versions a lookup keeps a file of."""
    if site == "ug":
        counts = row.get("counts") or {}
        return ({("ug", "sheet")} if counts.get("chords") or counts.get("ukulele") else set()) | (
            {("ug", "guitar")} if counts.get("tabs") else set())
    return {{"lacuerda": ("lacuerda", "sheet"), "ireal": ("ireal", "sheet"), "harptabs": ("harptabs", "guitar"),
             "gametabs": ("gametabs", "guitar"), "gtptabs": ("gtptabs", "guitar")}[site]}


def kept(record: dict[str, Any]) -> set[tuple[str, str]]:
    """The (provider, slot) of each version the lookup kept a file of."""
    rows = record["out"]["rows"]
    filed = {f["version_id"] for f in rows.get("files", [])}
    return {(v["provider"], v["slot"]) for v in rows.get("versions", []) if v["id"] in filed}


def reached(record: dict[str, Any]) -> str | None:
    """None when the lookup asked the row's site where the row is and kept what it counted, else what fell short."""
    item = search_rows.lines(record["search"])[record["line"]]
    posted = record["posted"]
    site = _site(posted, item)
    row = item[site]
    where = _addresses(site, posted, row)
    asked = [r.split(" ", 1)[1] for r in record["out"]["requests"]]
    if not any(a.startswith(w) for a in asked for w in where if w):
        return f"{site} asked at none of {where}: {asked}"
    missing = _wants(site, row) - kept(record)
    if missing:
        return f"{site}'s {sorted(missing)} not kept"
    return None


# --- the vectors ----------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def made(tmp_path_factory) -> tuple[list[dict[str, Any]], set[str]]:
    return every_record(tmp_path_factory.mktemp("search-fetch"))


def test_the_vector_is_what_a_search_rows_fetch_does(made):
    check(LOOKUPS, jsonl(made[0], corpus="search-fetch/lookups", made_by=MADE_BY))


def test_the_vector_is_the_same_on_another_run(made, tmp_path):
    assert every_record(tmp_path)[0] == made[0]


def test_every_rows_fetch_reaches_what_the_row_shows(made):
    """The spec's property: the row's site asked at its address or its artist's page, and what the row counted kept;
    else a named exception (``SHORT``), which must still fall short (a fix takes it off the list)."""
    found = {r["case"]: reached(r) for r in made[0]}
    assert {case: why for case, why in found.items() if why and case not in SHORT} == {}
    assert [case for case in SHORT if not found.get(case)] == []


def test_a_row_short_of_its_fetch_is_one_the_owner_is_told_of(made):
    """Each exception as its lookup ends now: its ug stage's words, which name nothing missing (the choice's other
    half), held so that a change to them is seen."""
    for record in made[0]:
        if record["case"] in SHORT:
            assert record["out"]["result"]["result"]["details"]["ug"] == SHORT[record["case"]][1], record["case"]


def _tables_named_in_search_py() -> set[str]:
    from caracole import search

    text = Path(search.__file__).read_text("utf-8")
    return set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)", text))


def test_every_table_the_search_reads_has_its_lookup(made):
    """The guard: a table /api/search reads is an origin with its records, or gives no line a Fetch, and says why."""
    read = (made[1] | _tables_named_in_search_py()) - {"t", "i", "c"}  # aliases the pattern meets
    unknown = sorted(read - set(ORIGINS) - set(NOT_ROWS))
    assert unknown == [], f"tables /api/search reads with no record of a line's Fetch from them: {unknown}"
    origins = {r["origin"] for r in made[0]}
    assert sorted({o for names in ORIGINS.values() for o in names} - origins) == []
    assert sorted(origins - {o for names in ORIGINS.values() for o in names}) == []
    assert sorted(set(ORIGINS) - read) == [], "an origin the search no longer reads"


def test_the_posted_fields_are_the_lookup_the_route_queues(made, tmp_path):
    """``search_rows.request_of`` hands ``caracole get`` what search_routes.py's ``lookup_request`` does."""
    from caracole.config import load_config
    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue, lookup_steps
    from caracole.web.search_routes import lookup_request

    for n, record in enumerate(made[0]):  # each in a library of its own, which has none of the song yet
        where = tmp_path / str(n)
        cfg = load_config(None, env={"HOME": str(where / "home"), "STATE_DIRECTORY": str(where / "state"),
                                     "CACHE_DIRECTORY": str(where / "cache")})
        cfg.state_dir.mkdir(parents=True)
        cfg.library_dir.mkdir(parents=True)
        cfg = dataclasses.replace(cfg, wanted_file=where / "wanted.txt")
        app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=frozenset({"localhost"}), csrf="tok")
        request = search_rows.request_of(record["posted"])
        queued, _, _ = lookup_request(app, dict(record["posted"]))
        assert queued["steps"] == lookup_steps(request.artist, request.title, ug=request.ug, tab=request.tab,
                                               lacuerda=request.lacuerda, harptabs=request.harptabs,
                                               gametabs=request.gametabs, ireal=request.ireal), record["case"]
        assert record["kw"]["request"] == dataclasses.asdict(request), record["case"]


def test_the_phone_passes_over_the_computers_alone(made):
    alone = {r["case"]: r.get("computer_only") for r in made[0] if r.get("computer_only")}
    assert {r["origin"] for r in made[0] if r["case"] in alone} == {"ireal-chart", "ireal-thread"}
    assert set(alone.values()) == {COMPUTER_ONLY}


def test_each_record_starts_from_a_row_its_tables_hold(made):
    for record in made[0]:
        held = {f["table"] for f in record["fixture"] if "table" in f}
        assert set(record["tables"]) <= held | {"ug_index"}, (record["case"], record["tables"])
        assert urlsplit(record["out"]["requests"][0].split(" ", 1)[1]).scheme == "https", record["case"]
