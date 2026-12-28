"""youtube_fetch.py: which songs get their audio from YouTube, and what a pass keeps.

yt-dlp is ``FakeYtDlp`` (helpers/fake_ytdlp.py): no test reaches YouTube. Auto-chords is
taken to be there (``autochords_missing`` answers none), with model files in tmp_path.
"""

from __future__ import annotations

import dataclasses
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import add_song
from helpers.audio_files import write
from helpers.fake_ytdlp import FakeYtDlp, entry

import caracole.youtube_fetch as yf
from caracole import audio_store
from caracole.config import AutochordsConfig, ProviderPolicy
from caracole.db import kv_get_json, kv_set_json
from caracole.http import ProviderBlocked
from caracole.library import keep_file
from caracole.overrides import Overrides
from caracole.removal import plan_removal, remove_song
from caracole.songs import get_song, update_song
from caracole.versions import upsert_version
from caracole.youtube import Video, YtDlp
from caracole.youtube_urls import watch_url

import sys as _sys

IN_UTC = True  # conftest._in_utc: a time said as a person reads it (stamps.said), in the corpus's zone

_TORCH_BEFORE = {"torch"} & set(_sys.modules)
NOW = datetime(2026, 10, 19, 3, 50, tzinfo=UTC)
TOPIC = "XFkzRNyygfk"
LYRICS = "pyGxJ0y0dbE"
OTHER = "oNOFfl3Hx3s"


@pytest.fixture
def fake(tmp_path):
    return FakeYtDlp(tmp_path / "bin")


@pytest.fixture
def ycfg(cfg, tmp_path, fake, monkeypatch):
    """The config of a caracole with auto-chords, its model files and yt-dlp (the fake)."""
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    models = tmp_path / "models"
    models.mkdir()
    (models / "btc.pt").write_bytes(b"w")
    (models / "beat.ckpt").write_bytes(b"c")
    return dataclasses.replace(cfg, ytdlp_bin=fake.bin, autochords=AutochordsConfig(models / "btc.pt",
                                                                                     models / "beat.ckpt"))


def to_buy(conn, artist="Radiohead", title="Creep", *, duration_ms=239000, **kw):
    """A song on the to-do page's buy list: UG has no sheet of it, and nothing else is to come."""
    song = add_song(conn, artist, title, duration_ms=duration_ms, **kw)
    update_song(conn, song.id, match_decision="not_found")
    return get_song(conn, song.id)


def creep_results(fake):
    fake.search("Radiohead Creep",
                entry(LYRICS, "Radiohead - Creep (Lyrics)", "lyricsfan", 239),
                entry(TOPIC, "Creep", "Radiohead - Topic", 238),
                entry(OTHER, "Creep (Live)", "Radiohead", 260))
    fake.video(TOPIC, "Creep", "Radiohead - Topic", 238, data="the topic upload")
    fake.video(LYRICS, "Radiohead - Creep (Lyrics)", "lyricsfan", 239, data="a lyric video")
    fake.video(OTHER, "Creep (Live)", "Radiohead", 260, data="a live cut")


def runner(cfg, *, budget=6):
    return YtDlp(cfg.ytdlp_bin, ProviderPolicy(budget, (0.0, 0.0)), cfg.cache_dir, sleep=lambda s: None)


def run(conn, cfg, overrides=None, *, budget=6, now=NOW, songs=None):
    with runner(cfg, budget=budget) as yt:
        return yf.youtube_pass(conn, yt, cfg, now, overrides=overrides or Overrides(), songs=songs)


# --- the route ---------------------------------------------------------------------------------


def test_the_route_needs_auto_chords_its_models_and_yt_dlp(ycfg, cfg, tmp_path, monkeypatch):
    assert yf.route_problem(ycfg) is None
    off = dataclasses.replace(ycfg, providers={**ycfg.providers, "youtube": ProviderPolicy(6, (3.75, 7.5), False)})
    assert yf.route_problem(off) == "turned off ([providers.youtube] enabled = false)"
    no_models = dataclasses.replace(ycfg, autochords=AutochordsConfig(None, tmp_path / "models" / "beat.ckpt"))
    assert yf.route_problem(no_models) == "auto-chords has no BTC weights configured"
    gone = dataclasses.replace(ycfg, autochords=AutochordsConfig(tmp_path / "nope.pt", tmp_path / "models/beat.ckpt"))
    assert yf.route_problem(gone) == f"auto-chords' BTC weights aren't there ({tmp_path / 'nope.pt'})"
    no_ytdlp = dataclasses.replace(ycfg, ytdlp_bin=str(tmp_path / "no-yt-dlp"))
    assert yf.route_problem(no_ytdlp) == f"yt-dlp isn't there ({tmp_path / 'no-yt-dlp'})"
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch", "librosa"])
    assert yf.route_problem(ycfg) == ("built without auto-chords (missing: torch, librosa): nothing "
                                      "to make of the audio")


def test_in_the_tests_a_config_read_from_the_environment_finds_no_real_yt_dlp(tmp_path, monkeypatch):
    # conftest's guard: in `nix develop .#autochords` torch imports, the model paths are set and
    # yt-dlp is on PATH, and a command must still never run it.
    from caracole.config import load_config

    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    for name in ("btc.pt", "beat.ckpt"):
        (tmp_path / name).write_bytes(b"m")
    FakeYtDlp(tmp_path / "on-path")  # a yt-dlp on PATH, as the dev shell has
    monkeypatch.setenv("PATH", f"{tmp_path / 'on-path'}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CARACOLE_BTC_WEIGHTS", str(tmp_path / "btc.pt"))
    monkeypatch.setenv("CARACOLE_BEAT_CHECKPOINT", str(tmp_path / "beat.ckpt"))
    assert yf.route_problem(load_config(None)).startswith("yt-dlp isn't there")


