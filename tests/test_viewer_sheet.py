"""caracole.viewer.sheet: the ChordPro caracole writes, read back for the sheet viewer."""

from __future__ import annotations

from pathlib import Path

import pytest

from caracole.chordpro import to_chordpro
from caracole.viewer.sheet import BAR, Bars, Blank, ChordRow, Lyrics, Tab, Text, bars, parse_sheet, split_preamble

FIXTURES = Path(__file__).parent / "fixtures" / "chordpro"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_bytes().decode("utf-8")


def test_the_header_gives_title_artist_key_and_capo():
    sheet = parse_sheet(fixture("ug_sheet.cho"))
    assert (sheet.title, sheet.artist, sheet.key, sheet.capo, sheet.auto) == (
        "Synthetic Test Song", "The Placeholders", "G", 2, False)


def test_each_comment_opens_a_section_named_after_it():
    sheet = parse_sheet(fixture("ug_sheet.cho"))
    assert [s.label for s in sheet.sections] == ["Intro", "Verse 1", "Chorus", "Riff", "Outro"]
    assert [s.chorus for s in sheet.sections] == [False, False, True, False, False]


def test_chords_are_listed_once_in_the_order_they_first_appear():
    sheet = parse_sheet(fixture("ug_sheet.cho"))
    assert sheet.chords == ["G", "D", "Em", "C", "G/B", "Am", "F"]


def test_a_lyric_line_is_split_at_its_chords():
    verse = parse_sheet(fixture("ug_sheet.cho")).sections[1]
    assert verse.lines == [
        Lyrics([(0, "Tiny test "), (1, "words go here")]),
        Lyrics([(None, "Made "), (2, "up only for a "), (3, "parser")]),
    ]


def test_a_line_of_chords_alone_is_a_chord_row_with_its_marks():
    sheet = parse_sheet(fixture("ug_sheet.cho"))
    assert sheet.sections[0].lines == [ChordRow([0, 1, 2, 3, "x2"])]
    assert sheet.sections[4].lines == [ChordRow([0, "|", 1, "|", 3, "(x4)"])]


def test_a_bar_line_is_a_mark_that_bar_reads():
    assert [t for t in ("|", "||", "|:", ":|", ":||:", ":", "x2", "(x4)", "N.C.") if BAR.fullmatch(t)] == [
        "|", "||", "|:", ":|", ":||:"]


def row(text):
    return parse_sheet("{title: T}\n" + text + "\n").sections[0].lines[0]


def test_a_line_of_chords_that_writes_bars_reads_as_bars_and_beats():
    assert bars(row("[Am] [C] [*|] [G] [Em] [*|]")) == Bars((), (((0, 2), (1, 2)), ((2, 2), (3, 2))), ())
    assert bars(row("[*|:] [Am] [*|] [*|] [E] [*:|] [*x2]")) == Bars((), (((0, 4),), (), ((1, 4),)), ("x2",))
    assert bars(row("[*x2] [*|] [Am] [C] [G] [*|] [A] [B] [C] [D] [E]")) == Bars(
        ("x2",), (((0, 2), (1, 1), (2, 1)), ((3, 1), (4, 1), (1, 1), (5, 1), (6, 1))), ())
    assert bars(row("[Am] [*|] [*N.C.] [*|] [E]")) == Bars((), (((0, 4),), (("N.C.", 4),), ((1, 4),)), ())


def test_a_line_with_no_bar_or_no_chord_has_no_bars():
    assert bars(row("[G] [D] [*x2]")) is None
    assert bars(row("[*|] [*N.C.] [*|]")) is None


def test_a_bar_glued_to_a_chord_reads_as_bars_too():
    # chordpro.py's overlap guard keeps a bar that touches a chord ("Am|C|"), which bars reads as any other
    assert bars(row(to_chordpro("[ch]Am[/ch]|[ch]C[/ch]|", title="T", artist="A").splitlines()[2])) == Bars(
        (), (((0, 4),), ((1, 4),)), ())


def test_a_mark_in_a_sung_line_stays_a_mark():
    sheet = parse_sheet("{title: T}\n[G]la la [*x2] [D]lo\n")
    assert sheet.sections[0].lines == [Lyrics([(0, "la la "), ("x2", " "), (1, "lo")])]


def test_tablature_is_kept_verbatim():
    riff = parse_sheet(fixture("ug_sheet.cho")).sections[3]
    assert riff.lines == [Tab(["e|-----0---0---|", "B|---1---1---1-|", "G|-2-----------|"])]


def test_blank_lines_separate_stanzas_but_never_start_or_end_a_section():
    text = "{title: T}\n{artist: A}\n{comment: Verse}\n\n[G]one\n\n[D]two\n\n{comment: Chorus}\nthree\n"
    sheet = parse_sheet(text)
    assert sheet.sections[0].lines == [Lyrics([(0, "one")]), Blank(), Lyrics([(1, "two")])]
    assert sheet.sections[1].lines == [Text("three")]


