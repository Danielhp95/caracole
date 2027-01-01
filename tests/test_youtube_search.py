"""youtube_search.py: YouTube's first videos for a search, its gate, its record and their thumbnails.

The command that runs it (``caracole youtube --search``) is tested in test_commands_youtube.py, with ``FakeYtDlp``
and a fake image host: nothing here reaches the network.
"""

from __future__ import annotations

import struct
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import caracole.youtube_fetch as yf
from caracole.config import AutochordsConfig
from caracole.db import kv_set_json
from caracole.health import record_block
from caracole.http import ROBOTS_DISALLOW, robots_disallows
from caracole.search import STRONG, ArtistHit, IndexFound, IndexHit, LibraryHit, SiteArtist, SiteHit
from caracole.youtube_search import (
    FAILURES_PAUSE,
    KV_PREFIX,
    MAX_BYTES,
    SEARCHES_PER_HOUR,
    THUMB_URL,
    checked_jpeg,
    gate,
    names_an_artist,
    query_key,
    record_failure,
    suggestion,
)

NOW = datetime(2026, 10, 29, 20, 0, tzinfo=UTC)
FIXTURES = Path(__file__).parent / "fixtures" / "youtube"
QUERY = "Nick Cani - Vikingos veganos"
VIDEO = {"id": "lzN7Thn3FV4", "title": "Somos vikingos veganos - Hyperfanes", "channel": "kintanedu",
         "duration": 222.0, "url": "https://www.youtube.com/watch?v=lzN7Thn3FV4"}
OTHER = {"id": "oNOFfl3Hx3s", "title": "Vikingos veganos", "channel": "Nick Cani - Topic", "duration": None,
         "url": "https://www.youtube.com/watch?v=oNOFfl3Hx3s"}


def jpeg(width: int = 480, height: int = 360, *, tail: bytes = b"\xff\xd9", frame: bool = True) -> bytes:
    """A JPEG's skeleton: its start, a JFIF header, a frame of ``width`` × ``height``, a scan, its end."""
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof0 = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    sos = b"\xff\xda" + struct.pack(">HB", 8, 1) + b"\x01\x00\x00\x3f\x00"
    return b"\xff\xd8" + app0 + (sof0 if frame else b"") + sos + b"\x12\x34\x56" + tail


@pytest.fixture
def able(cfg, tmp_path, monkeypatch):
    """A caracole that makes a sheet from a video: auto-chords' packages taken to be there, its model files, a
    yt-dlp (never run here)."""
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    ytdlp = tmp_path / "bin" / "yt-dlp"
    ytdlp.parent.mkdir()
    ytdlp.write_text("#!/bin/sh\nexit 1\n")
    ytdlp.chmod(0o755)
    return replace(cfg, ytdlp_bin=str(ytdlp), autochords=AutochordsConfig(**files))


# --- the image host's robots.txt ------------------------------------------------------------------------


def test_robots_rules_are_the_live_files_user_agent_star_group():
    lines = (FIXTURES / "ytimg-robots.txt").read_text(encoding="utf-8").splitlines()
    group = lines[lines.index("User-agent: *") + 1:]
    assert ROBOTS_DISALLOW["i.ytimg.com"] == tuple(line.split(":", 1)[1].strip() for line in group
                                                   if line.startswith("Disallow:"))
    assert robots_disallows(THUMB_URL.format(id=VIDEO["id"])) is None
    assert robots_disallows(f"https://i.ytimg.com/sb/{VIDEO['id']}/storyboard3_L0/default.jpg") == "/sb/"


# --- a thumbnail's bytes ----------------------------------------------------------------------------------


def test_a_jpeg_is_kept_as_it_is():
    image = jpeg()
    assert checked_jpeg(image) == image


@pytest.mark.parametrize("data", [
    b"",
    b"\x89PNG\r\n\x1a\n" + b"\x00" * 40,  # a PNG
    b"<!doctype html><title>Sign in</title>",  # a page in an image's place
    jpeg()[:-2],  # cut short: no end
    jpeg(0, 360),  # no width
    jpeg(4096, 360),  # too wide for a thumbnail
    jpeg(frame=False),  # no frame before the scan
    jpeg()[:30],  # cut short in its segments
    jpeg(tail=b"\x00" * MAX_BYTES + b"\xff\xd9"),  # too big
], ids=["empty", "png", "html", "no-end", "no-width", "too-wide", "no-frame", "cut-short", "too-big"])
def test_anything_else_is_no_thumbnail(data):
    assert checked_jpeg(data) is None


