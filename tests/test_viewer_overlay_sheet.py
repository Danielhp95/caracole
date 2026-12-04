"""The overlay on a phone (overlay.js): below 1200 px, where there is no rail, the bar's neck button slides it up from
the bar as a sheet over about half the screen, the song readable and scrollable above it; the sheet's handle takes it
to the whole screen and back, and ✕ or Escape closes it, the focus back on the button. It holds what the rail holds
(test_viewer_overlay.py): its two menus, Sheet for and Showing, the instrument's pane, the circle, the key on the harp
chosen, each chord's card and the slim bar, and on a harmonica tab's page the page's harp both ways. A dialog that is
not modal: the song stays within reach. Each page opens with it closed. From 1200 px nothing of it shows."""

from __future__ import annotations

import json
import time

import pytest
from helpers.browser import CHROMIUM_MARKS
from helpers.targets import small_targets
from helpers.viewer_pages import drag, key, rest, show, tap_at, viewer as open_viewer, written

from caracole.viewer.book import BookSong, build_songbook

from test_viewer_harptab_browser import bar_harp, opened, with_sheet
from test_viewer_necks import contrast, to_song
from test_viewer_overlay import IN_C, ROWS, SHAPES, SLID_IN, SONG, draw_above_blow, seen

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
FULL = "document.getElementById('necks').dataset.sheet === 'full' && " + SETTLED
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


def to_harmonica(b) -> None:
    show(b, "harmonica")


def harp(b, name: str) -> None:
    """The harp ``name`` ("D") tapped on the circle, with a finger."""
    touch(b, f"#necks .hw-harp[aria-label^='{name} harp,'] .hw-dot")
    assert b.wait(f"document.querySelector('#necks .hw-name').textContent === '{name} harp'")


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
    assert shown["menus"] == ["Sheet for: Guitar ▾", "Showing: Guitar ▾"] and shown["pane"] == "guitar"
    assert shown["necks"] == SHAPES
    assert half["focus"] == "Showing"  # into it, on its menu
    assert scrolled[0] > 100 and scrolled[1]["at"] == "half"


def test_its_handle_takes_it_to_the_whole_screen_and_back(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG)) as b:
        open_sheet(b)
        touch(b, "#necks .ov-grip")
        assert b.wait(FULL)
        full = sheet(b)
        # The handle reaches across the sheet's head, between its menus and ✕
        x, y = b.js("""(() => { const all = document.querySelectorAll('#necks .ov-menu');
          const tabs = all[all.length - 1].getBoundingClientRect();
          const close = document.querySelector('#necks .ov-close').getBoundingClientRect();
          return [(tabs.right + close.left) / 2, tabs.top + tabs.height / 2]; })()""")
        gap = b.js(f"document.elementFromPoint({x}, {y}).closest('.ov-handle') !== null")
        tap_at(b, x, y)
        assert b.wait(HALF)
        half = sheet(b)
        b.js("document.querySelector('#necks .ov-handle').focus()")
        b.press("Enter")  # a toggle button, from the keyboard too
        assert b.wait(FULL)
        keyed = sheet(b)
    assert full["open"] and full["handle"] == "true" and full["top"] <= 40 and full["bottom"] == full["barTop"]
    assert full["focus"] != "necks-open"  # the focus stays in the sheet
    assert gap and half["handle"] == "false" and half["top"] > 0.35 * half["screen"]
    assert keyed["handle"] == "true" and keyed["focus"] == "Full screen"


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
    assert opened_by_key["focus"] == "Showing" and opened_by_key["expanded"] == "true"
    assert closed["focus"] == "necks-open" and closed["expanded"] == "false" and closed["role"] is None
    assert escaped["focus"] == "necks-open" and escaped["expanded"] == "false"
    assert again["focus"] == "necks-open"


# --- its handle dragged (the owner's ask of 2026-12-04) ---------------------------------------------------------------

# What a drag changes: the sheet's height and state, the song's scroll, any text selected.
DRAGGED = """(() => { const aside = document.getElementById('necks');
  return {height: Math.round(aside.getBoundingClientRect().height), at: aside.dataset.sheet || null, open: !aside.hidden,
          scrolled: scrollY, selected: String(getSelection())}; })()"""


