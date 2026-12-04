"""The Filter panel's fifth Status, On device (docs/superpowers/specs/2026-12-04-filter-on-device.md, the owner's ask of
2026-12-04): the songs that hold something this device opens now with no network (a sheet, human or auto, a tab, a
Guitar Pro file, a harmonica tab, a score: what the card's tiles open, its lyrics aside); an ignored or removed song
never. While it is on, a search stays in your library: typing narrows the songs on device and never opens the sites'
results by itself; the list's own ways to the sites stay, and taking one sets Status back to All, said at the foot.

On every page alike: the file, caracole serve's, and the phone's (the same assets with the Android app's controls,
``WebControls(in_app=True, sync="sheet")``), whose cards list only the files the phone serves now (Cards' names: its
own folder's and the mirror's under the phone's gate).
"""

from __future__ import annotations

import pytest
from helpers import browser as browsers
from helpers.browser import CHROMIUM_MARKS
from helpers.library_search import IN_SITES, MORE_LINE, SITES_LINE
from test_library_filter import NOW, PANEL, TITLES, put, sheet
from test_library_filter import shelf as _shelf  # noqa: F401  (a fixture the one below builds on)
from test_library_remove import phone_controls  # noqa: F401  (a fixture)
from test_web_page_search import browser, live, search  # noqa: F401  (fixtures)

from caracole import db
from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides, override_key
from caracole.songs import update_song

from conftest import add_song

pytestmark = CHROMIUM_MARKS

STATUS = ("[...document.querySelectorAll('#filter-panel [data-show]')].filter((b) => !b.hidden)"
          ".map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")
TAGS = "[...document.querySelectorAll('#tags .tag')].filter((t) => !t.hidden).map((t) => t.textContent.trim())"
SAID = "document.getElementById('say-text').textContent"
SHOWN = "[...document.querySelectorAll('#list article h3')].map((h) => h.textContent)"


@pytest.fixture
def shelf(conn, cfg, _shelf):  # noqa: F811
    """test_library_filter's nine songs (seven with something to open; Hysteria and Wonderwall wanted, with nothing),
    and two more that open nothing here: Yesterday, wanted, with its lyrics alone; Lithium, its sheet kept, ignored."""
    lyrics = add_song(conn, "The Beatles", "Yesterday")
    put(cfg, lyrics, "lyrics.txt")
    update_song(conn, lyrics.id, lyrics_status="found")
    ignored = add_song(conn, "Nirvana", "Lithium")
    sheet(conn, cfg, ignored, "E", tab_id=7)
    update_song(conn, ignored.id, status="found")
    overrides = Overrides(ignore=frozenset({override_key("Nirvana - Lithium")}))
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, overrides, NOW))


@pytest.fixture
def laptop(tmp_path):
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        yield page


def test_on_device_is_the_fifth_status_after_found_with_its_count(shelf, laptop):
    laptop.open(shelf.as_uri())
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    assert laptop.js(STATUS) == ["All 11", "Found 7", "On device 7", "Wanted 3", "Review 1"]
    laptop.click("#filter-panel [data-show=device]")
    assert laptop.wait("location.hash === '#show=device'")
    assert sorted(laptop.js(TITLES)) == sorted([
        "Hotel California", "Blowin' in the Wind", "Like a Rolling Stone", "Heart of Gold", "Creep", "Riptide",
        "De Música Ligera"])  # not Hysteria nor Wonderwall (nothing), Yesterday (its lyrics alone), Lithium (ignored)
    assert laptop.js("document.querySelector('[data-show=device]').getAttribute('aria-checked')") == "true"
    assert laptop.js("document.getElementById('filter').getAttribute('aria-label')") == "Filter 1"


def test_a_reload_keeps_on_device_and_its_tag_and_show_all_let_it_go(shelf, laptop):
    laptop.open(shelf.as_uri() + "#show=device")
    assert len(laptop.js(TITLES)) == 7
    laptop.js("location.reload()")
    assert laptop.wait(f"{TITLES}.length === 7")
    assert laptop.js(TAGS) == ["On device"]
    laptop.click("#tags .tag")  # its ×
    assert laptop.wait(f"{TITLES}.length === 11")
    assert laptop.js("location.hash") == ""
    # A search that only songs not on device match: said, and Show all brings them.
    laptop.open(shelf.as_uri() + "#show=device&q=yesterday")
    assert laptop.js("[...document.querySelectorAll('#list > p.empty, #list > button')].map((n) => n.textContent)") == [
        "No songs on this device match “yesterday”.", "Show all 1 match"]


@pytest.mark.parametrize("width", [360, 390])
def test_the_five_choices_fit_a_phone_each_a_thumbs_target(shelf, tmp_path, width):
    from helpers.targets import ARTIST_NAMES, small_targets

    with browsers.Browser(tmp_path / "chrome", width=width, height=780, mobile=True) as page:
        page.open(shelf.as_uri() + "#show=device")
        page.click("#filter")
        assert page.wait(f"{PANEL}.open")
        assert page.wait(f"Math.abs({PANEL}.getBoundingClientRect().bottom - innerHeight) <= 1")
        boxes = page.js("[...document.querySelectorAll('#filter-panel [data-show]')].filter((b) => !b.hidden)"
                        ".map((b) => { const r = b.getBoundingClientRect(), s = b.querySelector('.n');"
                        " return { left: r.left, right: r.right, top: r.top, height: r.height,"
                        " cut: b.scrollWidth > b.clientWidth + 1 }; })")
        assert len(boxes) == 5, boxes
        assert all(b["left"] >= 0 and b["right"] <= width and not b["cut"] for b in boxes), boxes
        assert all(b["height"] >= 44 for b in boxes), boxes
        assert page.js(small_targets(ARTIST_NAMES)) == []
        assert page.js("document.documentElement.scrollWidth <= innerWidth")


