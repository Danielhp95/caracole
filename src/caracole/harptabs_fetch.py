"""harptabs.com in the nightly run: a harmonica tab for each song you want that has none.

What the site looks like is in harptabs.py. A pass:

1. **The index.** harptabs.com's one sitemap is read into ``harptabs_index`` (db.py) by
   site_index.py: when it never was, again after 30 days, and at once after a change to
   caracole's keys. It has no ETag, so each read is the whole sitemap: one request.
2. **Which songs.** Not ignored; with no harmonica tab in the files table (kept here, whether
   or not you deleted it since); not looked up in the last 30 days; and with a candidate: a tab
   whose title is the song's (the sitemap's slugs carry the title alone), by an artist the
   sitemap lists under one of the song's artists' names (never a request). Newest first.
3. **The candidates**, at most ``CANDIDATES``: first the tabs of the title the page of the song's
   artist lists, once caracole has read it (harptabs_index.py), the most viewed first; then the
   sitemap's, lowest id first. Each is read at its page (cached
   for good, as every page is), for its artist, which is kept only when it is one of the
   song's (``normalize.name_forms``, as Ultimate Guitar's artists are compared): a page of no
   known artist ("by Unknown", ``harptabs.parse_tab_page``) is passed over as another
   artist's is. Of those that are, the most viewed is kept (then the best rated, then the
   first posted).
4. **The tab** is kept as the song's lowest free ``harmonica-N.txt`` (``inbox.harmonica_number``),
   the page's ``<pre>`` as it is, under a version of provider ``harptabs`` and kind
   ``harmonica`` (its page the URL; its key, harp, difficulty, views and rating in ``raw``), and
   info.json is rewritten. The library page lists it under the song's files, and its viewer's
   data names it (``harmonicaTabs``).

A tab you picked (``[harptabs]`` in overrides.toml: caracole serve's Get it on a harptabs.com
row, ``caracole get --harptabs``) is read in place of the candidates, for a song that hasn't kept
that tab yet, and kept whoever its page names as the artist, or none: beside the song's other harmonica
tabs, if it has any, never in place of one.

Only songs in wanted.txt are looked up (and a lookup's song): never a page for a song nobody
asked for, never a mirror of the site. Errors are never misses: only candidates that all
answered, none by the song's artist (or each gone, 404), make the song a miss, asked about again
after 30 days (kv ``harptabs:checked:<song id>``); a tab you picked that is gone too, unless you
pick another (kv ``harptabs:checked:<song id>:pick``, the tab asked for). A block propagates, and a spent budget ends
the pass. Any other provider error, a page that won't parse even fetched again included, leaves
the song for the next run. No file is ever replaced or deleted: a song that has a harmonica tab
gets no other.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from caracole import site_index, stamps
from caracole.db import kv_get, kv_set, savepoint
from caracole.harptabs import (
    ARTIST,
    PROVIDER,
    SITEMAP_URL,
    TAB,
    HarpTab,
    HarpTabsParseError,
    IndexRow,
    page_url,
    parse_page_url,
    parse_tab_page,
    song_key,
    title_keys,
)
from caracole.http import (
    BudgetExhausted,
    Client,
    ProviderBlocked,
    ProviderError,
    ProviderUnavailable,
    Response,
    RobotsClosed,
    read_once_more,
    robots_disallows,
)
from caracole.inbox import HARMONICA_KIND, harmonica_number
from caracole.library import keep_file, write_info
from caracole.normalize import compact, name_forms
from caracole.overrides import HarpTabsPick, Overrides
from caracole.provider_pass import PassStats, as_now, each_song
from caracole.site_index import Site
from caracole.songs import Song, get_song, list_songs
from caracole.versions import upsert_version

log = logging.getLogger(__name__)

INDEX_MAX_AGE = timedelta(days=30)
RECHECK_AFTER = timedelta(days=30)  # a song whose candidates were none of its artist's
CANDIDATES = 8  # a title's tabs read for one song at most, lowest id first
_ACCEPT = (200, 404)  # a 404 is an answer: the tab is gone

KEYS_KEY = "harptabs:index:keys"  # how the sitemap's rows in harptabs_index are keyed (ROW_KEYS)
ROW_KEYS = "1"  # a tab's key joins a contraction's end to its word (harptabs.joined)
CHECKED_PREFIX = "harptabs:checked:"  # + song id: when its candidates last answered for it
PICKED = ":pick"  # CHECKED_PREFIX + song id + this: the tab you picked that was asked for then

KEPT, MISSING = "kept", "missing"


@dataclass
class HarpTabsStats(PassStats):
    """What one ``harptabs_tabs`` pass did. ``sitemaps`` counts the sitemap reads stored; ``tried`` the songs
    looked up, errors included; ``errors`` the songs' and the sitemap's; ``failures`` the songs an error left,
    as every pass names them (provider_pass.py)."""

    sitemaps: int = 0
    kept: int = 0
    missing: int = 0

    @property
    def sitemap_errors(self) -> int:
        """The errors no song's failure stands for: the sitemap's."""
        return self.errors - sum(not isinstance(e, ProviderUnavailable) for _, e in self.failures)


def harptabs_tabs(
    conn: sqlite3.Connection,
    client: Client,
    library_dir: Path,
    now: datetime,
    *,
    overrides: Overrides | None = None,
    only: Collection[int] | None = None,
    refresh_index: bool = True,
) -> HarpTabsStats:
    """Refresh the index when due, then keep a harmonica tab for each song that needs one and has a candidate.

    See the module docstring. With no song that wants a tab, nothing is sent, not even for the sitemap.
    ``ProviderBlocked`` propagates. ``BudgetExhausted`` ends the pass (``budget_exhausted``), and so does a
    client that gives up on the site for this run (``ProviderUnavailable``): the songs left are ``failures``.
    Any other ``ProviderError`` counts in ``errors``: one from the sitemap leaves the index as it was, and one
    for a song leaves the song for the next run, in ``failures`` with its error.

    A lookup (``caracole get``) passes ``only`` its song's id, and ``refresh_index=False``: the sitemap is the
    nightly run's to read. A song that got a tab meanwhile (from a lookup the nightly run let go first) is
    passed over when its turn comes.
    """
    stats = HarpTabsStats()
    now = stamps.utc(now)
    ensure_current_keys(conn)
    wanting = [s for s in _songs_wanting_a_tab(conn, now, overrides) if only is None or s.id in only]
    if not wanting:
        return stats

    def read() -> None:
        stats.sitemaps += 1

    try:
        if refresh_index:
            site_index.refresh(conn, client, SITE, now, on_read=read)
    except ProviderBlocked:
        raise
    except BudgetExhausted:
        stats.budget_exhausted = True
        return stats
    except ProviderUnavailable as e:
        log.info("harptabs.com is unavailable for the rest of this run: %s", e)
        index = _Index(conn)
        stats.failures += [(song, e) for song in wanting if _pick(overrides, song) or index.candidates(song)]
        return stats
    except ProviderError as e:
        stats.errors += 1
        log.warning("harptabs.com's sitemap: %s", e)
    index = _Index(conn)
    run = _Pass(conn, client, Path(library_dir), now)
    # Each song is read again and checked just before its turn: a lookup let in during a pause may have given it a
    # tab, or a sync removed it.
    songs = (s for s in as_now(conn, wanting)
             if (_pick(overrides, s) or index.candidates(s)) and _wants(conn, s, overrides))
    for _, outcome in each_song(songs, stats, lambda song: _look_up(run, song, index, _pick(overrides, song)),
                                site="harptabs.com", level=logging.WARNING):
        stats.kept += outcome == KEPT
        stats.missing += outcome == MISSING
    return stats


# --- the index ------------------------------------------------------------------------------------

# harptabs.com's one sitemap, as site_index.py reads it into harptabs_index: no sitemap index (``child`` None).
SITE = Site(
    provider=PROVIDER, index_url=SITEMAP_URL, table="harptabs_index", columns=IndexRow._fields,
    child=None, row=parse_page_url, max_age=INDEX_MAX_AGE,
)


def ensure_current_keys(conn: sqlite3.Connection) -> int:
    """Key the sitemap's rows again from their paths (``parse_page_url``) after a change to how harptabs.py keys them
    (``ROW_KEYS``), once and with no request, as the next read of the sitemap would; the step, a lookup and the artist
    pages' pass do it first. Returns how many rows changed."""
    if kv_get(conn, KEYS_KEY) == ROW_KEYS:
        return 0
    changed = 0
    with savepoint(conn, "harptabs_index_keys"):
        for path, key in conn.execute("SELECT path, key FROM harptabs_index").fetchall():
            row = parse_page_url(page_url(path))
            if row is not None and row.key != key:
                conn.execute("UPDATE harptabs_index SET key = ? WHERE path = ?", (row.key, path))
                changed += 1
        kv_set(conn, KEYS_KEY, ROW_KEYS)
    return changed


