"""Auto-chords over the database: which songs get ``sheet (auto).txt``, and how.

Most tests use a fake recognizer and fake beats, so they run anywhere. The one
marked ``autochords`` runs the real models on synthetic audio; it needs torch,
librosa and beat_this, and the model files (see tests/test_autochords_models.py).
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import wave
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from helpers.locks import waiting_for
from typer.testing import CliRunner

from caracole.autochords import ChordSegment
from caracole.autochords.run import AUTO_SHEET, AutoStats, _skip_reason, autochords_pending
from caracole.cli import build_app
from caracole.config import AutochordsConfig
from caracole.db import kv_get, kv_get_json
from caracole.library import keep_file, kept_files, song_dir
from caracole.lyrics import Lyrics
from caracole.overrides import Overrides
from caracole.songs import get_song, update_song
from caracole.versions import get_version, upsert_version

from conftest import add_song

BEATS = [i * 0.5 for i in range(41)]  # 120 BPM for 20 s
DOWNBEATS = BEATS[::4]


def make_wav(path: Path, seconds: float = 10.0) -> Path:
    """Silence: the fakes never listen, but read_audio needs a real duration."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * seconds))
    return path


def lyrics_json(*, plain=None, synced=None, duration=10.0, instrumental=False) -> str:
    record = {
        "id": 7,
        "trackName": "T",
        "artistName": "A",
        "duration": duration,
        "instrumental": instrumental,
        "plainLyrics": plain,
        "syncedLyrics": synced,
    }
    return Lyrics.from_record(record).to_json()


def with_audio(conn, tmp_path, song, *, seconds=10.0, name=None, **fields):
    """Link a WAV to the song as scan_music would, plus any other song fields."""
    path = make_wav(tmp_path / "music" / (name or f"{song.id}.wav"), seconds)
    update_song(conn, song.id, audio_path=str(path), audio_mtime=os.stat(path).st_mtime, **fields)
    return get_song(conn, song.id)


def keep_human_sheet(conn, cfg, song):
    vid = upsert_version(
        conn,
        provider="ug",
        tab_id="85053",
        song_id=song.id,
        slot="sheet",
        kind="chords",
        rating=4.5,
        votes=100,
        version=1,
        label=None,
        url="https://tabs.ultimate-guitar.com/tab/x-85053",
        raw={},
        now="2026-10-18T00:00:00Z",
    )
    keep_file(
        conn,
        cfg.library_dir,
        song=song,
        version_id=vid,
        name="sheet.txt",
        data=b"[ch]G[/ch]\nHi",
        rank=1,
    )


class FakeRecognizer:
    def __init__(self, *, fail_on: tuple[str, ...] = ()):
        self.calls: list[Path] = []
        self.fail_on = fail_on

    def recognize(self, path):
        self.calls.append(Path(path))
        if Path(path).name in self.fail_on:
            raise RuntimeError(f"Error opening {str(path)!r}: Format not recognised.")
        return [ChordSegment(0.0, 5.0, "C"), ChordSegment(5.0, 10.0, "G")]


class FakeBeats:
    def __init__(self):
        self.calls: list[Path] = []

    def __call__(self, path):
        self.calls.append(Path(path))
        return BEATS, DOWNBEATS


def run(conn, cfg, recognizer=None, beats=None, **kw) -> AutoStats:
    return autochords_pending(
        conn, cfg, recognizer=recognizer or FakeRecognizer(), beats_fn=beats or FakeBeats(), **kw
    )


@pytest.fixture
def before_heard(monkeypatch):
    """Every auto sheet the test makes is kept as a caracole of before E12 kept one: its raw with no ``heard`` and no
    maker. Such a sheet (the owner's, made before what was heard was kept) is the models' to make again for other
    words, exactly as before (the design's R4); one that keeps ``heard`` is laid out again over them with no model
    (test_autochords_sheet_lyrics.py)."""
    import caracole.autochords.run as ac_run

    real = ac_run.raw_of

    def old_raw(song, made, **kw):
        raw = real(song, made, **kw)
        for member in ("heard", "made_on", "made_by", "models", "runtime", "audio_name", "audio_sha16"):
            raw.pop(member, None)
        return raw

    monkeypatch.setattr(ac_run, "raw_of", old_raw)


def auto_sheet(cfg, conn, song) -> str:
    return (song_dir(cfg.library_dir, get_song(conn, song.id)) / AUTO_SHEET).read_text(
        encoding="utf-8"
    )


STATUS = "autochords:status"
# What an auto sheet's raw keeps of what was heard and who made it from what (E12)
NEW_MEMBERS = ("heard", "made_on", "made_by", "models", "runtime", "audio_name", "audio_sha16")


def failed_key(song) -> str:
    return f"autochords:failed:{song.id}"


def failures(stats: AutoStats) -> list[tuple[str, str, str]]:
    """The purchases a run couldn't read, as (song, error, audio)."""
    return [(f.song, f.error, f.audio) for f in stats.failures]


def unreadable(path) -> str:
    """The error FakeRecognizer raises for a file it fails on, as the to-do page shows it."""
    return f"RuntimeError: Error opening {Path(path).name!r}: Format not recognised."


def model_files(tmp_path: Path) -> dict[str, Path]:
    """Model files that exist, for fakes of the default models: nothing reads them."""
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    return files


def with_model_files(cfg, tmp_path):
    return replace(cfg, autochords=AutochordsConfig(**model_files(tmp_path)))


def fake_default_models(monkeypatch, *, fail_on: tuple[str, ...] = ()) -> None:
    """Fakes for BTCRecognizer and detect_beats, which the default models are built from."""
    import caracole.autochords.run as ac_run

    class Recognizer(FakeRecognizer):
        def __init__(self, weights, *, device="cpu"):
            super().__init__(fail_on=fail_on)

    monkeypatch.setattr(ac_run, "BTCRecognizer", Recognizer)
    monkeypatch.setattr(
        ac_run, "detect_beats", lambda path, checkpoint, device="cpu": (BEATS, DOWNBEATS)
    )


# --- what gets generated -------------------------------------------------------------------


def test_auto_sheet_kept_with_its_version_and_the_song_becomes_found(conn, cfg, tmp_path):
    s = with_audio(
        conn,
        tmp_path,
        add_song(conn, "Nobody", "River Road"),
        lyrics_status="found",
        lyrics_json=lyrics_json(plain="Walking down\nSinging on"),
    )
    stats = run(conn, cfg, now=datetime(2026, 10, 18, 4, 5, tzinfo=UTC))
    assert (stats.generated, stats.skipped, stats.failed, stats.errors) == (1, 0, 0, [])

    text = auto_sheet(cfg, conn, s)
    assert text.startswith("auto-generated, unverified\nNobody - River Road\nTempo: 120 bpm\n\n")
    assert "[ch]C[/ch]" in text and "[ch]G[/ch]" in text and "Walking down" in text

    [kept] = kept_files(conn, s.id)
    assert (kept.name, kept.kept_rank, kept.path) == (
        AUTO_SHEET,
        1,
        f"Nobody/River Road/{AUTO_SHEET}",
    )
    v = get_version(conn, kept.version_id)
    assert (v.provider, v.tab_id, v.song_id, v.slot, v.kind) == (
        "auto",
        str(s.id),
        s.id,
        "sheet",
        "auto",
    )
    assert (v.rating, v.votes, v.version, v.label) == (0, 0, 1, None)
    assert v.url == "file://" + s.audio_path
    new = {member: v.raw.pop(member) for member in NEW_MEMBERS if member in v.raw}
    assert v.raw == {"audio": s.audio_path, "model": "btc_large_voca", "lyrics": "plain", "columns": "display",
                     "tempo": 120, "key": "C", "lyrics_key": "109883467b713436"}  # sha256("Walking down\nSinging on")[:16]
    assert set(new) == {"heard", "made_on", "made_by", "audio_name", "audio_sha16"}  # a fake recognizer names none
    assert v.fetched_at == "2026-10-18T04:05:00Z"

    song = get_song(conn, s.id)
    assert song.status == "found"
    assert song.autochords_mtime == song.audio_mtime

    info = json.loads((song_dir(cfg.library_dir, song) / "info.json").read_text(encoding="utf-8"))
    assert info["status"] == "found"
    assert [(f["name"], f["provider"], f["kind"]) for f in info["files"]] == [
        (AUTO_SHEET, "auto", "auto")
    ]


class NamedRecognizer(FakeRecognizer):
    name = "btc_large_voca@1673d23f8f9a55ae"
    runtime = "torch 2.13.0"


class NamedBeats(FakeBeats):
    name = "beat_this final0@8c328b45f59d8dd3"


def test_a_sheet_keeps_what_was_heard_and_who_made_it(conn, cfg, tmp_path):
    import hashlib

    from caracole.peer_sync import own_id

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="River Road.wav")
    assert run(conn, cfg, NamedRecognizer(), NamedBeats()).generated == 1
    raw = auto_raw(conn, s)
    assert raw["heard"] == {"contract": 1, "duration": 10.0, "chords": [[0.0, 5.0, "C"], [5.0, 10.0, "G"]],
                            "beats": BEATS, "downbeats": DOWNBEATS}
    assert (raw["made_on"], raw["made_by"]) == ("computer", own_id(conn))
    assert raw["made_by"]  # kv sync:id, which schema 15 makes for every database
    assert raw["models"] == {"chords": "btc_large_voca@1673d23f8f9a55ae", "beats": "beat_this final0@8c328b45f59d8dd3"}
    assert raw["runtime"] == "torch 2.13.0"
    assert raw["audio_name"] == "River Road.wav"  # its name alone: no path of this machine
    assert raw["audio_sha16"] == hashlib.sha256(Path(s.audio_path).read_bytes()).hexdigest()[:16]
    assert list(raw)[-7:] == list(NEW_MEMBERS)
    assert str(tmp_path) not in json.dumps({m: raw[m] for m in NEW_MEMBERS})


def test_a_file_you_gave_is_named_as_it_was_given_and_a_remake_names_it_alike(conn, cfg, tmp_path):
    # An upload is kept under caracole's own name (<song id>-<sha16><ext>); its raw names the file as it was given
    # (audio_store.py's kv audio:name:), and so does its sheet made again. One kept before that record has none: no
    # audio_name, never a made-up one.
    from caracole.audio_store import FOLDER, NAME_KEY
    from caracole.db import kv_delete, kv_set

    given = add_song(conn, "Nobody", "Given")
    folder = tmp_path / "state" / FOLDER
    folder.mkdir(parents=True)
    path = make_wav(folder / f"{given.id}-0123456789abcdef.wav", 10.0)
    update_song(conn, given.id, audio_path=str(path), audio_mtime=os.stat(path).st_mtime)
    kv_set(conn, f"{NAME_KEY}{given.id}", "Given (demo).wav")
    assert run(conn, cfg).generated == 1
    raw = auto_raw(conn, given)
    assert raw["audio_name"] == "Given (demo).wav" and len(raw["audio_sha16"]) == 16
    update_song(conn, given.id, autochords_mtime=None)  # made again
    assert run(conn, cfg).generated == 1
    assert auto_raw(conn, given)["audio_name"] == "Given (demo).wav"
    kv_delete(conn, f"{NAME_KEY}{given.id}")
    update_song(conn, given.id, autochords_mtime=None)
    assert run(conn, cfg).generated == 1
    assert "audio_name" not in auto_raw(conn, given)


def test_a_song_keeps_its_one_auto_version_whoever_made_it(conn, cfg, tmp_path):
    from caracole.versions import auto_version_of, song_versions

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    assert auto_version_of(conn, s.id) is None
    run(conn, cfg)
    # As a sync's take leaves it: the sheet another caracole made, under that caracole's tab id
    conn.execute("UPDATE versions SET tab_id = '42', raw = json_set(raw, '$.made_by', 'theirs') WHERE song_id = ?",
                 (s.id,))
    taken = auto_version_of(conn, s.id)
    assert taken.tab_id == "42"
    update_song(conn, s.id, audio_mtime=s.audio_mtime + 5)  # your audio changed, and you ask: made again here (E14)
    assert run(conn, cfg, only={s.id}).generated == 1
    [version] = song_versions(conn, s.id, include_gone=True)
    assert (version.id, version.tab_id, version.provider) == (taken.id, "42", "auto")
    assert version.raw["made_by"] != "theirs"
    [kept] = kept_files(conn, s.id)
    assert kept.version_id == taken.id


def test_a_song_that_held_two_auto_versions_keeps_the_one_with_its_sheet_and_lets_the_other_go(
    conn, cfg, tmp_path, caplog
):
    from caracole.versions import auto_version_of, song_versions

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    [mine] = song_versions(conn, s.id)
    # Before E12: a sheet taken at a sync under tab 42, then one made here beside it under the song's own id, which the
    # kept sheet names; the taken one keeps no file.
    upsert_version(conn, provider="auto", tab_id="42", song_id=s.id, slot="sheet", kind="auto", rating=0, votes=0,
                   version=1, label=None, url="file:///elsewhere.mp3", raw={"model": "btc_large_voca"},
                   now="2026-11-01T00:00:00Z")
    assert auto_version_of(conn, s.id).id == mine.id
    update_song(conn, s.id, audio_mtime=s.audio_mtime + 5)
    with caplog.at_level(logging.WARNING, logger="caracole.autochords.run"):
        assert run(conn, cfg).generated == 1
    [version] = song_versions(conn, s.id, include_gone=True)
    assert (version.id, version.tab_id) == (mine.id, str(s.id))
    assert "a second auto version (tab 42" in caplog.text


def test_a_sheet_made_before_it_kept_what_was_heard_is_left_as_it_is(conn, cfg, tmp_path):
    # No mass re-hearing: a sheet an older caracole made, with none of E12's members, is up to date as it was.
    from caracole.versions import set_raw

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    [kept] = kept_files(conn, s.id)
    old = {k: v for k, v in auto_raw(conn, s).items() if k not in NEW_MEMBERS}
    set_raw(conn, kept.version_id, old)
    recognizer = FakeRecognizer()
    stats = run(conn, cfg, recognizer)
    assert (stats.generated, stats.skipped, recognizer.calls) == (0, 1, [])
    assert auto_raw(conn, s) == old
    # Asked for, it is heard: its page plays its recording with no light and sends you to its card to make its chords
    # (web/recording.py ``makes``), which said "up to date" for good.
    assert run(conn, cfg, only={s.id}).generated == 1
    assert auto_raw(conn, s)["heard"]["beats"] == [float(b) for b in BEATS]
    assert run(conn, cfg, only={s.id}).generated == 0


def test_a_model_file_goes_by_its_name_and_hash_never_its_folder(tmp_path):
    import hashlib

    from caracole.autochords import beats, btc

    store = tmp_path / "nix" / "store"
    store.mkdir(parents=True)
    weights = store / "xgfdvhbsb2idb9l0wn37mxd0imwd5n90-btc_model_large_voca.pt"
    checkpoint = store / "vvm1q1xipnvz4a0yxh68nxd5zvf1s095-beat_this-final0.ckpt"
    other = tmp_path / "btc_model.pt"
    for path in (weights, checkpoint, other):
        path.write_bytes(path.name.encode())
    sha = {p: hashlib.sha256(p.name.encode()).hexdigest()[:16] for p in (weights, checkpoint, other)}
    assert btc.model_name(weights) == f"btc_large_voca@{sha[weights]}"
    assert btc.model_name(other) == f"btc@{sha[other]}"
    assert beats.model_name(checkpoint) == f"beat_this final0@{sha[checkpoint]}"
    plain = tmp_path / "final0.ckpt"
    plain.write_bytes(b"x")
    assert beats.model_name(plain) == f"beat_this final0@{hashlib.sha256(b'x').hexdigest()[:16]}"
    weights.write_bytes(b"changed")  # hashed once a process
    assert btc.model_name(weights) == f"btc_large_voca@{sha[weights]}"


def test_an_auto_sheet_from_youtube_audio_says_which_video_it_came_from(conn, cfg, tmp_path):
    # youtube_fetch.py links the audio as a purchase is linked, and records the video it came from.
    from caracole.db import kv_set_json
    from caracole.render import _auto_sheet

    s = with_audio(conn, tmp_path, add_song(conn, "Radiohead", "Creep"), name="youtube/1-XFkzRNyygfk.m4a",
                   lyrics_status="found", lyrics_json=lyrics_json(plain="When you were here before"))
    video = {"id": "XFkzRNyygfk", "title": "Creep", "channel": "Radiohead - Topic", "duration": 238.0,
             "url": "https://www.youtube.com/watch?v=XFkzRNyygfk"}
    kv_set_json(conn, f"youtube:{s.id}", {"video": video, "source": "search", "audio": s.audio_path})
    run(conn, cfg)
    text = auto_sheet(cfg, conn, s)
    # By its title and channel; its address is info.json's, and the viewer's link (render.py).
    assert text.startswith("auto-generated, unverified\nRadiohead - Creep\nAudio from YouTube: Creep (Radiohead - Topic)\n"
                           "Tempo: 120 bpm\n\n")
    [kept] = kept_files(conn, s.id)
    v = get_version(conn, kept.version_id)
    assert v.url == video["url"]  # info.json then names the video, not a file of caracole's
    assert v.raw["youtube"] == video and v.raw["audio"] == s.audio_path
    info = json.loads((song_dir(cfg.library_dir, s) / "info.json").read_text(encoding="utf-8"))
    assert info["files"][0]["url"] == video["url"]
    # render.py reads that line as the sheet's credit, apart from its song, and the video from the version.
    sheet = _auto_sheet(conn, cfg.library_dir, kept)
    assert sheet.credit == "Audio from YouTube: Creep (Radiohead - Topic)" and "YouTube" not in sheet.markup
    assert sheet.markup.startswith("Tempo: 120 bpm\n")  # the song's tempo, which the page plays at
    assert sheet.video is not None and sheet.video.url == video["url"]


def test_a_purchase_that_took_the_youtube_audios_place_is_a_purchase_again(conn, cfg, tmp_path):
    from caracole.db import kv_set_json

    s = with_audio(conn, tmp_path, add_song(conn, "Radiohead", "Creep"), name="Radiohead - Creep.wav")
    kv_set_json(conn, f"youtube:{s.id}", {"video": {"id": "XFkzRNyygfk", "title": "Creep"}, "source": "search",
                                          "audio": str(tmp_path / "cache" / "youtube" / "1-XFkzRNyygfk.m4a")})
    run(conn, cfg)
    assert "YouTube" not in auto_sheet(cfg, conn, s)
    [kept] = kept_files(conn, s.id)
    assert get_version(conn, kept.version_id).url == "file://" + s.audio_path


class Heard(FakeRecognizer):
    """A recognizer that hears the given chords, as (start, end, label)."""

    def __init__(self, *segments: tuple[float, float, str]):
        super().__init__()
        self.segments = [ChordSegment(*s) for s in segments]

    def recognize(self, path):
        super().recognize(path)
        return self.segments


def test_the_auto_sheet_keeps_the_key_of_the_chords_the_model_heard(conn, cfg, tmp_path):
    # Am rings for most of the song, F, C and G pass by: A minor, weighed by time.
    heard = Heard((0.0, 0.5, "N"), (0.5, 4.0, "Am"), (4.0, 5.0, "F"), (5.0, 6.0, "C"),
                  (6.0, 7.0, "G"), (7.0, 10.0, "Am"))
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg, heard)
    [kept] = kept_files(conn, s.id)
    assert get_version(conn, kept.version_id).raw["key"] == "A minor"
    info = json.loads((song_dir(cfg.library_dir, s) / "info.json").read_text(encoding="utf-8"))
    assert (info["key"], info["key_source"]) == ("A minor", "audio")


