"""What a sheet's page needs to follow a recording by (web/follow.py): each beat heard and the beats that begin a
bar, however uneven they are; the chord sounding from each beat, by the name the sheet has for it; the page's lines at
the recording's times; and the chords of a line sung where they are, in order, the ones heard, else none."""

from __future__ import annotations

import itertools
import math
import statistics

import pytest

from caracole.autochords.merge import ChordSegment, build_sheet, snap_to_beats
from caracole.autochords.sheet import Heard
from caracole.viewer import build_viewer, page
from caracole.viewer.sheet import bars, is_legend, parse_sheet
from caracole.web.follow import beats_of, drawn_of, following, lines_of, offset

from test_viewer_sung import auto_cho

HEAD = "{title: Synthetic}\n{artist: Nobody}\n"


def heard(*chords, beats, downbeats=(), end=None) -> Heard:
    """A hearing: ``chords`` as ``(from, name)``, each until the next, the last until ``end`` (the last beat)."""
    end = beats[-1] if end is None else end
    times = [t for t, _ in chords] + [end]
    return Heard([ChordSegment(a, b, name) for (a, name), b in zip(chords, times[1:])], list(beats), list(downbeats), end)


def even(n: int, gap: float = 0.5, start: float = 0.0) -> list[float]:
    return [round(start + gap * k, 3) for k in range(n)]


def drawn(cho: str, **kwargs):
    found = drawn_of(build_viewer(HEAD + cho, **kwargs).encode("utf-8"))
    assert found is not None
    return found


# --- the page read back ---------------------------------------------------------------------------------------------

SHEETS = {
    "lyrics": "[Verse]\n[G]Paper boats are [D]drifting\nNobody counts the hours\n[Em] [C] [G]\n",
    "a chart": "{comment: Chords}\n[*|] [G] [*|] [D] [Em] [*|] [C] [*|] [G] [*|] [*x3]\n[G]la [*x2]la\n",
    "a chord inside a word": "wo[G]r[D]d and a word[Em]\n",
    "marks and escapes": "[G]Rock & <roll> \"now\" [x2]\n[Am7] it's  two  spaces\n",
    "Chinese": "[G]斑马[D]斑马 你睡吧\n[Em]我们 love you\n",
    "notes before the song": "Tuning: E A D G B E\nCapo 2nd fret\nStrum it down\n\n{comment: Verse 1}\n[C]Lanterns are [F]swaying\n",
    "a tab and a gap": "{comment: Riff}\n{start_of_tab}\ne|--3--|\n{end_of_tab}\n\n[C]Lanterns\n\n[F]swaying\n",
}


@pytest.mark.parametrize("name", SHEETS)
def test_the_page_read_back_has_the_very_lines_and_chords_it_draws(name):
    sheet = parse_sheet(HEAD + SHEETS[name])
    lines = page._drawn(sheet)
    found = drawn(SHEETS[name])
    assert [line.words for line in found.lines] == [page._words_of(line) for line in lines]
    want = [[c for c in (getattr(line, "items", None) or [head for head, _ in getattr(line, "parts", [])])
             if isinstance(c, int)] for line in lines]
    assert [list(line.chords) for line in found.lines] == want
    assert [line.bars for line in found.lines] == [
        hasattr(line, "items") and not is_legend(line, sheet.chords) and bars(line) is not None for line in lines]
    assert len(found.chords) == len(sheet.chords)
    assert any(line.bars for line in found.lines) == (name == "a chart")


def test_the_page_read_back_has_its_capo_and_its_sung_lines():
    words = ["Morning comes over the harbour", "Paper boats drift on the water", "Nobody counts the hours",
             "Lanterns are swaying slowly"]
    found = drawn("{capo: 3}\n" + "\n".join(words), timed=[(k + 1.0, text) for k, text in enumerate(words)])
    assert found.capo == 3
    assert found.sung == ((1000, 0), (2000, 1), (3000, 2), (4000, 3))
    assert drawn("[G]la\n").sung == () and drawn("[G]la\n").capo == 0


def test_a_page_with_no_data_of_ours_is_no_sheets():
    assert drawn_of(b"<!doctype html><title>x</title>") is None
    assert drawn_of(b'<script type="application/json" id="song">{</script>') is None


# --- the beats and the bars -----------------------------------------------------------------------------------------


