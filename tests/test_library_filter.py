"""index.html's filters in one Filter button (take B.1), in a real browser: the toolbar's tags, Filter and Sort, and
the panel Filter opens, a popover under it on a computer and a sheet from the bottom on a phone, with the songs'
Status, what they have something for and their Key."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from helpers import browser, cards
from helpers.browser import CHROMIUM_MARKS

from caracole.library import keep_file, song_dir
from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides
from caracole.songs import update_song
from caracole.versions import upsert_version

from conftest import add_song

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
TITLES = "[...document.querySelectorAll('#list article h3')].map((h) => h.textContent)"
PANEL = "document.getElementById('filter-panel')"
FILTER = "document.getElementById('filter')"
FOCUS_IN_PANEL = f"{PANEL}.contains(document.activeElement)"


def sheet(conn, cfg, song, key=None, *, tab_id, kind="chords"):
    """The song's chord sheet from Ultimate Guitar, as the fetch keeps it, in ``key`` (UG's tonality) or none."""
    v = upsert_version(conn, provider="ug", tab_id=str(tab_id), song_id=song.id, slot="sheet", kind=kind, rating=4.5,
                       votes=12, version=1, label=None, url=f"https://tabs.ultimate-guitar.com/tab/{tab_id}",
                       raw={"tonality_name": key} if key else {}, now="2026-10-27T00:00:00Z")
    doc = json.dumps({"content": "Words\n"}).encode()
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet.json", data=doc, rank=1)
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet.txt", data=b"Words\n", rank=1)


def put(cfg, song, *names):
    folder = song_dir(cfg.library_dir, song)
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b"x")


@pytest.fixture
def shelf(conn, cfg):
    """Nine songs: Hotel California holds one of everything (B minor); three harmonica songs with their sheets
    (Blowin' in the Wind in D, Like a Rolling Stone in C, Heart of Gold in E minor); Creep's sheet in G and a text tab;
    Riptide's Ukulele Chords, in no key; De Música Ligera's sheet in A minor, found and in review; Hysteria and
    Wonderwall wanted, with nothing yet."""
    from helpers.library_songs import hotel_california

    hotel_california(conn, cfg)
    for n, (artist, title, key) in enumerate((("Bob Dylan", "Blowin' in the Wind", "D"),
                                              ("Bob Dylan", "Like a Rolling Stone", "C"),
                                              ("Neil Young", "Heart of Gold", "Em")), start=1):
        song = add_song(conn, artist, title)
        sheet(conn, cfg, song, key, tab_id=n)
        put(cfg, song, "harmonica-1.txt")
        update_song(conn, song.id, status="found")
    creep = add_song(conn, "Radiohead", "Creep")
    sheet(conn, cfg, creep, "G", tab_id=4)
    put(cfg, creep, "tab.txt")
    update_song(conn, creep.id, status="found")
    riptide = add_song(conn, "Vance Joy", "Riptide")
    sheet(conn, cfg, riptide, tab_id=5, kind="ukulele")
    update_song(conn, riptide.id, status="found")
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    sheet(conn, cfg, soda, "Am", tab_id=6)
    update_song(conn, soda.id, status="found", review=True)
    add_song(conn, "Muse", "Hysteria")
    add_song(conn, "Oasis", "Wonderwall")
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))


@pytest.fixture
def laptop(tmp_path):
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        yield page


@pytest.fixture
def phone(tmp_path):
    with browser.Browser(tmp_path / "chrome-phone", width=390, height=844, mobile=True) as page:
        yield page


# Each tool beside the search, left to right: what it is, its words, and where it is.
TOOLBAR = """[...document.querySelectorAll('#tools > *, #tools select')].filter((n) => !n.matches('label'))
  .filter((n) => n.checkVisibility() && !document.getElementById('filter-panel').contains(n))
  .map((n) => { const r = n.getBoundingClientRect();
    const g = n.querySelector('svg.glyph') || (n.matches('select') ? n.parentElement.querySelector('svg.glyph') : null);
    return { id: n.id || n.className, text: n.matches('select') ? n.selectedOptions[0].textContent
             : n.textContent.trim().replace(/\\s+/g, ' '), glyph: g ? g.getAttribute('class') : null,
             left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), height: Math.round(r.height) }; })
  .sort((a, b) => a.left - b.left)"""


# The search bar's row: where its field ends, where the row ends, and its field's middle.
ROW = """(() => { const f = document.querySelector('.searchbar .field').getBoundingClientRect(),
  r = document.querySelector('.bar-row').getBoundingClientRect();
  return { field: Math.round(f.right), right: Math.round(r.right), middle: f.top + f.height / 2 }; })()"""


def in_the_search_row(page):
    """The tools beside the search: in its row, at its end, the field reaching the first; songs are picked for a
    songbook from the Songbooks tab's + New songbook or a song's Add to a songbook, no tool of the library's."""
    tools, row = page.js(TOOLBAR), page.js(ROW)
    assert [t["id"] for t in tools] == ["filter", "sort"], tools
    assert [t["glyph"] for t in tools] == ["glyph glyph-sliders", "glyph glyph-sort"], tools
    assert page.js("document.querySelector('.pick-toggle, #tools .divider')") is None
    assert all(abs(t["top"] + t["height"] / 2 - row["middle"]) <= 1 for t in tools), (tools, row)
    assert tools[-1]["right"] == row["right"] and tools[0]["left"] - row["field"] == 8, (tools, row)
    assert tools[1]["left"] - tools[0]["right"] <= 8, tools
    assert page.js("document.documentElement.scrollWidth <= innerWidth")
    return tools