def test_an_auto_sheet_of_no_chords_keeps_no_key(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg, Heard((0.0, 10.0, "N")))
    [kept] = kept_files(conn, s.id)
    assert "key" not in get_version(conn, kept.version_id).raw
    info = json.loads((song_dir(cfg.library_dir, s) / "info.json").read_text(encoding="utf-8"))
    assert (info["key"], info["key_source"]) == (None, None)


ARANJUEZ = ("Concierto de Aranjuez para guitarra y orquesta, segundo movimiento, arreglo para guitarra sola de "
            "Narciso Yepes, grabado en Madrid")


def test_a_song_whose_auto_sheet_goes_where_another_songs_is_waits_without_running_the_models(
        conn, cfg, tmp_path, caplog):
    # Two parts whose titles agree for longer than a folder's name keeps: one folder, where the first keeps its sheet.
    one = with_audio(conn, tmp_path, add_song(conn, "Joaquín Rodrigo", f"{ARANJUEZ}, part one",
                                              added_at="2026-10-02T00:00:00Z"))
    two = with_audio(conn, tmp_path, add_song(conn, "Joaquín Rodrigo", f"{ARANJUEZ}, part two"))
    assert one.key != two.key and song_dir(cfg.library_dir, one) == song_dir(cfg.library_dir, two)
    rec = FakeRecognizer()
    with caplog.at_level(logging.WARNING, logger="caracole.autochords.run"):
        stats = run(conn, cfg, rec)
    assert rec.calls == [Path(one.audio_path)]  # no minutes of the models for a sheet that can't be kept
    assert (stats.generated, stats.skipped, stats.failed, stats.errors, stats.failures) == (1, 1, 0, [], [])
    assert "part one" in auto_sheet(cfg, conn, one)
    assert kept_files(conn, two.id) == [] and get_song(conn, two.id).autochords_mtime is None
    assert f"part two's {AUTO_SHEET} isn't kept: " in caplog.text and "shares its folder" in caplog.text


def test_pending_selects_only_songs_without_human_sheet(conn, cfg, tmp_path):
    new = with_audio(conn, tmp_path, add_song(conn, "A", "New Purchase"))
    human = with_audio(conn, tmp_path, add_song(conn, "A", "Has A Human Sheet"))
    keep_human_sheet(conn, cfg, human)
    ignored = with_audio(conn, tmp_path, add_song(conn, "A", "Ignored By Status"), status="ignored")
    in_overrides = with_audio(conn, tmp_path, add_song(conn, "A", "Ignored In Overrides"))
    gone = with_audio(conn, tmp_path, add_song(conn, "A", "Audio Deleted"))
    Path(gone.audio_path).unlink()
    add_song(conn, "A", "No Audio")

    rec = FakeRecognizer()
    stats = run(conn, cfg, rec, overrides=Overrides(ignore=frozenset({in_overrides.key})))
    assert rec.calls == [Path(new.audio_path)]
    assert (stats.generated, stats.skipped, stats.failed) == (1, 4, 0)
    assert get_song(conn, human.id).autochords_mtime is None
    assert get_song(conn, ignored.id).status == "ignored"


def test_up_to_date_songs_are_left_alone(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))
    run(conn, cfg)
    rec = FakeRecognizer()
    stats = run(conn, cfg, rec)
    assert rec.calls == []
    assert (stats.generated, stats.skipped, stats.failed) == (0, 1, 0)
    assert get_song(conn, s.id).status == "found"


def test_each_step_of_a_songs_sheet_is_told_as_it_starts(conn, cfg, tmp_path):
    # A sheet from a YouTube video and a transcription say where auto-chords is, its models a minute or more on a
    # CPU: the models set up for the first song due, then each song's chords, beats and sheet.
    a = with_audio(conn, tmp_path, add_song(conn, "A", "T"))
    b = with_audio(conn, tmp_path, add_song(conn, "B", "U"))
    steps: list[str] = []
    stats = run(conn, cfg, on_step=steps.append)
    assert stats.generated == 2
    assert steps == ["setting up the models"] + ["hearing the chords", "finding the beats", "writing the sheet"] * 2
    steps.clear()
    run(conn, cfg, on_step=steps.append, only={a.id, b.id})  # up to date: no model set up, nothing told
    assert steps == []


def test_changed_audio_is_generated_again(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))
    run(conn, cfg)
    # A better copy synced in later: Syncthing keeps the sender's mtime, which may even be older.
    update_song(conn, s.id, audio_mtime=get_song(conn, s.id).audio_mtime - 3600)
    rec = FakeRecognizer()
    assert run(conn, cfg, rec).generated == 1
    assert rec.calls == [Path(s.audio_path)]
    song = get_song(conn, s.id)
    assert song.autochords_mtime == song.audio_mtime
    assert [f.name for f in kept_files(conn, s.id)] == [AUTO_SHEET]


def test_only_the_songs_asked_for_are_worked_on(conn, cfg, tmp_path):
    # caracole autochords --song, and the library page's sheet from a YouTube video: one song, now.
    one = with_audio(conn, tmp_path, add_song(conn, "Nick Cani", "Vikingos veganos"), name="one.wav")
    other = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="other.wav")
    rec = FakeRecognizer()
    stats = run(conn, cfg, rec, only={one.id})
    assert rec.calls == [Path(one.audio_path)]
    assert (stats.generated, stats.skipped, stats.failed) == (1, 0, 0)  # the other song counts nowhere
    assert get_song(conn, other.id).autochords_mtime is None and kept_files(conn, other.id) == []


def test_a_run_for_one_song_keeps_the_other_songs_failures_for_the_to_do_page(conn, cfg, tmp_path):
    broken = with_audio(conn, tmp_path, add_song(conn, "A", "Broken Download"), name="broken.wav")
    one = with_audio(conn, tmp_path, add_song(conn, "Nick Cani", "Vikingos veganos"), name="one.wav")
    run(conn, cfg, FakeRecognizer(fail_on=("broken.wav", "one.wav")))
    assert sorted(f["song"] for f in kv_get_json(conn, STATUS)["failed"]) == [
        "A - Broken Download", "Nick Cani - Vikingos veganos"]
    # A new download for the one song, which reads now: its failure goes, the other stays.
    update_song(conn, one.id, audio_mtime=get_song(conn, one.id).audio_mtime + 60)
    stats = run(conn, cfg, FakeRecognizer(), only={one.id})
    assert stats.generated == 1 and stats.failures == []
    assert [f["song"] for f in kv_get_json(conn, STATUS)["failed"]] == ["A - Broken Download"]
    assert kv_get(conn, failed_key(broken)) is not None


def test_a_human_sheet_stops_regeneration(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))
    run(conn, cfg)
    keep_human_sheet(conn, cfg, s)
    update_song(conn, s.id, audio_mtime=get_song(conn, s.id).audio_mtime + 60)
    rec = FakeRecognizer()
    assert run(conn, cfg, rec).skipped == 1
    assert rec.calls == []


# --- lyrics ----------------------------------------------------------------------------------

SYNCED = "[00:00.50]Walking down the river road\n[00:05.20]Singing to the morning light\n"


def test_synced_lyrics_used_when_their_duration_matches_the_audio(conn, cfg, tmp_path):
    s = with_audio(
        conn,
        tmp_path,
        add_song(conn, "Nobody", "River Road"),
        seconds=10.0,
        lyrics_status="found",
        lyrics_json=lyrics_json(synced=SYNCED, duration=11.5),
    )
    run(conn, cfg)
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert "[Lyrics]" not in lines
    i = lines.index("Walking down the river road")
    j = lines.index("Singing to the morning light")
    assert lines[i - 1].startswith("[ch]C[/ch]") and lines[j - 1].startswith("[ch]G[/ch]")
    assert get_version(conn, kept_files(conn, s.id)[0].version_id).raw["lyrics"] == "synced"


def test_lyrics_that_time_each_word_put_each_chord_over_its_word(conn, cfg, tmp_path):
    synced = (
        "[00:00.50]<00:00.50>Walking <00:01.50>down <00:02.00>the <00:03.00>river <00:04.00>road\n"
        "[00:05.20]Singing to the morning light\n"
    )
    s = with_audio(
        conn,
        tmp_path,
        add_song(conn, "Nobody", "River Road"),
        seconds=10.0,
        lyrics_status="found",
        lyrics_json=lyrics_json(synced=synced, duration=10.0),
    )
    run(conn, cfg, Heard((0.0, 3.0, "C"), (3.0, 10.0, "G")))
    lines = auto_sheet(cfg, conn, s).splitlines()
    i = lines.index("Walking down the river road")
    # G comes in with "river"; laid out by its time in the line alone, it would go 3 letters before.
    assert lines[i - 1] == "[ch]C[/ch]" + " " * 16 + "[ch]G[/ch]"


def test_synced_lyrics_within_the_tolerance_are_laid_out_as_ever_with_no_shift_looked_for(
        conn, cfg, tmp_path, monkeypatch):
    import caracole.autochords.sheet as ac_sheet
    from caracole.autochords import build_sheet

    def no_alignment(*args, **kwargs):
        raise AssertionError("no shift is looked for when the lengths agree")

    monkeypatch.setattr(ac_sheet, "lyrics_offset", no_alignment)
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), seconds=10.0, lyrics_status="found",
                   lyrics_json=lyrics_json(synced=SYNCED, duration=11.5))
    run(conn, cfg)
    assert auto_sheet(cfg, conn, s) == build_sheet(
        FakeRecognizer().recognize(s.audio_path), title="River Road", artist="Nobody", synced=SYNCED,
        plain="Walking down the river road\nSinging to the morning light", beats=BEATS, downbeats=DOWNBEATS,
        source="Tempo: 120 bpm")
    raw = get_version(conn, kept_files(conn, s.id)[0].version_id).raw
    assert raw["lyrics"] == "synced" and "lyrics_shift" not in raw


# A song at 120 BPM whose audio has 12 s of talk first, which BTC hears as no chord: then 16 bars
# of C G Am F, a line sung every two bars from its first. LRCLIB timed the lines for the release,
# which starts with the band and ends 2 s after it.
TALK = 12.0
BAND = [(TALK + 2.0 * k, TALK + 2.0 * (k + 1), ("C", "G", "Am", "F")[k % 4]) for k in range(16)]
SUNG = ["One for the longships", "two for the oars", "three for the lentils", "four for the shores",
        "Five for the fjords", "six for the snow", "seven for the turnips", "eight rows to go"]
RELEASE_LRC = "".join(f"[00:{4 * k:02d}.00]{line}\n" for k, line in enumerate(SUNG)) + "[00:32.00]\n"
TALKED_BEATS = [TALK + 0.5 * k for k in range(69)]


def talk_first(conn, tmp_path, *, name=None):
    return with_audio(conn, tmp_path, add_song(conn, "Nobody", "Longships"), seconds=TALK + 34.0, name=name,
                      lyrics_status="found", lyrics_json=lyrics_json(synced=RELEASE_LRC, duration=34.0))


def test_synced_lyrics_for_audio_with_a_talk_first_are_shifted_to_fit_it(conn, cfg, tmp_path):
    s = talk_first(conn, tmp_path)
    run(conn, cfg, Heard((0.0, TALK, "N"), *BAND), lambda path: (TALKED_BEATS, TALKED_BEATS[::4]))
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[:3] == ["auto-generated, unverified", "Nobody - Longships",
                         "Lyrics' timing shifted 12.0 s later to fit this audio"]
    assert "[Lyrics]" not in lines
    for line, chord in zip(SUNG, ("C", "Am", "C", "Am", "C", "Am", "C", "Am"), strict=True):
        assert lines[lines.index(line) - 1].startswith(f"[ch]{chord}[/ch]"), line
    raw = get_version(conn, kept_files(conn, s.id)[0].version_id).raw
    assert (raw["lyrics"], raw["lyrics_shift"]) == ("synced", 12.0)


def test_shifted_lyrics_that_time_each_word_keep_each_chord_over_its_word(conn, cfg, tmp_path):
    # G comes in 2 s into the first line, with "home": laid out by its time in the line alone, it
    # would go over "longship".
    words = "[00:00.00]<00:00.00>Row <00:00.30>the <00:00.60>longship <00:02.00>home\n"
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Longships"), seconds=TALK + 34.0,
                   lyrics_status="found",
                   lyrics_json=lyrics_json(synced=words + RELEASE_LRC.split("\n", 1)[1], duration=34.0))
    run(conn, cfg, Heard((0.0, TALK, "N"), *BAND), lambda path: (TALKED_BEATS, TALKED_BEATS[::4]))
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[2] == "Lyrics' timing shifted 12.0 s later to fit this audio"
    i = lines.index("Row the longship home")
    assert lines[i - 1] == "[ch]C[/ch]" + " " * 16 + "[ch]G[/ch]"


def test_a_youtube_sheet_says_the_shift_on_the_line_after_the_one_that_names_its_video(conn, cfg, tmp_path):
    from caracole.db import kv_set_json
    from caracole.render import _auto_sheet

    s = talk_first(conn, tmp_path, name="youtube/1-lzN7Thn3FV4.wav")
    video = {"id": "lzN7Thn3FV4", "title": "Longships", "channel": "Nobody", "duration": 46.0,
             "url": "https://www.youtube.com/watch?v=lzN7Thn3FV4"}
    kv_set_json(conn, f"youtube:{s.id}", {"video": video, "source": "pasted", "audio": s.audio_path})
    run(conn, cfg, Heard((0.0, TALK, "N"), *BAND), lambda path: (TALKED_BEATS, TALKED_BEATS[::4]))
    assert auto_sheet(cfg, conn, s).splitlines()[2:6] == [
        "Audio from YouTube: Longships (Nobody)", "Lyrics' timing shifted 12.0 s later to fit this audio",
        "Tempo: 120 bpm", ""]
    # The viewer draws the video in place of the credit's line; the shift stays, the sheet's first words.
    [kept] = kept_files(conn, s.id)
    sheet = _auto_sheet(conn, cfg.library_dir, kept)
    assert sheet.credit == "Audio from YouTube: Longships (Nobody)"
    assert sheet.markup.startswith("Lyrics' timing shifted 12.0 s later to fit this audio\n")


def test_synced_lyrics_no_shift_fits_clearly_give_way_to_the_plain_ones(conn, cfg, tmp_path):
    # The band plays from the first second to the last, the same four chords throughout: twelve
    # seconds more of it at the start fit the lines as well as twelve more at the end.
    s = talk_first(conn, tmp_path)
    band = [(2.0 * k, 2.0 * (k + 1), ("C", "G", "Am", "F")[k % 4]) for k in range(23)]
    beats = [0.5 * k for k in range(93)]
    run(conn, cfg, Heard(*band), lambda path: (beats, beats[::4]))
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[2:5] == ["Tempo: 120 bpm", "", "[Chords]"] and lines[lines.index("[Lyrics]") + 1] == SUNG[0]
    raw = get_version(conn, kept_files(conn, s.id)[0].version_id).raw
    assert raw["lyrics"] == "plain" and "lyrics_shift" not in raw


def test_a_length_that_cant_be_read_after_the_models_is_caracoles_error_never_the_files(
    conn, cfg, tmp_path, monkeypatch
):
    # The models read the file; reading its length after them fails (the file went between the two, say): that is
    # caracole's error, as it was before the sheet half moved (E11), never the file's: nothing is filed against its
    # audio, so the same file, back with the same mtime, is tried again; the song stays due and the run fails.
    import caracole.autochords.run as ac_run
    from caracole.autochords.run import _skip_reason

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))

    def vanished(path):
        raise FileNotFoundError(f"[Errno 2] No such file or directory: {str(path)!r}")

    monkeypatch.setattr(ac_run, "read_audio", vanished)
    recognizer, beats = FakeRecognizer(), FakeBeats()
    stats = run(conn, cfg, recognizer, beats)
    assert recognizer.calls == beats.calls == [Path(s.audio_path)]
    assert kv_get(conn, failed_key(s)) is None
    assert (stats.generated, stats.failed, stats.failures) == (0, 1, [])
    [error] = stats.errors
    assert error.startswith("Nobody - River Road: FileNotFoundError: ")
    assert kept_files(conn, s.id) == []
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) is None


def test_a_shift_that_fails_to_be_found_leaves_the_plain_lyrics_and_blames_no_purchase(
        conn, cfg, tmp_path, monkeypatch, caplog):
    import caracole.autochords.sheet as ac_sheet

    def broken(*args, **kwargs):
        raise ZeroDivisionError("a bug")

    monkeypatch.setattr(ac_sheet, "lyrics_offset", broken)
    s = talk_first(conn, tmp_path)
    stats = run(conn, cfg, Heard((0.0, TALK, "N"), *BAND), lambda path: (TALKED_BEATS, TALKED_BEATS[::4]))
    assert (stats.generated, stats.failures) == (1, [])
    assert "[Lyrics]" in auto_sheet(cfg, conn, s).splitlines()
    assert kv_get(conn, failed_key(s)) is None
    assert "ZeroDivisionError: a bug" in caplog.text


def test_plain_lyrics_used_when_the_synced_duration_does_not_match(conn, cfg, tmp_path):
    # LRCLIB's record is another cut of the song, and two lines are too few to tell where they go.
    s = with_audio(
        conn,
        tmp_path,
        add_song(conn, "Nobody", "River Road"),
        seconds=10.0,
        lyrics_status="found",
        lyrics_json=lyrics_json(synced=SYNCED, duration=12.5),
    )
    run(conn, cfg)
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[2:5] == ["Tempo: 120 bpm", "", "[Chords]"]
    assert lines[lines.index("[Lyrics]") + 1 :] == [
        "Walking down the river road",
        "Singing to the morning light",
    ]
    assert get_version(conn, kept_files(conn, s.id)[0].version_id).raw["lyrics"] == "plain"


def test_plain_only_chinese_lyrics(conn, cfg, tmp_path):
    plain = "範例歌詞 第一行\n範例歌詞 第二行"
    s = with_audio(
        conn,
        tmp_path,
        add_song(conn, "宋冬野", "斑马斑马", duration_ms=253000),
        lyrics_status="found",
        lyrics_json=lyrics_json(plain=plain, duration=253.1),
    )
    assert run(conn, cfg).generated == 1
    song = get_song(conn, s.id)
    path = song_dir(cfg.library_dir, song) / AUTO_SHEET
    assert path == cfg.library_dir / "宋冬野" / "斑马斑马" / AUTO_SHEET
    text = path.read_text(encoding="utf-8")
    assert "宋冬野 - 斑马斑马" in text and text.endswith(
        "[Lyrics]\n範例歌詞 第一行\n範例歌詞 第二行\n"
    )
    assert song.status == "found"


def test_instrumental_gets_a_chord_chart_only(conn, cfg, tmp_path):
    s = with_audio(
        conn,
        tmp_path,
        add_song(conn, "A", "Interlude"),
        lyrics_status="instrumental",
        lyrics_json=lyrics_json(instrumental=True),
    )
    run(conn, cfg)
    text = auto_sheet(cfg, conn, s)
    assert "[Chords]" in text and "[Lyrics]" not in text


@pytest.mark.usefixtures("before_heard")
def test_sheet_made_before_the_lyrics_arrived_is_made_again_once(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))  # lyrics still pending
    run(conn, cfg)
    assert "[Lyrics]" not in auto_sheet(cfg, conn, s)

    update_song(
        conn, s.id, lyrics_status="found", lyrics_json=lyrics_json(plain="Finally the words")
    )
    rec = FakeRecognizer()
    assert run(conn, cfg, rec).generated == 1
    assert "Finally the words" in auto_sheet(cfg, conn, s)

    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


