"""The sheet viewer's harmonica, flute and recorder (viewer/winds.js, registered with instruments.js): the harmonica's
line under the key line and its settings row (the harps for the song, each chord's holes on the one chosen, the
song's harmonica tabs), the winds' row (the key's scale and each chord's notes, fingered; A–G or Do–Si; the
recorder's baroque or German fingering), each chord's card on them, the capo folded in, and a phone's width.

The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py) and read what it draws back against
what harp.py and winds.py answer: a hole strip says what it plays (data-kind, data-breath, data-holes), a fingering
which note it is (data-note, as read) and how (data-fingering, the states of the instrument's keys).
"""

from __future__ import annotations

import json

import pytest

from caracole.viewer import build_viewer, harp
from caracole.viewer.harmony import chord_tones
from caracole.viewer.theory import Key, parse_chord
from caracole.viewer.winds import FLUTE, RECORDER, chord_notes, chord_steps, fingerings, scale_notes, whistle_fingerings, whistle_note

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import viewer as open_viewer, written
from test_viewer_instruments_page import SETTINGS, choose, strip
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


def test_the_settings_offer_the_harmonica_the_flute_and_the_recorder(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.click("#more")
        seen = b.js(SETTINGS)
        choose(b, "Recorder")
        recorder = b.js(SETTINGS)
    assert [c[0] for c in seen["chips"]][5:8] == ["Harmonica", "Flute", "Recorder"]
    assert recorder["hash"] == "#inst=recorder" and not recorder["capo"] and "octave above" in recorder["hint"]


def test_the_harmonica_line_names_the_harps_for_the_song_and_follows_the_key(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        guitar = b.js(FACTS)
        choose(b, "Harmonica")
        here = b.js(FACTS)
        b.click("#t-up")
        b.click("#t-up")
        up = b.js(FACTS)
    assert [name for name, _ in guitar] == ["tuning", "capo", "key"]
    assert here == [["key", "G · from the sheet"], ["inst", "G harp (1st position) · C harp (2nd)"]]
    assert here[1][1] == harps_of(harp.header_line(G, chords_in(G, CHORDS)))
    assert up == [["key", "A (+2) · from the sheet"], ["inst", "A harp (1st position) · D harp (2nd)"]]


def test_with_a_capo_the_harmonica_plays_the_key_the_song_sounds_in(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=harmonica") as b:
        facts = b.js(FACTS)
        names = b.js("[...document.querySelectorAll('#sheet .c')].map((c) => c.textContent)")
    sounding = Key(6, "aeolian")  # F#m
    assert names == ["F#m", "D", "A", "E"]
    assert facts == [["key", "F#m · from the sheet"],
                     ["inst", harps_of(harp.header_line(sounding, chords_in(sounding, names)))]]
    assert facts[1][1] == "E harp (3rd position, dorian) · D harp (5th, phrygian) · A harp (4th, aeolian)"


# --- the harp: the rail's, which the card, the strip and the sound follow ----------------------------------------------

CARD = """(() => { const s = document.querySelector('#diagram svg.hp');
  return [s.dataset.kind, s.dataset.breath || null, s.dataset.holes || null,
          [...s.querySelectorAll('.hp-on')].map((h) => h.dataset.hole | 0),
          document.querySelector('#diagram .hp-text').textContent, document.querySelector('#diagram .hp-harp').textContent]; })()"""
BARE = "[...document.querySelectorAll('#strip svg.hp')].map((s) => [s.dataset.kind, s.dataset.holes || null])"


def harp_tapped(b: Browser, offset: int) -> None:
    """The Harmonica tab shown, and the harp ``offset`` semitones above the tonic tapped on its circle."""
    b.js("document.querySelector('#necks [role=tab][data-tab=harmonica]').click()")
    assert b.wait("document.querySelector('#necks .hw-harp') !== null")
    b.js(f"document.querySelector('#necks .hw-harp[data-offset=\"{offset}\"]')"
         ".dispatchEvent(new MouseEvent('click', {bubbles: true}))")
    assert b.wait(f"document.querySelector('#necks .hw-harp[data-offset=\"{offset}\"]').getAttribute('aria-checked') === 'true'")


def card_of(b: Browser, i: int, name: str) -> list:
    b.click(f'#sheet .c[data-c="{i}"]')
    assert b.wait(f"document.getElementById('card-name').textContent === {json.dumps(name)}")
    return b.js(CARD)


def test_no_instrument_draws_in_the_settings(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        seen = []
        for name in ("Harmonica", "Flute", "Recorder"):
            choose(b, name)
            seen.append(b.js("document.getElementById('inst-panel') === null"))
    assert seen == [True, True, True]


def test_a_harp_tapped_on_the_circle_is_the_one_the_card_the_strip_and_the_sound_follow(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=harmonica", **DESKTOP) as b:
        harp_tapped(b, 5)  # the C harp: 2nd position
        strip(b)
        bare = b.js(BARE)
        card = card_of(b, 2, "D7")
        on_c = harp.layout(0).draw[3:6]
        expected = " ".join(f"{440 * 2 ** ((m - 69) / 12):.2f}" for m in on_c)
        assert b.wait(f"document.documentElement.dataset.heard === {json.dumps(expected)}")
    assert card == ["minor", "draw", "4-6", [4, 5, 6], "draw 4–6 (as Dm, minor substitute)", "C harp, 2nd position"]
    played = [harp.play(parse_chord(n), 0) for n in CHORDS]
    assert bare == [[p.kind, None if p.holes is None else "%d-%d" % p.holes] for p in played]


def test_a_harp_the_header_doesnt_list_is_named_by_its_place_on_the_circle(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=harmonica", **DESKTOP) as b:
        harp_tapped(b, 3)  # Bb: the 4th position
        card = card_of(b, 2, "D7")
    assert card[4:] == ["not on this harp", "Bb harp, 4th position, aeolian"]


def test_with_a_harmonica_tab_the_card_starts_on_the_tabs_harp(tmp_path):
    page = tmp_path / "Artist" / "Title" / "sheet.html"
    page.parent.mkdir(parents=True)
    page.write_text(build_viewer(SONG, harmonica=[{"name": "harmonica-1.txt", "href": "harmonica-1.txt", "harp": 0}]),
                    encoding="utf-8")
    with open_viewer(tmp_path, page.as_uri() + "#inst=harmonica") as b:
        card = card_of(b, 2, "D7")
    assert card[5] == "C harp, 2nd position"  # it was "G harp, 1st position", the header line's first


def test_a_chords_card_and_the_strip_show_its_holes(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=harmonica") as b:
        strip(b)
        bare = b.js("[...document.querySelectorAll('#strip svg.hp')].map((s) => [s.dataset.kind, s.dataset.holes || null])")
        b.click('#sheet .c[data-c="2"]')  # D7
        assert b.wait("document.getElementById('card-name').textContent === 'D7'")
        card = b.js("""(() => { const s = document.querySelector('#diagram svg.hp');
          return [s.dataset.kind, s.dataset.breath, s.dataset.holes, [...s.querySelectorAll('.hp-on')].map((h) => h.dataset.hole | 0),
                  document.querySelector('#diagram .hp-text').textContent, document.querySelector('#diagram .hp-harp').textContent]; })()""")
        heard = b.wait("document.documentElement.dataset.heard !== undefined") and b.js(
            "document.documentElement.dataset.heard")
    on_g = [harp.play(parse_chord(n), 7) for n in CHORDS]
    assert bare == [[p.kind, None if p.holes is None else "%d-%d" % p.holes] for p in on_g]
    assert card == ["yes", "draw", "2-5", [2, 3, 4, 5], "draw 2–5", "G harp, 1st position"]
    # G harp draw 2-5: D4 F#4 A4 C5 (the G harp is pitched a fourth below a C harp: hole 1 blows G3).
    assert heard == " ".join(f"{440 * 2 ** ((m - 69) / 12):.2f}" for m in harp.layout(7).draw[1:5])


# --- the flute and the recorder ----------------------------------------------------------------------------------------


def fingered(wind, notes: list[int], system: str | None = None) -> list[tuple[int, str]]:
    return [[n, fingerings(wind, n, system=system)[0].text] for n in notes]


def test_the_flute_tab_fingers_the_keys_scale_and_each_chords_notes(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Flute")
        letters = b.js(RAIL)
        tabs = b.js("[...document.querySelectorAll('#necks [role=tab]')].map((t) => t.textContent)")
        b.js("document.querySelector('[data-wind-chip=\"names-solfege\"]').click()")
        solfege = b.js(RAIL)
        focused = b.js("document.activeElement.dataset.windChip")
        reload(b)
        assert b.wait("document.querySelector('#necks .inst-panel') !== null")
        kept = b.js(RAIL)
    assert tabs == ["Flute", "Harmonica", "Harmony"]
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


def test_the_recorder_reads_the_same_notes_in_baroque_or_german_fingering(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Recorder")
        baroque = b.js(RAIL)
        b.js("document.querySelector('[data-wind-chip=\"recorder-german\"]').click()")
        german = b.js(RAIL)
    assert baroque["chips"] == [["A–G", "true"], ["Do–Si", "false"], ["Baroque", "true"], ["German", "false"]]
    assert [[n, f] for n, f, _ in baroque["scale"]] == fingered(RECORDER, scale_notes(G), "baroque")
    assert [[n, f] for n, f, _ in german["scale"]] == fingered(RECORDER, scale_notes(G), "german")
    f_sharp = [f for n, f, _ in baroque["scale"] if n == 78] + [f for n, f, _ in german["scale"] if n == 78]
    assert f_sharp == ["hxxxoxooo", "hxxxoxoxo"]  # F#5: the second finger alone, or the little finger with it


def test_a_chords_card_on_the_flute_shows_its_notes_fingered(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=flute") as b:
        strip(b)
        bare = b.js("[...document.querySelectorAll('#strip .wd-names')].map((s) => s.textContent)")
        b.click('#sheet .c[data-c="3"]')  # Em
        assert b.wait("document.getElementById('card-name').textContent === 'Em'")
        card = b.js("[...document.querySelectorAll('#diagram svg.wd')].map((s) => [s.dataset.note | 0, s.dataset.fingering])")
        heard = b.wait("document.documentElement.dataset.heard !== undefined") and b.js(
            "document.documentElement.dataset.heard")
    assert bare[3] == "E G B" and len(bare) == len(CHORDS)
    assert card == fingered(FLUTE, chord_notes(parse_chord("Em")))
    assert heard == "329.63 392.00 493.88"  # E4 G4 B4, one after the other


# --- a phone's width, and a laptop's ------------------------------------------------------------------------------------


def test_no_sideways_scroll_at_390_px_with_each_sheet_open(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG + "[C13]la [Bb11]la [G7#9]la [Dm9]la\n")) as b:
        for name in ("Flute", "Recorder"):  # their block in the phone's sheet
            open_rail(b, name)
            wide = b.js("""[document.documentElement.scrollWidth, document.documentElement.clientWidth,
              Math.max(...[...document.querySelectorAll('#necks .inst-panel *')].map((e) => e.getBoundingClientRect().right)),
              document.getElementById('necks').getBoundingClientRect().right]""")
            assert wide[0] == wide[1] == 390, name
            assert wide[2] <= wide[3], name


def test_the_flute_tab_sits_in_the_rail_on_a_laptop(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Flute")
        seen = b.js("""[document.documentElement.scrollWidth, document.documentElement.clientWidth,
          Math.max(...[...document.querySelectorAll('#necks .inst-panel *')].map((e) => e.getBoundingClientRect().right)),
          document.getElementById('necks').getBoundingClientRect().right]""")
        assert seen[0] == seen[1] and seen[2] <= seen[3], "Flute"
        b.click('#sheet .c[data-c="0"]')
        assert b.wait("!document.getElementById('card').hidden")
        card = b.js("""[document.querySelector('#diagram .wd-tones').getBoundingClientRect().right,
          document.getElementById('card').getBoundingClientRect().right]""")
    assert card[0] < card[1]


def test_a_songbooks_song_on_the_flute_reads_the_one_block_of_fingerings(tmp_path):
    from caracole.viewer.book import BookSong, build_songbook

    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa"), BookSong("Two", "Synthetic", cho=CAPO_2, id="bbbb")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(build_songbook("Campfire", songs), encoding="utf-8")
    with open_viewer(tmp_path, path.as_uri() + "#song-2") as b:
        open_rail(b, "Flute")
        found = b.js(RAIL)
        facts = b.js(FACTS)
        choose(b, "Harmonica")
        line = b.js(FACTS)
    assert facts == [["key", "F#m · from the sheet"]] and found["title"] == ["F#m scale"]
    assert [[n, f] for n, f, _ in found["scale"]] == fingered(FLUTE, scale_notes(Key(6, "aeolian")))
    harps = harp.header_line(Key(6, "aeolian"), chords_in(Key(6, "aeolian"), ["F#m", "D", "A", "E"]))
    assert line == [["key", "F#m · from the sheet"], ["inst", harps_of(harps)]]
    assert json.dumps(found)  # drawn, from the songbook's one block


# --- the whistles: fingered in the key chosen ------------------------------------------------------------------------

KEPT = "localStorage.getItem('caracole-viewer-variant')"


def whistled(bottom: int, notes: list[int]) -> list[list]:
    return [[n, found[0].text if (found := whistle_fingerings(n - bottom)) else None] for n in notes]


def tabs_of(b: Browser) -> list[str]:
    return b.js("[...document.querySelectorAll('#necks [role=tab]')].map((t) => t.textContent)")


def test_the_whistle_tab_fingers_the_keys_scale_on_six_holes(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Tin whistle")
        tabs = tabs_of(b)
        seen = b.js(RAIL)
        holes = b.js("[...document.querySelectorAll('#necks .inst-panel .wd-part svg.wd')].map((s) =>"
                     " [s.querySelectorAll('.wd-key').length, s.querySelector('.wd-over') ? s.querySelector('.wd-over').textContent : null])")
    assert tabs == ["Whistle", "Harmonica", "Harmony"]
    assert [[n, f] for n, f, _ in seen["scale"]] == [[79, "xxxooo"], [81, "xxoooo"], [83, "xooooo"], [84, "oxxooo"],
                                                     [86, "oxxxxx+"], [88, "xxxxxo+"], [90, "xxxxoo+"], [91, "xxxooo+"]]
    assert [n for n, _ in holes] == [6] * 8
    assert [o for _, o in holes] == [None] * 4 + ["+"] * 4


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


def test_the_whistles_that_play_the_songs_key_well_are_marked(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Tin whistle")
        fits = b.js("Object.fromEntries([...document.querySelectorAll('#necks [data-f=var] .chip')].map((c) =>"
                    " [c.firstChild.textContent, c.querySelector('small') ? c.querySelector('small').textContent : '']))")
    assert fits == {"C": "", "D": "fits", "Eb": "", "F": "", "G": "fits", "A": "", "Bb": ""}


def test_each_chords_notes_are_fingered_from_the_whistles_lowest(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        open_rail(b, "Tin whistle")
        seen = b.js(RAIL)
    assert [c for c, _ in seen["tones"]] == CHORDS
    for chord, tones in seen["tones"]:
        found = parse_chord(chord)
        root = whistle_note(74, found.root)
        assert [[n, f] for n, f, _ in tones] == whistled(74, [root + s for s in chord_steps(found)]), chord


def test_a_note_past_two_octaves_is_named_with_no_chart_and_the_top_one_is_hard(tmp_path):
    cho = "{title: High}\n{artist: Synthetic}\n{key: D}\n{comment: Verse}\n[C9]la [C#m9]la\n"
    with open_viewer(tmp_path, written(tmp_path, cho), **DESKTOP) as b:
        open_rail(b, "Tin whistle")
        last = b.js("""[...document.querySelectorAll('#necks .wd-row')].map((r) => { const t = [...r.querySelectorAll('.wd-tone')].pop();
          return [r.dataset.chord, t.querySelectorAll('[data-key]').length, t.querySelector('.wd-out') ? t.querySelector('.wd-out').textContent : null]; })""")
    assert last[0][0] == "C9" and last[0][1] > 0 and last[0][2] == "hard"
    assert last[1] == ["C#m9", 0, "out of range"]


def test_a_whistles_card_and_strip_show_its_notes(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=whistle") as b:
        strip(b)
        bare = b.js("[...document.querySelectorAll('#strip .wd-names')].map((s) => s.textContent)")
        b.click('#sheet .c[data-c="3"]')  # Em
        assert b.wait("document.getElementById('card-name').textContent === 'Em'")
        card = b.js("[...document.querySelectorAll('#diagram svg.wd')].map((s) => [s.dataset.note | 0, s.dataset.fingering])")
    assert bare[3] == "E G B"
    assert card == whistled(74, [76, 79, 83])


# A sheet with real chords and no key caracole can find (its guess turned off): a key-less sheet's chords as written.
KEYLESS = "{title: Keyless}\n{artist: Synthetic}\n{comment: Verse}\n[G]la la [C]la la [D7]la\n"
NO_SCALE = """[document.querySelectorAll('#necks .wd-part').length,
  [...document.querySelectorAll('#necks .wd-row')].map((r) => [r.dataset.chord, r.querySelectorAll('.wd-tone').length]),
  document.querySelector('#necks .inst-panel').textContent.includes('fits'),
  document.querySelector('#necks .inst-panel .hint').textContent]"""


@pytest.mark.parametrize(("inst", "tab"), [("whistle", "Whistle"), ("flute", "Flute")])
def test_a_sheet_with_no_key_draws_a_winds_tab_with_no_scale_and_each_chords_notes(tmp_path, monkeypatch, inst, tab):
    from caracole.viewer import page

    monkeypatch.setattr(page, "estimate_key", lambda chords: None)
    with open_viewer(tmp_path, written(tmp_path, KEYLESS) + "#inst=" + inst, **DESKTOP) as b:
        tabs = tabs_of(b)
        seen = b.js(NO_SCALE)
        b.js("document.querySelector('#necks [role=tab][data-tab=harmonica]').click()")
        assert b.wait("document.querySelector('#necks .ov-pane').dataset.tab === 'harmonica'")
        none = b.js("document.querySelector('#necks .hw-none') !== null")
    assert tabs == [tab, "Harmonica"]
    assert seen == [0, [["G", 3], ["C", 3], ["D7", 4]], False, "No key, so no scale to finger."] and none


# --- a chip of a wind's tab draws the page again: the strip and an open card follow it ---------------------------------


def test_a_winds_chip_redraws_the_strip_and_an_open_card(tmp_path):
    names = "[...document.querySelectorAll('#strip .wd-names')].map((s) => s.textContent)"
    card = "[...document.querySelectorAll('#diagram .wd-tone')].map((t) => [t.querySelector('.wd-name').textContent, t.querySelector('svg').dataset.fingering])"
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=recorder", **DESKTOP) as b:
        strip(b)
        b.click('#sheet .c[data-c="2"]')  # D7: D4 F#4 A4 C5
        assert b.wait("document.getElementById('card-name').textContent === 'D7'")
        before = [b.js(names), b.js(card)]
        b.js("document.querySelector('#necks [data-wind-chip=\"names-solfege\"]').click()")
        assert b.wait(f"{names}[2] !== {json.dumps(before[0][2])}")
        solfege = [b.js(names), b.js(card)]
        b.js("document.querySelector('#necks [data-wind-chip=\"recorder-german\"]').click()")
        assert b.wait(f"JSON.stringify({card}) !== {json.dumps(json.dumps(solfege[1], separators=(',', ':')))}")
        german = b.js(card)
    assert before[0][2] == "D F# A C" and solfege[0][2] == "Re Fa# La Do"
    assert [n for n, _ in solfege[1]] == ["Re", "Fa#", "La", "Do"]
    assert german[1][1] == "xxxxoxxxo" and solfege[1][1][1] == "xxxxoxxoo"  # F#4, German then baroque


def test_the_low_whistle_keeps_its_own_key(tmp_path):
    url = written(tmp_path, SONG)
    with open_viewer(tmp_path, url, **DESKTOP) as b:
        b.js("localStorage.setItem('caracole-viewer-variant', '{\"whistle\":\"g\"}')")
        reload(b)
        open_rail(b, "Low whistle")
        seen = [b.js("location.hash"), b.js(RAIL)["scale"][0][:2]]
    assert "var" not in seen[0] and seen[1] == [67, "xxxooo"]


def test_no_sideways_scroll_at_390_px_on_the_whistle_sheet(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG + "[C13]la [Bb11]la [G7#9]la [Dm9]la\n")) as b:
        open_rail(b, "Tin whistle")
        seen = b.js("[document.documentElement.scrollWidth, Math.min(...[...document.querySelectorAll('#necks .chip')]"
                    ".map((c) => c.getBoundingClientRect().height))]")
    assert seen[0] == 390 and seen[1] >= 44
