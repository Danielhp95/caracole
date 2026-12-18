"""The sheet's lines on the page (page.py ``_line_html``, viewer.css), in Chromium: a line of chords alone that writes
bars (``sheet.BAR``) is a row of bar cells (``span.barcell``), each with its chords and a dot (``.beat``) for each
beat after a chord's first (``sheet.bars``: four a bar, shared evenly); the row wraps between cells, never inside one.
A bar is a row of even beat slots, each chord in the slot it starts on and a dot in the middle of each other one, and
every bar of a section is as wide as its widest (viewer.js ``barWidths``), so the bar lines stack down its rows as a
chart's: at ease where the column has the room, closer where that keeps a written line's bars on one row.
A line of chords without bars is spaced evenly, as before. A word a chord falls inside ("dis[E]courteously") is one
group of its columns (``span.word``), which wraps whole, and keeps the readings' room with Pinyin on."""

from __future__ import annotations

import pytest

from caracole.viewer.book import BookSong, build_songbook

from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import tap_at, viewer as open_viewer, written
from test_viewer_text_size import LAID_OUT

pytestmark = CHROMIUM_MARKS  # every test here opens a page in Chromium

INTRO = (
    "{title: Greensleeves}\n{artist: Traditional}\n{key: Am}\n{comment: Intro}\n"
    "[Am] [C] [*|] [G] [Em] [*|] [Am] [*|] [E] [*|]\n"
    "{comment: Verse}\n[Am]Alas, my [C]love, you [G]do me [Em]wrong,\n[Am]To cast me [E]off dis[Am]courteously.\n"
    "{comment: Outro}\n[Am] [E] [Am]\n"
)

# Each bar cell of the intro's row: its chords' names and its count of beat dots, and its box's top, left and right.
CELLS = """[...document.querySelectorAll('#sheet .l.bars .barcell')].map((cell) => {
  const r = cell.getBoundingClientRect();
  return {chords: [...cell.querySelectorAll('.c')].map((c) => c.textContent), beats: cell.querySelectorAll('.beat').length,
          top: Math.round(r.top), left: r.left, right: r.right,
          tops: [...cell.querySelectorAll('.c')].map((c) => Math.round(c.getBoundingClientRect().top))};
})"""


def middle(b, selector: str) -> tuple[float, float]:
    """The centre of the first element ``selector`` finds."""
    return b.js(f"""(() => {{ const r = document.querySelector({selector!r}).getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2]; }})()""")


def test_an_intro_written_in_bars_is_a_row_of_bar_cells_with_its_beats(tmp_path):
    url = written(tmp_path, INTRO)
    with open_viewer(tmp_path, url, width=390, height=844) as b:
        cells = b.js(CELLS)
        assert [(c["chords"], c["beats"]) for c in cells] == [
            (["Am", "C"], 2), (["G", "Em"], 2), (["Am"], 3), (["E"], 3)]
        assert len({c["top"] for c in cells}) == 1, cells  # one row, at 18 px in 358 px
        assert b.js("getComputedStyle(document.querySelector('#sheet .l.bars')).fontSize") == "18px"
        outro = "[...document.querySelectorAll('#sheet section.sec')].pop().querySelector('p.l')"
        assert b.js(f"{outro}.matches('.l.chords:not(.bars)')") is True
    with open_viewer(tmp_path, url, width=320, height=640) as b:
        assert b.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
        cells = b.js(CELLS)
        assert all(len(set(c["tops"])) == 1 for c in cells), cells  # a cell never wraps inside
        assert all(c["right"] <= 320 for c in cells), cells