# --- when a search goes --------------------------------------------------------------------------------------


def test_a_querys_key_is_its_words_in_alphabetical_order():
    assert query_key(QUERY) == query_key("vikingos veganos nick cani") == "cani-nick-veganos-vikingos"
    assert query_key(" - ") == ""


def test_a_search_goes_for_a_song_where_a_sheet_can_be_made(able, conn, cfg, monkeypatch):
    said = gate(able, conn, QUERY, artist=False, now=NOW)
    assert (said.state, said.key) == ("auto", "cani-nick-veganos-vikingos")
    assert gate(able, conn, QUERY, artist=True, now=NOW) is None  # an artist's name: no song to find a video of
    assert gate(able, conn, "- -", artist=False, now=NOW) is None
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    assert gate(able, conn, QUERY, artist=False, now=NOW) is None  # no sheet from a video here
    assert gate(cfg, conn, QUERY, artist=False, now=NOW) is None  # nor without yt-dlp


def test_a_query_is_searched_once_in_30_days_its_answer_kept(able, conn):
    kv_set_json(conn, KV_PREFIX + query_key(QUERY), {"at": "2026-10-20T10:00:00Z", "videos": [
        {**VIDEO, "thumb": True}, {**OTHER, "thumb": False}]})
    said = gate(able, conn, "vikingos veganos - nick cani", artist=False, now=NOW)
    assert said.state == "found"
    assert suggestion(said, QUERY) == {"state": "found", "query": QUERY, "key": said.key, "videos": [
        {**VIDEO, "thumb": "/youtube/thumb/lzN7Thn3FV4.jpg"}, {**OTHER, "thumb": None}]}
    assert gate(able, conn, QUERY, artist=False, now=NOW + timedelta(days=31)).state == "auto"
    kv_set_json(conn, KV_PREFIX + query_key(QUERY), {"at": "2026-10-20T10:00:00Z", "videos": []})
    assert gate(able, conn, QUERY, artist=False, now=NOW).state == "none"


def test_a_record_of_one_video_as_caracole_once_kept_it_is_searched_again(able, conn):
    kv_set_json(conn, KV_PREFIX + query_key(QUERY), {"at": "2026-10-20T10:00:00Z", "video": VIDEO, "thumb": True})
    assert gate(able, conn, QUERY, artist=False, now=NOW).state == "auto"


def test_none_goes_while_youtube_cools_down_or_once_the_hours_searches_are_spent(able, conn):
    for n in range(SEARCHES_PER_HOUR):
        conn.execute("INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, 'youtube', ?, NULL, "
                     "'ok')", (f"youtube-search:2026-10-29T19:{n:02d}:00Z", f"2026-10-29T19:{n:02d}:00Z",
                               f"ytsearch1:song {n}"))
    said = gate(able, conn, QUERY, artist=False, now=NOW)
    assert (said.state, said.why) == ("spent", f"no more YouTube asks this hour ({SEARCHES_PER_HOUR} spent)")
    assert gate(able, conn, QUERY, artist=False, now=NOW + timedelta(hours=1)).state == "auto"
    record_block(conn, "youtube", NOW, "bot check")
    assert gate(able, conn, QUERY, artist=False, now=NOW + timedelta(hours=1)).why == (
        "YouTube turned us back")


def test_a_search_that_failed_isnt_sent_for_an_hour_nor_any_after_three_failed(able, conn):
    record_failure(conn, query_key(QUERY), NOW, "yt-dlp failed: HTTP Error 500")
    said = gate(able, conn, QUERY, artist=False, now=NOW + timedelta(minutes=10))
    assert said.state == "failed" and "HTTP Error 500" in said.why
    assert gate(able, conn, "Other - Song", artist=False, now=NOW).state == "auto"
    for n in range(FAILURES_PAUSE - 1):
        record_failure(conn, f"other-{n}", NOW, "timed out")
    assert gate(able, conn, "Other - Song", artist=False, now=NOW).state == "failed"
    assert gate(able, conn, QUERY, artist=False, now=NOW + timedelta(minutes=61)).state == "auto"


# --- a song's name, or an artist's ---------------------------------------------------------------------------


