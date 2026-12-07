"""The pure half of auto-chords: snapping, LRC parsing and sheet layout."""

import unicodedata

from caracole.autochords import merge
from caracole.autochords.merge import (
    ChordSegment,
    LrcLine,
    ChartRow,
    build_sheet,
    chart_rows,
    parse_lrc,
    parse_lrc_words,
    snap_to_beats,
    youtube_credit,
)
from caracole.chordpro import merge_chord_line, to_chordpro

# 120 BPM: a beat every 0.5 s, so a 4/4 bar lasts 2 s.
BEATS = [i * 0.5 for i in range(121)]


def seg(start: float, end: float, label: str) -> ChordSegment:
    return ChordSegment(start, end, label)


def test_snap_moves_changes_to_nearest_beat():
    segs = [seg(0.1, 2.1, "C"), seg(2.1, 3.9, "G"), seg(3.9, 6.2, "Am")]
    assert snap_to_beats(segs, BEATS) == [
        seg(0.0, 2.0, "C"),
        seg(2.0, 4.0, "G"),
        seg(4.0, 6.0, "Am"),
    ]


def test_snap_drops_no_chord_and_blips_then_merges_repeats():
    segs = [
        seg(0.0, 0.9, "N"),
        seg(0.9, 3.0, "C"),
        seg(3.0, 3.2, "F"),  # shorter than a beat: both ends land on 3.0
        seg(3.2, 5.0, "C"),
        seg(5.0, 7.0, "N"),
        seg(7.0, 9.0, "G"),
    ]
    assert snap_to_beats(segs, BEATS) == [seg(1.0, 5.0, "C"), seg(7.0, 9.0, "G")]


def test_snap_keeps_a_chord_that_returns_after_a_long_no_chord():
    segs = [seg(0.0, 2.0, "C"), seg(2.0, 4.0, "N"), seg(4.0, 6.0, "C")]
    assert snap_to_beats(segs, BEATS) == [seg(0.0, 2.0, "C"), seg(4.0, 6.0, "C")]


def test_snap_fills_gaps_in_the_detected_beats():
    beats = [0.0, 0.5, 1.0, 1.5, 2.0, 6.0, 6.5, 7.0]  # nothing detected from 2 s to 6 s
    segs = [seg(0.0, 3.9, "C"), seg(3.9, 7.0, "G")]
    assert snap_to_beats(segs, beats) == [seg(0.0, 4.0, "C"), seg(4.0, 7.0, "G")]


def test_snap_extends_the_grid_past_the_last_beat():
    beats = [0.0, 0.5, 1.0, 1.5, 2.0]
    segs = [seg(0.0, 2.9, "C"), seg(2.9, 4.1, "G")]
    assert snap_to_beats(segs, beats) == [seg(0.0, 3.0, "C"), seg(3.0, 4.0, "G")]


def test_snap_tolerates_a_beat_detected_twice():
    beats = [0.0, 0.5, 0.56, 1.0, 1.5, 2.0]
    segs = [seg(0.0, 1.0, "C"), seg(1.0, 2.0, "G")]
    assert snap_to_beats(segs, beats) == [seg(0.0, 1.0, "C"), seg(1.0, 2.0, "G")]


def test_snap_without_beats_only_cleans():
    segs = [seg(0.0, 1.3, "N"), seg(1.3, 2.7, "C"), seg(2.7, 4.1, "C"), seg(4.1, 5.0, "G")]
    assert snap_to_beats(segs, []) == [seg(1.3, 4.1, "C"), seg(4.1, 5.0, "G")]


def test_parse_lrc():
    text = (
        "\ufeff[ar:Nobody]\n"
        "[ti:River Road]\n"
        "[length: 03:12]\n"
        "[offset:+500]\n"
        "[00:12.50]First line\n"
        "[00:10][01:02.250]Repeated line\n"
        "[00:15.00]\n"
        "[00:16.00] <00:16.20>Word <00:16.80>sync\n"
        "a line with no stamp\n"
    )
    assert parse_lrc(text) == [
        (9.5, "Repeated line"),
        (12.0, "First line"),
        (14.5, ""),
        (15.5, "Word sync"),
        (61.75, "Repeated line"),
    ]


def test_parse_lrc_negative_offset_and_colon_fractions():
    assert parse_lrc("[offset:-250]\n[00:01:50]One\n[1:05]Two\n") == [(1.75, "One"), (65.25, "Two")]


def test_parse_lrc_words_keeps_when_each_word_starts():
    # Enhanced LRC: a stamp before each word, the last one where the line's last word ends.
    text = (
        "[offset:+500]\n"
        "[00:12.00]<00:12.00>Walking <00:12.60>down  <00:13.20>the <00:13.50>river <00:14.40>road <00:15.80>\n"
        "[00:16.00] <00:16.00> Hel<00:16.40>lo <00:17.00>world\n"
        "[00:18.00]\n"
        "[00:19.00]A line with no word stamps\n"
    )
    assert parse_lrc_words(text) == [
        LrcLine(
            11.5,
            "Walking down the river road",
            ((11.5, 0), (12.1, 8), (12.7, 13), (13.0, 17), (13.9, 23)),
        ),
        # A stamp inside a word times a syllable: "lo" starts at column 3.
        LrcLine(15.5, "Hello world", ((15.5, 0), (15.9, 3), (16.5, 6))),
        LrcLine(17.5, "", None),
        LrcLine(18.5, "A line with no word stamps", None),
    ]


def test_parse_lrc_words_reads_the_lines_parse_lrc_reads():
    text = (
        "﻿[ar:Nobody]\n"
        "[offset:+500]\n"
        "[00:12.50]First line\n"
        "[00:10][01:02.250]<00:10.00>Repeated <00:10.50>line\n"
        "[00:15.00]<00:15.00>\n"
        "[00:16.00] <00:16.20>Word<00:16.50> <00:16.80>sync <3 <00:17:20>again\n"
        "[00:20.00]\t<00:20.00>宋<00:20.30>冬<00:20.60>野  \n"
        "a line with no stamp\n"
    )
    lines = parse_lrc_words(text)
    assert [(line.time, line.text) for line in lines] == parse_lrc(text)
    words = {(line.time, line.text): line.words for line in lines}
    # A line stamped twice keeps the word stamps as written, for both of its times.
    assert words[(9.5, "Repeated line")] == words[(61.75, "Repeated line")] == ((9.5, 0), (10.0, 9))
    assert words[(14.5, "")] is None
    assert words[(15.5, "Word sync <3 again")] == ((15.7, 0), (16.3, 5), (16.7, 13))
    assert words[(19.5, "宋冬野")] == ((19.5, 0), (19.8, 1), (20.1, 2))