def test_every_beat_heard_is_there_at_its_own_time_however_uneven():
    times = [0.31, 0.9, 1.38, 2.05, 2.5, 3.2, 3.66, 4.3]
    found = beats_of(heard((0.3, "G"), (2.5, "D"), beats=times, downbeats=times[::4]))
    assert [round(t * 1000) for t in times] == [t for t in found.at if t >= 310]
    assert list(found.at) == sorted(set(found.at)) and found.at[0] >= 0


def test_beats_that_were_not_heard_are_filled_in_and_the_grid_starts_with_the_recording():
    found = beats_of(heard((1.0, "G"), beats=[1.0, 1.5, 2.0, 4.0, 4.5], downbeats=[1.0]))
    assert found.at == tuple(range(0, 4501, 500))


@pytest.mark.parametrize("lengths", [[4, 4, 4, 4], [3, 3, 3, 3], [2, 2, 2, 2, 2], [4, 4, 2, 4, 4], [4, 5, 4, 3, 4],
                                     [2, 2, 1, 2, 2, 2], [3, 3, 2, 3, 4, 3]])
def test_a_bar_has_the_beats_it_was_heard_to_have(lengths):
    gaps = [0.5, 0.62, 0.44, 0.55, 0.48]  # never even
    beats = [0.0]
    for k in range(sum(lengths)):
        beats.append(round(beats[-1] + gaps[k % len(gaps)], 3))
    starts = [0, *itertools.accumulate(lengths)]
    found = beats_of(heard((0.0, "G"), beats=beats, downbeats=[beats[k] for k in starts]))
    assert [b - a for a, b in itertools.pairwise(found.bars)][:len(lengths)] == lengths
    assert found.at == tuple(round(b * 1000) for b in beats)


def test_the_bars_are_the_ones_the_chart_was_laid_out_in():
    beats = [0.0]
    for k in range(47):
        beats.append(round(beats[-1] + [0.5, 0.58, 0.46][k % 3], 3))
    down = [beats[k] for k in (1, 5, 9, 12, 16, 20, 22, 26, 30, 34, 38, 42, 46)]
    given = heard((beats[1], "G"), (beats[9], "D"), (beats[16], "Em"), (beats[26], "C"), beats=beats, downbeats=down)
    text = build_sheet(given.segments, title="Synthetic", artist="Nobody", beats=beats, downbeats=down)
    chart = [cell for row in text.splitlines() if row.startswith("| ") for cell in row.strip("| ").split(" | ")]
    found = beats_of(given)
    starts = [at for at in (found.at[k] for k in found.bars)
              if round(beats[1] * 1000) <= at < round(snap_to_beats(given.segments, beats)[-1].end * 1000)]
    assert len(starts) == len(chart)


def test_with_no_downbeat_heard_a_bar_is_four_beats():
    found = beats_of(heard((1.0, "G"), (3.0, "D"), beats=even(17), downbeats=[]))
    assert {b - a for a, b in itertools.pairwise(found.bars[1:])} == {4}
    assert 2 in found.bars and 6 in found.bars  # where the chords change


@pytest.mark.parametrize("times", [[], [1.0]])
def test_fewer_than_two_beats_are_none_to_follow(times):
    assert beats_of(Heard([ChordSegment(0.0, 4.0, "G")], times, [], 4.0)) is None


@pytest.mark.parametrize("bad", [math.nan, math.inf, 1e9])
def test_a_hearing_of_times_no_recording_has_is_none(bad):
    assert beats_of(Heard([ChordSegment(0.0, bad, "G")], even(8), [], 4.0)) is None
    assert beats_of(Heard([ChordSegment(0.0, 4.0, "G")], [*even(8), bad], [], 4.0)) is None
    assert beats_of(Heard([ChordSegment(0.0, 4.0, "G")], even(8), [bad], 4.0)) is None


def test_beats_closer_than_music_has_are_none():
    assert beats_of(Heard([ChordSegment(0.0, 3000.0, "G")], [0.0, 0.001, 0.002], [], 3000.0)) is None


def test_a_chord_sounds_from_its_beat_and_a_rest_is_one():
    given = Heard([ChordSegment(0.1, 1.9, "G"), ChordSegment(2.0, 3.0, "N"), ChordSegment(3.1, 4.0, "D")],
                  even(9), [0.0, 2.0], 4.0)
    assert beats_of(given).chords == ((0, "G"), (4, None), (6, "D"), (8, None))


