"""caracole.viewer: scrolling by itself (viewer.js), steered from a pill while it runs.

The tests that watch it scroll run in a Chromium of their own on real time (helpers/browser.py's
``Browser``): a page loaded on virtual time draws no frames, and the scroll moves on each frame.
"""

from __future__ import annotations

import http.server
import json
import re
import threading
import time
from html import unescape
from pathlib import Path

import pytest

from helpers import browser
from helpers import viewer_pages as pages
from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import key, tap

from caracole.viewer import build_viewer, viewer_csp

LONG = "{title: Long Song}\n{artist: Synthetic}\n" + "".join(
    f"[G]Synthetic line [D]number {n} [Em]made up to [C]scroll by\n" for n in range(160))

# What the pill shows: whether it and the bar are there, what its first button says and
# shows (the countdown's ring and number, ❚❚ or ▶), the speed, and where the page is.
LOOK = """(() => {
  const q = (s) => document.querySelector(s);
  const shown = (el) => Boolean(el) && el.getClientRects().length > 0;
  const go = q("#go");
  return {pill: shown(q("#pill")), bar: shown(q("#bar")), go: go.getAttribute("aria-label"),
          icons: [...go.children].filter(shown).map((el) => el.getAttribute("class")),
          tick: q("#tick").textContent, speed: q("#pill-speed").textContent,
          y: Math.round(scrollY), hash: location.hash, focus: document.activeElement ? document.activeElement.id : "",
          status: q("#scroll-status").textContent, inert: q("#pill").inert};
})()"""

# Every scrollTo the page makes, with when; scrollBy calls too, which it should never make.
RECORD = """(() => {
  window.moves = [];
  window.bys = [];
  const to = window.scrollTo.bind(window), by = window.scrollBy.bind(window);
  window.scrollTo = (x, y) => { moves.push([performance.now(), y]); to(x, y); };
  window.scrollBy = (x, y) => { bys.push(y); by(x, y); };
})()"""


def written(tmp_path: Path, cho: str = LONG, name: str = "Title") -> str:
    return pages.written(tmp_path, cho, name)


def viewer(tmp_path: Path, url: str | None = None, **options):
    """The viewer at ``url`` (a long sheet's, by default) in a Chromium of its own, once its script ran."""
    return pages.viewer(tmp_path, url or written(tmp_path), **options)


def look(b: Browser) -> dict:
    return b.js(LOOK)


def start_now(b: Browser) -> None:
    """Start from the bar, then press again: no countdown."""
    b.click("#scroll")
    b.click("#go")
    assert look(b)["go"] == "Pause"


def moved_since(b: Browser, y: int, wait: float = 0.5) -> bool:
    """Whether the page scrolls on past ``y`` within ``wait`` seconds."""
    return b.wait(f"Math.round(scrollY) > {int(y)}", wait)


# --- the page as written ---------------------------------------------------------------------------


# --- what the page keeps ---------------------------------------------------------------------------


def run_in_page(html: str, tmp_path: Path, body: str, fragment: str = "") -> object:
    """What ``body`` (JavaScript run once the page's own script ran) sets ``out`` to, in Chromium."""
    script = ("<script>\nwindow.addEventListener(\"load\", () => {\n"
              "const q = (s) => document.querySelector(s);\nlet out;\n" + body
              + "\ndocument.body.dataset.result = JSON.stringify(out);\n});\n</script>\n")
    html = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n', "", html)
    page = tmp_path / "Artist" / "Title" / "sheet.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(html.replace("</body>", script + "</body>"), encoding="utf-8")
    dom = browser.dump_dom(page.as_uri() + fragment, (390, 844))
    found = re.search(r'data-result="([^"]*)"', dom)
    assert found, "the harness didn't run"
    return json.loads(unescape(found.group(1)))


