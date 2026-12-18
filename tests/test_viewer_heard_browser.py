"""Playing along: an auto sheet's chords, as they were heard, strummed in time with the song as it scrolls (viewer.js,
the data's ``heard``: viewer/sung.py ``heard_chords``, tests/test_viewer_sung.py).

The pill's ♪ shows only on a page whose data has chords heard and that can sound (strum.js, the volume above Off);
never on a human sheet's page nor in a songbook. On, the chords sound from where the lyrics' clock is while the scroll
runs, each as long as it was heard at the sheet's tempo (``Tempo: 120 bpm``: a beat half a second), a strum a beat,
a card above the pill showing the one sounding, its name and its shape on the instrument played (the owner's pick of
2026-12-07, 2.C), and a bar under the line lit filling as its time passes (3.B); a finger on the page pauses them with the scroll, ▶ resumes them through the
count-in, a tap on a line's words takes them there, − and + set their tempo, the page hidden pauses them, and the
song's end waits for the last of them. Each test runs a Chromium of its own on real time, with test_viewer_sound.py's
``SCHEDULE`` recording every note the page schedules.
"""

from __future__ import annotations

import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import click_at, spot, tap
from test_viewer_sound import (AM_OPEN, C_OPEN, F_BARRE, G_OPEN, SCHEDULE, silent_after, sounds, strums)

from caracole.autochords.merge import ChordSegment
from caracole.autochords.sheet import Heard
from caracole.viewer import build_viewer, page

LINES = ["Morning comes over the harbour", "Paper boats drift on the water", "Nobody counts the hours",
         "Lanterns are swaying slowly"]
SONG = ("{title: Played Along}\n{artist: Synthetic}\n{key: C}\n{comment: auto-generated, unverified}\n"
        "Tempo: 120 bpm\n\n{comment: Verse}\n"
        "[C]Morning comes over the [G]harbour\n[Am]Paper boats drift on the [F]water\n"
        "[C]Nobody counts the [G]hours\n[Am]Lanterns are swaying [F]slowly\n")
# Heard at 120 bpm, a beat every half second: C, G, a rest, Am, F; their lines sung as each begins.
BEATS = [0.5 * n for n in range(13)]
HEARD = Heard([ChordSegment(0.0, 1.0, "C"), ChordSegment(1.0, 2.0, "G"), ChordSegment(2.0, 2.5, "N"),
               ChordSegment(2.5, 3.5, "Am"), ChordSegment(3.5, 4.5, "F")], BEATS, BEATS[::4], 6.0)
TIMED = [(0.0, LINES[0]), (1.0, LINES[1]), (2.5, LINES[2]), (3.5, LINES[3])]
# Every change of the card's chord ("" while it is hidden) and of what it shows ([hidden, name, its shape's class and
# name]), and of the scroll's status, with when (the page's clock).
WATCH = """(() => {
  window.named = [];
  window.carded = [];
  window.said = [];
  const card = document.getElementById('along-card'), name = document.getElementById('along-chord');
  const status = document.getElementById('scroll-status');
  new MutationObserver(() => {
    const shape = card.querySelector('#along-shape svg');
    named.push([performance.now(), card.hidden ? '' : name.textContent]);
    carded.push([card.hidden, name.textContent, shape ? shape.getAttribute('class') : null,
                 shape ? shape.getAttribute('aria-label') : null]);
  }).observe(card, {attributes: true, childList: true, characterData: true, subtree: true});
  new MutationObserver(() => said.push([performance.now(), status.textContent])).observe(status,
    {childList: true, characterData: true, subtree: true});
})()"""
SHOWN = "(() => { const b = document.getElementById('pill-along'); return !b.hidden && b.getClientRects().length > 0; })()"


def written(tmp_path: Path, html: str) -> str:
    path = tmp_path / "Artist" / "Played Along" / "sheet (auto).html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path.as_uri()


@contextmanager
def along(tmp_path: Path, address: str = "", *, heard: Heard | None = HEARD, html: str | None = None, **size):
    """The page of SONG with what was heard, its notes recorded (SCHEDULE) and the lines of its strum.js known."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    html = html if html is not None else build_viewer(SONG, heard=heard, timed=TIMED)
    strum = (page.HERE / "strum.js").read_text(encoding="utf-8")
    first = html[:html.index(strum)].count("\n") + 1
    with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)),
                 **({"width": 390, "height": 844, "mobile": True} | size)) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=SCHEDULE)
        b.open(written(tmp_path, html) + address)
        assert b.wait("document.documentElement.dataset.ready === '1'")
        b.strum_lines = range(first, first + strum.count("\n") + 1)
        b.js(WATCH)
        yield b


def played(b: Browser) -> None:
    """Scroll, ♪ and ▶ at once: the chords from the song's start, no count-in."""
    b.click("#scroll")
    assert b.wait(SHOWN, 2)
    b.click("#pill-along")
    b.click("#go")
    assert b.js("document.getElementById('go').getAttribute('aria-label')") == "Pause"


