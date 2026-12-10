"""caracole serve's Guitar Pro page: a song's Guitar Pro file, or its text guitar tab, drawn and played in the
browser, with alphaTab.

    GET  /guitar?file=    the page of a Guitar Pro file or a text tab caracole keeps (``file``: its path in the
                          library), with the file's bytes inline (guitar_page.py)
    GET  /assets/alphatab[/<name>]  alphaTab's bundle (alphatab.py), which that page loads: to any origin,
                          kept for good

``/guitar`` shows only a file caracole recorded as a song's Guitar Pro file (``inbox.guitar_files``: a
``guitar-N.<ext>`` in the files table, filed from the inbox or downloaded from gtptabs.com) in a format alphaTab
reads (``inbox.BROWSER_EXTENSIONS``): any other path, a Power Tab file, a file gone from the library, a link in its
place or a folder of the path that is one (``files.read_library_file`` opens every part of the path without
following a link) is Refused (404). A file past 8 MiB (``MAX_FILE``) is too large (413).

``/guitar`` shows a text guitar tab caracole recorded too (``inbox.text_tab_files``: Ultimate Guitar's ``tab.txt`` of
a version of kind ``tabs``, gametabs.net's ``gametab-N.txt`` of kind ``gametab``), labelled "Guitar tab" or "Game
music tab N", which the page converts in the browser (textab.js): the same checks, a cap of 512 KiB (``MAX_TEXT``),
and its own words when it is gone ("That tab is gone from the library. Tonight's run fetches it again."), and the
song's tempo when a sheet of it states one (``song_tempo``: ``sheet.txt``, then ``sheet (auto).txt``, whose head says
the tempo heard), which textab.js plays a tab that states none at; a Guitar Pro file carries its own. Any path that is
neither is "Not a tab file". The page is made for each request, and nothing is written into the library. It is served
in a sandbox with its own policy (``guitar_page.policy``), which the route sets as its header.

The page loads the bundle by its address under ``/assets/alphatab/``, which names its hash, so the bundle is sent
with ``Cache-Control: immutable``; any other name there is 404. The page's sandbox gives it an origin of its own, so
the bundle is asked for by another origin: it is the same for anyone (alphaTab, its font and its SoundFont, all
published), so it is answered to any origin (``Access-Control-Allow-Origin: *``). Without alphaTab
(``CARACOLE_ALPHATAB_DIR`` unset), ``/guitar`` of a text tab caracole keeps sends the browser to the text itself (303),
and of any other path says so (503); the library page offers Guitar Pro files as downloads alone, and
``/assets/alphatab/`` answers 404.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, quote, urlsplit

from caracole.web.app import FRAMES, Response, Route, WebApp, address, html_response
from caracole.web.pages import Refused

if TYPE_CHECKING:
    from caracole.songs import Song
    from caracole.web.alphatab import AlphaTab

ASSETS = "/assets/alphatab/"
MAX_PATH = 1200  # characters: two names of 120 bytes and a file name, percent-encoded at worst
MAX_FILE = 8 * 1024 * 1024  # bytes: a Guitar Pro file is tens of kilobytes; the page holds it in base64
MAX_TEXT = 512 * 1024  # bytes: a text tab is a few kilobytes, 51 KB the largest the owner's library holds
ONE_YEAR = 365 * 24 * 3600

ROUTES = (
    Route("GET", "/guitar", lambda app, asked: guitar(app, asked.target)),
    Route("GET", ASSETS, lambda app, asked: asset(app, address(asked)[len(ASSETS):]), under=True),
)

NOT_KEPT = Refused(404, "Not a tab file", "Not a Guitar Pro file or a guitar tab in the library.")
POWER_TAB = Refused(404, "A Power Tab file", "alphaTab can't read Power Tab files. Download it from its song's ⋯ "
                                             "in the library.")
NO_ALPHATAB = Refused(503, "No alphaTab here", "No alphaTab on this server (CARACOLE_ALPHATAB_DIR isn't set), so no "
                                               "Guitar Pro in the browser. Download the file from its song's ⋯ in "
                                               "the library.")


def alphatab(app: WebApp) -> AlphaTab:
    """alphaTab's bundle; NO_ALPHATAB without it."""
    from caracole.web.alphatab import Missing, load

    try:
        return load(app.cfg.alphatab_dir)
    except Missing:
        raise NO_ALPHATAB from None


