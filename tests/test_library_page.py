import base64
import hashlib
import json
import re
from collections.abc import Collection
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, unquote

import pytest
from helpers import browser, cards
from helpers.browser import in_chromium
from typer.testing import CliRunner

from caracole import db
from caracole.cli import build_app
from caracole.library import keep_file, song_dir
from caracole.library_page import build_library_page, linked_files, write_library_page
from caracole.normalize import fold
from caracole.overrides import Overrides
from caracole.songs import update_song
from caracole.todo import search_links
from caracole.versions import upsert_version

from conftest import add_song

NOW = datetime(2026, 10, 18, 3, 41, tzinfo=UTC)
JSON_BLOCK = re.compile(r'<script type="application/json" id="songs">(.*?)</script>', re.S)


def page(conn, cfg, overrides=None):
    return build_library_page(conn, cfg, overrides or Overrides(), NOW)


def data_of(html):
    blocks = JSON_BLOCK.findall(html)
    assert len(blocks) == 1
    return json.loads(blocks[0])


def songs_of(html):
    return {s["display"]: s for s in data_of(html)["songs"]}


def csp_of(html):
    return re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)


def sha(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


def put(cfg, song, *names, data=b"x"):
    folder = song_dir(cfg.library_dir, song)
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(data)
    return folder


def version(conn, song, tab_id, *, slot="sheet", kind="chords", raw=None, ver=1, rating=4.5, votes=12):
    return upsert_version(conn, provider="ug", tab_id=str(tab_id), song_id=song.id, slot=slot, kind=kind,
                          rating=rating, votes=votes, version=ver, label=None,
                          url=f"https://tabs.ultimate-guitar.com/tab/{tab_id}", raw=raw or {}, now="x")


# --- the data ------------------------------------------------------------------------


def test_lyrics_from_megalobiz_link_back_to_its_page(conn, cfg):
    # Megalobiz's fair use: a link to the record's page wherever its lyrics are shown. The card's Lyrics tile has it.
    from caracole.lyrics import Lyrics

    theirs, lrclibs = add_song(conn, "Eagles", "Hotel California"), add_song(conn, "Eagles", "Desperado")
    lyrics = Lyrics(plain="Una línea", synced="[00:01.00]Una línea", instrumental=False, duration=391.0,
                    lrclib_id=None, raw={}, provider="megalobiz", url="https://megalobiz.com/lrc/24519/hotel-california")
    update_song(conn, theirs.id, lyrics_status="found", lyrics_json=lyrics.to_json())
    update_song(conn, lrclibs.id, lyrics_status="found",
                lyrics_json=Lyrics(plain="x", synced=None, instrumental=False, duration=None, lrclib_id=1).to_json())
    put(cfg, theirs, "lyrics.txt", "lyrics.lrc")
    put(cfg, lrclibs, "lyrics.txt")
    songs = songs_of(page(conn, cfg))
    card = songs[theirs.display]
    assert card["lyricsFrom"] == {"source": "megalobiz", "href": "https://megalobiz.com/lrc/24519/hotel-california"}
    assert {f["name"]: f["source"] for f in card["files"]} == {"lyrics.txt": "megalobiz", "lyrics.lrc": "megalobiz"}
    assert songs[lrclibs.display]["lyricsFrom"] is None


def test_a_lyrics_page_off_megalobizs_site_is_no_link(conn, cfg):
    from caracole.lyrics import Lyrics

    song = add_song(conn, "Eagles", "Hotel California")
    lyrics = Lyrics(plain="x", synced="[00:01.00]x", instrumental=False, duration=None, lrclib_id=None,
                    provider="megalobiz", url="http://elsewhere.example/lrc/1")
    update_song(conn, song.id, lyrics_status="found", lyrics_json=lyrics.to_json())
    assert songs_of(page(conn, cfg))[song.display]["lyricsFrom"] is None


def test_every_song_is_in_the_json_with_its_status_and_facts(conn, cfg):
    s1 = add_song(conn, "Soda Stereo", "De Música Ligera", added_at="2026-10-01T00:00:00Z")
    s2 = add_song(conn, "Radiohead", "Creep - Remastered 2009", added_at="2026-10-05T00:00:00Z")
    s3 = add_song(conn, "Some Artist", "Some Interlude")
    update_song(conn, s1.id, status="found", lyrics_status="found")
    update_song(conn, s2.id, review=True, lyrics_status="missing")
    update_song(conn, s3.id, status="ignored")
    data = data_of(page(conn, cfg))
    assert data["generated"] == "2026-10-18T03:41:00Z"
    songs = {s["display"]: s for s in data["songs"]}
    assert set(songs) == {"Soda Stereo - De Música Ligera", "Radiohead - Creep", "Some Artist - Some Interlude"}
    soda = songs["Soda Stereo - De Música Ligera"]
    assert (soda["artist"], soda["title"], soda["status"], soda["lyrics"]) == (
        "Soda Stereo", "De Música Ligera", "found", "found")
    assert soda["added"] == "2026-10-01T00:00:00Z" and soda["review"] is False
    creep = songs["Radiohead - Creep"]
    assert (creep["title"], creep["status"], creep["review"], creep["lyrics"]) == (
        "Creep", "wanted", True, "missing")
    assert songs["Some Artist - Some Interlude"]["status"] == "ignored"


def test_the_data_names_the_caracole_that_wrote_it_offline_and_served(conn, cfg):
    from caracole import __version__
    from caracole.library_page import WebControls

    offline = data_of(page(conn, cfg))
    served = data_of(build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok")))
    assert offline["caracole"] == served["caracole"] == __version__
    assert list(offline)[:2] == ["generated", "caracole"]  # beside the time it was written, which the foot says


def test_key_comes_from_the_kept_sheets_version_and_transpose_from_overrides(conn, cfg):
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    v = version(conn, s, 85053, raw={"tonality_name": "Bm"})
    keep_file(conn, cfg.library_dir, song=s, version_id=v, name="sheet.txt", data=b"sheet", rank=1)
    plain = add_song(conn, "Radiohead", "Creep")
    o = Overrides(transpose={s.key: -2})
    songs = songs_of(page(conn, cfg, o))
    soda, creep = songs["Soda Stereo - De Música Ligera"], songs["Radiohead - Creep"]
    assert (soda["key"], soda["key_source"]) == ("B minor", "tab")
    assert soda["transpose"] == -2
    assert (creep["key"], creep["key_source"]) == (None, None) and creep["transpose"] == 0
    assert plain.key not in o.transpose


def test_a_songs_own_version_is_the_transposition_its_line_shows(conn, cfg):
    # [version] wins over [transpose]: its PDF is moved by the version's t
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    o = Overrides(transpose={s.key: -2}, version={s.key: "t=3&mode=dorian"})
    assert songs_of(page(conn, cfg, o))["Soda Stereo - De Música Ligera"]["transpose"] == 3


def test_a_version_kept_by_its_key_shows_what_its_pdf_is_moved_by(conn, cfg):
    # Its key moves each sheet by its own: the line says what the PDF was made in, once it was
    from helpers.rendered import fake_chordpro

    from caracole.render import render_all

    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet_json(conn, cfg, s, AM_F_C_G)  # A minor
    o = Overrides(transpose={s.key: 3}, version={s.key: "key=Gm&mode=dorian&capo=0"})
    assert songs_of(page(conn, cfg, o))[s.display]["transpose"] == 0  # no PDF yet
    assert render_all(conn, cfg, o, runner=fake_chordpro).rendered == 1
    assert songs_of(page(conn, cfg, o))[s.display]["transpose"] == -2  # down to G, its [transpose] left out


def keep_sheet_json(conn, cfg, song, content, *, raw=None, tab_id=1):
    v = version(conn, song, tab_id, raw=raw)
    doc = json.dumps({"content": content}).encode()
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet.json", data=doc, rank=1)
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet.txt", data=content.encode(), rank=1)


AM_F_C_G = "[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch]\nWords\n" * 3


def test_the_page_says_where_a_key_came_from_as_keys_py_does():
    from caracole.keys import SOURCES
    from caracole.library_page import _SCRIPT

    for source, text in SOURCES.items():
        assert f'{source}: "{text}"' in _SCRIPT


def test_without_ugs_key_the_page_has_the_key_estimated_from_the_chords(conn, cfg):
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet_json(conn, cfg, s, AM_F_C_G)
    soda = songs_of(page(conn, cfg))[s.display]
    assert (soda["key"], soda["key_source"]) == ("A minor", "chords")
    # The page's script finds a typed key by its pitch class; the search text keeps only the mode,
    # so "a minor" can't match any minor song with an "a" in its name.
    words = soda["search"].split(" | ")
    assert "minor" in words and not any(w in words for w in ("a minor", "aminor"))


def test_a_song_in_the_ignore_override_shows_as_ignored(conn, cfg):
    s = add_song(conn, "Some Artist", "Some Interlude")
    assert songs_of(page(conn, cfg, Overrides(ignore=frozenset({s.key}))))[s.display]["status"] == "ignored"


def test_an_empty_library_still_makes_a_page(conn, cfg):
    html = page(conn, cfg)
    assert data_of(html)["songs"] == []
    assert html.lstrip().lower().startswith("<!doctype html>")


def test_each_song_has_its_jump_letters_by_artist_and_by_title(conn, cfg):
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    han = add_song(conn, "宋冬野", "斑马，斑马")
    beatles = add_song(conn, "The Beatles", "Yesterday")
    pac = add_song(conn, "2Pac", "Changes")
    songs = songs_of(page(conn, cfg))
    # The A-Z strip's letters come from the sort keys: "The Beatles" is under B, 宋冬野 under S.
    assert [songs[s.display]["artistLetter"] for s in (soda, han, beatles, pac)] == ["S", "S", "B", "#"]
    assert [songs[s.display]["titleLetter"] for s in (soda, han, beatles, pac)] == ["D", "B", "Y", "C"]
    assert not {"monogram", "hue"} & set(songs[soda.display])  # the cards' badges went with them


def test_each_song_carries_its_progressions_and_the_page_the_catalogues_names(conn, cfg):
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    pop = add_song(conn, "Placeholder Band", "Synthetic Song")
    kv_set_json(conn, f"{KV}{pop.id}", sheet_progressions(PROGRESSIONS["pop"], None))
    plain = add_song(conn, "Radiohead", "Creep")
    data = data_of(page(conn, cfg))
    songs = {s["display"]: s for s in data["songs"]}
    # Each once, as its first section plays it, with the parts that play it and their colours; a section held on one
    # chord is none.
    assert songs[pop.display]["progressions"] == [{"key": "I V vi IV", "plays": "vi–IV–I–V", "steps": "2m 8M 7M 7M",
                                                   "parts": [[0, "Verse"]], "colours": ["axis"]},
                                                  {"key": "I IV V", "plays": "IV–V–I", "steps": "2M 5M 5M",
                                                   "parts": [[1, "Bridge"]]}]
    assert songs[plain.display]["progressions"] == []
    assert data["catalogue"]["I V vi IV"] == data["catalogue"]["i ♭VI ♭III ♭VII"] == "the pop progression"


def test_each_song_carries_its_colours_that_are_chips_and_the_page_names_them(conn, cfg):
    from caracole.db import kv_set_json
    from caracole.progressions import KV, colours_table, sheet_progressions
    from caracole.viewer.colours import CHIPS

    pop = add_song(conn, "Placeholder Band", "Synthetic Song")
    kv_set_json(conn, f"{KV}{pop.id}", sheet_progressions(PROGRESSIONS["pop"], None))
    struck = add_song(conn, "Another Band", "Struck Alone")
    kv_set_json(conn, f"{KV}{struck.id}", {"key": "D major", "sections": [
        {"key": "I ♭VII", "numerals": ["I", "♭VII"], "colours": ["flat-seven/mixolydian"]}]})
    plain = add_song(conn, "Radiohead", "Creep")
    data = data_of(page(conn, cfg))
    songs = {s["display"]: s for s in data["songs"]}
    assert songs[pop.display]["colours"] == ["axis"] and "axis" in CHIPS
    # the pop sheet's steps go with its progressions, for similar songs
    assert [p["steps"] for p in songs[pop.display]["progressions"]] == ["2m 8M 7M 7M", "2M 5M 5M"]
    assert songs[struck.display]["colours"] == songs[plain.display]["colours"] == []  # a struck colour is no chip
    assert data["colours"] == colours_table() and list(data["colours"]) == list(CHIPS)


def test_each_song_says_the_parts_of_its_colours_and_how_many_parts_it_has(conn, cfg):
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    axis = ("{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
            "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n")
    pop = add_song(conn, "Placeholder Band", "Synthetic Song")
    kv_set_json(conn, f"{KV}{pop.id}", sheet_progressions(axis, "C major", "chords"))
    old = add_song(conn, "Another Band", "Older Record")  # a record an older caracole wrote: no part in it
    kv_set_json(conn, f"{KV}{old.id}", {"key": "C major", "sections": [
        {"section": "Verse", "key": "I V vi IV", "numerals": ["I", "V", "vi", "IV"], "colours": ["axis"]}]})
    plain = add_song(conn, "Radiohead", "Creep")  # no record at all
    songs = {s["display"]: s for s in data_of(page(conn, cfg))["songs"]}
    card = songs[pop.display]
    assert card["colourParts"] == {"axis": [[0, "Verse", "I V vi IV"], [1, "Chorus 1", "I V vi IV"]]}
    assert card["partCount"] == 3
    assert list(card)[list(card).index("colours"):][:3] == ["colours", "colourParts", "partCount"]
    assert [p["parts"] for p in card["progressions"]] == [[[0, "Verse"], [1, "Chorus 1"]], [[2, "Chorus 2"]]]
    for song in (old, plain):  # absent, not empty: the page reads it as none
        assert "colourParts" not in songs[song.display] and "partCount" not in songs[song.display]
    assert songs[old.display]["progressions"][0]["parts"] == []


def test_the_page_says_why_a_colour_is_no_chip():
    # Every colour that is no chip, by its id: its name, and why (the dry run's reason it was struck, or that it was
    # never checked on your songs), so that #colour=<it> typed by hand says why it shows nothing.
    from caracole.progressions import colours_not_chips
    from caracole.viewer.colours import CHIPS, COLOURS, SHARES

    left = colours_not_chips()
    assert list(left) == [r.id for r in COLOURS if r.id not in CHIPS]
    assert left["flat-seven"] == {"name": "Mixolydian ♭VII", "why": SHARES["struck"]["flat-seven"]}
    assert left["lament"]["why"] == "not checked on your songs"


def test_a_colour_the_dry_run_counted_outside_the_chips_says_it_is_too_rare_or_too_common_with_its_count():
    # Neither struck nor a chip, a colour the dry run counted says why it is none: too rare (or too common) on your
    # songs, with its count; one it never counted was never checked.
    from caracole.progressions import colours_not_chips

    shares = {"songs": 130, "counts": {"aeolian-cadence": 1, "doo-wop": 0, "minor-iv": 40, "axis": 7},
              "struck": {"flat-seven": "a reason"}}
    left = colours_not_chips(shares)
    assert left["aeolian-cadence"]["why"] == "too rare on your songs (found in 1 of 130)"
    assert left["doo-wop"]["why"] == "too rare on your songs (found in 0 of 130)"
    assert left["minor-iv"]["why"] == "too common on your songs (found in 40 of 130)"
    assert left["flat-seven"]["why"] == "a reason"
    assert left["lament"]["why"] == "not checked on your songs"
    assert "axis" not in left  # a chip of these shares
    assert colours_not_chips()["aeolian-cadence"]["why"] == "too rare on your songs (found in 1 of 130)"


def test_the_page_carries_the_colours_that_are_no_chips(conn, cfg):
    from caracole.progressions import colours_not_chips

    assert data_of(page(conn, cfg))["noChip"] == colours_not_chips()


def test_each_song_names_its_identity_which_the_served_search_groups_and_merges_by(conn, cfg):
    # Typed into the served page's bar, a song of yours and the sites' rows of its artist share a header: the
    # artist part of its identity key is their rows' artist key (/api/search).
    from caracole.normalize import identity_key

    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    han = add_song(conn, "宋冬野", "斑马，斑马")
    songs = songs_of(page(conn, cfg))
    assert songs[soda.display]["identity"] == soda.key == identity_key("Soda Stereo", "De Música Ligera")
    assert songs[han.display]["identity"] == han.key


def test_the_page_on_disk_has_no_forms_and_lets_none_be_sent(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    html = page(conn, cfg)
    assert "form-action 'none'" in csp_of(html)
    assert "connect-src" not in csp_of(html)  # default-src 'none': the file asks nothing of anyone
    assert "<form" not in JSON_BLOCK.sub("", html)
    assert "server" not in data_of(html)
    assert 'id="requested"' not in html and 'id="tray"' not in html


def test_the_served_page_has_the_request_form_and_its_token(conn, cfg):
    from caracole.library_page import WebControls

    wanted = add_song(conn, "Radiohead", "Creep")
    found = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, found.id, status="found")
    job = {"id": 4, "display": "Radiohead - Creep", "songId": wanted.id, "state": "running", "fetching": True,
           "line": {"tone": "running", "text": "Fetching from UG…", "link": None},
           "details": "jobs?job=4#job-4"}
    controls = WebControls(csrf='t0k"<en', busy=frozenset({wanted.id}), active=2, removing=frozenset({found.id}),
                           jobs=(job,))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    shell = JSON_BLOCK.sub("", html)
    form = re.search(r'<form[^>]*action="/request"[^>]*>(.*?)</form>', shell, re.S)
    assert form and 'method="post"' in form.group(0)
    for name in ("artist", "title", "album", "duration", "fetch"):
        assert f'name="{name}"' in form.group(1), name
    assert '<input type="hidden" name="csrf" value="t0k&quot;&lt;en">' in form.group(1)
    # A phone's digits-only keypad has no ":", so the length field gets the full keyboard.
    duration = re.search(r'<input name="duration"[^>]*>', form.group(1), re.S).group(0)
    assert "inputmode" not in duration and "m:ss or seconds" in form.group(1)
    assert 'id="tab-requests"' in shell and 'id="requests"' in shell  # the Requests tab, and its panel
    assert "form-action 'self'" in csp_of(html) and "form-action 'none'" not in csp_of(html)
    # Its script may ask the server how the requests go, and nothing else.
    assert "connect-src 'self'" in csp_of(html) and "default-src 'none'" in csp_of(html)
    served = data_of(html)["server"]
    youtube = served.pop("youtube")  # whether a sheet can be made from a YouTube video here: test_web_youtube.py
    transcribe = served.pop("transcribe")  # whether lyrics are transcribed here, and for which songs (below)
    audio = served.pop("audio")  # whether a sheet can be made from an audio file here (below)
    assert served.pop("lyricsSearch") is False  # a song's lyrics looked up under another name: serve's alone (below)
    assert served == {"csrf": 't0k"<en', "busy": [wanted.id], "active": 2, "removing": [found.id], "jobs": [job],
                      "guitar": False}
    assert set(youtube) == {"ok", "why", "off"}
    assert set(transcribe) == {"ok", "why", "songs", "nothing", "unsung", "transcribed", "time", "hears"}
    assert set(audio) == {"ok", "why", "limit", "too_big"}
    # Where the songs just requested go, and the list of requests.
    assert re.search(r'<section class="requested" id="requested"[^>]*hidden>', shell)
    assert re.search(r'<aside class="tray" id="tray"[^>]*hidden>', shell)
    # Still one script and one style, each allowed by its hash.
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    styles = re.findall(r"<style>(.*?)</style>", html, re.S)
    assert len(scripts) == 1 and len(styles) == 1
    assert sha(scripts[0]) in csp_of(html) and sha(styles[0]) in csp_of(html)


def test_the_served_page_lists_the_songs_offered_a_transcription(conn, cfg, tmp_path, monkeypatch):
    # Served alone, beside the cards (whose data is the phone's too, and stays as it is): whether this caracole
    # transcribes, why not, the songs offered one (transcript.offered_song_ids), and how long one takes here.
    import caracole.youtube_fetch as yf
    from caracole.library_page import WebControls
    from test_autochords_transcript import youtube_song

    offered = youtube_song(conn, tmp_path, "Nick Cani", "Vikingos veganos")
    later = youtube_song(conn, tmp_path, "Estopa", "Como Camarón")
    found = youtube_song(conn, tmp_path, "Radiohead", "Creep", lyrics_status="found")
    add_song(conn, "Soda Stereo", "De Música Ligera")  # no audio from YouTube
    monkeypatch.delenv("CARACOLE_TORCH_CUDA", raising=False)
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    assert data_of(html)["server"]["transcribe"] == {"ok": True, "why": None, "songs": [offered.id, later.id],
                                                     "nothing": [], "unsung": [], "transcribed": [],
                                                     "time": "up to half an hour", "hears": True}
    cards_now = {s["id"]: s for s in data_of(html)["songs"]}
    assert "transcribe" not in cards_now[offered.id] and found.id in cards_now
    # Where it can't run, it says why, and no song is offered one.
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: "built without Whisper")
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    assert data_of(html)["server"]["transcribe"] == {"ok": False, "why": "Whisper isn't installed", "songs": [],
                                                     "nothing": [], "unsung": [], "transcribed": [], "time": "", "hears": False}
    assert "server" not in data_of(page(conn, cfg))  # the file on disk offers none of it


def test_the_served_page_says_lyrics_search(conn, cfg):
    # A song's lyrics looked up under another name, listed and one taken (web/lyrics_routes.py): caracole serve's
    # alone (WebControls.lyrics_search, which its library route sets), last in the member; the phone's page, built
    # with the controls' default, says false; the cards' own data is the same either way, and the file has none.
    from caracole.library_page import WebControls

    add_song(conn, "孟维来", "野人『动态歌词MV』")
    served = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", lyrics_search=True))
    phone = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    assert data_of(served)["server"]["lyricsSearch"] is True and list(data_of(served)["server"])[-1] == "lyricsSearch"
    assert data_of(phone)["server"]["lyricsSearch"] is False
    assert data_of(served)["songs"] == data_of(phone)["songs"]
    assert "server" not in data_of(page(conn, cfg))


def test_caracole_serves_library_page_offers_the_lyrics_search(cfg, conn):
    from caracole.web.app import Request, WebApp
    from caracole.web.jobs import JobQueue

    add_song(conn, "孟维来", "野人『动态歌词MV』")
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=frozenset({"localhost"}), csrf="tok")
    html = app.handle(Request("GET", "/", {"host": "localhost:8737"})).body.decode()
    assert data_of(html)["server"]["lyricsSearch"] is True


def test_the_served_page_says_whether_a_sheet_can_be_made_from_an_audio_file(conn, cfg, tmp_path, monkeypatch):
    # Served alone, after the transcriptions: whether this caracole makes chords of a file (auto-chords and its model
    # files: no YouTube, no yt-dlp), why not, and the most an upload takes; the "+" and the cards read it.
    from dataclasses import replace

    import caracole.youtube_fetch as yf
    from caracole.audio_store import AUDIO_MAX, TOO_BIG
    from caracole.config import AutochordsConfig
    from caracole.library_page import WebControls

    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    served = data_of(html)["server"]
    assert served["audio"] == {"ok": False, "why": "auto-chords isn't installed", "limit": 0, "too_big": ""}
    assert list(served)[-2:] == ["audio", "lyricsSearch"]
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    able = replace(cfg, ytdlp_bin=str(tmp_path / "no-yt-dlp"), autochords=AutochordsConfig(**files))
    html = build_library_page(conn, able, Overrides(), NOW, controls=WebControls(csrf="tok"))
    # Its refusal of a file past the limit in audio_store's words, which the page says before sending one.
    assert data_of(html)["server"]["audio"] == {"ok": True, "why": None, "limit": AUDIO_MAX, "too_big": TOO_BIG}
    assert data_of(html)["server"]["youtube"]["ok"] is False  # no yt-dlp: no sheet from a video, one from a file


PAGE_BUILD = r"""
import sys
from datetime import UTC, datetime
from pathlib import Path

import caracole.youtube_fetch as yf
from caracole import db
from caracole.config import load_config
from caracole.library_page import WebControls, build_library_page
from caracole.overrides import Overrides

cfg = load_config(Path(sys.argv[1]))
conn = db.connect(cfg.db_path)
print("problem:", yf.transcribe_problem(cfg))  # the real check: nothing imported to find out
yf.transcribe_problem = lambda cfg: None  # as where it can run: every song asked whether it is offered one
html = build_library_page(conn, cfg, Overrides(), datetime(2026, 11, 21, tzinfo=UTC), controls=WebControls(csrf="t"))
assert '"transcribe":{"ok":true' in html.replace(" ", ""), html[:500]
heavy = ("torch", "torchaudio", "torchcodec", "numpy", "librosa", "soundfile", "whisper", "triton", "numba")
print("loaded:", sorted({m.split(".")[0] for m in sys.modules} & set(heavy)))
"""


@pytest.mark.slow
def test_building_the_served_page_loads_no_model_library(conn, cfg, tmp_path):
    # Every page build asks which songs are offered a transcription and how long one takes (transcript.py,
    # youtube_fetch.py): it reads the database and the files' names, and never imports a model's library, which
    # would cost every build seconds and a gigabyte in the auto-chords packages.
    import os
    import subprocess
    import sys

    from conftest import subprocess_pythonpath
    from test_autochords_transcript import youtube_song

    youtube_song(conn, tmp_path, "Nick Cani", "Vikingos veganos")
    conn.commit()
    config = tmp_path / "caracole.toml"
    config.write_text(f'state_dir = "{cfg.state_dir}"\ncache_dir = "{cfg.cache_dir}"\n'
                      f'library_dir = "{cfg.library_dir}"\nmusic_dir = "{cfg.music_dir}"\n', encoding="utf-8")
    src = Path(__file__).resolve().parents[1] / "src"
    env = {"HOME": str(tmp_path), "PATH": os.environ.get("PATH", ""), "PYTHONPATH": subprocess_pythonpath(src)}
    out = subprocess.run([sys.executable, "-c", PAGE_BUILD, str(config)], capture_output=True, text=True,
                         env=env, check=False)
    assert out.returncode == 0, out.stderr[-3000:]
    assert out.stdout.splitlines()[-1] == "loaded: []", out.stdout


def bar_of(html):
    found = re.search(r'<div class="searchbar"[^>]*>.*?<p class="bar-status"[^>]*></p>\s*</div>\s*'
                      r'(?:<dialog class="filter-panel".*?</dialog>\s*)?(?:<section class="recent".*?</section>\s*)?'
                      r'</div>', html, re.S)
    assert found, html[:3000]
    return found.group(0)


def test_the_bar_has_a_status_line_and_no_search_all_button_in_both_pages(conn, cfg):
    # Served, typing searches the sites too; on the file, Enter shows the line that does: no button for either.
    from caracole.library_page import WebControls

    add_song(conn, "Radiohead", "Creep")
    for html in (page(conn, cfg), build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))):
        bar = bar_of(JSON_BLOCK.sub("", html))
        assert 'id="all"' not in bar and "Search all" not in html
        status = re.search(r'<p class="bar-status" id="bar-status"[^>]*>', bar)
        assert status and 'aria-live="polite"' in status.group(0)
        # Before the words, the marks of what each site found, hidden until an answer comes; no live region of their
        # own: the words say them.
        marks = re.search(r'<ul class="counts" id="bar-counts"([^>]*)></ul>\s*<p class="bar-status"', bar)
        assert marks and " hidden" in marks.group(1) and "aria-live" not in marks.group(1)
        assert re.search(r'<input id="q"[^>]*aria-describedby="bar-status"', bar, re.S)
        assert re.search(r'<section class="results" id="results" aria-label="Results">', html)