def test_a_bar_cells_chords_transpose_and_open_their_card(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, INTRO), width=390, height=844) as b:
        first = "[...document.querySelectorAll('#sheet .l.bars .c')].slice(0, 4).map((c) => c.textContent)"
        sung = "[...document.querySelectorAll('#sheet section.sec')][1].querySelector('p.l')"
        sung_chords = f"[...{sung}.querySelectorAll('.c')].map((c) => c.textContent)"
        assert b.js(first) == b.js(sung_chords) == ["Am", "C", "G", "Em"]
        b.click("#t-up")
        assert b.wait(f"JSON.stringify({first}) !== JSON.stringify(['Am', 'C', 'G', 'Em'])")
        assert b.js(first) == b.js(sung_chords)
        tap_at(b, *middle(b, "#sheet .l.bars .c"))
        assert b.wait("!document.getElementById('card').hidden")


# A chart: an intro of three rows of bars (a bar of two chords, a row played twice), a sung line, and a solo whose bars
# hold long names and a bar of five chords.
CHART = (
    "{title: Chart}\n{artist: The Placeholders}\n{key: Am}\n{comment: Intro}\n"
    "[*|] [Am] [*|] [F] [*|] [G] [*|] [E] [*|]\n"
    "[*|] [Am] [*|] [F] [*|] [E] [E7] [*|] [Am] [*|] [*x2]\n"
    "[*|] [Am] [*|]\n"
    "{comment: Verse}\n[Am]Made up [F]words for a [G]line\n[Am]and one [E]more\n"
    "{comment: Solo}\n"
    "[*|] [Bbmaj7] [*|] [C#m7b5] [F] [*|] [C] [D] [E] [F] [G] [*|]\n"
)

# Each row of bars: its section's place, its box, its text size, its repeat marks, and each bar cell's box, the room
# inside its bar lines and padding (``in``), and each of its children's (a chord's or a mark's ``beat`` false).
BARS = """(() => {
  const box = (el) => { const r = el.getBoundingClientRect();
    return {left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height}; };
  const secs = [...document.querySelectorAll('#sheet .sec')];
  return [...document.querySelectorAll('#sheet .l.bars')].map((line) => Object.assign(box(line), {
    sec: secs.indexOf(line.closest('.sec')), em: parseFloat(getComputedStyle(line).fontSize),
    marks: [...line.querySelectorAll(':scope > .m')].map((m) => Object.assign(box(m), {text: m.textContent})),
    cells: [...line.querySelectorAll(':scope > .barcell')].map((cell) => {
      const s = getComputedStyle(cell), r = cell.getBoundingClientRect();
      return Object.assign(box(cell), {
        in: [r.left + parseFloat(s.borderLeftWidth) + parseFloat(s.paddingLeft),
             r.right - parseFloat(s.borderRightWidth) - parseFloat(s.paddingRight)],
        kids: [...cell.children].map((k) => Object.assign(box(k), {beat: k.classList.contains('beat'),
                                                                   text: k.textContent}))});
    })}));
})()"""


def slots(cell: dict) -> list[float]:
    """Where each of a cell's children starts among its even beat slots, in slots from the cell's first."""
    left, right = cell["in"]
    slot = (right - left) / len(cell["kids"])
    return [(k["left"] - left) / slot for k in cell["kids"]]


def as_wide(cells: list[dict]) -> None:
    assert max(c["width"] for c in cells) - min(c["width"] for c in cells) <= 0.1, [c["width"] for c in cells]


WIDE = {"width": 1600, "height": 800, "mobile": False}  # two columns, each with room for four bars at ease


