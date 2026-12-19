"""Bug hunt of 2026-12-18 (branch bughunt-library): reproductions on the served library page. Each fails on main."""

from __future__ import annotations

import threading

from helpers import browser
from helpers.browser import CHROMIUM_MARKS
from test_web_page import FakeCaracole, serve  # noqa: F401  (the fixture)
from test_web_page_made import Held, request

from conftest import add_song

pytestmark = CHROMIUM_MARKS
TIMERS = {"poll": 100, "undo": 500, "made": 300}
MUSE = "document.querySelector('#list section.artist[data-artist=\"muse\"]')"


def test_a_made_song_asked_for_again_is_one_line_under_its_artist(serve, cfg, conn, tmp_path):  # noqa: F811
    add_song(conn, "Abba", "Waterloo")
    runner = Held(cfg)
    runner.hold.set()
    url = serve(runner, "(() => {})();\n", timers=TIMERS)
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        request(page, "Muse", "Uprising")
        assert page.wait(f"{MUSE} !== null && {MUSE}.querySelector('article.line.made') !== null", timeout=20)
        request(page, "Muse", "Uprising")  # asked for again (say, to fetch it again)
        assert page.wait("document.querySelectorAll('#requested-list article').length === 0 && "
                         "[...document.querySelectorAll('#say, .progress')].length > 0", timeout=20)
        page.wait("false", timeout=1.5)
        titles = page.js("[...document.querySelectorAll('#list article.line h3, #requested-list article h3')]"
                         ".map((h) => h.textContent)")
        assert titles.count("Uprising") == 1, titles


def test_a_made_line_that_joined_its_artist_while_the_tray_showed_keeps_its_controls_in_the_tab_order(
        serve, cfg, conn, tmp_path):  # noqa: F811
    add_song(conn, "Abba", "Waterloo")
    runner = Held(cfg)
    url = serve(runner, "(() => {})();\n", timers=TIMERS)
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        request(page, "Muse", "Uprising")
        assert page.wait("!document.getElementById('request-box').open")  # sent: the form closed
        request(page, "Muse", "Starlight")
        assert page.wait("document.body.classList.contains('with-tray')", timeout=10)  # two requests: the tray
        runner.hold.set()
        assert page.wait(f"{MUSE} !== null && {MUSE}.querySelectorAll('article.line.made').length === 2", timeout=20)
        stuck = page.js(f"[...{MUSE}.querySelectorAll('[data-tray-tab]')].map((c) => "
                        "c.tagName + '.' + c.className + ' tabindex=' + c.getAttribute('tabindex'))")
        assert stuck == [], stuck


TYPED = ("(() => {{ const q = document.getElementById('q'); q.focus(); q.value = {0!r}; "
         "q.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")
MISS = "document.querySelector('#found section.nothing .miss-said')"


def test_a_song_made_while_another_query_is_searched_is_not_counted_as_a_song_of_yours_that_matches_it(
        serve, cfg, conn, tmp_path):  # noqa: F811
    # Requested under one search, then, while it is fetched, the next song is searched for (the usual way to ask for
    # several). Its sheet made, the line joins "its artist" in the results of the other query, which it doesn't match.
    add_song(conn, "Radiohead", "Creep")
    runner = Held(cfg)
    url = serve(runner, "(() => {})();\n", timers=TIMERS)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        page.js(TYPED.format("high and dry"))
        assert page.wait(f"document.body.classList.contains('searching-all') && {MISS} !== null", timeout=20)
        request(page, "Radiohead", "High and Dry")
        assert page.wait("!document.getElementById('request-box').open")
        page.js(TYPED.format("wonderwall oasis"))  # the next song, searched while the first is fetched
        assert page.wait(f"{MISS} !== null && {MISS}.textContent.includes('wonderwall oasis')", timeout=20)
        runner.hold.set()
        assert page.wait("document.querySelector('article.line.made') !== null", timeout=20)
        page.wait("false", timeout=1.5)  # past its moment under "Just requested"
        seen = page.js("({ results: [...document.querySelectorAll('#found .groups article.line h3')]"
                       ".map((h) => h.textContent), "
                       "head: (document.querySelector('#found .yours-head') || {}).textContent || null, "
                       f"said: {MISS}.textContent }})")
        assert seen == {"results": [], "head": None,
                        "said": "Nothing for “wonderwall oasis” in your songs or the site catalogues"}, seen
