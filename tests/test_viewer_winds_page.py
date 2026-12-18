"""The sheet viewer's harmonica, flute and recorder (viewer/winds.js, registered with instruments.js): the harmonica's
line under the key line and its settings row (the harps for the song, each chord's holes on the one chosen, the
song's harmonica tabs), the winds' row (the key's scale and each chord's notes, fingered; A–G or Do–Si; the
recorder's baroque or German fingering), each chord's card on them, the capo folded in, and a phone's width.

The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py) and read what it draws back against
what harp.py and winds.py answer: a hole strip says what it plays (data-kind, data-breath, data-holes), a fingering
which note it is (data-note, as read) and how (data-fingering, the states of the instrument's keys).
"""

from __future__ import annotations



from caracole.viewer import harp
from caracole.viewer.harmony import chord_tones
from caracole.viewer.theory import Key, parse_chord
from caracole.viewer.winds import FLUTE, chord_notes, fingerings, scale_notes

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import viewer as open_viewer, written
from test_viewer_instruments_page import choose
from test_viewer_necks import reload

pytestmark = CHROMIUM_MARKS

DESKTOP = {"width": 1280, "height": 800, "mobile": False}
SONG = ("{title: Winds}\n{artist: Synthetic}\n{key: G}\n{comment: Verse}\n"
        "[G]made [C]up [D7]words [Em]here\n[Am]and [G/B]some [Cmaj7]more [Bb]there\n")
CHORDS = ["G", "C", "D7", "Em", "Am", "G/B", "Cmaj7", "Bb"]
# Em shapes with capo 2: the song sounds in F#m, and so a harmonica plays it.
CAPO_2 = ("{title: Capo}\n{artist: Synthetic}\n{key: Em}\n{capo: 2}\n{comment: Verse}\n"
          "[Em]la la [C]la la [G]la la [D]la\n")
G = Key(7, "ionian")

RAIL = """(() => {
  const box = document.querySelector('#necks .inst-panel');
  return {
    shown: !box.hidden,
    chips: [...box.querySelectorAll('.chip')].map((c) => [c.firstChild.textContent, c.getAttribute('aria-pressed')]),
    rows: [...box.querySelectorAll('.wl-row')].map((r) => [r.dataset.chord, r.querySelector('.wl-text')
      ? r.querySelector('.wl-text').textContent : null]),
    holes: [...box.querySelectorAll('.wl-row svg.hp')].map((s) => [s.dataset.kind, s.dataset.breath || null,
      s.dataset.holes || null]),
    title: [...box.querySelectorAll('.wd-title')].map((p) => p.textContent),
    scale: [...box.querySelectorAll('.wd-part .wd-tone')].map((t) => [t.querySelector('svg').dataset.note | 0,
      t.querySelector('svg').dataset.fingering, t.querySelector('.wd-name').textContent]),
    tones: [...box.querySelectorAll('.wd-row')].map((r) => [r.dataset.chord, [...r.querySelectorAll('.wd-tone')]
      .map((t) => [t.querySelector('svg').dataset.note | 0, t.querySelector('svg').dataset.fingering,
                   t.querySelector('.wd-name').textContent])]),
    tabs: [...box.querySelectorAll('.wd-tabs li')].map((li) => [li.querySelector('a').textContent,
      li.querySelector('a').getAttribute('href'), li.querySelector('.wd-key') ? li.querySelector('.wd-key').textContent : null,
      li.querySelector('.wd-key') ? li.querySelector('.wd-key').title : null,
      li.querySelector('.wd-text') ? li.querySelector('.wd-text').getAttribute('href') : null]),
  };
})()"""
# The header's facts: each line's name and its value's text.
FACTS = "[...document.querySelectorAll('#facts .fact')].map((r) => [r.dataset.fact, r.querySelector('dd').textContent])"


def harps_of(line: str) -> str:
    """harp.py's header line without its label: the facts' Harmonica line names it."""
    return line.removeprefix("Harmonica: ")


def chords_in(key: Key, names: list[str]) -> list:
    return [parse_chord(n) for n in names]


def open_rail(b: Browser, name: str) -> None:
    """The instrument ``name`` chosen, the settings closed, and its tab shown: the rail from 1200 px, the phone's
    sheet below."""
    choose(b, name)
    b.js("document.querySelector('#panel [data-close]').click()")
    if b.js("!document.getElementById('necks-open').hidden"):
        b.click("#necks-open")  # below 1200 px: the phone's sheet
    assert b.wait("document.querySelector('#necks .inst-panel') !== null")