def test_transcription_needs_neither_youtube_nor_yt_dlp(ycfg, tmp_path, monkeypatch):
    import importlib.util

    monkeypatch.delenv("CARACOLE_TORCH_CUDA", raising=False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: None if name == "whisper" else object())
    off = dataclasses.replace(ycfg, providers={**ycfg.providers, "youtube": ProviderPolicy(6, (3.75, 7.5), False)},
                              ytdlp_bin=str(tmp_path / "no-yt-dlp"))
    assert yf.route_problem(off) is not None and yf.autochords_problem(off) is None
    assert yf.transcribe_problem(off) == "built without Whisper"  # past the audio, whatever YouTube is
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    assert yf.autochords_problem(off) == yf.transcribe_problem(off)
    assert yf.transcribe_reason(off) == "auto-chords isn't installed"


def test_the_gpu_build_without_its_gpu_transcribes_nothing(ycfg, tmp_path, monkeypatch):
    import importlib.util

    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: object())
    whisper, demucs = tmp_path / "w.pt", tmp_path / "d.st"
    whisper.write_bytes(b"w")
    demucs.write_bytes(b"d")
    bin_dir = tmp_path / "demucs-bin"
    bin_dir.mkdir()
    (bin_dir / "demucs").write_text("#!/bin/sh\n")
    (bin_dir / "demucs").chmod(0o755)
    ready = dataclasses.replace(ycfg, demucs_bin=str(bin_dir / "demucs"), autochords=dataclasses.replace(
        ycfg.autochords, whisper_model=whisper, separator_model=demucs))
    monkeypatch.setenv("CARACOLE_TORCH_CUDA", "1")
    monkeypatch.setattr(yf.Path, "exists", lambda self: False)
    assert yf.transcribe_problem(ready) == ("the GPU build's separator needs the GPU, which this unit doesn't see "
                                            "(no /dev/nvidiactl)")
    assert yf.transcribe_reason(ready) == "the GPU isn't visible here"
    monkeypatch.setattr(yf.Path, "exists", lambda self: str(self) == "/dev/nvidiactl")
    assert yf.transcribe_problem(ready) is None
    monkeypatch.delenv("CARACOLE_TORCH_CUDA")
    monkeypatch.setattr(yf.Path, "exists", lambda self: False)
    assert yf.transcribe_problem(ready) is None


def test_transcribe_problem_starts_with_the_auto_chords_route(ycfg, tmp_path, monkeypatch):
    import importlib.util
    import sys

    monkeypatch.delenv("CARACOLE_TORCH_CUDA", raising=False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: None if name == "whisper" else object())
    assert yf.transcribe_problem(ycfg) == "built without Whisper"
    assert yf.transcribe_reason(ycfg) == "Whisper isn't installed"
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: object())
    whisper, demucs = tmp_path / "models" / "large-v3.pt", tmp_path / "models" / "htdemucs.safetensors"
    assert "no Whisper model" in yf.transcribe_problem(ycfg)
    assert yf.transcribe_reason(ycfg) == "the transcription models are missing"
    with_paths = dataclasses.replace(ycfg, autochords=dataclasses.replace(
        ycfg.autochords, whisper_model=whisper, separator_model=demucs))
    assert "Whisper model isn't there" in yf.transcribe_problem(with_paths)
    whisper.write_bytes(b"w")
    assert "separator model isn't there" in yf.transcribe_problem(with_paths)
    demucs.write_bytes(b"d")
    assert yf.transcribe_problem(with_paths) == f"demucs-rs isn't there ({with_paths.demucs_bin})"
    assert yf.transcribe_reason(with_paths) == "demucs-rs is missing"
    bin_dir = tmp_path / "demucs-bin"
    bin_dir.mkdir()
    (bin_dir / "demucs").write_text("#!/bin/sh\n")
    (bin_dir / "demucs").chmod(0o755)
    ready = dataclasses.replace(with_paths, demucs_bin=str(bin_dir / "demucs"))
    assert yf.transcribe_problem(ready) is None
    assert yf.transcribe_reason(ready) is None
    assert "torch" not in sys.modules or "torch" in _TORCH_BEFORE


def test_transcribe_time_is_a_couple_of_minutes_on_a_gpu_and_up_to_half_an_hour_without(cfg, monkeypatch):
    # Measured on the GPU (Task 14): 83-87 s warm for a 149 s song, 150 s cold.
    monkeypatch.delenv("CARACOLE_TORCH_CUDA", raising=False)
    assert yf.transcribe_time(cfg) == "up to half an hour"
    monkeypatch.setenv("CARACOLE_TORCH_CUDA", "1")
    monkeypatch.setattr(yf.Path, "exists", lambda self: str(self) == "/dev/nvidiactl")
    assert yf.transcribe_time(cfg) == "a couple of minutes"
    cpu = dataclasses.replace(cfg, autochords=dataclasses.replace(cfg.autochords, transcribe_device="cpu"))
    assert yf.transcribe_time(cpu) == "up to half an hour"
    monkeypatch.setattr(yf.Path, "exists", lambda self: False)
    assert yf.transcribe_time(cfg) == "up to half an hour"


def test_without_auto_chords_the_packages_are_looked_for_and_never_imported():
    import sys

    missing = yf.autochords_missing()
    assert all(name not in sys.modules for name in missing)


def test_while_youtube_cools_down_its_songs_wait_blocked(conn, ycfg):
    from caracole.health import record_block

    song = to_buy(conn)
    record_block(conn, "youtube", NOW, "youtube: Sign in to confirm you're not a bot")
    state = yf.song_state(conn, song, Overrides(), NOW)
    assert state.state == yf.BLOCKED and state.detail == "until 20 Oct, 05:50"
    assert yf.song_state(conn, song, Overrides(), NOW + timedelta(days=2)).state == yf.QUEUED


# --- a pass -------------------------------------------------------------------------------------