def test_build_sheet_places_chords_over_lyric_lines():
    synced = (
        "[00:08.00]Walking down the river road\n"
        "[00:12.00]Singing to the morning light\n"
        "[00:16.00]Nothing left to say\n"
    )
    segs = [
        seg(8.0, 10.0, "G"),
        seg(10.0, 12.0, "D"),
        seg(12.0, 16.0, "Em"),
        seg(16.0, 18.0, "C"),
        seg(18.0, 20.0, "G"),
    ]
    sheet = build_sheet(segs, title="River Road", artist="Nobody", synced=synced, beats=BEATS)
    # D starts halfway through the first line's 4 s: column 27 // 2 = 13, the start of "the".
    # G starts halfway through the last line's: column 19 // 2 = 9, the "e" of "left", so it
    # moves to that word's start, column 8.
    assert sheet == (
        "auto-generated, unverified\n"
        "Nobody - River Road\n"
        "\n"
        "[ch]G[/ch]            [ch]D[/ch]\n"
        "Walking down the river road\n"
        "[ch]Em[/ch]\n"
        "Singing to the morning light\n"
        "[ch]C[/ch]       [ch]G[/ch]\n"
        "Nothing left to say\n"
    )


def words_sheet(segs, synced, **kw) -> str:
    """The sheet of lyrics that time their words, laid out by those timings."""
    return build_sheet(
        segs, title="T", artist="A", synced=synced, synced_words=parse_lrc_words(synced), beats=BEATS, **kw
    )


def test_a_chord_goes_over_the_word_sung_when_it_starts():
    synced = (
        "[00:08.00]<00:08.00>Walking <00:08.50>down <00:09.00>the <00:09.50>river <00:10.00>road\n"
        "[00:12.00]<00:12.00>Singing <00:12.50>to <00:13.00>the <00:13.50>morning <00:14.50>light\n"
    )
    # D comes in with "road", where the linear guess would say column 13; C in the middle of
    # "morning", sung from 13.5 s to 14.5 s, and goes over its start.
    segs = [seg(8.0, 10.0, "G"), seg(10.0, 12.0, "D"), seg(12.0, 14.0, "Em"), seg(14.0, 16.0, "C")]
    assert words_sheet(segs, synced).splitlines()[3:] == [
        "[ch]G[/ch]                      [ch]D[/ch]",
        "Walking down the river road",
        "[ch]Em[/ch]             [ch]C[/ch]",
        "Singing to the morning light",
    ]


def test_a_chord_goes_over_the_word_sung_within_half_a_beat_of_it():
    # The singer comes in late on "river" and early on "road"; "down" and "the" come quick, and C,
    # which starts with "down", goes over it.
    synced = (
        "[00:08.00]<00:08.00>Walking <00:08.50>down <00:08.70>the <00:09.60>river <00:10.30>road\n"
        "[00:12.00]Singing to the morning light\n"
    )
    segs = [seg(8.0, 8.5, "G"), seg(8.5, 9.5, "C"), seg(9.5, 10.5, "D"), seg(10.5, 12.0, "G")]
    assert words_sheet(segs, synced).splitlines()[3:5] == [
        "[ch]G[/ch]       [ch]C[/ch]        [ch]D[/ch]     [ch]G[/ch]",
        "Walking down the river road",
    ]


def test_words_without_a_stamp_go_with_the_word_stamped_before_them():
    synced = "[00:08.00]Oh <00:09.00>baby, <00:10.00>please don't go\n[00:12.00]Singing to the morning light\n"
    segs = [seg(8.0, 9.0, "G"), seg(9.0, 10.0, "D"), seg(10.0, 12.0, "Em")]
    assert words_sheet(segs, synced).splitlines()[3:5] == [
        "[ch]G[/ch]  [ch]D[/ch]     [ch]Em[/ch]",
        "Oh baby, please don't go",
    ]


def test_a_chord_on_a_syllable_goes_on_its_words_first_letter():
    # C comes in on "ful", a syllable of "beautiful": it goes on the "b", never on "day", the
    # word start nearest the syllable. Chinese characters are each a word of their own.
    synced = (
        "[00:08.00]<00:08.00>Oh <00:08.50>beau<00:09.00>ti<00:09.50>ful <00:10.50>day\n"
        "[00:12.00]<00:12.00>第<00:12.50>一<00:13.00>行<00:13.50>歌<00:14.00>词<00:14.50>在<00:15.00>这\n"
    )
    segs = [seg(8.0, 9.5, "G"), seg(9.5, 10.5, "C"), seg(10.5, 12.0, "D"), seg(12.0, 14.0, "Em"),
            seg(14.0, 16.0, "A")]
    assert words_sheet(segs, synced).splitlines()[3:] == [
        "[ch]G[/ch]  [ch]C[/ch]         [ch]D[/ch]",
        "Oh beautiful day",
        "[ch]Em[/ch]      [ch]A[/ch]",  # A over 词, the line's character 4, at column 8
        "第一行歌词在这",
    ]


def test_words_before_the_first_word_stamp_start_with_the_line():
    # "So" has no stamp: it is sung at the line's time, and G goes over it rather than over
    # "here", a fifth of a second later.
    synced = "[00:08.00]So <00:08.20>here we <00:10.00>are\n[00:12.00]Singing to the morning light\n"
    segs = [seg(8.0, 10.0, "G"), seg(10.0, 12.0, "D")]
    assert words_sheet(segs, synced).splitlines()[3:5] == [
        "[ch]G[/ch]          [ch]D[/ch]",
        "So here we are",
    ]


def test_a_line_without_word_stamps_keeps_the_linear_guess():
    stamped = "[00:12.00]<00:12.00>Singing <00:12.50>to <00:13.00>the <00:13.50>morning <00:14.50>light\n"
    synced = "[00:08.00]Walking down the river road\n" + stamped
    segs = [seg(8.0, 10.0, "G"), seg(10.0, 12.0, "D"), seg(12.0, 14.0, "Em"), seg(14.0, 16.0, "C")]
    lines = words_sheet(segs, synced).splitlines()
    # D starts halfway through the first line's 4 s: column 27 // 2 = 13, as with plain LRC.
    assert lines[3:5] == ["[ch]G[/ch]            [ch]D[/ch]", "Walking down the river road"]
    assert lines[5] == "[ch]Em[/ch]             [ch]C[/ch]"


