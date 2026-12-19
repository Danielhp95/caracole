"""The overlay's Harmony tab (overlay.js, viewer.js, viewer.css): "Guitar | Harmonica | Harmony" in the rail from
1200 px and in the phone's sheet of necks, on a sheet whose key caracole can tell (a harmonica tab's page has none).

Under the key the numerals are read in, it heads with the key's neck (its scale, or its pentatonic box), which the
Guitar tab then leaves out, then the tempo and a row a progression (the spec's 4B: the sections whose numerals, as
shown, agree, in the order of each one's first part): its numerals, one cycle, the times it is played (and how many of
those vary it) where every part plays it so, one muted line of its colours (each with what it is often heard as), its
name, the named progressions it plays within it and how it ends, its parts as chips, and its songs and those of each
colour that is a chip of the library page. A part chip marks the row's parts in the sheet (test_viewer_found.py's
marks) and goes to its part; ▶ plays the row's first part with strum.js's synthesis. Leaving the tab (another tab, ✕,
Escape, Hide, the window narrowed past the rail) stops it, as closing the Harmony panel did; the settings have no
Harmony row. The tests drive the page in Chromium on real time (helpers/browser.py's ``Browser``);
test_viewer_sound.py records what it plays."""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from helpers.browser import in_chromium
from helpers.viewer_pages import (AXIS, LEAVE_HARMONY, address, found_sections, harmony_tab, pill, show, tags,
                                  viewer, written)


PHONE = {"width": 390, "height": 844, "mobile": True}
DESKTOP = {"width": 1280, "height": 800, "mobile": False}

SONG = ("{title: Progressions}\n{artist: Synthetic}\n{key: C}\n"
        "{comment: Verse}\n" + "[C]made [G]up [Am]words [F]here\n" * 4 + "\n"
        "{comment: Chorus}\n[F]and [G]the [C]cho[Am]rus\n[F]ends [G]at [C]home\n\n"
        "{comment: Riff}\n[N.C.]no chords here\n\n"
        "{comment: Bridge}\n[Am]down [G]the [F]stairs [E7]again\n")
NO_KEY = "{title: Riffs}\n{artist: Synthetic}\n{capo: 1}\n{comment: Verse}\n[N.C.]Made up [Xq]words\n"

# What the Harmony tab lists, a row a progression, and where it is; None while it isn't drawn. A row's ``about`` is
# its name, what it contains and how it ends, ``line`` its whole muted line (its colours first), ``parts`` its chips.
HARMONY = """(() => { const h = document.querySelector('#necks #harmony'); if (!h) return null;
  const box = (el) => { const r = el.getBoundingClientRect();
    return {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right)}; };
  const rail = document.getElementById('necks'), kn = h.querySelector('.kn');
  return {box: box(h), rail: box(rail), sheet: rail.dataset.sheet || null,
    showing: rail.querySelector('#necks-showing') ? rail.querySelector('#necks-showing').dataset.now : null,
    key: document.getElementById('harmony-key').textContent,
    neck: kn ? kn.querySelector('.kn-name').textContent : null,
    // the key's neck first, before the tempo and the progressions
    first: Boolean(kn) && [...h.querySelectorAll('.kn, #tempo-row, #progs')][0] === kn,
    tempo: !document.getElementById('tempo-row').hidden, bpm: document.getElementById('bpm').textContent,
    rows: [...h.querySelectorAll('.prog')].map((li) => ({
      parts: [...li.querySelectorAll('.prog-parts > .part')].map((c) => c.textContent),
      numerals: [...li.querySelectorAll('.prog-nums .pn')].map((n) => n.textContent),
      repeats: li.querySelector('.prog-x') ? li.querySelector('.prog-x').textContent : '',
      about: li.querySelector('.prog-what').textContent, line: li.querySelector('.prog-about').textContent,
      play: !li.querySelector('.prog-play').hidden,
      songs: li.querySelector('.prog-songs').getAttribute('href'),
      named: [...li.querySelectorAll('.prog-named')].map((a) => [a.textContent, a.getAttribute('href')]),
      colours: [...li.querySelectorAll('.prog-colour')].map((c) => c.textContent),
      colourSongs: [...li.querySelectorAll('.prog-col')].map((a) => [a.textContent, a.getAttribute('href')])})),
    none: !document.getElementById('progs-none').hidden,
    focus: document.activeElement ? document.activeElement.id : '', panel: !document.getElementById('panel').hidden,
    inside: rail.scrollWidth <= rail.clientWidth, page: document.documentElement.scrollWidth}; })()"""
