"""textab.js, the converter the Guitar Pro page reads a text tab with, in Chromium: each made-up tab of
tests/fixtures/textab (the shapes of real ones) read into alphaTex, and what alphaTab 1.8.4 makes of it
(helpers/textab.py): its staff blocks, strings and tuning, frets, chords, marks, bars, repeats, sections, rhythm
lines, rests and ties; and what it never reads as notes."""

import json
import re

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.textab import convert, fixture, score

pytestmark = CHROMIUM_MARKS

STANDARD = [64, 59, 55, 50, 45, 40]
COUNTS = ("beats", "blocks", "timed", "spaced", "skipped")


@pytest.fixture(scope="module")
def _one_browser():
    held = []
    yield held
    for browser in held:
        browser.close()


@pytest.fixture
def page(_chromium, _one_browser, tmp_path_factory):
    # One Chromium for the module, started by its first test (once _chromium marks it as opening pages): textab.js and
    # alphaTab are pure functions of what each test gives them, so no test leaves anything another reads, and starting
    # a Chromium was most of each of the 204 tests' time.
    if not _one_browser:
        try:
            _one_browser.append(Browser(tmp_path_factory.mktemp("chrome")))
        except BrowserError as e:
            pytest.skip(f"chromium couldn't run: {e}")
    return _one_browser[0]


def read(page, name_or_text, title="", *, text=False):
    out = convert(page, name_or_text if text else fixture(name_or_text), title)
    return out, score(page, out["tex"])


def block(*lines):
    """A six-line block named e B G D A E: ``lines`` from the top, the rest dashes as long as the first, with its bar
    lines."""
    empty = re.sub(r"[^|]", "-", lines[0])
    names = ["e", "B", "G", "D", "A", "E"]
    rows = [names[i] + "|" + (lines[i] if i < len(lines) else empty) + "|" for i in range(6)]
    return "\n".join(rows) + "\n"


def marked(tex, note, mark):
    """Whether ``note`` ("3.1") carries ``mark`` in the alphaTex, on itself or on the tie that carries it on."""
    fret, string = note.split(".")
    return re.search(rf"(?:^|[ (]){re.escape(fret)}\.{string}\{{[^}}]*{re.escape(mark)}", tex, re.M) is not None or (
        re.search(rf"(?:^|[ (]){re.escape(fret)}\.{string}\b", tex, re.M) is not None
        and re.search(rf"(?:^|[ (])-\.{string}\{{[^}}]*{re.escape(mark)}", tex, re.M) is not None)


def frets(s):
    """Each note played, its marks after it, bar lines and lengths aside: a note's tied pieces are the note (their
    marks its own), and a rest nothing."""
    out = []
    for b in (b.split(":")[0] for bar in s["bars"] for b in bar.split()):
        tied = [re.match(r"^([0-9x]+\.\d+)T(.*)$", n) for n in b.split("+")]
        if all(tied) and out:
            notes = out[-1].split("+")
            for m in tied:
                notes = [n + m.group(2) if re.match(re.escape(m.group(1)) + r"(?!\d)", n) else n for n in notes]
            out[-1] = "+".join(notes)
        elif b != "r":
            out.append(b)
    return out


# --- the fixtures ---------------------------------------------------------------------------------------------------

def test_a_ug_tab_with_inner_bars_is_its_bars_and_its_section(page):
    out, s = read(page, "ug-bars.txt", "Synthetic Study")
    # Three notes three, three and two columns apart in a bar of eight: 4/4, the meter, as dotted quarters and a quarter.
    assert out["tex"] == ('\\title "Synthetic Study"\n\\tempo 90\n.\n\\track "Guitar"\n\\staff {tabs}\n'
                          '\\tuning e4 b3 g3 d3 a2 e2\n\\section "Intro" :4 0.5{d} 1.2{d} 2.3 |\n:4 0.5{d} 1.2{d} 2.3 |\n')
    assert {k: out[k] for k in COUNTS} == {"beats": 6, "blocks": 1, "timed": 0, "spaced": 1, "skipped": 0}
    assert (s["title"], s["tempo"], s["tracks"], s["tuning"]) == ("Synthetic Study", 90, 1, STANDARD)
    assert s["bars"] == ["0.5:4d 1.2:4d 2.3:4"] * 2 and s["sections"] == {"0": "Intro"}
    assert s["ts"] == [[4, 4], [4, 4]] and all(s["fits"])


def test_a_block_with_no_inner_bar_is_cut_into_bars_of_the_meter_by_its_spacing(page):
    out, s = read(page, "ug-nobars.txt")
    # Its notes four columns apart, its commonest gap, an eighth: eight to a bar of 4/4, the last held to its end.
    assert s["bars"] == ["0.3:8 1.2:8 2.3:8 0.4:8 2.4:8 0.2:8 1.2:8 2.3:8", "2.4:8 0.4:2d 0.4T:8"]
    assert s["ts"] == [[4, 4], [4, 4]] and all(s["fits"])
    assert (out["beats"], out["blocks"]) == (10, 1) and s["tuning"] == STANDARD


def test_a_dense_line_counts_and_a_run_of_digits_is_single_frets(page):
    out, s = read(page, "ug-dense.txt")
    assert (out["beats"], out["blocks"], out["skipped"]) == (66, 2, 0)
    notes = frets(s)
    # 22222-33333-55555-(353): brackets passed over
    assert notes[:18] == ["2.5"] * 5 + ["3.5"] * 5 + ["5.5"] * 5 + ["3.5", "5.5", "3.5"]
    assert notes[32:40] == ["5.5"] * 7 + ["3.5"]  # "33" is 3, 3: no fret 33
    assert notes[40:48] == ["3.5"] + ["2.4"] * 6 + ["5.5"]  # the D string's run between the A string's
    assert all("+" not in note for note in notes) and all(s["fits"]) and set(map(tuple, s["ts"])) == {(4, 4)}


def test_a_trailing_repeat_is_the_blocks_repeat_and_never_notes(page):
    out, s = read(page, "ug-repeat.txt")
    assert (out["beats"], len(s["bars"])) == (28, 8)
    # A chord's notes in string order; the slide from its last piece, the one before the note it slides to.
    assert s["bars"][:2] == ["5.5+5.6~:4 5.5T/+5.6T:16 7.5:4d 7.5+5.6:4 7.5T+5.6T:16", "8.5~+3.6~:1"]
    assert s["repeat_start"] == [0] and s["repeat_count"] == {"7": 2}


def test_names_without_a_bar_two_digit_frets_and_a_shorter_block(page):
    out, s = read(page, "ug-names.txt")
    assert frets(s) == ["7.4", "10.4", "9.3", "10.2", "8.1", "5.4", "7.4", "5.3", "6.2", "5.1"] and len(s["bars"]) == 2
    assert s["repeat_start"] == [0, 1] and s["repeat_count"] == {"0": 3, "1": 3}
    assert (out["beats"], out["blocks"]) == (10, 2) and s["tuning"] == STANDARD


def test_the_first_blocks_names_are_the_tuning_drop_d(page):
    out, s = read(page, "ug-dropd.txt")
    assert s["tuning"] == [64, 59, 55, 50, 45, 38] and s["sections"] == {"0": "Intro"}
    assert frets(s) == ["0.5+0.6", "0.5+0.6", "2.3", "0.3", "2.4", "4.4", "0.4", "2.4",
                        "3.5+3.6", "3.5+3.6", "2.3", "0.3", "4.4", "2.4"] and len(s["bars"]) == 2
    assert out["beats"] == 18


def test_a_file_with_nothing_readable_says_so(page):
    out = convert(page, fixture("nothing.txt"))
    assert out == {"tex": "", "beats": 0, "blocks": 0, "timed": 0, "spaced": 0, "skipped": 0, "tempo": None}
    assert convert(page, "") == out


# --- rules, each on a few lines -------------------------------------------------------------------------------------

