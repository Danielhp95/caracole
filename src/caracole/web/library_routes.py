"""caracole serve's library page and its forms: a song requested, and a song of the library fetched now.

    GET  /, /index.html   the library page, with its forms (library_page, WebControls), its Sync tab, the last,
                          and the sync's sheet (sync_routes.py, sync_file_routes.py), and its line in the log
                          (page_log.py); its data kept between requests until anything it reads changes
                          (library_kept.py)
    POST /request         a song for wanted.txt, its ``artist`` and ``title`` (or one text, ``q``, read as
                          song_names.py reads it); with ``fetch``, looked up now too; with ``youtube``, its sheet
                          made from that YouTube video instead (youtube_routes.py)
    POST /fetch           look a song of the library up now, unless it needs review first
    GET  /favicon.ico     the pages' icon (page_icon.py), for a browser that asks for it by this name

The library page alone may be kept by the browser: it is sent ``Cache-Control: private, no-cache`` (``LIBRARY_CACHE``)
with a strong ``ETag``, the first 32 hex digits of its bytes' SHA-256, and a GET or HEAD whose ``If-None-Match`` names
it is answered 304 with those two headers and no body (``kept_by_browser``); every other answer keeps app.py's
``no-store``. ``no-store`` kept a browser's back/forward cache from restoring the page after a sheet (Chromium's
``response-cache-control-no-store``); ``no-cache`` lets it, and lets a Back the cache let go show the page from the
HTTP cache, or ask it again with its ETag. Its bytes hold everything of the request (the form token, the requests of
now, the token below), so a 304 is only ever answered for the very bytes the browser holds: a server restarted
since (another form token) answers the page whole. The page says its token, ``server.page``
(library_kept.page_token), which ``/jobs.json?page=1`` says as it is now (jobs_routes.py): a page shown from a cache
with no request can tell it is behind.

A request is written to wanted.txt at once, with ``wanted.append_wanted``, the
function ``caracole add`` writes it with, and before the database: the line is
there even when the queue is full or the server stops (``wanted_line``, which
the lookup page's requests share, search_routes.py). A request and a fetch
then queue their commands (jobs.py): a song looked up now (``fetch``, a
fetch, a lookup) is one ``caracole get --progress``. Without JavaScript, the
answer sends the browser to the request in the Requests tab. The library page's script
asks for JSON (``Accept: application/json``) and gets the job, as /jobs.json
gives it (``WebApp.queued``), so it stays on the page and shows the song's
progress on its card.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from caracole.web.app import FRAMES, Response, Route, WebApp, html_response, no_such_song, not_ignored, same_song, song_id
from caracole.web.jobs import INDEX_READS, REMOVING, add_steps, lookup_steps
from caracole.web.jobs_routes import views
from caracole.web.pages import Refused
from caracole.web.review_routes import review_first

if TYPE_CHECKING:
    from caracole.wanted import WantedLine
    from caracole.web.app import Request

LIMITS = {"artist": 200, "title": 300, "album": 300, "duration": 12}  # characters
TEXT_LIMIT = 500  # a request's one text, ``q``, in characters
LIBRARY_CACHE = "private, no-cache"  # the library page's Cache-Control: kept, and asked again before it is shown
PICK_LIMITS = {"ug": 300, "tab": 600, "lacuerda": 600, "harptabs": 600, "gametabs": 600, "ireal": 600}


ROUTES = (
    Route("GET", "/", lambda app, asked: library(app, asked)),
    Route("GET", "/index.html", lambda app, asked: library(app, asked)),
    Route("POST", "/request", lambda app, asked, form: request(app, form)),
    Route("POST", "/fetch", lambda app, asked, form: fetch(app, form)),
    Route("GET", "/favicon.ico", lambda app, asked: icon()),
)


def library(app: WebApp, asked: Request) -> Response:
    """The library page, its data kept since an earlier request while nothing it reads has changed (library_kept.py)
    and its ``server`` member, the requests of now, this request's; and its line in the log (page_log.py: what it
    holds, the database it read, how long it took and the host it was asked of, "(kept)" when it was; a warning for a
    page with no songs, or a database that can't be read, which is refused as ever)."""
    from caracole.library_page import WebControls, build_library_page
    from caracole.page_log import PageBuild
    from caracole.web.alphatab import available
    from caracole.web.library_kept import fingerprint, page_token

    built = PageBuild(app.cfg, "served", asked.headers.get("host") or "no host")
    # The queue's changes before its requests are read: a change after it is on this page or not, and the page's token
    # says the older count, never a newer one than the requests it shows.
    changes = app.queue.changes
    # The fingerprint first, before anything the kept data is built from is read (overrides.toml, each song's review
    # state for ``held``, the build itself): a write after it is in this page or not, and builds the next one again.
    seen = fingerprint(app.cfg, app.queue.ended)
    overrides = app.overrides(" Fix it, then reload this page.")
    from caracole.songs import list_songs

    jobs = app.queue.snapshot()
    try:
        with app.db() as conn:
            busy = _song_ids(conn, app.queue.fetching_keys())
            held = frozenset(s.id for s in list_songs(conn) if review_first(s, overrides))
            removing = _song_ids(conn, {job.song_key.removeprefix(REMOVING) for job in jobs
                                        if job.active and job.song_key.startswith(REMOVING)})
            # Every request on its way, which the page's script shows where it belongs (``kind``): a
            # song's on its card, a removal's on its song's, a songbook's change on its songbook's. A
            # LaCuerda artist page's read, a query of its search, or a harptabs.com artist page's read, is no
            # song's: what asked for it follows it.
            active = tuple(views(app, conn, overrides, jobs, only=[
                j for j in jobs if j.active and not j.song_key.startswith(INDEX_READS)]))
            controls = WebControls(app.csrf, busy, app.queue.active_count(), held, removing=removing, jobs=active,
                                   timers=app.timers, guitar=available(app.cfg.alphatab_dir),
                                   badge=app.library_name.badge, sync="tab", lyrics_search=True,
                                   page=page_token(seen, changes))
            html = build_library_page(conn, app.cfg, overrides, datetime.now(UTC).replace(microsecond=0),
                                      controls=controls, note=built.note,
                                      keep=lambda build: app.library.kept(seen, build, built))
    except Refused as e:
        if isinstance(e.__cause__, (sqlite3.Error, OSError)):  # app.db(): the database can't be opened or read
            built.failed(e.__cause__)
        raise
    built.done()
    # The page's own CSP is in its meta tag; a header CSP would apply on top of it.
    return kept_by_browser(asked, html_response(200, html, csp=FRAMES))