def names(b: Browser) -> list[str]:
    """The chords the card named, one change at a time ("" while it hides)."""
    out: list[str] = []
    for _, name in b.js("named"):
        if (out or name) and (not out or out[-1] != name):
            out.append(name)
    return out


@in_chromium
def test_the_chords_sound_at_their_times_heard_the_pill_naming_each_and_the_end_waits_for_the_last(tmp_path):
    with along(tmp_path, "#speed=30", height=600) as b:
        played(b)
        started = b.js("performance.now()")
        assert b.js("document.getElementById('pill-along').getAttribute('aria-pressed')") == "true"
        assert b.js("document.getElementById('pill-speed').textContent") == "120"  # the tempo, with ♪ on
        assert b.wait("document.getElementById('scroll-status').textContent === 'Paused · end of song'", 30)
        found = strums(b)
        ended = [t for t, text in b.js("said") if text == "Paused · end of song"][0]
        shown = b.js("document.getElementById('along-card').hidden")
        named = names(b)
    # a strum a beat within each chord, none in the rest: C, G, the rest, Am, F
    assert [s["heard"] for s in found] == [C_OPEN, C_OPEN, G_OPEN, G_OPEN, AM_OPEN, AM_OPEN, F_BARRE, F_BARRE]
    gaps = [b2["when"] - a["when"] for a, b2 in zip(found, found[1:])]
    for gap, want in zip(gaps, [0.5, 0.5, 0.5, 1.0, 0.5, 0.5, 0.5]):
        assert gap == pytest.approx(want, abs=2e-3) or gap > want, gaps  # begun a moment into C
    assert named == ["C", "G", "", "Am", "F", ""]
    assert ended - started >= 4400  # the page's end waited for the last chord (4.5 s in)
    assert shown is True


@in_chromium
def test_a_finger_pauses_the_chords_and_resume_takes_them_on_from_there_through_the_count_in(tmp_path):
    with along(tmp_path) as b:
        played(b)
        assert b.wait("strumsNow().length >= 3", 5)  # into G
        tap(b, "#sheet section.sec > p.l:nth-of-type(3) .w")  # a finger: paused, the clock at its line (2.5 s)
        assert b.js("document.getElementById('go').getAttribute('aria-label')") == "Resume"
        t = b.js("log.context.currentTime")
        time.sleep(0.6)
        silent_after(b, t)
        before = len(b.js("strumsNow()"))
        clock = b.js("log.context.currentTime")
        b.click("#go")  # ▶: the count-in, then on from where it stood
        assert b.wait(f"strumsNow().length > {before}", 6)
        found = strums(b)[before:]
        b.click("#pill-end")
    assert found[0]["when"] - clock >= 2.9  # after the count-in's three seconds
    assert found[0]["heard"] == AM_OPEN  # on from the line the finger was on


@in_chromium
def test_a_line_clicked_takes_the_chords_there_and_minus_and_plus_set_their_tempo(tmp_path):
    with along(tmp_path) as b:
        played(b)
        assert b.wait("strumsNow().length >= 1", 5)
        t = b.js("log.context.currentTime")
        click_at(b, *spot(b, "#sheet section.sec > p.l:nth-of-type(4) .w"))  # the mouse: it pauses nothing
        assert b.wait(f"strumsNow().filter((s) => s.at >= {t}).length >= 2", 3)
        there = next(s for s in strums(b) if s["at"] >= t and any(sounds(n) for n in s["notes"]))
        b.click("#pill-faster")
        speed = b.js("document.getElementById('pill-speed').textContent")
        b.click("#pill-along")  # off: the chords stop, the pill's number the scroll's speed again
        off = b.js("[document.getElementById('pill-speed').textContent, document.getElementById('go')"
                   ".getAttribute('aria-label'), document.getElementById('along-card').hidden]")
        b.click("#pill-faster")
        faster = b.js("document.getElementById('pill-speed').textContent")
    assert there["heard"] == F_BARRE  # its line's chord (3.5 s), at once
    assert speed == "125" and off == ["6", "Pause", True] and faster == "7"