def test_the_tools_beside_the_search_are_filter_and_sort(shelf, laptop):
    laptop.open(shelf.as_uri())
    tools = in_the_search_row(laptop)
    # Icons alone at every width (the owner's pick 2.b of 2026-12-01): Filter's word is its name and its tooltip, the
    # sort's order is its menu's, which its tooltip says.
    assert [t["text"] for t in tools] == ["", "Artist A–Z"], tools
    assert [(t["right"] - t["left"], t["height"]) for t in tools] == [(44, 44), (44, 44)], tools
    assert tools[0]["left"] > 1280 / 2  # at the right, the search's room before them
    assert laptop.js(f"[{FILTER}.getAttribute('aria-expanded'), {FILTER}.getAttribute('aria-controls')]") == [
        "false", "filter-panel"]
    assert laptop.js(f"{PANEL}.tagName === 'DIALOG' && !{PANEL}.open")
    # A filter on: Filter counts it, in the accent.
    laptop.open(shelf.as_uri() + "#show=wanted")
    tools = laptop.js(TOOLBAR)
    assert [t["text"] for t in tools] == ["1", "Artist A–Z"], tools
    assert laptop.js(f"[{FILTER}.getAttribute('aria-label'), {FILTER}.title]") == ["Filter 1", "Filter 1"]
    tags = laptop.js("[...document.querySelectorAll('#tags button')].filter((b) => b.checkVisibility())"
                     ".map((b) => [b.textContent.trim(), Math.round(b.getBoundingClientRect().top)])")
    assert [t for t, _ in tags] == ["Wanted", "Clear"] and min(top for _, top in tags) >= max(t["top"] + t["height"] for t in tools), tags  # the filters on, under the search
    assert laptop.js(f"{FILTER}.classList.contains('on')")
    assert laptop.js(f"getComputedStyle({FILTER}).borderTopColor") != laptop.js(
        "getComputedStyle(document.getElementById('sort')).borderTopColor")


def test_on_a_phone_the_tools_are_filter_and_sort_as_icons(shelf, phone):
    phone.open(shelf.as_uri())
    tools = in_the_search_row(phone)
    assert [(t["right"] - t["left"], t["height"]) for t in tools] == [(44, 44), (44, 44)], tools  # a thumb's each


def test_filter_opens_a_popover_and_escape_closes_it_returning_focus(shelf, laptop):
    laptop.open(shelf.as_uri())
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    assert laptop.js(f"{PANEL}.matches(':modal')") is False  # the list behind it stays, and filters as you tap
    assert laptop.js(f"{FILTER}.getAttribute('aria-expanded')") == "true"
    box = laptop.js(f"(() => {{ const p = {PANEL}.getBoundingClientRect(), f = {FILTER}.getBoundingClientRect();"
                    " return {left: p.left, right: p.right, top: p.top, under: f.bottom, width: innerWidth}; })()")
    assert 0 <= box["left"] and box["right"] <= box["width"] and box["top"] >= box["under"], box
    assert laptop.js("document.activeElement.dataset.show") == "all"  # the status chosen has the focus
    # The status, a segmented control: each with its count, the list behind filtering as you tap.
    counts = laptop.js("[...document.querySelectorAll('#filter-panel [data-show]')].filter((b) => b.checkVisibility())"
                       ".map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")
    assert counts == ["All 9", "Found 7", "On device 7", "Wanted 2", "Review 1"], counts
    laptop.click("#filter-panel [data-show=wanted]")
    assert laptop.wait(f"JSON.stringify({TITLES}) === '[\"Hysteria\",\"Wonderwall\"]'"), laptop.js(TITLES)
    assert laptop.js(f"{PANEL}.open") and "show=wanted" in laptop.js("location.hash")
    assert laptop.js("document.querySelector('[data-show=wanted]').getAttribute('aria-checked')") == "true"
    # Arrow keys move within it, and choose as they go; Tab leaves it at once.
    laptop.press("ArrowRight")
    assert laptop.wait("document.activeElement.dataset.show === 'review'")
    assert laptop.wait(f"JSON.stringify({TITLES}) === '[\"De Música Ligera\"]'"), laptop.js(TITLES)
    laptop.press("ArrowLeft")
    laptop.press("ArrowLeft")
    assert laptop.wait("document.activeElement.dataset.show === 'device'")
    assert laptop.wait(f"{TITLES}.length === 7"), laptop.js(TITLES)  # what this device opens: not the wanted two
    laptop.press("ArrowLeft")
    assert laptop.wait("document.activeElement.dataset.show === 'found'")
    assert laptop.js("[...document.querySelectorAll('[data-show]')].filter((b) => b.tabIndex === 0)"
                     ".map((b) => b.dataset.show)") == ["found"]
    laptop.press("Escape")
    assert laptop.wait(f"!{PANEL}.open")
    assert laptop.js(f"document.activeElement === {FILTER} && {FILTER}.getAttribute('aria-expanded') === 'false'")
    assert "show=found" in laptop.js("location.hash")  # what was chosen stays
    # Filter again closes it, as it opened it.
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter")
    assert laptop.wait(f"!{PANEL}.open")
    assert laptop.js(f"document.activeElement === {FILTER}")


def test_a_click_outside_closes_the_popover(shelf, laptop):
    laptop.open(shelf.as_uri())
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter-panel [data-show=found]")  # a click inside keeps it
    assert laptop.js(f"{PANEL}.open")
    laptop.click(".masthead h1")
    assert laptop.wait(f"!{PANEL}.open")
    assert laptop.js(f"{FILTER}.getAttribute('aria-expanded')") == "false"
    assert laptop.js(f"document.activeElement === {FILTER}")  # the click took the focus nowhere: back to Filter


# The popover as placed: its foot and the window's, whether its body scrolls (and how), and what is drawn where its
# arrow points at Filter, 3 px over its top.
SHORT = ("(() => { const p = " + PANEL + ", r = p.getBoundingClientRect(), b = p.querySelector('.fbody') || p, "
         "f = " + FILTER + ".getBoundingClientRect(); "
         "const arrow = document.elementFromPoint(f.left + f.width / 2, r.top - 3); "
         "return { modal: p.matches(':modal'), bottom: r.bottom, room: innerHeight, "
         "scrolls: b.scrollHeight > b.clientHeight, overflow: getComputedStyle(b).overflowY, "
         "arrow: arrow === p || p.contains(arrow) }; })()")


def test_on_a_short_window_the_popover_ends_above_its_foot_and_scrolls(shelf, tmp_path):
    # It is the search bar's, which sticks: where it would pass the window's foot, it stops 8 px above it and its body
    # scrolls, its arrow still pointing at Filter, and its foot reached by scrolling it.
    with browser.Browser(tmp_path / "chrome-short", width=1280, height=420) as page:
        page.open(shelf.as_uri())
        page.click("#filter")
        assert page.wait(f"{PANEL}.open")
        box = page.js(SHORT)
        assert not box["modal"] and box["bottom"] <= box["room"] - 7.5, box
        assert box["scrolls"] and box["overflow"] == "auto" and box["arrow"], box
        page.js("document.getElementById('clear-all').scrollIntoView({ block: 'nearest' })")
        assert page.js("(() => { const c = document.getElementById('clear-all').getBoundingClientRect(); "
                       "const hit = document.elementFromPoint(c.left + c.width / 2, c.top + c.height / 2); "
                       "return hit && hit.closest('#clear-all') !== null; })()")
        # The page scrolled under it, the bar stuck at the window's top: placed again, it takes the room it has now.
        page.js("window.scrollTo(0, document.documentElement.scrollHeight)")
        assert page.wait("document.querySelector('.searchbar').getBoundingClientRect().top === 0")
        assert page.wait(f"Math.abs({PANEL}.getBoundingClientRect().bottom - (innerHeight - 8)) <= 1"), page.js(SHORT)
        assert page.js(f"{PANEL}.open") and page.js(SHORT)["arrow"]


