"""keys.py's memo: a sheet's key kept by what it is read from (its version's word, its file's identity), so that a
library page asks each sheet once; the same answer as a fresh estimate."""

from __future__ import annotations

import errno
import json
import os

import pytest

from caracole import keys
from caracole.keys import SongKey, forget_memo, song_key
from caracole.library import song_dir, write_atomic
from caracole.versions import upsert_version

from conftest import add_song
from test_keys import keep_auto_sheet, keep_sheet

A_OVER_AM_G_F_E = "[Verse]\n[ch]Am[/ch]  [ch]G[/ch]  [ch]F[/ch]  [ch]E[/ch]\nWords go here\n" * 4


@pytest.fixture(autouse=True)
def fresh_memo():
    forget_memo()
    yield
    forget_memo()


def counting(monkeypatch, name):
    """Count the calls to keys.``name``; the returned function says how many so far."""
    calls = []
    real = getattr(keys, name)

    def counted(*args, **kwargs):
        calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(keys, name, counted)
    return lambda: len(calls)


def a_song_in_a(conn, cfg, artist="Soda Stereo", title="De Música Ligera"):
    s = add_song(conn, artist, title)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "A"}, content=A_OVER_AM_G_F_E)
    return s


def rewrite_sheet_json(cfg, song, chords):
    """sheet.json written again as a synced device or the fetch writes it: a new file (write_atomic), a new inode."""
    path = song_dir(cfg.library_dir, song) / "sheet.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["content"] = "[Verse]\n" + "  ".join(f"[ch]{c}[/ch]" for c in chords) + "\nWords go here\n"
    write_atomic(path, json.dumps(doc).encode())


def test_a_sheets_key_is_estimated_once_until_its_sheet_changes(conn, cfg, monkeypatch):
    calls = counting(monkeypatch, "sheet_key")
    s = a_song_in_a(conn, cfg)
    first = song_key(conn, cfg.library_dir, s)
    assert first == SongKey("A minor", "tab")
    assert song_key(conn, cfg.library_dir, s) == first and calls() == 1
    rewrite_sheet_json(cfg, s, chords=("A", "D", "E"))  # the tab's "A" read with chords that say A major
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab") and calls() == 2


def sheet_json_of(chords, length):
    """sheet.json's bytes with ``chords`` in its markup, padded to ``length`` bytes (a member no reader reads)."""
    doc = {"version": {"tonality_name": "A"}, "content": "[Verse]\n" + "  ".join(f"[ch]{c}[/ch]" for c in chords)
           + "\nWords go here\n" * 4, "url": "https://example.invalid/85053", "pad": ""}
    data = json.dumps(doc).encode()
    assert len(data) <= length
    doc["pad"] = " " * (length - len(data))
    return json.dumps(doc).encode()


@pytest.mark.parametrize("part", ["size", "time", "inode"])
def test_a_sheet_whose_identity_changes_in_one_part_alone_is_read_again(conn, cfg, monkeypatch, part):
    # One part of sheet.json's identity moves, the two others as they were: each alone names another reading.
    calls = counting(monkeypatch, "sheet_key")
    s = a_song_in_a(conn, cfg)
    path = song_dir(cfg.library_dir, s) / "sheet.json"
    before = os.stat(path)
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab") and calls() == 1
    major = ("A", "D", "E", "A")  # chords that say A major
    if part == "size":  # written in place, one byte longer, its time put back
        path.write_bytes(sheet_json_of(major, before.st_size + 1))
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    elif part == "time":  # written in place at the same size, a second later
        path.write_bytes(sheet_json_of(major, before.st_size))
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000_000))
    else:  # replaced by another file of the same size, its time put back
        write_atomic(path, sheet_json_of(major, before.st_size))
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    after = os.stat(path)
    moved = {name for name, a, b in (("size", before.st_size, after.st_size),
                                     ("time", before.st_mtime_ns, after.st_mtime_ns),
                                     ("inode", before.st_ino, after.st_ino)) if a != b}
    assert moved == {part}
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab") and calls() == 2


