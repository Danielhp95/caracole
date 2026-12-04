"""The handpan on a sheet's page (viewer/handpan.js, registered with instruments.js): its tab in the rail with the
key's pan and a pan a chord, drawn mirrored as the owner's D Kurd 10 from handpan.py's rows (its geometry pinned),
each note lit by pitch class, what a key or a chord lacks said, its card and strip, no chips, and a phone's width.
The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py)."""

from __future__ import annotations

import itertools
import math
import re

import pytest

from caracole.viewer import build_viewer, page, viewer_csp
from caracole.viewer.book import BookSong, build_songbook, songbook_csp
from caracole.viewer.handpan import chord_on_pan
from caracole.viewer.theory import parse_chord

from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import viewer as open_viewer, written

from test_viewer_handpan import IN_D_MINOR, PAN
from test_viewer_instruments_page import DESKTOP, MENUS_FIT, settings

pytestmark = CHROMIUM_MARKS

PHONE = {"width": 390, "height": 844, "mobile": True}
LIT = "[...root.querySelectorAll('.pan-note:not([data-role=off])')].map((n) => n.dataset.note | 0)"
FIELDS = """[...document.querySelectorAll('#necks .pan-key .pan-field')].map((f) => [f.parentNode.dataset.note | 0,
  ...['cx', 'cy', 'rx', 'ry'].map((a) => parseFloat(f.getAttribute(a)))])"""
SHELL = "parseFloat(document.querySelector('#necks .pan-key .pan-shell').getAttribute('r'))"
DING = "parseFloat(document.querySelector('#necks .pan-key .pan-ding').getAttribute('r'))"
# Sheet for's and Showing's words, then the last of Showing's entries.
TABS = """[...[...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent),
  [...document.getElementById('necks-showing').options].pop().textContent]"""
CHORDS = f"""[...document.querySelectorAll('#necks .pan-chord')].map((root) => [root.dataset.chord, {LIT},
  root.querySelector('.pan-lacks').textContent])"""
IN_E = "{title: In E}\n{artist: A}\n{key: E}\n[E]la [A]la [B7]la\n"
IN_E_MINOR = "{title: In Em}\n{artist: A}\n{key: Em}\n[Em]la [C]la [D]la\n"
KEYLESS = "{title: Keyless}\n{artist: A}\n[Dm]la [E7]la\n"


def on_pan(tmp_path, cho=IN_D_MINOR, **size):
    return open_viewer(tmp_path, written(tmp_path, cho) + "#inst=handpan", **(size or DESKTOP))


def drawn(tmp_path) -> tuple[list, float, float]:
    with on_pan(tmp_path) as b:
        return b.js(FIELDS), b.js(SHELL), b.js(DING)


def test_sheet_for_offers_the_handpan_last(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, IN_D_MINOR)) as b:
        seen = settings(b)
    assert seen["chips"][-1] == ["Handpan", "false"]


def test_the_handpan_pane_draws_the_pan_with_the_keys_notes_lit_and_says_the_fit(tmp_path):
    with on_pan(tmp_path) as b:
        tabs = b.js(TABS)
        seen = b.js("""(() => { const root = document.querySelector('#necks .pan-key');
          return [root.querySelector('svg.pan').dataset.pan, [...root.querySelectorAll('.pan-note')].map((n) =>
            [n.dataset.note | 0, n.dataset.role]), root.querySelector('.pan-fit').textContent]; })()""")
    assert tabs == ["Handpan", "Handpan", "Harmony"] and seen[0] == "d-kurd-10"
    assert [n for n, _ in seen[1]] == [50, 57, 58, 60, 62, 64, 65, 67, 69, 72]
    assert all(role != "off" for _, role in seen[1])
    assert [n for n, role in seen[1] if role == "root"] == [50, 62]
    assert seen[2] == "Dm: every note on the pan"


