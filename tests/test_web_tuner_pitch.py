"""tuner_pitch.js, what the tuner hears, in Chromium over made sounds (helpers/tuner.py): every note of a piano at the
rates microphones have, what is no note, a string dying away over its own octave and a hum, strings struck while others
ring, and the readings made steady.
The figures in it were chosen on recordings of real strings (docs/superpowers/specs/2026-12-31-tuner-design.md, "How it
hears"), which are not in the repository."""

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.tuner import heard, ready

pytestmark = CHROMIUM_MARKS

E2, A2, D3, E3, G3, A3, B3, E4, A4 = 40, 45, 50, 52, 55, 57, 59, 64, 69


@pytest.fixture(scope="module")
def _one_browser():
    held = []
    yield held
    for browser in held:
        browser.close()


@pytest.fixture
def page(_chromium, _one_browser, tmp_path_factory):
    # One page for the module: tuner_pitch.js is a pure function of what each test gives it.
    if not _one_browser:
        try:
            _one_browser.append(Browser(tmp_path_factory.mktemp("chrome")))
        except BrowserError as e:
            pytest.skip(f"chromium couldn't run: {e}")
        ready(_one_browser[0])
    return _one_browser[0]


def notes(readings):
    """The notes shown, each once in a row: [None, 45, None]."""
    out = []
    for reading in readings:
        if not out or out[-1] != reading["note"]:
            out.append(reading["note"])
    return out


@pytest.mark.parametrize("rate", [16000, 44100, 48000, 96000])
def test_every_note_of_a_piano_is_heard_within_a_cent(page, rate):
    # A note with no fundamental at all is heard by what its partials share, up to where they are too few. A headset's
    # 16 kHz, where a top note's period is four samples, is held to C6, far above any string it would tune.
    top = 84 if rate == 16000 else 108
    wrong = heard(page, f"""
      const rate = {rate}, read = caracolePitch.detector(caracolePitch.size(rate)), wrong = [];
      for (const timbre of Object.keys(made.PARTIALS)) {{
        for (let note = 23; note <= Math.min({top}, {{ missing: 93, weak: 96 }}[timbre] || 108); note++) {{
          for (const off of [0, 37]) {{
            const hertz = 440 * 2 ** ((note - 69 + off / 100) / 12);
            const {{ hertz: got, clear }} = read(made.tone(rate, hertz, timbre), rate, 0);
            const cents = 1200 * Math.log2(got / hertz);
            if (!(Math.abs(cents) < 1 && clear > 0.9)) wrong.push([timbre, note, off, got, clear]);
          }}
        }}
      }}
      return wrong;""")
    assert wrong == []


def test_the_window_is_a_size_an_analyser_takes_and_long_enough_for_the_lowest_note(page):
    for rate in (8000, 16000, 22050, 44100, 48000, 96000, 192000, 384000):
        size = heard(page, f"return caracolePitch.size({rate});")
        assert size & (size - 1) == 0 and 32 <= size <= 32768, (rate, size)
        assert size / rate > 2.5 / 30.87 or size == 32768, (rate, size)


@pytest.mark.parametrize("sound", [
    "() => 0",  # silence
    "(() => { const n = made.hiss(1); return () => 0.02 * n(); })()",  # hiss
    "(() => { const n = made.hiss(2); let low = 0; return () => 0.3 * (low += 0.01 * (n() - low)); })()",  # a room's
    "(t) => 0.001 * Math.sin(2 * Math.PI * 50 * t)",  # mains hum, as faint as a quiet room's
], ids=["silence", "hiss", "a room", "a faint hum"])
def test_what_is_no_note_shows_none(page, sound):
    assert notes(heard(page, f"return made.listen(made.sound(5, {sound}));")) == [None]


def test_a_note_shows_soon_after_it_is_struck(page):
    readings = heard(page, """const n = made.hiss(3);
      return made.listen(made.sound(3, (t) => 0.0005 * n() + made.pluck(t - 1, 110, [0.1, 0.05], [1.5, 1])));""")
    assert notes(readings) == [None, A2]
    first = next(r for r in readings if r["note"] is not None)
    assert 1000 < first["ms"] <= 1450