def test_plain_lrc_read_for_its_words_gives_the_same_sheet_byte_for_byte():
    synced = (
        "[00:04.00]Line one of the verse\n"
        "[00:08.00]Line two of the verse\n"
        "[00:11.00]\n"
        "[00:12.00]Line three of the verse\n"
        "[00:16.00]Line four of the verse\n"
        "[00:28.00]Back to singing again\n"
        "[00:32.00]And the very last line\n"
    )
    progression = ["Am", "F", "G", "D", "Em", "C", "G", "D", "Em", "C", "G", "D", "G", "D", "Am", "F"]
    segs = [seg(0.5 + 2.5 * k, 0.5 + 2.5 * (k + 1), name) for k, name in enumerate(progression)]
    plain = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS, downbeats=BEATS[::4])
    assert "[Intro]" in plain and "[Instrumental]" in plain and "[Outro]" in plain
    assert words_sheet(segs, synced, downbeats=BEATS[::4]) == plain


def test_word_stamps_that_cant_be_right_fall_back_to_the_linear_guess():
    plain = "[00:08.00]Walking down the river road\n[00:12.00]Singing to the morning light\n"
    segs = [seg(8.0, 10.0, "G"), seg(10.0, 12.0, "D"), seg(12.0, 14.0, "Em"), seg(14.0, 16.0, "C")]
    expected = build_sheet(segs, title="T", artist="A", synced=plain, beats=BEATS)
    second = "[00:12.00]Singing to the morning light\n"
    for first in (
        # out of order
        "[00:08.00]<00:08.00>Walking <00:09.50>down <00:09.00>the <00:10.00>river road\n",
        # past the next line's start
        "[00:08.00]<00:08.00>Walking down the <00:13.00>river road\n",
        # before the line's own start
        "[00:08.00]<00:02.00>Walking down the <00:10.00>river road\n",
    ):
        assert words_sheet(segs, first + second) == expected, first


def test_a_line_stamped_twice_places_by_its_words_where_they_fit():
    # The chorus's word stamps time its first time; the second time falls back to the linear guess.
    synced = (
        "[00:08.00][00:16.00]<00:08.00>Walking <00:08.50>down <00:09.00>the <00:09.50>river <00:10.00>road\n"
        "[00:12.00]Singing to the morning light\n"
    )
    segs = [seg(8.0, 10.0, "G"), seg(10.0, 12.0, "D"), seg(12.0, 16.0, "Em"), seg(16.0, 18.0, "C"),
            seg(18.0, 20.0, "G")]
    assert words_sheet(segs, synced).splitlines()[3:] == [
        "[ch]G[/ch]                      [ch]D[/ch]",
        "Walking down the river road",
        "[ch]Em[/ch]",
        "Singing to the morning light",
        "[ch]C[/ch]            [ch]G[/ch]",
        "Walking down the river road",
    ]


def test_chords_on_a_short_line_never_touch():
    synced = "[00:08.00]Oh\n[00:12.00]Singing to the morning light\n"
    segs = [seg(8.0, 9.0, "G"), seg(9.0, 10.0, "D"), seg(10.0, 12.0, "Em")]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:5] == ["[ch]G[/ch] [ch]D[/ch] [ch]Em[/ch]", "Oh"]


def test_a_chord_over_a_cjk_line_is_written_at_its_characters_display_column():
    # A chord line's columns are display columns, as a monospace font shows them and the ChordPro converter
    # reads them: a Chinese character is two wide. D comes in halfway through the line's 4 s, on its character
    # 4, 词, whose column is 8, and the converted line has it before 词.
    synced = "[00:08.00]第一行歌词在这里\n[00:12.00]第二行歌词在这里\n"
    segs = [seg(8.0, 10.0, "G"), seg(10.0, 16.0, "D")]
    sheet = build_sheet(segs, title="斑马斑马", artist="宋冬野", synced=synced, beats=BEATS)
    lines = sheet.splitlines()
    assert lines[3:5] == ["[ch]G[/ch]       [ch]D[/ch]", "第一行歌词在这里"]
    assert merge_chord_line(*lines[3:5]) == "[G]第一行歌[D]词在这里"


def converted(sheet: str) -> list[str]:
    """An auto sheet's song as render.py converts it to ChordPro: without the sheet's marker and name, nor the
    directives to_chordpro writes in their place."""
    return to_chordpro("\n".join(sheet.splitlines()[3:]), title="T", artist="A", auto=True).splitlines()[3:]


def test_a_cjk_auto_sheet_converts_with_each_chord_before_the_character_sung_when_it_starts():
    synced = (
        "[00:08.00]<00:08.00>第<00:08.50>一<00:09.00>行<00:09.50>歌<00:10.00>词<00:10.50>在<00:11.00>这"
        "<00:11.50>里\n"
        "[00:12.00]<00:12.00>我<00:12.50>love<00:13.50>你，<00:14.00>baby <00:15.00>再<00:15.50>见\n"
    )
    segs = [seg(8.0, 9.0, "G"), seg(9.0, 10.5, "C"), seg(10.5, 12.0, "D"), seg(12.0, 13.5, "Em"),
            seg(13.5, 15.0, "A"), seg(15.0, 16.0, "D")]
    sheet = words_sheet(segs, synced)
    # 我0 l1 o2 v3 e4 你5 ，6 b7 a8 b9 y10 _11 再12 见13 start at columns 0 2 3 4 5 6 8 10 11 12 13 14 15 17.
    assert sheet.splitlines()[3:] == [
        "[ch]G[/ch]   [ch]C[/ch]     [ch]D[/ch]",
        "第一行歌词在这里",
        "[ch]Em[/ch]    [ch]A[/ch]        [ch]D[/ch]",
        "我love你，baby 再见",
    ]
    assert converted(sheet) == ["[G]第一[C]行歌词[D]在这里", "[Em]我love[A]你，baby [D]再见"]


def test_a_mid_word_column_moves_to_the_nearest_word_start():
    # N0 o1 t2 h3 i4 n5 g6 _7 l8 e9 f10 t11 _12 t13 o14 _15 s16 a17 y18
    text = "Nothing left to say"
    columns = [0, 3, 4, 5, 7, 9, 10, 11, 13, 18]
    # 4 is as far from "Nothing" as from "left": a tie goes to the earlier word.
    assert [merge._word_start(text, c) for c in columns] == [0, 0, 0, 8, 8, 8, 8, 13, 13, 16]


