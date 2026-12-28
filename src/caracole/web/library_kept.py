"""caracole serve's library page, its data kept between requests and built again only once something it reads changed.

The page's data but its ``server`` member (library_page.py ``page_data``: every song's card, the songbooks, the
sites) costs a second or more on a library of 2,000 songs, and is the same from one request to the next until the
library changes. So the route (library_routes.py ``library``) keeps it, as JSON text member by member (``Kept``,
``inline.json_text``), and writes each page around it with the request's own ``server`` member put in where it goes,
before ``songbooks`` (``payload``): the requests of now, never those of the request that built it; byte for byte the
page built afresh at the moment the data was.

It is built again when its ``fingerprint`` moved, taken before anything the data is built from is read
(library_routes.py takes it first, before overrides.toml and the songs' review state; a write after it is read by the
build or not, and builds the next page again):

| A write                                                          | Its signal                                       |
|------------------------------------------------------------------|--------------------------------------------------|
| a command writes the database (a queued request, the nightly     | caracole.sqlite's identity, size and mtime, and  |
| run, a terminal's caracole, a phone's push taken)                | its ``-wal``'s (an empty one is none)            |
| a request of serve's own queue ends                              | ``JobQueue.ended``                               |
| a file appears in, leaves or replaces one in a song's folder     | each song folder's identity and mtime            |
| (a render, Syncthing, the inbox)                                 |                                                  |
| overrides.toml or songbooks.toml edited                          | their identity, size and mtime                   |
| a songbook's folder written                                      | each ``_songbooks/<folder>``'s identity and mtime|
| an icon fetched                                                  | the icons folder's mtime                         |
| time passes (the buy list's ages, the Sites tab's days)          | ``KEPT_SECONDS``: kept 5 minutes at most         |
| a song's own audio file appears or goes in Music/ (by hand),     | none: ``KEPT_SECONDS``                           |
| the card's ``recording.here``                                    |                                                  |
| yt-dlp or the model files appear or go (an install, a package    | none: ``KEPT_SECONDS``                           |
| changed): ``youtube_fetch.route_problem``, the cards' YouTube    |                                                  |
| offers                                                           |                                                  |

Missed for those 5 minutes at most: a file edited in place inside a folder whose mtime doesn't move (a sheet.json
written over by hand), a purchase's audio file added or deleted in Music/ (``recording.here``, its ``is_file``), and
whether this caracole can make a sheet from a YouTube video (``route_problem``: yt-dlp, the auto-chords packages or
the model files installed or gone). SQLite's ``-wal`` is made anew, empty, by each connection that opens a database
no other holds and is deleted as the last one closes, as caracole serve's own requests do: an empty one holds no
write and counts as none, so the server's own reads move nothing, but in one case: when another caracole (a queued
command, the nightly run) closes its connection while one of serve's is still open, its ``-wal`` stays with its
frames, and serve's close, then the last, checkpoints them into caracole.sqlite (its mtime, maybe its size) and
deletes the ``-wal``. The fingerprint then moves a second time with nothing new: one more build, and a page served
between the two moves reloads once more at its next showing. Rare (the two closes must overlap) and bounded.

The page says a token of the fingerprint it was served under and the queue's change count (``page_token``, its
``server.page``), as ``/jobs.json?page=1`` says the token of now (jobs_routes.py): a page the browser shows again from
its HTTP cache with no request (a Back once its back/forward cache let it go: the page is sent ``private, no-cache``,
library_routes.py) can tell it is behind, and be asked again.

One build at a time (``KeptLibrary``): a request that comes while another builds waits for it, and takes its page
when its fingerprint is the same. Nothing is written: the page is in memory, and gone with the process. The standard
library alone.
"""

from __future__ import annotations

import hashlib
import os
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from caracole.inline import json_members, json_text

if TYPE_CHECKING:
    from caracole.config import Config
    from caracole.page_log import PageBuild

KEPT_SECONDS = 300  # the kept data is used this long at most, whatever its fingerprint says