def auto_raw(conn, song) -> dict:
    return get_version(conn, next(f.version_id for f in kept_files(conn, song.id) if f.name == AUTO_SHEET)).raw


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_asked_for_beside_is_marked_asked_and_keeps_the_mark_when_made_again(conn, cfg, tmp_path):
    # A sheet from a video or a file the owner chose (beside): its raw says so, which a complete human sheet respects
    # (versions.asked_for); made again for other words, who asked for it is unchanged. The passes caracole runs by
    # itself, and `caracole autochords --song`, mark none.
    asked = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="asked.wav")
    alone = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Hill Song"), name="alone.wav")
    named = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Lake Song"), name="named.wav")
    assert run(conn, cfg, only={asked.id}, beside=True).generated == 1
    assert run(conn, cfg, only={named.id}).generated == 1
    assert run(conn, cfg).generated == 1
    assert auto_raw(conn, asked)["asked"] is True
    assert "asked" not in auto_raw(conn, alone) and "asked" not in auto_raw(conn, named)

    update_song(conn, asked.id, lyrics_status="found", lyrics_json=lyrics_json(plain="Up the hill\nDown again"))
    assert run(conn, cfg).generated == 1
    assert auto_raw(conn, asked)["asked"] is True


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_plain_lyrics_is_made_again_once_timed_ones_arrive(conn, cfg, tmp_path):
    # Timed lyrics put each chord over the word it is played on: the plain sheet is made again, once.
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(plain="Walking down the river road\nSinging to the morning light"))
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics"] == "plain" and "[Lyrics]" in auto_sheet(cfg, conn, s).splitlines()

    update_song(conn, s.id, lyrics_json=lyrics_json(synced=SYNCED, duration=10.0))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    assert auto_raw(conn, s)["lyrics"] == "synced" and "[Lyrics]" not in auto_sheet(cfg, conn, s).splitlines()

    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_timed_lyrics_that_dont_fit_the_audio_make_the_sheet_again_once_never_every_night(conn, cfg, tmp_path):
    # They are for another cut of the song, and no shift fits them: the sheet is made again over the plain lyrics,
    # once, and once more only when the timed lyrics change.
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(plain="Walking down the river road\nSinging to the morning light"))
    run(conn, cfg)
    update_song(conn, s.id, lyrics_json=lyrics_json(synced=SYNCED, duration=12.5))
    assert run(conn, cfg).generated == 1
    assert auto_raw(conn, s)["lyrics"] == "plain"
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])

    other = SYNCED.replace("river road", "river bend")
    update_song(conn, s.id, lyrics_json=lyrics_json(synced=other, duration=12.5))
    assert run(conn, cfg).generated == 1
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


def test_a_plain_sheet_made_beside_timed_lyrics_that_didnt_fit_stays_as_it_is(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(synced=SYNCED, duration=12.5))
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics"] == "plain"
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_an_older_plain_sheet_beside_timed_lyrics_is_made_again_once(conn, cfg, tmp_path):
    # An older caracole kept no word of the timed lyrics a sheet was made beside: whether they came after it or
    # didn't fit, it is made again once, and then knows.
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(synced=SYNCED, duration=12.5))
    run(conn, cfg)
    vid = next(f.version_id for f in kept_files(conn, s.id) if f.name == AUTO_SHEET)
    conn.execute("UPDATE versions SET raw = json_remove(raw, '$.synced_lyrics') WHERE id = ?", (vid,))
    assert run(conn, cfg).generated == 1
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_lyrics_replaced_by_other_words_is_made_again_once(conn, cfg, tmp_path):
    # A pick of other lyrics replaces the words the sheet was made over: once more, over the new words, and then the
    # sheet is up to date again. The same words timed otherwise are no other words.
    timed = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="timed.wav",
                       lyrics_status="found", lyrics_json=lyrics_json(synced=SYNCED))
    plain = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Hill Song"), name="plain.wav",
                       lyrics_status="found", lyrics_json=lyrics_json(plain="Up the hill\nDown again"))
    assert run(conn, cfg).generated == 2
    assert (auto_raw(conn, timed)["lyrics"], auto_raw(conn, plain)["lyrics"]) == ("synced", "plain")
    assert all(len(auto_raw(conn, s)["lyrics_key"]) == 16 for s in (timed, plain))

    retimed = SYNCED.replace("[00:05.20]", "[00:05.40]")
    update_song(conn, timed.id, lyrics_json=lyrics_json(synced=retimed))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (2, [])

    other = "[00:00.50]Rolling down the river bend\n[00:05.20]Calling to the evening light\n"
    update_song(conn, timed.id, lyrics_json=lyrics_json(synced=other))
    update_song(conn, plain.id, lyrics_json=lyrics_json(plain="Over the hill\nNever again"))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, sorted(rec.calls)) == (2, sorted([Path(timed.audio_path),
                                                                           Path(plain.audio_path)]))
    assert "Rolling down the river bend" in auto_sheet(cfg, conn, timed)
    assert "Over the hill" in auto_sheet(cfg, conn, plain) and "Up the hill" not in auto_sheet(cfg, conn, plain)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (2, [])


def test_a_sheet_made_before_it_kept_a_lyrics_key_is_up_to_date_with_other_words(conn, cfg, tmp_path):
    # An older caracole kept no key of the words: the sheet isn't made again for that alone.
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(synced=SYNCED))
    run(conn, cfg)
    vid = next(f.version_id for f in kept_files(conn, s.id) if f.name == AUTO_SHEET)
    conn.execute("UPDATE versions SET raw = json_remove(raw, '$.lyrics_key') WHERE id = ?", (vid,))
    other = "[00:00.50]Rolling down the river bend\n[00:05.20]Calling to the evening light\n"
    update_song(conn, s.id, lyrics_json=lyrics_json(synced=other))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])
    assert "lyrics_key" not in auto_raw(conn, s)


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_laid_out_by_characters_over_lyrics_wider_than_them_is_made_again_once(conn, cfg, tmp_path):
    # An older caracole wrote a chord over a Chinese line at its character's index, half its display column, so
    # the converted sheet had it on an earlier character: such a sheet is made again, once. One over lines of
    # letters one column wide each was right as it was.
    zh = with_audio(conn, tmp_path, add_song(conn, "宋冬野", "斑马斑马"), name="zh.wav", lyrics_status="found",
                    lyrics_json=lyrics_json(synced="[00:00.50]第一行歌词在这里\n[00:05.20]第二行歌词在这里\n"))
    en = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="en.wav", lyrics_status="found",
                    lyrics_json=lyrics_json(synced=SYNCED))
    assert run(conn, cfg).generated == 2
    for s in (zh, en):  # as an older caracole kept them, with nothing to say how their columns count
        vid = next(f.version_id for f in kept_files(conn, s.id) if f.name == AUTO_SHEET)
        assert get_version(conn, vid).raw["columns"] == "display"
        conn.execute("UPDATE versions SET raw = json_remove(raw, '$.columns') WHERE id = ?", (vid,))
    rec = FakeRecognizer()
    stats = run(conn, cfg, rec)
    assert (stats.generated, stats.skipped, rec.calls) == (1, 1, [Path(zh.audio_path)])
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (2, [])


TRANSCRIBED = (
    "[00:00.50]<00:00.50>Walking <00:01.50>down <00:02.00>the <00:03.00>river <00:04.00>road\n"
    "[00:05.20]<00:05.20>Singing <00:06.00>to <00:06.50>the <00:07.00>morning <00:08.00>light\n"
)


def transcribed(conn, song, lrc=TRANSCRIBED, *, made_at="2026-11-20T01:00:00Z"):
    """Keep a transcript of the song's current audio, as caracole transcribe does."""
    from caracole.autochords.transcript import Transcript, keep_transcript

    keep_transcript(conn, song, Transcript(lrc=lrc, audio=song.audio_path or "", audio_mtime=song.audio_mtime,
                                           model="whisper-large-v3", language="en", device="cpu",
                                           words_dropped=0, made_at=made_at))


def test_a_song_with_no_lyrics_and_a_transcript_gets_its_chords_over_the_transcribed_words(conn, cfg, tmp_path):
    from caracole.autochords.transcript import NOTE

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), seconds=10.0)
    transcribed(conn, s)
    run(conn, cfg, Heard((0.0, 3.0, "C"), (3.0, 10.0, "G")))
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[lines.index("Nobody - River Road") + 1] == NOTE
    i = lines.index("Walking down the river road")
    assert lines[i - 1] == "[ch]C[/ch]" + " " * 16 + "[ch]G[/ch]"  # each chord over its word
    assert "Singing to the morning light" in lines and "[Lyrics]" not in lines
    raw = auto_raw(conn, s)
    assert (raw["lyrics"], raw["lyrics_source"], raw["transcript"], raw["transcript_made_at"]) == (
        "synced", "transcript", TRANSCRIBED, "2026-11-20T01:00:00Z")
    assert "lyrics_shift" not in raw


def test_a_sheet_over_a_transcript_keeps_no_lyrics_key(conn, cfg, tmp_path):
    # Its words are the transcript's, which transcript_made_at follows; a chart keeps none either.
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="heard.wav")
    chart = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Hill Song"), name="chart.wav")
    transcribed(conn, s)
    assert run(conn, cfg).generated == 2
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    assert auto_raw(conn, chart)["lyrics"] == "none"
    assert "lyrics_key" not in auto_raw(conn, s) and "lyrics_key" not in auto_raw(conn, chart)


def test_a_sites_lyrics_win_over_the_transcript(conn, cfg, tmp_path):
    from caracole.autochords.transcript import NOTE

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(plain="Other words entirely"))
    transcribed(conn, s)
    run(conn, cfg)
    text = auto_sheet(cfg, conn, s)
    lines = text.splitlines()
    assert "[Lyrics]" in lines and "Other words entirely" in text and "Walking down" not in text
    assert NOTE not in text
    raw = auto_raw(conn, s)
    assert raw["lyrics"] == "plain" and not {"lyrics_source", "transcript", "transcript_made_at"} & raw.keys()


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_a_transcript_is_made_again_once_a_site_has_lyrics(conn, cfg, tmp_path):
    from caracole.autochords.transcript import NOTE

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    transcribed(conn, s)
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])

    update_song(conn, s.id, lyrics_status="found", lyrics_json=lyrics_json(plain="A site's words"))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    text = auto_sheet(cfg, conn, s)
    assert "A site's words" in text and NOTE not in text and "Walking down" not in text
    assert "lyrics_source" not in auto_raw(conn, s) and "transcript" not in auto_raw(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_a_transcript_is_made_again_once_a_site_has_timed_lyrics(conn, cfg, tmp_path):
    # Both sheets are "synced": the site's timed words win all the same, each chord over its word.
    from caracole.autochords.transcript import NOTE

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), seconds=10.0)
    transcribed(conn, s)
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"

    timed = "[00:00.50]Strolling along the river road\n[00:05.20]Calling to the evening light\n"
    update_song(conn, s.id, lyrics_status="found", lyrics_json=lyrics_json(synced=timed, duration=10.0))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    text = auto_sheet(cfg, conn, s)
    assert "Strolling along the river road" in text.splitlines() and "Walking down" not in text and NOTE not in text
    raw = auto_raw(conn, s)
    assert raw["lyrics"] == "synced" and not {"lyrics_source", "transcript", "transcript_made_at"} & raw.keys()
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_a_transcript_goes_back_to_its_chart_once_the_transcript_is_gone(conn, cfg, tmp_path):
    from caracole.autochords.transcript import NOTE, TRANSCRIPT
    from caracole.db import kv_delete

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    transcribed(conn, s)
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    kv_delete(conn, f"{TRANSCRIPT}{s.id}")
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    text = auto_sheet(cfg, conn, s)
    assert NOTE not in text and "Walking down" not in text
    raw = auto_raw(conn, s)
    assert raw["lyrics"] == "none" and not {"lyrics_source", "transcript", "transcript_made_at"} & raw.keys()
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_none_is_made_again_once_a_transcript_comes(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics"] == "none"
    transcribed(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_one_transcript_is_made_again_over_a_newer_one(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    transcribed(conn, s)
    run(conn, cfg)
    newer = TRANSCRIBED.replace("Walking", "Running")
    transcribed(conn, s, newer, made_at="2026-11-21T01:00:00Z")
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    assert "Running down the river road" in auto_sheet(cfg, conn, s)
    assert auto_raw(conn, s)["transcript_made_at"] == "2026-11-21T01:00:00Z"
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


def instrumental(conn, song):
    update_song(conn, song.id, lyrics_status="instrumental", lyrics_json=lyrics_json(instrumental=True))


def test_a_sites_instrumental_verdict_wins_over_a_transcript(conn, cfg, tmp_path):
    from caracole.autochords.transcript import NOTE

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    instrumental(conn, s)
    transcribed(conn, s)
    run(conn, cfg)
    text = auto_sheet(cfg, conn, s)
    assert NOTE not in text and "Walking down" not in text
    raw = auto_raw(conn, s)
    assert raw["lyrics"] == "none" and not {"lyrics_source", "transcript", "transcript_made_at"} & raw.keys()


@pytest.mark.usefixtures("before_heard")
def test_a_sheet_over_a_transcript_is_made_again_once_the_song_is_instrumental(conn, cfg, tmp_path):
    from caracole.autochords.transcript import transcript_of

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    transcribed(conn, s)
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    instrumental(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    assert "lyrics_source" not in auto_raw(conn, s) and "Walking down" not in auto_sheet(cfg, conn, s)
    assert transcript_of(conn, get_song(conn, s.id)) is not None  # kept, unused
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


def test_a_chart_of_an_instrumental_song_is_not_made_again_for_its_kept_transcript(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    instrumental(conn, s)
    run(conn, cfg)
    transcribed(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


def test_a_transcript_of_other_audio_is_not_used(conn, cfg, tmp_path):
    from caracole.autochords.transcript import NOTE

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="first.wav")
    transcribed(conn, s)
    # The audio is replaced after it was transcribed: the old words are of another recording.
    other = with_audio(conn, tmp_path, s, seconds=12.0, name="second.wav")
    run(conn, cfg)
    text = auto_sheet(cfg, conn, other)
    assert NOTE not in text and "Walking down" not in text and "lyrics_source" not in auto_raw(conn, other)
    assert auto_raw(conn, other)["lyrics"] == "none"


def test_a_sheet_over_a_transcript_whose_audio_was_replaced_goes_back_to_its_chart(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), name="first.wav")
    transcribed(conn, s)
    run(conn, cfg)
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    other = with_audio(conn, tmp_path, s, seconds=12.0, name="second.wav")
    assert run(conn, cfg).generated == 1
    assert "lyrics_source" not in auto_raw(conn, other) and auto_raw(conn, other)["lyrics"] == "none"


def test_missing_lyrics_are_not_waited_for(conn, cfg, tmp_path):
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"), lyrics_status="missing")
    assert run(conn, cfg).generated == 1
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])
    assert get_song(conn, s.id).status == "found"


def test_build_sheet_gets_the_song_beats_and_lyrics(conn, cfg, tmp_path, monkeypatch):
    import caracole.autochords.sheet as ac_sheet

    seen = {}

    def spy(segments, **kwargs):
        seen.update(kwargs, segments=list(segments))
        return "auto-generated, unverified\nA - T\n"

    monkeypatch.setattr(ac_sheet, "build_sheet", spy)
    with_audio(
        conn,
        tmp_path,
        add_song(conn, "Nobody", "River Road - Remastered 2011"),
        lyrics_status="found",
        lyrics_json=lyrics_json(synced=SYNCED, duration=10.0),
    )
    run(conn, cfg)
    assert seen["segments"] == [ChordSegment(0.0, 5.0, "C"), ChordSegment(5.0, 10.0, "G")]
    assert (seen["title"], seen["artist"]) == ("River Road - Remastered 2011", "Nobody")
    assert seen["synced"] == SYNCED
    assert seen["synced_words"] is None  # its lines time no word
    assert seen["plain"] == "Walking down the river road\nSinging to the morning light"
    assert (seen["beats"], seen["downbeats"]) == (BEATS, DOWNBEATS)


# --- the models ------------------------------------------------------------------------------


def test_default_models_are_built_once_from_the_config(conn, cfg, tmp_path, monkeypatch):
    import caracole.autochords.run as ac_run

    built, tracked = [], []

    class Recognizer(FakeRecognizer):
        def __init__(self, weights, *, device="cpu"):
            super().__init__()
            built.append((Path(weights), device))

    def detect_beats(path, checkpoint, *, device="cpu"):
        tracked.append((Path(path), Path(checkpoint), device))
        return BEATS, DOWNBEATS

    monkeypatch.setattr(ac_run, "BTCRecognizer", Recognizer)
    monkeypatch.setattr(ac_run, "detect_beats", detect_beats)
    weights, checkpoint = tmp_path / "btc.pt", tmp_path / "final0.ckpt"
    weights.write_bytes(b"weights")
    checkpoint.write_bytes(b"checkpoint")
    cfg = replace(
        cfg,
        autochords=AutochordsConfig(
            btc_weights=weights, beat_checkpoint=checkpoint, device="cuda:1"
        ),
    )
    songs = [with_audio(conn, tmp_path, add_song(conn, "A", title)) for title in ("One", "Two")]

    assert autochords_pending(conn, cfg).generated == 2
    assert built == [(weights, "cuda:1")]
    sha = __import__("hashlib").sha256(b"checkpoint").hexdigest()[:16]
    assert {auto_raw(conn, s)["models"]["beats"] for s in songs} == {f"beat_this final0@{sha}"}
    # A test tone first (test_default_models_first_read_a_test_tone), then each song.
    tone, *rest = tracked
    assert tone[1:] == (checkpoint, "cuda:1")
    assert sorted(rest) == sorted((Path(s.audio_path), checkpoint, "cuda:1") for s in songs)


def test_default_models_first_read_a_test_tone(conn, cfg, tmp_path, monkeypatch):
    import caracole.autochords.run as ac_run

    heard = []

    def hear(model, path):
        with wave.open(str(path)) as w:
            heard.append((model, Path(path), w.getnframes() / w.getframerate()))

    class Recognizer(FakeRecognizer):
        def __init__(self, weights, *, device="cpu"):
            super().__init__()

        def recognize(self, path):
            hear("BTC", path)
            return super().recognize(path)

    def detect_beats(path, checkpoint, *, device="cpu"):
        hear("beat_this", path)
        return BEATS, DOWNBEATS

    monkeypatch.setattr(ac_run, "BTCRecognizer", Recognizer)
    monkeypatch.setattr(ac_run, "detect_beats", detect_beats)
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"), seconds=10.0)
    assert autochords_pending(conn, with_model_files(cfg, tmp_path)).generated == 1
    tone = heard[0][1]
    assert sorted(heard[:2]) == [("BTC", tone, 2.0), ("beat_this", tone, 2.0)]
    assert heard[2:] == [("BTC", Path(s.audio_path), 10.0), ("beat_this", Path(s.audio_path), 10.0)]
    assert not tone.exists()


def test_models_that_cannot_read_a_test_tone_are_a_setup_problem(conn, cfg, tmp_path, monkeypatch):
    # As under a sandbox that stops them (MemoryDenyWriteExecute, docs/deploy.md): every
    # file would fail, so none is blamed, and the purchase is made once the setup is fixed.
    import caracole.autochords.run as ac_run

    class Recognizer(FakeRecognizer):
        def __init__(self, weights, *, device="cpu"):
            super().__init__()

        def recognize(self, path):
            super().recognize(path)
            raise RuntimeError(f"could not create a primitive for {str(path)!r}")

    monkeypatch.setattr(ac_run, "BTCRecognizer", Recognizer)
    monkeypatch.setattr(
        ac_run, "detect_beats", lambda path, checkpoint, device="cpu": (BEATS, DOWNBEATS)
    )
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))
    stats = autochords_pending(conn, with_model_files(cfg, tmp_path))
    assert (stats.generated, stats.failed, stats.failures) == (0, 1, [])
    assert stats.errors == [
        "BTC fails on a test tone: RuntimeError: could not create a primitive for 'test-tone.wav'"
    ]
    assert kv_get(conn, failed_key(s)) is None and kv_get_json(conn, STATUS)["failed"] == []

    rec = FakeRecognizer()
    assert run(conn, cfg, rec).generated == 1 and rec.calls == [Path(s.audio_path)]