@pytest.mark.slow
def test_a_song_on_the_buy_list_gets_its_topic_audio_kept_outside_the_library(conn, ycfg, fake):
    song = to_buy(conn, duration_ms=239000)
    creep_results(fake)
    stats = run(conn, ycfg)
    assert (stats.tried, stats.downloaded, stats.missing, stats.errors) == (1, 1, 0, 0)
    after = get_song(conn, song.id)
    audio = Path(after.audio_path)
    assert audio == ycfg.cache_dir / "youtube" / f"{song.id}-{TOPIC}.m4a"
    assert audio.read_text() == "the topic upload" and after.audio_mtime == audio.stat().st_mtime
    assert not list(ycfg.library_dir.rglob("*.m4a"))  # the synced library holds no audio
    assert [p.name for p in (ycfg.cache_dir / "youtube").iterdir()] == [audio.name]  # no download folder left
    assert yf.youtube_audio(conn, after) == Video(TOPIC, "Creep", "Radiohead - Topic", 238.0)
    record = kv_get_json(conn, f"youtube:{song.id}")
    assert record["video"]["url"] == watch_url(TOPIC) and record["source"] == "search"
    assert [a[-1] for a in fake.argvs()] == ["ytsearch8:Radiohead Creep", watch_url(TOPIC)]


@pytest.mark.slow
def test_the_video_must_fit_lrclibs_duration_when_the_song_has_none(conn, ycfg, fake):
    song = to_buy(conn, duration_ms=None)
    update_song(conn, song.id, lyrics_status="found", lyrics_json=json.dumps(
        {"id": 1, "plainLyrics": "When you were here before", "syncedLyrics": None, "duration": 262.0,
         "instrumental": False}))
    creep_results(fake)
    run(conn, ycfg)
    assert get_song(conn, song.id).audio_path.endswith(f"-{OTHER}.m4a")  # the only one 260 s long


def test_songs_caracole_may_still_find_a_sheet_for_or_has_audio_for_are_left_alone(conn, ycfg, fake):
    waiting = add_song(conn, "Oasis", "Wonderwall")
    update_song(conn, waiting.id, match_decision="accept")  # its UG fetch is still to come
    bought = to_buy(conn, "Blur", "Beetlebum")
    update_song(conn, bought.id, audio_path="/music/Blur - Beetlebum.flac")
    found = to_buy(conn, "Pulp", "Common People")
    update_song(conn, found.id, status="found")
    ignored = to_buy(conn, "Suede", "Animal Nitrate")
    unmatched = add_song(conn, "Elastica", "Connection")
    o = Overrides(ignore=frozenset({ignored.key}))
    assert yf.songs_for_youtube(conn, o, NOW) == []
    assert run(conn, ycfg, o).tried == 0 and fake.argvs() == []
    assert unmatched.match_decision is None


@pytest.mark.slow
def test_a_song_youtube_has_nothing_for_is_a_miss_asked_about_again_after_30_days(conn, ycfg, fake):
    song = to_buy(conn)
    fake.search("Radiohead Creep", entry(OTHER, "Creep", "Stone Temple Pilots - Topic"))
    assert run(conn, ycfg).missing == 1
    assert get_song(conn, song.id).audio_path is None
    assert kv_get_json(conn, f"youtube:{song.id}")["missing_at"] == "2026-10-19T03:50:00Z"
    assert yf.songs_for_youtube(conn, Overrides(), NOW + timedelta(days=29)) == []
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW + timedelta(days=31))] == [song.id]


@pytest.mark.slow
def test_a_pasted_video_is_downloaded_without_a_search(conn, ycfg, fake):
    song = to_buy(conn)
    fake.video(OTHER, "Radiohead - Creep (Live at Glastonbury)", "someone", 300, data="the live one")
    o = Overrides(youtube={song.key: OTHER})
    stats = run(conn, ycfg, o)
    assert stats.downloaded == 1 and [a[-1] for a in fake.argvs()] == [watch_url(OTHER)]
    assert Path(get_song(conn, song.id).audio_path).read_text() == "the live one"
    record = kv_get_json(conn, f"youtube:{song.id}")
    assert record["source"] == "pasted" and record["video"]["title"] == "Radiohead - Creep (Live at Glastonbury)"


@pytest.mark.slow
def test_a_pasted_video_also_serves_a_song_its_search_found_nothing_for(conn, ycfg, fake):
    song = to_buy(conn)
    run(conn, ycfg)  # no results: a miss
    fake.video(OTHER, data="pasted")
    run(conn, ycfg, Overrides(youtube={song.key: OTHER}))
    assert Path(get_song(conn, song.id).audio_path).read_text() == "pasted"


@pytest.mark.slow
def test_a_new_paste_replaces_the_audio_and_none_takes_it_away(conn, ycfg, fake):
    song = to_buy(conn)
    creep_results(fake)
    run(conn, ycfg)
    first = Path(get_song(conn, song.id).audio_path)
    run(conn, ycfg, Overrides(youtube={song.key: LYRICS}))
    second = Path(get_song(conn, song.id).audio_path)
    assert second.read_text() == "a lyric video" and not first.exists()
    assert yf.youtube_audio(conn, get_song(conn, song.id)).id == LYRICS
    calls = len(fake.argvs())
    run(conn, ycfg, Overrides(youtube={song.key: LYRICS}))  # the same paste: nothing to do
    assert len(fake.argvs()) == calls
    run(conn, ycfg, Overrides(youtube={song.key: None}))
    assert get_song(conn, song.id).audio_path is None and not second.exists()
    assert len(fake.argvs()) == calls  # "none" asks YouTube nothing
    assert yf.songs_for_youtube(conn, Overrides(youtube={song.key: None}), NOW) == []


@pytest.mark.slow
def test_a_spent_budget_keeps_the_pick_and_the_next_run_only_downloads(conn, ycfg, fake):
    first = to_buy(conn, added_at="2026-10-02T00:00:00Z")
    second = to_buy(conn, "Radiohead", "Karma Police", duration_ms=200000, added_at="2026-10-01T00:00:00Z")
    creep_results(fake)
    fake.search("Radiohead Karma Police", entry(OTHER, "Karma Police", "Radiohead - Topic", 200))
    stats = run(conn, ycfg, budget=3)  # newest first: Creep's search and download, Karma Police's search
    assert stats.budget_exhausted and stats.downloaded == 1
    assert get_song(conn, first.id).audio_path and get_song(conn, second.id).audio_path is None
    assert kv_get_json(conn, f"youtube:{second.id}")["video"]["id"] == OTHER
    fake.video(OTHER, "Karma Police", "Radiohead - Topic", data="karma")
    before = len(fake.argvs())
    run(conn, ycfg)
    assert [a[-1] for a in fake.argvs()[before:]] == [watch_url(OTHER)]
    assert Path(get_song(conn, second.id).audio_path).read_text() == "karma"


