"""What caracole serve puts in the empty place of a sheet's page (web/recording.py ``filled``), for the phone's
``Recordings``, whose server fills the same pages.

**vectors/web/recording.jsonl**, a header, then a record a scene, a library of one song whose page is asked for:

- ``scene``, its name; ``records``, the library (``helpers.corpus.dump_fixture``), each path under the state folder
  written ``{state}``, under the cache folder ``{cache}``;
- ``audio``: the recording's file, ``{path, base64, mtime_ns, length}`` (``length``: the seconds caracole reads of it,
  which the replay's examiner answers), null for none on the disk (a folder in its place: no ``base64``);
- ``page``: ``[name, text]``, the page as caracole wrote it, cut to what is read of it
  (test_conformance_follow.py ``cut``), its place after it;
- ``makes``: whether this caracole makes auto chords;
- ``out``: the block sent in the place, byte for byte, but for the key in its address (``key=KEY``); null for a page
  sent as it is.

**vectors/web/mp3.jsonl**, a header, then a record an MP3 of helpers/mp3_files.py: ``file``, its name; ``base64``, its
bytes; ``out``, what a sheet's player gets before them (web/mp3.py ``head_of``): the MP4's head as base64, and where in
the file the bytes begin that follow it; null for a file sent as it is.

Regenerate: ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_recording.py``, then
``nix develop ./android -c gradle -p android :server:test``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from helpers.audio_files import audio
from helpers.corpus import VECTORS, check, dump_fixture, jsonl
from helpers.mp3_files import FILES
from test_conformance_audio_routes import Library
from test_conformance_follow import HEAD, cut

from caracole.autochords.merge import ChordSegment
from caracole.autochords.sheet import Heard, heard_record, synced_key
from caracole.viewer import build_viewer
from caracole.viewer.page import RECORDING_PLACE

MADE_BY = "tests/test_conformance_recording.py"
VECTOR = VECTORS / "web" / "recording.jsonl"
ADDED = "2026-12-27T10:00:00Z"
TIME_NS = 1_798_365_600_000_000_000  # a whole second: Android's java.nio.file.Files reads no finer time
WORDS = ["Paper boats are drifting", "Nobody counts the hours", "Lanterns sway in the harbour", "Morning comes too early"]
BEATS = [0.0, 0.52, 0.98, 1.51, 2.0, 2.47, 3.02, 3.5, 4.0, 4.55, 5.0, 5.48, 6.0, 6.51, 7.03, 7.5, 8.0]
HEARD = Heard([ChordSegment(2.0 * k, 2.0 * k + 2, name) for k, name in enumerate(("G", "D", "Em", "C"))], BEATS, BEATS[::4], 8.0)
TIMED = [(2.0 * k, text) for k, text in enumerate(WORDS)]
SHEET = HEAD + "\n".join(f"[{c}]{w}" for c, w in zip(("G", "D", "Em", "C"), WORDS)) + "\n"
VIDEO = "dQw4w9WgXcQ"
OTHER = "0123456789abcdef"  # another caracole's sync:id, and a digest of no file here


def scene(root: Path, monkeypatch, name: str, *, fmt: str | None = "M4A", seconds: float = 8.0, called: str | None = None,
          video: dict | None = None, raw: dict | None = None, timed_s: float | None = 8.0, lyrics: str | None = None,
          mtimes: tuple[float, float] = (0, 0), page: str = "sheet.html", places: int = 1, makes: bool = True,
          file: str = "there") -> dict[str, Any]:
    """The scene ``name``; an M4A unless ``fmt`` says otherwise, whatever its length a small file. ``raw``: what the song's auto version keeps beside what was heard, ``audio_sha16`` "own" for
    the recording's digest and ``synced_lyrics`` "own" for the song's timed lyrics'; null for no such version.
    ``timed_s``: the length of the record the lyrics were timed for. ``mtimes``: how far the song's ``audio_mtime`` and
    ``autochords_mtime`` are from the file's time. ``file``: "there", "gone" or "folder"."""
    from conftest import add_song

    from caracole.db import kv_set, kv_set_json
    from caracole.lyrics import Lyrics
    from caracole.songs import get_song, update_song
    from caracole.versions import upsert_version
    from caracole.web.recording import filled

    lib = Library(root)
    conn, cfg = lib.conn, lib.cfg
    conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES ('sync:id', 'fedcba9876543210')")
    song = add_song(conn, "Synthetic", "Nobody's Song", added_at=ADDED)
    lrc = "\n".join(f"[00:{2 * k:02}.00]{text}" for k, text in enumerate(WORDS))
    update_song(conn, song.id, lyrics_status="found", lyrics_json=lyrics if lyrics is not None else Lyrics(
        plain="\n".join(WORDS), synced=lrc, instrumental=False, duration=timed_s, lrclib_id=1).to_json())
    entry = None
    if fmt is not None:
        data = audio(fmt, seconds)
        sha = hashlib.sha256(data).hexdigest()[:16]
        ending = {"MP3": ".mp3", "M4A": ".m4a", "FLAC": ".flac", "AIFF": ".aiff"}[fmt]
        path = (cfg.cache_dir / "youtube" / f"{song.id}-{VIDEO}.m4a" if video is not None
                else cfg.state_dir / "audio" / f"{song.id}-{sha}{ending}")
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"path": str(path)}
        if file == "folder":
            path.mkdir()
        elif file == "there":
            path.write_bytes(data)
            os.utime(path, ns=(TIME_NS, TIME_NS))
            entry |= {"base64": base64.b64encode(data).decode("ascii"), "mtime_ns": TIME_NS, "length": _length(path)}
        else:
            entry = None
        own = path.stat().st_mtime if file == "there" else 0.0
        update_song(conn, song.id, audio_path=str(path), audio_mtime=own + mtimes[0], autochords_mtime=own + mtimes[1])
        if called is not None:
            kv_set(conn, f"audio:name:{song.id}", called)
        if video is not None:
            kv_set_json(conn, f"youtube:{song.id}", {"audio": str(path), "video": {
                "id": VIDEO, "title": "", "channel": "c", "duration": seconds} | video})
        if raw is not None:
            kept = {"heard": heard_record(HEARD)} | raw
            if kept.get("audio_sha16") == "own":
                kept["audio_sha16"] = sha
            if kept.get("synced_lyrics") == "own":
                kept["synced_lyrics"] = synced_key(get_song(conn, song.id))
            upsert_version(conn, provider="auto", tab_id=f"auto-{song.id}", song_id=song.id, slot="sheet", kind="auto",
                           rating=0, votes=0, version=1, label=None, url="", now=ADDED, raw=kept)
    auto = page != "sheet.html"
    written = cut(build_viewer(SHEET, timed=TIMED, **({"heard": HEARD} if auto else {}))) + RECORDING_PLACE * places
    folder = cfg.library_dir / "Synthetic" / "Nobody's Song"
    folder.mkdir(parents=True)
    kv_set_json(conn, f"render:files:{song.id}", {page: {
        "sha256": hashlib.sha256(written.encode()).hexdigest(), "size": len(written.encode())}})
    monkeypatch.setattr("caracole.youtube_fetch.autochords_problem", lambda cfg: None if makes else "no torch here")
    app = SimpleNamespace(cfg=cfg, secret=b"a secret")
    sent = filled(app, conn, ("Synthetic", "Nobody's Song", page), written.encode()).decode()
    block = None
    if sent != written:
        before, after = written.split(RECORDING_PLACE)
        assert sent.startswith(before) and sent.endswith(after)
        block = re.sub(r"key=[0-9a-f]{64}", "key=KEY", sent[len(before):len(sent) - len(after)])
    conn.execute("UPDATE songs SET created_at = ?, updated_at = ?", (ADDED, ADDED))
    records = json.dumps([dump_fixture(conn), entry], ensure_ascii=False)
    for folder_, said in ((cfg.state_dir, "{state}"), (cfg.cache_dir, "{cache}")):
        records = records.replace(json.dumps(str(folder_))[1:-1], said)
    assert str(root) not in records
    conn.close()
    fixture, entry = json.loads(records)
    return {"fn": "caracole.web.recording.filled", "scene": name, "records": fixture, "audio": entry,
            "page": [page, written], "makes": makes, "out": block}


