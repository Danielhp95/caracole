"""A fixed world for the Journal's debugging files (web/debug_export.py): the library and indexes of the fetch the
owner's phone said "Not on the sites" of on 2026-12-05 (.superpowers/sdd/investigations/dadi-freyr.md), and the
requests of its Journal. tests/test_web_debug_export.py reads it, and tests/test_conformance_debug_export.py records
each file for it, which the phone's Kotlin builds to the byte.

- ``build(conn)``: the song "Daði Freyr - Im Not Bitter" matched by a search row's pick (``[match]``), checked on UG
  with nothing asked (kv ``ug:artist_page_checked:``), its lyrics found; what UG's artist directory and the artist's
  listed tabs hold of him (a bare page, no row of UG's sitemap index), another artist's index rows, LaCuerda's and
  iReal Pro's rows of other songs, a lookup's event to LRCLIB, UG's health after a block, a learned artist page of
  another artist; written at ``STAMP``, nothing from the clock. Returns the song's id.
- ``OVERRIDES``: what overrides.toml says of the song (``overrides.song_entries``), and ``ARTIST_URLS``, its
  ``[artist_url]`` entries by key.
- ``jobs(song_id)``: the Journal's requests, newest first, as history.py's lines hold them: the lookup, its asks,
  stages and output, and an add of before caracole kept asks.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from unittest import mock

STAMP = "2026-12-05T17:33:00Z"
NOW = datetime(2026, 12, 5, 17, 40, tzinfo=UTC)
ARTIST, TITLE = "Daði Freyr", "Im Not Bitter"
PAGE = "https://www.ultimate-guitar.com/artist/530789"
OVERRIDES = {"match": "dadi-freyr/im-not-bitter"}
ARTIST_URLS = {"radiohead": "https://www.ultimate-guitar.com/artist/radiohead_1234"}
TOKEN = "0123456789abcdef0123456789abcdef"  # the form token a file never holds
COMPUTER = "http://192.168.1.20:8737"  # the computer's address as the phone keeps it: never in a phone's file


def build(conn) -> int:
    from caracole.songs import upsert_song

    with mock.patch("caracole.songs.utc_now_iso", lambda: STAMP):
        song_id, _ = upsert_song(conn, artists=[ARTIST], title=TITLE, album=None, duration_ms=186000, isrc=None,
                                 source="wanted", source_id=f"{ARTIST}/{TITLE}", added_at=STAMP)
        upsert_song(conn, artists=["Radiohead"], title="Creep", album=None, duration_ms=None, isrc=None,
                    source="wanted", source_id="Radiohead/Creep", added_at=STAMP)
    conn.execute(
        "UPDATE songs SET status = 'wanted', match_decision = 'accept', match_step = 'override', match_score = 100, "
        "match_artist_key = 'dadi-freyr', match_song_key = 'im-not-bitter', matched_at = ?, ug_dirty = 0, "
        "ug_checked_at = ?, lyrics_status = 'found', lyrics_at = ? WHERE id = ?", (STAMP, STAMP, STAMP, song_id))
    conn.execute("UPDATE songs SET status = 'found' WHERE key = 'radiohead/creep'")
    kv = {f"ug:artist_page_checked:{song_id}": STAMP, f"lyrics:failed:{song_id}9": "not this song's",
          f"megalobiz:checked:{song_id}": STAMP, "ug:artist_url:radiohead": "https://www.ultimate-guitar.com/artist/r",
          "provider:ug": json.dumps({"strikes": 1, "cooldown_until": "2026-12-06T19:00:00Z", "last_ok": None,
                                     "last_error": "HTTP 429", "last_error_at": "2026-12-05T17:00:00Z"})}
    conn.executemany("INSERT INTO kv (key, value) VALUES (?, ?)", list(kv.items()))
    tabs = [(3756575, "Somebody Else Now", "somebody-else-now", 4.74, 15), (5160763, "Im Not Bitter", "im-not-bitter",
                                                                          4.5, 10)]
    conn.executemany(
        "INSERT INTO ug_artist_tabs (page, tab_id, type, artist, title, label, rating, votes, url, artist_key, "
        "song_key, artist_forms, title_forms, forms, read_at) VALUES (?, ?, 'Chords', ?, ?, '', ?, ?, ?, "
        "'dadi-freyr', ?, 'dadi-freyr dadifreyr', ?, ?, '2026-11-18T06:04:38Z')",
        [(PAGE, tab_id, ARTIST, title, rating, votes, f"https://tabs.ultimate-guitar.com/tab/{tab_id}", key, key,
          f"dadi-freyr {key}") for tab_id, title, key, rating, votes in tabs])
    conn.execute("INSERT INTO ug_directory (artist_id, name, slug, letter, place, tabs, updated_at, artist_key, forms, "
                 "seen_at, read_at, read_tabs, read_updated) VALUES (530789, ?, '', 'd', 7, 19, 1731000000, "
                 "'dadi-freyr', 'dadi-freyr dadifreyr', '2026-11-17T22:00:00Z', '2026-11-18T06:04:38Z', 19, "
                 "1731000000)", (ARTIST,))
    conn.executemany("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                     "VALUES (?, 'freyr', ?, 'Chords', 'tabs-1.xml', '2026-10-01T00:00:00Z', ?)",
                     [(5263722, "nicotine-bunker", "freyr/nicotine-bunker-chords-5263722"),
                      (5263723, "im-not-bitter", "freyr/im-not-bitter-chords-5263723")])
    conn.execute("INSERT INTO lacuerda_index (path, artist_slug, artist, artist_key, title, title_key, songs, "
                 "versions, acordes, popular, page) VALUES ('soda_stereo/de_musica_ligera', 'soda_stereo', "
                 "'Soda Stereo', 'soda-stereo', 'De Música Ligera', 'de-musica-ligera', 0, 3, 1, 0, 's')")
    conn.execute("INSERT INTO ireal_charts (page, post, place, title, title_key, composer, composer_key, style, key, "
                 "playlist) VALUES ('threads/jazz.1/', 2, 1, 'Im Not Bitter', 'im-not-bitter', 'Nobody', 'nobody', "
                 "'Swing', 'C', 'Jazz 1')")
    conn.execute("INSERT INTO events (run, at, provider, url, status, decision, message) VALUES "
                 "('lookup:2026-12-05T17:33:00Z', '2026-12-05T17:33:01Z', 'lrclib', "
                 "'https://lrclib.net/api/get?artist_name=Da%C3%B0i+Freyr&track_name=Im+Not+Bitter', 200, 'ok', NULL)")
    return song_id


ASKS = [
    {"site": "lrclib", "method": "GET",
     "url": "https://lrclib.net/api/get?artist_name=Da%C3%B0i+Freyr&track_name=Im+Not+Bitter",
     "status": 200, "error": None, "cached": False, "ms": 412},
    {"site": "megalobiz", "method": "GET", "url": "https://www.megalobiz.com/favicon.ico", "status": 200,
     "error": None, "cached": True, "ms": None},
]

LOOKUP_OUTPUT = [
    "Song: added to the library; noted in overrides.toml: [match] dadi-freyr/im-not-bitter.",
    "Match: matched to dadi-freyr/im-not-bitter.",
    "Sheet: skipped: UG has no sheet to keep.",
    "PDF: skipped: no sheet yet.",
    "Lyrics: found.",
    "Ultimate Guitar: no UG sheet.",
    f"Synced at {COMPUTER} with form token {TOKEN}: never in the file.",
    "Done in 0.5 s: 1 ask (LRCLIB 1).",
]


def queue_of(lines: list[dict[str, Any]]):
    """caracole serve's queue holding those requests as its history read them back, whatever today is."""
    from caracole.web.history import _job
    from caracole.web.jobs import JobQueue

    queue = JobQueue(lambda args, emit: 0)
    queue._jobs = [_job(line) for line in reversed(lines)]  # oldest first, as the queue holds them
    queue._next_id = max(line["id"] for line in lines) + 1
    return queue


