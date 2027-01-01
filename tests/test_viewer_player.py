"""The song's recording played on its sheet (viewer/player.js, page.py ``_PLAYER``), the page as caracole serve sends it
(web/recording.py, tests/test_web_recording.py), in a real Chromium: its sound by the audio element's own clock, the
beat lit by that clock and nothing else, the ways to stop it and to go elsewhere in it, and what the page says or
leaves out where there is nothing to play or no beat known.

The recording is one made here (helpers/recording.py), played loosely, with bars of 2 and 3 among its 4s: no two beats
are as far apart, so a light that kept a tempo of its own would be caught.
"""

from __future__ import annotations

import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from helpers.browser import Browser, in_chromium
from helpers.demo_library import serve
from helpers.recording import give, played
from helpers.rendered import fake_chordpro, rendered_song
from helpers.viewer_pages import WAKE_LOCK
from test_viewer_bar import settled

from caracole.overrides import Overrides
from caracole.render import render_all
from caracole.songs import update_song
from caracole.web import recording

CONTENT = ("[Intro]\r\n[ch]G[/ch] [ch]D[/ch]\r\n\r\n[Verse]\r\n"
           "[tab][ch]G[/ch]           [ch]D[/ch]\r\nPaper boats are drifting[/tab]\r\n"
           "[tab][ch]Em[/ch]          [ch]C[/ch]\r\nNobody counts the hours[/tab]\r\n"
           "[tab][ch]G[/ch]           [ch]D[/ch]\r\nLanterns sway in the harbour[/tab]\r\n"
           "[tab][ch]Em[/ch]          [ch]C[/ch]\r\nMorning comes too early[/tab]\r\n")
BARS = [("G", 4), ("D", 4), ("Em", 2), ("C", 4), ("G", 3), ("D", 4), ("Em", 4), ("C", 4)]
HEARD = played(BARS, beat=0.3)
MS = [round(t * 1000) for t in HEARD.beats]
PATH = "/Soda Stereo/De Música Ligera/sheet.html"

LIT = "document.querySelector('#beats [aria-current]')"
BEAT = f"(() => {{ const at = {LIT}; return at ? Number(at.dataset.beat) : null; }})()"
AUDIO = "document.querySelector('#player audio')"
SHOWN = "(() => { const el = document.getElementById('%s'); return !el.hidden && el.getClientRects().length > 0; })()"
OPEN = SHOWN % "player"


@pytest.fixture
def song(conn, cfg):
    made = rendered_song(conn, cfg, content=CONTENT)
    assert render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    return made


@contextmanager
def opened(cfg, tmp_path, *, path: str = PATH, before: str | None = None, **size):
    """The sheet as caracole serve sends it, on a phone unless ``size`` says otherwise."""
    server, url = serve(cfg)
    try:
        with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)),
                     **({"width": 390, "height": 844, "mobile": True} | size)) as b:
            if before:
                b.send("Page.addScriptToEvaluateOnNewDocument", source=before)
            b.open(url.rstrip("/") + quote(path, safe="/#?=&"))
            assert b.wait("document.documentElement.dataset.ready === '1'")
            yield b
    finally:
        server.shutdown()
        server.server_close()


def sounds(b: Browser, past: float = 0.05) -> bool:
    """The sound is on and its clock is moving: past ``past`` seconds, and still going."""
    if not b.wait(f"{AUDIO} !== null && !{AUDIO}.paused && {AUDIO}.currentTime > {past}"):
        return False
    at = b.js(f"{AUDIO}.currentTime")
    return b.wait(f"{AUDIO}.currentTime > {at + 0.1}")


def beat_at(seconds: float) -> int:
    return max((k for k, ms in enumerate(MS) if ms <= seconds * 1000), default=-1)


# --- the sound, and the beat it is in --------------------------------------------------------------------------------


