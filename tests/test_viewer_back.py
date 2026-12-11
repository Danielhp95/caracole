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

import http.server
import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import urlencode

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.guitar import SYNTHETIC, alphatab_dir, keep_guitar
from helpers.songbooks import FakeChordPro, keep_sheet, render_sheets
from helpers.viewer_pages import back, entries
from test_render_harmonica import keep_tab
from test_render_versions import B, song_with_versions
from test_render_versions import render as render_versions
from test_viewer_panels import chord

from caracole.library_page import build_library_page, write_library_page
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
NO_BFCACHE = "--disable-back-forward-cache"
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


@pytest.mark.parametrize("fragment", ["#q=pine", "#tab=songbooks"])
def test_back_returns_to_the_tab_and_search_it_left(site, tmp_path, fragment):
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, site + fragment)
        if fragment == "#q=pine":
            go = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
            page.click(go)
            assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        else:  # the Songbooks tab: the sheet opened from it by its address, the script's own (the songbook's ‹ from
            # that tab, opened by a click: test_a_songbooks_back_reaches_the_library_past_every_song_visited)
            assert page.wait("document.body.dataset.tab === 'songbooks'")
            page.leave(f"location.assign({json.dumps(site + 'Lantern/Pine%20Needles/sheet.html')})")
            assert page.wait("location.pathname.endsWith('/sheet.html')")
        assert page.js("document.referrer") == site  # its fragment never sent
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)
        assert page.js("location.hash") == fragment
        if fragment == "#q=pine":
            assert page.wait("document.getElementById('q').value === 'pine'")
        else:
            assert page.wait("document.body.dataset.tab === 'songbooks'")


def test_a_sheet_opened_on_its_own_follows_its_link(site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        page.open(site + "Lantern/Pine%20Needles/sheet.html")
        assert page.js("document.referrer") == ""
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert page.js(NAVIGATION) == "navigate"  # the link followed: a new entry
        assert page.js("location.pathname") == "/index.html"
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 2


def test_the_harmonica_tabs_back_to_the_library_goes_back(site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, site)
        page.click(link_of(page, HARP_SONG[1], "h.endsWith('harmonica-1.html')"))
        assert page.wait("location.pathname.endsWith('/harmonica-1.html') && document.readyState === 'complete'")
        assert page.js("document.querySelector('a.back').hasAttribute('data-sheet')") is False
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)


def test_the_harmonica_tabs_back_to_its_sheet_stays_a_link(conn, cfg, serving, tmp_path):
    song = add_song(conn, *SHEET_SONG)
    keep_sheet(conn, cfg, song)
    keep_tab(conn, cfg, song)
    update_song(conn, song.id, status="found")
    render_sheets(conn, cfg)
    conn.commit()
    site = serving(cfg)
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, site)
        to_the_sheet(page)
        page.leave(f"location.assign({json.dumps(site + 'Lantern/Pine%20Needles/harmonica-1.html#py=1')})")
        assert page.wait("location.pathname.endsWith('/harmonica-1.html')")
        assert page.js("document.querySelector('a.back').hasAttribute('data-sheet')") is True
        page.click("a.back")
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        assert page.js(NAVIGATION) == "navigate"
        assert "py=1" in page.js("location.hash")  # its choices, carried in the address


def test_the_guitar_pro_pages_back_goes_back(conn, cfg, serving, tmp_path):
    cfg = replace(cfg, alphatab_dir=alphatab_dir())  # skips without alphaTab
    library(conn, cfg)
    song = add_song(conn, *GUITAR_SONG)
    keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    update_song(conn, song.id, status="found")
    conn.commit()
    site = serving(cfg)
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, site)
        page.click(link_of(page, GUITAR_SONG[1], "h.includes('guitar?')"))
        assert page.wait("location.pathname === '/guitar' && document.readyState === 'complete'")
        page.click("a.gp-back")
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1