# --- failures --------------------------------------------------------------------------------


def test_missing_weights_fail_every_pending_song_and_are_reported_once(conn, cfg, tmp_path, caplog):
    cfg = replace(
        cfg,
        autochords=AutochordsConfig(
            btc_weights=tmp_path / "nope.pt", beat_checkpoint=make_wav(tmp_path / "beats.ckpt", 0.1)
        ),
    )
    a = with_audio(conn, tmp_path, add_song(conn, "A", "One"))
    b = with_audio(conn, tmp_path, add_song(conn, "A", "Two"))
    keep_human_sheet(conn, cfg, with_audio(conn, tmp_path, add_song(conn, "A", "Three")))
    beats = FakeBeats()
    with caplog.at_level(logging.ERROR, logger="caracole.autochords.run"):
        stats = autochords_pending(conn, cfg, beats_fn=beats)
    assert (stats.generated, stats.skipped, stats.failed) == (0, 1, 2)
    assert len(stats.errors) == 1 and "BTC weights not found" in stats.errors[0]
    assert [r.getMessage().count("BTC weights not found") for r in caplog.records] == [1]
    assert beats.calls == []
    for s in (a, b):
        song = get_song(conn, s.id)
        assert (song.status, song.autochords_mtime) == ("wanted", None)
        assert kept_files(conn, s.id) == []


def test_unconfigured_models_say_how_to_configure_them(conn, cfg, tmp_path):
    with_audio(conn, tmp_path, add_song(conn, "A", "One"))
    stats = autochords_pending(conn, cfg)  # the cfg fixture has no [autochords] paths
    assert stats.failed == 1
    assert any("CARACOLE_BTC_WEIGHTS" in e for e in stats.errors)
    assert any("CARACOLE_BEAT_CHECKPOINT" in e for e in stats.errors)


def test_missing_beat_checkpoint_is_reported_once(conn, cfg, tmp_path):
    cfg = replace(cfg, autochords=AutochordsConfig(beat_checkpoint=tmp_path / "final0.ckpt"))
    for title in ("One", "Two"):
        with_audio(conn, tmp_path, add_song(conn, "A", title))
    rec = FakeRecognizer()
    stats = autochords_pending(conn, cfg, recognizer=rec)
    assert (stats.failed, rec.calls) == (2, [])
    assert stats.errors == [f"beat_this checkpoint not found: {tmp_path / 'final0.ckpt'}"]


def test_each_song_due_is_said_as_its_chords_are_worked_out_n_of_those_due(conn, cfg, tmp_path, caplog):
    # A song takes minutes: the journal (the command runs at -v) says which one, and how many are left, before each.
    done = with_audio(conn, tmp_path, add_song(conn, "A", "Done", added_at="2026-10-04T00:00:00Z"), name="done.wav")
    run(conn, cfg)  # up to date: no longer due
    with_audio(conn, tmp_path, add_song(conn, "A", "One", added_at="2026-10-03T00:00:00Z"), name="one.wav")
    with_audio(conn, tmp_path, add_song(conn, "A", "Two", added_at="2026-10-02T00:00:00Z"), name="two.wav")
    add_song(conn, "A", "No Audio", added_at="2026-10-01T00:00:00Z")
    with caplog.at_level(logging.INFO, logger="caracole.autochords.run"):
        stats = run(conn, cfg)
    assert stats.generated == 2 and done.id
    said = [r.getMessage() for r in caplog.records if r.getMessage().startswith("Working out")]
    assert said == ["Working out the chords of A - One (1 of 2)", "Working out the chords of A - Two (2 of 2)"]
    caplog.clear()
    one = get_song(conn, done.id)
    update_song(conn, one.id, audio_mtime=one.audio_mtime + 60)  # one song due alone: no count
    with caplog.at_level(logging.INFO, logger="caracole.autochords.run"):
        run(conn, cfg, only={one.id})
    assert [r.getMessage() for r in caplog.records if r.getMessage().startswith("Working out")] == [
        "Working out the chords of A - Done"]


def test_a_file_that_will_not_decode_fails_alone(conn, cfg, tmp_path, caplog):
    bad = with_audio(conn, tmp_path, add_song(conn, "A", "Broken Download"), name="bad.wav")
    good = with_audio(conn, tmp_path, add_song(conn, "A", "Fine"), name="good.wav")
    with caplog.at_level(logging.INFO, logger="caracole.autochords.run"):
        stats = run(conn, cfg, FakeRecognizer(fail_on=("bad.wav",)))
    assert (stats.generated, stats.failed, stats.errors) == (1, 1, [])
    assert failures(stats) == [("A - Broken Download", unreadable(bad.audio_path), bad.audio_path)]
    # Named in the journal, as a warning: the purchase's problem, not caracole's.
    named = [r.levelname for r in caplog.records if "Format not recognised" in r.getMessage()]
    assert named == ["WARNING"]
    song = get_song(conn, bad.id)
    assert (song.status, song.autochords_mtime, kept_files(conn, bad.id)) == ("wanted", None, [])
    assert get_song(conn, good.id).status == "found"


def test_a_bug_laying_out_the_sheet_blames_no_audio_and_the_song_stays_due(conn, cfg, tmp_path, monkeypatch):
    # What failed after the audio was heard is caracole's, never the file's: no "couldn't read", no kv record that
    # would leave the song alone until its file changes, and the run fails (exit 1, the unit's alert).
    import caracole.autochords.sheet as ac_sheet

    s = with_audio(conn, tmp_path, add_song(conn, "Estopa", "Vacaciones"), lyrics_status="missing")

    def broken(*args, **kwargs):
        raise ZeroDivisionError("division by zero")

    monkeypatch.setattr(ac_sheet, "build_sheet", broken)
    stats = run(conn, cfg)
    assert stats.generated == 0 and stats.failed == 1
    assert failures(stats) == []
    assert len(stats.errors) == 1 and "Estopa - Vacaciones" in stats.errors[0]
    assert kv_get_json(conn, failed_key(s)) is None
    monkeypatch.undo()
    assert run(conn, cfg).generated == 1  # still due: the next run makes its sheet


@pytest.mark.parametrize("change", ["downloaded again", "converted"])
def test_a_file_that_failed_is_tried_again_only_once_it_changes(conn, cfg, tmp_path, change):
    bad = with_audio(conn, tmp_path, add_song(conn, "A", "Broken Download"), name="bad.wav")
    run(conn, cfg, FakeRecognizer(fail_on=("bad.wav",)))

    # The same file on the nights after: not decoded again, and still listed.
    for _ in range(2):
        rec = FakeRecognizer(fail_on=("bad.wav",))
        stats = run(conn, cfg, rec)
        assert rec.calls == []
        assert (stats.generated, stats.skipped, stats.failed, stats.errors) == (0, 0, 1, [])
        assert failures(stats) == [
            ("A - Broken Download", unreadable(bad.audio_path), bad.audio_path)
        ]

    # What scan_music records when the file changes.
    if change == "downloaded again":  # under the same name, so only its mtime changes
        update_song(conn, bad.id, audio_mtime=get_song(conn, bad.id).audio_mtime + 60)
    else:  # converted to another file, and the original removed
        Path(bad.audio_path).unlink()
        flac = make_wav(tmp_path / "music" / "bad.flac")
        update_song(conn, bad.id, audio_path=str(flac), audio_mtime=os.stat(flac).st_mtime)
    rec = FakeRecognizer()
    stats = run(conn, cfg, rec)
    song = get_song(conn, bad.id)
    assert rec.calls == [Path(song.audio_path)]
    assert (stats.generated, stats.failed, failures(stats)) == (1, 0, [])
    assert song.status == "found" and kv_get(conn, failed_key(bad)) is None


def test_a_replacement_that_fails_too_is_listed_with_its_own_error(conn, cfg, tmp_path):
    bad = with_audio(conn, tmp_path, add_song(conn, "A", "Broken Download"), name="bad.wav")
    run(conn, cfg, FakeRecognizer(fail_on=("bad.wav",)))
    m4a = make_wav(tmp_path / "music" / "bad.m4a")
    update_song(conn, bad.id, audio_path=str(m4a), audio_mtime=os.stat(m4a).st_mtime)
    rec = FakeRecognizer(fail_on=("bad.m4a",))
    stats = run(conn, cfg, rec)
    assert rec.calls == [m4a]
    assert failures(stats) == [("A - Broken Download", unreadable(m4a), str(m4a))]
    rec = FakeRecognizer(fail_on=("bad.m4a",))
    assert (run(conn, cfg, rec).failed, rec.calls) == (1, [])


def test_each_run_records_its_outcome_for_the_to_do_page(conn, cfg, tmp_path):
    bad = with_audio(conn, tmp_path, add_song(conn, "宋冬野", "斑马斑马"), name="斑马斑马.m4a")
    with_audio(conn, tmp_path, add_song(conn, "A", "Fine"), name="fine.wav")
    keep_human_sheet(conn, cfg, with_audio(conn, tmp_path, add_song(conn, "A", "Charted")))
    add_song(conn, "A", "Not Bought")
    night = datetime(2026, 10, 18, 4, 12, tzinfo=UTC)
    run(conn, cfg, FakeRecognizer(fail_on=("斑马斑马.m4a",)), now=night)
    failed = [
        {"song": "宋冬野 - 斑马斑马", "error": unreadable(bad.audio_path), "audio": bad.audio_path}
    ]
    assert kv_get_json(conn, STATUS) == {
        "at": "2026-10-18T04:12:00Z",
        "generated": 1,
        "skipped": 1,
        "failed": failed,
        "heard": 0,
        "silent": 0,
        "transcribe_problem": None,
        "remeasured": [],
    }
    # The next night: one sheet up to date, one human sheet, the same unreadable file.
    run(conn, cfg, now=night.replace(day=19))
    assert kv_get_json(conn, STATUS) == {
        "at": "2026-10-19T04:12:00Z",
        "generated": 0,
        "skipped": 2,
        "failed": failed,
        "heard": 0,
        "silent": 0,
        "transcribe_problem": None,
        "remeasured": [],
    }


@pytest.mark.parametrize(
    ("error", "listed"),
    [
        (
            lambda path: RuntimeError("Could not open input\nffmpeg version 8.0\n…"),
            "RuntimeError: Could not open input",
        ),
        (lambda path: EOFError(), "EOFError"),
        (lambda path: ValueError("x" * 500), "ValueError: " + "x" * 287 + "…"),
        # The page shows where the file is, so the message only names it (torchcodec's, in full).
        (
            lambda path: RuntimeError(
                f"Failed to create AudioDecoder for {path}: SingleStreamDecoder, /build/source/src/"
                f"torchcodec/_core/SingleStreamDecoder.cpp:41, Could not open input file: {path} "
                "Invalid data found when processing input"
            ),
            (
                "RuntimeError: Failed to create AudioDecoder for 斑马斑马.mp3: SingleStreamDecoder, "
                "/build/source/src/torchcodec/_core/SingleStreamDecoder.cpp:41, Could not open "
                "input file: 斑马斑马.mp3 Invalid data found when processing input"
            ),
        ),
    ],
)
def test_the_listed_error_is_one_short_line(conn, cfg, tmp_path, error, listed):
    class Failing(FakeRecognizer):
        def recognize(self, path):
            raise error(path)

    folder = tmp_path / "Music" / "宋冬野" / "安和桥北"  # a long path, repeated in the message
    with_audio(conn, folder, add_song(conn, "A", "T"), name="斑马斑马.mp3")
    [(_, message, _)] = failures(run(conn, cfg, Failing()))
    assert message == listed


def test_a_failure_is_listed_only_while_the_song_still_needs_an_auto_sheet(conn, cfg, tmp_path):
    charted = with_audio(conn, tmp_path, add_song(conn, "A", "Charted Since"), name="a.wav")
    ignored = with_audio(conn, tmp_path, add_song(conn, "A", "Ignored Since"), name="b.wav")
    removed = with_audio(conn, tmp_path, add_song(conn, "A", "Removed Since"), name="c.wav")
    assert run(conn, cfg, FakeRecognizer(fail_on=("a.wav", "b.wav", "c.wav"))).failed == 3

    keep_human_sheet(conn, cfg, charted)
    update_song(conn, ignored.id, status="ignored")
    Path(removed.audio_path).unlink()
    update_song(conn, removed.id, audio_path=None, audio_mtime=None)  # as scan_music does
    stats = run(conn, cfg)
    assert (stats.skipped, stats.failed, stats.failures) == (2, 0, [])
    assert kv_get_json(conn, STATUS)["failed"] == []
    assert kv_get(conn, failed_key(removed)) is None  # the file is gone, and its failure with it

    # Wanted again, with the same file: still not worth decoding again.
    update_song(conn, ignored.id, status="wanted")
    rec = FakeRecognizer()
    stats = run(conn, cfg, rec)
    assert rec.calls == []
    assert failures(stats) == [
        ("A - Ignored Since", unreadable(ignored.audio_path), ignored.audio_path)
    ]


def test_missing_models_blame_no_purchase(conn, cfg, tmp_path):
    bad = with_audio(conn, tmp_path, add_song(conn, "A", "Broken Download"), name="bad.wav")
    run(conn, cfg, FakeRecognizer(fail_on=("bad.wav",)))
    new = with_audio(conn, tmp_path, add_song(conn, "A", "New Purchase"), name="new.wav")

    broken = replace(cfg, autochords=AutochordsConfig(btc_weights=tmp_path / "nope.pt"))
    stats = autochords_pending(conn, broken, beats_fn=FakeBeats())
    assert (stats.generated, stats.failed) == (0, 2)
    assert len(stats.errors) == 1 and "BTC weights not found" in stats.errors[0]
    # The file that failed on its own stays listed; the new one only waits for the models.
    assert failures(stats) == [("A - Broken Download", unreadable(bad.audio_path), bad.audio_path)]
    assert [f["song"] for f in kv_get_json(conn, STATUS)["failed"]] == ["A - Broken Download"]
    assert kv_get(conn, failed_key(new)) is None

    rec = FakeRecognizer(fail_on=("bad.wav",))
    assert run(conn, cfg, rec).generated == 1
    assert rec.calls == [Path(new.audio_path)]


def test_a_sheet_that_cannot_be_kept_is_not_blamed_on_the_purchase(
    conn, cfg, tmp_path, monkeypatch
):
    import caracole.autochords.run as ac_run

    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))

    def disk_full(*args, **kwargs):
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as m:
        m.setattr(ac_run, "keep_file", disk_full)
        stats = run(conn, cfg)
    assert (stats.generated, stats.failed, stats.failures) == (0, 1, [])
    assert stats.errors == ["A - T: OSError: [Errno 28] No space left on device"]
    assert kv_get_json(conn, STATUS)["failed"] == [] and kv_get(conn, failed_key(s)) is None
    # With space again, the same file is tried again.
    rec = FakeRecognizer()
    assert run(conn, cfg, rec).generated == 1 and rec.calls == [Path(s.audio_path)]


def test_nothing_pending_loads_no_model(conn, cfg, tmp_path):
    cfg = replace(cfg, autochords=AutochordsConfig(btc_weights=tmp_path / "nope.pt"))
    s = with_audio(conn, tmp_path, add_song(conn, "A", "T"))
    keep_human_sheet(conn, cfg, s)
    stats = autochords_pending(conn, cfg)
    assert (stats.generated, stats.skipped, stats.failed, stats.errors) == (0, 1, 0, [])


# --- a lookup goes between two songs -------------------------------------------------------------

LOOKUP = r"""
import sys
from pathlib import Path
from caracole.commands import _common
from caracole.config import load_config

cfg = load_config(Path(sys.argv[1]))
with _common.exclusive(cfg, "get Nobody - Lantern Shore", interactive=True):
    with open(sys.argv[2], "a", encoding="utf-8") as log:
        log.write("lookup\n")
"""


@pytest.mark.slow
def test_a_lookup_waiting_for_the_lock_takes_it_between_two_songs(conn, cfg, tmp_path):
    # A song's auto sheet takes minutes, and the unit runs for hours: a lookup never waits for all of it.
    import time

    from caracole.commands import _common

    from conftest import subprocess_pythonpath

    with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road", added_at="2026-10-02T00:00:00Z"),
               name="first.wav")
    with_audio(conn, tmp_path, add_song(conn, "Nobody", "Lantern Shore", added_at="2026-10-01T00:00:00Z"),
               name="second.wav")
    config = tmp_path / "caracole.toml"
    config.write_text(f'state_dir = "{cfg.state_dir}"\ncache_dir = "{cfg.cache_dir}"\n'
                      f'library_dir = "{cfg.library_dir}"\n', encoding="utf-8")
    log = tmp_path / "order.log"
    env = {**os.environ, "PYTHONPATH": subprocess_pythonpath(Path(__file__).parents[1] / "src")}
    lookups: list[subprocess.Popen] = []

    class Busy(FakeRecognizer):
        def recognize(self, path):
            with open(log, "a", encoding="utf-8") as out:
                out.write(Path(path).name + "\n")
            if not lookups:  # while the first song is worked on, a lookup asks for the lock
                lookups.append(subprocess.Popen([sys.executable, "-c", LOOKUP, str(config), str(log)], env=env))
                deadline = time.time() + 20
                while not _common.lookups_waiting(cfg) and time.time() < deadline:
                    time.sleep(0.05)
            return super().recognize(path)

    try:
        with _common.exclusive(cfg, "autochords"):
            stats = run(conn, cfg, recognizer=Busy(), between=lambda: _common.hand_over(cfg, conn))
        assert lookups[0].wait(30) == 0
    finally:
        for p in lookups:
            p.kill()
    assert stats.generated == 2
    assert log.read_text(encoding="utf-8").splitlines() == ["first.wav", "lookup", "second.wav"]


def test_after_a_handoff_the_songs_and_overrides_are_read_again(conn, cfg, tmp_path):
    with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road", added_at="2026-10-02T00:00:00Z"),
               name="first.wav")
    with_audio(conn, tmp_path, add_song(conn, "Nobody", "Lantern Shore", added_at="2026-10-01T00:00:00Z"),
               name="second.wav")
    calls = []

    def between() -> bool:  # a lookup had the lock, and you ignored the second song meanwhile
        calls.append(1)
        cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
        cfg.overrides_file.write_text('[ignore]\nsongs = ["Nobody - Lantern Shore"]\n', encoding="utf-8")
        return True

    recognizer = FakeRecognizer()
    stats = run(conn, cfg, recognizer=recognizer, overrides=Overrides(), between=between)
    assert calls == [1]  # between the two songs
    assert [p.name for p in recognizer.calls] == ["first.wav"] and stats.skipped == 1


