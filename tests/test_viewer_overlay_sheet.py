"""The overlay on a phone (overlay.js): below 1200 px, where there is no rail, the bar's neck button slides it up from
the bar as a sheet over about half the screen, the song readable and scrollable above it; the sheet's handle takes it
to the whole screen and back, and ✕ or Escape closes it, the focus back on the button. It holds what the rail holds
(test_viewer_overlay.py): its two menus, Sheet for and Showing, the instrument's pane, the circle, the key on the harp
chosen, each chord's card and the slim bar, and on a harmonica tab's page the page's harp both ways. A dialog that is
not modal: the song stays within reach. Each page opens with it closed. From 1200 px nothing of it shows."""

from __future__ import annotations

import json

from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import drag, rest, tap_at, viewer as open_viewer, written


from test_viewer_overlay import SHAPES, SONG, seen

pytestmark = CHROMIUM_MARKS  # every test here opens a page in Chromium

LONG = SONG + "".join(f"{{comment: Verse {n}}}\n[Am]Made up [E7]words to [G]sing a[D]long\n"
                      f"[F]more made [C]up words [Dm]here and [E]there\n" for n in range(2, 9))

# The sheet as it shows: open or not, at half the screen or the whole, its box, what it says to assistive tech, the
# bar's neck button, the sheet's own controls, and where the focus is.
SHEET = """(() => {
  const q = (s) => document.querySelector(s), aside = q('#necks'), button = q('#necks-open');
  const box = aside.getBoundingClientRect(), bar = q('#bar').getBoundingClientRect(), handle = q('#necks .ov-handle');
  const active = document.activeElement;
  return {open: !aside.hidden, at: aside.dataset.sheet || null, role: aside.getAttribute('role'),
          named: aside.getAttribute('aria-label'), modal: aside.getAttribute('aria-modal'),
          visible: !aside.hidden && getComputedStyle(aside).visibility === 'visible',
          top: Math.round(box.top), bottom: Math.round(box.bottom), height: Math.round(box.height),
          left: Math.round(box.left), right: Math.round(box.right), barTop: Math.round(bar.top), barShown: !q('#bar').hidden,
          screen: innerHeight, client: document.documentElement.clientWidth,
          sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth,
          inside: aside.scrollWidth <= aside.clientWidth,
          button: Boolean(button && button.getClientRects().length), expanded: button && button.getAttribute('aria-expanded'),
          buttonTitle: button && button.title, controls: button && button.getAttribute('aria-controls'),
          buttonWord: button && button.querySelector('.bw') && button.querySelector('.bw').textContent,
          handle: handle && handle.getAttribute('aria-pressed'), handleNamed: handle && handle.getAttribute('aria-label'),
          close: q('#necks .ov-close') && q('#necks .ov-close').getAttribute('aria-label'),
          hide: Boolean(q('#necks .nk-hide')), rail: Boolean(q('#necks-toggle') && q('#necks-toggle').getClientRects().length),
          focus: active && (active.id === 'necks-open' ? active.id : active.getAttribute('aria-label') || active.textContent)};
})()"""
# Open at half the screen, or the whole, and there: neither sliding up nor growing (viewer.css) any more.
SETTLED = "document.getElementById('necks').getAnimations().length === 0"
HALF = "document.getElementById('necks').dataset.sheet === 'half' && " + SETTLED
CLOSED = "document.getElementById('necks').hidden && !document.getElementById('necks').dataset.sheet"


def sheet(b) -> dict:
    return b.js(SHEET)


def middle(b, selector: str) -> tuple[float, float]:
    box = b.js(f"""(() => {{ const e = document.querySelector({json.dumps(selector)});
      if (!e || !e.getClientRects().length) return null;
      const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()""")
    assert box, f"nothing shown is {selector}"
    return box[0], box[1]


def touch(b, selector: str) -> None:
    """A finger on the middle of the element ``selector`` finds, lifted at once."""
    tap_at(b, *middle(b, selector))


def open_sheet(b) -> None:
    touch(b, "#necks-open")
    assert b.wait(HALF)


# --- opening it, its handle, closing it --------------------------------------------------------------------------


def test_the_bars_neck_opens_the_overlay_as_a_sheet_over_half_the_screen(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG)) as b:
        closed = sheet(b)
        open_sheet(b)
        half = sheet(b)
        shown = seen(b)
        drag(b, 300, start=300)  # a finger on the song above it: the song scrolls, the sheet stays
        rest(b)
        scrolled = [b.js("scrollY"), sheet(b)]
    assert not closed["open"] and closed["button"] and closed["expanded"] == "false" and closed["controls"] == "necks"
    assert closed["buttonWord"] == "Instruments" and closed["buttonTitle"] == "Instruments" and not closed["rail"]
    assert half["open"] and half["visible"] and half["at"] == "half" and half["expanded"] == "true"
    # A dialog, not a modal one: the song stays within reach
    assert half["role"] == "dialog" and half["named"] == "Instruments" and half["modal"] is None
    assert half["barShown"] and half["bottom"] == half["barTop"]  # on the bar, which stays
    assert 0.45 * half["screen"] <= half["height"] <= 0.6 * half["screen"]  # about half the screen
    assert (half["left"], half["right"]) == (0, half["client"]) and not half["sideways"] and half["inside"]
    assert half["close"] == "Close" and not half["hide"]  # ✕, not the rail's Hide
    assert half["handle"] == "false" and half["handleNamed"] == "Full screen"
    assert shown["menus"] == [["Sheet for", "Guitar"], ["Showing", "Guitar"]] and shown["pane"] == "guitar"
    assert shown["necks"] == SHAPES
    assert half["focus"] == "Guitar"  # into it, on what Showing shows
    assert scrolled[0] > 100 and scrolled[1]["at"] == "half"


def test_close_and_escape_close_it_and_the_focus_goes_back_to_the_button(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.js("document.getElementById('necks-open').focus()")
        b.press("Enter")
        assert b.wait(HALF)
        opened_by_key = sheet(b)
        b.click("#necks .ov-close")
        assert b.wait(CLOSED)
        closed = sheet(b)
        open_sheet(b)
        b.press("Escape")
        assert b.wait(CLOSED)
        escaped = sheet(b)
        open_sheet(b)
        touch(b, "#necks-open")  # the button again: closed
        assert b.wait(CLOSED)
        again = sheet(b)
    assert opened_by_key["focus"] == "Guitar" and opened_by_key["expanded"] == "true"
    assert closed["focus"] == "necks-open" and closed["expanded"] == "false" and closed["role"] is None
    assert escaped["focus"] == "necks-open" and escaped["expanded"] == "false"
    assert again["focus"] == "necks-open"


# --- its handle dragged (the owner's ask of 2026-12-04) ---------------------------------------------------------------


# --- what it holds -----------------------------------------------------------------------------------------------


# --- beside the song -----------------------------------------------------------------------------------------------


# --- the bar and the sheet at a phone's widths --------------------------------------------------------------------


# --- from 1200 px: the rail, as it was -----------------------------------------------------------------------------