def _length(path: Path) -> float | None:
    from caracole.music import read_audio

    return read_audio(path).duration_s


OWN = {"audio_sha16": "own", "lyrics": "synced", "synced_lyrics": "own"}
SCENES: dict[str, dict[str, Any]] = {
    "a file given, heard here": {"called": "Nobody, live.m4a", "raw": OWN | {"lyrics_shift": 0.75}},
    "lyrics as they were timed": {"raw": OWN},
    "heard by another caracole in the same file": {"raw": OWN | {"made_by": OTHER}},
    "another file given since": {"raw": OWN | {"audio_sha16": OTHER, "lyrics_shift": 0.75}},
    "another file, longer than the lyrics' record": {"seconds": 14.0, "raw": OWN | {"audio_sha16": OTHER}, "makes": False},
    "an old record of this file, heard here": {"raw": {"lyrics": "synced", "synced_lyrics": "own"}},
    "an old record, of audio the song had before": {"raw": {}, "mtimes": (0, -60)},
    "an old record, the file touched since": {"raw": {}, "mtimes": (5, 5)},
    "an old record of another caracole's": {"raw": {"made_by": OTHER}},
    "nothing heard": {},
    "nothing heard, and no chords made here": {"makes": False},
    "a hearing this caracole can't read": {"raw": OWN | {"heard": {"contract": 99}}},
    "a hearing with no length": {"raw": OWN | {"heard": heard_record(Heard(HEARD.segments, BEATS, BEATS[::4], None))}},
    "a hearing with no beats": {"raw": OWN | {"heard": heard_record(Heard(HEARD.segments, [], [], 8.0))}},
    "lyrics that never fit the hearing": {"timed_s": 30.0, "raw": OWN | {"lyrics": "plain"}},
    "other lyrics since, of a record as long": {"raw": OWN | {"synced_lyrics": OTHER, "lyrics_shift": 0.75}},
    "other lyrics since, of a longer record": {"timed_s": 11.0, "raw": OWN | {"synced_lyrics": OTHER}},
    "lyrics of no length": {"timed_s": None},
    "lyrics that can't be read": {"lyrics": "{", "raw": OWN},
    "words the computer heard": {"timed_s": 30.0, "raw": OWN | {"lyrics_source": "transcript", "transcript": "[00:01.00]la"}},
    "an auto sheet": {"page": "sheet (auto).html", "raw": OWN | {"lyrics_shift": 0.5}},
    "an auto sheet over words the computer heard": {"page": "sheet (auto).html", "raw": {
        "audio_sha16": "own", "lyrics": "synced", "lyrics_source": "transcript", "lyrics_shift": -0.25,
        "transcript": "\n".join(f"[00:{2 * k:02}.10]{text}" for k, text in enumerate(WORDS))}},
    "an auto sheet of other audio": {"page": "sheet (auto).html", "raw": OWN | {"audio_sha16": OTHER}},
    "a video's sound": {"video": {"title": "Nobody's Song (en vivo)"}, "raw": OWN},
    "a video of no title": {"video": {}},
    "a name that would end the block": {"called": "</script><b>.m4a"},
    "an MP3": {"fmt": "MP3", "seconds": 0.1},
    "a FLAC": {"fmt": "FLAC", "seconds": 0.5},
    "a kind no browser plays": {"fmt": "AIFF", "seconds": 0.1, "raw": OWN},
    "a file gone": {"file": "gone", "raw": OWN},
    "a folder in its place": {"file": "folder", "raw": OWN},
    "no recording": {"fmt": None},
    "a page with no place": {"places": 0, "raw": OWN},
    "a page with two": {"places": 2, "raw": OWN},
}


def test_what_a_page_is_told_of_its_songs_recording(tmp_path, monkeypatch):
    records = [scene(tmp_path / str(n), monkeypatch, name, **said) for n, (name, said) in enumerate(SCENES.items())]
    told = [json.loads(r["out"][len('<script type="application/json" id="recording">'):-len("</script>\n")])
            for r in records if r["out"]]
    assert sum("beats" in block for block in told) >= 10 and sum("beats" not in block for block in told) >= 10
    check(VECTOR, jsonl(records, corpus="web/recording", made_by=MADE_BY))


def test_the_head_a_sheet_gets_an_mp3_with(tmp_path):
    from caracole.web.mp3 import head_of

    def record(name: str, data: bytes) -> dict[str, Any]:
        path = tmp_path / "song.mp3"
        path.write_bytes(data)
        found = head_of(path)
        return {"fn": "caracole.web.mp3.head_of", "file": name, "base64": base64.b64encode(data).decode("ascii"),
                "out": found and [base64.b64encode(found[0]).decode("ascii"), found[1]]}

    check(VECTORS / "web" / "mp3.jsonl", jsonl([record(name, data) for name, (data, _, _) in FILES.items()],
                                               corpus="web/mp3", made_by=MADE_BY))