def test_the_request_form_is_under_the_results_not_above_the_bar(conn, cfg):
    from caracole.library_page import WebControls

    html = JSON_BLOCK.sub("", build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok")))
    bar, results, form = html.index('id="q"'), html.index('id="results"'), html.index('action="/request"')
    assert bar < results < form < html.index('class="toolbar"')
    box = re.search(r'<details class="request" id="request-box">\s*<summary>(.*?)</summary>', html, re.S)
    assert box and "Not here? Request it by name" in box.group(1)
    # The songs just requested show under the bar in both modes, above the results and the grid.
    assert html.index('id="q"') < html.index('id="requested"') < html.index('id="results"')
    assert 'href="/lookup"' not in html  # the bar is the way in: no Look up link in the masthead


def masthead(html: str) -> str:
    return re.search(r'<header class="masthead lib">(.*?)</header>', html, re.S).group(1)


TAB = re.compile(r'<button type="button" class="tab" role="tab" id="tab-(\w+)" aria-controls="([\w-]+)"[^>]*>'
                 r'([^<]*)(?:<span class="n">([^<]*)</span>)?</button>')


def test_the_masthead_links_no_page_and_requests_are_its_last_tab_served(conn, cfg):
    from caracole.library_page import WebControls

    # The file links no page at all: no To-do link, no landmark of links, and no Requests tab, as nothing can be asked.
    whole = JSON_BLOCK.sub("", build_library_page(conn, cfg, Overrides(), NOW))
    written = masthead(whole)
    assert "_todo.md" not in written and "To-do" not in written and "<nav" not in written
    assert [(name, panel) for name, panel, _, _ in TAB.findall(written)] == [("library", "library-view"),
                                                                            ("songbooks", "songbooks"),
                                                                            ("sites", "sites")]
    assert 'id="requests"' not in whole
    # Served, the requests are the last tab, counting those that wait or run, as Songbooks counts its songbooks:
    # no page of their own, and no link at the top right.
    whole = JSON_BLOCK.sub("", build_library_page(conn, cfg, Overrides(), NOW,
                                                  controls=WebControls(csrf="tok", active=2)))
    served = masthead(whole)
    assert "<nav" not in served and "navlink" not in served and "_todo.md" not in served
    assert TAB.findall(served) == [("library", "library-view", "Library", ""),
                                   ("songbooks", "songbooks", "Songbooks ", ""),
                                   ("sites", "sites", "Sites", ""),
                                   ("requests", "requests", "Journal ", "2")]
    assert re.search(r'<section class="view reqs" id="requests" role="tabpanel" aria-labelledby="tab-requests" '
                     r'hidden></section>', whole)
    idle = masthead(build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok")))
    assert TAB.findall(idle)[-1] == ("requests", "requests", "Journal ", "")  # none waits: no count shown


# --- files ---------------------------------------------------------------------------


def test_links_to_kept_files_are_relative_percent_encoded_and_in_order(conn, cfg):
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    put(cfg, s, "info.json", "tab.txt", "guitar-2.ptb", "guitar-1.gp5", "lyrics.lrc", "lyrics.txt",
        "sheet.cho", "sheet.txt", "sheet.json", "tab.json", "sheet.pdf", ".sheet.pdf.tmp", "notes.md")
    files = songs_of(page(conn, cfg))[s.display]["files"]
    folder = "Soda%20Stereo/De%20M%C3%BAsica%20Ligera/"
    assert [f["href"] for f in files] == [folder + n for n in (
        "sheet.pdf", "sheet.txt", "sheet.cho", "lyrics.txt", "lyrics.lrc", "guitar-1.gp5", "guitar-2.ptb",
        "tab.txt", "info.json")]
    assert [f["label"] for f in files][:2] == ["Sheet PDF", "Sheet text"]
    assert {f["label"] for f in files} >= {"Guitar Pro 1", "Power Tab 2", "Lyrics", "Info"}
    assert [f["primary"] for f in files] == [True] + [False] * 8


def test_scores_are_linked_after_the_guitar_pro_files_and_a_score_pdf_is_never_the_primary(conn, cfg):
    # caracole renders sheet.pdf; a PDF you filed as a score is a score, so the sheet text stays first.
    s = add_song(conn, "Oasis", "Wonderwall")
    put(cfg, s, "sheet.txt", "score-2.pdf", "score-1.mscz", "guitar-1.gp5", "score-1.pdf", "score-1.mid", "tab.txt")
    files = songs_of(page(conn, cfg))[s.display]["files"]
    assert [(f["name"], f["label"]) for f in files] == [
        ("sheet.txt", "Sheet text"), ("guitar-1.gp5", "Guitar Pro 1"), ("score-1.mscz", "Score 1 (MuseScore)"),
        ("score-1.pdf", "Score 1 (PDF)"), ("score-1.mid", "Score 1 (MIDI)"), ("score-2.pdf", "Score 2 (PDF)"),
        ("tab.txt", "Tab")]
    assert [f["name"] for f in files if f["primary"]] == ["sheet.txt"]


def test_a_guitar_pro_or_score_file_downloads_under_its_songs_name(conn, cfg):
    s = add_song(conn, "Joaquín Sabina", "19 Días y 500 Noches")
    put(cfg, s, "sheet.pdf", "guitar-1.gp5", "guitar-2.ptb", "score-1.mscz", "score-1.pdf", "lyrics.txt")
    files = {f["name"]: f.get("download") for f in songs_of(page(conn, cfg))[s.display]["files"]}
    assert files == {"sheet.pdf": None, "guitar-1.gp5": "Joaquín Sabina - 19 Días y 500 Noches.gp5",
                     "guitar-2.ptb": "Joaquín Sabina - 19 Días y 500 Noches (2).ptb",
                     "score-1.mscz": "Joaquín Sabina - 19 Días y 500 Noches.mscz", "score-1.pdf": None,
                     "lyrics.txt": None}


def test_a_guitar_pro_file_from_gtptabs_says_where_it_came_from(conn, cfg):
    # One downloaded for you, beside one you filed from _inbox.
    s = add_song(conn, "Blur", "Song 2")
    gtp = upsert_version(conn, provider="gtptabs", tab_id="12", song_id=s.id, slot="guitar", kind="guitar-pro",
                         rating=4, votes=0, version=1, label=None, url="https://gtptabs.com/tabs/2/blur/song-2.html",
                         raw={}, now="2026-10-17T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=s, version_id=gtp, name="guitar-1.gpx", data=b"gpx", rank=1)
    filed = upsert_version(conn, provider="inbox", tab_id="guitar-pro", song_id=s.id, slot="guitar", kind="guitar-pro",
                           rating=0, votes=0, version=1, label=None, url="", raw={}, now="2026-10-18T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=s, version_id=filed, name="guitar-2.gp5", data=b"gp5", rank=2)
    files = {f["name"]: f["label"] for f in songs_of(page(conn, cfg))["Blur - Song 2"]["files"]}
    assert files == {"guitar-1.gpx": "Guitar Pro 1 · gtptabs", "guitar-2.gp5": "Guitar Pro 2"}


def test_a_harmonica_tab_from_harptabs_is_listed_after_the_scores_and_says_where_it_came_from(conn, cfg):
    s = add_song(conn, "Ritchie Valens", "La Bamba")
    tab = upsert_version(conn, provider="harptabs", tab_id="89", song_id=s.id, slot="guitar", kind="harmonica",
                         rating=0, votes=57000, version=1, label=None, url="https://www.harptabs.com/tab/89/la-bamba",
                         raw={"key": "C"}, now="2026-10-27T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=s, version_id=tab, name="harmonica-1.txt", data=b"-9 -9 8 7\n", rank=1)
    put(cfg, s, "sheet.html", "score-1.pdf", "tab.txt")
    files = songs_of(page(conn, cfg))[s.display]["files"]
    assert [(f["name"], f["label"], f["source"]) for f in files] == [
        ("sheet.html", "Sheet viewer", None), ("score-1.pdf", "Score 1 (PDF)", None),
        ("harmonica-1.txt", "Harmonica tab 1 · harptabs", "harptabs"), ("tab.txt", "Tab", None)]


def test_a_tab_of_game_music_from_gametabs_is_listed_after_the_harmonica_tabs_and_linked_as_text(conn, cfg):
    s = add_song(conn, "Hollow Knight", "Resting Grounds")
    for number, path in ((1, "tabs/hollow-knight/resting-grounds"), (2, "tabs/hollow-knight/resting-grounds-2")):
        tab = upsert_version(conn, provider="gametabs", tab_id=path, song_id=s.id, slot="guitar", kind="gametab",
                             rating=5.0, votes=431, version=1, label=None, url=f"https://gametabs.net/{path}", raw={},
                             now="2026-10-28T03:30:00Z")
        keep_file(conn, cfg.library_dir, song=s, version_id=tab, name=f"gametab-{number}.txt", data=f"E|--{number}--|\n".encode(),
                  rank=number)
    put(cfg, s, "harmonica-1.txt", "tab.txt")
    html = page(conn, cfg)
    files = songs_of(html)[s.display]["files"]
    assert [(f["name"], f["label"], f["source"], f["href"]) for f in files] == [
        ("harmonica-1.txt", "Harmonica tab 1", None, "Hollow%20Knight/Resting%20Grounds/harmonica-1.txt"),
        ("gametab-1.txt", "Game music tab 1 · gametabs", "gametabs",
         "Hollow%20Knight/Resting%20Grounds/gametab-1.txt"),
        ("gametab-2.txt", "Game music tab 2 · gametabs", "gametabs",
         "Hollow%20Knight/Resting%20Grounds/gametab-2.txt"),
        ("tab.txt", "Tab", None, "Hollow%20Knight/Resting%20Grounds/tab.txt")]
    # The Android app's copy takes each, as the page links it.
    assert "Hollow Knight/Resting Grounds/gametab-2.txt" in linked_files(html.encode("utf-8"))


def test_a_harmonica_tab_with_its_page_beside_it_links_the_page(conn, cfg):
    # render.py writes harmonica-N.html beside each kept harmonica-N.txt: the tab's line opens it, a link the
    # library page's data holds, so the Android app's copy takes it (linked_files)
    s = add_song(conn, "Ritchie Valens", "La Bamba")
    for number in (1, 2):
        tab = upsert_version(conn, provider="harptabs", tab_id=str(88 + number), song_id=s.id, slot="guitar",
                             kind="harmonica", rating=0, votes=1, version=1, label=None, url="", raw={},
                             now="2026-10-27T03:30:00Z")
        keep_file(conn, cfg.library_dir, song=s, version_id=tab, name=f"harmonica-{number}.txt",
                  data=f"4 {number}\n".encode(), rank=number)
    put(cfg, s, "harmonica-1.html")  # the second's page not written yet
    html = page(conn, cfg)
    files = {f["name"]: f for f in songs_of(html)[s.display]["files"]}
    assert files["harmonica-1.txt"]["harmonicaPage"] == {"href": "Ritchie%20Valens/La%20Bamba/harmonica-1.html"}
    assert "harmonicaPage" not in files["harmonica-2.txt"]
    assert "harmonica-1.html" not in files
    assert "Ritchie Valens/La Bamba/harmonica-1.html" in linked_files(html.encode("utf-8"))


def test_a_songs_card_says_what_it_holds_for_one_instrument(conn, cfg):
    # Its line's marks (rows.js instrumentBadges): a ukulele sheet, a harmonica tab, a score; a chord sheet is none.
    plain, harp = add_song(conn, "Oasis", "Wonderwall"), add_song(conn, "Ritchie Valens", "La Bamba")
    put(cfg, plain, "sheet.html", "sheet.pdf")
    put(cfg, harp, "sheet.html", "harmonica-1.txt", "score-1.mxl")
    uke = add_song(conn, "Vance Joy", "Riptide")
    vid = upsert_version(conn, provider="ug", tab_id="1391193", song_id=uke.id, slot="sheet", kind="ukulele",
                         rating=4.9, votes=1, version=1, label=None, url="https://tabs.ultimate-guitar.com/tab/1",
                         raw={}, now="2026-10-27T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=uke, version_id=vid, name="sheet.txt", data=b"uke", rank=1)
    cards = songs_of(page(conn, cfg))
    assert cards[plain.display]["instruments"] == []
    assert cards[harp.display]["instruments"] == ["harmonica", "score"]
    assert cards[uke.display]["instruments"] == ["ukulele"]


def test_a_sheet_from_ugs_ukulele_chords_says_so(conn, cfg):
    # A song with no chords on UG takes its Ukulele Chords (ug/fetch.py): its sheet's files say which.
    s = add_song(conn, "Vance Joy", "Riptide")
    uke = upsert_version(conn, provider="ug", tab_id="1391193", song_id=s.id, slot="sheet", kind="ukulele",
                         rating=4.9, votes=12745, version=1, label=None,
                         url="https://tabs.ultimate-guitar.com/tab/vance-joy/riptide-ukulele-1391193", raw={},
                         now="2026-10-27T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=s, version_id=uke, name="sheet.txt", data=b"uke", rank=1)
    put(cfg, s, "sheet.html", "sheet.pdf", "lyrics.txt")
    files = {f["name"]: f["label"] for f in songs_of(page(conn, cfg))[s.display]["files"]}
    assert files == {"sheet.html": "Sheet viewer · Ukulele Chords", "sheet.pdf": "Sheet PDF · Ukulele Chords",
                     "sheet.txt": "Sheet text · Ukulele Chords", "lyrics.txt": "Lyrics"}


def test_the_sheet_viewer_is_the_first_link_for_the_phone(conn, cfg):
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    put(cfg, s, "sheet.pdf", "sheet.html", "sheet.txt", "sheet (auto).html", "sheet (auto).pdf")
    files = songs_of(page(conn, cfg))[s.display]["files"]
    assert [(f["name"], f["label"], f["primary"]) for f in files] == [
        ("sheet.html", "Sheet viewer", True), ("sheet.pdf", "Sheet PDF", False),
        ("sheet (auto).html", "Auto sheet viewer", False), ("sheet (auto).pdf", "Auto sheet PDF", False),
        ("sheet.txt", "Sheet text", False)]
    auto = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, auto, "sheet (auto).pdf", "sheet (auto).html")
    files = songs_of(page(conn, cfg))[auto.display]["files"]
    assert [(f["name"], f["primary"]) for f in files] == [("sheet (auto).html", True), ("sheet (auto).pdf", False)]
    assert files[0]["href"].endswith("/sheet%20%28auto%29.html")


def test_a_songs_exports_are_listed_after_its_sheets_pdfs_by_their_versions(conn, cfg):
    # The PDFs caracole made in other versions (render.py render_version, recorded under their labels), after
    # the sheet's viewer and PDF, each named by its version; never a "sheet (…).pdf" caracole didn't make, nor
    # one recorded that is gone from the folder.
    from caracole.library_page import result_cards
    from caracole.render import EXPORT_KV

    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    v = version(conn, s, 85053)
    keep_file(conn, cfg.library_dir, song=s, version_id=v, name="sheet.txt", data=b"[G]la", rank=1)
    put(cfg, s, "sheet.html", "sheet.pdf", "sheet (G Dorian, capo 0).pdf", "sheet (B Minor, capo 2).pdf",
        "sheet (yours).pdf", "lyrics.txt")
    db.kv_set_json(conn, f"{EXPORT_KV}{s.id}", {
        "G Dorian, capo 0": {"pdf": "sheet (G Dorian, capo 0).pdf", "query": "t=0&mode=dorian"},
        "B Minor, capo 2": {"pdf": "sheet (B Minor, capo 2).pdf", "query": "t=4&capo=2"},
        "A Major, capo 0": {"pdf": "sheet (A Major, capo 0).pdf", "query": "t=2"},  # deleted on a device
    })
    files = songs_of(page(conn, cfg))[s.display]["files"]
    assert [(f["name"], f["label"], f["primary"]) for f in files] == [
        ("sheet.html", "Sheet viewer", True), ("sheet.pdf", "Sheet PDF", False),
        ("sheet (B Minor, capo 2).pdf", "Sheet PDF, B Minor, capo 2", False),
        ("sheet (G Dorian, capo 0).pdf", "Sheet PDF, G Dorian, capo 0", False),
        ("sheet.txt", "Sheet text", False), ("lyrics.txt", "Lyrics", False)]
    # Each export says its version, which its line's "⋯" lists it by (under Versions); no other file has one.
    assert [f.get("version") for f in files] == [None, None, "B Minor, capo 2", "G Dorian, capo 0", None, None]
    export = next(f for f in files if f["name"] == "sheet (G Dorian, capo 0).pdf")
    assert export["href"] == "Soda%20Stereo/De%20M%C3%BAsica%20Ligera/sheet%20%28G%20Dorian%2C%20capo%200%29.pdf"
    assert export["source"] == "ug"  # made from the sheet: where it came from
    assert [f["name"] for f in result_cards(conn, cfg, [s])[s.id]["links"]] == [f["name"] for f in files]


def test_only_files_that_exist_are_linked(conn, cfg):
    s = add_song(conn, "Radiohead", "Creep")
    v = version(conn, s, 4169)
    keep_file(conn, cfg.library_dir, song=s, version_id=v, name="tab.txt", data=b"tab", rank=1)
    (song_dir(cfg.library_dir, s) / "tab.txt").unlink()  # recorded in the database, gone from disk
    put(cfg, s, "lyrics.txt")
    assert [f["name"] for f in songs_of(page(conn, cfg))[s.display]["files"]] == ["lyrics.txt"]
    nowhere = add_song(conn, "Nobody", "No Folder")
    assert songs_of(page(conn, cfg))[nowhere.display]["files"] == []


def test_auto_sheets_are_linked_and_marked(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, s, "sheet (auto).txt", "sheet (auto).cho", "sheet (auto).pdf", "lyrics.txt")
    song = songs_of(page(conn, cfg))[s.display]
    hrefs = [unquote(f["href"]).rsplit("/", 1)[1] for f in song["files"]]
    assert hrefs == ["sheet (auto).pdf", "lyrics.txt", "sheet (auto).txt", "sheet (auto).cho"]
    assert song["files"][0]["href"].endswith("/sheet%20%28auto%29.pdf")
    assert song["files"][0]["primary"] is True
    assert song["auto"] is True


@pytest.mark.parametrize("artist,title,folder", [
    ("AC/DC", "Back in Black", "AC-DC/Back%20in%20Black"),
    ("John Lennon", "#9 Dream", "John%20Lennon/%239%20Dream"),
    ("4 Non Blondes", "What's Up?", "4%20Non%20Blondes/What%27s%20Up"),
])
def test_path_unsafe_names_link_to_the_folder_the_library_uses(conn, cfg, artist, title, folder):
    s = add_song(conn, artist, title)
    put(cfg, s, "lyrics.txt")
    href = songs_of(page(conn, cfg))[s.display]["files"][0]["href"]
    assert href == f"{folder}/lyrics.txt"
    assert (cfg.library_dir / unquote(href)).is_file()


# --- links for songs without a sheet ----------------------------------------------------


def test_songs_without_a_sheet_get_buy_and_search_links(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马，斑马")
    update_song(conn, s.id, match_decision="not_found")  # UG has nothing caracole can see
    found = add_song(conn, "Radiohead", "Creep")
    update_song(conn, found.id, status="found")
    put(cfg, found, "sheet.txt")
    ignored = add_song(conn, "Some Artist", "Some Interlude")
    update_song(conn, ignored.id, status="ignored")
    songs = songs_of(page(conn, cfg))
    expected = search_links("宋冬野", "斑马，斑马")
    links = {link["label"]: link["href"] for link in songs[s.display]["links"]}
    buy = {link["label"]: link["href"] for link in songs[s.display]["buy"]}
    assert links == {"Chordify": expected["chordify"], "YouTube": expected["youtube"]}
    assert buy == {"Bandcamp": expected["bandcamp"], "Qobuz": expected["qobuz"], "iTunes": expected["itunes"]}
    for song in (songs[found.display], songs[ignored.display]):
        assert song["links"] == [] and song["buy"] == []


def test_songs_caracole_will_still_look_for_get_no_buy_links(conn, cfg):
    # The to-do page's rule: no "buy the track" while a fetch, an artist page or LaCuerda is still to come.
    from caracole.db import kv_set

    waiting = add_song(conn, "Radiohead", "Creep")  # accepted, not fetched yet (33 UG tabs)
    update_song(conn, waiting.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep")
    unmatched = add_song(conn, "Oasis", "Wonderwall")  # not matched yet
    spanish = add_song(conn, "Joaquín Sabina", "Y Nos Dieron las Diez")  # LaCuerda not asked yet
    update_song(conn, spanish.id, match_decision="not_found")
    pasted = add_song(conn, "宋冬野", "斑马斑马")  # its artist page was just pasted
    update_song(conn, pasted.id, match_decision="not_found")
    o = Overrides(artist_url={"宋冬野": "https://www.ultimate-guitar.com/artist/song_dongye_1234567"})
    songs = songs_of(page(conn, cfg, o))
    for s in (waiting, unmatched, spanish, pasted):
        assert songs[s.display]["buy"] == [], s.display
        assert [link["label"] for link in songs[s.display]["links"]] == ["Chordify", "YouTube"]
    update_song(conn, spanish.id, lacuerda_checked_at="2026-10-18T03:36:00Z")
    kv_set(conn, f"ug:artist_page_checked:{pasted.id}", "2026-10-18T03:35:00Z")
    update_song(conn, waiting.id, ug_dirty=False, ug_checked_at="2026-10-18T03:35:00Z")
    songs = songs_of(page(conn, cfg, o))
    for s in (waiting, spanish, pasted):
        assert [link["label"] for link in songs[s.display]["buy"]] == ["Bandcamp", "Qobuz", "iTunes"], s.display
    assert songs[unmatched.display]["buy"] == []


def test_a_song_whose_audio_you_have_gets_no_buy_links(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, s.id, match_decision="not_found", audio_path="/music/斑马斑马.flac")
    assert songs_of(page(conn, cfg))[s.display]["buy"] == []


def test_with_the_youtube_route_on_a_card_says_where_its_audio_comes_from_and_offers_no_buying(
        conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    from caracole.db import kv_set_json

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    queued = add_song(conn, "Radiohead", "Airbag")
    downloaded = add_song(conn, "Radiohead", "Creep")
    missing = add_song(conn, "Radiohead", "Let Down")
    declined = add_song(conn, "Blur", "Tender")
    for s in (queued, downloaded, missing, declined):
        update_song(conn, s.id, match_decision="not_found")
    audio = on.cache_dir / "youtube" / f"{downloaded.id}-XFkzRNyygfk.m4a"
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"aac")
    update_song(conn, downloaded.id, audio_path=str(audio), audio_mtime=audio.stat().st_mtime)
    kv_set_json(conn, f"youtube:{downloaded.id}", {
        "video": {"id": "XFkzRNyygfk", "title": "Creep", "channel": "Radiohead - Topic"}, "source": "search",
        "audio": str(audio)})
    kv_set_json(conn, f"youtube:{missing.id}", {"missing_at": "2026-10-18T03:30:00Z"})
    songs = songs_of(page(conn, on, Overrides(youtube={declined.key: None})))
    assert songs[queued.display]["youtube"] == {
        "text": "No human sheet yet · we take its audio from YouTube next", "video": None}
    assert songs[downloaded.display]["youtube"] == {
        "text": "Audio from YouTube · auto-chords works out the chords next",
        "video": {"label": "Creep", "href": "https://www.youtube.com/watch?v=XFkzRNyygfk"}}
    assert songs[missing.display]["youtube"]["text"] == "Nothing on YouTube fits · see the to-do page"
    for s in (queued, downloaded, missing):
        assert songs[s.display]["buy"] == [], s.display
        assert [link["label"] for link in songs[s.display]["links"]] == ["Chordify", "YouTube"]
    assert songs[declined.display]["youtube"] is None  # you turned YouTube down: buying is the way
    assert [link["label"] for link in songs[declined.display]["buy"]] == ["Bandcamp", "Qobuz", "iTunes"]
    assert str(on.cache_dir) not in page(conn, on)  # where caracole keeps the audio is its own


def test_with_the_youtube_route_on_one_page_write_asks_where_each_song_stands_once(conn, cfg, tmp_path, monkeypatch):
    # A pass over the library (81 ms at 3,000 songs): the to-do page and index.html share it.
    from helpers.fake_ytdlp import route_on

    import caracole.library_page as library_page
    import caracole.todo as todo
    import caracole.youtube_fetch as yf

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    song = add_song(conn, "Radiohead", "Airbag")
    update_song(conn, song.id, match_decision="not_found")
    calls = []

    def counted(*args, **kwargs):
        calls.append(args)
        return yf.song_states(*args, **kwargs)

    for module in (todo, library_page):
        monkeypatch.setattr(module, "song_states", counted)
    todo_md, index_html = todo.write_pages(conn, on, Overrides(), NOW)
    assert len(calls) == 1
    assert songs_of(index_html.read_text(encoding="utf-8"))[song.display]["youtube"]["text"] == (
        "No human sheet yet · we take its audio from YouTube next")
    listed = todo_md.read_text(encoding="utf-8").split(f"## {todo.NO_SHEET_TITLE}", 1)[1]
    assert song.display in listed


def test_with_the_youtube_route_on_a_one_song_card_asks_about_its_own_song_alone(conn, cfg, tmp_path, monkeypatch):
    # /jobs.json draws a request's card: where that song stands on the YouTube route, not the library.
    from helpers.fake_ytdlp import route_on

    import caracole.youtube_fetch as yf
    from caracole.library_page import song_cards
    from caracole.songs import Song, get_song

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    songs = [add_song(conn, "Radiohead", title) for title in ("Airbag", "Let Down", "Lucky")]
    for s in songs:
        update_song(conn, s.id, match_decision="not_found")
    asked, real = [], yf.song_state

    def counted(*args, **kwargs):
        asked.extend(a.id for a in args if isinstance(a, Song))
        return real(*args, **kwargs)

    monkeypatch.setattr(yf, "song_state", counted)
    [card] = song_cards(conn, on, Overrides(), NOW, [get_song(conn, songs[1].id)])
    assert asked == [songs[1].id]
    assert card["youtube"]["text"] == "No human sheet yet · we take its audio from YouTube next"


def test_without_the_youtube_route_no_card_mentions_youtube_audio(conn, cfg):
    s = add_song(conn, "宋冬野", "斑马，斑马")
    update_song(conn, s.id, match_decision="not_found")
    card = songs_of(page(conn, cfg))[s.display]
    assert card["youtube"] is None and card["buy"]


# --- songs that need review: their candidates ------------------------------------------------


def index_tabs(conn, *rows):
    """Rows of the UG index: (tab id, artist key, song key, type), at their slugged paths."""
    conn.executemany(
        "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
        "VALUES (?, ?, ?, ?, '1', 'x', ?)",
        [(t, a, s, kind, f"{a}/{s}-{kind}-{t}") for t, a, s, kind in rows])


CREEP = [{"artist_key": "radiohead", "song_key": "creep", "score": 89.4, "step": "fuzzy_artist"},
         {"artist_key": "jeff-buckley", "song_key": "creep", "score": 80.0, "step": "title_only"},
         {"artist_key": "misc-musicals", "song_key": "creep-the-musical", "score": 76.0, "step": "catch_all"},
         {"artist_key": None, "song_key": "creep", "score": 70.0, "step": "fuzzy_artist"}]


def in_review(conn, artist="Radio Head", title="Crep", cands=CREEP):
    s = add_song(conn, artist, title)
    update_song(conn, s.id, review=True, match_decision="review", match_candidates=cands)
    return s


def test_a_song_in_review_carries_its_candidates_as_caracole_review_lists_them(conn, cfg):
    index_tabs(conn, (1, "radiohead", "creep", "chords"), (2, "radiohead", "creep", "chords"),
               (3, "radiohead", "creep", "tabs"), (4, "the-radiohead", "x", "chords"),
               (5, "jeff-buckley", "creep", "tabs"))
    s = in_review(conn)
    plain = add_song(conn, "Oasis", "Wonderwall")
    songs = songs_of(page(conn, cfg))
    assert songs[s.display]["candidates"] == [
        {"n": 1, "ref": "radiohead/creep", "artist": "Radiohead", "title": "Creep", "score": 89,
         "why": "artist spelled differently", "tabs": "Chords ×2 · Tabs ×1",
         "href": "https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-1"},
        {"n": 2, "ref": "jeff-buckley/creep", "artist": "Jeff Buckley", "title": "Creep", "score": 80,
         "why": "title only: another artist's song, probably a cover", "tabs": "Tabs ×1",
         "href": "https://tabs.ultimate-guitar.com/tab/jeff-buckley/creep-tabs-5"},
        # Not in the index (any more): its names come from its keys, and it has no page to open.
        {"n": 3, "ref": "misc-musicals/creep-the-musical", "artist": "Misc Musicals", "title": "Creep The Musical",
         "score": 76, "why": "under UG's catch-all misc-musicals", "tabs": "", "href": ""},
    ]
    assert "candidates" not in songs[plain.display]


def test_an_ignored_song_in_review_has_no_candidates_to_pick(conn, cfg):
    s = in_review(conn)
    o = Overrides(ignore=frozenset({s.key}))
    assert "candidates" not in songs_of(page(conn, cfg, o))[s.display]


def test_a_song_not_found_says_so_for_the_served_card_to_look_in_the_index(conn, cfg):
    # Its search hits cost a search each, so the page carries none: caracole serve's /review runs it.
    lost = add_song(conn, "Radio Head", "Crep")
    update_song(conn, lost.id, match_decision="not_found")
    ignored = add_song(conn, "Nobody", "Nothing")
    update_song(conn, ignored.id, match_decision="not_found", status="ignored")
    plain = add_song(conn, "Oasis", "Wonderwall")
    songs = songs_of(page(conn, cfg))
    assert songs[lost.display]["notFound"] is True and "candidates" not in songs[lost.display]
    assert "notFound" not in songs[ignored.display] and "notFound" not in songs[plain.display]


def test_a_song_picked_on_lacuerda_says_tonights_run_gets_that_sheet_not_that_it_is_missing(conn, cfg):
    # UG has no song of theirs by that name, which is no matter: the sheet is the one picked on LaCuerda.
    from caracole.overrides import LaCuerdaPick

    s = add_song(conn, "Andrés Calamaro", "Flaca")
    update_song(conn, s.id, match_decision="not_found")
    picked = Overrides(lacuerda={s.key: LaCuerdaPick("andres_calamaro", "flaca")})
    card = songs_of(page(conn, cfg, picked))[s.display]
    assert card["lacuerda"] == {"label": "the sheet you picked on LaCuerda",
                                "href": "https://acordes.lacuerda.net/andres_calamaro/flaca"}
    assert "notFound" not in card and not card["review"]
    update_song(conn, s.id, lacuerda_checked_at="2026-10-18T03:36:00Z")  # LaCuerda had no such sheet: the usual
    card = songs_of(page(conn, cfg, picked))[s.display]
    assert card["lacuerda"] is None and card["notFound"] is True


def lacuerda_version(conn, song, tab_id, url, *, coverage=None, gone=False):
    from caracole.versions import set_coverage

    vid = upsert_version(conn, provider="lacuerda", tab_id=tab_id, song_id=song.id, slot="sheet", kind="acordes",
                         rating=0, votes=0, version=1, label=None, url=url, raw={}, now="x")
    if coverage is not None:
        set_coverage(conn, vid, coverage)
    if gone:
        conn.execute("UPDATE versions SET gone = 1 WHERE id = ?", (vid,))
    return vid


def test_a_songs_card_names_the_lacuerda_sheet_it_could_be_looked_up_with(conn, cfg):
    # The served line's "Use LaCuerda's sheet" posts it: your pick on LaCuerda, else the best LaCuerda sheet caracole
    # met for the song and didn't keep; none once the sheet kept is LaCuerda's, and none for an ignored song.
    from caracole.overrides import LaCuerdaPick

    picked = add_song(conn, "Andrés Calamaro", "Flaca")
    met = add_song(conn, "Estopa", "Como Camarón")
    lacuerda_version(conn, met, "estopa/como_camaron-2", "https://acordes.lacuerda.net/estopa/como_camaron-2.shtml",
                     coverage=0.4)
    lacuerda_version(conn, met, "estopa/como_camaron", "https://acordes.lacuerda.net/estopa/como_camaron.shtml",
                     coverage=0.6)
    lacuerda_version(conn, met, "estopa/como_camaron-3", "https://acordes.lacuerda.net/estopa/como_camaron-3.shtml",
                     coverage=0.9, gone=True)
    kept = add_song(conn, "Soda Stereo", "Persiana Americana")
    vid = lacuerda_version(conn, kept, "soda_stereo/persiana_americana",
                           "https://acordes.lacuerda.net/soda_stereo/persiana_americana.shtml", coverage=0.9)
    keep_file(conn, cfg.library_dir, song=kept, version_id=vid, name="sheet.txt", data=b"sheet", rank=1)
    ignored = add_song(conn, "Mecano", "Hijo de la Luna")
    plain = add_song(conn, "Radiohead", "Creep")
    for s in (picked, met, kept, plain):
        update_song(conn, s.id, status="found")
    update_song(conn, ignored.id, status="ignored")
    picks = {s.key: LaCuerdaPick(slug, song) for s, slug, song in (
        (picked, "andres_calamaro", "flaca"), (kept, "soda_stereo", "persiana_americana"),
        (ignored, "mecano", "hijo_de_la_luna"))}
    cards = songs_of(page(conn, cfg, Overrides(lacuerda=picks)))
    assert cards[picked.display]["lacuerdaSheet"] == "https://acordes.lacuerda.net/andres_calamaro/flaca"
    assert cards[met.display]["lacuerdaSheet"] == "https://acordes.lacuerda.net/estopa/como_camaron.shtml"
    assert cards[kept.display]["lacuerdaSheet"] is None
    assert cards[ignored.display]["lacuerdaSheet"] is None
    assert cards[plain.display]["lacuerdaSheet"] is None


def test_a_one_song_card_reads_the_lacuerda_sheets_and_kept_versions_of_that_song_alone(conn, cfg):
    # /jobs.json's card of a song asks of that song alone, as its YouTube state is asked (above).
    from caracole.library_page import _lacuerda_versions, song_cards
    from caracole.songs import get_song

    asked = add_song(conn, "Estopa", "Como Camarón")
    other = add_song(conn, "Estopa", "Tu Calorro")
    for s, slug in ((asked, "como_camaron"), (other, "tu_calorro")):
        update_song(conn, s.id, status="found")
        lacuerda_version(conn, s, f"estopa/{slug}", f"https://acordes.lacuerda.net/estopa/{slug}.shtml", coverage=0.5)
    assert _lacuerda_versions(conn, {asked.id}) == {asked.id: [
        {"href": "https://acordes.lacuerda.net/estopa/como_camaron.shtml", "coverage": 0.5, "sheet": False}]}
    assert set(_lacuerda_versions(conn)) == {asked.id, other.id}  # every song's, for the whole page
    [card] = song_cards(conn, cfg, Overrides(), NOW, [get_song(conn, asked.id)])
    assert card["lacuerdaSheet"] == "https://acordes.lacuerda.net/estopa/como_camaron.shtml"


# --- search haystack -------------------------------------------------------------------


def test_haystack_holds_folded_text_and_pinyin_for_han(conn, cfg):
    han = add_song(conn, "宋冬野", "斑马，斑马")
    accented = add_song(conn, "Soda Stereo", "De Música Ligera")
    initials = add_song(conn, "AC/DC", "Back in Black")
    songs = songs_of(page(conn, cfg))
    hay = songs[han.display]["search"]
    # fold() is NFKD, so the fullwidth comma is folded to "," on both sides (the page folds the query too).
    for needle in (fold("斑马，斑马"), "宋冬野", "斑马斑马", "ban ma ban ma", "banma", "song dong ye", "songdongye"):
        assert needle in hay
    assert "musica" in songs[accented.display]["search"] and "soda stereo" in songs[accented.display]["search"]
    assert "acdc" in songs[initials.display]["search"] and "ac/dc" in songs[initials.display]["search"]


def test_each_song_carries_its_titles_initials_for_the_search_box(conn, cfg):
    wish = add_song(conn, "Pink Floyd", "Wish You Were Here")
    dont = add_song(conn, "Queen", "Don't Stop Me Now")
    one = add_song(conn, "Radiohead", "Creep")
    han = add_song(conn, "宋冬野", "斑马，斑马")
    songs = songs_of(page(conn, cfg))
    assert songs[wish.display]["initials"] == "wywh" and songs[dont.display]["initials"] == "dsmn"
    assert songs[han.display]["initials"] == "bmbm"  # by pinyin
    assert "initials" not in songs[one.display]  # one word: no initials worth typing


def test_the_page_folds_queries_with_the_same_letters_as_the_haystack(conn, cfg):
    s = add_song(conn, "Røyksopp", "Ståle Straße")
    data = data_of(page(conn, cfg))
    assert "royksopp" in data["songs"][0]["search"] and "strasse" in data["songs"][0]["search"]
    assert data["fold"]["ø"] == "o" and data["fold"]["ß"] == "ss"
    assert s.display == data["songs"][0]["display"]


# --- safety and self-containment ------------------------------------------------------------


@pytest.mark.parametrize("title", [
    "</script><script>alert(1)</script>",
    "<!--<script>",
    "</SCRIPT >&amp; <b>bold</b>",
])
def test_a_title_cannot_break_out_of_the_json_block(conn, cfg, title):
    add_song(conn, "Evil", title)
    html = page(conn, cfg)
    block = JSON_BLOCK.findall(html)[0]
    assert "<" not in block  # no "</script", no "<!--": the HTML tokenizer can't leave the block
    assert data_of(html)["songs"][0]["title"] == title
    assert html.lower().count("<script") == 2 and html.lower().count("</script>") == 2


def test_no_external_resources_and_no_urls_outside_the_data(conn, cfg):
    add_song(conn, "宋冬野", "斑马，斑马")
    from caracole.page_icon import LINK

    html = page(conn, cfg)
    assert html.count(LINK) == 1  # its icon, inline: a data: URI loads nothing
    # The CSP's hashes are base64, which may hold "//" before a letter: they are no addresses. Nor is the SVG
    # namespace the glyphs' elements are made in (rows.js createElementNS), once: a name, which nothing loads.
    shell = re.sub(r"'sha256-[A-Za-z0-9+/]+=*'", "'sha256'", JSON_BLOCK.sub("", html.replace(LINK, "")))
    assert shell.count('"http://www.w3.org/2000/svg"') == 1
    shell = shell.replace('"http://www.w3.org/2000/svg"', '"svg"')
    assert not re.search(r"https?://|//[a-z]", shell, re.I)  # no CDN, fonts, images, fetches
    # The folds' chevron is a mask of a data: URI (base.css, viewer.css), which loads nothing either.
    assert not re.search(r"<(link|img|iframe|object|embed)\b|\bsrc=|@import|url\((?!\"data:image/svg\+xml,)", shell, re.I)
    allowed = set(search_links("宋冬野", "斑马，斑马").values())
    assert set(re.findall(r'https?://[^"\s]+', JSON_BLOCK.findall(html)[0])) <= allowed


def test_the_content_security_policy_allows_exactly_the_inline_script_and_style(conn, cfg):
    html = page(conn, cfg)
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
    assert "default-src 'none'" in csp and "unsafe-inline" not in csp
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    styles = re.findall(r"<style>(.*?)</style>", html, re.S)
    assert len(scripts) == 1 and len(styles) == 1
    assert f"script-src {sha(scripts[0])}" in csp
    assert f"style-src {sha(styles[0])}" in csp


def test_the_page_has_no_invisible_characters(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    html = JSON_BLOCK.sub("", page(conn, cfg))
    invisible = "[" + chr(0x200B) + "-" + chr(0x200F) + chr(0x2028) + chr(0x2029) + chr(0xFEFF) + "]"
    assert not re.search(invisible, html)


def test_write_library_page(cfg):
    path = write_library_page(cfg.library_dir, "<!doctype html>\n")
    assert path == cfg.library_dir / "index.html"
    assert path.read_text(encoding="utf-8") == "<!doctype html>\n"


def test_the_pages_record_the_library_page_they_write(conn, cfg):
    # What the Android app's copy starts from (web/offline_routes.py): sent only while it is still these bytes.
    from caracole.library_page import pages_written
    from caracole.todo import write_pages

    add_song(conn, "Radiohead", "Creep")
    assert pages_written(conn, cfg.library_dir, ("index.html",)) == []
    write_pages(conn, cfg, Overrides(), NOW)
    data = (cfg.library_dir / "index.html").read_bytes()
    record = [(hashlib.sha256(data).hexdigest(), len(data))]
    assert pages_written(conn, cfg.library_dir, ("index.html",)) == record
    for parts in (("Radiohead", "index.html"), ("Radiohead", "Creep", "index.html"), ("_todo.md",), ()):
        assert pages_written(conn, cfg.library_dir, parts) == []
    write_library_page(cfg.library_dir, "<!doctype html>\n")  # with no database, nothing recorded
    assert pages_written(conn, cfg.library_dir, ("index.html",)) == record


def test_the_library_page_goes_out_with_the_policy_it_holds(conn, cfg):
    from caracole.library_page import page_csp

    html = build_library_page(conn, cfg, Overrides(), NOW)
    own = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
    assert page_csp(html.encode("utf-8")) == own and "form-action 'none'" in own
    # one whose policy can't be read runs and loads nothing
    assert page_csp(b"<!doctype html><title>x</title>") == (
        "sandbox; default-src 'none'; base-uri 'none'; form-action 'none'")
    assert page_csp(b'<meta http-equiv="Content-Security-Policy" content="default-src \xc3\xa9">').startswith(
        "sandbox; default-src 'none'")


# --- where it is written -------------------------------------------------------------------


def config(tmp_path: Path) -> Path:
    p = tmp_path / "caracole.toml"
    p.write_text(
        f'library_dir = "{tmp_path / "lib"}"\nmusic_dir = "{tmp_path / "music"}"\n'
        f'state_dir = "{tmp_path / "state"}"\ncache_dir = "{tmp_path / "cache"}"\n',
        encoding="utf-8",
    )
    return p


def test_caracole_todo_also_writes_index_html(tmp_path):
    conn = db.connect(tmp_path / "state" / "caracole.sqlite")
    add_song(conn, "宋冬野", "斑马，斑马")
    result = CliRunner().invoke(build_app(), ["--config", str(config(tmp_path)), "todo"])
    assert result.exit_code == 0, result.output
    html = (tmp_path / "lib" / "index.html").read_text(encoding="utf-8")
    assert "宋冬野 - 斑马，斑马" in [s["display"] for s in data_of(html)["songs"]]
    assert "index.html" in result.output and "_todo.md" in result.output


def test_the_nightly_todo_step_also_writes_index_html(conn, cfg):
    from caracole.notify import Notifier
    from caracole.pipeline import Services, default_steps, run_pipeline

    add_song(conn, "Radiohead", "Creep")
    todo = [s for s in default_steps() if s.name == "todo"]
    services = Services(clients={}, notifier=Notifier(None))
    report = run_pipeline(cfg, conn=conn, services=services, steps=todo, now=NOW)
    assert report.ok, report.errors
    html = (cfg.library_dir / "index.html").read_text(encoding="utf-8")
    assert [s["display"] for s in data_of(html)["songs"]] == ["Radiohead - Creep"]


# --- in a real browser ---------------------------------------------------------------------

NARROWEST_WINDOW = 500  # a --window-size narrower than this, headless Chromium widens to it


def dump_dom(path: Path, tmp_path: Path, fragment: str = "", size: str = "1280,900", *, touch: bool = False,
             media: dict[str, str] | None = None) -> str:
    """The page's DOM after its script ran, laid out in a window of ``size`` ("width,height"), in a
    browser context of its own (helpers/browser.py); skips the test when this machine can't run
    Chromium. A phone's width, narrower than any window, is laid out as a phone's screen; ``touch``,
    on a touch screen; ``media``, with media features such as ``{"prefers-color-scheme": "dark"}``."""
    width, height = (int(n) for n in size.split(","))
    return browser.dump_dom(path.as_uri() + fragment, (width, height), hide_scrollbars=True,
                            mobile=width < NARROWEST_WINDOW, touch=touch, media=media)


def dump_opened(path: Path, tmp_path: Path, fragment: str = "", size: str = cards.IN_PLACE, **how) -> str:
    """``dump_dom`` of the page with every song's card opened first (a script after the page's own), in a window whose
    cards open under their lines (``cards.IN_PLACE``), so that a test reads each through ``cards.card_of``."""
    script = "(() => {\n" + cards.KIT + (
        '\nfor (const l of document.querySelectorAll("#list .line")) if (l.querySelector(".line-more")) openCardOf(l);'
        "\n})();")
    opened = path.with_name("opened-" + path.name)
    # Beside the page: its relative addresses stay what they were.
    opened.write_text(with_script(path.read_text(encoding="utf-8"), script), encoding="utf-8")
    try:
        return dump_dom(opened, tmp_path, fragment, size, **how)
    finally:
        opened.unlink()


def listing(dom: str) -> str:
    """The rendered song list (the DOM dump also holds the page's own script text)."""
    found = re.search(r'<main[^>]*id="list"[^>]*>(.*?)</main>', dom, re.S)
    assert found, dom[-2000:]
    return found.group(1)


def line_of(shown: str, title: str) -> str:
    """The rendered line (an ``article.line``) whose heading is ``title``."""
    for line in re.findall(r'<article class="line[^"]*"[^>]*>.*?</article>', shown, re.S):
        if re.search(r"<h3[^>]*>" + re.escape(title) + "</h3>", line):
            return line
    raise AssertionError(f"no line {title!r} in {shown[-1500:]}")


def titles_in(shown: str) -> list[str]:
    """The songs' titles, in the order they show."""
    return re.findall(r"<h3[^>]*>([^<]*)</h3>", shown)


def line_with_card(dom: str, title: str) -> str:
    """The line headed ``title`` and its card, wherever the page puts it: the line's markup, then the card's unless the
    line holds it."""
    line = line_of(listing(dom), title)
    card = cards.card_of(dom, title)
    return line if not card or card in line else line + card


def line_without_card(dom: str, title: str) -> str:
    """The line headed ``title`` as the list draws it, its card left out."""
    line = line_of(listing(dom), title)
    card = cards.card_of(dom, title)
    return line.replace(card, "", 1) if card else line


@in_chromium
def test_the_page_renders_and_filters_in_a_real_browser(conn, cfg, tmp_path):
    s = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, s, "lyrics.txt")
    add_song(conn, "Soda Stereo", "De Música Ligera")
    add_song(conn, "Radiohead", "Creep</script><b>x</b>")
    path = write_library_page(cfg.library_dir, page(conn, cfg))

    shown = listing(dump_dom(path, tmp_path))
    assert shown.count("<article") == 3  # one line per song
    assert "Creep&lt;/script&gt;&lt;b&gt;x&lt;/b&gt;" in shown  # shown as text, never as markup
    assert "<b>x</b>" not in shown

    for query, title in (("ban ma", "斑马，斑马"), ("musica", "De Música Ligera"), ("MÚSICA", "De Música Ligera")):
        shown = listing(dump_dom(path, tmp_path, "#q=" + quote(query)))
        assert shown.count("<article") == 1, query
        assert title in shown


@in_chromium
def test_titles_in_indic_and_thai_scripts_typed_as_written_are_found(conn, cfg, tmp_path):
    # A Devanagari vowel sign ("ु", "े") is a mark with no combining class: normalize.fold keeps it, so the page must
    # too, as it folds what you type, or a word holding one and a spacing sign ("ा") is in no form of the title.
    titles = ("गुलाबी आँखें", "सुहाना सफ़र", "तुम ही हो", "คิดถึง")
    for n, title in enumerate(titles):
        add_song(conn, f"Singer {n}", title)
    add_song(conn, "Radiohead", "Creep")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    for title in titles:
        shown = listing(dump_dom(path, tmp_path, "#q=" + quote(title)))
        assert titles_in(shown) == [title], title


@in_chromium
def test_the_pages_fold_is_normalize_folds_for_every_mark(conn, cfg, driven):
    # normalize.fold drops a mark with a canonical combining class (unicodedata.combining), not every \p{Mn}, and
    # keeps every other: the page folds what you type the same way (library.js's, lent to songbooks.js's Add a song).
    import unicodedata

    marks = [chr(c) for c in range(0x30000) if unicodedata.category(chr(c)).startswith("M")]
    texts = [f"A{m}b" for m in marks] + ["गुलाबी आँखें", "Ærøskøbing Ñandú", "Đồng Nai", "𝄞\U0001d165 x"]
    add_song(conn, "Radiohead", "Creep")
    driven.open(write_library_page(cfg.library_dir, page(conn, cfg)).as_uri())
    folded = driven.js(f"""(() => {{ const texts = {json.dumps(texts)};
      // A mark Chromium's Unicode doesn't know yet (newer than its own) is left out: it can't fold it.
      return texts.map((t) => (/^A.b$/su.test(t) && !/\\p{{M}}/u.test(t.slice(1, -1)) ? null
        : window.caracoleLibrary.fold(t))); }})()""")
    differ = [(t, f, fold(t)) for t, f in zip(texts, folded) if f is not None and f != fold(t)]
    assert differ == [], differ[:20]
    assert sum(f is not None for f in folded) > 2000  # nearly every mark checked


@in_chromium
def test_a_lines_youtube_note_links_its_video_in_a_real_browser(conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    from caracole.db import kv_set_json

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    s = add_song(conn, "Radiohead", "Creep")
    audio = on.cache_dir / "youtube" / f"{s.id}-XFkzRNyygfk.m4a"
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"aac")
    update_song(conn, s.id, match_decision="not_found", audio_path=str(audio), audio_mtime=audio.stat().st_mtime)
    kv_set_json(conn, f"youtube:{s.id}", {
        "video": {"id": "XFkzRNyygfk", "title": "Creep", "channel": "Radiohead - Topic"}, "source": "search",
        "audio": str(audio)})
    path = write_library_page(on.library_dir, page(conn, on))
    shown = cards.card_of(dump_opened(path, tmp_path), "Creep")
    note = re.search(r'<p class="youtube">(.*?)</p>', shown, re.S)
    assert note, shown[-2000:]
    # Its words, then the video on a line of its own, named by its title alone (the owner's pick of 2026-12-04).
    assert note.group(1).startswith("Audio from YouTube · auto-chords works out the chords next<br><a")
    assert 'href="https://www.youtube.com/watch?v=XFkzRNyygfk"' in note.group(1)
    assert ">Creep ↗</a>" in note.group(1) and 'rel="noopener noreferrer"' in note.group(1)
    assert "Radiohead - Topic" not in note.group(1)


@in_chromium
def test_apostrophes_and_empty_results_in_a_real_browser(conn, cfg, tmp_path):
    add_song(conn, "Queen", "Don't Stop Me Now")
    oasis = add_song(conn, "Oasis", "Don’t Look Back in Anger")
    update_song(conn, oasis.id, status="found")
    add_song(conn, "Radiohead", "Creep")
    path = write_library_page(cfg.library_dir, page(conn, cfg))

    # A phone's keyboard types curly apostrophes; the titles may have either kind.
    for query, title in (("don’t stop", "Don't Stop Me Now"), ("don't look", "Don’t Look Back in Anger")):
        shown = listing(dump_dom(path, tmp_path, "#q=" + quote(query)))
        assert shown.count("<article") == 1, query
        assert title in shown

    # A match hidden by the status filter is offered, not reported missing.
    shown = listing(dump_dom(path, tmp_path, "#show=found&q=creep"))
    assert shown.count("<article") == 0
    assert "Show all 1 match" in shown and "caracole search" not in shown

    # The suggested command is quoted for a shell.
    shown = listing(dump_dom(path, tmp_path, "#q=" + quote("guns n' roses")))
    assert "caracole search 'guns n'\\'' roses'" in shown


@in_chromium
def test_the_commands_the_file_names_quote_each_word_so_no_shell_expands_it(conn, cfg, tmp_path):
    # bash and zsh expand ! even in double quotes ("event not found"): each word goes in single quotes, each '
    # written '\'', as the Select bar's command writes them.
    import html as html_module
    import shlex

    artist, title = "Rock'n Band", 'Wow!Wow $HOME `id` "x"'
    in_review(conn, artist, title)
    lost = add_song(conn, "It's", "$5! `ls` \"y\"")
    update_song(conn, lost.id, match_decision="not_found")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    shown = listing(dump_opened(path, tmp_path))  # the cards opened, under their lines
    codes = [html_module.unescape(c) for c in re.findall(r"<code>(.*?)</code>", shown, re.S)]
    review = [c for c in codes if c.startswith("caracole review --song")]
    assert review == ["caracole review --song 'It'\\''s - $5! `ls` \"y\"'",  # by artist
                      "caracole review --song 'Rock'\\''n Band - Wow!Wow $HOME `id` \"x\"'"]
    assert [shlex.split(c)[3] for c in review] == [lost.display, f"{artist} - {title}"]

    query = "It's $5! no such `song` \"z\""
    searched = listing(dump_dom(path, tmp_path, "#q=" + quote(query)))
    hint = [html_module.unescape(c) for c in re.findall(r"<code>(caracole search .*?)</code>", searched, re.S)]
    assert hint == ["caracole search 'It'\\''s $5! no such `song` \"z\"'"]
    assert shlex.split(hint[0]) == ["caracole", "search", query]


@in_chromium
def test_keys_show_with_their_source_and_filter_in_a_real_browser(conn, cfg, tmp_path):
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet_json(conn, cfg, soda, AM_F_C_G)
    creep = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, creep, "Words\n", raw={"tonality_name": "G"}, tab_id=2)
    add_song(conn, "Queen", "Don't Stop Me Now")
    path = write_library_page(cfg.library_dir, page(conn, cfg))

    dom = dump_dom(path, tmp_path)
    shown = listing(dom)
    assert "Key A minor (guessed from the chords)" in shown and "Key G major (from the tab)" in shown
    assert 'aria-label="A: 1 song"' in dom and 'aria-label="G: 1 song"' in dom  # the Filter panel's tonics

    shown = listing(dump_dom(path, tmp_path, "#key=" + quote("A minor")))
    assert shown.count("<article") == 1 and "De Música Ligera" in shown

    shown = listing(dump_dom(path, tmp_path, "#key=G&q=soda"))
    assert shown.count("<article") == 0 and "No songs in G major match" in shown
    assert "caracole search" not in shown  # the key hides it, not the library

    shown = listing(dump_dom(path, tmp_path, "#q=" + quote("a minor")))
    assert shown.count("<article") == 1 and "De Música Ligera" in shown


@in_chromium
def test_a_key_typed_in_the_search_box_finds_that_key_only_in_a_real_browser(conn, cfg, tmp_path):
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet_json(conn, cfg, soda, AM_F_C_G)
    keyed = {("Radiohead", "Paranoid Android"): "Em", ("Muse", "Hysteria"): "F#m",
             ("Daft Punk", "Get Lucky"): "Fm", ("Queen", "Bohemian Rhapsody"): "Bb"}
    for tab_id, ((artist, title), key) in enumerate(keyed.items(), start=2):
        keep_sheet_json(conn, cfg, add_song(conn, artist, title), "Words\n", raw={"tonality_name": key},
                        tab_id=tab_id)
    add_song(conn, "The Beatles", "I Am the Walrus")  # no key, "am" in its name
    path = write_library_page(cfg.library_dir, page(conn, cfg))

    def found(query):
        return sorted(titles_in(listing(dump_dom(path, tmp_path, "#q=" + quote(query)))))

    # Paranoid Android is in a minor key and has an "a" in its name: still not A minor.
    assert found("a minor") == found("A Minor") == found("aminor") == ["De Música Ligera"]
    assert found("f# minor") == found("gb minor") == found("f#m") == found("F♯ minor") == ["Hysteria"]
    assert found("f minor") == found("fm") == ["Get Lucky"]
    assert found("bb major") == found("a# major") == ["Bohemian Rhapsody"]
    assert found("e minor android") == ["Paranoid Android"] and found("e minor lucky") == []
    assert found("minor") == ["De Música Ligera", "Get Lucky", "Hysteria", "Paranoid Android"]
    # A key written as a chord is a word too: "am" finds A minor and the names with "am" in them.
    assert found("am") == ["De Música Ligera", "I Am the Walrus"]
    shown = listing(dump_dom(path, tmp_path, "#q=" + quote("c major")))
    assert "No songs match" in shown and "caracole search" not in shown  # the index has no keys


@in_chromium
def test_a_tonic_puts_the_spellings_of_its_key_together_in_a_real_browser(conn, cfg, tmp_path):
    keyed = {("Muse", "Hysteria"): "F#m", ("Radiohead", "Lucky"): "Gbm", ("Daft Punk", "Get Lucky"): "Fm",
             ("Queen", "Bohemian Rhapsody"): "Bb", ("Oasis", "Wonderwall"): "A#"}
    for tab_id, ((artist, title), key) in enumerate(keyed.items(), start=1):
        keep_sheet_json(conn, cfg, add_song(conn, artist, title), "Words\n", raw={"tonality_name": key},
                        tab_id=tab_id)
    path = write_library_page(cfg.library_dir, page(conn, cfg))

    dom = dump_dom(path, tmp_path)
    grid = re.search(r'<div class="tonics" id="tonics"[^>]*>(.*?)</div>', dom, re.S).group(1)
    tonics = re.findall(r'<button[^>]*aria-label="([^"]*)"[^>]*>([^<]*)</button>', grid)
    # In the circle's order, each as the library spells it, with how many songs are on it, in either spelling.
    assert [said for said, _ in tonics if "no songs" not in said] == ["F♯: 2 songs", "A♯: 2 songs", "F: 1 song"]
    assert [name for _, name in tonics] == ["C", "G", "D", "A", "E", "B", "F♯", "D♭", "A♭", "E♭", "A♯", "F"]
    # Each song keeps its own spelling.
    shown = listing(dom)
    assert "Key Gb minor (from the tab)" in shown and "Key F# minor (from the tab)" in shown

    for spelling in ("F# minor", "Gb minor"):  # an address with either spelling selects the key
        shown = listing(dump_dom(path, tmp_path, "#key=" + quote(spelling)))
        assert sorted(titles_in(shown)) == ["Hysteria", "Lucky"], spelling
    shown = listing(dump_dom(path, tmp_path, "#key=" + quote("F#") + "&q=lucky"))
    assert "No songs in F# major match" not in shown and shown.count("<article") == 2  # no such key: any


@in_chromium
def test_the_letter_strip_lists_the_artists_initials_once_there_are_many_songs(conn, cfg, tmp_path):
    for artist, title in (("The Beatles", "Yesterday"), ("Radiohead", "Creep"), ("Soda Stereo", "Música"),
                          ("宋冬野", "斑马，斑马")):
        add_song(conn, artist, title)
    few = write_library_page(cfg.library_dir, page(conn, cfg))
    assert re.search(r'<nav[^>]*id="jump"[^>]*hidden', dump_dom(few, tmp_path))  # four songs: scroll, no letters
    for n in range(36):
        add_song(conn, "Radiohead", f"Song {n}")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path)
    strip = re.search(r'<nav[^>]*id="jump"[^>]*>(.*?)</nav>', dom, re.S)
    assert strip and "hidden" not in strip.group(0)[:60], dom[-2000:]
    assert re.findall(r"<button[^>]*>([^<]+)</button>", strip.group(1)) == ["B", "R", "S"]
    shown = listing(dump_dom(path, tmp_path, "#sort=recent"))
    assert shown.count("<article") == 40
    assert re.search(r'<nav[^>]*id="jump"[^>]*hidden', dump_dom(path, tmp_path, "#sort=recent"))
    # A search that shows a few of them leaves the letters out too.
    assert re.search(r'<nav[^>]*id="jump"[^>]*hidden', dump_dom(path, tmp_path, "#q=creep"))


@in_chromium
def test_the_served_page_offers_a_fetch_for_wanted_songs(conn, cfg, tmp_path):
    from caracole.library_page import WebControls

    wanted = add_song(conn, "Radiohead", "Creep")
    busy = add_song(conn, "Oasis", "Wonderwall")
    found = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, found.id, status="found")
    held = add_song(conn, "Queen", "Bohemian Rhapsody")
    update_song(conn, held.id, review=True)
    controls = WebControls(csrf="tok", busy=frozenset({busy.id}), active=1, held=frozenset({held.id}))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    path = write_library_page(cfg.library_dir, html)
    shown = listing(dump_dom(path, tmp_path))
    forms = re.findall(r'<form[^>]*action="/fetch"[^>]*>(.*?)</form>', shown, re.S)
    assert len(forms) == 1
    assert f'name="song" value="{wanted.id}"' in forms[0] and 'name="csrf" value="tok"' in forms[0]
    assert 'aria-label="Fetch Creep by Radiohead"' in forms[0]
    # The song with a job queued says so instead, on a line of its own.
    assert "Fetching" in line_of(shown, "Wonderwall") and "/fetch" not in line_of(shown, "Wonderwall")
    # The song caracole fetch would refuse until it's reviewed says so instead of offering a fetch.
    held = line_of(shown, "Bohemian Rhapsody")
    assert re.search(r"<button[^>]*disabled[^>]*>Review first</button>", held) and "/fetch" not in held


@in_chromium
def test_the_served_page_offers_a_remove_on_every_line(conn, cfg, tmp_path):
    from caracole.library_page import WebControls

    wanted = add_song(conn, "Radiohead", "Creep")
    found = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, found.id, status="found")
    ignored = add_song(conn, "Queen", "Bohemian Rhapsody")
    update_song(conn, ignored.id, status="ignored")
    going = add_song(conn, "Oasis", "Wonderwall")
    controls = WebControls(csrf="tok", removing=frozenset({going.id}))
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW, controls=controls))
    dom = dump_opened(path, tmp_path)
    shown = listing(dom)
    forms = re.findall(r'<form[^>]*action="/remove"[^>]*>(.*?)</form>', shown, re.S)
    assert sorted(re.search(r'name="song" value="(\d+)"', f).group(1) for f in forms) == sorted(
        str(s.id) for s in (wanted, found, ignored))
    assert all('name="csrf" value="tok"' in f and 'title="Remove' in f for f in forms)  # an icon, named and titled
    assert 'aria-label="Remove Creep"' in shown
    going = line_with_card(dom, "Wonderwall")
    assert "Removing…" in going and "/remove" not in going
    assert "/fetch" not in going  # a fetch now would run before the removal and fetch for nothing
    # The page on disk has no server to remove anything.
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    assert "/remove" not in listing(dump_opened(path, tmp_path))  # its cards opened, made as they open


@in_chromium
def test_a_found_songs_menu_looks_it_up_again_served_and_never_on_the_file(conn, cfg, tmp_path):
    # Served, a song you have gets Fetch again and, when LaCuerda has a sheet of it, Use LaCuerda's sheet: each a
    # POST /lookup of the song, as the lookup page sends it (tests/test_web_page_again.py drives them). A wanted
    # song has its Fetch now, an ignored one neither, one being removed nothing; the file, which can ask nothing,
    # never has them.
    from caracole.library_page import WebControls
    from caracole.overrides import LaCuerdaPick

    found = add_song(conn, "Estopa", "Como Camarón")
    plain = add_song(conn, "Radiohead", "Creep")
    for s in (found, plain):
        update_song(conn, s.id, status="found")
        put(cfg, s, "sheet.pdf")
    wanted = add_song(conn, "Andrés Calamaro", "Flaca")
    ignored = add_song(conn, "Mecano", "Hijo de la Luna")
    update_song(conn, ignored.id, status="ignored")
    going = add_song(conn, "Oasis", "Wonderwall")
    update_song(conn, going.id, status="found")
    picks = Overrides(lacuerda={s.key: LaCuerdaPick(a, b) for s, a, b in (
        (found, "estopa", "como_camaron"), (wanted, "andres_calamaro", "flaca"), (ignored, "mecano", "hijo"),
        (going, "oasis", "wonderwall"))})
    controls = WebControls(csrf="tok", removing=frozenset({going.id}))
    dom = dump_opened(write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, picks, NOW, controls=controls)), tmp_path)
    forms = {title: re.findall(r'<form[^>]*class="again"[^>]*action="/lookup"[^>]*>(.*?)</form>',
                               cards.card_of(dom, title), re.S)
             for title in ("Como Camarón", "Creep", "Flaca", "Hijo de la Luna", "Wonderwall")}
    camaron = forms["Como Camarón"]
    # Fetch again an icon in the foot (named and titled); Use LaCuerda's sheet a row of the sheet's drawer, made as
    # the drawer opens (the card pass of 2026-12-01), below.
    assert len(camaron) == 1 and 'title="Fetch again"' in camaron[0]
    assert all('name="csrf" value="tok"' in f and f'name="song" value="{found.id}"' in f for f in camaron)
    assert 'name="lacuerda"' not in camaron[0]
    assert 'aria-label="Fetch Como Camarón by Estopa again"' in camaron[0]
    assert len(forms["Creep"]) == 1 and "Fetch again" in forms["Creep"][0]  # LaCuerda has none of it that we know
    assert forms["Flaca"] == []  # a wanted song: its LaCuerda sheet a tile of its own, its drawer's row
    assert '<div class="tile tile-lacuerda">' in cards.card_of(dom, "Flaca"), cards.card_of(dom, "Flaca")
    from test_library_card import KIT

    drawn = with_script(build_library_page(conn, cfg, picks, NOW, controls=controls), "(() => {\n" + KIT + """
const rowOf = (title, kind) => { const card = openCard(title);
  cardOf(card).querySelector(".tile-" + kind + " > button.tile-more").click();
  const row = cardOf(card).querySelector(".vrow.lc-extra");
  return row && { ver: text(row.querySelector(".ver")), form: row.querySelector("form").outerHTML }; };
note("rows", { camaron: rowOf("Como Camarón", "sheet"), flaca: rowOf("Flaca", "lacuerda") });
})();""")
    rows = attribute_of(dump_dom(write_library_page(cfg.library_dir, drawn), tmp_path), "data-rows")
    assert rows["camaron"]["ver"] == "LaCuerda · your pick", rows
    assert 'name="lacuerda" value="https://acordes.lacuerda.net/estopa/como_camaron"' in rows["camaron"]["form"]
    assert f'name="song" value="{found.id}"' in rows["camaron"]["form"]
    assert 'name="lacuerda" value="https://acordes.lacuerda.net/andres_calamaro/flaca"' in rows["flaca"]["form"]
    assert forms["Hijo de la Luna"] == [] and forms["Wonderwall"] == []
    # The page on disk has no server to look anything up.
    on_file = listing(dump_opened(write_library_page(cfg.library_dir, build_library_page(conn, cfg, picks, NOW)),
                                  tmp_path))  # its cards opened, made as they open
    assert "/lookup" not in on_file and "Fetch again" not in on_file and "LaCuerda's sheet" not in on_file