def test_a_spent_budget_or_a_block_before_any_run_marks_no_miss(conn, ycfg, fake):
    # Nothing asked is no miss (place 22): with no yt-dlp run behind it, no "no video" (missing_at) is recorded
    song = to_buy(conn)
    creep_results(fake)
    stats = run(conn, ycfg, budget=0)
    assert stats.budget_exhausted and fake.argvs() == []
    assert "missing_at" not in (kv_get_json(conn, f"youtube:{song.id}") or {})
    with runner(ycfg) as yt:
        yt._blocked = ProviderBlocked("youtube", None, 429, "earlier")  # a block met before this song's turn
        with pytest.raises(ProviderBlocked):
            yf.youtube_pass(conn, yt, ycfg, NOW, overrides=Overrides())
    assert fake.argvs() == [] and "missing_at" not in (kv_get_json(conn, f"youtube:{song.id}") or {})
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW)] == [song.id]


@pytest.mark.slow
def test_an_error_is_no_miss_and_the_song_waits_for_the_next_run(conn, ycfg, fake):
    song = to_buy(conn)
    fake.search("Radiohead Creep", stderr="ERROR: Unable to download API page: HTTP Error 503: Service Unavailable",
                exit=1)
    stats = run(conn, ycfg)
    assert (stats.errors, stats.missing) == (1, 0)
    assert [(s.id, e.status) for s, e in stats.failures] == [(song.id, 503)]
    record = kv_get_json(conn, f"youtube:{song.id}")
    assert "missing_at" not in record and "503" in record["error"]
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW)] == [song.id]


@pytest.mark.slow
def test_a_picked_video_whose_download_fails_the_same_way_every_night_gives_way_to_the_next(conn, ycfg, fake):
    song = to_buy(conn)
    creep_results(fake)
    fake.video(TOPIC, stderr="ERROR: [youtube] XFkzRNyygfk: Requested format is not available", exit=1)
    for night in range(yf.GIVE_UP_AFTER):
        stats = run(conn, ycfg, now=NOW + timedelta(days=night))
        assert (stats.errors, stats.missing) == (1, 0)
    record = kv_get_json(conn, f"youtube:{song.id}")
    assert record["skip"] == [TOPIC] and record["video"] is None and "missing_at" not in record  # no miss
    assert "Requested format is not available" in record["error"]
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW)] == [song.id]
    run(conn, ycfg, now=NOW + timedelta(days=yf.GIVE_UP_AFTER))
    assert get_song(conn, song.id).audio_path.endswith(f"-{LYRICS}.m4a")  # searched again: the next pick
    assert [a[-1] for a in fake.argvs()].count("ytsearch8:Radiohead Creep") == 2


@pytest.mark.slow
def test_a_network_error_never_counts_against_the_picked_video(conn, ycfg, fake):
    song = to_buy(conn)
    creep_results(fake)
    fake.video(TOPIC, stderr="ERROR: [youtube] XFkzRNyygfk: Unable to download webpage: <urlopen error [Errno -3] "
                             "Temporary failure in name resolution>", exit=1)
    for night in range(yf.GIVE_UP_AFTER + 1):
        run(conn, ycfg, now=NOW + timedelta(days=night))
    record = kv_get_json(conn, f"youtube:{song.id}")
    assert record["video"]["id"] == TOPIC and record["skip"] == []


@pytest.mark.slow
def test_a_pasted_video_whose_download_fails_the_same_way_every_night_waits_for_another_paste(conn, ycfg, fake):
    song = to_buy(conn)
    fake.video(OTHER, stderr="ERROR: [youtube] oNOFfl3Hx3s: Requested format is not available", exit=1)
    o = Overrides(youtube={song.key: OTHER})
    for night in range(yf.GIVE_UP_AFTER):
        assert [s.id for s in yf.songs_for_youtube(conn, o, NOW)] == [song.id]
        run(conn, ycfg, o, now=NOW + timedelta(days=night))
    assert yf.songs_for_youtube(conn, o, NOW) == []
    state = yf.song_state(conn, get_song(conn, song.id), o, NOW)
    assert state.state == yf.UNUSABLE and "Requested format is not available" in state.detail


@pytest.mark.slow
def test_a_tunnel_the_proxy_couldnt_connect_never_counts_against_a_pasted_video(conn, ycfg, fake):
    # The phone's gate (a proxy) answers a CONNECT it can't resolve or connect 502, a connect timeout 504: the
    # network's failure, in the pinned yt-dlp's own words.
    song = to_buy(conn)
    fake.video(OTHER, stderr=f"ERROR: [youtube] {OTHER}: Unable to download API page: <urlopen error Tunnel "
                             "connection failed: 502 Bad Gateway> (caused by ProxyError('<urlopen error Tunnel "
                             "connection failed: 502 Bad Gateway>'))", exit=1)
    o = Overrides(youtube={song.key: OTHER})
    for night in range(yf.GIVE_UP_AFTER + 1):
        run(conn, ycfg, o, now=NOW + timedelta(days=night))
    record = kv_get_json(conn, f"youtube:{song.id}")
    assert record["failures"] == {} and record["unusable"] is None
    assert [s.id for s in yf.songs_for_youtube(conn, o, NOW)] == [song.id]


@pytest.mark.slow
def test_songs_whose_last_try_failed_come_after_the_others(conn, ycfg, fake):
    failing = to_buy(conn, added_at="2026-10-02T00:00:00Z")  # the newest
    other = to_buy(conn, "Radiohead", "Karma Police", added_at="2026-10-01T00:00:00Z")
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW)] == [failing.id, other.id]
    fake.search("Radiohead Creep", stderr="ERROR: Unable to download API page: HTTP Error 502: Bad Gateway", exit=1)
    run(conn, ycfg, songs=[get_song(conn, failing.id)])
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW)] == [other.id, failing.id]