def test_beats_heard_with_no_chord_are_followed_all_the_same():
    found = beats_of(Heard([ChordSegment(0.0, 4.0, "N")], even(9), [0.0, 2.0], 4.0))
    assert found.at == tuple(range(0, 4001, 500)) and found.chords == ()


# --- the chords, as the sheet names them ----------------------------------------------------------------------------


def chords(cho: str, *names: str, auto: bool = False) -> list:
    """What the page gets for ``names`` heard, a bar each, on a sheet ``cho``: (its chord by its name as written, or
    the root and suffix it is given)."""
    beats = even(4 * len(names) + 1)
    given = heard(*[(2.0 * k, name) for k, name in enumerate(names)], beats=beats, downbeats=beats[::4])
    sheet = parse_sheet(HEAD + cho)
    out = []
    for _, chord in following(drawn(cho), given, auto=auto)["chords"][:-1]:
        out.append(sheet.chords[chord] if isinstance(chord, int) else chord and tuple(chord))
    return out


def test_a_chord_heard_is_the_sheets_own_where_the_sheet_writes_it():
    assert chords("[G]la [Em7]la [C]la [D/F#]la\n", "G", "Em7", "C", "D") == ["G", "Em7", "C", "D/F#"]


def test_a_chord_is_called_what_the_sheet_calls_its_root_and_third():
    assert chords("[G]la [Am]la [C]la [D7]la\n", "Gmaj7", "Am7", "C", "D") == ["G", "Am", "C", "D7"]
    assert chords("[A7]la [A]la\n", "Amaj7") == ["A"]  # the triad before another seventh


def test_a_chord_the_sheet_never_writes_is_named_as_heard():
    assert chords("[G]la [Am]la\n", "G", "A", "Bbsus4", "Am") == ["G", (9, ""), (10, "sus4"), "Am"]


def test_a_chord_with_no_third_is_the_sheets_only_where_that_is_one_chord():
    assert chords("[D]la [G]la\n", "Dsus4", "G") == ["D", "G"]
    assert chords("[D]la [Dm]la\n", "Dsus4") == [(2, "sus4")]


def test_a_chord_heard_on_under_another_name_is_one_chord():
    assert chords("[Am]la [G]la\n", "Am", "Am7", "G") == ["Am", "G"]


def test_a_capo_or_a_guitar_tuned_down_is_taken_off_the_chords_heard():
    shapes = "[G]la [Em]la [C]la [D]la\n"
    assert chords("{capo: 2}\n" + shapes, "A", "F#m", "D", "E") == ["G", "Em", "C", "D"]
    assert chords(shapes, "F#", "D#m", "B", "C#") == ["G", "Em", "C", "D"]  # a semitone down, the sheet not saying so
    assert chords(shapes, "A", "F#m", "D", "E") == ["G", "Em", "C", "D"]  # played two frets up from it


def test_the_capo_holds_unless_another_offset_is_clearly_the_recordings():
    page = drawn("{capo: 2}\n[G]la [Em]la [C]la [D]la\n")
    beats = even(4 * 5 + 1)
    names = ["A", "F#m", "D", "C", "F"]  # three of five by the capo; by no capo two
    given = beats_of(heard(*[(2.0 * k, n) for k, n in enumerate(names)], beats=beats, downbeats=beats[::4]))
    assert offset(given, page) == 2
    assert offset(given, drawn("la la la\n{capo: 4}\n")) == 4  # a sheet with no chord to compare


def test_two_chords_move_a_sheet_only_where_nothing_fits_as_it_is_written():
    assert chords("[Em]la [A]la\n", "D#m", "G#", "D#m") == ["Em", "A", "Em"]
    # C, G and D heard over a sheet that writes G and D: a fifth lower they would fit better, and be wrong
    assert chords("[G]la [D]la\n", "C", "C", "G", "D", "G") == [(0, ""), "G", "D", "G"]


def test_an_auto_sheets_chords_are_at_the_recordings_own_pitch():
    assert chords("[C]la [G]la\n", "D", "A", auto=True) == [(2, ""), (9, "")]


# --- the lines ------------------------------------------------------------------------------------------------------

VERSE = ["Morning comes over the harbour", "Paper boats drift on the water", "Nobody counts the hours",
         "Lanterns are swaying slowly"]