@pytest.mark.parametrize(("width", "height", "mobile"), [(844, 300, True), (1280, 300, False)],
                         ids=["landscape-phone", "short-window"])
@pytest.mark.parametrize("scrolled", [False, True], ids=["top", "scrolled"])
def test_where_too_little_of_the_popover_would_fit_filter_opens_the_sheet(shelf, tmp_path, width, height, mobile,
                                                                          scrolled):
    # A phone held sideways under its bars, or a window too short for a popover worth scrolling (less than 240 of the
    # text's pixels under Filter, the bar stuck at the window's top): the sheet from the bottom, as on a phone, across
    # the window, with Show N songs, at the page's top as scrolled.
    with browser.Browser(tmp_path / "chrome-shorter", width=width, height=height, mobile=mobile) as page:
        page.open(shelf.as_uri())
        if scrolled:
            page.js("window.scrollTo(0, document.documentElement.scrollHeight)")
            assert page.wait("document.querySelector('.searchbar').getBoundingClientRect().top === 0")
        page.click("#filter")
        assert page.wait(f"{PANEL}.open")
        assert page.js(f"{PANEL}.matches(':modal')")
        sheet = (f"(() => {{ const r = {PANEL}.getBoundingClientRect(); return [r.left, r.right - innerWidth, "
                 "r.bottom - innerHeight]; })()")
        assert page.wait(f"JSON.stringify({sheet}.map(Math.round)) === '[0,0,0]'"), page.js(sheet)  # slid up
        assert page.js("document.getElementById('show-n').checkVisibility()")
        page.click("#show-n")
        assert page.wait(f"!{PANEL}.open && document.activeElement === {FILTER}")


@pytest.mark.parametrize("scrolled", [False, True], ids=["top", "scrolled"])
def test_the_same_window_opens_the_same_kind_of_panel_wherever_the_page_is(shelf, tmp_path, scrolled):
    # The room is reckoned with the bar stuck at the window's top, where the popover opens once the page scrolls: a
    # window with 240 of the text's pixels under a stuck Filter gets the popover at the page's top too, where the
    # masthead leaves less (its body scrolling), never the sheet there and the popover further down.
    with browser.Browser(tmp_path / "chrome-short", width=1280, height=330) as page:
        page.open(shelf.as_uri())
        if scrolled:
            page.js("window.scrollTo(0, document.documentElement.scrollHeight)")
            assert page.wait("document.querySelector('.searchbar').getBoundingClientRect().top === 0")
        page.click("#filter")
        assert page.wait(f"{PANEL}.open")
        box = page.js(SHORT)
        assert not box["modal"] and box["bottom"] <= box["room"] - 7.5 and box["arrow"], box


def test_below_720px_filter_opens_a_bottom_sheet_with_show_n_songs(shelf, phone):
    phone.open(shelf.as_uri())
    phone.click("#filter")
    assert phone.wait(f"{PANEL}.open")
    assert phone.js(f"{PANEL}.matches(':modal')")  # over a dimmed page, which takes no tap
    risen = f"Math.abs({PANEL}.getBoundingClientRect().bottom - innerHeight) <= 1"  # once it has slid up
    assert phone.wait(risen), phone.js(f"{PANEL}.getBoundingClientRect().bottom")
    box = phone.js(f"(() => {{ const p = {PANEL}.getBoundingClientRect();"
                   " return {left: p.left, right: p.right, top: p.top, width: innerWidth}; })()")
    assert box["left"] == 0 and box["right"] == box["width"] and box["top"] > 100, box
    shown = "document.getElementById('show-n')"
    assert phone.js(f"{shown}.checkVisibility() && {shown}.textContent") == "Show 9 songs"
    assert phone.js("document.getElementById('filter-live').checkVisibility()") is False
    phone.click("#filter-panel [data-show=wanted]")  # the list behind filters as you tap there too
    assert phone.wait(f"{shown}.textContent === 'Show 2 songs'")
    assert phone.js(TITLES) == ["Hysteria", "Wonderwall"]
    # The page behind stays where it is, and Tab keeps to the sheet.
    phone.js("document.body.style.paddingBottom = '2000px'")  # a page long enough to scroll
    wheel = dict(type="mouseWheel", x=195, y=60, deltaX=0, deltaY=600)  # over the page dimmed
    phone.send("Input.dispatchMouseEvent", **wheel)
    assert not phone.wait("window.scrollY > 0", timeout=1)
    for _ in range(16):
        phone.press("Tab")
        assert phone.js(FOCUS_IN_PANEL), phone.js("document.activeElement.outerHTML")
    phone.press("Escape")
    assert phone.wait(f"!{PANEL}.open")
    assert phone.js(f"document.activeElement === {FILTER}")
    phone.click("#filter")
    assert phone.wait(f"{PANEL}.open") and phone.wait(risen)
    phone.click("#show-n")
    assert phone.wait(f"!{PANEL}.open")
    assert phone.js(f"document.activeElement === {FILTER}") and phone.js(TITLES) == ["Hysteria", "Wonderwall"]
    phone.send("Input.dispatchMouseEvent", **wheel)  # closed, the same wheel scrolls the page
    assert phone.wait("window.scrollY > 0")


def test_the_sheets_controls_are_a_thumbs_target_on_a_touch_screen(shelf, phone):
    from helpers.targets import ARTIST_NAMES, small_targets

    phone.open(shelf.as_uri())
    phone.click("#filter")
    assert phone.wait(f"{PANEL}.open")
    assert phone.wait(f"Math.abs({PANEL}.getBoundingClientRect().bottom - innerHeight) <= 1")
    assert phone.js(small_targets(ARTIST_NAMES)) == []
    assert phone.js("document.documentElement.scrollWidth <= innerWidth")