def test_the_command_hands_the_lock_over_between_songs(tmp_path, monkeypatch, models_importable):
    import caracole.autochords.run as ac_run
    from caracole.commands import _common

    handed = []
    monkeypatch.setattr(_common, "hand_over", lambda cfg, conn=None: handed.append(conn is not None) or False)

    def pending(conn, cfg, **kwargs):
        kwargs["between"]()
        return AutoStats()

    monkeypatch.setattr(ac_run, "autochords_pending", pending)
    result = invoke(write_config(tmp_path))
    assert result.exit_code == 0, result.output
    assert handed == [True]


def test_the_pages_after_a_lookup_went_between_two_songs_read_overrides_toml_again(tmp_path, monkeypatch,
                                                                                   models_importable):
    # The lookup the command let go first pinned a tab (`caracole get --tab`): the pages it writes at its end go
    # by overrides.toml as the lookup left it.
    import caracole.autochords.run as ac_run
    import caracole.commands.autochords as cmd
    from caracole.commands import _common

    config = write_config(tmp_path)
    overrides_file = tmp_path / "lib" / "overrides.toml"
    seen = []

    def pending(conn, cfg, **kwargs):  # a lookup had the lock between two songs, and pinned a tab
        assert cfg.overrides_file == overrides_file
        overrides_file.parent.mkdir(parents=True, exist_ok=True)
        overrides_file.write_text('[pin]\n"Radiohead - Creep" = ["https://tabs.ultimate-guitar.com/tab/2"]\n',
                                  encoding="utf-8")
        monkeypatch.setattr(_common, "_handoffs", _common.handoffs() + 1)
        return AutoStats()

    monkeypatch.setattr(ac_run, "autochords_pending", pending)
    monkeypatch.setattr(cmd, "write_pages", lambda conn, cfg, overrides, now: seen.append([*overrides.pin.values()]))
    result = invoke(config)
    assert result.exit_code == 0, result.output
    assert seen == [[(2,)]]


def test_summary():
    assert (
        AutoStats(generated=2, skipped=5, failed=1).summary() == "2 generated, 5 skipped, 1 failed"
    )


# --- the command ------------------------------------------------------------------------------


def write_config(tmp_path: Path, **autochords: Path) -> Path:
    lines = [
        f'{k} = "{tmp_path / v}"'
        for k, v in (
            ("library_dir", "lib"),
            ("music_dir", "music"),
            ("state_dir", "state"),
            ("cache_dir", "cache"),
        )
    ]
    if autochords:
        lines.append("[autochords]")
        lines += [f'{k} = "{v}"' for k, v in autochords.items()]
    p = tmp_path / "caracole.toml"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def invoke(config: Path, *args: str):
    return CliRunner().invoke(build_app(), ["--config", str(config), "autochords", *args])


@pytest.fixture
def models_importable(monkeypatch):
    import caracole.commands.autochords as cmd

    monkeypatch.setattr(cmd, "find_spec", lambda name: object())
    # Only the model files a test configures: `nix develop .#autochords` sets both variables, and
    # its real beat_this would read the test tone (seconds, and torch in the test process).
    monkeypatch.delenv("CARACOLE_BTC_WEIGHTS", raising=False)
    monkeypatch.delenv("CARACOLE_BEAT_CHECKPOINT", raising=False)


def test_command_without_the_models_says_which_package_has_them(tmp_path, monkeypatch):
    import caracole.commands.autochords as cmd

    monkeypatch.setattr(cmd, "find_spec", lambda name: None if name == "torch" else object())
    result = invoke(write_config(tmp_path))
    assert result.exit_code == 1
    assert (
        "this caracole was built without auto-chords; use the flake's packages.autochords"
        in result.output
    )
    assert "torch" in result.output


def test_command_scans_music_then_generates(tmp_path, monkeypatch, models_importable):
    import caracole.autochords.run as ac_run

    class Recognizer(FakeRecognizer):
        def __init__(self, weights, *, device="cpu"):
            super().__init__()
            assert (Path(weights), device) == (tmp_path / "btc.pt", "cpu")

    monkeypatch.setattr(ac_run, "BTCRecognizer", Recognizer)
    monkeypatch.setattr(
        ac_run, "detect_beats", lambda path, checkpoint, device="cpu": (BEATS, DOWNBEATS)
    )
    (tmp_path / "btc.pt").write_bytes(b"weights")
    (tmp_path / "final0.ckpt").write_bytes(b"checkpoint")
    config = write_config(
        tmp_path, btc_weights=tmp_path / "btc.pt", beat_checkpoint=tmp_path / "final0.ckpt"
    )
    from caracole import db

    conn = db.connect(tmp_path / "state" / "caracole.sqlite")
    add_song(conn, "宋冬野", "斑马斑马", duration_ms=None)
    # Dropped into Music/ after the night's run: only the command's own scan links it.
    make_wav(tmp_path / "music" / "宋冬野 - 斑马斑马.wav", 3.0)

    result = invoke(config)
    assert result.exit_code == 0, result.output
    assert "Music: 1 file, 1 linked" in result.output
    assert "auto-chords: 1 generated, 0 skipped, 0 failed" in result.output
    assert (tmp_path / "lib" / "宋冬野" / "斑马斑马" / AUTO_SHEET).is_file()


def bought(tmp_path: Path):
    """The database, with a song whose purchase was dropped into Music/ after the night's run."""
    from caracole import db

    conn = db.connect(tmp_path / "state" / "caracole.sqlite")
    add_song(conn, "Nobody", "River Road", duration_ms=None)
    make_wav(tmp_path / "music" / "Nobody - River Road.wav", 3.0)
    return conn


def test_command_exits_0_when_a_purchase_cannot_be_read(tmp_path, monkeypatch, models_importable):
    # A file that will never decode is listed on the to-do page, not an alert every night.
    fake_default_models(monkeypatch, fail_on=("Nobody - River Road.wav",))
    conn = bought(tmp_path)
    config = write_config(tmp_path, **model_files(tmp_path))
    for _ in range(2):
        result = invoke(config)
        assert result.exit_code == 0, result.output
        assert "auto-chords: 0 generated, 0 skipped, 1 failed" in result.output
        failed = kv_get_json(conn, STATUS, {}).get("failed")
        assert [f["song"] for f in failed or []] == ["Nobody - River Road"]


def test_command_exits_1_when_the_weights_are_missing(tmp_path, models_importable):
    conn = bought(tmp_path)
    result = invoke(write_config(tmp_path, btc_weights=tmp_path / "missing.pt"))
    assert result.exit_code == 1, result.output
    assert "auto-chords: 0 generated, 0 skipped, 1 failed" in result.output
    assert kv_get_json(conn, STATUS, {}).get("failed") == []  # no purchase is blamed


def test_command_exits_1_when_the_beat_checkpoint_is_missing(
    tmp_path, monkeypatch, models_importable
):
    fake_default_models(monkeypatch)
    files = model_files(tmp_path)
    files["beat_checkpoint"].unlink()
    conn = bought(tmp_path)
    result = invoke(write_config(tmp_path, **files))
    assert result.exit_code == 1, result.output
    assert "auto-chords: 0 generated, 0 skipped, 1 failed" in result.output
    assert kv_get_json(conn, STATUS, {}).get("failed") == []


def test_command_exits_1_when_the_models_fail_on_a_test_tone(
    tmp_path, monkeypatch, models_importable
):
    import caracole.autochords.run as ac_run

    def broken(path, checkpoint, device="cpu"):
        raise RuntimeError("could not create a primitive")

    fake_default_models(monkeypatch)
    monkeypatch.setattr(ac_run, "detect_beats", broken)
    conn = bought(tmp_path)
    result = invoke(write_config(tmp_path, **model_files(tmp_path)))
    assert result.exit_code == 1, result.output
    assert kv_get_json(conn, STATUS, {}).get("failed") == []


def test_command_rewrites_the_todo_page_and_the_index(tmp_path, monkeypatch, models_importable):
    # caracole-autochords runs after the nightly run has written both pages: they must not
    # wait a night to show its sheets.
    fake_default_models(monkeypatch)
    bought(tmp_path)
    result = invoke(write_config(tmp_path, **model_files(tmp_path)))
    assert result.exit_code == 0, result.output
    todo = (tmp_path / "lib" / "_todo.md").read_text(encoding="utf-8")
    assert "1 song: 1 found, 0 wanted" in todo
    assert "Auto sheet text" in (tmp_path / "lib" / "index.html").read_text(encoding="utf-8")


def test_command_for_one_song(tmp_path, monkeypatch, models_importable):
    fake_default_models(monkeypatch)
    conn = bought(tmp_path)
    add_song(conn, "Nick Cani", "Vikingos veganos", duration_ms=None)
    make_wav(tmp_path / "music" / "Nick Cani - Vikingos veganos.wav", 3.0)
    config = write_config(tmp_path, **model_files(tmp_path))
    result = invoke(config, "--song", "nick cani - vikingos veganos")
    assert result.exit_code == 0, result.output
    assert "auto-chords: 1 generated, 0 skipped, 0 failed" in result.output
    assert (tmp_path / "lib" / "Nick Cani" / "Vikingos veganos" / AUTO_SHEET).is_file()
    assert not (tmp_path / "lib" / "Nobody" / "River Road" / AUTO_SHEET).exists()


def test_command_for_a_song_that_isnt_there_says_so(tmp_path, models_importable):
    bought(tmp_path)
    result = invoke(write_config(tmp_path, **model_files(tmp_path)), "--song", "Nobody - Nothing")
    assert result.exit_code == 1
    assert 'No song "Nobody - Nothing" in the library' in result.output


def test_command_lists_a_purchase_it_cant_read_on_the_todo_page_at_once(
    tmp_path, monkeypatch, models_importable
):
    fake_default_models(monkeypatch, fail_on=("Nobody - River Road.wav",))
    bought(tmp_path)
    result = invoke(write_config(tmp_path, **model_files(tmp_path)))
    assert result.exit_code == 0, result.output
    todo = (tmp_path / "lib" / "_todo.md").read_text(encoding="utf-8")
    assert "## Auto-chords couldn't read these purchases" in todo and "Nobody - River Road" in todo


def test_command_waits_for_another_caracole(tmp_path, monkeypatch, models_importable):
    import fcntl
    import threading

    fake_default_models(monkeypatch)
    bought(tmp_path)
    config = write_config(tmp_path, **model_files(tmp_path))
    lock = tmp_path / "state" / "caracole.lock"
    fd = os.open(lock, os.O_RDWR | os.O_CREAT)
    fcntl.flock(fd, fcntl.LOCK_EX)  # the nightly run, say, still writing the library
    results = []
    thread = threading.Thread(target=lambda: results.append(invoke(config)))
    try:
        thread.start()
        assert waiting_for(lock, thread.is_alive) and not (tmp_path / "lib" / "_todo.md").exists()
    finally:
        os.close(fd)
    thread.join(10)
    assert results and results[0].exit_code == 0, results and results[0].output
    assert "auto-chords: 1 generated" in results[0].output


def test_command_with_nothing_to_do(tmp_path, models_importable):
    from caracole import db

    result = invoke(write_config(tmp_path))
    assert result.exit_code == 0, result.output
    assert "auto-chords: 0 generated, 0 skipped, 0 failed" in result.output
    status = kv_get_json(db.connect(tmp_path / "state" / "caracole.sqlite"), STATUS, {})
    assert (status.get("generated"), status.get("skipped"), status.get("failed")) == (0, 0, [])


MODEL_PACKAGES = {"torch", "torchaudio", "librosa", "beat_this", "numpy", "soundfile"}


def model_packages_after(code: str, tmp_path: Path, *args: str) -> list[str]:
    """Run ``code`` in a fresh interpreter: its output lines, then the model packages imported."""
    src = Path(__file__).resolve().parents[1] / "src"
    # Keep the inherited PYTHONPATH: inside a Nix build, the dependencies are on it.
    pythonpath = os.pathsep.join(p for p in (str(src), os.environ.get("PYTHONPATH")) if p)
    env = {"HOME": str(tmp_path), "PATH": os.environ.get("PATH", ""), "PYTHONPATH": pythonpath}
    probe = f"\nprint(sorted({{m.split('.')[0] for m in sys.modules}} & {MODEL_PACKAGES!r}))\n"
    result = subprocess.run(
        [sys.executable, "-c", "import sys\n" + code + probe, *args],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return result.stdout.strip().splitlines()


@pytest.mark.slow
def test_registering_the_command_imports_no_model_packages(tmp_path):
    # Every command module is imported on every start, and the default package has no torch.
    code = (
        "import typer\nfrom caracole.commands import autochords\nautochords.register(typer.Typer())"
    )
    assert model_packages_after(code, tmp_path) == ["[]"]


@pytest.mark.slow
def test_a_night_with_nothing_due_imports_no_model_packages(conn, cfg, tmp_path):
    keep_human_sheet(conn, cfg, with_audio(conn, tmp_path, add_song(conn, "A", "Charted")))
    # The cfg fixture's directories, and model files that would fail if anything loaded them.
    code = (
        "from pathlib import Path\n"
        "from caracole import db\n"
        "from caracole.autochords.run import autochords_pending\n"
        "from caracole.config import load_config\n"
        "tmp = Path(sys.argv[1])\n"
        "env = {'HOME': str(tmp / 'home'), 'STATE_DIRECTORY': str(tmp / 'state')}\n"
        "env['CARACOLE_BTC_WEIGHTS'] = str(tmp / 'btc.pt')\n"
        "env['CARACOLE_BEAT_CHECKPOINT'] = str(tmp / 'final0.ckpt')\n"
        "cfg = load_config(None, env=env)\n"
        "print(autochords_pending(db.connect(cfg.db_path), cfg).summary())"
    )
    assert model_packages_after(code, tmp_path, str(tmp_path)) == [
        "0 generated, 1 skipped, 0 failed",
        "[]",
    ]


# --- the real models ---------------------------------------------------------------------------


@pytest.fixture
def real_models(cfg):
    """The cfg with the real model files; skips without them or their packages."""
    from test_autochords_models import BEAT_CHECKPOINT, BTC_WEIGHTS, libs_load

    if BTC_WEIGHTS is None or BEAT_CHECKPOINT is None or not libs_load():
        pytest.skip("needs torch, librosa, beat_this and both model files")
    return replace(
        cfg, autochords=AutochordsConfig(btc_weights=BTC_WEIGHTS, beat_checkpoint=BEAT_CHECKPOINT)
    )


def synthetic_song(tmp_path: Path):
    """C major for 5 s, then G major, over a 120 BPM drum pattern: (samples, sample rate)."""
    import soundfile as sf
    from test_autochords_models import _drums, _triads

    chords, sr = sf.read(_triads(tmp_path / "triads.wav"))
    drums, _ = sf.read(_drums(tmp_path / "drums.wav", seconds=10.0))
    mix = chords + 0.5 * drums[: len(chords)]
    return 0.9 * mix / abs(mix).max(), sr


def assert_chords_over_synced_lyrics(conn, cfg, audio: Path) -> None:
    """The real models on ``synthetic_song`` audio: C over the first timed line, then G."""
    s = add_song(conn, "Nobody", "River Road", duration_ms=10000)
    update_song(
        conn,
        s.id,
        audio_path=str(audio),
        audio_mtime=os.stat(audio).st_mtime,
        lyrics_status="found",
        lyrics_json=lyrics_json(synced=SYNCED.replace("05.20", "05.10"), duration=10.0),
    )
    stats = autochords_pending(conn, cfg)
    assert (stats.generated, stats.failed, stats.errors) == (1, 0, [])
    import torch
    from test_autochords_models import BEAT_CHECKPOINT, BTC_WEIGHTS

    raw = auto_raw(conn, s)
    from caracole.autochords import beats, btc

    assert raw["models"] == {"chords": btc.model_name(BTC_WEIGHTS), "beats": beats.model_name(BEAT_CHECKPOINT)}
    assert raw["models"]["chords"].startswith("btc_large_voca@") and len(raw["models"]["chords"]) == 31
    assert raw["models"]["beats"].startswith("beat_this final0@")
    assert raw["runtime"] == f"torch {torch.__version__}"
    assert raw["audio_name"] == audio.name and raw["heard"]["contract"] == 1
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[:2] == ["auto-generated, unverified", "Nobody - River Road"]
    i = lines.index("Walking down the river road")
    j = lines.index("Singing to the morning light")
    assert lines[i - 1].startswith("[ch]C[/ch]") and lines[j - 1].startswith("[ch]G[/ch]")
    # The synced lyrics were used, so the file's own duration was read and fits LRCLIB's.
    [kept] = kept_files(conn, s.id)
    assert get_version(conn, kept.version_id).raw["lyrics"] == "synced"
    assert get_song(conn, s.id).status == "found"


@pytest.mark.autochords
def test_real_models_put_chords_over_synced_lyrics(conn, real_models, tmp_path):
    import soundfile as sf

    samples, sr = synthetic_song(tmp_path)
    audio = tmp_path / "music" / "Nobody - River Road.wav"
    audio.parent.mkdir()
    sf.write(audio, samples, sr)
    assert_chords_over_synced_lyrics(conn, real_models, audio)


@pytest.mark.autochords
def test_real_models_read_an_itunes_m4a(conn, real_models, tmp_path):
    # iTunes Store purchases are AAC in .m4a, which libsndfile can't read: both models
    # fall back to torchaudio (FFmpeg), and mutagen reads the file's duration.
    torch = pytest.importorskip("torch")
    encoders = pytest.importorskip("torchcodec.encoders")

    samples, sr = synthetic_song(tmp_path)
    audio = tmp_path / "music" / "Nobody - River Road.m4a"
    audio.parent.mkdir()
    mono = torch.tensor(samples[None, :], dtype=torch.float32)
    encoders.AudioEncoder(mono, sample_rate=sr).to_file(str(audio))
    assert_chords_over_synced_lyrics(conn, real_models, audio)


def silent(conn, song):
    from caracole.autochords.transcript import note_heard_nothing

    note_heard_nothing(conn, song, "2026-11-20T01:00:00Z", why="sung 6.2 s", by="caracole")


def test_a_sheet_over_nothing_sung_says_so_and_keeps_it_in_raw(conn, cfg, tmp_path):
    from caracole.autochords.transcript import SILENT

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    silent(conn, s)
    run(conn, cfg)
    lines = auto_sheet(cfg, conn, s).splitlines()
    assert lines[lines.index("Nobody - River Road") + 1] == SILENT
    raw = auto_raw(conn, s)
    assert raw["lyrics"] == "none" and raw["heard_nothing"] is True


def test_a_note_of_other_audio_says_nothing(conn, cfg, tmp_path):
    from caracole.autochords.transcript import SILENT

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    silent(conn, s)
    with_audio(conn, tmp_path, s, seconds=11.0, name="other.wav")  # other bytes
    run(conn, cfg)
    assert SILENT not in auto_sheet(cfg, conn, s) and "heard_nothing" not in auto_raw(conn, s)


@pytest.mark.usefixtures("before_heard")
def test_a_chords_only_sheet_is_made_again_once_when_nothing_sung_is_noted(conn, cfg, tmp_path):
    from caracole.autochords.transcript import SILENT

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    assert "heard_nothing" not in auto_raw(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])
    silent(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    assert SILENT in auto_sheet(cfg, conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


@pytest.mark.usefixtures("before_heard")
def test_a_transcript_after_a_nothing_sung_sheet_makes_it_due_and_remade_over_its_words(conn, cfg, tmp_path):
    # Transcribe anyway after caracole heard nothing: the transcript comes after a sheet that says nothing sung was
    # heard; the sheet is due, and made again over the words, the note gone.
    from caracole.autochords.transcript import NOTE, SILENT

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), seconds=10.0)
    silent(conn, s)
    run(conn, cfg)
    assert SILENT in auto_sheet(cfg, conn, s) and auto_raw(conn, s)["heard_nothing"] is True
    transcribed(conn, get_song(conn, s.id))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    text = auto_sheet(cfg, conn, s)
    assert NOTE in text and SILENT not in text and "Walking down the river road" in text
    assert "heard_nothing" not in auto_raw(conn, s) and auto_raw(conn, s)["lyrics_source"] == "transcript"


