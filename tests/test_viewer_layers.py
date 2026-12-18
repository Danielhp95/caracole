"""A viewer page's layers in the browser's history (viewer/layers.js, ``window.caracoleLayers``).

Each layer a page opens over its sheet is one entry of the tab's history while it is open, so that the browser's Back
(a phone's, the app's) closes the one on top rather than leaving the page; a layer the page closes itself takes its
entry off again. ``caracoleLayers.history(back)`` is that history's side: the page says how many layers are open
(``sync(count)``), and hears how many a Back took off (``back(k)``).

"The history" drives it on a bare page of two buttons, one that opens a layer and one that shuts one, opened from
about:blank, so that the page is the history's entry 1; Back and Forward are the browser's own (helpers/viewer_pages.py
``back``, ``forward``, ``entries``). "A sheet's layers" drives the sheet viewer's (viewer.js's stack): the settings, a
chord's card, the necks' sheet and the versions list, each opened by a click or a tap, one at a time on a phone.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from caracole.viewer import build_viewer, page, viewer_csp
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.harptab_page import build_harmonica_viewer

from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import (back, click_at, entries, tap_at, viewer as open_viewer,
                                  written)
from test_viewer_necks import reload, served
from test_viewer_panels import LONG, PHONE, chord

FIXTURES = Path(__file__).parent / "fixtures"
UG_CHO = (FIXTURES / "chordpro" / "ug_sheet.cho").read_text(encoding="utf-8")


# --- the history ---------------------------------------------------------------------------------------------------

BARE = """
window.n = 0; window.backs = []; window.pops = 0;
addEventListener("popstate", () => pops++);
const h = caracoleLayers.history((k) => { backs.push(k); n -= k; h.sync(n); });
document.getElementById("open").onclick = () => h.sync(++n);
document.getElementById("shut").onclick = () => h.sync(--n);
document.documentElement.dataset.ready = "1";
"""


def bare(tmp_path: Path, name: str = "bare.html", *, tall: bool = False) -> str:
    """A page of two buttons, #open and #shut, each a layer opened or shut, with layers.js's history; its address.
    ``tall``: a page to scroll, its buttons fixed at the top of the screen."""
    layers = (page.HERE / "layers.js").read_text(encoding="utf-8")
    buttons = '<button id="open">Open</button> <button id="shut">Shut</button>'
    if tall:
        buttons = f'<div style="position: fixed; top: 0">{buttons}</div><div style="height: 6000px"></div>'
    path = tmp_path / name
    path.write_text('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>Bare</title></head><body>\n'
                    f"{buttons}\n<script>{layers}</script>\n<script>{BARE}</script>\n</body></html>\n",
                    encoding="utf-8")
    return path.as_uri()


def until(b: Browser, want: tuple[int, int], timeout: float = 10.0) -> tuple[int, int]:
    """The tab's history (``entries``) once it is ``want``, or as it is ``timeout`` seconds on: the browser hears of
    an entry a page pushed, or of a step it took, a moment after the page made it."""
    deadline = time.monotonic() + timeout
    found = entries(b)
    while found != want and time.monotonic() < deadline:
        time.sleep(0.03)
        found = entries(b)
    return found


@in_chromium
def test_each_layer_opened_is_one_entry_and_back_takes_one_off_saying_so(tmp_path):
    with open_viewer(tmp_path, bare(tmp_path)) as b:
        b.js("window.marker = 1")
        assert entries(b) == (1, 2)  # about:blank, then the page
        b.click("#open")
        b.click("#open")
        assert until(b, (3, 4)) == (3, 4)  # a layer, then one over it
        assert b.js("history.state.caracoleLayer") == 2
        back(b)
        assert b.wait("backs.length === 1")
        assert b.js("[backs, n]") == [[1], 1]  # Back took one off, and said so
        assert entries(b)[0] == 2
        back(b)
        assert b.wait("backs.length === 2")
        assert b.js("backs") == [1, 1]
        assert entries(b)[0] == 1
        assert b.js("window.marker") == 1  # the same document: no page left, none loaded


@in_chromium
def test_a_history_that_refuses_entries_leaves_back_to_the_browser(tmp_path):
    with open_viewer(tmp_path, bare(tmp_path)) as b:
        b.js("""history.pushState = () => { throw new DOMException("denied", "SecurityError"); };
                window.errors = []; addEventListener("error", (e) => errors.push(String(e.message)));""")
        for button in ("#open", "#shut", "#open"):
            b.click(button)
        assert b.wait("n === 1")
        assert b.js("errors") == []  # the layers still open and shut, with no error
        assert until(b, (1, 2)) == (1, 2)  # and no entry: Back leaves the page, as before
        assert b.js("backs") == []


# --- a sheet's layers ----------------------------------------------------------------------------------------------

# Each layer of the sheet viewer, shown and hidden: the necks' sheet is open while it has its place (data-sheet).
SHOWN = {
    "settings": "!document.getElementById('panel').hidden",
    "card": "!document.getElementById('card').hidden",
    "necks sheet": "!document.getElementById('necks').hidden && Boolean(document.getElementById('necks').dataset.sheet)",
    "versions": "!document.getElementById('version-list').hidden",
}
HIDDEN = {
    "settings": "document.getElementById('panel').hidden",
    "card": "document.getElementById('card').hidden",
    "necks sheet": "document.getElementById('necks').hidden && !document.getElementById('necks').dataset.sheet",
    "versions": "document.getElementById('version-list').hidden",
}
SHIFT = "(document.querySelector('#key-now .k').textContent.split(' (')[1] || '').replace(')', '')"  # the move the bar's key says in brackets: "+1"
SHEET = "/Artist/Title/sheet.html"  # where caracole serve serves a song's sheet


def open_layer(b: Browser, which: str, size: dict) -> None:
    """``which`` opened as a reader opens it, a tap on a phone, a click on a laptop: shown once this returns."""
    if which == "card":
        at = chord(b, "G")[:2]  # the first G in reach, ``window.picked``
        (tap_at if size is PHONE else click_at)(b, *at)
    else:
        b.click({"settings": "#more", "necks sheet": "#necks-open", "versions": "#ver-now"}[which])
    assert b.wait(SHOWN[which])


@in_chromium
@pytest.mark.parametrize("how", ["Escape", "x"])
def test_a_change_made_with_a_layer_open_stays_once_it_closes_and_after_a_reload(tmp_path, how):
    # In caracole serve's sandbox, with no storage, the address alone keeps it: the entry the layer's closing goes back
    # to was written before the change, and the page writes it there again.
    with served({SHEET: (build_viewer(LONG), viewer_csp)}) as site, \
            open_viewer(tmp_path, site + SHEET, **PHONE) as b:
        open_layer(b, "settings", PHONE)
        assert until(b, (2, 3)) == (2, 3)
        b.click("#t-up")
        if how == "Escape":
            b.press("Escape")
        else:
            b.click("#panel .x")
        assert b.wait(HIDDEN["settings"])
        assert until(b, (1, 3)) == (1, 3)
        assert b.wait("location.hash === '#t=1'")
        reload(b)
        assert b.js(f"[location.hash, {SHIFT}]") == ["#t=1", "+1"]


@in_chromium
def test_a_file_whose_history_refuses_entries_still_opens_and_closes_them(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG), **PHONE) as b:
        b.js("""history.pushState = () => { throw new DOMException("denied", "SecurityError"); };
                window.errors = []; addEventListener("error", (e) => errors.push(String(e.message)));""")
        open_layer(b, "settings", PHONE)
        b.press("Escape")
        assert b.wait(HIDDEN["settings"])
        open_layer(b, "card", PHONE)
        b.click("#card .x")
        assert b.wait(HIDDEN["card"])
        assert b.js("errors") == []  # the layers open and close, with no error
        assert until(b, (1, 2)) == (1, 2)  # and no entry: Back leaves the page, as before


@in_chromium
def test_in_caracole_serves_sandbox_back_closes_a_layer(tmp_path):
    with served({SHEET: (build_viewer(LONG), viewer_csp)}) as site, \
            open_viewer(tmp_path, site + SHEET, **PHONE) as b:
        b.js("window.marker = 1")
        open_layer(b, "settings", PHONE)
        assert until(b, (2, 3)) == (2, 3)
        back(b)
        assert b.wait(HIDDEN["settings"])
        assert until(b, (1, 3)) == (1, 3)
        assert b.js("[window.marker, String(window.origin)]") == [1, "null"]  # the same document, in its sandbox


# --- the question ----------------------------------------------------------------------------------------------------


# --- a harmonica tab's page ---------------------------------------------------------------------------------------


# --- every viewer page ---------------------------------------------------------------------------------------------

def inlined(name: str) -> str:
    """viewer/'s script ``name`` as a page inlines it."""
    return f"<script>{(page.HERE / name).read_text(encoding='utf-8')}</script>"