def test_marks_after_a_fret(page):
    _, s = read(page, block("-5h7-7p5-3/5-5\\3-2s4-7b-9~-x-"), text=True)
    assert frets(s) == ["5.1h", "7.1", "7.1h", "5.1", "3.1/", "5.1", "5.1/", "3.1", "2.1/", "4.1", "7.1b", "9.1~",
                        "x.1"]


def test_frets_10_to_24_only_as_a_run_of_two_and_never_from_a_zero(page):
    _, s = read(page, block("-10-24-25-05-111110-"), text=True)
    assert frets(s) == ["10.1", "24.1", "2.1", "5.1", "0.1", "5.1", "1.1", "1.1", "1.1", "1.1", "1.1", "0.1"]


def test_a_right_aligned_ten_under_a_nine_is_one_chord(page):
    _, s = read(page, block("-------", "-------", "-------", "---9---", "--10---"), text=True)
    assert frets(s) == ["9.4+10.5"]


def test_groups_of_fewer_than_four_or_more_than_eight_lines_are_skipped(page):
    three = "e|--3--|\nB|-----|\nG|-----|\n"
    nine = "".join(f"{n}|--0--|\n" for n in "eBGDAEBGD")
    bass = "g|--2--|\nd|-----|\na|-----|\ne|--0--|\n"
    out, s = read(page, three + "\n" + nine + "\n" + bass, text=True)
    assert (out["blocks"], out["skipped"]) == (1, 2) and s["tuning"] == [43, 38, 33, 28]


def test_seven_and_eight_unnamed_lines_add_low_strings(page):
    seven = "--3---|\n" + "------|\n" * 6
    eight = seven + "------|\n"
    assert score(page, convert(page, seven)["tex"])["tuning"] == STANDARD + [35]
    assert score(page, convert(page, eight)["tex"])["tuning"] == STANDARD + [35, 30]


def test_one_tuning_for_the_whole_tab_and_a_block_named_otherwise_is_left_out(page):
    first = "".join(f"{n}|--{'2' if n == 'e' else '-'}--|\n" for n in "eBGDAD")
    second = "".join(f"{n}|--{'3' if n == 'E' else '-'}--|\n" for n in "EBGDAE")
    out, s = read(page, first + "\n" + second, text=True)
    assert s["tuning"] == [64, 59, 55, 50, 45, 38]
    assert (out["blocks"], out["skipped"], out["beats"]) == (1, 1, 1)  # its low E isn't the tab's low D


def test_string_numbers_name_lines_too(page):
    out, s = read(page, "".join(f"{n}|--{'3' if n == 1 else '-'}--|\n" for n in range(1, 7)), text=True)
    assert s["tuning"] == STANDARD and out["blocks"] == 1 and frets(s) == ["3.1"]


def test_lines_of_unlike_length_are_no_block(page):
    text = "e|-----3-----|\nB|-----------|\nG|-------------------|\nD|-----------|\n"
    out = convert(page, text)
    assert out["blocks"] == 0 and out["skipped"] == 1


def test_a_line_with_no_closing_bar_is_read_to_its_end(page):  # Review Focus 1
    text = "e|---3---0---\n" + "".join(f"{n}|----------\n" for n in "BGDAE")
    out, s = read(page, text, text=True)
    assert out["beats"] == 2 and frets(s) == ["3.1", "0.1"]


def test_prose_and_rules_are_never_notes(page):  # Review Focus 2
    text = "D - G - A - D\n--- Chorus ---\ne|B|G|D|A|E\n" + "-" * 40 + "\nCapo 2 - play it slow - 4 times\n"
    out = convert(page, text)
    assert out["beats"] == 0 and out["blocks"] == 0


def test_crlf_and_stray_bytes_change_nothing(page):  # Review Focus 3
    plain = fixture("ug-bars.txt")
    assert convert(page, plain.replace("\n", "\r\n"), "T")["tex"] == convert(page, plain, "T")["tex"]
    assert convert(page, plain + "caf� é\n", "T")["tex"] == convert(page, plain, "T")["tex"]
    # A tab character: that line is no candidate, and the two lines above it and three below are no block.
    assert convert(page, plain.replace("G|-", "G|\t", 1), "T")["blocks"] == 0


# --- rhythm lines, rests, ties and names ----------------------------------------------------------------------------

def test_a_rhythm_line_times_its_block_named_or_not(page):
    out, s = read(page, "gt-rhythm.txt")
    assert {k: out[k] for k in COUNTS} == {"beats": 26, "blocks": 2, "timed": 2, "spaced": 0, "skipped": 0}
    assert s["bars"] == [
        "2.3+0.6:8 1.2:8 3.2:8 2.3:8 1.2:8d 0.2:8d 1.2:8",
        "3.6:8 0.3:8 1.2:8 2.3:8 3.2:8d 1.2:8d 0.2:8",
        "2.3+0.6:8 1.2:8 3.2+0.5:8 2.3:8 1.2+2.4:8d 0.2:16 2.5:8 1.2:8"]  # the unnamed system: the same strings
    assert s["tuning"] == STANDARD


def test_a_letter_over_no_fret_is_a_rest_and_a_double_bar_is_one(page):
    out, s = read(page, "gt-rest.txt")
    assert s["bars"] == ["r:2 1.2:8d 3.2:16", "1.2+0.3+2.4+3.5:4 0.1:8 3.1:4 1.2:4"]  # the ungraced 0: an eighth
    assert (out["beats"], out["timed"]) == (9, 1)


def test_an_l_extends_the_note_before_it_on_its_string(page):
    out, s = read(page, "gt-tie.txt")
    assert s["bars"] == [
        "2.6:16 4.4:16 5.1:8 5.2:8d 3.2:8 0.1:8 4.3:8 0.2:16 4.3:16 0.1:16",
        "1.6:16 0.3:16 5.1:8 5.2:8 1.6T:16 3.2+0.5:8 0.1:8 4.3:8 0.2+0.5T:16 4.3:16 0.1:16"]
    assert (out["beats"], out["timed"]) == (21, 1)  # the two ties are no notes read


def test_a_right_aligned_ten_takes_the_letter_over_its_last_digit(page):
    out, s = read(page, "gt-ten.txt")
    assert s["bars"] == ["9.4+10.5:2 11.4+13.5:4 13.4+15.5:4"] and (out["beats"], out["timed"]) == (6, 1)


def test_every_letter_is_its_length(page):
    _, s = read(page, "  W H Q E S T\n" + block("0-1-2-3-4-5---"), text=True)
    assert [b.split(":")[1] for bar in s["bars"] for b in bar.split()] == ["1", "2", "4", "8", "16", "32"]
    assert all(s["fits"])  # 63/32 is past alphaTab's numerator: the 32nd begins a bar of its own


def test_bracket_lines_between_the_letters_and_the_block_are_ignored(page):
    out = convert(page, "  Q Q Q\n  |--3--|  \n" + block("0-1-2--"))
    assert out["timed"] == 1 and out["skipped"] == 0 and out["beats"] == 3
    assert score(page, out["tex"])["bars"] == ["0.1:4 1.1:4 2.1:4"]


def test_a_block_without_letters_among_timed_ones_is_read_from_its_spacing(page):
    out, s = read(page, fixture("gt-ten.txt") + "\n" + fixture("ug-bars.txt"), text=True)
    assert (out["blocks"], out["timed"], out["spaced"]) == (2, 1, 1) and s["bars"][-1] == "0.5:4d 1.2:4d 2.3:4"


def test_a_tie_with_nothing_before_it_is_left_out(page):
    out, s = read(page, block("--L--3--"), text=True)
    assert frets(s) == ["3.1"] and out["beats"] == 1


def test_names_are_stripped_of_quotes_backslashes_and_controls(page):  # Review Focus 4
    rest = fixture("ug-bars.txt").split("\n", 2)[2]
    out = convert(page, '[Verse "1" \\ro </script>\x07]\n' + rest, 'A "B" \\title\x00C')
    s = score(page, out["tex"])
    assert s["title"] == "A B titleC" and s["sections"] == {"0": "Verse 1 ro </script>"}
    long = "[" + "x" * 41 + "]\n" + rest
    assert score(page, convert(page, long)["tex"])["sections"] == {}  # over 40 characters: no section