@pytest.mark.usefixtures("before_heard")
def test_a_sites_lyrics_later_replace_a_nothing_sung_sheet(conn, cfg, tmp_path):
    from caracole.autochords.transcript import SILENT

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    silent(conn, s)
    run(conn, cfg)
    assert auto_raw(conn, s)["heard_nothing"] is True
    update_song(conn, s.id, lyrics_status="found", lyrics_json=lyrics_json(plain="A site's words"))
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    text = auto_sheet(cfg, conn, s)
    assert "A site's words" in text and SILENT not in text
    assert "heard_nothing" not in auto_raw(conn, s) and get_song(conn, s.id).lyrics_status == "found"


def test_a_sites_instrumental_gets_no_note(conn, cfg, tmp_path):
    from caracole.autochords.transcript import SILENT

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    instrumental(conn, s)
    silent(conn, s)
    run(conn, cfg)
    assert SILENT not in auto_sheet(cfg, conn, s) and "heard_nothing" not in auto_raw(conn, s)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).skipped, rec.calls) == (1, [])


# --- the words heard first, a few songs a night ---------------------------------------------------------------------


@pytest.fixture
def loud(monkeypatch):
    """The mix's and the stem's loudness, test_transcribe_job.py's frames: someone sings from 25 s."""
    from test_transcribe_job import MIX, STEM

    from caracole.autochords import separate

    monkeypatch.setattr(separate, "frame_db",
                        lambda path, **kwargs: list(STEM if Path(path).name == "vocals.wav" else MIX))


def offered_song(conn, cfg, tmp_path, title, *, added_at="2026-10-01T00:00:00Z"):
    """A song of a minute's audio, its lyrics missing at LRCLIB, Megalobiz and AZLyrics: one offered its words."""
    from caracole.autochords.transcript import why_not_offered
    from caracole.db import kv_set

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", title, added_at=added_at), seconds=60.0,
                   name=f"{title}.wav", lyrics_status="missing", lyrics_at="2026-11-01T00:00:00Z")
    for site in ("megalobiz", "azlyrics"):
        kv_set(conn, f"{site}:checked:{s.id}", "2026-11-01T00:00:00Z")
    assert why_not_offered(conn, cfg, s, Overrides()) is None
    return s


def hearing_of(cfg, *, separator=None, transcriber=None, log=None):
    from test_transcribe_job import Separator, Transcriber

    from caracole.autochords.hearing import Hearing

    return Hearing(cfg, separator=separator or Separator(log=log), transcriber=transcriber or Transcriber(log=log))


def heard_names(hearing) -> list[str]:
    return [mix.name for mix, _, _ in hearing.transcriber.calls]


def over_words(conn, song) -> bool:
    return auto_raw(conn, song).get("lyrics_source") == "transcript"


def test_the_run_hears_up_to_its_cap_newest_first(conn, cfg, tmp_path, loud):
    oldest = offered_song(conn, cfg, tmp_path, "Oldest", added_at="2026-10-01T00:00:00Z")
    middle = offered_song(conn, cfg, tmp_path, "Middle", added_at="2026-10-02T00:00:00Z")
    newest = offered_song(conn, cfg, tmp_path, "Newest", added_at="2026-10-03T00:00:00Z")
    hearing = hearing_of(cfg)
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=2)
    finally:
        hearing.close()
    assert heard_names(hearing) == ["Newest.wav", "Middle.wav"]
    assert (stats.generated, stats.heard, stats.silent, stats.transcribe_problem) == (3, 2, 0, None)
    assert [over_words(conn, s) for s in (newest, middle, oldest)] == [True, True, False]
    assert "somos vikingos veganos" in auto_sheet(cfg, conn, newest).lower()
    record = kv_get_json(conn, STATUS)
    assert (record["heard"], record["silent"], record["transcribe_problem"]) == (2, 0, None)
    assert stats.summary() == "3 generated, 0 skipped, 0 failed; words heard for 2, nothing sung in 0"


def test_a_song_with_a_picked_record_and_no_lyrics_is_never_heard_and_spends_no_slot(conn, cfg, tmp_path, loud):
    # The newest song's lyrics record you picked has none: the owner's rule keeps it from Whisper (its lyrics are a
    # pick's, the other databases never asked), so the one slot goes to the next song; it gets its chords alone.
    from caracole.overrides import set_lyrics_record

    older = offered_song(conn, cfg, tmp_path, "Older", added_at="2026-10-01T00:00:00Z")
    picked = offered_song(conn, cfg, tmp_path, "Picked", added_at="2026-10-02T00:00:00Z")
    set_lyrics_record(cfg.overrides_file, picked.display, "lrclib:9")
    hearing = hearing_of(cfg)
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=1)
    finally:
        hearing.close()
    assert heard_names(hearing) == ["Older.wav"]
    assert (stats.generated, stats.heard) == (2, 1)
    assert over_words(conn, older) and not over_words(conn, picked)


def test_a_song_whose_file_moved_since_its_words_were_heard_is_never_heard_again_nor_made_again(conn, cfg, tmp_path,
                                                                                                 loud):
    # The owner's "yes" of 2026-11-27: a purchase moved (or renamed) keeps its transcript, which follows its bytes.
    from caracole.autochords.transcript import TRANSCRIPT

    song = offered_song(conn, cfg, tmp_path, "Moved")
    first = hearing_of(cfg)
    try:
        assert run(conn, cfg, hearing=first, transcriptions=1).heard == 1
    finally:
        first.close()
    moved = tmp_path / "music" / "Album" / "01 Moved.wav"
    moved.parent.mkdir()
    os.rename(song.audio_path, moved)
    update_song(conn, song.id, audio_path=str(moved), audio_mtime=os.stat(moved).st_mtime)  # as scan_music links it
    second, rec = hearing_of(cfg), FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=second, transcriptions=1)
    finally:
        second.close()
    assert heard_names(second) == [] and rec.calls == []
    assert (stats.generated, stats.heard, stats.skipped) == (0, 0, 1)
    assert kv_get_json(conn, f"{TRANSCRIPT}{song.id}")["audio"] == str(moved)  # the pass re-pointed it
    assert over_words(conn, song)


@pytest.mark.usefixtures("before_heard")
def test_a_song_past_the_cap_gets_its_chords_now_and_its_words_a_run_later(conn, cfg, tmp_path, loud):
    older = offered_song(conn, cfg, tmp_path, "Older", added_at="2026-10-01T00:00:00Z")
    newer = offered_song(conn, cfg, tmp_path, "Newer", added_at="2026-10-02T00:00:00Z")
    first = hearing_of(cfg)
    try:
        assert run(conn, cfg, hearing=first, transcriptions=1).generated == 2
    finally:
        first.close()
    assert heard_names(first) == ["Newer.wav"] and not over_words(conn, older)
    second, rec = hearing_of(cfg), FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=second, transcriptions=1)
    finally:
        second.close()
    assert heard_names(second) == ["Older.wav"]  # the newer one is transcribed already: offered no more
    assert (stats.generated, stats.skipped, stats.heard, rec.calls) == (1, 1, 1, [Path(older.audio_path)])
    assert over_words(conn, older) and over_words(conn, newer)


def test_a_setup_failure_stops_hearing_for_the_run_not_the_chords(conn, cfg, tmp_path, loud):
    from test_transcribe_job import Separator

    from caracole.autochords.transcript import why_not_offered

    songs = [offered_song(conn, cfg, tmp_path, t, added_at=f"2026-10-0{n}T00:00:00Z")
             for n, t in enumerate(("One", "Two"), 1)]
    separator = Separator(fail="No possible adapter")
    hearing = hearing_of(cfg, separator=separator)
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert len(separator.calls) == 1 and hearing.transcriber.calls == []  # once, then no more this run
    assert (stats.generated, stats.failed, stats.errors, stats.heard) == (2, 0, [], 0)
    assert stats.transcribe_problem == "the separator can't run here (No possible adapter)"
    assert kv_get_json(conn, STATUS)["transcribe_problem"] == stats.transcribe_problem
    assert all(why_not_offered(conn, cfg, get_song(conn, s.id), Overrides()) is None for s in songs)  # no blame
    assert stats.summary().endswith("; words not heard: the separator can't run here (No possible adapter)")


@pytest.mark.usefixtures("before_heard")
def test_an_existing_chords_only_sheet_is_heard_and_made_again(conn, cfg, tmp_path, loud):
    from caracole.autochords.transcript import NOTE

    s = offered_song(conn, cfg, tmp_path, "River Road")
    run(conn, cfg)  # made before the words were ever heard: the chords alone
    assert auto_raw(conn, s)["lyrics"] == "none" and NOTE not in auto_sheet(cfg, conn, s)
    hearing, rec = hearing_of(cfg), FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert (stats.generated, stats.heard, rec.calls) == (1, 1, [Path(s.audio_path)])
    assert over_words(conn, s) and NOTE in auto_sheet(cfg, conn, s)


def test_words_heard_at_night_re_lay_a_sheet_that_keeps_what_was_heard_with_no_model(conn, cfg, tmp_path, loud):
    from caracole.autochords.transcript import NOTE

    s = offered_song(conn, cfg, tmp_path, "River Road")
    run(conn, cfg)  # the chords alone, what was heard kept
    assert auto_raw(conn, s)["lyrics"] == "none" and "heard" in auto_raw(conn, s)
    hearing, rec = hearing_of(cfg), FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert (stats.generated, stats.relaid, stats.heard, rec.calls) == (0, 1, 1, [])
    assert over_words(conn, s) and NOTE in auto_sheet(cfg, conn, s)
    assert stats.summary().startswith("0 generated, 0 skipped, 0 failed, 1 laid out again over new words")


# The words' reasons a sheet is made again for, each as a sheet made before what was heard was kept meets it.
OLD_REASONS = {
    "lyrics came": lambda conn, s: update_song(conn, s.id, lyrics_status="found",
                                               lyrics_json=lyrics_json(plain="Finally the words")),
    "timed lyrics came": lambda conn, s: update_song(conn, s.id, lyrics_status="found",
                                                     lyrics_json=lyrics_json(synced=SYNCED, duration=10.0)),
    "a transcript came": lambda conn, s: transcribed(conn, get_song(conn, s.id)),
}


@pytest.mark.parametrize("reason", list(OLD_REASONS))
def test_a_sheet_made_before_heard_was_kept_is_made_again_by_the_models(conn, cfg, tmp_path, reason):
    # The owner's sheets made before this lane: exactly as before, their words make them the models' again. A sheet
    # that keeps what was heard is laid out again over the same words instead, with no model.
    old = with_audio(conn, tmp_path, add_song(conn, "A", "Old"), name="old.wav")
    new = with_audio(conn, tmp_path, add_song(conn, "A", "New"), name="new.wav")
    run(conn, cfg)
    vid = next(f.version_id for f in kept_files(conn, old.id) if f.name == AUTO_SHEET)
    conn.execute("UPDATE versions SET raw = json_remove(raw, '$.heard', '$.made_on', '$.made_by', '$.audio_name', "
                 "'$.audio_sha16') WHERE id = ?", (vid,))
    for s in (old, new):
        OLD_REASONS[reason](conn, s)
    assert _skip_reason(conn, get_song(conn, old.id), Overrides()) is None
    rec = FakeRecognizer()
    stats = run(conn, cfg, rec)
    assert (stats.generated, stats.relaid, rec.calls) == (1, 1, [Path(old.audio_path)])
    assert auto_sheet(cfg, conn, old).replace("Old", "New") == auto_sheet(cfg, conn, new)
    assert "heard" in auto_raw(conn, old)  # made again by the models, it keeps what they heard from now on


def test_nothing_sung_is_counted_and_said_on_the_sheet(conn, cfg, tmp_path, loud):
    from test_transcribe_job import WORDS, Transcriber

    from caracole.autochords.transcript import SILENT

    s = offered_song(conn, cfg, tmp_path, "River Road")
    hearing = hearing_of(cfg, transcriber=Transcriber(WORDS[:6]))
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert (stats.heard, stats.silent, stats.generated) == (0, 1, 1)
    assert SILENT in auto_sheet(cfg, conn, s) and auto_raw(conn, s)["heard_nothing"] is True
    # What caracole heard keeps its own words, never the owner's.
    assert "you said" not in auto_sheet(cfg, conn, s) and "not_sung_by" not in auto_raw(conn, s)


def test_audio_whisper_cant_load_gets_its_chords_and_is_never_heard_every_night(conn, cfg, tmp_path, loud):
    # The vocals read the mix with auto-chords' own reader, which the chords read it with: Whisper's decoder refusing
    # it is no proof the chords can't be made. They are, tonight, chords-only; the song isn't listed as a file auto-
    # chords can't read, nor heard again (a separation, a slot) until its audio changes.
    from test_transcribe_job import Transcriber

    from caracole.autochords.transcript import why_not_offered

    s = offered_song(conn, cfg, tmp_path, "River Road")
    hearing = hearing_of(cfg, transcriber=Transcriber(fail=RuntimeError("Failed to load audio: moov atom not found")))
    rec = FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert (stats.generated, stats.failed, stats.errors, stats.failures) == (1, 0, [], [])
    assert (stats.heard, stats.silent, stats.transcribe_problem) == (0, 0, None)
    assert rec.calls == [Path(s.audio_path)] and auto_raw(conn, s)["lyrics"] == "none"
    assert kv_get(conn, failed_key(s)) is None
    assert why_not_offered(conn, cfg, get_song(conn, s.id), Overrides()) == "Whisper can't read its audio"
    again = hearing_of(cfg)
    try:
        assert run(conn, cfg, hearing=again, transcriptions=3).skipped == 1
        assert again.separator.calls == []  # no separation, no slot spent
        later = with_audio(conn, tmp_path, s, seconds=61.0, name="River Road.wav")  # a new file, other bytes
        assert why_not_offered(conn, cfg, later, Overrides()) is None
        assert run(conn, cfg, hearing=again, transcriptions=3).heard == 1
    finally:
        again.close()


def test_a_song_said_not_sung_is_never_heard_at_night(conn, cfg, tmp_path, loud):
    # The owner's Not sung: chords only (caracole transcribe --none): the nightly pass never hears that audio again,
    # its sheet the chords alone and said as the owner's word, never as nothing heard. A new file is a new start
    # (often the sung version in place of an instrumental cut): heard once more.
    from caracole.autochords.transcript import NOT_SUNG, SAID_NOT_SUNG, SILENT, drop_transcript, why_not_offered

    s = offered_song(conn, cfg, tmp_path, "River Road")
    drop_transcript(conn, s, "2026-11-25T00:00:00Z")
    assert why_not_offered(conn, cfg, s, Overrides()) == SAID_NOT_SUNG
    hearing = hearing_of(cfg)
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=3)
        assert hearing.separator.calls == [] and hearing.transcriber.calls == []
        assert (stats.generated, stats.heard, stats.silent) == (1, 0, 0)
        text = auto_sheet(cfg, conn, s)
        assert NOT_SUNG == "Chords only: you said it isn't sung"
        assert NOT_SUNG in text and SILENT not in text
        assert auto_raw(conn, s)["heard_nothing"] is True and auto_raw(conn, s)["not_sung_by"] == "you"
        assert run(conn, cfg, hearing=hearing, transcriptions=3).skipped == 1 and hearing.separator.calls == []
        later = with_audio(conn, tmp_path, s, seconds=61.0, name="River Road (2).wav")  # a new file, other bytes
        assert why_not_offered(conn, cfg, later, Overrides()) is None
        again = run(conn, cfg, hearing=hearing, transcriptions=3)
        assert len(hearing.separator.calls) == 1 and (again.generated, again.heard) == (1, 1)
        assert over_words(conn, s)
    finally:
        hearing.close()


def test_a_bug_hearing_a_song_fails_the_run_and_its_chords_are_made_all_the_same(conn, cfg, tmp_path, loud,
                                                                                     caplog):
    from test_transcribe_job import Transcriber

    s = offered_song(conn, cfg, tmp_path, "River Road")
    hearing = hearing_of(cfg, transcriber=Transcriber(fail=RuntimeError("deep in Whisper")))
    try:
        with caplog.at_level(logging.ERROR, logger="caracole.autochords.run"):
            stats = run(conn, cfg, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert stats.errors == ["Nobody - River Road: RuntimeError: deep in Whisper"]  # the command exits 1
    assert (stats.generated, stats.failed) == (1, 0) and auto_raw(conn, s)["lyrics"] == "none"
    [bug] = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert bug.exc_info is not None  # a bug is logged with its traceback, whatever it raised


@pytest.mark.parametrize("given", [True, False], ids=["cap zero", "transcribe off"])
def test_cap_zero_or_transcribe_off_hears_nothing(conn, cfg, tmp_path, loud, given):
    # The command passes a cap of 0 for both: `transcribe_per_run = 0`, or `transcribe = false`, which builds no
    # Hearing either. Nothing is heard, and nothing is said of it: the owner's choice.
    offered_song(conn, cfg, tmp_path, "River Road")
    hearing = hearing_of(cfg) if given else None
    stats = run(conn, cfg, hearing=hearing, transcriptions=0)
    if hearing is not None:
        assert heard_names(hearing) == [] and hearing.separator.calls == []
        hearing.close()
    assert (stats.generated, stats.heard, stats.transcribe_problem) == (1, 0, None)
    assert stats.summary() == "1 generated, 0 skipped, 0 failed"


@pytest.mark.parametrize("lines,wanted", [
    ("", 3),
    ("transcribe_per_run = 1\n", 1),
    ("transcribe_per_run = 0\n", 0),
    ("transcribe = false\n", 0),
], ids=["by default", "one", "cap zero", "transcribe off"])
def test_the_command_hears_up_to_transcribe_per_run(tmp_path, monkeypatch, models_importable, lines, wanted):
    import caracole.autochords.run as ac_run
    import caracole.youtube_fetch as yf

    seen = {}

    def pending(conn, cfg, **kwargs):
        seen.update(kwargs)
        return AutoStats()

    monkeypatch.setattr(ac_run, "autochords_pending", pending)
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    config = write_config(tmp_path)
    config.write_text(config.read_text(encoding="utf-8") + "[autochords]\n" + lines, encoding="utf-8")
    result = invoke(config)
    assert result.exit_code == 0, result.output
    assert seen["transcriptions"] == wanted and (seen["hearing"] is not None) == bool(wanted)


def test_the_command_builds_no_hearing_where_this_machine_cant_hear(tmp_path, monkeypatch, models_importable):
    import caracole.autochords.run as ac_run
    import caracole.youtube_fetch as yf

    seen = {}
    monkeypatch.setattr(ac_run, "autochords_pending", lambda conn, cfg, **kwargs: seen.update(kwargs) or AutoStats())
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: "the GPU build's separator needs the GPU")
    assert invoke(write_config(tmp_path)).exit_code == 0
    assert (seen["hearing"], seen["transcriptions"]) == (None, 3)  # the pass says why, once a song waits for words


