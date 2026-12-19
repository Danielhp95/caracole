"""The sheets' design 14 (the owner's asks of 2026-12-18), as the reader meets it:

- from 1200 px the toolbar is an overlay: it keeps the song no room, and stuck over the song it rests out of the way
  until the reader scrolls, moves the pointer or touches, never while it is used (layers.js ``toolbar``);
- a sung line a little too long for its column stays on one row, drawn a little closer; one far too long wraps, its
  next rows hung in under its first, and a row of it with no chord takes no chord row (viewer.js ``fit``).

And as the bug hunt of 2026-12-18 found them: the toolbar's row within the room as rails come and go, an auto sheet's
facts seen whole on it, a touch that wakes it pressing no tool, the focus keeping it awake, and a phone's song of long
lines laid out again without trying each line closer.
"""

from __future__ import annotations

import time

from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import tap_at, viewer, written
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


IDLE = "document.getElementById('bar').hasAttribute('data-idle')"


def test_a_tap_on_the_song_under_the_resting_toolbar_presses_no_tool(tmp_path):
    # A tablet on its side (1280 px, touch): the toolbar rests over the song, unseen; a tap on the song there is the
    # song's, never a tool's nobody could see; the tap still wakes the toolbar.
    with viewer(tmp_path, written(tmp_path, LONG), **DESKTOP) as b:
        b.send("Emulation.setTouchEmulationEnabled", enabled=True)
        b.js("window.scrollTo(0, 1500)")
        assert b.wait(IDLE, 5)
        r = b.js("document.getElementById('scroll').getBoundingClientRect().toJSON()")
        b.js("window.pressed = []; document.getElementById('bar').addEventListener('click', (e) => "
             "pressed.push(e.target.closest('button') && e.target.closest('button').id), true)")
        tap_at(b, r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
        time.sleep(0.3)
        pressed = b.js("window.pressed")
        scrolling = b.js("document.getElementById('scroll').getAttribute('aria-pressed')")
        woke = b.js(f"!{IDLE}")
    assert pressed == [] and scrolling == "false" and woke, (pressed, scrolling, woke)


def test_a_tool_clicked_keeps_the_toolbar_awake_while_it_has_the_focus(tmp_path):
    # Resting with a tool's focus, Enter would press a tool nobody sees.
    with viewer(tmp_path, written(tmp_path, LONG), **DESKTOP) as b:
        b.js("window.scrollTo(0, 1500)")
        assert b.wait(IDLE, 5)
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=500)
        b.click("#t-up")
        assert b.wait("document.activeElement === document.getElementById('t-up')")
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=500)
        rested = b.wait(IDLE, 4)
        b.js("document.activeElement.blur()")
        b.send("Input.dispatchMouseEvent", type="mouseMoved", x=600, y=520)
        rested_after = b.wait(IDLE, 4)
    assert not rested and rested_after


VIDEO = {"title": "Contravento (Official Video, Remastered 2019)", "href": "https://www.youtube.com/watch?v=_CJ0mZMYh_A",
         "channel": "Lontreira - Topic", "mark": {"name": "YouTube", "letters": "YT"}}
# The head's facts the reader can't see: on the toolbar's row, drawn outside the box it keeps them (two rows, the rest
# clipped away) or past the row's right edge.
UNSEEN = """(() => { const dl = document.getElementById('facts'), row = document.querySelector('#bar .bar-in');
  if (!row.contains(dl)) return [];
  const d = dl.getBoundingClientRect(), right = row.getBoundingClientRect().right;
  return [...dl.querySelectorAll('.fact')].filter((f) => f.getClientRects().length).filter((f) => {
    const r = f.getBoundingClientRect();
    return r.bottom > d.bottom + 1 || r.top < d.top - 1 || r.right > right + 1; }).map((f) => f.dataset.fact); })()"""