class Finger:
    """A finger put down on the sheet's handle, on its grip, its touches stamped with the time they say
    (``timestamp``: DevTools' seconds), so that how fast it moves is the test's, however slowly a loaded machine
    passes them on; each sent a little after the one before, in order."""

    def __init__(self, b):
        self.b, self.at = b, time.time()
        self.x, self.y = middle(b, "#necks .ov-grip")
        self._send("touchStart", [{"x": self.x, "y": self.y}])

    def _send(self, kind: str, points: list) -> None:
        self.b.send("Input.dispatchTouchEvent", type=kind, touchPoints=points, timestamp=self.at)
        time.sleep(0.01)

    def move(self, dy: float, steps: int = 10, apart: float = 0.03) -> None:
        """Moved ``dy`` px (more than 0: down) in ``steps``, ``apart`` s apart."""
        start = self.y
        for i in range(1, steps + 1):
            self.at += apart
            self.y = start + dy * i / steps
            self._send("touchMove", [{"x": self.x, "y": self.y}])

    def lift(self, hold: float = 0.15) -> None:
        """Held still ``hold`` s, then lifted."""
        self.at += hold
        self._send("touchEnd", [])


def pull(b, dy: float) -> None:
    """The handle dragged ``dy`` px at a walk, held still and let go."""
    finger = Finger(b)
    finger.move(dy)
    finger.lift()


def flick(b, dy: float) -> None:
    """The handle flicked ``dy`` px: three moves 12 ms apart, let go 10 ms after the last."""
    finger = Finger(b)
    finger.move(dy, steps=3, apart=0.012)
    finger.lift(hold=0.01)


def test_the_handle_dragged_the_sheet_follows_the_finger_and_settles_at_the_nearer_height(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG)) as b:
        open_sheet(b)
        b.js("scrollTo(0, 300)")
        assert b.wait("scrollY === 300")
        half = b.js(DRAGGED)
        grab = b.js("(() => { const r = document.querySelector('#necks .ov-handle').getBoundingClientRect(),"
                    " s = document.getElementById('necks').getBoundingClientRect();"
                    " return [r.height, Math.round(r.width) === Math.round(s.width) - 2,"
                    " getComputedStyle(document.querySelector('#necks .ov-handle')).touchAction]; })()")
        finger = Finger(b)
        finger.move(-100)
        mid = b.js(DRAGGED)
        finger.lift()
        assert b.wait(HALF)
        back = b.js(DRAGGED)
        pull(b, -250)  # past the middle of half and whole
        assert b.wait(FULL)
        whole = b.js(DRAGGED)
        pull(b, 250)  # back below the middle
        assert b.wait(HALF)
        halved = b.js(DRAGGED)
        touch(b, "#necks .ov-grip")  # a tap still takes it to the whole screen
        assert b.wait(FULL)
        tapped = b.js(DRAGGED)
        b.js("document.querySelector('#necks .ov-handle').focus()")
        b.press("Enter")  # and Enter back
        assert b.wait(HALF)
        key(b, " ", 32)  # and Space
        assert b.wait(FULL)
    assert grab[0] >= 44 and grab[1] and grab[2] == "none"  # the head's whole strip, a thumb's tall
    assert abs(mid["height"] - (half["height"] + 100)) <= 3 and mid["at"] == "half"  # its top under the finger
    assert back["height"] == half["height"]
    assert whole["at"] == "full" and whole["height"] > half["height"] + 200
    assert halved["height"] == half["height"] and tapped["at"] == "full"
    for state in (half, mid, back, whole, halved, tapped):
        assert state["scrolled"] == 300 and state["selected"] == ""  # the song behind never scrolls, nothing selected


def test_dragged_well_below_half_or_flicked_down_it_closes_and_flicked_up_it_goes_whole(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG)) as b:
        open_sheet(b)
        height = b.js(DRAGGED)["height"]
        pull(b, height * 0.2)  # a little below half: back to half
        assert b.wait(HALF)
        little = b.js(DRAGGED)
        pull(b, height * 0.4)  # a third of the half height or more: closed, as ✕ does
        assert b.wait(CLOSED)
        dropped = sheet(b)
        open_sheet(b)
        flick(b, 60)
        assert b.wait(CLOSED)
        flicked = sheet(b)
        open_sheet(b)
        flick(b, -60)
        assert b.wait(FULL)
        up = sheet(b)
    assert little["height"] == height and little["open"]
    assert not dropped["open"] and dropped["expanded"] == "false" and dropped["role"] is None
    assert not flicked["open"] and flicked["expanded"] == "false"
    assert up["at"] == "full" and up["handle"] == "true"


