"""A viewer page's ‹ to the library (layers.js ``behind`` and ``history(back).leave``; guitar.js's own), in Chromium,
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
from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import urlencode

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.guitar import SYNTHETIC, alphatab_dir, keep_guitar
from helpers.songbooks import keep_sheet, render_sheets
from test_render_harmonica import keep_tab
from test_viewer_panels import chord

from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides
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
    """``serving(cfg)``: caracole serve on a free port for ``cfg``; its address. Shut down after the test."""
    started = []

    def start(cfg) -> str:
        app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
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


def browser(tmp_path, **size) -> Browser:
    try:
        page = Browser(tmp_path / "chrome", **size)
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
        else:  # the Songbooks tab: the sheet opened from it by the page's script, as a set list's song opens one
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
