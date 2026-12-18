"""The sheet viewer's chord names as Roman numerals (viewer/harmony_tables.py, page.py's data; viewer.js, viewer.css).

"Chord names" in the settings, a segmented control: Chords · + Numerals · Numerals (``nm`` in the address: absent,
``both``, ``numerals``). page.py hands the page harmony.py's answers as tables per mode; the script only looks
them up. The numerals sit after the chord names, or in their place, coloured by family (home, away, pull) unless
the colours are off, a chord from outside the key underlined; a tap (touch) or the mouse over one shows its line,
which names the key it is read in, and opens the chord's card, which names its numeral too. The browser tests open
a viewer in a Chromium of their own (helpers/viewer_pages.py).
"""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

import pytest

from caracole.viewer import build_viewer, harmony
from caracole.viewer.harmony_tables import SHIFTS, fill, page_name, pitch_class, shifted
from caracole.viewer.theory import MODES, Key, map_chord, parse_chord, spelling

from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import NO_STORAGE, viewer as open_viewer, written

IN_C = ("{title: In C}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n"
        "[C]Made up [G]words to [Am]sing a[F]long\n[C]made up [G]words to [Am]sing a[F]long\n\n"
        "{comment: Bridge}\n[D]Five [G]six [D]seven [C]eight\n[Bb]Borrowed [F]from the [C]minor\n")
IN_A_MINOR = ("{title: In A minor}\n{artist: Synthetic}\n{key: Am}\n{comment: Verse}\n"
              "[Am]Down the [G]stairs we [F]go and [E7]on\n[Am]down the [G]stairs we [F]go and [E7]on\n")
# Amazing Grace's chords, made up: D7 is V7, going home; G7 is V7/IV, going to C, with an F from outside the key.
IN_G = ("{title: In G}\n{artist: Synthetic}\n{key: G}\n{comment: Verse}\n"
        "[G]Made up [G7]words to [C]sing a[G]long\n[G]made up [Em]words to [D7]sing a[G]long\n")
NO_KEY = "{title: Riffs}\n{artist: Synthetic}\n{comment: Verse}\n[N.C.]Made up [Xq]words\n"
LONG = "{title: Long}\n{artist: Synthetic}\n{key: G}\n" + "".join(
    f"{{comment: Verse {n}}}\n[G]Synthetic line [D]number {n} [Em]made up to [C]scroll by\n[G/B]and [Am]on it [F]goes\n\n"
    for n in range(40))
PHONE = {"width": 390, "height": 844, "mobile": True}
DESKTOP = {"width": 1280, "height": 800, "mobile": False}


def data_of(html: str) -> dict:
    found = re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S)
    assert found, "no song data"
    return json.loads(found.group(1))


def text_on(text, key: Key, s: int) -> str:
    """A text of the tables (harmony_tables' docstring) on the transposition ``s``, as viewer.js reads it."""
    if isinstance(text, str):
        return text
    if isinstance(text, dict):
        return text["by"][s]
    return fill(text, spelling(Key((key.tonic + s) % 12, key.mode)), s)


def chords_of(cho: str) -> list:
    from caracole.viewer.sheet import parse_sheet

    return [parse_chord(name, strict=False) for name in parse_sheet(cho).chords]


# --- the tables -------------------------------------------------------------------------------------


def test_c_majors_chords_are_numbered_against_c():
    data = data_of(build_viewer(IN_C))
    assert [n[0] for n in data["numerals"]["ionian"][:6]] == ["I", "V", "vi", "IV", "V/V", "♭VII"]
    assert data["families"]["ionian"][:4] == ["home", "pull", "home", "away"]
    assert data["families"]["ionian"][5] is None and data["relations"]["ionian"][5] == "borrowed"
    assert data["numerals"]["ionian"][4] == ["V/V", "", "V", "", "", None, "V"]  # the parts of Numeral