# --- time signatures, repeats, labels, blocks read wrong ------------------------------------------------------------

def test_each_bar_is_as_long_as_its_notes_a_waltz_in_three_four(page):
    text = "  Q Q Q   Q Q Q\n" + block("0-1-2-|-3-0-1")
    out, s = read(page, text, text=True)
    assert s["bars"] == ["0.1:4 1.1:4 2.1:4", "3.1:4 0.1:4 1.1:4"]
    assert s["ts"] == [[3, 4], [3, 4]] and all(s["fits"])
    assert out["tex"].count("\\ts ") == 1  # written where it changes alone


@pytest.mark.parametrize("tail, count", [(" x2", {"0": 2}), ("  [x2]", {"0": 2}), (" x 4", {"0": 4}),
                                         ("  (x4)", {})])
def test_a_repeat_after_a_line_with_no_closing_bar_is_never_notes(page, tail, count):
    text = "e|---3---0---" + tail + "\nB|---------1-\n" + "".join(f"{n}|-----------\n" for n in "GDAE")
    out, s = read(page, text, text=True)
    assert frets(s) == ["3.1", "0.1", "1.2"] and out["beats"] == 3 and s["repeat_count"] == count


def test_lines_numbered_one_to_six_with_no_bar_are_labels(page):
    text = "1-----3-----\n2---------1-\n" + "".join(f"{n}-----------\n" for n in range(3, 7))
    out, s = read(page, text, text=True)
    assert frets(s) == ["3.1", "1.2"] and out["beats"] == 2 and s["tuning"] == STANDARD


def test_a_staff_line_it_cant_read_inside_a_block_or_on_top_leaves_the_block_out(page):
    inside = "e|--3--|\nB|--1--|\nG|--?--|\nD|-----|\nA|-----|\nE|-----|\n"
    on_top = "e|--3?-|\nB|--1--|\nG|-----|\nD|-----|\nA|-----|\nE|-----|\n"
    for text in (inside, on_top):
        out = convert(page, text)
        assert (out["beats"], out["blocks"], out["skipped"]) == (0, 0, 1), text


def test_the_tuning_is_the_commonest_blocks_and_a_shorter_first_block_is_read_by_position(page):
    five = "|---3-----|\n" + "|---------|\n" * 4
    six = "|---5-----|\n" + "|---------|\n" * 5
    out, s = read(page, five + "\n" + six + "\n" + six, text=True)
    assert s["tuning"] == STANDARD and (out["blocks"], out["skipped"], out["beats"]) == (3, 0, 3)
    assert frets(s) == ["3.1", "5.1", "5.1"]


def test_v_is_vibrato(page):
    _, s = read(page, block("--5v--"), text=True)
    assert frets(s) == ["5.1~"]


def test_a_section_whose_block_is_left_out_names_no_later_block(page):
    broken = "e|--3--|\nB|--1--|\nG|--?--|\nD|-----|\nA|-----|\nE|-----|\n"
    out, s = read(page, "[Verse]\n" + broken + "\n" + block("--3--"), text=True)
    assert (out["blocks"], out["skipped"]) == (1, 1) and s["sections"] == {}


# --- what a page full of spaces or odd rests does -------------------------------------------------------------------

LONG_SPACES = [
    "e|--3--|" + " " * 20000 + "x2\n" + "".join(f"{n}|-----|\n" for n in "BGDAE"),
    "e|--3--" + " " * 20000 + "x\n" + "".join(f"{n}|-----\n" for n in "BGDAE"),
    "e|--3--|" + " " * 20000 + "q\n" + "".join(f"{n}|-----|\n" for n in "BGDAE"),
    " " * 20000 + "\n" + "-" * 20000 + " " * 20000 + "|x\n",
    "  Q" + " " * 20000 + "Q.\n  |" + " " * 20000 + "3\n" + block("0-1-"),
]


@pytest.mark.parametrize("text", LONG_SPACES, ids=range(len(LONG_SPACES)))
def test_a_line_of_twenty_thousand_spaces_converts_at_once(page, text):
    convert(page, "")
    took = page.js(f"(() => {{ const t = performance.now(); window.caracoleTextab.convert({json.dumps(text)}, ''); "
                   "return performance.now() - t; })()", said="timed convert")
    assert took < 100, took


def test_a_dotted_32nd_rest_fills_its_bar(page):
    out, s = read(page, "  E Q T.\n" + block("0-1---------"), text=True)
    assert "r" in out["tex"] and all(s["fits"]), (out["tex"], s["bars"])


# --- rhythm: one bar, letters in order, triplets, grace notes -------------------------------------------------------

def test_a_timed_block_with_no_inner_bar_line_is_one_bar(page):
    out, s = read(page, "  " + "E " * 11 + "\n" + block("0-1-2-3-4-0-1-2-3-4-0-"), text=True)
    assert out["beats"] == 11 and len(s["bars"]) == 1 and s["ts"] == [[11, 8]] and all(s["fits"])


def test_letters_one_column_after_their_frets_are_paired_in_order(page):
    _, s = read(page, "   Q Q Q Q\n" + block("0-1-2-3--"), text=True)
    assert s["bars"] == ["0.1:4 1.1:4 2.1:4 3.1:4"]


def test_a_triplet_bracket_makes_its_letters_a_triplet(page):
    out, s = read(page, "  E  E  E  Q  Q  Q\n  |--3--|\n" + block("0--1--2--3--0--1--"), text=True)
    assert out["tex"].count("{tu 3}") == 3 and "\\ts" not in out["tex"]
    assert s["ts"] == [[4, 4]] and all(s["fits"]) and len(s["bars"]) == 1


def test_a_triplet_bracket_above_the_rhythm_line_counts_too(page):
    out, s = read(page, "  |--3--|\n  E  E  E  Q  Q  Q\n" + block("0--1--2--3--0--1--"), text=True)
    assert out["tex"].count("{tu 3}") == 3 and all(s["fits"])


def test_a_bar_with_part_of_a_triplet_drops_it(page):
    out, s = read(page, "  E  E  E  Q  Q  Q\n  |-3-|\n" + block("0--1--2--3--0--1--"), text=True)
    assert "{tu" not in out["tex"] and all(s["fits"])


def test_a_grace_note_takes_no_letter_and_no_length(page):
    out, s = read(page, "  Q   Q\n" + block("3--2g4--"), text=True)
    assert "2.1{gr} :4 4.1" in out["tex"] and all(s["fits"]) and out["beats"] == 3
    # First in its bar there is no beat before it to take its time from: played on the beat.
    out, s = read(page, "    Q\n" + block("--2g4--"), text=True)
    assert "2.1{gr ob} :4 4.1" in out["tex"] and all(s["fits"]) and out["beats"] == 2
    _, s = read(page, block("--2g--"), text=True)
    assert frets(s) == ["2.1"]  # a g with no fret after it: no grace note


# --- repeat dots, the tab's tempo -----------------------------------------------------------------------------------

def test_repeat_dots_open_and_close_their_bars(page):
    text = "".join(f"{n}||*--{'1' if n == 'e' else '-'}--|--{'2' if n == 'e' else '-'}--*||\n" for n in "eBGDAE")
    out, s = read(page, text, text=True)
    assert "\\ro " in out["tex"] and "\\rc 2 " in out["tex"]
    assert s["repeat_start"] == [0] and s["repeat_count"] == {"1": 2} and len(s["bars"]) == 2


def test_repeat_dots_of_a_block_with_no_inner_bar_are_its_first_and_last_bar(page):
    text = "".join(f"{n}|*-{'1-2-3-4-5-1-2-3-4-' if n == 'e' else '-' * 18}*|\n" for n in "eBGDAE")
    _, s = read(page, text, text=True)
    assert s["repeat_start"] == [0] and s["repeat_count"] == {"1": 2}


def test_a_star_inside_a_bar_is_no_repeat(page):
    _, s = read(page, block("--1-*-2--"), text=True)
    assert s["repeat_start"] == [] and s["repeat_count"] == {} and frets(s) == ["1.1", "2.1"]