def kept_by_browser(asked: Request, page: Response) -> Response:
    """The library page ``page`` sent as the browser may keep it (``LIBRARY_CACHE``, its ``ETag``), or, to a request
    whose ``If-None-Match`` names that ETag, a 304 with those two headers and no body (the App adds every answer's
    others)."""
    import hashlib

    tag = f'"{hashlib.sha256(page.body).hexdigest()[:32]}"'
    if matches(asked.headers.get("if-none-match"), tag):
        return Response(304, b"", [("Cache-Control", LIBRARY_CACHE), ("ETag", tag)])
    page.headers.extend((("Cache-Control", LIBRARY_CACHE), ("ETag", tag)))
    return page


def matches(if_none_match: str | None, tag: str) -> bool:
    """Whether an ``If-None-Match`` names ``tag``: ``*``, or one of its comma-separated tags, weak or strong (a GET's
    comparison is the weak one, RFC 9110 13.1.2)."""
    if not if_none_match:
        return False
    named = [one.strip() for one in if_none_match.split(",")]
    return "*" in named or tag in (one.removeprefix("W/") for one in named)


def icon() -> Response:
    """The mark every page carries inline, for a browser that asks for /favicon.ico anyway: an SVG, which,
    opened as a page of its own, may load and run nothing."""
    from caracole.page_icon import SVG

    return Response(200, SVG.encode("utf-8"), [("Content-Type", "image/svg+xml"),
                                                ("Content-Security-Policy", f"default-src 'none'; {FRAMES}")])