def test_lines_before_the_first_comment_make_an_unnamed_section():
    sheet = parse_sheet("{title: T}\n{artist: A}\nIntro words\n[G]Sing\n")
    assert [(s.label, s.lines) for s in sheet.sections] == [
        (None, [Text("Intro words"), Lyrics([(0, "Sing")])])]


def test_an_auto_sheet_is_marked_and_its_marker_is_no_section():
    text = to_chordpro("[ch]Am[/ch]\nla la", title="T", artist="A", auto=True)
    sheet = parse_sheet(text)
    assert sheet.auto
    assert [s.label for s in sheet.sections] == [None]


def test_escapes_chordpro_needed_are_undone_for_display():
    text = to_chordpro("Ends with \\\nWorth 100%{title}", title="Back\\slash", artist="A")
    sheet = parse_sheet(text)
    assert sheet.title == "Back\\slash"
    assert sheet.sections[0].lines == [Text("Ends with \\"), Text("Worth 100%(title)")]


def test_chorus_sections_are_told_by_their_name_in_several_languages():
    for label in ("Chorus", "Pre-Chorus 2", "Coro", "Estribillo", "Refrain", "副歌"):
        sheet = parse_sheet(f"{{title: T}}\n{{comment: {label}}}\nla\n")
        assert sheet.sections[0].chorus, label
    sheet = parse_sheet("{title: T}\n{start_of_chorus}\nla\n{end_of_chorus}\nlo\n")
    assert [(s.chorus, s.lines) for s in sheet.sections] == [(True, [Text("la")]), (False, [Text("lo")])]


def test_comment_lines_and_unknown_directives_are_skipped():
    sheet = parse_sheet("{title: T}\n# a note\n{tempo: 90}\n{new_page}\n[C]la\n")
    assert sheet.sections[0].lines == [Lyrics([(0, "la")])]


def test_a_chinese_sheet_keeps_its_text():
    text = to_chordpro(fixture("zh_sheet.txt"), title="斑马斑马", artist="宋冬野")
    sheet = parse_sheet(text)
    assert sheet.title == "斑马斑马"
    assert sheet.sections[0].lines[0] == Lyrics([(0, "这是一个"), (1, "合成的例子")])


def test_a_capo_that_is_no_number_is_none():
    assert parse_sheet("{title: T}\n{capo: two}\n").capo is None
    assert parse_sheet("{title: T}\n").capo is None
    assert parse_sheet("{title: T}\n{capo: ²}\n").capo is None  # a digit to str.isdigit, not to int
    assert parse_sheet("{title: T}\n{capo: ٣}\n").capo is None  # nor an Arabic-Indic three
    assert parse_sheet("{title: T}\n{capo: 3}\n").capo == 3


def test_a_capo_past_a_guitars_24_frets_is_none_as_on_the_phone():
    assert parse_sheet("{title: T}\n{capo: 24}\n").capo == 24
    assert parse_sheet("{title: T}\n{capo: 25}\n").capo is None
    assert parse_sheet("{title: T}\n{capo: 40}\n").capo is None
    assert parse_sheet("{title: T}\n{capo: 3000000000}\n").capo is None  # past an Int: the phone's none too


def test_the_chords_a_sheet_defines_are_kept_as_written():
    sheet = parse_sheet("{title: T}\n{define: Cadd9 base-fret 1 frets x 3 2 0 3 3 fingers 0 2 1 0 3 4}\n"
                        "{chord: G frets 3 2 0 0 3 3}\n{define: }\n[Cadd9]la\n")
    assert sheet.defines == ["Cadd9 base-fret 1 frets x 3 2 0 3 3 fingers 0 2 1 0 3 4", "G frets 3 2 0 0 3 3"]
    assert [s.lines for s in sheet.sections] == [[Lyrics([(0, "la")])]]  # neither a line nor a section


def test_the_preamble_holds_the_notes_the_legend_and_the_tuning():
    lines = fixture("legend_sheet.cho").splitlines()
    pre = split_preamble(lines)
    assert "http://example.com/watch?v=placeholder&feature=related" in pre.notes
    assert [(c.root, c.suffix, p[0]) for c, p in pre.legend if c.suffix == "m7"] == [(4, "m7", "022033")]
    assert pre.tuning is None
    assert pre.capo_note == "Capo 2"
    assert pre.tabs == ()
    assert lines[pre.end] == "{comment: Intro}"


def test_a_tuning_note_is_read():
    lines = ["Tuning: Eb Ab Db Gb Bb Eb (half step down)", "", "{comment: Verse}", "[Em]words", "{comment: Chorus}", "[G]more"]
    pre = split_preamble(lines)
    assert pre.tuning == "half step down"
    assert pre.capo_note is None
    assert lines[pre.end] == "{comment: Verse}"


