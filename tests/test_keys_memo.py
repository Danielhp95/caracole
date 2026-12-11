"""keys.py's memo: a sheet's key kept by what it is read from (its version's word, its file's identity), so that a
library page asks each sheet once; the same answer as a fresh estimate."""

from __future__ import annotations

import json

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
    from caracole import db
    from caracole.songs import list_songs
    from helpers.big_library import build
    from helpers.e2e_library import Computer

    build(tmp_path / "big", songs=60)  # the fewest the library's shape allows
    cfg = Computer(tmp_path / "big").cfg()
    conn = db.connect(cfg.db_path)
    try:
        songs = list_songs(conn)
        fresh = []
        for s in songs:
            forget_memo()
            fresh.append(song_key(conn, cfg.library_dir, s))
        forget_memo()
        kept = [song_key(conn, cfg.library_dir, s) for s in songs]
        again = [song_key(conn, cfg.library_dir, s) for s in songs]
    finally:
        conn.close()
    assert len(songs) == 60 and all(fresh)
    assert kept == fresh and again == fresh