def request(app: WebApp, form: dict[str, str]) -> Response:
    """A song for wanted.txt, as ``caracole add`` writes it, and its commands queued; with ``lacuerda``, the
    LaCuerda song you picked, which its command records for the nightly run (Add for tonight's run); with
    ``youtube``, its sheet made from that YouTube video in place of a lookup (youtube_routes.py). One text, ``q``,
    in place of the artist and the title, is read as every page reads one (``named_form``)."""
    form = named_form(app, form)
    if form.get("youtube", "").strip():
        from caracole.web.youtube_routes import sheet_from_youtube

        return sheet_from_youtube(app, form)
    lacuerda = lacuerda_field(form)
    line, note = wanted_line(app, form)
    display = f"{line.artist} - {line.title}"
    fetch = form.get("fetch") in ("1", "on", "yes")
    if fetch:  # `caracole get` adds the song itself
        steps = lookup_steps(line.artist, line.title, album=line.album, duration_ms=line.duration_ms,
                             lacuerda=lacuerda)
    else:
        steps = add_steps(line.artist, line.title, album=line.album, duration_ms=line.duration_ms,
                          lacuerda=lacuerda)
    job, _ = app.submit(f"{'Fetch' if fetch else 'Add'} {display}", line.identity, steps, fetching=fetch,
                        note=note, display=display,
                        full=f"{note} The queue is full: nothing else queued. Tonight's run looks for it, or "
                             "request again once the queue empties.")
    return app.queued(job)


def fetch(app: WebApp, form: dict[str, str]) -> Response:
    """Look a song of the library up now: one ``caracole get``, as Fetch it now and the lookup page do."""
    from caracole.songs import get_song

    asked = song_id(form.get("song", ""))
    overrides = app.overrides()
    with no_such_song(), app.db() as conn:
        song = get_song(conn, asked)
    same_song(song, form)
    not_ignored(song, overrides)
    if review_first(song, overrides):
        raise Refused(409, "Pick its match first",
                      f"Not sure which UG song {song.display} is, so we can't fetch it yet. Run caracole "
                      "review or settle it in overrides.toml, then fetch.")
    job, _ = app.submit(f"Fetch {song.display}", song.key, lookup_steps(song.artist, song.title), fetching=True,
                        display=song.display)
    return app.queued(job)


def named_form(app: WebApp, form: dict[str, str]) -> dict[str, str]:
    """``form`` with the artist and the title its one text ``q`` names (song_names.py ``read_names``, as the pages'
    forms are filled in from a query), when it gives neither; as it is otherwise. Refused for a text too long, or one
    that doesn't say who its artist is: nothing is written then."""
    from caracole.song_names import read_names

    text = " ".join(form.get("q", "").split())
    if not text or form.get("artist", "").strip() or form.get("title", "").strip():
        return form
    if len(text) > TEXT_LIMIT:
        raise Refused(400, "Too long", f"Too long: {TEXT_LIMIT} characters at most.")
    with app.db() as conn:
        named = read_names(conn, text)
    if named is None or not all(named):
        raise Refused(400, "Not a song", f"“{text}” names no artist. Write “Artist - Title”, or fill in "
                                         "both.")
    return {**form, "artist": named[0], "title": named[1]}


def wanted_line(app: WebApp, form: dict[str, str]) -> tuple[WantedLine, str]:
    """The form's song written to wanted.txt, as ``caracole add`` writes it, with a note of where;
    Refused when it isn't."""
    from caracole.wanted import append_wanted, find_wanted, parse_duration

    values = {name: form.get(name, "").strip() for name in LIMITS}
    for name, value in values.items():
        if len(value) > LIMITS[name]:
            raise Refused(400, "Too long", f"The {name} is too long: {LIMITS[name]} characters at most.")
        if any(unicodedata.category(c) == "Cc" and not c.isspace() for c in value):
            # a NUL would reach wanted.txt and a command no process can be started with
            raise Refused(400, "Not a song", f"The {name} holds a control character: write it as letters.")
    artist, title, album = values["artist"], values["title"], values["album"] or None
    if not artist or not title:
        raise Refused(400, "Not a song", "A song needs an artist and a title.")
    duration_ms = None
    if values["duration"]:
        try:
            duration_ms = parse_duration(values["duration"])
        except ValueError as e:
            raise Refused(400, "Not a length", f"The length is a {e}.") from e
        if duration_ms is None:
            raise Refused(400, "Not a length", (f"The length {values['duration']!r} isn't a duration. "
                                                "Write m:ss, h:mm:ss or seconds."))
    path = app.cfg.wanted_file
    with app._wanted:
        try:
            listed = find_wanted(path, artist, title) is not None
            line = append_wanted(path, artist, title, album, duration_ms)
        except ValueError as e:  # a song the file can't hold, such as an artist with " - " in it
            raise Refused(400, "Not added", f"Can't add this song: {e}") from e
        except OSError as e:
            raise Refused(500, "Not added", f"Couldn't write wanted.txt: {e.strerror or e}") from e
    return line, f"{'Already in' if listed else 'Added to'} wanted.txt, line {line.line_no}."