def test_a_key_read_while_its_sheet_json_was_missing_is_never_kept(conn, cfg, monkeypatch):
    # No identity, no name for what was read: each asking reads again, until the file is back.
    calls = counting(monkeypatch, "sheet_key")
    s = a_song_in_a(conn, cfg)
    path = song_dir(cfg.library_dir, s) / "sheet.json"
    saved = path.read_bytes()
    os.remove(path)
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab")  # the tab's word, no chords to read it by
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab") and calls() == 2
    write_atomic(path, saved)  # back, as a sync brings it
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab") and calls() == 3
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab") and calls() == 3


def failing_once(monkeypatch, name):
    """keys.``name`` raising an I/O error the first time it is called, then itself."""
    real = getattr(keys, name)
    failed = []

    def once(*args, **kwargs):
        if not failed:
            failed.append(args)
            raise OSError(errno.EIO, "Input/output error")
        return real(*args, **kwargs)

    monkeypatch.setattr(keys, name, once)
    return failed


def test_a_key_whose_sheet_json_couldnt_be_read_is_never_kept(conn, cfg, monkeypatch):
    calls = counting(monkeypatch, "sheet_key")
    s = a_song_in_a(conn, cfg)
    failed = failing_once(monkeypatch, "read_json")
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab") and failed
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab") and calls() == 2
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab") and calls() == 2


def test_a_link_in_place_of_sheet_json_is_kept_as_read(conn, cfg, monkeypatch):
    # A link is never followed: what it gives (no markup) is a function of the link's own identity, kept.
    calls = counting(monkeypatch, "sheet_key")
    s = a_song_in_a(conn, cfg)
    path = song_dir(cfg.library_dir, s) / "sheet.json"
    os.replace(path, path.with_name("elsewhere.json"))
    os.symlink("elsewhere.json", path)
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab")
    assert song_key(conn, cfg.library_dir, s) == SongKey("A", "tab") and calls() == 1


def test_an_auto_sheet_missing_or_unreadable_when_read_is_never_kept(conn, cfg, monkeypatch):
    reads = counting(monkeypatch, "_text")
    s = add_song(conn)
    keep_auto_sheet(conn, cfg, s)
    path = song_dir(cfg.library_dir, s) / "sheet (auto).txt"
    saved = path.read_bytes()
    os.remove(path)
    assert song_key(conn, cfg.library_dir, s) is None
    assert song_key(conn, cfg.library_dir, s) is None and reads() == 2
    write_atomic(path, saved)
    failed = failing_once(monkeypatch, "read_regular")
    assert song_key(conn, cfg.library_dir, s) is None and failed and reads() == 3
    assert song_key(conn, cfg.library_dir, s) == SongKey("E minor", "audio") and reads() == 4
    assert song_key(conn, cfg.library_dir, s) == SongKey("E minor", "audio") and reads() == 4


def test_a_new_tonality_is_estimated_again(conn, cfg, monkeypatch):
    calls = counting(monkeypatch, "sheet_key")
    s = a_song_in_a(conn, cfg)
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab")
    upsert_version(conn, provider="ug", tab_id="85053", song_id=s.id, slot="sheet", kind="chords", rating=4.5,
                   votes=10, version=1, label=None, url="https://example.invalid/85053", raw={"tonality_name": "D"},
                   now="2026-10-19T00:00:00Z")
    assert song_key(conn, cfg.library_dir, s) == SongKey("D", "tab")
    assert calls() == 2


def test_an_auto_sheets_estimate_is_kept_by_its_file(conn, cfg, monkeypatch):
    calls = counting(monkeypatch, "estimate_key")
    s = add_song(conn)
    keep_auto_sheet(conn, cfg, s)
    assert song_key(conn, cfg.library_dir, s) == SongKey("E minor", "audio")
    assert song_key(conn, cfg.library_dir, s) == SongKey("E minor", "audio") and calls() == 1
    write_atomic(song_dir(cfg.library_dir, s) / "sheet (auto).txt",
                 b"auto-generated, unverified\n\n| [ch]C[/ch] | [ch]F[/ch] | [ch]G[/ch] | [ch]C[/ch] |\n")
    assert song_key(conn, cfg.library_dir, s) == SongKey("C", "audio") and calls() == 2


