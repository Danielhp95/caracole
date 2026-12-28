"""LaCuerda asked for what a search wants, one query at a time, at the lookup pace: ``caracole lacuerda --search QUERY``.

LaCuerda's local index (lacuerda_index.py) holds every artist of its listings, but the songs only of the artist pages
caracole has read, so a song by anyone else is no hit there. LaCuerda itself answers it: its search (lacuerda.py:
``search_url``, ``parse_search``), whose songs go into the index (``lacuerda_index.store_search``), and the page of the
artist the query names, all of whose songs do (``lacuerda_fetch.read_artist_page``); every search after finds them
locally. caracole serve's search bar always asks, by itself, once a query has settled (the owner's choice of
2026-12-28, "always ask la cuerda": no button, no share of the hour of its own, no hour's pause after a failure), and a
terminal asks by hand; ``gate`` says, with no request, whether there is anything to ask.

**What is asked.** Nothing for a query caracole answers well already (``answers_well``): a strong song of LaCuerda's
index, or the artist the query names whose page caracole has read. Else:

- the page of an artist LaCuerda lists whom the query names whole, alone or beside a title, where caracole hasn't read
  it (``page_wanted``): one request for all their songs, first, as it mostly leaves the search nothing to bring;
- its search of the songs (``canc=1``), one request: the artists a query names are the listings', so a general search,
  whose answer is the artists whose names match in place of the songs, would cost the songs; a page that lists artists
  all the same is stored too. A query is the words LaCuerda reads of it (``lacuerda.search_words``: four letters or
  more, accents folded), which make its key, in alphabetical order: "la flaca" and "flaca" are one search, and so are
  "corazon tiza" and "tiza corazon";
- then the page of the artist the query still names: one the search's answer brought, or one under a letter LaCuerda's
  listings aren't read to yet (``search.lacuerda_unlisted``), by their name.

The command asks again what is wanted once it has put the artist pages the HTTP cache holds into the index.

**When.** At most once in ``ASKED_FOR`` (30 days) a query: kv ``lacuerda:search:<key>`` keeps when and what it answered
(and, once a page was asked for it, ``page``: one LaCuerda doesn't have isn't asked for again), and the HTTP cache the
pages, asked again only once they are that old (a cached page that won't parse is asked for once more, past the cache,
as every LaCuerda page is). Within a lookup's budgets (commands/_common.py: ``lookup_per_hour`` for every lookup to
LaCuerda together, in ``events`` under runs named ``lookup:…``). ``gate`` says, with no request and no lock, what asking
would be: ``auto`` (it goes), ``asked`` (within 30 days) or ``spent`` (a cooldown, or the hour's lookups); None for a
query it reads no word of, or one caracole answers well already.

Errors are never misses: a block, a spent budget, an error or a page cut short (``LaCuerdaParseError``) records nothing
asked, and the query may be asked again, by the next page that shows it or by Enter.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from caracole import stamps
from caracole.db import kv_get_json, kv_set_json, savepoint

if TYPE_CHECKING:
    from collections.abc import Sequence

    from caracole.config import Config
    from caracole.http import Client
    from caracole.lacuerda import SearchAnswer
    from caracole.search import IndexFound, SiteArtist, SiteHit

PROVIDER = "lacuerda"
ASKED_FOR = timedelta(days=30)  # a query asked once in this long
KV_PREFIX = "lacuerda:search:"  # + the query's key: when it was asked, and what it answered
STATES = ("auto", "asked", "spent")
ANSWER_HITS = 5  # the hits ``answered`` reads of a search: the best are first


def query_key(query: str) -> str:
    """The query as LaCuerda's search reads it, its words in alphabetical order, hyphenated ("corazon-tiza" for
    "tiza corazón" too); "" for none."""
    from caracole.lacuerda import search_words

    return "-".join(sorted(search_words(query)))


def asked(conn: sqlite3.Connection, key: str, now: datetime) -> dict[str, Any] | None:
    """What LaCuerda answered the query of ``key`` when it was asked within ``ASKED_FOR`` (``at``, ``songs``,
    ``artists``, ``stated``); None when it wasn't."""
    said = kv_get_json(conn, KV_PREFIX + key) if key else None
    if not isinstance(said, dict) or stamps.before(said.get("at"), stamps.utc(now) - ASKED_FOR):
        return None
    return said


def answers_well(artists: Sequence[SiteArtist], songs: Sequence[SiteHit]) -> bool:
    """Whether LaCuerda's index answers a query well already (``artists``, ``songs``: search.search_lacuerda's), so
    that asking LaCuerda would bring nothing the query wants: a strong song (lacuerda_index.find never scores letters
    inside a word so), or the artist the query names, whole, whose page caracole has read (``known``: their songs, all
    of them). A song of yours is no answer of LaCuerda's: the sites are searched because you went on to them."""
    from caracole.search import STRONG

    return (any(h.score >= STRONG for h in songs)
            or any(a.score >= STRONG and not a.part and a.known > 0 for a in artists))


@dataclass(frozen=True)
class Page:
    """An artist's page on LaCuerda a query wants read (``page_wanted``): ``artist``, the slug of a page its index
    names (``listed``), else the name it may have one by."""

    artist: str
    listed: bool