# Notes how a line's Removing… and a line's Fetching… look.
LOOKS = """
(() => {
  const look = (node) => {
    const style = getComputedStyle(node);
    return [style.color, style.fontWeight].join(" ");
  };
  const removing = document.querySelector("#list .line-busy");
  const fetching = document.querySelector("#list .progress");
  document.body.setAttribute("data-removing", removing ? look(removing) : "none");
  document.body.setAttribute("data-fetching", fetching ? look(fetching) : "none");
})();
"""


@in_chromium
def test_a_lines_removing_looks_like_its_fetching_line(conn, cfg, tmp_path):
    # Removing…, where a line's button was, and a request's line under another are both "something runs": one look.
    from caracole.library_page import WebControls

    fetching = add_song(conn, "Oasis", "Wonderwall")
    going = add_song(conn, "The Beatles", "Yesterday")
    controls = WebControls(csrf="tok", busy=frozenset({fetching.id}), active=2, removing=frozenset({going.id}))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(html, LOOKS)), tmp_path)
    removing = re.search(r'<body[^>]*data-removing="([^"]*)"', dom).group(1)
    line = re.search(r'<body[^>]*data-fetching="([^"]*)"', dom).group(1)
    assert removing != "none" and line != "none", dom[-1500:]
    *color, weight = removing.split(" ")
    assert color == line.split(" ")[:-1] and int(weight) >= 600


def with_script(html: str, script: str) -> str:
    """The page with a test's script after its own, allowed by its hash."""
    csp = csp_of(html)
    html = html.replace(csp, csp.replace("script-src ", f"script-src {sha(script)} "))
    return html.replace("</body>", f"<script>{script}</script>\n</body>")


# Clicks the A-Z strip's "R" and notes where the focus is then: the group of R's first artist.
JUMP = """
(() => {
  const r = Array.from(document.querySelectorAll("#jump button")).find((b) => b.textContent === "R");
  r.click();
  const group = document.activeElement.closest("section.artist");
  document.body.setAttribute("data-focus", group ? group.dataset.artist : "none");
})();
"""


@in_chromium
def test_a_screen_reader_hears_each_artist_and_song_and_a_jump_moves_the_focus(conn, cfg, tmp_path):
    from caracole.library_page import WebControls

    add_song(conn, "The Beatles", "Yesterday")
    add_song(conn, "Radiohead", "Creep")
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    path = write_library_page(cfg.library_dir, with_script(html, JUMP))
    dom = dump_dom(path, tmp_path)
    shown = listing(dom)
    # Under the page's h1, each artist is a heading, each of their songs one under it; each button names its song.
    heads = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", shown, re.S)]
    assert heads == ["The Beatles · yours 1", "Radiohead · yours 1"] and titles_in(shown) == ["Yesterday", "Creep"]
    assert 'aria-label="Fetch Creep by Radiohead"' in shown
    assert 'aria-label="Fetch Yesterday by The Beatles"' in shown
    # After a jump, the next Tab goes on from the artist jumped to, not from the strip.
    assert re.search(r'<body[^>]*data-focus="radiohead"', dom), dom[-1500:]


@in_chromium
def test_the_written_pages_guitar_pro_links_name_their_song_in_their_download_attribute(conn, cfg, tmp_path):
    # The attribute alone: Chromium ignores it on a page opened as a file (docs/usage.md says so); served, the
    # header names the file (test_web_downloads.py).
    s = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, s, "sheet.pdf", "guitar-1.gp5", "guitar-2.ptb", "score-1.mscz", "score-1.pdf")
    script = """const saved = [];
// Each tile's drawer opened in turn, the sheet's, the Guitar Pro files' (put there by hand: from no site) and the
// scores': what each holds to download.
for (const kind of ["sheet", "guitar", "score"]) {
  drawerOf("斑马，斑马", kind);
  for (const a of cardOf(lineOf("斑马，斑马")).querySelectorAll(".drawer a[download]")) {
    saved.push([a.getAttribute("href").split("/").pop(), a.getAttribute("download")]);
  }
}
note("saved", saved);"""
    saved = {unquote(name): name_saved for name, name_saved in card_notes(conn, cfg, tmp_path, script, "saved",
                                                                            size=cards.IN_PLACE)}
    assert {name: saved[name] for name in ("guitar-1.gp5", "guitar-2.ptb", "score-1.mscz")} == {
        "guitar-1.gp5": "宋冬野 - 斑马，斑马.gp5", "guitar-2.ptb": "宋冬野 - 斑马，斑马 (2).ptb",
        "score-1.mscz": "宋冬野 - 斑马，斑马.mscz"}, saved
    # A PDF saves under its own name.
    assert saved["score-1.pdf"] == "" and saved["sheet.pdf"] == "", saved


@in_chromium
def test_from_a_file_an_artists_name_puts_them_in_the_box_and_searches_your_songs(conn, cfg, driven):
    # From a file, which can't search the sites, an artist's name does what it does served but for the sites: their
    # name in the box, searched as typing it would (ABBA's "Dancing Queen" too), a step of the browser's history. No
    # funnel, and no one-artist view.
    for artist, title in (("Queen", "Bohemian Rhapsody"), ("Queen", "Don't Stop Me Now"), ("ABBA", "Dancing Queen"),
                          ("Queens of the Stone Age", "No One Knows")):
        add_song(conn, artist, title)
    driven.open(write_library_page(cfg.library_dir, page(conn, cfg)).as_uri())
    n = driven.js("history.length")
    driven.click('#list section.artist[data-artist="queen"] h2 button.artist')
    assert driven.wait("document.getElementById('q').value === 'Queen'")
    assert driven.js("location.hash") == "#q=Queen" and driven.js("history.length") == n + 1
    assert {"Bohemian Rhapsody", "Don't Stop Me Now"} <= set(driven.js(SHOWN_TITLES))  # and what else "Queen" finds
    assert "Dancing Queen" in driven.js(SHOWN_TITLES)
    assert driven.js("document.querySelector('#artist, .artist-only, .filter-mark, .artist-pair') === null")
    assert driven.js("document.activeElement.id") == "q"
    driven.js("history.back()")  # the step before the search
    assert driven.wait("document.getElementById('q').value === ''")
    assert driven.wait(f"{SHOWN_TITLES}.length === 4"), driven.js(SHOWN_TITLES)


@in_chromium
def test_an_artist_named_with_no_letter_or_digit_is_found_by_their_name_typed_or_pressed(conn, cfg, driven):
    # "!!!" (a band), "🎸🎸": every word of the query trims to nothing, so it is matched as typed (folded, trimmed)
    # against the artist and the title as written; a query of spaces alone is still the whole list.
    for artist, title in (("!!!", "Heart of Hearts"), ("🎸🎸", "Strum"), ("Muse", "Hysteria"), ("Blur", "Song 2")):
        add_song(conn, artist, title)
    driven.open(write_library_page(cfg.library_dir, page(conn, cfg)).as_uri())
    assert driven.wait(f"{SHOWN_TITLES}.length === 4")
    driven.js("""[...document.querySelectorAll('#list button')]
      .find((b) => b.textContent.trim() === '!!!').click()""")
    assert driven.wait("document.getElementById('q').value === '!!!'")
    assert driven.wait(f"{SHOWN_TITLES}.join() === 'Heart of Hearts'"), driven.js(SHOWN_TITLES)
    assert "1 / 4" in driven.js("document.getElementById('count').textContent")
    for typed, titles in (("🎸🎸", ["Strum"]), (" !!! ", ["Heart of Hearts"]), ("   ", None)):
        driven.js("(() => { const q = document.getElementById('q'); q.value = ''; q.focus(); })()")
        driven.type(typed)
        if titles is None:  # spaces alone: every song, nothing counted
            assert driven.wait(f"{SHOWN_TITLES}.length === 4"), driven.js(SHOWN_TITLES)
            assert driven.js("document.getElementById('count').textContent") == ""
        else:
            assert driven.wait(f"{SHOWN_TITLES}.join() === {json.dumps(','.join(titles))}"), (typed,
                                                                                            driven.js(SHOWN_TITLES))
            assert "1 / 4" in driven.js("document.getElementById('count').textContent")


# What the page shows once its script ran: the titles, the box and the address.
SHOWN_NOW = """
document.body.setAttribute("data-now", JSON.stringify({
  titles: Array.from(document.querySelectorAll("#list article h3")).map((h) => h.textContent),
  q: document.getElementById("q").value, hash: location.hash,
  results: !document.getElementById("results").hidden}));
"""


@in_chromium
@pytest.mark.parametrize("address,q", [
    ("#by=Queen", "Queen"), ("#by=queen", "queen"), ("#by=%E5%AE%8B%E5%86%AC%E9%87%8E", "宋冬野"),
    ("#artist=queen", "Queen"), ("#artist=song-dong-ye", "宋冬野"),  # an address the one-artist view wrote once
])
def test_from_a_file_an_artist_a_sheet_links_to_is_searched_for_in_your_songs(conn, cfg, tmp_path, address, q):
    # A sheet viewer's artist line (#by= and their name), from a file and in the Android app's copy, which can't
    # search the sites: what the name over their songs does here, their name in the box, as typed; the address then
    # says it as the box writes it, in place of the link's.
    import html as html_module
    from urllib.parse import urlencode

    for artist, title in (("Queen", "Bohemian Rhapsody"), ("Queen", "Don't Stop Me Now"), ("ABBA", "Dancing Queen"),
                          ("Queens of the Stone Age", "No One Knows"), ("宋冬野", "斑马，斑马")):
        add_song(conn, artist, title)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), SHOWN_NOW))
    dom = dump_dom(path, tmp_path, address)
    now = json.loads(html_module.unescape(re.search(r'data-now="([^"]*)"', dom).group(1)))
    assert now["q"] == q and now["hash"] == "#" + urlencode({"q": q}) and now["results"] is False, now
    theirs = ["斑马，斑马"] if q == "宋冬野" else ["Bohemian Rhapsody", "Don't Stop Me Now"]
    assert set(theirs) <= set(now["titles"]), now


@in_chromium
def test_from_a_file_a_sheets_artist_opens_their_songs_and_back_returns_to_the_sheet(conn, cfg, driven):
    # The viewer and the library page as files, as the synced folder and the Android app's copy have them: the artist's
    # name under the title opens the library page searching your songs for them, as their name there does; Back is
    # the sheet again, where it was.
    from helpers.rendered import rendered_song

    song = rendered_song(conn, cfg, "Queen", "Bohemian Rhapsody")
    add_song(conn, "ABBA", "Dancing Queen")
    write_library_page(cfg.library_dir, page(conn, cfg))
    driven.open((song_dir(cfg.library_dir, song) / "sheet.html").as_uri() + "#t=2")
    assert driven.wait("document.documentElement.dataset.ready === '1'")
    driven.click(".head .artist a")
    assert driven.wait("location.pathname.endsWith('/index.html') && document.readyState === 'complete'")
    assert driven.wait("document.getElementById('q').value === 'Queen'")
    assert driven.wait(f"{SHOWN_TITLES}.includes('Bohemian Rhapsody')"), driven.js(SHOWN_TITLES)
    assert driven.js("location.hash") == "#q=Queen"
    assert driven.js("performance.getEntriesByType('resource').length") == 0  # nothing asked of anyone
    driven.js("history.back()")
    assert driven.wait("location.pathname.endsWith('/sheet.html') && document.documentElement.dataset.ready === '1'")
    assert driven.js("location.hash") == "#t=2"


@in_chromium
def test_from_a_file_an_artist_with_no_song_of_yours_is_searched_for_in_your_songs(conn, cfg, tmp_path):
    # Their songs gone from the library since the sheet was written: the songs the name finds, none here, and the line
    # that searches the sites, to run, as the box typed into says.
    import html as html_module

    add_song(conn, "Radiohead", "Creep")
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), SHOWN_NOW))
    dom = dump_dom(path, tmp_path, "#by=" + quote("Guns N' Roses", safe=""))
    now = json.loads(html_module.unescape(re.search(r'data-now="([^"]*)"', dom).group(1)))
    assert now == {"titles": [], "q": "Guns N' Roses", "hash": "#q=Guns+N%27+Roses", "results": False}
    assert "<code>caracole search 'Guns N'\\'' Roses'</code>" in html_module.unescape(listing(dom))