# Sort, where a press at its middle lands, and the menu it opens: open, the focus on it, and the size each order is
# drawn at there. The browser's own menu, a popup the page can't see into, draws each option in its own font: an
# option at 0 px is a menu of empty rows, as a phone's icons alone (the words' font-size 0) once gave it.
SORT = """(() => { const s = document.getElementById('sort'), r = s.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  return { x, y, width: Math.round(r.width), on: document.elementFromPoint(x, y) === s, open: s.matches(':open'),
           focus: document.activeElement === s, words: s.selectedOptions[0].textContent,
           options: [...s.options].map((o) => parseFloat(getComputedStyle(o).fontSize)) }; })()"""


@pytest.mark.parametrize("width,mobile", [(1280, False), (719, False), (600, False), (390, False), (390, True)])
def test_sort_opens_a_menu_that_shows_its_orders_at_every_width(shelf, tmp_path, width, mobile):
    with browser.Browser(tmp_path / "chrome", width=width, height=844, mobile=mobile) as page:
        page.open(shelf.as_uri())
        sort = page.js(SORT)
        assert sort["on"] and not sort["open"], sort  # nothing over it: a press lands on the menu itself
        assert sort["width"] == 44, sort  # its icon alone at every width
        if mobile:  # a thumb's tap
            page.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": sort["x"], "y": sort["y"]}])
            page.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        else:
            page.click("#sort")
        assert page.wait("document.getElementById('sort').matches(':open')"), page.js(SORT)
        sort = page.js(SORT)
        assert sort["focus"] and sort["words"] == "Artist A–Z", sort
        assert min(sort["options"]) >= 12, sort  # each order there to read, as wide as its words


@pytest.mark.parametrize("size", [(1280, 900), (390, 844)], ids=["laptop", "phone"])
def test_new_songbook_starts_picking_in_the_library_as_it_was_left(shelf, tmp_path, size):
    # Select (a box on each line, a bar to name the songbook) starts from the Songbooks tab's + New songbook, on the
    # library as you left it, here its wanted songs alone, or from a song's Add to a songbook, that song picked. The
    # bar's × leaves it, the focus back where it began, or on the Library tab once that is out of sight.
    def leave():
        page.click(".pick-done")
        assert page.wait("!document.body.classList.contains('selecting') && document.querySelector('.pickbar').hidden")
        return page.js("document.activeElement.id")

    count = "document.querySelector('.pick-count').textContent"
    with browser.Browser(tmp_path / "chrome", width=size[0], height=size[1], mobile=size[0] < 500) as page:
        page.open(shelf.as_uri() + "#show=wanted")
        cards.install(page)
        page.click("#tab-songbooks")
        page.click("#songbooks .new-book")
        assert page.wait("document.body.classList.contains('selecting') && !document.querySelector('.pickbar').hidden")
        assert page.js("document.getElementById('library-view').checkVisibility()")
        assert page.js("document.activeElement === document.querySelector('.pick-name')")  # its name, to type
        assert page.js(TITLES) == ["Hysteria", "Wonderwall"]
        page.click("#list article.line")  # a tap anywhere on a line picks it, on the filtered list
        assert page.wait(f"{count} === '1 selected'")
        assert page.js("document.querySelector('#list article.picked h3').textContent") == "Hysteria"
        assert leave() == "tab-library"
        page.js("[...document.querySelectorAll('#list article.line')].find((l) => l.querySelector('h3').textContent === "
                "'Wonderwall').id = 'wonderwall'")
        page.click(cards.name_of("#wonderwall"))  # its name: its card
        page.js("[...cardOf([...document.querySelectorAll('#list .line')].find((l) => l.querySelector('h3')"
                ".textContent === 'Wonderwall')).querySelectorAll('button')].find((b) => b.checkVisibility() && "
                "b.title === 'Add to a songbook').id = 'add-to-book'")
        page.click("#add-to-book")
        assert page.wait(f"document.body.classList.contains('selecting') && {count} === '2 selected'"), page.js(count)
        assert leave() == "add-to-book"  # the picks stay, for when Select is on again


# --- what a song has something for -------------------------------------------------------------------------------

# Each instrument's chip in the panel: its words (its name and count), its glyph, whether it is on, and whether it
# can be pressed.
CHIPS = """[...document.querySelectorAll('#filter-panel [data-inst]')].map((c) => ({
  inst: c.dataset.inst, text: c.textContent.replace(/\\s+/g, ' ').trim(), on: c.getAttribute('aria-pressed'),
  off: c.disabled, glyph: c.querySelector('svg.glyph').getAttribute('class'),
  faded: Number(getComputedStyle(c).opacity) < 1 }))"""


def test_instrument_chips_count_and_filter_any_of(shelf, laptop):
    laptop.open(shelf.as_uri())
    assert laptop.js("document.querySelector('#f-inst').textContent.replace(/\\s+/g, ' ').trim()") == (
        "Matches")
    chips = laptop.js(CHIPS)
    assert [(c["inst"], c["text"], c["glyph"]) for c in chips] == [
        ("sheet", "Chords 7", "glyph glyph-sheet"), ("guitar", "Guitar 2", "glyph glyph-guitar"),
        ("ukulele", "Ukulele 1", "glyph glyph-ukulele"), ("harmonica", "Harmonica 4", "glyph glyph-harmonica"),
        ("score", "Score 1", "glyph glyph-score")], chips
    assert not any(c["off"] or c["faded"] for c in chips) and {c["on"] for c in chips} == {"false"}
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter-panel [data-inst=harmonica]")
    assert laptop.wait(f"{TITLES}.length === 4"), laptop.js(TITLES)
    assert laptop.js(TITLES) == ["Blowin' in the Wind", "Like a Rolling Stone", "Hotel California", "Heart of Gold"]
    laptop.click("#filter-panel [data-inst=guitar]")  # any of them: Creep's text tab too
    assert laptop.wait(f"{TITLES}.length === 5"), laptop.js(TITLES)
    assert "Creep" in laptop.js(TITLES)
    assert [c["on"] for c in laptop.js(CHIPS)] == ["false", "true", "false", "true", "false"]
    assert laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter 2"
    assert laptop.js("document.getElementById('filter-live').textContent") == "5 songs"
    laptop.click("#filter-panel [data-inst=guitar]")  # pressed again: off
    assert laptop.wait(f"{TITLES}.length === 4"), laptop.js(TITLES)
    assert laptop.js(f"{PANEL}.open")  # still open: the list filtered behind it