def test_a_minors_chords_are_numbered_against_a_minors_major_scale():
    data = data_of(build_viewer(IN_A_MINOR))
    assert data["key"]["mode"] == "aeolian"
    assert [n[0] for n in data["numerals"]["aeolian"]] == ["i", "♭VII", "♭VI", "V7"]


def test_every_mode_has_its_own_table_of_the_chords_mapped_there():
    data = data_of(build_viewer(IN_C))
    chords = chords_of(IN_C)
    for mode in MODES:
        key = Key(0, mode)
        mapped = [map_chord(c, Key(0, "ionian"), mode) for c in chords]
        assert [n[0] for n in data["numerals"][mode][:3]] == [harmony.numeral(c, key).text for c in mapped[:3]], mode


def test_each_sections_colours_are_read_in_each_modes_key_none_struck_and_the_page_names_them():
    # The Harmony tab's colours (harmony_tables' docstring): a section's, as colours_of reads the record's, but none the
    # precision check struck; the data's colours name those alone, with what each is often heard as and whether the
    # library page offers it as a chip.
    from caracole.viewer.colours import CHIPS, COLOURS, SHARES

    rules = {r.id: r for r in COLOURS}
    rock = "{title: Rock}\n{artist: Synthetic}\n{key: C}\n" + "[C]a [Bb]b [F]c [C]d\n" * 4
    data = data_of(build_viewer(rock))
    [row] = data["progressions"]["ionian"]
    # I ♭VII IV is the double plagal, and a Mixolydian ♭VII and a borrowed chord too, which the check struck.
    assert row[1] == ["I", "♭VII", "IV"] and row[9] == ["double-plagal"]
    assert {"flat-seven", "borrowed"} <= set(SHARES["struck"])
    double = rules["double-plagal"]
    assert data["colours"]["double-plagal"] == {"name": double.name, "heard_as": double.heard_as,
                                                "chip": "double-plagal" in CHIPS}
    assert set(data["colours"]) == {c for rows in data["progressions"].values() for r in rows for c in r[9]}
    assert list(data["colours"]) == [r.id for r in COLOURS if r.id in data["colours"]]  # in COLOURS' order
    # A loop played once is no colour, and a sheet with none names none.
    once = data_of(build_viewer("{title: Once}\n{artist: Synthetic}\n{key: C}\n[C]a [Bb]b [F]c [C]d\n"))
    assert once["progressions"]["ionian"][0][9] == [] and once["colours"] == {}


def test_a_chord_read_two_ways_on_the_sheet_has_a_reading_for_each_place():
    # D goes to G (V/V), then to C (C Lydian's II): the second place has a reading of its own.
    data = data_of(build_viewer(IN_C))
    numerals = data["numerals"]["ionian"]
    places = data["places"]["ionian"]
    assert numerals[4][0] == "V/V"
    assert len(places) == 1
    (place, reading), = places.items()
    assert int(place) == 10  # the 11th chord on the page: [C][G][Am][F] [C][G][Am][F] [D][G] [D]
    assert numerals[reading][0] == "II"
    assert "Lydian" in text_on(data["explains"]["ionian"][reading], Key(0, "ionian"), 0)


@pytest.mark.parametrize("mode", ["ionian", "aeolian", "dorian"])
def test_each_line_names_the_key_shown_on_every_transposition(mode):
    data = data_of(build_viewer(IN_C))
    for i in range(len(chords_of(IN_C))):
        for s in SHIFTS:
            shown = Key(s % 12, mode)
            words = f"{spelling(shown)[s % 12]} {harmony._mode_word(mode)}"
            line = text_on(data["explains"][mode][i], Key(0, mode), s)
            assert line.startswith(data["numerals"][mode][i][0] + ": ") and words in line, (s, line)


def test_the_lines_are_harmonys_on_every_transposition():
    data = data_of(build_viewer(IN_A_MINOR))
    chords = chords_of(IN_A_MINOR)
    key = Key(9, "aeolian")
    goes = [chords[1], chords[2], chords[3], chords[0]]  # Am G F E7, round again
    for i, chord in enumerate(chords):
        for s in SHIFTS:
            assert text_on(data["explains"]["aeolian"][i], key, s) == harmony.explain(
                shifted(chord, s), Key((9 + s) % 12, "aeolian"), shifted(goes[i], s))


