"""The sheet viewer's instrument (viewer.js ``state.inst``, instruments.js): the Instruments sheet's Sheet for, the
ukuleles' four-string boxes and the piano's keyboard drawn as Python shapes them (viewer/instruments.py), the capo
folded in on the piano, the easy keys, the rail of necks, the setting kept as the rail of necks' is, and an
instrument another script registers.

The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py) and read what it draws back: a box's
marks carry their string and fret (data-string, data-fret), a keyboard's keys their note (data-note, data-role).
"""

from __future__ import annotations

import json

import pytest

from caracole.viewer import build_viewer, instruments, viewer_csp
from caracole.viewer.book import BookSong, build_songbook, songbook_csp
from caracole.viewer.instruments import BARITONE, PIANO, UKULELE, UKULELE_LOW_G, chord_shapes
from caracole.viewer.theory import parse_chord

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import SHEET_FOR, viewer as open_viewer, written
from test_viewer_necks import STORAGE, follow, reload, reopen, served

pytestmark = CHROMIUM_MARKS

DESKTOP = {"width": 1280, "height": 800, "mobile": False}
SONG = ("{title: Instruments}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n"
        "[C]made [Am]up [F]words [G7]here\n[Dm7]and [Bb]some [C/E]more [E]there\n")
SONG_CHORDS = ["C", "Am", "F", "G7", "Dm7", "Bb", "C/E", "E"]
# Em shapes with capo 2: the song sounds in F#m.
CAPO_2 = ("{title: Capo}\n{artist: Synthetic}\n{key: Em}\n{capo: 2}\n{comment: Verse}\n"
          "[Em]la la [C]la la [G]la la [D]la\n")
IN_E = "{title: In E}\n{artist: Synthetic}\n{key: E}\n{comment: Verse}\n[E]la la [A]la la [B7]la la [E]la\n"
NAMES = ["Guitar", "Ukulele", "Ukulele, low G", "Baritone ukulele", "Piano", "Harmonica", "Flute", "Recorder",
         "Tin whistle", "Low whistle", "Handpan"]

# Each box of ``boxes``, read back: [frets as the position writes them, base fret].
BOXES = """((boxes) => [...boxes].map((svg) => {
  const marks = [...svg.querySelectorAll('[data-string]')].sort((a, b) => a.dataset.string - b.dataset.string);
  return [marks.map((m) => m.dataset.fret).join(''), Number(svg.dataset.base)];
}))"""
# Each keyboard of ``boards``, read back: [bass, ...the right hand's notes], and its keys' count.
BOARDS = """((boards) => [...boards].map((svg) => {
  const lit = [...svg.querySelectorAll('[data-role]')];
  return { bass: lit.filter((k) => k.dataset.role === 'bass').map((k) => Number(k.dataset.note)),
           on: lit.filter((k) => k.dataset.role === 'on').map((k) => Number(k.dataset.note)).sort((a, b) => a - b),
           keys: svg.querySelectorAll('rect').length };
}))"""
# Sheet for's options (the Instruments sheet's, overlay.js), each with whether it is the one chosen; what follows the
# instrument in the settings, the header's facts and the address.
SETTINGS = """(() => ({
  chips: [...document.getElementById('necks-sheet-for').options].map((o) => [o.textContent, o.selected ? 'true' : 'false']),
  capo: !document.getElementById('capo-row').hidden, easy: !document.getElementById('easy-row').hidden,
  facts: [...document.querySelectorAll('#facts .fact')].map((r) => [r.dataset.fact, r.querySelector('dd').textContent]),
  hash: location.hash,
}))()"""


# Below 1200 px Sheet for is in the phone's sheet: opened for a moment where it is closed. Whether the settings were
# open (they give way to it on a phone), or null where Sheet for shows already (the rail).
OPEN_SHEET = """(() => { if (document.getElementById('necks-sheet-for')) return null;
  const panel = !document.getElementById('panel').hidden;
  document.getElementById('necks-open').click();
  return panel; })()"""