def test_a_string_dying_away_under_its_own_octave_keeps_its_name(page):
    # Its fundamental is gone in a second and its octave rings on: a reading by itself says E3.
    alone, readings = heard(page, """const string = made.sound(4, (t) =>
        made.pluck(t, 82.41, [0.1, 0.06, 0.012], [0.6, 3, 3]));
      const end = caracolePitch.detector(8192)(string.subarray(-8192), 48000, 0);
      return [end.hertz, made.listen(string)];""")
    assert abs(alone - 164.82) < 1
    assert notes(readings) == [None, E2]


def test_the_octave_struck_anew_is_the_octave(page):
    readings = heard(page, """return made.listen(made.sound(4, (t) =>
      made.pluck(t, 82.41, [0.1, 0.05], [1, 1]) + made.pluck(t - 2, 164.81, [0.1, 0.05], [1, 1])));""")
    assert notes(readings) == [None, E2, E3]


@pytest.mark.parametrize("first, then", [
    (E2, A2), (A2, E2), (A2, D3), (D3, A2), (D3, G3), (G3, D3), (G3, B3), (B3, G3), (B3, E4), (E4, B3)])
def test_a_string_struck_while_another_rings_shows_its_own_name(page, first, then):
    # Two a fourth apart repeat together two octaves under the upper one: a low note nobody played.
    readings = heard(page, f"return made.listen(made.strings(4, [[0.2, {first}], [1.7, {then}]]));")
    assert notes(readings) == [None, first, then]
    last = [r["cents"] for r in readings if r["note"] == then and r["ringing"]][10:]
    assert len(last) > 20 and all(abs(cents) < 1 for cents in last)


@pytest.mark.parametrize("struck", [(E2, A2, D3), (D3, A2, E2), (A2, D3, G3), (G3, D3, A2)])
def test_two_strings_that_ring_on_are_both_told_from_the_next(page, struck):
    readings = heard(page, f"""return made.listen(made.strings(2.6,
      {list(struck)}.map((note, i) => [0.2 + 0.8 * i, note])));""")
    assert notes(readings) == [None, *struck]


@pytest.mark.parametrize("struck", [(E2, A2, D3, G3, B3, E4), (E4, B3, G3, D3, A2, E2)])
@pytest.mark.parametrize("apart", [0.8, 1.2, 2])
def test_the_open_strings_struck_one_after_another_each_show(page, struck, apart):
    readings = heard(page, f"""return made.listen(made.strings({6 * apart + 0.2},
      {list(struck)}.map((note, i) => [0.2 + {apart} * i, note]), 0.9));""")
    assert notes(readings) == [None, *struck]


def test_the_string_struck_last_stays_while_a_louder_one_rings_over_it(page):
    readings = heard(page, f"return made.listen(made.strings(3.5, [[0.2, {D3}, 3], [1.2, {E2}, 1.5]]));")
    assert notes(readings) == [None, D3, E2]


@pytest.mark.parametrize("off", [0, 0.06, -0.1])
def test_the_octave_of_a_string_that_still_rings_shows_as_the_octave(page, off):
    # Each of its partials is one of the lower string's: with that one taken out, next to nothing is left.
    readings = heard(page, f"return made.listen(made.strings(3, [[0.2, {A2}], [1.7, {A3 + off}, 4]]));")
    assert notes(readings) == [None, A2, A3]


def test_a_faint_hum_never_takes_over_from_a_string_that_died_away(page):
    # Louder than what keeps a note ringing, fainter than what begins one.
    readings = heard(page, """return made.listen(made.sound(8, (t) =>
      made.pluck(t, 110, [0.05, 0.03], [0.4, 0.3]) + 0.0017 * Math.sin(2 * Math.PI * 50 * t)));""")
    assert notes(readings) == [None, A2, None]


def test_a_hum_that_was_always_there_shows_nothing_and_a_string_over_it_its_own_name(page):
    readings = heard(page, """return made.listen(made.sound(12, (t) =>
      made.pluck(t - 2, 110, [0.05, 0.03], [0.8, 0.5]) + 0.003 * Math.sin(2 * Math.PI * 50 * t)));""")
    assert notes(readings) == [None, A2, None]


