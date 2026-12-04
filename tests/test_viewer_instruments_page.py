"""The sheet viewer's instrument (viewer.js ``state.inst``, instruments.js): the Instruments sheet's Sheet for, the
ukuleles' four-string boxes and the piano's keyboard drawn as Python shapes them (viewer/instruments.py), the capo
folded in on the piano, the easy keys, the rail of necks, the setting kept as the rail of necks' is, and an
instrument another script registers.

The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py) and read what it draws back: a box's
marks carry their string and fret (data-string, data-fret), a keyboard's keys their note (data-note, data-role).
"""

from __future__ import annotations

import json
from contextlib import nullcontext

import pytest

from caracole.viewer import build_viewer, instruments, viewer_csp
from caracole.viewer.book import BookSong, build_songbook, songbook_csp
from caracole.viewer.instruments import BARITONE, PIANO, UKULELE, UKULELE_LOW_G, chord_shapes
from caracole.viewer.theory import parse_chord

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import SHEET_FOR, sheet_for, show, viewer as open_viewer, written
from test_viewer_necks import STORAGE, follow, reload, reopen, served, to_song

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


def chords(b: Browser) -> list[str]:
    return b.js("[...document.querySelectorAll('#sheet .c')].map((c) => c.textContent)")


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


def test_a_chord_the_ukulele_has_no_shape_for_says_what_it_shows(tmp_path):
    cho = "{title: T}\n{artist: A}\n{key: C}\n{comment: Verse}\n[C5]la [C/E]la [G9]la\n"
    with open_viewer(tmp_path, written(tmp_path, cho)) as b:
        choose(b, "Ukulele")
        notes = []
        for i in range(3):
            b.click(f'#sheet .c[data-c="{i}"]')
            assert b.wait(f"document.getElementById('card-name').textContent === {json.dumps(['C5', 'C/E', 'G9'][i])}")
            notes.append(b.js("document.getElementById('shape-note').textContent"))
    assert notes == ["No shape for this chord. Closest: C.", "Without its bass, E.",
                     "No shape for this chord. Closest: G7."]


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


# What a chord's card holds on a phone: the gap between its last row of shapes and its notes line, and the room under
# the notes line to the card's foot (its padding alone), each a guitar chord's card at 390 x 844.
CARD_ROOM = """(() => {
  const card = document.getElementById('card'), alts = document.getElementById('alts');
  const notes = document.getElementById('card-notes'), box = card.getBoundingClientRect();
  const last = Math.max(...[...alts.children].map((b) => b.getBoundingClientRect().bottom));
  const between = [...card.children].filter((n) => n !== alts && n !== notes && n.tagName !== 'HEADER'
    && n.getBoundingClientRect().height > 0).map((n) => n.id || n.className);
  return {gap: notes.getBoundingClientRect().top - last, foot: box.bottom - notes.getBoundingClientRect().bottom,
    between, height: box.height};
})()"""


def test_a_guitar_chords_card_on_a_phone_has_its_notes_right_under_its_shapes(tmp_path):
    # The owner's ask of 2026-12-04: no blank band above the notes line; the card as tall as what it holds.
    cho = "{title: T}\n{artist: A}\n{key: C}\n{comment: Verse}\n[G]la [C]la\n"
    with open_viewer(tmp_path, written(tmp_path, cho), width=390, height=844, mobile=True) as b:
        b.click('#sheet .c[data-c="0"]')
        assert b.wait("document.getElementById('card-name').textContent === 'G'")
        assert b.js("document.getElementById('card').dataset.kind") == "strings"
        g = b.js(CARD_ROOM)
        b.click('#sheet .c[data-c="1"]')
        assert b.wait("document.getElementById('card-name').textContent === 'C'")
        c = b.js(CARD_ROOM)
    for room in (g, c):
        assert room["between"] == [], room  # no empty line kept for Play … for every …
        assert 0 <= room["gap"] <= 16, room  # the card's gap, no band
        assert room["foot"] <= 24, room  # its padding alone under the notes
    assert abs(g["height"] - c["height"]) <= 90  # as much as their rows of shapes differ, no more