# Sheets for the progressions: in C, a verse vi IV I V, a bridge IV V I and an outro on one chord; the same
# verse read in A minor; a blues I IV V; and one with none.
PROGRESSIONS = {
    "pop": ("{title: Synthetic Song}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
            "{comment: Bridge}\n[F]e [G]f [C]g\n{comment: Outro}\n[C]end\n"),
    "minor": "{title: In A Minor}\n{key: Am}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n",
    "blues": "{title: Blues}\n{key: C}\n{comment: Verse}\n[C]a [F]b [G]c\n",
}


def progression_library(conn, cfg):
    """Four songs, three with progressions recorded as a render records them, and the page."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    for (artist, title), sheet in ((("Placeholder Band", "Synthetic Song"), "pop"),
                                   (("Another Band", "In A Minor"), "minor"), (("Third Band", "Blues"), "blues")):
        song = add_song(conn, artist, title)
        kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(PROGRESSIONS[sheet], None))
    add_song(conn, "Radiohead", "Creep")


def prog_line(dom: str) -> str:
    """The line that says which progression the list shows, as text."""
    import html as html_module

    found = re.search(r'<p class="prog-filter" id="prog"([^>]*)>(.*?)</p>', dom, re.S)
    assert found, dom[-2000:]
    return "" if "hidden" in found.group(1) else html_module.unescape(re.sub(r"<[^>]+>", "", found.group(2)))


@in_chromium
def test_the_address_shows_the_songs_with_a_progression_in_any_of_its_readings(conn, cfg, tmp_path):
    progression_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    assert prog_line(dump_dom(path, tmp_path)) == ""
    # The pop progression read in C major, and in A minor: both are it.
    dom = dump_dom(path, tmp_path, "#prog=" + quote("I V vi IV"))
    assert sorted(titles_in(listing(dom))) == ["In A Minor", "Synthetic Song"]
    assert prog_line(dom) == "Songs with I–V–vi–IV, the pop progression · Show all"
    dom = dump_dom(path, tmp_path, "#prog=" + quote("I IV V"))  # a progression named by its numerals
    assert sorted(titles_in(listing(dom))) == ["Blues", "Synthetic Song"] and prog_line(dom) == "Songs with I–IV–V · Show all"
    for typed in ("ii V I", "I ii V"):  # said by its name, which is its numerals
        dom = dump_dom(path, tmp_path, "#prog=" + quote(typed))
        assert "None of your songs play ii–V–I." in listing(dom) and prog_line(dom) == "Songs with ii–V–I · Show all"
    # An address typed by hand, in any rotation, repeat or spelling, is the progression it plays.
    for typed in ("vi IV I V", "vi–IV–I–V", "IV I V vi IV I V vi"):
        dom = dump_dom(path, tmp_path, "#prog=" + quote(typed))
        assert sorted(titles_in(listing(dom))) == ["In A Minor", "Synthetic Song"], typed
        assert prog_line(dom) == "Songs with I–V–vi–IV, the pop progression · Show all", typed
    dom = dump_dom(path, tmp_path, "#prog=" + quote("V I IV"))
    assert sorted(titles_in(listing(dom))) == ["Blues", "Synthetic Song"] and prog_line(dom) == "Songs with I–IV–V · Show all"
    # The search and the other filters go with it.
    dom = dump_dom(path, tmp_path, "#q=minor&prog=" + quote("I V vi IV"))
    assert titles_in(listing(dom)) == ["In A Minor"]


@in_chromium
def test_the_address_shows_the_songs_with_a_colour_and_says_why_a_colour_is_no_chip(conn, cfg, tmp_path):
    import html

    from caracole.viewer.colours import COLOURS, SHARES

    progression_library(conn, cfg)  # the pop sheet plays the axis loop twice, and the minor one once
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    names = {r.id: r.name for r in COLOURS}
    heard = {r.id: r.heard_as for r in COLOURS}
    dom = dump_dom(path, tmp_path, "#colour=axis")
    assert titles_in(listing(dom)) == ["Synthetic Song"]
    assert prog_line(dom) == f"Songs with {names['axis']} · {heard['axis']} · Show all"  # a chip: what it's heard as
    # The search goes with it.
    dom = dump_dom(path, tmp_path, "#q=minor&colour=axis")
    assert titles_in(listing(dom)) == []
    dom = dump_dom(path, tmp_path, "#q=synthetic&colour=axis")
    assert titles_in(listing(dom)) == ["Synthetic Song"]
    # A struck colour typed by hand: no song, and why, never an error.
    for typed in ("flat-seven", "flat-seven/borrowed"):
        dom = dump_dom(path, tmp_path, "#colour=" + quote(typed))
        assert titles_in(listing(dom)) == [], typed
        said = html.unescape(re.sub(r"<[^>]+>", "", listing(dom)))
        assert f"{names['flat-seven']} is no chip on this page: {SHARES['struck']['flat-seven']}." in said, said
        assert prog_line(dom) == f"Songs with {names['flat-seven']} · Show all"  # no chip: the list says why
    # With a filter on, no query: still why the colour is no chip, never the filters' words.
    dom = dump_dom(path, tmp_path, "#show=wanted&colour=flat-seven")
    said = html.unescape(re.sub(r"<[^>]+>", "", listing(dom)))
    assert f"{names['flat-seven']} is no chip on this page: {SHARES['struck']['flat-seven']}." in said, said
    dom = dump_dom(path, tmp_path, "#colour=lament")  # never checked on your songs
    assert "is no chip on this page: not checked on your songs." in html.unescape(listing(dom))
    dom = dump_dom(path, tmp_path, "#colour=" + quote("no such <colour>"))  # not a colour at all: every song
    assert len(titles_in(listing(dom))) == 4 and prog_line(dom) == ""


# Under a progression's or a colour's filter, each line names the parts that play it and its sheet tile opens there.
AXIS_LOOP = "[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
PART_SHEETS = {
    # Verse, Chorus 1, Chorus 3 the axis loop (the pop progression); Chorus 2 I–IV.
    "Axis Song": ("{title: T}\n{key: C}\n{comment: Verse}\n" + AXIS_LOOP + "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n"
                  "[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n{comment: Chorus}\n"
                  "[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n"),
    # Five parts of six on the axis loop, the Bridge on I–IV.
    "Five Parts": ("{title: T}\n{key: C}\n{comment: Verse}\n" + AXIS_LOOP + "{comment: Chorus}\n" + AXIS_LOOP +
                   "{comment: Verse}\n" + AXIS_LOOP + "{comment: Chorus}\n" + AXIS_LOOP +
                   "{comment: Bridge}\n[C]a [F]b [C]c [F]d\n{comment: Chorus}\n" + AXIS_LOOP),
    # Every part on it.
    "Every Part": "{title: T}\n{key: C}\n{comment: Verse}\n" + AXIS_LOOP + "{comment: Chorus}\n" + AXIS_LOOP,
    # A Verse on I–IV, the Chorus on the loop; the song has no sheet tile (no file).
    "No Tile": "{title: T}\n{key: C}\n{comment: Verse}\n[C]a [F]b [C]c [F]d\n{comment: Chorus}\n" + AXIS_LOOP,
}


def parts_library(conn, cfg, *, apart: Collection[str] = ()):
    """The songs of PART_SHEETS, each recorded as a render records it and with its sheet's page but No Tile; and one
    whose record an older caracole made (no ``at``); and the page. All by Part Band, or with ``apart`` each by an
    artist of its own those named in ``apart`` (a folded artist's line)."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    made = {}
    for title, sheet in PART_SHEETS.items():
        song = made[title] = add_song(conn, f"{title} Band" if title in apart else "Part Band", title)
        kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(sheet, "C major", "chords"))
        if title != "No Tile":
            put(cfg, song, "sheet.html")
    old = made["Older Record"] = add_song(conn, "Older Band" if "Older Record" in apart else "Part Band", "Older Record")
    record = sheet_progressions(PART_SHEETS["Axis Song"], "C major", "chords")
    kv_set_json(conn, f"{KV}{old.id}", {**record, "sections": [
        {k: v for k, v in s.items() if k not in ("at", "part")} for s in record["sections"]]})
    put(cfg, old, "sheet.html")
    return made


def parts_on_line(dom: str, title: str) -> str | None:
    """The parts the line headed ``title`` names (its ``p.line-parts``), or None."""
    import html as html_module

    found = re.search(r'<p class="line-parts"[^>]*>(.*?)</p>', line_of(listing(dom), title), re.S)
    return html_module.unescape(found.group(1)) if found else None


def sheet_button(dom: str, title: str) -> dict[str, str]:
    """The attributes of the line's sheet button (card.js plays' ``a.play[data-kind="sheet"]``)."""
    import html as html_module

    line = line_of(listing(dom), title)
    tag = re.search(r'<a [^>]*data-kind="sheet"[^>]*>', line)
    assert tag, line
    return {k: html_module.unescape(v) for k, v in re.findall(r'([\w-]+)="([^"]*)"', tag.group(0))}


@in_chromium
def test_under_a_colour_each_line_names_the_parts_that_play_it(conn, cfg, tmp_path):
    parts_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path, "#colour=axis")
    assert parts_on_line(dom, "Axis Song") == "Verse · Chorus 1 · Chorus 3"
    assert parts_on_line(dom, "Five Parts") == "Verse 1 · Chorus 1 +3"
    assert parts_on_line(dom, "Older Record") is None  # Review Focus 1: a record with no parts names none
    assert parts_on_line(dom, "No Tile") == "Chorus"  # Review Focus 5: no tile, its parts named all the same
    # A line that names parts is a lens-line (its parts' row on a phone, rows.css); one that names none is not.
    assert "lens-line" in line_of(listing(dom), "Axis Song").split(">", 1)[0]
    assert "lens-line" not in line_of(listing(dom), "Older Record").split(">", 1)[0]
    # The older record's tile opens as today.
    assert sheet_button(dom, "Older Record")["href"].endswith("sheet.html")
    assert sheet_button(dom, "Older Record")["aria-label"] == "Open the chords of Older Record"


@in_chromium
def test_the_lines_sheet_tile_opens_the_sheet_at_the_first_part_named(conn, cfg, tmp_path):
    parts_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path, "#colour=axis")
    button = sheet_button(dom, "Axis Song")
    assert button["href"].endswith("sheet.html#parts=0,1,3&lens=Axis")
    assert button["aria-label"] == button["title"] == "Open the sheet at Verse"
    assert sheet_button(dom, "Five Parts")["href"].endswith("sheet.html#parts=0,1,2,3,5&lens=Axis")
    # Under a progression, every item of the song that plays it, and the filter's own numerals as the lens.
    dom = dump_dom(path, tmp_path, "#prog=" + quote("I IV"))
    assert parts_on_line(dom, "Axis Song") == "Chorus 2"
    assert sheet_button(dom, "Axis Song")["href"].endswith("sheet.html#parts=2&lens=I%E2%80%93IV")
    assert sheet_button(dom, "Axis Song")["aria-label"] == "Open the sheet at Chorus 2"
    assert parts_on_line(dom, "No Tile") == "Verse"
    dom = dump_dom(path, tmp_path, "#prog=" + quote("I V vi IV"))
    assert parts_on_line(dom, "Axis Song") == "Verse · Chorus 1 · Chorus 3"
    assert sheet_button(dom, "Axis Song")["href"].endswith(
        "sheet.html#parts=0,1,3&lens=I%E2%80%93V%E2%80%93vi%E2%80%93IV")


@in_chromium
def test_every_part_says_so_and_a_like_or_no_filter_names_none(conn, cfg, tmp_path):
    made = parts_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path, "#colour=axis")
    assert parts_on_line(dom, "Every Part") == "Every part"
    # Every part marked is no mark: its tile opens the sheet as today.
    button = sheet_button(dom, "Every Part")
    assert button["href"].endswith("sheet.html") and button["aria-label"] == "Open the chords of Every Part"
    for fragment in ("", "#like=" + quote(made["Axis Song"].key)):
        dom = dump_dom(path, tmp_path, fragment)
        assert 'class="line-parts"' not in listing(dom), fragment
        assert sheet_button(dom, "Five Parts")["href"].endswith("sheet.html"), fragment


# Under #colour=axis: the Axis Song's line and tile, then the same after the line's Show all.
SHOW_ALL_PARTS = """
(() => {
  const line = () => Array.from(document.querySelectorAll("#list article")).find((a) =>
    a.querySelector("h3").textContent === "Axis Song");
  const seen = () => {
    const a = line().querySelector('a.play[data-kind="sheet"]');
    const p = line().querySelector(".line-parts");
    return {parts: p ? p.textContent : null, href: a.getAttribute("href"), label: a.getAttribute("aria-label"),
            title: a.title};
  };
  const before = seen();
  document.querySelector("#prog button").click();
  document.body.setAttribute("data-after", JSON.stringify({before, after: seen()}));
})();
"""


@in_chromium
def test_show_all_takes_the_parts_off_the_lines_and_the_tiles_address(conn, cfg, tmp_path):
    import html as html_module

    parts_library(conn, cfg)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), SHOW_ALL_PARTS))
    dom = dump_dom(path, tmp_path, "#colour=axis")
    seen = json.loads(html_module.unescape(re.search(r'data-after="([^"]*)"', dom).group(1)))
    assert seen["before"]["parts"] == "Verse · Chorus 1 · Chorus 3"
    assert seen["before"]["href"].endswith("sheet.html#parts=0,1,3&lens=Axis")
    assert seen["after"]["parts"] is None
    assert seen["after"]["href"].endswith("sheet.html") and "#" not in seen["after"]["href"]
    assert seen["after"]["label"] == seen["after"]["title"] == "Open the chords of Axis Song"


# Each line under #colour=axis that names its parts: the tops and bottoms of its title's row, its parts and its meta row
# (null where it takes no box of its own: empty, or from 720 px its cells in the line's one row), and its parts' dir.
PARTS_PLACE = """
(() => {
  const box = (n) => { const b = n.getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom)]; };
  const seen = Array.from(document.querySelectorAll("#list article.line")).filter((l) =>
    l.querySelector(":scope > .line-parts")).map((l) => {
      const meta = l.querySelector(":scope > .line-meta");
      return { name: l.querySelector("h3").textContent, title: box(l.querySelector(":scope > .line-title")),
        parts: box(l.querySelector(":scope > .line-parts")),
        meta: meta && meta.checkVisibility() && getComputedStyle(meta).display !== "contents" ? box(meta) : null,
        dir: l.querySelector(":scope > .line-parts").dir };
    });
  document.body.setAttribute("data-place", JSON.stringify(seen));
})();
"""


@in_chromium
@pytest.mark.parametrize("size", ["390,844", "1280,900"])
def test_a_lines_parts_sit_right_under_its_title_above_its_meta_row(conn, cfg, tmp_path, size):
    import html as html_module

    parts_library(conn, cfg)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), PARTS_PLACE))
    phone = size.startswith("390")
    dom = dump_dom(path, tmp_path, "#colour=axis", size=size, touch=phone)
    seen = json.loads(html_module.unescape(re.search(r'data-place="([^"]*)"', dom).group(1)))
    assert len(seen) == 4, seen  # Axis Song, Five Parts, Every Part, No Tile
    if phone:  # a wanted song's badge makes a meta row on a phone: the parts above it
        assert any(line["meta"] for line in seen), seen
    for line in seen:
        assert line["dir"] == "auto", line  # a right-to-left heading reads right beside " · "
        assert line["title"][1] <= line["parts"][0], line  # the title's row, then its parts
        if line["meta"]:
            assert line["parts"][1] <= line["meta"][0], line  # then the artist and badges' row


# Each line under the filter that names its parts: its title's (h3) box, its parts' box, the line's box, the section
# it is in (band, folded or flat), and its grid: the columns it has against those its template names (an area a
# template lacks makes columns of its own).
PARTS_GRID = """
(() => {
  const box = (n) => { const b = n.getBoundingClientRect();
    return {left: Math.round(b.left), right: Math.round(b.right), top: Math.round(b.top), bottom: Math.round(b.bottom)}; };
  const seen = Array.from(document.querySelectorAll("#list article.line")).filter((l) =>
    l.querySelector(":scope > .line-parts") && l.checkVisibility()).map((l) => {
      const css = getComputedStyle(l), section = l.closest("section");
      const areas = (css.gridTemplateAreas.match(/"[^"]*"/) || ['""'])[0].replace(/"/g, "").trim().split(/\\s+/);
      return { name: l.querySelector("h3").textContent, h3: box(l.querySelector("h3")),
        parts: box(l.querySelector(":scope > .line-parts")), line: box(l),
        kind: section.classList.contains("flat") ? "flat" : section.classList.contains("folded") ? "folded" : "band",
        columns: css.gridTemplateColumns.split(" ").length, named: areas.length,
        plays: l.querySelector(".line-plays") ? box(l.querySelector(".line-plays")) : null,
        under: l.classList.contains("plays-under") };
    });
  document.body.setAttribute("data-grid", JSON.stringify(seen));
})();
"""


def parts_grid(cfg, tmp_path, html: str, fragment: str, size: str, *, line_height: str | None = None) -> list[dict]:
    """PARTS_GRID's lines of the page ``html`` opened at ``fragment``, at ``size``; with ``line_height``, read once the
    page has placed its lines again at that root line height (the Android app's pinch: test_library_card_place.py)."""
    import html as html_module

    script = PARTS_GRID if line_height is None else (
        f"document.documentElement.style.setProperty('line-height', {json.dumps(line_height)});\n"
        f"setTimeout(() => {PARTS_GRID.strip().rstrip(';')}, 500);")
    path = write_library_page(cfg.library_dir, with_script(html, script))
    phone = size.startswith("390")
    dom = dump_dom(path, tmp_path, fragment, size=size, touch=phone)
    return json.loads(html_module.unescape(re.search(r'data-grid="([^"]*)"', dom).group(1)))


@in_chromium
@pytest.mark.parametrize("size", ["390,844", "800,900", "1280,900"])
@pytest.mark.parametrize("layout", ["band", "folded", "flat"])
def test_a_lines_parts_sit_in_a_row_of_their_own_under_its_title_in_every_layout(conn, cfg, tmp_path, layout, size):
    parts_library(conn, cfg, apart=PART_SHEETS if layout == "folded" else ())
    seen = parts_grid(cfg, tmp_path, page(conn, cfg), "#colour=axis" + ("&sort=title" if layout == "flat" else ""), size)
    assert len(seen) == 4 and {line["kind"] for line in seen} == {layout}, seen
    for line in seen:
        assert line["columns"] == line["named"], line  # no column the template doesn't name: the title keeps its width
        assert line["h3"]["bottom"] <= line["parts"]["top"], line  # under the title
        assert abs(line["parts"]["left"] - line["h3"]["left"]) <= 2, line  # left-aligned with it
        assert line["parts"]["right"] <= line["line"]["right"], line


@in_chromium
@pytest.mark.parametrize("size", ["760,900", "1000,900"])
def test_a_bands_line_whose_buttons_go_under_its_title_has_its_parts_between_the_two(conn, cfg, tmp_path, size):
    # From 720 to 1199 px a band's line whose play buttons don't fit beside its title puts them on a row under it
    # (.plays-under; here its six buttons, the text pinched to 200 %): its parts under its title still, then the
    # buttons' row.
    from test_library_card_place import OTHER_KINDS

    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    parts_library(conn, cfg)
    title = "A Title Long Enough That Its Six Buttons Wrap Beside It On A Laptop Of Middling Width"
    song = add_song(conn, "Part Band", title)
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(PART_SHEETS["Axis Song"], "C major", "chords"))
    put(cfg, song, "sheet.html", *OTHER_KINDS)
    seen = {line["name"]: line for line in parts_grid(cfg, tmp_path, page(conn, cfg), "#colour=axis", size,
                                                      line_height="32px")}
    line = seen[title]
    assert line["under"], line  # the case this is about
    assert line["columns"] == line["named"], line
    assert line["h3"]["bottom"] <= line["parts"]["top"] and line["parts"]["bottom"] <= line["plays"]["top"], line
    assert abs(line["parts"]["left"] - line["h3"]["left"]) <= 2, line


@in_chromium
@pytest.mark.parametrize("layout", ["folded", "flat"])
def test_beside_the_pane_a_folded_or_flat_line_whose_buttons_go_under_its_title_has_its_parts_between_the_two(
        conn, cfg, tmp_path, layout):
    # From 1200 px, beside the card's pane, a folded artist's or a flat list's line whose play buttons don't fit beside
    # its title puts them on a row under it (.plays-under; here its six buttons, the text pinched to 200 %): its parts
    # under its title still, then the buttons' row, never the parts under the buttons.
    from test_library_card_place import OTHER_KINDS

    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    parts_library(conn, cfg, apart=PART_SHEETS if layout == "folded" else ())
    title = "A Title Long Enough That Its Six Buttons Wrap Beside It Beside The Card's Pane"
    song = add_song(conn, "Lone Band" if layout == "folded" else "Part Band", title)
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(PART_SHEETS["Axis Song"], "C major", "chords"))
    put(cfg, song, "sheet.html", *OTHER_KINDS)
    fragment = "#colour=axis" + ("&sort=title" if layout == "flat" else "")
    seen = {line["name"]: line for line in parts_grid(cfg, tmp_path, page(conn, cfg), fragment, "1400,900",
                                                      line_height="32px")}
    line = seen[title]
    assert line["kind"] == layout and line["under"], line  # the case this is about
    assert line["columns"] == line["named"], line
    assert line["h3"]["bottom"] <= line["parts"]["top"] and line["parts"]["bottom"] <= line["plays"]["top"], line
    assert abs(line["parts"]["left"] - line["h3"]["left"]) <= 2, line


@in_chromium
def test_on_a_phone_a_folded_lens_line_is_no_taller_than_a_bands(conn, cfg, tmp_path):
    # Axis Song by an artist of its own (folded: its artist, its title, then its parts), the rest in the band (its
    # title, its parts, and No Tile's wanted badge on a meta row). A band's line grows by its parts' row (62 to 80 px);
    # a folded line's least height on a touch screen (--fold-h, 64 px) already holds its three rows.
    parts_library(conn, cfg, apart={"Axis Song"})
    seen = {line["name"]: line for line in parts_grid(cfg, tmp_path, page(conn, cfg), "#colour=axis", "390,844")}
    folded, band = seen["Axis Song"], seen["No Tile"]
    assert (folded["kind"], band["kind"]) == ("folded", "band"), seen
    tall = {k: v["line"]["bottom"] - v["line"]["top"] for k, v in (("folded", folded), ("band", band))}
    assert 64 <= tall["folded"] <= tall["band"], tall
    assert folded["parts"]["bottom"] <= folded["line"]["bottom"], folded  # its parts inside it, on a row of their own


@in_chromium
@pytest.mark.parametrize("dark", [False, True])
def test_the_cards_band_fits_a_touch_phone(conn, cfg, tmp_path, dark):
    from helpers.targets import ARTIST_NAMES, UNFOLD, noted, noting, small_targets, weak_edges

    parts_library(conn, cfg)
    script = (UNFOLD + noting("data-short", small_targets(ARTIST_NAMES)) + noting("data-weak", weak_edges("#q"))
              + noting("data-wide", "[document.documentElement.scrollWidth, innerWidth]"))
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), script))
    media = {"prefers-color-scheme": "dark"} if dark else None
    dom = dump_dom(path, tmp_path, "#colour=axis", size="390,844", touch=True, media=media)
    assert 'class="band"' in listing(dom) and 'class="part sm"' in listing(dom)  # unfolded, its chips measured
    short, weak = noted(dom, "data-short"), noted(dom, "data-weak")
    assert short == [] and weak == [], (short, weak)
    wide, page_width = noted(dom, "data-wide")
    assert wide <= page_width


# Shows a progression from a song's "⋯", then every song again with the line's Show all.
PROG_CLICK = """
(() => {""" + cards.KIT + """
  const line = Array.from(document.querySelectorAll("#list article")).find((a) =>
    a.querySelector("h3").textContent === "Synthetic Song");
  const card = openCardOf(line);
  const go = Array.from(card.querySelectorAll(".harmony button.prog")).map((b) => b.textContent);
  card.querySelector(".harmony button.prog").click();
  const titles = () => Array.from(document.querySelectorAll("#list article h3")).map((h) => h.textContent).sort();
  const after = {buttons: go, titles: titles(), hash: location.hash, line: document.getElementById("prog").textContent};
  document.querySelector("#prog button").click();
  after.cleared = titles().length;
  after.hidden = document.getElementById("prog").hidden;
  after.clearedHash = location.hash;
  document.body.setAttribute("data-after", JSON.stringify(after));
})();
"""


@in_chromium
def test_a_songs_progressions_show_the_songs_that_play_them_and_show_all_takes_that_off(conn, cfg, tmp_path):
    import html as html_module

    progression_library(conn, cfg)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), PROG_CLICK))
    dom = dump_dom(path, tmp_path)
    after = json.loads(html_module.unescape(re.search(r'data-after="([^"]*)"', dom).group(1)))
    assert after["buttons"] == ["vi–IV–I–V", "IV–V–I"]  # as the song plays them
    assert after["titles"] == ["In A Minor", "Synthetic Song"]
    assert "prog=I+V+vi+IV" in after["hash"] and after["line"].startswith("Songs with I–V–vi–IV")
    assert after["cleared"] == 4 and after["hidden"] is True and "prog=" not in after["clearedHash"]



@in_chromium
@pytest.mark.parametrize("dark", [False, True])
def test_the_progression_line_and_a_songs_progressions_fit_a_touch_phone(conn, cfg, tmp_path, dark):
    from helpers.targets import ARTIST_NAMES, UNFOLD, noted, noting, small_targets, weak_edges

    progression_library(conn, cfg)
    script = (UNFOLD + noting("data-short", small_targets(ARTIST_NAMES)) + noting("data-weak", weak_edges("#q"))
              + noting("data-wide", "[document.documentElement.scrollWidth, innerWidth]"))
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), script))
    media = {"prefers-color-scheme": "dark"} if dark else None
    dom = dump_dom(path, tmp_path, "#prog=" + quote("I V vi IV"), size="390,844", touch=True, media=media)
    assert prog_line(dom).startswith("Songs with I–V–vi–IV")
    assert 'class="harmony"' in listing(dom)  # a line's card, unfolded, is measured too
    short, weak = noted(dom, "data-short"), noted(dom, "data-weak")
    assert short == [] and weak == [], (short, weak)
    wide, page_width = noted(dom, "data-wide")
    assert wide <= page_width


# --- the picker: a song in review's candidates, in a real browser -------------------------------


@in_chromium
def test_the_file_shows_a_reviews_candidates_and_the_line_that_picks_one(conn, cfg, tmp_path):
    index_tabs(conn, (1, "radiohead", "creep", "chords"), (3, "radiohead", "creep", "tabs"))
    in_review(conn)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    card = line_with_card(dump_opened(path, tmp_path), "Crep")
    picker = re.search(r'<details class="picker">.*?</details>', card, re.S).group(0)
    assert re.search(r"<summary[^>]*>3 candidates</summary>", picker)
    names = re.findall(r'<span class="choice-name">([^<]*)</span>', picker)
    assert names == ["1. Radiohead – Creep", "2. Jeff Buckley – Creep", "3. Misc Musicals – Creep The Musical"]
    assert "artist spelled differently · score 89 · Chords ×1 · Tabs ×1" in picker
    assert 'href="https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-1"' in picker
    assert 'target="_blank"' in picker and 'rel="noopener noreferrer"' in picker
    assert picker.count('class="choice-link"') == 1  # the candidate the index no longer has links nowhere
    assert "<code>caracole review --song 'Radio Head - Crep'</code>" in picker
    assert "<form" not in card and "<input" not in card  # the file sends nothing


@in_chromium
def test_the_served_page_picks_a_candidate_with_a_form_in_place_of_review_first(conn, cfg, tmp_path):
    from caracole.library_page import WebControls

    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    s = in_review(conn)
    bare = add_song(conn, "Queen", "Bohemian Rhapsody")  # in review with no candidate to pick
    update_song(conn, bare.id, review=True)
    controls = WebControls(csrf='t"k', held=frozenset({s.id, bare.id}))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    dom = dump_opened(write_library_page(cfg.library_dir, html), tmp_path)
    card = line_with_card(dom, "Crep")
    assert "Review first" not in card and "/fetch" not in card
    # Its button opens the picker, under its "⋯", folded as "3 candidates".
    assert re.search(r'<div class="line-action"><button class="btn small line-pick"[^>]*>Pick the match</button>', card)
    assert re.search(r'<summary class="picker-open"[^>]*>3 candidates</summary>', cards.card_of(dom, "Crep"))
    form = re.search(r'<form[^>]*action="/review"[^>]*>(.*?)</form>', card, re.S)
    assert form and 'method="post"' in form.group(0)
    fields = form.group(1)
    assert 'name="csrf" value="t&quot;k"' in fields and f'name="song" value="{s.id}"' in fields
    assert 'name="shown" value="radiohead/creep jeff-buckley/creep misc-musicals/creep-the-musical"' in fields
    radios = re.findall(r'<input type="radio" name="pick" value="([^"]*)" required="">', fields)
    assert radios == ["radiohead/creep", "jeff-buckley/creep", "misc-musicals/creep-the-musical", "none",
                      "drop"]
    assert re.search(r"<fieldset[^>]*><legend>Which UG song is “Crep” by Radio Head\?</legend>", fields)
    assert re.search(r'<input type="checkbox" name="fetch" value="1" checked="">', fields)
    assert re.search(r'<button[^>]*type="submit"[^>]*>Pick</button>', fields)
    assert "None of these" in fields
    # A review with no candidate keeps its note and the button that says why it can't be fetched.
    plain = line_with_card(dom, "Bohemian Rhapsody")
    assert re.search(r"<button[^>]*disabled[^>]*>Review first</button>", plain) and "picker" not in plain


@in_chromium
def test_the_served_picker_offers_drop_the_review_and_a_review_with_no_candidates_has_its_button(conn, cfg, tmp_path):
    from caracole.library_page import WebControls

    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    s = in_review(conn)
    bare = add_song(conn, "Someone", "Nothing Close")  # in review with no candidate to pick
    update_song(conn, bare.id, match_decision="review", review=True)
    controls = WebControls(csrf="tok", held=frozenset({s.id, bare.id}))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    dom = dump_opened(write_library_page(cfg.library_dir, html), tmp_path)
    card = line_with_card(dom, "Crep")
    form = re.search(r'<form[^>]*action="/review"[^>]*>(.*?)</form>', card, re.S).group(1)
    assert 'value="drop"' in form and "Drop the review" in form and "No match. Stop asking." in form
    assert form.index('value="none"') < form.index('value="drop"')
    assert "None of these and Drop the review fetch nothing." in form
    bare_card = cards.card_of(dom, "Nothing Close")
    assert re.search(r'<form[^>]*class="drop-review"[^>]*action="/review"', bare_card)
    drop = re.search(r'<form[^>]*class="drop-review".*?</form>', bare_card, re.S).group(0)
    assert 'name="pick" value="drop"' in drop and 'name="shown" value=""' in drop
    assert f'name="song" value="{bare.id}"' in drop
    assert re.search(r'<button[^>]*title="No match. Stop asking."[^>]*>Drop the review</button>', drop)
    # Its name is the song's, and its hint a line a phone shows too, beside it.
    assert re.search(r'<button[^>]*aria-label="Drop the review of Nothing Close by Someone"[^>]*>Drop the review<', drop)
    assert re.search(r'<p class="hint">No match. Stop asking.</p>', drop)
    # It says what the page offers, and names no command: the phone, which serves the same card, has none.
    assert "caracole review" not in bare_card and "Drop the review below" in bare_card
    # While the song's removal counts down, no button.
    controls = WebControls(csrf="tok", removing=frozenset({bare.id}), held=frozenset({s.id, bare.id}))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    going = cards.card_of(dump_opened(write_library_page(cfg.library_dir, html), tmp_path), "Nothing Close")
    assert "drop-review" not in going and "Unsure of this match" in going
    assert "caracole review" not in going and "below" not in going
    # The same library opened as a file names the command, and sends nothing.
    on_file = dump_opened(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path)
    bare_file = cards.card_of(on_file, "Nothing Close")
    assert "caracole review --song 'Someone - Nothing Close' --drop" in bare_file
    assert "/review" not in bare_file and "<form" not in bare_file
    # Its read-only picker names the key that drops a review.
    picker = re.search(r'<details class="picker">.*?</details>', line_with_card(on_file, "Crep"), re.S).group(0)
    assert "<code>d</code> to drop the review" in picker


@in_chromium
def test_the_served_picker_of_a_song_being_fetched_is_read_only_until_its_request_ends(conn, cfg, tmp_path):
    # POST /review would refuse a pick while the song's request waits or runs: the card offers none.
    from caracole.library_page import WebControls

    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    s = in_review(conn)
    controls = WebControls(csrf="tok", busy=frozenset({s.id}), active=1, held=frozenset({s.id}))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    card = line_with_card(dump_opened(write_library_page(cfg.library_dir, html), tmp_path), "Crep")
    # The card's one form is its foot's Remove…: no pick, and no input but Remove's.
    assert re.findall(r'<form[^>]*action="([^"]*)"', card) == ["/remove"]
    picker = re.search(r'<details class="picker">.*?</details>', card, re.S).group(0)
    assert "<input" not in picker and "<input" not in card.replace(re.search(
        r'<form[^>]*action="/remove".*?</form>', card, re.S).group(0), "")
    choices = re.search(r'<ol class="choices"[^>]*>(.*?)</ol>', picker, re.S)
    assert choices and re.findall(r'<span class="choice-name">([^<]*)</span>', choices.group(1)) == [
        "1. Radiohead – Creep", "2. Jeff Buckley – Creep", "3. Misc Musicals – Creep The Musical"]
    assert '<p class="pick-hint">This song is being fetched. Pick once it ends.</p>' in picker
    assert "Fetching…" in card


@in_chromium
def test_the_served_picker_is_read_only_while_any_request_of_its_song_waits(conn, cfg, tmp_path):
    # POST /review refuses a pick while any request of the song waits or runs, not only a fetch: a pick
    # without Fetch it now, say, or an add. The card's line says how that request goes; the picker waits.
    from caracole.library_page import WebControls

    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    s = in_review(conn)
    job = {"id": 4, "display": "Radio Head - Crep", "songId": s.id, "state": "queued", "fetching": False,
           "line": {"tone": "queued", "text": "Queued behind 1 request…", "link": None, "details": None},
           "details": "jobs?job=4#job-4"}
    controls = WebControls(csrf="tok", active=2, held=frozenset({s.id}), jobs=(job,))
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    card = line_with_card(dump_opened(write_library_page(cfg.library_dir, html), tmp_path), "Crep")
    assert re.findall(r'<form[^>]*action="([^"]*)"', card) == ["/remove"]
    picker = re.search(r'<details class="picker">.*?</details>', card, re.S).group(0)
    assert "<input" not in picker
    assert '<p class="pick-hint">This song is being fetched. Pick once it ends.</p>' in picker
    assert card.index('class="progress"') < card.index('class="picker"')  # its line, above the picker


