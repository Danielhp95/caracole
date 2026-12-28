"""The sheet follows its recording as it plays (viewer/viewer.js "the recording", what web/follow.py gave the page:
tests/test_web_follow.py), in a real Chromium: the line sung, its chords where they are the ones heard, a chart's bar and
beat, the page kept where the song is and left where a hand put it, and the page's own sounds giving way.

The recording is one made here (helpers/recording.py), a second a line, its beats uneven; the sheet is long enough to
scroll, and writes its chorus once where the recording sings it twice.
"""

from __future__ import annotations

import pytest
from helpers.browser import in_chromium
from helpers.recording import give, played
from helpers.rendered import fake_chordpro, rendered_song
from helpers.viewer_pages import harmony_tab
from test_viewer_bar import settled
from test_viewer_player import AUDIO, OPEN, PATH, SHOWN, opened, sounds

from caracole.autochords.merge import build_sheet
from caracole.library import keep_file
from caracole.lyrics import Lyrics
from caracole.overrides import Overrides
from caracole.render import render_all
from caracole.songs import update_song

LINES = ["Paper boats are drifting", "Nobody counts the hours", "Lanterns sway in the harbour",
         "Morning comes too early", "Sailors fold their letters", "Copper bells are ringing",
         "Every window flickers", "Gulls complain of weather",
         "Hold the rope and follow", "Let the water carry", "Turn the wheel toward summer", "Sing until we are over",
         "Brothers mend the netting", "Salt has dried the timber", "Coffee steams in kitchens",
         "Children chase the ferry", "Someone paints a number", "Thunder walks the headland", "Quiet after supper",
         "Yellow coats are hanging", "Candles drown in saucers", "Far away an engine", "Ropes are coiled and sleeping",
         "Stars above the gangway"]
CHORUS = range(8, 12)
PAIRS = [("G", "D"), ("Em", "C"), ("Am", "D"), ("C", "G")]
SUNG = [*range(16), *CHORUS, *range(16, 24)]  # each line of the sheet as the recording sings it, the chorus twice
WRONG = 5  # the sheet writes other chords there than are heard
HEARD = played([("G", 4), *((chord, 2) for n in SUNG for chord in PAIRS[n % 4]), ("G", 4)], beat=0.26)
AT = [HEARD.beats[4 + 4 * k] for k in range(len(SUNG))]  # when each is sung


def _sheet() -> str:
    parts = []
    for name, lines in (("[Verse 1]", range(8)), ("[Chorus]", CHORUS), ("[Verse 2]", range(12, 24))):
        parts.append(name)
        for n in lines:
            one, two = ("F", "Bb") if n == WRONG else PAIRS[n % 4]
            parts.append(f"[tab][ch]{one}[/ch]{' ' * 11}[ch]{two}[/ch]\r\n{LINES[n]}[/tab]")
    return "\r\n".join(parts)


@pytest.fixture
def song(conn, cfg):
    """De Música Ligera, a sheet somebody wrote, its words timed as its recording sings them."""
    made = rendered_song(conn, cfg, content=_sheet())
    lrc = "\n".join(f"[00:{at:05.2f}]{LINES[n]}" for at, n in zip(AT, SUNG))
    update_song(conn, made.id, lyrics_status="found", lyrics_json=Lyrics(
        plain="\n".join(LINES[n] for n in SUNG), synced=lrc, instrumental=False, duration=HEARD.duration,
        lrclib_id=1).to_json())
    assert render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    give(conn, cfg, made, HEARD)
    return made


# The line lit, by its place among the sheet's; the chords lit, as they read; the room between the window's top and
# the player, and where in it the line lit stands.
LIT = """(() => {
  const lit = [...document.querySelectorAll('#sheet > .sec > p.l')].flatMap((l, n) => l.matches('.sung') ? [n] : []);
  return lit.length === 1 ? lit[0] : lit.length ? lit : null;
})()"""
SOUNDING = "[...document.querySelectorAll('#sheet .sounding')].map((c) => c.textContent)"
IN_SIGHT = """(() => {
  const line = document.querySelector('#sheet .sung');
  if (!line) return false;
  const r = line.getBoundingClientRect();
  return r.top >= 0 && r.bottom <= document.getElementById('player').getBoundingClientRect().top;
})()"""


def go(b, seconds: float) -> None:
    b.js(f"{AUDIO}.currentTime = {seconds}")


def nth(k: int, into: float = 0.08) -> float:
    """A moment ``into`` the k-th line sung."""
    return AT[k] + into