@pytest.mark.parametrize("line, tempo, stated", [
    ("BPM- 127", 127, True), ("Tempo: 72", 72, True), ("tempo = 180", 180, True),
    ("play it at a slow tempo 60 or so", 90, False), ("BPM: 301", 90, False), ("bpm 29", 90, False)])
def test_a_tempo_line_before_the_first_block_is_the_tempo(page, line, tempo, stated):
    out, s = read(page, line + "\n\n" + block("--1--"), text=True)
    assert s["tempo"] == tempo and f"\\tempo {tempo}\n" in out["tex"]
    # The tempo the tab states, for the page's bpm; none where the converter wrote its own 90.
    assert out["tempo"] == (tempo if stated else None)


def test_a_tempo_line_after_the_first_block_is_not_read(page):
    out, s = read(page, block("--1--") + "\nBPM 140\n" + block("--2--"), text=True)
    assert s["tempo"] == 90 and out["tempo"] is None


def test_a_tab_with_nothing_readable_states_no_tempo(page):
    out = convert(page, "BPM- 127\nno tab here\n", "")
    assert out["beats"] == 0 and out["tempo"] is None


# --- bends to a fret, slides with one end, ghost notes, palm mute ---------------------------------------------------

def test_a_bend_with_its_target_is_one_note(page):
    out, s = read(page, block("-17b19r17-14-"), text=True)
    assert out["beats"] == 2 and frets(s) == ["17.1b", "14.1"] and marked(out["tex"], "17.1", "b (0 4 0)")
    out, _ = read(page, block("-7b8-"), text=True)
    assert out["beats"] == 1 and marked(out["tex"], "7.1", "b (0 2)")
    out, s = read(page, block("-7b12-"), text=True)  # five frets up is no bend's target: its fret is a note
    assert out["beats"] == 2 and marked(out["tex"], "7.1", "b (0 4)") and frets(s) == ["7.1b", "12.1"]


@pytest.mark.parametrize("body, note, mark", [("--3/--1--", "3.1", "sou"), ("--3\\--1--", "3.1", "sod"),
                                              ("--/5--", "5.1", "sib"), ("--\\5--", "5.1", "sia"),
                                              ("--3/5--", "3.1", "sl"), ("--3s5--", "3.1", "sl")])
def test_a_slide_with_one_end_slides_out_or_in(page, body, note, mark):
    out, _ = read(page, block(body), text=True)
    assert marked(out["tex"], note, mark), out["tex"]


def test_a_fret_in_brackets_is_a_ghost_note_and_a_run_in_brackets_is_frets(page):
    out, s = read(page, block("--(7)--(353)--"), text=True)
    assert marked(out["tex"], "7.1", "g") and out["beats"] == 4 and not marked(out["tex"], "3.1", "g")


@pytest.mark.parametrize("where", ["above", "below"])
def test_a_palm_mute_line_mutes_the_notes_under_its_spans(page, where):
    pm = "  pm.... \n"
    lines = block("0-1-2-3-4-")
    out, _ = read(page, pm + lines if where == "above" else lines + pm, text=True)
    assert out["tex"].count("pm") == 3 and marked(out["tex"], "0.1", "pm") and not marked(out["tex"], "3.1", "pm")


def test_a_line_of_words_starting_pm_mutes_nothing(page):
    out, _ = read(page, "pm the next day\n" + block("0-1-2-"), text=True)
    assert "pm" not in out["tex"]


# --- plain labels ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label, name", [("Guitar 2:", "Guitar 2"), ("(Chorus)", "Chorus"), ("Intro:", "Intro"),
                                         ("Riff 1", "Riff 1"), ("part 3", "part 3")])
def test_a_plain_label_above_a_block_names_it(page, label, name):
    _, s = read(page, label + "\n\n" + block("--1--"), text=True)
    assert s["sections"] == {"0": name}


def test_a_labels_repeat_is_the_blocks(page):
    _, s = read(page, "Riff 1 x2\n" + block("--1--|--2--"), text=True)
    assert s["sections"] == {"0": "Riff 1"} and s["repeat_start"] == [0] and s["repeat_count"] == {"1": 2}


@pytest.mark.parametrize("line", ['"Oh my love:"', "(x4)", "A line that someone sings, far over forty letters:",
                                  "Chorus:\n\n\n"])
def test_a_quoted_long_far_or_repeat_line_is_no_label(page, line):
    _, s = read(page, line + "\n" + block("--1--"), text=True)
    assert s["sections"] == {}


def test_a_bracketed_section_and_a_plain_label_over_one_block_are_joined(page):
    _, s = read(page, "[Intro]\n\nGuitar 1:\n" + block("--1--"), text=True)
    assert s["sections"] == {"0": "Intro · Guitar 1"}


def test_a_labels_repeat_of_one_is_no_repeat(page):
    out, s = read(page, "Part 2 x1\n" + block("--1--|--2--"), text=True)
    assert "\\ro" not in out["tex"] and "\\rc" not in out["tex"] and s["sections"] == {"0": "Part 2"}


@pytest.mark.parametrize("line", ["Repeat that, then play:", "(Same as the beginning, continues x2)",
                                  "Then play this part slowly here:"])
def test_a_label_of_prose_names_nothing(page, line):
    _, s = read(page, line + "\n" + block("--1--"), text=True)
    assert s["sections"] == {}


@pytest.mark.parametrize("line, name", [("Guitar Solo:", "Guitar Solo"), ("(Guitar 2)", "Guitar 2")])
def test_short_labels_still_name_their_block(page, line, name):
    _, s = read(page, line + "\n" + block("--1--"), text=True)
    assert s["sections"] == {"0": name}


# --- lengths from spacing, one meter, the header's meter and tempo ---------------------------------------------------

def spaced(*bars, c=2, pad=1, length=16):
    """A six-line block of ``bars`` on its top string, each a list of (sixteenth, fret) written ``c`` columns a
    sixteenth after ``pad`` dashes, ``length`` sixteenths wide (a number for every bar, or one each)."""
    lengths = length if isinstance(length, (list, tuple)) else [length] * len(bars)
    tops = []
    for onsets, size in zip(bars, lengths):
        cells = ["-"] * (pad + round(size * c))
        for at, fret in onsets:
            for k, ch in enumerate(str(fret)):
                cells[pad + round(at * c) + k] = ch
        tops.append("".join(cells))
    return block("|".join(tops))


def test_an_untimed_bars_lengths_come_from_its_spacing(page):
    out, s = read(page, spaced([(0, 0), (4, 1), (6, 2), (8, 3)], [(0, 0), (1, 1), (2, 2), (3, 3), (4, 5), (7, 7)]),
                  text=True)
    assert s["bars"] == ["0.1:4 1.1:8 2.1:8 3.1:2", "0.1:16 1.1:16 2.1:16 3.1:16 5.1:8d 7.1:2 7.1T:16"]
    assert s["ts"] == [[4, 4], [4, 4]] and all(s["fits"]) and "\\ts" not in out["tex"]
    assert (out["spaced"], out["timed"]) == (1, 0)


def test_a_note_no_one_length_can_hold_is_tied_on_its_mark_on_the_last_piece(page):
    out, s = read(page, spaced([(0, 3), (5, 5)], [(0, "7s"), (5, 9)]), text=True)
    assert s["bars"] == ["3.1:4 3.1T:16 5.1:2 5.1T:8d", "7.1:4 7.1T/:16 9.1:2 9.1T:8d"] and all(s["fits"])
    assert re.search(r"7\.1 :16 -\.1\{sl\}", out["tex"]), out["tex"]


def test_spacing_on_a_triplets_eighths_is_a_triplet(page):
    bar = [(0, 0), (4 / 3, 1), (8 / 3, 2), (4, 3), (8, 5)]
    out, s = read(page, spaced(bar, bar, c=3), text=True)
    assert out["tex"].count("{tu 3}") == 6 and all(s["fits"]) and s["ts"] == [[4, 4], [4, 4]]
    assert s["bars"] == ["0.1:8 1.1:8 2.1:8 3.1:4 5.1:2"] * 2