def test_an_instrument_with_no_song_is_disabled(conn, cfg, shelf, laptop):
    laptop.open(shelf.as_uri() + "#q=dylan")
    chips = {c["inst"]: c for c in laptop.js(CHIPS)}
    assert chips["guitar"]["text"] == "Guitar 0" and chips["guitar"]["off"] and chips["guitar"]["faded"]
    assert chips["harmonica"]["text"] == "Harmonica 2" and not chips["harmonica"]["off"]
    # One on that no song has now stays a chip you can press, to let it go.
    laptop.open(shelf.as_uri() + "#q=dylan&inst=score")
    assert laptop.wait(f"{TITLES}.length === 0")
    score = {c["inst"]: c for c in laptop.js(CHIPS)}["score"]
    assert (score["on"], score["off"], score["text"]) == ("true", False, "Score 0"), score
    # A library with nothing but sheets: nothing to ask for, no instruments in the panel.
    for song in ("Hotel California", "Blowin' in the Wind", "Like a Rolling Stone", "Heart of Gold", "Creep",
                 "Riptide"):
        conn.execute("DELETE FROM songs WHERE title = ?", (song,))
    plain = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    laptop.open(plain.as_uri())
    assert laptop.js("document.getElementById('f-inst').closest('.fsec').hidden") is True


def test_a_lines_button_of_a_chosen_instrument_is_lit(shelf, laptop):
    # Each button of an instrument that is on is filled with the accent: its background is the accent's.
    held = """(() => { const line = [...document.querySelectorAll('#list article.line')]
        .find((l) => l.querySelector('h3').textContent === 'Hotel California');
      const accent = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
      const probe = document.createElement('span'); probe.style.backgroundColor = accent; document.body.append(probe);
      const lit = getComputedStyle(probe).backgroundColor; probe.remove();
      const on = getComputedStyle(document.documentElement).getPropertyValue('--on-accent').trim();
      probe.style.color = on; document.body.append(probe); const onColour = getComputedStyle(probe).color; probe.remove();
      return [...line.querySelectorAll('.line-plays .play')].map((a) => {         return [a.dataset.kind, getComputedStyle(a).backgroundColor === lit,
          getComputedStyle(a.querySelector('svg.glyph')).color === onColour]; }); })()"""
    def lit_of(rows):  # [kind, filled, glyph in --on-accent]; the glyph follows the fill
        assert all(g is f for _, f, g in rows), rows
        return [[kind, f] for kind, f, _ in rows]

    laptop.open(shelf.as_uri())
    assert not any(lit for _, lit in lit_of(laptop.js(held)))
    laptop.open(shelf.as_uri() + "#inst=harmonica")
    assert lit_of(laptop.js(held)) == [["sheet", False], ["guitar", False], ["tab", False], ["harmonica", True],
                                       ["score", False]]
    laptop.open(shelf.as_uri() + "#inst=sheet,guitar")
    assert lit_of(laptop.js(held)) == [["sheet", True], ["guitar", True], ["tab", True], ["harmonica", False],
                                       ["score", False]]


def test_inst_is_kept_in_the_address_and_read_back(shelf, laptop):
    from urllib.parse import parse_qs

    laptop.open(shelf.as_uri())
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter-panel [data-inst=score]")
    laptop.click("#filter-panel [data-inst=harmonica]")
    assert laptop.wait("location.hash.includes('inst=')")
    assert parse_qs(laptop.js("location.hash.slice(1)"))["inst"] == ["harmonica,score"]  # in the panel's order
    # Read back, however written, a name the page doesn't know left out.
    laptop.open(shelf.as_uri() + "#inst=score,nonsense,harmonica&show=found")
    assert [c["on"] for c in laptop.js(CHIPS)] == ["false", "false", "false", "true", "true"]
    assert laptop.js(TITLES) == ["Blowin' in the Wind", "Like a Rolling Stone", "Hotel California", "Heart of Gold"]
    laptop.js("document.querySelector('[data-show=found]').click()")  # the page's next change writes it its own way
    assert parse_qs(laptop.js("location.hash.slice(1)")) == {"inst": ["harmonica,score"], "show": ["found"]}


def test_counts_follow_the_other_filters_and_the_search(shelf, laptop):
    status = ("[...document.querySelectorAll('#filter-panel [data-show]')].filter((b) => !b.hidden)"
              ".map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")
    counts = "Object.fromEntries(CHIPS.map((c) => [c.inst, c.text.replace(/^\\D+/, '')]))".replace("CHIPS", CHIPS)
    laptop.open(shelf.as_uri() + "#inst=harmonica")
    assert laptop.js(status) == ["All 4", "Found 4", "On device 4", "Wanted 0", "Review 0"]
    # An instrument's count is the songs it would show itself, with the status and the key as they are.
    assert laptop.js(counts) == {"sheet": "7", "guitar": "2", "ukulele": "1", "harmonica": "4", "score": "1"}
    laptop.open(shelf.as_uri() + "#show=wanted")
    assert laptop.js(counts) == {"sheet": "0", "guitar": "0", "ukulele": "0", "harmonica": "0", "score": "0"}
    laptop.open(shelf.as_uri() + "#q=dylan&inst=harmonica")
    assert laptop.js(status) == ["All 2", "Found 2", "On device 2", "Wanted 0", "Review 0"]
    assert laptop.js(counts) == {"sheet": "2", "guitar": "0", "ukulele": "0", "harmonica": "2", "score": "0"}
    laptop.open(shelf.as_uri() + "#q=eagles")
    assert laptop.js(counts) == {"sheet": "1", "guitar": "1", "ukulele": "0", "harmonica": "1", "score": "1"}


# --- the key: a mode, a tonic, or both -----------------------------------------------------------------------------

# The Key's mode chosen, and each tonic of its grid: its name, whether it is chosen, whether it can be pressed, its
# edge, and what a screen reader hears.
KEYS = """({ mode: document.querySelector('#filter-panel [data-mode][aria-checked=true]').dataset.mode,
  tonics: [...document.querySelectorAll('#tonics button')].map((b) => ({ name: b.textContent, pc: b.dataset.pc,
    on: b.getAttribute('aria-pressed') === 'true', off: b.disabled, edge: getComputedStyle(b).borderTopStyle,
    said: b.getAttribute('aria-label'), top: Math.round(b.getBoundingClientRect().top) })) })"""


