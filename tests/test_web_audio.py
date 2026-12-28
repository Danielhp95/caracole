"""caracole/web/audio_routes.py: an audio file uploaded from the library page, and its song's sheet queued.

The routes stage the file (audio_store.py, tested in test_audio_store.py) and queue ``caracole audio --upload``
(audio_sheet.py, tested in test_audio_sheet.py); here the queue records the commands, and nothing runs. "Able" is a
caracole that can make chords of audio: auto-chords' packages taken to be there, and its model files; no yt-dlp.
"""

import http.client
import io
import json
import threading
from dataclasses import replace
from types import SimpleNamespace
from urllib.parse import quote, urlencode

import pytest
from conftest import add_song
from helpers.audio_files import audio, given, write
from helpers.videos import FFMPEG, clip, cut, needs_ffmpeg
from test_peer_push import Served
from test_web_youtube import keep_human_sheet

import caracole.youtube_fetch as yf
from caracole import audio_store
from caracole.config import AutochordsConfig
from caracole.normalize import identity_key
from caracole.songs import update_song
from caracole.web.app import Request, WebApp
from caracole.web.jobs import (
    AUDIO_KEEP,
    AUDIO_REMOVE,
    AUDIO_SHEET,
    JobQueue,
    audio_keep_steps,
    audio_remove_steps,
    audio_sheet_steps,
)

HOST = "localhost:8737"
ALLOWED = frozenset({"localhost", "127.0.0.1", "::1"})
BYTES = "application/octet-stream"
NICK = ("Nick Cani", "Vikingos veganos")


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, args, emit):
        self.calls.append(list(args))
        return 0


@pytest.fixture(autouse=True)
def room(monkeypatch):
    """Room on the disk for every file staged (audio_store's ``ROOM`` is a GiB)."""
    monkeypatch.setattr(audio_store, "disk_usage", lambda path: SimpleNamespace(total=10**15, used=0, free=10**15))


@pytest.fixture
def able(cfg, tmp_path, monkeypatch):
    """A config this caracole can make chords of audio with: no yt-dlp is needed."""
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    return replace(cfg, ytdlp_bin=str(tmp_path / "no-yt-dlp-here"), autochords=AutochordsConfig(**files))


@pytest.fixture
def queue():
    return JobQueue(Recorder(), limit=3)


def app_for(cfg, queue):
    return WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")


def upload(app, data: bytes, name: str = "vikingos.mp3", **headers):
    """``POST /audio/upload`` as the page's script sends it: the file's bytes, the form token in its header."""
    sent = {"host": HOST, "content-type": BYTES, "sec-fetch-site": "same-origin", "origin": f"http://{HOST}",
            "accept": "application/json", "x-caracole-form-token": "tok"} | headers
    sent = {k: v for k, v in sent.items() if v is not None}
    return app.handle(Request("POST", f"/audio/upload?name={quote(name)}", sent, data))


def upload_for(app, data: bytes, song: str):
    """``POST /audio/upload`` from a song's card: ``song`` the query's song and identity, after the file's name."""
    sent = {"host": HOST, "content-type": BYTES, "sec-fetch-site": "same-origin", "origin": f"http://{HOST}",
            "accept": "application/json", "x-caracole-form-token": "tok"}
    return app.handle(Request("POST", f"/audio/upload?name=anything.mp3&{song}", sent, data))


def post(app, fields, to="/audio", **headers):
    sent = {"host": HOST, "content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin",
            "origin": f"http://{HOST}", "accept": "application/json"} | headers
    return app.handle(Request("POST", to, sent, urlencode({"csrf": "tok"} | fields).encode("utf-8")))


def drop(app, doc):
    sent = {"host": HOST, "content-type": "application/json", "sec-fetch-site": "same-origin",
            "origin": f"http://{HOST}", "accept": "application/json", "x-caracole-form-token": "tok"}
    return app.handle(Request("POST", "/audio/drop", sent, json.dumps(doc).encode()))


def answer(response):
    return json.loads(response.body)


