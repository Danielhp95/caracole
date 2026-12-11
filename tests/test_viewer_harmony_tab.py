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
from pathlib import Path

import pytest
from helpers.browser import in_chromium
from helpers.kazoo import kazoo
from helpers.targets import small_targets
from helpers.viewer_pages import (AXIS, LEAVE_HARMONY, address, found_sections, harmony_tab, members, pill, show, tags,
                                  viewer, written)

from caracole.viewer import build_viewer

PHONE = {"width": 390, "height": 844, "mobile": True}
DESKTOP = {"width": 1280, "height": 800, "mobile": False}

SONG = ("{title: Progressions}\n{artist: Synthetic}\n{key: C}\n"
        "{comment: Verse}\n" + "[C]made [G]up [Am]words [F]here\n" * 4 + "\n"
        "{comment: Chorus}\n[F]and [G]the [C]cho[Am]rus\n[F]ends [G]at [C]home\n\n"
        "{comment: Riff}\n[N.C.]no chords here\n\n"
        "{comment: Bridge}\n[Am]down [G]the [F]stairs [E7]again\n")
UNNAMED = "{title: Unnamed}\n{artist: Synthetic}\n[Am]down [G]the [F]stairs [E7]again\n[Am]down [G]the [F]stairs [E7]again\n"
IN_C = "{title: In C}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n[C]made [G]up [Am]words [F]here\n"
NO_KEY = "{title: Riffs}\n{artist: Synthetic}\n{capo: 1}\n{comment: Verse}\n[N.C.]Made up [Xq]words\n"
# A verse that plays the pop progression twice within it, and folds round one pass that varies it; a chorus on
# the Andalusian cadence, its last pass with a chord more.
NAMED = ("{title: Named}\n{artist: Synthetic}\n{key: Am}\n"
         "{comment: Verse}\n[Dm]made [C]up [G]words [Am]to [F]sing\n[Bb]and [C]more [G]of [Am]them [F]here\n\n"
         "{comment: Chorus}\n" + "[Am]la [G]la [F]la [E7]la\n" * 3 + "[Am]la [G]la [F]la [Dm]la [E7]la\n")
# A verse that plays ii–V–I, then the Andalusian cadence read in C major: a link to the songs with each.
# In C major, named with its mode: "C" alone over chords that centre on A minor is A minor (theory.bare_key)
TWO = "{title: Two}\n{artist: Synthetic}\n{key: C major}\n{comment: Verse}\n[Dm7]a [G7]b [Cmaj7]c [Am]d [G]e [F]f [E7]g\n"