def rewritten(conn, cfg, *songs):
    """The shelf's page written again with these songs more, each (artist, title, key)."""
    for n, (artist, title, key) in enumerate(songs, start=40):
        song = add_song(conn, artist, title)
        sheet(conn, cfg, song, key, tab_id=n)
        update_song(conn, song.id, status="found")
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))


def tonic(page, name):
    page.js(f"[...document.querySelectorAll('#tonics button')].find((b) => b.textContent === {json.dumps(name)}).click()")


def test_the_tonics_are_in_circle_of_fifths_order(conn, cfg, shelf, laptop):
    laptop.open(shelf.as_uri())
    laptop.click("#filter")  # laid out
    assert laptop.wait(f"{PANEL}.open")
    keys = laptop.js(KEYS)
    assert [t["name"] for t in keys["tonics"]] == ["C", "G", "D", "A", "E", "B", "F♯", "D♭", "A♭", "E♭", "B♭", "F"]
    assert len({t["top"] for t in keys["tonics"][:6]}) == 1 and len({t["top"] for t in keys["tonics"][6:]}) == 1
    assert keys["tonics"][6]["top"] > keys["tonics"][0]["top"]  # two rows of six
    # Each named as the library spells its key: C# minor's tonic is C♯ in the minor, D♭ in the major.
    laptop.open(rewritten(conn, cfg, ("Muse", "Hysteria (live)", "C#m"), ("Queen", "Somebody to Love", "Ab")).as_uri())
    assert [t["name"] for t in laptop.js(KEYS)["tonics"]][7:9] == ["C♯", "A♭"]
    laptop.js("document.querySelector('[data-mode=minor]').click()")
    assert [t["name"] for t in laptop.js(KEYS)["tonics"]][7:9] == ["C♯", "G♯"]
    laptop.js("document.querySelector('[data-mode=major]').click()")
    assert [t["name"] for t in laptop.js(KEYS)["tonics"]][7:9] == ["D♭", "A♭"]


def test_mode_alone_filters_by_mode(shelf, laptop):
    laptop.open(shelf.as_uri() + "#mode=minor")
    assert laptop.js(TITLES) == ["Hotel California", "Heart of Gold", "De Música Ligera"]
    assert laptop.js(KEYS)["mode"] == "minor"
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter-panel [data-mode=major]")
    assert laptop.wait(f"JSON.stringify({TITLES}) === "
                       "'[\"Blowin\\' in the Wind\",\"Like a Rolling Stone\",\"Creep\"]'"), laptop.js(TITLES)
    assert "mode=major" in laptop.js("location.hash") and "key=" not in laptop.js("location.hash")
    laptop.press("ArrowLeft")  # a segmented control too: Any
    assert laptop.wait(f"{TITLES}.length === 9")
    assert laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter"


def test_a_tonic_alone_is_that_tonic_in_either_mode(conn, cfg, shelf, laptop):
    from urllib.parse import parse_qs

    page = rewritten(conn, cfg, ("The Beatles", "Don't Let Me Down", "E"))
    laptop.open(page.as_uri())
    tonic(laptop, "E")
    assert laptop.js(TITLES) == ["Don't Let Me Down", "Heart of Gold"]  # theirs in E, Neil Young's in E minor
    assert parse_qs(laptop.js("location.hash.slice(1)")) == {"tonic": ["E"]}
    laptop.open(page.as_uri() + "#tonic=" + "F%E2%99%AF")  # one no song has: none shows
    assert laptop.js(TITLES) == []
    laptop.open(page.as_uri() + "#tonic=Gb")  # however it is written
    assert [t["name"] for t in laptop.js(KEYS)["tonics"] if t["on"]] == ["F♯"]


def test_mode_and_tonic_is_todays_exact_key_and_writes_key(shelf, laptop):
    from urllib.parse import parse_qs

    laptop.open(shelf.as_uri())
    laptop.js("document.querySelector('[data-mode=minor]').click()")
    tonic(laptop, "A")
    assert laptop.js(TITLES) == ["De Música Ligera"]
    assert parse_qs(laptop.js("location.hash.slice(1)")) == {"key": ["A minor"]}  # an exact key, as before
    assert laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter 1"
    tonic(laptop, "A")  # pressed again, it goes: the mode stays
    assert laptop.js(TITLES) == ["Hotel California", "Heart of Gold", "De Música Ligera"]
    assert parse_qs(laptop.js("location.hash.slice(1)")) == {"mode": ["minor"]}


def test_an_old_key_address_opens_as_mode_and_tonic(shelf, laptop):
    for address, mode, name, titles in (("#key=A%20minor", "minor", "A", ["De Música Ligera"]),
                                        ("#key=G&show=found", "major", "G", ["Creep"]),
                                        ("#key=Bm", "minor", "B", ["Hotel California"])):
        laptop.open(shelf.as_uri() + address)
        keys = laptop.js(KEYS)
        assert (keys["mode"], [t["name"] for t in keys["tonics"] if t["on"]]) == (mode, [name]), address
        assert laptop.js(TITLES) == titles, address


def test_a_tonic_with_no_song_is_dashed_and_disabled(shelf, laptop):
    def playable(fragment=""):
        laptop.open(shelf.as_uri() + fragment)
        tonics = laptop.js(KEYS)["tonics"]
        assert all(t["off"] == (t["edge"] == "dashed") for t in tonics), tonics
        return [t["name"] for t in tonics if not t["off"]]

    assert playable() == ["C", "G", "D", "A", "E", "B"]
    assert playable("#mode=minor") == ["A", "E", "B"]
    assert playable("#mode=major") == ["C", "G", "D"]
    assert playable("#mode=minor&inst=harmonica") == ["E", "B"]  # the other filters as they are
    assert playable("#mode=minor&tonic=D") == ["D", "A", "E", "B"]  # chosen, it can be let go
    tonics = laptop.js(KEYS)["tonics"]
    assert [t["said"] for t in tonics if t["name"] in ("A", "D")] == ["D minor: no songs", "A minor: 1 song"]


# --- the filters on, as tags; Clear; what an empty list says --------------------------------------------------------