# A stand-in for HV3's synthesis (strum.js: window.caracoleSound), noting what it is asked to play.
FAKE_SOUND = """window.caracoleSound = {available: true, stop() {},
  play(chords, options) { window.asked = {chords, bpm: options.bpm}; window.playing = options;
    options.onChord(0);
    return {playing: true, stop() { window.stopped = true; options.onEnd(false); }}; }};"""
PLAY = "document.querySelectorAll('#harmony .prog-play')[0].click()"
SAID = "document.querySelectorAll('#harmony .prog-play')[0].getAttribute('aria-label')"


def tab(b, name: str) -> None:
    """Showing set to ``name``, once its pane shows."""
    show(b, name)


# --- the page as written --------------------------------------------------------------------------------------------


# --- the tab, and the key's neck --------------------------------------------------------------------------------------


# --- playing a progression --------------------------------------------------------------------------------------------


@in_chromium
def test_play_asks_the_synthesis_for_the_progression_and_marks_the_chord_playing(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.js(FAKE_SOUND)
        harmony_tab(b)
        shown = b.js(HARMONY)
        b.js(PLAY)
        asked = b.js("window.asked")
        marked = b.js("[...document.querySelectorAll('#harmony .prog')[0].querySelectorAll('.prog-ch.on .pn')].map((n) => n.textContent)")
        label = b.js(SAID)
        b.js("window.playing.onChord(5)")
        later = b.js("[...document.querySelectorAll('#harmony .prog')[0].querySelectorAll('.prog-ch.on .pn')].map((n) => n.textContent)")
        shapes = b.js("""(() => { const d = JSON.parse(document.getElementById('song').textContent);
          const rep = d.chords[0]; return d.voicings[rep[3]][rep[0]][0]; })()""")
        b.click("#bpm-up")
        tempo = b.js("document.getElementById('bpm').textContent")
        b.js(PLAY)  # ■
        stopped = b.js(f"[window.stopped, {SAID}]")
    assert shown["tempo"] and all(r["play"] for r in shown["rows"])
    assert asked["bpm"] == 80 and len(asked["chords"]) == 4 * 4  # a chord a bar, the cycle four times
    # with the guitar's strings and its sound (strum.js: the default tuning and voice)
    assert asked["chords"][0] == {"position": shapes, "capo": 0, "tuning": [40, 45, 50, 55, 59, 64], "voice": "guitar"}
    assert marked == ["I"] and later == ["V"] and label == "Stop"
    assert tempo == "85"
    assert stopped == [True, "Play I–V–vi–IV"]  # the row's numerals


@in_chromium
@pytest.mark.parametrize("change", ["t-up", "capo-up"])
def test_a_progression_playing_stops_once_the_song_is_played_otherwise(tmp_path, change):
    """Transposed in the bar (or the capo moved) while a progression plays: it stops, ■ back to ▶, never going on in
    chords the page no longer shows."""
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.js(FAKE_SOUND)
        harmony_tab(b)
        b.js(PLAY)
        playing = b.js(SAID)
        b.js("window.stopped = false")
        b.js(f"document.getElementById('{change}').click()")
        after = b.js(f"[window.stopped, {SAID}]")
    assert playing == "Stop"
    assert after == [True, "Play I–V–vi–IV"], after


@in_chromium
def test_leaving_the_tab_stops_the_progression(tmp_path):
    # On a phone: another tab, then ✕, then Escape, each with the verse playing.
    stops = []
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.js(FAKE_SOUND)
        for leave in (lambda: tab(b, "guitar"), lambda: b.js("document.querySelector('#necks .ov-close').click()"),
                      lambda: b.press("Escape")):
            harmony_tab(b)
            b.js(f"window.stopped = false; {PLAY}")
            assert b.js(SAID) == "Stop"
            leave()
            stops.append(b.js("[window.stopped, document.querySelector('#necks #harmony') === null]"))
    # On a laptop: Hide, then the window narrowed past the rail.
    with viewer(tmp_path, written(tmp_path, SONG, name="Laptop"), **DESKTOP) as b:
        b.js(FAKE_SOUND)
        harmony_tab(b)
        b.js(f"window.stopped = false; {PLAY}")
        b.click("#necks .nk-hide")
        stops.append(b.js("[window.stopped, document.querySelector('#necks #harmony') === null]"))
        b.click("#necks-toggle")
        assert b.wait("document.querySelector('#necks #harmony') !== null")  # back on its tab
        b.js(f"window.stopped = false; {PLAY}")
        b.send("Emulation.setDeviceMetricsOverride", width=1100, height=800, deviceScaleFactor=1, mobile=False)
        assert b.wait("document.getElementById('necks').hidden")
        stops.append(b.js("[window.stopped, document.querySelector('#necks #harmony') === null]"))
    assert stops == [[True, True]] * 5


# --- the song's tempo -------------------------------------------------------------------------------------------------

# SONG as an auto sheet's head states its tempo: a line alone before its first section (viewer/sheet.py _TEMPO).
TIMED = SONG.replace("{key: C}\n", "{key: C}\nTempo: 96 bpm\n", 1)
WORDS = "document.querySelector('#tempo-words').textContent"


@in_chromium
def test_play_starts_at_the_tempo_the_sheet_states_and_says_it_is_the_songs(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG, name="Plain")) as b:
        b.js(FAKE_SOUND)
        harmony_tab(b)
        plain = [b.js(HARMONY), b.js(WORDS)]
        b.js(PLAY)
        plain.append(b.js("window.asked.bpm"))
    with viewer(tmp_path, written(tmp_path, TIMED, name="Timed")) as b:
        b.js(FAKE_SOUND)
        harmony_tab(b)
        shown = b.js(HARMONY)
        said = [b.js(WORDS)]
        b.js(PLAY)
        asked = b.js("window.asked.bpm")
        b.click("#bpm-up")
        said.append([b.js("document.getElementById('bpm').textContent"), b.js(WORDS)])
        b.click("#bpm-down")
        said.append([b.js("document.getElementById('bpm').textContent"), b.js(WORDS)])
    assert plain[0]["bpm"] == "80" and plain[1:] == ["1 chord a bar", 80]  # no tempo stated: as ever
    assert shown["bpm"] == "96" and asked == 96
    assert [r["parts"] for r in shown["rows"]] == [r["parts"] for r in plain[0]["rows"]]  # the line plays nothing
    assert said == ["the song's · 1 chord a bar", ["101", "1 chord a bar"],
                    ["96", "the song's · 1 chord a bar"]]


