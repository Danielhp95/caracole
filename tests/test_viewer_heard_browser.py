"""Playing along: an auto sheet's chords, as they were heard, strummed in time with the song as it scrolls (viewer.js,
the data's ``heard``: viewer/sung.py ``heard_chords``, tests/test_viewer_sung.py).

The pill's ♪ shows only on a page whose data has chords heard and that can sound (strum.js, the volume above Off);
never on a human sheet's page nor in a songbook. On, the chords sound from where the lyrics' clock is while the scroll
runs, each as long as it was heard at the sheet's tempo (``Tempo: 120 bpm``: a beat half a second), a strum a beat,
the pill naming the one sounding; a finger on the page pauses them with the scroll, ▶ resumes them through the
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
from test_viewer_sound import (AM_OPEN, C_OPEN, F_BARRE, G_OPEN, SCHEDULE, silent_after, sounds, strum_timers,
                               strums)

from caracole.autochords.merge import ChordSegment
from caracole.autochords.sheet import Heard
from caracole.viewer import build_viewer, page
from caracole.viewer.book import BookSong, build_songbook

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
# Every change of the chord the pill names, and of the scroll's status, with when (the page's clock).
WATCH = """(() => {
  window.named = [];
  window.said = [];
  const name = document.getElementById('pill-chord'), status = document.getElementById('scroll-status');
  new MutationObserver(() => named.push([performance.now(), name.textContent])).observe(name,
    {childList: true, characterData: true, subtree: true});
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
    """The chords the pill named, one change at a time."""
    out: list[str] = []
    for _, name in b.js("named"):
        if (out or name) and (not out or out[-1] != name):
            out.append(name)
    return out


@in_chromium
def test_the_note_is_in_the_pill_only_where_the_page_has_chords_heard_and_sound(tmp_path):
    with along(tmp_path) as b:
        hidden = b.js(SHOWN)
        b.click("#scroll")
        assert b.wait(SHOWN, 2)
        label = b.js("[document.getElementById('pill-along').getAttribute('aria-label'),"
                     " document.getElementById('pill-along').getAttribute('aria-pressed')]")
    assert hidden is False and label == ["Play along", "false"]
    for address, kw in (("", {"heard": None}), ("#vol=0", {})):  # no chords heard; the sound off
        with along(tmp_path / address.strip("#=") / "x", address, **kw) as b:
            b.click("#scroll")
            assert b.wait("!document.getElementById('pill').hidden", 2)
            assert b.js(SHOWN) is False
    # a songbook's song keeps no chords heard: its ♪ stays hidden, as on a page with none
    songbook = build_songbook("Campfire", [BookSong("Played Along", "Synthetic", cho=SONG, id="aaaa")])
    assert '<button type="button" class="along" id="pill-along"' in songbook and '"heard":' not in songbook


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
        shown = b.js("document.getElementById('pill-chord').hidden")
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
def test_begun_in_the_count_in_the_first_chord_waits_for_the_count_in_and_its_own_time(tmp_path):
    late = Heard([ChordSegment(1.0, 2.0, "C"), ChordSegment(2.0, 3.0, "G")], BEATS, BEATS[::4], 6.0)
    with along(tmp_path, heard=late) as b:
        b.click("#scroll")
        clicked = b.js("performance.now()")
        assert b.wait(SHOWN, 2)
        b.click("#pill-along")
        ctx, now = b.js("[log.context.currentTime, performance.now()]")
        assert b.wait("strumsNow().length >= 1", 8)
        first = strums(b)[0]
        b.click("#pill-end")
    # the count-in's three seconds from Scroll, then the second before C: on the context's clock
    due = ctx + (clicked + 3000 + 1000 - now) / 1000
    assert first["heard"] == C_OPEN and first["when"] >= due - 0.15, (first["when"], due)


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
                   ".getAttribute('aria-label'), document.getElementById('pill-chord').hidden]")
        b.click("#pill-faster")
        faster = b.js("document.getElementById('pill-speed').textContent")
    assert there["heard"] == F_BARRE  # its line's chord (3.5 s), at once
    assert speed == "125" and off == ["6", "Pause", True] and faster == "7"


@in_chromium
def test_hidden_the_page_pauses_the_chords_with_the_scroll(tmp_path):
    with along(tmp_path) as b:
        played(b)
        assert b.wait("strumsNow().length >= 2", 5)
        other = b._send("Target.createTarget", url="about:blank")["targetId"]
        b._send("Target.activateTarget", targetId=other)
        assert b.wait("document.visibilityState === 'hidden'")
        assert b.wait("document.getElementById('go').getAttribute('aria-label') === 'Resume'", 3)
        before = len(b.js("strumsNow()"))
        b._send("Target.closeTarget", targetId=other)
        assert b.wait("document.visibilityState === 'visible'")
        time.sleep(0.6)
        assert len(b.js("strumsNow()")) == before
        assert b.wait("log.context.state === 'suspended'", 8)
        assert strum_timers(b) == []