# The tags shown, left to right: each one's words, its glyph and its ×, what a screen reader hears, and its line.
TAGS = """[...document.querySelectorAll('#tags > *')].filter((t) => t.checkVisibility()).map((t) => ({
  text: t.textContent.trim(), id: t.id, glyph: (t.querySelector(':scope > svg.glyph') || {getAttribute: () => null})
    .getAttribute('class'), x: Boolean(t.querySelector('.x svg.glyph-close')), said: t.getAttribute('aria-label'),
  top: Math.round(t.getBoundingClientRect().top), right: Math.round(t.getBoundingClientRect().right) }))"""


def test_each_active_filter_is_a_removable_tag(shelf, laptop):
    laptop.open(shelf.as_uri() + "#show=found&inst=harmonica,guitar&key=Bm")
    tags = laptop.js(TAGS)
    assert [t["text"] for t in tags] == ["Found", "Guitar tab", "Harmonica", "B minor", "Clear"], tags
    assert [t["glyph"] for t in tags[:4]] == [None, "glyph glyph-guitar", "glyph glyph-harmonica", None]
    assert all(t["x"] for t in tags[:4]) and not tags[4]["x"]
    assert tags[2]["said"] == "Remove the filter: Harmonica" and not any(t["id"] for t in tags[:4])
    left = laptop.js(f"{FILTER}.getBoundingClientRect().left")
    assert all(t["right"] < left and t["top"] == tags[0]["top"] for t in tags), (tags, left)  # before Filter, a line
    assert laptop.js(TITLES) == ["Hotel California"]
    assert laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter 4"
    laptop.click("#tags .tag:nth-child(3)")  # Harmonica's ×: it goes, the focus to the tag after it
    assert laptop.wait("!location.hash.includes('harmonica')")
    assert [t["text"] for t in laptop.js(TAGS)] == ["Found", "Guitar tab", "B minor", "Clear"]
    assert laptop.js("document.activeElement.textContent.trim()") == "B minor"
    laptop.press("Enter")  # the key's: B minor goes, mode and tonic both
    assert laptop.wait("!location.hash.includes('key=')")
    assert [t["text"] for t in laptop.js(TAGS)] == ["Found", "Guitar tab", "Clear"]
    # A mode alone, a tonic alone.
    laptop.open(shelf.as_uri() + "#mode=minor")
    assert [t["text"] for t in laptop.js(TAGS)] == ["Minor", "Clear"]
    laptop.open(shelf.as_uri() + "#tonic=E&show=review")
    assert [t["text"] for t in laptop.js(TAGS)] == ["Needs review", "E"]  # every song hidden: the list's Show all
    laptop.open(shelf.as_uri())
    assert laptop.js(TAGS) == [] and laptop.js("document.getElementById('tags').hidden")


def test_clear_lets_every_filter_go_but_the_search(shelf, laptop):
    from urllib.parse import parse_qs

    for clear in ("#clear-filters", "#clear-all"):  # the toolbar's Clear, and the panel's Clear all
        # Filters that leave a song: the toolbar's Clear shows (none hide every one: Show all is that one's way).
        laptop.open(shelf.as_uri() + "#q=dylan&mode=major")
        assert laptop.js(TITLES), laptop.js(TITLES)
        if clear == "#clear-all":
            laptop.click("#filter")
            assert laptop.wait(f"{PANEL}.open")
        laptop.click(clear)
        assert laptop.wait(f"{TITLES}.length === 2"), laptop.js(TITLES)
        assert parse_qs(laptop.js("location.hash.slice(1)")) == {"q": ["dylan"]}, clear
        assert laptop.js("document.getElementById('q').value") == "dylan"
        assert laptop.js(TAGS) == [] and laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter"
    assert laptop.js(f"{PANEL}.open")  # Clear all leaves the panel open, the list behind it showing all


def test_the_panel_shows_only_what_applies(conn, cfg, laptop):
    # A library of wanted songs with nothing yet: no key to choose, nothing to have something for; only the Status.
    add_song(conn, "Muse", "Hysteria")
    add_song(conn, "Oasis", "Wonderwall")
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    laptop.open(path.as_uri())
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    shown = ("[...document.querySelectorAll('#filter-panel .fsec')].filter((s) => s.checkVisibility())"
             ".map((s) => s.querySelector('.fhead').textContent)")
    assert laptop.js(shown) == ["Status"]
    assert laptop.js("[...document.querySelectorAll('[data-show]')].filter((b) => b.checkVisibility())"
                     ".map((b) => b.dataset.show)") == ["all", "found", "device", "wanted"]  # no Review: none needs it


def test_filters_that_hide_every_song_are_cleared_by_show_all_alone_beside_each_tags_x(shelf, laptop):
    # One way to each thing (the owner's ask of 2026-12-01): when the filters hide every song, the list's Show all lets
    # them go, and the toolbar's Clear beside it hides; each tag's × still lets its own go. Once a song shows, Clear
    # is back.
    laptop.open(shelf.as_uri() + "#q=hotel&show=wanted&inst=harmonica,score&key=Bm")
    assert [n for n in laptop.js("[...document.querySelectorAll('#list > button')].map((n) => n.textContent)")] == [
        "Show all 1 match"]
    shown = laptop.js(TAGS)
    assert "Clear" not in [t["text"] for t in shown], shown
    assert [t["text"] for t in shown] == ["Wanted", "Harmonica", "Score", "B minor"] and all(t["x"] for t in shown)
    laptop.click('#tags .tag[data-filter="Wanted"]')  # its ×: Hotel California, found, shows again
    assert laptop.wait(f"{TITLES}.length === 1"), laptop.js(TITLES)
    assert "Clear" in [t["text"] for t in laptop.js(TAGS)]


def test_no_match_names_every_filter_and_show_all_clears_them(shelf, laptop):
    empty = "[...document.querySelectorAll('#list > p.empty, #list > button')].map((n) => n.textContent)"
    laptop.open(shelf.as_uri() + "#q=hotel&show=wanted&inst=harmonica,score&key=Bm")
    assert laptop.js(empty) == ["No wanted songs with harmonica tab or score in B minor match “hotel”.",
                                "Show all 1 match"]
    laptop.click("#list > button")
    assert laptop.wait(f"JSON.stringify({TITLES}) === '[\"Hotel California\"]'"), laptop.js(TITLES)
    assert laptop.js("location.hash") == "#q=hotel" and laptop.js(TAGS) == []
    # Each Status in words that agree, its filters between ("needing review" last: never "songs needs review").
    for address, said in (("#show=review&mode=major", "No songs in a major key needing review."),
                          ("#show=review&inst=ukulele", "No songs with ukulele chords needing review."),
                          ("#inst=ukulele&tonic=E", "No songs with ukulele chords in E major or minor."),
                          ("#show=found&inst=ukulele&tonic=E", "No found songs with ukulele chords in E major or minor."),
                          ("#show=wanted&inst=sheet", "No wanted songs with chord sheet.")):
        laptop.open(shelf.as_uri() + address)
        assert laptop.js(empty) == [said, "Show all"], address
    laptop.click("#list > button")
    assert laptop.wait(f"{TITLES}.length === 9")