@in_chromium
def test_the_address_and_the_browser_keep_the_scroll_speed(tmp_path):
    # Like t, mode, capo and fs: in the address (speed=) where the page has no storage, and in
    # the browser's storage for each song where it has some.
    hashes, kept = run_in_page(build_viewer(LONG), tmp_path, """
      const seen = [location.hash];
      q("#scroll").click();
      q("#pill-faster").click();
      q("#pill-faster").click();
      q("#pill-end").click();
      seen.push(location.hash, q("#pill-speed").textContent);
      q("#bigger").click();
      seen.push(location.hash);
      const saved = JSON.parse(localStorage.getItem("caracole-viewer:" + location.pathname));
      out = [seen, [saved.speed, saved.fs]];
    """)
    assert hashes == ["", "#speed=8", "8", "#speed=8&fs=20"]
    assert kept == [8, 20]

    read = run_in_page(build_viewer(LONG), tmp_path, """
      out = [q("#pill-speed").textContent, location.hash];
    """, "#t=1&speed=11")
    assert read == ["11", "#t=1&speed=11"]

    # Nothing the page can't do: a speed out of range is the page's own.
    for fragment in ("#speed=0", "#speed=31", "#speed=fast"):
        odd = run_in_page(build_viewer(LONG), tmp_path, 'out = [q("#pill-speed").textContent, location.hash];', fragment)
        assert odd == ["6", ""], fragment


@in_chromium
def test_served_in_a_sandbox_a_reload_keeps_the_speed(tmp_path):
    page = build_viewer(LONG).encode("utf-8")

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", viewer_csp(page))
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        dom = browser.dump_dom(f"http://127.0.0.1:{server.server_port}/Artist/Title/sheet.html#fs=22&speed=9",
                               (390, 844))
    finally:
        server.shutdown()
        server.server_close()
    assert 'data-ready="1"' in dom  # its script ran, with no storage
    assert '<output id="pill-speed">9</output>' in dom
    assert re.search(r'<html[^>]*style="--fs: 22px;"', dom)  # and the text size beside it


# --- scrolling, in real time -------------------------------------------------------------------------


# What the pill shows, taken by the page itself as a press of ``#scroll`` or ``#go`` is handled (``window.seen``: its
# time, ``at``, and LOOK's view a timer due at once takes) and 1.2 s after it by the page's clock (``window.later``):
# timers run in the order they are due, so this one runs after the countdown's first tick and before its second,
# however late a busy machine runs either, and nothing it sees depends on when the test gets to read it.
PRESSES = """(() => {
  window.seen = [];
  window.addEventListener("click", (e) => {
    if (!e.target.closest || !e.target.closest("#scroll, #go")) return;
    const at = performance.now();
    window.pressed = at;
    setTimeout(() => { window.seen.push(Object.assign({at}, LOOK)); });
    if (window.later === undefined) setTimeout(() => { window.later = LOOK; }, 1200);
  }, true);
})()""".replace("LOOK", LOOK)


@in_chromium
def test_it_starts_three_seconds_after_start_or_at_once_when_pressed_again(tmp_path):
    with viewer(tmp_path) as b:
        b.js(RECORD)
        b.js(PRESSES)
        b.click("#scroll")
        ring = b.js("getComputedStyle(document.querySelector('#go .ring .arc')).animationName")
        # The arc drawn in the button's own colour, as the number and the track are.
        colours = b.js("""['#go', '#go .ring .arc', '#go .ring .track']
          .map((s) => getComputedStyle(document.querySelector(s))).map((c, i) => i ? c.stroke : c.color)""")
        assert b.wait("window.later !== undefined", 10)
        assert b.wait("document.querySelector('#go').getAttribute('aria-label') === 'Pause'", 10)
        assert b.wait("moves.length > 0", 10)
        counting, later = b.js("window.seen[0]"), b.js("window.later")
        first = b.js("moves[0][0]")
        running = look(b)

        b.click("#pill-end")
        b.js("moves.length = 0")
        b.click("#scroll")
        b.click("#go")  # pressed again: no waiting
        assert b.wait("window.seen.length === 3 && moves.length > 0", 10)
        again = b.js("window.seen[2]")

    # The pill takes the bar's place, counting down on its first button: press it again to start at once. Pressed by
    # the mouse, Scroll leaves the focus where it was (pressed from the keyboard, the pill's ▶ takes it:
    # test_the_pill_answers_the_keyboard).
    assert counting["pill"] and not counting["bar"] and counting["focus"] == ""
    assert counting["go"] == "Start" and counting["tick"] == "3" and counting["icons"] == ["ring", "tick"]
    assert counting["status"] == "Scrolling in 3 s" and counting["y"] == 0
    assert ring == "drain"  # the ring empties as the seconds pass
    assert colours[1] == colours[2] == colours[0]
    assert later["tick"] == "2" and later["y"] == 0
    assert first - counting["at"] >= 2900  # not before its three seconds
    assert running["icons"] == ["i-pause"] and running["status"] == "Scrolling"
    # Pressed again, it runs as the press is handled: no countdown, and the page moves on its next frames.
    assert again["go"] == "Pause" and again["tick"] == "" and again["status"] == "Scrolling"