# --- a row a progression, its parts as chips (the spec's 4B) ---------------------------------------------------------

# AXIS (helpers/viewer_pages.py): Verse plays the axis loop from vi, Chorus 1 and Chorus 3 from I, Chorus 2 I–IV;
# its parts "Verse", "Chorus 1", "Chorus 2", "Chorus 3".

LIT = "[...document.querySelectorAll('#harmony .part[aria-pressed=\"true\"]')].map((c) => c.textContent)"
CURRENT = "[...document.querySelectorAll('#harmony .part[aria-current=\"true\"]')].map((c) => c.textContent)"
PANE = "Math.round(document.getElementById('necks').getBoundingClientRect().top)"


@contextmanager
def harmony_open(tmp_path, cho: str, fragment: str = "", **size):
    """The sheet of ``cho`` opened at ``fragment`` on its Harmony tab, on a phone unless ``size`` says otherwise."""
    with viewer(tmp_path, written(tmp_path, cho) + fragment, **(size or PHONE)) as b:
        harmony_tab(b)
        yield b


def press_part(b, name: str) -> None:
    b.js(f"[...document.querySelectorAll('#harmony .part')].find((c) => c.textContent === {name!r}).click()")


@in_chromium
def test_a_part_chip_marks_its_rows_parts_and_goes_to_it(tmp_path):
    with harmony_open(tmp_path, AXIS) as b:
        pane = b.js(PANE)
        b.js("document.querySelector('#harmony .part[data-f=\"part:3\"]').focus()")  # Chorus 3, from the keyboard
        press_part(b, "Chorus 3")
        assert found_sections(b) == [1, 3] and tags(b) == ["Axis", "Axis"]  # its words: the row's first colour
        assert b.js(LIT) == ["Chorus 1", "Chorus 3"] and b.js(CURRENT) == ["Chorus 3"]
        assert address(b) == "parts=1,3&part=3&lens=Axis" and pill(b) is None  # hidden while Harmony shows
        assert b.wait("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3].querySelector('h2.lbl')"
                      ".getBoundingClientRect(); return h.top >= 0 && h.top < 80; })()")
        assert b.js(PANE) == pane  # the pane stays at its height
        assert b.js("document.activeElement.dataset.f") == "part:3"  # the focus stays on the chip
        b.js(LEAVE_HARMONY)
        assert b.wait("document.querySelector('#necks #harmony') === null"
                      " && document.getElementById('necks').getAnimations().length === 0")
        assert pill(b) == "Axis · part 2 of 2"  # back as the pane closes, at the chip's part


