"""index.html's filters in one Filter button (take B.1), in a real browser: the panel Filter opens
(Escape closes it, the focus back), with the songs' Status, what they have something for and their Key: what each
filter keeps, its counts, the address it writes and reads back, and Clear and Show all."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from helpers import browser, cards
from helpers.browser import CHROMIUM_MARKS
from helpers.looks import EDGE, look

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
        assert page.wait(f"{count} === '1 song picked'")
        assert page.js("document.querySelector('#list article.picked h3').textContent") == "Hysteria"
        assert leave() == "tab-library"
        page.js("[...document.querySelectorAll('#list article.line')].find((l) => l.querySelector('h3').textContent === "
                "'Wonderwall').id = 'wonderwall'")
        page.click(cards.name_of("#wonderwall"))  # its name: its card
        page.js("[...cardOf([...document.querySelectorAll('#list .line')].find((l) => l.querySelector('h3')"
                ".textContent === 'Wonderwall')).querySelectorAll('button')].find((b) => b.checkVisibility() && "
                "/^Add to a songbook/.test(b.getAttribute('aria-label'))).id = 'add-to-book'")
        page.click("#add-to-book")
        assert page.wait(f"document.body.classList.contains('selecting') && {count} === '2 songs picked'"), page.js(count)
        assert leave() == "add-to-book"  # the picks stay, for when Select is on again


# --- what a song has something for -------------------------------------------------------------------------------

# Each instrument's chip in the panel: its words (its name and count), its glyph, whether it is on, and whether it
# can be pressed.
CHIPS = """[...document.querySelectorAll('#filter-panel [data-inst]')].map((c) => ({
  inst: c.dataset.inst, text: c.textContent.replace(/\\s+/g, ' ').trim(), on: c.getAttribute('aria-pressed'),
  off: c.disabled,
  faded: Number(getComputedStyle(c).opacity) < 1 }))"""


def test_type_chips_count_and_filter_any_of(shelf, laptop):
    laptop.open(shelf.as_uri())
    chips = laptop.js(CHIPS)
    assert [(c["inst"], c["text"]) for c in chips] == [
        ("sheet", "Chords 7"), ("guitar", "Tab 2"), ("lyrics", "Lyrics 1"), ("ukulele", "Ukulele 1"),
        ("harmonica", "Harmonica 4"), ("score", "Score 1")], chips
    assert not any(c["off"] or c["faded"] for c in chips) and {c["on"] for c in chips} == {"false"}
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter-panel [data-inst=harmonica]")
    assert laptop.wait(f"{TITLES}.length === 4"), laptop.js(TITLES)
    assert laptop.js(TITLES) == ["Blowin' in the Wind", "Like a Rolling Stone", "Hotel California", "Heart of Gold"]
    laptop.click("#filter-panel [data-inst=guitar]")  # any of them: Creep's text tab too
    assert laptop.wait(f"{TITLES}.length === 5"), laptop.js(TITLES)
    assert "Creep" in laptop.js(TITLES)
    assert [c["inst"] for c in laptop.js(CHIPS) if c["on"] == "true"] == ["guitar", "harmonica"]
    assert laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter 2"
    assert laptop.js("document.getElementById('filter-live').textContent") == "5 songs"
    laptop.click("#filter-panel [data-inst=guitar]")  # pressed again: off
    assert laptop.wait(f"{TITLES}.length === 4"), laptop.js(TITLES)
    assert laptop.js(f"{PANEL}.open")  # still open: the list filtered behind it


def test_the_lyrics_type_keeps_the_songs_whose_lyrics_are_kept(conn, cfg, shelf, laptop):
    # The owner's ask of 2027-01-01, "filtering for type of thing. Like tab, chords, lyrics": a song with its words and
    # nothing else, and the one that holds one of everything; a song whose lyrics no site had isn't one.
    words = add_song(conn, "Violeta Parra", "Gracias a la Vida")
    put(cfg, words, "lyrics.lrc")
    update_song(conn, words.id, lyrics_status="found")
    missing = add_song(conn, "Violeta Parra", "Volver a los 17")
    update_song(conn, missing.id, lyrics_status="missing")
    page = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    laptop.open(page.as_uri())
    laptop.click("#filter")
    assert laptop.wait(f"{PANEL}.open")
    laptop.click("#filter-panel [data-inst=lyrics]")
    assert laptop.wait(f"{TITLES}.length === 2"), laptop.js(TITLES)
    assert sorted(laptop.js(TITLES)) == ["Gracias a la Vida", "Hotel California"]
    assert "inst=lyrics" in laptop.js("location.hash")
    laptop.click("#filter-panel [data-inst=guitar]")  # any of them: what has a tab too
    assert laptop.wait(f"{TITLES}.length === 3"), laptop.js(TITLES)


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
    assert [c["inst"] for c in laptop.js(CHIPS) if c["on"] == "true"] == ["harmonica", "score"]
    assert laptop.js(TITLES) == ["Blowin' in the Wind", "Like a Rolling Stone", "Hotel California", "Heart of Gold"]
    laptop.js("document.querySelector('[data-show=found]').click()")  # the page's next change writes it its own way
    assert parse_qs(laptop.js("location.hash.slice(1)")) == {"inst": ["harmonica,score"], "show": ["found"]}


def test_counts_follow_the_other_filters_and_the_search(shelf, laptop):
    status = ("[...document.querySelectorAll('#filter-panel [data-show]')].filter((b) => !b.hidden)"
              ".map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")
    counts = "Object.fromEntries(CHIPS.map((c) => [c.inst, c.text.replace(/^\\D+/, '')]))".replace("CHIPS", CHIPS)
    laptop.open(shelf.as_uri() + "#inst=harmonica")
    assert laptop.js(status) == ["All 4", "Found 4", "On device 4", "Wanted 0", "Review 0"]
    # A type's count is the songs it would show itself, with the status and the key as they are.
    assert laptop.js(counts) == {"sheet": "7", "guitar": "2", "lyrics": "1", "ukulele": "1", "harmonica": "4",
                                 "score": "1"}
    laptop.open(shelf.as_uri() + "#show=wanted")
    assert set(laptop.js(counts).values()) == {"0"}
    laptop.open(shelf.as_uri() + "#q=dylan&inst=harmonica")
    assert laptop.js(status) == ["All 2", "Found 2", "On device 2", "Wanted 0", "Review 0"]
    assert laptop.js(counts) == {"sheet": "2", "guitar": "0", "lyrics": "0", "ukulele": "0", "harmonica": "2",
                                 "score": "0"}
    laptop.open(shelf.as_uri() + "#q=eagles")
    assert laptop.js(counts) == {"sheet": "1", "guitar": "1", "lyrics": "1", "ukulele": "0", "harmonica": "1",
                                 "score": "1"}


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


# --- the filters on, as tags; Clear; what an empty list says --------------------------------------------------------

# The tags shown, left to right: each one's words, its glyph and its ×, what a screen reader hears, and its line.
TAGS = """[...document.querySelectorAll('#tags > *')].filter((t) => t.checkVisibility()).map((t) => ({
  text: t.textContent.trim(), id: t.id, glyph: (t.querySelector(':scope > svg.glyph') || {getAttribute: () => null})
    .getAttribute('class'), x: Boolean(t.querySelector('.x svg.glyph-close')), said: t.getAttribute('aria-label'),
  top: Math.round(t.getBoundingClientRect().top), right: Math.round(t.getBoundingClientRect().right) }))"""


def test_clear_lets_every_filter_go_but_the_search(shelf, laptop):
    from urllib.parse import parse_qs

    for clear in ("#clear-filters", "#clear-all"):  # the toolbar's Clear, and the panel's Clear all
        # Filters that leave a song: the toolbar's Clear shows (none hide every one: Show all is that one's way).
        laptop.open(shelf.as_uri() + "#q=dylan&mode=major")
        assert laptop.js(TITLES), laptop.js(TITLES)
        if clear == "#clear-all":
            laptop.click("#filter")
            assert laptop.wait(f"{PANEL}.open")
        assert laptop.js(look(clear)) == EDGE, clear
        laptop.click(clear)
        assert laptop.wait(f"{TITLES}.length === 2"), laptop.js(TITLES)
        assert parse_qs(laptop.js("location.hash.slice(1)")) == {"q": ["dylan"]}, clear
        assert laptop.js("document.getElementById('q').value") == "dylan"
        assert laptop.js(TAGS) == [] and laptop.js(f"{FILTER}.getAttribute('aria-label')") == "Filter"
    assert laptop.js(f"{PANEL}.open")  # Clear all leaves the panel open, the list behind it showing all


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
