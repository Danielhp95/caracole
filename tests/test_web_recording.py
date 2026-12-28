"""caracole serve sends a sheet's page with its song's recording in the page's empty place (web/recording.py): the
audio's address, which only a page sent by this server knows (``GET /audio/song?song=&key=``, web/audio_routes.py), and
what was heard in that very audio, for the page to follow (web/follow.py, tests/test_web_follow.py). Everything else of
the page is as caracole wrote it, and ``?as=written``, how the app's copy asks, gives it with its place empty."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from urllib.parse import parse_qs, quote, urlsplit

import pytest
from helpers.audio_files import audio, given
from helpers.rendered import FETCHED, fake_chordpro, rendered_song
from test_web_app import ALLOWED, META_POLICY, Recorder, get, header

from caracole.autochords.audio import sha16
from caracole.autochords.merge import ChordSegment
from caracole.autochords.sheet import Heard, heard_record, synced_key
from caracole.db import kv_set, kv_set_json
from caracole.library import song_dir
from caracole.lyrics import Lyrics
from caracole.overrides import Overrides
from caracole.render import render_all
from caracole.songs import get_song, update_song
from caracole.versions import upsert_version
from caracole.viewer import build_viewer
from caracole.viewer.page import RECORDING_PLACE
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue

CONTENT = ("[Verse]\r\n[tab][ch]G[/ch]           [ch]D[/ch]\r\nPaper boats are drifting[/tab]\r\n"
           "[tab][ch]Em[/ch]          [ch]C[/ch]\r\nNobody counts the hours[/tab]\r\n"
           "[tab][ch]G[/ch]           [ch]D[/ch]\r\nLanterns sway in the harbour[/tab]\r\n"
           "[tab][ch]Em[/ch]          [ch]C[/ch]\r\nMorning comes too early[/tab]\r\n")
WORDS = ["Paper boats are drifting", "Nobody counts the hours", "Lanterns sway in the harbour",
         "Morning comes too early"]
SHEET = "/Soda Stereo/De Música Ligera/sheet.html"
# Beats a loose player's: 0.5 s and a bit more or less; a line of two bars' four beats each
BEATS = [0.0, 0.52, 0.98, 1.51, 2.0, 2.47, 3.02, 3.5, 4.0, 4.55, 5.0, 5.48, 6.0, 6.51, 7.03, 7.5, 8.0]
HEARD = Heard([ChordSegment(0.0, 1.0, "G"), ChordSegment(1.0, 2.0, "D"), ChordSegment(2.0, 3.0, "Em"),
               ChordSegment(3.0, 4.0, "C"), ChordSegment(4.0, 5.0, "G"), ChordSegment(5.0, 6.0, "D"),
               ChordSegment(6.0, 7.0, "Em"), ChordSegment(7.0, 8.0, "C")], BEATS, BEATS[::4], 8.0)


@pytest.fixture
def app(cfg):
    return WebApp(cfg, JobQueue(Recorder(), limit=3), allowed=ALLOWED, csrf="tok")


def timed(conn, song, *, duration: float | None = 8.0, words=WORDS) -> None:
    """The song's timed lyrics, a line each two seconds, for a record ``duration`` long."""
    lrc = "\n".join(f"[00:{2 * k:02}.00]{text}" for k, text in enumerate(words))
    update_song(conn, song.id, lyrics_status="found", lyrics_json=Lyrics(
        plain="\n".join(words), synced=lrc, instrumental=False, duration=duration, lrclib_id=1).to_json())


@pytest.fixture
def song(conn, cfg):
    """De Música Ligera, its human sheet's page rendered with its timed lyrics; no recording yet."""
    made = rendered_song(conn, cfg, content=CONTENT)
    timed(conn, made)
    assert render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    return get_song(conn, made.id)


