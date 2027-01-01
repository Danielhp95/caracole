"""YouTube's first videos for a song searched for: ``caracole youtube --search QUERY``, which caracole serve's library
page sends by itself once a query has settled on the sites' results.

YouTube's first three results for the query (yt-dlp's ``ytsearch3:``, metadata alone, no download) are rows of their own
under the sites' results, each with its thumbnail, title, channel and length: so that you find a song without leaving
caracole (the owner's words of 2027-01-01). A row pressed puts its video in the request form, as the sheet to make from
it, beside the song's name read from it, for you to send (web/youtube_routes.py, youtube_sheet.py). It is the owner's
explicit choice, one video of 2026-10-29 and three since 2027-01-01, and a second exception to "a search reads the local
indexes alone" (LaCuerda's own search is the first), on the YouTube exception's terms (AGENTS.md, youtube.py):

- **One yt-dlp run** a search, through ``make_youtube``: the lock, the pause from the youtube provider's ``delay``
  after the last run any caracole made, ``--retries 0``, an environment of its own, no cookies, login, config,
  plugins or remote code, ``--flat-playlist --dump-single-json`` of ``ytsearch3:`` with the query after ``--``
  (``YtDlp.search``): three results' metadata, never a download, never a playlist's page. A bot check, a 429 or
  a 403 is ``ProviderBlocked``: the cooldown, and one ntfy alert.
- **Their thumbnails**, once a video, right after the search: ``https://i.ytimg.com/vi/<id>/hqdefault.jpg``, one
  request each through a ``PoliteClient`` of provider ``ytimg`` (``THUMBS_PROVIDER``), YouTube's image host, with no pause
  by the owner's choice (config.py), never while it cools down after a block of its own, nor when turned off; its
  robots.txt honoured (i.ytimg.com closes ``/sb/`` alone, http.py ``ROBOTS_DISALLOW``), its answer cached forever,
  so a video's thumbnail is never asked twice; kept only when its bytes are a JPEG (``checked_jpeg``: its
  segments walked to the image, a size of 1 to ``MAX_SIDE`` pixels a side, ``MAX_BYTES`` at most), in
  ``cache_dir/youtube-thumbs/<id>.jpg``, never in the library; caracole serve sends it (``GET /youtube/thumb/``).
- **When** (``gate``, read with no request and no lock): only where this caracole can make a sheet from the video
  (``youtube_fetch.route_problem``), and only for a song's name, whatever the sites have for it: none for a query that
  names an artist (``names_an_artist``), whose songs the sites list; a query (its words' key) at most once in
  ``ASKED_FOR`` (30 days, kv ``youtube-search:<key>``, which keeps what it found, so the videos come back with no
  request); at most ``SEARCHES_PER_HOUR`` searches in the last hour (their runs in ``events``, named
  ``youtube-search:…``); none while YouTube cools down after a block; none of a query whose search failed within
  ``FAILED_FOR`` (an hour), and none at all for that hour once ``FAILURES_PAUSE`` (3) did (kv ``youtube-search:failed``).

Errors are never misses: a block, a spent budget or an error records nothing found, and the query may be searched
again; an error is remembered for the hour above. A thumbnail that can't be had leaves its video without
one. caracole get never runs it: it is a command of its own, queued by the page (web/jobs.py).
"""

from __future__ import annotations

import os
import sqlite3
import struct
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from caracole import stamps
from caracole.db import kv_get_json, kv_set_json

if TYPE_CHECKING:
    from collections.abc import Sequence

    from caracole.config import Config
    from caracole.http import Client
    from caracole.overrides import Overrides
    from caracole.search import IndexFound, LibraryHit, SiteArtist, SiteHit
    from caracole.songs import Song
    from caracole.youtube import Video, YtDlp