def _with_sheet_for(b: Browser, then):
    was = b.js(OPEN_SHEET)
    if was is not None:
        assert b.wait("document.getElementById('necks-sheet-for') !== null")
    out = then()
    if was is not None:
        b.js("document.querySelector('#necks .ov-close').click()")
        # closed, and its entry off the history, the address it wrote carried down (layers.js)
        assert b.wait("document.getElementById('necks').hidden && !(history.state && history.state.caracoleLayer)")
    return out, was


def settings(b: Browser) -> dict:
    """``SETTINGS`` read, the phone's sheet opened for it and closed again, the settings back where they were open."""
    seen, was = _with_sheet_for(b, lambda: b.js(SETTINGS))
    if was:
        b.js("document.getElementById('more').click()")
        assert b.wait("!document.getElementById('panel').hidden")
    return seen


def choose(b: Browser, name: str) -> None:
    """The instrument ``name`` chosen in Sheet for, as a hand picks it (the phone's sheet opened for it and closed
    again); then the settings open, where its Capo and Easy keys follow it."""
    def pick() -> None:
        value = b.js(f"""[...document.getElementById('necks-sheet-for').options]
          .find((o) => o.textContent === {json.dumps(name)}).value""")
        b.js(f"({SHEET_FOR})({json.dumps(value)})")
        assert b.wait(f"document.querySelector('#necks .ov-pane[data-tab={json.dumps(value)}]') !== null")
    _with_sheet_for(b, pick)
    if b.js("document.getElementById('panel').hidden"):
        b.js("document.getElementById('more').click()")
        assert b.wait("!document.getElementById('panel').hidden")


def strip(b: Browser) -> list:
    if b.js("document.getElementById('strip').hidden"):
        b.js("document.getElementById('strip-toggle').click()")  # All chord shapes, the strip's switch in ⋯
    return b.js("[...document.querySelectorAll('#strip button')].map((x) => x.lastChild.textContent)")


def first_shapes(inst, names, shift=0):
    return [chord_shapes(inst, parse_chord(name), shift)[0] for name in names]


# --- the setting -------------------------------------------------------------------------------------------