def harptabs_field(form: dict[str, str]) -> str | None:
    """A form's ``harptabs``, the harptabs.com tab picked, written as caracole asks for it; None for none; Refused for
    one that is no harptabs.com tab's page."""
    from caracole.overrides import OverridesError, harptabs_pick_from_url

    value = form.get("harptabs", "").strip()
    if not value:
        return None
    if len(value) > PICK_LIMITS["harptabs"]:
        raise Refused(400, "Too long", f"The harptabs pick is too long: {PICK_LIMITS['harptabs']} characters at most.")
    try:
        return harptabs_pick_from_url(value).url
    except OverridesError as e:
        raise Refused(400, "Not a pick", f"Not a harptabs tab: {e}") from e


def gametabs_field(form: dict[str, str]) -> str | None:
    """A form's ``gametabs``, the gametabs.net tab picked, written as caracole asks for it; None for none; Refused for
    one that is no gametabs.net tab's page."""
    from caracole.overrides import OverridesError, gametabs_pick_from_url

    value = form.get("gametabs", "").strip()
    if not value:
        return None
    if len(value) > PICK_LIMITS["gametabs"]:
        raise Refused(400, "Too long", f"The gametabs pick is too long: {PICK_LIMITS['gametabs']} characters at most.")
    try:
        return gametabs_pick_from_url(value).url
    except OverridesError as e:
        raise Refused(400, "Not a pick", f"Not a gametabs tab: {e}") from e


def ireal_field(form: dict[str, str]) -> str | None:
    """A form's ``ireal``, the chart of iReal Pro's forum picked, written as caracole writes it; None for none;
    Refused for one that is no thread's page."""
    from caracole.overrides import OverridesError, ireal_pick_from_url

    value = form.get("ireal", "").strip()
    if not value:
        return None
    if len(value) > PICK_LIMITS["ireal"]:
        raise Refused(400, "Too long", f"The ireal pick is too long: {PICK_LIMITS['ireal']} characters at most.")
    try:
        return ireal_pick_from_url(value).url
    except OverridesError as e:
        raise Refused(400, "Not a pick", f"Not an iReal Pro chart: {e}") from e


def lacuerda_field(form: dict[str, str]) -> str | None:
    """A form's ``lacuerda``, the LaCuerda song or version picked, written as caracole asks for it; None for
    none; Refused for one that is no LaCuerda song's page."""
    from caracole.overrides import OverridesError, lacuerda_pick_from_url

    value = form.get("lacuerda", "").strip()
    if not value:
        return None
    if len(value) > PICK_LIMITS["lacuerda"]:
        raise Refused(400, "Too long", f"The lacuerda pick is too long: {PICK_LIMITS['lacuerda']} characters at most.")
    try:
        return lacuerda_pick_from_url(value).url
    except OverridesError as e:
        raise Refused(400, "Not a pick", f"Not a LaCuerda song: {e}") from e


def _song_ids(conn: sqlite3.Connection, keys: set[str]) -> frozenset[int]:
    if not keys:
        return frozenset()
    marks = ",".join("?" * len(keys))
    return frozenset(row[0] for row in conn.execute(f"SELECT id FROM songs WHERE key IN ({marks})", sorted(keys)))