@in_chromium
def test_a_found_song_in_review_gets_the_picker_too(conn, cfg, tmp_path):
    # A sheet from elsewhere (LaCuerda, say) while its UG match waits for review: no Fetch now, but a pick.
    from caracole.library_page import WebControls

    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    s = in_review(conn)
    update_song(conn, s.id, status="found")
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", held=frozenset({s.id})))
    card = line_with_card(dump_opened(write_library_page(cfg.library_dir, html), tmp_path), "Crep")
    assert 'data-status="found"' in card and "/fetch" not in card
    form = re.search(r'<form[^>]*action="/review"[^>]*>(.*?)</form>', card, re.S)
    assert form and f'name="song" value="{s.id}"' in form.group(1)
    radios = re.findall(r'<input type="radio" name="pick" value="([^"]*)"', form.group(1))
    assert radios == ["radiohead/creep", "jeff-buckley/creep", "misc-musicals/creep-the-musical", "none",
                      "drop"]


# Opens the first picker from its line's "⋯", by its summary, as a click or Enter does, then notes where the focus
# went.
OPEN_PICKER = "(() => {" + cards.KIT + """
  const picker = openCardOf(document.querySelector("#list article.line")).querySelector("details.picker");
  picker.querySelector("summary").click();
  setTimeout(() => {
    const focus = document.activeElement;
    document.body.setAttribute("data-picker", JSON.stringify({
      open: picker.open,
      focus: focus ? (focus.name || "") + "=" + (focus.value || "") : "none",
      inPicker: picker.contains(focus),
      width: document.documentElement.scrollWidth, page: window.innerWidth,
    }));
  }, 50);
})();
"""


# --- where each file came from: the sites' icons ----------------------------------------------


def test_each_file_says_where_it_came_from_and_the_song_where_its_sheet_did(conn, cfg):
    from caracole.lacuerda_fetch import SHEET_DOCS

    ug = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, ug, "Words\n")
    gtp = upsert_version(conn, provider="gtptabs", tab_id="12", song_id=ug.id, slot="guitar", kind="guitar-pro",
                         rating=4, votes=0, version=1, label=None, url="https://gtptabs.com/tabs/r/creep.html",
                         raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=ug, version_id=gtp, name="guitar-1.gp5", data=b"gp5", rank=1)
    score = upsert_version(conn, provider="inbox", tab_id="score", song_id=ug.id, slot="guitar", kind="score",
                           rating=0, votes=0, version=1, label=None, url="", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=ug, version_id=score, name="score-1.mscz", data=b"ms", rank=1)
    put(cfg, ug, "sheet.pdf", "sheet.cho", "lyrics.txt", "lyrics.lrc", "info.json")
    spanish = add_song(conn, "Soda Stereo", "De Música Ligera")
    lc = upsert_version(conn, provider="lacuerda", tab_id="soda_stereo/de_musica_ligera", song_id=spanish.id,
                        slot="sheet", kind="acordes", rating=0, votes=0, version=1, label=None,
                        url="https://acordes.lacuerda.net/soda_stereo/de_musica_ligera.shtml", raw={}, now="x")
    for name in SHEET_DOCS:
        keep_file(conn, cfg.library_dir, song=spanish, version_id=lc, name=name, data=name.encode(), rank=1)
    auto = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, auto, "sheet (auto).txt", "sheet (auto).pdf")
    wanted = add_song(conn, "Oasis", "Wonderwall")

    songs = songs_of(page(conn, cfg))
    files = {f["name"]: f.get("source") for f in songs[ug.display]["files"]}
    assert files == {"sheet.pdf": "ug", "sheet.txt": "ug", "sheet.cho": "ug", "lyrics.txt": "lrclib",
                     "lyrics.lrc": "lrclib", "guitar-1.gp5": "gtptabs", "score-1.mscz": "inbox", "info.json": None}
    assert songs[ug.display]["source"] == "ug"
    assert songs[spanish.display]["source"] == "lacuerda"
    assert songs[auto.display]["source"] == "auto"
    assert {f["name"]: f["source"] for f in songs[auto.display]["files"]} == {
        "sheet (auto).pdf": "auto", "sheet (auto).txt": "auto"}
    assert songs[wanted.display]["source"] is None


def test_a_song_whose_first_link_is_its_viewer_shows_where_its_sheet_came_from(conn, cfg):
    # The viewer is a song's first link, so the song's mark (on its card and its row) is the
    # viewer's source: the sheet it was rendered from, never none.
    ug = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, ug, "Words\n")
    put(cfg, ug, "sheet.html", "sheet.pdf", "sheet.cho")
    auto = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, auto, "sheet (auto).txt", "sheet (auto).html", "sheet (auto).pdf")

    songs = songs_of(page(conn, cfg))
    files = {f["name"]: f.get("source") for f in songs[ug.display]["files"]}
    assert files["sheet.html"] == "ug"
    assert next(f for f in songs[ug.display]["files"] if f["primary"])["name"] == "sheet.html"
    assert songs[ug.display]["source"] == "ug"
    assert {f["name"]: f["source"] for f in songs[auto.display]["files"]}["sheet (auto).html"] == "auto"
    assert songs[auto.display]["source"] == "auto"


def test_links_to_other_sites_name_them(conn, cfg):
    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    song = songs_of(page(conn, cfg))[s.display]
    assert {link["label"]: link.get("source") for link in song["links"]} == {"Chordify": None, "YouTube": "youtube"}


def test_the_page_inlines_the_icons_kept_and_allows_images_from_data_alone(conn, cfg):
    from helpers.icon_files import png

    from caracole import icons

    icons.keep_icon(cfg.cache_dir, "ug", icons.sanitize(png(32)))
    html = page(conn, cfg)
    shown = data_of(html)["icons"]
    assert shown["ug"]["src"] == icons.icon_uri(cfg.cache_dir, "ug")
    assert shown["lacuerda"] == {"name": "LaCuerda", "letters": "LC"}  # its badge, until it has an icon
    assert shown["auto"]["glyph"] is True
    csp = csp_of(html)
    assert "img-src data:;" in csp + ";" and "default-src 'none'" in csp
    assert not re.search(r"data:image/png;base64,[A-Za-z0-9+/]", JSON_BLOCK.sub("", html))  # only in the data


def sourced_library(conn, cfg):
    """Creep's sheet from UG (whose icon is kept), De Música Ligera's from LaCuerda (no icon yet),
    斑马，斑马's from the audio model, each with its PDF, and Wonderwall wanted."""
    from helpers.icon_files import png

    from caracole import icons
    from caracole.lacuerda_fetch import SHEET_DOCS

    icons.keep_icon(cfg.cache_dir, "ug", icons.sanitize(png(32)))
    creep = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, creep, "Words\n", raw={"tonality_name": "G"})
    put(cfg, creep, "sheet.pdf", "lyrics.txt")
    update_song(conn, creep.id, status="found")
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    lc = upsert_version(conn, provider="lacuerda", tab_id="soda_stereo/de_musica_ligera", song_id=soda.id,
                        slot="sheet", kind="acordes", rating=0, votes=0, version=1, label=None,
                        url="https://acordes.lacuerda.net/soda_stereo/de_musica_ligera.shtml", raw={}, now="x")
    for name in SHEET_DOCS:
        data = AM_F_C_G.encode() if name.endswith(".txt") else json.dumps({"content": AM_F_C_G}).encode()
        keep_file(conn, cfg.library_dir, song=soda, version_id=lc, name=name, data=data, rank=1)
    put(cfg, soda, "sheet.pdf")
    update_song(conn, soda.id, status="found")
    auto = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, auto, "sheet (auto).txt", "sheet (auto).pdf")
    update_song(conn, auto.id, status="found")
    add_song(conn, "Oasis", "Wonderwall")
    return creep


# Notes each icon on the page: its source, its accessible name, and whether the image loaded.
MARKS = """
(() => {
  // The marks of where things came from: a card's sites' marks are its own (song_sites.py), and so are a line's
  // buttons' (test_library_plays.py), each tested on their own.
  const marks = Array.from(document.querySelectorAll("#list .source:not(.line-sites *):not(.play .source)")).map((m) => ({
    source: m.dataset.source, tag: m.tagName.toLowerCase(), text: m.textContent,
    name: m.getAttribute("alt") || m.getAttribute("aria-label"), role: m.getAttribute("role"),
    loaded: m.tagName === "IMG" ? m.complete && m.naturalWidth > 0 : null,
    link: m.closest("a") ? m.closest("a").textContent : null,
    where: m.closest(".tile-source") ? "tile" : m.closest("a") ? "link"
      : m.closest(".line-panel") ? "panel" : "line",
    width: m.getBoundingClientRect().width, font: parseFloat(getComputedStyle(m).fontSize),
    colour: getComputedStyle(m).color, text_colour: getComputedStyle(document.body).color,
  }));
  document.body.setAttribute("data-marks", JSON.stringify(marks));
})();
"""


@in_chromium
def test_opening_the_picker_takes_the_focus_to_its_first_candidate_and_fits_a_phone(conn, cfg, tmp_path):
    import html as html_module

    from caracole.library_page import WebControls

    in_review(conn, "Los Fabulosos Cadillacs y Los Auténticos Decadentes", "Matador (versión acústica en vivo)")
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    path = write_library_page(cfg.library_dir, with_script(html, OPEN_PICKER))
    dom = dump_dom(path, tmp_path, size="390,844")
    found = re.search(r'data-picker="([^"]*)"', dom)
    assert found, dom[-2000:]
    state = json.loads(html_module.unescape(found.group(1)))
    assert state["open"] and state["inPicker"] and state["focus"] == "pick=radiohead/creep", state
    assert state["width"] <= state["page"], state  # nothing wider than the phone


@in_chromium
def test_the_served_line_of_a_song_not_found_links_to_its_search_hits(conn, cfg, tmp_path):
    from caracole.library_page import WebControls

    lost = add_song(conn, "Radio Head", "Crep")
    update_song(conn, lost.id, match_decision="not_found")
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    dom = dump_opened(write_library_page(cfg.library_dir, html), tmp_path)
    card = line_with_card(dom, "Crep")
    assert re.search(rf'<a class="btn small" href="/review\?song={lost.id}"[^>]*>Look in the catalogue</a>',
                     cards.card_of(dom, "Crep"))
    assert "/fetch" in card  # its artist's UG page may have it: Fetch now still asks
    on_file = line_with_card(dump_opened(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path), "Crep")
    assert "/review" not in on_file
    # The file can't search: it names the line that lists the hits, numbered as --pick takes them.
    hint = re.search(r'<p class="pick-hint">(.*?)</p>', on_file, re.S)
    assert hint and "<code>caracole review --song 'Radio Head - Crep'</code>" in hint.group(1), on_file
    assert "lists what it finds, to pick one" in hint.group(1)


def marks_of(dom: str) -> list[dict]:
    import html as html_module

    found = re.search(r'data-marks="([^"]*)"', dom)
    assert found, dom[-2000:]
    return json.loads(html_module.unescape(found.group(1)))


@in_chromium
def test_each_file_shows_its_sites_icon_or_badge_in_a_real_browser(conn, cfg, tmp_path):
    from helpers.targets import UNFOLD

    sourced_library(conn, cfg)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), UNFOLD + MARKS))
    marks = marks_of(dump_dom(path, tmp_path, size=cards.IN_PLACE))  # every card open, under its line
    ug = [m for m in marks if m["source"] == "ug"]
    assert ug and all(m["tag"] == "img" and m["loaded"] and m["name"] == "from UG" for m in ug), ug
    # Under a song's chevron, each tile's marks say where what it holds came from ([UG] [LC], [LR]), and a link
    # elsewhere names its site.
    assert all(m["where"] in ("tile", "link") for m in marks), marks
    assert {m["where"] for m in ug} == {"tile"}, ug
    assert any(m["source"] == "lrclib" and m["where"] == "tile" for m in marks), marks
    lc = [m for m in marks if m["source"] == "lacuerda"]
    assert lc and all(m["tag"] == "span" and m["role"] == "img" and m["text"] == "LC" and
                      m["name"] == "from LaCuerda" for m in lc), lc
    assert any(m["source"] == "lrclib" and m["text"] == "LR" for m in marks)
    assert any(m["source"] == "auto" and m["text"] == "♪" and m["name"] == "from your own audio"
               for m in marks)
    assert any(m["source"] == "youtube" for m in marks)  # Wonderwall's search link
    # A site's icon is 16 px; its badge, there until the icon is in, is bigger, its letters
    # big enough to read and in the text's own colour.
    assert {m["width"] for m in ug} == {16}, ug
    badges = [m for m in marks if m["tag"] == "span"]
    assert badges and all(m["width"] >= 18 and m["font"] >= 10 for m in badges), badges
    assert all(m["colour"] == m["text_colour"] for m in badges if m["text"] in ("LC", "LR", "YT")), badges


# --- a song's title opens its sheet, as its line's button, the primary one, does ------------------------


def filed_library(conn, cfg):
    """Creep, found, with every kind of file; Wonderwall, found, its PDF alone; The Underworld, wanted and in
    review (two badges); Yesterday, wanted, with no file."""
    creep = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, creep, "Words\n", raw={"tonality_name": "G"})
    put(cfg, creep, "sheet.html", "sheet.pdf", "sheet.cho", "lyrics.txt", "lyrics.lrc", "guitar-1.gp5", "tab.txt",
        "info.json")
    update_song(conn, creep.id, status="found")
    wonderwall = add_song(conn, "Oasis", "Wonderwall")
    put(cfg, wonderwall, "sheet.pdf")
    update_song(conn, wonderwall.id, status="found")
    underworld = add_song(conn, "Epic", "The Underworld")
    update_song(conn, underworld.id, review=True)
    add_song(conn, "The Beatles", "Yesterday")
    return creep


def served_auto_sheet(conn, cfg):
    """斑马，斑马, wanted, with an auto sheet, on the page caracole serve serves."""
    from caracole.library_page import WebControls

    s = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, s, "sheet (auto).txt", "sheet (auto).html", "sheet (auto).pdf")
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    return write_library_page(cfg.library_dir, html)


AUTO_VIEWER = r'href="[^"]*/sheet%20%28auto%29\.html"'


def card_notes(conn, cfg, tmp_path, script: str, name: str, **dumped):
    """What ``script`` notes (test_library_card.py's KIT ``note(name, …)``), run on the file page after its own."""
    from test_library_card import KIT

    html = with_script(page(conn, cfg), "(() => {\n" + KIT + script + "\n})();")
    return attribute_of(dump_dom(write_library_page(cfg.library_dir, html), tmp_path, **dumped), "data-" + name)


def link_texts(html: str) -> list[str]:
    """The text of each button-like link (its label, before any mark of where it came from)."""
    return re.findall(r'<a class="btn[^"]*"[^>]*>([^<]*)', html)


def play_links(html: str) -> list[tuple[str, str]]:
    """A line's buttons of what it holds (card.js plays): each one's address and name."""
    found = re.search(r'<span class="line-plays">(.*?)</span></div>', html, re.S)
    return re.findall(r'<a class="play[^"]*" href="([^"]*)"[^>]*aria-label="([^"]*)"', found.group(1)) if found else []


@in_chromium
def test_a_songs_title_is_no_link_and_its_buttons_open_what_it_holds(conn, cfg, tmp_path):
    filed_library(conn, cfg)
    shown = listing(dump_dom(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path))
    # A button each, the viewer, else the PDF, first: the title opens no file (it opens the card), and the line has
    # no Open.
    creep = line_of(shown, "Creep")
    assert '<a class="line-title"' not in creep and re.search(r'<div class="line-title opens-card"><h3', creep), creep
    assert play_links(creep) == [
        ("Radiohead/Creep/sheet.html", "Open the chords of Creep, from UG"),
        ("Radiohead/Creep/guitar-1.gp5", "Download the Guitar Pro file of Creep"),
        ("Radiohead/Creep/tab.txt", "Open the tab of Creep")], creep
    assert re.search(r'<div class="line-action"></div>', creep), creep
    wonderwall = line_of(shown, "Wonderwall")
    assert play_links(wonderwall) == [("Oasis/Wonderwall/sheet.pdf", "Open the chords of Wonderwall")]
    assert "line-plays" not in line_of(shown, "Yesterday")  # no file: a title alone


@in_chromium
@pytest.mark.parametrize("fragment", ["", "#q=yesterday&all=1"])
def test_on_the_file_no_name_gets_a_song(conn, cfg, tmp_path, fragment):
    # A result's name does what its Get it does, which needs caracole serve: on the file, with no Get it, every
    # name is the title it was, plain or the link to the sheet, the sites' search (Enter) the line to run alone.
    filed_library(conn, cfg)
    dom = dump_dom(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path, fragment)
    assert re.search(r'<button[^>]*class="title-get', dom) is None
    assert re.search(r"<h3[^>]*>Yesterday</h3>", dom)  # its name alone, no button in it
    if fragment:
        assert 'id="found"' in dom and "caracole serve" in dom  # the line that searches the sites, to run


@in_chromium
def test_a_wanted_songs_auto_sheet_is_its_button_beside_fetch_now(conn, cfg, tmp_path):
    dom = dump_opened(served_auto_sheet(conn, cfg), tmp_path)
    line = line_with_card(dom, "斑马，斑马")
    # Fetch now is the line's one primary button, the download glyph; the auto sheet's button opens it, in its own
    # colour, and its tile leads the card.
    assert re.search(r'<div class="line-action"><form[^>]*action="/fetch"', line), line
    assert line.count("btn small primary line-fetch") == 1 and line.count("primary") == 1, line
    assert re.search(r'<a class="play play-sheet auto" ' + AUTO_VIEWER, line), line
    first = re.search(r'<div class="tile ([^"]*)"><a class="tile-open" ([^>]*)>', cards.card_of(dom, "斑马，斑马"))
    assert first and first.group(1).split() == ["tile-sheet", "auto"] and re.search(AUTO_VIEWER, first.group(2)), line


# The row renderer's title link, as another list uses it: a relative link, a site's, and one that isn't safe.
TITLE_ROWS = """
(() => {
  const list = document.createElement("div");
  list.className = "rows";
  list.id = "results";
  for (const [title, href] of [["Here", "Radiohead/Creep/sheet.html"], ["There", "https://example.org/creep"],
                               ["Nowhere", "javascript:alert(1)"], ["Plain", ""]]) {
    list.appendChild(window.caracole.resultRow({ title, href }));
  }
  document.body.appendChild(list);
})();
"""


@in_chromium
def test_a_result_rows_title_opens_what_its_href_says(conn, cfg, tmp_path):
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), TITLE_ROWS))
    results = re.search(r'<div class="rows" id="results">(.*?)</div>\s*</body>', dump_dom(path, tmp_path), re.S).group(1)
    here = re.search(r'<a class="title-link" ([^>]*)><h2 class="row-title"[^>]*>Here</h2>', results)
    assert here and 'href="Radiohead/Creep/sheet.html"' in here.group(1) and "target" not in here.group(1)
    there = re.search(r'<a class="title-link" ([^>]*)><h2 class="row-title"[^>]*>There</h2>', results)
    assert there and 'href="https://example.org/creep"' in there.group(1)
    assert 'target="_blank"' in there.group(1) and 'rel="noopener noreferrer"' in there.group(1)
    assert "javascript:" not in results and re.search(r'href="#"[^>]*><h2 class="row-title"[^>]*>Nowhere<', results)
    assert re.search(r'<article class="row" tabindex="-1"><h2 class="row-title"[^>]*>Plain</h2>', results), results


# --- a line opens its sheet from one button; its other files wait under its "⋯" ---------------------------


@in_chromium
def test_a_line_opens_each_thing_from_its_button_and_its_files_wait_under_its_chevron(conn, cfg, tmp_path):
    filed_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path)  # closed: read as it is
    opened = dump_opened(path, tmp_path)  # every card opened, made as it opens

    top = line_without_card(dom, "Creep")
    menu = cards.card_of(opened, "Creep")
    # A button each for its sheet, its Guitar Pro file, its tab: no other link on its line.
    assert [h for h, _ in play_links(top)] == ["Radiohead/Creep/sheet.html", "Radiohead/Creep/guitar-1.gp5",
                                               "Radiohead/Creep/tab.txt"]
    assert link_texts(top) == [], top
    # Every file of its folder under its chevron, closed (its card not made until it opens): its card's tiles open
    # them and their drawers download them (info.json no more). No Guitar Pro version of UG's: caracole picks none
    # there.
    assert re.search(r'<button class="line-more"[^>]*aria-expanded="false"', top)
    assert re.fullmatch(r'<div class="line-panel song-card" id="line-more-\d+" hidden(="")?></div>',
                        cards.card_of(dom, "Creep")), cards.card_of(dom, "Creep")
    hrefs = card_notes(conn, cfg, tmp_path, """const card = openCardOf(lineOf("Creep")), seen = new Set();
const look = () => { for (const a of card.querySelectorAll("a")) seen.add(a.getAttribute("href")); };
look();
for (const more of card.querySelectorAll("button.tile-more")) { more.click(); look(); }  // each tile's drawer in turn
note("hrefs", [...seen]);""", "hrefs", size=cards.IN_PLACE)
    reached = {unquote(h).rsplit("/", 1)[1] for h in hrefs if h.startswith("Radiohead/Creep/")}
    assert reached == {"sheet.html", "sheet.pdf", "sheet.txt", "sheet.cho", "lyrics.txt", "lyrics.lrc", "guitar-1.gp5",
                       "tab.txt"}, reached  # no info.json: the card pass of 2026-12-01
    assert re.findall(r'<span class="tile-name"[^>]*>([^<]*)</span>', menu) == [
        "Chords", "Guitar Pro", "Tab", "Lyrics"]
    assert '<p class="subhead">Files</p>' not in menu  # nothing left over
    # A sheet with no viewer opens its PDF, its tile too; nothing else to list.
    wonderwall = line_without_card(dom, "Wonderwall")
    assert [h for h, _ in play_links(wonderwall)] == ["Oasis/Wonderwall/sheet.pdf"]
    assert set(re.findall(r'<a [^>]*href="(Oasis/Wonderwall/[^"]*)"', cards.card_of(opened, "Wonderwall"))) == {
        "Oasis/Wonderwall/sheet.pdf"}
    # A song with no file has nothing to open.
    yesterday = line_with_card(opened, "Yesterday")
    assert "line-plays" not in yesterday and "tile" not in yesterday


@in_chromium
def test_a_lines_menu_lists_the_sheets_versions_apart_from_its_files(conn, cfg, tmp_path):
    # The PDFs caracole made of the sheet in other versions (Export PDF of this version) are the song's PDF exports:
    # its sheet tile's downloads, by their versions, after the sheet's own formats.
    from caracole.render import EXPORT_KV

    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet_json(conn, cfg, s, "Words\n", raw={"tonality_name": "E"})
    update_song(conn, s.id, status="found")
    put(cfg, s, "sheet.html", "sheet.pdf", "sheet (G Dorian, capo 0).pdf", "sheet (B Minor, capo 2).pdf")
    db.kv_set_json(conn, f"{EXPORT_KV}{s.id}", {
        "G Dorian, capo 0": {"pdf": "sheet (G Dorian, capo 0).pdf", "query": "t=0&mode=dorian"},
        "B Minor, capo 2": {"pdf": "sheet (B Minor, capo 2).pdf", "query": "t=4&capo=2"},
    })
    plain = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, plain, "Words\n", raw={"tonality_name": "G"}, tab_id=2)
    update_song(conn, plain.id, status="found")
    put(cfg, plain, "sheet.html", "sheet.pdf")
    dom = dump_opened(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path)

    soda = line_without_card(dom, "De Música Ligera")
    assert [h for h, _ in play_links(soda)] == ["Soda%20Stereo/De%20M%C3%BAsica%20Ligera/sheet.html"]
    drawers = card_notes(conn, cfg, tmp_path, 'note("files", ["De Música Ligera", "Creep"].map((title) => { '
                         'drawerOf(title, "sheet"); return noteDrawer(title).files; }));', "files",
                         size=cards.IN_PLACE)
    soda_files, creep_files = drawers
    assert [f["text"] for f in soda_files] == ["PDF", "Text", "PDF · B Minor, capo 2", "PDF · G Dorian, capo 0"]
    assert soda_files[3]["href"] == "Soda%20Stereo/De%20M%C3%BAsica%20Ligera/sheet%20%28G%20Dorian%2C%20capo%200%29.pdf"
    # A song with no export has none.
    assert [f["text"] for f in creep_files] == ["PDF", "Text"]


def wonderwall(conn, cfg, *, pages=("sheet.html", "version-39144.html")):
    """Wonderwall with four chords versions on UG, three kept (sheet_versions.py): 1064463 the one, as sheet.txt,
    39144 and 27596 beside it (``version-<tab>.txt``, ``.json``), and ``pages``, their viewer pages written."""
    from caracole.sheet_versions import version_names

    s = add_song(conn, "Oasis", "Wonderwall")
    update_song(conn, s.id, status="found")
    made = {}
    for tab, rating, votes, ver in (("1064463", 4.86, 408, 3), ("39144", 4.85, 12629, 1), ("27596", 4.7, 3000, 2),
                                    ("999", 4.0, 10, 4)):
        made[tab] = upsert_version(conn, provider="ug", tab_id=tab, song_id=s.id, slot="sheet", kind="chords",
                                   rating=rating, votes=votes, version=ver, label=None,
                                   url=f"https://tabs.ultimate-guitar.com/tab/oasis/wonderwall-chords-{tab}", raw={},
                                   now="x")
    keep_file(conn, cfg.library_dir, song=s, version_id=made["1064463"], name="sheet.txt", data=b"one", rank=1)
    for rank, tab in enumerate(("39144", "27596"), start=2):
        text, doc, _ = version_names(tab)
        keep_file(conn, cfg.library_dir, song=s, version_id=made[tab], name=text, data=tab.encode(), rank=rank)
        keep_file(conn, cfg.library_dir, song=s, version_id=made[tab], name=doc, data=b"{}", rank=rank)
    put(cfg, s, "sheet.pdf", *pages)
    return s


def test_a_songs_kept_versions_are_its_datas_in_rank_order_each_with_its_page(conn, cfg):
    from caracole.sheet_versions import version_names

    s = wonderwall(conn, cfg)
    plain = add_song(conn, "Radiohead", "Creep")
    keep_sheet_json(conn, cfg, plain, "Words\n", tab_id=5)
    cards = songs_of(page(conn, cfg))
    versions = cards[s.display]["versions"]
    assert versions["total"] == 4  # every chords version UG has: the list holds the kept ones alone
    listed = versions["list"]
    assert [v["tab"] for v in listed] == ["1064463", "39144", "27596"]
    assert [(v["number"], v["rating"], v["votes"], v["chosen"]) for v in listed] == [
        (3, 4.86, 408, True), (1, 4.85, 12629, False), (2, 4.7, 3000, False)]
    folder = "Oasis/Wonderwall/"
    # Each opens its viewer page, else its text while render hasn't written the page yet.
    assert [v["href"] for v in listed] == [folder + "sheet.html", folder + "version-39144.html",
                                           folder + quote(version_names("27596")[0])]
    assert {v["source"] for v in listed} == {"ug"}
    # The kept versions' files are no files of the line's own: they are under Sheet versions.
    assert not any(f["name"].startswith("version-") for f in cards[s.display]["files"])
    # A song with no version kept beside its sheet lists its sheet's alone, the one.
    assert [(v["tab"], v["chosen"]) for v in cards[plain.display]["versions"]["list"]] == [("5", True)]


def test_the_one_whose_text_and_page_are_gone_from_the_folder_opens_its_pdf(conn, cfg):
    # A device took sheet.txt away, and render never wrote sheet.html: the one opens what is left of it, its PDF,
    # as its title does, still marked the one.
    s = wonderwall(conn, cfg, pages=())
    (song_dir(cfg.library_dir, s) / "sheet.txt").unlink()
    card = songs_of(page(conn, cfg))[s.display]
    one = card["versions"]["list"][0]
    assert (one["tab"], one["chosen"], one["href"]) == ("1064463", True, "Oasis/Wonderwall/sheet.pdf")


UG_HOTEL = "https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-chords-"
LC_HOTEL = "https://acordes.lacuerda.net/eagles/hotel_california"


def hotel_california(conn, cfg, *, title="Hotel California", beside=(), lacuerda_sheet=False):
    """A song of the Eagles with 13 chords versions on UG, tabs 101 to 113 in rank order (rated 4.90 down, fewer votes
    each), 101 its sheet (``sheet.txt``, its viewer page and PDF in the folder) unless ``lacuerda_sheet`` keeps
    LaCuerda's there; ``beside``, the tabs kept beside it (``version-<tab>.txt``, ``.json``). The song, and each
    version's id by tab."""
    from caracole.sheet_versions import version_names

    s = add_song(conn, "Eagles", title)
    update_song(conn, s.id, status="found")
    ids = {}
    for n in range(13):
        tab = str(101 + n)
        ids[tab] = upsert_version(conn, provider="ug", tab_id=tab, song_id=s.id, slot="sheet", kind="chords",
                                  rating=round(4.9 - n / 20, 2), votes=1000 - 50 * n, version=n + 1, label=None,
                                  url=UG_HOTEL + tab, raw={}, now="x")
    if lacuerda_sheet:
        lc = lacuerda_version(conn, s, "eagles/hotel_california", LC_HOTEL + ".shtml", coverage=0.9)
        keep_file(conn, cfg.library_dir, song=s, version_id=lc, name="sheet.txt", data=b"lacuerda", rank=1)
    else:
        keep_file(conn, cfg.library_dir, song=s, version_id=ids["101"], name="sheet.txt", data=b"101", rank=1)
    for rank, tab in enumerate(beside, start=2):
        text, doc, _ = version_names(tab)
        keep_file(conn, cfg.library_dir, song=s, version_id=ids[tab], name=text, data=tab.encode(), rank=rank)
        keep_file(conn, cfg.library_dir, song=s, version_id=ids[tab], name=doc, data=b"{" + tab.encode() + b"}",
                  rank=rank)
    put(cfg, s, "sheet.html", "sheet.pdf")
    return s, ids


def test_versions_counts_ug_versions_for_a_song_with_none_kept(conn, cfg):
    # Every song with UG versions recorded has its versions, not only one with some kept beside its sheet: the one
    # (the sheet, when it is UG's), and the others counted, as many as a lookup may keep for Fetch them.
    s, _ = hotel_california(conn, cfg)
    elsewhere, _ = hotel_california(conn, cfg, title="Take It Easy", lacuerda_sheet=True)
    cards = songs_of(page(conn, cfg, Overrides(block=frozenset({113}))))
    versions = cards[s.display]["versions"]
    assert (versions["total"], versions["rest"], versions["keepMore"], versions["pinned"]) == (13, 11, 10, False)
    assert [(v["tab"], v["chosen"], v["href"], v["source"]) for v in versions["list"]] == [
        ("101", True, "Eagles/Hotel%20California/sheet.html", "ug")]
    # Its sheet LaCuerda's, no UG version is kept: every one but the blocked one is left to keep.
    versions = cards[elsewhere.display]["versions"]
    assert (versions["total"], versions["list"], versions["rest"], versions["keepMore"]) == (13, [], 12, 10)


def test_versions_counts_match_in_library(conn, cfg):
    # total: the versions UG still has; rest: those a keep may still keep (sheet_versions.may_keep), neither kept,
    # nor the one, nor gone, nor blocked, nor found unkeepable. A version an earlier match found is another song's.
    from caracole.sheet_versions import in_library, may_keep, note_unkeepable
    from caracole.versions import STALE, mark_gone, set_coverage

    s, ids = hotel_california(conn, cfg, beside=("102", "103"))
    set_coverage(conn, ids["101"], 0.95)
    set_coverage(conn, ids["102"], 0.5)
    mark_gone(conn, ids["103"])  # kept, and gone from UG since: still listed, never counted
    mark_gone(conn, ids["104"])
    conn.execute("UPDATE versions SET gone = ? WHERE id = ?", (STALE, ids["105"]))
    note_unkeepable(conn, s.id, "106")
    overrides = Overrides(block=frozenset({107}))
    versions = songs_of(page(conn, cfg, overrides))[s.display]["versions"]
    listed = in_library(conn, s.id, cfg.rank)
    assert versions["total"] == sum(not v.gone for v in listed) == 10
    assert versions["rest"] == len(may_keep(conn, s.id, listed, overrides.block)) == 6
    assert [(v["tab"], v["complete"], v["coverage"], v["gone"]) for v in versions["list"]] == [
        ("101", True, 0.95, False), ("102", False, 0.5, False), ("103", None, None, True)]


def test_keep_more_is_capped_by_the_lookup_budget(conn, cfg):
    from dataclasses import replace

    s, _ = hotel_california(conn, cfg)
    few = replace(cfg, providers={**cfg.providers, "ug": replace(cfg.provider("ug"), lookup_requests=2)})
    versions = songs_of(page(conn, few))[s.display]["versions"]
    assert (versions["rest"], versions["keepMore"]) == (12, 2)
    # Never more than are left to keep.
    versions = songs_of(page(conn, cfg, Overrides(block=frozenset(range(102, 113)))))[s.display]["versions"]
    assert (versions["rest"], versions["keepMore"]) == (1, 1)


def test_pinned_says_a_pin_chooses_the_sheet(conn, cfg):
    # As the viewer's (render.py): a [pin] of a chords version chooses the sheet, Back to caracole's pick takes it out.
    s, _ = hotel_california(conn, cfg)
    version(conn, s, 900, slot="guitar", kind="tabs")

    def pinned(*tabs):
        return songs_of(page(conn, cfg, Overrides(pin={s.key: tabs})))[s.display]["versions"]["pinned"]

    assert pinned() is False
    assert pinned(105) is True
    assert pinned(900) is False  # a text tab's pin chooses no sheet


def test_lacuerda_versions_best_first_and_the_sheet_marked(conn, cfg):
    # The LaCuerda sheets caracole met for the song and LaCuerda still has, the most of the lyrics first, each its
    # page; the one kept as the sheet says so.
    s = add_song(conn, "Estopa", "Como Camarón")
    update_song(conn, s.id, status="found")
    lc = "https://acordes.lacuerda.net/estopa/como_camaron"
    kept = lacuerda_version(conn, s, "estopa/como_camaron-2", lc + "-2.shtml", coverage=0.4)
    lacuerda_version(conn, s, "estopa/como_camaron", lc + ".shtml", coverage=0.6)
    lacuerda_version(conn, s, "estopa/como_camaron-3", lc + "-3.shtml")
    lacuerda_version(conn, s, "estopa/como_camaron-4", lc + "-4.shtml", coverage=0.9, gone=True)
    keep_file(conn, cfg.library_dir, song=s, version_id=kept, name="sheet.txt", data=b"sheet", rank=1)
    plain = add_song(conn, "Radiohead", "Creep")
    cards = songs_of(page(conn, cfg))
    assert cards[s.display]["lacuerdaVersions"] == [
        {"href": lc + ".shtml", "coverage": 0.6, "sheet": False},
        {"href": lc + "-2.shtml", "coverage": 0.4, "sheet": True},
        {"href": lc + "-3.shtml", "coverage": None, "sheet": False}]
    assert cards[plain.display]["lacuerdaVersions"] == []


def test_versions_is_null_without_ug_versions(conn, cfg):
    from caracole.versions import STALE

    plain = add_song(conn, "Radiohead", "Creep")
    tab_only = add_song(conn, "Radiohead", "Nude")
    version(conn, tab_only, 7, slot="guitar", kind="tabs")  # a text tab is no sheet's version
    stale = add_song(conn, "Radiohead", "Karma Police")
    conn.execute("UPDATE versions SET gone = ? WHERE id = ?", (STALE, version(conn, stale, 8)))
    cards = songs_of(page(conn, cfg))
    assert [cards[x.display]["versions"] for x in (plain, tab_only, stale)] == [None, None, None]