def test_the_data_carries_no_glossary():
    # A numeral's line and its chord's card say what it does; no page explains the notation as a whole any more
    # (the PDF's legend is pdf_text.py's, from harmony.glossary).
    assert "glossary" not in data_of(build_viewer(IN_A_MINOR)) and "numerals" in data_of(build_viewer(IN_A_MINOR))


def test_each_chord_and_each_alternative_has_its_notes_and_its_scale_for_a_solo():
    data = data_of(build_viewer(IN_C))
    assert data["tones"]["C"] == "C E G|R 3 5|0 4 7"
    assert data["tones"]["D"] == "D F# A|R 3 5|2 6 9"  # C, two semitones up
    assert data["tones"]["Bb"] == "Bb D F|R 3 5|10 2 5"
    word = data["scaleWords"][data["solo"]["ionian"][2]]
    assert word == "minor" and data["scales"]["A minor"] == "A minor|A B C D E F G"  # Am in C: A Aeolian
    assert data["scales"]["B minor"] == "B minor|B C# D E F# G A"
    alt = data["alts"]["ionian"][0][0]  # C's first alternative, and its own
    names = spelling(Key(0, "ionian"))
    name = names[alt[0]] + alt[1] + ("" if alt[2] is None else "/" + names[alt[2]])
    assert name in data["tones"] and len(data["altSolo"]["ionian"][0]) == len(data["alts"]["ionian"][0])
    assert data["altNumerals"]["ionian"][0][0][0] in "hapbslo"


def test_tones_carry_each_notes_pitch_class():
    # A third field, for the numeral's tooltip: each note's pitch class, so that the page draws the chord on a circle
    # and a keyboard by looking them up. The card's notes read the first two fields, as before.
    data = data_of(build_viewer(IN_G))
    assert data["tones"]["D7"] == "D F# A C|R 3 5 ♭7|2 6 9 0"
    assert data["tones"]["G7"] == "G B D F|R 3 5 ♭7|7 11 2 5"
    for chord in {c for c in chords_of(IN_G) if c is not None}:
        for s in SHIFTS:
            shown = Key((7 + s) % 12, "ionian")
            notes, steps, pcs = data["tones"][page_name(chord, spelling(shown), s)].split("|")
            found = harmony.chord_tones(shifted(chord, s), shown)
            assert notes.split(" ") == [n for n, _ in found] and steps.split(" ") == [t for _, t in found]
            assert [int(pc) for pc in pcs.split(" ")] == [pitch_class(n) for n, _ in found], (chord, s)
            assert {int(pc) for pc in pcs.split(" ")} == shifted(chord, s).pitch_classes, (chord, s)
    for named in data["tones"].values():  # every chord the page can name, its alternatives too
        notes, _, pcs = named.split("|")
        assert [int(pc) for pc in pcs.split(" ")] == [pitch_class(n) for n in notes.split(" ")], named


def test_a_song_with_no_key_has_no_numerals_but_its_chords_notes():
    data = data_of(build_viewer(NO_KEY))
    assert data["key"] is None
    assert "numerals" not in data and "tones" in data


def test_a_long_songs_tables_grow_with_its_chords_not_its_lines():
    short = data_of(build_viewer(LONG.split("{comment: Verse 2}")[0]))
    long = data_of(build_viewer(LONG))
    for name in ("numerals", "explains", "families", "relations", "altNumerals", "tones", "scales"):
        assert len(json.dumps(long[name])) == len(json.dumps(short[name])), name
    assert len(json.dumps(long["places"])) <= len(json.dumps(short["places"])) + 200


# --- in a browser ------------------------------------------------------------------------------------