# A loop of fourteen chords no colour names, in two parts: a row whose chip's words, its numerals, run past 40 code
# points.
LOOP = "[C]a [Dm]b [Em]c [F]d [G]e [Am]f [Bdim]g [G]h [F]i [Em]j [Dm]k [C]l [Am]m [F]n\n"
LONG = ("{title: T}\n{key: C}\n" + ("{comment: Verse}\n" + LOOP * 2) * 2)


@in_chromium
def test_a_chips_words_are_cut_as_an_addresss_so_a_reload_shows_the_same(tmp_path):
    with harmony_open(tmp_path, LONG) as b:
        numerals = b.js("[...document.querySelectorAll('#harmony .prog-nums .pn')].map((n) => n.textContent).join('–')")
        press_part(b, "Verse 2")
        pressed = tags(b)
        b.js(LEAVE_HARMONY)
        b.leave("location.reload()")
        assert b.wait("document.documentElement.dataset.ready === '1' && document.getElementById('found-pill') !== null")
        reloaded = tags(b)
    assert len(numerals) > 40, numerals  # the case this is about
    assert pressed == reloaded == [numerals[:40]] * 2, (pressed, reloaded)


# Each chip of the first row that shows, as it reads: the chord, then its numeral.
CHIPS = """[...document.querySelector('#harmony .prog').querySelectorAll('.prog-ch')].filter((c) => c.checkVisibility())
  .map((c) => c.textContent)"""


@in_chromium
def test_each_chord_shows_with_its_numeral_and_follows_the_transposition(tmp_path):
    with harmony_open(tmp_path, SONG) as b:
        first = b.js(CHIPS)
        b.js("document.getElementById('t-up').click()")
        up = b.js(CHIPS)
    assert first == ["C I", "G V", "Am vi", "F IV"]
    assert up == ["C# I", "G# V", "A#m vi", "F# IV"] or up == ["Db I", "Ab V", "Bbm vi", "Gb IV"]


@in_chromium
def test_a_rows_chevron_unfolds_its_songs_and_the_rest_of_a_long_progression(tmp_path):
    long = "{title: T}\n{key: C}\n{comment: Verse}\n" + LOOP + "[G]o [Em]p [Dm]q [Am]r\n"
    songs = "document.querySelector('#harmony .prog-songs').checkVisibility()"
    fold = "document.querySelector('#harmony .prog-fold')"
    with harmony_open(tmp_path, long) as b:
        folded = [len(b.js(CHIPS)), b.js(songs), b.js(f"{fold}.getAttribute('aria-expanded')")]
        b.js(f"{fold}.click()")
        b.js("document.getElementById('bpm-up').click()")
        unfolded = [len(b.js(CHIPS)), b.js(songs), b.js(f"{fold}.getAttribute('aria-expanded')")]
        show(b, "guitar")
        harmony_tab(b)
        back = b.js(songs)
    assert folded == [16, False, "false"] and unfolded == [18, True, "true"] and back
