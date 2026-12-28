"""A song's recording on its card, and played from there: the card's ``recording`` member (library_page.py
``_recording``, the phone's Cards.kt in step), its tile (card.js), and caracole serve's read-only
``GET /audio/song?song=ID`` (web/audio_routes.py ``song_audio``), which serves that song's audio file alone, found by
its record, never a path from the request; Range requests for seeking; nothing written."""

from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from conftest import add_song
from helpers import cards
from helpers.audio_files import audio, given
from helpers.browser import Browser, in_chromium
from helpers.demo_library import serve
from test_library_page import attribute_of, put
from test_web_audio import ALLOWED, HOST, Recorder

from caracole import audio_store, library_page
from caracole.db import kv_set, kv_set_json
from caracole.library_page import WebControls, build_library_page, song_cards
from caracole.overrides import Overrides
from caracole.songs import get_song, update_song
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


def recording(conn, cfg, song):
    """The card's ``recording``, its address's mark taken out (``mark``, on its own)."""
    said = card_of(conn, cfg, song)["recording"]
    if said is not None and said["src"] is not None:
        address, _, mark = said["src"].partition("&v=")
        assert len(mark) == 16
        said = said | {"src": address}
    return said


def test_every_song_with_a_recording_names_it_with_a_sheet_or_without(conn, cfg):
    song = add_song(conn, "Traditional", "Greensleeves")
    update_song(conn, song.id, duration_ms=221_400)
    assert card_of(conn, cfg, song)["recording"] is None
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    kv_set(conn, f"{audio_store.NAME_KEY}{song.id}", "Greensleeves.mp3")
    said = {"kind": "given", "name": "Greensleeves.mp3", "seconds": 2, "video": None, "here": True,
            "type": "audio/mpeg", "src": f"audio/song?song={song.id}", "heard": None}
    assert recording(conn, cfg, song) == said
    put(cfg, song, "sheet.html", "sheet (auto).html")
    assert recording(conn, cfg, song) == said


def test_a_given_ones_length_is_its_own_whatever_the_songs(conn, cfg):
    song = auto_song(conn, cfg)  # 3:41, as its line in wanted.txt says
    live = given(conn, cfg.state_dir, song, "FLAC", 302.0)
    assert recording(conn, cfg, song)["seconds"] == 302
    live.unlink()  # gone: the song's is the best there is
    assert recording(conn, cfg, song)["seconds"] == 221


def test_a_bought_one_is_named_by_its_file_and_said_to_be_elsewhere_where_it_is(conn, cfg):
    song = auto_song(conn, cfg, human=True)
    update_song(conn, song.id, audio_path="/nowhere/Music/Greensleeves.flac")
    assert recording(conn, cfg, song) == {
        "kind": "bought", "name": "Greensleeves.flac", "seconds": 221, "video": None, "here": False,
        "type": "audio/flac", "src": f"audio/song?song={song.id}", "heard": None}


def test_one_no_browser_plays_has_no_address(conn, cfg):
    song = auto_song(conn, cfg)
    given(conn, cfg.state_dir, song, "AIFF", 2.0)
    said = recording(conn, cfg, song)
    assert (said["here"], said["type"], said["src"]) == (True, None, None)


def test_a_videos_sound_names_its_video(conn, cfg):
    song = auto_song(conn, cfg)
    update_song(conn, song.id, audio_path="/cache/youtube/x.m4a")
    kv_set_json(conn, f"youtube:{song.id}", {"audio": "/cache/youtube/x.m4a", "video": {
        "id": "dQw4w9WgXcQ", "title": "Greensleeves (fingerstyle)", "channel": "c", "duration": 192.4}})
    assert recording(conn, cfg, song) == {
        "kind": "youtube", "name": "Greensleeves (fingerstyle)", "seconds": 192,
        "video": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "here": False, "type": "audio/mp4",
        "src": f"audio/song?song={song.id}", "heard": None}