# Each chord of the sheet as the page shows it: its text, its numeral and the numeral's classes, its label.
SHEET = """(() => [...document.querySelectorAll('#sheet .c')].map((c) => {
  const nm = c.querySelector('.nm');
  return {text: c.textContent, nm: nm ? nm.textContent : null, cls: nm ? nm.className : '',
          label: c.getAttribute('aria-label')};
}))()"""
C_NAMES = ["C", "G", "Am", "F", "C", "G", "Am", "F", "D", "G", "D", "C", "Bb", "F", "C"]
C_NUMERALS = ["I", "V", "vi", "IV", "I", "V", "vi", "IV", "V/V", "V", "II", "I", "♭VII", "IV", "I"]
AM_NAMES = ["Am", "G", "F", "E7"] * 2
AM_NUMERALS = ["i", "♭VII", "♭VI", "V7"] * 2


def middle(b, selector: str, n: int = 0) -> list[float]:
    """The middle of the ``n``-th element ``selector`` finds, scrolled into the middle of the screen."""
    found = b.js(f"""(() => {{ const el = document.querySelectorAll({json.dumps(selector)})[{n}];
      if (!el) return null; el.scrollIntoView({{block: 'center'}}); const r = el.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2]; }})()""")
    assert found, selector
    return found


def hover(b, x: float, y: float) -> None:
    b.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)


@in_chromium
@pytest.mark.parametrize(("cho", "names", "numerals"), [(IN_C, C_NAMES, C_NUMERALS), (IN_A_MINOR, AM_NAMES, AM_NUMERALS)],
                         ids=["C major", "A minor"])
@pytest.mark.parametrize("display", ["", "both", "numerals"])
def test_every_display_names_the_chords_as_asked(tmp_path, cho, names, numerals, display):
    url = written(tmp_path, cho) + (f"#nm={display}" if display else "")
    with open_viewer(tmp_path, url, **PHONE) as b:
        shown = b.js(SHEET)
        # Each chord stays over its syllable: its column starts where its words do.
        columns = b.js("""[...document.querySelectorAll('#sheet .s')].map((s) =>
          Math.abs(s.firstElementChild.getBoundingClientRect().left - s.lastElementChild.getBoundingClientRect().left))""")
        wide = b.js("document.documentElement.scrollWidth")
    if not display:
        assert [c["text"] for c in shown] == names and all(c["nm"] is None for c in shown)
    elif display == "both":
        assert [c["text"] for c in shown] == [n + m for n, m in zip(names, numerals, strict=True)]
        assert [c["nm"] for c in shown] == numerals
        assert [c["label"] for c in shown] == [f"{n}, {m}" for n, m in zip(names, numerals, strict=True)]
    else:
        assert [c["text"] for c in shown] == numerals == [c["nm"] for c in shown]
    assert max(columns) <= 1 and wide <= 390


@in_chromium
def test_the_setting_shows_the_numerals_keeps_them_in_the_address_and_colours_them_by_family(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, IN_C), **PHONE) as b:
        b.click("#more")
        chips = b.js("[...document.querySelectorAll('#names > button')].map((c) => [c.getAttribute('aria-label'), "
                     "c.getAttribute('aria-pressed')])")
        b.js("[...document.querySelectorAll('#names > button')][1].click()")
        both = b.js(SHEET)
        address = b.js("location.hash")
        b.js("window.before = true; location.reload()")  # the page loaded again, not the one before it
        assert b.wait("window.before === undefined && document.documentElement.dataset.ready === '1' "
                      "&& document.querySelector('#sheet .nm') !== null")
        again = b.js(SHEET)
        b.click("#more")
        b.click("#roles")
        plain = b.js("[document.documentElement.dataset.roles, document.getElementById('roles').getAttribute('aria-pressed')]")
    assert chips == [["Chords", "true"], ["Chords + numerals", "false"], ["Numerals only", "false"]]
    assert "nm=both" in address and [c["nm"] for c in again] == C_NUMERALS
    classes = {c["nm"]: c["cls"] for c in both}
    assert "r-h" in classes["I"] and "r-p" in classes["V"] and "r-a" in classes["IV"] and "r-h" in classes["vi"]
    assert "out" in classes["♭VII"] and "out" in classes["V/V"] and "out" not in classes["I"]
    assert plain == ["off", "false"]


