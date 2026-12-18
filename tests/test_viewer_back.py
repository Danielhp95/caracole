"""A viewer page's ‹ to the library (layers.js ``behind`` and its own ``leave``; guitar.js's own), in Chromium,
through caracole serve: when the page was opened from the library, the library is the page behind it, and ‹ goes back
to it in the history, past every layer the page has open, so that the library comes back as it was (scrolled where
the reader left it, on its tab, with its search), as the browser's Back brings it. Otherwise (the page opened by its
address, or from the library's file, which sends no referrer) ‹ is the link it always was; and the harmonica tab's ‹
to its chord sheet stays a link, which carries the reader's choices in its address.

The library: about 60 songs, so that its list scrolls; one with a chord sheet, one with a harmonica tab and no sheet, and
one with a Guitar Pro file (whose page wants alphaTab: that test skips without it, as test_web_guitar_browser.py's).
Every click is a real one (``Browser.click``); a navigation is waited for by the new document's address.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import replace

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.guitar import SYNTHETIC, alphatab_dir, keep_guitar
from helpers.songbooks import FakeChordPro, keep_sheet, render_sheets
from test_render_harmonica import keep_tab
from test_viewer_panels import chord

from caracole.overrides import Overrides
from caracole.songbook import make_songbook, render_songbooks, songbooks_file
from caracole.songs import update_song
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS

FILLERS = 57  # with the sheet's song, the harmonica's and the Guitar Pro's: 60
SHEET_SONG = ("Lantern", "Pine Needles")  # last in the list, by its artist
HARP_SONG = ("Harbor", "Reed Song")
GUITAR_SONG = ("Gamma", "Fret Study")

NAVIGATION = "performance.getEntriesByType('navigation')[0].type"
# Every pageshow of each document, persisted or not: a library the browser kept whole comes back with one persisted.
SHOWS = ("addEventListener('pageshow', (e) => {"
         " window.caracoleShows = (window.caracoleShows || []).concat(e.persisted); });")
LIBRARY_AGAIN = ("['/', '/index.html'].includes(location.pathname) && document.readyState === 'complete'"
                 " && !!document.querySelector('#list article')")


def library(conn, cfg) -> None:
    """The library: FILLERS songs with nothing, and the three with a page each, rendered."""
    for n in range(FILLERS):
        update_song(conn, add_song(conn, f"Artist {n:02}", f"Song {n:02}").id, status="found")
    sheet = add_song(conn, *SHEET_SONG)
    keep_sheet(conn, cfg, sheet)
    harp = add_song(conn, *HARP_SONG)
    keep_tab(conn, cfg, harp)
    for song in (sheet, harp):
        update_song(conn, song.id, status="found")
    render_sheets(conn, cfg)
    conn.commit()


@pytest.fixture
def serving():
    """``serving(cfg, slow)``: caracole serve on a free port for ``cfg``; its address. Shut down after the test."""
    started = []

    def start(cfg, slow: dict | None = None) -> str:
        app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
        if slow is not None:  # the library page answered ``slow["seconds"]`` late, as a phone's server builds it
            answer = app.handle

            def handle(request):
                if request.target.split("#")[0] in ("/", "/index.html") and slow["seconds"]:
                    slow["held"] = slow.get("held", 0) + 1
                    time.sleep(slow["seconds"])
                return answer(request)

            app.handle = handle
        server = make_server(app, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        started.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}/"

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


@pytest.fixture
def site(conn, cfg, serving):
    library(conn, cfg)
    return serving(cfg)


def browser(tmp_path, *, args=(), **size) -> Browser:
    try:
        page = Browser(tmp_path / "chrome", args=args, **size)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.send("Page.addScriptToEvaluateOnNewDocument", source=SHOWS)
    return page


def link_of(page: Browser, title: str, test: str) -> str:
    """The selector of the play link on ``title``'s line whose href passes ``test`` (a JS expression of ``h``), once
    the list is drawn: the link marked ``data-test-go``."""
    found = page.js(f"""(() => {{
      const line = [...document.querySelectorAll('#list article')]
        .find((a) => a.querySelector('h3') && a.querySelector('h3').textContent === {json.dumps(title)});
      const a = line && [...line.querySelectorAll('a.play[href]')].find((x) => {{ const h = x.getAttribute('href');
        return {test}; }});
      if (!a) return false;
      for (const old of document.querySelectorAll('[data-test-go]')) old.removeAttribute('data-test-go');
      a.setAttribute('data-test-go', '');
      return true;
    }})()""")
    assert found, f"no link on {title}'s line"
    return "[data-test-go]"


def opened_library(page: Browser, url: str) -> None:
    page.open(url)
    assert page.wait("!!document.querySelector('#list article')")


def to_the_sheet(page: Browser) -> float:
    """The sheet's song's line scrolled to the middle of the screen, its sheet opened by a click; where the library
    was scrolled."""
    go = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
    page.js(f"document.querySelector('{go}').scrollIntoView({{ block: 'center' }})")
    page.scroll_settled()
    y = page.js("window.scrollY")
    page.click(go)
    assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
    return y


def came_back(page: Browser) -> bool:
    """Whether the library shown was come back to in the history: kept whole by the browser, or loaded again as a
    Back loads it."""
    return page.js(f"{NAVIGATION} === 'back_forward' || (window.caracoleShows || []).includes(true)")


def test_back_returns_to_the_library_at_the_readers_place(site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, site)
        y = to_the_sheet(page)
        assert y > 500  # the library scrolled well down: a place worth keeping
        assert page.js("document.referrer") == site  # the sandboxed sheet keeps where it came from
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)
        assert page.wait(f"Math.abs(window.scrollY - {y}) < 2"), (page.js("window.scrollY"), y)
        entries = page.send("Page.getNavigationHistory")
        assert entries["currentIndex"] == 1  # about:blank, the library: the sheet ahead, for Forward


def test_back_closes_the_layers_first_in_one_press(site, tmp_path):
    with browser(tmp_path, width=1280, height=800) as page:
        opened_library(page, site)
        to_the_sheet(page)
        page.click("#more")  # the settings, a rail
        assert page.wait("!document.getElementById('panel').hidden")
        x, y = chord(page, "Am")[:2]  # a card beside it
        for kind in ("mousePressed", "mouseReleased"):
            page.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
        assert page.wait("!document.getElementById('card').hidden")
        assert page.wait("history.state && history.state.caracoleLayer === 2")
        page.click("a.back")  # one press
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1  # back past both layers' entries


# --- a songbook, a kept version ---------------------------------------------------------------------------------------

SET = ("Lantern - Pine Needles", "Lantern - Cedar", "Lantern - Birch")
VISIBLE = """(() => { const a = [...document.querySelectorAll(SELECTOR)].find((x) => x.getClientRects().length);
  for (const o of document.querySelectorAll('[data-test-go]')) o.removeAttribute('data-test-go');
  if (a) a.setAttribute('data-test-go', ''); return Boolean(a); })()"""


def visible(page: Browser, selector: str) -> str:
    """The first element ``selector`` finds that is shown, marked ``data-test-go``: its selector."""
    assert page.js(VISIBLE.replace("SELECTOR", json.dumps(selector))), f"nothing shown is {selector}"
    return "[data-test-go]"


@pytest.fixture
def book_site(conn, cfg, serving):
    """The library, two more songs of Lantern with sheets, and a songbook of the three: its address."""
    library(conn, cfg)
    for title in ("Cedar", "Birch"):
        song = add_song(conn, "Lantern", title)
        keep_sheet(conn, cfg, song)
        update_song(conn, song.id, status="found")
    render_sheets(conn, cfg)
    make_songbook(songbooks_file(cfg.library_dir), "Set", list(SET))
    stats = render_songbooks(conn, cfg, Overrides(), runner=FakeChordPro())
    assert not stats.failed and not stats.error, stats
    conn.commit()
    return serving(cfg)


def at_song(page: Browser, n: int) -> bool:
    """Whether the songbook shows song ``n``, in a document loaded since ``window.caracoleLeft`` was set."""
    return page.wait(f"window.caracoleLeft === undefined && location.hash.startsWith('#song-{n}')"
                     " && document.readyState === 'complete' && !!document.querySelector('a.back')")


def to_song(page: Browser, selector: str, n: int) -> None:
    """A click on what ``selector`` finds shown, and the songbook loaded again at song ``n`` (book.js)."""
    go = visible(page, selector)
    page.js("window.caracoleLeft = true")
    page.click(go)
    assert at_song(page, n)


def opened_songbook(page: Browser, site: str) -> None:
    """The songbook opened from the library's Songbooks tab by a click: its contents."""
    opened_library(page, site + "#tab=songbooks")
    assert page.wait("document.body.dataset.tab === 'songbooks'")
    page.click(visible(page, "a[href*='songbook.html']"))
    assert page.wait("location.pathname.endsWith('songbook.html') && document.readyState === 'complete'")
    assert page.js("document.referrer") == site