# The tools' names and tooltips, and what is under the bar.
NAMES = """[document.getElementById('filter'), document.getElementById('sort')].map((e) =>
  [e.getAttribute('aria-label') || e.labels[0].querySelector('.visually-hidden').textContent, e.title])"""


@pytest.mark.parametrize("dark", [False, True])
def test_filter_and_sort_are_named_and_titled_and_the_sort_says_its_order(shelf, tmp_path, dark):
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        if dark:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        page.open(shelf.as_uri())
        assert page.js(NAMES) == [["Filter", "Filter"], ["Sort", "Sort: Artist A–Z"]]
        # No word drawn: Filter's box holds its glyph alone, and the sort's order is never painted beside its glyph.
        assert page.js(f"{FILTER}.textContent.trim()") == ""
        assert page.js("getComputedStyle(document.getElementById('sort')).fontSize") == "0px"
        page.js("(() => { const s = document.getElementById('sort'); s.value = 'title';"
                " s.dispatchEvent(new Event('change')); })()")
        assert page.js("document.getElementById('sort').title") == "Sort: Title A–Z"


@pytest.mark.parametrize("width,mobile", [(1280, False), (390, True)])
def test_the_count_is_inside_the_search_box(shelf, tmp_path, width, mobile):
    with browser.Browser(tmp_path / "chrome", width=width, height=844, mobile=mobile) as page:
        page.open(shelf.as_uri())
        count = "document.getElementById('count')"
        assert page.js(f"{count}.hidden") is True  # every song shown: no count
        assert page.js(f"{count}.closest('.field') !== null") is True
        page.click("#q")
        page.type("creep")
        assert page.wait(f"!{count}.hidden")
        shown = page.js(f"{count}.querySelector('[aria-hidden=true]').textContent")
        assert shown == "1 / 9", shown
        assert page.js(f"{count}.querySelector('.visually-hidden').textContent") == "1 of 9 songs"
        assert page.js(f"{count}.getAttribute('aria-live')") == "polite"
        # At the box's right, left of its ×, never over the words typed.
        boxes = page.js("""(() => { const b = (e) => e.getBoundingClientRect();
          const f = b(document.querySelector('.searchbar .field')), c = b(document.getElementById('count')),
            x = b(document.getElementById('clear')), q = document.getElementById('q');
          const pad = parseFloat(getComputedStyle(q).paddingRight);
          return { f: [f.left, f.right, f.top, f.bottom], c: [c.left, c.right, c.top, c.bottom], x: x.left,
                   textEnd: f.right - pad }; })()""")
        assert boxes["f"][0] < boxes["c"][0] and boxes["c"][1] <= boxes["x"] + 1, boxes
        assert boxes["f"][2] <= boxes["c"][2] and boxes["c"][3] <= boxes["f"][3], boxes
        assert boxes["textEnd"] <= boxes["c"][0], boxes


def test_nothing_shows_under_the_bar_while_typing_your_songs(shelf, tmp_path):
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(shelf.as_uri())
        page.click("#q")
        page.type("creep")
        status = "document.getElementById('bar-status')"
        assert page.wait(f"{status}.textContent !== ''")
        # Its words are the box's description, a screen reader's alone; the row under the bar takes no room.
        assert page.js("document.getElementById('q').getAttribute('aria-describedby')") == "bar-status"
        assert page.js(f"{status}.getBoundingClientRect().width") <= 1
        assert page.js("document.querySelector('.searchbar .bar-said').getBoundingClientRect().height") == 0


ROOM = """(() => { const q = document.getElementById('q'), s = getComputedStyle(q), r = q.getBoundingClientRect();
  const c = document.getElementById('count');
  return { text: Math.round(r.width - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) - 2),
           shown: c.hidden ? 0 : Math.round(c.getBoundingClientRect().width), hidden: c.hidden,
           words: (c.querySelector('.visually-hidden') || { textContent: '' }).textContent }; })()"""


@pytest.fixture
def served_shelf(conn, cfg, shelf, monkeypatch):
    """The shelf's page as caracole serve writes it where a sheet can be made from an audio file: the bar's "+" too."""
    import caracole.library_page as library_page
    from caracole.audio_store import AUDIO_MAX, TOO_BIG
    from caracole.library_page import WebControls

    monkeypatch.setattr(library_page, "audio_member", lambda cfg: {"ok": True, "why": None, "limit": AUDIO_MAX,
                                                                       "too_big": TOO_BIG})
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW,
                                                                  controls=WebControls(csrf="tok")))


@pytest.mark.parametrize("width", [360, 390])
def test_on_a_narrow_phone_the_count_leaves_the_words_typed_their_room(served_shelf, tmp_path, width):
    # Served, the "+", Filter and Sort beside the box, the ← and × in it: the count shows only where the words typed
    # keep their room (80 px at the least), else it is a screen reader's alone, still said.
    with browser.Browser(tmp_path / "chrome", width=width, height=844, mobile=True) as page:
        page.open(served_shelf.as_uri())
        assert page.js("document.getElementById('add-audio') !== null") is True
        page.click("#q")
        page.type("creep")
        assert page.wait("!document.getElementById('count').hidden")
        room = page.js(ROOM)
        assert room["text"] >= 80, room
        assert room["words"] == "1 of 9 songs", room


def test_the_sites_results_hide_the_count_and_reserve_it_no_room(served_shelf, tmp_path):
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(served_shelf.as_uri() + "#q=creep&all=1")
        assert page.wait("document.body.classList.contains('searching-all')")
        room = page.js(ROOM)
        assert room["hidden"] is True, room
        clear = page.js("document.getElementById('clear').getBoundingClientRect().width")
        pad = page.js("parseFloat(getComputedStyle(document.getElementById('q')).paddingRight)")
        assert pad <= clear + 4, (pad, clear)  # room for × alone