def test_a_machine_that_cant_hear_says_why_once_a_song_waits_for_its_words(conn, cfg, tmp_path, monkeypatch):
    import caracole.autochords.run as ac_run

    gpu = "the GPU build's separator needs the GPU, which this unit doesn't see (no /dev/nvidiactl)"
    monkeypatch.setattr(ac_run, "transcribe_problem", lambda cfg: gpu)
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Found"))  # no song waits for its words: nothing said
    assert run(conn, cfg, transcriptions=3).transcribe_problem is None
    keep_human_sheet(conn, cfg, s)
    offered_song(conn, cfg, tmp_path, "River Road")
    stats = run(conn, cfg, transcriptions=3)
    assert (stats.generated, stats.transcribe_problem) == (1, gpu)
    assert kv_get_json(conn, STATUS)["transcribe_problem"] == gpu
    assert run(conn, cfg, transcriptions=0).transcribe_problem is None  # turned off: the owner's choice, unsaid


@pytest.mark.parametrize("lookup", ["does nothing", "replaces the audio", "keeps a human sheet"])
def test_a_lookup_goes_first_between_the_vocals_and_the_words(conn, cfg, tmp_path, loud, lookup):
    s = offered_song(conn, cfg, tmp_path, "River Road")
    order: list[str] = []

    def between() -> bool:
        order.append("lookup")
        if lookup == "replaces the audio":
            os.utime(s.audio_path, (1_000_000, 1_000_000))
            update_song(conn, s.id, audio_mtime=os.stat(s.audio_path).st_mtime)
        elif lookup == "keeps a human sheet":
            keep_human_sheet(conn, cfg, s)
        return True

    hearing = hearing_of(cfg, log=order)
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=3, between=between)
    finally:
        hearing.close()
    if lookup == "does nothing":
        assert order == ["separator", "lookup", "transcriber", "lookup"] and stats.heard == 1 and over_words(conn, s)
    else:  # the words aren't heard over vocals of other audio, nor for a song no longer offered them
        assert order == ["separator", "lookup"] and stats.heard == 0
        assert stats.generated == (1 if lookup == "replaces the audio" else 0)


def test_a_lookup_goes_first_between_the_words_and_the_chords(conn, cfg, tmp_path, loud):
    # As the jobs let one go first before each long stage: after the words, before the chords, the song read again;
    # a human sheet a lookup kept meanwhile gets no auto sheet, its transcript kept unused.
    from caracole.autochords.transcript import transcript_of

    s = offered_song(conn, cfg, tmp_path, "River Road")
    order: list[str] = []

    def between() -> bool:
        order.append("lookup")
        if order.count("lookup") == 2:  # the one after the words
            keep_human_sheet(conn, cfg, s)
        return True

    hearing = hearing_of(cfg, log=order)
    try:
        stats = run(conn, cfg, hearing=hearing, transcriptions=3, between=between)
    finally:
        hearing.close()
    assert order == ["separator", "lookup", "transcriber", "lookup"]
    assert (stats.heard, stats.generated) == (1, 0)
    assert transcript_of(conn, get_song(conn, s.id)) is not None


@pytest.mark.usefixtures("before_heard")
def test_a_hearing_that_failed_one_night_is_passed_over_the_next_so_another_song_is_heard(conn, cfg, tmp_path, loud):
    # One song's file failing the separator must not stop every night's hearing: noted for that audio, the next
    # nights pass over it without a slot or a separation, and hear the next song offered; after 30 days, or with a
    # new file, it is tried again. By hand it stays offered as ever.
    from datetime import timedelta

    from test_transcribe_job import Separator

    from caracole.autochords.transcript import HEARING_FAILED, hearing_failed, why_not_offered

    older = offered_song(conn, cfg, tmp_path, "Older", added_at="2026-10-01T00:00:00Z")
    newer = offered_song(conn, cfg, tmp_path, "Newer", added_at="2026-10-02T00:00:00Z")
    night = datetime(2026, 11, 25, 3, 0, tzinfo=UTC)
    first = hearing_of(cfg, separator=Separator(fail="its vocals are 3.5 s shorter than the song"))
    try:
        stats = run(conn, cfg, hearing=first, transcriptions=3, now=night)
    finally:
        first.close()
    assert len(first.separator.calls) == 1 and first.transcriber.calls == []  # the newest, then no more this run
    assert stats.transcribe_problem == "the separator can't run here (its vocals are 3.5 s shorter than the song)"
    record = kv_get_json(conn, f"{HEARING_FAILED}{newer.id}")
    assert (record["audio"], record["audio_mtime"], record["at"], record["words"]) == (
        newer.audio_path, newer.audio_mtime, "2026-11-25T03:00:00Z", stats.transcribe_problem)
    assert kv_get(conn, f"{HEARING_FAILED}{older.id}") is None
    newer = get_song(conn, newer.id)
    assert why_not_offered(conn, cfg, newer, Overrides()) is None  # by hand, offered as ever
    second = hearing_of(cfg)
    try:
        stats = run(conn, cfg, hearing=second, transcriptions=1, now=night + timedelta(days=1))
    finally:
        second.close()
    assert [mix.name for mix, _ in second.separator.calls] == ["Older.wav"]  # no slot, no separation for the newer
    assert stats.heard == 1 and over_words(conn, older) and not over_words(conn, newer)
    assert hearing_failed(conn, newer, night + timedelta(days=29)) is not None
    assert hearing_failed(conn, newer, night + timedelta(days=31)) is None  # the 30 days gone by
    moved = with_audio(conn, tmp_path, newer, seconds=61.0, name="Newer (2).wav")  # other bytes: a new start
    assert hearing_failed(conn, moved, night + timedelta(days=2)) is None
    third = hearing_of(cfg)
    try:
        stats = run(conn, cfg, hearing=third, transcriptions=1, now=night + timedelta(days=2))
    finally:
        third.close()
    assert [mix.name for mix, _ in third.separator.calls] == ["Newer (2).wav"] and stats.heard == 1
    assert kv_get(conn, f"{HEARING_FAILED}{newer.id}") is None  # a hearing that came to something drops it


def test_a_run_for_one_song_leaves_the_nights_hearing_record_alone(conn, cfg, tmp_path, monkeypatch):
    import caracole.autochords.run as ac_run

    gpu = "the GPU build's separator needs the GPU, which this unit doesn't see (no /dev/nvidiactl)"
    monkeypatch.setattr(ac_run, "transcribe_problem", lambda cfg: gpu)
    offered_song(conn, cfg, tmp_path, "River Road")
    one = with_audio(conn, tmp_path, add_song(conn, "Nobody", "Found"))
    run(conn, cfg, transcriptions=3)
    assert kv_get_json(conn, STATUS)["transcribe_problem"] == gpu
    update_song(conn, one.id, audio_mtime=(one.audio_mtime or 0) + 5)  # its sheet due again
    assert run(conn, cfg, transcriptions=3, only={one.id}).generated == 1
    record = kv_get_json(conn, STATUS)
    assert (record["heard"], record["silent"], record["transcribe_problem"]) == (0, 0, gpu)


@pytest.mark.usefixtures("before_heard")
def test_the_count_of_songs_due_counts_those_the_words_make_due(conn, cfg, tmp_path, loud, caplog):
    # Two chords-only sheets up to date, offered their words: the hearing makes both due, and the log says "of 2".
    songs = [offered_song(conn, cfg, tmp_path, t, added_at=f"2026-10-0{n}T00:00:00Z")
             for n, t in enumerate(("One", "Two"), 1)]
    run(conn, cfg)
    hearing = hearing_of(cfg)
    try:
        with caplog.at_level(logging.INFO, logger="caracole.autochords.run"):
            assert run(conn, cfg, hearing=hearing, transcriptions=3).generated == 2
    finally:
        hearing.close()
    said = [r.getMessage() for r in caplog.records if r.getMessage().startswith("Working out the chords")]
    assert said == ["Working out the chords of Nobody - Two (1 of 2)", "Working out the chords of Nobody - One (2 of 2)"]
    assert all(over_words(conn, s) for s in songs)


# --- once, the sheets an MP3 whose length was guessed wrong cut short (remeasure.py) --------------------------------

AUDIO = Path(__file__).parent / "fixtures" / "audio"  # make.sh's files: tests/test_mpeg_frames.py says which is which


def with_fixture(conn, tmp_path, song, name, **fields):
    """One of tests/fixtures/audio/'s files, copied, linked to the song as scan_music would."""
    path = tmp_path / "music" / f"{song.id}-{name}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((AUDIO / name).read_bytes())
    update_song(conn, song.id, audio_path=str(path), audio_mtime=os.stat(path).st_mtime, **fields)
    return get_song(conn, song.id)


def test_once_an_auto_sheet_of_an_mp3_whose_length_was_guessed_is_made_again_and_never_twice(
        conn, cfg, tmp_path, caplog):
    from caracole.autochords.remeasure import KEY
    from caracole.db import kv_delete, kv_set

    cut = with_fixture(conn, tmp_path, add_song(conn, "Ana", "Luna", duration_ms=2_000), "short-guess.mp3",
                       lyrics_status="missing", lyrics_at="2026-11-01T00:00:00Z")
    long = with_fixture(conn, tmp_path, add_song(conn, "Ana", "Mar", duration_ms=None), "long-guess.mp3")
    agreed = [with_fixture(conn, tmp_path, add_song(conn, "Bea", name, duration_ms=None), name)
              for name in ("cbr.mp3", "xing.mp3", "tone.m4a")]
    human = with_fixture(conn, tmp_path, add_song(conn, "Cai", "Sol", duration_ms=None), "short-guess.mp3")
    keep_human_sheet(conn, cfg, human)
    cfg.wanted_file.write_text("Ana - Luna | 0:02\nAna - Mar\nBea - cbr.mp3\n", encoding="utf-8")
    kv_set(conn, "megalobiz:checked:" + str(cut.id), "2026-11-01T00:00:00Z")
    run(conn, cfg, now=datetime(2026, 11, 1, tzinfo=UTC))  # the sheets as a caracole made them before

    recognizer = FakeRecognizer()
    with caplog.at_level(logging.WARNING, logger="caracole.autochords.remeasure"):
        stats = run(conn, cfg, recognizer, now=datetime(2026, 11, 26, tzinfo=UTC), remeasure=True)

    assert sorted(p.name for p in recognizer.calls) == [f"{cut.id}-short-guess.mp3", f"{long.id}-long-guess.mp3"]
    said = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(m.startswith("Ana - Luna: its MP3 is 0:10 long, not the 0:02") and "wanted.txt corrected" in m
               for m in said)
    assert any(m.startswith("Ana - Mar: its MP3 is 0:02 long, not the 0:11") for m in said)
    # Named where the owner looks: the command's summary and the to-do page's record.
    assert stats.remeasured == ["Ana - Luna", "Ana - Mar"]
    assert stats.summary().endswith("; remeasured 2 whose MP3 names no length, made again: Ana - Luna, Ana - Mar")
    assert kv_get_json(conn, STATUS)["remeasured"] == ["Ana - Luna", "Ana - Mar"]
    # The length caracole wrote is corrected, and LRCLIB, asked with the wrong one, asked again; no other line.
    assert cfg.wanted_file.read_text(encoding="utf-8") == "Ana - Luna | 0:10\nAna - Mar\nBea - cbr.mp3\n"
    now = get_song(conn, cut.id)
    assert (now.duration_ms, now.lyrics_status, now.lyrics_at) == (10_000, "missing", None)
    assert kv_get(conn, "megalobiz:checked:" + str(cut.id)) is None
    assert kv_get(conn, KEY) == "2026-11-26T00:00:00Z"
    assert all(get_song(conn, s.id).autochords_mtime == s.audio_mtime for s in agreed)
    assert [f.name for f in kept_files(conn, human.id)] == ["sheet.txt"]

    again = FakeRecognizer()
    stats = run(conn, cfg, again, now=datetime(2026, 11, 27, tzinfo=UTC), remeasure=True)
    assert again.calls == [] and stats.remeasured == []
    assert kv_get_json(conn, STATUS)["remeasured"] == []  # the to-do page names them the run it happened alone
    kv_delete(conn, KEY)


def test_words_heard_from_a_mix_read_short_are_dropped_and_offered_again_but_the_owners_word_stands(
        conn, cfg, tmp_path):
    from caracole.autochords.transcript import HEARD_NOTHING, TRANSCRIPT, why_not_offered
    from caracole.db import kv_set, kv_set_json

    def heard(title: str, **record) -> object:
        song = with_fixture(conn, tmp_path, add_song(conn, "Ana", title, duration_ms=None), "short-guess.mp3",
                            lyrics_status="missing", lyrics_at="2026-11-01T00:00:00Z")
        for site in ("megalobiz", "azlyrics"):
            kv_set(conn, f"{site}:checked:{song.id}", "2026-11-01T00:00:00Z")
        for prefix, value in record.items():
            kv_set_json(conn, f"{prefix}{song.id}", {"audio": song.audio_path, "audio_mtime": song.audio_mtime,
                                                    "at": "2026-11-01T00:00:00Z", **value})
        return song

    transcribed = heard("Luna", **{TRANSCRIPT: {"lrc": "[00:01.00]half the words", "plain": "half the words",
                                                "model": "whisper-large-v3", "made_at": "2026-11-01T00:00:00Z"}})
    silent = heard("Mar", **{HEARD_NOTHING: {"why": "sung 6.2 s", "by": "caracole"}})
    unsung = heard("Sol", **{HEARD_NOTHING: {"why": "you said so", "by": "you"}})
    failed = heard("Río", **{"transcribe:failed:": {"words": "the separator can't run here (…)"}})

    stats = run(conn, cfg, now=datetime(2026, 11, 26, tzinfo=UTC), remeasure=True)

    assert kv_get(conn, f"{TRANSCRIPT}{transcribed.id}") is None
    assert kv_get(conn, f"{HEARD_NOTHING}{silent.id}") is None
    assert kv_get_json(conn, f"{HEARD_NOTHING}{unsung.id}")["by"] == "you"
    assert kv_get(conn, f"transcribe:failed:{failed.id}") is not None  # its setup's, not the read's
    overrides = Overrides()
    assert why_not_offered(conn, cfg, get_song(conn, transcribed.id), overrides) is None
    assert why_not_offered(conn, cfg, get_song(conn, silent.id), overrides) is None
    assert why_not_offered(conn, cfg, get_song(conn, unsung.id), overrides) == "you said it isn't sung"
    assert stats.remeasured == ["Ana - Luna", "Ana - Mar"]  # no sheet yet: their words were all there was to redo


def test_a_sheet_another_caracole_made_is_never_said_made_again_but_its_line_is_still_corrected(
        conn, cfg, tmp_path, caplog):
    # Both MP3s' lengths were guessed wrong, and both songs keep an auto sheet another caracole made (R3): no pass
    # here makes it again by itself, so the remeasure neither claims it nor lists a song for it alone.
    from caracole.autochords.remeasure import KEY

    luna = with_fixture(conn, tmp_path, add_song(conn, "Ana", "Luna", duration_ms=2_000), "short-guess.mp3")
    mar = with_fixture(conn, tmp_path, add_song(conn, "Ana", "Mar", duration_ms=None), "long-guess.mp3")
    cfg.wanted_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.wanted_file.write_text("Ana - Luna | 0:02\nAna - Mar\n", encoding="utf-8")
    run(conn, cfg, now=datetime(2026, 11, 1, tzinfo=UTC))  # the sheets as a caracole made them before
    for song in (luna, mar):  # as a sync's take leaves them: made by another caracole
        conn.execute("UPDATE versions SET raw = json_set(raw, '$.made_by', 'theirs') WHERE song_id = ?", (song.id,))

    recognizer = FakeRecognizer()
    with caplog.at_level(logging.WARNING, logger="caracole.autochords.remeasure"):
        stats = run(conn, cfg, recognizer, now=datetime(2026, 11, 26, tzinfo=UTC), remeasure=True)

    said = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert not any("auto sheet is made again" in m for m in said)
    assert any(m.startswith("Ana - Luna: its MP3 is 0:10 long, not the 0:02") and m.endswith(
        ": its line in wanted.txt corrected.") for m in said)
    assert not any(m.startswith("Ana - Mar:") for m in said)  # nothing else was to do for it
    assert stats.remeasured == ["Ana - Luna"] and kv_get_json(conn, STATUS)["remeasured"] == ["Ana - Luna"]
    assert recognizer.calls == []  # neither sheet made here
    assert all(get_song(conn, s.id).autochords_mtime == s.audio_mtime for s in (luna, mar))
    assert cfg.wanted_file.read_text(encoding="utf-8") == "Ana - Luna | 0:10\nAna - Mar\n"
    assert kv_get(conn, KEY) == "2026-11-26T00:00:00Z"


def test_a_staged_job_about_one_song_never_remeasures_the_others(conn, cfg, tmp_path):
    from caracole.autochords.remeasure import KEY

    cut = with_fixture(conn, tmp_path, add_song(conn, "Ana", "Luna", duration_ms=2_000), "short-guess.mp3")
    other = with_audio(conn, tmp_path, add_song(conn, "Bea", "Mar"))
    cfg.wanted_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.wanted_file.write_text("Ana - Luna | 0:02\n", encoding="utf-8")
    run(conn, cfg, now=datetime(2026, 11, 1, tzinfo=UTC))  # the sheets as a caracole made them before

    stats = run(conn, cfg, now=datetime(2026, 11, 26, tzinfo=UTC), only={other.id})

    assert kv_get(conn, KEY) is None and stats.remeasured == []
    assert get_song(conn, cut.id).autochords_mtime == cut.audio_mtime
    assert cfg.wanted_file.read_text(encoding="utf-8") == "Ana - Luna | 0:02\n"


def test_the_bulk_command_alone_remeasures_and_its_summary_names_them(tmp_path, monkeypatch, models_importable):
    import caracole.autochords.run as ac_run

    seen = []

    def pending(conn, cfg, **kwargs):
        seen.append(kwargs["remeasure"])
        return AutoStats(generated=1, remeasured=["Ana - Luna"])

    monkeypatch.setattr(ac_run, "autochords_pending", pending)
    config = write_config(tmp_path)
    result = invoke(config)
    assert result.exit_code == 0, result.output
    assert ("auto-chords: 1 generated, 0 skipped, 0 failed; remeasured 1 whose MP3 names no length, made again: "
            "Ana - Luna") in result.output
    add_song(bought(tmp_path), "Ana", "Luna")
    assert invoke(config, "--song", "Ana - Luna").exit_code == 0  # one song by hand: never the others' lengths
    assert seen == [True, False]


# --- a sheet another caracole made (E14: the design's R3 and R5) ----------------------------------------------------

PHONE = "0f1e2d3c4b5a6978"  # another caracole's sync:id


class Refusing:
    """A recognizer, and beats, that fail the test if a model is asked to hear anything."""

    name = "refusing"

    def recognize(self, path):
        raise AssertionError(f"a model was asked to hear {path}")

    def __call__(self, path):
        raise AssertionError(f"a model was asked for the beats of {path}")