class _Index:
    """``harptabs_index`` as a pass reads it: the artists' keys, hyphens aside, loaded once; and the artist pages read
    (``harptabs_artists``, harptabs_index.py), by their slug's key, hyphens aside."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.artists = {compact(r[0]) for r in conn.execute("SELECT key FROM harptabs_index WHERE kind = ?",
                                                            (ARTIST,))}
        self.pages: dict[str, list[str]] = {}
        for path, key in conn.execute("SELECT path, key FROM harptabs_artists WHERE name != '' ORDER BY page_id"):
            self.pages.setdefault(compact(key), []).append(path)

    def candidates(self, song: Song) -> list[tuple[int, str]]:
        """The tabs titled as the song is, ``(id, path)``, at most ``CANDIDATES``: first those of the title the page
        of one of the song's artists lists, once caracole has read it (``harptabs_artist_tabs``: the song its title
        names, ``harptabs.song_key``, "Piano Man (C Harmonica)" too), the most viewed first; then the sitemap's
        (``harptabs.title_keys``: an apostrophe slugged as nothing or as a hyphen, ``harptabs.joined``), lowest id
        first. None when the sitemap lists no artist by one of the song's artists' names, as then no tab there is
        theirs."""
        keys = title_keys(song.title)
        forms = {compact(form) for form in _forms(song)}
        if not keys or forms.isdisjoint(self.artists):
            return []
        found = list(dict.fromkeys(self._theirs(song, forms)))
        marks = ", ".join("?" for _ in keys)
        for page_id, path in self.conn.execute(
                f"SELECT page_id, path FROM harptabs_index WHERE kind = ? AND key IN ({marks}) ORDER BY page_id "
                "LIMIT ?", (TAB, *keys, CANDIDATES)):
            if (page_id, path) not in found:
                found.append((page_id, path))
        return found[:CANDIDATES]

    def _theirs(self, song: Song, forms: set[str]) -> list[tuple[int, str]]:
        """The tabs of the song's title the read page of one of its artists lists, the most viewed first."""
        paths = [path for form in sorted(forms) for path in self.pages.get(form, ())]
        key = song_key(song.title)
        if not paths or not key:
            return []
        marks = ", ".join("?" for _ in paths)
        return [(r[0], r[1]) for r in self.conn.execute(
            f"SELECT tab_id, path FROM harptabs_artist_tabs WHERE artist IN ({marks}) AND song_key = ? "
            "ORDER BY views DESC, place LIMIT ?", (*paths, key, CANDIDATES))]