@in_chromium
def test_the_pill_steers_the_scroll_without_stopping_it(tmp_path):
    with viewer(tmp_path, width=1280, height=800, mobile=False) as b:
        start_now(b)
        time.sleep(0.3)
        for button in ("#pill-faster", "#pill-faster", "#pill-faster", "#pill-slower"):
            b.click(button)
        faster = look(b)
        assert moved_since(b, faster["y"])  # still scrolling

        b.click("#go")
        paused = look(b)
        time.sleep(0.4)
        still = look(b)["y"]
        b.click("#go")
        resumed = look(b)
        b.click("#go")
        assert moved_since(b, look(b)["y"])

        # A chord's card pauses the scroll, and the pill stays within reach beside it.
        b.js("""[...document.querySelectorAll('#sheet .c')].find((c) => c.getBoundingClientRect().top > 100).click()""")
        card = look(b)
        b.press("Escape")
        after_card = look(b)

        b.click("#pill-end")
        ended = look(b)
        ended_on_chord = b.js("document.activeElement.matches('#sheet .c')")
        time.sleep(0.3)
        ended_still = look(b)["y"] == ended["y"]
        b.leave("location.reload()")  # the page loaded again, not the one before it
        assert b.wait("document.documentElement.dataset.ready === '1'")
        reloaded = look(b)

    assert faster["go"] == "Pause" and faster["speed"] == "8"
    assert faster["hash"] == "#speed=8"
    assert paused["go"] == "Resume" and paused["icons"] == ["i-play"] and paused["pill"]
    assert paused["status"] == "Paused" and still == paused["y"]
    assert resumed["go"] == "Start" and resumed["tick"] == "3"  # a countdown again, to get your hands back
    assert card["go"] == "Resume" and card["pill"] and not card["inert"]
    assert after_card["pill"] and not after_card["inert"] and after_card["go"] == "Resume"
    # × pressed by the mouse takes no focus (screen.js steer): it stays where it was, on the chord the card
    # closed back to; pressed from the keyboard, the focus goes to Scroll (test_the_pill_answers_the_keyboard).
    assert not ended["pill"] and ended["bar"] and ended_on_chord and ended_still
    assert ended["status"] == ""
    assert reloaded["speed"] == "8" and not reloaded["pill"]  # kept; it doesn't start by itself


