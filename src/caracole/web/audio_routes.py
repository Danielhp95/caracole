"""caracole serve's sheet from an audio file: a song's auto sheet, made now from a file uploaded from the library page;
and the song's recording, played, kept with no sheet made of it, or removed.

    POST /audio/upload?name=   the file's bytes, one body (``bytes``, the form token in its header; an audio file of
                          ``audio_store.AUDIO_MAX`` at most, or a video of ``VIDEO_MAX``, of which its sound alone is
                          kept, taken out of it within the request: video.py), staged in ``state_dir/audio/`` (audio_store.py ``stage``): its id, the
                          name it was sent under, size, format, length and tags, the song its tags or its name
                          name (``guess``, audio_sheet.py ``names_of``), and the library's song of it (``song``: its
                          id, identity, whether it has a human sheet and its link, and the audio it has: "purchase",
                          "youtube", "upload" or null); sent from a song's card with its ``song`` and ``identity``,
                          ``song`` is that song, whatever the file names (404 none, 409 another's identity)
    POST /audio           the song's auto sheet from a staged upload (``upload``, its id): a song of the library
                          (``song`` and ``identity``), or one by name (``artist``, ``title``, and optionally
                          ``album`` and ``duration``, else the file's: written to wanted.txt first, as a request
                          is), with ``caracole audio --upload`` queued. With ``keep=1`` the file is only kept as the
                          song's recording, to play on the sheet it has (``--only-keep``, ``jobs.AUDIO_KEEP``). With
                          ``linked=1`` there is no upload: the sheet is made from the recording the library's song
                          has (``--linked``; 409 with none)
    POST /audio/remove    a library's song's recording (``song`` and ``identity``) let go of: a file given, or a video's
                          sound (``caracole audio --remove``, ``jobs.AUDIO_REMOVE``); 409 with none, or for one
                          bought, whose file is yours
    POST /audio/drop      a staged upload deleted now (JSON ``{"upload"}``: the dialog's Cancel)
    GET /audio/song?song= the song's recording (``song_audio``), read-only, for its card to play (the owner's card
                          pass of 2026-12-01): the file its record names (``audio_path``: a purchase in Music/,
                          ``state_dir/audio/``'s, a video's sound in the cache: the owner's words of 2026-12-27,
                          "press play and have the audio of the video"), never a path from the request; its audio
                          type, ``Accept-Ranges``, 206 for one ``Range`` (``RANGE_MOST`` at most; several: the whole
                          file), 416 past its end or what is there now (no audio type); 404 no song, no recording or
                          its file gone; 403 to another site (``Sec-Fetch-Site: cross-site``); ``no-store``; nothing
                          written, the audio never in the library. ``v=``, the mark a card's address has
                          (``audio_store.mark_of``): 404 once the song's recording is another
    GET /audio/song?song=&key= the same for the song's sheet, whose sandbox makes it another site's page to the
                          server: with the key the page was sent with (recording.py ``key_of``) it is played wherever
                          it is asked from (``Cross-Origin-Resource-Policy: cross-origin``, without which a browser
                          gives a sandboxed page nothing); any other key, or one of a recording since changed: 404.
                          An MP3 has an MP4's head (mp3.py), so that a browser's clock is right after a jump

The job is one ``caracole audio --progress --upload=<id> --song=<display>`` (jobs.py ``audio_sheet_steps``,
audio_sheet.py): the file kept as the song's audio, the lyrics from the lyrics sites, else the words heard from the
file where caracole can transcribe, the chords from the file, the PDF and the viewer. Its key is the song's after
``jobs.AUDIO_SHEET``, so it never joins the song's lookup, nor a lookup it, and one at a time a song: asked again
while one waits or runs, that one is the answer, and the second file staged is let go. Its view is the song's
(/jobs.json's ``kind`` "song"), so the song's line says how it goes, its stages as steps (outcome.py
``AUDIO_STEPS``).

The client never names a path: ``name`` is a name to show, the upload is named by its 16-hex id, checked whole, and
nothing is served back from the folder but a song's own recording, by the song's id (``GET /audio/song``). A new upload lets go of every earlier one no waiting or running job names
(``jobs.uploads_named``), and one left an hour is swept. Refused, as data to the page's script (``pages.Refused``),
in audio_store.py's words where they are its: a sheet asked of a caracole that makes no chords (409, "No sheets from
audio files here: …", ``youtube_fetch.autochords_problem``; neither YouTube nor yt-dlp is needed; a file sent from a
song's card is taken, as it may be only kept), a file with no name or no bytes
(400), past the limit (413, unread: server.py), not an audio file caracole reads, or a video
with no sound it can take out (415), longer than 30 minutes (422),
no room (507); an upload that isn't staged (400 not an id, 404 gone); a song an audio file's sheet isn't for (409:
ignored; a purchase linked or YouTube's audio is no refusal, as the file replaces it, the owner's decision of
2026-11-25, nor a human sheet, beside which the auto sheet is made, the owner's of 2026-12-04), as the command refuses
it again when it runs; and a drop while a job names the
upload (409). Make sheet and a drop hold the store's lock (``audio_store.held``) from what they read of the queue
to what they change, and an upload reads the jobs' uploads under it (``stage``'s and ``sweep``'s ``named``, a
function), so that an upload from another tab never lets go of a file Make sheet is queueing, and no route waits for
another's file to be read.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlsplit

from caracole.audio_store import AUDIO_TYPES, VIDEO_MAX
from caracole.web.app import (
    MAX_BODY,
    Body,
    Request,
    Response,
    Route,
    WebApp,
    json_response,
    no_such_song,
    not_ignored,
    query,
    same_song,
    song_id,
)
from caracole.web.jobs import (
    AUDIO_KEEP,
    AUDIO_REMOVE,
    AUDIO_SHEET,
    audio_keep_steps,
    audio_remove_steps,
    audio_sheet_steps,
    uploads_named,
)
from caracole.web.pages import Refused

if TYPE_CHECKING:
    from caracole.audio_store import AudioError
    from caracole.config import Config
    from caracole.overrides import Overrides
    from caracole.songs import Song

NOT_HERE = "No sheets from audio files here"  # how a refusal begins, where none can be made
WAITS = "That file waits for its sheet: cancel its request in the Journal first."
NOT_NAMED = 'Which upload? {"upload": "<its id>"}, as POST /audio/upload named it.'

ROUTES = (
    Route("POST", "/audio/upload", lambda app, asked, data: upload(app, query(asked), data), body="bytes",
          limit=VIDEO_MAX, spool=True),
    Route("POST", "/audio", lambda app, asked, form: sheet_from_audio(app, form)),
    Route("POST", "/audio/remove", lambda app, asked, form: remove(app, form)),
    Route("POST", "/audio/drop", lambda app, asked, doc: drop(app, doc), body="json", limit=MAX_BODY),
    Route("GET", "/audio/song", lambda app, asked: song_audio(app, asked)),
)

RANGE_MOST = 1024 * 1024  # a Range's bytes sent at most: the rest asked for again, as a player does


def song_audio(app: WebApp, asked: Request) -> Response:
    """``GET /audio/song?song=ID``: the song's recording, found by its record alone (module docstring), to caracole's
    own pages and to a sheet that knows its key, and never to another site's page (``Sec-Fetch-Site: cross-site`` with
    no key: its <audio> plays nothing, nor learns which songs have a recording)."""
    import hmac
    import os
    import re
    from pathlib import Path

    from caracole.audio_store import mark_of
    from caracole.songs import get_song
    from caracole.web.mp3 import head_of
    from caracole.web.recording import key_of, playable

    fields = parse_qs(urlsplit(asked.target).query, keep_blank_values=True)
    key, mark = ((fields.get(name) or [None])[0] for name in ("key", "v"))
    if key is None and asked.headers.get("sec-fetch-site", "").strip().lower() == "cross-site":
        raise Refused(403, "Not here", "This audio plays on caracole's own pages alone.")
    with app.db() as conn, no_such_song():
        song = get_song(conn, song_id((fields.get("song") or [""])[0], where="address"))
    path = Path(song.audio_path) if song.audio_path else None
    if mark is not None and mark != mark_of(song):
        raise Refused(404, "No audio", "That recording isn't the song's any more. Reload the page.")
    if key is not None:
        path, found = playable(song)
        if path is None or not hmac.compare_digest(key.encode(), key_of(app.secret, song, path, found).encode()):
            raise Refused(404, "No audio", "That recording isn't the song's any more. Reload its sheet.")
    try:
        handle = path.open("rb") if path is not None and path.is_file() else None
    except OSError:
        handle = None
    if handle is None:
        raise Refused(404, "No audio", "This song has no recording on this device.")
    size, head, begins = os.fstat(handle.fileno()).st_size, b"", 0
    kind = AUDIO_TYPES.get(path.suffix.lower(), "application/octet-stream")
    if key is not None and path.suffix.lower() == ".mp3" and (found := head_of(path)):
        (head, begins), kind = found, "audio/mp4"
        size += len(head) - begins
    headers = [("Accept-Ranges", "bytes"), ("Cache-Control", "no-store")]
    if key is not None:
        headers.append(("Cross-Origin-Resource-Policy", "cross-origin"))
    asked_range = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", asked.headers.get("range", "").strip())
    if asked_range is None or asked_range.group(0) == "bytes=-":  # none, or one this route doesn't read (several)
        if not head:
            return Response(200, headers=[("Content-Type", kind), *headers], stream=handle)
        with handle:
            handle.seek(begins)
            return Response(200, head + handle.read(), [("Content-Type", kind), *headers])
    with handle:
        first, last = asked_range.groups()
        if first == "":  # the last N bytes
            start, end = max(0, size - int(last)), size - 1
        else:
            start, end = int(first), (int(last) if last else size - 1)
        body = b""
        if start < size and end >= start:
            try:
                count = min(end, size - 1, start + RANGE_MOST - 1) - start + 1
                body = head[start:start + count]
                handle.seek(begins + max(0, start - len(head)))
                body += handle.read(count - len(body))
            except OSError:
                body = b""
        if not body:  # past its end, or past what is there now (the file shrunk since)
            return Response(416, headers=headers + [("Content-Range", f"bytes */{size}")])
    return Response(206, body, [("Content-Type", kind), *headers,
                                ("Content-Range", f"bytes {start}-{start + len(body) - 1}/{size}")])


def audio_reason(cfg: Config) -> str | None:
    """Why this caracole makes no sheet from an audio file, in a few words (``youtube_fetch.autochords_reason``), or
    None when it does."""
    from caracole.youtube_fetch import autochords_problem, autochords_reason

    problem = autochords_problem(cfg)
    return None if problem is None else autochords_reason(problem)


def _can_make(app: WebApp) -> None:
    reason = audio_reason(app.cfg)
    if reason is not None:
        raise Refused(409, "Not here", f"{NOT_HERE}: {reason}.")


def _refused(e: AudioError, title: str) -> Refused:
    return Refused(e.status, title, str(e))


def upload(app: WebApp, params: dict[str, list[str]], data: Body) -> Response:
    """``POST /audio/upload``: the file staged, and what it is and names (see the module docstring)."""
    from caracole import audio_store
    from caracole.audio_sheet import names_of
    from caracole.normalize import identity_key
    from caracole.songs import find_song

    card = _card_song(app, params)
    if card is None:  # "+", which makes a sheet of it; a card's may be only kept
        _can_make(app)
    turn = audio_store.begin()  # a file chosen from here on is the one to keep, once it is staged

    def named() -> set[str]:  # the jobs' uploads, read under the store's lock
        return uploads_named(app.queue.snapshot())

    try:
        audio_store.sweep(app.cfg, named)
        up = audio_store.stage(app.cfg, data, (params.get("name") or [""])[0], named=named,
                               size=data.size, turn=turn, gone=data.gone)
    except audio_store.AudioError as e:
        raise _refused(e, "Not taken") from None
    except OSError as e:
        raise Refused(503, "Not kept", f"The file couldn't be kept: {e.strerror or e}.") from e
    with app.db() as conn:
        artist, title = names_of(conn, up.name, up.tags)
        song = card if card is not None else find_song(conn, identity_key(artist, title)) if artist else None
        shown = _song(app.cfg, conn, song) if song is not None else None
    return json_response(200, {
        "upload": up.id, "name": up.name, "size": up.size, "format": up.format, "duration": up.duration,
        "tags": up.tags, "guess": {"artist": artist or "", "title": title}, "song": shown})


def _card_song(app: WebApp, params: dict[str, list[str]]) -> Song | None:
    """The song a card's upload names (``song`` and ``identity`` in the query), whose audio the answer says; None for
    the "+" (no ``song``). 404 for none, 409 for an identity another song's now: before anything is staged."""
    from caracole.songs import get_song

    asked = (params.get("song") or [""])[0].strip()
    if not asked:
        return None
    with no_such_song(), app.db() as conn:
        song = get_song(conn, song_id(asked, where="address"))
    same_song(song, {"identity": (params.get("identity") or [""])[0]})
    return song