def _forms(song: Song) -> list[str]:
    """The keys the song's artists are compared by (``normalize.name_forms``)."""
    return [form for name in song.artists or [song.artist] for form in name_forms(name) if form]


def same_artist(song: Song, artist: str | None) -> bool:
    """Whether the artist a tab page names is one of the song's: they share a form, hyphens aside. A page of no
    known artist ("by Unknown": None) is no one's."""
    if artist is None:
        return False
    return not {compact(f) for f in _forms(song)}.isdisjoint(compact(f) for f in name_forms(artist) if f)


# --- which songs ------------------------------------------------------------------------------------


def _songs_wanting_a_tab(conn: sqlite3.Connection, now: datetime, overrides: Overrides | None) -> list[Song]:
    """The songs, newest first, that are not ignored, have no harmonica tab (or not the one you picked), and
    weren't looked up on harptabs.com in the last 30 days."""
    ignored = overrides.ignore if overrides is not None else frozenset()
    with_tab = songs_with_a_harmonica_tab(conn)
    cutoff = now - RECHECK_AFTER
    return [
        song for song in list_songs(conn)
        if song.status != "ignored" and song.key not in ignored
        and (song.id not in with_tab if _pick(overrides, song) is None else _wants(conn, song, overrides))
        and (stamps.before(kv_get(conn, f"{CHECKED_PREFIX}{song.id}"), cutoff) or _newly_picked(conn, song, overrides))
    ]


def _newly_picked(conn: sqlite3.Connection, song: Song, overrides: Overrides | None) -> bool:
    """Whether you picked a tab for the song that wasn't asked for yet: it is, at once."""
    pick = _pick(overrides, song)
    return pick is not None and kv_get(conn, f"{CHECKED_PREFIX}{song.id}{PICKED}") != str(pick.tab_id)


def _pick(overrides: Overrides | None, song: Song) -> HarpTabsPick | None:
    """The harptabs.com tab you picked for the song (``[harptabs]``), or None."""
    return overrides.harptabs.get(song.key) if overrides is not None else None