def page_wanted(conn: sqlite3.Connection, query: str, artists: Sequence[SiteArtist], songs: Sequence[SiteHit],
                ug: IndexFound | None = None) -> Page | None:
    """Whose page on LaCuerda ``query`` wants read, by its index's answer (``artists``, ``songs``): while its listings
    aren't read whole, the name they don't reach yet (``search.lacuerda_unlisted``, by Ultimate Guitar's answer
    ``ug``, searched here when it isn't given), the first, as they may name another artist by a word of it (Chao, for
    "manu chao me gustas tu"); else the first artist the query names whole, alone or beside a title
    (``lacuerda_index.NAMED``), whose page caracole hasn't read. None for neither, and beside a strong song, which
    answers the query."""
    from caracole.lacuerda_index import NAMED, complete_at
    from caracole.search import STRONG, find_index, lacuerda_unlisted

    if any(h.score >= STRONG for h in songs):
        return None
    if complete_at(conn) is None:
        ug = ug if ug is not None else find_index(conn, query)
        unlisted = lacuerda_unlisted(conn, query, ug.artists, ug.songs, ug.lead, lacuerda=[*artists, *songs])
        if unlisted is not None:
            return Page(unlisted[0], False)
    for a in artists:
        if a.known == 0 and (a.score >= NAMED if a.via == "both" else a.score >= STRONG and not a.part):
            return Page(a.slug, True)
    return None


def wanted(conn: sqlite3.Connection, query: str) -> tuple[bool, Page | None]:
    """What ``query`` leaves to ask LaCuerda, its index searched now: whether it answers the query well already
    (``answers_well``), and else whose page it wants read (``page_wanted``)."""
    from caracole.search import search_lacuerda

    artists, songs = search_lacuerda(conn, query, songs=ANSWER_HITS)
    if answers_well(artists, songs):
        return True, None
    return False, page_wanted(conn, query, artists, songs)


@dataclass(frozen=True)
class Gate:
    """What asking LaCuerda for a query would be (``gate``): its ``state`` (``STATES``), its ``key``, and what
    LaCuerda answered it (``asked``) when it was asked within 30 days."""

    state: str
    key: str
    asked: dict[str, Any] | None = None


def gate(cfg: Config, conn: sqlite3.Connection, query: str, *, strong: bool, page: bool, now: datetime) -> Gate | None:
    """What asking LaCuerda for ``query`` would be, with no request (module docstring); None when there is nothing to
    ask: no word LaCuerda reads, its index answering it well already (``strong``: ``answers_well``), or LaCuerda
    turned off. ``page``: it wants an artist's page read (``page_wanted``), which a search asked within 30 days
    doesn't stand for unless it asked for one too."""
    from caracole.commands._common import lookup_requests_used
    from caracole.health import is_cooling

    key = query_key(query)
    p = cfg.provider(PROVIDER)
    if not key or strong or not p.enabled:
        return None
    was = asked(conn, key, now)
    if was is not None and (was.get("page") or not page):
        return Gate("asked", key, was)
    if is_cooling(conn, PROVIDER, now) or p.lookup_requests < 1 or \
            lookup_requests_used(conn, PROVIDER, now) >= p.lookup_per_hour:
        return Gate("spent", key)
    return Gate("auto", key)


def search(conn: sqlite3.Connection, client: Client, query: str, now: datetime) -> SearchAnswer:
    """Ask LaCuerda's search for the songs of ``query`` (one request, none while the cache holds an answer younger
    than ``ASKED_FOR``), store what it answers in the index and record it asked, in one transaction. A cached page that
    won't parse is asked for once more, past the cache. Provider errors propagate, a page cut short among them, and
    record nothing; a stale copy served because the budget is spent is ``BudgetExhausted``."""
    from caracole.http import BudgetExhausted, read_once_more, stale
    from caracole.lacuerda import LaCuerdaParseError, parse_search, search_url
    from caracole.lacuerda_index import store_search

    url = search_url(query)
    resp = client.get(url, accept=(200,), max_age=ASKED_FOR)
    if stale(resp, now, ASKED_FOR):
        raise BudgetExhausted(PROVIDER)
    answer = read_once_more(client, resp, url, lambda r: parse_search(r.text, url=r.url), LaCuerdaParseError,
                            accept=(200,))
    with savepoint(conn, "lacuerda_search"):
        store_search(conn, answer)
        kv_set_json(conn, KV_PREFIX + query_key(query), {
            "at": stamps.stamp(now), "songs": len(answer.songs), "artists": len(answer.artists),
            "stated": answer.stated})
    return answer


def record_page(conn: sqlite3.Connection, key: str) -> None:
    """Remember, beside what LaCuerda's search answered the query of ``key``, that an artist's page was asked for it
    too: read, or one LaCuerda doesn't have. Nothing where no search is kept: its page read answers it."""
    said = kv_get_json(conn, KV_PREFIX + key)
    if isinstance(said, dict):
        with savepoint(conn, "lacuerda_search"):
            kv_set_json(conn, KV_PREFIX + key, {**said, "page": True})