def test_chords_laid_inside_one_word_go_on_the_next_words_in_order():
    # Three changes in the first 1.5 s of a 4 s line: columns 0, 2 and 4, all inside
    # "Everything", where they used to sit on its letters.
    synced = "[00:08.00]Everything you want\n[00:12.00]Singing to the morning light\n"
    segs = [seg(8.0, 8.5, "G"), seg(8.5, 9.0, "D"), seg(9.0, 16.0, "Em")]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:5] == [
        "[ch]G[/ch]          [ch]D[/ch]   [ch]Em[/ch]",
        "Everything you want",
    ]


def test_one_chord_a_word_and_none_under_the_name_before_it():
    # Each chord after the first takes the first word start clear of the chord before it
    # and a space; with no word left, it goes right after that chord.
    assert merge._on_words("Everything you want", [(0, "G"), (2, "D"), (4, "Em")]) == [
        (0, "G"),
        (11, "D"),
        (15, "Em"),
    ]
    assert merge._on_words("Oh my love", [(0, "Cmaj7"), (3, "D")]) == [(0, "Cmaj7"), (6, "D")]
    assert merge._on_words("Oh my love", [(0, "G"), (3, "D")]) == [(0, "G"), (3, "D")]
    assert merge._on_words("Hi there", [(3, "G"), (6, "D"), (7, "Em")]) == [
        (3, "G"),
        (5, "D"),
        (7, "Em"),
    ]


def test_a_chord_sits_on_a_words_first_letter_never_on_the_punctuation_before_it():
    assert merge._word_start("¿Dónde estás?", 0) == 1
    assert merge._word_start("¿Dónde estás?", 6) == 7
    assert merge._word_start("¿Dónde estás?", 12) == 7  # the closing "?" is the last word's
    assert merge._word_start("(oh) yeah", 0) == 1
    assert merge._word_start("\u201cHey,\u201d she said", 0) == 1
    # ¡0 A1 y2 ,3 _4 a5 y6 ,7 _8 a9 y10 !11
    assert [merge._word_start("¡Ay, ay, ay!", c) for c in (0, 3, 4, 11)] == [1, 1, 5, 9]
    # The chord ringing as the line starts goes on its first word, not on the "¿".
    synced = "[00:08.00]¿Dónde estás?\n[00:12.00]Aquí estoy\n"
    segs = [seg(6.0, 16.0, "G")]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:5] == [" [ch]G[/ch]", "¿Dónde estás?"]


def test_accents_and_apostrophes_are_inside_a_word():
    # m0 i1 _2 c3 o4 r5 a6 z7 ó8 n9 _10 e11 s12 t13 á14 _15 a16 q17 u18 í19
    text = "mi corazón está aquí"
    assert [merge._word_start(text, c) for c in (6, 8, 9, 14, 19)] == [3, 11, 11, 16, 16]
    # The same words with each accent a combining mark after its letter: the "n" after
    # "o\u0301" (column 10) is still inside "corazón".
    decomposed = unicodedata.normalize("NFD", text)
    assert merge._word_start(decomposed, 10) == 12
    # c0 a1 n2 '3 t4 _5 s6 t7 o8 p9
    assert merge._word_start("can't stop", 4) == 6
    assert merge._word_start("can\u2019t stop", 4) == 6
    # l0 '1 a2 m3 o4 u5 r6 _7 t8
    assert merge._word_start("l'amour toujours", 2) == 0
    # An apostrophe that isn't between two letters is a quote: r0 o1 c2 k3 _4 '5 n6 '7 _8 r9
    assert [merge._word_start("rock 'n' roll", c) for c in (5, 7)] == [6, 6]
    assert merge._word_start("'cause I said so", 0) == 1


def test_each_chinese_or_japanese_character_starts_a_word():
    # The "，" is no word: as near the character before it as the one after it, it takes
    # the one before.
    text = "第一行，歌词在这里"
    assert [merge._word_start(text, c) for c in range(len(text))] == [0, 1, 2, 2, 4, 5, 6, 7, 8]
    assert [merge._word_start("君の名は", c) for c in range(4)] == [0, 1, 2, 3]
    # The long vowel mark goes on the kana before it: ラ0 ー1 メ2 ン3.
    assert merge._word_start("ラーメン", 1) == 0
    # A Latin word among Chinese characters is one word: 我0 l1 o2 v3 e4 你5.
    assert [merge._word_start("我love你", c) for c in (2, 3, 4, 5)] == [1, 1, 5, 5]
    # Korean is written with spaces between its words: 사0 랑1 해2 요3 _4 너5 를6.
    assert [merge._word_start("사랑해요 너를", c) for c in (1, 2, 3, 6)] == [0, 0, 5, 5]


def laid_out(text: str, placed: list[tuple[int, str]]) -> str:
    """A lyric line with chords at these columns (its characters), as an auto sheet lays them out, converted
    to ChordPro."""
    return merge_chord_line(merge._chord_line(merge._on_words(text, placed)), text)


def test_each_chord_converts_before_the_word_it_was_laid_over_in_any_script():
    # 我0 l1 o2 v3 e4 你5 ，6 b7 a8 b9 y10 _11 再12 见13: Chinese, Latin and a full-width comma on one line.
    assert laid_out("我love你，baby 再见", [(0, "G"), (2, "C"), (5, "D"), (8, "Em"), (12, "A")]) == (
        "[G]我[C]love[D]你，[Em]baby [A]再见"
    )
    # The full-width comma is two columns wide and no word: a chord on it goes on the character before it.
    assert laid_out("第一行，歌词在这里", [(0, "G"), (3, "D"), (4, "Em")]) == "[G]第一[D]行，[Em]歌词在这里"
    assert laid_out("君の名は", [(0, "G"), (2, "D")]) == "[G]君の[D]名は"
    # Hangul is two columns wide too, its words spaced: 사0 랑1 해2 요3 _4 너5 를6.
    assert laid_out("사랑해요 너를", [(0, "G"), (5, "D")]) == "[G]사랑해요 [D]너를"
    # An accent written as a combining mark after its letter takes no column of its own.
    decomposed = unicodedata.normalize("NFD", "mi corazón está aquí")
    assert laid_out(decomposed, [(0, "G"), (12, "D")]) == unicodedata.normalize("NFD", "[G]mi corazón [D]está aquí")