# --- the line sung, and its chords -----------------------------------------------------------------------------------


@in_chromium
def test_the_line_lit_is_the_one_sung_a_chorus_written_once_each_time(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b) and b.js(LIT) is None  # the intro
        b.js(f"""(() => {{
          window.seen = [];
          let before = 0;
          const look = () => {{
            seen.push([before, {AUDIO}.currentTime, {LIT}]);
            before = {AUDIO}.currentTime;
            requestAnimationFrame(look);
          }};
          requestAnimationFrame(look);
        }})()""")
        assert b.wait(f"{AUDIO}.currentTime > {nth(3)}", 12)
        seen = b.js("seen")
        for k in (18, 21, 9, 27):  # the chorus again, then on, back, and the last
            go(b, nth(k))
            assert b.wait(f"{LIT} === {SUNG[k]}", 3), (k, b.js(LIT))
        b.click("#player-end")
        assert b.wait(f"!{OPEN} && {LIT} === null") and b.js(SOUNDING) == []

    said = [float(f"{at:.2f}") for at in AT]  # as the lyrics time them, in hundredths

    def line_at(seconds):
        return next((n for at, n in reversed(list(zip(said, SUNG))) if at <= seconds), None)

    wrong = [s for s in seen if s[2] not in (line_at(s[0]), line_at(s[1]))]
    assert len(seen) > 60 and wrong == []