def test_an_auto_sheet_beside_a_human_one_is_in_the_data_of_its_own(conn, cfg):
    # The sheet tile's Auto chip: the auto sheet's viewer (else its PDF, else its text, as a title opens a sheet)
    # and its files, for a song whose human sheet is its sheet. An auto sheet alone is the sheet: none.
    s = add_song(conn, "Eagles", "Hotel California")
    put(cfg, s, "sheet.html", "sheet.pdf", "sheet.txt", "sheet (auto).html", "sheet (auto).pdf", "sheet (auto).txt",
        "sheet (auto).cho")
    no_viewer = add_song(conn, "Eagles", "Desperado")
    put(cfg, no_viewer, "sheet.txt", "sheet (auto).txt", "sheet (auto).pdf")
    alone = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, alone, "sheet (auto).html", "sheet (auto).pdf")
    human = add_song(conn, "Radiohead", "Creep")
    put(cfg, human, "sheet.pdf")
    cards = songs_of(page(conn, cfg))
    folder = "Eagles/Hotel%20California/"
    assert cards[s.display]["autoSheet"] == {
        "href": folder + "sheet%20%28auto%29.html",
        "files": [
            {"label": "PDF", "href": folder + "sheet%20%28auto%29.pdf",
             "download": "Eagles - Hotel California (auto).pdf"},
            {"label": "Text", "href": folder + "sheet%20%28auto%29.txt",
             "download": "Eagles - Hotel California (auto).txt"},
            {"label": "ChordPro", "href": folder + "sheet%20%28auto%29.cho",
             "download": "Eagles - Hotel California (auto).cho"}]}
    assert cards[no_viewer.display]["autoSheet"]["href"] == "Eagles/Desperado/sheet%20%28auto%29.pdf"
    assert cards[alone.display]["autoSheet"] is None and cards[human.display]["autoSheet"] is None
    # The song's files list them still, as before.
    assert "sheet (auto).pdf" in [f["name"] for f in cards[s.display]["files"]]


@in_chromium
def test_a_lines_menu_lists_its_kept_versions_each_opening_its_page_and_the_title_the_one(conn, cfg, tmp_path):
    from caracole.render import EXPORT_KV

    s = wonderwall(conn, cfg)
    put(cfg, s, "sheet (G Dorian, capo 0).pdf")
    db.kv_set_json(conn, f"{EXPORT_KV}{s.id}", {
        "G Dorian, capo 0": {"pdf": "sheet (G Dorian, capo 0).pdf", "query": "t=0&mode=dorian"}})
    drawer = card_notes(conn, cfg, tmp_path,
                        'drawerOf("Wonderwall", "sheet");\nnote("drawer", noteDrawer("Wonderwall", "ug"));', "drawer")
    assert [(r["ver"], r["stars"], r["acts"]) for r in drawer["rows"]] == [
        ("Ver 3", "★ 4.86 · 408", ["Default, in use"]), ("Ver 1", "★ 4.85 · 12.6k", []),
        ("Ver 2", "★ 4.70 · 3k", [])], drawer  # each row opens its version: no Open (the card pass of 2026-12-01)
    assert [r["open"] for r in drawer["rows"]] == ["Oasis/Wonderwall/sheet.html", "Oasis/Wonderwall/version-39144.html",
                                                   "Oasis/Wonderwall/version-27596.txt"]
    # The line's sheet button still opens the one, sheet.html, counting the three, and the export is the sheet's.
    dom = dump_opened(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path)
    line = line_without_card(dom, "Wonderwall")
    assert play_links(line)[0] == ("Oasis/Wonderwall/sheet.html",
                                   "Open the chords of Wonderwall, from UG, 3 versions"), line
    assert "PDF · G Dorian, capo 0" in [f["text"] for f in drawer["files"]]


@in_chromium
def test_a_song_whose_sheet_is_lacuerdas_names_it_the_one_over_its_kept_ug_versions(conn, cfg, tmp_path):
    from caracole.sheet_versions import version_names

    s = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, s.id, status="found")
    lc = upsert_version(conn, provider="lacuerda", tab_id="soda_stereo/de_musica_ligera-1", song_id=s.id,
                        slot="sheet", kind="acordes", rating=0, votes=0, version=1, label=None,
                        url="https://acordes.lacuerda.net/soda_stereo/de_musica_ligera.shtml", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=s, version_id=lc, name="sheet.txt", data=b"one", rank=1)
    ug = upsert_version(conn, provider="ug", tab_id="85053", song_id=s.id, slot="sheet", kind="chords",
                        rating=4.8, votes=90, version=2, label=None,
                        url="https://tabs.ultimate-guitar.com/tab/soda-stereo/de-musica-ligera-chords-85053", raw={},
                        now="x")
    keep_file(conn, cfg.library_dir, song=s, version_id=ug, name=version_names("85053")[0], data=b"ug", rank=2)
    put(cfg, s, "sheet.html", "version-85053.html")
    script = """const card = noteCard("De Música Ligera");
drawerOf("De Música Ligera", "sheet");
note("one", { from: card.tiles[0].from, ug: noteDrawer("De Música Ligera", "ug"),
  lc: noteDrawer("De Música Ligera", "lacuerda") });"""
    one = card_notes(conn, cfg, tmp_path, script, "one")
    assert one["from"] is None  # its mark says LaCuerda (the card pass of 2026-12-01)
    assert [(r["ver"], r["acts"]) for r in one["ug"]["rows"]] == [("Ver 2", [])]
    assert [(r["ver"], r["acts"]) for r in one["lc"]["rows"]] == [("LaCuerda", ["Default, in use"])]  # the sheet in use: "✓ Default"


@in_chromium
def test_on_a_phone_files_open_with_a_tap_the_title_opens_the_card_and_tab_goes_to_the_first_button(conn, cfg,
                                                                                                    tmp_path):
    from helpers.browser import Browser, BrowserError

    creep = filed_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    try:
        phone = Browser(tmp_path / "chrome", width=390, height=844, mobile=True)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    line = f'#list .line[data-id="{creep.id}"]'
    with phone:
        phone.open(path.as_uri())
        assert phone.wait(f"document.querySelector({json.dumps(line)}) !== null")
        q = f"document.querySelector({json.dumps(line)})"
        # A thumb's target: the line's row, which opens its card, each button on the line, and each file once the card
        # is open.
        assert phone.js(f"{q}.getBoundingClientRect().height") >= 44
        assert phone.js(f"Math.min(...Array.from({q}.querySelectorAll('.line-plays a')).map((a) => "  # its ::after's reach too
                        "Math.min(a.getBoundingClientRect().width, a.getBoundingClientRect().height) "
                        "- 2 * parseFloat(getComputedStyle(a, '::after').top)))") >= 44
        cards.press_at(phone, cards.blank_point(phone, line))  # its blank space opens the card
        cards.install(phone)
        card = f"document.querySelector('#' + cardOf({q}).id)"
        assert phone.wait(f"!{card}.hidden")
        # The nine files filed_library keeps, each reached from the card (its tiles, and each tile's drawer opened in
        # turn), each a thumb's target, as each tile's chevron is.
        reach = phone.js(f"""(() => {{ const c = {card}, seen = new Set(), heights = [];
          const look = () => {{ for (const a of c.querySelectorAll('a')) {{ seen.add(a.href);
            heights.push((a.matches('.drawer a.ver') ? a.closest('.vrow') : a).getBoundingClientRect().height); }} }};  // a row's name: its row
          look();
          for (const more of c.querySelectorAll('button.tile-more')) {{
            heights.push(more.getBoundingClientRect().height); more.click(); look(); }}
          c.querySelector('button.tile-more[aria-expanded="true"]').click();
          return [seen.size, heights]; }})()""")
        files, heights = reach
        assert files == 8 and min(heights) >= 44, (files, heights)  # no info.json (the card pass of 2026-12-01)
        # While the card is open its tiles are the way to the files: the line's buttons keep their room, unseen and
        # no Tab stop. A tap on the title folds the card as its blank space does; then, from the line, Tab goes to its
        # first button, its sheet's (the title is no stop of its own), and the sheet's button opens the viewer.
        assert not phone.js(f"{q}.querySelector('.line-plays a').checkVisibility({{visibilityProperty: true}})")
        phone.click(line + " .line-title h3")
        assert phone.wait(f"{card}.hidden")
        phone.js(f"{q}.focus()")
        phone.press("Tab")
        assert phone.js("document.activeElement.getAttribute('aria-label')") == (
            "Open the chords of Creep, from UG")
        phone.click(line + " .line-plays a")
        assert phone.wait("location.pathname.endsWith('/Radiohead/Creep/sheet.html')")


@in_chromium
def test_an_artists_name_is_a_button_that_searches_for_them(conn, cfg, tmp_path):
    filed_library(conn, cfg)
    add_song(conn, "Radiohead", "Karma Police")  # two songs: a band over them; Oasis's one, folded into its line
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    grouped = listing(dump_dom(path, tmp_path))
    head = re.search(r'<section class="artist cv" data-artist="radiohead"[^>]*><h2[^>]*>(.*?)</h2>', grouped, re.S)
    folded = re.search(r'<section class="artist folded" data-artist="oasis"[^>]*><h2[^>]*>(.*?)</h2>', grouped, re.S)
    flat = line_of(listing(dump_dom(path, tmp_path, "#sort=title")), "Creep")  # no group over it: its own
    # The name alone, in the band, on a line no band is over and on a folded line, as served: its title says what it
    # does, and nothing beside it filters. A folded group's heading, a screen reader's, names them with no button.
    button = ('<button class="artist artist-search{}" type="button" title="Search {}">'
              '<span class="artist-name">{}</span></button>')
    assert button.format("", "Radiohead", "Radiohead") in head.group(1), head.group(1)
    assert button.format(" line-by", "Radiohead", "Radiohead") in flat, flat
    assert folded.group(1).startswith('<span class="artist-name">Oasis</span>'), folded.group(1)
    assert "<button" not in folded.group(1), folded.group(1)
    wonderwall = line_of(grouped, "Wonderwall")
    assert button.format(" line-by", "Oasis", "Oasis") in wonderwall, wonderwall
    for shown in (head.group(1), flat, wonderwall):
        assert "filter-mark" not in shown and "artist-only" not in shown and "artist-pair" not in shown, shown


# --- touch and edges: a thumb's targets, and fields an eye can find ------------------------------------


def every_control(conn, cfg, *, served: bool = True) -> str:
    """The page caracole serve serves (``served``; else the file on disk), with a control of every kind:
    filed_library's songs (every file, a song in review, one with no file), a review's candidates to pick, a
    wanted song with an auto sheet, a songbook, the form to request a song, and the A-Z strip, which takes 40
    songs shown (``JUMP_FROM``)."""
    from caracole.library_page import WebControls
    from caracole.songbook import FILE_NAME, make_songbook

    filed_library(conn, cfg)
    index_tabs(conn, (1, "radiohead", "creep", "chords"), (3, "radiohead", "creep", "tabs"))
    in_review(conn)
    auto = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, auto, "sheet (auto).txt", "sheet (auto).html", "sheet (auto).pdf")
    for n in range(35):  # wanted, no file: last in the artists' order
        add_song(conn, "Zucchero", f"Song {n:02d}")
    # Songs of it without a sheet: served, its card offers to get them now.
    make_songbook(cfg.library_dir / FILE_NAME, "Campfire", ["Radiohead - Creep", "Oasis - Wonderwall",
                                                             "Zucchero - Song 00"])
    controls = WebControls(csrf="tok") if served else None
    return build_library_page(conn, cfg, Overrides(), NOW, controls=controls)


# On the file on disk, + New songbook: Select a song, name a songbook and make it: the bar then shows the command to
# run. On a phone the name field shows, unfolded under "Make songbook".
MAKE_FROM_DISK = """
document.querySelector(".new-book").click();
document.querySelector("#list .pick input").click();
document.querySelector(".pick-name").value = "Campfire 2";
document.querySelector(".pickbar-form button[type=submit]").click();
document.body.setAttribute("data-command", String(!document.querySelector(".pick-command").hidden));
"""


@in_chromium
def test_the_select_bar_of_the_file_on_disk_and_its_command_on_a_touch_phone(conn, cfg, tmp_path):
    from helpers.targets import ARTIST_NAMES, UNFOLD, noted, noting, small_targets, weak_edges

    # The search field is the search bar's, which another change redraws. While selecting, a line is one
    # target, its title and its artist's name no targets of their own.
    exempt = ".selecting [data-picker] .line-title, .selecting [data-picker] .artist, " + ARTIST_NAMES
    script = (UNFOLD + MAKE_FROM_DISK + noting("data-short", small_targets(exempt))
              + noting("data-weak", weak_edges("#q")))
    html = with_script(every_control(conn, cfg, served=False), script)
    dom = dump_dom(write_library_page(cfg.library_dir, html), tmp_path, size="390,844", touch=True)
    assert 'data-command="true"' in dom  # its Copy button is measured too
    short, weak = noted(dom, "data-short"), noted(dom, "data-weak")
    assert short == [] and weak == [], (short, weak)


# The heights of the compact controls, as a mouse gets them: icons alone (Filter, Sort, a card's foot) are a thumb's
# target at every pointer, the owner's picks 2.b and 3.a of 2026-12-01, and are no compact control.
COMPACT = """
(() => {
  const tall = (selector) => {
    const node = Array.from(document.querySelectorAll(selector)).find((n) => n.checkVisibility());
    return node ? Math.round(node.getBoundingClientRect().height) : null;
  };
  return { line: tall("#list .line-action .btn"), more: tall("#list .line-more"), artist: tall("#list button.artist"),
           file: tall("#list .line-panel .btn.small:not(.icon)"), letter: tall("#jump button") };
})()
"""


@in_chromium
def test_a_mouse_keeps_the_compact_controls(conn, cfg, tmp_path):
    from helpers.targets import UNFOLD, noted, noting

    html = with_script(every_control(conn, cfg), UNFOLD + noting("data-compact", COMPACT))
    # A laptop's window whose cards open under their lines, every one of them open.
    heights = noted(dump_dom(write_library_page(cfg.library_dir, html), tmp_path, size="1024,800"), "data-compact")
    assert all(h is not None and h < 44 for h in heights.values()), heights


# The songs' box's border against a field's, both as the browser draws them.
BORDERS = """
({ box: getComputedStyle(document.querySelector("#list .groups")).borderTopColor,
   field: getComputedStyle(document.querySelector(".request .f input")).borderTopColor })
"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
@in_chromium
def test_fields_menus_and_select_boxes_have_an_edge_of_three_to_one(conn, cfg, tmp_path, scheme):
    from helpers.targets import UNFOLD, noted, noting, weak_edges

    select = 'document.querySelector(".new-book").click();\n'  # Select: its boxes, and its bar's name and menu
    # The search field is the search bar's, which another change redraws.
    script = UNFOLD + select + noting("data-weak", weak_edges("#q")) + noting("data-borders", BORDERS)
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(every_control(conn, cfg), script)), tmp_path,
                   size="390,844", media={"prefers-color-scheme": scheme})
    weak = noted(dom, "data-weak")
    assert weak == [], weak
    borders = noted(dom, "data-borders")
    assert borders["box"] != borders["field"], borders  # the songs' box keeps its soft border: it is no control


def css_tokens(style: str, *, dark: bool) -> dict[str, str]:
    """The colours of a stylesheet's first :root, or of its first :root for dark mode."""
    light, _, rest = style.partition("@media (prefers-color-scheme: dark)")
    root = re.search(r":root\s*\{(.*?)\}", rest if dark else light, re.S)
    assert root, style[:500]
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})\b", root.group(1)))


def contrast(a: str, b: str) -> float:
    """WCAG's contrast ratio of two #rrggbb colours."""
    def luminance(colour: str) -> float:
        r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
        return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]

    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("dark", [False, True])
def test_a_faint_glyph_is_three_to_one_against_every_background(dark):
    # What a line holds is drawn in --faint, quieter than the text beside it, yet a graphic you can see (WCAG 1.4.11).
    from caracole.library_page import BASE_STYLE

    tokens = css_tokens(BASE_STYLE, dark=dark)
    for background in ("--bg", "--surface", "--raised"):
        assert contrast(tokens["--faint"], tokens[background]) >= 3, (background, tokens)
    assert contrast(tokens["--faint"], tokens["--surface"]) < contrast(tokens["--muted"], tokens["--surface"])


@pytest.mark.parametrize("dark", [False, True])
def test_a_controls_edge_is_three_to_one_against_every_background_a_box_keeps_its_soft_border(dark):
    from caracole.library_page import BASE_STYLE

    tokens = css_tokens(BASE_STYLE, dark=dark)
    for background in ("--bg", "--surface", "--raised"):
        assert contrast(tokens["--control-edge"], tokens[background]) >= 3, (background, tokens)
    assert contrast(tokens["--border"], tokens["--surface"]) < 3  # boxes and dividers: no control's edge


def row_of(shown: str, title: str) -> str:
    found = re.search(r'<article class="row"[^>]*>(?:(?!</article>).)*?' + re.escape(title) + r".*?</article>",
                      shown, re.S)
    assert found, shown[-2000:]
    return found.group(0)


@in_chromium
def test_a_line_shows_its_title_a_button_for_what_it_holds_its_key_and_main_action(conn, cfg, tmp_path):
    sourced_library(conn, cfg)
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path)  # closed: read as it is
    opened = dump_opened(path, tmp_path)  # every card opened, made as it opens
    shown = listing(dom)
    assert shown.count('<article class="line') == 4
    creep = line_with_card(dom, "Creep")
    top = line_without_card(dom, "Creep")
    # A button for its sheet, marked with where it came from; its lyrics none; found, it needs no badge.
    assert re.search(r'<h3[^>]*>Creep</h3>', top)
    assert play_links(top) == [("Radiohead/Creep/sheet.pdf", "Open the chords of Creep, from UG")]
    assert re.findall(r'class="source[^"]*"[^>]*data-source="([^"]*)"', top) == ["ug"]  # its button's mark alone
    assert 'class="badge' not in top and "line-sites" not in top
    assert "Key G major (from the tab)" in top
    assert re.search(r'<div class="line-action"></div>', creep), creep  # no Open: its button opens it
    # Which sites have it (song_sites.py), in its card: every site's mark at its foot's end, no heading, no ⋯.
    sites = re.search(r'<span class="foot-sites line-sites">(.*?)</span></div>', cards.card_of(opened, "Creep"))
    assert "foot-more" not in cards.card_of(opened, "Creep")
    assert sites and 'data-source="ug" data-state="have"' in sites.group(1), cards.card_of(opened, "Creep")
    # The rest waits behind a small button, closed: its card, empty and hidden, is made as it opens.
    more = re.search(r'<button class="line-more"[^>]*aria-expanded="false"[^>]*aria-controls="([^"]+)"', creep)
    assert more and re.search(rf'<div class="line-panel song-card" id="{more.group(1)}" hidden(="")?></div>', creep)
    assert ">More: Creep<" in creep and "Lyrics" in cards.card_of(opened, "Creep")
    soda = line_without_card(dom, "De Música Ligera")
    assert 'aria-label="from LaCuerda"' in cards.card_of(opened, "De Música Ligera")
    assert play_links(soda)[0][1] == "Open the chords of De Música Ligera, from LaCuerda"
    wonderwall = line_without_card(dom, "Wonderwall")
    assert ">Wanted<" in wonderwall and "line-action" in wonderwall and "Find the chords" in cards.card_of(
        opened, "Wonderwall")


# Measures the lines: each one's height, its artist's width and whole width, and how many lines its parts take (by
# their middles), the page's width and how far it scrolls sideways.
ROWS = """
(() => {
  const lines = Array.from(document.querySelectorAll("#list .line"));
  const box = (node) => node.getBoundingClientRect();
  const name = (l) => l.querySelector(".line-by .artist-name") || l.querySelector(".line-by");
  const rows = (l) => {
    const parts = l.querySelectorAll(".line-title h3, .line-by, .line-status > *, .line-key, .line-plays > *, " +
      ".line-sources > *, .line-action > *, .line-more");
    const middles = Array.from(parts).filter((p) => p.checkVisibility() && box(p).height > 0)
      .map((p) => box(p).top + box(p).height / 2).sort((a, b) => a - b);
    return middles.filter((m, i) => i === 0 || m - middles[i - 1] > 6).length;
  };
  document.body.setAttribute("data-layout", JSON.stringify({
    artists: lines.map((l) => (name(l) ? Math.round(box(name(l)).width) : null)),
    whole: lines.map((l) => (name(l) ? name(l).scrollWidth : null)),
    lines: lines.map(rows), heights: lines.map((l) => box(l).height),
    above: lines.map((l) => { const by = l.querySelector(".line-by"), h = l.querySelector("h3");
      return box(by).bottom <= box(h).top + 1; }),
    page: window.innerWidth, scroll: document.documentElement.scrollWidth,
  }));
})();
"""


def youtube_auto_sheet(conn, cfg):
    """Creep, whose auto sheet auto-chords made from the audio caracole took from YouTube."""
    from caracole.db import kv_set_json

    s = add_song(conn, "Radiohead", "Creep")
    audio = cfg.cache_dir / "youtube" / f"{s.id}-XFkzRNyygfk.m4a"
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"aac")
    mtime = audio.stat().st_mtime
    video = {"id": "XFkzRNyygfk", "title": "Creep", "channel": "Radiohead - Topic", "duration": 238.0,
             "url": "https://www.youtube.com/watch?v=XFkzRNyygfk"}
    kv_set_json(conn, f"youtube:{s.id}", {"video": video, "source": "search", "audio": str(audio)})
    v = upsert_version(conn, provider="auto", tab_id=str(s.id), song_id=s.id, slot="sheet", kind="auto", rating=0,
                       votes=0, version=1, label=None, url=video["url"],
                       raw={"audio": str(audio), "model": "btc", "lyrics": "plain", "youtube": video}, now="x")
    keep_file(conn, cfg.library_dir, song=s, version_id=v, name="sheet (auto).txt", data=b"A\nWords\n", rank=1)
    put(cfg, s, "sheet (auto).pdf")
    update_song(conn, s.id, status="found", match_decision="not_found", audio_path=str(audio), audio_mtime=mtime,
                autochords_mtime=mtime)
    return s


@in_chromium
def test_an_auto_sheet_from_youtube_audio_shows_where_it_came_from(conn, cfg, tmp_path, monkeypatch):
    from helpers.fake_ytdlp import route_on

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    youtube_auto_sheet(conn, on)
    bought = add_song(conn, "宋冬野", "斑马，斑马")  # a purchase's auto sheet beside it: the audio model's ♪
    put(on, bought, "sheet (auto).txt", "sheet (auto).pdf")
    update_song(conn, bought.id, status="found")
    html = page(conn, on)
    assert songs_of(html)["Radiohead - Creep"]["source"] == "youtube"
    dom = dump_opened(write_library_page(on.library_dir, html), tmp_path)

    line = line_with_card(dom, "Creep")
    top = line_without_card(dom, "Creep")
    # Its line's button is its auto sheet's, in the auto sheet's colour, marked with where it came from (YouTube),
    # its name saying it is an auto sheet, for a screen reader and as its tooltip: no badge. Which sites have it is
    # its card's (YouTube's among them, on its route).
    assert play_links(top) == [("Radiohead/Creep/sheet%20%28auto%29.pdf", "Open the auto chords of Creep, from YouTube")]
    assert re.search(r'<a class="play play-sheet auto" ', top), top
    assert re.findall(r'class="source[^"]*"[^>]*data-source="([^"]*)"', top) == ["youtube"], top
    assert 'class="badge' not in top
    sites = re.search(r'<span class="foot-sites line-sites">(.*?)</span></div>', cards.card_of(dom, "Creep"))
    assert sites and 'data-source="youtube" data-state="have"' in sites.group(1), line
    assert "YouTube: has it" in sites.group(1), line  # its words: its name, its hover's and its tap's
    # The video waits behind the line's chevron, with the rest of what a card said; its text says it came from there.
    note = re.search(r'<p class="youtube">(.*?)</p>', cards.card_of(dom, "Creep"), re.S)
    # "Auto sheet from YouTube", then the video on a line of its own, named by its title alone (no channel).
    assert note and note.group(1).startswith("Auto sheet from YouTube<br><a"), line
    assert 'href="https://www.youtube.com/watch?v=XFkzRNyygfk"' in note.group(1)
    assert ">Creep ↗</a>" in note.group(1) and "Radiohead - Topic" not in note.group(1)
    assert 'aria-label="from YouTube"' in cards.card_of(dom, "Creep")
    zebra = line_without_card(dom, "斑马，斑马")
    assert re.search(r'<a class="play play-sheet auto" ', zebra), zebra
    assert 'aria-label="from your own audio"' in cards.card_of(dom, "斑马，斑马")
    assert [said for _, said in play_links(zebra)] == ["Open the auto chords of 斑马，斑马, from your own audio"]


@in_chromium
def test_holding_the_auto_sheets_video_link_copies_its_address_and_says_so(conn, cfg, tmp_path, monkeypatch):
    # A long press on the video's link (a finger held half a second, not moved) copies its address, says "Link
    # copied" in the page's message at the foot, and opens nothing: no link followed, no browser menu. A tap opens it.
    import time

    from helpers.browser import Browser, BrowserError
    from helpers.fake_ytdlp import route_on

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    youtube_auto_sheet(conn, on)
    path = write_library_page(on.library_dir, page(conn, on))
    try:
        phone = Browser(tmp_path / "phone", width=390, height=844, mobile=True)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        phone.open(path.as_uri())
        cards.install(phone)
        phone.js("(() => { const l = [...document.querySelectorAll('article.line')].find((a) => "
                 "a.textContent.includes('Creep')); l.id = 'creep'; openCardOf(l); })()")
        link = "cardOf(document.getElementById('creep')).querySelector('p.youtube a')"
        assert phone.wait(f"{link} !== null")
        phone.js("window.copied = []; window.opened = []; window.menus = 0; "
                 "Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: (t) => "
                 "{ window.copied.push(t); return Promise.resolve(); } } }); "
                 "document.addEventListener('contextmenu', (e) => { if (!e.defaultPrevented) window.menus += 1; }); "
                 f"{link}.addEventListener('click', (e) => {{ if (!e.defaultPrevented) "
                 "window.opened.push(e.currentTarget.href); e.preventDefault(); });")
        x, y = phone.js(f"(() => {{ {link}.scrollIntoView({{block: 'center'}}); "
                        f"const b = {link}.getBoundingClientRect(); "
                        "return [b.x + Math.min(20, b.width / 2), b.y + b.height / 2]; })()")
        phone.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        time.sleep(0.8)
        phone.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        assert phone.wait("window.copied.length === 1"), phone.js("window.copied")
        assert phone.js("window.copied") == ["https://www.youtube.com/watch?v=XFkzRNyygfk"]
        assert phone.wait("document.getElementById('say-text').textContent === 'Link copied'")
        time.sleep(0.3)  # a click the long press let through comes in the frames after it
        assert phone.js("[window.opened, window.menus]") == [[], 0]
        # A tap still opens it, and copies nothing.
        phone.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        phone.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        assert phone.wait("window.opened.length === 1"), phone.js("window.opened")
        assert phone.js("window.copied.length") == 1
    finally:
        phone.close()


def layout_of(dom: str) -> dict:
    import html as html_module

    found = re.search(r'data-layout="([^"]*)"', dom)
    assert found, dom[-2000:]
    return json.loads(html_module.unescape(found.group(1)))


@in_chromium
def test_a_phones_title_sorted_line_has_its_artist_above_its_title_and_its_status_beside_it(conn, cfg, tmp_path):
    # Sorted by title, a line is folded, its artist's name over its title: the fullest lines, an auto sheet, a key and
    # Needs review beside the title; a long name cut.
    abba = add_song(conn, "ABBA", "Dancing Queen")
    auto = upsert_version(conn, provider="auto", tab_id=str(abba.id), song_id=abba.id, slot="sheet", kind="auto",
                          rating=0, votes=0, version=1, label=None, url="file:///x.flac",
                          raw={"key": "A major"}, now="2026-10-18T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=abba, version_id=auto, name="sheet (auto).txt", data=b"A\nWords\n", rank=1)
    put(cfg, abba, "sheet (auto).pdf", "lyrics.txt")
    update_song(conn, abba.id, status="found", review=True)
    queen = add_song(conn, "Queen", "Bohemian Rhapsody")
    keep_sheet_json(conn, cfg, queen, "Words\n", raw={"tonality_name": "Bb"})
    put(cfg, queen, "sheet.pdf", "lyrics.txt")
    update_song(conn, queen.id, status="found", review=True)
    longest = add_song(conn, "Florence + The Machine and the Long Named Friends", "Dog Days Are Over")
    update_song(conn, longest.id, review=True)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), ROWS))

    phone = layout_of(dump_dom(path, tmp_path, "#sort=title", size="390,844"))
    assert phone["page"] == 390, phone
    queen_line, abba_line, florence_line = range(3)  # by title: Bohemian, Dancing, Dog Days
    # "ABBA" and "Queen" whole, never squeezed out by the badges; a long name cut, but readable.
    for short in (abba_line, queen_line):
        assert phone["artists"][short] >= phone["whole"][short] > 30, phone
    assert phone["artists"][florence_line] > 40, phone
    # Two rows, the artist over the title; the buttons span both, their middle a third "row" of the count.
    from helpers.targets import FOLDED_LINE

    assert all(phone["above"]) and max(phone["heights"]) <= FOLDED_LINE[1], phone
    assert max(phone["lines"]) <= 3 and phone["scroll"] <= phone["page"], phone
    # The auto sheet's line says so by its button, as a badge would.
    dancing = line_of(listing(dump_dom(path, tmp_path, "#sort=title")), "Dancing Queen")
    assert [said for _, said in play_links(dancing)] == [
        "Open the auto chords of Dancing Queen, from your own audio"], dancing
    assert ">Needs review<" in dancing and not re.search(r'<span class="badge[^"]*">Auto sheet<', dancing)


# Opens a line's other links and closes them, then clicks its artist's name over it; notes each step.
LINE_CLICKS_MENU = """
(() => {
  const notes = {};
  const line = Array.from(document.querySelectorAll("#list .line"))
    .find((l) => l.querySelector("h3").textContent === "Creep");
  const more = line.querySelector(".line-more");
  more.click();
  const panel = document.getElementById(more.getAttribute("aria-controls"));
  notes.opened = { expanded: more.getAttribute("aria-expanded"), hidden: panel.hidden,
                   tiles: Array.from(panel.querySelectorAll(".tile-name")).map((n) => n.textContent) };
  more.click();
  notes.closed = { expanded: more.getAttribute("aria-expanded"), hidden: panel.hidden };
  line.closest("section.artist").querySelector("h2 button.artist").click();
  notes.artist = { hash: location.hash, titles: Array.from(document.querySelectorAll("#list .line h3"))
    .map((h) => h.textContent) };
  document.body.setAttribute("data-notes", JSON.stringify(notes));
})();
"""


@in_chromium
def test_a_lines_menu_opens_and_closes_and_its_artists_name_shows_their_songs(conn, cfg, tmp_path):
    import html as html_module

    creep = add_song(conn, "Radiohead", "Creep")
    put(cfg, creep, "sheet.pdf", "lyrics.txt", "tab.txt")
    add_song(conn, "Radiohead", "Lucky")
    add_song(conn, "The Beatles", "Yesterday")
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), LINE_CLICKS_MENU))
    dom = dump_dom(path, tmp_path)
    notes = json.loads(html_module.unescape(re.search(r'data-notes="([^"]*)"', dom).group(1)))
    assert notes["opened"] == {"expanded": "true", "hidden": False, "tiles": ["Chords", "Tab", "Lyrics"]}, notes
    assert notes["closed"] == {"expanded": "false", "hidden": True}, notes
    assert notes["artist"]["hash"] == "#q=Radiohead", notes  # their name searched for
    assert sorted(notes["artist"]["titles"]) == ["Creep", "Lucky"], notes


# What another list on the page (the served page's type-ahead) does with the row renderer.
RESULT_ROWS = """
(() => {
  const list = document.createElement("div");
  list.className = "rows";
  list.id = "results";
  list.appendChild(window.caracole.resultRow({
    title: "Creep", artist: "Radiohead", source: "ug", facts: "chords×3 tabs×2",
    action: { label: "Chords", href: "https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169" },
    more: [{ heading: "Tabs", links: [{ label: "Tab", href: "javascript:alert(1)", source: "ug" }] }],
  }));
  list.appendChild(window.caracole.resultRow({ title: "Nameless" }));
  document.body.appendChild(list);
  document.body.setAttribute("data-api", Object.keys(window.caracole).sort().join(","));
})();
"""


@in_chromium
def test_the_row_renderer_takes_any_search_result_in_a_real_browser(conn, cfg, tmp_path):
    from helpers.icon_files import png

    from caracole import icons

    icons.keep_icon(cfg.cache_dir, "ug", icons.sanitize(png(32)))
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), RESULT_ROWS))
    dom = dump_dom(path, tmp_path)
    assert re.search(r'data-api="icons,resultRow,sourceMark"', dom)
    results = re.search(r'<div class="rows" id="results">(.*?)</div>\s*</body>', dom, re.S).group(1)
    creep = row_of(results, "Creep")
    assert 'alt="from UG"' in creep and "chords×3 tabs×2" in creep
    main = re.search(r'<div class="row-action"><a ([^>]*)>Chords ↗</a>', creep)
    assert main and 'target="_blank"' in main.group(1) and 'rel="noopener noreferrer"' in main.group(1)
    assert "javascript:" not in creep and 'href="#"' in creep  # an unsafe link goes nowhere
    assert "row-more" not in row_of(results, "Nameless")  # nothing more to show, no button


# What another list does with the line renderer, resultRow's dense form.
DENSE_LINES = """
(() => {
  const list = document.createElement("div");
  list.className = "lines";
  list.id = "results";
  list.appendChild(window.caracole.resultRow({
    dense: true, title: "Creep", artist: "Radiohead", sources: ["ug", "lrclib", "ug"], key: "G", status: "found",
    badges: [{ kind: "found", text: "Found" }], facts: "chords ×6",
    action: { label: "Chords", href: "https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169" },
    more: [{ heading: "Tabs", links: [{ label: "Tab", href: "javascript:alert(1)", source: "ug" }] }],
  }));
  list.appendChild(window.caracole.resultRow({ dense: true, title: "Nameless" }));
  document.body.appendChild(list);
})();
"""


@in_chromium
def test_the_line_renderer_takes_any_result_in_a_real_browser(conn, cfg, tmp_path):
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), DENSE_LINES))
    results = re.search(r'<div class="lines" id="results">(.*?)</div>\s*</body>', dump_dom(path, tmp_path), re.S)
    creep = line_of(results.group(1), "Creep")
    assert re.search(r'<article class="line" tabindex="-1" data-status="found"><div class="line-title"><h3', creep)
    assert '<span class="line-by">Radiohead</span>' in creep  # no filter given: its name alone
    assert re.search(r'<span class="line-status"><span class="badge found">Found</span>'
                     r'<span class="line-facts" title="chords ×6">chords ×6</span></span>', creep), creep  # all of it
    assert re.search(r'<span class="line-key" title="Key G major"><span aria-hidden="true">G</span>', creep)
    marks = re.search(r'<span class="line-sources">(.*?)</span></div>', creep, re.S).group(1)
    assert re.findall(r'data-source="([^"]+)"', marks) == ["ug", "lrclib"]  # each once, in order
    main = re.search(r'<div class="line-action"><a ([^>]*)>Chords ↗</a>', creep)
    assert main and 'target="_blank"' in main.group(1) and 'rel="noopener noreferrer"' in main.group(1)
    assert "javascript:" not in creep and re.search(r'<div class="line-panel" id="line-more-\d+" hidden', creep)
    nameless = line_of(results.group(1), "Nameless")
    assert "line-more" not in nameless and "line-by" not in nameless  # nothing more to show, no button