def test_on_a_cjk_line_a_chord_clears_the_name_before_it_by_display_columns():
    text = "第一行歌词在这里"
    # G and a space take two columns, and 一 starts two columns in: D stays on it.
    assert merge._on_words(text, [(0, "G"), (1, "D")]) == [(0, "G"), (2, "D")]
    # Am7 and a space take four, two characters: D goes on the first one clear of them, 行.
    assert merge._on_words(text, [(0, "Am7"), (1, "D")]) == [(0, "Am7"), (4, "D")]
    assert laid_out(text, [(0, "Am7"), (1, "D")]) == "[Am7]第一[D]行歌词在这里"
    # With no character left, right after the name before it; past the line's end, a column is a space.
    assert merge._on_words("第一", [(0, "Am"), (0, "D")]) == [(0, "Am"), (3, "D")]
    assert laid_out("第一", [(0, "Am"), (0, "D")]) == "[Am]第[D]一"
    assert merge._on_words("第一", [(0, "G"), (3, "D")]) == [(0, "G"), (5, "D")]
    assert laid_out("第一", [(0, "G"), (3, "D")]) == "[G]第一 [D]"


def test_a_latin_line_is_laid_out_as_when_columns_counted_its_characters():
    # Letters one column wide each, precomposed accents among them: a display column is the character's index,
    # and the chord line is byte for byte the one caracole wrote when columns counted characters.
    text = "¿Dónde estás, mi corazón? Can't stop (oh) rock 'n' roll"
    placed = [(0, "G"), (3, "D"), (9, "Em"), (16, "C"), (27, "Am7"), (31, "D"), (40, "Bb"), (47, "F#m"), (60, "E7")]
    line = merge._chord_line(merge._on_words(text, placed))
    assert line == (" [ch]G[/ch]     [ch]D[/ch]      [ch]Em[/ch] [ch]C[/ch]        [ch]Am7[/ch]   [ch]D[/ch]     "
                    "[ch]Bb[/ch]        [ch]F#m[/ch]         [ch]E7[/ch]")
    assert merge_chord_line(line, text) == (
        "¿[G]Dónde [D]estás, [Em]mi [C]corazón? [Am7]Can't [D]stop ([Bb]oh) rock '[F#m]n' roll     [E7]"
    )


def test_a_line_of_one_word_keeps_every_chord_on_it_in_order():
    assert merge._word_start("Everything", 7) == 0
    assert merge._on_words("Everything", [(0, "G"), (6, "D")]) == [(0, "G"), (2, "D")]
    assert merge._on_words("Oh", [(0, "G"), (0, "D"), (1, "Em")]) == [
        (0, "G"),
        (2, "D"),
        (4, "Em"),
    ]


def test_a_chord_past_the_lines_end_stays_where_it_is():
    assert merge._word_start("Hi there", 8) == 8
    assert merge._word_start("Hi there", 12) == 12
    assert merge._on_words("Hi there", [(1, "G"), (10, "D")]) == [(0, "G"), (10, "D")]
    # So does every chord of a line with no word in it.
    assert [merge._word_start("♪ ♪", c) for c in range(3)] == [0, 1, 2]


def test_lrc_without_lyric_lines_falls_back_to_plain():
    sheet = build_sheet(
        [seg(0.0, 2.0, "G")],
        title="T",
        artist="A",
        synced="[ti:T]\n[00:05.00]\n",
        plain="La la\n",
        beats=BEATS,
    )
    assert sheet.splitlines()[3:] == ["[Chords]", "| [ch]G[/ch] |", "", "[Lyrics]", "La la"]


def test_no_chords_still_gives_the_lyrics():
    synced = "[00:08.00]Walking down the river road\n"
    assert build_sheet([], title="T", artist="A", synced=synced, beats=BEATS).splitlines()[3:] == [
        "Walking down the river road"
    ]
    assert build_sheet([seg(0.0, 9.0, "N")], title="T", artist="A", plain="La la\n").splitlines()[
        3:
    ] == [
        "[Lyrics]",
        "La la",
    ]


def test_change_just_before_a_line_starts_that_line():
    # The singer comes in 0.2 s after the downbeat where the chord changes.
    synced = "[00:08.20]Walking down the river road\n[00:12.20]Singing to the morning light\n"
    segs = [seg(8.0, 12.0, "G"), seg(12.0, 16.0, "Em")]
    sheet = build_sheet(segs, title="River Road", artist="Nobody", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:] == [
        "[ch]G[/ch]",
        "Walking down the river road",
        "[ch]Em[/ch]",
        "Singing to the morning light",
    ]


def test_instrumental_gap_gets_chord_line():
    # Lines last 4 s; after the fourth, 8 s (4 bars) of guitar before the voice returns.
    synced = (
        "[00:04.00]Line one of the verse\n"
        "[00:08.00]Line two of the verse\n"
        "[00:12.00]Line three of the verse\n"
        "[00:16.00]Line four of the verse\n"
        "[00:28.00]Back to singing again\n"
        "[00:32.00]And the very last line\n"
    )
    segs = [
        seg(4.0, 8.0, "G"),
        seg(8.0, 12.0, "D"),
        seg(12.0, 16.0, "Em"),
        seg(16.0, 20.0, "C"),
        seg(20.0, 22.0, "G"),
        seg(22.0, 24.0, "D"),
        seg(24.0, 26.0, "Em"),
        seg(26.0, 28.0, "C"),
        seg(28.0, 32.0, "G"),
        seg(32.0, 36.0, "D"),
    ]
    sheet = build_sheet(segs, title="Gap Song", artist="Nobody", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:] == [
        "[ch]G[/ch]",
        "Line one of the verse",
        "[ch]D[/ch]",
        "Line two of the verse",
        "[ch]Em[/ch]",
        "Line three of the verse",
        "[ch]C[/ch]",
        "Line four of the verse",
        "",
        "[Instrumental]",
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] |",
        "",
        "[ch]G[/ch]",
        "Back to singing again",
        "[ch]D[/ch]",
        "And the very last line",
    ]