@in_chromium
def test_a_lines_chords_light_as_they_sound_where_they_are_the_ones_heard(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        b.click("#player-go")
        for k in (0, 14, 17):
            one, two = PAIRS[SUNG[k] % 4]
            go(b, nth(k))
            assert b.wait(f"{SOUNDING}.join() === '{one}' && {LIT} === {SUNG[k]}", 3), (k, b.js(SOUNDING))
            go(b, HEARD.beats[4 + 4 * k + 2] + 0.05)
            assert b.wait(f"{SOUNDING}.join() === '{two}'", 3), (k, b.js(SOUNDING))
        go(b, nth(WRONG))
        assert b.wait(f"{LIT} === {WRONG}") and b.js(SOUNDING) == []


@in_chromium
def test_a_press_on_a_line_goes_to_where_it_is_sung_the_nearest_time(conn, cfg, song, tmp_path):
    words = "#sheet > .sec:nth-of-type(%d) > p.l:nth-of-type(%d) .y"
    with opened(cfg, tmp_path) as b:
        b.click(words % (1, 3))
        assert not b.js(OPEN)  # nothing plays: nothing to go to
        b.click("#play")
        assert sounds(b)
        b.click("#player-go")
        b.click(words % (1, 3))
        assert b.wait(f"Math.abs({AUDIO}.currentTime - {AT[2]}) < 0.05 && {LIT} === 2", 3), b.js(f"{AUDIO}.currentTime")
        go(b, nth(23))
        assert b.wait(f"{LIT} === {SUNG[23]}", 3)
        b.click(words % (2, 2))
        assert b.wait(f"Math.abs({AUDIO}.currentTime - {AT[17]}) < 0.05 && {LIT} === 9", 3), b.js(f"{AUDIO}.currentTime")


# --- a chart's bar and beat --------------------------------------------------------------------------------------------

BARS = [("G", 4), ("D", 2), ("Em", 3), ("C", 4), ("Am", 4), ("D", 5), ("Em", 4), ("F", 4),
        ("Am", 4), ("D", 4), ("Em", 2), ("F", 4)]  # the last four written as the row before them, played twice
CHART = played(BARS, beat=0.4)
SLOT = """(() => {
  const cells = [...document.querySelectorAll('#sheet .barcell')], lit = [...document.querySelectorAll('#sheet .sounding')];
  if (lit.length !== 1) return null;
  const cell = lit[0].closest('.barcell');
  return [cells.indexOf(cell), [...cell.children].indexOf(lit[0]), cell.children.length];
})()"""


def charted(conn, cfg, heard):
    """A song whose only sheet is the chart made from its recording."""
    made = rendered_song(conn, cfg, auto=True)
    give(conn, cfg, made, heard, raw={"lyrics": "none"})
    text = build_sheet(heard.segments, title=made.title, artist=made.artist, beats=heard.beats, downbeats=heard.downbeats)
    vid = conn.execute("SELECT id FROM versions WHERE song_id = ? AND provider = 'auto'", (made.id,)).fetchone()[0]
    keep_file(conn, cfg.library_dir, song=made, version_id=vid, name="sheet (auto).txt", data=text.encode("utf-8"), rank=1)
    assert render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    return made


@pytest.fixture
def chart(conn, cfg):
    return charted(conn, cfg, CHART)


AUTO = PATH.replace("sheet.html", "sheet (auto).html")


@in_chromium
def test_a_charts_beats_light_one_by_one_in_bars_as_long_as_they_were_heard(conn, cfg, chart, tmp_path):
    with opened(cfg, tmp_path, path=AUTO) as b:
        b.click("#play")
        assert sounds(b) and not b.js(SHOWN % "beats")
        b.click("#player-go")
        beat = 0
        for bar, (_, count) in enumerate(BARS):
            cell = bar if bar < 8 else bar - 4  # the row's second time: its slots gone through as evenly as they come
            slots = BARS[cell][1]
            for k in range(count):
                go(b, CHART.beats[beat] + 0.03)
                said = f"[{cell},{k * slots // count},{slots}]"
                assert b.wait(f"JSON.stringify({SLOT}) === '{said}'", 3), (bar, k, b.js(SLOT))
                beat += 1


@in_chromium
def test_a_bars_second_chord_stands_on_the_beat_it_was_heard_on(conn, cfg, tmp_path):
    heard = played([("G", 4), ("D", 3), ("A", 1), ("Em", 2), ("C", 1), ("G", 4)], beat=0.4)
    for bar in (("D", 3), ("Em", 2)):  # the chord after each is no bar of its own: it changes within it
        del heard.downbeats[heard.downbeats.index(next(s.end for s in heard.segments if s.label == bar[0]))]
    charted(conn, cfg, heard)
    with opened(cfg, tmp_path, path=AUTO) as b:
        cells = "[...document.querySelectorAll('#sheet .barcell')].map((c) => [...c.children].map((e) => e.textContent))"
        assert b.js(cells) == [["G", "·", "·", "·"], ["D", "·", "·", "A"], ["Em", "·", "C"], ["G", "·", "·", "·"]]


@in_chromium
def test_a_press_on_a_charts_beat_goes_there(conn, cfg, chart, tmp_path):
    with opened(cfg, tmp_path, path=AUTO) as b:
        b.click("#play")
        assert sounds(b)
        b.click("#player-go")
        b.js("document.querySelectorAll('#sheet .barcell')[5].children[3].setAttribute('id', 'there')")
        b.click("#there")
        at = CHART.beats[sum(n for _, n in BARS[:5]) + 3]
        assert b.wait(f"Math.abs({AUDIO}.currentTime - {at}) < 0.05 && JSON.stringify({SLOT}) === '[5,3,5]'", 3), b.js(SLOT)
        # Em's second time, two beats long: its fourth slot is its last beat, never one past it (the song's end, at worst)
        go(b, CHART.beats[sum(n for _, n in BARS[:10])] + 0.03)
        b.js("document.querySelectorAll('#sheet .barcell')[6].children[3].setAttribute('id', 'last')")
        b.click("#last")
        at = CHART.beats[sum(n for _, n in BARS[:10]) + 1]
        assert b.wait(f"Math.abs({AUDIO}.currentTime - {at}) < 0.05 && JSON.stringify({SLOT}) === '[6,2,4]'", 3), b.js(SLOT)


# --- the page goes with the song -----------------------------------------------------------------------------------------


@in_chromium
def test_the_line_sung_is_kept_in_sight_down_the_page_and_up_again(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        for k in (14, 17, 25, 1):  # down, up to the chorus, down past it, and back to the start
            go(b, nth(k))
            assert b.wait(f"{LIT} === {SUNG[k]} && {IN_SIGHT}", 4), (k, b.js(LIT))
            # The bar, out of the way as it plays, isn't brought back by a page that moves by itself.
            assert b.js("document.getElementById('bar').getBoundingClientRect().top >= innerHeight"), k


@in_chromium
@pytest.mark.parametrize("hand", ["wheel", "scrollbar"])
def test_a_page_moved_by_hand_stays_there_the_music_playing_on_and_then_follows_again(conn, cfg, song, tmp_path, hand):
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        go(b, nth(13))
        assert b.wait(f"{IN_SIGHT} && scrollY > 200", 4)
        if hand == "wheel":
            for _ in range(6):
                b.send("Input.dispatchMouseEvent", type="mouseWheel", x=195, y=300, deltaX=0, deltaY=-400)
        else:  # its bar, Page Up, a search in the page: the scroll alone says so
            b.js("window.scrollTo(0, 0)")
        assert b.wait("scrollY < 5", 3)
        # a phone's browser shows or hides its address as you scroll: the window another height, the hand the same
        b.send("Emulation.setDeviceMetricsOverride", width=390, height=790, deviceScaleFactor=1, mobile=True)
        assert b.js(f"new Promise((r) => setTimeout(() => r(scrollY < 5 && !{IN_SIGHT} && !{AUDIO}.paused), 1500))")
        assert b.wait(f"scrollY > 200 && {IN_SIGHT}", 9) and b.js(f"!{AUDIO}.paused")


@in_chromium
def test_the_phone_turned_as_it_plays_is_no_hand_on_the_page(conn, cfg, song, tmp_path):
    """The browser scrolls as it turns the page: the song is followed on, at once, and the bar stays away."""
    third = """(() => { const line = document.querySelector('#sheet .sung'), foot = document.getElementById('player');
      return line && Math.abs(line.getBoundingClientRect().top - foot.getBoundingClientRect().top / 3) < 8; })()"""
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        b.js(f"{AUDIO}.playbackRate = 0.3")
        go(b, nth(12))
        assert b.wait(third, 4)
        for width, height in ((844, 390), (390, 844)):
            b.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=True)
            assert b.wait(f"innerWidth === {width}") and b.wait(third, 3), width
        assert settled(b, "away")


@in_chromium
def test_a_press_that_goes_somewhere_leaves_the_bar_away_and_any_other_brings_it_back_a_while(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b) and settled(b, "away")
        b.click("#sheet > .sec:nth-of-type(1) > p.l:nth-of-type(3) .y")
        assert sounds(b, AT[2]) and settled(b, "away")
        b.click("#sheet > .sec:nth-of-type(1) > h2")
        assert b.wait("Math.abs(document.getElementById('bar').getBoundingClientRect().bottom - "
                      "document.getElementById('player').getBoundingClientRect().top) < 1", 3)  # standing on the player
        assert b.wait("document.getElementById('bar').getBoundingClientRect().top >= innerHeight", 9)
        # And once a pane it opened is closed by Back, which no hand on the page says, however long it was open.
        b.click("#sheet > .sec:nth-of-type(1) > h2")
        b.click("#more")
        b.js("new Promise((r) => setTimeout(r, 4500))")
        assert b.js("document.documentElement.dataset.dock") == "panel"
        b.js("history.back()")
        assert b.wait("document.getElementById('panel').hidden") and settled(b, "away")
        assert b.js(f"!{AUDIO}.paused")


@in_chromium
def test_with_reduced_motion_the_page_jumps_to_the_line_and_never_glides(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path) as b:
        b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        b.click("#play")
        assert sounds(b)
        b.js(f"{AUDIO}.playbackRate = 0.1")
        at = b.js(f"""new Promise((done) => {{
          const seen = new Set(), until = performance.now() + 700;
          {AUDIO}.currentTime = {nth(14)};
          const look = () => {{
            seen.add(Math.round(scrollY));
            if (performance.now() < until) requestAnimationFrame(look);
            else done([...seen]);
          }};
          look();
        }})""")
        assert b.js(f"{LIT} === {SUNG[14]} && {IN_SIGHT}") and len(at) == 2, at


@in_chromium
def test_where_no_line_has_a_time_the_page_reaches_its_end_with_the_song(conn, cfg, song, tmp_path):
    update_song(conn, song.id, lyrics_json=None, lyrics_status="missing")
    assert render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    last = ("(() => { const l = [...document.querySelectorAll('#sheet > .sec > p.l')].at(-1).getBoundingClientRect();"
            " return l.top >= 0 && l.bottom <= document.getElementById('player').getBoundingClientRect().top; })()")
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b) and not b.js(last) and b.js(LIT) is None
        go(b, HEARD.duration / 2)
        assert b.wait("scrollY > 100", 4) and not b.js(last)
        b.js(f"{AUDIO}.playbackRate = 0.3")
        go(b, HEARD.duration * 0.96)
        assert b.wait(last, 4) and b.js(f"!{AUDIO}.paused")