def test_a_search_for_an_artist_is_one_whose_answer_leads_with_them():
    none = IndexFound()
    assert not names_an_artist([], none, [], [])  # nothing matches: a song no site has
    ug_song = IndexHit("nick-cani", "vikingos-veganos", {"chords": 1}, STRONG, "https://tabs.ultimate-guitar.com/x")
    estopa = ArtistHit("estopa", "Estopa", STRONG, 60, 300)
    assert not names_an_artist([], IndexFound(songs=(ug_song,), lead="song"), [], [])  # a sheet is no reason not to
    assert names_an_artist([], IndexFound(artists=(estopa,), lead="artist"), [], [])
    assert not names_an_artist([], IndexFound(artists=(estopa,), songs=(ug_song,), lead="song"), [], [])
    # A song of yours by its title is the song meant, whoever leads on the sites; by its artist's name alone it isn't.
    leads = IndexFound(artists=(estopa,), lead="artist")
    assert not names_an_artist([LibraryHit(None, STRONG, "title")], leads, [], [])
    assert names_an_artist([LibraryHit(None, STRONG, "artist")], leads, [], [])


def test_an_artist_only_lacuerda_has_is_an_artist_but_not_beside_a_song_of_that_title():
    whole = SiteArtist("lacuerda", "Estopa", "estopa", "u", 100)
    song = SiteHit("lacuerda", "Estopa", "https://acordes.lacuerda.net/x", STRONG, via="title")
    assert names_an_artist([], IndexFound(), [whole], [])
    assert not names_an_artist([], IndexFound(), [whole], [song])
    assert names_an_artist([], IndexFound(), [whole], [replace(song, via="artist")])


# --- a pasted video ---------------------------------------------------------------------------------------------


def test_a_pasted_video_goes_by_the_same_gate_under_its_own_key(able, conn, cfg, monkeypatch):
    from caracole.youtube_search import video_gate

    said = video_gate(able, conn, VIDEO["id"], now=NOW)
    assert (said.state, said.key) == ("auto", f"video:{VIDEO['id']}")
    kv_set_json(conn, f"{KV_PREFIX}video:{VIDEO['id']}", {"at": "2026-10-20T10:00:00Z", "videos": [VIDEO]})
    assert video_gate(able, conn, VIDEO["id"], now=NOW).state == "found"
    kv_set_json(conn, f"{KV_PREFIX}video:{OTHER['id']}", {"at": "2026-10-20T10:00:00Z", "videos": [], "unavailable": "x"})
    assert video_gate(able, conn, OTHER["id"], now=NOW).state == "none"
    record_failure(conn, f"video:{'x' * 11}", NOW, "HTTP Error 500")
    assert video_gate(able, conn, "x" * 11, now=NOW).state == "failed"
    record_block(conn, "youtube", NOW, "bot check")
    assert video_gate(able, conn, "y" * 11, now=NOW).why == "YouTube turned us back"
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    off = video_gate(able, conn, "y" * 11, now=NOW)
    assert (off.state, off.why) == ("off", "auto-chords isn't installed")


def test_pasted_videos_and_searches_share_the_hours_cap(able, conn):
    from caracole.youtube_search import video_gate

    for n in range(SEARCHES_PER_HOUR):
        run = f"youtube-search:{'video:' if n % 2 else ''}2026-10-29T19:{n:02d}:00Z"
        conn.execute("INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, 'youtube', 'x', "
                     "NULL, 'ok')", (run, f"2026-10-29T19:{n:02d}:00Z"))
    assert video_gate(able, conn, VIDEO["id"], now=NOW).state == "spent"
    assert gate(able, conn, QUERY, artist=False, now=NOW).state == "spent"


def test_the_song_a_video_is_the_audio_or_the_paste_of(conn):
    from conftest import add_song

    from caracole.overrides import Overrides
    from caracole.youtube_search import song_of_video

    song = add_song(conn, "Nick Cani", "Vikingos veganos")
    assert song_of_video(conn, Overrides(), VIDEO["id"]) is None
    assert song_of_video(conn, Overrides(youtube={song.key: VIDEO["id"]}), VIDEO["id"]).id == song.id
    kv_set_json(conn, f"youtube:{song.id}", {"video": VIDEO, "source": "pasted", "audio": "/x.m4a"})
    assert song_of_video(conn, Overrides(), VIDEO["id"]).id == song.id