PROVIDER = "youtube"
THUMBS_PROVIDER = "ytimg"  # YouTube's image host: a provider of its own, with no pause (config.py)
# The page's searches of YouTube in the last hour, at most: 10 until 2027-01-01, the owner's choice ("Double YouTube limits")
SEARCHES_PER_HOUR = 20
RESULTS = 3  # YouTube's first results, the videos a search offers (``ytsearch3:``): the owner's "top 3"
ASKED_FOR = timedelta(days=30)  # a query searched once in this long
FAILED_FOR = timedelta(hours=1)  # a search that failed: not sent again for this long
FAILURES_PAUSE = 3  # searches failed within FAILED_FOR that stop every search for that long
RUN = "youtube-search:"  # how a search's run is named in events
KV_PREFIX = "youtube-search:"  # + the query's key: when it was searched, and the videos it found
VIDEO_KEY = "video:"  # + a pasted video's id: the key of its metadata, beside the queries' keys
FAILED_KEY = "youtube-search:failed"  # {query's key: {"at", "error"}}, those of the last FAILED_FOR
ERROR_CHARS = 200
STATES = ("found", "none", "auto", "failed", "spent", "off")
THUMB_URL = "https://i.ytimg.com/vi/{id}/hqdefault.jpg"  # 480 × 360
THUMB_NAME = "{id}.jpg"  # a kept thumbnail's file in THUMBS
THUMB_PART = ".part-"  # a thumbnail being written, before its rename into place
THUMBS = "youtube-thumbs"  # in cache_dir: never cache_dir/youtube/, whose files tidy() lets go of
MAX_BYTES = 256 * 1024
MAX_SIDE = 2048
FRAMES = (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF)  # a JPEG's frame markers
COOLING_WHY = "YouTube turned us back"  # a Gate's why while YouTube cools down after a block
SPENT_WHY = "no more YouTube asks this hour ({n} spent)"  # SEARCHES_PER_HOUR spent
OWN_FAILED_WHY = "it failed within the hour ({error})"  # the query's own search failed within FAILED_FOR
FAILURES_WHY = "{n} searches failed this hour"  # FAILURES_PAUSE or more did
THUMB_ROUTE = "/youtube/thumb/{id}.jpg"  # where caracole serve sends a kept thumbnail


def query_key(query: str) -> str:
    """The query's words, in alphabetical order, hyphenated ("cani-nick-veganos-vikingos"); "" for none."""
    from caracole.normalize import name_words

    return "-".join(sorted(name_words(query)))


def names_an_artist(mine: Sequence[LibraryHit], index: IndexFound, lc_artists: Sequence[SiteArtist],
                    lc_songs: Sequence[SiteHit]) -> bool:
    """Whether a search's answer reads the query as an artist's name, whose songs the sites list, rather than a song's,
    so that no video is looked for: the artist leads the answer, Ultimate Guitar's (a strong one, named whole or in part)
    or LaCuerda's where no strong song of its own has that title; never with a song of yours of that title."""
    from caracole.search import STRONG, lacuerda_leads

    if any(h.score >= STRONG and h.via != "artist" for h in mine):
        return False
    if index.lead == "artist":
        return index.artists[0].score >= STRONG
    return lacuerda_leads(index, lc_artists) and not any(h.score >= STRONG and h.via != "artist" for h in lc_songs)


def searched(conn: sqlite3.Connection, key: str, now: datetime) -> dict[str, Any] | None:
    """What the search of ``key`` found when it was made within ``ASKED_FOR`` (``at``, and ``videos``: each its fields
    and ``thumb``, whether its thumbnail is kept; none for nothing found); None when it wasn't."""
    said = kv_get_json(conn, KV_PREFIX + key) if key else None
    if (not isinstance(said, dict) or not isinstance(said.get("videos"), list)
            or stamps.before(said.get("at"), stamps.utc(now) - ASKED_FOR)):
        return None
    return said


def videos_of(said: dict[str, Any] | None) -> list[dict[str, Any]]:
    """A record's videos (``searched``), each its fields and ``thumb``; none for no record."""
    return [v for v in (said or {}).get("videos") or () if isinstance(v, dict)]


def _failures(conn: sqlite3.Connection, now: datetime) -> dict[str, dict[str, str]]:
    said = kv_get_json(conn, FAILED_KEY)
    since = stamps.utc(now) - FAILED_FOR
    return {k: {"at": str(v.get("at")), "error": str(v.get("error") or "")} for k, v in said.items()
            if isinstance(k, str) and isinstance(v, dict) and not stamps.before(v.get("at"), since)
            } if isinstance(said, dict) else {}


def failed(conn: sqlite3.Connection, key: str, now: datetime) -> str | None:
    """Why no search of ``key`` goes now, its own or ``FAILURES_PAUSE`` failing within the hour; None when neither."""
    failures = _failures(conn, now)
    if key in failures:
        return OWN_FAILED_WHY.format(error=failures[key]['error'])
    if len(failures) >= FAILURES_PAUSE:
        return FAILURES_WHY.format(n=len(failures))
    return None


def record_failure(conn: sqlite3.Connection, key: str, now: datetime, error: str) -> None:
    failures = _failures(conn, now)
    failures[key] = {"at": stamps.stamp(now), "error": " ".join(error.split())[:ERROR_CHARS]}
    kv_set_json(conn, FAILED_KEY, failures)


def searches_used(conn: sqlite3.Connection, now: datetime) -> int:
    """The searches of YouTube made in the last hour: each run of them, named ``RUN``…, in ``events``."""
    since = stamps.stamp(stamps.utc(now) - timedelta(hours=1))
    return conn.execute("SELECT COUNT(DISTINCT run) FROM events WHERE provider = ? AND run LIKE ? AND at >= ?",
                        (PROVIDER, RUN + "%", since)).fetchone()[0]