def test_a_songbooks_back_goes_back_to_the_songbooks_tab(book_site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        opened_songbook(page, book_site)  # its contents, whose page runs no viewer: layers.js's own ‹
        page.click(visible(page, "a.back"))
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)
        assert page.js("location.hash") == "#tab=songbooks"
        assert page.wait("document.body.dataset.tab === 'songbooks'")
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1


def test_a_songbooks_back_reaches_the_library_past_every_song_visited(book_site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        opened_songbook(page, book_site)
        to_song(page, "a.row[href='#song-1']", 1)  # the set list's first song
        to_song(page, "a[rel=next]", 2)  # and on, by the pager: each song a page loaded again
        to_song(page, "a[rel=next]", 3)
        assert page.js(NAVIGATION) == "reload"
        page.click(visible(page, "a.back"))  # one press
        # The library, never the song before. Chromium keeps neither the referrer nor the entry's state through the
        # reload of a page in a sandbox, so the songbook can't tell how far back the library is there: its link.
        # Where they are kept (Firefox; a page with no sandbox, below), it goes back.
        assert page.wait(LIBRARY_AGAIN)


# --- nothing behind in the tab, a slow library ----------------------------------------------------------------------


# Every beforeunload listener of the window, as the page adds and takes them off, and how many are left as the page
# goes (its pagehide, heard after the page's own): a page with one, Firefox keeps out of its back/forward cache.
UNLOADING = """(() => {
  const on = new Set(), add = EventTarget.prototype.addEventListener, drop = EventTarget.prototype.removeEventListener;
  const own = (that) => that === undefined || that === null || that === window;
  EventTarget.prototype.addEventListener = function (kind, then, ...rest) {
    if (own(this) && kind === 'beforeunload') on.add(then);
    return add.call(this, kind, then, ...rest);
  };
  EventTarget.prototype.removeEventListener = function (kind, then, ...rest) {
    if (own(this) && kind === 'beforeunload') on.delete(then);
    return drop.call(this, kind, then, ...rest);
  };
  add.call(document, 'DOMContentLoaded', () => add.call(window, 'pagehide', () => {
    window.caracoleUnloading = on.size;
  }));
})()"""


@pytest.mark.parametrize("where", ["sheet", "guitar"])
def test_a_page_gone_back_from_keeps_no_beforeunload_listener(conn, cfg, serving, tmp_path, where):
    """The ‹ that went back leaves the page it left with no beforeunload listener of its own (the one that waits for
    the page on its way out), so that a browser keeps it for Forward; shown again by Forward, the page is its own."""
    if where == "guitar":
        cfg = replace(cfg, alphatab_dir=alphatab_dir())  # skips without alphaTab
    library(conn, cfg)
    song = add_song(conn, *GUITAR_SONG)
    keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    update_song(conn, song.id, status="found")
    conn.commit()
    site = serving(cfg)
    with browser(tmp_path, width=1280, height=900) as page:
        page.send("Page.addScriptToEvaluateOnNewDocument", source=UNLOADING)
        opened_library(page, site)
        if where == "sheet":
            to_the_sheet(page)
        else:
            page.click(link_of(page, GUITAR_SONG[1], "h.includes('guitar?')"))
            assert page.wait("location.pathname === '/guitar' && document.readyState === 'complete'")
        back_link = "a.back" if where == "sheet" else "a.gp-back"
        page.click(back_link)
        assert page.wait(LIBRARY_AGAIN)
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1
        page.leave("history.forward()")
        assert page.wait("document.readyState === 'complete' && window.caracoleUnloading !== undefined")
        assert page.js("(window.caracoleShows || []).includes(true)")  # the page left, kept and shown again
        assert page.js("window.caracoleUnloading") == 0