def test_every_bar_of_a_section_is_as_wide_and_its_bar_lines_stack_down_the_rows(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, CHART) + "#necks=0", **WIDE) as b:
        rows = b.js(BARS)
    intro = [row for row in rows if row["sec"] == 0]
    assert [len(row["cells"]) for row in intro] == [4, 4, 1]
    cells = [cell for row in intro for cell in row["cells"]]
    as_wide(cells)
    em = intro[0]["em"]
    assert 6.6 * em <= cells[0]["width"] <= 8.5 * em, (cells[0]["width"], em)  # at ease: no sliver, of one short chord
    assert intro[0]["cells"][-1]["right"] < intro[0]["right"] - 2 * em, intro[0]  # nor stretched over the line
    for row in intro:
        assert len({round(cell["top"]) for cell in row["cells"]}) == 1, row  # its bars on one row
        for cell, over in zip(row["cells"], intro[0]["cells"]):
            assert abs(cell["left"] - over["left"]) <= 0.1 and abs(cell["right"] - over["right"]) <= 0.1, (cell, over)
    mark, last = intro[1]["marks"][0], intro[1]["cells"][-1]
    assert mark["text"] == "x2" and mark["left"] >= last["right"] - 0.1 and mark["top"] < last["bottom"], intro[1]


def test_a_bars_beats_are_even_slots_each_mark_at_the_start_of_its_own_a_chord_as_a_dot(tmp_path):
    # The owner's word on the first draft, whose dots stood in the middle of their slots: "off by one". From a chord
    # to its first dot is as far as from a dot to the next, and the last dot keeps a whole beat before the bar line.
    with open_viewer(tmp_path, written(tmp_path, CHART) + "#necks=0", **WIDE) as b:
        rows = b.js(BARS)
    whole, halves, five = rows[0]["cells"][0], rows[1]["cells"][2], rows[3]["cells"][2]
    assert [k["text"] for k in whole["kids"]] == ["Am", "·", "·", "·"]
    assert [k["text"] for k in halves["kids"]] == ["E", "·", "E7", "·"]
    assert [k["text"] for k in five["kids"]] == ["C", "D", "E", "F", "G"]  # a bar of five chords: five slots, as even
    for cell in (whole, halves, five):
        assert all(abs(at - to) <= 0.03 for to, at in enumerate(slots(cell))), (slots(cell), cell)
    # The dots line up down the rows, under another chord's as under the same one's.
    for other in (rows[0]["cells"][1], rows[1]["cells"][0]):
        for dot, there in zip(whole["kids"][1:], other["kids"][1:]):
            assert abs((dot["left"] - whole["left"]) - (there["left"] - other["left"])) <= 0.1, (whole, other)
    # At ease the section's widest name keeps room before the dot after it.
    assert whole["kids"][1]["left"] - whole["kids"][0]["right"] >= 0.4 * rows[0]["em"], whole


def test_a_long_chord_widens_its_own_slot_alone_and_the_sections_bars_with_it_never_wrapping(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, CHART) + "#necks=0", **WIDE) as b:
        rows = b.js(BARS)
    intro, solo = rows[0], rows[3]
    assert solo["sec"] == 2 and len({round(cell["top"]) for cell in solo["cells"]}) == 1, solo
    as_wide(solo["cells"])
    assert solo["cells"][0]["width"] > intro["cells"][0]["width"] + 0.5 * intro["em"], (solo, intro)  # its widest
    for cell in solo["cells"]:
        kids = cell["kids"]
        assert all(k["height"] < 1.5 * solo["em"] for k in kids), cell  # no name on two rows
        assert all(a["right"] <= b["left"] + 0.1 for a, b in zip(kids, kids[1:])), cell  # none over the next
        assert kids[0]["left"] >= cell["in"][0] - 0.1 and kids[-1]["right"] <= cell["in"][1] + 0.1, cell
    long = solo["cells"][0]["kids"]  # Bbmaj7 and three dots: the dots' slots stay even
    assert long[0]["text"] == "Bbmaj7" and long[0]["width"] > 2.25 * solo["em"]
    lefts = [k["left"] for k in long[1:]] + [solo["cells"][0]["in"][1]]
    steps = [b - a for a, b in zip(lefts, lefts[1:])]
    assert max(steps) - min(steps) <= 0.5, long
    assert steps[0] < long[0]["width"], long  # each narrower than the long name's