def hears(conn, song, path, heard=HEARD, **raw):
    """What was heard in the file ``path``, kept as this caracole keeps it with the song's auto version, whose sheet its
    human one has retired."""
    record = {"heard": heard_record(heard), "audio_sha16": sha16(path), "lyrics": "synced",
              "synced_lyrics": synced_key(get_song(conn, song.id))} | raw
    upsert_version(conn, provider="auto", tab_id=f"auto-{song.id}", song_id=song.id, slot="sheet", kind="auto",
                   rating=0, votes=0, version=1, label=None, url="", now=FETCHED,
                   raw={k: v for k, v in record.items() if v is not None})
    update_song(conn, song.id, autochords_mtime=get_song(conn, song.id).audio_mtime)


BLOCK = re.compile(rb'<script type="application/json" id="recording">(.*?)</script>\n', re.S)


def sent(app, address: str = SHEET, **headers):
    """The page at ``address`` as sent, and what its place holds."""
    response = get(app, quote(address), **headers)
    assert response.status == 200, address
    [block] = BLOCK.findall(response.body)
    return response, json.loads(block)


# --- what the page gets ----------------------------------------------------------------------------------------------


def test_a_sheet_is_sent_with_its_songs_recording_and_what_was_heard_in_it(app, conn, cfg, song):
    path = given(conn, cfg.state_dir, song, "FLAC", 8.0)
    kv_set(conn, f"audio:name:{song.id}", "Ligera, live.flac")
    hears(conn, song, path)
    _, block = sent(app)
    assert (block["type"], block["name"], block["seconds"]) == ("audio/flac", "Ligera, live.flac", 8.0)
    assert block["beats"] == [round(t * 1000) for t in BEATS] and block["bars"] == [0, 4, 8, 12, 16]
    assert [beat for beat, _ in block["chords"]] == [0, 2, 4, 6, 8, 10, 12, 14, 16]
    assert block["lines"] == [[0, 0], [2000, 1], [4000, 2], [6000, 3]]
    assert block["marks"][:4] == [[0, 0, [0]], [2, 0, [1]], [4, 1, [0]], [6, 1, [1]]]
    assert "makes" not in block
    played = get(app, block["src"], range="bytes=0-")
    assert played.status == 206 and played.body == path.read_bytes()


def test_the_rest_of_the_page_is_as_written_under_its_own_policy(app, conn, cfg, song):
    hears(conn, song, given(conn, cfg.state_dir, song))
    response, _ = sent(app)
    written = (cfg.library_dir / SHEET[1:]).read_bytes()
    assert BLOCK.sub(RECORDING_PLACE.encode(), response.body) == written != response.body
    own = META_POLICY.search(written.decode("utf-8")).group(1)
    assert header(response, "Content-Security-Policy") == (
        f"sandbox allow-scripts allow-downloads; {own}; frame-ancestors 'none'")


def test_nothing_a_song_says_ends_the_place_early(app, conn, cfg, song):
    given(conn, cfg.state_dir, song)
    name = "</script><script>alert(1)</script>.mp3"
    kv_set(conn, f"audio:name:{song.id}", name)
    response, block = sent(app)
    assert block["name"] == name and b"<script>alert" not in response.body


def test_a_page_changed_on_a_synced_device_is_refused_as_ever(app, conn, cfg, song):
    given(conn, cfg.state_dir, song)
    page = cfg.library_dir / SHEET[1:]
    page.write_bytes(page.read_bytes() + b"<!-- -->")
    assert get(app, quote(SHEET)).status == 404


def test_a_page_an_older_caracole_wrote_has_no_place_and_is_sent_as_it_is(app, conn, cfg, song):
    given(conn, cfg.state_dir, song)
    page = cfg.library_dir / SHEET[1:]
    old = page.read_bytes().replace(RECORDING_PLACE.encode(), b"")
    page.write_bytes(old)
    kv_set_json(conn, f"render:files:{song.id}",
                {"sheet.html": {"sha256": hashlib.sha256(old).hexdigest(), "size": len(old)}})
    assert get(app, quote(SHEET)).body == old


