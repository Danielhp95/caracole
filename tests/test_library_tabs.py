"""tabs.js and the masthead's tab row, in Chromium: an address naming a tab opens it; leaving Library a step Back
returns from, the other tabs replacing one another, and where the browser refuses a step the tabs change all the
same."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import CHROMIUM_MARKS

from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides

from conftest import add_song

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
CURRENT = "window.caracoleTabs.current()"
MARKED = "Boolean(history.state && history.state.tab)"  # tabs.js's entry, rule 1's marker


def library(conn, cfg, served=False):
    """The page with two songs, as a file: caracole serve's markup (``served``: Journal among its tabs) or the plain
    file's (three tabs)."""
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Muse", "Hysteria")
    controls = WebControls(csrf="tok") if served else None
    return write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=controls)).as_uri()


@pytest.mark.parametrize("served", [True, False])  # the served markup (Journal) or the plain file (three tabs)
def test_leaving_library_is_one_step_back_and_the_other_tabs_replace_it(conn, cfg, tmp_path, served):
    url = library(conn, cfg, served)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url + "#sort=title")
        n = page.js("history.length")
        page.click("#tab-sites")
        assert page.wait(f"{CURRENT} === 'sites'") and page.js("history.length") == n + 1
        assert page.js("history.state && history.state.tab") == 1  # rule 1's marker
        assert page.js("[...new URLSearchParams(location.hash.slice(1))].sort().join()") == "sort,title,tab,sites"
        page.click("#tab-songbooks")  # between other tabs: replaced
        assert page.wait(f"{CURRENT} === 'songbooks'") and page.js("history.length") == n + 1
        assert page.js("history.state && history.state.tab") == 1  # a replace keeps the entry's marker
        page.js("history.back()")
        assert page.wait(f"{CURRENT} === 'library'") and page.js("location.hash") == "#sort=title"
        assert page.js("document.querySelector('#list section.flat') !== null")  # the list as its address had it
        assert page.js(MARKED) is False
        page.click("#tab-sites")
        page.click("#tab-library")  # Library pressed: the step taken back, no step added
        assert page.wait(f"{CURRENT} === 'library'") and page.js("history.length") == n + 1
        assert page.js(f"[{MARKED}, location.hash]") == [False, "#sort=title"]
        # Nothing of the page's left to go back to: the page before it (the browser's blank one here), or none.
        page.js("window.before = true; setTimeout(() => history.back(), 0)")
        assert page.wait("window.before === undefined && document.readyState === 'complete'")


def test_an_address_that_names_a_tab_opens_it_with_no_step(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        n = page.js("history.length")
        page.open(url + "?again#tab=sites")  # a document of its own, one entry more: the browser's
        assert page.wait(f"{CURRENT} === 'sites'")
        assert page.js(f"[history.length, location.hash, {MARKED}]") == [n + 1, "#tab=sites", False]
        page.click("#tab-library")  # no step left Library here: the tab changes in place
        assert page.wait(f"{CURRENT} === 'library'")
        assert page.js("[history.length, location.hash]") == [n + 1, ""]


def test_where_the_browser_refuses_a_step_the_tabs_change_all_the_same(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        n = page.js("history.length")
        page.js("window.errors = []; addEventListener('error', (e) => errors.push(String(e.message)));"
                "history.pushState = () => { throw new DOMException('denied', 'SecurityError'); }")
        page.click("#tab-sites")
        assert page.wait(f"{CURRENT} === 'sites'") and page.js("location.hash") == "#tab=sites"
        page.click("#tab-library")  # no step was taken: replaced back
        assert page.wait(f"{CURRENT} === 'library'")
        assert page.js("[history.length, location.hash]") == [n, ""]
        assert page.js("errors") == []


def test_where_the_browser_refuses_back_the_library_tab_shows_the_library_all_the_same(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        page.click("#tab-sites")
        assert page.wait(f"{CURRENT} === 'sites'")
        page.js("window.errors = []; addEventListener('error', (e) => errors.push(String(e.message)));"
                "history.back = () => { throw new DOMException('denied', 'SecurityError'); }")
        page.click("#tab-library")  # no Back on its way: the tab changes in place
        assert page.wait(f"{CURRENT} === 'library'") and page.js("[location.hash, errors]") == ["", []]
        page.click("#tab-sites")  # and the next press isn't held for a Back that never came
        page.click("#tab-library")
        assert page.wait(f"{CURRENT} === 'library'")