@pytest.mark.slow
def test_a_block_stops_the_pass_and_marks_no_song(conn, ycfg, fake):
    first = to_buy(conn, added_at="2026-10-02T00:00:00Z")
    second = to_buy(conn, "Radiohead", "Karma Police", added_at="2026-10-01T00:00:00Z")
    fake.search("Radiohead Creep", stderr="ERROR: [youtube] Sign in to confirm you’re not a bot", exit=1)
    with pytest.raises(ProviderBlocked):
        run(conn, ycfg)
    assert len(fake.argvs()) == 1
    for song in (first, second):
        record = kv_get_json(conn, f"youtube:{song.id}") or {}
        assert "missing_at" not in record and get_song(conn, song.id).audio_path is None


@pytest.mark.slow
def test_a_searched_video_that_cant_be_had_is_passed_over_for_the_next_one(conn, ycfg, fake):
    song = to_buy(conn)
    creep_results(fake)
    fake.video(TOPIC, stderr="ERROR: [youtube] XFkzRNyygfk: Video unavailable", exit=1)
    stats = run(conn, ycfg)
    assert stats.unavailable == 1 and stats.errors == 0 and get_song(conn, song.id).audio_path is None
    assert kv_get_json(conn, f"youtube:{song.id}")["skip"] == [TOPIC]
    run(conn, ycfg)
    assert get_song(conn, song.id).audio_path.endswith(f"-{LYRICS}.m4a")


@pytest.mark.slow
def test_a_pasted_video_that_cant_be_had_waits_for_another_paste(conn, ycfg, fake):
    song = to_buy(conn)
    fake.video(OTHER, stderr="ERROR: [youtube] oNOFfl3Hx3s: Private video", exit=1)
    o = Overrides(youtube={song.key: OTHER})
    run(conn, ycfg, o)
    state = yf.song_state(conn, get_song(conn, song.id), o, NOW)
    assert state.state == yf.UNUSABLE and "Private video" in state.detail
    assert yf.songs_for_youtube(conn, o, NOW) == []
    fake.video(LYRICS, data="another")
    run(conn, ycfg, Overrides(youtube={song.key: LYRICS}))
    assert Path(get_song(conn, song.id).audio_path).read_text() == "another"


@pytest.mark.slow
def test_a_pasted_video_that_cant_be_had_for_a_song_with_audio_waits_for_another_paste_too(conn, ycfg, fake):
    song = to_buy(conn)
    creep_results(fake)
    run(conn, ycfg)  # the Topic upload's audio
    fake.video(OTHER, stderr="ERROR: [youtube] oNOFfl3Hx3s: Private video", exit=1)
    o = Overrides(youtube={song.key: OTHER})
    assert run(conn, ycfg, o).unavailable == 1
    before = len(fake.argvs())
    for night in (1, 2, 3):
        later = NOW + timedelta(days=night)
        assert yf.songs_for_youtube(conn, o, later) == []
        run(conn, ycfg, o, now=later)
    assert len(fake.argvs()) == before  # YouTube refused it once: it isn't asked again every night
    after = get_song(conn, song.id)
    assert Path(after.audio_path).read_text() == "the topic upload"  # the audio it had stays
    state = yf.song_state(conn, after, o, NOW)
    assert state.state == yf.UNUSABLE and state.video == Video(OTHER) and "Private video" in state.detail
    assert state.audio_from.id == TOPIC
    assert yf.song_states(conn, o, NOW)[song.id].state == yf.UNUSABLE
    fake.video(LYRICS, data="another")
    run(conn, ycfg, Overrides(youtube={song.key: LYRICS}))  # another paste is taken
    assert Path(get_song(conn, song.id).audio_path).read_text() == "another"


@pytest.mark.slow
def test_one_song_by_hand_is_looked_up_even_when_its_search_missed_lately(conn, ycfg, fake):
    song = to_buy(conn)
    run(conn, ycfg)  # a miss
    creep_results(fake)
    stats = run(conn, ycfg, songs=[get_song(conn, song.id)])
    assert stats.downloaded == 1


@pytest.mark.slow
def test_a_purchase_takes_the_youtube_audios_place(conn, ycfg, fake):
    from caracole.music import scan_music

    song = to_buy(conn)
    creep_results(fake)
    run(conn, ycfg)
    ycfg.music_dir.mkdir(parents=True)
    bought = ycfg.music_dir / "Radiohead - Creep.flac"
    bought.write_bytes(b"not really flac")
    scan_music(conn, ycfg.music_dir)
    after = get_song(conn, song.id)
    assert after.audio_path == str(bought) and yf.youtube_audio(conn, after) is None
    assert yf.songs_for_youtube(conn, Overrides(), NOW) == []


@pytest.mark.slow
def test_audio_gone_from_the_cache_is_taken_again_until_its_chords_are_done(conn, ycfg, fake):
    import shutil

    song = to_buy(conn)
    creep_results(fake)
    run(conn, ycfg)
    shutil.rmtree(ycfg.cache_dir / "youtube")  # the cache folder emptied; Music/ has nothing to scan
    before = len(fake.argvs())
    run(conn, ycfg)
    assert [a[-1] for a in fake.argvs()[before:]] == [watch_url(TOPIC)]  # the same pick, and no search
    audio = Path(get_song(conn, song.id).audio_path)
    assert audio.read_text() == "the topic upload"
    auto_sheet(conn, ycfg, get_song(conn, song.id))
    audio.unlink()
    before = len(fake.argvs())
    run(conn, ycfg)
    assert len(fake.argvs()) == before  # its chords are done: its audio isn't needed again
    after = get_song(conn, song.id)
    assert after.audio_path is None and after.status == "found"
    assert kv_get_json(conn, f"youtube:{song.id}")["audio"] is None


@pytest.mark.slow
def test_audio_no_song_or_record_names_goes(conn, ycfg, fake):
    song = to_buy(conn)
    creep_results(fake)
    run(conn, ycfg)
    kept = Path(get_song(conn, song.id).audio_path)
    stray = ycfg.cache_dir / "youtube" / f"{song.id + 1}-{OTHER}.m4a"  # a song merged into another took its record
    stray.write_bytes(b"left over")
    run(conn, ycfg)
    assert kept.is_file() and not stray.exists()