def test_every_viewer_page_inlines_layers_js_before_its_own_script():
    layers = f"<script>{page._layers()}</script>"
    pages = [
        (build_viewer(UG_CHO), "winds.js", "viewer.js"),
        (build_songbook("Book", [BookSong("Title", "Artist", cho=UG_CHO, id="aaaa")]), "winds.js", "viewer.js"),
        (build_harmonica_viewer("4 -4 5", title="T", tab_file="harmonica-1.txt"), "overlay.js", "harptab.js"),
    ]
    for html, after, before in pages:
        assert html.count(layers) == 1
        # before the page's own script, never right before: kinds.js comes between them
        assert html.index(inlined(after)) < html.index(layers) < html.index(inlined(before)), (after, before)
    # kinds.js, the version line's, after layers.js and before the page's own script on a sheet and a harmonica tab's
    # page; never in a songbook
    sheet, book, harmonica = pages[0][0], pages[1][0], pages[2][0]
    for html, own in ((sheet, "viewer.js"), (harmonica, "harptab.js")):
        assert html.count(inlined("kinds.js")) == 1
        assert html.index(layers) < html.index(inlined("kinds.js")) < html.index(inlined(own)), own
    assert inlined("kinds.js") not in book
    assert page.HERE / "layers.js" in page.BUILD_FILES and page.HERE / "kinds.js" in page.BUILD_FILES
    # It makes no element of its own.
    assert "createElement" not in page._layers()