def _song(cfg: Config, conn: sqlite3.Connection, song: Song) -> dict[str, Any]:
    """The library's song of an upload, as the dialog shows it: its human sheet, and the audio the file replaces."""
    from caracole.library_page import sheet_href

    has_sheet = _has_sheet(conn, song)
    return {"id": song.id, "display": song.display, "identity": song.key, "has_sheet": has_sheet,
            "sheet": sheet_href(cfg.library_dir, song) if has_sheet else None, "audio": _audio_of(cfg, conn, song)}


def _has_sheet(conn: sqlite3.Connection, song: Song) -> bool:
    from caracole.songs import HUMAN_SHEET

    return conn.execute("SELECT 1 FROM files WHERE song_id = ? AND name = ?",
                        (song.id, HUMAN_SHEET)).fetchone() is not None


def _audio_of(cfg: Config, conn: sqlite3.Connection, song: Song) -> str | None:
    """The song's audio as its source: a file you gave ("upload"), YouTube's ("youtube"), a purchase linked from
    Music/ ("purchase"), or none."""
    from caracole import audio_store
    from caracole.youtube_fetch import youtube_audio

    if not song.audio_path:
        return None
    if audio_store.uploaded(cfg, song) is not None:
        return "upload"
    return "youtube" if youtube_audio(conn, song) is not None else "purchase"