def test_with_reduced_motion_a_drag_settles_with_no_animation(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG)) as b:
        b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        open_sheet(b)
        pull(b, -250)
        at_once = b.js("[document.getElementById('necks').dataset.sheet,"
                       " document.getElementById('necks').getAnimations().length]")
    assert at_once == ["full", 0]


def test_on_a_harmonica_tabs_page_the_sheet_is_dragged_too(tmp_path):
    with opened(tmp_path, with_sheet(tmp_path)) as b:
        open_sheet(b)
        pull(b, -250)
        assert b.wait(FULL)
        pull(b, 250)
        assert b.wait(HALF)
        flick(b, 60)
        assert b.wait(CLOSED)


def test_each_page_opens_with_the_sheet_closed_and_it_opens_at_half(tmp_path):
    url = written(tmp_path, SONG)
    with open_viewer(tmp_path, url) as b:
        open_sheet(b)
        touch(b, "#necks .ov-grip")
        assert b.wait(FULL)
        touch(b, "#necks .ov-close")
        assert b.wait(CLOSED)
        open_sheet(b)  # half again
        reopened = sheet(b)
        b.js("window.before = true")
        b.send("Page.reload")
        assert b.wait("!window.before && document.documentElement.dataset.ready === '1'")
        reloaded = sheet(b)
    assert reopened["at"] == "half" and not reloaded["open"] and reloaded["expanded"] == "false"


# --- what it holds -----------------------------------------------------------------------------------------------


def test_on_a_sheet_guitar_comes_first_and_a_harp_tapped_on_the_circle_is_the_one_the_cards_are_on(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        open_sheet(b)
        to_harmonica(b)
        first = seen(b)
        harp(b, "D")
        d = seen(b)
        b.js("document.getElementById('necks').scrollTop = 600")
        assert b.wait("document.querySelector('#necks .ov-slim').classList.contains('on')")
        assert b.wait(SLID_IN)
        slim = seen(b)
        touch(b, "#necks .ov-change")
        assert b.wait("document.getElementById('necks').scrollTop === 0")
        top = seen(b)
    assert first["menus"] == ["Sheet for: Guitar ▾", "Showing: Harmonica ▾"] and first["pane"] == "harmonica"
    assert first["centre"] == "Bm"
    assert first["chosen"] == ["A harp, 3rd position, dorian"] and first["plays"] == "Plays Bm, A and E."
    assert d["name"] == "D harp" and d["card"] == "Bm on a D harp4th position, aeolian"
    assert [c["name"] for c in d["chords"]] == ["Bm", "F#7", "A", "E", "G", "D", "Em", "F#"]
    assert slim["slim"]["on"] and slim["slim"]["text"] == "D harp · 4th, aeolian" and -1 <= slim["slim"]["below"] <= 1
    assert not top["slim"]["on"]


def test_the_sheets_head_holds_the_two_menus_on_one_line(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), width=360, height=800) as b:
        open_sheet(b)
        to_harmonica(b)
        menus = seen(b)["menus"]
        boxes = b.js("""[...document.querySelectorAll('#necks .ov-menu')].map((m) => {
          const r = m.getBoundingClientRect(); return [Math.round(r.top), r.height]; })""")
    assert menus == ["Sheet for: Guitar ▾", "Showing: Harmonica ▾"]
    assert len(boxes) == 2 and boxes[0][0] == boxes[1][0] and min(h for _, h in boxes) >= 44, boxes