def guitar(app: WebApp, target: str) -> Response:
    """``GET /guitar?file=…``: the page of a song's Guitar Pro file or text tab."""
    from caracole.inbox import guitar_files, text_tab_files
    from caracole.library_page import sheet_href
    from caracole.songs import get_song
    from caracole.web import guitar_page
    from caracole.web.app import no_such_song, redirect
    from caracole.web.files import NotServed, read_library_file

    try:
        fields = parse_qs(urlsplit(target).query, errors="strict", max_num_fields=4)
    except (UnicodeDecodeError, ValueError):
        raise Refused(400, "Not an address", "Can't read that address.") from None
    asked = fields.get("file", [])
    if len(asked) != 1 or not asked[0] or len(asked[0]) > MAX_PATH or any(ord(c) < 32 for c in asked[0]):
        raise NOT_KEPT
    path = asked[0]
    try:
        at = alphatab(app)
    except Refused:
        with app.db() as conn:
            if text_tab_files(conn, path=path):  # the text itself, as the library page's link was before
                return redirect("/" + quote(path))
        raise
    with app.db() as conn:
        kept = guitar_files(conn, path=path)
        tabs = [] if kept else text_tab_files(conn, path=path)
        if not kept and not tabs:
            raise NOT_KEPT
        if kept and not kept[0].in_browser:
            raise POWER_TAB
        song_id = kept[0].song_id if kept else tabs[0].song_id
        with no_such_song():
            song = get_song(conn, song_id)
    try:
        data, _kind, _download = read_library_file(app.cfg.library_dir, path,
                                                   hidden=(app.cfg.state_dir, app.cfg.cache_dir))
    except NotServed:
        if tabs:
            raise Refused(404, "Not in the library", "That tab is gone from the library. Tonight's run fetches it "
                                                  "again.") from None
        raise Refused(404, "Not in the library", "That Guitar Pro file is gone from the library. Tonight's run fetches it "
                                              "again, or files it from the inbox.") from None
    if len(data) > (MAX_TEXT if tabs else MAX_FILE):
        raise Refused(413, "Too large", "Too large to show here. Download it.")
    sheet = sheet_href(app.cfg.library_dir, song)
    viewer = _viewer_path(sheet)
    label = tabs[0].label if tabs else f"Guitar Pro {kept[0].number}"
    html = guitar_page.build_page(title=song.title, artist=", ".join(song.artists or [song.artist]), song_id=song.id,
                                  path=path, label=label, data=data, at=at, sheet=viewer,
                                  library_name=app.library_name, kind="text" if tabs else "gp",
                                  tempo=song_tempo(app, song) if tabs else None)
    # A sandbox, an origin of its own; downloads, for its Download link (the file is sent as an attachment).
    csp = f"sandbox allow-scripts allow-downloads; {guitar_page.policy(at)}; {FRAMES}"
    return html_response(200, html, csp=csp)


def song_tempo(app: WebApp, song: Song) -> int | None:
    """The song's tempo, for its text tab's page: the first a sheet of it states (``viewer.sheet.parse_sheet``'s
    ``tempo``), ``sheet.txt`` then ``sheet (auto).txt`` (``songs.SHEET_FILE_NAMES``; an auto sheet's head says the
    tempo heard, "Tempo: N bpm"), each read as ``files.read_library_file`` reads a file (no link followed) and as
    UTF-8; a sheet that is not there or can't be read states none. None when none does."""
    from caracole.library import song_dir
    from caracole.songs import SHEET_FILE_NAMES
    from caracole.viewer.sheet import parse_sheet
    from caracole.web.files import NotServed, read_library_file

    folder = song_dir(app.cfg.library_dir, song).relative_to(app.cfg.library_dir).as_posix()
    for name in SHEET_FILE_NAMES:
        try:
            data, _kind, _download = read_library_file(app.cfg.library_dir, f"{folder}/{name}",
                                                       hidden=(app.cfg.state_dir, app.cfg.cache_dir))
            text = data.decode("utf-8")
        except (NotServed, OSError, UnicodeDecodeError):
            continue
        if (tempo := parse_sheet(text).tempo) is not None:
            return tempo
    return None


def _viewer_path(href: str | None) -> str | None:
    """The library path of the song's sheet viewer, from its sheet's link (``library_page.sheet_href``, percent-
    encoded), when that is a viewer; None else."""
    from urllib.parse import unquote

    if href is None or not href.endswith(".html"):
        return None
    return unquote(href)


def asset(app: WebApp, name: str) -> Response:
    """``GET /assets/alphatab/<name>``: alphaTab's bundle, by the name the page loads it by."""
    from caracole.web.alphatab import Missing, load

    try:
        at = load(app.cfg.alphatab_dir)
    except Missing:
        raise Refused(404, "Not found", "No alphaTab on this server (CARACOLE_ALPHATAB_DIR isn't set).") from None
    if name != at.name:
        raise Refused(404, "Not found", "No such alphaTab file here.")
    return Response(200, at.body, [
        ("Content-Type", "text/javascript; charset=utf-8"),
        ("Access-Control-Allow-Origin", "*"),
        ("Cross-Origin-Resource-Policy", "cross-origin"),
        ("Cache-Control", f"public, max-age={ONE_YEAR}, immutable"),
        ("Content-Security-Policy", f"default-src 'none'; {FRAMES}"),
    ])