def staged_ids(cfg) -> set[str]:
    folder = cfg.state_dir / "audio"
    return {p.name[len(".upload-"):][:16] for p in folder.iterdir()
            if p.name.startswith(".upload-")} if folder.exists() else set()


def tagged(tmp_path, fmt="MP3", **tags) -> bytes:
    return write(tmp_path / "made" / f"x.{fmt.lower()}", fmt, 198.2, **tags).read_bytes()


# --- the upload -------------------------------------------------------------------------------------------------


def test_an_upload_needs_the_form_token_and_is_refused_unread_past_the_limit(able, queue, tmp_path):
    app = app_for(able, queue)
    data = audio("MP3", 10.0)
    response = upload(app, data, **{"x-caracole-form-token": None})
    assert response.status == 403 and answer(response)["reload"] is True
    assert upload(app, data, origin="http://evil.example", **{"sec-fetch-site": "cross-site"}).status == 403
    assert upload(app, data, **{"content-type": "audio/mpeg"}).status == 415  # a bytes route's kind alone
    assert staged_ids(able) == set()
    serving = Served(app)
    try:
        conn = http.client.HTTPConnection("127.0.0.1", serving.server.server_address[1], timeout=10)
        try:  # a video's 1 GiB and a byte, claimed: answered at once, unread
            conn.putrequest("POST", "/audio/upload?name=big.wav")
            conn.putheader("Content-Type", BYTES)
            conn.putheader("X-Caracole-Form-Token", "tok")
            conn.putheader("Content-Length", str(audio_store.VIDEO_MAX + 1))
            conn.endheaders()
            assert conn.getresponse().status == 413
        finally:
            conn.close()
        status, _, body = serving.ask("POST", "/audio/upload?name=vikingos.mp3", data, kind=BYTES)
        assert status == 200, body
    finally:
        serving.close()
    assert len(staged_ids(able)) == 1


def test_an_upload_of_a_non_audio_file_is_415(able, queue):
    app = app_for(able, queue)
    for data in (b"<html>not a song</html>", b"ID3" + b"\0" * 200):  # a page; an ID3 tag over nothing
        response = upload(app, data, "song.mp3")
        assert response.status == 415, response.body
        assert answer(response) == {"error": audio_store.NOT_AUDIO}
    assert upload(app, b"", "song.mp3").status == 400
    response = upload(app, audio("MP3", 1.0), "")
    assert response.status == 400 and answer(response) == {"error": audio_store.NO_NAME}
    assert staged_ids(able) == set()


def test_a_file_longer_than_30_minutes_or_with_no_room_is_refused_as_data(able, queue, monkeypatch):
    app = app_for(able, queue)
    response = upload(app, audio("WAV", audio_store.MAX_SECONDS + 1), "long.wav")
    assert response.status == 422 and answer(response) == {"error": audio_store.TOO_LONG}
    monkeypatch.setattr(audio_store, "disk_usage", lambda path: SimpleNamespace(total=10**9, used=0, free=10**6))
    response = upload(app, audio("MP3", 1.0))
    assert response.status == 507 and answer(response) == {"error": audio_store.NO_ROOM}