def test_first_line_shows_the_chord_already_sounding():
    # G starts under a bar before the voice: too short for an intro line of its own.
    synced = "[00:08.00]Walking down the river road\n[00:12.00]Singing to the morning light\n"
    segs = [seg(7.0, 10.0, "G"), seg(10.0, 16.0, "D")]
    sheet = build_sheet(segs, title="River Road", artist="Nobody", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:] == [
        "[ch]G[/ch]            [ch]D[/ch]",
        "Walking down the river road",
        "Singing to the morning light",
    ]


def test_line_after_a_break_shows_the_chord_already_sounding():
    synced = (
        "[00:04.00]Line one of the verse\n"
        "[00:08.00]Line two of the verse\n"
        "[00:12.00]Line three of the verse\n"
        "[00:16.00]Line four of the verse\n"
        "[00:28.00]Back to singing again\n"
        "[00:32.00]And the very last line\n"
    )
    segs = [
        seg(4.0, 8.0, "G"),
        seg(8.0, 12.0, "D"),
        seg(12.0, 16.0, "Em"),
        seg(16.0, 20.0, "C"),
        seg(20.0, 24.0, "G"),
        seg(24.0, 30.0, "D"),  # still ringing when the voice comes back at 28 s
        seg(30.0, 36.0, "G"),
    ]
    sheet = build_sheet(segs, title="Gap Song", artist="Nobody", synced=synced, beats=BEATS)
    lines = sheet.splitlines()
    assert lines[lines.index("[Instrumental]") :] == [
        "[Instrumental]",
        "| [ch]G[/ch] | [ch]G[/ch] | [ch]D[/ch] | [ch]D[/ch] |",
        "",
        # G comes at column 21 // 2 = 10, inside "singing": on its start, column 8.
        "[ch]D[/ch]       [ch]G[/ch]",
        "Back to singing again",
        "And the very last line",
    ]


def test_empty_lrc_line_breaks_the_stanza():
    synced = "[00:04.00]Line one\n[00:08.00]Line two\n[00:11.00]\n[00:12.00]Line three\n[00:16.00]Line four\n"
    segs = [seg(4.0, 8.0, "G"), seg(8.0, 12.0, "D"), seg(12.0, 16.0, "Em"), seg(16.0, 20.0, "C")]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:] == [
        "[ch]G[/ch]",
        "Line one",
        "[ch]D[/ch]",
        "Line two",
        "",
        "[ch]Em[/ch]",
        "Line three",
        "[ch]C[/ch]",
        "Line four",
    ]


def test_empty_lrc_line_starts_the_instrumental():
    # The LRC marks the end of "Line two" at 10 s, before the usual 4 s are up.
    synced = "[00:04.00]Line one\n[00:08.00]Line two\n[00:10.00]\n[00:20.00]Line three\n[00:24.00]Line four\n"
    segs = [
        seg(4.0, 8.0, "G"),
        seg(8.0, 10.0, "D"),
        seg(10.0, 14.0, "Em"),
        seg(14.0, 20.0, "C"),
        seg(20.0, 24.0, "G"),
        seg(24.0, 28.0, "D"),
    ]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS)
    lines = sheet.splitlines()
    assert lines[lines.index("Line two") - 1 :][:6] == [
        "[ch]D[/ch]",
        "Line two",
        "",
        "[Instrumental]",
        "| [ch]Em[/ch] | [ch]Em[/ch] | [ch]C[/ch] | [ch]C[/ch] |",
        "| [ch]C[/ch] |",
    ]


def test_intro_and_outro_get_chord_lines():
    synced = "[00:08.00]Walking down the river road\n[00:12.00]Singing to the morning light\n"
    segs = [
        seg(0.0, 4.0, "Am"),
        seg(4.0, 8.0, "F"),
        seg(8.0, 12.0, "G"),
        seg(12.0, 16.0, "C"),
        seg(16.0, 20.0, "Am"),
        seg(20.0, 24.0, "F"),
    ]
    sheet = build_sheet(segs, title="River Road", artist="Nobody", synced=synced, beats=BEATS)
    assert sheet.splitlines()[3:] == [
        "[Intro]",
        "| [ch]Am[/ch] | [ch]Am[/ch] | [ch]F[/ch] | [ch]F[/ch] |",
        "",
        "[ch]G[/ch]",
        "Walking down the river road",
        "[ch]C[/ch]",
        "Singing to the morning light",
        "",
        "[Outro]",
        "| [ch]Am[/ch] | [ch]Am[/ch] | [ch]F[/ch] | [ch]F[/ch] |",
    ]


def test_plain_lyrics_get_chord_chart_then_lyrics():
    # 斑马斑马 by 宋冬野 has only plain lyrics on LRCLIB. These lines are made up.
    plain = "第一行歌词在这里\n第二行歌词在这里\n\n第三行歌词在这里\n"
    progression = ["G", "D", "Em", "C", "Am", "F", "C", "G"]
    segs = [seg(2.0 * k, 2.0 * (k + 1), name) for k, name in enumerate(progression)]
    sheet = build_sheet(
        segs,
        title="斑马斑马",
        artist="宋冬野",
        plain=plain,
        beats=BEATS[:33],
        downbeats=[2.0 * k for k in range(9)],
    )
    assert sheet == (
        "auto-generated, unverified\n"
        "宋冬野 - 斑马斑马\n"
        "\n"
        "[Chords]\n"
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] |\n"
        "| [ch]Am[/ch] | [ch]F[/ch] | [ch]C[/ch] | [ch]G[/ch] |\n"
        "\n"
        "[Lyrics]\n"
        "第一行歌词在这里\n"
        "第二行歌词在这里\n"
        "\n"
        "第三行歌词在这里\n"
    )


def test_repeated_chart_lines_are_collapsed():
    progression = ["G", "D", "Em", "C"] * 3 + ["Am", "F", "C", "G"]
    segs = [seg(2.0 * k, 2.0 * (k + 1), name) for k, name in enumerate(progression)]
    sheet = build_sheet(segs, title="Loop", artist="Nobody", beats=BEATS[:65])
    assert sheet.splitlines()[3:] == [
        "[Chords]",
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] | x3",
        "| [ch]Am[/ch] | [ch]F[/ch] | [ch]C[/ch] | [ch]G[/ch] |",
    ]


def test_bars_without_downbeats_start_where_chords_change():
    # The song starts 1 s in, on the third beat of the grid.
    segs = [
        seg(0.0, 1.0, "N"),
        seg(1.0, 3.0, "G"),
        seg(3.0, 5.0, "D"),
        seg(5.0, 7.0, "Em"),
        seg(7.0, 9.0, "C"),
    ]
    sheet = build_sheet(segs, title="T", artist="A", beats=BEATS[:21])
    assert sheet.splitlines()[4] == "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] |"