def test_on_a_phone_a_four_bar_line_stays_on_one_row_and_at_a_large_size_wraps_with_its_bar_lines_stacked(tmp_path):
    url = written(tmp_path, CHART)
    with open_viewer(tmp_path, url, width=390, height=844) as b:
        rows = b.js(BARS)
        assert b.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
    intro = [row for row in rows if row["sec"] == 0]
    as_wide([cell for row in intro for cell in row["cells"]])
    assert all(len({round(cell["top"]) for cell in row["cells"]}) == 1 for row in intro), intro  # at 18 px in 358 px
    assert intro[0]["cells"][-1]["right"] <= intro[0]["right"] + 0.1, intro[0]
    with open_viewer(tmp_path, url + "#fs=30", width=390, height=844) as b:
        assert b.wait("getComputedStyle(document.querySelector('#sheet')).fontSize === '30px'")
        rows = b.js(BARS)
        assert b.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
    cells = rows[0]["cells"]
    as_wide([cell for row in rows if row["sec"] == 0 for cell in row["cells"]])
    assert [round(cell["top"] - cells[0]["top"]) > 0 for cell in cells] == [False, False, True, True], cells
    assert all(abs(below["left"] - over["left"]) <= 0.1 for over, below in zip(cells[:2], cells[2:])), cells


def test_a_line_whose_bars_would_not_fit_one_row_draws_its_sections_names_smaller_before_it_wraps(tmp_path):
    # The owner's first rule for a phone: a written line's bars on one row. Four bars of long names don't fit 360 px
    # at their closest: the section's names are drawn at .75 em (.snug), and they do. Where they fit anyway, or
    # would not even so, the names keep their size.
    cho = ("{title: Chart}\n{artist: The Placeholders}\n{key: A}\n{comment: Intro}\n"
           "[*|] [F#m7] [*|] [Bm7] [*|] [E7] [*|] [A] [*|]\n{comment: Outro}\n[*|] [A] [*|] [E] [*|]\n")
    seen = """(() => { const secs = [...document.querySelectorAll('#sheet .sec')];
      return secs.map((sec) => { const line = sec.querySelector('.l.bars'), name = line.querySelector('.c');
        return {snug: sec.classList.contains('snug'),
                name: parseFloat(getComputedStyle(name).fontSize) / parseFloat(getComputedStyle(line).fontSize),
                on: new Set([...line.querySelectorAll('.barcell')].map((c) => Math.round(c.getBoundingClientRect().top))).size,
                sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth}; }); })()"""
    got = {}
    for width in (600, 360, 250):
        (tmp_path / str(width)).mkdir()
        with open_viewer(tmp_path / str(width), written(tmp_path, cho), width=width, height=844) as b:
            got[width] = b.js(seen)
    rounded = {width: [(sec["snug"], round(sec["name"], 2), sec["on"]) for sec in secs] for width, secs in got.items()}
    assert rounded[600] == [(False, 0.85, 1), (False, 0.85, 1)], got
    assert rounded[360] == [(True, 0.75, 1), (False, 0.85, 1)], got  # the intro alone: the outro's two bars fit
    assert rounded[250] == [(False, 0.85, 2), (False, 0.85, 1)], got  # smaller would not keep the line whole either
    assert not any(sec["sideways"] for secs in got.values() for sec in secs), got


def test_another_key_measures_the_bars_again(tmp_path):
    url = written(tmp_path, CHART)
    widths = "[...document.querySelectorAll('#sheet .sec')].map((sec) => sec.style.getPropertyValue('--bar-w'))"
    with open_viewer(tmp_path, url + "#necks=0", width=1280, height=800, mobile=False) as b:
        first = b.js(widths)
        b.click("#t-up")
        assert b.wait("document.querySelector('#sheet .l.bars .c').textContent !== 'Am'")
        names = b.js("[...document.querySelectorAll('#sheet .l.bars .c')].map((c) => c.textContent)")
        moved, rows = b.js(widths), b.js(BARS)
    assert first[0] and first[2] and not first[1], first  # a section with bars says their width; the verse none
    for sec in (0, 2):
        as_wide([cell for row in rows if row["sec"] == sec for cell in row["cells"]])
    for cell in (cell for row in rows for cell in row["cells"]):
        assert cell["kids"][-1]["right"] <= cell["in"][1] + 0.1, cell
    (tmp_path / "again").mkdir()
    with open_viewer(tmp_path / "again", url + "#necks=0&t=1", width=1280, height=800, mobile=False) as b:
        assert b.js("[...document.querySelectorAll('#sheet .l.bars .c')].map((c) => c.textContent)") == names
        assert b.js(widths) == moved  # as a page opened in that key
    assert moved != first, (first, moved)  # A#m, F#, G# and the rest: wider names