def test_the_page_is_sent_even_where_its_recording_cant_be_followed(app, conn, cfg, song, monkeypatch, caplog):
    hears(conn, song, given(conn, cfg.state_dir, song))
    monkeypatch.setattr("caracole.web.follow.following", lambda *a, **k: 1 / 0)
    response, block = sent(app)
    assert block is None and response.body == (cfg.library_dir / SHEET[1:]).read_bytes()
    assert "ZeroDivisionError" in caplog.text


# --- the recording ---------------------------------------------------------------------------------------------------


def test_a_song_with_no_recording_has_an_empty_place(app, conn, cfg, song):
    assert sent(app)[1] is None


def test_a_recording_gone_or_of_a_kind_no_browser_plays_is_none(app, conn, cfg, song, tmp_path):
    path = given(conn, cfg.state_dir, song)
    path.unlink()
    assert sent(app)[1] is None
    for name in ("folder.mp3", "song.aiff"):
        path = tmp_path / name
        path.mkdir() if name.startswith("folder") else path.write_bytes(audio("AIFF"))
        update_song(conn, song.id, audio_path=str(path), audio_mtime=path.stat().st_mtime)
        assert sent(app)[1] is None, name


def test_a_purchase_is_played_too_by_its_files_name(app, conn, cfg, song, tmp_path):
    bought = tmp_path / "Music" / "01 De Musica Ligera.flac"
    bought.parent.mkdir()
    bought.write_bytes(audio("FLAC", 3.0))
    update_song(conn, song.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
    _, block = sent(app)
    assert (block["type"], block["name"], block["seconds"]) == ("audio/flac", bought.name, 3.0)
    assert "beats" not in block and str(tmp_path) not in json.dumps(block)  # no path of this machine


def a_video(conn, cfg, song) -> object:
    path = cfg.cache_dir / "youtube" / f"{song.id}-dQw4w9WgXcQ.m4a"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio("M4A", 8.0))
    update_song(conn, song.id, audio_path=str(path), audio_mtime=path.stat().st_mtime)
    kv_set_json(conn, f"youtube:{song.id}", {"audio": str(path), "video": {
        "id": "dQw4w9WgXcQ", "title": "Ligera (en vivo)", "channel": "c", "duration": 8.0}})
    return path


def test_a_videos_sound_is_played_by_the_videos_name(app, conn, cfg, song):
    path = a_video(conn, cfg, song)
    hears(conn, song, path)
    _, block = sent(app)
    assert (block["type"], block["name"]) == ("audio/mp4", "Ligera (en vivo)") and block["beats"]
    assert get(app, block["src"], range="bytes=0-9").body == path.read_bytes()[:10]


# --- which hearing is followed ---------------------------------------------------------------------------------------


def test_only_what_was_heard_in_this_very_audio_is_followed(app, conn, cfg, song):
    first = given(conn, cfg.state_dir, song, "MP3", 8.0)
    hears(conn, song, first, lyrics_shift=0.75)
    assert sent(app)[1]["beats"] and lines(app)[0] == [750, 0]
    given(conn, cfg.state_dir, song, "MP3", 5.0)  # another file given since, not heard yet
    block = sent(app)[1]
    assert "beats" not in block and "marks" not in block and block["lines"] is None


def test_a_file_moved_or_touched_is_still_the_one_heard(app, conn, cfg, song, tmp_path):
    first = given(conn, cfg.state_dir, song, "MP3", 8.0)
    hears(conn, song, first)
    moved = tmp_path / "Music" / "ligera.mp3"
    moved.parent.mkdir()
    shutil.copyfile(first, moved)
    update_song(conn, song.id, audio_path=str(moved), audio_mtime=moved.stat().st_mtime)
    assert sent(app)[1]["beats"]