# --- a search while it is on, served ---------------------------------------------------------------------------------

def shelved(cfg):
    """Eagles' Hotel California with its sheet, on device; their Desperado, wanted, with nothing; and the sites'
    indexes holding both, and Led Zeppelin's Kashmir."""
    from test_web_page_search import sites

    sites(cfg, ug=[("eagles", "hotel-california", 3), ("eagles", "desperado", 2), ("led-zeppelin", "kashmir", 2)])
    conn = db.connect(cfg.db_path)
    hotel = add_song(conn, "Eagles", "Hotel California")
    sheet(conn, cfg, hotel, "Bm", tab_id=1)
    update_song(conn, hotel.id, status="found")
    add_song(conn, "Eagles", "Desperado")
    conn.close()


def quiet(page, seconds=2.0):
    """Long past the page's pause before it would search the sites (1.5 s once a query settles)."""
    import time

    time.sleep(seconds)


def stays_in_the_library(page, asked, query):
    search(page, query)
    quiet(page)
    assert not page.js(IN_SITES)
    assert asked.queries() == []
    assert page.js("document.querySelectorAll('#results .hit, #found article.line').length") == 0
    assert "show=device" in page.js("location.hash")


def test_typing_stays_in_your_songs_on_device_and_asks_no_search(cfg, live, browser):  # noqa: F811
    base, queue, asked = live
    shelved(cfg)
    browser.open(base + "#show=device")
    # A query none of yours on device match would go to the sites by itself: not while On device is on.
    stays_in_the_library(browser, asked, "desperado")
    assert browser.js("[...document.querySelectorAll('#list > p.empty, #list > button')].map((n) => n.textContent)") == [
        "No songs on this device match “desperado”.", "Show all 1 match"]
    stays_in_the_library(browser, asked, "kashmir")  # none of yours at all: the list's own way, by hand alone
    assert browser.js("document.querySelector('#list > button.primary').textContent") == "Search the sites for “kashmir”"
    stays_in_the_library(browser, asked, "hotel")
    assert browser.js(SHOWN) == ["Hotel California"]
    assert browser.js(f"{SITES_LINE}.textContent") == "Search the sites for “hotel” ›"
    assert queue.snapshot() == []


@pytest.mark.parametrize("way", ["line", "more", "empty", "enter"])
def test_a_way_to_the_sites_sets_status_back_to_all_and_says_so(cfg, live, browser, way):  # noqa: F811
    base, _, asked = live
    shelved(cfg)
    browser.open(base + "#show=device")
    query = {"line": "hotel", "more": "eagles", "empty": "kashmir", "enter": "hotel"}[way]
    search(browser, query)
    if way == "line":
        assert browser.wait(f"{SITES_LINE} !== null")
        browser.js(f"{SITES_LINE}.click()")
    elif way == "more":
        assert browser.wait(f"{MORE_LINE} !== null")
        browser.js(f"{MORE_LINE}.click()")
    elif way == "empty":
        assert browser.wait("document.querySelector('#list > button.primary') !== null")
        browser.js("document.querySelector('#list > button.primary').click()")
    else:
        browser.press("Enter")
    assert browser.wait(IN_SITES)
    assert browser.wait("!location.hash.includes('show=')"), browser.js("location.hash")
    assert browser.js("document.querySelector('[data-show=all]').getAttribute('aria-checked')") == "true"
    assert browser.wait(f"{SAID} !== ''")
    assert browser.js(SAID) == "Status: All. The sites' songs aren't on this device."
    assert browser.wait(f"(document.getElementById('found').dataset.query || '').toLowerCase() === '{query}'")
    assert asked.queries()[-1].lower() == query


def test_choosing_on_device_in_the_sites_results_goes_back_to_your_songs(cfg, live, browser):  # noqa: F811
    base, _, _ = live
    shelved(cfg)
    browser.open(base + "#q=hotel&all=1")
    assert browser.wait(IN_SITES)
    browser.click("#filter")
    assert browser.wait(f"{PANEL}.open")
    browser.click("#filter-panel [data-show=device]")
    assert browser.wait(f"!{IN_SITES}")
    assert browser.js(SHOWN) == ["Hotel California"]
    assert browser.js("location.hash") == "#q=hotel&show=device"


def test_on_the_phones_page_a_search_stays_in_the_library_too(cfg, live, phone_controls, tmp_path):  # noqa: F811
    base, _, asked = live
    shelved(cfg)
    with browsers.Browser(tmp_path / "chrome-phone", width=390, height=844, mobile=True) as page:
        page.open(base + "#show=device")
        assert page.wait("document.querySelector('#app-sync') !== null")  # the phone's page: the app's Sync
        stays_in_the_library(page, asked, "desperado")
        stays_in_the_library(page, asked, "hotel")
        assert page.js(SHOWN) == ["Hotel California"]