def test_a_key_the_pan_lacks_notes_of_says_how_many_and_which(tmp_path):
    with on_pan(tmp_path, IN_E) as b:
        seen = b.js(f"(() => {{ const root = document.querySelector('#necks .pan-key'); return [root.querySelector("
                    f"'.pan-fit').textContent, {LIT}]; }})()")
    assert seen == ["E: 2 of 7 on the pan · no F#, G#, B, C#, D#", [57, 64, 69]]


def test_a_chords_card_lights_every_octave_of_its_notes_and_says_what_the_pan_lacks(tmp_path):
    with on_pan(tmp_path) as b:
        chords = b.js(CHORDS)
        b.click('#sheet .c[data-c="3"]')  # E7
        assert b.wait("document.getElementById('card-name').textContent === 'E7'")
        card = b.js(f"(() => {{ const root = document.getElementById('diagram'); return [{LIT}, "
                    "root.querySelector('.pan-lacks').textContent]; })()")
    by = {name: (lit, lacks) for name, lit, lacks in chords}
    for name, (lit, _) in by.items():
        assert lit == chord_on_pan(PAN, parse_chord(name))[0], name
    assert by["Dm"] == ([50, 57, 62, 65, 69], "") and by["C"][0] == [60, 64, 67, 72]
    assert by["E7"] == ([50, 62, 64], "no G#, B") and by["F#"][0] == [58]  # its A# is the pan's Bb3
    assert by["B"] == ([], "not on the pan")
    assert card == [[50, 62, 64], "no G#, B"]


def test_the_pan_is_drawn_mirrored_as_the_owners_d_kurd_10(tmp_path):
    fields, _, _ = drawn(tmp_path)
    at = {note: (cx, cy) for note, cx, cy, _, _ in fields}
    assert at[58][0] < 60 < at[60][0]  # Bb3 on the left, C4 on the right
    assert max(at, key=lambda n: at[n][1]) == 57  # A3 the nearest: the lowest drawn
    assert sorted(at, key=lambda n: at[n][1])[:2] == [69, 72]  # A4, then C5: the farthest pair,
    assert at[69][0] < 60 < at[72][0]  # either side of the axis
    assert at[62][1] == at[64][1] == 60 and at[62][0] < 60 < at[64][0]  # D4 level with E4 and the ding
    assert at[65][1] < at[67][1]  # F4 a little above G4
    for note, a, d in PAN.fields:  # each where its row says, d in hundredths
        assert at[note] == pytest.approx((60 + 56.4 * d / 100 * math.sin(math.radians(a)),
                                          60 - 56.4 * d / 100 * math.cos(math.radians(a))), abs=0.01)


def test_every_field_is_inside_the_shell_and_none_overlaps_another_or_the_ding(tmp_path):
    fields, shell, ding = drawn(tmp_path)
    assert (shell, ding) == (56.4, 12)
    round_ = {note: (cx, cy, max(rx, ry)) for note, cx, cy, rx, ry in fields}  # a field, as a circle round it
    for note, (cx, cy, r) in round_.items():
        out = math.hypot(cx - 60, cy - 60)
        assert out + r <= shell and out - r > ding, note
    for (a, (ax, ay, ar)), (b, (bx, by, br)) in itertools.combinations(round_.items(), 2):
        assert math.hypot(ax - bx, ay - by) > ar + br, (a, b)


def test_the_higher_the_note_the_smaller_its_field(tmp_path):
    fields, _, _ = drawn(tmp_path)
    wide = [rx for _, _, _, rx, _ in sorted(fields)]
    assert wide == sorted(wide, reverse=True) and len(set(wide)) == 9
    assert wide[0] == 11.4 and wide[-1] / wide[0] == pytest.approx(0.62, abs=0.005)
    assert all(ry / rx == pytest.approx(9.6 / 11.4, abs=0.005) for _, _, _, rx, ry in fields)