def test_on_a_phone_each_harp_has_its_draw_row_above_the_holes_and_its_blow_row_below(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        open_sheet(b)
        to_harmonica(b)
        harp(b, "D")
        charts = b.js(ROWS)
    assert len(charts) == 1 + 8
    draw_above_blow(charts)


def test_on_a_harmonica_tabs_page_harmonica_comes_first_and_the_bars_harp_is_the_circles_both_ways(tmp_path):
    with opened(tmp_path, with_sheet(tmp_path)) as b:
        closed = sheet(b)
        open_sheet(b)
        first = [seen(b), sheet(b), b.js("[...document.getElementById('necks-showing').options].map((o) => o.textContent)")]
        harp(b, "A")
        tapped = [bar_harp(b), seen(b)]
        touch(b, "#h-up")
        assert b.wait("document.querySelector('#necks .hw-name').textContent === 'Bb harp'")
        stepped = [bar_harp(b), seen(b)]
        show(b, "guitar")
        guitar = seen(b)
        b.press("Escape")
        assert b.wait(CLOSED)
        escaped = sheet(b)
    assert closed["button"] and not closed["open"] and not closed["rail"]
    assert first[0]["menus"] == ["Showing: Harmonica ▾"] and first[2] == ["Harmonica", "Guitar"]
    assert first[0]["name"] == "D harp" and first[0]["pane"] == "harmonica"
    assert first[0]["tag"] == "the tab's" and first[1]["focus"] == "Showing" and first[1]["role"] == "dialog"
    assert tapped[0] == "A harp" and tapped[1]["chosen"] == ["A harp, 3rd position, dorian"]
    assert stepped[0] == "Bb harp" and stepped[1]["chosen"] == ["Bb harp, 8th position"]
    assert guitar["necks"] == SHAPES
    assert escaped["focus"] == "necks-open" and escaped["expanded"] == "false"


def test_a_songbook_song_has_the_sheet_and_the_next_song_opens_with_it_closed(tmp_path):
    page = tmp_path / "_songbooks" / "Book" / "songbook.html"
    page.parent.mkdir(parents=True)
    page.write_text(build_songbook("Book", [BookSong("Synthetic Song", "Placeholder Band", cho=SONG, key="Am",
                                                     key_source="tab"),
                                            BookSong("In C", "Placeholder Band", cho=IN_C, key="C")]), encoding="utf-8")
    with open_viewer(tmp_path, page.as_uri() + "#song-1") as b:
        open_sheet(b)
        first = seen(b)
        to_harmonica(b)
        harmonicas = seen(b)
        b.js("document.querySelector('#necks .ov-close').focus()")
        key(b, "ArrowRight", 39)  # the songbook's arrows go nowhere from the sheet
        stayed = b.js("location.hash")
        to_song(b, 2)
        second = sheet(b)
        open_sheet(b)
        next_one = seen(b)
    assert first["menus"][1] == "Showing: Guitar ▾" and first["necks"] == SHAPES
    assert harmonicas["centre"] == "Bm" and harmonicas["name"] == "A harp"
    assert stayed.startswith("#song-1")
    assert second["button"] and not second["open"]
    assert next_one["pane"] == "guitar" and next_one["necks"] == ["C", "G", "Am", "F"]


# --- beside the song -----------------------------------------------------------------------------------------------


def test_with_the_half_sheet_open_the_song_scrolls_by_itself_above_it_and_ends_above_it(tmp_path):
    ends = """(() => { const lines = [...document.querySelectorAll('#sheet .l')], last = lines[lines.length - 1];
      return last.getBoundingClientRect().bottom <= document.getElementById('necks').getBoundingClientRect().top; })()"""
    with open_viewer(tmp_path, written(tmp_path, LONG)) as b:
        open_sheet(b)
        touch(b, "#necks .ov-grip")
        assert b.wait(FULL)
        touch(b, "#scroll")  # Scroll keeps the sheet, at half, for the song to show above it
        assert b.wait("!document.getElementById('pill').hidden")
        running = [sheet(b), b.js("""(() => { const p = document.getElementById('pill').getBoundingClientRect();
          return p.bottom <= document.getElementById('necks').getBoundingClientRect().top && p.top >= 0; })()""")]
        b.js("document.getElementById('pill-end').click()")
        b.js("scrollTo(0, document.documentElement.scrollHeight)")
        assert b.wait(ends)
    assert running[0]["at"] == "half" and running[0]["barShown"] and running[0]["bottom"] == running[0]["barTop"]
    assert running[1]  # the pill rides above the sheet


def test_on_a_phone_the_settings_take_the_sheets_place(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        open_sheet(b)
        touch(b, "#more")
        assert b.wait("!document.getElementById('panel').hidden")
        assert b.wait(CLOSED)
        instead = sheet(b)
        b.press("Escape")
        assert b.wait("document.getElementById('panel').hidden")
        after = sheet(b)
    assert not instead["open"] and instead["expanded"] == "false"  # one layer at a time, as the settings and the card
    assert not after["open"] and after["at"] is None  # closed for good: it doesn't come back as they close
    assert after["focus"] == "More"  # on ⋯, which opened them, named by its word


# --- the bar and the sheet at a phone's widths --------------------------------------------------------------------

BAR = """(() => {
  const bar = document.getElementById('bar').getBoundingClientRect();
  const shown = [...document.querySelectorAll('#bar button')].filter((e) => e.getClientRects().length);
  const boxes = shown.map((e) => e.getBoundingClientRect());
  return {ids: shown.map((e) => e.id), smallest: Math.min(...boxes.map((r) => Math.min(r.width, r.height))),
          row: boxes.every((r, i) => r.left >= bar.left && r.right <= bar.right && r.top >= bar.top
            && r.bottom <= bar.bottom && (i === 0 || r.left >= boxes[i - 1].right - 0.5))};
})()"""
SMALL = small_targets(":not(#necks *):not(#bar *)")  # the sheet's controls and the bar's


@pytest.mark.parametrize("width", [320, 360, 390])
def test_nothing_overflows_and_every_target_is_a_thumbs_on_a_sheet(tmp_path, width):
    with open_viewer(tmp_path, written(tmp_path, SONG), width=width, height=740) as b:
        bar = b.js(BAR)
        open_sheet(b)
        guitar = [sheet(b), b.js(SMALL)]
        to_harmonica(b)
        harmonica = [sheet(b), b.js(SMALL)]
        show(b, "harmony")
        harmony = [sheet(b), b.js(SMALL)]
        touch(b, "#necks .ov-grip")
        assert b.wait(FULL)
        full = sheet(b)
    # On a phone the neck after the key, in the guitar's place: the strip is ⋯'s All chord shapes
    assert bar["ids"] == ["t-down", "key-now", "t-up", "necks-open", "scroll", "more"], (width, bar)
    assert bar["smallest"] >= 44 and bar["row"], (width, bar)
    for now, small in (guitar, harmonica, harmony):
        assert not now["sideways"] and now["inside"] and small == [], (width, now, small)
    assert not full["sideways"] and full["inside"]


@pytest.mark.parametrize("width", [320, 360, 390])
def test_nothing_overflows_on_a_harmonica_tabs_page(tmp_path, width):
    with opened(tmp_path, with_sheet(tmp_path), width=width, height=740) as b:
        bar = b.js(BAR)
        name = b.js("""(() => { const k = document.getElementById('harp-name'), text = document.createRange();
          text.selectNodeContents(k); return text.getBoundingClientRect().width <= k.getBoundingClientRect().width; })()""")
        for _ in range(6):  # from the D harp up to the Ab, the longest name
            touch(b, "#h-up")
        assert b.wait("document.getElementById('harp-name').textContent === 'Ab harp'")
        longest = b.js("""(() => { const k = document.getElementById('harp-name'), text = document.createRange();
          text.selectNodeContents(k); return [k.textContent,
            text.getBoundingClientRect().width <= k.getBoundingClientRect().width]; })()""")
        open_sheet(b)
        harmonica = [sheet(b), b.js(SMALL)]
        show(b, "guitar")
        guitar = [sheet(b), b.js(SMALL)]
    assert bar["ids"] == ["h-down", "h-up", "necks-open", "notes", "scroll", "more"], (width, bar)
    assert bar["smallest"] >= 44 and bar["row"], (width, bar)
    assert name and longest == ["Ab harp", True], width  # the harp's name whole, a little smaller where it must be
    for now, small in (harmonica, guitar):
        assert not now["sideways"] and now["inside"] and small == [], (width, now, small)


def test_the_sheet_in_dark_mode_keeps_its_contrast(tmp_path):
    colours = """(() => { const aside = document.getElementById('necks'), css = (el) => getComputedStyle(el);
      return {background: css(aside).backgroundColor, grip: css(aside.querySelector('.ov-grip')).backgroundColor,
              close: css(aside.querySelector('.ov-close')).color,
              text: [...aside.querySelectorAll('.hw-name, .hw-pos, .hw-plays, .hk-name, .hc-run')].map((el) => css(el).color)};
    })()"""
    schemes = {}
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        open_sheet(b)
        to_harmonica(b)
        for scheme in ("light", "dark"):
            b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
            assert b.wait(f"matchMedia('(prefers-color-scheme: {scheme})').matches")
            schemes[scheme] = b.js(colours)
    for scheme, now in schemes.items():
        assert contrast(now["grip"], now["background"]) >= 3, scheme  # the handle, told apart from the sheet
        assert contrast(now["close"], now["background"]) >= 4.5, scheme
        assert now["text"] and min(contrast(c, now["background"]) for c in now["text"]) >= 4.5, scheme


# --- from 1200 px: the rail, as it was -----------------------------------------------------------------------------


def test_from_1200_px_there_is_no_sheet_and_no_neck_button(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), width=1400, height=1000, mobile=False) as b:
        wide = sheet(b)
    assert not wide["button"] and wide["rail"] and wide["open"] and wide["at"] is None
    assert wide["role"] is None and wide["named"] == "Instruments" and wide["hide"] and wide["close"] is None


def test_the_window_widened_past_1200_px_with_the_sheet_open_gives_its_place_to_the_rail(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), width=1100, height=900, mobile=False) as b:
        b.click("#necks-open")
        assert b.wait(HALF)
        show(b, "harmonica")
        narrow = sheet(b)
        b.send("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
        assert b.wait("!document.getElementById('necks').dataset.sheet && !document.getElementById('necks').hidden")
        wide = [sheet(b), seen(b)]
        b.send("Emulation.setDeviceMetricsOverride", width=1100, height=900, deviceScaleFactor=1, mobile=False)
        assert b.wait("document.getElementById('necks').hidden")
        back = sheet(b)
    assert narrow["at"] == "half" and narrow["focus"] == "Showing"
    # The rail, on the pane the sheet showed, the focus still on its menu
    assert wide[0]["role"] is None and wide[0]["named"] == "Instruments" and wide[0]["hide"]
    assert wide[1]["pane"] == "harmonica" and wide[0]["focus"] == "Showing"
    assert not back["open"] and back["expanded"] == "false" and back["button"]  # it never opens by itself


def _long_harmonica_tab(tmp_path) -> str:
    """A harmonica tab's page long enough to scroll, beside a sheet."""
    from pathlib import Path

    from caracole.viewer.harptab_page import build_harmonica_viewer

    tab = (Path(__file__).parent / "fixtures" / "harptabs" / "tabs" / "124_heart-of-gold.txt").read_text("utf-8")
    tab += "\n" + "\n".join(tab.splitlines()[:8] * 12)
    folder = tmp_path / "Artist" / "Title"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "harmonica-1.txt").write_text(tab, encoding="utf-8")
    (folder / "harmonica-1.html").write_text(build_harmonica_viewer(
        tab, title="Title", artist="Artist", tab_file="harmonica-1.txt", page_key="G", cho=LONG, back="sheet.html"),
        encoding="utf-8")
    return (folder / "harmonica-1.html").as_uri()


