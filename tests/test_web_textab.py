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
COUNTS = ("beats", "blocks", "timed", "skipped")


@pytest.fixture
def page(tmp_path):
    try:
        browser = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield browser
    browser.close()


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


def frets(s):
    return [b.split(":")[0] for bar in s["bars"] for b in bar.split()]


# --- the fixtures ---------------------------------------------------------------------------------------------------

def test_a_ug_tab_with_inner_bars_is_its_bars_and_its_section(page):
    out, s = read(page, "ug-bars.txt", "Synthetic Study")
    assert out["tex"] == ('\\title "Synthetic Study"\n\\tempo 90\n.\n\\track "Guitar"\n\\staff {tabs}\n'
                          '\\tuning e4 b3 g3 d3 a2 e2\n\\section "Intro" \\ts 3 8 :8 0.5 1.2 2.3 |\n:8 0.5 1.2 2.3 |\n')
    assert {k: out[k] for k in COUNTS} == {"beats": 6, "blocks": 1, "timed": 0, "skipped": 0}
    assert (s["title"], s["tempo"], s["tracks"], s["tuning"]) == ("Synthetic Study", 90, 1, STANDARD)
    assert s["bars"] == ["0.5:8 1.2:8 2.3:8", "0.5:8 1.2:8 2.3:8"] and s["sections"] == {"0": "Intro"}


def test_a_block_with_no_inner_bar_is_cut_into_bars_of_eight_beats(page):
    out, s = read(page, "ug-nobars.txt")
    assert s["bars"] == ["0.3:8 1.2:8 2.3:8 0.4:8 2.4:8 0.2:8 1.2:8 2.3:8", "2.4:8 0.4:8"]
    assert (out["beats"], out["blocks"]) == (10, 1) and s["tuning"] == STANDARD


def test_a_dense_line_counts_and_a_run_of_digits_is_single_frets(page):
    out, s = read(page, "ug-dense.txt")
    assert (out["beats"], out["blocks"], out["skipped"]) == (66, 2, 0)
    assert len(s["bars"]) == 9  # 32 notes in bars of eight, then 34
    assert s["bars"][0] == "2.5:8 2.5:8 2.5:8 2.5:8 2.5:8 3.5:8 3.5:8 3.5:8"
    assert s["bars"][1] == "3.5:8 3.5:8 5.5:8 5.5:8 5.5:8 5.5:8 5.5:8 3.5:8"  # its last 3 opens "(353)": brackets passed over
    assert s["bars"][4] == "5.5:8 5.5:8 5.5:8 5.5:8 5.5:8 5.5:8 5.5:8 3.5:8"  # "33" is 3, 3: no fret 33
    assert s["bars"][5] == "3.5:8 2.4:8 2.4:8 2.4:8 2.4:8 2.4:8 2.4:8 5.5:8"  # the D string's run between the A string's
    assert all(":8" in beat and "+" not in beat for bar in s["bars"] for beat in bar.split())


def test_a_trailing_repeat_is_the_blocks_repeat_and_never_notes(page):
    out, s = read(page, "ug-repeat.txt")
    assert (out["beats"], len(s["bars"])) == (28, 8)
    assert s["bars"][:2] == ["5.5/+5.6~:8 7.5:8 7.5+5.6:8", "8.5~+3.6~:8"]  # a chord's notes in string order
    assert s["repeat_start"] == [0] and s["repeat_count"] == {"7": 2}


def test_names_without_a_bar_two_digit_frets_and_a_shorter_block(page):
    out, s = read(page, "ug-names.txt")
    assert s["bars"] == ["7.4:8 10.4:8 9.3:8 10.2:8 8.1:8", "5.4:8 7.4:8 5.3:8 6.2:8 5.1:8"]
    assert s["repeat_start"] == [0, 1] and s["repeat_count"] == {"0": 3, "1": 3}
    assert (out["beats"], out["blocks"]) == (10, 2) and s["tuning"] == STANDARD


def test_the_first_blocks_names_are_the_tuning_drop_d(page):
    out, s = read(page, "ug-dropd.txt")
    assert s["tuning"] == [64, 59, 55, 50, 45, 38] and s["sections"] == {"0": "Intro"}
    assert s["bars"] == ["0.5+0.6:8 0.5+0.6:8 2.3:8 0.3:8 2.4:8 4.4:8 0.4:8 2.4:8",
                         "3.5+3.6:8 3.5+3.6:8 2.3:8 0.3:8 4.4:8 2.4:8"]
    assert out["beats"] == 18


def test_a_file_with_nothing_readable_says_so(page):
    out = convert(page, fixture("nothing.txt"))
    assert out == {"tex": "", "beats": 0, "blocks": 0, "timed": 0, "skipped": 0, "tempo": None}
    assert convert(page, "") == out


# --- rules, each on a few lines -------------------------------------------------------------------------------------

def test_marks_after_a_fret(page):
    _, s = read(page, block("-5h7-7p5-3/5-5\\3-2s4-7b-9~-x-"), text=True)
    assert s["bars"] == ["5.1h:8 7.1:8 7.1h:8 5.1:8 3.1/:8 5.1:8 5.1/:8 3.1:8",
                         "2.1/:8 4.1:8 7.1b:8 9.1~:8 x.1:8"]


def test_frets_10_to_24_only_as_a_run_of_two_and_never_from_a_zero(page):
    _, s = read(page, block("-10-24-25-05-111110-"), text=True)
    assert frets(s) == ["10.1", "24.1", "2.1", "5.1", "0.1", "5.1", "1.1", "1.1", "1.1", "1.1", "1.1", "0.1"]


def test_a_right_aligned_ten_under_a_nine_is_one_chord(page):
    _, s = read(page, block("-------", "-------", "-------", "---9---", "--10---"), text=True)
    assert s["bars"] == ["9.4+10.5:8"]