CHORUS = ["Sing it back to me", "Over the hills and home", "Carry the river away"]
SECOND = ["Winter was white on the roof", "Somebody left the light burning", "Bread for the birds in the garden"]
WRITTEN = "\n".join([*VERSE, "", *CHORUS, "", *SECOND]) + "\n"


def sung(*texts: str, start: float = 10.0, gap: float = 4.0) -> list[tuple[float, str]]:
    return [(start + gap * k, text) for k, text in enumerate(texts)]


def test_the_lines_are_the_pages_moved_to_the_recordings_clock():
    timed = sung(*VERSE, *CHORUS, *SECOND)
    found = drawn(WRITTEN, timed=timed)
    assert lines_of(found, timed, 0.0) == [[ms, n] for ms, n in found.sung]
    assert lines_of(found, timed, -1.5) == [[ms - 1500, n] for ms, n in found.sung]
    assert [n for _, n in lines_of(found, timed, 0.0)] == list(range(10))


def test_a_chorus_written_once_lights_each_time_it_is_sung():
    timed = sung(*VERSE, *CHORUS, *SECOND, "", *CHORUS, "Something else again", *CHORUS[1:])
    found = drawn(WRITTEN, timed=timed)
    assert [n for _, n in found.sung][10:] == [None] * 7  # the page's own match reads the sheet once, top to bottom
    assert [n for _, n in lines_of(found, timed, 0.0)] == [*range(10), None, 4, 5, 6, None, 5, 6]


def test_a_chorus_written_twice_lights_the_nearer_one():
    cho = "\n".join([*CHORUS, "", *VERSE, "", *CHORUS]) + "\n"
    timed = sung(*CHORUS, *VERSE, *CHORUS, *CHORUS)
    found = drawn(cho, timed=timed)
    assert [n for _, n in lines_of(found, timed, 0.0)] == [*range(10), 7, 8, 9]


def test_one_line_come_back_alone_lights_nothing():
    timed = sung(*VERSE, *CHORUS, *SECOND, "Something new", CHORUS[0], "And something newer")
    found = drawn(WRITTEN, timed=timed)
    assert [n for _, n in lines_of(found, timed, 0.0)][10:] == [None] * 3


def test_a_page_with_no_line_sung_or_lyrics_of_another_recording_have_none():
    timed = sung(*VERSE, *CHORUS, *SECOND)
    assert lines_of(drawn(WRITTEN), timed, 0.0) is None
    assert lines_of(drawn(WRITTEN, timed=timed), timed, None) is None


# --- the chords of a line sung ----------------------------------------------------------------------------------------


def marks(cho: str, names: str, *, at: float = 8.0, until: float = 16.0, pickup: float = 0.0) -> list:
    """The marks of a sheet whose first line ``cho`` is sung from ``at`` to ``until``, over ``names`` heard, a chord a
    bar of two seconds ("G - Em C": the bar it goes on for as "-", a rest "."): (its beat, its chords lit)."""
    heard_names = names.split()
    beats = even(4 * len(heard_names) + 1)
    segments, k = [], 0
    while k < len(heard_names):
        to = k + 1
        while to < len(heard_names) and heard_names[to] == "-":
            to += 1
        segments.append(ChordSegment(2.0 * k, 2.0 * to, "N" if heard_names[k] == "." else heard_names[k]))
        k = to
    text = cho + "\n" + "\n".join(VERSE) + "\n"
    words = page._drawn_lines(parse_sheet(HEAD + text))
    timed = [(at + pickup, words[0]), *[(until + k, line) for k, line in enumerate(VERSE)]]
    found = drawn(text, timed=timed)
    assert found.sung[0] == (round((at + pickup) * 1000), 0)
    given = Heard(segments, beats, beats[::4], beats[-1])
    return [(beat, lit) for beat, line, lit in following(found, given, timed=timed, shift=0.0)["marks"] if line == 0]


def test_a_lines_chords_light_as_they_are_heard():
    assert marks("[G]Down by the [D]river I [Em]laid it [C]down", "C - - - G D Em C G") == [
        (16, [0]), (20, [1]), (24, [2]), (28, [3])]


def test_the_chord_ringing_on_into_a_line_is_written_there_or_not():
    ringing = "C - - G - D Em C G"  # G from the bar before the line
    assert marks("[G]Down by the [D]river I [Em]laid it [C]down", ringing) == [
        (16, [0]), (20, [1]), (24, [2]), (28, [3])]
    assert marks("Down by the [D]river I [Em]laid it [C]down", ringing) == [(20, [0]), (24, [1]), (28, [2])]


