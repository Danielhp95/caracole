"""A structured export of the Journal, and of one request, for debugging
(docs/superpowers/specs/2026-12-05-journal-debug-export.md).

Two files, the same shape on the phone (server/jobs' DebugExport.kt) and here, JSON (UTF-8, one space a level of
indent, ``json.dumps(..., ensure_ascii=False, indent=1)``, keys in the order written here, ``format`` first's head),
made on request and kept nowhere but until they are sent (journal_export_routes.py):

- **The whole Journal**, ``caracole-journal-<day>.json`` (``journal_file``): the head (``head``), then ``sites``,
  ``library`` and ``requests``, every request the Journal holds, newest first, each ``{"request", "asks"}``.
- **One request**, ``caracole-request-<id>-<day>.json`` (``request_file``): the head, ``sites`` and ``library``, then
  ``request``, ``asks``, ``song`` and ``known``.

What each part holds:

- the head: ``format`` (``FORMAT``), ``made``, ``side`` ("computer" or "phone"), ``caracole``, its version, ``app``,
  the phone app's whole versionName (null here), ``schema`` and ``keys`` (db.py's ``SCHEMA_VERSION``, normalize.py's
  ``KEY_VERSION``) and ``design``, the sheets' (``code``, viewer/page.py's ``PAGES_VERSION``; ``accepted``,
  pages_design.py's ``design``);
- ``sites``: each provider of config.py's, in its order (``PROVIDERS``): whether it is ``on``, its ``health``
  (health.py's state; null for none), the requests it was ``sent`` as the politeness counts them (``lookups_hour``,
  every lookup's of the last hour, ``_common.lookup_requests_used``; ``today``, every caracole's since UTC midnight,
  ``requests_today``) and, for a site with an index, ``index``: its newest read (``index_transfer.newest``) and its
  ``rows`` (``tab_counts``);
- ``library``: how many songs, and by status; nothing more of them;
- ``request``: its id, ``kind`` (its first command, or a phone's own run's kind), ``title``, ``display``, ``asked``
  (each command as it was queued: its options and its words, the picks among them: ``ug``, ``tab``, ``lacuerda``…),
  its state and times, and ``journal``: the request as the Journal draws it (feed.py's, its Output whole: its
  outcome's word, reason and next steps, its steps, its stages and what each command printed);
- ``asks``: what it asked the sites, in order (jobs.py ``Job.asks``; ``said`` false for a request made before
  caracole kept them), each site's count of requests sent and answers read from the cache (the line "1 ask (LRCLIB
  1)" as data), and how many past the first ``ASKS_KEPT`` were counted alone;
- ``song`` (a request whose song the library has): its row, its records of ``songs._PER_SONG_KV``, its versions and
  files, and its entries of overrides.toml (``overrides.song_entries``, as the caller reads them);
- ``known``: the keys looked for (``keys``: the song's artist's and its own, its slugs, identity and match), and what
  this device's indexes hold under them, table by table (``KNOWN``: each its rows, whether a fetch or a search alone
  reads them, ``more`` when ``KNOWN_ROWS`` cut it), and the artist's page as learned (kv ``ug:artist_url:``) and as
  overrides.toml names it (``[artist_url]``).

Read-only: nothing here writes, sends or locks (the caller reads in one transaction). Nothing secret: every string of
a file has each of ``secrets`` (the form token; on the phone the computer's address too) put out of it
(``SECRET_SAID``), and no header or cookie is ever in it. The conformance corpus holds a record of each file for a
fixed world (tests/test_conformance_debug_export.py), which the phone's Kotlin builds to the byte.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any

from caracole.stamps import stamp

if TYPE_CHECKING:
    from caracole.web.jobs import Job

FORMAT = 1
JOURNAL_ACTION = "Export for debugging"  # the Journal tab's head
REQUEST_ACTION = "Export this request"  # a request's Export, beside its Output, to a screen reader
HOLDS = "Your songs' names, the sites' addresses asked and this device's records of them. No password or token."
SECRET_SAID = "[left out]"  # what stands in a file for a secret it would have held
KNOWN_ROWS = 200  # rows of a table ``known`` and ``song`` give at most
SIDES = ("computer", "phone")
# config.py's providers, in its order (DEFAULT_PROVIDERS): the phone's PhoneConfig knows the same
PROVIDERS = ("ug", "lrclib", "megalobiz", "azlyrics", "lacuerda", "gtptabs", "harptabs", "gametabs", "ireal",
             "youtube", "ytimg", "itunes", "spotify", "tidal", "youtube-oembed", "covers")
# What this device's indexes hold for a song (``known``): a name, its table, which rows (``artists``: the artist's
# keys; ``songs``: the song's; ``compact``: the song's without their hyphens too), and who reads them, a lookup's fetch
# or a search alone.
KNOWN = (
    ("ug_index", "ug_index", "artist_key IN ({artists}) AND song_key IN ({songs})", "fetch"),
    ("ug_index of the artist", "ug_index", "artist_key IN ({artists})", "search"),
    ("ug_artist_tabs", "ug_artist_tabs", "artist_key IN ({artists})", "fetch"),
    ("ug_directory", "ug_directory", "artist_key IN ({artists})", "fetch"),
    ("lacuerda_index", "lacuerda_index", "artist_key IN ({artists})", "fetch"),
    ("gtptabs_index", "gtptabs_index", "artist_key IN ({artists})", "fetch"),
    ("harptabs_index", "harptabs_index", "key IN ({compact})", "fetch"),
    ("harptabs_artist_tabs", "harptabs_artist_tabs", "song_key IN ({songs})", "fetch"),
    ("gametabs_index", "gametabs_index", "key IN ({compact}) OR slug_key IN ({compact})", "fetch"),
    ("gametabs_game_tabs", "gametabs_game_tabs", "title_key IN ({songs})", "fetch"),
    ("ireal_index", "ireal_index", "key IN ({compact})", "fetch"),
    ("ireal_charts", "ireal_charts", "title_key IN ({songs})", "fetch"),
)
_ARTIST_URL = "ug:artist_url:"  # ug/fetch.py's learned artist page, by the artist's key


def file_name(made: datetime, job_id: int | None = None) -> str:
    """``caracole-journal-<day>.json``, or ``caracole-request-<id>-<day>.json``: the day in UTC."""
    day = stamp(made)[:10]
    return f"caracole-journal-{day}.json" if job_id is None else f"caracole-request-{job_id}-{day}.json"


def dumps(doc: Mapping[str, Any], secrets: Iterable[str] = ()) -> bytes:
    """A file's bytes: ``doc`` with each of ``secrets`` put out of every string (``SECRET_SAID``), as JSON."""
    kept = [s for s in secrets if s]
    return (json.dumps(_without(doc, kept), ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _without(value: Any, secrets: Sequence[str]) -> Any:
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, SECRET_SAID)
        return value
    if isinstance(value, Mapping):
        return {_without(k, secrets): _without(v, secrets) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_without(v, secrets) for v in value]
    return value


# --- the head, the sites, the library ---------------------------------------------------------------------------------


def head(conn: sqlite3.Connection, *, made: datetime, side: str, caracole: str, app: str | None) -> dict[str, Any]:
    """What every file begins with: its format, when and where it was made, and with what."""
    from caracole import pages_design
    from caracole.db import SCHEMA_VERSION
    from caracole.normalize import KEY_VERSION
    from caracole.viewer.page import PAGES_VERSION

    if side not in SIDES:
        raise ValueError(f"no such side: {side}")
    return {"format": FORMAT, "made": stamp(made), "side": side, "caracole": caracole, "app": app,
            "schema": SCHEMA_VERSION, "keys": KEY_VERSION,
            "design": {"code": PAGES_VERSION, "accepted": pages_design.design(conn)}}


def sites(conn: sqlite3.Connection, on: Callable[[str], bool], now: datetime) -> list[dict[str, Any]]:
    """Each provider (``PROVIDERS``): ``on`` (the caller's word: config's ``enabled``), its health, what it was sent
    as the politeness counts it, and its index's newest read and rows."""
    from caracole import index_transfer
    from caracole.commands._common import lookup_requests_used, requests_today
    from caracole.health import ProviderState, get_state

    newest = index_transfer.newest(conn)
    rows = index_transfer.tab_counts(conn)
    found = []
    for name in PROVIDERS:
        state = get_state(conn, name)
        health = None if state == ProviderState(name) else {
            "strikes": state.strikes, "cooldown_until": _stamp(state.cooldown_until), "last_ok": _stamp(state.last_ok),
            "last_error": state.last_error, "last_error_at": _stamp(state.last_error_at)}
        found.append({"site": name, "on": on(name), "health": health,
                      "sent": {"lookups_hour": lookup_requests_used(conn, name, now),
                               "today": requests_today(conn, name, now)},
                      "index": {"newest": newest.get(name), "rows": rows[name]} if name in rows else None})
    return found


def library(conn: sqlite3.Connection) -> dict[str, Any]:
    """How many songs the library has, in all and by status: nothing more of them."""
    by = {status: n for status, n in conn.execute(
        "SELECT status, COUNT(*) FROM songs GROUP BY status ORDER BY status")}
    return {"songs": sum(by.values()), "status": by}


def _stamp(at: datetime | None) -> str | None:
    return None if at is None else stamp(at)


# --- a request --------------------------------------------------------------------------------------------------------


def kind_of(job: Job) -> str:
    """A request's kind: its first command's name ("get", "add", "peer"…)."""
    first = job.steps[0].args if job.steps else ()
    return first[0] if first else "request"


def asked(args: Sequence[str]) -> dict[str, Any]:
    """A command as it was queued: its name, its options (``--name=value`` a value, ``--flag`` true) and its words
    (after ``--``, or any that isn't an option)."""
    options: dict[str, Any] = {}
    words: list[str] = []
    options_end = False
    for arg in list(args)[1:]:
        if not options_end and arg == "--":
            options_end = True
        elif not options_end and arg.startswith("--"):
            name, eq, value = arg[2:].partition("=")
            options[name] = value if eq else True
        else:
            words.append(arg)
    return {"command": args[0] if args else "", "options": options, "words": words}


def request(job: Job, kind: str, entry: Mapping[str, Any] | None) -> dict[str, Any]:
    """A request: what it is, what was asked, its state and times, and how the Journal draws it (``entry``, feed.py's,
    its Output whole; None for one the Journal no longer holds)."""
    return {"id": job.id, "kind": kind, "title": job.title, "display": job.display or job.title,
            "asked": [asked(step.args) for step in job.steps], "state": job.state,
            "queued_at": _stamp(job.queued_at), "started_at": _stamp(job.started_at),
            "finished_at": _stamp(job.finished_at), "journal": entry}


def asks(job: Job) -> dict[str, Any]:
    """What it asked the sites: ``said`` (false: made before caracole kept them), each site's ``count`` of requests
    ``sent`` and answers read from the ``cached`` copy, in the order first asked, ``each`` ask in order, and how many
    past them were counted alone (``dropped``)."""
    each = [dict(a) for a in job.asks or ()]
    count: dict[str, dict[str, int]] = {}
    for a in each:
        site = count.setdefault(str(a.get("site")), {"sent": 0, "cached": 0})
        site["cached" if a.get("cached") else "sent"] += 1
    return {"said": job.asks is not None, "count": count, "each": each, "dropped": job.asks_dropped}


def entries(feed: Mapping[str, Any]) -> dict[int, dict[str, Any]]:
    """feed.py's answer, each request by its id."""
    return {int(r["id"]): r for group in feed.get("groups", []) for r in group.get("requests", [])}


# --- a song, and what the indexes hold for it -------------------------------------------------------------------------


def song_row(conn: sqlite3.Connection, job: Job) -> sqlite3.Row | None:
    """The song a request names, the library's: by the id it said (``Job.song_id``), else by the song's identity key
    in its key (``jobs.song_key_of``: a sheet's from YouTube or an audio file, a transcription's, a lyrics pick's or
    clear's have theirs after a prefix), as one that ended before it said its song's id."""
    from caracole.web.jobs import song_key_of

    conn.row_factory = sqlite3.Row
    try:
        if job.song_id is not None:
            row = conn.execute("SELECT * FROM songs WHERE id = ?", (job.song_id,)).fetchone()
            if row is not None:
                return row
        return conn.execute("SELECT * FROM songs WHERE key = ?", (song_key_of(job.song_key),)).fetchone()
    finally:
        conn.row_factory = None


def song(conn: sqlite3.Connection, row: sqlite3.Row | None, entries_of: Mapping[str, Any]) -> dict[str, Any] | None:
    """The song's own records: its row, its kv (``songs._PER_SONG_KV``), its versions and files, and ``entries_of``,
    its overrides.toml entries (``overrides.song_entries``); None for none."""
    from caracole.songs import _PER_SONG_KV

    if row is None:
        return None
    song_id = row["id"]
    kv: dict[str, str] = {}
    for prefix in _PER_SONG_KV:
        own = f"{prefix}{song_id}"
        for key, value in conn.execute("SELECT key, value FROM kv WHERE key = ? OR substr(key, 1, ?) = ? "
                                       "ORDER BY key", (own, len(own) + 1, own + ":")):
            kv[key] = value
    return {"row": _plain(dict(row)), "kv": dict(sorted(kv.items())),
            "versions": _rows(conn, "versions", "song_id = ?", (song_id,), order="id")[0],
            "files": _rows(conn, "files", "song_id = ?", (song_id,), order="id")[0],
            "overrides": dict(entries_of)}


def keys_of(row: sqlite3.Row) -> dict[str, list[str]]:
    """The keys ``known`` looks under: the artist's (its slug, its identity, the match's) and the song's (likewise),
    each once, in that order; ``compact`` the song's and those without their hyphens."""
    from caracole.normalize import slug_key

    artist_part, _, song_part = str(row["key"]).partition("/")
    artists = _once([slug_key(row["artist"]), artist_part, row["match_artist_key"]])
    songs = _once([slug_key(row["title"]), song_part, row["match_song_key"]])
    return {"artists": artists, "songs": songs, "compact": _once([*songs, *(s.replace("-", "") for s in songs)])}


def known(conn: sqlite3.Connection, row: sqlite3.Row | None, artist_urls: Mapping[str, str]) -> dict[str, Any] | None:
    """What this device's indexes hold under the song's keys (``KNOWN``), and its artist's page as learned and as
    overrides.toml's ``[artist_url]`` names it (``artist_urls``, by the artist's key); None for no song."""
    if row is None:
        return None
    keys = keys_of(row)
    tables: dict[str, Any] = {}
    for name, table, where, reader in KNOWN:
        marks = {k: ", ".join("?" for _ in v) for k, v in keys.items()}
        params: list[str] = []
        clause = where
        while "{" in clause:  # the marks in the order they stand, each its keys
            start = clause.index("{")
            end = clause.index("}", start)
            params += keys[clause[start + 1:end]]
            clause = clause[:start] + marks[clause[start + 1:end]] + clause[end + 1:]
        rows, more = _rows(conn, table, clause, params, order="rowid") if all(keys.values()) else ([], False)
        tables[name] = {"table": table, "read_by": reader, "rows": rows, "more": more}
    learned = {}
    for artist in keys["artists"]:
        found = conn.execute("SELECT value FROM kv WHERE key = ?", (_ARTIST_URL + artist,)).fetchone()
        if found is not None:
            learned[artist] = found[0]
    named = {artist: artist_urls[artist] for artist in keys["artists"] if artist in artist_urls}
    return {"keys": keys, "tables": tables, "artist_url": {"learned": learned, "overrides": named}}


def _rows(conn: sqlite3.Connection, table: str, where: str, params: Sequence[Any], *,
          order: str) -> tuple[list[dict[str, Any]], bool]:
    """A table's rows (every column, in its order) where ``where`` holds, ``KNOWN_ROWS`` at most, and whether there
    were more."""
    cursor = conn.execute(f"SELECT * FROM {table} WHERE {where} ORDER BY {order} LIMIT {KNOWN_ROWS + 1}", params)
    names = [d[0] for d in cursor.description]
    rows = [_plain(dict(zip(names, r, strict=True))) for r in cursor.fetchall()]
    return rows[:KNOWN_ROWS], len(rows) > KNOWN_ROWS


def _plain(row: Mapping[str, Any]) -> dict[str, Any]:
    """A row's values as JSON holds them: a blob as its hex."""
    return {k: v.hex() if isinstance(v, bytes) else v for k, v in row.items()}


def _once(values: Iterable[str | None]) -> list[str]:
    seen: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen


# --- the files --------------------------------------------------------------------------------------------------------


def journal_file(top: Mapping[str, Any], site_facts: list[dict[str, Any]], books: Mapping[str, Any],
                 requests: Sequence[tuple[Job, str, Mapping[str, Any] | None]]) -> dict[str, Any]:
    """The whole Journal: the head (``top``), the sites, the library and each request (``requests``, newest first:
    the job, its kind and how the Journal draws it), its ``request`` and ``asks``."""
    return {**top, "sites": site_facts, "library": dict(books),
            "requests": [{"request": request(job, kind, entry), "asks": asks(job)} for job, kind, entry in requests]}


def request_file(top: Mapping[str, Any], site_facts: list[dict[str, Any]], books: Mapping[str, Any], job: Job,
                 kind: str, entry: Mapping[str, Any] | None, song_facts: dict[str, Any] | None,
                 known_facts: dict[str, Any] | None) -> dict[str, Any]:
    """One request: the head, the sites and the library, then its ``request``, ``asks``, ``song`` and ``known``."""
    return {**top, "sites": site_facts, "library": dict(books), "request": request(job, kind, entry),
            "asks": asks(job), "song": song_facts, "known": known_facts}