def test_groups_of_fewer_than_four_or_more_than_eight_lines_are_skipped(page):
    three = "e|--3--|\nB|-----|\nG|-----|\n"
    nine = "".join(f"{n}|--0--|\n" for n in "eBGDAEBGD")
    bass = "g|--2--|\nd|-----|\na|-----|\ne|--0--|\n"
    out, s = read(page, three + "\n" + nine + "\n" + bass, text=True)
    assert (out["blocks"], out["skipped"]) == (1, 2) and s["tuning"] == [55, 50, 45, 40]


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
    assert s["tuning"] == STANDARD and out["blocks"] == 1 and s["bars"] == ["3.1:8"]


def test_lines_of_unlike_length_are_no_block(page):
    text = "e|-----3-----|\nB|-----------|\nG|-------------------|\nD|-----------|\n"
    out = convert(page, text)
    assert out["blocks"] == 0 and out["skipped"] == 1


def test_a_line_with_no_closing_bar_is_read_to_its_end(page):  # Review Focus 1
    text = "e|---3---0---\n" + "".join(f"{n}|----------\n" for n in "BGDAE")
    out, s = read(page, text, text=True)
    assert out["beats"] == 2 and s["bars"] == ["3.1:8 0.1:8"]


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
    assert {k: out[k] for k in COUNTS} == {"beats": 26, "blocks": 2, "timed": 2, "skipped": 0}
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


def test_a_block_without_letters_among_timed_ones_is_even_eighths(page):
    out, s = read(page, fixture("gt-ten.txt") + "\n" + fixture("ug-bars.txt"), text=True)
    assert (out["blocks"], out["timed"]) == (2, 1) and s["bars"][-1] == "0.5:8 1.2:8 2.3:8"


def test_a_tie_with_nothing_before_it_is_left_out(page):
    out, s = read(page, block("--L--3--"), text=True)
    assert s["bars"] == ["3.1:8"] and out["beats"] == 1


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


def test_an_untimed_bar_of_twelve_eighths_is_six_four_and_no_bar_is_past_alphatabs_limit(page):
    out, s = read(page, block("-" + "1-" * 12 + "|" + "2-" * 3), text=True)
    assert s["ts"] == [[6, 4], [3, 8]] and all(s["fits"])
    # 35/4 is past alphaTab's 32: cut where the next eighth would make no time signature it reads (33/8).
    out, s = read(page, block("-" + "1-" * 70 + "|2-"), text=True)
    assert out["beats"] == 71 and all(s["fits"]) and s["ts"] == [[16, 4], [16, 4], [3, 4], [1, 8]]


@pytest.mark.parametrize("tail, count", [(" x2", {"0": 2}), ("  [x2]", {"0": 2}), (" x 4", {"0": 4}),
                                         ("  (x4)", {})])
def test_a_repeat_after_a_line_with_no_closing_bar_is_never_notes(page, tail, count):
    text = "e|---3---0---" + tail + "\nB|---------1-\n" + "".join(f"{n}|-----------\n" for n in "GDAE")
    out, s = read(page, text, text=True)
    assert s["bars"] == ["3.1:8 0.1:8 1.2:8"] and out["beats"] == 3 and s["repeat_count"] == count


def test_lines_numbered_one_to_six_with_no_bar_are_labels(page):
    text = "1-----3-----\n2---------1-\n" + "".join(f"{n}-----------\n" for n in range(3, 7))
    out, s = read(page, text, text=True)
    assert s["bars"] == ["3.1:8 1.2:8"] and out["beats"] == 2 and s["tuning"] == STANDARD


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
    assert s["bars"] == ["5.1~:8"]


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
    assert s["bars"] == ["2.1:8"]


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
    assert s["repeat_start"] == [] and s["repeat_count"] == {} and s["bars"] == ["1.1:8 2.1:8"]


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
    assert out["beats"] == 2 and s["bars"] == ["17.1b:8 14.1:8"] and "17.1{b (0 4 0)}" in out["tex"]
    out, _ = read(page, block("-7b8-"), text=True)
    assert out["beats"] == 1 and "7.1{b (0 2)}" in out["tex"]
    out, s = read(page, block("-7b12-"), text=True)  # five frets up is no bend's target: its fret is a note
    assert out["beats"] == 2 and "7.1{b (0 4)}" in out["tex"] and frets(s) == ["7.1b", "12.1"]


@pytest.mark.parametrize("body, tex", [("--3/--1--", "3.1{sou}"), ("--3\\--1--", "3.1{sod}"),
                                       ("--/5--", "5.1{sib}"), ("--\\5--", "5.1{sia}"), ("--3/5--", "3.1{sl}"),
                                       ("--3s5--", "3.1{sl}")])
def test_a_slide_with_one_end_slides_out_or_in(page, body, tex):
    out, _ = read(page, block(body), text=True)
    assert tex in out["tex"], out["tex"]


def test_a_fret_in_brackets_is_a_ghost_note_and_a_run_in_brackets_is_frets(page):
    out, s = read(page, block("--(7)--(353)--"), text=True)
    assert "7.1{g}" in out["tex"] and out["beats"] == 4 and "3.1{g}" not in out["tex"]


@pytest.mark.parametrize("where", ["above", "below"])
def test_a_palm_mute_line_mutes_the_notes_under_its_spans(page, where):
    pm = "  pm.... \n"
    lines = block("0-1-2-3-4-")
    out, _ = read(page, pm + lines if where == "above" else lines + pm, text=True)
    assert out["tex"].count("pm") == 3 and "0.1{pm}" in out["tex"] and "3.1{pm}" not in out["tex"]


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