def test_a_recording_says_whether_the_songs_auto_chords_were_heard_in_it(conn, cfg):
    from caracole.versions import auto_version_of
    from helpers.recording import give, played

    song = auto_song(conn, cfg)
    path = give(conn, cfg, song, played([("G", 4), ("D", 4)]))
    heard = path.name.split("-")[1].removesuffix(".wav")
    assert recording(conn, cfg, song)["heard"] == heard
    # A purchase's file isn't read for its digest: heard where the song's record says it was.
    bought = cfg.state_dir / "Greensleeves.wav"
    path.rename(bought)
    update_song(conn, song.id, audio_path=str(bought))
    assert recording(conn, cfg, song)["heard"] == heard
    raw = auto_version_of(conn, song.id).raw

    def kept(**changes):
        conn.execute("UPDATE versions SET raw = ? WHERE song_id = ?", (json.dumps(raw | changes), song.id))
        return recording(conn, cfg, song)["heard"]

    assert kept(audio_sha16=None) == ""  # heard before records named their audio
    assert kept(made_by="0123456789abcdef") is None  # another caracole's, of audio of its own
    assert kept(heard=None) is None
    kept()
    update_song(conn, song.id, audio_mtime=1.0)  # other audio since
    assert recording(conn, cfg, song)["heard"] is None
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    assert recording(conn, cfg, song)["heard"] is None


def test_a_card_reads_what_was_heard_of_its_song_alone(conn, cfg):
    # 0.3 s of every card and page, of 2,000 songs with a thousand hearings, while each read the whole table of files.
    from helpers.reads import Reads
    from helpers.recording import give, played

    songs = [auto_song(conn, cfg, title) for title in ("Greensleeves", "Scarborough Fair", "Shenandoah")]
    for song in songs:
        give(conn, cfg, song, played([("G", 4), ("D", 4)]))
    with Reads(conn) as read:
        assert set(library_page._heard_in(conn)) == {song.id for song in songs}
        assert read.scans("f", "files") == []
    with Reads(conn) as read:
        [card] = song_cards(conn, cfg, Overrides(), NOW, [get_song(conn, songs[1].id)])
    [asked] = [s for s in read.statements if "'$.heard'" in s]
    assert card["recording"]["heard"] and f"'[{songs[1].id}]'" in asked
    assert set(library_page._heard_in(conn, {songs[1].id})) == {songs[1].id}


def test_the_cards_address_is_another_once_the_recording_is(conn, cfg):
    song = auto_song(conn, cfg)
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    first = "/" + card_of(conn, cfg, song)["recording"]["src"]
    app = app_for(cfg)
    assert get(app, first, range="bytes=0-9").status == 206
    given(conn, cfg.state_dir, song, "MP3", 3.0)
    second = "/" + card_of(conn, cfg, song)["recording"]["src"]
    assert get(app, second, range="bytes=0-9").status == 206
    assert get(app, first, range="bytes=0-9").status == 404 and first != second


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


def test_a_videos_sound_is_played_back_too(conn, cfg):
    # The owner, 2026-12-27: "press play and have the audio of the video [...] to be played" (until then never served:
    # the review of 2026-12-01, M1). It stays in the cache folder.
    song = auto_song(conn, cfg)
    video = cfg.cache_dir / "youtube" / "x.m4a"
    video.parent.mkdir(parents=True, exist_ok=True)
    video.write_bytes(b"\0" * 64)
    update_song(conn, song.id, audio_path=str(video))
    kv_set_json(conn, f"youtube:{song.id}", {"audio": str(video), "video": {
        "id": "dQw4w9WgXcQ", "title": "Greensleeves", "channel": "c", "duration": 192.4}})
    answer = get(app_for(cfg), f"/audio/song?song={song.id}", range="bytes=0-")
    assert (answer.status, answer.body, header(answer, "Content-Type")) == (206, b"\0" * 64, "audio/mp4")
    assert get(app_for(cfg), f"/audio/song?song={song.id}", range="bytes=0-",
               **{"sec-fetch-site": "cross-site"}).status == 403