@in_chromium
def test_a_mode_relabels_the_numerals_and_a_transposition_leaves_them(tmp_path):
    html = build_viewer(IN_C)
    dorian = [n[0] for n in data_of(html)["numerals"]["dorian"]]
    with open_viewer(tmp_path, written(tmp_path, IN_C) + "#nm=both", **PHONE) as b:
        b.click("#t-up")
        b.click("#t-up")
        moved = b.js(SHEET)
        b.click("#more")
        b.js("(() => { const m = document.getElementById('mode-pick'); m.value = 'dorian'; "
             "m.dispatchEvent(new Event('change', {bubbles: true})); })()")
        modal = b.js(SHEET)
    assert [c["nm"] for c in moved] == C_NUMERALS  # a I is a I in every key
    assert [c["text"][:len(n)] for c, n in zip(moved, ["D", "A", "Bm", "G"])] == ["D", "A", "Bm", "G"]
    assert [c["nm"] for c in modal[:4]] == dorian[:4] != C_NUMERALS[:4]


@in_chromium
def test_a_chord_caracole_cant_read_stays_as_written_among_numerals(tmp_path):
    cho = IN_C + "{comment: Break}\n[N.C.]a break [C]then home\n"
    with open_viewer(tmp_path, written(tmp_path, cho) + "#nm=numerals", **PHONE) as b:
        shown = b.js(SHEET)
    assert [c["text"] for c in shown[-2:]] == ["N.C.", "I"] and shown[-2]["nm"] is None


# --- the tooltip: the chord's notes ----------------------------------------------------------------------

# What the tooltip shows: its head (the chord, its numeral and the numeral's classes, its role), its line and key,
# the view shown, the circle's dots ([pitch class, classes, name, centre]) and the shape joining them (the pitch
# class of each corner, in order), the notes listed ([name, interval, classes]), the keyboard's tiles (the same) and
# its keys (the first, and each lit: [MIDI note, role, outside the key]), the line under the picture, the switch
# (its words and its name), and whether Hear it shows; None while it is hidden.
SEEN = """(() => { const tip = document.getElementById('tip'); if (tip.hidden) return null;
  const q = (s) => tip.querySelector(s), shows = (el) => Boolean(el) && el.getClientRects().length > 0;
  const nm = q('#tip-nm .nm'), shape = q('#tip-clock polygon');
  const pc = (x, y) => (Math.round(Math.atan2(x - 75, 75 - y) / (Math.PI / 6)) + 12) % 12;
  return {chord: q('#tip-chord').textContent, nm: nm ? nm.textContent : null, nmClass: nm ? nm.className : '',
    role: q('#tip-role').textContent, line: q('#tip-line').textContent, key: q('#tip-key').textContent,
    view: tip.dataset.view, picture: shows(q('#tip-pic')),
    dots: [...tip.querySelectorAll('#tip-clock circle.tc-dot')].map((d) => [Number(d.dataset.pc),
      d.getAttribute('class').split(' ').slice(1).sort(), tip.querySelector(`#tip-clock text[data-pc="${d.dataset.pc}"]`).textContent,
      [Number(d.getAttribute('cx')), Number(d.getAttribute('cy'))]]),
    dashed: [...tip.querySelectorAll('#tip-clock circle.tc-dot')].filter((d) => getComputedStyle(d).strokeDasharray !== 'none')
      .map((d) => Number(d.dataset.pc)),
    shape: shape ? shape.getAttribute('points').trim().split(/\\s+/).map((p) => pc(...p.split(',').map(Number))) : null,
    notes: [...tip.querySelectorAll('#tip-notes li')].filter(shows).map((li) => [li.children[0].textContent,
      li.children[1].textContent, li.className]),
    circle: shows(q('#tip-circle')), keys: shows(q('#tip-keys')),
    tiles: [...tip.querySelectorAll('#tip-tiles li')].map((li) => [li.children[0].textContent, li.children[1].textContent,
      li.className]),
    first: q('#tip-kb rect[data-note]') ? Number(q('#tip-kb rect[data-note]').dataset.note) : null,
    board: [...tip.querySelectorAll('#tip-kb rect[data-role]')].map((r) => [Number(r.dataset.note), r.dataset.role,
      r.classList.contains('off')]).sort((a, b) => a[0] - b[0]),
    switch: shows(q('#tip-view')) ? [q('#tip-view').textContent, q('#tip-view').getAttribute('aria-label')] : null,
    off: shows(q('#tip-off')) ? q('#tip-off').textContent : null,
    hear: shows(q('#tip-hear')), beside: q('#tip-hear').parentNode === q('#tip-view').parentNode,
    shapes: !!q('#tip-card')};
})()"""