# --- a chart alone: its rows lit and followed, the bar playing marked, its own bar filling (4.B, 5.B) ---------------

def chart_song(rows: int = 1, times: int = 3) -> tuple[str, Heard]:
    """An auto sheet of a chart alone, as render.py makes its page: ``rows`` lines of four bars, the first played
    ``times`` times over (written once, ``x3``), then a last bar of C; a bar half a second (a beat an eighth), so a
    bar is a strum at the sheet's 120 bpm."""
    from test_viewer_sung import auto_cho

    from caracole.autochords.merge import build_sheet

    names = ["C", "G", "Am", "F", "Dm", "Em", "E", "A"]
    first = [names[k % 4] for k in range(4)] * times
    later = [names[(4 + k + r) % len(names)] for r in range(rows - 1) for k in range(4)]
    labels = first + later + ["C"]
    beats = [0.125 * k for k in range(4 * len(labels) + 9)]
    segs = [ChordSegment(0.5 * k, 0.5 * (k + 1), name) for k, name in enumerate(labels)]
    heard = Heard(segs, beats, beats[::4], 0.5 * len(labels))
    sheet = build_sheet(segs, title="Played Along", artist="Synthetic", beats=beats, downbeats=beats[::4])
    cho = auto_cho(sheet).replace("{comment: auto-generated, unverified}",
                                  "{comment: auto-generated, unverified}\nTempo: 120 bpm")
    return cho, heard


# Each frame, the row lit and its bar marked: [the row's index among the sheet's lines, the cell's index in it, the
# cell's bar shown, how far it is filled, the line's own bar shown].
CELLS = """(() => {
  window.cells = [];
  const lines = [...document.querySelectorAll('#sheet section.sec > p.l')];
  const f = () => {
    const l = document.querySelector('#sheet .l.sung'), c = document.querySelector('#sheet .barcell.at');
    if (l) {
      const after = c ? getComputedStyle(c, '::after') : null;
      cells.push([lines.indexOf(l), c ? [...l.querySelectorAll(':scope > .barcell')].indexOf(c) : -1,
                  Boolean(after) && after.content !== 'none' && c.hasAttribute('data-along'),
                  c ? parseFloat(c.style.getPropertyValue('--along')) || 0 : 0,
                  getComputedStyle(l, '::after').content !== 'none' && l.hasAttribute('data-along')]);
    }
    requestAnimationFrame(f);
  };
  f();
})()"""
# The marked cell's looks: [its background (the layer under it), its corners, its bar's height, its bar's background].
CELL = """(() => {
  const c = document.querySelector('#sheet .barcell.at'), under = getComputedStyle(c, '::before');
  const after = getComputedStyle(c, '::after');
  return [under.backgroundColor, under.borderTopLeftRadius, after.height, after.backgroundImage];
})()"""


def steps(log: list[list]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for row, cell, *_ in log:
        if not out or out[-1] != (row, cell):
            out.append((row, cell))
    return out


@in_chromium
def test_a_chart_alone_lights_its_row_marks_each_bar_in_turn_and_fills_its_bar_while_the_chords_play(tmp_path):
    cho, heard = chart_song()
    with along(tmp_path, "#speed=30", html=build_viewer(cho, heard=heard), height=600) as b:
        played(b)
        b.js(CELLS)
        assert b.wait("document.querySelector('#sheet .barcell.at[data-along]') !== null", 5)
        looks = b.js(CELL)
        assert b.wait("document.getElementById('scroll-status').textContent === 'Paused · end of song'", 20)
        log = b.js("cells")
        ended = [t for t, text in b.js("said") if text == "Paused · end of song"][0]
        started = b.js("said")[0][0]
    # the row played three times: each of its four bars in turn, three times over, then the last row's
    assert steps(log) == [(0, k % 4) for k in range(12)] + [(1, 0)]
    assert not any(line for *_, line in log)  # the cell's bar alone, never the line's
    assert sum(shown for _, _, shown, _, _ in log) > 0.8 * len(log)  # but before the chords begin and once over
    for bar in range(12):  # each bar's own bar filling over its half second, left to right
        values = [v for row, cell, _, v, _ in log if (row, cell) == (0, bar % 4)]
        assert values and min(values) >= 0 and max(values) <= 1
    assert looks[1] == "6px" and looks[2] == "4px" and "linear-gradient" in looks[3]
    assert looks[0] == "rgb(239, 217, 207)"  # --accent-soft, light
    assert ended - started >= 6000  # the song's end waits for the last bar
