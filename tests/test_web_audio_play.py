"""An auto sheet's own audio, played from its drawer (the owner's card pass of 2026-12-01): the card's ``autoAudio``
member (library_page.py ``_auto_audio``, the phone's Cards.kt in step) and caracole serve's read-only
``GET /audio/song?song=ID`` (web/audio_routes.py ``song_audio``), which serves that song's audio file alone, found by
its record, never a path from the request; Range requests for seeking; nothing written."""

from __future__ import annotations

from datetime import UTC, datetime

from conftest import add_song
from helpers.browser import in_chromium
from helpers.audio_files import audio, given
from test_library_page import attribute_of, page, put  # noqa: F401
from test_web_audio import ALLOWED, HOST, Recorder

from caracole import audio_store
from caracole.db import kv_set, kv_set_json
from caracole.library_page import WebControls, build_library_page, song_cards
from caracole.overrides import Overrides
from caracole.songs import update_song
from caracole.web.app import Request, WebApp
from caracole.web.jobs import JobQueue

NOW = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)


def app_for(cfg):
    return WebApp(cfg, JobQueue(Recorder(), limit=3), allowed=ALLOWED, csrf="tok")


def get(app, target, **headers):
    return app.handle(Request("GET", target, {"host": HOST} | headers))


def header(response, name):
    return next((v for k, v in response.headers if k.lower() == name.lower()), None)


def auto_song(conn, cfg, title="Greensleeves", human=False):
    song = add_song(conn, "Traditional", title)
    put(cfg, song, "sheet (auto).html", "sheet (auto).pdf", "sheet (auto).txt", *(["sheet.html", "sheet.pdf"] if human else []))
    update_song(conn, song.id, status="found", duration_ms=221_400)
    return song


def card_of(conn, cfg, song):
    [card] = [c for c in song_cards(conn, cfg, Overrides(), NOW) if c["id"] == song.id]
    return card


# --- the card's member ------------------------------------------------------------------------------------------


def test_an_auto_sheets_own_audio_on_this_device_is_named_timed_and_here(conn, cfg):
    song = auto_song(conn, cfg)
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    kv_set(conn, f"{audio_store.NAME_KEY}{song.id}", "Greensleeves.mp3")
    assert card_of(conn, cfg, song)["autoAudio"] == {"kind": "own", "name": "Greensleeves.mp3", "seconds": 221,
                                                     "href": None, "here": True}


def test_an_auto_sheets_own_audio_elsewhere_is_not_here(conn, cfg):
    song = auto_song(conn, cfg, human=True)
    update_song(conn, song.id, audio_path="/nowhere/Music/Greensleeves.flac")
    assert card_of(conn, cfg, song)["autoAudio"] == {"kind": "own", "name": "Greensleeves.flac", "seconds": 221,
                                                     "href": None, "here": False}


def test_an_auto_sheet_from_youtube_names_its_video(conn, cfg):
    song = auto_song(conn, cfg)
    update_song(conn, song.id, audio_path="/cache/youtube/x.m4a")
    kv_set_json(conn, f"youtube:{song.id}", {"audio": "/cache/youtube/x.m4a", "video": {
        "id": "dQw4w9WgXcQ", "title": "Greensleeves (fingerstyle)", "channel": "c", "duration": 192.4}})
    assert card_of(conn, cfg, song)["autoAudio"] == {
        "kind": "youtube", "name": "Greensleeves (fingerstyle)", "seconds": 192,
        "href": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "here": False}


def test_no_auto_sheet_or_no_audio_no_member(conn, cfg):
    plain = add_song(conn, "Traditional", "Scarborough Fair")
    put(cfg, plain, "sheet.html")
    given(conn, cfg.state_dir, plain)
    bare = auto_song(conn, cfg, title="Shenandoah")
    assert card_of(conn, cfg, plain)["autoAudio"] is None and card_of(conn, cfg, bare)["autoAudio"] is None


# --- the route ----------------------------------------------------------------------------------------------