@in_chromium
def test_played_again_from_the_start_the_page_is_back_at_the_songs(conn, cfg, song, tmp_path):
    first = "document.querySelector('#sheet > .sec > p.l').getBoundingClientRect().top"
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        go(b, HEARD.duration - 0.6)
        assert b.wait(f"{first} < 0", 4)
        assert b.wait(f"{AUDIO}.paused && {AUDIO}.currentTime === 0", 5)
        b.js(f"{AUDIO}.playbackRate = 0.1")
        b.click("#player-go")
        assert b.wait(f"!{AUDIO}.paused && {first} >= 0", 4) and b.js(LIT) is None  # before its first line is sung


@in_chromium
def test_a_song_a_laptop_shows_whole_stays_as_it_is_as_play_is_pressed(conn, cfg, song, tmp_path):
    where = ("JSON.stringify([scrollY, ...[...document.querySelectorAll('#sheet > .sec > p.l')].map((l) => {"
             " const r = l.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; })])")
    with opened(cfg, tmp_path, width=1600, height=1000, mobile=False) as b:
        assert b.js("Number(document.documentElement.dataset.columns) > 1")
        before = b.js(where)
        b.click("#play")
        assert sounds(b)
        for k in (2, 26, 9):
            go(b, nth(k))
            assert b.wait(f"{LIT} === {SUNG[k]} && {IN_SIGHT}", 4), k
        assert b.js(where) == before