def fingerprint(cfg: Config, ended: int) -> tuple:
    """What the page's data is read from, as it is now: a tuple of named parts, equal only while none of them moved
    (the module's table). ``ended``: the queue's requests ended (``JobQueue.ended``). A few thousand ``lstat`` calls,
    no file read."""
    from caracole.icons import FOLDER as ICONS  # in cache_dir
    from caracole.songbook import FOLDER as SONGBOOKS, songbooks_file  # in the library

    db = cfg.db_path
    wal = _identity(db.with_name(db.name + "-wal"))
    library = cfg.library_dir
    return (
        ("database", (_identity(db), wal if wal is not None and wal[1] else None)),
        ("overrides", _identity(cfg.overrides_file)),
        ("songbooks", _identity(songbooks_file(library))),
        ("folders", _song_folders(library, SONGBOOKS)),
        ("songbook folders", tuple(_folders(library / SONGBOOKS))),
        ("icons", _identity(cfg.cache_dir / ICONS)),
        ("ended", ended),
    )


def page_token(fingerprint: tuple, changes: int) -> str:
    """The library page's token (its ``server.page``, and ``/jobs.json?page=1``'s ``page``): the first 16 hex digits
    of the SHA-256 of ``repr((fingerprint, changes))``, ``changes`` the queue's (``JobQueue.changes``: a request queued,
    started, ended or cancelled). Equal while neither moved; it says nothing of the library, only whether it moved."""
    return hashlib.sha256(repr((fingerprint, changes)).encode("utf-8")).hexdigest()[:16]


def _identity(path: Path) -> tuple[int, int, int] | None:
    """A file's or folder's inode, size and modification time (ns), of a link itself; None where there is none."""
    try:
        st = os.stat(path, follow_symlinks=False)
    except (OSError, ValueError):
        return None
    return st.st_ino, st.st_size, st.st_mtime_ns


def _folders(path: Path) -> list[tuple[str, int, int]]:
    """Each folder in ``path`` (no link followed), by name, with its inode and modification time; none where
    ``path`` can't be listed."""
    found = []
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        st = entry.stat(follow_symlinks=False)
                        found.append((entry.name, st.st_ino, st.st_mtime_ns))
                except OSError:  # gone as it was listed
                    continue
    except OSError:
        return []
    found.sort()
    return found


def _song_folders(library: Path, songbooks: str) -> tuple[tuple[str, str, int, int], ...]:
    """Every song's folder, ``library/<artist>/<title>`` (library.py ``song_folder``): each folder two deep but under
    ``songbooks``, the songbooks' folder (a part of its own), with its inode and modification time."""
    return tuple((artist, *title) for artist, _, _ in _folders(library) if artist != songbooks
                 for title in _folders(library / artist))


@dataclass(frozen=True)
class Kept:
    """The page's data as built once: under its ``fingerprint``, ``at`` the clock's time it was begun, its
    ``members`` (name, JSON text) in the page's order, ``server`` left out, and what its log line said it held
    (page_log.py: ``songs``, ``held``)."""

    fingerprint: tuple
    at: float
    members: tuple[tuple[str, str], ...]
    songs: int
    held: str


class KeptLibrary:
    """The library page's data, kept between requests (``kept``); ``clock`` in seconds, monotonic."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._kept: Kept | None = None

    def kept(self, fingerprint: tuple, build: Callable[[], dict[str, Any]], note: PageBuild) -> Kept:
        """The data kept, when it was kept under ``fingerprint`` less than ``KEPT_SECONDS`` ago (``note`` told so:
        ``PageBuild.reused``), else ``build``'s, kept (``build`` gives ``note`` what it holds, as
        ``library_page.page_data`` does). One build at a time: a request that comes during one waits for it. A build
        that fails keeps nothing."""
        with self._lock:
            kept = self._kept
            if kept is not None and kept.fingerprint == fingerprint and self._clock() - kept.at <= KEPT_SECONDS:
                note.reused(kept)
                return kept
            self._kept = None
            at = self._clock()
            data = build()
            kept = Kept(fingerprint, at, tuple((name, json_text(value)) for name, value in data.items()),
                        note.songs, note.held)
            self._kept = kept
            return kept

    def forget(self) -> None:
        """Drop the data kept: the next request builds it."""
        with self._lock:
            self._kept = None


def payload(kept: Kept, server: Mapping[str, Any]) -> str:
    """The page's data as JSON (``library_page.assemble_page`` takes it so): the kept members, with ``server`` put
    where the page has it, before ``songbooks`` (``library_page.with_server``)."""
    members: list[tuple[str, str]] = []
    for name, text in kept.members:
        if name == "songbooks":
            members.append(("server", json_text(server)))
        members.append((name, text))
    return json_members(members)