def test_bars_and_lines_stand_closer_and_sections_too(tmp_path):
    # The owner's pick of 2026-12-18 (the design canvas's option D): a row of bars 1.2 of its text tall, .15em under
    # the row before it, and sections .7em apart.
    seen = """(() => { const em = (el, name) => parseFloat(getComputedStyle(el)[name]) / parseFloat(getComputedStyle(el).fontSize);
      const rows = document.querySelectorAll('#sheet .l.bars');
      return {height: em(rows[0], 'lineHeight'), under: em(rows[1], 'marginTop'),
              sec: em(document.querySelector('#sheet .sec'), 'marginBottom'),
              chord: parseFloat(getComputedStyle(rows[0].querySelector('.c')).fontSize) / parseFloat(getComputedStyle(rows[0]).fontSize)}; })()"""
    for size in ({"width": 390, "height": 844}, {"width": 1280, "height": 800, "mobile": False}):
        (tmp_path / str(size["width"])).mkdir()
        with open_viewer(tmp_path / str(size["width"]), written(tmp_path, CHART), **size) as b:
            got = b.js(seen)
        assert {name: round(value, 2) for name, value in got.items()} == {
            "height": 1.2, "under": 0.15, "sec": 0.7, "chord": 0.85}, got


# The sung line's columns (``p.l .s, p.l .w``, in a ``span.word`` or not), each with its text (a ``.s``'s ``.y``'s),
# its box and whether it is a chord's; the line's box; and whether the page scrolls sideways.
COLUMNS = """(() => {
  const line = document.querySelector('#sheet section.sec > p.l');
  const box = (el) => { const r = el.getBoundingClientRect();
    return {left: r.left, right: r.right, bottom: r.bottom, height: r.height}; };
  return {line: box(line), sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth,
          cols: [...line.querySelectorAll('.s, .w')].map((col) => Object.assign(box(col), {s: col.classList.contains('s'),
            text: col.classList.contains('s') ? col.querySelector('.y').textContent : col.textContent}))};
})()"""


def sung(tmp_path, line: str, **size) -> dict:
    """``COLUMNS`` of a sheet of the one sung ``line``, at 30 px, in a window of ``size``."""
    cho = "{title: Greensleeves}\n{artist: Traditional}\n{key: Am}\n{comment: Verse}\n" + line + "\n"
    with open_viewer(tmp_path, written(tmp_path, cho) + "#fs=30", **size) as b:
        assert b.wait("getComputedStyle(document.querySelector('#sheet')).fontSize === '30px'")
        return b.js(COLUMNS)