def _wants(conn: sqlite3.Connection, song: Song, overrides: Overrides | None) -> bool:
    """Whether the song still wants a tab: the one you picked, while it hasn't kept it; else any, while it has none."""
    pick = _pick(overrides, song)
    if pick is None:
        return song.id not in songs_with_a_harmonica_tab(conn)
    return conn.execute(
        "SELECT 1 FROM files f JOIN versions v ON v.id = f.version_id WHERE f.song_id = ? AND v.provider = ? "
        "AND v.kind = ? AND v.tab_id = ? LIMIT 1", (song.id, PROVIDER, HARMONICA_KIND, str(pick.tab_id))
    ).fetchone() is None


def songs_with_a_harmonica_tab(conn: sqlite3.Connection) -> set[int]:
    """The songs the files table holds a harmonica tab for."""
    return {r[0] for r in conn.execute(
        "SELECT DISTINCT f.song_id FROM files f JOIN versions v ON v.id = f.version_id WHERE v.kind = ?",
        (HARMONICA_KIND,))}


# --- one song --------------------------------------------------------------------------------------------


@dataclass
class _Pass:
    conn: sqlite3.Connection
    client: Client
    library_dir: Path
    now: datetime
    fetched: set[str] = field(default_factory=set)  # pages fetched from the site in this pass

    @property
    def stamp(self) -> str:
        return stamps.stamp(self.now)


def _look_up(run: _Pass, song: Song, index: _Index, pick: HarpTabsPick | None = None) -> str:
    """Read the song's candidates and keep the most viewed by its artist: ``KEPT``; ``MISSING`` when none is. With
    ``pick``, read that tab alone and keep it, whoever its page names: ``MISSING`` when the site no longer has it."""
    if pick is not None:
        tab = _tab(run, pick.url)
        if tab is not None:
            _keep(run, song, pick.tab_id, pick.path, tab)
        kv_set(run.conn, f"{CHECKED_PREFIX}{song.id}", run.stamp)
        kv_set(run.conn, f"{CHECKED_PREFIX}{song.id}{PICKED}", str(pick.tab_id))
        return KEPT if tab is not None else MISSING
    found: list[tuple[int, str, HarpTab]] = []
    for page_id, path in index.candidates(song):
        tab = _tab(run, page_url(path))
        if tab is not None and same_artist(song, tab.artist):
            found.append((page_id, path, tab))
    if found:
        page_id, path, tab = min(found, key=lambda f: (-f[2].views, -(f[2].rating or 0.0), f[0]))
        _keep(run, song, page_id, path, tab)
    kv_set(run.conn, f"{CHECKED_PREFIX}{song.id}", run.stamp)
    return KEPT if found else MISSING


def closed_to_caracole(conn: sqlite3.Connection, song: Song, overrides: Overrides | None) -> bool:
    """Whether harptabs.com's robots.txt closes every page the song's look-up would read (the tab you picked, else its
    candidates), so that none was asked for: the site's own file is its answer, so the miss stands (kv ``checked:``),
    and a lookup says the site closes those pages (get.py ``HARPTABS_CLOSED``), never that it has no tab."""
    pick = _pick(overrides, song)
    urls = [pick.url] if pick is not None else [page_url(path) for _, path in _Index(conn).candidates(song)]
    return bool(urls) and all(robots_disallows(url) is not None for url in urls)


def _tab(run: _Pass, url: str) -> HarpTab | None:
    """A tab page, read; None when the site no longer has it (404), or sends it where robots.txt closes. A cached
    page that won't parse is asked for once more before it is an error (``http.read_once_more``)."""
    try:
        resp = run.client.get(url, accept=_ACCEPT)
    except RobotsClosed as e:
        log.info("harptabs.com: %s", e)
        return None
    return read_once_more(run.client, resp, url, _page, HarpTabsParseError, fetched=run.fetched, accept=_ACCEPT)


def _page(resp: Response) -> HarpTab | None:
    return None if resp.status == 404 else parse_tab_page(resp.content, resp.url)


def _keep(run: _Pass, song: Song, page_id: int, path: str, tab: HarpTab) -> str:
    """Keep the tab as the song's next ``harmonica-N.txt``, with its version and info.json; return its name."""
    version_id = upsert_version(
        run.conn, provider=PROVIDER, tab_id=str(page_id), song_id=song.id, slot="guitar", kind=HARMONICA_KIND,
        rating=tab.rating or 0.0, votes=tab.views, version=1, label=None, url=page_url(path), raw=tab.raw(),
        now=run.stamp,
    )
    number = harmonica_number(run.conn, run.library_dir, song)
    name = f"harmonica-{number}.txt"
    keep_file(run.conn, run.library_dir, song=song, version_id=version_id, name=name, data=tab.body.encode("utf-8"),
              rank=number)
    write_info(run.conn, run.library_dir, get_song(run.conn, song.id))
    return name