def test_an_upload_answers_its_guess_and_the_librarys_song(able, queue, conn, tmp_path):
    app = app_for(able, queue)
    data = tagged(tmp_path, artist="Nick Cani", title="Vikingos veganos (Official Audio)", album="Pruebas")
    response = upload(app, data, "../../etc/03 whatever.mp3")
    assert response.status == 200, response.body
    said = answer(response)
    assert len(said["upload"]) == 16 and said["upload"] in staged_ids(able)
    assert said["name"] == "03 whatever.mp3"  # a name to show, never a path
    assert (said["size"], said["format"]) == (len(data), "MP3") and abs(said["duration"] - 198.2) < 1  # MP3's frames
    assert said["tags"] == {"artist": "Nick Cani", "title": "Vikingos veganos (Official Audio)", "album": "Pruebas"}
    assert said["guess"] == {"artist": "Nick Cani", "title": "Vikingos veganos"}
    assert said["song"] is None  # not in the library

    song = add_song(conn, *NICK)
    said = answer(upload(app, data))
    assert said["song"] == {"id": song.id, "display": "Nick Cani - Vikingos veganos", "identity": song.key,
                            "has_sheet": False, "sheet": None, "audio": None}
    given(conn, able.state_dir, song)  # a file given before
    assert answer(upload(app, data))["song"]["audio"] == "upload"
    bought = tmp_path / "Music" / "vikingos.flac"
    bought.parent.mkdir()
    bought.write_bytes(audio("FLAC"))
    update_song(conn, song.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
    assert answer(upload(app, data))["song"]["audio"] == "purchase"  # the file will replace it
    keep_human_sheet(conn, able, song)
    shown = answer(upload(app, data))["song"]
    assert shown["has_sheet"] is True and shown["sheet"].startswith("Nick%20Cani/Vikingos%20veganos/sheet.")

    # No tags: the file's own name, less its track number, read as a query is.
    said = answer(upload(app, audio("WAV", 2.0), "07 - Nick Cani - Vikingos veganos.wav"))
    assert said["guess"] == {"artist": "Nick Cani", "title": "Vikingos veganos"} and said["song"]["id"] == song.id
    said = answer(upload(app, audio("WAV", 2.0), "07 Vikingos.wav"))
    assert said["guess"] == {"artist": "", "title": "Vikingos"} and said["song"] is None


def test_a_new_upload_lets_go_of_an_earlier_one_no_job_names(able, queue):
    app = app_for(able, queue)
    first = answer(upload(app, audio("MP3")))["upload"]
    second = answer(upload(app, audio("MP3")))["upload"]
    assert staged_ids(able) == {second} and first != second
    post(app, {"upload": second, "artist": NICK[0], "title": NICK[1]})
    third = answer(upload(app, audio("MP3")))["upload"]
    assert staged_ids(able) == {second, third}  # the one a waiting job names stays


# --- the sheet --------------------------------------------------------------------------------------------------


def test_make_sheet_queues_one_job_by_id_never_by_path(able, queue, conn):
    app = app_for(able, queue)
    up = answer(upload(app, audio("MP3", 198.0), "song.mp3"))["upload"]
    response = post(app, {"upload": up, "artist": NICK[0], "title": NICK[1]})
    assert response.status == 200, response.body
    view = answer(response)["job"]
    assert view["kind"] == "song" and view["line"]["text"] == "Queued"
    [job] = queue.snapshot()
    assert job.song_key == AUDIO_SHEET + identity_key(*NICK) and job.display == "Nick Cani - Vikingos veganos"
    assert job.title == "Sheet from an audio file: Nick Cani - Vikingos veganos"
    assert [(s.label, s.args) for s in job.steps] == audio_sheet_steps("Nick Cani - Vikingos veganos", up)
    assert job.steps[0].args == ("audio", "--progress", f"--upload={up}", "--song=Nick Cani - Vikingos veganos")
    assert not any(str(able.state_dir) in arg for arg in job.steps[0].args)
    assert job.from_audio and not job.lane
    assert [s.name for s in job.stages] == ["song", "audio", "lyrics", "vocals", "words", "chords", "pdf", "pages"]
    # A new song's line written first, with the file's length (and its album, when it has one).
    assert "Nick Cani - Vikingos veganos | 3:18" in able.wanted_file.read_text(encoding="utf-8")
    queue.run_pending()
    assert queue._runner.calls == [list(job.steps[0].args)]

    # A song of the library, by its id and identity; a purchase linked is no refusal.
    song = add_song(conn, "Nick Cani", "Otra")
    update_song(conn, song.id, audio_path="/music/otra.mp3", audio_mtime=1.0)
    up = answer(upload(app, audio("MP3")))["upload"]
    response = post(app, {"upload": up, "song": str(song.id), "identity": song.key})
    assert response.status == 200, response.body
    assert queue.snapshot()[0].steps[0].args == ("audio", "--progress", f"--upload={up}", "--song=Nick Cani - Otra")
    assert post(app, {"upload": up, "song": str(song.id), "identity": "someone/else"}).status == 409


@pytest.mark.parametrize("upload_id,status", [("", 400), ("../../etc/passwd", 400), ("0123456789abcdef", 404)])
def test_an_upload_that_isnt_staged_is_refused(able, queue, upload_id, status):
    response = post(app_for(able, queue), {"upload": upload_id, "artist": NICK[0], "title": NICK[1]})
    assert response.status == status and "error" in answer(response)
    assert queue.snapshot() == [] and not able.wanted_file.exists()


def test_an_ignored_song_is_refused_and_one_with_a_sheet_is_not(able, queue, conn):
    app = app_for(able, queue)
    up = answer(upload(app, audio("MP3")))["upload"]
    other = add_song(conn, "Nick Cani", "Ignorada")
    able.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    able.overrides_file.write_text('[ignore]\nsongs = ["Nick Cani - Ignorada"]\n', encoding="utf-8")
    response = post(app, {"upload": up, "song": str(other.id)})
    assert response.status == 409 and "ignored" in answer(response)["error"]
    assert queue.snapshot() == []
    # A human sheet is no refusal since the owner's choice of 2026-12-04: its auto sheet is made beside it.
    song = add_song(conn, *NICK)
    keep_human_sheet(conn, able, song)
    response = post(app, {"upload": up, "song": str(song.id), "identity": song.key})
    assert response.status == 200, answer(response)
    assert len(queue.snapshot()) == 1


def test_a_file_is_only_kept_with_no_sheet_made_wherever_caracole_makes_none(cfg, queue, conn, monkeypatch):
    # The recording alone, for the song's sheet to play: no model is needed, so neither the card's upload nor the ask
    # is refused where this caracole makes no chords; "+", which makes a sheet, still is.
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    app = app_for(cfg, queue)
    song = add_song(conn, *NICK)
    names = {"song": str(song.id), "identity": song.key}
    up = answer(upload_for(app, audio("MP3"), urlencode(names)))["upload"]
    assert post(app, {"upload": up} | names).status == 409 and queue.snapshot() == []
    response = post(app, {"upload": up, "keep": "1"} | names)
    assert response.status == 200, response.body
    job = queue.snapshot()[0]
    assert job.song_key == AUDIO_KEEP + song.key
    assert [(s.label, s.args) for s in job.steps] == audio_keep_steps(song.display, up)
    other = answer(upload_for(app, audio("WAV"), urlencode(names)))["upload"]
    assert answer(post(app, {"upload": other, "keep": "1"} | names))["job"]["id"] == job.id
    assert staged_ids(cfg) == {up}  # a second file asked for while one waits is let go, as Make sheet's is


def test_a_sheet_from_the_recording_the_song_has_names_no_upload(able, queue, conn):
    app = app_for(able, queue)
    song = add_song(conn, *NICK)
    names = {"linked": "1", "song": str(song.id), "identity": song.key}
    assert post(app, names).status == 409 and queue.snapshot() == []  # it has none
    update_song(conn, song.id, audio_path="/music/vikingos.mp3", audio_mtime=1.0)
    assert post(app, names | {"identity": "someone/else"}).status == 409
    assert post(app, {"linked": "1", "artist": NICK[0], "title": NICK[1]}).status == 400  # a song of the library's
    response = post(app, names)
    assert response.status == 200, response.body
    job = queue.snapshot()[0]
    assert job.song_key == AUDIO_SHEET + song.key and not able.wanted_file.exists()
    assert [(s.label, s.args) for s in job.steps] == audio_sheet_steps(song.display)
    no_models = app_for(replace(able, autochords=AutochordsConfig()), queue)
    assert post(no_models, names).status == 409


def test_a_songs_recording_is_removed_but_never_a_bought_one(cfg, queue, conn):
    app = app_for(cfg, queue)  # no chords needed
    song = add_song(conn, *NICK)
    names = {"song": str(song.id), "identity": song.key}
    assert post(app, names, to="/audio/remove").status == 409  # none
    update_song(conn, song.id, audio_path="/music/vikingos.mp3", audio_mtime=1.0)
    response = post(app, names, to="/audio/remove")
    assert response.status == 409 and "vikingos.mp3" in answer(response)["error"] and queue.snapshot() == []
    given(conn, cfg.state_dir, song)
    assert post(app, names | {"identity": "someone/else"}, to="/audio/remove").status == 409
    assert post(app, names, to="/audio/remove").status == 200
    job = queue.snapshot()[0]
    assert job.song_key == AUDIO_REMOVE + song.key
    assert [(s.label, s.args) for s in job.steps] == audio_remove_steps(song.display)


def test_a_second_ask_while_one_waits_is_that_one(able, queue):
    app = app_for(able, queue)
    first = answer(upload(app, audio("MP3")))["upload"]
    one = answer(post(app, {"upload": first, "artist": NICK[0], "title": NICK[1]}))["job"]
    second = answer(upload(app, audio("WAV")))["upload"]
    again = answer(post(app, {"upload": second, "artist": NICK[0], "title": NICK[1]}))["job"]
    assert again["id"] == one["id"] and len(queue.snapshot()) == 1
    assert staged_ids(able) == {first}  # the second file let go
    assert queue.snapshot()[0].steps[0].args[2] == f"--upload={first}"


def test_drop_deletes_it_unless_a_job_names_it(able, queue):
    app = app_for(able, queue)
    up = answer(upload(app, audio("MP3")))["upload"]
    response = drop(app, {"upload": up})
    assert response.status == 200 and answer(response) == {"dropped": up}
    assert staged_ids(able) == set()
    assert drop(app, {"upload": up}).status == 404
    assert drop(app, {"upload": "../x"}).status == 400
    assert drop(app, {"nothing": 1}).status == 400
    up = answer(upload(app, audio("MP3")))["upload"]
    post(app, {"upload": up, "artist": NICK[0], "title": NICK[1]})
    response = drop(app, {"upload": up})
    assert response.status == 409 and "error" in answer(response)
    assert staged_ids(able) == {up}


def test_no_auto_chords_is_409(cfg, queue, monkeypatch):
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    app = app_for(cfg, queue)
    response = upload(app, audio("MP3"))
    assert response.status == 409
    assert answer(response) == {"error": "No sheets from audio files here: auto-chords isn't installed."}
    assert staged_ids(cfg) == set()
    response = post(app, {"upload": "0123456789abcdef", "artist": NICK[0], "title": NICK[1]})
    assert response.status == 409 and queue.snapshot() == []


def test_an_upload_from_another_tab_while_make_sheet_queues_never_lets_go_of_its_file(able, queue, monkeypatch):
    # Make sheet checks the upload is staged, then queues it: a second upload arriving between the two (another tab)
    # waits for the queueing, so the job it lets go of nothing that names the first file.
    import threading

    app = app_for(able, queue)
    first = answer(upload(app, audio("MP3")))["upload"]
    other: list = []
    sent = threading.Thread(target=lambda: other.append(upload(app, audio("WAV"), "other.wav")))
    submit = app.submit

    def submit_while_another_uploads(*args, **kwargs):
        sent.start()
        sent.join(timeout=1.0)  # without the store held, it is staged by now, the first file let go
        return submit(*args, **kwargs)

    monkeypatch.setattr(app, "submit", submit_while_another_uploads)
    response = post(app, {"upload": first, "artist": NICK[0], "title": NICK[1]})
    assert response.status == 200, response.body
    sent.join(timeout=10)
    assert other, "the other upload never ended"
    second = answer(other[0])["upload"]
    assert staged_ids(able) == {first, second}  # the queued job's file stays
    assert queue.snapshot()[0].steps[0].args[2] == f"--upload={first}"


def test_an_upload_for_a_cards_song_answers_that_songs_audio_whatever_the_file_names(able, queue, conn, tmp_path):
    # A song's card sends its song and identity with the file: the answer's ``song`` is that song, its audio as it is
    # now, whatever the file's tags or name point to; an identity another song's now is refused before anything is
    # staged.
    app = app_for(able, queue)
    song = add_song(conn, *NICK)
    bought = tmp_path / "Music" / "vikingos.flac"
    bought.parent.mkdir()
    bought.write_bytes(audio("FLAC"))
    update_song(conn, song.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
    response = upload_for(app, audio("MP3"), f"song={song.id}&identity={quote(song.key)}")
    assert response.status == 200, response.body
    said = answer(response)
    assert said["song"]["id"] == song.id and said["song"]["audio"] == "purchase"
    assert said["guess"] == {"artist": "", "title": "anything"}  # the file's own guess, beside it
    assert upload_for(app, audio("MP3"), f"song={song.id}&identity=someone%2Felse").status == 409
    assert upload_for(app, audio("MP3"), "song=999999").status == 404
    assert len(staged_ids(able)) == 1


def test_an_upload_holds_the_store_only_to_read_the_jobs_uploads_and_let_go_of_the_others(able, queue,
                                                                                           monkeypatch):
    # The file is read (its format, its length, its digest) before the store's lock is taken: another route waits for
    # the ids and the drops alone, never for a long file's examination.
    app = app_for(able, queue)
    examining = threading.Event()
    go_on = threading.Event()
    examine = audio_store._examine

    def slow_examine(f):
        examining.set()
        go_on.wait(10)
        return examine(f)

    monkeypatch.setattr(audio_store, "_examine", slow_examine)
    sending = threading.Thread(target=lambda: upload(app, audio("MP3")))
    sending.start()
    assert examining.wait(10)
    try:
        assert audio_store.held().acquire(timeout=2), "the store held while the file is examined"
        audio_store.held().release()
    finally:
        go_on.set()
        sending.join(10)
    assert len(staged_ids(able)) == 1


# --- a video ----------------------------------------------------------------------------------------------------


MKV = b"\x1a\x45\xdf\xa3" + b"a picture and its sound" * 400


@pytest.fixture
def extractor(monkeypatch, able):
    """ffmpeg's work done by the test: ``said`` the sound's bytes (None: an audio file as it is), ``heard`` what was on
    the disk; it waits for ``go``, unless ``gone`` says to end."""
    from caracole import video

    it = SimpleNamespace(said=audio("MP3", 5.0), heard=[], folders=[], started=threading.Event(), go=threading.Event(),
                         ended=threading.Event())
    it.go.set()

    def sound_of(cfg, path, into, kind, *, audio, upload=True, gone=lambda: False):
        it.heard.append((path.read_bytes(), kind, audio))
        it.folders.append(into)
        it.started.set()
        while not it.go.wait(0.01):
            if gone():
                it.ended.set()
                raise audio_store.AudioError(audio_store.GONE, 404)
        if it.said is None:
            return None
        out = into / "sound.mp3"
        out.write_bytes(it.said)
        return out

    monkeypatch.setattr(video, "programs", lambda cfg: ("ffmpeg", "ffprobe"))
    monkeypatch.setattr(video, "sound_of", sound_of)
    return it


def sent_raw(data: bytes, length: int) -> bytes:
    return (f"POST /audio/upload?name=a.mkv HTTP/1.1\r\nHost: localhost\r\nContent-Type: {BYTES}\r\n"
            f"X-Caracole-Form-Token: tok\r\nContent-Length: {length}\r\n\r\n").encode() + data


def test_a_video_is_staged_as_its_sound_alone(able, queue, extractor):
    response = upload(app_for(able, queue), MKV, "Nick Cani - Vikingos veganos.mkv")
    said = answer(response)
    assert response.status == 200, said
    assert extractor.heard == [(MKV, "Matroska", False)]
    assert (said["format"], said["size"]) == ("MP3", len(extractor.said))
    assert said["name"] == "Nick Cani - Vikingos veganos.mkv"
    assert said["guess"] == {"artist": NICK[0], "title": NICK[1]}
    kept = [p for p in (able.state_dir / "audio").iterdir() if p.suffix == ".mp3"]
    assert [p.read_bytes() for p in kept] == [extractor.said] and kept[0].stat().st_mode & 0o777 == 0o600
    assert not any(p.exists() for p in extractor.folders)


def test_an_m4a_with_no_picture_is_staged_as_it_is(able, queue, extractor):
    extractor.said = None
    data = audio("M4A", 3.0)
    said = answer(upload(app_for(able, queue), data, "song.m4a"))
    assert (said["format"], said["size"]) == ("M4A", len(data)) and extractor.heard[0][2] is True


def test_what_is_kept_of_a_video_is_no_bigger_than_an_audio_file(able, queue, extractor, monkeypatch):
    app = app_for(able, queue)
    monkeypatch.setattr(audio_store, "AUDIO_MAX", len(extractor.said) - 1)
    response = upload(app, MKV, "a.mkv")
    assert (response.status, answer(response)["error"]) == (413, audio_store.SOUND_TOO_BIG)
    monkeypatch.setattr(audio_store, "VIDEO_MAX", len(MKV) - 1)
    response = upload(app, MKV, "a.mkv")
    assert (response.status, answer(response)["error"]) == (413, audio_store.VIDEO_TOO_BIG)
    assert len(extractor.heard) == 1 and staged_ids(able) == set()


def test_with_no_ffmpeg_a_video_is_refused_and_an_mp4_of_sound_read_as_before(able, queue):
    app = app_for(able, queue)
    response = upload(app, MKV, "a.mkv")
    assert (response.status, answer(response)["error"]) == (415, audio_store.NO_FFMPEG)
    assert upload(app, audio("M4A"), "a.mp4").status == 200
    assert len(staged_ids(able)) == 1


def test_a_video_with_no_room_for_it_is_refused_before_it_is_read(able, queue, extractor, monkeypatch):
    monkeypatch.setattr(audio_store, "disk_usage",
                        lambda path: SimpleNamespace(total=10**15, used=0, free=audio_store.ROOM + len(MKV) - 1))
    response = upload(app_for(able, queue), MKV, "a.mkv")
    assert (response.status, answer(response)["error"]) == (507, audio_store.NO_ROOM)
    assert extractor.heard == []


def test_a_video_still_being_read_gives_way_to_the_file_chosen_after_it(able, queue, extractor):
    app = app_for(able, queue)
    extractor.go.clear()
    first: list = []
    sending = threading.Thread(target=lambda: first.append(upload(app, MKV, "a.mkv")))
    sending.start()
    assert extractor.started.wait(10)
    chosen = answer(upload(app, audio("WAV"), "b.wav"))["upload"]
    sending.join(10)
    assert (first[0].status, answer(first[0])["error"]) == (404, audio_store.GONE)
    assert extractor.ended.is_set() and staged_ids(able) == {chosen}


def test_a_video_whose_client_went_away_is_let_go(able, queue, extractor):
    import socket

    extractor.go.clear()
    serving = Served(app_for(able, queue))
    try:
        with socket.create_connection(("127.0.0.1", serving.server.server_address[1])) as client:
            client.sendall(sent_raw(MKV, len(MKV)))
            assert extractor.started.wait(10)
            assert not extractor.ended.wait(0.1)
        assert extractor.ended.wait(10) and staged_ids(able) == set()
    finally:
        serving.close()


def test_a_refusal_is_read_though_its_body_is_on_its_way_and_a_body_cut_short_stages_nothing(able, queue, extractor):
    import socket

    serving = Served(app_for(able, queue))
    try:
        status, _, body = serving.ask("POST", "/audio/upload?name=a.txt", b"only words " * 2_000_000, kind=BYTES)
        assert status == 415 and json.loads(body)["error"] == audio_store.NOT_AUDIO
        for data in (MKV, audio("MP3", 10.0)):
            with socket.create_connection(("127.0.0.1", serving.server.server_address[1]), timeout=10) as client:
                client.sendall(sent_raw(data, len(data) + 1))
                client.shutdown(socket.SHUT_WR)
                assert b" 400 " in client.makefile("rb").readline()
    finally:
        serving.close()
    assert extractor.heard == [] and staged_ids(able) == set()
    assert list(able.cache_dir.glob("video-*")) == []


@needs_ffmpeg
def test_a_real_video_sent_over_a_socket_is_staged_as_its_sound_and_a_cut_one_refused(able, queue, tmp_path):
    cfg = replace(able, ffmpeg_bin=FFMPEG)
    film = clip(tmp_path / "clip.mov", seconds=3)
    serving = Served(app_for(cfg, queue))
    try:
        status, _, body = serving.ask("POST", "/audio/upload?name=clip.mov", film.read_bytes(), kind=BYTES)
        said = json.loads(body)
        assert (status, said["format"], said["guess"]) == (200, "M4A", {"artist": NICK[0], "title": NICK[1]}), said
        status, _, body = serving.ask("POST", "/audio/upload?name=a.mkv",
                                      cut(clip(tmp_path / "a.mkv", seconds=3), 0.5).read_bytes(), kind=BYTES)
        assert (status, json.loads(body)["error"]) == (415, audio_store.UNREAD_VIDEO)
    finally:
        serving.close()
    assert list(cfg.cache_dir.glob("video-*")) == []


def test_a_video_still_arriving_stops_once_another_upload_is_staged(able, extractor):
    class Arriving(io.BytesIO):
        reads = 0

        def read(self, size=-1):
            self.reads += 1
            if self.reads == 3:
                audio_store.stage(able, audio("WAV"), "b.wav", named=())
            return super().read(min(size, 4096))

    body = Arriving(MKV + b"x" * 1_000_000)
    with pytest.raises(audio_store.AudioError, match="another file was chosen"):
        audio_store.stage(able, body, "a.mkv", named=(), size=len(body.getvalue()))
    assert body.reads <= 4 and extractor.heard == [] and list(able.cache_dir.glob("video-*")) == []
    assert len(staged_ids(able)) == 1


@pytest.mark.parametrize("newer, name", [(b"hello there, no audio", "notes.txt"), (b"", "b.mkv"), (MKV, "")])
def test_a_newer_upload_that_is_refused_ends_no_older_one(able, queue, extractor, newer, name):
    app = app_for(able, queue)
    extractor.go.clear()
    first: list = []
    sending = threading.Thread(target=lambda: first.append(upload(app, MKV, "a.mkv")))
    sending.start()
    assert extractor.started.wait(10)
    assert upload(app, newer, name).status in (400, 415)
    assert not extractor.ended.wait(0.1)
    extractor.go.set()
    sending.join(10)
    assert first[0].status == 200 and staged_ids(able) == {answer(first[0])["upload"]}


def test_an_older_upload_ends_though_the_newer_one_was_let_go_since(able, extractor):
    first, second = audio_store.begin(), audio_store.begin()
    audio_store.drop(able, audio_store.stage(able, audio("WAV"), "b.wav", named=(), turn=second).id)
    with pytest.raises(audio_store.AudioError, match="another file was chosen"):
        audio_store.stage(able, MKV, "a.mkv", named=(), turn=first)
    assert staged_ids(able) == set()


@pytest.mark.parametrize("data", [MKV, audio("M4A", 3.0)], ids=["video", "m4a"])
def test_a_client_that_says_its_body_is_over_and_waits_gets_its_answer(able, queue, extractor, data):
    import socket

    extractor.go.clear()
    if data != MKV:
        extractor.said = None
    serving = Served(app_for(able, queue))
    try:
        with socket.create_connection(("127.0.0.1", serving.server.server_address[1]), timeout=10) as client:
            client.sendall(sent_raw(data, len(data)))
            client.shutdown(socket.SHUT_WR)
            assert extractor.started.wait(10)
            assert not extractor.ended.wait(0.2)
            extractor.go.set()
            said = client.makefile("rb").read()
        assert said.startswith(b"HTTP/1.0 200 OK\r\n") and len(staged_ids(able)) == 1
    finally:
        serving.close()