def test_a_chord_inside_a_word_never_parts_the_word_across_rows(tmp_path):
    seen = sung(tmp_path, "[Am]To cast me [E]off dis[E7]courteously", width=390, height=844)
    cols = seen["cols"]
    dis = next(c for c in cols if c["text"] == "dis")
    rest = next(c for c in cols if c["s"] and c["text"] == "courteously")
    assert abs(dis["bottom"] - rest["bottom"]) <= 1 and abs(dis["right"] - rest["left"]) <= 1, seen
    assert abs(dis["left"] - seen["line"]["left"] - 1.5 * 30) <= 1, seen  # the word starts its row, whole, hung in
    assert seen["line"]["height"] >= 2 * dis["height"], seen  # the line wraps
    assert seen["sideways"] is False, seen

    seen = sung(tmp_path / "wo", "[Am]To cast me [E]off wo[G][D]rd", width=390, height=844)
    cols = seen["cols"]
    at = next(k for k, c in enumerate(cols) if c["text"] == "wo")
    word = cols[at:at + 3]  # "wo", G's column with no text, D's over "rd"
    assert word[1]["s"] and word[1]["text"] == "" and word[2]["s"] and word[2]["text"].startswith("rd"), seen
    assert max(c["bottom"] for c in word) - min(c["bottom"] for c in word) <= 1, seen
    assert all(abs(a["right"] - b["left"]) <= 1 for a, b in zip(word, word[1:])), seen
    assert seen["sideways"] is False, seen


def test_a_word_longer_than_the_line_wraps_inside_its_group_rather_than_widen_the_page(tmp_path):
    seen = sung(tmp_path, "[G]Supercalifragilistic[D]expialidocious", width=320, height=640)
    assert seen["sideways"] is False, seen


def test_chords_close_together_inside_a_word_never_run_into_each_other(tmp_path):
    cho = "{title: T}\n{artist: A}\n{key: C}\n{comment: Verse}\n[C]Sweet [Cmaj7]a[G/B]la[D7sus4]bama, [Am]home\n"
    with open_viewer(tmp_path, written(tmp_path, cho), width=390, height=844) as b:
        laid = b.js(LAID_OUT)  # fit() widens a column inside the group as anywhere: "a" for Cmaj7
        assert b.js("document.querySelectorAll('#sheet .word').length") == 1
    assert laid["wrong"] == [], laid


def test_with_pinyin_a_word_a_chord_falls_inside_keeps_the_readings_room(tmp_path):
    cho = "{title: 合成}\n{artist: 示例}\n{key: C}\n{comment: Verse}\n[C]你好 Ala[G]bama [Am]世界 dis[F]courteously\n"
    with open_viewer(tmp_path, written(tmp_path, cho) + "#py=1", width=390, height=844) as b:
        assert b.wait("document.querySelector('#sheet ruby.py') !== null")
        laid = b.js(LAID_OUT)
        assert b.js("document.querySelectorAll('#sheet .l.py .word').length") == 2
    assert laid["wrong"] == [], laid  # each chord over its syllable, a row's chords at one height


# The first column's text of each chord that fit() widened: whether it is marked as an extender, and its width.
EXT = """[...document.querySelectorAll('#sheet .s > .y')].map((y) => ({ext: y.classList.contains('ext'),
  widened: y.style.minWidth !== '', text: y.textContent, ruby: y.querySelector('ruby') !== null}))"""


def test_a_gap_fit_opens_inside_a_word_is_marked_an_extender_and_a_gap_between_words_is_not(tmp_path):
    cho = ("{title: T}\n{artist: A}\n{key: C}\n{comment: Verse}\n"
           "[Cmaj7sus4]a [Dmaj7sus4]b [Am]wo[G][D]rd\n")
    with open_viewer(tmp_path, written(tmp_path, cho), width=390, height=844) as b:
        ys = b.js(EXT)
        wo = next(k for k, y in enumerate(ys) if y["text"] == "wo")
        assert ys[wo + 1]["widened"] is True and ys[wo + 1]["ext"] is True, ys  # G's, before D in the same word
        assert ys[0]["widened"] is True and ys[0]["ext"] is False, ys  # "a": a widened column outside a word
        assert ys[wo]["ext"] is ys[wo]["widened"], ys  # "wo" too, when Am's column was widened for G
        b.click("#t-up")
        assert b.wait("document.querySelector('#sheet .s .c').textContent !== 'Cmaj7sus4'")
        again = b.js(EXT)
        wo = next(k for k, y in enumerate(again) if y["text"] == "wo")
        assert [k for k, y in enumerate(again) if y["ext"]] and again[wo + 1]["ext"] is True, again
        assert all(y["widened"] and wo <= k <= wo + 1 for k, y in enumerate(again) if y["ext"]), again
        b.click("#t-down")
        assert b.wait("document.querySelector('#sheet .s .c').textContent === 'Cmaj7sus4'")
        assert [y["ext"] for y in b.js(EXT)] == [y["ext"] for y in ys]  # fit() re-marks after each change


