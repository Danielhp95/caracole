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
import time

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
FIRST = f"(n) => n >= {FIRST_SCREEN} && n < {FIRST_SCREEN + BIG_GROUP + RUN_MIN}"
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


def test_a_fresh_open_shows_its_first_screen_before_the_rest(big, tmp_path):
    with _browser(tmp_path) as b:
        whole = _whole(b, big)
        assert whole["lines"] == 300
        _shown(b, big)  # a navigation: staged
        assert b.js(NAVIGATION) == "navigate"
        assert b.js(f"({FIRST})({LINES})")
        assert b.js(f"!({FILLED})")
        # every run holds lines drawn or stand-ins alone, and no stand-in is outside a run
        assert b.js("""Array.from(document.querySelectorAll('#list .line-later')).every((p) => p.closest('.cv')
          && !p.closest('.cv').querySelector('article.line'))""")
        first = "document.querySelector('#list article.line')"
        assert b.js(f"{first}.checkVisibility() && {first}.getBoundingClientRect().top < innerHeight")
        assert b.js("document.body.dataset.tab") == "library"
        assert b.js("!document.querySelector('#request-box[open]')")
        # The runs, their estimates, the page's height and the A-Z strip are the whole list's from the first paint.
        assert b.js(JUMPS) == whole["jumps"] and len(whole["jumps"]) > 2
        assert b.js(RUNS) == whole["runs"]
        assert abs(b.js(HEIGHT) - whole["height"]) <= 1
        # What waits to be filled is nothing a reader, a keyboard or a screen reader meets.
        assert b.js("""Array.from(document.querySelectorAll('#list .line-later')).every((p) =>
          !p.childElementCount && !p.textContent && p.getAttribute('aria-hidden') === 'true' && p.tabIndex < 0)""")
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        assert b.js(LINES) == 300
        assert b.js("document.querySelectorAll('#list .line-later, #list [data-later]').length") == 0
        assert abs(b.js(HEIGHT) - whole["height"]) <= 1  # no jump of the list's height as the rest arrives
        assert b.js(RUNS) == whole["runs"]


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


def test_on_a_laptop_the_rest_moves_nothing_on_the_screen(big, tmp_path):
    # A folded artist of a short row waits as a run of its own, at a folded artist's estimate, which with a mouse is a
    # few pixels more than such an artist lays out to: off the screen the page's height moves by that as the rest
    # arrives (as the runs' own estimates do as they come near the screen), what shows never.
    with _browser(tmp_path, size={"width": 1280, "height": 900}) as b:
        whole = _whole(b, big)
        _shown(b, big)
        tops = "Array.from(document.querySelectorAll('#list article.line'), (l) => l.getBoundingClientRect().top)" \
               ".filter((t) => t < innerHeight)"
        shown, height = b.js(tops), b.js(HEIGHT)
        assert abs(height - whole["height"]) <= whole["height"] * 0.03
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        b.js(FRAMES)
        assert b.js(tops)[:len(shown)] == shown
        assert b.js(HEIGHT) == whole["height"]


def test_without_the_hold_the_rest_is_filled_by_itself(big, tmp_path):
    with _browser(tmp_path, hold=False) as b:
        b.open(big)
        assert b.wait(FILLED, 60)
        assert b.js(LINES) == 300


def test_a_reload_draws_whole_and_keeps_the_place(big, tmp_path):
    with _browser(tmp_path) as b:
        _shown(b, big)
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        b.js("window.scrollTo(0, 6000)")
        b.scroll_settled()
        y = b.js("window.scrollY")
        assert y > 5000
        b.leave("location.reload()")
        assert b.wait(SHOWN, 60)
        assert b.js(LINES) == 300  # whole before it shows, the hold notwithstanding
        # At the reader's place, as before the first screen came first: the browser's restore, then the runs laid
        # out about it, which on a phone may differ from their estimates by up to a few lines (152 px seen here, on
        # the list drawn whole at once too).
        b.scroll_settled()
        assert abs(b.js("window.scrollY") - y) <= 200, (b.js("window.scrollY"), y)