def test_chart_bars_follow_downbeats():
    # A waltz: three beats to the bar, so a bar lasts 1.5 s.
    segs = [seg(0.0, 1.5, "G"), seg(1.5, 3.0, "C"), seg(3.0, 4.5, "D"), seg(4.5, 6.0, "G")]
    sheet = build_sheet(
        segs, title="Waltz", artist="Nobody", beats=BEATS[:13], downbeats=[0.0, 1.5, 3.0, 4.5]
    )
    assert sheet.splitlines()[3:] == [
        "[Chords]",
        "| [ch]G[/ch] | [ch]C[/ch] | [ch]D[/ch] | [ch]G[/ch] |",
    ]


def test_a_missed_downbeat_is_filled_in():
    segs = [seg(0.0, 1.5, "G"), seg(1.5, 3.0, "C"), seg(3.0, 4.5, "D"), seg(4.5, 6.0, "G")]
    sheet = build_sheet(
        segs, title="Waltz", artist="Nobody", beats=BEATS[:13], downbeats=[0.0, 1.5, 4.5, 6.0]
    )
    assert sheet.splitlines()[4] == "| [ch]G[/ch] | [ch]C[/ch] | [ch]D[/ch] | [ch]G[/ch] |"


def test_bar_with_two_chords_shows_both():
    segs = [seg(0.0, 1.0, "G"), seg(1.0, 2.0, "D"), seg(2.0, 4.0, "Em")]
    sheet = build_sheet(segs, title="T", artist="A", beats=BEATS[:9])
    assert sheet.splitlines()[4] == "| [ch]G[/ch] [ch]D[/ch] | [ch]Em[/ch] |"


def test_bar_with_nothing_sounding_shows_no_chord():
    segs = [seg(0.0, 2.0, "G"), seg(2.0, 4.0, "N"), seg(4.0, 6.0, "D")]
    sheet = build_sheet(segs, title="T", artist="A", beats=BEATS[:13])
    assert sheet.splitlines()[4] == "| [ch]G[/ch] | [ch]N.C.[/ch] | [ch]D[/ch] |"


def test_a_spurious_downbeat_is_ignored():
    # A waltz with an extra downbeat detected one beat after the one at 4.5 s.
    progression = ["G", "C", "D", "G", "C", "G", "D", "G"]
    segs = [seg(1.5 * k, 1.5 * (k + 1), name) for k, name in enumerate(progression)]
    downbeats = sorted([1.5 * k for k in range(9)] + [5.0])
    sheet = build_sheet(segs, title="Waltz", artist="Nobody", beats=BEATS[:25], downbeats=downbeats)
    assert sheet.splitlines()[4:6] == [
        "| [ch]G[/ch] | [ch]C[/ch] | [ch]D[/ch] | [ch]G[/ch] |",
        "| [ch]C[/ch] | [ch]G[/ch] | [ch]D[/ch] | [ch]G[/ch] |",
    ]


def test_no_lyrics_gives_the_chart_only():
    segs = [seg(0.0, 2.0, "G"), seg(2.0, 4.0, "D")]
    sheet = build_sheet(segs, title="River Road", artist="Nobody", beats=BEATS[:9])
    assert sheet == (
        "auto-generated, unverified\nNobody - River Road\n\n[Chords]\n| [ch]G[/ch] | [ch]D[/ch] |\n"
    )


def test_audio_from_youtube_is_credited_after_the_songs_name_by_its_title_and_channel_never_its_address():
    # info.json names the address, and the viewer links the title (render.py gives it the video).
    credit = youtube_credit("Somos vikingos veganos - Hyperfanes", "kintanedu", "lzN7Thn3FV4")
    assert credit == "Audio from YouTube: Somos vikingos veganos - Hyperfanes (kintanedu)"
    sheet = build_sheet([seg(0.0, 2.0, "G")], title="Vikingos veganos", artist="Nick Cani", beats=BEATS[:5],
                        source=credit)
    assert sheet.splitlines()[:4] == ["auto-generated, unverified", "Nick Cani - Vikingos veganos", credit, ""]
    assert youtube_credit("Creep", "", "XFkzRNyygfk") == "Audio from YouTube: Creep"
    assert youtube_credit("", "Radiohead - Topic", "XFkzRNyygfk") == "Audio from YouTube: XFkzRNyygfk (Radiohead - Topic)"
    assert youtube_credit("Two\nlines  here", " Some  channel ", "XFkzRNyygfk") == (
        "Audio from YouTube: Two lines here (Some channel)")  # one line, as the sheet's


def test_a_beat_half_a_period_after_the_last_is_a_beat_never_a_crash():
    # Beats come in milliseconds, so one exactly half a period after the last is common (Estopa's "Vacaciones"):
    # round() takes 0.5 to 0, which made "-1 beats missing" and a division by zero.
    grid = merge._beat_grid([0.0, 0.5, 1.0, 1.25, 1.5, 2.0], until=2.0)
    assert 1.25 in grid
    assert grid == sorted(grid) and len(grid) == len(set(grid))


def test_any_beats_make_an_ordered_grid():
    import random

    rng = random.Random(1551456)
    for _ in range(3000):
        period = rng.choice([0.25, 0.4, 0.416, 0.5, 0.6])
        beats, t = [], rng.uniform(0, 2)
        for _ in range(rng.randint(0, 40)):
            beats.append(round(t, 3))
            t += period * rng.choice([0.5, 0.5, 1, 1, 1, 1.5, 2, 3])
        grid = merge._beat_grid(beats, until=t + 2)
        assert grid == sorted(grid), beats
        segs = [ChordSegment(0.0, t / 2, "C"), ChordSegment(t / 2, t + 1, "G")]
        snap_to_beats(segs, beats)  # and the chords snap to it


def test_the_tempo_of_a_steady_beat_is_sixty_over_its_period():
    assert merge.tempo(BEATS) == 120
    assert merge.tempo([i * 0.6 for i in range(50)]) == 100


def test_the_tempo_fills_a_missing_beat_before_it_measures():
    beats = [b for b in BEATS if b not in (3.0, 3.5, 10.0)]
    assert merge.tempo(beats) == 120


def test_a_beat_detected_twice_moves_no_tempo():
    assert merge.tempo(sorted([*BEATS, 4.01, 8.02])) == 120