@pytest.mark.parametrize(("note", "tuning"), [
    ("Eb standard tuning", "Eb standard"),
    ("Tuning: Eb standard", "Eb standard"),
    ("Drop D tuning", "Drop D"),
    ("Capo 2, drop d", "drop d"),
    ("Drop C# (C# G# C# F# A# D#)", "Drop C#"),
    ("Drop A, capo 1", "Drop A"),
    ("Tuning: DADGAD", "DADGAD"),
    ("Tuning = Open G", "Open G"),
    # Everyday English, and notes that only talk about the tuning: none of it names one
    ("Please drop a comment and rate!", None),
    ("Drop A Comment And Rate", None),
    ("drop by my channel", None),
    ("Let the chorus drop down soft", None),
    ("Grab standard picks for this one", None),
    ("I'm not sure about the tuning here, tell me in the comments", None),
    ("Standard tuning", None),
    ("Tuning: Standard (EADGBE)", None),
    ("Tuning: E A D G B E", None),
])
def test_only_a_tuning_a_note_names_is_read(note, tuning):
    # The PDF prints it under the title: a made-up one would make a song in standard tuning read as
    # if in another. A tuning is named ("half step down", "Drop D", "Eb standard") or given after a
    # "Tuning:" label; standard tuning goes unsaid.
    lines = [note, "", "{comment: Verse}", "[Em]words", "{comment: Chorus}", "[G]more"]
    pre = split_preamble(lines)
    assert pre.notes == (note,)
    assert pre.tuning == tuning


def test_a_lacuerda_sheet_without_sections_has_no_preamble():
    lines = ["[Em]Words to [G]sing", "[Am]and more", "", "[C]still more"]
    pre = split_preamble(lines)
    assert (pre.notes, pre.legend, pre.tabs, pre.tuning, pre.capo_note, pre.end) == ((), (), (), None, None, 0)


def test_a_blank_line_after_the_header_does_not_move_where_the_body_starts():
    lines = ["{title: x}", "", "note one", "note two", "", "{comment: Verse}", "[Em]hi", "{comment: Chorus}", "[G]x"]
    pre = split_preamble(lines)
    assert pre.notes == ("note one", "note two")
    assert pre.end == 5
    assert lines[pre.end] == "{comment: Verse}"


def test_several_leading_blank_lines_and_a_comment_line_are_not_counted():
    lines = ["", "{title: x}", "", "", "# a comment", "note one", "", "{comment: Verse}", "[Em]hi"]
    pre = split_preamble(lines)
    assert pre.notes == ("note one",)
    assert lines[pre.end] == "{comment: Verse}"


def test_a_preamble_ends_at_a_tab_after_a_blank_header_line():
    lines = ["{title: x}", "", "note one", "{start_of_tab}", "e|--", "{end_of_tab}", "{comment: Verse}", "[Em]hi"]
    pre = split_preamble(lines)
    assert pre.notes == ("note one",)
    assert pre.tabs == ()
    assert pre.end == 3
    assert lines[pre.end] == "{start_of_tab}"



@pytest.mark.parametrize("line, bpm", [
    ("Tempo: 120 bpm", 120),  # an auto sheet's (autochords/sheet.py tempo_line)
    ("Tempo: 92", 92),
    ("tempo = 76 BPM", 76),
    ("TEMPO:140bpm", 140),
    ("  Tempo :  40 bpm  ", 40),
    ("Tempo: 200 bpm", 200),
])
def test_a_line_alone_that_states_a_tempo_is_the_sheets(line, bpm):
    sheet = parse_sheet(f"{{title: T}}\n{line}\n[C]Words\n")
    assert sheet.tempo == bpm
    assert Text(line.rstrip()) in sheet.sections[0].lines  # and it stays on the page, as written


@pytest.mark.parametrize("line", [
    "Tempo: 39 bpm", "Tempo: 201 bpm", "Tempo: 1200 bpm", "Tempo: ١٢٠ bpm", "Tempo: 120.5 bpm", "Tempo 120",
    "Tempo: fast", "The tempo: 120 bpm", "Tempo: 120 bpm, swung", "Tempo: 120 bpm Walking down", "BPM: 120",
])
def test_no_other_line_or_a_tempo_past_the_pages_range_is_read(line):
    assert parse_sheet(f"{{title: T}}\n{line}\n").tempo is None


def test_the_first_tempo_stated_is_the_sheets_and_a_sheet_without_one_has_none():
    assert parse_sheet("{title: T}\nTempo: 300\nTempo: 96 bpm\n[Am]x\nTempo: 120\n").tempo == 96
    assert parse_sheet("{title: T}\n[C]It goes at tempo 120\n").tempo is None
    assert parse_sheet("{title: T}\n{start_of_tab}\nTempo: 120\n{end_of_tab}\n").tempo is None  # a tab's lines


def test_an_auto_sheets_tempo_line_is_read_through_its_chordpro():
    text = "Tempo: 120 bpm\n\n[Chords]\n| [ch]C[/ch] |\n"  # as render.py's _auto_sheet leaves it
    sheet = parse_sheet(to_chordpro(text, title="River Road", artist="Nobody"))
    assert sheet.tempo == 120