@dataclass(frozen=True)
class Gate:
    """What a search of a query is now (``gate``): its ``state`` (``STATES``), its ``key``, what it found
    (``asked``) when it was made within 30 days, and why none goes (``why``) when it can't."""

    state: str
    key: str
    asked: dict[str, Any] | None = None
    why: str = ""


def gate(cfg: Config, conn: sqlite3.Connection, query: str, *, artist: bool, now: datetime) -> Gate | None:
    """What a search of ``query`` is now, with no request (module docstring); None when none is for it: no word,
    an artist's name (``artist``: ``names_an_artist``), or a caracole that makes no sheet from a video
    (``youtube_fetch.route_problem``)."""
    from caracole.youtube_fetch import route_problem

    key = query_key(query)
    if not key or artist or route_problem(cfg) is not None:
        return None
    return _gate(conn, key, now)


def video_key(video_id: str) -> str:
    """A pasted video's key, beside the queries': its record and its failures go under it."""
    return VIDEO_KEY + video_id


def video_gate(cfg: Config, conn: sqlite3.Connection, video_id: str, now: datetime) -> Gate:
    """What reading a pasted video's metadata is now, with no request, as a search's (``gate``): its title, channel,
    length and thumbnail kept within 30 days (``found``, or ``none`` for a video YouTube wouldn't give), else the
    same cooldown, hourly cap (shared with the searches) and failures; ``off`` where caracole makes no sheet from a
    video (``youtube_fetch.route_reason``, its ``why``)."""
    from caracole.youtube_fetch import route_reason

    key = video_key(video_id)
    reason = route_reason(cfg)
    if reason is not None:
        return Gate("off", key, why=reason)
    return _gate(conn, key, now)


def _gate(conn: sqlite3.Connection, key: str, now: datetime) -> Gate:
    from caracole.health import is_cooling

    was = searched(conn, key, now)
    if was is not None:
        return Gate("found" if videos_of(was) else "none", key, was)
    if is_cooling(conn, PROVIDER, now):
        return Gate("spent", key, why=COOLING_WHY)
    if searches_used(conn, now) >= SEARCHES_PER_HOUR:
        return Gate("spent", key, why=SPENT_WHY.format(n=SEARCHES_PER_HOUR))
    why = failed(conn, key, now)
    if why is not None:
        return Gate("failed", key, why=why)
    return Gate("auto", key)


def search(conn: sqlite3.Connection, runner: YtDlp, query: str, now: datetime) -> list[Video]:
    """YouTube's first results for ``query`` (one yt-dlp run), a stream still running never one, recorded searched with
    them (or with none). A block, a spent budget or an error propagates and records nothing."""
    videos = [v for v in runner.search(query, RESULTS) if not v.live]
    _record(conn, query_key(query), {"at": stamps.stamp(now), "query": query, "videos": [_kept(v) for v in videos]}, now)
    return videos


def read_video(conn: sqlite3.Connection, runner: YtDlp, video_id: str, now: datetime) -> Video | None:
    """A pasted video's metadata (one yt-dlp run, no download), recorded under its key with it, or with none for a
    video YouTube won't give (``VideoUnavailable``: private, removed, a login's), which is said, never retried
    within 30 days. A block, a spent budget or any other error propagates and records nothing."""
    from caracole.youtube import VideoUnavailable

    try:
        video = runner.video(video_id)
        said: dict[str, Any] = {"at": stamps.stamp(now), "videos": [_kept(video)]}
    except VideoUnavailable as e:
        video, said = None, {"at": stamps.stamp(now), "videos": [], "unavailable": str(e.message or e)[:ERROR_CHARS]}
    _record(conn, video_key(video_id), said, now)
    return video


def _kept(video: Video) -> dict[str, Any]:
    """A video as its record keeps it, its thumbnail not kept yet (``fetch_thumbnail``)."""
    return {**video.as_json(), "thumb": False}


def _record(conn: sqlite3.Connection, key: str, said: dict[str, Any], now: datetime) -> None:
    """What YouTube answered for ``key``, kept, and its failure of the last hour forgotten."""
    kv_set_json(conn, KV_PREFIX + key, said)
    failures = _failures(conn, now)
    if failures.pop(key, None) is not None:
        kv_set_json(conn, FAILED_KEY, failures)


