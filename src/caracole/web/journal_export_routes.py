"""The Journal's debugging files (debug_export.py): the whole Journal ("Export for debugging", at the Journal tab's
head) and one request ("Export this request", beside its Output), made for the page's script and sent once, as the sync's
Export is (sync_file_routes.py).

    POST /journal/export      a file made now (JSON ``{"job": N}`` for that request's, ``{}`` for the whole
                              Journal's), kept in memory for its one GET: ``{"export", "name", "size"}``; 404 for a
                              request the Journal doesn't hold, 400 for a ``job`` that isn't one, 503 for a database
                              that can't be read
    GET  /api/journal/export?export=   that file, an attachment by its name, sent once: 404 after, and for one made
                              more than an hour before or never; 405 for a HEAD, which would spend its one GET

Making one is a read: one read transaction of the database, as ``caracole search`` reads it, no lock, no request to
any site, nothing written (but the file, in this process's memory until it is sent or an hour has gone). The making
carries the page's form token, as a write does; the GET, under ``/api/``, is refused to another site's page
(``security.own_page_read``), and names the file by an id of 16 random hex digits that only that answer gave. A file
holds no secret: the form token is put out of it (``debug_export.dumps``), and no header is in it. One file waits at a
time: a new one takes the place of the one never asked for.
"""

from __future__ import annotations

import re
import secrets
import sqlite3
import threading
import time
import weakref
from contextlib import closing
from datetime import UTC, datetime
from typing import Any

from caracole.web.app import MAX_BODY, Response, Route, WebApp, json_response
from caracole.web.pages import Refused
from caracole.web.peer_routes import _params

KEEP_SECONDS = 3600  # a file never asked for is let go after this
GONE = "No such file here: it was sent once already, or made more than an hour ago, or caracole serve restarted. " \
       "Export again."
NO_SUCH = "The Journal no longer holds that request."
NOT_A_JOB = 'Which request? {"job": <its number>}, or {} for the whole Journal.'
_ID = re.compile(r"[0-9a-f]{16}")

ROUTES = (
    Route("POST", "/journal/export", lambda app, asked, doc: make(app, doc), body="json", limit=MAX_BODY),
    Route("GET", "/api/journal/export", lambda app, asked: download(app, asked, _params(asked.target))),
)

# Each server's file made and not sent yet: its id, its name, its bytes and when it was made (``time.monotonic``).
_made: weakref.WeakKeyDictionary[WebApp, tuple[str, str, bytes, float]] = weakref.WeakKeyDictionary()
_made_lock = threading.Lock()


def _now() -> datetime:
    """When a file is made, as it says. Tests replace it."""
    return datetime.now(UTC)


def make(app: WebApp, doc: Any) -> Response:
    """``POST /journal/export``: the whole Journal's file, or the request's ``job`` names, made now and kept for its
    one GET."""
    from caracole import __version__
    from caracole.web import debug_export as export
    from caracole.web.app import overrides_or_none
    from caracole.web.jobs_routes import journal

    job_id = doc.get("job") if isinstance(doc, dict) else None
    if not isinstance(doc, dict) or (job_id is not None and (isinstance(job_id, bool) or not isinstance(job_id, int))):
        raise Refused(400, "Not exported", NOT_A_JOB)
    jobs = app.queue.snapshot()  # newest first
    job = next((j for j in jobs if j.id == job_id), None) if job_id is not None else None
    if job_id is not None and job is None:
        raise Refused(404, "Not exported", NO_SUCH)
    now = _now()
    overrides = overrides_or_none(app.cfg)
    try:
        with closing(app.connect()) as conn:
            conn.execute("BEGIN")  # one read transaction: every part of the file of one moment
            try:
                drawn = export.entries(journal(app, jobs, {j.id for j in jobs}))
                top = export.head(conn, made=now, side="computer", caracole=__version__, app=None)
                sites = export.sites(conn, lambda name: app.cfg.provider(name).enabled, now)
                books = export.library(conn)
                if job is None:
                    made = export.journal_file(top, sites, books,
                                               [(j, export.kind_of(j), drawn.get(j.id)) for j in jobs])
                else:
                    from caracole.overrides import song_entries

                    row = export.song_row(conn, job)
                    entries = song_entries(overrides, row["key"]) if overrides is not None and row else {}
                    urls = dict(overrides.artist_url) if overrides is not None else {}
                    made = export.request_file(top, sites, books, job, export.kind_of(job), drawn.get(job.id),
                                               export.song(conn, row, entries), export.known(conn, row, urls))
            finally:
                conn.rollback()
    except (sqlite3.Error, OSError) as e:
        raise Refused(503, "Not exported", f"The library's database can't be read: {e}.") from e
    data = export.dumps(made, [app.csrf])
    name = export.file_name(now, job_id)
    made_id = secrets.token_hex(8)
    with _made_lock:
        _made[app] = (made_id, name, data, time.monotonic())  # one never asked for: this one takes its place
    return json_response(200, {"export": made_id, "name": name, "size": len(data)})


def download(app: WebApp, asked, params: dict[str, str]) -> Response:
    """``GET /api/journal/export``: the file ``export`` names, once; 404 for one sent, older than an hour or never
    made; 405 for a HEAD, which would spend its one GET."""
    from caracole.download_names import content_disposition

    if asked.method == "HEAD":
        return Response(405, b"", [("Allow", "GET")])
    made_id = params.get("export", "")
    with _made_lock:
        found = _made.get(app)
        if found is None or not _ID.fullmatch(made_id) or not secrets.compare_digest(found[0], made_id):
            found = None
        else:
            del _made[app]
    if found is None or time.monotonic() - found[3] > KEEP_SECONDS:
        return json_response(404, {"error": GONE})
    _, name, data, _ = found
    return Response(200, data, [("Content-Type", "application/json; charset=utf-8"),
                                ("Content-Disposition", content_disposition(name))])