def test_a_bar_whose_first_note_stands_late_starts_with_a_rest(page):
    out, s = read(page, spaced([(0, 0), (8, 1)], [(4, 3), (8, 5)], [(0, 0), (8, 1)]), text=True)
    assert s["bars"][1] == "r:4 3.1:4 5.1:2" and all(s["fits"])


def test_a_bar_clearly_half_as_wide_as_a_steady_tabs_is_two_four_alone(page):
    out, s = read(page, spaced([(0, 0), (8, 1)], [(0, 2), (8, 3)], [(0, 0), (4, 1)], [(0, 5), (8, 7)],
                               length=[16, 16, 8, 16]), text=True)
    assert s["ts"] == [[4, 4], [4, 4], [2, 4], [4, 4]] and all(s["fits"])
    assert s["bars"][2] == "0.1:4 1.1:4" and out["tex"].count("\\ts ") == 2  # 2/4, then 4/4 again


def test_one_meter_however_many_notes_a_bar_holds(page):
    bars = [[(k * 16 / n, k) for k in range(n)] for n in (2, 4, 8, 4)]
    out, s = read(page, spaced(*bars), text=True)
    assert s["ts"] == [[4, 4]] * 4 and "\\ts" not in out["tex"] and all(s["fits"])
    assert s["bars"][0] == "0.1:2 1.1:2" and s["bars"][2] == " ".join(f"{k}.1:8" for k in range(8))


def test_a_bar_whose_spacing_fits_no_grid_is_read_as_eighths_its_time_signature_its_length(page):
    # 70 notes are more than a bar's 32nds: eighths, cut where the next would make no time signature alphaTab reads.
    out, s = read(page, block("-" + "1-" * 70 + "|2-------"), text=True)
    assert out["beats"] == 71 and all(s["fits"]) and s["ts"] == [[16, 4], [16, 4], [3, 4], [4, 4]]
    assert s["bars"][-1] == "2.1:1"


@pytest.mark.parametrize("line, ts", [("Time signature: 6/8", [6, 8]), ("3/4 time Signature", [3, 4]),
                                      ("Time Signature-3/4", [3, 4]), ("Measure 3/4", [3, 4]), ("3/4", [3, 4])])
def test_the_headers_time_signature_is_the_tabs_meter(page, line, ts):
    out, s = read(page, "Made-up song\n" + line + "\n\n" + spaced([(0, 0), (4, 1), (8, 2)], [(0, 3)], length=12),
                  text=True)
    assert s["ts"] == [ts, ts] and all(s["fits"]) and out["tex"].count("\\ts ") == 1
    assert s["bars"] == ["0.1:4 1.1:4 2.1:4", "3.1:2d"]


@pytest.mark.parametrize("text", ["e|--5-2/4--6/8/10--|\n" + "".join(f"{n}|-----------------|\n" for n in "BGDAE"),
                                  spaced([(0, 1)]) + "\n3/4\n\n" + spaced([(0, 2)])])
def test_a_meter_inside_a_staff_line_or_after_the_first_block_is_never_read(page, text):
    _, s = read(page, text, text=True)
    assert all(ts == [4, 4] for ts in s["ts"])


@pytest.mark.parametrize("line, tempo", [("♩ = 120", 120), ("q=132", 132), ("120 bpm", 120),
                                         ("Tempo: 80 bpm", 80), ("BPM-135", 135), ("play it at 120 bpm or so", 90),
                                         ("q = 400", 90)])
def test_more_tempo_forms_before_the_first_block(page, line, tempo):
    out, s = read(page, line + "\n\n" + spaced([(0, 1)]), text=True)
    assert s["tempo"] == tempo
    assert out["tempo"] == (None if tempo == 90 else tempo)


@pytest.mark.parametrize("text, hint, tempo, known", [
    ("", 140, 140, True), ("BPM 100\n", 140, 100, True), ("BPM 301\n", 140, 140, True), ("", 500, 90, False),
    ("", "fast", 90, False), ("", 72.5, 90, False)])
def test_the_pages_tempo_is_the_tempo_where_the_text_states_none(page, text, hint, tempo, known):
    out = convert(page, text + "\n" + spaced([(0, 1)]), "", {"tempo": hint})
    assert score(page, out["tex"])["tempo"] == tempo
    # The tempo it plays at, for the page's bpm, the song's as much as the tab's; none where it is the converter's 90.
    assert out["tempo"] == (tempo if known else None)


# The commonest hand-typed spellings of evenly spaced notes: a dash or a few of padding at each end of a bar, the
# padding at its end no longer than a gap (the last note's length unwritten). 1.0.4 read each as even notes.
EVEN_SPELLINGS = ["--0---2---3---5--", "-0---2---3---5---", "--0--2--3--5--", "--0-2-3-5--", "--0-----2-----3-----5----",
                  "---0---2---3---5--", "--0---2---3---5---", "--0-0-2-2-3-3-5-5--", "--0---2---3---5-", "-0--2--3--5-"]


@pytest.mark.parametrize("bar", EVEN_SPELLINGS)
def test_evenly_spaced_notes_with_padding_at_each_end_are_even_notes(page, bar):
    out, s = read(page, block("|".join([bar] * 4)), text=True)
    notes = [ch for ch in bar if ch.isdigit()]
    even = " ".join(f"{fret}.1:{len(notes)}" for fret in notes)  # four quarters, or eight eighths, in 4/4
    assert s["bars"] == [even] * 4 and s["ts"] == [[4, 4]] * 4 and all(s["fits"]), out["tex"]
    assert out["spaced"] == 1


def test_a_bar_whose_last_note_is_written_long_keeps_its_length(page):
    # Dotted quarter, eighth, eighth, dotted quarter, the last note's length written out: no even notes.
    out, s = read(page, block("|".join(["-5-----------3---9---6----------"] * 4)), text=True)
    assert s["bars"] == ["5.1:4d 3.1:8 9.1:8 6.1:4d"] * 4 and all(s["fits"]), out["tex"]


def test_a_bar_that_starts_on_a_rest_keeps_it_among_bars_a_column_short(page):
    # Two columns a sixteenth, each bar a column short of its 33 (as typed by hand): quarters, and a half rest then
    # four eighths, its padding at the end no longer than its gaps.
    quarters, rest = "-0-------2-------3-------5------", "-----------------0---2---3---5--"
    out, s = read(page, block("|".join([quarters, rest, quarters, quarters])), text=True)
    assert s["bars"] == ["0.1:4 2.1:4 3.1:4 5.1:4", "r:2 0.1:8 2.1:8 3.1:8 5.1:8"] + ["0.1:4 2.1:4 3.1:4 5.1:4"] * 2
    assert all(s["fits"]), out["tex"]


@pytest.mark.parametrize("bar", ["--0---2---3---5--", "--0-2-3-5--"])
def test_one_bar_of_evenly_spaced_notes_with_padding_at_each_end_is_even_notes(page, bar):
    _, s = read(page, block(bar), text=True)
    notes = [ch for ch in bar if ch.isdigit()]
    assert s["bars"] == [" ".join(f"{fret}.1:{len(notes)}" for fret in notes)] and all(s["fits"])


# A rule: a line of dashes alone, as long as the blocks beside it.
TWO_BARS = block("--0---2---3---5--|--0---2---3---5--")
RULE = "-" * 38


@pytest.mark.parametrize("text", [TWO_BARS + "\n" + RULE + "\n\n" + TWO_BARS, TWO_BARS + RULE + "\n\n" + TWO_BARS,
                                  TWO_BARS + "\n" + RULE + "\n" + TWO_BARS],
                         ids=["between", "right under a block", "right above a block"])
def test_a_rule_of_dashes_is_no_staff_line_no_string_no_block_and_nothing_left_out(page, text):
    out, s = read(page, text, text=True)
    assert (out["beats"], out["blocks"], out["skipped"]) == (16, 2, 0)
    assert s["tuning"] == STANDARD and len(s["bars"]) == 4