@pytest.mark.parametrize("kind", ["sheet", "harmonica"])
def test_the_pills_play_takes_the_whole_screen_sheet_back_to_half_as_the_bars_does(tmp_path, kind):
    """Paused under the sheet over the whole screen, the pill's ▶ (riding over the sheet's foot) starts the song moving
    again: the sheet goes back to half, the song moving above it, as the bar's Scroll leaves it; never out of sight."""
    import time

    pill = "document.getElementById('pill').dataset.state"
    page = open_viewer(tmp_path, written(tmp_path, LONG)) if kind == "sheet" \
        else opened(tmp_path, _long_harmonica_tab(tmp_path))
    with page as b:
        touch(b, "#scroll")
        assert b.wait(pill + " === 'counting'")
        touch(b, "#go")  # at once
        assert b.wait(pill + " === 'running'")
        tap_at(b, 195, 300)  # a finger on the page: paused, the bar back
        assert b.wait(pill + " === 'paused'")
        open_sheet(b)
        touch(b, "#necks .ov-grip")  # the whole screen
        assert b.wait(FULL)
        touch(b, "#go")  # the pill's ▶
        assert b.wait(pill + " === 'counting'")
        assert b.wait(HALF)
        touch(b, "#go")  # at once
        assert b.wait(pill + " === 'running'", timeout=5)
        time.sleep(0.3)
        assert sheet(b)["at"] == "half"