# Each of the Instruments sheet's menus: its select's id, the icon before the name chosen (its data-icon), whether it is
# unheard, drawn in the text's colour, and its height; and the name chosen.
MENU_ICONS = """[...document.querySelectorAll('#necks .ov-menu')].map((m) => {
  const svg = m.querySelector('.ov-val svg, .ov-phrase svg');
  return [m.querySelector('select').dataset.f, svg ? svg.dataset.icon : null,
    svg ? svg.getAttribute('aria-hidden') : null, svg ? svg.getAttribute('stroke') : null,
    svg ? Math.round(svg.getBoundingClientRect().height) : 0, m.querySelector('.ov-val').textContent];
})"""


def test_the_instruments_menus_show_a_little_icon_of_the_one_chosen(tmp_path):
    # The owner's ask of 2026-12-04: before the name chosen in Sheet for and Showing, a small icon of it; it changes
    # with the choice; the guitar's, the ukulele's and the harmonica's are the library card's drawings.
    with open_viewer(tmp_path, written(tmp_path, SONG), width=390, height=844, mobile=True) as b:
        show(b, "piano")
        seen = [b.js(MENU_ICONS)]
        for inst in ("flute", "ukulele-low-g", "low-whistle", "handpan", "recorder", "harmonica"):
            sheet_for(b, inst)
            seen.append(b.js(MENU_ICONS))
        show(b, "harmony")
        seen.append(b.js(MENU_ICONS))
        same = b.js("['guitar', 'ukulele', 'harmonica'].map((n) => JSON.stringify(caracoleOverlay.ICONS[n]) "
                    "=== JSON.stringify(caracoleKinds.GLYPHS[n]))")
    icons = [[(f, icon) for f, icon, *_ in menus] for menus in seen]
    assert icons == [
        [("sheet-for", "guitar"), ("showing", "piano")],
        [("sheet-for", "flute"), ("showing", "flute")],
        [("sheet-for", "ukulele"), ("showing", "ukulele")],
        [("sheet-for", "whistle"), ("showing", "whistle")],
        [("sheet-for", "handpan"), ("showing", "handpan")],
        [("sheet-for", "recorder"), ("showing", "recorder")],
        [("sheet-for", "harmonica"), ("showing", "harmonica")],
        [("sheet-for", "harmonica"), ("showing", "harmony")],
    ]
    for menus in seen:
        for _, _, hidden, stroke, height, name in menus:
            assert hidden == "true" and stroke == "currentColor" and 14 <= height <= 18 and name, menus
    assert same == [True, True, True]  # one guitar, not two


# --- the capo, folded in on the piano -------------------------------------------------------------------------


def test_on_the_piano_the_capo_is_folded_in_and_the_guitar_gets_it_back(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, CAPO_2)) as b:
        guitar = [settings(b)["facts"], chords(b), b.js("document.querySelector('#key-now').textContent")]
        b.click("#more")
        b.click("#capo-up")  # capo 3, by hand: D#m shapes
        moved = [settings(b)["facts"], chords(b)]
        choose(b, "Piano")
        piano = [settings(b), chords(b), b.js("document.querySelector('#key-now').textContent")]
        b.click('#sheet .c[data-c="0"]')
        assert b.wait("!document.getElementById('card').hidden")
        card = [b.js("document.getElementById('card-name').textContent"), b.js("document.getElementById('shape-note').textContent")]
        choose(b, "Guitar")
        back = [settings(b)["facts"], chords(b)]
    assert guitar[0] == [["tuning", "E A D G B E"], ["capo", "2"],
                         ["key", "Em shapes · sounds F#m"]]
    assert guitar[1] == ["Em", "C", "G", "D"]
    assert moved[0] == [["tuning", "E A D G B E"], ["capo", "3"],  # the chords you see a semitone down
                        ["key", "D#m shapes (−1) · sounds F#m"]]
    assert moved[1] == ["D#m", "B", "F#", "C#"]
    # As it sounds: the key it sounds in, no capo said, the chords named as they sound, no Capo row in the settings
    # nor line in the header, and no Tuning line: the piano has no strings.
    assert piano[0]["facts"] == [["key", "F#m"]] and not piano[0]["capo"]
    assert piano[1] == ["F#m", "D", "A", "E"] and piano[2].startswith("F#m") and "capo" not in piano[2]
    assert card == ["F#m", "Root position"]
    assert back[0] == moved[0] and back[1] == ["D#m", "B", "F#", "C#"]


def test_a_ukulele_keeps_the_capo(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, CAPO_2)) as b:
        choose(b, "Ukulele")
        seen = [settings(b), chords(b)]
    assert seen[0]["capo"] and seen[0]["facts"] == [["tuning", "G C E A"], ["capo", "2"],
                                                    ["key", "Em shapes · sounds F#m"]]
    assert seen[1] == ["Em", "C", "G", "D"]