def test_a_rule_between_two_named_blocks_with_no_blank_line_keeps_both(page):
    out, s = read(page, TWO_BARS + RULE + "\n" + TWO_BARS, text=True)
    assert (out["beats"], out["blocks"], out["skipped"]) == (16, 2, 0) and s["tuning"] == STANDARD


def _with_bare(rows, k):
    return "".join(("-" * len(row.split("|", 1)[1]) if i == k else row) + "\n" for i, row in enumerate(rows))


NAMED = [f"{n}|--{f}--|" for n, f in zip("eBGDAE", "010230")]
BARRED = [f"|--{f}--|" for f in "010230"]


@pytest.mark.parametrize("rows", [NAMED, BARRED], ids=["named", "barred"])
@pytest.mark.parametrize("k", [0, 1, 2, 3, 4, 5])
def test_an_empty_string_written_as_dashes_alone_inside_a_block_is_its_string(page, rows, k):
    # Its name or bars left off, any line of six (the first, the second, a middle, the last): still that block's string.
    out, s = read(page, _with_bare(rows, k), text=True)
    assert (out["blocks"], out["skipped"]) == (1, 0) and s["tuning"] == STANDARD, out["tex"]
    assert frets(s) == ["+".join(f"{f}.{i + 1}" for i, f in enumerate("010230") if i != k)]


@pytest.mark.parametrize("rows", [NAMED, BARRED], ids=["named", "barred"])
@pytest.mark.parametrize("ks", [(0, 1), (4, 5)], ids=["top", "bottom"])
def test_two_empty_strings_written_as_dashes_alone_at_a_blocks_edge_are_its_strings(page, rows, ks):
    # A rule is one line: two bare lines at an edge are the block's own strings, its notes where 1.0.4 put them.
    text = "".join(("-" * len(row.split("|", 1)[1]) if i in ks else row) + "\n" for i, row in enumerate(rows))
    out, s = read(page, text, text=True)
    assert (out["blocks"], out["skipped"]) == (1, 0) and s["tuning"] == STANDARD, out["tex"]
    assert frets(s) == ["+".join(f"{f}.{i + 1}" for i, f in enumerate("010230") if i not in ks)]


@pytest.mark.parametrize("k", [0, 4])
def test_a_bare_line_at_the_edge_of_four_barred_unnamed_lines_is_their_fifth_string(page, k):
    # Four barred lines with no names are no ukulele's block: the bare line beside them is a string, as 1.0.4 read it.
    rows = [f"|--{f}--|" for f in "01230"]
    out, s = read(page, _with_bare(rows, k), text=True)
    assert (out["blocks"], out["skipped"]) == (1, 0) and len(s["tuning"]) == 5, out["tex"]
    assert frets(s) == ["+".join(f"{f}.{i + 1}" for i, f in enumerate("01230") if i != k)]


UKE = ["A|--0--2--|", "E|--1-----|", "C|--2-----|", "G|--0-----|"]


@pytest.mark.parametrize("lines", [UKE + [RULE[:10]], [RULE[:10]] + UKE], ids=["under", "above"])
def test_a_rule_beside_a_ukuleles_block_is_no_fifth_string(page, lines):
    out, s = read(page, "".join(line + "\n" for line in lines), text=True)
    assert (out["blocks"], out["skipped"]) == (1, 0) and s["tuning"] == [69, 64, 60, 67], out["tex"]


def test_a_rule_under_the_title_hides_neither_the_tempo_nor_the_meter(page):
    out, s = read(page, "My Song\n" + RULE + "\nTempo: 140\nTime signature: 3/4\n\n" + TWO_BARS, text=True)
    assert s["tempo"] == 140 and out["tempo"] == 140 and s["ts"][0] == [3, 4]
    assert (out["blocks"], out["skipped"]) == (1, 0)


def test_a_block_of_two_thousand_bars_on_one_line_converts_at_once(page):
    # Each line one system of 2,000 bars, a note in every bar: each note's bar found once, never for every bar.
    rows = ["".join(("-" + str(j % 10) + "-|") if i == j % 6 else "---|" for j in range(2000)) for i in range(6)]
    text = "".join(f"{name}|{row}\n" for name, row in zip("eBGDAE", rows))
    convert(page, "")
    took = page.js(f"(() => {{ const t = performance.now(); window.caracoleTextab.convert({json.dumps(text)}, ''); "
                   "return performance.now() - t; })()", said="timed convert")
    assert took < 1000, took  # 26 s before; tens of ms after, the rest a loaded machine's


def test_an_octave_name_with_a_space_before_its_bar_is_the_octave_too(page):
    bodies = ["-----0-----", "-----1-----", "-----0-----", "-----2-----", "-----3-----", "-----------"]
    text = "".join(f"{name} |{body}|\n" for name, body in zip("E4 B3 G3 D3 A2 E2".split(), bodies))
    out, s = read(page, text, text=True)
    assert s["tuning"] == STANDARD and frets(s) == ["0.1+1.2+0.3+2.4+3.5"] and out["beats"] == 5


@pytest.mark.parametrize("names, tuning", [("E4 B3 G3 D3 A2 E2", STANDARD), ("E4 B3 G3 D3 A2 D2", [64, 59, 55, 50, 45, 38]),
                                           ("G2 D2 A1 E1", [43, 38, 33, 28])])
def test_strings_named_with_their_octave_are_that_tuning_never_a_chord(page, names, tuning):
    bodies = ["-----0-----", "-----1-----", "-----0-----", "-----2-----", "-----3-----", "-----------"]
    text = "".join(f"{name}|{body}|\n" for name, body in zip(names.split(), bodies))
    out, s = read(page, text, text=True)
    count = len(tuning)
    assert s["tuning"] == tuning and (out["blocks"], out["skipped"]) == (1, 0)
    want = [f"{fret}.{k + 1}" for k, fret in enumerate("01023"[:count]) if k < 5]
    assert frets(s) == ["+".join(want)] and out["beats"] == len(want)



@pytest.mark.parametrize("text", ["-------\n-------\n-------\n--3----\n--5----\n-------\n",
                                  "--0----\n-------\n-------\n-------\n--5----\n-------\n"])
def test_a_line_of_dashes_in_a_block_as_plain_as_it_is_an_empty_string(page, text):
    # Unnamed lines with no bar: a line of dashes alone at the top, the bottom or between is the block's own string.
    out, s = read(page, text, text=True)
    lines = text.splitlines()
    want = "+".join(f"{line[2]}.{k + 1}" for k, line in enumerate(lines) if line[2] != "-")
    assert s["tuning"] == STANDARD and frets(s) == [want] and (out["blocks"], out["skipped"]) == (1, 0)


def test_a_grace_note_whose_main_note_is_past_a_bar_line_goes_with_it(page):
    # The B string has no | where the others do: its 3g5's grace stands on their bar line, its 5 past it.
    text = ("-------------------------------------------------------|---------\n"
            "-------------------------------------------------------3g5------\n"
            "---------------------------------------------------------------\n"
            "--------------------------------------1----------------|---------\n")
    out, s = read(page, text, text=True)
    assert all(s["fits"]), (out["tex"], s)
    assert "3.2{gr ob}" in out["tex"] and out["tex"].index("3.2{gr") > out["tex"].index("|")


def test_a_bar_cut_for_its_length_never_parts_a_grace_note_from_its_main_note(page):
    # 70 notes fit no grid: eighths, cut after 32, where the grace of 3g5 would end the first piece.
    out, s = read(page, block("-" + "1-" * 31 + "3g5-" + "1-" * 37 + "|2-------"), text=True)
    assert all(s["fits"]), (out["tex"], s["bars"])
    assert "3.1{gr ob}" in out["tex"] and out["beats"] == 71