# --- a song's closed line: what it holds, its key, a badge only when it needs something --------------------------

# Notes each line's parts outside its panel: its badges, the glyphs of what it holds (each one's name, tooltip, class
# and element), the marks of where it came from, its key as shown, and its fold button (its glyph, its name, and
# whether it still says "⋯").
LINE_PARTS = "(() => {" + cards.KIT + """
  const parts = {};
  const outside = (l, selector) => Array.from(l.querySelectorAll(selector)).filter((n) => !n.closest(".line-panel"));
  for (const l of document.querySelectorAll("#list .line, #results .line")) {
    const plays = l.querySelector(".line-title > .line-plays");
    const more = l.querySelector(".line-more");
    const card = more ? openCardOf(l) : null;
    const shown = l.querySelector(".line-key [aria-hidden]");
    const chevron = more ? more.querySelector("svg") : null;
    parts[l.querySelector("h3").textContent] = {
      status: l.dataset.status || null,
      badges: outside(l, ".badge").map((b) => b.textContent),
      plays: plays ? Array.from(plays.children).map((a) => ({ kind: a.dataset.kind, said: a.getAttribute("aria-label"),
        tip: a.title, cls: a.getAttribute("class"), after: a.parentElement.previousElementSibling.localName,
        glyph: a.querySelector("svg.glyph") ? a.querySelector("svg.glyph").getAttribute("class") : null })) : null,
      marks: outside(l, ".source").filter((m) => !m.closest(".line-sites") && !m.closest(".play"))
        .map((m) => m.dataset.source),
      sites: Array.from(card ? card.querySelectorAll(".foot-sites .source") : []).map((m) => [m.dataset.source, m.dataset.state,
        m.closest(".site-tip").querySelector(".info-tip-text").textContent,
        m.closest("button").querySelector(".visually-hidden").textContent]),
      key: shown ? shown.textContent : null,
      more: more ? { glyph: chevron ? chevron.getAttribute("class") : null,
        hidden: chevron ? chevron.getAttribute("aria-hidden") : null, title: more.title,
        name: more.querySelector(".visually-hidden").textContent, dots: more.textContent.includes("⋯"),
        seen: [Math.round(more.getBoundingClientRect().width), Math.round(more.getBoundingClientRect().height),
          getComputedStyle(more).clip] } : null,
    };
  }
  document.body.setAttribute("data-parts", JSON.stringify(parts));
})();
"""


def line_parts(conn, cfg, tmp_path, overrides=None, *, script=""):
    """What LINE_PARTS notes of each line of the file page, by title; ``script`` runs first."""
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg, overrides), script + LINE_PARTS))
    return attribute_of(dump_dom(path, tmp_path), "data-parts")


def attribute_of(dom: str, name: str):
    import html as html_module

    found = re.search(rf'<body[^>]*\b{name}="([^"]*)"', dom)
    assert found, dom[-2000:]
    return json.loads(html_module.unescape(found.group(1)))


@in_chromium
def test_a_found_songs_line_has_no_status_badge(conn, cfg, tmp_path):
    # Nearly every song is found: its line spends no room saying so. It is still found for the page's filters.
    from helpers.library_songs import hotel_california

    hotel_california(conn, cfg)
    creep = add_song(conn, "Radiohead", "Creep")
    put(cfg, creep, "sheet.pdf")
    update_song(conn, creep.id, status="found")
    parts = line_parts(conn, cfg, tmp_path)
    assert parts["Hotel California"]["badges"] == [] and parts["Creep"]["badges"] == [], parts
    assert parts["Hotel California"]["status"] == "found" == parts["Creep"]["status"]


@in_chromium
def test_a_wanted_songs_line_keeps_its_badge(conn, cfg, tmp_path):
    # A song that needs something, or isn't plainly yours, says so: Wanted, Needs review (a found song's too), Ignored.
    # One UG's index had nothing for says nothing: its sites' marks say which site has what.
    add_song(conn, "Eagles", "Desperado")
    lost = add_song(conn, "The Beatles", "Yesterday")
    update_song(conn, lost.id, match_decision="not_found")
    in_review(conn)
    unsure = add_song(conn, "Radiohead", "Creep")
    put(cfg, unsure, "sheet.pdf")
    update_song(conn, unsure.id, status="found", review=True)
    skipped = add_song(conn, "Some Artist", "Some Interlude")
    parts = line_parts(conn, cfg, tmp_path, Overrides(ignore=frozenset({skipped.key})))
    assert {title: p["badges"] for title, p in parts.items()} == {
        "Desperado": ["Wanted"], "Yesterday": [], "Crep": ["Needs review"], "Creep": ["Needs review"],
        "Some Interlude": ["Ignored"]}, parts


@in_chromium
def test_a_card_marks_which_sites_have_the_song_had_nothing_or_were_not_asked(conn, cfg, tmp_path):
    # In place of a "Not found" that named no site, in the song's card: every site that is on, in its colours where it
    # has the song (its icon where caracole has one, else its letters), grey where it had nothing, faint where it
    # wasn't asked yet; the tooltip and the name a screen reader hears say which. On its line, its button's mark says
    # where its harmonica tab came from.
    from helpers.icon_files import png

    from caracole import icons
    from caracole.db import kv_set

    icons.keep_icon(cfg.cache_dir, "harptabs", icons.sanitize(png(32)))
    s = add_song(conn, "Cowboy Bebop", "Digging my potato")
    update_song(conn, s.id, match_decision="not_found", matched_at="2026-10-16T03:31:00Z")
    vid = upsert_version(conn, provider="harptabs", tab_id="7", song_id=s.id, slot="guitar", kind="harmonica",
                         rating=None, votes=None, version=None, label=None, url="https://www.harptabs.com/x", raw={},
                         now="2026-10-17T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=s, version_id=vid, name="harmonica-1.txt", data=b"4 -4 5", rank=1)
    kv_set(conn, f"gtptabs:checked:{s.id}", "2026-10-13T03:00:00Z")
    from helpers.zones import local_zone

    with local_zone("Europe/Madrid"):  # the day looked, in the serving machine's zone (stamps.said_day)
        parts = line_parts(conn, cfg, tmp_path)
    potato = parts["Digging my potato"]
    assert potato["badges"] == [] and potato["marks"] == [], potato
    assert [p["said"] for p in potato["plays"]] == ["Open the harmonica tab of Digging my potato, from harptabs"]
    sites = {source: (state, tip) for source, state, tip, _ in potato["sites"]}
    assert list(sites) == ["ug", "lacuerda", "lrclib", "gtptabs", "harptabs", "gametabs"], sites
    assert sites["harptabs"] == ("have", "harptabs: has it")
    assert sites["ug"] == ("none", "UG: not there · looked 16 Oct")
    assert sites["gtptabs"] == ("none", "gtptabs: not there · looked 13 Oct")
    assert sites["lacuerda"] == ("unasked", "LaCuerda: not asked yet")
    assert all(tip == said for _, _, tip, said in potato["sites"]), potato


@in_chromium
def test_a_line_has_a_button_for_what_the_song_holds_not_a_mark_of_its_sources(conn, cfg, tmp_path):
    # Hotel California holds one of everything: its line says so by a button each, in this order, right after its
    # title, each named for a screen reader and titled for the pointer, with no source's mark but its buttons' (the
    # card says the rest) and no instrument's badge (its glyphs say it).
    from helpers.icon_files import png
    from helpers.library_songs import hotel_california

    from caracole import icons

    icons.keep_icon(cfg.cache_dir, "ug", icons.sanitize(png(32)))
    hotel_california(conn, cfg)
    zebra = add_song(conn, "宋冬野", "斑马，斑马")  # an auto sheet alone
    put(cfg, zebra, "sheet (auto).txt", "sheet (auto).pdf")
    update_song(conn, zebra.id, status="found")
    creep = add_song(conn, "Radiohead", "Creep")  # a text tab and no Guitar Pro file
    put(cfg, creep, "sheet.pdf", "tab.txt")
    update_song(conn, creep.id, status="found")
    riptide = add_song(conn, "Vance Joy", "Riptide")  # UG's Ukulele Chords as its sheet
    uke = upsert_version(conn, provider="ug", tab_id="1391193", song_id=riptide.id, slot="sheet", kind="ukulele",
                         rating=4.9, votes=1, version=1, label=None, url="https://tabs.ultimate-guitar.com/tab/1",
                         raw={}, now="2026-10-27T03:30:00Z")
    keep_file(conn, cfg.library_dir, song=riptide, version_id=uke, name="sheet.txt", data=b"uke", rank=1)
    update_song(conn, riptide.id, status="found")
    add_song(conn, "Eagles", "Desperado")  # wanted: nothing yet
    parts = line_parts(conn, cfg, tmp_path)

    hotel = parts["Hotel California"]
    assert [g["kind"] for g in hotel["plays"]] == ["sheet", "guitar", "tab", "harmonica", "score"], hotel
    assert all(g["tip"] == g["said"] and g["after"] == "h3" for g in hotel["plays"]), hotel
    assert hotel["marks"] == [] and hotel["badges"] == [] and hotel["key"] == "Bm", hotel
    [auto] = parts["斑马，斑马"]["plays"]
    assert auto["said"].startswith("Open the auto chords of") and "auto" in auto["cls"].split(), auto
    assert [g["kind"] for g in parts["Creep"]["plays"]] == ["sheet", "tab"]
    [uke] = parts["Riptide"]["plays"]
    assert uke["said"] == "Open the ukulele chords of Riptide, from UG"
    assert uke["glyph"] == "glyph glyph-ukulele" and parts["Riptide"]["badges"] == []
    assert parts["Desperado"]["plays"] is None and parts["Desperado"]["marks"] == []
    assert all(p["marks"] == [] for p in parts.values()), parts


# Two dense lines resultRow draws for another list (the served search's): a site's song, with its sites' marks and
# its instrument's badge, and a line given buttons of what it holds (``plays``), which follow its title.
HIT_AND_HOLDS = """
(() => {
  const list = document.createElement("div");
  list.className = "lines";
  list.id = "results";
  list.appendChild(window.caracole.resultRow({ dense: true, title: "Wonderwall", artist: "Oasis",
    sources: ["ug", "lacuerda"], badges: [{ kind: "instrument ukulele", text: "Ukulele" }], facts: "chords ×9" }));
  const plays = document.createElement("span");
  plays.className = "line-plays";
  const sheet = document.createElement("a");
  sheet.className = "play play-sheet";
  sheet.dataset.kind = "sheet";
  sheet.setAttribute("aria-label", "Open the chords of Live Forever");
  plays.appendChild(sheet);
  list.appendChild(window.caracole.resultRow({ dense: true, title: "Live Forever", key: "G", plays }));
  document.body.appendChild(list);
})();
"""


@in_chromium
def test_a_search_hits_line_keeps_its_sites_marks_and_a_lines_buttons_follow_its_title(conn, cfg, tmp_path):
    parts = line_parts(conn, cfg, tmp_path, script=HIT_AND_HOLDS)
    hit = parts["Wonderwall"]
    assert hit["marks"] == ["ug", "lacuerda"] and hit["badges"] == ["Ukulele"] and hit["plays"] is None, hit
    yours = parts["Live Forever"]
    assert yours["marks"] == [] and [(g["kind"], g["after"]) for g in yours["plays"]] == [("sheet", "h3")], yours


# Notes the fold button's state before and after a click, and the line's focus ring while the keyboard is on it.
TURNS = """
(() => {
  const more = document.querySelector("#list .line .line-more");
  const closed = more.getAttribute("aria-expanded");
  more.click();
  document.body.setAttribute("data-turns", JSON.stringify({ closed, expanded: more.getAttribute("aria-expanded") }));
})();
"""


@in_chromium
def test_the_fold_button_draws_nothing_and_is_named_more_for_the_song(conn, cfg, tmp_path):
    # It unfolds the song in place, the keyboard's and a screen reader's (a hand's is the line's name or blank space):
    # no chevron drawn, the owner's choice of 2026-11-22 ("Remove the chevron icons all together, I want to regain
    # that space"), out of sight, still named for the song, never "⋯", which reads as a menu.
    creep = add_song(conn, "Radiohead", "Creep")
    put(cfg, creep, "sheet.pdf", "lyrics.txt")
    update_song(conn, creep.id, status="found")
    more = line_parts(conn, cfg, tmp_path)["Creep"]["more"]
    assert more == {"glyph": None, "hidden": None, "title": "More: Creep", "name": "More: Creep", "dots": False,
                    "seen": [1, 1, "rect(0px, 0px, 0px, 0px)"]}, more
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), TURNS))
    turns = attribute_of(dump_dom(path, tmp_path), "data-turns")
    assert turns == {"closed": "false", "expanded": "true"}, turns


# A site's song put among Eagles' songs, as the served search puts one (rows.js indexLine: a line of class "hit"),
# with two badges and three marks; then each badge's box, its cell's, its line's marks' and every key's on the page.
BADGES_AND_KEYS = """
(() => {
  const hit = window.caracole.resultRow({ dense: true, title: "Take It Easy", sources: ["ug", "lacuerda", "gtptabs"],
    badges: [{ kind: "found", text: "In your library" }, { kind: "instrument harmonica", text: "Harmonica" }],
    facts: "chords ×9 · tabs ×2 · LaCuerda ×2" });
  hit.classList.add("hit");
  document.querySelector("#list section.artist .lines").appendChild(hit);
  const box = (n) => { const b = n.getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; };
  document.body.setAttribute("data-boxes", JSON.stringify({
    badges: Array.from(document.querySelectorAll("#list .line .line-status .badge")).map((b) => ({
      text: b.textContent, box: box(b), cell: box(b.closest(".line-status")),
      marks: Array.from(b.closest(".line").querySelectorAll(".line-sources .source")).map(box) })),
    keys: Array.from(document.querySelectorAll("#list .line-key")).map(box),
  }));
})();
"""


@in_chromium
@pytest.mark.parametrize("width", [1280, 720])
def test_a_badge_never_covers_the_key_column(conn, cfg, tmp_path, width):
    # Badges wrap in their own cell, never spilling over the key's column ("HarmonAca") or a site's marks.
    from helpers.library_songs import hotel_california

    hotel = hotel_california(conn, cfg)
    update_song(conn, hotel.id, review=True)  # Needs review, beside its key
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), BADGES_AND_KEYS))
    boxes = attribute_of(dump_dom(path, tmp_path, size=f"{width},900"), "data-boxes")
    badges = boxes["badges"]
    assert sorted(b["text"] for b in badges) == ["Harmonica", "In your library", "Needs review"], boxes
    [key] = boxes["keys"]
    for b in badges:
        left, right, _, _ = b["box"]
        assert right <= key[0] and right <= b["cell"][1] + 0.5 and left >= b["cell"][0] - 0.5, b
        assert all(right <= mark[0] for mark in b["marks"]), b


# A site's song put among Eagles' songs, on all five sites a search names (rows.js indexLine: a line of class "hit"),
# then every line's marks measured as drawn (their box and the outline around it): its sites' (siteMarks), a hit's
# sources'; their cell, the line's other parts, the line, and the first box around each mark that cuts what overflows
# it. Then Hotel California's card, opened, its marks the same way.
MARKS_DRAWN = "(() => {" + cards.KIT + """
  const hit = window.caracole.resultRow({ dense: true, title: "Take It Easy",
    sources: ["ug", "lacuerda", "gtptabs", "harptabs", "gametabs"],
    badges: [{ kind: "found", text: "In your library" }], facts: "chords ×9 · tabs ×2 · LaCuerda ×2" });
  hit.classList.add("hit");
  (document.querySelector("#list section.artist .lines") || document.querySelector("#list .lines")).appendChild(hit);
  const box = (n) => { const b = n.getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; };
  const drawn = (m) => {
    const s = getComputedStyle(m);
    const out = s.outlineStyle === "none" ? 0 : Math.max(0, parseFloat(s.outlineWidth) + parseFloat(s.outlineOffset));
    const [l, r, t, b] = box(m);
    return [l - out, r + out, t - out, b + out];
  };
  const inside = (a, b) => a[0] >= b[0] - 0.5 && a[1] <= b[1] + 0.5 && a[2] >= b[2] - 0.5 && a[3] <= b[3] + 0.5;
  const cutBy = (m) => {  // the first box around the mark that hides what leaves it, and leaves part of the mark out
    for (let n = m.parentElement; n && n !== document.body; n = n.parentElement) {
      const s = getComputedStyle(n);
      if ((s.overflowX !== "visible" || s.overflowY !== "visible") && !inside(drawn(m), box(n))) return n.className;
    }
    return null;
  };
  const content = (m) => {  // how wide an icon is drawn inside its edge and padding
    const s = getComputedStyle(m);
    return m.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
  };
  const mark = (m) => ({ source: m.dataset.source, box: drawn(m), cut: cutBy(m),
    icon: m.localName === "img" ? content(m) : null });
  // A song of yours' sites' marks are its card's: each card opened. A site's song's are on its line, beside its parts.
  for (const line of document.querySelectorAll("#list .line:not(.hit)")) if (line.querySelector(".line-more")) openCardOf(line);
  const parts = ".line-title, .line-by, .line-status, .line-key, .line-action, .line-more";
  const lines = Array.from(document.querySelectorAll("#list .line")).map((l) => {
    const card = cardOf(l);
    const cell = (card && card.querySelector(".foot > .foot-sites")) ||
      l.querySelector(":scope > .line-meta .line-sources");
    const around = cell && cell.closest(".foot") ? Array.from(cell.closest(".foot").children).filter((c) => c !== cell)
      : Array.from(l.querySelectorAll(parts));
    return { title: l.querySelector("h3").textContent, line: box(l), cell: cell ? box(cell) : null,
      marks: cell ? Array.from(cell.querySelectorAll(".source")).map(mark) : [],
      parts: around.filter((p) => p.checkVisibility() && box(p)[1] > box(p)[0])
        .map((p) => ({ part: p.className, box: box(p) })) };
  });
  const page = [document.documentElement.scrollWidth, document.documentElement.clientWidth];
  const hotel = Array.from(document.querySelectorAll("#list .line")).find((l) => l.querySelector("h3").textContent ===
    "Hotel California");
  const card = Array.from(cardOf(hotel).querySelectorAll(".source")).filter((m) => m.checkVisibility()).map(mark);
  document.body.setAttribute("data-marks", JSON.stringify({ lines, card, page }));
})();
"""


def _overlap(a, b):
    """Whether two boxes ([left, right, top, bottom]) share more than half a pixel each way."""
    return a[0] < b[1] - 0.5 and b[0] < a[1] - 0.5 and a[2] < b[3] - 0.5 and b[2] < a[3] - 0.5


@in_chromium
@pytest.mark.parametrize(("size", "touch", "fragment", "scheme"), [  # every card open: under their lines, under 1200 px
    ("1199,900", False, "", "dark"), ("1199,900", False, "#sort=title", "light"), ("1024,800", False, "", "light"),
    ("900,800", False, "", "light"), ("820,1180", True, "", "light"), ("720,800", False, "#sort=title", "dark"),
    ("390,844", True, "", "dark")])
def test_every_mark_of_a_site_shows_whole_at_every_width(conn, cfg, tmp_path, size, touch, fragment, scheme):
    # Eight sites' marks in a song's card (YouTube's among them, on its route; harptabs.com's its icon, the rest their
    # letters), beside its label: each mark whole, its dashed edge too, inside its cell, which covers no other part and
    # leaves the line nowhere; a hit's five sites' marks the same on its line, beside a status badge, its counts, Get
    # it and the chevron; and nothing in the song's card cut either.
    from helpers.icon_files import png
    from helpers.library_songs import hotel_california, with_versions

    from caracole import icons
    from caracole.library_page import WebControls
    from caracole.youtube_fetch import SongState

    icons.keep_icon(cfg.cache_dir, "harptabs", icons.sanitize(png(32)))
    hotel = hotel_california(conn, cfg)
    with_versions(conn, cfg, hotel)
    review = add_song(conn, "Eagles", "Desperado")
    update_song(conn, review.id, review=True)  # Needs review, and Fetch now
    lost = add_song(conn, "Cowboy Bebop", "Digging my potato")
    update_song(conn, lost.id, match_decision="not_found", matched_at="2026-10-16T03:31:00Z")
    youtube = {s.id: SongState("queued") for s in (hotel, review, lost)}
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"), youtube=youtube)
    path = write_library_page(cfg.library_dir, with_script(html, MARKS_DRAWN))
    drawn = attribute_of(dump_dom(path, tmp_path, fragment, size=size, touch=touch,
                                  media={"prefers-color-scheme": scheme}), "data-marks")
    wide, width = drawn["page"]
    assert wide <= width, drawn["page"]
    lines = {line["title"]: line for line in drawn["lines"]}
    assert {title: len(line["marks"]) for title, line in lines.items()} == {
        "Hotel California": 7, "Desperado": 7, "Digging my potato": 7, "Take It Easy": 5}, lines
    for title, line in lines.items():
        cell = line["cell"]
        assert line["line"][0] - 0.5 <= cell[0] and cell[1] <= line["line"][1] + 0.5, (title, cell, line["line"])
        for n, mark in enumerate(line["marks"]):
            left, right, top, bottom = mark["box"]
            assert mark["cut"] is None, (title, mark)
            assert cell[0] - 0.5 <= left and right <= cell[1] + 0.5, (title, mark, cell)
            assert cell[2] - 0.5 <= top and bottom <= cell[3] + 0.5, (title, mark, cell)
            assert not any(_overlap(mark["box"], other["box"]) for other in line["marks"][n + 1:]), (title, mark)
        assert not [p for p in line["parts"] if _overlap(cell, p["box"])], (title, cell, line["parts"])
    # harptabs.com's icon, whatever the site's state, a pixel inside its square: as big in every card's foot, whose
    # marks are 22 px (the spec's 4.2), and on every hit's line, whose marks stay 16.
    def harptabs_icons(titles):
        return {m["icon"] for t in titles for m in lines[t]["marks"] if m["source"] == "harptabs"}
    assert harptabs_icons(("Hotel California", "Desperado", "Digging my potato")) == {20}, lines
    assert harptabs_icons(("Take It Easy",)) == {14}, lines
    # Each in one row: a card's eight beside its label, a hit's five. A card's mark is where it is in every card, so
    # that they line up.
    rows = {title: len({round(m["box"][2]) for m in line["marks"]}) for title, line in lines.items()}
    assert rows == {"Hotel California": 1, "Desperado": 1, "Digging my potato": 1, "Take It Easy": 1}, rows
    assert len({lines[t]["marks"][-1]["box"][0] for t in ("Hotel California", "Desperado", "Digging my potato")}) == 1
    assert drawn["card"] and [m for m in drawn["card"] if m["cut"]] == [], drawn["card"]


# --- lines on the served page: every state a card showed -----------------------------------------


def served_states(conn, cfg):
    """A song in each state a served card showed: in review with candidates to pick (Crep), being removed
    (Wonderwall), its request queued (Bohemian Rhapsody), not found (Yesterday), found in a key (De Música
    Ligera); and the controls that say so."""
    from caracole.library_page import WebControls

    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    crep = in_review(conn)
    going = add_song(conn, "Oasis", "Wonderwall")
    queued = add_song(conn, "Queen", "Bohemian Rhapsody")
    lost = add_song(conn, "The Beatles", "Yesterday")
    update_song(conn, lost.id, match_decision="not_found")
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet_json(conn, cfg, soda, "Words\n", raw={"tonality_name": "Am"}, tab_id=7)
    put(cfg, soda, "sheet.pdf")
    update_song(conn, soda.id, status="found")
    job = {"id": 4, "display": queued.display, "songId": queued.id, "state": "queued", "fetching": True,
           "line": {"tone": "queued", "text": "Queued behind 1 request…", "link": None,
                    "details": "jobs?job=4#job-4"}, "details": "jobs?job=4#job-4"}
    controls = WebControls(csrf="tok", busy=frozenset({queued.id}), active=2, held=frozenset({crep.id}),
                           removing=frozenset({going.id}), jobs=(job,))
    return controls, {"crep": crep, "going": going, "queued": queued, "lost": lost, "soda": soda}


@in_chromium
def test_the_file_lines_show_a_reviews_candidates_and_a_song_not_founds_line(conn, cfg, tmp_path):
    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    in_review(conn)
    lost = add_song(conn, "The Beatles", "Yesterday")
    update_song(conn, lost.id, match_decision="not_found")
    dom = dump_opened(write_library_page(cfg.library_dir, page(conn, cfg)), tmp_path)
    crep = cards.card_of(dom, "Crep")
    assert re.search(r'<details class="picker"', crep) and "<form" not in crep
    assert "<code>caracole review --song 'Radio Head - Crep'</code>" in crep
    hint = re.search(r'<p class="pick-hint">(.*?)</p>', cards.card_of(dom, "Yesterday"), re.S)
    assert hint and "<code>caracole review --song 'The Beatles - Yesterday'</code>" in hint.group(1)


# Measures each line (its height, whether a part of it leaves it or covers another), then opens Crep's picker from
# its line's button and notes where the focus went and how wide the page got.
LINE_STATES = "(() => {" + cards.KIT + """
  const box = (n) => n.getBoundingClientRect();
  const lines = Array.from(document.querySelectorAll("#list .line"));
  const measured = {};
  for (const l of lines) {
    const lb = box(l);
    const parts = Array.from(l.querySelectorAll(".line-title, .line-status > *, .line-key, .line-sources > *, " +
      ".line-action > *, .line-more, .line > .progress")).filter((p) => p.checkVisibility() && box(p).height > 0);
    const out = parts.filter((p) => box(p).right > lb.right + 0.5 || box(p).left < lb.left - 0.5)
      .map((p) => p.className);
    const over = [];
    for (let a = 0; a < parts.length; a++) {
      for (let b = a + 1; b < parts.length; b++) {
        const x = box(parts[a]);
        const y = box(parts[b]);
        if (x.left < y.right - 1 && y.left < x.right - 1 && x.top < y.bottom - 1 && y.top < x.bottom - 1) {
          over.push(parts[a].className + " / " + parts[b].className);
        }
      }
    }
    measured[l.querySelector("h3").textContent] = { height: Math.round(lb.height), out, over };
  }
  const crep = lines.find((l) => l.querySelector("h3").textContent === "Crep");
  crep.querySelector(".line-action button").click();
  setTimeout(() => {
    const card = cardOf(crep);
    const picker = card.querySelector("details.picker");
    const at = document.activeElement;
    document.body.setAttribute("data-states", JSON.stringify({
      lines: measured, open: picker.open, panel: !card.hidden,
      expanded: crep.querySelector(".line-more").getAttribute("aria-expanded"),
      focus: at && at.name === "pick" ? at.value : null,
      scroll: document.documentElement.scrollWidth, page: window.innerWidth,
    }));
  }, 50);
})();
"""


@pytest.mark.parametrize("size", ["390,844", "1280,900"])
@in_chromium
def test_a_lines_states_fit_its_line_and_its_pick_opens_the_picker_where_it_is(conn, cfg, tmp_path, size):
    import html as html_module

    controls, _ = served_states(conn, cfg)
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=controls)
    path = write_library_page(cfg.library_dir, with_script(html, LINE_STATES))
    dom = dump_dom(path, tmp_path, size=size)
    found = re.search(r'data-states="([^"]*)"', dom)
    assert found, dom[-2000:]
    states = json.loads(html_module.unescape(found.group(1)))
    assert states["page"] == int(size.split(",")[0]) and states["scroll"] <= states["page"], states
    for title, line in states["lines"].items():
        assert line["out"] == [] and line["over"] == [], (title, line)
    # A line with a request's line is one line taller than the rest, no more.
    plain = max(line["height"] for title, line in states["lines"].items() if title != "Bohemian Rhapsody")
    # The queued line holds Cancel, a button of 32 px (44 on a touch screen) that the line grows to hold, as a
    # removal's Undo does; the limit of 30 predates a button in it.
    assert plain < states["lines"]["Bohemian Rhapsody"]["height"] <= plain + 30 + 14, states
    assert states["open"] and states["panel"] and states["expanded"] == "true", states
    assert states["focus"] == "radiohead/creep", states


# --- the bar: type to filter, Enter for the sites ----------------------------------------------------


@pytest.fixture
def driven(tmp_path):
    """A page driven as you would, typing and pressing keys (helpers/browser.py's Browser)."""
    from helpers.browser import Browser, BrowserError

    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


SHOWN_TITLES = "[...document.querySelectorAll('#list article h3')].map((h) => h.textContent)"
COMPOSING_ENTER = ("document.getElementById('q').dispatchEvent(new KeyboardEvent('keydown', "
                   "{ key: 'Enter', keyCode: 229, isComposing: true, bubbles: true, cancelable: true }))")


@in_chromium
def test_the_file_page_filters_your_songs_and_enter_shows_the_command(conn, cfg, driven):
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Pink Floyd", "Wish You Were Here")
    add_song(conn, "Oasis", "Wonderwall")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    driven.open(path.as_uri())
    driven.js("document.getElementById('q').focus()")
    driven.type("wywh")  # a title's initials find it, as you type: the same lines, filtered
    assert driven.wait(f"{SHOWN_TITLES}.join() === 'Wish You Were Here'")
    assert driven.js("document.querySelector('#list section.artist .artist-name').textContent") == "Pink Floyd"
    assert driven.js("document.getElementById('results').hidden") is True  # typing alone asks for nothing more
    assert driven.js("document.getElementById('bar-status').textContent") == "Search sites"
    driven.js(COMPOSING_ENTER)  # the Enter that ends a pinyin word: still typing
    assert driven.js("document.getElementById('results').hidden") is True
    driven.press("Enter")
    assert driven.wait("!document.getElementById('results').hidden")
    assert driven.js("document.querySelector('#results .file-answer code').textContent") == "caracole search 'wywh'"
    assert "caracole serve" in driven.js("document.querySelector('#results .file-answer').textContent")
    assert driven.js(f"{SHOWN_TITLES}.join()") == "Wish You Were Here"  # the songs stay where they are
    assert driven.js("location.hash").endswith("all=1")
    driven.press("Escape")
    assert driven.wait("document.getElementById('results').hidden")
    assert driven.js("document.getElementById('q').value") == "wywh"  # Escape leaves the answer, not the search
    # Nothing was asked of anyone: no fetch, no image, no script but the page's own.
    assert driven.js("performance.getEntriesByType('resource').length") == 0


@in_chromium
def test_a_youtube_link_on_the_file_page_says_the_command_that_adds_its_song(conn, cfg, tmp_path):
    # The file asks nothing of anyone: a pasted video's link gets the line that makes its sheet where caracole runs.
    add_song(conn, "Radiohead", "Creep")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path, "#q=" + quote("https://www.youtube.com/watch?v=lzN7Thn3FV4&pp=ygUQdmlraW5n"))
    import html as html_module

    shown = html_module.unescape(listing(dom))
    assert ("<code>caracole youtube --song 'Artist - Title' --url "
            "'https://www.youtube.com/watch?v=lzN7Thn3FV4&pp=ygUQdmlraW5n' --sheet</code>") in shown
    assert "caracole search" not in shown


@in_chromium
def test_with_none_of_your_songs_matching_the_file_page_says_what_to_run_at_once(conn, cfg, tmp_path):
    add_song(conn, "Radiohead", "Creep")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path, "#q=" + quote("karma police"))
    shown = listing(dom)
    assert "No songs match “karma police”." in shown
    assert "<code>caracole search 'karma police'</code>" in shown and "Copy</button>" in shown


@in_chromium
def test_the_file_pages_search_line_runs_for_a_query_that_starts_with_a_dash(conn, cfg, tmp_path):
    # -M-, a French artist: run as shown, the line must not take the query for an option ("No such option: -M").
    from helpers.cli_lines import parsed

    add_song(conn, "Radiohead", "Creep")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    dom = dump_dom(path, tmp_path, "#q=" + quote("-M- je dis aime"))
    import html

    line = html.unescape(re.search(r"<code>(caracole search [^<]*)</code>", listing(dom)).group(1))
    assert parsed(line) == (("search",), {"query": ("-M- je dis aime",), "limit": 10, "add": None, "key": None,
                                          "artist": None, "title": None, "progression": None, "colour": None}), line


@in_chromium
def test_a_key_filters_your_songs_alone_as_the_sites_know_no_keys(conn, cfg, driven):
    from caracole.library_page import WebControls

    keep_sheet_json(conn, cfg, add_song(conn, "Soda Stereo", "De Música Ligera"), AM_F_C_G)
    add_song(conn, "Radiohead", "Creep")
    served = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", active=0))
    status = "document.getElementById('bar-status').textContent"
    for html in (page(conn, cfg), served):
        path = write_library_page(cfg.library_dir, html)
        driven.send("Page.navigate", url="about:blank")
        driven.open(path.as_uri() + "#q=" + quote("a minor") + "&all=1")  # an address asking the sites for a key
        assert driven.wait(f"{SHOWN_TITLES}.join() === 'De Música Ligera'")
        assert driven.js(status) == "Filter your songs"
        assert driven.js("document.getElementById('results').hidden") is True
        driven.js("document.getElementById('q').focus()")
        driven.press("Enter")
        assert driven.js("document.getElementById('results').hidden") is True  # still your songs alone
        driven.js("document.getElementById('q').select()")
        driven.type("f# minor")  # no song in that key: nothing below to run or press
        assert driven.wait(f"{status} === 'No local or remote matches'")
        assert driven.js(f"{SHOWN_TITLES}.length") == 0
        driven.press("Enter")
        assert driven.js("document.querySelectorAll('.file-answer, #list .btn.primary').length") == 0
        assert driven.js("document.getElementById('results').hidden") is True
        assert driven.js("location.hash.includes('all=1')") is False
        driven.js("document.getElementById('q').select()")
        driven.type("creep")  # no key: the sites again
        assert driven.wait(f"!{status}.includes('know no keys')")


# --- the header on a phone, and the bar that stays at the top ----------------------------------------


@pytest.fixture
def phone_page(tmp_path):
    from helpers.browser import Browser, BrowserError

    try:
        page = Browser(tmp_path / "chrome-phone", width=390, height=844, mobile=True)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


FIRST_SONG = "document.querySelector('#list article').getBoundingClientRect().top"
SHOWN = "((e) => !!e && e.getClientRects().length > 0)"