def test_with_pinyin_no_leader_is_drawn_under_a_readings_ruby(tmp_path):
    cho = "{title: 合成}\n{artist: 示例}\n{key: C}\n{comment: Verse}\n[C]你好 Al[Gmaj7sus4][Dmaj7sus4]a [Am]世界\n"
    with open_viewer(tmp_path, written(tmp_path, cho) + "#py=1", width=390, height=844) as b:
        assert b.wait("document.querySelector('#sheet ruby.py') !== null")
        leaders = b.js("""[...document.querySelectorAll('#sheet .y.ext')].map((y) =>
          [y.querySelector('ruby') !== null, getComputedStyle(y, '::after').borderBottomWidth])""")
        assert leaders, "a gap opened inside the word"
        assert all(width == "0px" for ruby, width in leaders), leaders  # none drawn, ext or not
        assert b.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True


HARD_TIMES = ("{title: Hard Times}\n{artist: Stephen Foster}\n{key: D}\n{comment: Verse 1}\n"
              "[D]Let us pause in [G]life's pleasures and [D]count its many [A]tears,\n"
              "[D]While we [D]all sup sor[G]row with the [D]poor;\n")

# Each sung line of the first section: its columns grouped into rows by their bottoms (within 2 px), each row's top,
# bottom and first column's left; the line's left; its font size.
ROWS = """[...document.querySelectorAll('#sheet section.sec')[0].querySelectorAll(':scope > p.l')].map((line) => {
  const cols = [...line.querySelectorAll('.s, .w')].map((c) => c.getBoundingClientRect());
  const rows = [];
  for (const r of cols) {
    const row = rows.find((x) => Math.abs(x.bottom - r.bottom) <= 2);
    if (!row) rows.push({top: r.top, bottom: r.bottom, left: r.left});
    else { row.top = Math.min(row.top, r.top); row.left = Math.min(row.left, r.left); }
  }
  return {rows, left: line.getBoundingClientRect().left, fs: parseFloat(getComputedStyle(line).fontSize)};
})"""


def lines_stand_apart(lines) -> None:
    first, second = lines[:2]
    assert len(first["rows"]) >= 2, first  # it wraps at 390 px
    assert first["rows"][1]["top"] - first["rows"][0]["bottom"] <= 1, first  # a line's rows touch
    # .22em since the owner's pick of 2026-12-18 (.4em before it: D3)
    assert abs(second["rows"][0]["top"] - first["rows"][-1]["bottom"] - 0.22 * first["fs"]) <= 1, lines
    # its next rows hung 1.5 em in under its first (the owner's ask of 2026-12-18; flush left before it)
    assert all(r["left"] >= first["rows"][0]["left"] + 1.5 * first["fs"] - 1 for r in first["rows"][1:]), first


@pytest.mark.parametrize("where", ["sheet", "songbook"])
def test_a_wrapped_tail_hangs_under_its_line_closer_to_it_than_the_next_line_is(tmp_path, where):
    if where == "sheet":
        url = written(tmp_path, HARD_TIMES)
    else:
        html = build_songbook("Campfire", [BookSong("Hard Times", "Stephen Foster", cho=HARD_TIMES, id="aaaa")])
        path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        url = path.as_uri() + "#song-1"
    with open_viewer(tmp_path, url, width=390, height=844) as b:
        lines_stand_apart(b.js(ROWS))