def test_another_sites_audio_element_gets_nothing(conn, cfg):
    song = auto_song(conn, cfg)
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    app = app_for(cfg)
    refused = get(app, f"/audio/song?song={song.id}", **{"sec-fetch-site": "cross-site"})
    assert refused.status == 403 and header(refused, "Content-Range") is None
    for site in ("same-origin", "none"):
        answer = get(app, f"/audio/song?song={song.id}", **{"sec-fetch-site": site})
        assert answer.status == 200, site
        if answer.stream:
            answer.stream.close()


def test_edges_a_long_file_a_multi_range_and_a_416_with_no_audio_type(conn, cfg):
    from caracole.web.audio_routes import RANGE_MOST

    song = auto_song(conn, cfg)
    path = given(conn, cfg.state_dir, song, "MP3", 2.0)
    data = bytes(range(256)) * (RANGE_MOST // 256 + 40)  # past one Range's most
    path.write_bytes(data)
    app = app_for(cfg)
    capped = get(app, f"/audio/song?song={song.id}", range="bytes=0-")
    assert capped.status == 206 and capped.body == data[:RANGE_MOST]
    assert header(capped, "Content-Range") == f"bytes 0-{RANGE_MOST - 1}/{len(data)}"
    several = get(app, f"/audio/song?song={song.id}", range="bytes=0-1,4-5")  # one range served, or the whole
    body = several.body or several.stream.read()
    if several.stream:
        several.stream.close()
    assert several.status == 200 and body == data
    past = get(app, f"/audio/song?song={song.id}", range=f"bytes={len(data) + 5}-")
    assert past.status == 416 and header(past, "Content-Type") in (None, "text/plain; charset=utf-8")
    assert not (header(past, "Content-Type") or "").startswith("audio/")
    huge = get(app, f"/audio/song?song={song.id}", range="bytes=" + "9" * 25 + "-")
    assert huge.status == 416


def test_a_file_shrunk_after_it_was_found_is_read_as_it_is_now(conn, cfg, monkeypatch):
    import os

    song = auto_song(conn, cfg)
    path = given(conn, cfg.state_dir, song, "MP3", 2.0)
    path.write_bytes(b"x" * 100)
    real = os.fstat
    monkeypatch.setattr(os, "fstat", lambda fd: os.stat_result((*real(fd)[:6], 1000, *real(fd)[7:])))  # it was longer
    part = get(app_for(cfg), f"/audio/song?song={song.id}", range="bytes=90-")
    assert part.status == 206 and part.body == b"x" * 10
    assert header(part, "Content-Range") == "bytes 90-99/1000"
    gone = get(app_for(cfg), f"/audio/song?song={song.id}", range="bytes=200-")
    assert gone.status == 416


def test_a_file_gone_after_it_was_found_is_not_found(conn, cfg, monkeypatch):
    song = auto_song(conn, cfg)
    path = given(conn, cfg.state_dir, song, "MP3", 2.0)
    path.unlink()
    monkeypatch.setattr(Path, "is_file", lambda self: True)  # found, then gone before it was opened
    assert get(app_for(cfg), f"/audio/song?song={song.id}", range="bytes=0-").status == 404


def test_the_served_library_page_may_play_its_own_audio(conn, cfg):
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    assert "media-src 'self'" in html
    assert "media-src 'self'" not in build_library_page(conn, cfg, Overrides(), NOW).split("<style>")[0]  # the file's
    # policy: it plays nothing


# --- the tile ---------------------------------------------------------------------------------------------------

TILE = """
const card = cardOf(openCard("Greensleeves"));
const tile = card.querySelector(".tile-recording");
const go = tile && tile.querySelector("button.tile-open");
const more = tile && tile.querySelector("button.tile-more");
note("tile", tile && { says: text(tile.querySelector(".tile-from")), mark: tile.querySelector("[data-source]").dataset.source,
  plays: Boolean(go), drawer: Boolean(more) });
if (go) go.click();
note("src", go && document.querySelector("audio").getAttribute("src"));
if (more) more.click();
const row = card.querySelector(".drawer .vrow");
note("drawer", row && { video: (row.querySelector("a") || { href: null }).href, remove: Boolean(row.querySelector("form")) });
"""


def tile_of(conn, cfg, tmp_path, **how):
    from test_library_card import run

    dom = run(conn, cfg, tmp_path, TILE, **({"controls": WebControls(csrf="tok")} | how))
    return tuple(attribute_of(dom, f"data-{name}") for name in ("tile", "src", "drawer"))


@in_chromium
def test_a_file_you_gave_plays_from_its_tile_and_can_be_removed(conn, cfg, tmp_path):
    song = auto_song(conn, cfg)
    given(conn, cfg.state_dir, song, "MP3", 2.0)
    kv_set(conn, f"{audio_store.NAME_KEY}{song.id}", "Greensleeves.mp3")
    tile, src, drawer = tile_of(conn, cfg, tmp_path)
    assert tile["mark"] == "auto" and tile["plays"] and "Greensleeves.mp3" in tile["says"] and "0:02" in tile["says"]
    assert src == card_of(conn, cfg, song)["recording"]["src"]
    assert drawer == {"video": None, "remove": True}
    assert tile_of(conn, cfg, tmp_path, controls=None) == (None, None, None)  # the file on disk plays nothing


@in_chromium
def test_a_videos_tile_leads_to_the_video_and_one_not_here_plays_nothing(conn, cfg, tmp_path):
    song = auto_song(conn, cfg)
    update_song(conn, song.id, audio_path="/cache/youtube/x.m4a")
    kv_set_json(conn, f"youtube:{song.id}", {"audio": "/cache/youtube/x.m4a", "video": {
        "id": "dQw4w9WgXcQ", "title": "Greensleeves (fingerstyle)", "channel": "c", "duration": 192.4}})
    tile, src, drawer = tile_of(conn, cfg, tmp_path)
    assert (tile["mark"], tile["plays"], src) == ("youtube", False, None)
    assert drawer == {"video": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "remove": False}


@in_chromium
def test_a_track_you_bought_has_no_remove(conn, cfg, tmp_path):
    song = auto_song(conn, cfg)
    bought = cfg.state_dir / "Greensleeves.mp3"
    bought.write_bytes(audio("MP3", 2.0))
    update_song(conn, song.id, audio_path=str(bought), audio_mtime=1.0)
    tile, src, drawer = tile_of(conn, cfg, tmp_path)
    assert tile["plays"] and src and not tile["drawer"] and drawer is None


@in_chromium
def test_the_computers_recording_in_the_app_is_said_to_be_there_until_its_first_play(conn, cfg, tmp_path, monkeypatch):
    # As the app's server says a recording only the computer has ("on", its name: Cards.kt), and gets it at the first
    # Play; what the phone then keeps is a copy, which Remove lets go of, of a track you bought too.
    from caracole import library_page

    song, told = auto_song(conn, cfg), library_page._recording
    bought = cfg.state_dir / "Greensleeves.mp3"
    update_song(conn, song.id, audio_path=str(bought), audio_mtime=1.0)

    def on_the_phone(here):
        monkeypatch.setattr(library_page, "_recording", lambda *asked: told(*asked) | {"here": here, "on": "Desk"})

    on_the_phone(False)
    server, url = serve(cfg)
    try:
        with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)), width=390, height=844, mobile=True) as b:
            b.open(url)
            tile = f"{cards.open_card(b, '#list article.line')} .tile-recording"
            says = f"document.querySelector('{tile} .tile-from').textContent"
            assert "Desk" in b.js(says) and b.js(f"document.querySelector('{tile} .tile-more')") is None
            b.js(f"window.first = {says}")
            b.click(f"{tile} .tile-open")  # Desk doesn't answer
            assert b.wait(f"{says}.includes('Desk') && {says} !== first && document.querySelector('audio').error !== null")
            bought.write_bytes(audio("MP3", 2.0))
            b.click(f"{tile} .tile-open")
            assert b.wait("document.querySelector('audio').currentTime > 0.05") and "Desk" not in b.js(says)
    finally:
        server.shutdown()
        server.server_close()
    on_the_phone(True)
    tile, src, drawer = tile_of(conn, cfg, tmp_path)
    assert tile["plays"] and src and "Desk" not in tile["says"] and drawer["remove"]
