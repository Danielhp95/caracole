"""The library's first screen first (the page-transitions spec's D5), in Chromium: on a fresh open (a navigation whose
address names no song), index.html's first draw makes every run of its list (``.cv``, with what each holds, so that
the page's height and the A-Z strip are whole from the first paint) and fills the lines of the first ``FIRST_SCREEN``
(60) shown; drawn.js then shows the page, and the rest of the lines are filled in a later task, after which
``document.body.dataset.filled`` is "1". A reload, a Back (``back_forward``), or an address naming a song draws the
whole list before the page shows, so that the browser puts the reader back at their place. A page given
``window.caracoleHoldFill = true`` before its scripts waits for ``window.caracoleLibrary.fill()``: the tests' hold, to
look at the page between the two.

Most tests read tests/helpers/big_library.py's library of 300 songs, opened as a file."""

from __future__ import annotations

import threading

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.songbooks import keep_sheet, render_sheets
from test_library_long import SHAPE, _check_shape
from test_library_page import GROUPS
from test_viewer_back import NAVIGATION, link_of

from caracole.songs import update_song
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS

FIRST_SCREEN = 60  # library.js's
RUN, RUN_MIN, BIG_GROUP = 40, 8, 50  # library.js's: the run the 60th line is in is drawn whole
PHONE = {"width": 390, "height": 844, "mobile": True}
HOLD = "window.caracoleHoldFill = true;"
FRAMES = "new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))"
SHOWN = "!document.body.classList.contains('drawing')"
FILLED = "document.body.dataset.filled === '1'"
LINES = "document.querySelectorAll('#list article.line').length"
JUMPS = "Array.from(document.querySelectorAll('#jump button'), (b) => b.textContent)"
# Each run of the list (a .cv) as it is cut and what it says it holds, in order; a folded artist of a short row made
# a run of its own until its line is filled (``data-later``) left out.
RUNS = """Array.from(document.querySelectorAll('#list .cv:not([data-later])'), (cv) => [cv.tagName, cv.className,
  ...['--bands', '--lines', '--folds', '--parts', '--fold-parts'].map((p) => cv.style.getPropertyValue(p))])"""
HEIGHT = "document.scrollingElement.scrollHeight"
NO_CACHE = "--disable-back-forward-cache"


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    """big_library's library of 300 songs, built once for the module: its index.html's address."""
    from helpers.big_library import build

    return build(tmp_path_factory.mktemp("first") / "lib", 300).resolve().as_uri()


def _browser(tmp_path, *, size=None, hold=True, args=()) -> Browser:
    try:
        b = Browser(tmp_path / "chrome", **(size or PHONE), args=args)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    if hold:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=HOLD)
    return b


def _shown(b: Browser, url: str) -> None:
    if b.js("location.href.split('#')[0]") == url.split("#")[0]:  # a document of its own, not a fragment's change
        b.open("data:text/html,<p>between")
    b.open(url)
    assert b.wait(SHOWN, 60)
    b.js(FRAMES)


def _whole(b: Browser, url: str) -> dict:
    """The list as a reload draws it, whole: its groups, its runs, its letters and its height."""
    _shown(b, url)
    b.leave("location.reload()")
    assert b.wait(SHOWN, 60)
    assert b.js(NAVIGATION) == "reload"
    b.js(FRAMES)
    return {"groups": b.js(GROUPS), "runs": b.js(RUNS), "jumps": b.js(JUMPS), "height": b.js(HEIGHT),
            "lines": b.js(LINES)}


def test_after_the_fill_the_list_is_the_list_drawn_whole(big, tmp_path):
    with _browser(tmp_path) as b:
        whole = _whole(b, big)
        _shown(b, big)
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        b.js(FRAMES)
        assert b.js(GROUPS) == whole["groups"]  # the same lines in the same order: the keyboard's and a reader's
        assert b.js(RUNS) == whole["runs"]
        _check_shape(b.js(SHAPE))


def test_a_song_in_the_address_draws_whole_and_opens_its_card(big, tmp_path):
    with _browser(tmp_path) as b:
        last = _whole(b, big)["groups"][-1]["ids"][-1]
        _shown(b, big + f"#song={last}&open=1")
        assert b.js(LINES) == 300
        line = f"document.querySelector('#list article.line[data-id=\"{last}\"]')"
        assert b.wait(f"document.activeElement === {line}")
        assert b.wait(f"!{line}.querySelector(':scope > .line-panel').hidden")


# --- the reader's place, come back by Back --------------------------------------------------------------------------

FILLERS = 140
SHEET_SONG = ("Lantern", "Pine Needles")


@pytest.fixture
def site(conn, cfg):
    """caracole serve on a free port for a library of FILLERS songs and one with its sheet, which comes after
    them; its address. Shut down after the test."""
    for n in range(FILLERS):
        update_song(conn, add_song(conn, f"Artist {n:03}", f"Song {n:03}").id, status="found")
    sheet = add_song(conn, *SHEET_SONG)
    keep_sheet(conn, cfg, sheet)
    update_song(conn, sheet.id, status="found")
    render_sheets(conn, cfg)
    conn.commit()
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()
    server.server_close()


def test_back_from_a_sheet_draws_whole_and_lands_at_the_readers_place(site, tmp_path):
    # No back/forward cache: the library loaded again by Back (``back_forward``), as a WebView that let it go loads
    # it. Drawn whole before it shows, the hold notwithstanding, so that the browser puts the reader back where they
    # were, never at the top of a short page.
    with _browser(tmp_path, size={"width": 1280, "height": 900}, args=(NO_CACHE,)) as b:
        b.open(site)
        assert b.wait(SHOWN, 60)
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        go = link_of(b, SHEET_SONG[1], "h.endsWith('sheet.html')")
        b.js(f"document.querySelector('{go}').scrollIntoView({{ block: 'center' }})")
        b.scroll_settled()
        y = b.js("window.scrollY")
        assert y > 2000
        b.click(go)
        assert b.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        b.click("a.back")
        assert b.wait("['/', '/index.html'].includes(location.pathname) && document.readyState === 'complete'"
                      f" && {SHOWN}", 60)
        assert b.js(NAVIGATION) == "back_forward"
        assert b.js(LINES) == FILLERS + 1
        assert b.wait(f"Math.abs(window.scrollY - {y}) < 2"), (b.js("window.scrollY"), y)
        assert b.js("document.body.dataset.tab") == "library"