@in_chromium
def test_on_a_phone_the_first_song_starts_on_the_first_screen(conn, cfg, phone_page):
    from caracole.library_page import WebControls

    for n, (artist, title) in enumerate((("Radiohead", "Creep"), ("Oasis", "Wonderwall"), ("Muse", "Hysteria"))):
        song = add_song(conn, artist, title)
        if n:
            update_song(conn, song.id, status="found")
        keep_sheet_json(conn, cfg, song, "Words\n", raw={"tonality_name": "Am"}, tab_id=n + 1)  # a Key to filter by
    served = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", active=1))
    for html in (served, page(conn, cfg)):
        path = write_library_page(cfg.library_dir, html)
        phone_page.open(path.as_uri())
        top = phone_page.js(FIRST_SONG)
        assert top < 240, top  # one bar, then the search: most of the screen is songs
        assert phone_page.js("document.documentElement.scrollWidth <= innerWidth")
        # Filter and Sort are in the search's own row, a thumb's worth each.
        field = phone_page.js("Math.round(document.querySelector('.searchbar .field').getBoundingClientRect().top)")
        row = phone_page.js(f"{TOOLS}.map((c) => [Math.round(c.getBoundingClientRect().top), "
                            "c.getBoundingClientRect().height, c.id || c.className])")
        assert [c for _, _, c in row] == ["filter", "sort"], row
        assert max(abs(t - field) for t, _, _ in row) < 8, (field, row)
        assert min(h for _, h, _ in row) >= 44, row
        assert phone_page.js("document.querySelector('.searchbar').scrollWidth <= innerWidth")
        # The tabs and Requests share the first line without touching, the wordmark is its logo alone, and the placeholder
        # is short enough to read in the field that is left beside two buttons.
        assert phone_page.js("document.getElementById('q').placeholder") == "Search 3 songs"
        tabs = phone_page.js("document.getElementById('tab-songbooks').getBoundingClientRect().right")
        links = phone_page.js("(document.querySelector('.masthead .links') || { getBoundingClientRect: () => ({ left: 9999 }) })"
                              ".getBoundingClientRect().left")
        assert tabs <= links, (tabs, links)
        assert phone_page.js("document.querySelector('.masthead .app .word').getBoundingClientRect().width") <= 1
        assert phone_page.js("document.querySelector('.masthead .app svg.mark').getBoundingClientRect().width") > 8


ONE_BAR = """
(() => {
  const box = (s) => { const r = document.querySelector(s).getBoundingClientRect(); return Math.round(r.top + r.height / 2); };  // its middle
  const q = document.getElementById("q");
  const here = (id) => { const e = document.getElementById(id); return e.checkVisibility() ? e.getBoundingClientRect().height : 0; };
  document.body.setAttribute("data-bar", JSON.stringify({
    word: box(".masthead .app"), tabs: box(".masthead .tabs"), links: document.querySelector(".masthead .links") ? box(".masthead .links") : null,
    field: box(".searchbar .field"), filter: box("#filter"), list: box("#list article"),
    title: document.querySelector("h1").getBoundingClientRect().width, placeholder: q.placeholder,
    mark: (() => { const m = document.querySelector(".masthead .app svg.mark"); const w = document.querySelector(".masthead .app");
      return m ? [Math.round(m.getBoundingClientRect().height), Math.round(m.getBoundingClientRect().right) <= Math.round(w.getBoundingClientRect().right),
        getComputedStyle(m.querySelector("path")).fill === getComputedStyle(document.body).color] : null; })(),
    hint: [document.getElementById("bar-status").textContent, here("bar-status")], count: here("count"),
    foot: document.getElementById("lib-foot").textContent, summary: document.getElementById("summary") === null,
  }));
})();
"""


@in_chromium
def test_the_top_is_one_bar_then_the_search_with_its_tools(conn, cfg, tmp_path, driven):
    # The wordmark, the tabs and Requests are one line; the search and Filter, Sort and Select the next; no title, hint
    # or count at rest, and no count of songs in the header: the placeholder says how many songs there are.
    from caracole.library_page import WebControls

    for n, (artist, title) in enumerate((("Radiohead", "Creep"), ("Oasis", "Wonderwall"), ("Muse", "Hysteria"))):
        song = add_song(conn, artist, title)
        if n:
            update_song(conn, song.id, status="found")
    served = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", active=1))
    for html, said in ((served, "Search songs and sites"), (page(conn, cfg), "Search 3 songs")):
        path = write_library_page(cfg.library_dir, with_script(html, ONE_BAR))
        dom = dump_dom(path, tmp_path, size="1280,900")
        bar = attribute_of(dom, "data-bar")
        assert bar["placeholder"] == said, bar
        assert abs(bar["word"] - bar["tabs"]) < 16 and (bar["links"] is None or abs(bar["word"] - bar["links"]) < 16), bar
        assert abs(bar["filter"] - bar["field"]) < 8 and bar["list"] < 215, bar  # the tools are the search's row
        assert bar["title"] <= 1, bar  # the h1 is there for a screen reader alone
        assert bar["mark"] and 14 <= bar["mark"][0] <= 28 and bar["mark"][1] and bar["mark"][2], bar  # the logo, its black the text's
        assert bar["hint"] == ["", 0] and bar["count"] == 0, bar  # nothing to say at rest
        assert bar["foot"] == "3 songs · 1 wanted" and bar["summary"], bar  # the count at the list's foot, none above
        # Said once the list is narrowed, in the box: "1 / 3", and in words for a screen reader. Typed in a page that
        # runs on the real clock: the list is drawn at the next frame, which a dump's virtual time can run past.
        driven.open(path.as_uri())
        driven.js("document.getElementById('q').focus()")
        driven.type("wo")  # two letters: your songs alone, no site asked
        assert driven.wait("document.querySelector('#count [aria-hidden=true]')?.textContent === '1 / 3'"), (
            driven.js("document.getElementById('count').outerHTML"))
        assert driven.js("document.querySelector('#count .visually-hidden').textContent") == "1 of 3 songs"
        assert driven.js("document.getElementById('count').checkVisibility()") is True


# The buttons shown beside the search: Filter and Sort (the tags aside).
TOOLS = "[...document.querySelectorAll('#tools > .tool, #tools select')].filter((c) => c.checkVisibility())"


@in_chromium
def test_on_a_phone_the_tags_wrap_under_the_buttons_and_nothing_scrolls_sideways(conn, cfg, phone_page):
    from caracole.library_page import WebControls

    for n, (artist, title) in enumerate((("Radiohead", "Creep"), ("Oasis", "Wonderwall"), ("Muse", "Hysteria"))):
        song = add_song(conn, artist, title)
        update_song(conn, song.id, status="found" if n else "wanted", review=bool(n == 2))
    served = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", active=1))
    phone_page.open(write_library_page(cfg.library_dir, served).as_uri() + "#show=wanted&inst=harmonica")
    tools = phone_page.js(f"{TOOLS}.map((c) => Math.round(c.getBoundingClientRect().bottom))")
    tag = phone_page.js("document.querySelector('#tags .tag').getBoundingClientRect().top")
    assert len(tools) == 2 and tag >= max(tools), (tools, tag)
    assert phone_page.js("document.documentElement.scrollWidth <= innerWidth")
    assert phone_page.js("document.querySelector('.toolbar').scrollWidth <= document.querySelector('.toolbar').clientWidth")


@in_chromium
def test_on_a_desktop_filter_and_sort_are_one_line_and_review_shows_once_a_song_needs_it(conn, cfg, tmp_path):
    from helpers.targets import noted, noting

    add_song(conn, "Radiohead", "Creep")
    in_review(conn)
    tops = noting("data-tops", f"{TOOLS}.map((e) => Math.round(e.getBoundingClientRect().top))")
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(page(conn, cfg), tops)), tmp_path, size="1280,900")
    assert not re.search(r'data-show="review"[^>]*hidden', dom)
    toolbar = re.search(r'<div class="toolbar">(.*?)<nav class="jump"', dom, re.S).group(1)
    bar = re.search(r'<div class="searchbar"[^>]*>(.*?)<section class="results"', dom, re.S).group(1)
    assert 'id="sort"' in bar and 'id="filter"' in bar and 'id="tools"' in bar  # beside the search
    # Filter's panel in the bar too, under Filter whatever the list or the sites' results do; the toolbar the tags alone.
    assert 'id="filter-panel"' in bar and 'id="filter-panel"' not in toolbar
    assert 'id="tags"' in toolbar and 'id="sort"' not in toolbar and 'id="view' not in toolbar
    assert len(noted(dom, "data-tops")) == 2
    assert max(noted(dom, "data-tops")) - min(noted(dom, "data-tops")) < 8  # one line: it all fits


# The bar as it is: kept at the top or not (an IntersectionObserver's answer), its edge, its sides.
STUCK = """(() => {
  const bar = document.querySelector(".searchbar");
  const box = bar.getBoundingClientRect();
  return { stuck: bar.classList.contains("stuck"), shadow: getComputedStyle(bar).boxShadow,
           left: box.left, right: box.right, top: box.top, page: innerWidth };
})()"""


@in_chromium
def test_the_bar_kept_at_the_top_has_an_edge_and_covers_the_page_side_to_side(conn, cfg, tmp_path):
    # On real time, scrolled to the end: the bar sticks once the page's IntersectionObserver answers, in a frame
    # drawn after the scroll, which a page on dump_dom's virtual clock may never get on a busy machine.
    from helpers.browser import Browser

    for n in range(30):
        add_song(conn, "Radiohead", f"Song {n}")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    bars = {}
    for width, height in ((1280, 900), (390, 844)):
        with Browser(tmp_path / f"chrome-{width}", width=width, height=height) as b:
            b.send("Emulation.setScrollbarsHidden", hidden=True)  # as dump_dom lays a page out
            b.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
                   mobile=width < NARROWEST_WINDOW)
            b.open(path.as_uri())
            b.js("window.scrollTo(0, document.documentElement.scrollHeight)")
            assert b.wait("document.querySelector('.searchbar').classList.contains('stuck')"), b.js(STUCK)
            bars[f"{width},{height}"] = b.js(STUCK)
    at_top = bars["1280,900"]
    assert at_top["stuck"] and at_top["shadow"] != "none" and at_top["top"] == 0
    for size, bar in bars.items():
        assert bar["left"] <= 0 and bar["right"] >= bar["page"], (size, bar)  # nothing shows beside it


@in_chromium
def test_the_page_waits_unseen_for_its_scripts_and_shows_without_them_all_the_same(conn, cfg, tmp_path):
    # Until its scripts have drawn it, the page is unseen (nothing on it then can move once they have); should
    # they never get there, it shows two seconds on; with no script at all, at once.
    add_song(conn, "Radiohead", "Creep")
    html = build_library_page(conn, cfg, Overrides(), NOW)
    assert html.count('<body class="drawing">') == 1
    pages = {}
    for name, text in (("index.html", html),
                       ("stuck.html", html.replace("<script>", '<script type="text/plain">'))):  # no script runs
        pages[name] = tmp_path / name
        pages[name].write_text(text, encoding="utf-8")
    shown = "getComputedStyle(document.querySelector('.page')).visibility === 'visible'"
    with browser.Browser(tmp_path / "chrome") as b:
        b.open(pages["index.html"].as_uri())
        assert b.js(shown) and not b.js("document.body.classList.contains('drawing')")
        b.open(pages["stuck.html"].as_uri())
        assert b.js(f"!({shown})")  # waiting for scripts that never come
        assert b.wait(shown, 6)
        assert b.js("performance.now()") >= 1900  # two seconds after the page began
    with browser.Browser(tmp_path / "chrome-noscript") as b:
        b.send("Emulation.setScriptExecutionDisabled", value=True)
        b.open(pages["index.html"].as_uri())
        assert b.js(shown) and b.js("performance.now()") < 1900  # no script at all: at once


# --- lines grouped by artist: the library's one view ----------------------------------------------------


# Each artist's group as it shows: its key, its heading, whether it folded, its songs' titles and ids, in order.
GROUPS = """(() => Array.from(document.querySelectorAll("#list section.artist")).map((s) => ({
  artist: s.dataset.artist, heading: s.querySelector("h2").textContent, folded: s.classList.contains("folded"),
  titles: Array.from(s.querySelectorAll("article.line h3")).map((h) => h.textContent),
  ids: Array.from(s.querySelectorAll("article.line")).map((a) => Number(a.dataset.id)),
})))()"""


@in_chromium
def test_the_library_is_lines_grouped_by_artist_a_to_z(conn, cfg, tmp_path):
    from helpers.targets import noted, noting

    for artist, title in (("Soda Stereo", "Persiana Americana"), ("宋冬野", "斑马，斑马"), ("The Beatles", "Yesterday"),
                          ("Soda Stereo", "De Música Ligera"), ("Radiohead", "Creep"), ("2Pac", "Changes")):
        add_song(conn, artist, title)
    html = page(conn, cfg)
    songs = songs_of(html)
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(html, noting("data-groups", GROUPS))), tmp_path)
    groups = noted(dom, "data-groups")
    # Artists A to Z by their sort keys: "The Beatles" under B, 宋冬野 by pinyin after Soda Stereo; each header
    # names the artist and how many of the songs listed are yours.
    assert [g["heading"] for g in groups] == ["2Pac · yours 1", "The Beatles · yours 1",
                                              "Radiohead · yours 1", "Soda Stereo · yours 2",
                                              "宋冬野 · yours 1"], groups
    # An artist of one song folds into its line (test_library_bands.py), its heading kept for a screen reader.
    assert [g["folded"] for g in groups] == [True, True, True, False, True], groups
    soda = groups[3]
    assert soda["artist"] == songs["Soda Stereo - De Música Ligera"]["sortArtist"]
    assert soda["titles"] == ["De Música Ligera", "Persiana Americana"]  # its songs A to Z
    assert soda["ids"] == [songs["Soda Stereo - De Música Ligera"]["id"], songs["Soda Stereo - Persiana Americana"]["id"]]
    shown = listing(dom)
    assert shown.count('<article class="line') == 6 and "<article class=\"card" not in shown
    assert '<article class="row' not in shown
    # The outline under the page's h1: an h2 per artist, an h3 per song.
    assert len(re.findall(r"<h2\b", shown)) == 5 and len(re.findall(r"<h3\b", shown)) == 6


# Each line's height, width and how many rows of text it takes (by its parts' middles), and the page's.
LINES = """(() => {
  const box = (n) => n.getBoundingClientRect();
  const lines = Array.from(document.querySelectorAll("#list article.line"));
  const parts = ".line-title h3, .line-by, .line-status > *, .line-key, .line-sources > *, .line-action > *";
  const rows = (line) => {
    const middles = Array.from(line.querySelectorAll(parts)).filter((p) => p.checkVisibility() && box(p).height > 0)
      .map((p) => box(p).top + box(p).height / 2).sort((a, b) => a - b);
    return middles.filter((m, i) => i === 0 || m - middles[i - 1] > 6).length;
  };
  const by = (line) => line.querySelector(".line-by .artist-name") || line.querySelector(".line-by");
  return { heights: lines.map((l) => Math.round(box(l).height)), rows: lines.map(rows),
           widths: lines.map((l) => Math.round(box(l).width)),
           artists: lines.map((l) => (by(l) && by(l).checkVisibility() ? Math.round(box(by(l)).width) : null)),
           whole: lines.map((l) => (by(l) ? by(l).scrollWidth : null)),
           page: innerWidth, screen: innerHeight, scroll: document.documentElement.scrollWidth };
})()"""


# The list's top scrolled to just under the bar kept at the top, as a laptop reads down a library: the lines and the
# artists' names whole in sight under the bar, then.
IN_VIEW = """(() => {
  const bar = document.querySelector(".searchbar");
  const groups = document.querySelector("#list .groups");
  window.scrollTo(0, groups.getBoundingClientRect().top + scrollY - bar.getBoundingClientRect().height);
  const under = bar.getBoundingClientRect().bottom;
  const whole = (selector) => Array.from(document.querySelectorAll(selector)).filter((n) => {
    const r = n.getBoundingClientRect();
    return r.height > 0 && r.top >= under - 0.5 && r.bottom <= innerHeight + 0.5;
  }).length;
  return { lines: whole("#list article.line"), heads: whole("#list section.artist > h2"), under: Math.round(under),
           top: Math.round(groups.getBoundingClientRect().top), screen: innerHeight };
})()"""


def busy_library(conn, cfg):
    """Four artists of eight songs each, long names among them, each song with a sheet, its lyrics and a key; some
    in review, some wanted."""
    for a in range(4):
        artist = ("Los Fabulosos Cadillacs y Los Auténticos Decadentes", "Radiohead", "Soda Stereo", "Wilco")[a]
        for n in range(8):
            title = f"A Song Title That Goes On For A While {n:02d}" if n % 3 == 0 else f"Song {n:02d}"
            s = add_song(conn, artist, title)
            keep_sheet_json(conn, cfg, s, "Words\n", raw={"tonality_name": "F#m"}, tab_id=100 + 10 * a + n)
            put(cfg, s, "sheet.pdf", "lyrics.txt")
            update_song(conn, s.id, status="found" if n % 4 else "wanted", review=n % 5 == 0)


@in_chromium
def test_a_laptop_screen_shows_about_twenty_lines_under_the_bar_and_a_phone_two_lines_a_song(conn, cfg, tmp_path):
    from helpers.targets import FOLDED_LINE, noted, noting

    busy_library(conn, cfg)
    script = noting("data-lines", LINES) + noting("data-view", IN_VIEW)
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), script))

    dom = dump_dom(path, tmp_path, size="1280,800")
    wide = noted(dom, "data-lines")
    assert wide["page"] == 1280 and len(wide["heights"]) == 32 and wide["scroll"] <= wide["page"], wide
    assert set(wide["rows"]) == {1}, wide  # a song a line
    # 30 px a line with its buttons, no more: a mouse's icon tiles are 30 px, a pixel's slack.
    assert max(wide["heights"]) <= 31, wide
    # Read down under the bar, a laptop's screen (713 px of it the page's) holds about twenty lines and the names of
    # their artists: 18 and 3 today, with their buttons, a line to spare.
    view = noted(dom, "data-view")
    assert abs(view["top"] - view["under"]) <= 1 and view["screen"] == wide["screen"], view
    assert view["lines"] >= 17 and view["lines"] + view["heads"] >= 20, view

    for touch in (False, True):
        phone = noted(dump_dom(path, tmp_path, size="390,844", touch=touch), "data-lines")
        assert (phone["page"], phone["screen"]) == (390, 844) and phone["scroll"] <= phone["page"], phone
        assert max(phone["rows"]) <= 2, (touch, phone)  # two lines a song at most
        assert all(w >= phone["page"] - 40 for w in phone["widths"]), phone
        assert phone["screen"] // max(phone["heights"]) >= (8 if touch else 10), (touch, phone)
    # Sorted by title, every line is folded, its artist over its title: each says its own, whole or 40 px of it at the
    # least, in two rows (the buttons span both, their middle a third "row" of the count), 68 px at most.
    flat = noted(dump_dom(path, tmp_path, "#sort=title", size="390,844"), "data-lines")
    assert max(flat["rows"]) <= 3 and max(flat["heights"]) <= FOLDED_LINE[1] and flat["scroll"] <= flat["page"], flat
    assert all(shown >= min(whole, 40) for shown, whole in zip(flat["artists"], flat["whole"])), flat
    tablet = noted(dump_dom(path, tmp_path, size="1280,800", touch=True), "data-lines")
    assert set(tablet["rows"]) == {1}, tablet  # one line each, as with a mouse


# Clicks through what a line offers on the served page, and notes each step: Pick the match opens the picker under
# its "⋯", the focus on the first candidate; Remove… counts down on the line, the focus on Undo, which keeps the
# song; + New songbook (Select) puts a box on each line; Add to a songbook picks the song in it.
LINE_CLICKS = "(() => {" + cards.KIT + """
  const notes = {};
  const lineOf = (title) => Array.from(document.querySelectorAll("#list article.line"))
    .find((l) => l.querySelector("h3").textContent === title);
  const say = () => document.body.setAttribute("data-clicks", JSON.stringify(notes));
  for (const title of ["Wonderwall", "Yesterday"]) openCardOf(lineOf(title));  // the cards the DOM is read for
  const crep = lineOf("Crep");
  crep.querySelector(".line-action .line-pick").click();
  setTimeout(() => {
    const at = document.activeElement;
    notes.pick = { panel: !cardOf(crep).hidden, open: cardOf(crep).querySelector("details.picker").open,
                   expanded: crep.querySelector(".line-more").getAttribute("aria-expanded"),
                   focus: at && at.name === "pick" ? at.value : null };
    const soda = lineOf("De Música Ligera");
    const sodaCard = openCardOf(soda);
    sodaCard.querySelector(".tile-sheet > button.tile-more").click();  // its sheet's drawer: its downloads
    sodaCard.querySelector("form.remove button").click();
    const line = soda.querySelector(".progress");
    notes.countdown = { text: line.textContent, focus: document.activeElement.textContent,
                        waits: sodaCard.querySelector("form.remove button").disabled };
    document.activeElement.click();  // Undo
    notes.undone = { text: soda.querySelector(".progress").textContent,
                     focus: document.activeElement.getAttribute("aria-label") || document.activeElement.textContent,
                     sends: !sodaCard.querySelector("form.remove button").disabled };
    document.querySelector(".new-book").click();
    const boxes = Array.from(document.querySelectorAll("#list article.line .pick")).filter((p) => p.checkVisibility());
    const r = boxes[0].getBoundingClientRect();
    notes.select = { boxes: boxes.length, lines: document.querySelectorAll("#list article.line").length,
                     size: [Math.round(r.width), Math.round(r.height)] };
    document.querySelector(".pick-done").click();
    const queued = lineOf("Bohemian Rhapsody");
    Array.from(openCardOf(queued).querySelectorAll("button")).find((b) => b.title === "Add to a songbook").click();
    notes.book = { selecting: document.body.classList.contains("selecting"),
                   count: document.querySelector(".pick-count").textContent, picked: queued.classList.contains("picked") };
    say();
  }, 50);
})();
"""


@in_chromium
def test_every_action_a_card_had_is_on_the_line_or_its_menu(conn, cfg, tmp_path):
    from helpers.targets import noted

    controls, s = served_states(conn, cfg)
    put(cfg, s["soda"], "lyrics.txt")
    overrides = Overrides(transpose={s["soda"].key: -2})
    html = build_library_page(conn, cfg, overrides, NOW, controls=controls)
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(html, LINE_CLICKS)), tmp_path)
    shown = listing(dom)
    assert shown.count('<article class="line') == 5 and '<article class="card' not in shown
    assert '<article class="row' not in shown

    # In review, with candidates: Pick the match is its button, the picker under its "⋯".
    crep = line_with_card(dom, "Crep")
    assert re.search(r'<div class="line-action"><button class="btn small line-pick"[^>]*>Pick the match</button>', crep)
    assert ">Needs review<" in crep and "Review first" not in crep and "/fetch" not in crep
    assert re.search(r'<form[^>]*action="/review"', cards.card_of(dom, "Crep"))
    # Being removed: it says so where its button was, with no fetch and no other removal.
    going = line_with_card(dom, "Wonderwall")
    assert re.search(r'<div class="line-action"><a class="line-busy" href="#tab=requests"[^>]*>Removing…</a>', going)
    assert "/fetch" not in going and "/remove" not in going
    # Its request queued: its line says how it goes, a line of its own, Details and all.
    queued = line_with_card(dom, "Bohemian Rhapsody")
    line = re.search(r'<p class="progress"[^>]*>(.*?)</p>', queued, re.S)
    assert line and 'role="status"' in line.group(0) and "Queued behind 1 request…" in line.group(1)
    assert 'href="jobs?job=4#job-4"' in line.group(1) and "/fetch" not in queued
    # Not found: Fetch now still asks; no badge; in its card, UG's mark says it had nothing, it looks in the index, and
    # finds the chords elsewhere.
    lost = line_without_card(dom, "Yesterday")
    assert re.search(r'<div class="line-action"><form[^>]*action="/fetch"', lost) and ">Not found<" not in lost
    menu = cards.card_of(dom, "Yesterday")
    assert 'data-source="ug" data-state="none"' in menu
    assert re.search(rf'href="/review\?song={s["lost"].id}"[^>]*>Look in the catalogue</a>', menu)
    assert "Find the chords" in menu
    # Found: a button for its sheet and its key on the line, no other action and no badge; its files, its key in
    # words, its transposition, Add to a songbook and Remove under its chevron.
    soda = line_with_card(dom, "De Música Ligera")
    assert re.search(r'<div class="line-action"></div>', soda), soda
    assert re.search(r'<span class="line-key"[^>]*>', soda) and "Key A minor (from the tab)" in soda
    top = line_without_card(dom, "De Música Ligera")
    assert [said for _, said in play_links(top)] == ["Open the chords of De Música Ligera, from UG"]
    assert 'class="badge' not in top
    menu = cards.card_of(dom, "De Música Ligera")
    assert 'aria-label="Download the Text of De Música Ligera"' in menu and "−2" in menu
    assert 'aria-label="Open the lyrics of De Música Ligera"' in menu and "Guitar Pro" not in menu
    assert 'title="Add to a songbook"' in menu and re.search(r'<form[^>]*action="/remove"', menu)

    clicks = noted(dom, "data-clicks")
    assert clicks["pick"] == {"panel": True, "open": True, "expanded": "true", "focus": "radiohead/creep"}, clicks
    assert clicks["countdown"]["text"].startswith("Removing in 5 s") and clicks["countdown"]["focus"] == "Undo", clicks
    assert clicks["countdown"]["waits"] is True
    assert clicks["undone"] == {"text": "Not removed", "focus": "Remove De Música Ligera", "sends": True}, clicks  # back on Remove
    assert clicks["select"] == {"boxes": 5, "lines": 5, "size": [44, 44]}, clicks
    assert clicks["book"] == {"selecting": True, "count": "1 selected", "picked": True}, clicks


@in_chromium
def test_filters_key_sort_and_letters_work_on_the_lines(conn, cfg, tmp_path):
    for tab_id, (artist, title, key) in enumerate((("Queen", "Bohemian Rhapsody", "Bb"),
                                                    ("Queen", "Don't Stop Me Now", "F"),
                                                    ("ABBA", "Dancing Queen", "A"),
                                                    ("Radiohead", "Creep", "G")), start=1):
        s = add_song(conn, artist, title)
        keep_sheet_json(conn, cfg, s, "Words\n", raw={"tonality_name": key}, tab_id=tab_id)
        update_song(conn, s.id, status="found" if tab_id != 4 else "wanted")
    path = write_library_page(cfg.library_dir, page(conn, cfg))

    def shown(fragment):
        found = listing(dump_dom(path, tmp_path, fragment))
        assert '<article class="card' not in found and '<article class="row' not in found
        return found

    assert titles_in(shown("")) == ["Dancing Queen", "Bohemian Rhapsody", "Don't Stop Me Now", "Creep"]  # by artist
    assert titles_in(shown("#key=G")) == ["Creep"]
    assert titles_in(shown("#show=wanted")) == ["Creep"]
    assert titles_in(shown("#q=dancing")) == ["Dancing Queen"]
    # Sorted by title or by when they came, the lines stand alone, each with its artist (a search, as a header's is).
    by_title = shown("#sort=title")
    assert titles_in(by_title) == ["Bohemian Rhapsody", "Creep", "Dancing Queen", "Don't Stop Me Now"]
    assert 'class="artist"' not in by_title  # no artist's group
    assert re.search(r'<button class="artist artist-search line-by"[^>]*><span class="artist-name">ABBA</span>',
                     line_of(by_title, "Dancing Queen"))
    assert titles_in(shown("#sort=recent")) == ["Creep", "Dancing Queen", "Don't Stop Me Now", "Bohemian Rhapsody"]
    # Whatever the search or a filter leaves out, an artist's header counts every song of theirs you have.
    for fragment, heads, titles in (("#q=bohemian", ["Queen · yours 2"], ["Bohemian Rhapsody"]),
                                    ("#key=F", ["Queen · yours 2"], ["Don't Stop Me Now"]),
                                    ("#q=queen", ["ABBA · yours 1", "Queen · yours 2"],
                                     ["Dancing Queen", "Bohemian Rhapsody", "Don't Stop Me Now"])):
        found = shown(fragment)
        assert ([re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", found, re.S)],
                titles_in(found)) == (heads, titles), fragment
    # The letters jump to an artist's group by artist, to a title's first line by title, once 40 songs show.
    for n in range(36):
        add_song(conn, "Radiohead", f"Song {n:02d}")
    path = write_library_page(cfg.library_dir, page(conn, cfg))
    strip = lambda fragment: re.findall(r"<button[^>]*>([^<]+)</button>",  # noqa: E731
                                        re.search(r'<nav[^>]*id="jump"[^>]*>(.*?)</nav>',
                                                  dump_dom(path, tmp_path, fragment), re.S).group(1))
    assert strip("") == ["A", "Q", "R"] and strip("#sort=title") == ["B", "C", "D", "S"]


# Clicks the A-Z strip's "R", then notes where the focus went.
JUMP_TO_R = """(() => {
  const r = Array.from(document.querySelectorAll("#jump button")).find((b) => b.textContent === "R");
  if (!r || r.closest("[hidden]")) return null;
  r.click();
  const at = document.activeElement;
  return at.matches("section.artist") ? at.dataset.artist + ":" + at.querySelector("h2").textContent : at.tagName;
})()"""


@in_chromium
def test_there_is_no_cards_rows_switch(conn, cfg, tmp_path):
    from helpers.targets import noted, noting

    from caracole.library_page import _PAGE_SCRIPT

    for n in range(20):
        add_song(conn, "The Beatles", f"Song {n:02d}")
        add_song(conn, "Radiohead", f"Tune {n:02d}")
    html = page(conn, cfg)
    for gone in ('id="view-toggle"', 'id="view-panel"', "data-view=", ">Cards<", ">Rows<"):
        assert gone not in html, gone
    for name in ("makeCard", "songRow", "rowFor", "VIEWS"):  # cardFor is a line's card now, made as it opens
        assert not re.search(rf"\b{name}\b", _PAGE_SCRIPT), name
    script = (noting("data-jump", JUMP_TO_R) + 'document.querySelector("[data-show=all]").click();\n'
              + noting("data-hash", "location.hash"))
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(html, script)), tmp_path, "#view=rows&q=song")
    # An address from before, Rows and all, opens the lines, and the address forgets the view once it changes.
    shown = listing(dom)
    assert shown.count('<article class="line') == 20 and '<article class="row' not in shown
    assert '<article class="card' not in shown
    assert noted(dom, "data-hash") == "#q=song"
    # The letters: R's group takes the focus, so the next Tab goes on from there.
    dom = dump_dom(write_library_page(cfg.library_dir, with_script(html, script)), tmp_path)
    assert noted(dom, "data-jump") == "radiohead:Radiohead · yours 20"


@pytest.mark.parametrize("size", ["390,844", "1280,800"])
@in_chromium
def test_lines_meet_touch_and_contrast(conn, cfg, tmp_path, size):
    from helpers.targets import ARTIST_NAMES, UNFOLD, noted, noting, small_targets, weak_edges

    # Every line's "⋯" open, so what each holds is measured too. The search field is the bar's, which another
    # change redraws.
    # An artist's name on its band is the one control that may be 24 px, not 44.
    # A site's mark at a card's foot is 44 px tall and as wide as the mark (the owner's one row of marks, the card pass
    # of 2026-12-01).
    script = (UNFOLD + noting("data-short", small_targets(ARTIST_NAMES))
              + noting("data-floor", small_targets("", least=24))
              + noting("data-weak", weak_edges("#q")))
    html = with_script(every_control(conn, cfg), script)
    dom = dump_dom(write_library_page(cfg.library_dir, html), tmp_path, size=size, touch=True)
    assert re.search(r'class="line-panel song-card"[^>]*id="line-more-\d+"(?! hidden)', dom)
    short, floor, weak = noted(dom, "data-short"), noted(dom, "data-floor"), noted(dom, "data-weak")
    assert short == [] and floor == [] and weak == [], (short, floor, weak)


# The contrast of what a line says against what is behind it, and of its group's heading: WCAG's ratio of each
# text's colour to the first solid background under it; and of a button of what a line holds, its glyph.
READS = """(() => {
  const rgb = (text) => (/^rgba?\\(([\\d.]+),\\s*([\\d.]+),\\s*([\\d.]+)(?:,\\s*([\\d.]+))?\\)$/.exec(text) || []).slice(1)
    .map(Number);
  const lum = (c) => {
    const f = (v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const behind = (n) => {
    for (let at = n; at; at = at.parentElement) {
      const c = rgb(getComputedStyle(at).backgroundColor);
      if (c.length && !(c[3] < 1)) return c;  // no alpha, or a whole one
    }
    return [255, 255, 255];
  };
  const ratio = (n) => {
    const [hi, lo] = [lum(rgb(getComputedStyle(n).color)), lum(behind(n))].sort((a, b) => b - a);
    return Math.round((hi + 0.05) / (lo + 0.05) * 100) / 100;
  };
  const first = (selector) => document.querySelector("#list " + selector);
  const read = {};
  for (const [name, selector] of [["title", ".line-title h3"], ["status", ".line-status .badge"],
      ["key", ".line-key"], ["mark", ".line-panel .source.letters"], ["artist", "section.artist h2 .artist-name"],
      ["counts", ".artist-counts"]]) {
    read[name] = first(selector) ? ratio(first(selector)) : null;
  }
  const play = first(".line-plays .play");
  read.play = play && play.checkVisibility() ? ratio(play) : null;
  read.box = Math.round(lum(behind(first("article.line"))) * 1000) / 1000;
  return read;
})()"""


@in_chromium
def test_the_lines_read_in_dark_mode(conn, cfg, tmp_path):
    from helpers.targets import UNFOLD, noted, noting, weak_edges

    sourced_library(conn, cfg)  # marks of every kind: an icon, LaCuerda's letters, the audio's glyph
    # The lines read closed; a card's mark (LaCuerda's letters) once the cards are open, as they are made then.
    script = (noting("data-reads", READS) + UNFOLD + noting("data-opened", READS)
              + noting("data-weak", weak_edges("#q")))
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), script))
    for size, scheme in (("390,844", "light"), ("390,844", "dark"), ("1280,800", "light"), ("1280,800", "dark")):
        dom = dump_dom(path, tmp_path, size=size, media={"prefers-color-scheme": scheme})
        reads = noted(dom, "data-reads")
        assert reads["mark"] is None, reads  # closed, a card is not made yet
        reads["mark"] = noted(dom, "data-opened")["mark"]
        texts = {name: value for name, value in reads.items() if name not in ("box", "play")}
        assert all(value is not None and value >= 4.5 for value in texts.values()), (size, scheme, reads)
        # A button of what a line holds, on a phone too: a graphic (WCAG 1.4.11).
        assert reads["play"] >= 3, (size, scheme, reads)
        assert (reads["box"] < 0.05) if scheme == "dark" else (reads["box"] > 0.8), (scheme, reads)  # no white box at night
        assert noted(dom, "data-weak") == [], scheme


def test_the_page_data_holds_the_sites(conn, cfg):
    from caracole.library_page import WebControls
    from caracole.sites import SITES

    add_song(conn, "Radiohead", "Creep")
    for html in (page(conn, cfg), build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))):
        sites = data_of(html)["sites"]
        assert [s["key"] for s in sites["list"]] == [s.key for s in SITES]
        assert sites["songs"] == 1


def test_building_the_page_sends_no_request(conn, cfg, monkeypatch):
    import caracole.commands._common as common

    def no_requests(*args, **kwargs):
        raise AssertionError("the library page asked for a transport")

    monkeypatch.setattr(common, "transport_for", no_requests)
    add_song(conn, "Radiohead", "Creep")
    assert data_of(page(conn, cfg))["sites"]["list"]


def test_the_viewport_lets_the_keyboard_resize_the_page(conn, cfg):
    from caracole.library_page import WebControls

    meta = '<meta name="viewport" content="width=device-width, initial-scale=1, interactive-widget=resizes-content">'
    assert meta in page(conn, cfg)
    assert meta in build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
