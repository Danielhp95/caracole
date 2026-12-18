"""The sheets' design 14 (the owner's asks of 2026-12-18), as the reader meets it:

- from 1200 px the toolbar is an overlay: it keeps the song no room, and stuck over the song it rests out of the way
  until the reader scrolls, moves the pointer or touches, never while it is used (layers.js ``toolbar``);
- a sung line a little too long for its column stays on one row, drawn a little closer; one far too long wraps, its
  next rows hung in under its first, and a row of it with no chord takes no chord row (viewer.js ``fit``).
"""

from __future__ import annotations

from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import viewer, written
from test_viewer_bar import LONG

pytestmark = CHROMIUM_MARKS  # every test here opens a page in Chromium

DESKTOP = {"width": 1280, "height": 800, "mobile": False}


def test_from_1200_px_the_toolbar_keeps_the_columns_no_room(tmp_path):
    # A window that holds the song in two columns, with no room for a toolbar besides, takes two columns.
    middling = "{title: Middling Song}\n{artist: Synthetic}\n" + "".join(
        f"{{comment: Verse {n}}}\n[G]Tiny [D]words\n[C]Sing it [G]out\n\n" for n in range(1, 8))
    two = """(() => { const root = document.documentElement, shown = root.dataset.columns;
      root.dataset.columns = '2';
      const h = document.getElementById('sheet').getBoundingClientRect().height;
      root.dataset.columns = shown; return h; })()"""
    with viewer(tmp_path, written(tmp_path, middling), width=1600, height=800, mobile=False) as b:
        height = b.js(two)
        foot = b.js("parseFloat(getComputedStyle(document.querySelector('.page')).paddingBottom)")
        tight = round(height + foot + 8)
        b.send("Emulation.setDeviceMetricsOverride", width=1600, height=tight, deviceScaleFactor=1, mobile=False)
        assert b.wait(f"innerHeight === {tight}")
        assert b.wait("document.documentElement.dataset.columns === '2'"), b.js("document.documentElement.dataset")


def test_stuck_over_the_song_the_toolbar_rests_until_a_move_and_never_while_it_is_used(tmp_path):
    # Resting: out of the way, a click where its More is goes to the song beneath.
    resting = """(() => { const r = document.getElementById('more').getBoundingClientRect();
      const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return !document.getElementById('bar').contains(hit); })()"""
    wait = 4  # s: past its idle time
    with viewer(tmp_path, written(tmp_path, LONG), **DESKTOP) as b:
        top_rests = b.wait(resting, wait)  # in its place under the title
        b.js("window.scrollTo(0, 1500)")
        rested = b.wait(resting, wait)
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=500)
        woke = b.wait(f"!{resting}", 2)
        rested_again = b.wait(resting, wait)
        bar = b.js("document.getElementById('bar').getBoundingClientRect().toJSON()")
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=round(bar["left"]) + 4, y=round(bar["top"] + 20))
        under_pointer = b.wait(resting, wait)
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=500)
        b.click("#more")  # its menu open
        assert b.wait("document.getElementById('more').getAttribute('aria-expanded') === 'true'"
                      " || document.documentElement.dataset.panel !== undefined")
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=500)
        menu_open = b.wait(resting, wait)
        b.press("Escape")
        b.js("document.activeElement && document.activeElement.blur()")
        b.press("Tab")  # the keyboard's focus in it
        b.js("document.getElementById('t-up').focus()")
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=500)
        focused = b.wait(resting, wait)
    assert not top_rests
    assert rested and woke and rested_again
    assert not under_pointer and not menu_open and not focused


# A sung line a little too long for its column, one far too long, and one far too long whose middle has no chord.
LINES = ("{title: Wraps}\n{artist: Synthetic}\n{comment: Verse}\n"
         "[G]Made up words that run on [D]a little\n"
         "[G]Made up words for a line far too long to fit on one row of a phone, it [D]goes on and on and "
         "on, and [Em]further on still, past [C]any width\n"
         "[G]Made up words and then a long stretch of them with no chord at all over it, running on past a whole "
         "row of the column and on again past another one before [D]the end\n")
# Each sung line's rows (its columns grouped by their bottoms): each row's left, height, and whether a chord is in it.
LINE_ROWS = """[...document.querySelectorAll('#sheet .sec > .l')].map((l) => {
  const rows = new Map();
  for (const k of l.querySelectorAll('.s, .w')) {
    const r = k.getBoundingClientRect(), at = Math.round(r.bottom);
    const row = rows.get(at) || {left: r.left, top: r.top, bottom: r.bottom, chord: false};
    row.left = Math.min(row.left, r.left); row.top = Math.min(row.top, r.top);
    row.chord = row.chord || [...k.querySelectorAll('.c')].some((c) => c.textContent.trim() !== '');
    rows.set(at, row);
  }
  return [...rows.values()].map((r) => ({left: r.left, height: r.bottom - r.top, chord: r.chord}));
})"""
# The sheet narrowed to 97 % of the first line's own width, and laid out again as at a resize.
NARROWED = """(async () => {
  const sheet = document.getElementById('sheet'), line = sheet.querySelector('.sec > .l');
  sheet.classList.add('measure');
  const own = line.getBoundingClientRect().width;
  sheet.classList.remove('measure');
  sheet.style.width = Math.floor(own * 0.97) + 'px';
  window.dispatchEvent(new Event('resize'));
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
})()"""


def test_a_line_a_little_too_long_stays_on_one_row_and_one_far_too_long_hangs_its_next_rows(tmp_path):
    with viewer(tmp_path, written(tmp_path, LINES)) as b:  # a phone, 390 px
        b.js(NARROWED)
        near, far, bare = b.js(LINE_ROWS)
    assert len(near) == 1, near
    for line in (far, bare):
        assert len(line) >= 2 and all(r["left"] > line[0]["left"] + 4 for r in line[1:]), line
    # a row with no chord takes no chord row: lower than one with a chord
    chorded = [r["height"] for r in bare if r["chord"]]
    plain = [r["height"] for r in bare[1:] if not r["chord"]]
    assert chorded and plain and max(plain) < min(chorded) - 4, bare