@in_chromium
def test_a_touch_a_wheel_a_key_or_a_scroll_by_hand_pauses_and_keeps_the_pill(tmp_path):
    with viewer(tmp_path) as b:
        start_now(b)
        time.sleep(0.3)
        # the pill's own buttons steer it, a finger on them pauses nothing (its middle: what the song draws under the
        # pill's edge as it scrolls, a chord or not, is no matter here)
        x, y = b.js("(() => { const r = document.getElementById('pill-faster').getBoundingClientRect();"
                    " return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        b.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        b.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        steered = look(b)
        tap(b, "#sheet .w")
        touched = look(b)

        b.click("#go")
        b.click("#go")
        b.send("Input.dispatchMouseEvent", type="mouseWheel", x=195, y=400, deltaX=0, deltaY=120)
        wheeled = b.wait("document.querySelector('#go').getAttribute('aria-label') === 'Resume'", 2)

        b.click("#go")
        b.click("#go")
        key(b, "PageDown", 34)  # the browser's: its scroll by hand pauses it
        b.wait("document.querySelector('#go').getAttribute('aria-label') === 'Resume'", 2)
        keyed = look(b)

        b.click("#go")
        b.click("#go")
        b.js("window.scrollTo(0, scrollY + 300)")  # a scroll bar dragged, a search in the page
        by_hand = b.wait("document.querySelector('#go').getAttribute('aria-label') === 'Resume'", 2)

        b.click("#go")  # the countdown waits for no touch either
        tap(b, "#sheet .w")
        counting_touched = look(b)

    assert steered["go"] == "Pause" and steered["speed"] == "7"
    assert touched["go"] == "Resume" and touched["pill"] and touched["icons"] == ["i-play"]
    assert wheeled and keyed["go"] == "Resume" and by_hand
    assert counting_touched["go"] == "Resume" and counting_touched["tick"] == ""


# A song a laptop shows whole in two columns (1280 × 900, the rail of necks hidden): six verses of four lines, each
# line its own words, timed a line every 0.4 s.
COLUMN_LINES = [f"{a} {b} over the {c}" for a, b, c in zip(
    ("Amber", "Birch", "Cedar", "Dune", "Ember", "Fjord", "Grove", "Harbor", "Island", "Juniper", "Kelp", "Lagoon",
     "Meadow", "Nectar", "Orchard", "Pebble", "Quarry", "River", "Summit", "Tundra", "Upland", "Valley", "Willow",
     "Yarrow"),
    ("lanterns", "shadows", "whispers", "embers", "ribbons", "kettles", "pennies", "sparrows", "candles", "mittens",
     "pillows", "baskets", "fiddles", "anchors", "buttons", "marbles", "ladders", "saddles", "thimbles", "wagons",
     "barrels", "feathers", "goblets", "hammers"),
    ("harbor", "island", "meadow", "valley", "river", "summit", "orchard", "lagoon", "quarry", "tundra", "upland",
     "willow", "grove", "dune", "cedar", "birch", "amber", "ember", "fjord", "juniper", "kelp", "nectar", "pebble",
     "yarrow"))]
COLUMNS = "{title: Column Song}\n{artist: Synthetic}\n" + "".join(
    f"{{comment: Verse {n + 1}}}\n" + "".join(f"[G]{COLUMN_LINES[4 * n + m]} [D]now\n" for m in range(4))
    for n in range(6))
COLUMN_TIMED = [(0.4 * k, line + " now") for k, line in enumerate(COLUMN_LINES)]
LIT = "[...document.querySelectorAll('#sheet section.sec > p.l')].findIndex((l) => l.classList.contains('sung'))"
# Where the page is, what autoscroll says, how many of the sheet's lines are not wholly in the window, and the
# sheet's top beside the top of the room the controls leave it (layers.js toolbar.room(): from 1200 px the toolbar's
# height and the pill under it).
IN_VIEW = """(() => { const bar = document.getElementById('bar'), pill = document.getElementById('pill');
  const under = parseFloat(document.documentElement.style.getPropertyValue('--toolbar-bottom')) || 0;
  // from 1200 px the toolbar, an overlay asleep as it scrolls, keeps the song no room: its top at the window's
  const room = getComputedStyle(bar).position === 'sticky' ? 0
    : bar.getBoundingClientRect().height + Math.max(0, pill.getBoundingClientRect().bottom - under);
  const out = [...document.querySelectorAll('#sheet p, #sheet pre')].map((el) => el.getBoundingClientRect())
    .filter((r) => r.top < -1 || r.bottom > innerHeight + 1).length;
  return {y: scrollY, state: pill.dataset.state, status: document.getElementById('scroll-status').textContent, out,
          top: document.getElementById('sheet').getBoundingClientRect().top, room}; })()"""


# When the page heard the line lit last become the last timed one, and when autoscroll said it paused at the song's
# end: ``window.marks`` (``last``, ``end``), on the page's clock.
MARKS = """(() => {
  window.marks = {};
  const lines = [...document.querySelectorAll('#sheet section.sec > p.l')], status = document.getElementById('scroll-status');
  new MutationObserver(() => {
    if (marks.last === undefined && lines[lines.length - 1].classList.contains('sung')) marks.last = performance.now();
  }).observe(document.getElementById('sheet'), {subtree: true, attributes: true, attributeFilter: ['class']});
  new MutationObserver(() => {
    if (marks.end === undefined && status.textContent === 'Paused · end of song') marks.end = performance.now();
  }).observe(status, {childList: true, characterData: true, subtree: true});
})()"""


@in_chromium
@pytest.mark.parametrize("ending", ["grace", "empty-stamp"])
def test_in_columns_it_scrolls_no_further_than_brings_the_sheet_to_the_top_and_pauses_once_the_lyrics_end(
        tmp_path, ending):
    # A song in columns reads down one column and back up the next: a scroll to the page's end would carry the first
    # column's lines and the next one's first lines out of view. It goes as far as the key map's turn does (the
    # sheet's top at the top of the room the controls leave) and no further; the song is read in place there, the
    # lyrics' clock going on until it passes the last timed line, then it pauses as at the end of a song in one column.
    # The last timed line sung on a line of the sheet: a grace after it, the gaps' median, 3 s at least; LRCLIB's empty
    # stamp at the end of a song's lyrics (sung nowhere): its time.
    timed = COLUMN_TIMED + ([(10.0, "")] if ending == "empty-stamp" else [])
    url = pages.written(tmp_path, COLUMNS, "Title", timed=timed) + "#speed=30&necks=0"
    with viewer(tmp_path, url, width=1280, height=820, mobile=False) as b:  # the song in two columns, just
        assert b.js("document.documentElement.dataset.columns") == "2"
        first = b.js(IN_VIEW)
        b.js(MARKS)
        start_now(b)
        assert b.wait(f"{LIT} >= 16", 12)  # 6.4 s on, at 60 px a second: far past where the sheet's top comes up
        capped = b.js(IN_VIEW)
        assert b.wait(f"{LIT} >= 22", 10)
        later = b.js(IN_VIEW)
        assert b.wait("window.marks.end !== undefined", 10)
        ended, lit, marks = b.js(IN_VIEW), b.js(LIT), b.js("window.marks")
        b.click("#pill-end")
        off = b.js(IN_VIEW)
    assert first["y"] == 0
    assert capped["state"] == "running" and capped["status"] == "Scrolling" and capped["y"] > 0
    assert capped["out"] == 0 and abs(capped["top"] - capped["room"]) <= 1, capped  # every line in view
    assert later["state"] == "running" and later["y"] == capped["y"] and later["out"] == 0  # it stays put, running
    assert ended["state"] == "paused" and ended["y"] == capped["y"]
    after = marks["end"] - marks["last"]  # the last line lit at 9.2 s
    if ending == "grace":
        assert 2900 <= after <= 4500, marks  # 3 s on
        assert lit == len(COLUMN_LINES) - 1  # the pause keeps it lit
    else:
        assert 600 <= after <= 2000, marks  # at 10 s, the empty stamp's
        assert lit == -1  # sung nowhere, as anywhere in the song: none lit
    assert off["state"] == "off"


@in_chromium
def test_the_pill_answers_the_keyboard(tmp_path):
    with viewer(tmp_path, width=1280, height=800, mobile=False) as b:
        b.js("document.querySelector('#scroll').focus()")
        b.press("Enter")
        counting = look(b)
        b.press("Enter")  # again: at once
        running = look(b)
        b.press("Tab")
        b.press("Enter")  # slower
        slower = look(b)
        b.press("Tab")
        b.press("Tab")
        b.press("Enter")  # stop
        ended = look(b)
    assert counting["focus"] == "go" and counting["go"] == "Start"
    assert running["go"] == "Pause" and running["focus"] == "go"
    assert slower["focus"] == "pill-slower" and slower["speed"] == "5" and slower["go"] == "Pause"
    assert not ended["pill"] and ended["focus"] == "scroll"