def audio_is_for(conn: sqlite3.Connection, song: Song, overrides: Overrides) -> None:
    """Refused (409) for a song a sheet from an audio file isn't for: ignored, in the words ``caracole audio`` refuses
    it in. Audio of its own (a purchase, YouTube's, a file given before) is no refusal: the file replaces it as the
    song's source; nor a human sheet, beside which the auto sheet is made (the owner's choice of 2026-12-04)."""
    not_ignored(song, overrides)


def sheet_from_audio(app: WebApp, form: dict[str, str]) -> Response:
    """``POST /audio``: a song's auto sheet from the staged upload ``upload``, queued (see the module docstring): the
    song by its id (``song``), else by name, written to wanted.txt first with the file's album and length unless the
    form gives its own; or the file only kept (``keep``), or a sheet from the recording the song has (``linked``)."""
    from caracole import audio_store

    if form.get("keep") != "1":
        _can_make(app)
    if form.get("linked") == "1":
        return _queue_sheet(app, form, None)
    # Held from the check to the job queued: an upload from another tab meanwhile would let go of this one.
    with audio_store.held():
        try:
            up = audio_store.staged(app.cfg, form.get("upload", "").strip())
        except audio_store.AudioError as e:
            raise _refused(e, "Not made") from None
        return _queue_sheet(app, form, up)