# --- the harmonica: the harps for the song, under the key line -----------------------------------------------------


def test_the_harmonica_line_names_the_harps_for_the_song_and_follows_the_key(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        guitar = b.js(FACTS)
        choose(b, "Harmonica")
        here = b.js(FACTS)
        b.click("#t-up")
        b.click("#t-up")
        up = b.js(FACTS)
    assert [name for name, _ in guitar] == ["key", "capo", "tuning"]
    assert here == [["key", "G"], ["inst", "G harp (1st position) · C harp (2nd)"]]
    assert here[1][1] == harps_of(harp.header_line(G, chords_in(G, CHORDS)))
    assert up == [["key", "A (+2)"], ["inst", "A harp (1st position) · D harp (2nd)"]]


def test_with_a_capo_the_harmonica_plays_the_key_the_song_sounds_in(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=harmonica") as b:
        facts = b.js(FACTS)
        names = b.js("[...document.querySelectorAll('#sheet .c')].map((c) => c.textContent)")
    sounding = Key(6, "aeolian")  # F#m
    assert names == ["F#m", "D", "A", "E"]
    assert facts == [["key", "F#m"],
                     ["inst", harps_of(harp.header_line(sounding, chords_in(sounding, names)))]]
    assert facts[1][1] == "E harp (3rd position, dorian) · D harp (5th, phrygian) · A harp (4th, aeolian)"


# --- the harp: the rail's, which the card, the strip and the sound follow ----------------------------------------------


# --- the flute and the recorder ----------------------------------------------------------------------------------------


def fingered(wind, notes: list[int], system: str | None = None) -> list[tuple[int, str]]:
    return [[n, fingerings(wind, n, system=system)[0].text] for n in notes]


def test_the_flute_tab_fingers_the_keys_scale_and_each_chords_notes(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Flute")
        letters = b.js(RAIL)
        tabs = tabs_of(b)
        b.js("document.querySelector('[data-wind-chip=\"names-solfege\"]').click()")
        solfege = b.js(RAIL)
        focused = b.js("document.activeElement.dataset.windChip")
        reload(b)
        assert b.wait("document.querySelector('#necks .inst-panel') !== null")
        kept = b.js(RAIL)
    assert tabs == ["Flute", "Flute", "Harmony"]
    assert letters["chips"] == [["A–G", "true"], ["Do–Si", "false"]]
    assert letters["title"] == ["G scale"]
    assert [[n, f] for n, f, _ in letters["scale"]] == fingered(FLUTE, scale_notes(G))
    assert [name for _, _, name in letters["scale"]] == "G A B C D E F# G".split()
    for chord, tones in letters["tones"]:
        found = parse_chord(chord)
        assert [[n, f] for n, f, _ in tones] == fingered(FLUTE, chord_notes(found)), chord
        assert [name for _, _, name in tones] == [name for name, _ in chord_tones(found, G)], chord
    assert [c for c, _ in letters["tones"]] == CHORDS
    assert [name for _, _, name in solfege["scale"]] == "Sol La Si Do Re Mi Fa# Sol".split() and focused == "names-solfege"
    assert [name for _, _, name in solfege["tones"][7][1]] == ["Sib", "Re", "Fa"]  # Bb
    assert kept["chips"] == [["A–G", "false"], ["Do–Si", "true"]]  # the browser keeps it for every page


# --- a phone's width, and a laptop's ------------------------------------------------------------------------------------


# --- the whistles: fingered in the key chosen ------------------------------------------------------------------------


def tabs_of(b: Browser) -> list[str]:
    """Sheet for's and Showing's words, then the last of Showing's entries."""
    return b.js("""[...[...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent),
      [...document.getElementById('necks-showing').options].pop().textContent]""")


def test_a_whistle_key_chosen_in_the_rail_refingers_every_note(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Tin whistle")
        b.click('#necks [data-wind-chip="var-g"]')
        assert b.wait("location.hash.includes('var=g')")
        seen = b.js(RAIL)
        where = [b.js("location.hash"), b.js("document.activeElement.dataset.windChip")]
    assert [f for _, f, _ in seen["scale"]] == ["xxxxxx", "xxxxxo", "xxxxoo", "xxxooo", "xxoooo", "xooooo", "oooooo",
                                                "oxxxxx+"]
    assert seen["scale"][0][0] == 79 and where == ["#inst=whistle&var=g", "var-g"]


# --- a chip of a wind's tab draws the page again: the strip and an open card follow it ---------------------------------


# --- a chord's picture on the harp: two rows of ten boxes, draw on top, blow below (the owner's pick of 2026-12-04) -
