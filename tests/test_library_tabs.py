"""tabs.js and the masthead's tab row, in Chromium: a thumb's tabs on a phone, the row scrolling sideways when they
don't fit, the chosen tab brought into its view; leaving Library a step Back returns from, the other tabs replacing
one another."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import CHROMIUM_MARKS

from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides
from caracole.songbook import make_songbook, songbooks_file

from conftest import add_song

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
TABS = """(() => { const row = document.querySelector('.masthead .tabs');
  return { row: [row.scrollWidth, row.clientWidth, getComputedStyle(row).overflowX, row.getBoundingClientRect().left,
                 row.getBoundingClientRect().right],
    tabs: [...row.querySelectorAll('[role=tab]')].map((t) => { const r = t.getBoundingClientRect();
      return [t.id, r.height, parseFloat(getComputedStyle(t).paddingLeft), r.left, r.right, Math.round(r.top)]; }),
    page: document.documentElement.scrollWidth <= innerWidth }; })()"""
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


@pytest.mark.parametrize("width", [320, 390])
@pytest.mark.parametrize("sync", ["tab", None])  # five tabs (caracole serve's, Sync last), or four
def test_on_a_phone_each_tab_is_48px_tall_and_a_row_too_wide_scrolls_on_its_own(conn, cfg, tmp_path, width, sync):
    served = write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", active=1, sync=sync)))
    with browser.Browser(tmp_path / "chrome", width=width, height=844, mobile=True) as phone:
        phone.open(served.as_uri())
        assert phone.js("matchMedia('(pointer: coarse)').matches")
        seen = phone.js(TABS)
        # 10 px of padding a side, or less, down to 4, where the next tab's letters need the room (tabs.js roomForNext)
        assert all(h >= 48 and pad >= 4 for _, h, pad, *_ in seen["tabs"]), seen
        assert len({pad for _, _, pad, *_ in seen["tabs"]}) == 1, seen  # one padding for every tab
        assert len({top for *_, top in seen["tabs"]}) == 1 and seen["page"], seen  # one row, the page never sideways
        assert seen["row"][2] == "auto"
        if sync == "tab":
            assert seen["row"][0] > seen["row"][1]  # five don't fit: the row scrolls
            phone.js("window.caracoleTabs.show('sync')")  # the last, past the row's edge: chosen, it comes into view
            left, right = phone.js("(() => { const r = document.getElementById('tab-sync').getBoundingClientRect(); "
                                   "return [r.left, r.right]; })()")
            assert seen["row"][3] - 0.5 <= left and right <= seen["row"][4] + 0.5


EDGE = """(() => { const row = document.querySelector('.masthead .tabs');
  const box = row.getBoundingClientRect();
  const tab = document.querySelector('.masthead .tabs [aria-selected=true]').getBoundingClientRect();
  return { scroll: row.scrollWidth, client: row.clientWidth, left: row.scrollLeft, more: row.dataset.more || null,
    mask: getComputedStyle(row).maskImage, row: [box.left, box.right], tab: [tab.left, tab.right],
    fade: parseFloat(getComputedStyle(row).getPropertyValue('--tabs-fade')) }; })()"""


@pytest.mark.parametrize("width", [360, 390])
@pytest.mark.parametrize("page", ["phone", "computer"])  # four tabs (the app's, the Journal last), or five (Sync last)
def test_a_row_too_wide_fades_at_its_end_and_keeps_the_tab_in_use_clear_of_it(conn, cfg, tmp_path, width, page):
    controls = (WebControls(csrf="tok", active=1, sync="sheet", in_app=True) if page == "phone"
                else WebControls(csrf="tok", active=1, sync="tab"))
    served = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW, controls=controls))
    with browser.Browser(tmp_path / "chrome", width=width, height=844, mobile=True) as phone:
        phone.open(served.as_uri() + "#tab=songbooks")
        assert phone.wait(f"{CURRENT} === 'songbooks'")
        seen = phone.js(EDGE)
        if page == "computer" and width == 390:
            assert seen["scroll"] > seen["client"], seen  # five never fit there
        over = seen["scroll"] > seen["client"] + 1
        if over and seen["left"] == 0:
            assert seen["more"] == "end", seen
        if seen["more"] == "end":
            assert "linear-gradient" in seen["mask"], seen
        else:
            assert seen["mask"] == "none", seen
        assert seen["fade"] == 32, seen
        assert seen["tab"][0] >= seen["row"][0] - 0.5, seen  # the tab in use whole, and clear of the fade
        assert seen["tab"][1] <= seen["row"][1] - seen["fade"] + 0.5, seen
        phone.js("window.caracoleTabs.show('requests')")  # the Journal: last but one, or last on the phone's page
        seen = phone.js(EDGE)
        assert seen["row"][0] - 0.5 <= seen["tab"][0] and seen["tab"][1] <= seen["row"][1] + 0.5, seen
        if page == "phone":
            assert seen["more"] is None and seen["mask"] == "none", seen  # the row's end: nothing past it
        phone.js("const r = document.querySelector('.masthead .tabs'); r.scrollLeft = 0;"
                 "r.dispatchEvent(new Event('scroll'))")
        if over:
            assert phone.wait("document.querySelector('.masthead .tabs').dataset.more === 'end'")
        else:
            assert phone.js(EDGE)["more"] is None


def test_on_a_wide_screen_the_tabs_fit_with_no_fade(conn, cfg, tmp_path):
    served = write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", active=1, sync="tab")))
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(served.as_uri())
        seen = page.js(EDGE)
        assert seen["scroll"] <= seen["client"] and seen["more"] is None and seen["mask"] == "none", seen


def test_the_computers_fifth_tab_says_sync(conn, cfg, tmp_path):
    served = write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", sync="tab")))
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(served.as_uri())
        assert page.js("document.getElementById('tab-sync').textContent.trim()") == "Sync"
        assert page.js("document.querySelector('#sync h2').textContent.trim()") == "Sync"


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


def test_the_tabs_keys_leave_library_with_a_step_and_come_back_with_it(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        n = page.js("history.length")
        state = f"[{CURRENT}, document.activeElement.id, history.length, {MARKED}]"
        page.js("document.getElementById('tab-library').focus()")
        page.press("ArrowRight")  # Songbooks: a step
        assert page.js(state) == ["songbooks", "tab-songbooks", n + 1, True]
        page.press("ArrowRight")  # Sites: replaced
        assert page.js(state) == ["sites", "tab-sites", n + 1, True]
        page.press("Home")  # Library: the step taken back, the focus on its tab once it shows
        assert page.wait(f"{CURRENT} === 'library' && document.activeElement.id === 'tab-library'")
        assert page.js(state) == ["library", "tab-library", n + 1, False] and page.js("location.hash") == ""
        page.press("End")  # and out again: a step again, the one before it gone
        assert page.js(state) == ["sites", "tab-sites", n + 1, True]
        page.press("ArrowLeft")
        page.press("ArrowLeft")  # Library by ←
        assert page.wait(f"{CURRENT} === 'library' && document.activeElement.id === 'tab-library'")
        assert page.js(state) == ["library", "tab-library", n + 1, False]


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


def test_a_step_out_of_library_in_search_mode_is_one_more_of_its_steps(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        page.js("document.body.classList.add('search-mode'); history.replaceState({ search: 2 }, '', location.href)")
        page.click("#tab-sites")
        assert page.wait(f"{CURRENT} === 'sites'")
        assert page.js("JSON.stringify(history.state)") == '{"tab":1,"search":3}'
        page.click("#tab-songbooks")  # a replace never touches it
        assert page.js("JSON.stringify(history.state)") == '{"tab":1,"search":3}'
        page.click("#tab-library")
        assert page.wait(f"{CURRENT} === 'library'") and page.js("JSON.stringify(history.state)") == '{"search":2}'


def test_library_pressed_twice_before_back_is_heard_takes_one_step_back(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        n = page.js("history.length")
        page.click("#tab-sites")
        assert page.wait(f"{CURRENT} === 'sites'")
        page.js("window.before = true; const t = document.getElementById('tab-library'); t.click(); t.click()")
        assert page.wait(f"window.before === true && {CURRENT} === 'library'")  # still this page: one step back
        assert page.js(f"[history.length, {MARKED}, location.hash]") == [n + 1, False, ""]
        page.js("history.forward()")  # the step out of it is still the one after
        assert page.wait(f"{CURRENT} === 'sites'") and page.js("window.before") is True


def test_forward_to_the_step_out_of_library_and_library_pressed_is_back_again(conn, cfg, tmp_path):
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        n = page.js("history.length")
        page.click("#tab-sites")
        assert page.wait(f"{CURRENT} === 'sites'")
        page.js("history.back()")
        assert page.wait(f"{CURRENT} === 'library'")
        page.js("history.forward()")  # the step out of the library again, by Forward
        assert page.wait(f"{CURRENT} === 'sites'") and page.js(MARKED) is True
        page.js("window.before = true")
        page.click("#tab-library")  # Back, as from the step taken by hand: no Library entry twice
        assert page.wait(f"window.before === true && {CURRENT} === 'library'")  # this document still
        assert page.js(f"[history.length, {MARKED}, location.hash]") == [n + 1, False, ""]
        page.js("history.forward()")  # and the step is still after it
        assert page.wait(f"{CURRENT} === 'sites'") and page.js("window.before") is True
        page.click("#tab-library")
        assert page.wait(f"window.before === true && {CURRENT} === 'library'")
        # Back once more is never a dead press on a second Library entry: nothing of the page's is left before it.
        page.js("setTimeout(() => history.back(), 0)")
        assert page.wait("window.before === undefined && document.readyState === 'complete'")


def test_a_songbook_opened_keeps_the_step_out_of_library(conn, cfg, tmp_path):
    make_songbook(songbooks_file(cfg.library_dir), "Campfire", ["Radiohead - Creep"])
    url = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome") as page:
        page.open(url)
        page.click("#tab-songbooks")
        assert page.wait(f"{CURRENT} === 'songbooks'") and page.js(MARKED) is True
        page.click('#songbooks .book-line[data-book="Campfire"]')  # songbooks.js writes book= in place
        assert page.wait("location.hash.includes('book=Campfire')")
        assert page.js("history.state && history.state.tab") == 1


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


APP_TOOLS = """(() => { const box = (el) => { const r = el.getBoundingClientRect();
    return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height }; };
  const sync = document.getElementById('app-sync'), more = document.getElementById('app-more');
  const tabs = document.querySelector('.masthead .tabs'), all = [...tabs.querySelectorAll('[role=tab]')];
  return { sync: box(sync), more: box(more), tabs: box(tabs), library: box(document.getElementById('tab-library')),
    songbooks: box(document.getElementById('tab-songbooks')), last: box(all[all.length - 1]),
    hrefs: [sync.getAttribute('href'), more.getAttribute('href')],
    names: [sync.getAttribute('aria-label'), more.getAttribute('aria-label')],
    page: document.documentElement.scrollWidth <= innerWidth }; })()"""


def test_the_phones_page_ends_its_tab_row_in_sync_and_settings(conn, cfg, tmp_path):
    add_song(conn, "Radiohead", "Creep")

    def page(in_app):
        return write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(
            csrf="tok", badge="Phone", sync="sheet", in_app=in_app))).as_uri()

    with browser.Browser(tmp_path / "chrome", width=360, height=740, mobile=True) as phone:
        phone.open(page(True))
        seen = phone.js(APP_TOOLS)
        for tool in (seen["sync"], seen["more"]):
            assert round(tool["width"]) == 44 and round(tool["height"]) == 44, seen
            middle = (seen["library"]["top"] + seen["library"]["bottom"]) / 2  # on the tabs' row
            assert tool["top"] - 2 <= middle <= tool["bottom"] + 2, seen
            assert tool["left"] >= seen["tabs"]["right"] - 0.5 and tool["right"] <= 360.5, seen  # right of the row's clip
        assert seen["sync"]["right"] <= seen["more"]["left"] + 0.5, seen  # Sync, then ⋮
        for tab in (seen["library"], seen["songbooks"]):  # Library and Songbooks whole on screen
            assert tab["right"] <= seen["tabs"]["right"] + 0.5, seen
        assert seen["hrefs"] == ["/app/sync", "/app/settings"] and seen["names"] == ["Sync", "Settings"], seen
        assert seen["page"], seen  # the page never sideways
        phone.open(page(False))  # the computer's page, or any but the app's: neither
        assert phone.js("document.getElementById('app-sync') === null && document.querySelector('.app-tools') === null")


NEXT_TAB = """(() => { const row = document.querySelector('.masthead .tabs'), box = row.getBoundingClientRect();
  const next = [...row.querySelectorAll('[role=tab]')].find((t) => t.getBoundingClientRect().right > box.right + 0.5);
  if (!next) return { more: row.dataset.more || null, next: null, row: [box.left, box.right] };
  const words = document.createRange();
  words.selectNodeContents(next);
  const letters = [...words.getClientRects()].filter((r) => r.width > 0).map((r) => r.left);
  return { more: row.dataset.more || null, next: next.id, letters: Math.min(...letters), row: [box.left, box.right],
    tools: document.querySelector('.app-tools').getBoundingClientRect().left }; })()"""


@pytest.mark.parametrize("width", [320, 360, 390])
@pytest.mark.parametrize("books", [1, 12])  # a count of one digit, and of two
def test_on_the_phones_page_the_fade_falls_on_the_next_tabs_letters(conn, cfg, tmp_path, width, books):
    """Whenever more tabs lie past the row's edge, some of the next one's letters (not only its padding) are in the row,
    under the fade: the sign that the row scrolls (the spec's 4.1)."""
    add_song(conn, "Radiohead", "Creep")
    for n in range(books):
        make_songbook(songbooks_file(cfg.library_dir), f"Book {n + 1}", ["Radiohead - Creep"])
    served = write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", sync="sheet", in_app=True)))
    with browser.Browser(tmp_path / "chrome", width=width, height=780, mobile=True) as phone:
        phone.open(served.as_uri())
        seen = phone.js(NEXT_TAB)
        if seen["next"] is None:
            assert seen["more"] is None, seen
            return
        assert seen["more"] == "end", seen
        assert seen["letters"] <= seen["row"][1] - 8, seen  # a letter's width at least, under the fade
        tools = phone.js("[...document.querySelectorAll('.app-tool')].map((a) => { const r = a.getBoundingClientRect();"
                         " return [r.width, r.height]; })")
        assert all(w >= 44 and h >= 44 for w, h in tools), tools