def test_a_tempo_past_the_viewers_range_is_halved_and_one_below_it_doubled():
    assert merge.tempo([i * 0.25 for i in range(200)]) == 120  # 240 heard: the eighths
    assert merge.tempo([i * 2.0 for i in range(40)]) == 60  # 30 heard: every other beat
    assert merge.tempo([i * 0.125 for i in range(400)]) == 120  # 480: halved twice


def test_the_tempo_is_folded_before_it_is_rounded():
    # 60 / 0.29 = 206.9: halved, 103.4, so 103; rounded first it would be 207, halved 103.5, 104
    assert merge.tempo([round(i * 0.29, 3) for i in range(100)]) == 103


def test_no_tempo_without_two_beats():
    assert merge.tempo([]) is None
    assert merge.tempo([1.0]) is None
    assert merge.tempo([1.0, 1.0]) is None  # the same beat twice is one


def test_the_tempos_range_is_the_viewers():
    import re
    from pathlib import Path

    import caracole.viewer

    js = (Path(caracole.viewer.__file__).parent / "viewer.js").read_text(encoding="utf-8")
    found = re.search(r"const BPM = \{ min: (\d+), max: (\d+),", js)
    assert found is not None
    assert (merge.TEMPO_MIN, merge.TEMPO_MAX) == (int(found.group(1)), int(found.group(2)))


# --- chart_rows: the chart's lines again, each with the bars it stands for, for the sheet's page -------------------


def _chart_lines(sheet: str) -> list[str]:
    return [line for line in sheet.splitlines() if line.startswith("| ")]


def test_a_whole_charts_rows_are_its_lines_each_bar_from_its_start_to_the_next():
    progression = ["G", "D", "Em", "C", "Am", "F"]
    segs = [seg(2.0 * k, 2.0 * (k + 1), name) for k, name in enumerate(progression)]
    rows = chart_rows(segs, BEATS[:13], BEATS[:13:4])
    sheet = build_sheet(segs, title="T", artist="A", beats=BEATS[:13], downbeats=BEATS[:13:4])
    assert [row.text for row in rows] == _chart_lines(sheet) == [
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] |", "| [ch]Am[/ch] | [ch]F[/ch] |"]
    assert rows[0] == ChartRow(rows[0].text, ((0.0, 2.0), (2.0, 4.0), (4.0, 6.0), (6.0, 8.0)))
    assert rows[1].bars == ((8.0, 10.0), (10.0, 12.0))  # the last bar to the song's end


def test_a_line_played_three_times_is_one_row_with_every_bar_of_each_time():
    segs = [seg(2.0 * k, 2.0 * (k + 1), ["G", "D", "Em", "C"][k % 4]) for k in range(12)] + [seg(24.0, 26.0, "A")]
    rows = chart_rows(segs, BEATS, BEATS[::4])
    assert [row.text for row in rows] == [
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] | x3", "| [ch]A[/ch] |"]
    assert rows[0].bars == tuple((2.0 * k, 2.0 * (k + 1)) for k in range(12))
    assert rows[1].bars == ((24.0, 26.0),)


def test_a_sheet_over_timed_lyrics_gives_its_intro_its_gaps_and_its_outro_in_order():
    synced = (
        "[00:04.00]Line one of the verse\n[00:08.00]Line two of the verse\n[00:11.00]\n"
        "[00:12.00]Line three of the verse\n[00:16.00]Line four of the verse\n"
        "[00:28.00]Back to singing again\n[00:32.00]And the very last line\n"
    )
    progression = ["Am", "F", "G", "D", "Em", "C", "G", "D", "Em", "C", "G", "D", "G", "D", "Am", "F"]
    segs = [seg(0.5 + 2.5 * k, 0.5 + 2.5 * (k + 1), name) for k, name in enumerate(progression)]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS, downbeats=BEATS[::4])
    rows = chart_rows(segs, BEATS, BEATS[::4], parse_lrc(synced))
    assert [row.text for row in rows] == _chart_lines(sheet)
    assert len(rows) >= 3  # the intro, the instrumental, the outro
    times = [bar for row in rows for bar in row.bars]
    assert times == sorted(times) and all(a < b for a, b in times)
    assert rows[0].bars[-1][1] <= 4.0  # the intro ends before the first line is sung
    assert chart_rows(segs, BEATS, BEATS[::4]) != rows  # with no lyrics, the whole song's chart


def test_no_chord_bars_at_the_end_are_left_out_and_inside_kept():
    segs = [seg(0.0, 2.0, "G"), seg(4.0, 6.0, "D"), seg(6.0, 7.0, "N")]
    rows = chart_rows(segs, BEATS[:17], BEATS[:17:4])
    assert [row.text for row in rows] == ["| [ch]G[/ch] | [ch]N.C.[/ch] | [ch]D[/ch] |"]
    assert rows[0].bars == ((0.0, 2.0), (2.0, 4.0), (4.0, 6.0))


def test_finding_the_rows_leaves_the_sheet_as_it_was():
    segs = [seg(2.0 * k, 2.0 * (k + 1), ["G", "D", "Em", "C"][k % 4]) for k in range(12)]
    assert build_sheet(segs, title="T", artist="A", beats=BEATS, downbeats=BEATS[::4]).splitlines()[3:] == [
        "[Chords]", "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] | x3"]
    assert chart_rows([], BEATS) == []


def test_a_gaps_bars_where_nothing_sounds_at_its_end_are_no_bars_of_its_row():
    synced = "[00:00.00]First line sung here\n[00:04.00]Second line sung here\n[00:08.00]Third line sung here\n" \
             "[00:40.00]Last line sung here\n"
    segs = [seg(2.0 * k, 2.0 * (k + 1), ["G", "D", "Em", "C"][k % 4]) for k in range(10)] + [seg(40.0, 42.0, "D")]
    rows = chart_rows(segs, BEATS, BEATS[::4], parse_lrc(synced))
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS, downbeats=BEATS[::4])
    assert [row.text for row in rows] == _chart_lines(sheet)
    assert rows[0].bars == ((12.0, 14.0), (14.0, 16.0), (16.0, 18.0), (18.0, 20.0))
    # nothing sounds from 20 s to the last line: those bars are no cells, and no bars of the row
    assert [row.text for row in rows] == ["| [ch]Em[/ch] | [ch]C[/ch] | [ch]G[/ch] | [ch]D[/ch] |"]