@in_chromium
def test_a_song_in_columns_past_the_windows_foot_keeps_them_each_line_brought_in_sight(conn, cfg, song, tmp_path):
    columns = ("JSON.stringify([...document.querySelectorAll('#sheet > .sec > p.l')]"
               ".map((l) => Math.round(l.getBoundingClientRect().left)))")
    with opened(cfg, tmp_path, width=1600, height=720, mobile=False) as b:
        assert b.js("Number(document.documentElement.dataset.columns) > 1")
        before = b.js(columns)
        b.click("#play")
        assert sounds(b)
        for k in (15, 1, 27):  # the first column's foot, its head, the last one's foot
            go(b, nth(k))
            assert b.wait(f"{LIT} === {SUNG[k]} && {IN_SIGHT}", 4), k
        b.click("#player-go")
        b.js("scrollTo(0, 0)")
        b.click("#t-up")
        b.click("#t-down")  # laid out again, as every change of the key does
        assert b.js(OPEN) and b.js(columns) == before


@in_chromium
def test_a_song_all_in_sight_stays_where_it_is(conn, cfg, chart, tmp_path):
    with opened(cfg, tmp_path, path=AUTO, width=390, height=700) as b:
        assert b.js("document.documentElement.scrollHeight > innerHeight + 100")  # the page itself could move
        b.click("#play")
        assert sounds(b)
        go(b, CHART.beats[-1])
        assert b.wait(f"({SLOT} || [])[0] === {len(BARS) - 5}")
        assert b.js("new Promise((r) => setTimeout(() => r(scrollY), 400))") == 0


# --- beside the page's own sounds -------------------------------------------------------------------------------------------

SYNTH = """(() => {
  window.synths = 0;
  const Real = window.AudioContext;
  window.AudioContext = class extends Real { constructor(...args) { super(...args); window.synths++; } };
})()"""


@in_chromium
def test_a_chord_tapped_shows_its_card_in_silence_while_the_recording_plays(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path, before=SYNTH) as b:
        b.click("#play")
        assert sounds(b)
        b.click("#sheet .c")
        assert b.wait(SHOWN % "card") and b.js("synths") == 0 and sounds(b)
        b.click("#player-go")
        assert b.wait(f"{AUDIO}.paused")
        b.click("#sheet .c")
        assert b.wait("synths > 0")  # paused, it sounds as ever


@in_chromium
def test_a_progression_played_pauses_the_recording(conn, cfg, song, tmp_path):
    with opened(cfg, tmp_path, width=1440, height=900, mobile=False) as b:
        b.click("#play")
        assert sounds(b)
        harmony_tab(b)
        b.click("#harmony .prog-play")
        assert b.wait(f"{AUDIO}.paused") and b.js(OPEN)


@in_chromium
def test_the_chord_sounding_is_shown_with_its_shape_while_it_plays(conn, cfg, song, tmp_path):
    card = "document.getElementById('player-card')"
    with opened(cfg, tmp_path) as b:
        b.click("#play")
        assert sounds(b)
        for k, (one, _) in ((2, PAIRS[2]), (5, PAIRS[1])):  # line 5 is written with other chords: the one heard shows
            go(b, nth(k, 0.03))
            assert b.wait(f"!{card}.hidden && {card}.textContent.includes('{one}') && {card}.querySelector('svg') !== null",
                          3), (k, b.js(f"{card}.textContent"))
        b.click("#player-go")
        assert b.wait(f"{card}.hidden")