def test_a_grace_note_on_a_bar_lines_column_beside_another_strings_note_goes_with_its_main_note(page):
    # The G string's 3 and the E string's 23g5's grace both start on the D and A lines' bar line: the grace leans on
    # its 5, past the bar line, never on the 3 beside it; each bar its time signature's length (as 1.0.4 read it). Its
    # rhythm line a half's rest over the empty bar and an eighth over each note (an H alone is no rhythm line).
    text = (
        "H                                             E  E\n"
        "E---------------------------------------------23g5----------------------------------------------------------\n"
        "G---------------------------------------------3--------------------------------------------------------------\n"
        "D---------------------------------------------|------------------------------------------------------------|\n"
        "A---------------------------------------------|----------------------------------|--------------------------\n")
    out, s = read(page, text, text=True)
    assert all(s["fits"]), (out["tex"], s)
    assert "\\ts 5 8 :2 r :8 3.2 |\n\\ts 1 8 :8 23.1{gr ob} 5.1 |" in out["tex"], out["tex"]


def test_a_ukuleles_strings_a_e_c_g_are_its_re_entrant_tuning(page):
    # A4 E4 C4 and the G above the C (G4), as a ukulele is strung: never a guitar's octaves with the G below the C.
    text = "".join(f"{name}|--{fret}--|\n" for name, fret in zip("AECG", "0003"))
    out, s = read(page, text, text=True)
    assert s["tuning"] == [69, 64, 60, 67] and frets(s) == ["0.1+0.2+0.3+3.4"] and out["blocks"] == 1


@pytest.mark.parametrize("names, tuning", [("GDAE", [43, 38, 33, 28]), ("GDAEB", [43, 38, 33, 28, 23]),
                                           ("CGDAEB", [48, 43, 38, 33, 28, 23])])
def test_a_basss_strings_named_without_octaves_sound_an_octave_below_a_guitars(page, names, tuning):
    # G D A E (and a 5-string's low B, a 6-string's high C) is a bass's: G2 D2 A1 E1, never a guitar's G3 D3 A2 E2.
    text = "".join(f"{name}|--{fret}--|\n" for name, fret in zip(names, "023012"))
    out, s = read(page, text, text=True)
    assert s["tuning"] == tuning and (out["blocks"], out["skipped"]) == (1, 0), out["tex"]


PLAIN = ["--0-----2---", "--1---------", "--0---------", "--2---------", "--3---------", "------------"]


@pytest.mark.parametrize("where", ["above", "under"])
def test_a_rule_right_against_an_unnamed_unbarred_block_is_no_seventh_string(page, where):
    rule = "-" * 14
    lines = [rule] + PLAIN if where == "above" else PLAIN + [rule]
    out, s = read(page, "".join(line + "\n" for line in lines), text=True)
    assert (out["blocks"], out["skipped"]) == (1, 0) and s["tuning"] == STANDARD, out["tex"]
    assert frets(s) == ["0.1+1.2+0.3+2.4+3.5", "2.1"]


@pytest.mark.parametrize("where", ["above", "under"])
def test_a_rule_right_against_four_barred_unnamed_lines_in_a_tab_of_such_blocks_is_no_fifth_string(page, where):
    rows = [f"|--{f}--|" for f in "0123"]
    rule = "-" * 7
    first = [rule] + rows if where == "above" else rows + [rule]
    text = "".join(line + "\n" for line in first) + "\n" + "".join(row + "\n" for row in rows)
    out, s = read(page, text, text=True)
    assert (out["blocks"], out["skipped"]) == (2, 0) and len(s["tuning"]) == 4, out["tex"]
    assert frets(s) == ["0.1+1.2+2.3+3.4"] * 2


@pytest.mark.parametrize("bar", ["--0--2--3--5--7--8--", "0--2--3--5--7--8--", "-0-----2-----3-----5-----7-----8-----"])
def test_six_evenly_spaced_notes_in_a_bar_of_four_four_are_even_quarter_note_triplets(page, bar):
    out, s = read(page, block("|".join([bar] * 4)), text=True)
    assert s["bars"] == ["0.1:4 2.1:4 3.1:4 5.1:4 7.1:4 8.1:4"] * 4, out["tex"]
    assert out["tex"].count("{tu 3}") == 24 and s["ts"] == [[4, 4]] * 4 and all(s["fits"])


def test_a_block_indented_alike_is_read_its_columns_kept(page):
    # Its opening bars typed as a space: every line indented by one, read past it, its palm mutes still on their notes.
    out, s = read(page, "indented.txt")
    assert (out["blocks"], out["skipped"], out["beats"]) == (2, 0, 16), out["tex"]
    assert s["bars"][2:] == ["3.5:4 3.5:4 5.5:4 8.5:4", "3.5:4 3.5:4 8.5:4 7.5:4"]
    assert s["repeat_start"] == [2] and s["repeat_count"] == {"3": 2}
    assert out["tex"].count("3.5{pm}") == 4 and "5.5{pm}" not in out["tex"] and all(s["fits"])


@pytest.mark.parametrize("opens, closes", [("|:", ":|"), ("||:", ":||")])
def test_repeat_signs_beside_bar_lines_are_its_repeat(page, opens, closes):
    rows = [f"{n}{opens}-{'7---7---7---7' if n == 'e' else '-' * 13}-{closes}" for n in "eBGDAE"]
    out, s = read(page, block("--0---2---3---5--") + "\n" + "".join(row + "\n" for row in rows), text=True)
    assert (out["blocks"], out["skipped"], out["beats"]) == (2, 0, 8), out["tex"]
    assert s["bars"] == ["0.1:4 2.1:4 3.1:4 5.1:4", "7.1:4 7.1:4 7.1:4 7.1:4"]
    assert s["repeat_start"] == [1] and s["repeat_count"] == {"1": 2}


def test_staff_like_lines_it_cant_read_are_counted_as_left_out(page):
    # Six named, barred lines with a mark it can't read in every one: never dropped unsaid.
    unread = "".join(f"{n}|--{'5' if n == 'e' else '-'}--@--|\n" for n in "eBGDAE")
    out = convert(page, block("--0---2---3---5--") + "\n" + unread)
    assert (out["blocks"], out["skipped"], out["beats"]) == (1, 1, 4), out["tex"]


@pytest.mark.parametrize("over, body", [("   E", TWO_BARS), ("   E                 E", TWO_BARS),
                                        ("       T       T", block("--0---2--12--14--")), ("E", TWO_BARS),
                                        ("E                 E", TWO_BARS)],
                         ids=["a chord", "a chord in each bar", "two taps", "a chord at its first column",
                              "chords over no note"])
def test_a_chord_name_or_a_mark_or_two_above_a_block_is_no_rhythm_line(page, over, body):
    # A letter of W H Q E S T for one or two beats of four or eight: a chord's name or a mark, never the block's rhythm.
    plain = convert(page, body)
    out, s = read(page, over + "\n" + body, text=True)
    assert out["tex"] == plain["tex"] and (out["timed"], out["spaced"]) == (0, 1), out["tex"]
    assert {tuple(ts) for ts in s["ts"]} == {(4, 4)} and all(s["fits"])


def test_an_unnamed_first_block_names_no_tuning_and_the_first_named_block_does(page):
    # An intro written with no names, then the riff in drop D: the tab is in drop D, every block read.
    bare = "|--0---2---3---5--|\n" + "|-----------------|\n" * 5
    drop_d = "".join(f"{n}|{'--0---0---3---5--' if k == 5 else '-' * 17}|\n" for k, n in enumerate("eBGDAD"))
    out, s = read(page, bare + "\n" + drop_d + "\n" + drop_d, text=True)
    assert s["tuning"] == [64, 59, 55, 50, 45, 38], out["tex"]
    assert (out["blocks"], out["skipped"], out["beats"]) == (3, 0, 12)
    assert s["bars"] == ["0.1:4 2.1:4 3.1:4 5.1:4"] + ["0.6:4 0.6:4 3.6:4 5.6:4"] * 2


@pytest.mark.parametrize("head, bars, rest, ts", [
    ("", ["--0---2---3---5--", "--7---7---7---7--"], "r:1", [4, 4]),
    ("Time signature: 3/4\n\n", ["--0---2---3--", "--7---7---7--"], "r:2 r:4", [3, 4])], ids=["4/4", "3/4"])