def test_with_pinyin_too_a_lines_rows_touch_and_lines_stand_apart(tmp_path):
    from test_viewer_pinyin import LONG

    with open_viewer(tmp_path, written(tmp_path, LONG) + "#py=1", width=390, height=844) as b:
        assert b.wait("document.querySelector('#sheet ruby.py') !== null")
        lines_stand_apart(b.js(ROWS))


# The first sung line's chords' tops, its columns' bottoms, and what each extender draws.
TOPS = """(() => {
  const line = document.querySelector('#sheet section.sec > p.l');
  const bottoms = [...line.querySelectorAll('.s, .w')].map((c) => Math.round(c.getBoundingClientRect().bottom));
  return {chords: [...line.querySelectorAll('.c')].map((c) => Math.round(c.getBoundingClientRect().top)), bottoms,
          leaders: [...line.querySelectorAll('.y.ext')].map((y) => {
            const s = getComputedStyle(y, '::before');
            return {pos: s.position, border: s.borderBottomWidth, left: parseFloat(s.left), width: y.getBoundingClientRect().width,
                    h: y.getBoundingClientRect().height};
          })};
})()"""


def test_an_extender_takes_no_room_so_every_chord_of_the_row_stands_at_one_height(tmp_path):
    cho = "{title: T}\n{artist: A}\n{key: C}\n{comment: Verse}\n[Am]wo[G][D]rd\n"
    for fs in ("", "#fs=30"):
        with open_viewer(tmp_path / (fs or "base"), written(tmp_path / (fs or "base"), cho) + fs,
                         width=390, height=844) as b:
            seen = b.js(TOPS)
        assert max(seen["chords"]) - min(seen["chords"]) <= 1, seen  # G does not sink into the lyric row
        assert max(seen["bottoms"]) - min(seen["bottoms"]) <= 1, seen
        assert seen["leaders"] and all(x["pos"] == "absolute" and x["border"] == "1px" for x in seen["leaders"]), seen
        assert all(x["h"] > 10 for x in seen["leaders"]), seen  # each keeps its line's height, empty or not
        assert seen["leaders"][0]["left"] > 0  # from the end of "wo", not under it


# A sung line a little too long for its column, and one far too long: the first drawn a little closer, on one row;
# the second wrapped, its next rows hung in under its first, so that a chord there reads as theirs.
NEAR_AND_FAR = ("{title: Wraps}\n{artist: Synthetic}\n{comment: Verse}\n"
                "[G]Made up words that run on [D]a little\n"
                "[G]Made up words for a line far too long to fit on one row of a phone, it [D]goes on and on and "
                "on, and [Em]further on still, past [C]any width\n")
LINE_ROWS = """[...document.querySelectorAll('#sheet .sec > .l')].map((l) => {
  const lefts = new Map();
  for (const k of l.querySelectorAll('.s, .w')) {
    const r = k.getBoundingClientRect(), top = Math.round(r.bottom);
    if (!lefts.has(top)) lefts.set(top, r.left);
  }
  return [...lefts.values()];
})"""
# The sheet narrowed to 97 % of the first line's own width, and laid out again as at a resize.
NARROWED = """(async () => {
  const sheet = document.getElementById('sheet'), line = sheet.querySelector('.sec > .l');
  sheet.classList.add('measure');
  const own = line.getBoundingClientRect().width;
  sheet.classList.remove('measure');
  sheet.style.width = Math.floor(own * 0.97) + 'px';
  window.dispatchEvent(new Event('resize'));
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
})()"""


def test_a_line_a_little_too_long_stays_on_one_row_and_one_far_too_long_hangs_its_next_rows(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, NEAR_AND_FAR)) as b:  # a phone, 390 px
        b.js(NARROWED)
        near, far = b.js(LINE_ROWS)
    assert len(near) == 1, near
    assert len(far) >= 2 and all(left > far[0] + 4 for left in far[1:]), far