def _queue_sheet(app: WebApp, form: dict[str, str], up: Any) -> Response:
    """``POST /audio``'s song, refused or written to wanted.txt, and its job queued, for the staged upload ``up``, or
    None for the recording the song has."""
    from caracole import audio_store
    from caracole.audio_sheet import NO_RECORDING
    from caracole.normalize import identity_key
    from caracole.songs import find_song, get_song
    from caracole.wanted import format_duration
    from caracole.web.library_routes import wanted_line

    overrides = app.overrides()
    note = ""
    if up is None or form.get("song", "").strip():
        asked = song_id(form.get("song", ""))
        with no_such_song(), app.db() as conn:
            song = get_song(conn, asked)
            same_song(song, form)
            audio_is_for(conn, song, overrides)
        if up is None and not song.audio_path:
            raise Refused(409, "Not made", NO_RECORDING.format(display=song.display) + ".")
        display, key = song.display, song.key
    else:
        artist, title = form.get("artist", "").strip(), form.get("title", "").strip()
        if artist and title:  # one the library has: refused before its wanted.txt line is touched
            with app.db() as conn:
                known = find_song(conn, identity_key(artist, title))
                if known is not None:
                    audio_is_for(conn, known, overrides)
        fields = dict(form)
        if not fields.get("album", "").strip():
            fields["album"] = up.tags.get("album") or ""
        if not fields.get("duration", "").strip() and up.duration >= 1:
            fields["duration"] = format_duration(round(up.duration * 1000))
        line, note = wanted_line(app, fields)
        display, key = f"{line.artist} - {line.title}", line.identity
    if up is None:
        title, key, steps = f"Sheet from its recording: {display}", AUDIO_SHEET + key, audio_sheet_steps(display)
    elif form.get("keep") == "1":
        title, key, steps = f"Keep the recording: {display}", AUDIO_KEEP + key, audio_keep_steps(display, up.id)
    else:
        title, key, steps = f"Sheet from an audio file: {display}", AUDIO_SHEET + key, audio_sheet_steps(display, up.id)
    job, new = app.submit(title, key, steps, display=display, note=note,
                          full=f"{note} The queue is full: nothing queued. Ask again once it empties.".strip())
    if up is not None and not new and up.id not in uploads_named(app.queue.snapshot()):  # that job's: this let go
        try:
            audio_store.drop(app.cfg, up.id)
        except audio_store.AudioError:
            pass
    return app.queued(job)