def test_a_videos_sound_stays_once_the_song_has_a_human_sheet(conn, ycfg):
    # It is the song's recording, for its sheet to play: until [youtube] declines it, or other audio takes its place.
    song = to_buy(conn)
    audio = ycfg.cache_dir / "youtube" / f"{song.id}-{TOPIC}.m4a"
    audio.parent.mkdir(parents=True)
    audio.write_text("the topic upload")
    song = youtube_gave(conn, song, path=str(audio))
    auto_sheet(conn, ycfg, song)
    human_sheet(conn, ycfg, song)
    assert not yf.tidy(conn, ycfg, Overrides())
    after = get_song(conn, song.id)
    assert after.audio_path == str(audio) and audio.read_text() == "the topic upload"
    assert yf.youtube_audio(conn, after).id == TOPIC
    pasted = Overrides(youtube={song.key: OTHER})  # nor is another video's taken for it by itself, whatever is pasted
    assert yf.songs_for_youtube(conn, Overrides(), NOW) == yf.songs_for_youtube(conn, pasted, NOW) == []
    assert yf.tidy(conn, ycfg, Overrides(youtube={song.key: None}))
    assert get_song(conn, song.id).audio_path is None and not audio.exists()


# --- what the to-do page and index.html show -----------------------------------------------------


def human_sheet(conn, cfg, song):
    v = upsert_version(conn, provider="ug", tab_id="1", song_id=song.id, slot="sheet", kind="chords", rating=5, votes=9,
                       version=1, label=None, url="u", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=get_song(conn, song.id), version_id=v, name="sheet.txt", data=b"[C]x", rank=1)