def test_the_songs_audio_is_served_whole_with_its_type_and_ranges(conn, cfg):
    song = auto_song(conn, cfg)
    path = given(conn, cfg.state_dir, song, "MP3", 2.0)
    data = path.read_bytes()
    app = app_for(cfg)
    whole = get(app, f"/audio/song?song={song.id}")
    body = whole.body or whole.stream.read()
    if whole.stream:
        whole.stream.close()
    assert whole.status == 200 and body == data
    assert header(whole, "Content-Type") == "audio/mpeg" and header(whole, "Accept-Ranges") == "bytes"
    assert header(whole, "Cache-Control") == "no-store"
    part = get(app, f"/audio/song?song={song.id}", range="bytes=2-9")
    assert part.status == 206 and part.body == data[2:10]
    assert header(part, "Content-Range") == f"bytes 2-9/{len(data)}"
    tail = get(app, f"/audio/song?song={song.id}", range="bytes=10-")
    assert tail.status == 206 and data[10:].startswith(tail.body) and len(tail.body) > 0
    assert header(tail, "Content-Range") == f"bytes 10-{10 + len(tail.body) - 1}/{len(data)}"
    past = get(app, f"/audio/song?song={song.id}", range=f"bytes={len(data)}-")
    assert past.status == 416 and header(past, "Content-Range") == f"bytes */{len(data)}"


def test_no_song_no_audio_or_its_file_gone_is_not_found_and_no_path_is_read(conn, cfg, tmp_path):
    song = auto_song(conn, cfg)
    app = app_for(cfg)
    assert get(app, "/audio/song?song=9999").status == 404
    assert get(app, f"/audio/song?song={song.id}").status == 404  # no audio
    path = given(conn, cfg.state_dir, song)
    path.unlink()
    assert get(app, f"/audio/song?song={song.id}").status == 404  # gone
    secret = tmp_path / "secret.mp3"
    secret.write_bytes(audio("MP3"))
    for target in (f"/audio/song?song={secret}", "/audio/song?song=../../secret.mp3", "/audio/song",
                   f"/audio/song?song={song.id}&path={secret}"):
        response = get(app, target)
        assert response.status in (400, 404), target
        assert (response.body or b"") != secret.read_bytes()


def test_the_served_library_page_may_play_its_own_audio(conn, cfg):
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    assert "media-src 'self'" in html
    assert "media-src 'self'" not in build_library_page(conn, cfg, Overrides(), NOW).split("<style>")[0]  # the file's
    # policy: it plays nothing


# --- the drawer's row -------------------------------------------------------------------------------------------

ROW = """
const card = cardOf(openCard("Greensleeves"));
card.querySelector(".tile-sheet > button.tile-more").click();
const row = card.querySelector(".drawer .vrow.auto-row");
const go = row.querySelector("button.play-audio");
note("row", { mark: row.querySelector("[data-source]").dataset.source, ver: text(row.querySelector(".ver")),
  note: text(row.querySelector(".note")), absent: row.classList.contains("absent"),
  play: go && [go.getAttribute("aria-label"), go.title] });
if (go) { go.click(); note("src", (document.querySelector("audio") || {}).getAttribute("src")); }
"""


@in_chromium
def test_the_drawers_row_plays_the_songs_own_audio_where_it_is_here(conn, cfg, tmp_path):
    from test_library_card import run

    song = auto_song(conn, cfg)
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    kv_set(conn, f"{audio_store.NAME_KEY}{song.id}", "Greensleeves.mp3")
    dom = run(conn, cfg, tmp_path, ROW, controls=WebControls(csrf="tok"))
    assert attribute_of(dom, "data-row") == {"mark": "auto", "ver": "Greensleeves.mp3", "note": "3:41",
                                             "absent": False, "play": ["Play Greensleeves.mp3"] * 2}
    assert attribute_of(dom, "data-src") == f"audio/song?song={song.id}"


@in_chromium
def test_the_drawers_row_says_not_on_this_device_and_plays_nothing(conn, cfg, tmp_path):
    from test_library_card import run

    song = auto_song(conn, cfg)
    update_song(conn, song.id, audio_path="/elsewhere/Greensleeves.flac")
    dom = run(conn, cfg, tmp_path, ROW, controls=WebControls(csrf="tok"))
    assert attribute_of(dom, "data-row") == {"mark": "auto", "ver": "Greensleeves.flac",
                                             "note": "3:41 · not on this device", "absent": True, "play": None}


@in_chromium
def test_a_youtube_rows_video_opens_on_youtube(conn, cfg, tmp_path):
    from test_library_card import run

    song = auto_song(conn, cfg)
    update_song(conn, song.id, audio_path="/cache/youtube/x.m4a")
    kv_set_json(conn, f"youtube:{song.id}", {"audio": "/cache/youtube/x.m4a", "video": {
        "id": "dQw4w9WgXcQ", "title": "Greensleeves (fingerstyle)", "channel": "c", "duration": 192.4}})
    dom = run(conn, cfg, tmp_path, ROW, controls=WebControls(csrf="tok"))
    assert attribute_of(dom, "data-row") == {"mark": "youtube", "ver": "Greensleeves (fingerstyle)",
                                             "note": "3:12 · video ↗", "absent": False, "play": None}
