"""The library page's search mode (library.js ``searchMode``, ``enterSearch``, ``leaveSearch``, ``backFromSearch``),
in Chromium: the box, the ← at its left (``#leave``), Back, Escape in the empty box, × that clears and stays; served
by a real ``caracole serve`` or opened as the file."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from helpers.library_search import into_sites
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from test_web_page_search import answer_to, browser, library, live, search, sites  # noqa: F401  (fixtures)

from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides

from conftest import add_song

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 18, 3, 41, tzinfo=UTC)
MODE = "document.body.classList.contains('search-mode')"
LEAVE_SHOWN = "document.getElementById('leave').checkVisibility()"
BOX = "document.getElementById('q')"
C_TANGANA = [("c-tangana", "los-tontos", 3), ("c-tangana", "tu-me-dejaste-de-querer", 5),
             ("c-tangana", "demasiadas-mujeres", 2)]
THEIR_NAME = "#results section.artist.folded article.line button.artist-search"  # one line: their name its overline


def opened(tmp_path, url, **size):
    try:
        page = Browser(tmp_path / "chrome", **size)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.open(url)
    return page


def test_the_arrow_leaves_search_from_any_number_of_steps_in(cfg, live, browser):  # noqa: F811
    base, queue, _ = live
    sites(cfg, ug=C_TANGANA)
    browser.open(base)
    n = browser.js("history.length")
    search(browser, "los tontos")
    assert browser.wait(f"{answer_to('los tontos')} && !!document.querySelector({json.dumps(THEIR_NAME)})")
    browser.click(THEIR_NAME)  # their name searches for them: a second step
    assert browser.wait(answer_to("C Tangana"))
    assert browser.js("[history.length, history.state.search]") == [n + 2, 2]
    browser.click("#leave")  # every step of the search taken back at once
    assert browser.wait(f"!{MODE}")
    assert browser.wait("document.getElementById('results').hidden")
    assert browser.js(f"[{BOX}.value, history.state, location.hash, {LEAVE_SHOWN}]") == ["", None, "", False]
    assert browser.js("document.activeElement.id") != "q" and queue.snapshot() == []


def test_escape_in_the_empty_box_leaves_search(cfg, live, browser):  # noqa: F811
    base, _, _ = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    library(cfg, ("Radiohead", "Creep"), ("Oasis", "Wonderwall"))
    browser.open(base)
    n = browser.js("history.length")
    into_sites(browser, "creep", answered=False)
    assert browser.wait(f"{answer_to('creep')} && !document.getElementById('results').hidden")
    browser.press("Escape")  # as before: the sites' results closed, your songs it finds, the search kept
    assert browser.wait("document.getElementById('results').hidden")
    assert browser.js(f"[{BOX}.value, {MODE}, document.activeElement.id]") == ["creep", True, "q"]
    browser.press("Escape")  # again: the search cleared, still searching
    assert browser.wait(f"{BOX}.value === ''")
    assert browser.js(f"[{MODE}, document.activeElement.id, history.length]") == [True, "q", n + 1]
    browser.press("Escape")  # in the empty box: out of the search, its step taken back
    assert browser.wait(f"!{MODE}") and browser.js("history.state") is None
    assert browser.js("document.activeElement.id") != "q" and browser.js(LEAVE_SHOWN) is False


# --- recently opened songs in the empty box ---------------------------------------------------------------------

RECENT = "[...document.querySelectorAll('#recent a')].map((a) => [a.querySelector('.recent-title').textContent, a.getAttribute('href')])"
RECENT_SHOWN = "document.getElementById('recent').checkVisibility()"
STAY = "document.addEventListener('click', (e) => e.preventDefault())"  # the play opens nothing during the test
NO_STORAGE = """Object.defineProperty(window, 'localStorage', {configurable: true,
  get() { throw new DOMException('The document is sandboxed', 'SecurityError'); }});"""
SIX = ["Creep", "Karma Police", "Airbag", "Lucky", "Paranoid Android", "No Surprises"]


def six_songs(conn, cfg):
    from caracole.library import song_dir
    from caracole.songs import update_song

    for title in SIX:
        song = add_song(conn, "Radiohead", title)
        folder = song_dir(cfg.library_dir, song)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "sheet.html").write_bytes(b"x")
        update_song(conn, song.id, status="found")
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW)).as_uri()


def open_song(page, title):
    page.js(f"[...document.querySelectorAll('article.line')].find((l) => l.textContent.includes({title!r}))"
            ".querySelector('.line-plays a').click()")


@pytest.fixture
def six_page(conn, cfg, tmp_path):
    page = opened(tmp_path, six_songs(conn, cfg), width=390, height=844, mobile=True)
    yield page
    page.close()


def test_a_song_removed_since_is_not_among_them(six_page):
    six_page.js(STAY)
    open_song(six_page, "Airbag")
    open_song(six_page, "Lucky")
    six_page.js("localStorage.setItem('caracole-library-recent', JSON.stringify("
                "[...JSON.parse(localStorage.getItem('caracole-library-recent')), "
                "{identity: 'nobody/gone', href: 'x/sheet.html', said: 'Gone'}]))")
    six_page.js(f"{BOX}.focus()")
    assert six_page.wait(RECENT_SHOWN)
    assert [s[0] for s in six_page.js(RECENT)] == ["Lucky", "Airbag"]


def test_with_no_storage_the_box_works_and_lists_nothing(conn, cfg, tmp_path):
    url = six_songs(conn, cfg)
    try:
        page = Browser(tmp_path / "chrome", width=390, height=844, mobile=True)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        page.send("Page.addScriptToEvaluateOnNewDocument", source=NO_STORAGE
                  + "window.errors = []; addEventListener('error', (e) => errors.push(String(e.message)));")
        page.open(url)
        page.js(STAY)
        open_song(page, "Airbag")
        page.js(f"{BOX}.focus()")
        assert page.wait(MODE)
        assert page.js(RECENT_SHOWN) is False and page.js("errors") == []
        page.type("creep")
        assert page.wait("location.hash === '#q=creep'")
    finally:
        page.close()