def test_a_line_begun_a_little_before_its_first_chord_or_after_it_still_lights_it():
    line = "[G]Down by the [D]river I [Em]laid it [C]down"
    heard_chords = "C - - - G D Em C G"
    assert marks(line, heard_chords, pickup=0.2) == marks(line, heard_chords)
    assert marks(line, heard_chords, pickup=-0.8) == marks(line, heard_chords)  # sung into the bar


def test_a_chord_heard_with_its_seventh_is_the_one_written_without():
    assert marks("[Am]Down by the [D]river", "C - - - Am7 - Dsus4 D G") == [(16, [0]), (24, [1])]


def test_one_chord_heard_and_written_twice_lights_both():
    assert marks("[G]Down by [G]the [D]river", "C - - - G - D - G") == [(16, [0, 1]), (24, [2])]


def test_no_chord_sounding_lights_none():
    assert marks("[G]Down by the [D]river", "C - - - G . D - G") == [(16, [0]), (20, []), (24, [1])]


@pytest.mark.parametrize("line", [
    "[G]Down by the [C]river",  # another chord
    "[G]Down by the [D]river I [Em]laid it down",  # one more written
    "[D]Down by the [G]river",  # in another order
    "Down by the river",  # none written
])
def test_a_line_whose_chords_are_not_the_ones_heard_lights_none(line):
    assert marks(line, "Em - - - G - D - G") == []


def test_a_chord_heard_that_the_line_leaves_out_lights_none():
    assert marks("[G]Down by the [D]river", "C - - - G Em D - G") == []


def lit_of(cho: str, timed: list, names: str) -> list:
    """The marks of the sheet ``cho`` sung at ``timed`` over ``names``, a chord a bar of two seconds."""
    beats = even(4 * len(names.split()) + 1)
    given = heard(*[(2.0 * k, n) for k, n in enumerate(names.split())], beats=beats, downbeats=beats[::4])
    return following(drawn(cho, timed=timed), given, timed=timed, shift=0.0)["marks"]


SUNG_LATE = "[G]Down by the river I [D]laid it\n[Em]All of my money and [C]then\n[G]Nobody counted the [D]hours\n" \
    "[Em]Lanterns were swaying [C]slowly\n"
LATE = ["Down by the river I laid it", "All of my money and then", "Nobody counted the hours",
        "Lanterns were swaying slowly"]


def test_a_line_sung_after_its_first_chord_has_that_chord_lit_from_where_it_sounds():
    late = [(4.0 * k + 0.8, text) for k, text in enumerate(LATE)]  # each between the second beat of its bar and the third
    assert lit_of(SUNG_LATE, late, "G D Em C G D Em C") == [
        [2, 0, [0]], [4, 0, [1]], [8, 1, [0]], [12, 1, [1]], [16, 2, [0]], [20, 2, [1]], [24, 3, [0]], [28, 3, [1]],
        [32, 3, []]]