def test_sheet_for_offers_each_instrument_the_viewer_draws_the_guitar_first(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        b.click("#more")
        seen = settings(b)
        choose(b, "Ukulele")
        uke = settings(b)
    assert seen["chips"] == [[n, "true" if n == "Guitar" else "false"] for n in NAMES] and seen["hash"] == ""
    assert [c[1] for c in uke["chips"]] == ["false", "true"] + ["false"] * (len(NAMES) - 2)
    assert uke["hash"] == "#inst=ukulele"


@pytest.mark.parametrize("inst", [UKULELE, UKULELE_LOW_G, BARITONE], ids=lambda i: i.id)
def test_a_ukulele_draws_each_chord_as_a_four_string_box_as_python_shapes_it(tmp_path, inst):
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#t=3") as b:
        choose(b, inst.name)
        names = strip(b)
        drawn = b.js(BOXES + "(document.querySelectorAll('#strip svg'))")
        strings = b.js("[...document.querySelectorAll('#strip svg')].map((s) => s.querySelectorAll('[data-string]').length)")
        b.click('#sheet .c[data-c="1"]')
        assert b.wait("!document.getElementById('card').hidden")
        card = [b.js(BOXES + "(document.querySelectorAll('#diagram svg'))")[0], b.js("document.querySelector('#alts .count').textContent")]
        b.click("#alts .alt[aria-pressed='true']")  # its next shape
        second = b.js(BOXES + "(document.querySelectorAll('#diagram svg'))")[0]
    assert names == ["Eb", "Cm", "Ab", "Bb7", "Fm7", "Db", "Eb/G", "G"]
    expected = first_shapes(inst, SONG_CHORDS, 3)
    assert drawn == [[p[0], p[2]] for p in expected] and set(strings) == {4}
    cm = chord_shapes(inst, parse_chord("Am"), 3)
    assert card == [[cm[0][0], cm[0][2]], f"1 of {len(cm)}"] and second == [cm[1][0], cm[1][2]]


def test_the_piano_draws_each_chord_as_a_keyboard_its_notes_lit_c4_to_b5_and_no_left_hand(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        choose(b, "Piano")
        strip(b)
        drawn = b.js(BOARDS + "(document.querySelectorAll('#strip svg'))")
        b.click('#sheet .c[data-c="6"]')  # C/E
        assert b.wait("document.getElementById('card-name').textContent === 'C/E'")
        card = [b.js(BOARDS + "(document.querySelectorAll('#diagram svg'))")[0],
                b.js("document.querySelector('#alts .count').textContent"),
                b.js("document.getElementById('shape-note').textContent")]
        b.click("#alts .alt[aria-pressed='true']")  # its next shape
        second = [b.js(BOARDS + "(document.querySelectorAll('#diagram svg'))")[0],
                  b.js("document.getElementById('shape-note').textContent")]
        wide = b.js("[document.getElementById('diagram').getBoundingClientRect().width, document.documentElement.scrollWidth]")
    for board, position in zip(drawn, first_shapes(PIANO, SONG_CHORDS), strict=True):
        assert board["bass"] == [] and board["on"] == position and board["keys"] == 24  # C4 to B5
    c_e = chord_shapes(PIANO, parse_chord("C/E"))
    assert card[0]["bass"] == [] and card[0]["on"] == c_e[0] == [64, 72, 76, 79] and card[1] == "1 of 3"
    assert card[2] == "Root position"  # no left hand to name (the owner's pick of 2026-12-04)
    assert second[0]["on"] == c_e[1] and second[1] == "1st inversion"
    assert card[0]["keys"] == second[0]["keys"] == 24  # one keyboard, C4 to B5, for all: the card keeps its width
    assert wide[0] >= 80 and wide[1] == 390  # a keyboard, wider than a chord's box, and nothing sideways


# --- the capo, folded in on the piano -------------------------------------------------------------------------


# --- easy keys -----------------------------------------------------------------------------------------------


# --- the rail of necks --------------------------------------------------------------------------------------


# Each of the rail's two menus, its words, and whether it lies whole inside the rail's head, beside Hide.
MENUS_FIT = """(() => { const hide = document.querySelector('#necks .nk-hide, #necks .ov-close').getBoundingClientRect();
  const rail = document.getElementById('necks').getBoundingClientRect();
  return [...document.querySelectorAll('#necks .ov-menu')].map((m) => { const r = m.getBoundingClientRect();
    return [[...m.childNodes].filter((n) => n.nodeName !== 'SELECT').map((n) => n.textContent).join('')
      .replace(/\\s+/g, ' ').trim(), r.left >= rail.left && m.scrollWidth <= m.clientWidth + 0.5
      && (r.bottom <= hide.top || r.top >= hide.bottom || r.right <= hide.left)]; }); })()"""


# --- kept, carried, in the address -----------------------------------------------------------------------------


def test_the_instrument_is_kept_for_every_sheet_and_in_the_address(tmp_path):
    url, other = written(tmp_path, SONG), written(tmp_path, IN_E, name="Other")
    with open_viewer(tmp_path, url) as b:
        choose(b, "Ukulele")
        reload(b)
        reloaded = settings(b)
        reopen(b, other)
        elsewhere = [settings(b), b.js("[...document.querySelectorAll('#strip svg')].length")]
        choose(b, "Guitar")
        reopen(b, url)
        guitar = settings(b)
        reopen(b, url + "#inst=piano")
        asked = settings(b)
        reopen(b, url + "#inst=kazoo")
        unknown = settings(b)
    assert reloaded["chips"][1][1] == "true" and reloaded["hash"] == "#inst=ukulele"
    assert elsewhere[0]["chips"][1][1] == "true" and elsewhere[0]["hash"] == "#inst=ukulele"
    assert guitar["chips"][0][1] == "true" and guitar["hash"] == ""
    assert asked["chips"][4][1] == "true" and asked["facts"] == [["key", "C"]]
    assert unknown["chips"][0][1] == "true" and unknown["hash"] == ""  # one the viewer doesn't draw: the guitar


def test_served_in_its_sandbox_the_address_keeps_the_instrument(tmp_path):
    sheet = "/Artist/Title/sheet.html"
    with served({sheet: (build_viewer(SONG), viewer_csp)}) as site, open_viewer(tmp_path, site + sheet) as b:
        sandboxed = b.js(STORAGE)
        choose(b, "Baritone ukulele")
        reload(b)
        seen = settings(b)
    assert sandboxed is False
    assert seen["chips"][3][1] == "true" and seen["hash"] == "#inst=baritone"


def songbook(songs: list[BookSong]) -> str:
    return build_songbook("Campfire", songs)


def test_a_served_songbook_carries_the_instrument_from_song_to_song(tmp_path):
    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa"), BookSong("Two", "Synthetic", cho=IN_E, id="bbbb")]
    page = "/_songbooks/Campfire/songbook.html"
    with served({page: (songbook(songs), songbook_csp)}) as site, \
            open_viewer(tmp_path, site + page + "#song-1") as b:
        choose(b, "Piano")
        follow(b, "document.querySelector('#song-1 a[rel=next]').click()")
        two = [settings(b), b.js(BOARDS + "(document.querySelectorAll('#strip svg'))")]
    assert two[0]["chips"][4][1] == "true" and two[0]["hash"] == "#song-2=&inst=piano"
    assert two[0]["facts"] == [["key", "E"]]


THREE = "{title: Three}\n{artist: Synthetic}\n{key: G}\n{comment: Verse}\n[G]la la [C]la la [D]la\n"


# --- a phone's width ------------------------------------------------------------------------------------------


# --- an instrument another script draws --------------------------------------------------------------------------

KAZOO = instruments.Instrument("kazoo", "Kazoo", "kazoo", capo=False, voice="guitar", about="Hum along.")
REGISTER = """window.caracoleInstruments.register('kazoo', {
  header: (view) => 'Kazoo in ' + view.key + ', ' + view.chords.length + ' chords',
  diagram: (view, chord, bare) => { const p = document.createElement('p'); p.className = 'kz' + (bare ? ' bare' : '');
    p.textContent = 'hum ' + view.names[chord.root]; return p; },
  notes: (view, chord) => [60 + chord.root],
})"""


def test_an_instrument_a_script_registers_is_offered_then_drawn_by_it(tmp_path, monkeypatch):
    monkeypatch.setattr(instruments, "INSTRUMENTS", (*instruments.INSTRUMENTS, KAZOO))
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo") as b:
        before = settings(b)
        b.js(REGISTER)
        after = settings(b)
        choose(b, "Kazoo")
        on = [settings(b), b.js("[...document.querySelectorAll('#strip .kz')].map((p) => p.textContent)"),
              b.js("document.getElementById('inst-panel') === null"),
              b.js("document.querySelector('#facts [data-fact=inst] dt').textContent")]
        strip(b)
        bare = b.js("[...document.querySelectorAll('#strip .kz.bare')].map((p) => p.textContent)")
        b.click('#sheet .c[data-c="0"]')
        assert b.wait("!document.getElementById('card').hidden")
        card = b.js("document.querySelector('#diagram .kz').textContent")
        heard = b.wait("document.documentElement.dataset.heard === '369.99'")  # F#4: its notes, as it says
    assert [c[0] for c in before["chips"]] == NAMES and before["chips"][0][1] == "true"  # not drawn yet: the guitar
    assert [c[0] for c in after["chips"]] == [*NAMES, "Kazoo"]
    # Its line, under the Key line, its name the line's label.
    assert on[0]["facts"] == [["key", "F#m"], ["inst", "Kazoo in F#m, 4 chords"]]
    assert on[3] == "Kazoo"
    assert not on[0]["capo"] and on[2] is True
    assert bare == ["hum F#", "hum D", "hum A", "hum E"] and card == "hum F#" and heard
