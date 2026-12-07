"""The song's timed lyrics matched to its sheet's lines (viewer/sung.py), so the page can light the line being sung:
each timed line the sheet line it is sung on, read top to bottom, a chorus the sheet writes once lit the first time
alone; and a song whose lyrics meet too few of its lines gets no highlight at all (build_viewer's data has no
``sung``)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from caracole.autochords.merge import ChordSegment, build_sheet, snap_to_beats
from caracole.autochords.sheet import Heard
from caracole.viewer import build_viewer, page
from caracole.viewer.sheet import parse_sheet
from caracole.viewer.sung import (
    LINE_MATCH,
    MAX_SECONDS,
    MIN_LINES,
    MIN_SHARE,
    chart_lines,
    heard_chords,
    line_key,
    sung_lines,
)

from conftest import subprocess_pythonpath

DRAWN = ["Synthetic morning on the river", "", "Paper boats are drifting slowly", "Nobody counts the hours",
         "Sing it back to me", "Over the hills and home"]


def lrc(*lines: str, start: float = 8.0, gap: float = 4.0) -> list[tuple[float, str]]:
    return [(start + gap * k, text) for k, text in enumerate(lines)]


def data_of(html: str) -> dict:
    found = re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S)
    assert found, "no song data"
    return json.loads(found.group(1))


def test_its_numbers_are_the_ones_the_phone_follows():
    assert (LINE_MATCH, MIN_SHARE, MIN_LINES, MAX_SECONDS) == (80, 0.5, 4, 86400)


def test_a_lines_key_is_its_words_and_a_chinese_lines_its_pinyin():
    assert line_key("Paper Boats, are drifting!") == "paper boats are drifting"
    assert line_key("斑馬，斑馬") == line_key("斑马 斑马") == line_key("斑 马 斑 马") == "ban ma ban ma"
    assert line_key("我们 love you") == "wo men love you"
    assert line_key("") == line_key("  ") == line_key("(…)") == ""


def test_each_timed_line_lights_the_sheet_line_it_is_sung_on():
    assert sung_lines(DRAWN, lrc(*[t for t in DRAWN if t])) == [
        [8000, 0], [12000, 2], [16000, 3], [20000, 4], [24000, 5]]


def test_a_chorus_the_sheet_writes_once_is_lit_the_first_time_alone():
    timed = lrc(DRAWN[0], DRAWN[2], DRAWN[3], DRAWN[4], DRAWN[5], DRAWN[4], DRAWN[5])
    assert [n for _, n in sung_lines(DRAWN, timed)] == [0, 2, 3, 4, 5, None, None]


def test_words_written_a_little_otherwise_still_match_another_line_never():
    timed = lrc(DRAWN[0], "Paper boats are driftin' slowly", "Something else entirely here", DRAWN[3], DRAWN[4])
    assert [n for _, n in sung_lines(DRAWN, timed)] == [0, 2, None, 3, 4]


def test_the_sheet_is_read_top_to_bottom_never_back():
    # A line sung after the ones below it on the sheet is no line of the sheet's: the light never goes back up.
    timed = lrc(DRAWN[0], DRAWN[2], DRAWN[3], DRAWN[4], DRAWN[5], DRAWN[0])
    assert [n for _, n in sung_lines(DRAWN, timed)] == [0, 2, 3, 4, 5, None]


def test_an_instrumental_break_lights_nothing():
    timed = lrc(DRAWN[0], DRAWN[2], "", DRAWN[3], DRAWN[4], DRAWN[5])
    assert sung_lines(DRAWN, timed) == [[8000, 0], [12000, 2], [16000, None], [20000, 3], [24000, 4], [28000, 5]]


def test_too_few_matches_give_no_highlight():
    five = [t for t in DRAWN if t]
    assert sung_lines(DRAWN, lrc(*five[:3], "Other words", "And more of them")) is None  # 3 lines: under MIN_LINES
    assert sung_lines(DRAWN, lrc(*five[:4])) is not None  # 4 of 5: enough
    ten = [*five, "A sixth line of words", "The seventh one here", "Eight is enough now", "Nine lines and counting",
           "Ten makes a long song"]
    assert sung_lines(ten, lrc(*ten[:4])) is None  # 4 of 10: under MIN_SHARE
    assert sung_lines(ten, lrc(*ten[:5])) is not None  # 5 of 10: half
    assert sung_lines(DRAWN, []) is None and sung_lines([], lrc(*five)) is None


def test_traditional_lyrics_meet_a_simplified_sheet():
    drawn = ["斑马 斑马 你不要睡着啦", "再给我看看你受伤的尾巴", "我不想去触碰你伤口的疤", "我只想掀起你的头发",
             "斑马 斑马 你回到了你的家"]
    timed = lrc("斑馬，斑馬，你不要睡著啦", "再給我看看你受傷的尾巴", "我不想去觸碰你傷口的疤", "我只想掀起你的頭髮",
                "斑馬，斑馬，你回到了你的家")
    assert [n for _, n in sung_lines(drawn, timed)] == [0, 1, 2, 3, 4]
    # and the other way round: a Traditional sheet, lyrics in Simplified characters
    assert [n for _, n in sung_lines([t for _, t in timed], lrc(*drawn))] == [0, 1, 2, 3, 4]


def test_chinese_meets_as_its_pinyin_spaced_or_written_with_other_characters():
    # A tabber's spaces between the characters, 妳 for 你, 著 for 着: as characters, fuzz.ratio says 69, 67, 75 and 60
    drawn = ["斑 马 斑 马 你 不 要 睡 着 啦", "你好吗", "你在哪里", "等着你回来", "我爱你"]
    timed = lrc("斑马斑马你不要睡着啦", "妳好嗎", "妳在哪裡", "等著妳回來", "我恨你")
    # ...and a word changed is another line: wo ai ni is no wo hen ni
    assert [n for _, n in sung_lines(drawn, timed)] == [0, 1, 2, 3, None]


def test_a_time_past_a_day_is_left_out():
    five = [t for t in DRAWN if t]
    timed = [(0.0, five[0]), (1.5, five[1]), (2.5, five[2]), (86399.999, five[3]), (86400.0, five[4]),
             (1e300, five[4])]
    assert sung_lines(DRAWN, timed) == [[0, 0], [1500, 2], [2500, 3], [86399999, 4]]


def test_a_time_is_rounded_to_the_millisecond_half_to_even():
    five = [t for t in DRAWN if t]
    timed = [(0.0005, five[0]), (0.0015, five[1]), (0.0025, five[2]), (12.3456, five[3]), (20.0, five[4])]
    assert [ms for ms, _ in sung_lines(DRAWN, timed)] == [round(s * 1000) for s, _ in timed]


SHEET = (
    "{title: Synthetic River}\n{artist: The Placeholders}\n"
    "A note before the song, by its tabber\n\n"  # the notes before the song: none of the drawn lines
    "{comment: Intro}\n[G] [D] [Em] [C]\n\n"  # a line of chords alone: a drawn line with no words
    "{comment: Verse}\n[G]Synthetic morning [D]on the river\n[Em]Paper boats are [C]drifting slowly\n\n"
    "{comment: Chorus}\n[C]Nobody counts the [G]hours\n[D]Sing it back to [Em]me\n[C]Over the hills and [G]home\n"
)


def test_build_viewer_puts_the_sung_lines_in_its_data_by_the_lines_pinyin_reads():
    drawn = page._drawn_lines(parse_sheet(SHEET))
    assert drawn[0] == "" and "A note before the song, by its tabber" not in drawn
    timed = lrc("Synthetic morning on the river", "Paper boats are drifting slowly", "Nobody counts the hours",
                "Sing it back to me", "Over the hills and home")
    data = data_of(build_viewer(SHEET, timed=timed, guitar=("guitar-1.gp5",)))
    assert data["sung"] == sung_lines(drawn, timed) == [[8000, 1], [12000, 2], [16000, 3], [20000, 4], [24000, 5]]
    assert list(data)[-2:] == ["guitarDownload", "sung"]  # the last member build_viewer adds
    assert "sung" not in data_of(build_viewer(SHEET))
    assert "sung" not in data_of(build_viewer(SHEET, timed=timed[:3]))  # too few lines


@pytest.mark.slow
def test_rapidfuzz_is_loaded_only_for_a_page_with_timed_lyrics_and_pypinyin_only_for_chinese():
    code = (
        "import sys; import caracole.cli; from caracole.viewer import build_viewer\n"
        "cho = '{title: T}\\n' + ''.join(f'[C]Line number {n} of words\\n' for n in range(5))\n"
        "print('\"sung\":[' in build_viewer(cho), 'rapidfuzz' in sys.modules, 'pypinyin' in sys.modules)\n"
        "timed = [(4.0 * n, f'Line number {n} of words') for n in range(5)]\n"
        "print('\"sung\":[' in build_viewer(cho, timed=timed), 'rapidfuzz' in sys.modules,"
        " 'pypinyin' in sys.modules)\n"
    )
    src = Path(__file__).resolve().parents[1] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={"PYTHONPATH": subprocess_pythonpath(src)})
    assert out.stdout.split() == ["False", "False", "False", "True", "True", "False"]


# --- the chords heard (an auto sheet's): played along with the song -------------------------------------------------

WRITTEN = ["G", "D", "Em", "C"]


def seg(start: float, end: float, label: str) -> ChordSegment:
    return ChordSegment(start, end, label)


def test_each_chord_heard_is_its_time_and_the_written_chord_it_is():
    found = heard_chords(WRITTEN, [seg(0.5, 2.5, "G"), seg(2.5, 4.5, "D"), seg(4.5, 6.0, "Em")])
    assert found == [[500, 0], [2500, 1], [4500, 2], [6000, None]]  # the last chord's end, none sounding after


def test_a_gap_between_two_chords_is_a_rest_and_a_chord_the_sheet_never_writes_is_none():
    found = heard_chords(WRITTEN, [seg(1.0, 2.0, "G"), seg(3.0, 4.0, "F#m7"), seg(4.0, 5.0, "C")])
    assert found == [[1000, 0], [2000, None], [3000, None], [4000, 3], [5000, None]]


def test_the_times_are_the_lyrics_clock_the_audio_less_the_shift_rounded_half_to_even():
    found = heard_chords(WRITTEN, [seg(1.0, 2.0, "G"), seg(2.0, 3.0005, "D")], shift=1.5)
    assert found == [[-500, 0], [500, 1], [round((3.0005 - 1.5) * 1000), None]]


def test_nothing_heard_or_nothing_a_day_holds_is_no_member():
    assert heard_chords(WRITTEN, []) is None
    assert heard_chords(WRITTEN, [seg(0.0, MAX_SECONDS, "G")]) is None
    assert heard_chords(WRITTEN, [seg(float("nan"), 1.0, "G"), seg(1.0, 2.0, "D")]) == [[1000, 1], [2000, None]]
    assert heard_chords(WRITTEN, [seg(1.0, 1.0002, "G"), seg(2.0, 1.0, "D")]) is None  # no length a millisecond holds


def test_chords_out_of_order_never_go_back():
    found = heard_chords(WRITTEN, [seg(0.0, 2.0, "G"), seg(1.0, 3.0, "D"), seg(2.5, 2.9, "Em")])
    assert found == [[0, 0], [2000, 1], [3000, None]]


AUTO = ("{title: Synthetic River}\n{artist: The Placeholders}\n{comment: auto-generated, unverified}\n"
        "{comment: Verse}\n[G]Synthetic morning [D]on the river\n[Em]Paper boats are [C]drifting slowly\n"
        "Nobody counts the hours\nSing it back to me\n")


def test_build_viewer_puts_the_chords_heard_snapped_to_the_beats_before_the_sung_lines():
    beats = [0.5 * n for n in range(1, 17)]
    heard = Heard([seg(0.47, 2.03, "G"), seg(2.03, 3.98, "D"), seg(3.98, 5.0, "N"), seg(5.0, 7.02, "Em")], beats,
                  beats[::4], 8.0)
    data = data_of(build_viewer(AUTO, heard=heard, shift=0.25, guitar=("guitar-1.gp5",),
                                timed=lrc("Synthetic morning on the river", "Paper boats are drifting slowly",
                                          "Nobody counts the hours", "Sing it back to me", start=1.0)))
    snapped = snap_to_beats(heard.segments, heard.beats)
    assert data["heard"] == heard_chords(parse_sheet(AUTO).chords, snapped, 0.25)
    assert data["heard"] == [[250, 0], [1750, 1], [3750, None], [4750, 2], [6750, None]]
    assert list(data)[-3:] == ["guitarDownload", "heard", "sung"]
    assert "heard" not in data_of(build_viewer(AUTO))
    assert "heard" not in data_of(build_viewer(AUTO, heard=Heard([], [], [], None)))


# --- an auto sheet's chart rows, timed bar by bar --------------------------------------------------------------------


def bars_of(start: float, n: int, length: float = 2.0) -> list[tuple[float, float]]:
    return [(start + length * k, start + length * (k + 1)) for k in range(n)]


def test_each_bar_of_a_chart_row_is_an_entry_of_its_line_and_a_row_played_three_times_each_of_its_bars():
    found = chart_lines(None, [(0, bars_of(0.0, 12)), (2, bars_of(24.0, 2))], whole=True)
    assert found == [*([2000 * k, 0] for k in range(12)), [24000, 2], [26000, 2], [28000, None]]


def test_the_bars_are_on_the_lyrics_clock_and_lyrics_lines_keep_their_place():
    sung = [[0, None], [4000, 1], [8000, 3]]
    found = chart_lines(sung, [(2, bars_of(5.5, 2, 1.0))], shift=1.5)
    # a tie: the bar after the line; a rest of more than a bar after the row: its end
    assert found == [[0, None], [4000, 1], [4000, 2], [5000, 2], [6000, None], [8000, 3]]


def test_a_break_inside_a_bar_is_dropped_never_a_line_sung():
    sung = [[1000, 0], [4500, None], [6000, None], [8000, 3]]
    found = chart_lines(sung, [(2, bars_of(4.0, 2))])
    assert found == [[1000, 0], [4000, 2], [6000, 2], [8000, 3]]


def test_a_whole_chart_over_plain_lyrics_lights_its_rows_alone():
    found = chart_lines([[1000, 4], [5000, 5]], [(0, bars_of(0.0, 4))], whole=True)
    assert found == [[0, 0], [2000, 0], [4000, 0], [6000, 0], [8000, None]]


def test_the_song_ends_after_a_rows_last_bar_only_where_nothing_starts_within_a_bar():
    found = chart_lines([[9000, 3]], [(0, bars_of(0.0, 2)), (2, bars_of(10.0, 1))])
    assert found == [[0, 0], [2000, 0], [4000, None], [9000, 3], [10000, 2], [12000, None]]
    assert chart_lines([[5000, 3]], [(0, bars_of(0.0, 2))]) == [[0, 0], [2000, 0], [5000, 3]]
    assert chart_lines([[1000, 1]], []) == [[1000, 1]]
    assert chart_lines(None, []) is None
    assert chart_lines(None, [(0, [(float("nan"), 1.0), (2.0, 2.0)])]) is None


def auto_cho(sheet: str) -> str:
    """An auto sheet's text as render.py makes its ChordPro (``_auto_sheet``, ``_sheet_cho``): no head lines."""
    from caracole.render import _chordpro_text

    return _chordpro_text("\n".join(sheet.splitlines()[2:]), title="Blow", artist="The Placeholders", auto=True)