def test_the_guitar_pro_page_opened_on_its_own_follows_its_link(conn, cfg, serving, tmp_path):
    cfg = replace(cfg, alphatab_dir=alphatab_dir())
    song = add_song(conn, *GUITAR_SONG)
    path = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    update_song(conn, song.id, status="found")
    conn.commit()
    site = serving(cfg)
    with browser(tmp_path, width=1280, height=900) as page:
        page.open(site + "guitar?" + urlencode({"file": path}))
        page.click("a.gp-back")
        assert page.wait(LIBRARY_AGAIN)
        assert page.js(NAVIGATION) == "navigate"


def test_a_sheet_opened_from_the_file_page_follows_its_link(conn, cfg, tmp_path):
    library(conn, cfg)
    index = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), datetime.now(UTC)), conn)
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, index.as_uri())
        page.click(link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')"))
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        assert page.js("document.referrer") == ""  # a file sends none
        page.click("a.back")
        assert page.wait("location.pathname.endsWith('/index.html') && document.readyState === 'complete'")
        assert page.js(NAVIGATION) == "navigate"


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


@contextmanager
def unsandboxed(cfg) -> Iterator[str]:
    """The songbook served with its own policy but no sandbox (the browser then keeps its entries' state and its
    referrer through book.js's reloads, as Firefox does in the sandbox), beside a library of one link to it: the
    server's address."""
    from caracole.viewer.book import songbook_csp

    book = (cfg.library_dir / "_songbooks" / "Set" / "songbook.html").read_bytes()
    home = b'<!doctype html><title>Library</title><p><a id="book" href="_songbooks/Set/songbook.html">Set</a></p>'

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("#")[0]
            body = book if path.endswith("songbook.html") else home
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if body is book:
                self.send_header("Content-Security-Policy", songbook_csp(book).split("; ", 1)[1])
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()


def test_where_the_songbooks_entries_are_kept_one_back_reaches_the_library(book_site, cfg, tmp_path):
    with unsandboxed(cfg) as home, browser(tmp_path, width=1280, height=900) as page:
        page.open(home)
        page.click("#book")
        assert page.wait("location.pathname.endsWith('songbook.html') && document.readyState === 'complete'")
        to_song(page, "a.row[href='#song-1']", 1)
        to_song(page, "a[rel=next]", 2)
        to_song(page, "a[rel=next]", 3)
        # The referrer the first entry heard, kept: a page loaded again names itself.
        assert page.js("[history.state.caracoleFrom, history.state.caracoleReferrer]") == [3, home]
        page.click(visible(page, "a.back"))  # one press, past the three songs' entries
        assert page.wait("location.pathname === '/' && document.readyState === 'complete'")
        assert came_back(page)
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1


def test_a_songbook_opened_on_its_own_follows_its_link_from_any_song(book_site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        page.open(book_site + "_songbooks/Set/songbook.html#song-2")
        to_song(page, "a[rel=next]", 3)
        page.click(visible(page, "a.back"))
        assert page.wait(LIBRARY_AGAIN)
        assert page.js(NAVIGATION) == "navigate"


def test_a_kept_versions_back_goes_back_and_on_its_own_follows_its_link(conn, cfg, serving, tmp_path):
    library(conn, cfg)
    song_with_versions(conn, cfg)
    render_versions(conn, cfg)
    conn.commit()
    site = serving(cfg)
    version = site + f"Placeholder%20Band/Synthetic%20Song/version-{B}.html"
    with browser(tmp_path, width=1280, height=900) as page:
        opened_library(page, site)
        page.leave(f"location.assign({json.dumps(version)})")  # from the library, as its card's drawer opens it
        assert page.wait(f"location.pathname.endsWith('version-{B}.html')")
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert came_back(page)
        page.open(version)  # by its address
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert page.js(NAVIGATION) == "navigate"


# --- nothing behind in the tab, a slow library ----------------------------------------------------------------------


def alone_with_one_ahead(page: Browser, site: str, title: str, test: str, path: str) -> None:
    """The page of ``title``'s link that passes ``test`` (link_of; ``path`` its pathname's end), opened from the
    library, made the tab's first entry (as a link opened in a new tab is), then a link followed from it and Back to
    it: nothing behind it, one entry ahead."""
    opened_library(page, site)
    page.click(link_of(page, title, test))
    assert page.wait(f"location.pathname.endsWith({path!r}) && document.readyState === 'complete'")
    page.send("Page.resetNavigationHistory")
    page.leave("location.assign('/#q=elsewhere')")
    back(page)
    assert page.wait(f"location.pathname.endsWith({path!r}) && document.readyState === 'complete'")
    assert entries(page) == (0, 2)
    assert page.js("history.length") == 2 and page.js("document.referrer") != ""


def test_a_sheet_with_nothing_behind_it_follows_its_link(site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        alone_with_one_ahead(page, site, SHEET_SONG[1], "h.endsWith('sheet.html')", "/sheet.html")
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)  # the link, half a second on
        assert page.js(NAVIGATION) == "navigate"
        assert page.js("location.pathname") == "/index.html"


def test_after_a_back_that_fell_back_the_layers_still_open_and_close(site, tmp_path):
    with browser(tmp_path, width=1280, height=900) as page:
        alone_with_one_ahead(page, site, SHEET_SONG[1], "h.endsWith('sheet.html')", "/sheet.html")
        # The link's page held, then refused: the sheet stays, as it would where its link went nowhere.
        page.events.clear()
        page.send("Fetch.enable", patterns=[{"urlPattern": "*/index.html*", "requestStage": "Request"}])
        page.js("window.marker = 1")
        page.click("a.back")
        paused = page.event("Fetch.requestPaused")
        assert paused is not None  # ‹ went nowhere, then followed its link
        page.send("Fetch.failRequest", requestId=paused["requestId"], errorReason="Aborted")
        page.send("Fetch.disable")
        assert page.wait("window.marker === 1 && location.pathname.endsWith('/sheet.html')")
        at = entries(page)
        page.click("#more")  # a layer: its entry, and Back closes it
        assert page.wait("!document.getElementById('panel').hidden")
        assert page.wait("history.state && history.state.caracoleLayer === 1")
        assert entries(page)[0] == at[0] + 1
        back(page)
        assert page.wait("document.getElementById('panel').hidden")
        assert page.js("window.marker") == 1  # the same page: the layer closed, the page stayed


def test_a_slow_library_is_still_gone_back_to(conn, cfg, serving, tmp_path):
    library(conn, cfg)
    slow = {"seconds": 0}
    site = serving(cfg, slow)
    # The library asked of its server again on the ‹: neither the browser's back/forward cache nor its HTTP cache (the
    # library is sent private, no-cache, which a Back draws from at once) answers it.
    with browser(tmp_path, width=1280, height=900, args=(NO_BFCACHE,)) as page:
        page.send("Network.enable")
        page.send("Network.setCacheDisabled", cacheDisabled=True)
        opened_library(page, site)
        to_the_sheet(page)
        slow["seconds"] = 2  # four times the wait for a ‹ that goes nowhere
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN, timeout=15)
        assert slow.get("held", 0) == 1  # the library came, slowly, from its server
        assert came_back(page)
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1


def test_the_guitar_pro_page_with_nothing_behind_it_follows_its_link(conn, cfg, serving, tmp_path):
    cfg = replace(cfg, alphatab_dir=alphatab_dir())  # skips without alphaTab
    library(conn, cfg)
    song = add_song(conn, *GUITAR_SONG)
    keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    update_song(conn, song.id, status="found")
    conn.commit()
    site = serving(cfg)
    with browser(tmp_path, width=1280, height=900) as page:
        alone_with_one_ahead(page, site, GUITAR_SONG[1], "h.includes('guitar?')", "/guitar")
        page.click("a.gp-back")
        assert page.wait(LIBRARY_AGAIN)
        assert page.js(NAVIGATION) == "navigate"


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