def test_a_hearing_that_names_no_file_is_this_sides_own_while_the_audio_is_the_same(app, conn, cfg, song):
    path = given(conn, cfg.state_dir, song, "MP3", 8.0)
    hears(conn, song, path, audio_sha16=None)
    assert sent(app)[1]["beats"]
    update_song(conn, song.id, audio_mtime=path.stat().st_mtime + 9)  # other audio, by its record
    assert "beats" not in sent(app)[1]


def test_what_another_caracole_heard_is_followed_only_in_the_same_file(app, conn, cfg, song):
    path = given(conn, cfg.state_dir, song, "MP3", 8.0)
    hears(conn, song, path, made_by="0123456789abcdef")
    assert sent(app)[1]["beats"]
    hears(conn, song, path, made_by="0123456789abcdef", audio_sha16=None)
    assert "beats" not in sent(app)[1]
    hears(conn, song, path, made_by="0123456789abcdef", audio_sha16="0" * 16)
    assert "beats" not in sent(app)[1]


def test_without_beats_the_page_is_told_where_auto_chords_are_made_or_that_they_arent(app, conn, cfg, song, monkeypatch):
    given(conn, cfg.state_dir, song)
    monkeypatch.setattr("caracole.youtube_fetch.autochords_problem", lambda cfg: None)
    assert sent(app)[1]["makes"] == f"/#song={song.id}&open=1"
    monkeypatch.setattr("caracole.youtube_fetch.autochords_problem", lambda cfg: "no torch here")
    assert sent(app)[1]["makes"] is None


# --- the lines' times ------------------------------------------------------------------------------------------------


def lines(app) -> list | None:
    return sent(app)[1]["lines"]


def test_the_lines_move_by_the_shift_the_hearing_found(app, conn, cfg, song):
    hears(conn, song, given(conn, cfg.state_dir, song, "MP3", 9.0), lyrics_shift=0.75)
    assert lines(app) == [[750, 0], [2750, 1], [4750, 2], [6750, 3]]


def test_lyrics_that_never_fit_the_hearing_light_no_line(app, conn, cfg, song):
    timed(conn, song, duration=30.0)
    hears(conn, song, given(conn, cfg.state_dir, song, "MP3", 8.0), lyrics="plain")
    assert lines(app) is None


def test_other_lyrics_than_the_hearing_was_laid_over_are_timed_by_their_length(app, conn, cfg, song):
    hears(conn, song, given(conn, cfg.state_dir, song, "MP3", 8.0), lyrics_shift=0.75, synced_lyrics="0" * 16)
    assert lines(app) == [[0, 0], [2000, 1], [4000, 2], [6000, 3]]  # as long as the recording: as timed
    timed(conn, song, duration=11.0)
    assert lines(app) is None


def test_with_nothing_heard_the_lines_light_where_lyrics_and_recording_are_as_long(app, conn, cfg, song):
    given(conn, cfg.state_dir, song, "MP3", 9.0)
    assert lines(app) == [[0, 0], [2000, 1], [4000, 2], [6000, 3]]
    given(conn, cfg.state_dir, song, "MP3", 14.0)
    assert lines(app) is None
    given(conn, cfg.state_dir, song, "MP3", 9.0)
    timed(conn, song, duration=None)
    assert lines(app) is None


def test_a_sheet_over_words_heard_in_the_audio_is_no_word_on_the_songs_lyrics(app, conn, cfg, song):
    timed(conn, song, duration=30.0)
    hears(conn, song, given(conn, cfg.state_dir, song, "MP3", 8.0), lyrics_source="transcript",
          transcript="[00:01.00]something else")
    assert lines(app) is None


# --- the other pages -------------------------------------------------------------------------------------------------