def remove(app: WebApp, form: dict[str, str]) -> Response:
    """``POST /audio/remove``: the song's recording let go of, queued; refused for one there is none of, or one you
    bought (``audio_store.BOUGHT``)."""
    from pathlib import Path

    from caracole.audio_store import BOUGHT, NOTHING_THERE
    from caracole.songs import get_song

    asked = song_id(form.get("song", ""))
    with no_such_song(), app.db() as conn:
        song = get_song(conn, asked)
        same_song(song, form)
        kind = _audio_of(app.cfg, conn, song)
    if kind is None:
        raise Refused(409, "Not removed", NOTHING_THERE.format(display=song.display))
    if kind == "purchase":
        raise Refused(409, "Not removed", BOUGHT.format(display=song.display, file=Path(song.audio_path).name) + ".")
    job, _ = app.submit(f"Remove the recording: {song.display}", AUDIO_REMOVE + song.key,
                        audio_remove_steps(song.display), display=song.display)
    return app.queued(job)


def drop(app: WebApp, doc: Any) -> Response:
    """``POST /audio/drop``: the staged upload ``upload`` names deleted now (``audio_store.drop``); 409 while a job
    names it, 404 for none, 400 for no id."""
    from caracole import audio_store

    upload_id = doc.get("upload") if isinstance(doc, dict) else None
    if not isinstance(upload_id, str):
        raise Refused(400, "Not dropped", NOT_NAMED)
    with audio_store.held():  # no job queued for it between the check and the drop
        if upload_id in uploads_named(app.queue.snapshot()):
            raise Refused(409, "Not dropped", WAITS)
        try:
            audio_store.drop(app.cfg, upload_id)
        except audio_store.AudioError as e:
            raise _refused(e, "Not dropped") from None
    return json_response(200, {"dropped": upload_id})