def test_a_note_slurred_to_from_another_shows(page):
    readings = heard(page, """return made.listen(made.sound(3, (t) =>
      0.05 * Math.sin(2 * Math.PI * (t < 1.5 ? 440 * t : 660 + 493.88 * (t - 1.5)))));""")
    assert notes(readings) == [None, A4, A4 + 2]


def test_a_stray_reading_or_two_shows_nothing(page):
    shown = heard(page, """const e = caracolePitch.ear(), out = [];
      const give = (hertz, now) => out.push((e.hear({ hertz, clear: 0.95, level: 0.05 }, now) || {}).note);
      [110, 110, 110, 110, 293.7, 293.7, 110, 220, 110].forEach((hertz, i) => give(hertz, 50 * i));
      return out.map((note) => note || null);""")
    assert shown == [None, None, A2, A2, A2, A2, A2, A2, A2]


def test_a_note_grows_old_while_somebody_talks_over_it(page):
    # Clear sounds, each of another pitch than the last: no note, and the one before them rings no more.
    told = heard(page, """const e = caracolePitch.ear();
      let now = 0;
      const give = (hertz) => e.hear({ hertz, clear: 0.95, level: 0.05 }, now += 50);
      const talk = (ms) => {
        let last;
        for (const end = now + ms; now < end;) last = give(now % 100 ? 170 : 215);
        return last;
      };
      for (let i = 0; i < 20; i++) give(110);
      const soon = talk(500), later = talk(3000);
      return [soon.note, soon.ringing, later];""")
    assert told == [A2, False, None]


def test_in_tune_is_said_once_it_is_held_and_unsaid_past_five_cents(page):
    told = heard(page, """const e = caracolePitch.ear(), out = [];
      let now = 0;
      const give = (cents, ms) => {
        let last = null;
        for (const end = now + ms; now < end; now += 50) {
          last = e.hear({ hertz: 440 * 2 ** (cents / 1200), clear: 0.95, level: 0.05 }, now);
        }
        out.push([cents, last.side, last.tuned, Math.round(last.cents)]);
      };
      give(-20, 1000); give(1, 250); give(1, 1000); give(4, 1000); give(8, 1000); give(4, 1000); give(0, 1500);
      return out;""")
    assert [(cents, side, tuned) for cents, side, tuned, _ in told] == [
        (-20, -1, False), (1, 0, False), (1, 0, True), (4, 0, True), (8, 1, False), (4, 1, False), (0, 0, True)]
    assert all(abs(cents - shown) <= 1 for cents, _, _, shown in told if cents != 1), told


def test_the_last_note_stays_three_seconds_as_one_no_longer_ringing(page):
    readings = heard(page, """return made.listen(made.sound(7, (t) =>
      (t < 1.5 ? made.pluck(t, 440, [0.1, 0.05], [9, 9]) : 0)));""")
    shown = [r for r in readings if r["note"] is not None]
    assert notes(readings) == [None, A4, None]
    assert 4000 <= shown[-1]["ms"] <= 4900
    assert shown[-1]["ringing"] is False and shown[-1]["tuned"] is False and abs(shown[-1]["cents"]) < 1
    assert any(r["ringing"] and r["tuned"] for r in shown)


@pytest.mark.parametrize("hertz, note, cents", [(440, 69, 0), (442, 69, 7.85), (432, 69, -31.77), (415.3, 68, 0)])
def test_a_is_440_hertz(page, hertz, note, cents):
    last = heard(page, f"""return made.listen(made.sound(1.5,
      (t) => made.pluck(t, {hertz}, [0.1, 0.05], [9, 9]))).pop();""")
    assert last["note"] == note and abs(last["cents"] - cents) < 0.5


@pytest.mark.parametrize("samples", ["[]", "[NaN]", "[1, NaN, 1]", "[Infinity]"])
def test_samples_that_are_no_numbers_end_and_show_nothing(page, samples):
    assert heard(page, f"""const read = caracolePitch.detector(8192), e = caracolePitch.ear();
      const window = new Float32Array(8192);
      window.set({samples}, 100);
      for (let i = 0; i < 9; i++) if (e.hear(read(window, 48000, i % 2 ? 110 : 0, [82, 110]), 50 * i)) return "a note";
      return "none";""") == "none"