PROGRESSION = ["G", "D", "Em", "C"]


def chart_hearing(n: int = 12) -> Heard:
    beats = [0.5 * k for k in range(4 * n + 9)]
    segs = [seg(2.0 * k, 2.0 * (k + 1), PROGRESSION[k % 4]) for k in range(n)] + [seg(2.0 * n, 2.0 * n + 2, "A")]
    return Heard(segs, beats, beats[::4], 2.0 * n + 2)


def test_a_chart_only_auto_sheet_times_its_rows_bar_by_bar():
    heard = chart_hearing()
    cho = auto_cho(build_sheet(heard.segments, title="Blow", artist="The Placeholders", beats=heard.beats,
                               downbeats=heard.downbeats))
    data = data_of(build_viewer(cho, heard=heard))
    assert page._drawn_lines(parse_sheet(cho)) == ["", ""]
    assert data["sung"] == [*([2000 * k, 0] for k in range(12)), [24000, 1], [26000, None]]
    assert list(data)[-2:] == ["heard", "sung"]


def test_a_row_written_otherwise_than_the_hearing_lays_it_out_times_nothing():
    heard = chart_hearing()
    cho = auto_cho(build_sheet(heard.segments, title="Blow", artist="The Placeholders", beats=heard.beats,
                               downbeats=heard.downbeats))
    edited = cho.replace("[*x3]", "[*x2]")
    assert edited != cho
    assert "sung" not in data_of(build_viewer(edited, heard=heard))
    assert "sung" not in data_of(build_viewer(cho))  # nothing heard