@in_chromium
def test_play_sounds_the_recording_and_the_beat_lit_is_the_one_its_clock_is_in(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        assert b.js(SHOWN % "play") and not b.js(OPEN)
        assert not b.js(f"Boolean({AUDIO} && {AUDIO}.currentSrc)")  # nothing asked for before Play
        b.js(f"""(() => {{
          window.seen = [];
          let before = 0;
          const look = () => {{
            const at = {BEAT};
            if (at !== null) seen.push([before, {AUDIO}.currentTime, at]);
            before = {AUDIO} ? {AUDIO}.currentTime : 0;
            requestAnimationFrame(look);
          }};
          requestAnimationFrame(look);
        }})()""")
        b.click("#play")
        assert sounds(b) and b.js(OPEN)
        assert b.wait(f"{AUDIO}.currentTime > {HEARD.beats[14] + 0.05}", 15)
        seen = b.js("seen")
    assert len(seen) > 60 and {at for _, _, at in seen} >= set(range(14))
    # Each frame lights the beat the clock was in, at that frame or, drawn after this looked, at the one before.
    wrong = [s for s in seen if s[2] not in (beat_at(s[0]), beat_at(s[1]))]
    assert wrong == []


FRAMES = """(() => {
  window.frames = 0;
  const real = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (f) => real((t) => { frames++; f(t); });
})()"""


@in_chromium
def test_between_two_beats_the_page_rests(conn, cfg, song, tmp_path):
    """A frame for each of the screen's, the whole song long, is a phone's battery."""
    give(conn, cfg, song, played(BARS, beat=1.0))
    with opened(cfg, tmp_path, before=FRAMES) as b:
        b.click("#play")
        assert sounds(b)
        drawn, lit = b.js(f"""new Promise((done) => {{
          const was = frames, at = {BEAT};
          setTimeout(() => done([frames - was, {BEAT} - at]), 3000);
        }})""")
        assert lit >= 2 and drawn < 90  # of the screen's 180
        b.click("#player-go")
        assert b.wait(f"{AUDIO}.paused")
        b.js("new Promise((r) => setTimeout(r, 300))")
        assert b.js("new Promise((r) => { const was = frames; setTimeout(() => r(frames - was), 500); })") == 0


@in_chromium
def test_paused_it_stands_and_goes_on_from_there(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert b.wait(f"{BEAT} >= 3", 8)
        b.click("#player-go")
        assert b.wait(f"{AUDIO}.paused")
        stood = b.js(f"[{AUDIO}.currentTime, {BEAT}]")
        assert stood[1] == beat_at(stood[0]) and b.js(OPEN)
        assert b.js("new Promise((r) => setTimeout(() => r(%s.currentTime), 250))" % AUDIO) == stood[0]
        b.click("#player-go")
        assert sounds(b, stood[0]) and b.js(f"{BEAT}") >= stood[1]


@in_chromium
def test_from_the_tuner_back_it_stands_where_it_was_paused(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        there_and_back = ("location.pathname === '/tuner' && document.readyState === 'complete'",
                          "location.pathname !== '/tuner' && document.documentElement.dataset.ready === '1'")
        b.click("#play")
        assert sounds(b)
        b.click("#player-go")
        b.js(f"document.querySelector('#beats [data-beat=\"6\"]').click()")
        assert b.wait(f"{BEAT} === 6")
        at = b.js(f"{AUDIO}.currentTime")
        b.js("document.getElementById('tuner').click()")
        assert b.wait(there_and_back[0])
        b.click("#back")
        assert b.wait(f"{there_and_back[1]} && {OPEN}")
        assert b.js(f"{AUDIO}.paused") and abs(b.js(f"{AUDIO}.currentTime") - at) < 0.05 and b.js(BEAT) == 6
        b.click("#player-go")
        assert sounds(b, at)
        # Closed, it stays closed: the place was for that one way back.
        b.click("#player-end")
        b.js("document.getElementById('tuner').click()")
        assert b.wait(there_and_back[0])
        b.click("#back")
        assert b.wait(there_and_back[1])
        assert not b.js(OPEN)


@in_chromium
def test_a_press_on_a_beat_goes_there_and_so_does_the_slider(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        b.click("#player-go")
        b.click("#beats [data-beat='6']")
        assert b.wait(f"{BEAT} === 6 && Math.abs({AUDIO}.currentTime * 1000 - {MS[6]}) < 30")
        assert b.js(f"{AUDIO}.paused")  # it goes there, and waits as it did
        b.js("""(() => {
          const slider = document.getElementById('player-seek');
          slider.value = '5';
          slider.dispatchEvent(new Event('input', {bubbles: true}));
        })()""")
        assert b.js(BEAT) == beat_at(5)  # shown where it would go, before it does
        assert b.js(f"{AUDIO}.currentTime") < 4
        b.js("document.getElementById('player-seek').dispatchEvent(new Event('change', {bubbles: true}))")
        assert b.wait(f"Math.abs({AUDIO}.currentTime - 5) < 0.05 && {BEAT} === {beat_at(5)}")
        b.click("#player-go")
        assert sounds(b, 5)


@in_chromium
def test_the_slider_let_go_where_it_was_taken_lets_the_light_go_on(conn, cfg, song, tmp_path):
    """Pulled away and put back it is where it was, and a browser says no ``change``."""
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b, 1.1)
        b.click("#player-go")
        assert b.wait(f"{AUDIO}.paused")
        x, y, second = b.js("""(() => {
          const s = document.getElementById('player-seek'), r = s.getBoundingClientRect();
          return [r.left + 10 + (r.width - 20) * s.value / s.max, r.top + r.height / 2, (r.width - 20) / s.max];
        })()""")
        for kind, at in (("mousePressed", x), ("mouseMoved", x + 3 * second), ("mouseMoved", x), ("mouseReleased", x)):
            b.send("Input.dispatchMouseEvent", type=kind, x=at, y=y, button="left", buttons=1, clickCount=1)
        b.click("#player-go")
        assert sounds(b, 3) and b.js(BEAT) >= beat_at(3)


@in_chromium
def test_a_press_on_a_beat_leaves_the_sheets_bar_away(conn, cfg, song, tmp_path):
    """A tap on the page brings the bar back over the song; the beats aren't the page."""
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b) and settled(b, "away")
        for beat in (6, 11):  # of the row played, and of the next one, which takes its place
            b.click(f"#beats [data-beat='{beat}']")
            assert sounds(b, HEARD.beats[beat]) and settled(b, "away")


@in_chromium
def test_at_the_songs_end_it_is_back_at_its_start_and_waits(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        b.js(f"{AUDIO}.currentTime = {HEARD.duration - 0.4}")
        assert b.wait(f"{AUDIO}.paused && {AUDIO}.currentTime === 0", 8)
        assert b.js(OPEN)
        b.click("#player-go")
        assert sounds(b) and b.js(BEAT) < 4


@in_chromium
def test_closed_it_is_silent_and_play_begins_the_song_again(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert b.wait(f"{BEAT} >= 4", 8)
        b.click("#player-end")
        assert b.wait(f"{AUDIO}.paused && !{OPEN}")
        b.click("#play")
        assert b.wait(f"{BEAT} !== null && {BEAT} < 3") and sounds(b)


@in_chromium
def test_a_recording_longer_than_one_answer_of_the_server_plays_on(conn, cfg, song, tmp_path):
    from caracole.web.audio_routes import RANGE_MOST

    long = played(BARS * 5, beat=0.35)
    path = give(conn, cfg, song, long)
    assert path.stat().st_size > RANGE_MOST
    seam = RANGE_MOST / 44100  # seconds of it in one answer
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        b.js(f"{AUDIO}.currentTime = {seam - 0.7}")
        b.js(f"""(() => {{
          window.stopped = 0;
          for (const kind of ['waiting', 'error']) {AUDIO}.addEventListener(kind, () => stopped++);
        }})()""")
        assert b.wait(f"{AUDIO}.currentTime > {seam + 0.7}", 10)
        at = b.js(f"{AUDIO}.currentTime")
        assert b.wait(f"{AUDIO}.currentTime > {at + 0.3}") and b.js(f"{AUDIO}.error === null")


# --- beside the rest of the page -------------------------------------------------------------------------------------


@in_chromium
def test_playing_ends_the_scroll_and_scrolling_ends_the_playing(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path, width=1280, height=800, mobile=False) as b:
        b.click("#scroll")
        b.click("#go")  # no count-in
        assert b.wait("document.getElementById('pill').dataset.state === 'running'")
        b.click("#go")  # paused, the toolbar is back
        b.click("#play")
        assert sounds(b) and b.js("document.getElementById('pill').hidden")
        b.click("#scroll")
        assert b.wait(f"{SHOWN % 'pill'} && !{OPEN} && {AUDIO}.paused")


@in_chromium
def test_the_screen_stays_on_while_it_plays(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path, path=PATH + "#awake=0", before=WAKE_LOCK) as b:
        assert b.js("wakeLog") == []
        b.click("#play")
        assert sounds(b) and b.wait("wakeLog.length === 1")
        b.click("#player-go")
        assert b.wait("wakeLog.join() === 'request screen,release'")


@in_chromium
def test_the_beats_name_the_chords_as_the_sheet_shows_them(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    names = "[...document.querySelectorAll('%s')].map((c) => c.textContent).filter((t) => /[A-G]/.test(t)).slice(0, 2)"
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        b.click("#player-go")
        b.click("#beats [data-beat='0']")
        assert b.js(names % "#beats [data-beat]") == ["G", "D"]
        b.click("#t-up")
        assert b.js(names % "#beats [data-beat]") == b.js(names % "#sheet .c") != ["G", "D"]


@in_chromium
def test_a_row_holds_whole_bars_and_the_beat_lit_is_in_the_row_above(conn, cfg, song, tmp_path):
    give(conn, cfg, song, HEARD)
    bars = [sum(n for _, n in BARS[:k]) for k in range(len(BARS))]
    rows = """(() => {
      const rows = new Map();
      for (const cell of document.querySelectorAll('#beats [data-beat]')) {
        const top = Math.round(cell.getBoundingClientRect().top);
        rows.set(top, (rows.get(top) || []).concat(Number(cell.dataset.beat)));
      }
      return [...rows.entries()].sort((a, b) => a[0] - b[0]).map((e) => e[1]);
    })()"""
    for width in (320, 390, 820, 1440):
        with opened(cfg, tmp_path, width=width, height=800, mobile=width < 500) as b:
            b.click("#play")
            assert sounds(b)
            b.click("#player-go")
            for beat in (0, 9, 15, len(MS) - 1):
                b.js(f"{AUDIO}.currentTime = {(MS[beat] + 5) / 1000}")
                assert b.wait(f"{BEAT} === {beat}"), (width, beat)
                drawn = b.js(rows)
                assert beat in drawn[0] and all(row[0] in bars for row in drawn), (width, beat, drawn)


# --- where there is nothing to play, or no beat known ----------------------------------------------------------------


@in_chromium
def test_a_recording_gone_since_the_page_was_sent_is_said_and_the_bar_comes_back(conn, cfg, song, tmp_path):
    path = give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        path.unlink()
        b.click("#play")
        assert b.wait("document.getElementById('player-said').textContent.trim() !== ''")
        assert b.js(f"{AUDIO}.paused")
        assert b.wait("document.getElementById('bar').getBoundingClientRect().top < innerHeight - 40")


@pytest.fixture
def desk(monkeypatch):
    """The page of a recording only another caracole has, "Desk", as the Android app's server sends it: that server gets
    it from there as the sound is first asked for (its ComputersRecordings), and only then answers. Called with what
    the answer waits for, true once the recording has come."""
    told, found = recording.recording_of, recording.playable
    monkeypatch.setattr(recording, "recording_of", lambda *asked: told(*asked) | {"from": "Desk"})
    return lambda came: monkeypatch.setattr(recording, "playable", lambda song: found(song) if came() else (None, None))


SAID = "(() => { const p = document.getElementById('player-said'); return p.hidden ? '' : p.textContent; })()"


@in_chromium
def test_a_recording_on_its_way_says_where_from_until_it_sounds(conn, cfg, song, tmp_path, desk):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        here = threading.Event()
        desk(lambda: here.wait(20))
        b.click("#play")
        assert b.wait(f"{SAID}.includes('Desk')") and b.js(f"{AUDIO}.currentTime === 0")
        here.set()
        assert sounds(b) and b.js(BEAT) is not None and b.js(SAID) == ""
        b.click("#player-end")
        b.click("#play")
        assert sounds(b) and b.js(SAID) == ""


@in_chromium
def test_one_that_cant_be_got_says_from_where_and_play_asks_for_it_again(conn, cfg, song, tmp_path, desk):
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path) as b:
        desk(lambda: False)
        b.click("#play")
        assert b.wait(f"{SAID}.includes('Desk') && document.getElementById('player').dataset.state === 'paused'")
        desk(lambda: True)
        b.click("#player-go")
        assert sounds(b) and b.js(BEAT) is not None and b.js(SAID) == ""


@in_chromium
def test_there_is_no_play_without_a_recording_a_server_or_a_browser_that_plays_it(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path) as b:
        assert not b.js(SHOWN % "play")
    give(conn, cfg, song, HEARD)
    with opened(cfg, tmp_path, before="HTMLMediaElement.prototype.canPlayType = () => ''") as b:
        assert not b.js(SHOWN % "play")
    with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)), width=390, height=844, mobile=True) as b:
        b.open((cfg.library_dir / PATH[1:]).as_uri())
        assert b.wait("document.documentElement.dataset.ready === '1'")
        assert not b.js(SHOWN % "play") and b.js(SHOWN % "scroll")


@in_chromium
def test_a_recording_never_heard_plays_and_says_how_its_beats_come(conn, cfg, song, tmp_path, monkeypatch):
    path = give(conn, cfg, song, HEARD)
    conn.execute("DELETE FROM versions WHERE song_id = ? AND provider = 'auto'", (song.id,))
    update_song(conn, song.id, autochords_mtime=None, audio_path=str(path))
    monkeypatch.setattr("caracole.youtube_fetch.autochords_problem", lambda cfg: None)
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b) and b.js(BEAT) is None
        assert b.js("document.querySelector('#player-said a').getAttribute('href')") == f"/#song={song.id}&open=1"
    monkeypatch.setattr("caracole.youtube_fetch.autochords_problem", lambda cfg: "no torch here")
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b) and b.js("document.getElementById('player-said').textContent.trim() !== ''")
        assert b.js("document.querySelector('#player-said a')") is None


def test_the_controls_a_songbook_shares_have_no_player():
    from caracole.viewer.page import _CONTROLS

    assert 'id="play"' not in _CONTROLS and 'id="player"' not in _CONTROLS
