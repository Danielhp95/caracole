import base64
import hashlib
import json
import re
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
    assert set(audio) == {"ok", "why", "limit", "too_big", "video_limit", "video_too_big"}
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
    from caracole.audio_store import AUDIO_MAX, TOO_BIG, VIDEO_TOO_BIG
    from caracole.config import AutochordsConfig
    from caracole.library_page import WebControls

    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    served = data_of(html)["server"]
    assert served["audio"] == {"ok": False, "why": "auto-chords isn't installed", "limit": 0, "too_big": "",
                               "video_limit": 0, "video_too_big": ""}
    assert list(served)[-2:] == ["audio", "lyricsSearch"]
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    able = replace(cfg, ytdlp_bin=str(tmp_path / "no-yt-dlp"), autochords=AutochordsConfig(**files))
    html = build_library_page(conn, able, Overrides(), NOW, controls=WebControls(csrf="tok"))
    # Its refusal of a file past the limit in audio_store's words, which the page says before sending one.
    assert data_of(html)["server"]["audio"] == {"ok": True, "why": None, "limit": AUDIO_MAX, "too_big": TOO_BIG,
                                                    "video_limit": 0, "video_too_big": VIDEO_TOO_BIG}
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


def test_a_video_is_the_chords_source_only_once_the_sheet_is_heard_from_it(conn, cfg, tmp_path, monkeypatch):
    # An auto sheet kept while a newer video's audio waits for auto-chords: the card credits that video only after.
    from helpers.fake_ytdlp import route_on

    from caracole.db import kv_set_json
    from caracole.versions import upsert_version

    on, _ = route_on(cfg, tmp_path, monkeypatch)
    song = add_song(conn, "Radiohead", "Creep")
    update_song(conn, song.id, match_decision="not_found")
    audio = on.cache_dir / "youtube" / f"{song.id}-XFkzRNyygfk.m4a"
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"aac")
    mtime = audio.stat().st_mtime
    kv_set_json(conn, f"youtube:{song.id}", {"video": {"id": "XFkzRNyygfk", "title": "Creep"}, "source": "search",
                                             "audio": str(audio)})
    v = upsert_version(conn, provider="auto", tab_id=str(song.id), song_id=song.id, slot="sheet", kind="auto",
                       rating=0, votes=0, version=1, label=None, url="u", raw={}, now="x")
    keep_file(conn, on.library_dir, song=song, version_id=v, name="sheet (auto).txt", data=b"x", rank=1)
    for heard_at, heard in ((mtime - 60, None), (mtime, True)):
        update_song(conn, song.id, status="found", audio_path=str(audio), audio_mtime=mtime, autochords_mtime=heard_at)
        said = songs_of(page(conn, on))[song.display]
        assert said["auto"] is True and said["youtube"]["video"]["label"] == "Creep"
        assert said["youtube"].get("heard") is heard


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
    # Look everything up again a row of its Find or make; Use LaCuerda's sheet a row of the sheet's drawer, made as
    # the drawer opens (the card pass of 2026-12-01), below.
    assert len(camaron) == 1
    assert all('name="csrf" value="tok"' in f and f'name="song" value="{found.id}"' in f for f in camaron)
    assert 'name="lacuerda"' not in camaron[0]
    assert 'aria-label="Look everything up again for Como Camarón by Estopa"' in camaron[0]
    assert len(forms["Creep"]) == 1  # LaCuerda has none of it that we know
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


def with_script(html: str, script: str) -> str:
    """The page with a test's script after its own, allowed by its hash."""
    csp = csp_of(html)
    html = html.replace(csp, csp.replace("script-src ", f"script-src {sha(script)} "))
    return html.replace("</body>", f"<script>{script}</script>\n</body>")


# Sheets for the progressions: in C, a verse vi IV I V, a bridge IV V I and an outro on one chord; the same
# verse read in A minor; a blues I IV V; and one with none.
PROGRESSIONS = {
    "pop": ("{title: Synthetic Song}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
            "{comment: Bridge}\n[F]e [G]f [C]g\n{comment: Outro}\n[C]end\n"),
    "minor": "{title: In A Minor}\n{key: Am}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n",
    "blues": "{title: Blues}\n{key: C}\n{comment: Verse}\n[C]a [F]b [G]c\n",
}


# --- the picker: a song in review's candidates, in a real browser -------------------------------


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


# --- a song's title opens its sheet, as its line's button, the primary one, does ------------------------


# --- a line opens its sheet from one button; its other files wait under its "⋯" ---------------------------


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


# --- touch and edges: a thumb's targets, and fields an eye can find ------------------------------------


def row_of(shown: str, title: str) -> str:
    found = re.search(r'<article class="row"[^>]*>(?:(?!</article>).)*?' + re.escape(title) + r".*?</article>",
                      shown, re.S)
    assert found, shown[-2000:]
    return found.group(0)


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


def attribute_of(dom: str, name: str):
    import html as html_module

    found = re.search(rf'<body[^>]*\b{name}="([^"]*)"', dom)
    assert found, dom[-2000:]
    return json.loads(html_module.unescape(found.group(1)))


# --- lines on the served page: every state a card showed -----------------------------------------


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


# --- the header on a phone, and the bar that stays at the top ----------------------------------------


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