# --- easy keys -----------------------------------------------------------------------------------------------

EASY = """(() => ({ shown: !document.getElementById('easy-row').hidden,
  chips: [...document.querySelectorAll('#easy .chip')].map((c) => [c.firstChild.textContent, c.querySelector('small').textContent,
    c.getAttribute('aria-pressed')]) }))()"""


def test_easy_keys_move_the_song_to_a_key_the_ukulele_plays_well(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        guitar = b.js(EASY)
        choose(b, "Ukulele")
        uke = b.js(EASY)
        b.js("[...document.querySelectorAll('#easy .chip')][0].click()")  # F, a semitone up
        moved = [b.js(EASY), chords(b), b.js("location.hash")]
        choose(b, "Baritone ukulele")
        baritone = b.js(EASY)
        choose(b, "Piano")
        piano = b.js(EASY)
    assert not guitar["shown"] and not piano["shown"]  # the guitar's capo suggests its shapes
    # Nearest E first: F a semitone up, G three up, C four down, Bb six down.
    assert uke["shown"] and uke["chips"] == [["F", "+1", "false"], ["G", "+3", "false"], ["C", "−4", "false"],
                                             ["Bb", "−6", "false"]]
    assert moved[0]["chips"][0] == ["F", "now", "true"] and moved[1] == ["F", "Bb", "C7", "F"]
    assert "t=1" in moved[2]
    assert baritone["chips"][0] == ["F", "now", "true"]  # F is easy on the baritone too


def test_the_guitars_capo_hints_are_the_guitars_alone(tmp_path):
    in_bb = "{title: In Bb}\n{artist: Synthetic}\n{key: Bb}\n{comment: Verse}\n[Bb]la la [Eb]la la [F]la\n"
    hints = "[...document.querySelectorAll('#capo .chip')].map((c) => c.textContent)"
    with open_viewer(tmp_path, written(tmp_path, in_bb)) as b:
        b.click("#more")
        guitar = b.js(hints)
        choose(b, "Ukulele")
        uke = [b.js(hints), b.js(EASY)]
    assert guitar == ["Capo 1A shapes", "Capo 3G shapes"]
    assert uke[0] == [] and uke[1]["chips"][0] == ["Bb", "now", "true"]  # Bb is easy on a ukulele


@pytest.mark.parametrize("name", ["Harmonica", "Flute", "Recorder"])
def test_an_instrument_with_no_capo_is_offered_no_capo_hint(tmp_path, name):
    # None takes a capo: no Capo row, and no capo to press that would move the guitar's while you play it.
    in_bb = "{title: In Bb}\n{artist: Synthetic}\n{key: Bb}\n{comment: Verse}\n[Bb]la la [Eb]la la [F]la\n"
    with open_viewer(tmp_path, written(tmp_path, in_bb)) as b:
        choose(b, name)
        seen = [settings(b), b.js("!document.getElementById('capo-opts').hidden"),
                b.js("[...document.querySelectorAll('#capo .chip')].map((c) => c.textContent)")]
    assert not seen[0]["capo"] and seen[1] is False and seen[2] == []


# --- the rail of necks --------------------------------------------------------------------------------------

RAIL = """(() => ({ shown: !document.getElementById('necks').hidden,
  strings: [...document.querySelectorAll('#necks svg.neck')].map((s) => s.querySelectorAll('.nk-string').length),
  button: !document.getElementById('necks-toggle').hidden,
  menus: [...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent),
  names: [...document.querySelectorAll('#necks .nk-name')].map((n) => n.textContent) }))()"""


GRACE = ("{title: Amazing Grace}\n{artist: John Newton}\n{key: A}\n\n{start_of_verse: Verse 1}\n"
         "[A]Amazing [A7]grace, how [D]sweet the [A]sound\nThat saved a [F#m]wretch like [E]me\n{end_of_verse}\n")


def test_the_pianos_grid_draws_every_chord_on_a_keyboard_of_one_size(tmp_path):
    """The spec's 1.3, a grid of the song's chords on small keyboards: one span of keys for all, so every keyboard is
    as tall as the next and the names stand on one line a row."""
    with open_viewer(tmp_path, written(tmp_path, GRACE, "Amazing Grace"), width=390, height=844, mobile=True) as b:
        show(b, "piano")
        assert b.wait("document.querySelectorAll('#necks .pn-chord svg').length === 5")
        sizes = b.js("""[...document.querySelectorAll('#necks .pn-chord')].map((f) => { const r = f.querySelector('svg')
          .getBoundingClientRect(); return [f.dataset.name, Math.round(r.width), Math.round(r.height),
          Math.round(f.querySelector('figcaption').getBoundingClientRect().top), Math.round(r.top)]; })""")
    assert len({(width, height) for _, width, height, _, _ in sizes}) == 1, sizes
    rows = {}
    for _, _, _, caption, top in sizes:
        rows.setdefault(top, set()).add(caption)
    assert all(len(captions) == 1 for captions in rows.values()), sizes

def test_the_rail_of_necks_has_four_strings_on_a_ukulele_and_keyboards_on_the_piano(tmp_path):
    # Showing opens on the instrument's necks; on the piano, its key's scale over a grid of the chords' keyboards.
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        guitar = b.js(RAIL)
        choose(b, "Ukulele")
        uke = b.js(RAIL)
        dots = b.js("[...document.querySelectorAll('#necks .nk')][0].querySelectorAll('circle[data-p]').length")
        choose(b, "Piano")
        piano = b.js(RAIL)
        grid = b.js("[document.querySelector('#necks .ov-pane').firstElementChild.className, "
                    "[...document.querySelectorAll('#necks .pn-chord figcaption b')].map((f) => f.textContent)]")
        padding = b.js("getComputedStyle(document.body).paddingLeft")
    assert guitar["shown"] and set(guitar["strings"]) == {6} and guitar["button"]
    assert guitar["menus"] == ["Guitar", "Guitar"]
    assert uke["shown"] and set(uke["strings"]) == {4} and len(uke["strings"]) == 8  # a chord's each (the key's: Harmony's)
    assert uke["menus"] == ["Ukulele", "Ukulele"]
    shapes = chord_shapes(UKULELE, parse_chord("C"))
    assert dots == sum(sum(1 for f in p[0] if f != "x") for p in shapes)
    assert piano["shown"] and piano["button"] and padding != "0px"
    # no neck: the key's scale on a keyboard, then the song's chords, each on its own
    assert piano["menus"] == ["Piano", "Piano"] and piano["strings"] == [] and piano["names"] == []
    assert grid == ["kn pn-scale", SONG_CHORDS]



# Each of the rail's two menus, its words, and whether it lies whole inside the rail's head, beside Hide.
MENUS_FIT = """(() => { const hide = document.querySelector('#necks .nk-hide, #necks .ov-close').getBoundingClientRect();
  const rail = document.getElementById('necks').getBoundingClientRect();
  return [...document.querySelectorAll('#necks .ov-menu')].map((m) => { const r = m.getBoundingClientRect();
    return [[...m.childNodes].filter((n) => n.nodeName !== 'SELECT').map((n) => n.textContent).join('')
      .replace(/\\s+/g, ' ').trim(), r.left >= rail.left && m.scrollWidth <= m.clientWidth + 0.5
      && (r.bottom <= hide.top || r.top >= hide.bottom || r.right <= hide.left)]; }); })()"""


@pytest.mark.parametrize("name", ["Guitar", "Ukulele", "Ukulele, low G", "Baritone ukulele", "Piano"])
def test_the_rails_menus_name_the_instrument_whole_and_fit_at_1200_px(tmp_path, name):
    # At the narrowest the rail shows, a long name ("Baritone ukulele") wraps its pair, each menu whole.
    with open_viewer(tmp_path, written(tmp_path, SONG), width=1200, height=800, mobile=False) as b:
        choose(b, name)
        found = b.js(MENUS_FIT)
    assert found == [[f"Sheet for: {name} ▾", True], [f"Showing: {name} ▾", True]]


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


def test_reset_everything_keeps_the_players_instrument(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        choose(b, "Piano")
        b.click("#t-up")
        b.click("#reset-all")
        seen = [settings(b), chords(b)]
    assert seen[0]["chips"][4][1] == "true" and seen[0]["hash"] == "#inst=piano" and seen[1][0] == "C"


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


def test_a_songbook_song_on_its_own_instrument_opens_on_it(tmp_path):
    # A set list played on another instrument than the player's: the song starts there, as it starts in its version.
    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa"),
             BookSong("Two", "Synthetic", cho=IN_E, id="bbbb", start="t=0&inst=ukulele")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(songbook(songs), encoding="utf-8")
    with open_viewer(tmp_path, path.as_uri() + "#song-1") as b:
        choose(b, "Piano")
        to_song(b, 2)
        two = settings(b)
        easy = b.js(EASY)  # the songbook's one block of easy keys, for a song with a key
        choose(b, "Guitar")  # on this song, by hand
        reload(b)
        again = settings(b)
        to_song(b, 1)
        one = settings(b)
    assert two["chips"][1][1] == "true" and "inst=ukulele" in two["hash"]
    assert easy["shown"] and easy["chips"][0] == ["F", "+1", "false"]
    assert again["chips"][0][1] == "true" and "inst=guitar" in again["hash"]
    assert one["chips"][0][1] == "true"  # the player's own, now the guitar


def test_a_songbook_song_set_on_the_guitar_opens_on_it_whatever_the_players_instrument(tmp_path):
    # songbook.py names the guitar in the start of a song set on it (instrument = "guitar")
    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa"),
             BookSong("Two", "Synthetic", cho=IN_E, id="bbbb", start="t=0&inst=guitar"),
             BookSong("Three", "Synthetic", cho=SONG, id="cccc")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(songbook(songs), encoding="utf-8")
    with open_viewer(tmp_path, path.as_uri() + "#song-1") as b:
        choose(b, "Piano")
        to_song(b, 2)
        two = settings(b)
        to_song(b, 3)
        three = settings(b)
    assert two["chips"][0][1] == "true"
    assert three["chips"][4][1] == "true"  # the player's own again


THREE = "{title: Three}\n{artist: Synthetic}\n{key: G}\n{comment: Verse}\n[G]la la [C]la la [D]la\n"


@pytest.mark.parametrize("where", ["file", "served"])
def test_the_song_after_one_on_its_own_instrument_is_on_the_players_again(tmp_path, where):
    # A set list's song on the ukulele, the player on the piano: the songs after it, and back before it, are the
    # player's, from a file (the browser keeps the piano) and in caracole serve's sandbox (the address alone does).
    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa"),
             BookSong("Two", "Synthetic", cho=IN_E, id="bbbb", start="t=0&inst=ukulele"),
             BookSong("Three", "Synthetic", cho=THREE, id="cccc")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(songbook(songs), encoding="utf-8")
    pages = {"/_songbooks/Campfire/songbook.html": (songbook(songs), songbook_csp)}
    with served(pages) if where == "served" else nullcontext() as site:
        page = site + "/_songbooks/Campfire/songbook.html" if site else path.as_uri()
        with open_viewer(tmp_path, page + "#song-1") as b:
            choose(b, "Piano")
            to_song(b, 2)
            two = settings(b)
            to_song(b, 3)
            three = settings(b)
            to_song(b, 1)
            one = settings(b)
            to_song(b, 2)
            choose(b, "Baritone ukulele")  # the player's now, chosen on the song by hand
            b.click("#reset-all")  # the song's own again
            reset = settings(b)
            to_song(b, 3)
            after = settings(b)
    assert two["chips"][1][1] == "true"  # its own: the ukulele
    assert three["chips"][4][1] == "true" and "inst=piano" in three["hash"]
    assert one["chips"][4][1] == "true" and "inst=piano" in one["hash"]
    assert reset["chips"][1][1] == "true" and after["chips"][3][1] == "true" and "inst=baritone" in after["hash"]


# --- a phone's width ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_no_sideways_scroll_at_390_px_with_the_strip_and_a_card_open(tmp_path, name):
    with open_viewer(tmp_path, written(tmp_path, SONG)) as b:
        choose(b, name)
        b.js("document.querySelector('#panel [data-close]').click()")
        strip(b)
        b.click('#sheet .c[data-c="3"]')
        assert b.wait("!document.getElementById('card').hidden")
        seen = b.js("""[document.documentElement.scrollWidth, innerWidth,
          Math.max(...[...document.querySelectorAll('#alts .alt')].map((a) => a.getBoundingClientRect().right)),
          document.getElementById('card').getBoundingClientRect().right,
          document.querySelectorAll('#alts .alt').length]""")
    assert seen[0] == seen[1] == 390
    assert seen[2] <= seen[3] and seen[4] > 1  # every diagram of the row whole, inside the card: it wraps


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