def made_there(conn, song, *, by=PHONE, mtime_kept=False):
    """The song's auto sheet as a sync's take leaves one another caracole (the phone) made: its raw naming that
    caracole, under its tab id; this side's ``autochords_mtime`` none (a take writes none), unless ``mtime_kept`` (this
    side made one before it took the other's)."""
    version_id = next(f.version_id for f in kept_files(conn, song.id) if f.name == AUTO_SHEET)
    raw = {**get_version(conn, version_id).raw, "made_on": "phone", "made_by": by, "runtime": "onnxruntime 1.27.1",
           "audio": "/data/user/0/phone/files/audio/7-0123456789abcdef.mp3", "audio_name": "river road.mp3"}
    from caracole.versions import set_raw

    set_raw(conn, version_id, raw)
    conn.execute("UPDATE versions SET tab_id = '42' WHERE id = ?", (version_id,))
    if not mtime_kept:
        update_song(conn, song.id, autochords_mtime=None)
    return get_song(conn, song.id)


def test_an_auto_sheet_whose_raw_cant_be_read_isnt_heard_and_the_pass_goes_on(conn, cfg, tmp_path, loud, caplog):
    # A raw from a peer, or damaged, that isn't JSON or isn't an object: its song's words aren't heard (as
    # _count_due assumes), said once, and the songs after it are heard as ever.
    good = offered_song(conn, cfg, tmp_path, "Good", added_at="2026-10-01T00:00:00Z")
    not_json = offered_song(conn, cfg, tmp_path, "Not Json", added_at="2026-10-02T00:00:00Z")
    a_list = offered_song(conn, cfg, tmp_path, "A List", added_at="2026-10-03T00:00:00Z")
    run(conn, cfg)
    for song, raw in ((not_json, "not json"), (a_list, "[1, 2]")):
        conn.execute("UPDATE versions SET raw = ? WHERE song_id = ? AND provider = 'auto'", (raw, song.id))
    hearing = hearing_of(cfg)
    try:
        with caplog.at_level("WARNING", logger="caracole"):
            stats = run(conn, cfg, hearing=hearing, transcriptions=3)
    finally:
        hearing.close()
    assert heard_names(hearing) == ["Good.wav"]
    assert stats.heard == 1 and over_words(conn, good)
    said = [r.getMessage() for r in caplog.records if "can't be read" in r.getMessage()]
    assert len(said) == 2 and any("Not Json" in s for s in said) and any("A List" in s for s in said)


def test_the_nightly_run_never_remakes_a_sheet_another_caracole_made(conn, cfg, tmp_path):
    from caracole.autochords.run import MADE_ELSEWHERE, _count_due

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    s = made_there(conn, s)
    before, text = auto_raw(conn, s), auto_sheet(cfg, conn, s)
    assert _skip_reason(conn, s, Overrides()) == MADE_ELSEWHERE
    assert _count_due(conn, cfg, [s], Overrides()) == 0
    stats = run(conn, cfg, Refusing(), Refusing())
    assert (stats.generated, stats.skipped, stats.failed, stats.failures, stats.errors) == (0, 1, 0, [], [])
    assert (auto_raw(conn, s), auto_sheet(cfg, conn, s)) == (before, text)
    # Nor once your audio here changes (a purchase dropped into Music/): the phone's sheet stays (R3)
    update_song(conn, s.id, audio_mtime=s.audio_mtime + 5)
    assert run(conn, cfg, Refusing(), Refusing()).skipped == 1 and auto_raw(conn, s) == before
    assert kv_get_json(conn, STATUS)["failed"] == []
    # Nor when this side had made one before it took the other's: its autochords_mtime is no say on whose it is
    s = made_there(conn, get_song(conn, s.id), mtime_kept=True)
    update_song(conn, s.id, autochords_mtime=get_song(conn, s.id).audio_mtime)
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) == MADE_ELSEWHERE
    kept = auto_raw(conn, s)
    update_song(conn, s.id, audio_mtime=get_song(conn, s.id).audio_mtime + 3)  # and its audio changes here after
    stats = run(conn, cfg, Refusing(), Refusing())  # a real bulk pass
    assert (stats.generated, stats.skipped, stats.failed) == (0, 1, 0) and auto_raw(conn, s) == kept


def test_a_sheet_that_names_no_maker_is_this_sides_own_as_before(conn, cfg, tmp_path):
    # The owner's sheets made before who made them was kept (R4): new audio makes them again, as it always did.
    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    conn.execute("UPDATE versions SET raw = json_remove(raw, '$.made_by', '$.made_on') WHERE song_id = ?", (s.id,))
    update_song(conn, s.id, audio_mtime=s.audio_mtime + 5)
    rec = FakeRecognizer()
    assert (run(conn, cfg, rec).generated, rec.calls) == (1, [Path(s.audio_path)])
    # A sheet this side made names this side: its own, too
    from caracole.peer_sync import own_id

    assert auto_raw(conn, s)["made_by"] == own_id(conn)
    update_song(conn, s.id, audio_mtime=s.audio_mtime + 9)
    assert run(conn, cfg).generated == 1


def test_an_ask_now_remakes_it_and_becomes_its_maker(conn, cfg, tmp_path):
    from caracole.peer_sync import own_id
    from caracole.versions import auto_version_of

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    for kept in (False, True):  # taken onto a side that had none, and onto one that had made its own before
        s = made_there(conn, get_song(conn, s.id), mtime_kept=kept)
        rec = FakeRecognizer()
        stats = run(conn, cfg, rec, only={s.id})  # caracole autochords --song, a job's chords stage
        assert (stats.generated, rec.calls) == (1, [Path(s.audio_path)])
        raw = auto_raw(conn, s)
        assert (raw["made_on"], raw["made_by"], raw["audio"]) == ("computer", own_id(conn), s.audio_path)
        assert auto_version_of(conn, s.id).tab_id == "42"  # its one auto version, whoever made it
        assert get_song(conn, s.id).autochords_mtime == s.audio_mtime
    # Made here now: the nightly run treats it as this side's own
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) == "up to date"


def test_an_ask_now_from_a_job_remakes_it_rather_than_re_laying_it(conn, cfg, tmp_path):
    # A sheet from a video, from an audio file, a transcription: each is an ask, whose chords stage makes the sheet
    # again from this side's audio even where its words alone would re-lay the other's (staged.py _autochords_sheet).
    from types import SimpleNamespace

    from caracole.autochords.sheet_lyrics import relay_reason
    from caracole.peer_sync import own_id
    from caracole.staged import StagedResult, StagedRun

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"))
    run(conn, cfg)
    s = made_there(conn, s)
    update_song(conn, s.id, lyrics_status="found", lyrics_json=lyrics_json(plain="New words here"))
    s = get_song(conn, s.id)
    assert relay_reason(conn, s, auto_raw(conn, s)) is not None  # the nightly run would re-lay it, no model
    rec = FakeRecognizer()
    job = StagedRun(cfg, SimpleNamespace(stage=lambda *a: None, readable=lambda *a: None), StagedResult(),
                    recognizer=rec, beats_fn=FakeBeats(), clock=lambda: 0.0)
    job.conn, job.overrides, job.song = conn, Overrides(), s
    job.result.states["chords"] = "running"
    state, _ = job._autochords_sheet()
    assert state == "done" and rec.calls == [Path(s.audio_path)]
    assert auto_raw(conn, s)["made_by"] == own_id(conn) and "New words here" in auto_sheet(cfg, conn, s)


def test_words_heard_here_replace_a_chords_only_sheet_made_elsewhere(conn, cfg, tmp_path, loud):
    # Decision 5, "words win": every lyrics site missed, and this side hears words from its own audio of the song
    from caracole.autochords.transcript import why_not_offered
    from caracole.peer_sync import own_id

    s = offered_song(conn, cfg, tmp_path, "River Road")
    run(conn, cfg)
    s = made_there(conn, get_song(conn, s.id))
    assert auto_raw(conn, s)["lyrics"] == "none"
    assert why_not_offered(conn, cfg, s, Overrides()) is None  # offered its words, a taken sheet or not
    hearing, rec = hearing_of(cfg), FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=hearing, transcriptions=1)
    finally:
        hearing.close()
    assert heard_names(hearing) == ["River Road.wav"]
    assert (stats.heard, stats.generated, rec.calls) == (1, 1, [Path(s.audio_path)])
    raw = auto_raw(conn, s)
    assert (raw["lyrics_source"], raw["made_on"], raw["made_by"]) == ("transcript", "computer", own_id(conn))
    assert "somos vikingos veganos" in auto_sheet(cfg, conn, s).lower()


def test_where_words_dont_win_a_chords_only_sheet_made_elsewhere_is_left_and_offered_by_hand(
    conn, cfg, tmp_path, loud, monkeypatch
):
    # Decision 5's reverse, one line: never replaced by itself; the card offers Transcribe the lyrics, an ask.
    from caracole.autochords import transcript
    from caracole.autochords.run import MADE_ELSEWHERE, _count_due
    from caracole.autochords.transcript import why_not_offered

    monkeypatch.setattr(transcript, "WORDS_WIN", False)
    s = offered_song(conn, cfg, tmp_path, "River Road")
    run(conn, cfg)
    s = made_there(conn, get_song(conn, s.id))
    before = auto_raw(conn, s)
    assert _count_due(conn, cfg, [s], Overrides(), hears=1) == 0
    hearing = hearing_of(cfg)
    try:
        stats = run(conn, cfg, Refusing(), Refusing(), hearing=hearing, transcriptions=1)
    finally:
        hearing.close()
    assert heard_names(hearing) == [] and (stats.heard, stats.generated, stats.skipped) == (0, 0, 1)
    assert auto_raw(conn, s) == before
    assert why_not_offered(conn, cfg, s, Overrides()) is None  # the card's Transcribe the lyrics, by hand
    from test_autochords_sheet import _transcript

    _transcript(conn, s)  # what that transcription keeps: words of this side's audio, an ask's
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) == MADE_ELSEWHERE  # not by itself...
    assert _skip_reason(conn, get_song(conn, s.id), Overrides(), asked=True) is None  # ...but its chords stage


def test_a_sheet_made_elsewhere_over_a_sites_lyrics_is_never_replaced(conn, cfg, tmp_path):
    from caracole.autochords.run import MADE_ELSEWHERE
    from caracole.autochords.sheet_lyrics import relay_onto_sheets
    from test_autochords_sheet import _transcript

    s = with_audio(conn, tmp_path, add_song(conn, "Nobody", "River Road"), lyrics_status="found",
                   lyrics_json=lyrics_json(plain="A site's words"))
    run(conn, cfg)
    s = made_there(conn, get_song(conn, s.id))
    _transcript(conn, s)  # whatever this side hears
    before = auto_raw(conn, s)
    assert before["lyrics"] == "plain"
    assert _skip_reason(conn, s, Overrides()) == MADE_ELSEWHERE
    assert run(conn, cfg, Refusing(), Refusing()).generated == 0 and auto_raw(conn, s) == before
    # Its words change here (a pick, new lyrics): re-laid from the other side's heard, no model, its maker kept,
    # though this side holds audio of its own, which it was never heard from
    update_song(conn, s.id, lyrics_json=lyrics_json(plain="Other words picked"))
    s = get_song(conn, s.id)
    stats = run(conn, cfg, Refusing(), Refusing())
    assert (stats.generated, stats.relaid) == (0, 1)
    raw = auto_raw(conn, s)
    assert {m: raw[m] for m in ("made_on", "made_by", "audio", "heard")} == {
        m: before[m] for m in ("made_on", "made_by", "audio", "heard")}
    assert "Other words picked" in auto_sheet(cfg, conn, s) and raw["lyrics"] == "plain"
    assert relay_onto_sheets(conn, cfg) == []  # once


def test_two_caracoles_never_fight_over_one_auto_sheet(tmp_path):
    # The design's §5 walked with two libraries and real takes: A makes; B's nightly leaves it; B's ask makes it again
    # and B is its maker; A's nightly leaves B's; words re-lay it on either side with its maker kept.
    from helpers.peer_libraries import Library

    from caracole.autochords.sheet_lyrics import relay_onto_sheets
    from caracole.peer_sync import own_id

    a, b = Library(tmp_path / "a"), Library(tmp_path / "b")
    try:
        for side in (a, b):
            s = side.song("Nobody", "River Road", sheet=None, lyrics=None)
            with_audio(side.conn, side.root, s)
        unit = f"song/{s.key}"

        def find(side):
            from caracole.songs import find_song

            return find_song(side.conn, s.key)

        def raw_on(side):
            return auto_raw(side.conn, find(side))

        assert run(a.conn, a.cfg).generated == 1  # A makes it, from its audio
        b.take(a, [unit])
        assert raw_on(b)["made_by"] == own_id(a.conn)
        assert run(b.conn, b.cfg, Refusing(), Refusing()).generated == 0  # B's nightly leaves it (R3)
        assert a.digests()[unit] == b.digests()[unit]  # nothing to sync

        assert run(b.conn, b.cfg, only={find(b).id}).generated == 1  # B's ask makes it again: B its maker
        assert raw_on(b)["made_by"] == own_id(b.conn)
        a.take(b, [unit])
        assert raw_on(a)["made_by"] == own_id(b.conn)
        assert run(a.conn, a.cfg, Refusing(), Refusing()).generated == 0  # A's nightly leaves B's
        assert a.digests()[unit] == b.digests()[unit]

        for side in (a, b):  # LRCLIB's words come to both: each re-lays it alike from what B heard
            update_song(side.conn, find(side).id, lyrics_status="found", lyrics_json=lyrics_json(plain="Both sides"))
            assert [x.id for x in relay_onto_sheets(side.conn, side.cfg)] == [find(side).id]
            assert raw_on(side)["made_by"] == own_id(b.conn)
        assert a.digests()[unit] == b.digests()[unit]  # one unit: the sync finds nothing
        for side in (a, b):
            assert run(side.conn, side.cfg, Refusing(), Refusing()).generated == 0
    finally:
        a.close()
        b.close()


def test_a_sheet_made_elsewhere_over_a_transcript_is_never_heard_again_here(conn, cfg, tmp_path, loud):
    # Its words are the other side's transcript: words heard here would replace nothing (``_words_replace``), so the
    # nightly pass spends no Whisper and no slot on it; the next song offered gets the slot.
    from caracole.autochords.run import MADE_ELSEWHERE, _count_due
    from test_autochords_sheet import _transcript

    s = offered_song(conn, cfg, tmp_path, "River Road", added_at="2026-10-03T00:00:00Z")
    other = offered_song(conn, cfg, tmp_path, "Hill Song", added_at="2026-10-01T00:00:00Z")
    _transcript(conn, s)
    run(conn, cfg, only={s.id})
    assert auto_raw(conn, s)["lyrics_source"] == "transcript"
    conn.execute("DELETE FROM kv WHERE key = ?", (f"transcript:{s.id}",))  # the other side's, never this one's
    s = made_there(conn, get_song(conn, s.id))
    assert _count_due(conn, cfg, [s], Overrides(), hears=1) == 0
    hearing, rec = hearing_of(cfg), FakeRecognizer()
    try:
        stats = run(conn, cfg, rec, hearing=hearing, transcriptions=1)
    finally:
        hearing.close()
    assert heard_names(hearing) == ["Hill Song.wav"]  # the slot went to the other song
    assert rec.calls == [Path(other.audio_path)] and stats.heard == 1
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) == MADE_ELSEWHERE


def test_a_sheet_made_elsewhere_the_owner_said_isnt_sung_is_never_replaced_by_words_heard_here(conn, cfg, tmp_path,
                                                                                                loud):
    # The owner's word, which crosses a sync only as the raw's not_sung_by, wins over Whisper here (it can hear words
    # in an instrumental): neither heard nor replaced by itself; an ask still makes it again.
    from caracole.autochords.run import MADE_ELSEWHERE, _count_due
    from caracole.versions import set_raw
    from test_autochords_sheet import _transcript

    s = offered_song(conn, cfg, tmp_path, "River Road")
    run(conn, cfg)
    s = made_there(conn, get_song(conn, s.id))
    version_id = next(f.version_id for f in kept_files(conn, s.id) if f.name == AUTO_SHEET)
    set_raw(conn, version_id, {**auto_raw(conn, s), "heard_nothing": True, "not_sung_by": "you"})
    assert _count_due(conn, cfg, [s], Overrides(), hears=1) == 0
    hearing = hearing_of(cfg)
    try:
        stats = run(conn, cfg, Refusing(), Refusing(), hearing=hearing, transcriptions=1)
    finally:
        hearing.close()
    assert heard_names(hearing) == [] and (stats.heard, stats.generated) == (0, 0)
    _transcript(conn, s)  # words this side heard all the same (Transcribe the lyrics by hand, say)
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) == MADE_ELSEWHERE
    assert _skip_reason(conn, get_song(conn, s.id), Overrides(), asked=True) is None


def test_a_sheet_made_elsewhere_with_an_instrumental_verdict_is_never_replaced_nor_offered(conn, cfg, tmp_path,
                                                                                            loud):
    from caracole.autochords.run import MADE_ELSEWHERE
    from caracole.autochords.transcript import why_not_offered
    from test_autochords_sheet import _transcript

    s = offered_song(conn, cfg, tmp_path, "River Road")
    update_song(conn, s.id, lyrics_status="instrumental", lyrics_json=lyrics_json(instrumental=True))
    run(conn, cfg)
    s = made_there(conn, get_song(conn, s.id))
    before = auto_raw(conn, s)
    assert why_not_offered(conn, cfg, s, Overrides()) is not None
    _transcript(conn, s)
    hearing = hearing_of(cfg)
    try:
        stats = run(conn, cfg, Refusing(), Refusing(), hearing=hearing, transcriptions=1)
    finally:
        hearing.close()
    assert heard_names(hearing) == [] and stats.generated == 0 and auto_raw(conn, s) == before
    assert _skip_reason(conn, get_song(conn, s.id), Overrides()) == MADE_ELSEWHERE


def test_two_caracoles_words_heard_on_one_win_once_and_the_other_hears_nothing(tmp_path, loud):
    # R5 in the walk: A makes chords alone; B, whose every lyrics site missed, hears the words in its own audio and
    # its sheet over them replaces A's; A takes it, and A's nightly run hears nothing and makes nothing.
    from helpers.peer_libraries import Library

    from caracole.db import kv_set
    from caracole.peer_sync import own_id
    from caracole.songs import find_song

    a, b = Library(tmp_path / "a"), Library(tmp_path / "b")
    try:
        for side in (a, b):
            s = side.song("Nobody", "River Road", sheet=None, lyrics=None)
            with_audio(side.conn, side.root, s, seconds=60.0, lyrics_status="missing",
                       lyrics_at="2026-11-01T00:00:00Z")
            found = find_song(side.conn, s.key)
            for site in ("megalobiz", "azlyrics"):
                kv_set(side.conn, f"{site}:checked:{found.id}", "2026-11-01T00:00:00Z")
        unit = f"song/{s.key}"

        def raw_on(side):
            return auto_raw(side.conn, find_song(side.conn, s.key))

        assert run(a.conn, a.cfg).generated == 1  # A: chords alone (no hearing there)
        b.take(a, [unit])
        hearing = hearing_of(b.cfg)
        try:
            stats = run(b.conn, b.cfg, hearing=hearing, transcriptions=1)
        finally:
            hearing.close()
        assert (stats.heard, stats.generated) == (1, 1)
        assert (raw_on(b)["lyrics_source"], raw_on(b)["made_by"]) == ("transcript", own_id(b.conn))
        a.take(b, [unit])
        hearing = hearing_of(a.cfg)
        try:
            stats = run(a.conn, a.cfg, Refusing(), Refusing(), hearing=hearing, transcriptions=1)
        finally:
            hearing.close()
        assert heard_names(hearing) == [] and (stats.heard, stats.generated) == (0, 0)
        assert a.digests()[unit] == b.digests()[unit]
    finally:
        a.close()
        b.close()