def test_every_fact_of_an_auto_sheet_is_seen_at_every_window_width(tmp_path):
    # An auto sheet's six facts (Key, Capo, Tuning, Tempo, Chords from, the video), on the toolbar's row where they fit
    # it, in the head where they don't, with the byline or without.
    from caracole.chordpro import to_chordpro
    from caracole.viewer import build_viewer

    body = "Tempo: 136 bpm\n\n[Intro]\n| [ch]Am[/ch] | [ch]F[/ch] | [ch]G[/ch] | [ch]E[/ch] |\n\n" + "".join(
        f"[Verse {n}]\n[ch]Am[/ch]            [ch]F[/ch]\nLembrei o falso fulgor\n[ch]G[/ch]        [ch]E[/ch]\n"
        "Made up words to sing\n\n" for n in range(1, 30))
    unseen = {}
    for artist in ("Lontreira", "The Synthetic Placeholders", "The Synthetic Placeholders And Their Orchestra"):
        cho = to_chordpro(body, title="Contravento", artist=artist, auto=True)
        page = tmp_path / artist / "Auto" / "sheet.html"
        page.parent.mkdir(parents=True)
        page.write_text(build_viewer(cho, key="Am", video=VIDEO, model="BTC"), encoding="utf-8")
        with viewer(tmp_path, page.as_uri(), width=1280, height=900, mobile=False) as b:
            b.js("document.documentElement.dataset.necks && document.getElementById('necks-toggle').click()")
            for width in (1200, 1280, 1344, 1408, 1536, 1745, 1920):
                b.send("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=1, mobile=False)
                assert b.wait(f"innerWidth === {width}")
                time.sleep(0.4)
                unseen[artist, width] = b.js(UNSEEN)
    assert not any(unseen.values()), unseen


# Where the toolbar's row ends and where its room does (the body's box between the rails, the settings' rail left of
# it), and how far the page runs past the window.
ROW_ROOM = """(() => { const row = document.querySelector('#bar .bar-in').getBoundingClientRect();
  const body = document.body, b = body.getBoundingClientRect(), s = getComputedStyle(body);
  return {row: row.right, room: b.right - parseFloat(s.paddingRight), over: document.documentElement.scrollWidth - innerWidth}; })()"""


def test_the_toolbars_row_stays_within_its_room_as_the_rails_come_and_go(tmp_path):
    # Its row reaches past the song's column to the room's right edge: never past it, never past the window, as the
    # instruments' rail and the settings' rail open and close, and after a reload.
    from helpers.version_pages import CHO, KINDS, WONDERWALL, with_versions

    from caracole.viewer import build_viewer

    page = tmp_path / "Artist" / "Human" / "sheet.html"
    page.parent.mkdir(parents=True)
    page.write_text(with_versions(build_viewer(CHO), WONDERWALL, "sheet.html", KINDS), encoding="utf-8")
    seen = []
    for width, height in ((1440, 900), (1745, 965)):
        with viewer(tmp_path, page.as_uri(), width=width, height=height, mobile=False) as b:
            def look(note):
                time.sleep(0.4)
                seen.append((width, note, b.js(ROW_ROOM)))
            look("opened")
            b.click("#more")
            look("settings open")
            b.js("document.querySelector('#panel .x').click()")
            look("settings closed")
            b.js("document.getElementById('necks-toggle').click()")
            look("instruments hidden")
            b.js("document.getElementById('necks-toggle').click()")
            look("instruments shown")
            b.open(page.as_uri())
            assert b.wait("document.documentElement.dataset.ready === '1'")
            look("reloaded")
    assert all(m["row"] <= m["room"] + 1 and m["over"] <= 0 for _, _, m in seen), seen


# Every line's class as a re-lay changes it: the lines tried a step closer.
TRIED = """(async () => { const tried = new Set();
  const watch = new MutationObserver((changes) => { for (const c of changes) {
    if (/(^| )close( |$)/.test(c.oldValue || '') || c.target.classList.contains('close')) tried.add(c.target); } });
  watch.observe(document.getElementById('sheet'),
    {subtree: true, attributes: true, attributeOldValue: true, attributeFilter: ['class']});
  window.dispatchEvent(new Event('resize'));
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  watch.disconnect();
  return [tried.size, document.querySelectorAll('#sheet .sec > .l').length]; })()"""


def test_a_phone_lays_a_song_of_long_lines_out_again_without_trying_each_closer(tmp_path):
    # A song of 120 sung lines, each far too long for a phone's row: laid out again (a turn of the phone, a new text
    # size, a key), none is tried a step closer, which could never put it on one row (each try lays its words out
    # again: 15 times as long on a phone). A line a little too long still is (the test above).
    cho = "{title: Phone Song}\n{artist: Synthetic}\n{key: G}\n" + "".join(
        f"{{comment: Verse {v}}}\n" + "".join(
            f"[G]Made up words that run [D]on a little for line {n} and [Em]then some more of [C]them\n"
            for n in range(8)) + "\n" for v in range(1, 16))
    with viewer(tmp_path, written(tmp_path, cho), width=390, height=844, mobile=True) as b:
        tried, lines = b.js(TRIED)
        rows = b.js(LINE_ROWS)
    assert lines == 120 and tried == 0, (tried, lines)
    assert all(len(line) >= 2 for line in rows)  # each wraps, hung under its first row