def test_the_music_after_a_verses_last_line_lights_nothing_and_leaves_that_line_its_chords():
    names = "G D Em C G D Em C" + " G Am F C" * 2 + " G D Em C G D Em C"
    verses = [(4.0 * k + at, text) for at in (0.0, 32.0) for k, text in enumerate(LATE)]
    found = lit_of(SUNG_LATE, verses, names)
    assert found[:9] == [[4 * k, k // 2, [k % 2]] for k in range(8)] + [[32, None, []]]
    assert found[9:] == [[64 + 4 * k, k // 2, [k % 2]] for k in range(8)] + [[96, 3, []]]


def test_a_chord_held_open_is_the_chord_beside_it():
    assert marks("[D]Down by [Dsus4]the [D]river", "Em - - - D - - - G") == [(16, [0, 1, 2])]
    assert marks("[D]Down by [Dsus4]the [Dm]river", "Em - - - D - Dm - G") == [(16, [0, 1]), (24, [2])]


def test_a_line_sung_again_lights_its_chords_again():
    cho = "[G]Sing it back to [D]me\n[C]Over the hills and [G]home\n" + "\n".join(VERSE) + "\n"
    names = ["G", "D", "C", "G", "Em", "Em", "Em", "Em", "G", "D", "C", "G"]
    beats = even(4 * len(names) + 1)
    given = heard(*[(2.0 * k, n) for k, n in enumerate(names)], beats=beats, downbeats=beats[::4])
    timed = [(0.0, "Sing it back to me"), (4.0, "Over the hills and home"), *[(8.0 + 2 * k, v) for k, v in
             enumerate(VERSE)], (16.0, "Sing it back to me"), (20.0, "Over the hills and home")]
    found = following(drawn(cho, timed=timed), given, timed=timed, shift=0.0)
    lit = [(beat, line, at) for beat, line, at in found["marks"] if at]
    assert lit == [(0, 0, [0]), (4, 0, [1]), (8, 1, [0]), (12, 1, [1]),
                   (32, 0, [0]), (36, 0, [1]), (40, 1, [0]), (44, 1, [1])]


# --- the whole --------------------------------------------------------------------------------------------------------


def test_a_chart_is_followed_by_the_bars_it_was_laid_out_in():
    beats = [0.0]
    for k in range(32):
        beats.append(round(beats[-1] + [0.5, 0.57, 0.45][k % 3], 3))
    down = [beats[k] for k in (0, 4, 8, 10, 14, 18, 22, 26, 30)]
    given = heard((0.0, "G"), (beats[8], "D"), (beats[18], "Em"), beats=beats, downbeats=down)
    cho = auto_cho(build_sheet(given.segments, title="x", artist="y", beats=beats, downbeats=down))
    found = drawn_of(build_viewer(cho, heard=given).encode())
    got = following(found, given, timed=(), shift=0.0, auto=True)
    starts = {got["beats"][k] for k in got["bars"]}
    timed = [ms for ms, n in got["lines"] if n is not None]
    assert timed and all(found.lines[n].bars for _, n in got["lines"] if n is not None)
    assert set(timed) <= starts and got["marks"] == []


def test_a_charts_bars_begin_on_their_beats_whatever_the_lyrics_were_moved_by():
    beats = [0.0]
    for k in range(40):
        beats.append(round(beats[-1] + [0.503, 0.571, 0.457][k % 3], 3))
    given = heard((0.0, "G"), (beats[8], "D"), beats=beats, downbeats=beats[::4])
    cho = auto_cho(build_sheet(given.segments, title="x", artist="y", beats=beats, downbeats=beats[::4]))
    found = drawn_of(build_viewer(cho, heard=given, shift=1.2345).encode())
    got = following(found, given, shift=1.2345, auto=True)
    assert found.sung and {ms for ms, n in got["lines"] if n is not None} == {got["beats"][k] for k in got["bars"][:-1]}


def test_what_a_page_is_given_is_plain_numbers_and_names():
    timed = sung(*VERSE, *CHORUS, *SECOND, start=0.0, gap=2.0)
    beats = even(41)
    given = heard((0.0, "G"), (4.0, "Bbsus4"), beats=beats, downbeats=beats[::4])
    got = following(drawn("[G]" + WRITTEN, timed=timed), given, timed=timed, shift=0.25)
    assert list(got) == ["beats", "bars", "chords", "lines", "marks"]
    assert got["beats"][:3] == [0, 500, 1000] and got["bars"][:3] == [0, 4, 8]
    assert got["chords"] == [[0, 0], [8, [10, "sus4"]], [40, None]]
    assert got["lines"][0] == [250, 0]
    assert statistics.median(b - a for a, b in itertools.pairwise(got["beats"])) == 500


@pytest.mark.parametrize("end, last", [(4.0, 3500), (3.5, 3500), (5.0, 4500)])
def test_where_the_last_chord_ends_is_no_beat(end, last):
    out = following(drawn("[G]Paper [D]boats\n", timed=[(0.0, "Paper boats")]), heard((0.0, "G"), (2.0, "D"),
                    beats=even(8), downbeats=even(8)[::4], end=end), [(0.0, "Paper boats")], 0.0)
    assert out["beats"][-1] == last  # the last heard, or, the chord held on past it, the last before its end
    named = [*out["bars"], *(beat for beat, *_ in out["chords"]), *(beat for beat, *_ in out["marks"])]
    assert max(named) < len(out["beats"])


def test_with_no_hearing_the_lines_alone_are_followed():
    timed = sung(*VERSE)
    got = following(drawn("\n".join(VERSE) + "\n", timed=timed), None, timed=timed, shift=0.0)
    assert got == {"lines": [[10000 + 4000 * k, k] for k in range(4)]}
    assert following(drawn("[G]la\n"), None) == {"lines": None}