def song_of_video(conn: sqlite3.Connection, overrides: Overrides, video_id: str) -> Song | None:
    """The library's song a video is the audio of, or under ``[youtube]`` for: its record's, else its paste's."""
    from caracole.songs import find_song, get_song
    from caracole.youtube_fetch import RECORD_PREFIX, load_record

    for row in conn.execute("SELECT key FROM kv WHERE key LIKE ?", (f"{RECORD_PREFIX}%",)):
        song_id = row[0].removeprefix(RECORD_PREFIX)
        if song_id.isdigit():
            record = load_record(conn, int(song_id))
            if record.video is not None and record.video.id == video_id:
                try:
                    return get_song(conn, int(song_id))
                except KeyError:
                    continue
    for key, pasted in overrides.youtube.items():
        if pasted == video_id:
            song = find_song(conn, key)
            if song is not None:
                return song
    return None


# --- the thumbnail -----------------------------------------------------------------------------------------


def thumb_path(cfg: Config, video_id: str) -> Path:
    return cfg.cache_dir / THUMBS / THUMB_NAME.format(id=video_id)


def checked_jpeg(data: bytes) -> bytes | None:
    """``data`` when it is a JPEG image and nothing else: at most ``MAX_BYTES``, its start-of-image marker, its
    segments walked to a frame of 1 to ``MAX_SIDE`` pixels a side and on to the scan; None otherwise."""
    if not 4 <= len(data) <= MAX_BYTES or data[:2] != b"\xff\xd8":
        return None
    i, size = 2, None
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:  # fill bytes before a marker
            i += 1
            continue
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7 or marker == 0x01:
            return None  # an image starts once, ends after its scan; restart markers live inside the scan
        (length,) = struct.unpack(">H", data[i + 2:i + 4])
        if length < 2 or i + 2 + length > len(data):
            return None
        if marker in FRAMES:
            if length < 7:
                return None
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
                return None
            size = (width, height)
        if marker == 0xDA:  # the scan: the image data follows, to its end-of-image marker
            return data if size is not None and data.rstrip(b"\x00").endswith(b"\xff\xd9") else None
        i += 2 + length
    return None


def fetch_thumbnail(cfg: Config, conn: sqlite3.Connection, client: Client, video_id: str, key: str,
                    now: datetime) -> bool:
    """The video's thumbnail, once (one request; none once it is kept), kept in ``cache_dir/youtube-thumbs/`` when
    its bytes are a JPEG (``checked_jpeg``), and its video in the record of ``key`` (a query's, a pasted video's) says
    so; whether it is kept now. A thumbnail YouTube hasn't (404) or that isn't a JPEG is none; a block or an error
    propagates."""
    from caracole.youtube_urls import VIDEO_ID

    if not VIDEO_ID.fullmatch(video_id):
        return False
    path = thumb_path(cfg, video_id)
    if not path.is_file():
        resp = client.get(THUMB_URL.format(id=video_id), accept=(200, 404))
        image = checked_jpeg(resp.content) if resp.status == 200 else None
        if image is None:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{THUMB_PART}{os.getpid()}-{path.name}")  # caracole's cache, never the synced library
        try:
            tmp.write_bytes(image)
            os.replace(tmp, path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    said = searched(conn, key, now)
    if said is not None:
        videos = [{**v, "thumb": True} if v.get("id") == video_id else v for v in videos_of(said)]
        kv_set_json(conn, KV_PREFIX + key, {**said, "videos": videos})
    return True


def read_thumbnail(cfg: Config, video_id: str) -> bytes | None:
    """A kept thumbnail's bytes, checked again (the cache is caracole's, but a file there may be anyone's); None for
    no such video, file, or JPEG."""
    from caracole.youtube_urls import VIDEO_ID

    if not VIDEO_ID.fullmatch(video_id):
        return None
    try:
        data = thumb_path(cfg, video_id).read_bytes()
    except OSError:
        return None
    return checked_jpeg(data)


def suggestion(gate_said: Gate | None, query: str) -> dict[str, Any] | None:
    """The gate as ``/api/search``'s ``youtube`` gives it to the page: None, or its ``state``, the ``query`` and its
    ``key``, and, ``found``, the ``videos`` (each ``id``, ``title``, ``channel``, ``duration``, ``url``, and ``thumb``:
    the address caracole serve sends its thumbnail at, or None)."""
    if gate_said is None:
        return None
    said: dict[str, Any] = {"state": gate_said.state, "query": query, "key": gate_said.key}
    if gate_said.state == "found":
        said["videos"] = [{"id": v.get("id"), "title": v.get("title") or "", "channel": v.get("channel") or "",
                           "duration": v.get("duration"), "url": v.get("url"),
                           "thumb": THUMB_ROUTE.format(id=v.get("id")) if v.get("thumb") else None}
                          for v in videos_of(gate_said.asked)]
    if gate_said.why:
        said["why"] = gate_said.why
    return said