def jobs(song_id: int) -> list[dict[str, Any]]:
    """The Journal's requests, newest first, each as history.py's line holds it."""
    stages = [("song", "Song", "done", "added to the library"), ("match", "Match", "done",
                                                                 "matched to dadi-freyr/im-not-bitter"),
              ("sheet", "Sheet", "skipped", "UG has no sheet to keep"), ("pdf", "PDF", "skipped", "no sheet yet"),
              ("lyrics", "Lyrics", "done", "found"), ("ug", "Ultimate Guitar", "done", "no UG sheet"),
              ("lacuerda", "LaCuerda", "skipped", "asked already"), ("gtptabs", "gtptabs.com", "skipped", ""),
              ("harptabs", "harptabs.com", "skipped", ""), ("gametabs", "gametabs.net", "skipped", ""),
              ("pages", "Pages", "done", ""), ("songbooks", "Songbooks", "done", "")]
    lookup = {
        "v": 1, "id": 2, "title": f"Fetch {ARTIST} - {TITLE}", "song_key": "dadi-freyr/im-not-bitter",
        "display": f"{ARTIST} - {TITLE}", "state": "done", "fetching": True, "note": "",
        "queued_at": "2026-12-05T17:33:00+00:00", "started_at": "2026-12-05T17:33:00.250000+00:00",
        "finished_at": "2026-12-05T17:33:00.750000+00:00",
        "steps": [{"label": "Fetching", "args": ["get", "--progress", "--ug=dadi-freyr/im-not-bitter", "--", ARTIST,
                                                 TITLE], "state": "done", "code": 0, "output": LOOKUP_OUTPUT,
                   "dropped": 0}],
        "stages": [{"name": n, "label": label, "state": state, "detail": detail, "running_detail": ""}
                   for n, label, state, detail in stages],
        "song_id": song_id, "song_display": f"{ARTIST} - {TITLE}", "files": {}, "seconds_to_sheet": None,
        "together": [2], "units": [], "asks": ASKS, "asks_dropped": 0,
    }
    add = {
        "v": 1, "id": 1, "title": "Add Radiohead - Creep", "song_key": "radiohead/creep", "display": "Radiohead - Creep",
        "state": "done", "fetching": False, "note": "", "queued_at": "2026-12-04T09:00:00+00:00",
        "started_at": "2026-12-04T09:00:01+00:00", "finished_at": "2026-12-04T09:00:02+00:00",
        "steps": [{"label": "Adding to the library", "args": ["add", "--", "Radiohead - Creep"], "state": "done",
                   "code": 0, "output": ["Added Radiohead - Creep."], "dropped": 0}],
        "stages": [], "song_id": None, "song_display": None, "files": {}, "seconds_to_sheet": None, "together": [1],
        "units": [],
    }
    return [lookup, add]


def sheet_job() -> dict[str, Any]:
    """A sheet from YouTube of the world's song, as history.py's line holds it: its job's key the song's identity key
    after ``youtube:``, and ended before its song stage, so it said no song id."""
    return {
        "v": 1, "id": 3, "title": f"Make a sheet of {ARTIST} - {TITLE}",
        "song_key": "youtube:dadi-freyr/im-not-bitter", "display": f"{ARTIST} - {TITLE}", "state": "failed",
        "fetching": False, "note": "", "queued_at": "2026-12-05T17:35:00+00:00",
        "started_at": "2026-12-05T17:35:01+00:00", "finished_at": "2026-12-05T17:35:02+00:00",
        "steps": [{"label": "Making a sheet", "args": ["youtube", "--song", f"{ARTIST} - {TITLE}", "--sheet"],
                   "state": "failed", "code": 1,
                   "output": ["yt-dlp isn't there.", f"Asked with form token {TOKEN}: never in the file."],
                   "dropped": 0}],
        "stages": [], "song_id": None, "song_display": None, "files": {}, "seconds_to_sheet": None, "together": [3],
        "units": [],
    }
