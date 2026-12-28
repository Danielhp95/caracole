"""A song's recording on its sheet: what caracole serve puts in the empty place of a sheet's page as it sends the page.

The page caracole wrote holds ``viewer/page.py``'s ``RECORDING_PLACE``, the block ``recording``, ``null``. ``filled``
gives the page's bytes with the song's own recording there (the one audio its record names, ``songs.audio_path``: a
purchase, a file you gave, a video's sound), for viewer/player.js to play and to follow; the page itself, unchanged,
where the song has none that is there and that a browser plays (``audio_store.AUDIO_TYPES``), for a page an older
caracole wrote, and where anything here fails (logged): a page is always sent. Nothing is written, and nothing of it
is ever in the library. The app's copy asks for the page as written (app.py ``as=written``, offline_routes.py).

The block (``recording_of``)::

    {"src": "/audio/song?song=12&key=…", "type": "audio/mpeg", "name": "Shenandoah (live)", "seconds": 221.4,
     "beats": …, "bars": …, "chords": …, "lines": …, "marks": …,      as web/follow.py ``following`` says them
     "makes": "/#song=12&open=1"}                                     in the beats' place where there are none

- **The address** carries a ``key`` (``key_of``): a sheet runs in a sandbox, an origin of its own, so its request for
  the audio is another site's to the server, with no cookie and no referrer. Only a page this server sent knows the
  key, an HMAC of the song, its file's path, time and size under a secret made as the server starts
  (``WebApp.secret``); it is void once the file is another, so no page lights one recording's beats over another.
- **What was heard in this very audio, or nothing** (``_heard_in``): the song's auto version keeps what the models
  heard, also after a human sheet retired the auto sheet, with the SHA-256 of the file it was heard in
  (``raw["audio_sha16"]``), which must be this file's, whoever heard it. A record older than that is this caracole's
  own while the song's ``autochords_mtime`` is still the file's time.
- **The lines' times** (``_shift``): the song's timed lyrics are of a record of their own, so they are used only as
  the hearing placed them (``raw["lyrics_shift"]``) while they are the lyrics it was laid over, or where that record is
  as long as the recording (``SYNC_TOLERANCE_S``, the rule the auto sheet trusts them by). An auto sheet's page is
  timed by its own hearing alone.
- ``makes``: the song's card, where its auto chords are made, or null where this caracole makes none.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import sqlite3
import stat
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from caracole.songs import Song
    from caracole.web.app import WebApp

log = logging.getLogger(__name__)


def filled(app: WebApp, conn: sqlite3.Connection, parts: tuple[str, ...], page: bytes) -> bytes:
    """The sheet's page at ``parts`` in the library, ``page`` as caracole wrote it, with its song's recording in its
    place (the module's docstring), or ``page`` itself."""
    from caracole.inline import json_block
    from caracole.viewer.page import RECORDING_PLACE

    place = RECORDING_PLACE.encode("utf-8")
    if page.count(place) != 1:
        return page
    try:
        song = _song_of(conn, parts, page)
        block = recording_of(app, conn, song, parts[-1], page) if song is not None else None
    except Exception:  # noqa: BLE001 - the recording is an extra: the sheet is sent whatever is wrong with it
        log.exception("%s: its recording can't be put in its page", "/".join(parts))
        return page
    return page if block is None else page.replace(place, json_block("recording", block).encode("utf-8"))


def _song_of(conn: sqlite3.Connection, parts: tuple[str, ...], page: bytes) -> Song | None:
    """The song caracole wrote this very page for (two songs may share a folder)."""
    from caracole.library import songs_in_folder
    from caracole.render import written_file

    *folder, name = parts
    wrote = (hashlib.sha256(page).hexdigest(), len(page))
    return next((s for s in songs_in_folder(conn, tuple(folder)) if written_file(conn, s.id, name) == wrote), None)


def recording_of(app: WebApp, conn: sqlite3.Connection, song: Song, name: str, page: bytes) -> dict[str, Any] | None:
    """What the page ``name`` of ``song`` is given (the module's docstring), or None for a song with nothing to play."""
    from caracole.audio_store import AUDIO_TYPES
    from caracole.render import AUTO_OUTPUTS, _shift_of, _timed_lyrics, _transcript_timed
    from caracole.versions import auto_version_of
    from caracole.web.follow import drawn_of, following
    from caracole.youtube_fetch import autochords_problem

    path, found = playable(song)
    if path is None or found is None:
        return None
    version = auto_version_of(conn, song.id)
    raw = version.raw if version is not None and isinstance(version.raw, Mapping) else {}
    heard = _heard_in(conn, song, raw, path, found)
    seconds = heard.duration if heard is not None and heard.duration else _length(str(path), found.st_mtime_ns)
    auto = name == AUTO_OUTPUTS[2]
    timed: Sequence[Sequence] = _timed_lyrics(song)
    if auto:
        written = _transcript_timed(raw)
        timed, shift = timed if written is None else written, _shift_of(raw) if heard is not None else None
    else:
        shift = _shift(song, raw if heard is not None else {}, seconds)
    block: dict[str, Any] = {
        "src": f"/audio/song?song={song.id}&key={key_of(app.secret, song, path, found)}",
        "type": AUDIO_TYPES[path.suffix.lower()], "name": _name(conn, song, path), "seconds": seconds}
    drawn = drawn_of(page)
    if drawn is not None:
        block |= following(drawn, heard, timed, shift, auto=auto)
    if "beats" not in block:
        block["makes"] = f"/#song={song.id}&open=1" if autochords_problem(app.cfg) is None else None
    return block


def playable(song: Song) -> tuple[Path, os.stat_result] | tuple[None, None]:
    """The song's recording and what the disk says of it now; none for a song with none, for one whose file is gone,
    and for a kind of file no browser plays (an AIFF)."""
    from caracole.audio_store import AUDIO_TYPES

    path = Path(song.audio_path) if song.audio_path else None
    if path is None or path.suffix.lower() not in AUDIO_TYPES:
        return None, None
    try:
        found = path.stat()
    except OSError:
        return None, None
    return (path, found) if stat.S_ISREG(found.st_mode) else (None, None)


def key_of(secret: bytes, song: Song, path: Path, found: os.stat_result) -> str:
    """The key of the recording's address: no page knows it but one this server sent, and it is another once the
    song's file is (its path, its time or its size)."""
    said = "\0".join((str(song.id), str(path), str(found.st_mtime_ns), str(found.st_size)))
    return hmac.new(secret, said.encode("utf-8", "surrogateescape"), hashlib.sha256).hexdigest()


def _name(conn: sqlite3.Connection, song: Song, path: Path) -> str:
    """What the recording is called: a video by its title, a file by the name it was given under, else its own."""
    from caracole.audio_store import given_name
    from caracole.youtube_fetch import load_record

    record = load_record(conn, song.id)
    if record.video is not None and record.audio == song.audio_path:
        return record.video.title or record.video.url
    return given_name(conn, song) or path.name


def _heard_in(conn: sqlite3.Connection, song: Song, raw: Mapping[str, Any], path: Path, found: os.stat_result):
    """What the models heard in the recording (``Heard``), as the song's auto version keeps it (``raw``), or None for
    nothing kept, or kept of other audio (the module's docstring)."""
    from caracole.audio_store import given_sha16
    from caracole.autochords.sheet import heard_of, made_by_another
    from caracole.peer_sync import own_id

    named = raw.get("audio_sha16")
    if isinstance(named, str) and named:
        same = named == (given_sha16(str(path)) or _sha16(str(path), found.st_mtime_ns, found.st_size))
    else:
        same = (song.autochords_mtime is not None and song.autochords_mtime == song.audio_mtime == found.st_mtime
                and not made_by_another(raw, own_id(conn)))
    return heard_of(raw) if same else None


@lru_cache(maxsize=512)
def _sha16(path: str, mtime_ns: int, size: int) -> str:
    """The first 16 hex digits of a recording's SHA-256, read once while its time and size are these."""
    from caracole.autochords.audio import sha16

    return sha16(path)


@lru_cache(maxsize=512)
def _length(path: str, mtime_ns: int) -> float | None:
    """A recording's length in seconds, read once while its time is this; None for one that names none."""
    from caracole.music import read_audio

    return read_audio(Path(path)).duration_s


def _shift(song: Song, raw: Mapping[str, Any], seconds: float | None) -> float | None:
    """The seconds the song's timed lyrics are to be moved to the recording's clock, or None where they aren't known to
    be of it. ``raw``: the auto version heard in the recording, {} for none; ``seconds``, the recording's length."""
    from caracole.autochords.sheet import SYNC_TOLERANCE_S, sung_lyrics, synced_key
    from caracole.render import _shift_of

    if (raw.get("lyrics") == "synced" and raw.get("lyrics_source") != "transcript"
            and raw.get("synced_lyrics") is not None and raw["synced_lyrics"] == synced_key(song)):
        return _shift_of(raw)
    try:
        lyrics = sung_lyrics(song)
    except (TypeError, ValueError):
        return None
    if lyrics is None or lyrics.duration is None or seconds is None:
        return None
    return 0.0 if abs(seconds - lyrics.duration) <= SYNC_TOLERANCE_S else None
