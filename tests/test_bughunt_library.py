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