def tip_on(b, n: int) -> dict:
    """The mouse over the ``n``-th numeral of the sheet, from afar: its tooltip, once it shows."""
    hover(b, 5, 5)
    assert b.wait("document.getElementById('tip').hidden", timeout=3)
    hover(b, *middle(b, "#sheet .nm", n))
    assert b.wait("!document.getElementById('tip').hidden")
    return b.js(SEEN)


@in_chromium
def test_the_view_chosen_is_kept_for_every_page(tmp_path):
    url, other = written(tmp_path, IN_G), written(tmp_path, IN_C, name="Other")
    with open_viewer(tmp_path, url + "#nm=both", **DESKTOP) as b:
        tip_on(b, 6)
        b.click("#tip-view")
        kept = b.js("localStorage.getItem('caracole-viewer-tipview')")
        b.open(other + "#nm=both")
        assert b.wait("document.documentElement.dataset.ready === '1' && location.href.includes('Other')")
        elsewhere = tip_on(b, 1)
        b.click("#tip-view")
        again = b.js("localStorage.getItem('caracole-viewer-tipview')")
    assert kept == "keys" and elsewhere["view"] == "keys" and elsewhere["keys"] and again == "circle"
    with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)), width=1280, height=800) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=NO_STORAGE)
        b.open(url + "#nm=both")
        assert b.wait("document.documentElement.dataset.ready === '1'")
        refused = tip_on(b, 6)
        b.click("#tip-view")
        switched = tip_on(b, 1)
        errors = b.js("document.documentElement.dataset.error || null")
    assert refused["view"] == "circle" and switched["view"] == "keys" and switched["keys"] and errors is None


# --- the card's Circle & keyboard: the tooltip from a chord's name ----------------------------------------------------


@in_chromium
def test_it_follows_the_chord_played_now(tmp_path):
    data = data_of(build_viewer(IN_G))
    alt = data["alts"]["ionian"][4][0]  # D7's first alternative
    names = spelling(Key(7, "ionian"))
    alt_name = names[alt[0]] + alt[1] + ("" if alt[2] is None else "/" + names[alt[2]])
    with open_viewer(tmp_path, written(tmp_path, IN_G), **DESKTOP) as b:
        b.js("document.querySelectorAll('#sheet .c')[6].click()")
        assert b.wait("!document.getElementById('card').hidden")
        b.js("document.querySelectorAll('#alts .alt')[1].click()")  # the alternative, tried
        b.click("#use")  # and played for every D7
        assert b.wait(f"document.querySelectorAll('#sheet .c')[6].textContent === {json.dumps(alt_name)}")
        b.click("#card-tip")
        assert b.wait("!document.getElementById('tip').hidden")
        chosen = b.js(SEEN)
    assert chosen["chord"] == alt_name and chosen["line"] == f"{chosen['nm']}: your swap for D7."
    assert [n for n, _, _ in chosen["notes"]] == data["tones"][alt_name].split("|")[0].split(" ")