def test_a_transposition_lights_other_notes_and_never_moves_the_pan(tmp_path):
    with on_pan(tmp_path) as b:
        before = [b.js(FIELDS), b.js(f"(() => {{ const root = document.querySelector('#necks .pan-key'); return {LIT}; }})()")]
        b.click("#t-up")
        assert b.wait("location.hash.includes('t=1')")
        after = [b.js(FIELDS), b.js(f"(() => {{ const root = document.querySelector('#necks .pan-key'); return {LIT}; }})()")]
    assert before[0] == after[0] and before[1] != after[1]


def test_the_handpan_has_no_chips_and_a_var_in_its_address_names_none(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, IN_D_MINOR) + "#inst=handpan&var=d", **DESKTOP) as b:
        seen = b.js("""[document.querySelectorAll('#necks .pan-key .pan-note').length,
          document.querySelectorAll('#necks .inst-panel [data-var], #necks .inst-panel .chip').length,
          location.hash, localStorage.getItem('caracole-viewer-variant')]""")
    assert seen[0] == 10 and seen[1] == 0 and "var" not in seen[2] and seen[3] is None


def test_easy_keys_move_a_song_in_e_minor_onto_the_pan(tmp_path):
    with on_pan(tmp_path, IN_E_MINOR) as b:
        b.click("#more")
        b.js("[...document.querySelectorAll('#easy button')].find((c) => c.firstChild.textContent === 'Dm').click()")
        b.js("document.querySelector('#panel [data-close]').click()")
        assert b.wait("document.querySelector('#necks .pan-fit').textContent.startsWith('Dm')")
        fit = b.js("document.querySelector('#necks .pan-fit').textContent")
    assert fit == "Dm: every note on the pan"


def test_a_sheet_with_no_key_draws_a_handpan_pane_with_no_scale_and_each_chords_pan(tmp_path, monkeypatch):
    monkeypatch.setattr(page, "estimate_key", lambda chords: None)  # real chords, and no key caracole finds
    with on_pan(tmp_path, KEYLESS) as b:
        tabs = b.js(TABS)
        seen = b.js(f"""[document.querySelectorAll('#necks .pan-key').length,
          [...document.querySelectorAll('#necks .pan-chord')].map((root) => [root.dataset.chord, {LIT}]),
          document.querySelector('#necks .inst-panel .hint').textContent]""")
    assert tabs == ["Handpan", "Handpan", "Handpan"]  # Showing's last entry the handpan: no Harmony
    assert seen == [0, [["Dm", [50, 57, 62, 65, 69]], ["E7", [50, 62, 64]]], "No key, so no scale to light."]


def test_export_pdfs_title_names_the_pan(tmp_path):
    with on_pan(tmp_path) as b:
        titles = b.js("[...document.querySelectorAll('#export, #export-fold')].map((e) => e.title)")
    assert titles and all(t.endswith(", Handpan D Kurd 10") for t in titles), titles


def test_no_sideways_scroll_at_390_px_on_the_handpan_sheet(tmp_path):
    with on_pan(tmp_path, **PHONE) as b:
        b.click("#necks-open")
        assert b.wait("document.querySelector('#necks .pan-key') !== null")
        wide = b.js("document.documentElement.scrollWidth")
    assert wide == 390


# Each chord's cell in the pane: its box, its name's, its pan's and its line's (whether under its pan, left-aligned
# with it), the name's weight and the line's colour; and the pane's.
PANS = """(() => { const pane = document.querySelector('#necks .inst-panel').getBoundingClientRect();
  return {pane: [pane.left, pane.right], key: document.querySelector('#necks .pan-key svg.pan').getBoundingClientRect().width,
    chords: [...document.querySelectorAll('#necks .pan-chord')].map((root) => {
      const r = root.getBoundingClientRect(), pan = root.querySelector('svg.pan').getBoundingClientRect();
      const title = root.querySelector('.pan-title'), lacks = root.querySelector('.pan-lacks');
      const t = title.getBoundingClientRect(), l = lacks.getBoundingClientRect();
      return {top: Math.round(r.top), left: r.left, right: r.right, pan: pan.width,
        above: t.bottom <= pan.top + 0.5, under: l.top >= pan.bottom - 0.5,
        aligned: Math.abs(t.left - pan.left) < 1 && Math.abs(l.left - pan.left) < 1,
        bold: Number(getComputedStyle(title).fontWeight) >= 600,
        muted: getComputedStyle(lacks).color !== getComputedStyle(title).color}; })};
})()"""