# What the Harmony tab lists, a row a progression, and where it is; None while it isn't drawn. A row's ``about`` is
# its name, what it contains and how it ends, ``line`` its whole muted line (its colours first), ``parts`` its chips.
HARMONY = """(() => { const h = document.querySelector('#necks #harmony'); if (!h) return null;
  const box = (el) => { const r = el.getBoundingClientRect();
    return {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right)}; };
  const rail = document.getElementById('necks'), kn = h.querySelector('.kn');
  return {box: box(h), rail: box(rail), sheet: rail.dataset.sheet || null,
    showing: rail.querySelector('#necks-showing') ? rail.querySelector('#necks-showing').value : null,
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
TABS = "[...document.getElementById('necks-showing').options].map((o) => o.textContent)"  # Showing's entries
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


def test_the_page_has_no_harmony_panel_and_the_settings_no_harmony_row():
    html = build_viewer(SONG)
    assert 'id="harmony-open"' not in html and 'id="harmony-row"' not in html and 'id="harmony"' not in html
    assert 'id="progs"' not in html and 'id="bpm"' not in html  # the tab draws them


# --- the tab, and the key's neck --------------------------------------------------------------------------------------


@in_chromium
def test_a_sheet_with_a_key_has_harmony_as_showings_last_entry(tmp_path):
    from test_viewer_harptab_browser import WIDE_SCREEN, opened, with_sheet

    with viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        rail = b.js(TABS)
    with viewer(tmp_path, written(tmp_path, SONG, name="Phone")) as b:
        b.click("#necks-open")
        assert b.wait("document.getElementById('necks').dataset.sheet === 'half'")
        phone = b.js(TABS)
    with viewer(tmp_path, written(tmp_path, NO_KEY, name="Riffs"), **DESKTOP) as b:
        no_key = b.js(TABS)
    with opened(tmp_path, with_sheet(tmp_path), **WIDE_SCREEN) as b:
        harmonica = b.js(TABS)
    every = ["Guitar", "Ukulele", "Ukulele, low G", "Baritone ukulele", "Piano", "Harmonica", "Flute", "Recorder",
             "Tin whistle", "Low whistle", "Handpan"]
    assert rail == phone == every + ["Harmony"]
    assert no_key == every  # no key, no numerals to read the progressions in
    assert harmonica == ["Harmonica", "Guitar"]  # a harmonica tab's page has none


@in_chromium
def test_the_keys_neck_heads_the_harmony_tab_and_the_guitar_tab_has_the_chords_alone(tmp_path):
    from test_viewer_harptab_browser import WIDE_SCREEN, opened, with_sheet

    necks = "[[...document.querySelectorAll('#necks .kn')].length, " \
            "[...document.querySelectorAll('#necks .nk-name')].map((n) => n.textContent)]"
    with viewer(tmp_path, written(tmp_path, IN_C), **DESKTOP) as b:
        guitar = b.js(necks)
        harmony_tab(b)
        seen = b.js(HARMONY)
        b.click("#harmony .kn .chip:nth-of-type(2)")
        box = [b.js(HARMONY)["neck"], b.js("document.activeElement.textContent")]
    with opened(tmp_path, with_sheet(tmp_path), **WIDE_SCREEN) as b:
        tab(b, "guitar")
        harmonica_page = b.js("document.querySelector('#necks .ov-pane > .kn .kn-name').textContent")
    assert guitar == [0, ["C", "G", "Am", "F"]]  # the chords alone: the key's neck is Harmony's
    assert seen["neck"] == "C scale" and seen["first"]
    assert box == ["C major pentatonic", "Major pentatonic"]  # switched, the focus kept on the switch
    assert harmonica_page == "Am scale"  # with no Harmony tab, the Guitar tab heads with it still


# The Harmony tab's parts: each one's font size, and the targets' least height (getComputedStyle's px).
SIZES = """(() => { const q = (s) => document.querySelector('#harmony ' + s), px = (e, p) => parseFloat(getComputedStyle(e)[p]);
  const fonts = {key: '#harmony-key', lab: '.lab', inline: '.hint-inline', bpm: '#bpm', part: '.prog-parts > .part',
    nums: '.prog-nums', about: '.prog-about', songs: '.prog-songs', named: '.prog-named', neck: '.kn-name'};
  const targets = {step: '#bpm-up', play: '.prog-play', part: '.prog-parts > .part', songs: '.prog-songs'};
  const out = {};
  for (const [k, s] of Object.entries(fonts)) out[k] = px(q(s), 'fontSize');
  for (const [k, s] of Object.entries(targets)) out['tall:' + k] = px(q(s), 'minHeight');
  return out; })()"""
# The capo on 2: G shapes, sounding A.
CAPO = "{title: Capo}\n{artist: Synthetic}\n{key: G}\n{capo: 2}\n{comment: Verse}\n[G]made [D]up [Em]words [C]here\n"


@in_chromium
def test_the_rails_harmony_tab_is_fifteen_percent_larger_than_the_phones_its_links_smaller_than_its_numerals(tmp_path):
    # The rail's rule (--nk), its text and targets alike; in the phone's sheet the page's own sizes.
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        harmony_tab(b)
        phone = b.js(SIZES)
    with viewer(tmp_path, written(tmp_path, SONG, name="Rail"), **DESKTOP) as b:
        harmony_tab(b)
        rail = b.js(SIZES)
    # A part chip in the size of the sheet's own section headings (.lbl's .72rem), a finger's 44 px tall.
    assert phone["nums"] == 16.8 and phone["part"] == pytest.approx(11.52) and phone["songs"] == pytest.approx(13.6)
    assert all(phone[k] == 44 for k in phone if k.startswith("tall:")), phone
    for what, size in phone.items():
        assert rail[what] == pytest.approx(size * 1.15, abs=0.5), (what, phone, rail)
    for sizes in (phone, rail):  # the links a line under the numerals, smaller than they are
        assert sizes["songs"] == sizes["named"] < sizes["nums"], sizes


@in_chromium
def test_the_keys_neck_heads_harmony_but_on_the_piano_whose_pane_heads_with_its_keyboard(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    first = "(() => { const g = document.querySelector('#necks .ov-pane > .kn'); return g && g.querySelector('.kn-name').textContent; })()"
    found = {}
    for inst in ("guitar", "piano", "kazoo"):
        with viewer(tmp_path, written(tmp_path, CAPO, name=inst) + "#inst=" + inst, **DESKTOP) as b:
            guitar = b.js(first)
            harmony_tab(b)
            found[inst] = [guitar, b.js("document.getElementById('harmony-key').textContent"),
                           b.js("document.querySelector('#harmony .kn') && document.querySelector('#harmony .kn-name').textContent")]
    assert found["guitar"] == [None, "In the key of G (from the sheet).", "G scale"]
    # On the piano the key is A, as it sounds: its pane is headed by A's scale on a keyboard, and Harmony has no neck.
    assert found["piano"] == ["A scale", "In the key of A (from the sheet).", None]
    # On an instrument that draws its own tab, no neck heads it: the guitar's key neck, at its capo, heads Harmony.
    assert found["kazoo"] == [None, "In the key of A (from the sheet).", "G scale"]


@in_chromium
def test_on_a_phone_the_harmony_tab_lists_each_progression_with_its_parts(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        harmony_tab(b)
        seen = b.js(HARMONY)
        bar = b.js("Math.round(document.getElementById('bar').getBoundingClientRect().top)")
        targets = b.js(small_targets(".foot *"))
    assert seen["showing"] == "harmony"
    assert seen["sheet"] == "half" and seen["focus"] == "necks-showing" and not seen["panel"]
    # The tab's box is the sheet's, on the bar, across the phone
    assert seen["rail"]["bottom"] == bar and seen["rail"]["left"] == 0 and seen["rail"]["right"] == 390
    assert seen["rail"]["left"] < seen["box"]["left"] and seen["box"]["right"] < seen["rail"]["right"]
    assert seen["key"] == "In the key of C (from the sheet)."
    assert seen["neck"] == "C scale" and seen["first"]
    verse, chorus, bridge = seen["rows"]  # the riff has no chord to read; each plays its own numerals: a row each
    assert verse == {"parts": ["Verse"], "numerals": ["I", "V", "vi", "IV"], "repeats": "×4",
                     "about": "the pop progression", "play": True,  # strum.js plays it
                     # one muted line: its colour and what it is often heard as first, then its name
                     "line": "Axis · often heard as hovers between major and relative minor · the pop progression",
                     "songs": "../../index.html#prog=I%20V%20vi%20IV", "named": [],
                     # its colour, what it is often heard as, and the songs with it (a chip on the library page)
                     "colours": ["Axis · often heard as hovers between major and relative minor"],
                     "colourSongs": [["Songs with Axis", "../../index.html#colour=axis"]]}
    assert chorus["numerals"] == ["IV", "V", "I", "vi", "IV", "V", "I"] and chorus["repeats"] == ""
    # Its C Am F G, I–vi–IV–V, is the '50s progression from its own first chord, inside the longer chorus.
    assert chorus["about"] == "contains the '50s progression · ends on an authentic cadence (V–I)"
    assert chorus["named"] == [["Songs with the '50s progression", "../../index.html#prog=I%20vi%20IV%20V"]]
    assert chorus["colours"] == chorus["colourSongs"] == []  # played once: no colour (colours.colours_of)
    assert verse["named"] == []  # the verse is the pop progression whole: its own link says so
    assert bridge["parts"] == ["Bridge"] and bridge["numerals"][0] == "vi"
    assert seen["tempo"] and seen["bpm"] == "80" and not seen["none"]
    assert seen["inside"] and seen["page"] <= 390 and targets == []


@in_chromium
def test_a_page_that_cant_play_a_chord_offers_no_play_and_no_tempo(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.js("window.caracoleSound = undefined")  # as in a browser with no Web Audio
        harmony_tab(b)
        seen = b.js(HARMONY)
    assert seen["rows"] and not any(r["play"] for r in seen["rows"]) and not seen["tempo"]


@in_chromium
def test_with_the_sound_off_the_tab_offers_no_play_until_it_is_on_again(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG) + "#vol=0") as b:
        harmony_tab(b)
        off = b.js(HARMONY)
        b.click("#more")  # on a phone, in the sheet's place
        assert b.wait("document.querySelector('#necks #harmony') === null")
        b.js("[...document.querySelectorAll('#volumes > button')].find((c) => c.getAttribute('aria-label') === 'Soft').click()")
        harmony_tab(b)
        on = b.js(HARMONY)
    assert off["rows"] and not any(r["play"] for r in off["rows"]) and not off["tempo"]
    assert all(r["play"] for r in on["rows"]) and on["tempo"]


@in_chromium
def test_on_a_laptop_the_harmony_tab_is_in_the_rail_beside_the_settings(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        harmony_tab(b)
        seen = b.js(HARMONY)
        b.click("#more")  # the settings on the right, the tab still on the left
        both = b.js(HARMONY)
        panel = b.js("""(() => { const r = document.getElementById('panel').getBoundingClientRect();
          return [Math.round(r.left), Math.round(r.right), document.documentElement.clientWidth]; })()""")
    assert seen["rail"]["left"] == 0 and seen["rail"]["right"] == 345 and seen["sheet"] is None
    assert seen["box"]["right"] <= 345 and seen["neck"] == "C scale" and seen["page"] <= 1280
    assert both is not None and both["panel"] and both["rows"] == seen["rows"]
    assert panel[1] == panel[2] and panel[0] >= 345  # beside it, never over it


@in_chromium
def test_a_part_chip_pressed_in_the_tab_brings_its_part_into_view(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG + "".join(f"{{comment: Outro {n}}}\n[C]la [G]la\n" for n in range(30)))) as b:
        harmony_tab(b)
        b.js("[...document.querySelectorAll('#harmony .part')].find((c) => c.textContent === 'Bridge').click()")
        assert b.wait("Math.abs(document.querySelectorAll('#sheet section.sec')[3].getBoundingClientRect().top) < 40")
        still = b.js("document.querySelector('#necks #harmony') !== null")
    assert still


@in_chromium
def test_with_numerals_on_a_sections_heading_names_its_progression(tmp_path):
    heads = "[...document.querySelectorAll('#sheet h2.lbl')].map((h) => h.textContent)"
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        plain = b.js(heads)
    with viewer(tmp_path, written(tmp_path, SONG, name="Numbered") + "#nm=both") as b:
        named = b.js(heads)
    assert plain == ["Verse", "Chorus", "Riff", "Bridge"]
    # The bridge, vi V IV V7/vi, is the Andalusian cadence read in the relative major; the chorus plays the
    # '50s progression within it.
    assert named == ["Verse · the pop progression", "Chorus · contains the '50s progression", "Riff",
                     "Bridge · the Andalusian cadence"]


@in_chromium
def test_a_sheet_with_no_headings_has_one_section_to_list(tmp_path):
    with viewer(tmp_path, written(tmp_path, UNNAMED)) as b:
        harmony_tab(b)
        seen = b.js(HARMONY)
    assert [(r["parts"], r["numerals"], r["repeats"], r["about"]) for r in seen["rows"]] == [
        (["Section 1"], ["i", "♭VII", "♭VI", "V7"], "×2", "the Andalusian cadence · ends on a half cadence (on V)")]


@in_chromium
def test_the_tab_names_a_progression_a_section_plays_within_it_and_a_cycle_that_varies(tmp_path):
    with viewer(tmp_path, written(tmp_path, NAMED) + "#nm=numerals") as b:
        harmony_tab(b)
        seen = b.js(HARMONY)
        heads = b.js("[...document.querySelectorAll('#sheet h2.lbl')].map((h) => h.textContent)")
    verse, chorus = seen["rows"]
    assert verse["numerals"] == ["iv", "♭III", "♭VII", "i", "♭VI", "♭II", "♭III", "♭VII", "i", "♭VI"]
    assert verse["about"] == "contains the pop progression ×2"
    assert verse["named"] == [["Songs with the pop progression", "../../index.html#prog=I%20V%20vi%20IV"]]
    assert chorus["numerals"] == ["i", "♭VII", "♭VI", "V7"] and chorus["repeats"] == "×4, 1 variation"
    assert chorus["about"] == "the Andalusian cadence · ends on a half cadence (on V)" and chorus["named"] == []
    assert chorus["colours"] == ["Andalusian · often heard as Spanish, dramatic"]
    assert chorus["colourSongs"] == [["Songs with Andalusian", "../../index.html#colour=andalusian"]]
    assert heads == ["Verse · contains the pop progression ×2", "Chorus · the Andalusian cadence"]


@in_chromium
def test_a_link_focused_in_the_tab_keeps_the_focus_though_the_tab_is_drawn_anew(tmp_path):
    with viewer(tmp_path, written(tmp_path, TWO)) as b:
        harmony_tab(b)
        links = b.js("[...document.querySelectorAll('#harmony .prog-named')].map((a) => a.textContent)")
        b.js("window.was = document.querySelectorAll('#harmony .prog-named')[1]; was.focus()")
        b.js("document.getElementById('t-up').click()")  # the song transposed: the tab is drawn anew
        after = b.js("[document.activeElement.textContent, document.activeElement.isConnected,"
                     " document.activeElement !== window.was, window.was.isConnected]")
        b.js("document.querySelector('#harmony #bpm-up').focus(); document.getElementById('t-down').click()")
        tempo = b.js("[document.activeElement.id, document.activeElement.isConnected]")
        b.js("window.was = document.querySelector('#harmony .part'); was.focus(); document.getElementById('t-up').click()")
        chip = b.js("[document.activeElement.textContent, document.activeElement.dataset.f, window.was.isConnected]")
    assert chip == ["Verse", "part:0", False]  # a part chip's focus kept too, drawn anew
    assert links == ["Songs with ii–V–I", "Songs with the Andalusian cadence"]
    # the second link, as before, not the first: drawn anew, its own
    assert after == ["Songs with the Andalusian cadence", True, True, False]
    assert tempo == ["bpm-up", True]


# --- playing a progression --------------------------------------------------------------------------------------------


@in_chromium
def test_play_asks_the_synthesis_for_the_progression_and_marks_the_chord_playing(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.js(FAKE_SOUND)
        harmony_tab(b)
        shown = b.js(HARMONY)
        b.js(PLAY)
        asked = b.js("window.asked")
        marked = b.js("[...document.querySelectorAll('#harmony .prog')[0].querySelectorAll('.pn.on')].map((n) => n.textContent)")
        label = b.js(SAID)
        b.js("window.playing.onChord(5)")
        later = b.js("[...document.querySelectorAll('#harmony .prog')[0].querySelectorAll('.pn.on')].map((n) => n.textContent)")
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
@pytest.mark.skipif(not (Path(__file__).parents[1] / "src" / "caracole" / "viewer" / "strum.js").exists(),
                    reason="waits for HV3's synthesis (strum.js, window.caracoleSound)")
def test_play_strums_the_progression_with_hv3s_synthesis(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        harmony_tab(b)
        b.click("#harmony .prog-play")
        assert b.wait("document.documentElement.dataset.heard !== undefined", timeout=5)
        heard = b.js("document.documentElement.dataset.heard")
        b.click("#harmony .prog-play")
    assert heard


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


@in_chromium
@pytest.mark.parametrize("width", [1200, 1400])
def test_the_two_menus_fit_the_rails_head_beside_hide(tmp_path, width):
    from test_viewer_instruments_page import MENUS_FIT
    from test_viewer_necks import MANY_CHO  # enough necks for the rail to scroll, its scroll bar beside them

    scrolls = "document.getElementById('necks').scrollHeight > document.getElementById('necks').clientHeight"
    with viewer(tmp_path, written(tmp_path, MANY_CHO), width=width, height=800, mobile=False) as b:
        seen = [b.js(MENUS_FIT), b.js(scrolls)]
        harmony_tab(b)
        on_harmony = [b.js(MENUS_FIT), b.js(scrolls)]
    assert seen[0] == [["Sheet for: Guitar ▾", True], ["Showing: Guitar ▾", True]] and seen[1], seen
    assert on_harmony[0] == [["Sheet for: Guitar ▾", True], ["Showing: Harmony ▾", True]] and on_harmony[1], on_harmony



# --- the song's tempo -------------------------------------------------------------------------------------------------

# SONG as an auto sheet's head states its tempo: a line alone before its first section (viewer/sheet.py _TEMPO).
TIMED = SONG.replace("{key: C}\n", "{key: C}\nTempo: 96 bpm\n", 1)
WORDS = "document.querySelector('#tempo-row .hint-inline').textContent"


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
    assert plain[0]["bpm"] == "80" and plain[1:] == ["bpm · 1 chord a bar", 80]  # no tempo stated: as ever
    assert shown["bpm"] == "96" and asked == 96
    assert [r["parts"] for r in shown["rows"]] == [r["parts"] for r in plain[0]["rows"]]  # the line plays nothing
    assert said == ["bpm · the song's · 1 chord a bar", ["101", "bpm · 1 chord a bar"],
                    ["96", "bpm · the song's · 1 chord a bar"]]


# --- a row a progression, its parts as chips (the spec's 4B) ---------------------------------------------------------

# AXIS (helpers/viewer_pages.py): Verse plays the axis loop from vi, Chorus 1 and Chorus 3 from I, Chorus 2 I–IV;
# its parts "Verse", "Chorus 1", "Chorus 2", "Chorus 3".

# Chorus 3 plays the loop once, Chorus 1 twice: one row, which says no times.
ONCE = AXIS[:AXIS.rindex("[C]a [G]b [Am]c [F]d\n")]
ROWS = """[...document.querySelectorAll('#harmony .prog')].map((li) => ({
  numerals: li.querySelector('.prog-nums').textContent,
  parts: [...li.querySelectorAll('.prog-parts > .part')].map((c) => c.textContent),
  f: [...li.querySelectorAll('[data-f]')].map((c) => c.dataset.f),
  play: li.querySelector('.prog-play').getAttribute('aria-label')}))"""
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
def test_a_row_a_progression_its_parts_as_chips(tmp_path):
    with harmony_open(tmp_path, AXIS) as b:
        rows = b.js(ROWS)
        chips = b.js("""[...document.querySelectorAll('#harmony .part')].map((c) => [c.tagName, c.type,
          c.getAttribute('aria-pressed'), c.hasAttribute('aria-current')])""")
    # Chorus 1 and Chorus 3 play the loop from the same chord: one row, in the order of each row's first part; the
    # verse plays it from vi, another row.
    assert [r["numerals"] for r in rows] == ["vi–IV–I–V×2", "I–V–vi–IV×2", "I–IV×2"]
    assert [r["parts"] for r in rows] == [["Verse"], ["Chorus 1", "Chorus 3"], ["Chorus 2"]]
    assert rows[1]["f"] == ["prog-play:1", "part:1", "part:3", "prog-songs:1", "prog-col:1:0"]
    assert [r["play"] for r in rows] == ["Play vi–IV–I–V", "Play I–V–vi–IV", "Play I–IV"]
    assert chips == [["BUTTON", "button", "false", False]] * 4  # none lit: nothing is marked


@in_chromium
def test_repeats_that_differ_between_parts_show_no_times(tmp_path):
    with harmony_open(tmp_path, ONCE) as b:
        rows = b.js(ROWS)
    assert [(r["numerals"], r["parts"]) for r in rows] == [
        ("vi–IV–I–V×2", ["Verse"]), ("I–V–vi–IV", ["Chorus 1", "Chorus 3"]), ("I–IV×2", ["Chorus 2"])]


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


@in_chromium
def test_a_chip_of_a_row_with_no_colour_says_its_numerals_and_replaces_the_set_shown(tmp_path):
    with harmony_open(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        press_part(b, "Chorus 2")
        assert found_sections(b) == [2] and tags(b) == ["I–IV"]
        assert b.js(LIT) == b.js(CURRENT) == ["Chorus 2"]
        assert members(b) == {"parts": "2", "lens": "I–IV"}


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


@in_chromium
def test_the_current_parts_chip_pressed_again_goes_back_to_it_and_keeps_the_set(tmp_path):
    with harmony_open(tmp_path, AXIS) as b:
        press_part(b, "Chorus 3")
        assert b.wait("scrollY > 0")
        b.scroll_settled()  # its scroll over: what is left of a smooth one would undo the test's own
        b.js("window.scrollTo(0, 0)")
        press_part(b, "Chorus 3")
        assert b.wait("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3].querySelector('h2.lbl')"
                      ".getBoundingClientRect(); return h.top >= 0 && h.top < 80; })()")
        assert found_sections(b) == [1, 3] and b.js(CURRENT) == ["Chorus 3"]


@in_chromium
def test_an_address_set_lights_its_chips_in_whichever_rows_hold_them(tmp_path):
    with harmony_open(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        assert b.js(LIT) == ["Verse", "Chorus 1", "Chorus 3"]  # two rows
        assert b.js(CURRENT) == ["Chorus 1"]
        # Lit: filled in the accent; the current one ringed besides, not told by its colour alone.
        looks = b.js("""(() => { const s = (t) => getComputedStyle([...document.querySelectorAll('#harmony .part')]
          .find((c) => c.textContent === t), '::before');
          return ['Verse', 'Chorus 1', 'Chorus 2'].map((t) => [s(t).backgroundColor, s(t).outlineStyle]); })()""")
        # The accent as a colour is computed: a box filled with it, read and taken away.
        accent = b.js("""(() => { const d = document.createElement('div'); d.style.background = 'var(--accent)';
          document.body.append(d); const c = getComputedStyle(d).backgroundColor; d.remove(); return c; })()""")
    verse, current, plain = looks
    assert verse[0] == current[0] == accent != plain[0], (looks, accent)
    assert verse[1] == "none" and current[1] != "none", looks


@in_chromium
def test_a_row_with_nothing_to_say_has_no_muted_line_to_take_room(tmp_path):
    with harmony_open(tmp_path, AXIS) as b:
        about = b.js("""[...document.querySelectorAll('#harmony .prog-about')].map((a) => [a.textContent,
          a.childElementCount, a.checkVisibility()])""")
    # I–IV has no colour, no name, nothing within it and no ending to say: its line is empty, and not drawn.
    assert [a[2] for a in about] == [True, True, False] and about[2] == ["", 0, False], about


@in_chromium
def test_play_plays_the_rows_first_part(tmp_path):
    with harmony_open(tmp_path, ONCE) as b:
        b.js(FAKE_SOUND)
        b.js("document.querySelectorAll('#harmony .prog-play')[1].click()")  # Chorus 1 (twice) and Chorus 3 (once)
        asked = b.js("window.asked.chords.length")
        label = b.js("document.querySelectorAll('#harmony .prog-play')[1].getAttribute('aria-label')")
        marked = b.js("[...document.querySelectorAll('#harmony .prog')[1].querySelectorAll('.pn.on')]"
                      ".map((n) => n.textContent)")
    assert asked == 4 * 2 and label == "Stop" and marked == ["I"]  # Chorus 1's cycle, its two times


@in_chromium
def test_in_a_songbook_a_part_chip_goes_to_its_part_and_marks_nothing(tmp_path):
    from caracole.viewer.book import BookSong, build_songbook

    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_songbook("Campfire", [BookSong("One", "Synthetic", cho=AXIS, id="aaaa")]), encoding="utf-8")
    with viewer(tmp_path, path.as_uri() + "#song-1") as b:
        harmony_tab(b)
        chips = b.js("[...document.querySelectorAll('#harmony .part')].map((c) => c.getAttribute('aria-pressed'))")
        press_part(b, "Chorus 3")
        assert b.wait("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3].querySelector('h2.lbl')"
                      ".getBoundingClientRect(); return h.top >= 0 && h.top < 120; })()")
        marked = [found_sections(b), b.js(LIT), b.js("location.hash")]
    assert chips == [None] * 4 and marked[:2] == [[], []] and "parts" not in marked[2]
