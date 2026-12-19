"""The library page's Songbooks tab: each songbook of songbooks.toml as data, in index.html
(library_page.py, the page's ``songbooks``) and in caracole serve's ``/jobs.json``, which gives it again
once a songbook's change is over (web/jobs_routes.py), for the page's script to draw the tab again.

library_assets/songbooks.js draws it, with songbooks.css: on the left the songbooks as lines (their
names, how many songs, how many still without a sheet, when caracole last made their files), on the right
the songbook opened as a set list, each song with where the songbook plays it (``songbook.plays_in``).
Every text is data, which the script puts in the page with ``textContent``.

``songbooks_data`` gives:

- ``books``: each songbook, in songbooks.toml's order: its ``name``; ``songs``, how many; ``missing``, how
  many have no sheet in it (not in the library, or no sheet yet); ``changed``, the day (UTC) caracole last
  wrote one of its files, None before it made any; ``files``, those it made, as links relative to
  index.html, percent-encoded (``label``: "PDF", "Phone page", "ChordPro", in that order; of the files a caracole
  makes, its ``files`` argument: the computer's ``FILES``, the phone's its page alone); and ``set``, its
  songs in order, each with its place (``n``), its entry as songbooks.toml writes it (``entry``, which the
  forms name it by), its identity ``key`` (its song's, else its entry's: what the page knows a search's
  result in it by), its ``title`` and ``artist``, its song's ``id`` (None for one not in the library),
  ``missing`` (why it has no sheet in it, else None), ``get`` (a lookup could get its sheet now:
  ``songbook.songs_to_get``), ``plays`` (where the songbook plays it, in words, "G Dorian", "E Minor, capo 2", "A
  Major, piano"; None without a sheet), ``own`` (no setting of its own here: it follows the song's own version),
  ``at`` (where it plays, for the setting's menus: the key's ``tonic`` as a pitch class, its ``mode``, both None
  for a sheet with no key caracole can read, and its ``capo``, as the instrument it is played on has them: on one
  with no capo the key it sounds in and no capo; ``sounds``, the tonic it sounds in, which the menus take for the
  key once an instrument with no capo is chosen; ``inst``, that instrument's id; None without a sheet), ``home``
  (with a setting of its own here, where it would play without it, the song's own version: its ``plays`` and its
  ``at``; None for a song with none, whose own those are already, or without a sheet), ``href`` (its sheet, as
  its line in the library opens it; None without one) and ``guitar``, its Guitar Pro mark (``_Guitar``): a
  Guitar Pro or Power Tab file caracole keeps for the song (``inbox.guitar_files``, still in its folder),
  ``{"kind": "file", "href", "download", "page"}``, its link relative to index.html, percent-encoded, the name
  it downloads under (download_names.py) and caracole serve's Guitar Pro page of it (``library_page.guitar_pages``;
  None for a Power Tab file, which alphaTab can't read), one the browser shows first; else None. The songbook's
  files never show it: it is the tab's, a set list's as a playlist's;
- ``error``: why songbooks.toml can't be read (then no songbooks), else None;
- ``fileLabels``: the labels of a songbook's files, in their order, which the tab shows a songbook Select is making
  with before they are made; never the Traditional PDF's (``TRADITIONAL``), which only a songbook with Chinese gets, so
  that most songbooks keep the row they were drawn with once made;
- ``keys``, ``modes``, ``capoMax`` and ``instruments``: what a setting's menus offer: each pitch class's name as
  chord sheets write it most (``theory.spelling``), the modes with the viewer's names ("Major", "Dorian"...), the
  highest capo (``songbook.CAPO_MAX``), and the viewer's instruments, each ``[id, name, capo]``, whether it takes
  a capo (``instruments.INSTRUMENTS``), and for one that comes in several (a whistle) its variants after them,
  ``[[id, name], …]`` ("in C"), and its default's id; a song's ``at`` names the variant its setting names
  (``variant``, "" for none: the player's own) where its instrument has any. A key or a mode a song plays in is the theory's to work out
  (viewer/theory.py, viewer/version.py): the page only shows the names it is given.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import stat
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from caracole.config import Config
from caracole.overrides import Overrides

if TYPE_CHECKING:
    from caracole.inbox import GuitarFile
    from caracole.songbook import Entry
    from caracole.songs import Song

log = logging.getLogger(__name__)

# A songbook's files, as its tab links them: the PDF, the page for the phone, the ChordPro file. The phone makes
# the page alone (its ``files``: ``[("songbook.html", "Phone page")]``), never chordpro's PDF or .cho.
TRADITIONAL = "songbook (Traditional).pdf"  # a songbook with a Chinese song's alone
FILES = (("songbook.pdf", "PDF"), (TRADITIONAL, "PDF, Traditional"), ("songbook.html", "Phone page"),
         ("songbook.cho", "ChordPro"))


def songbooks_data(conn: sqlite3.Connection, cfg: Config, overrides: Overrides, *,
                   files: Sequence[tuple[str, str]] = FILES) -> dict[str, Any]:
    """The songbooks as the Songbooks tab draws them (see the module's docstring). A songbooks.toml that can't
    be read is said (``error``), and costs the rest of the page nothing. ``files`` are the songbook's files a caracole
    makes, each ``(name, label)`` in the order the tab links them (the computer's, ``FILES``): its ``files``, those of
    them in the folder, and ``fileLabels``, their labels."""
    from caracole.songbook import CAPO_MAX, SongbookError, load_songbooks, songbooks_file
    from caracole.viewer.instruments import INSTRUMENTS
    from caracole.viewer.theory import MODES, spelling
    from caracole.viewer.version import MODE_NAMES

    shared: dict[str, Any] = {"keys": spelling(None), "modes": [[m, MODE_NAMES[m]] for m in MODES],
                              "capoMax": CAPO_MAX, "instruments": [_instrument_row(i) for i in INSTRUMENTS],
                              "fileLabels": [label for name, label in files if name != TRADITIONAL]}
    try:
        books = load_songbooks(songbooks_file(cfg.library_dir))
    except SongbookError as e:
        return {"books": [], "error": f"songbooks.toml can't be read: {e}. Fix it and the songbooks return; "
                                      "each keeps its files meanwhile.", **shared}
    guitar = _Guitar.read(conn) if books else _Guitar({}, {})
    return {"books": [_book(conn, cfg, overrides, book, guitar, files) for book in books], "error": None, **shared}


def _book(conn: sqlite3.Connection, cfg: Config, overrides: Overrides, book: Any, guitar: _Guitar,
          files: Sequence[tuple[str, str]] = FILES) -> dict[str, Any]:
    from caracole.library_page import sheet_href  # which imports this module
    from caracole.songbook import FOLDER, entry_keys, songbook_entries, songs_to_get

    entries = songbook_entries(conn, cfg.library_dir, overrides, book)
    getting = {song.id for song in songs_to_get(entries, overrides)}
    folder = cfg.library_dir / FOLDER / book.folder
    made = _made(folder, files)
    base = f"{FOLDER}/{quote(book.folder, safe='')}"
    songs = []
    for n, e in enumerate(entries, start=1):
        plays, at = _plays(e)
        songs.append({
            "n": n, "entry": e.text, "key": e.song.key if e.song is not None else min(entry_keys(e.text), default=""),
            "title": e.title, "artist": e.artist,
            "id": e.song.id if e.song is not None else None, "missing": e.missing,
            "get": e.song is not None and e.song.id in getting, "plays": plays, "own": not e.setting,
            "at": at, "home": _home(e), "href": sheet_href(cfg.library_dir, e.song) if e.song is not None and e.cho else None,
            "guitar": guitar.mark(cfg.library_dir, e.song) if e.song is not None else None,
        })
    newest = max(made.values(), default=None)
    return {
        "name": book.name, "songs": len(entries), "missing": sum(1 for e in entries if e.missing),
        "changed": datetime.fromtimestamp(newest, UTC).strftime("%Y-%m-%d") if newest is not None else None,
        "files": [{"name": name, "label": label, "href": f"{base}/{quote(name)}"}
                  for name, label in files if name in made],
        "set": songs,
    }


@dataclass(frozen=True)
class _Guitar:
    """What caracole keeps of Guitar Pro for the songs, read once for every songbook: the files
    (``inbox.guitar_files``), by song, in their order, and caracole serve's Guitar Pro page of each it shows, by
    song and name (``library_page.guitar_pages``)."""

    files: dict[int, list[GuitarFile]]
    pages: dict[int, dict[str, str]]

    @classmethod
    def read(cls, conn: sqlite3.Connection) -> _Guitar:
        from caracole.inbox import guitar_files
        from caracole.library_page import guitar_pages

        files: dict[int, list[GuitarFile]] = {}
        for f in guitar_files(conn):
            files.setdefault(f.song_id, []).append(f)
        return cls(files, guitar_pages(conn))

    def mark(self, library_dir: Path, song: Song) -> dict[str, Any] | None:
        """The song's Guitar Pro mark, as the module's docstring says: a file it keeps that is still in the library
        (a regular file, no link followed), one caracole serve shows first; else None."""
        from caracole.download_names import download_name
        from caracole.normalize import clean_title

        kept = [f for f in self.files.get(song.id, []) if _regular(library_dir / f.path)]
        shown = self.pages.get(song.id, {})
        if kept:
            f = next((f for f in kept if f.name in shown), kept[0])
            download = download_name(song.artist, clean_title(song.title), f.name)
            return {"kind": "file", "href": quote(f.path), "download": download, "page": shown.get(f.name)}
        return None


def _regular(path: Path) -> bool:
    """Whether ``path`` is a regular file (no link followed)."""
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def _made(folder: Any, files: Sequence[tuple[str, str]] = FILES) -> dict[str, float]:
    """The songbook's files of ``files`` there are, regular files alone (no link followed), each with when it was
    written."""
    found = {}
    for name, _ in files:
        try:
            info = os.lstat(folder / name)
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            found[name] = info.st_mtime
    return found


def _instrument_row(inst) -> list[Any]:
    """An instrument as the tab's menus offer it: ``[id, name, whether it takes a capo]``, and for one that comes in
    several its variants, each ``[id, name]`` ("in C"), then its default's id."""
    row: list[Any] = [inst.id, inst.name, inst.capo]
    if inst.variants:
        row += [[[v.id, v.name] for v in inst.variants], inst.variant]
    return row


def _home(entry: Entry) -> dict[str, Any] | None:
    """Where a song with a setting of its own here would play without it, its ``plays`` and its ``at``; None for one
    with no setting, or no sheet."""
    if not entry.setting or entry.cho is None:
        return None
    plays, at = _plays(replace(entry, version=entry.own, transpose=entry.own.t, setting=None))
    return {"plays": plays, "at": at}


def _plays(entry: Entry) -> tuple[str | None, dict[str, Any] | None]:
    """Where the songbook plays the song (``songbook.plays_in``, in words), and for the setting's menus the key of
    the shapes played (a pitch class and a mode, None for a sheet with no key), the capo, the tonic it sounds in
    and the instrument it is played on, with its variant for one that comes in several ("" where none is named: the
    player's own); None for a song without a sheet, or one the viewer's code can't read (a bug, logged with its
    traceback)."""
    from caracole.songbook import where_played
    from caracole.viewer.instruments import variant_of
    from caracole.viewer.version import played_on

    label, played = where_played(entry)
    if played is None:
        return label, None
    key, capo = played
    inst = played_on(entry.version)
    at = {"tonic": key.tonic if key else None, "mode": key.mode if key else None, "capo": capo,
          "sounds": (key.tonic + capo) % 12 if key else None, "inst": inst.id}
    if inst.variants:  # the one the setting names, "" for none: the player's own (the menu's Default)
        chosen = variant_of(inst, entry.version.variant) if entry.version.variant is not None else None
        at["variant"] = chosen.id if chosen is not None else ""
    return label, at