def rows_of(chords: list[dict]) -> list[list[dict]]:
    """The chords' boxes by their row, top to bottom, each row left to right."""
    rows: dict[int, list[dict]] = {}
    for c in chords:
        rows.setdefault(c["top"], []).append(c)
    return [sorted(rows[top], key=lambda c: c["left"]) for top in sorted(rows)]


def two_a_row(seen: dict, most: float) -> None:
    """Two a row, a column each, each cell its name in bold over its pan, as wide as its column up to ``most``, and
    its line muted under it, all left-aligned."""
    rows = rows_of(seen["chords"])
    assert len(seen["chords"]) >= 5 and all(len(row) == 2 for row in rows[:-1]) and len(rows[-1]) in (1, 2)
    left, right = seen["pane"]
    middle = (left + right) / 2
    for one, two in (row for row in rows if len(row) == 2):
        assert one["right"] <= middle <= two["left"]  # a column each, the pane's halves
    for c in seen["chords"]:
        assert abs(c["pan"] - min(most, c["right"] - c["left"])) < 1, c
        assert c["above"] and c["under"] and c["aligned"] and c["bold"], c
        assert c["muted"], c  # its line in the muted colour, not the name's


def test_on_a_phone_the_handpans_chords_go_two_a_row_name_above_each_pan_up_to_150_px(tmp_path):
    with on_pan(tmp_path, **PHONE) as b:
        b.click("#necks-open")
        assert b.wait("document.querySelector('#necks .pan-chord') !== null")
        b.js("document.querySelector('#necks .ov-handle').click()")  # the whole screen: more of them in view
        assert b.wait("document.getElementById('necks').dataset.sheet === 'full'")
        seen = b.js(PANS)
        wide = b.js("document.documentElement.scrollWidth")
    two_a_row(seen, 150)
    assert all(c["pan"] > 104 for c in seen["chords"])  # larger than one a row was
    assert seen["key"] >= 200  # the key's big pan unchanged
    assert wide == 390


def test_in_the_computers_rail_the_handpans_chords_go_two_a_row_too(tmp_path):
    with on_pan(tmp_path) as b:
        seen = b.js(PANS)
    two_a_row(seen, 150 * 1.15)
    assert all(c["pan"] >= 104 * 1.15 - 0.5 for c in seen["chords"])  # never narrower than the rail's one a row
    assert seen["key"] >= 200 * 1.15 - 0.5


def test_the_handpans_menus_fit_at_1200_px(tmp_path):
    with on_pan(tmp_path, width=1200, height=800, mobile=False) as b:
        found = b.js(MENUS_FIT)
    assert found == [["Sheet for: Handpan ▾", True], ["Showing: Handpan ▾", True]]


def test_a_songbook_carries_the_pans_once():
    html = build_songbook("Campfire", [BookSong("One", "A", cho=IN_D_MINOR, id="aaaa"),
                                       BookSong("Two", "A", cho=IN_D_MINOR, id="bbbb")])
    assert html.count('"pans"') == 1


def test_the_handpans_script_is_inlined_after_the_winds():
    script = (page.HERE / "handpan.js").read_text(encoding="utf-8")
    winds = (page.HERE / "winds.js").read_text(encoding="utf-8")
    for html, csp in ((build_viewer(IN_D_MINOR), None), (build_songbook("Campfire", [BookSong("One", "A", cho=IN_D_MINOR, id="aaaa")]), None)):
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        assert scripts[scripts.index(winds) + 1] == script
    assert page.HERE / "handpan.js" in page.BUILD_FILES
    for word in ("innerHTML", "fetch(", "XMLHttpRequest", "import(", "eval(", "new Function"):
        assert word not in script, word
    assert viewer_csp and songbook_csp