def test_a_sheet_over_timed_lyrics_shifted_times_its_gaps_on_the_lyrics_clock_beside_its_lines():
    words = ["Walking down the river road", "Singing to the morning light", "Paper boats are drifting by",
             "Nobody counts the hours", "Over the hills and home", "Sing it back to me"]
    shift = 1.5
    laid = [(8.0 + 4 * k, text) for k, text in enumerate(words[:3])] + \
           [(32.0 + 4 * k, text) for k, text in enumerate(words[3:])]
    synced = "".join(f"[00:{t:05.2f}]{text}\n" for t, text in laid)
    beats = [0.5 * k for k in range(105)]
    segs = [seg(2.0 * k, 2.0 * (k + 1), PROGRESSION[k % 4]) for k in range(26)]
    heard = Heard(segs, beats, beats[::4], 52.0)
    sheet = build_sheet(segs, title="Blow", artist="The Placeholders", synced=synced, beats=beats,
                        downbeats=beats[::4])
    assert "[Intro]" in sheet and "[Instrumental]" in sheet and "[Outro]" in sheet
    cho = auto_cho(sheet)
    timed = [(t - shift, text) for t, text in laid]  # the song's lyrics, which the sheet was laid over shifted
    data = data_of(build_viewer(cho, heard=heard, shift=shift, timed=timed))
    drawn = page._drawn_lines(parse_sheet(cho))
    sung = data["sung"]
    assert [e for e in sung if e[1] is not None and drawn[e[1]]] == sung_lines(drawn, timed)
    chart = [e for e in sung if e[1] is not None and not drawn[e[1]]]
    assert chart[0] == [-1500, chart[0][1]]  # the intro's first bar, before the lyrics' clock starts
    assert all(b[0] - a[0] in (2000, 0) or b[1] != a[1] for a, b in zip(chart, chart[1:]))
    assert sung == sorted(sung, key=lambda e: e[0])
    assert sung[-1][1] is None  # the outro's end, the song's