def test_the_memo_keeps_at_most_its_size(conn, cfg, monkeypatch):
    monkeypatch.setattr(keys, "MEMO_SIZE", 2)
    calls = counting(monkeypatch, "sheet_key")
    songs = [a_song_in_a(conn, cfg, "Artist", f"Song {n}") for n in range(3)]
    for s in songs:
        song_key(conn, cfg.library_dir, s)
    assert calls() == 3
    song_key(conn, cfg.library_dir, songs[2])  # kept
    assert calls() == 3
    song_key(conn, cfg.library_dir, songs[0])  # the oldest, dropped
    assert calls() == 4


def test_the_memo_answers_as_a_fresh_estimate(tmp_path):
    # Every part of what a key is kept under moves for one song between two passes: the memo, kept from the first,
    # answers the second as fresh estimates do, so a part left out of the name would answer what was.
    from caracole import db
    from caracole.keys import sheet_keys
    from caracole.library import keep_file
    from caracole.songs import list_songs
    from caracole.versions import get_version
    from helpers.big_library import build
    from helpers.e2e_library import Computer, chart

    build(tmp_path / "big", songs=60)  # the fewest the library's shape allows
    cfg = Computer(tmp_path / "big").cfg()
    conn = db.connect(cfg.db_path)

    def fresh_pass():
        answers = []
        for s in songs:
            forget_memo()
            answers.append(sheet_keys(conn, cfg.library_dir, s))
        forget_memo()
        return answers

    try:
        songs = list_songs(conn)
        human = {s.id: next(f for f in keys.kept_files(conn, s.id) if f.name == "sheet.txt") for s in songs}
        raw = {s.id: get_version(conn, human[s.id].version_id).raw for s in songs}
        # Four songs whose tab names an "E" its chords (Am G C D) read as E minor: the markup counts in their key.
        tonality, rewritten, moved, auto = [s for s in songs if raw[s.id]["tonality_name"] == "E"][:4]
        keep_auto_sheet(conn, cfg, auto)
        before = fresh_pass()
        kept = [sheet_keys(conn, cfg.library_dir, s) for s in songs]

        def version(song, tab, tonality_name):
            return upsert_version(conn, provider="ug", tab_id=tab, song_id=song.id, slot="sheet", kind="chords",
                                  rating=4.5, votes=50, version=1, label=None, url=raw[song.id]["tab_url"],
                                  raw={**raw[song.id], "tonality_name": tonality_name}, now="2026-10-22T03:00:00Z")

        version(tonality, str(raw[tonality.id]["id"]), "Eb")  # its version's word
        rewrite_sheet_json(cfg, rewritten, chords=("C", "F", "G", "C"))  # its sheet.json's identity
        newer = version(moved, "9999999", "E")  # its sheet's version, sheet.json left with the other
        keep_file(conn, cfg.library_dir, song=moved, version_id=newer, name="sheet.txt",
                  data=chart(moved.title, ("Am", "G", "C", "D"), version=2).encode(), rank=1)
        write_atomic(song_dir(cfg.library_dir, auto) / "sheet (auto).txt",  # its auto sheet's identity
                     b"auto-generated, unverified\n\n| [ch]C[/ch] | [ch]F[/ch] | [ch]G[/ch] | [ch]C[/ch] |\n")
        memo = [sheet_keys(conn, cfg.library_dir, s) for s in songs]
        after = fresh_pass()
    finally:
        conn.close()
    assert len(songs) == 60 and all(human for human, _ in before)
    assert kept == before
    changed = {s.id for s, b, a in zip(songs, before, after, strict=True) if a != b}
    assert changed == {tonality.id, rewritten.id, moved.id, auto.id}  # each change named another key
    assert memo == after