def test_an_empty_bar_between_two_bars_of_notes_is_a_bar_of_rest(page, head, bars, rest, ts):
    # A bar of silence written between two riffs: the second comes a bar later, as played along with the record.
    empty = "-" * len(bars[0])
    out, s = read(page, head + block("|".join([bars[0], empty, bars[1], empty])), text=True)
    notes = [" ".join(f"{fret}.1:4" for fret in bar.replace("-", "")) for bar in bars]
    assert s["bars"] == [notes[0], rest, notes[1]], out["tex"]  # the empty bar at the block's end left out
    assert s["ts"] == [ts] * 3 and all(s["fits"]) and out["beats"] == len("".join(bars).replace("-", ""))


@pytest.mark.parametrize("between", [2, 4])
def test_a_tie_whose_strings_note_is_out_of_alphatabs_reach_is_a_rest_never_an_open_string(page, between):
    # The B string's 1, then bars on the top string alone, then an L on the B string: alphaTab finds the 1 in the bar
    # before the tie's and the three before that; any further, it would play an open B, a note the tab hasn't got.
    bar = "--3---3---3---3---"
    top = "|".join(["------------------"] + [bar] * between + ["------3---3---3---"])
    second = "|".join(["--1---------------"] + ["-" * 18] * between + ["--L---------------"])
    out, s = read(page, block(top, second), text=True)
    tied = "1.2T:4" if between < 4 else "r:4"
    assert s["bars"][-1] == f"{tied} 3.1:4 3.1:4 3.1:4", out["tex"]
    assert "0.2" not in " ".join(s["bars"]) and all(s["fits"]) and out["beats"] == 1 + 4 * between + 3


def test_a_rule_above_every_plain_block_is_no_string_of_any(page):
    # Each block of six plain lines under its rule, longer than its lines: three blocks read, never one left out.
    plain = ["--0---2---3---5---"] + ["-" * 18] * 5
    ruled = "".join(line + "\n" for line in ["-" * 40] + plain)
    out, s = read(page, "Intro\n" + ruled + "\nVerse\n" + ruled + "\nChorus\n" + ruled, text=True)
    assert (out["blocks"], out["skipped"], out["beats"]) == (3, 0, 12), out["tex"]
    assert s["tuning"] == STANDARD and s["bars"] == ["0.1:4 2.1:4 3.1:4 5.1:4"] * 3
    # As long as its lines, a bare top line of seven is the block's own empty string, every block a seven-string's.
    seven = "".join(line + "\n" for line in ["-" * 18] + plain)
    out, s = read(page, seven + "\n" + seven + "\n" + seven, text=True)
    assert (out["blocks"], out["skipped"]) == (3, 0) and s["tuning"] == STANDARD + [35], out["tex"]


WIDE = r"""(() => {
  const tab = (n) => (__TIMED__ ? "  " + "E ".repeat(n) + "\n" : "") + [`e|${"5-".repeat(n)}|`]
    .concat([..."BGDAE"].map((name) => `${name}|${"-".repeat(2 * n)}|`)).join("\n") + "\n";
  const took = (text) => {
    const t = performance.now();
    const out = window.caracoleTextab.convert(text, "");
    return [performance.now() - t, out.beats, out.timed];
  };
  took(tab(200));
  const run = (n) => {
    const text = tab(n);
    const all = [0, 1, 2].map(() => took(text));
    return [Math.min(...all.map((one) => one[0])), all[0][1], all[0][2], new TextEncoder().encode(text).length];
  };
  return JSON.stringify({ small: run(Math.floor(__N__ / 4)), big: run(__N__) });
})()"""


@pytest.mark.parametrize("timed", [False, True], ids=["spaced", "timed"])
def test_a_block_as_wide_as_the_page_takes_with_no_inner_bar_line_converts_at_once(page, timed):
    # The largest text tab the route serves (MAX_TEXT), one block of one bar line, a note every two columns: its
    # notes fitted near their own places, never every note against every point (a 2 GB heap ran out at 144 KB), and
    # each letter of a rhythm line paired with its bar's notes alone. Four times the notes take about four times as
    # long (each the fastest of three runs), never sixteen: a ratio, whatever the machine's speed.
    from caracole.web.guitar_routes import MAX_TEXT

    n = (MAX_TEXT // (7 if timed else 6) - 4) // 2
    convert(page, "")
    got = json.loads(page.js(WIDE.replace("__TIMED__", json.dumps(timed)).replace("__N__", str(n)),
                             said="timed convert"))
    (small, *_), (big, beats, timed_blocks, length) = got["small"], got["big"]
    assert (beats, timed_blocks) == (n, int(timed)) and length <= MAX_TEXT, got
    assert big < 8 * max(small, 1), got  # sixteen times, or no memory, before


@pytest.mark.parametrize("above", ["".join(f"{n}|--{m}--| {word}\n" for n, m, word in
                                           zip("eBGD", "hp/b", ["hammer-on", "pull-off", "slide", "bend"])),
                                   "".join(f"{n}|-x-x-x-x-|\n" for n in "eBGDAE")], ids=["a legend", "muted strums"])
def test_a_part_it_cant_read_above_the_header_hides_neither_its_meter_nor_its_tempo(page, above):
    # Lines it counts as left out are no block: the meter and tempo stated after them, before the first block, hold.
    out, s = read(page, above + "\nTime signature: 3/4\nTempo: 140\n\n" + block("--0---2---3--"), text=True)
    assert (out["blocks"], out["skipped"], out["tempo"]) == (1, 1, 140), out["tex"]
    assert s["tempo"] == 140 and s["ts"] == [[3, 4]] and s["bars"] == ["0.1:4 2.1:4 3.1:4"]


PLAIN_BLOCK = "|--0---2---3---5--|\n" + "|-----------------|\n" * 5


@pytest.mark.parametrize("below", [
    "|--5--@--|\n" + "|-------|\n" * 5,
    " -----5-----|\n -----------|\n  ----------|\n -----------|\n -----------|\n -----------|\n",
    "|-x-x-x-x-|\n" * 6,
], ids=["a mark it can't read above plain lines", "indented unalike", "muted strums"])
def test_unnamed_lines_that_look_like_a_staff_it_cant_read_are_counted_as_left_out(page, below):
    # A bar line in lines of dashes and frets mostly: a part of the tab, never dropped unsaid, named or not.
    out = convert(page, PLAIN_BLOCK + "\n" + below)
    assert (out["blocks"], out["skipped"], out["beats"]) == (1, 1, 4), out["tex"]


@pytest.mark.parametrize("below", [
    "| Am - - - | G - - - |\n| F - - - | E - - - |\n" * 2,
    "| C - - - | G - - - |\n" * 4,
    "Hel-lo dar-ling | come a-long\nyou and me-e-e | to-ge-ther\nla-la-la | la-la\nend-ing | now\n",
    "|1-&-2-&-3-&-4-&-|\n" * 4,
    "|D-DU-UDU|\n" * 4,
    "Thanks -- to all -- | bye\n" * 4,
], ids=["a chord chart", "a chart of one-letter chords", "lyrics", "a count", "a strum", "prose"])
def test_a_chord_chart_lyrics_a_count_or_prose_with_bar_lines_is_no_part_left_out(page, below):
    # Bar lines and dashes alone make no staff: a chart's chords, words, counts and strums aren't a tab's.
    out = convert(page, PLAIN_BLOCK + "\n" + below)
    assert (out["blocks"], out["skipped"], out["beats"]) == (1, 0, 4), out["tex"]


def test_a_block_indented_with_a_tab_is_read_as_one_indented_with_spaces(page):
    # The same block indented by a tab character or by spaces, line by line: the same notes, nothing left out.
    rows = [f"{n}|{'-----5-----7-----' if n == 'e' else '-' * 17}|" for n in "eBGDAE"]
    first = block("--0---2---3---5--") + "\n"
    tabbed = convert(page, first + "".join("\t" + row + "\n" for row in rows))
    spaced = convert(page, first + "".join("    " + row + "\n" for row in rows))
    assert (tabbed["blocks"], tabbed["skipped"], tabbed["beats"]) == (2, 0, 6), tabbed["tex"]
    assert tabbed["tex"] == spaced["tex"]