def auto_sheet(conn, cfg, song):
    v = upsert_version(conn, provider="auto", tab_id=str(song.id), song_id=song.id, slot="sheet", kind="auto",
                       rating=0, votes=0, version=1, label=None, url="x", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet (auto).txt", data=b"x", rank=1)
    update_song(conn, song.id, status="found", autochords_mtime=get_song(conn, song.id).audio_mtime)


@pytest.mark.slow
def test_each_song_without_a_human_sheet_has_a_state(conn, ycfg, fake):
    queued = to_buy(conn, "Radiohead", "Karma Police")
    creep = to_buy(conn)
    missing = to_buy(conn, "Radiohead", "Airbag")
    declined = to_buy(conn, "Radiohead", "Let Down")
    creep_results(fake)
    fake.search("Radiohead Karma Police", stderr="ERROR: HTTP Error 502: Bad Gateway", exit=1)
    o = Overrides(youtube={declined.key: None})
    run(conn, ycfg, o, songs=[get_song(conn, creep.id), get_song(conn, missing.id), get_song(conn, queued.id)])
    states = yf.song_states(conn, o, NOW)
    assert {s.title: states[s.id].state for s in (queued, creep, missing, declined)} == {
        "Karma Police": yf.QUEUED, "Creep": yf.DOWNLOADED, "Airbag": yf.MISSING, "Let Down": yf.DECLINED}
    assert "502" in states[queued.id].detail  # the last try's error, tried again next run
    assert states[creep.id].video.id == TOPIC
    auto_sheet(conn, ycfg, get_song(conn, creep.id))
    assert yf.song_states(conn, o, NOW)[creep.id].state == yf.CHORDS
    human_sheet(conn, ycfg, creep)
    assert creep.id not in yf.song_states(conn, o, NOW)  # a human sheet: off the list


def test_a_song_a_lookup_kept_a_human_sheet_for_in_the_passs_pause_is_left_alone(conn, ycfg, fake):
    # The pause between two yt-dlp runs hands caracole's lock to a waiting lookup, which keeps the second song a
    # sheet from UG: yt-dlp only runs for a song with no human sheet, so the pass, reading each song again before its
    # turn, leaves it alone.
    first = to_buy(conn, "Radiohead", "Creep", added_at="2026-11-02T00:00:00Z")
    second = to_buy(conn, "Oasis", "Wonderwall", added_at="2026-11-01T00:00:00Z")
    fake.search("Radiohead Creep", entry("XFkzRNyygfk", "Creep", "Radiohead - Topic", 239))
    fake.video("XFkzRNyygfk", "Creep", "Radiohead - Topic", 239)
    fake.search("Oasis Wonderwall", entry("oNOFfl3Hx3s", "Wonderwall", "Oasis - Topic", 239))
    fake.video("oNOFfl3Hx3s", "Wonderwall", "Oasis - Topic", 239)
    assert [s.id for s in yf.songs_for_youtube(conn, Overrides(), NOW)] == [first.id, second.id]
    handed = []

    def pause(seconds: float) -> None:
        if handed:
            return
        handed.append(seconds)
        v = upsert_version(conn, provider="ug", tab_id="1001", song_id=second.id, slot="sheet", kind="chords",
                           rating=4.8, votes=100, version=1, label=None, url="u", raw={}, now="x")
        keep_file(conn, ycfg.library_dir, song=second, version_id=v, name="sheet.txt", data=b"[C]x", rank=1)
        update_song(conn, second.id, status="found", match_decision="accept")

    with YtDlp(ycfg.ytdlp_bin, ProviderPolicy(6, (5.0, 5.0)), ycfg.cache_dir, sleep=pause) as yt:
        stats = yf.youtube_pass(conn, yt, ycfg, NOW, overrides=Overrides())
    assert handed
    targets = [argv[-1] for argv in fake.argvs()]
    assert not any("Wonderwall" in t or "oNOFfl3Hx3s" in t for t in targets)
    assert stats.downloaded == 1 and get_song(conn, second.id).audio_path is None


@pytest.fixture
def meanwhile(conn, ycfg, monkeypatch):
    """A pass with the runner the commands make, whose first pause, between its first song's search and its download,
    hands caracole's lock to what you asked for meanwhile (``then``)."""
    from caracole.commands import _common

    def passing(then) -> yf.YouTubeStats:
        waiting = [then]

        def hand_over(cfg_, conn_=None) -> bool:
            if not waiting:
                return False
            waiting.pop()()
            monkeypatch.setattr(_common, "_handoffs", _common.handoffs() + 1)
            return True

        monkeypatch.setattr(_common, "hand_over", hand_over)
        monkeypatch.setattr(_common, "sleep", lambda seconds: None)
        with _common.make_youtube(ycfg, conn, "run") as yt:
            stats = yf.youtube_pass(conn, yt, ycfg, NOW, overrides=Overrides())
        assert not waiting
        return stats

    return passing


def test_a_file_you_give_a_song_during_its_own_turn_stays_its_recording(conn, ycfg, fake, meanwhile, tmp_path):
    song = to_buy(conn)
    creep_results(fake)
    mine = write(tmp_path / "mine.wav", "WAV", 2.0)
    stats = meanwhile(lambda: audio_store.keep(ycfg, conn, song, mine, move=False))
    now = get_song(conn, song.id)
    assert audio_store.uploaded(ycfg, now) is not None and yf.youtube_audio(conn, now) is None
    assert stats.downloaded == 0 and list(yf.audio_dir(ycfg).iterdir()) == []


def test_none_said_during_a_pass_is_kept_to_for_the_song_at_its_turn_and_those_after(conn, ycfg, fake, meanwhile):
    first = to_buy(conn, added_at="2026-11-02T00:00:00Z")
    second = to_buy(conn, "Oasis", "Wonderwall", added_at="2026-11-01T00:00:00Z")
    creep_results(fake)
    fake.search("Oasis Wonderwall", entry(OTHER, "Wonderwall", "Oasis - Topic", 239))

    def none() -> None:
        for song in (first, second):
            yf.decline(conn, ycfg, song.display)

    meanwhile(none)
    assert [get_song(conn, song.id).audio_path for song in (first, second)] == [None, None]
    assert not any("Wonderwall" in argv[-1] for argv in fake.argvs())


@pytest.mark.parametrize("fails", [False, True])
def test_a_song_removed_during_its_own_turn_leaves_no_record_for_the_next_song_of_its_id(conn, ycfg, fake, meanwhile,
                                                                                         fails):
    song = to_buy(conn)
    creep_results(fake)
    if fails:
        fake.video(TOPIC, stderr="ERROR: unable to download video data: HTTP Error 418", exit=1)
    meanwhile(lambda: remove_song(conn, ycfg, plan_removal(conn, ycfg, song)))
    after = to_buy(conn, "Oasis", "Wonderwall")
    assert after.id == song.id and kv_get_json(conn, f"youtube:{after.id}") is None


def test_a_record_that_isnt_one_is_no_record(conn, ycfg):
    song = to_buy(conn)
    kv_set_json(conn, f"youtube:{song.id}", ["not", "a", "record"])
    assert yf.song_state(conn, song, Overrides(), NOW).state == yf.QUEUED


@pytest.mark.slow
def test_youtubes_audio_beside_a_sheet_another_caracole_made_waits_for_no_chords(conn, ycfg, fake):
    # Its sheet stays another caracole's (autochords/run.py MADE_ELSEWHERE): the pages say its chords are done, never
    # that auto-chords works them out next.
    creep = to_buy(conn)
    creep_results(fake)
    run(conn, ycfg, Overrides(), songs=[get_song(conn, creep.id)])
    assert yf.song_states(conn, Overrides(), NOW)[creep.id].state == yf.DOWNLOADED
    auto_sheet(conn, ycfg, get_song(conn, creep.id))
    conn.execute("UPDATE versions SET raw = json_set(raw, '$.made_by', '0f1e2d3c4b5a6978') WHERE song_id = ?",
                 (creep.id,))
    update_song(conn, creep.id, autochords_mtime=None)  # as a take leaves it
    assert yf.song_states(conn, Overrides(), NOW)[creep.id].state == yf.CHORDS


# --- which songs a phone takes by itself, and the computer's step beside a sheet made elsewhere -------------------

PHONE = "0f1e2d3c4b5a6978"  # another caracole's sync:id


def youtube_gave(conn, song, video=TOPIC, path=None):
    """The song's audio as the nightly step leaves it: a file YouTube gave, recorded in kv ``youtube:<id>``."""
    path = path or f"/cache/youtube/{song.id}-{video}.m4a"
    update_song(conn, song.id, audio_path=path, audio_mtime=1.0)
    kv_set_json(conn, f"youtube:{song.id}", {"video": {"id": video, "url": watch_url(video)}, "source": "search",
                                            "audio": path})
    return get_song(conn, song.id)


def sheet_made_there(conn, cfg, song, **raw):
    """An auto sheet another caracole made (its raw's ``made_by``), as a sync's take leaves it."""
    v = upsert_version(conn, provider="auto", tab_id="42", song_id=song.id, slot="sheet", kind="auto", rating=0,
                       votes=0, version=1, label=None, url="x", raw={"made_on": "phone", "made_by": PHONE, **raw},
                       now="x")
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet (auto).txt", data=b"x", rank=1)
    update_song(conn, song.id, status="found", autochords_mtime=None)
    return get_song(conn, song.id)


def noted(conn, song):
    kv_set_json(conn, f"{yf.WANTED_PREFIX}{song.id}", NOW.strftime("%Y-%m-%dT%H:%M:%SZ"))


def a_phones_library(conn, cfg):
    """Songs of every kind the phone's rule weighs, newest first by their names' order here."""
    def song(title, day, **kw):
        return to_buy(conn, "Radiohead", title, added_at=f"2026-10-{day:02d}T00:00:00Z", **kw)

    s = {"noted": song("Noted", 20), "plain": song("Plain", 19), "noted failed": song("Noted Failed", 18),
         "failed": song("Failed", 17), "noted old": song("Noted Old", 16), "missed": song("Missed", 15),
         "pasted": song("Pasted", 14), "declined": song("Declined", 13), "with audio": song("With Audio", 12),
         "unsettled": song("Unsettled", 11), "made there": song("Made There", 10)}
    for name in ("noted", "noted failed", "noted old"):
        noted(conn, s[name])
    for name in ("noted failed", "failed"):
        kv_set_json(conn, f"youtube:{s[name].id}", {"error": "HTTP Error 502", "error_at": "2026-10-18T00:00:00Z"})
    kv_set_json(conn, f"youtube:{s['missed'].id}", {"missing_at": "2026-10-10T00:00:00Z"})
    youtube_gave(conn, s["with audio"])
    update_song(conn, s["unsettled"].id, match_decision=None)
    sheet_made_there(conn, cfg, s["made there"], lyrics="none")
    o = Overrides(youtube={s["pasted"].key: OTHER, s["declined"].key: None, s["with audio"].key: OTHER})
    return s, o


def test_phone_due_is_within_songs_for_youtube(conn, cfg):
    s, o = a_phones_library(conn, cfg)
    computer = [x.id for x in yf.songs_for_youtube(conn, o, NOW)]
    for paired in (False, True):
        due = [x.id for x in yf.phone_due(conn, o, NOW, paired=paired)]
        assert set(due) <= set(computer), paired
    assert [x.id for x in yf.phone_due(conn, o, NOW, paired=False)] == [
        s["noted"].id, s["noted old"].id, s["plain"].id, s["pasted"].id,  # the noted first, then the rest
        s["noted failed"].id, s["failed"].id]  # those whose last try failed last, the noted first among them
    assert s["with audio"].id in computer  # a new paste over YouTube's audio: the computer's, never the phone's


def test_a_paired_phone_takes_the_noted_songs_alone(conn, cfg):
    s, o = a_phones_library(conn, cfg)
    assert [x.id for x in yf.phone_due(conn, o, NOW, paired=True)] == [
        s["noted"].id, s["noted old"].id, s["noted failed"].id]
    kv_set_json(conn, f"youtube:{s['noted'].id}", {"missing_at": "2026-10-18T00:00:00Z"})  # found nothing lately
    assert [x.id for x in yf.phone_due(conn, o, NOW, paired=True)] == [s["noted old"].id, s["noted failed"].id]


def test_the_nightly_step_downloads_nothing_for_a_sheet_another_caracole_made_that_it_would_leave(conn, cfg):
    from caracole.lyrics import Lyrics

    song = youtube_gave(conn, to_buy(conn))
    o = Overrides(youtube={song.key: OTHER})  # a new paste: the step would take its audio
    assert [x.id for x in yf.songs_for_youtube(conn, o, NOW)] == [song.id]
    timed = Lyrics(plain="Hello\n", synced="[00:01.00] Hello\n", instrumental=False, duration=239.0, lrclib_id=1)
    update_song(conn, song.id, lyrics_status="found", lyrics_json=timed.to_json())
    sheet_made_there(conn, cfg, get_song(conn, song.id), lyrics="synced")  # over a site's words: left (R3)
    assert yf.songs_for_youtube(conn, o, NOW) == []
    conn.execute("UPDATE versions SET raw = json_set(raw, '$.lyrics', 'none') WHERE song_id = ?", (song.id,))
    assert yf.songs_for_youtube(conn, o, NOW) == []  # chords alone, but a site has the words: heard ones never win
    conn.execute("UPDATE versions SET raw = json_remove(raw, '$.made_by') WHERE song_id = ?", (song.id,))
    assert [x.id for x in yf.songs_for_youtube(conn, o, NOW)] == [song.id]  # this side's own sheet: as before


def test_words_win_still_downloads_for_a_chords_only_sheet_made_elsewhere(conn, cfg, monkeypatch):
    from caracole.autochords import transcript

    song = youtube_gave(conn, to_buy(conn))
    update_song(conn, song.id, lyrics_status="missing")
    sheet_made_there(conn, cfg, get_song(conn, song.id), lyrics="none")  # chords alone, every site missed
    o = Overrides(youtube={song.key: OTHER})
    assert [x.id for x in yf.songs_for_youtube(conn, o, NOW)] == [song.id]  # words heard here would win (R5)
    conn.execute("UPDATE versions SET raw = json_set(raw, '$.heard_nothing', json('true'), '$.not_sung_by', 'you') "
                 "WHERE song_id = ?", (song.id,))
    assert yf.songs_for_youtube(conn, o, NOW) == []  # the owner said it isn't sung: no words to win
    conn.execute("UPDATE versions SET raw = json_remove(raw, '$.heard_nothing', '$.not_sung_by') WHERE song_id = ?",
                 (song.id,))
    monkeypatch.setattr(transcript, "WORDS_WIN", False)
    assert yf.songs_for_youtube(conn, o, NOW) == []  # without the owner's call, R3 alone


def test_a_phone_never_takes_again_a_video_whose_audio_it_couldnt_hear_until_another_or_30_days(conn):
    from caracole.songs import _PER_SONG_KV

    song = to_buy(conn)
    # its pick remembered, its audio let go by the phone's 3-day sweep
    kv_set_json(conn, f"youtube:{song.id}", {"video": {"id": TOPIC, "url": watch_url(TOPIC)}, "source": "search"})

    def note(video, days):
        at = (NOW - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        kv_set_json(conn, f"{yf.UNHEARD_PREFIX}{song.id}",
                    {"video": video, "at": at, "error": "audio the phone can't read: x"})

    def due(o=Overrides()):
        return [x.id for x in yf.phone_due(conn, o, NOW, paired=False)]

    assert due() == [song.id]
    note(TOPIC, days=4)
    assert due() == []  # the video it would take again
    assert due(Overrides(youtube={song.key: TOPIC})) == []  # pasted, the same video
    assert due(Overrides(youtube={song.key: OTHER})) == [song.id]  # another video pasted
    note(OTHER, days=4)
    assert due() == [song.id]  # a note of another video than its pick
    note(TOPIC, days=31)
    assert due() == [song.id]  # 30 days on
    kv_set_json(conn, f"{yf.UNHEARD_PREFIX}{song.id}", [TOPIC])  # no object: no note
    assert due() == [song.id]
    assert [x.id for x in yf.songs_for_youtube(conn, Overrides(), NOW)] == [song.id]  # the computer's rule unchanged
    assert yf.UNHEARD_PREFIX in _PER_SONG_KV
