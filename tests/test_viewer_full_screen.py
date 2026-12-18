"""Full screen on the sheet viewer (viewer.js, layers.js, viewer.css): the controls hidden for reading.

The settings' Hide controls (``#full-open``, an icon in their head) or a double tap beside the song
(``caracoleLayers.doubleTap``, on what ``caracoleLayers.MARGIN_SKIP`` leaves: no word, chord, title or control) hides
every control marked ``data-controls`` (the bar), the header's facts and the rail of necks, ``html[data-full="on"]``;
a thin handle stays at the foot (``#handle``, "Show controls"), and a tap on it, Escape or Back brings them back. It is
a layer of viewer.js's stack, one entry of the history while it is on: on a phone a layer opened over it (a chord's
card) takes its place, the controls back; on a laptop a card opens over it.
"""

from __future__ import annotations

import time

import pytest


from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import back, click_at, double_tap, spot, viewer as open_viewer, written
from test_viewer_layers import until
from test_viewer_panels import DESKTOP, LONG, PHONE, UG_CHO

FULL = "document.documentElement.dataset.full === 'on'"
NOT_FULL = "!document.documentElement.dataset.full"
# What full screen hides and shows: <html>'s mark, the bar's and the facts' display, the rail of necks, the song's
# width, the handle's box (None while hidden), the window, the settings, the card and where the focus is.
STATE = """(() => { const q = (id) => document.getElementById(id), doc = document.documentElement;
  const h = q('handle'), r = h.getBoundingClientRect();
  return {full: doc.dataset.full || null, bar: getComputedStyle(q('bar')).display,
    facts: getComputedStyle(q('facts')).display, necks: q('necks').hidden, railed: doc.dataset.necks || null,
    sheet: Math.round(q('sheet').getBoundingClientRect().width),
    handle: h.hidden ? null : {left: r.left, right: r.right, bottom: r.bottom, width: r.width, height: r.height},
    inner: innerHeight, client: doc.clientWidth, panel: q('panel').hidden, card: q('card').hidden,
    dock: doc.dataset.dock || null, focus: document.activeElement ? document.activeElement.id : ''}; })()"""


# The phone's left padding beside the song, the point of it farthest from a control or a chord ([y, how far]), so that
# the browser's touch adjustment (some 16 px round a finger) never moves a tap there onto a chord, wherever the
# header's height puts the song's lines.
BESIDE = """(() => { const hot = [...document.querySelectorAll('a, button, [tabindex], [role=button], summary')]
    .map((e) => e.getBoundingClientRect()).filter((r) => r.width && r.height);
  let best = [0, 0];
  for (let y = Math.max(document.getElementById('sheet').getBoundingClientRect().top, 0); y < innerHeight - 150; y++) {
    const far = Math.min(...hot.map((r) => Math.hypot(Math.max(r.left - 4, 0, 4 - r.right),
                                                       Math.max(r.top - y, 0, y - r.bottom))));
    if (far > best[1]) best = [y, far];
  }
  return best; })()"""


def hide_controls(b: Browser) -> None:
    """The settings' Hide controls, as a reader presses it: ⋯, then its row."""
    b.click("#more")
    assert b.wait("!document.getElementById('panel').hidden")
    b.click("#full-open")
    assert b.wait(FULL)


# --- the page as written --------------------------------------------------------------------------------------------


# --- full screen and back ---------------------------------------------------------------------------------------------


@in_chromium
def test_hide_controls_hides_the_bar_the_facts_and_the_rail_and_the_handle_brings_them_back(tmp_path):
    # A short song, in one column beside the rail of necks at 1280 px, in two once the rail goes.
    with open_viewer(tmp_path, written(tmp_path, UG_CHO), **DESKTOP) as b:
        before = b.js(STATE)
        hide_controls(b)
        full = b.js(STATE)
        assert until(b, (2, 3)) == (2, 3)  # one layer's entry: the settings' gave way to it
        b.click("#handle")
        assert b.wait(NOT_FULL)
        after = b.js(STATE)
        assert until(b, (1, 3)) == (1, 3)
    assert before["full"] is None and before["railed"] == "1" and not before["necks"], before  # the rail shows
    assert before["bar"] != "none" and before["facts"] != "none" and before["handle"] is None, before
    assert full["full"] == "on" and full["bar"] == "none" and full["facts"] == "none", full
    assert full["necks"] and full["railed"] is None and full["sheet"] > before["sheet"], (before, full)
    handle = full["handle"]
    assert handle and abs(handle["bottom"] - full["inner"]) <= 1, full  # at the window's foot
    assert abs((handle["left"] + handle["right"]) / 2 - full["client"] / 2) <= 1, full  # centred
    assert full["panel"] and full["focus"] == "handle", full
    assert after["full"] is None and after["bar"] != "none" and after["facts"] != "none", after
    assert after["railed"] == "1" and not after["necks"] and after["sheet"] == before["sheet"], after
    assert after["handle"] is None and after["focus"] == "more", after  # the focus back on ⋯


@in_chromium
@pytest.mark.parametrize("how", ["Escape", "back"])
def test_escape_or_back_brings_the_controls_back(tmp_path, how):
    with open_viewer(tmp_path, written(tmp_path, LONG), **PHONE) as b:
        b.js("window.marker = 1")
        hide_controls(b)
        assert until(b, (2, 3)) == (2, 3)
        if how == "Escape":
            b.press("Escape")
        else:
            back(b)
        assert b.wait(NOT_FULL)
        seen = b.js(STATE)
        assert until(b, (1, 3)) == (1, 3)
        assert b.js("window.marker") == 1  # the same page
    assert seen["bar"] != "none" and seen["facts"] != "none" and seen["handle"] is None, seen


@in_chromium
def test_a_double_tap_beside_the_song_hides_the_controls(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG), **PHONE) as b:
        double_tap(b, *spot(b, "#sheet .w"))  # on a word: the song's own
        double_tap(b, *spot(b, "h1"))  # on the title
        time.sleep(0.5)
        assert b.js(NOT_FULL) is True
        assert b.js("document.getElementById('card').hidden") is True  # on them: no chord's card
        y, far = b.js(BESIDE)
        assert far >= 16, (y, far)
        double_tap(b, 4, y)  # the page's left padding, beside the song
        assert b.wait(FULL)
        assert until(b, (2, 3)) == (2, 3)  # one entry
        assert b.js("getComputedStyle(document.getElementById('bar')).display") == "none"
    with open_viewer(tmp_path, written(tmp_path, LONG, "Laptop") + "#necks=0", **DESKTOP) as b:
        title = b.js("(() => { const r = document.querySelector('h1').getBoundingClientRect(); "
                     "return [r.left + 20, r.top + r.height / 2]; })()")
        click_at(b, *title)
        click_at(b, *title)
        time.sleep(0.5)
        assert b.js(NOT_FULL) is True
        click_at(b, 120, 400)  # the column's left margin
        click_at(b, 120, 400)
        assert b.wait(FULL)
        assert until(b, (2, 3)) == (2, 3)


# --- a harmonica tab's page -----------------------------------------------------------------------------------------