def test_an_auto_sheet_follows_what_it_was_made_of_and_nothing_else(app, conn, cfg):
    song = rendered_song(conn, cfg, "Placeholder Band", "Synthetic Song", auto=True)
    timed(conn, song, duration=6.0)
    first = given(conn, cfg.state_dir, song, "MP3", 8.0)
    synced = [(2.0 * k, text) for k, text in enumerate(WORDS)]
    page = build_viewer("{title: Synthetic Song}\n{comment: auto-generated, unverified}\n" + "\n".join(
        ("[G]" if k % 2 == 0 else "[Em]") + text for k, text in enumerate(WORDS)), timed=synced, heard=HEARD,
        shift=0.5).encode("utf-8")
    name = "sheet (auto).html"
    (song_dir(cfg.library_dir, song) / name).write_bytes(page)
    kv_set_json(conn, f"render:files:{song.id}", {name: {"sha256": hashlib.sha256(page).hexdigest(), "size": len(page)}})
    raw = {"heard": heard_record(HEARD), "audio_sha16": sha16(first), "lyrics": "synced", "lyrics_shift": 0.5}
    conn.execute("UPDATE versions SET raw = ? WHERE song_id = ?", (json.dumps(raw), song.id))
    block = sent(app, f"/Placeholder Band/Synthetic Song/{name}")[1]
    assert block["chords"][:3] == [[0, 0], [2, [2, ""]], [4, 1]]  # what was heard, at the recording's own pitch
    assert block["lines"] == [[500, 0], [2500, 1], [4500, 2], [6500, 3]]
    given(conn, cfg.state_dir, song, "MP3", 6.0)  # as long as the lyrics' own record: not this sheet's audio
    block = sent(app, f"/Placeholder Band/Synthetic Song/{name}")[1]
    assert block["src"] and "beats" not in block and block["lines"] is None


def test_a_sheets_mp3_names_every_frames_place_and_the_cards_is_the_file(app, conn, cfg, song):
    # A browser that jumps in an MP3 guesses where it landed, and the light is wrong from there on (web/mp3.py).
    from caracole.web.mp3 import head_of

    path = given(conn, cfg.state_dir, song, "MP3", 2.0)
    head, first = head_of(path)
    want = head + path.read_bytes()[first:]
    src = sent(app)[1]["src"]
    whole = get(app, src)
    assert (whole.status, whole.body, header(whole, "Content-Type")) == (200, want, "audio/mp4")
    parts = [get(app, src, range=f"bytes={at}-{at + 999}") for at in range(0, len(want), 1000)]
    assert b"".join(part.body for part in parts) == want
    assert header(parts[1], "Content-Range") == f"bytes 1000-1999/{len(want)}"
    assert get(app, src, range=f"bytes={len(want)}-").status == 416
    card = get(app, f"/audio/song?song={song.id}", range="bytes=0-")
    assert (card.body, header(card, "Content-Type")) == (path.read_bytes(), "audio/mpeg")


def test_an_mp3_whose_frames_cant_be_told_is_sent_as_it_is(app, conn, cfg, song):
    path = given(conn, cfg.state_dir, song, "MP3", 2.0)
    path.write_bytes(b"\xff\xfb\x00\x40" + bytes(4000))
    answer = get(app, sent(app)[1]["src"], range="bytes=0-")
    assert (answer.status, answer.body, header(answer, "Content-Type")) == (206, path.read_bytes(), "audio/mpeg")


def test_a_kept_versions_page_plays_the_songs_recording_too(app, conn, cfg):
    from test_web_versions import KEPT, versioned_song

    song = versioned_song(conn, cfg)
    hears(conn, song, given(conn, cfg.state_dir, song, "MP3", 8.0))
    assert sent(app, f"/Soda Stereo/De Música Ligera/version-{KEPT}.html")[1]["beats"]