def test_a_song_in_the_address_draws_whole_and_opens_its_card(big, tmp_path):
    with _browser(tmp_path) as b:
        last = _whole(b, big)["groups"][-1]["ids"][-1]
        _shown(b, big + f"#song={last}&open=1")
        assert b.js(LINES) == 300
        line = f"document.querySelector('#list article.line[data-id=\"{last}\"]')"
        assert b.wait(f"document.activeElement === {line}")
        assert b.wait(f"!{line}.querySelector(':scope > .line-panel').hidden")


def test_the_songbooks_tab_left_open_shows_first(big, tmp_path):
    with _browser(tmp_path) as b:
        _shown(b, big + "#tab=songbooks")
        assert b.js("document.body.dataset.tab") == "songbooks"
        assert b.js("document.getElementById('tab-songbooks').getAttribute('aria-selected')") == "true"
        assert b.js("getComputedStyle(document.querySelector('.lib-main') || document.getElementById('list'))"
                    ".display === 'none' || !document.getElementById('list').checkVisibility()")


def test_a_search_in_the_address_shows_its_songs_first_and_then_all_of_them(big, tmp_path):
    with _browser(tmp_path) as b:
        whole = _whole(b, big + "#q=a")
        assert whole["lines"] > FIRST_SCREEN
        _shown(b, big + "#q=a")
        assert b.js("document.getElementById('q').value") == "a"
        assert b.js("document.body.classList.contains('search-mode')")
        assert b.js(f"({FIRST})({LINES})")
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        assert b.js(GROUPS) == whole["groups"]


def test_the_a_to_z_strip_before_the_fill_lands_on_its_line(big, tmp_path):
    # By title, a letter's first is a line, which may not be filled yet: the jump fills the list first.
    with _browser(tmp_path) as b:
        _shown(b, big + "#sort=title")
        assert b.js(f"({FIRST})({LINES})")
        b.click("#jump button:last-child")
        assert b.wait(FILLED)
        assert b.wait("document.activeElement.matches('#list article.line')")


def test_a_page_of_a_few_songs_is_whole_at_once(conn, cfg, tmp_path):
    from test_library_long import _library

    url = _library(conn, cfg, [(f"Artist {n:02}", f"Song {n:02}") for n in range(20)])
    with _browser(tmp_path) as b:
        _shown(b, url)
        assert b.js(LINES) == 20
        assert b.js("document.querySelectorAll('#list .line-later').length") == 0
        b.js("window.caracoleLibrary.fill()")
        assert b.wait(FILLED)
        assert b.js(LINES) == 20


def test_a_link_of_the_first_lines_is_pressed_before_the_rest_is_filled(big, tmp_path):
    stay = "addEventListener('click', (e) => { if (e.target.closest && e.target.closest('a')) e.preventDefault(); });"
    with _browser(tmp_path) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=stay)
        _shown(b, big)
        assert b.js(f"!({FILLED})")
        title = b.js("document.querySelector('#list article.line h3').textContent")
        go = link_of(b, title, "h.endsWith('sheet.html')")
        b.click(go)
        assert b.js(f"document.querySelector('{go}').classList.contains('pressed')")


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


# No frame ever made: what drawn.js waits for on a page in sight never comes.
NO_FRAMES = "window.requestAnimationFrame = () => 0;"
OUT_OF_SIGHT = "Object.defineProperty(document, 'visibilityState', { get: () => 'hidden' });"


def test_a_page_loaded_out_of_sight_is_filled_with_no_frame(big, tmp_path):
    """A page loaded in a tab out of sight, for which the browser makes no frame, has its list filled all the same
    (drawn.js: a task, not a frame), so that it is whole when it is shown; a page in sight waits for its frame."""
    with _browser(tmp_path, hold=False) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=NO_FRAMES)
        b.open(big)
        assert b.wait(SHOWN, 60)
        assert b.js(NAVIGATION) == "navigate"
        time.sleep(1)
        assert b.js(f"!({FILLED})")  # in sight: its fill waits for a frame, which never comes here
        assert b.js(f"({FIRST})({LINES})")
    with _browser(tmp_path, hold=False) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=NO_FRAMES + OUT_OF_SIGHT)
        b.open(big)
        assert b.wait(SHOWN, 60)
        assert b.wait(FILLED, 10)
        assert b.js(LINES) == 300