def test_a_whole_chart_over_plain_lyrics_with_timed_lyrics_lights_its_rows_alone():
    heard = chart_hearing()
    plain = "\n".join(DRAWN)
    cho = auto_cho(build_sheet(heard.segments, title="Blow", artist="The Placeholders", plain=plain,
                               beats=heard.beats, downbeats=heard.downbeats))
    data = data_of(build_viewer(cho, heard=heard, timed=lrc(*[line for line in DRAWN if line], start=1.0)))
    assert data["sung"] == [*([2000 * k, 0] for k in range(12)), [24000, 1], [26000, None]]


def test_a_hearing_with_a_time_no_model_gives_times_no_row():
    heard = chart_hearing()
    cho = auto_cho(build_sheet(heard.segments, title="Blow", artist="The Placeholders", beats=heard.beats,
                               downbeats=heard.downbeats))
    for odd in (Heard([*heard.segments, seg(float("nan"), 30.0, "G")], heard.beats, heard.downbeats, None),
                Heard(heard.segments, [*heard.beats, float("nan")], heard.downbeats, None)):
        assert page.chart_timing(parse_sheet(cho), odd, 0.0, ()) is None
        assert "sung" not in data_of(build_viewer(cho, heard=odd))
    infinite = Heard(heard.segments, heard.beats, [*heard.downbeats, float("inf")], None)
    assert page.chart_timing(parse_sheet(cho), infinite, 0.0, ()) is None