def test_as_written_the_page_is_the_librarys_own_and_so_are_the_apps_copies(app, conn, cfg, song):
    from caracole import todo
    from datetime import UTC, datetime

    hears(conn, song, given(conn, cfg.state_dir, song))
    todo.write_pages(conn, cfg, Overrides(), datetime(2026, 12, 27, tzinfo=UTC))
    on_disk = (song_dir(cfg.library_dir, song) / "sheet.html").read_bytes()
    assert get(app, quote(SHEET) + "?as=written").body == on_disk
    listed = json.loads(get(app, "/api/offline").body)["files"]
    [entry] = [e for e in listed if e["path"] == SHEET[1:]]
    assert entry["sha256"] == hashlib.sha256(on_disk).hexdigest() and entry["size"] == len(on_disk)
    assert get(app, entry["url"]).body == on_disk


# --- the address -----------------------------------------------------------------------------------------------------

SANDBOXED = {"sec-fetch-site": "cross-site", "sec-fetch-mode": "no-cors", "sec-fetch-dest": "audio"}


def test_the_key_lets_a_sandboxed_page_play_it(app, conn, cfg, song):
    path = given(conn, cfg.state_dir, song, "M4A")
    src = sent(app)[1]["src"]
    answer = get(app, src, range="bytes=0-", **SANDBOXED)
    assert answer.status == 206 and answer.body == path.read_bytes()
    assert header(answer, "Cross-Origin-Resource-Policy") == "cross-origin"
    own = get(app, f"/audio/song?song={song.id}", range="bytes=0-", **{"sec-fetch-site": "same-origin"})
    assert own.status == 206 and header(own, "Cross-Origin-Resource-Policy") != "cross-origin"


def test_no_other_key_does(app, conn, cfg, song):
    given(conn, cfg.state_dir, song)
    src = sent(app)[1]["src"]
    asked = parse_qs(urlsplit(src).query)
    assert asked["song"] == [str(song.id)] and len(asked["key"][0]) >= 32
    for key in ("", "0" * len(asked["key"][0]), asked["key"][0][:-1], "é"):
        refused = get(app, f"/audio/song?song={song.id}&key={quote(key)}", **SANDBOXED)
        assert refused.status in (403, 404), key
        assert header(refused, "Cross-Origin-Resource-Policy") != "cross-origin"
    another = WebApp(cfg, JobQueue(Recorder(), limit=3), allowed=ALLOWED, csrf="tok")  # the server started again
    assert get(another, src, **SANDBOXED).status == 404


def test_the_key_is_for_the_recording_the_page_was_sent_with(app, conn, cfg, song):
    given(conn, cfg.state_dir, song, "MP3", 8.0)
    before = sent(app)[1]["src"]
    given(conn, cfg.state_dir, song, "MP3", 5.0)  # another recording since: its beats aren't that page's
    assert get(app, before, **SANDBOXED).status == 404
    assert get(app, sent(app)[1]["src"], range="bytes=0-", **SANDBOXED).status == 206


def test_the_key_goes_with_the_file_replaced_where_it_was(app, conn, cfg, song, tmp_path):
    bought = tmp_path / "ligera.mp3"
    for first, second in ((audio("MP3", 2.0), audio("MP3", 3.0)), (audio("MP3", 2.0), audio("MP3", 2.0))):
        bought.write_bytes(first)
        os.utime(bought, ns=(1, 1))
        update_song(conn, song.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
        before = sent(app)[1]["src"]
        bought.write_bytes(second)  # another size at the same time, then the same size at another time
        os.utime(bought, ns=(1, 1) if len(first) != len(second) else (2, 2))
        assert get(app, before, **SANDBOXED).status == 404


def test_the_key_of_one_song_is_no_others(app, conn, cfg, song):
    other = rendered_song(conn, cfg, "Placeholder Band", "Other Song")
    for one in (song, other):
        os.utime(given(conn, cfg.state_dir, one), ns=(1, 1))
    key = parse_qs(urlsplit(sent(app)[1]["src"]).query)["key"][0]
    assert get(app, f"/audio/song?song={other.id}&key={key}", **SANDBOXED).status == 404
