"""caracole.viewer.sections: a section's label read as its kind in every language the library has, and its
number; a label it doesn't know is kept as unknown, never dropped."""

from __future__ import annotations

import pytest

from caracole.normalize import fold
from caracole.viewer.sections import (
    _FOLDED,
    KINDS,
    LETTERS,
    MODIFIERS,
    SYNONYMS,
    fill_from,
    part_names,
    plays,
    section_kind,
    section_number,
    song_form,
)


@pytest.mark.parametrize("label, kind, number", [
    ("Verse 2", "verse", 2), ("2nd Verse", "verse", 2), ("CORO 2:", "chorus", 2), ("Chorus x2", "chorus", None),
    ("Estribillo", "chorus", None), ("Pré-Refrão", "pre-chorus", None), ("サビ", "chorus", None),
    ("Aメロ", "verse", None), ("副歌", "chorus", None), ("Middle 8", "bridge", None),
    ("A", "A", None), ("Ending 1", "ending", 1), ("ODYSSEUS", None, None), (None, None, None)])
def test_a_label_is_its_kind_and_number(label, kind, number):  # Review Focus 2
    assert (section_kind(label), section_number(label)) == (kind, number)


@pytest.mark.parametrize("label, kind, number", [
    ("[サビ]", "chorus", None), ("[Chorus]", "chorus", None), ("Pre-Chorus", "pre-chorus", None),
    ("Pre Chorus 2", "pre-chorus", 2), ("PRECORO", "pre-chorus", None), ("Chorus (2x)", "chorus", None),
    ("Chorus ×2", "chorus", None), ("Verse 3 x2", "verse", 3), ("Coro final", "chorus", None),
    ("大サビ", "chorus", None), ("サビ2", "chorus", 2), ("Bメロ", "pre-chorus", None), ("B-melo", "pre-chorus", None),
    ("B", "B", None), ("E", None, None), ("a", None, None), ("Instrumental", "instrumental", None),
    ("Guitar Solo", "solo", None), ("Interludio", "interlude", None), ("Puente", "bridge", None),
    ("", None, None), ("  ", None, None), ("1.", None, 1), ("Verse 1/2", "verse", 1),
    ("间奏", "interlude", None), ("間奏", "interlude", None), ("Couplet 3", "verse", 3), ("Pre-Hook", "pre-chorus", None),
    ("Hook 2", "chorus", 2), ("Outo", "outro", None), ("Verse 2: Ren, both", "verse", 2), ("Verse 3B", "verse", 3), ("Bridge A", "bridge", None)])
def test_cases_punctuation_and_scripts(label, kind, number):
    assert (section_kind(label), section_number(label)) == (kind, number)


@pytest.mark.parametrize("label, kind, number", [
    ("Final Chorus", "chorus", None), ("Final Verse", "verse", None), ("Final", "outro", None),
    ("Coro final", "chorus", None), ("FINAL:", "outro", None), ("Final Chorus 2", "chorus", 2), ("Final 2", "outro", 2)])
def test_final_names_the_outro_only_when_the_label_names_no_other_kind(label, kind, number):
    assert (section_kind(label), section_number(label)) == (kind, number)


def test_the_table_names_only_kinds_and_its_folded_twin_is_the_same_table():
    assert set(SYNONYMS.values()) <= set(KINDS)
    assert all(kind in SYNONYMS for kind in KINDS)
    assert LETTERS == ("A", "B", "C", "D")
    assert set(_FOLDED.values()) == set(SYNONYMS.values())
    assert all(fold(key) == key for key in _FOLDED)
    assert len(_FOLDED) <= len(SYNONYMS)
    assert all(SYNONYMS.get(phrase) for phrase in MODIFIERS)


def test_a_chordless_verse_2_plays_verse_1():
    assert fill_from([("Verse 1", True), ("Chorus", True), ("Verse 2", False), ("ODYSSEUS", False)]) == [None, None, 0, None]


def test_a_section_is_filled_from_the_first_earlier_one_of_its_kind_numbered_1_or_not_at_all():
    assert fill_from([("Verse 2", True), ("Verse", True), ("Verse 3", False)]) == [None, None, 1]
    assert fill_from([("Coro", True), ("Estribillo", False), ("Chorus 2", False)]) == [None, 0, 0]
    assert fill_from([("Verse", False), ("Verse", True)]) == [None, None]  # nothing earlier to play
    assert fill_from([("A", True), ("B", True), ("A", False)]) == [None, None, 0]
    assert fill_from([(None, True), (None, False), ("", False)]) == [None, None, None]
    assert fill_from([("Verse 1", False), ("Verse 2", False)]) == [None, None]  # only one with chords
    assert fill_from([]) == []


def test_the_forms():
    assert song_form(["A", "Ending 1", "Ending 2", "B", "A"], [None] * 5) == "AABA"
    assert song_form(["A", "B", "A", "C"], [None] * 4) == "ABAC"
    assert song_form(["Verse"], ["the 12-bar blues"]) == "12-bar"
    assert song_form(["Verse", "Chorus"], [None, None]) is None


def test_a_form_leaves_out_the_intro_coda_and_endings_and_needs_every_other_section_a_letter():
    assert song_form(["Intro", "A", "A", "B", "A", "Coda"], [None] * 6) == "AABA"
    assert song_form(["[A]", "A", "B", "A"], [None] * 4) == "AABA"
    assert song_form([None, "B", "Ending 1", "Ending 2"], [None] * 4) is None  # an unlabelled section is no letter
    assert song_form(["A", "B", "A"], [None] * 3) is None
    assert song_form(["A", "A", "B", "A", "A"], [None] * 5) is None
    assert song_form(["A", "Ending 2", "B", "A"], [None] * 4) is None  # an Ending 2 with no Ending 1 repeats nothing
    assert song_form([], []) is None
    assert song_form(["A", "B"], [None, "the 12-bar blues"]) == "12-bar"


def test_a_loop_plays_as_often_as_its_sections_repeat_it_across_the_song():
    assert plays([("I V vi IV", 2), ("I IV", 1), ("I V vi IV", 3)]) == {"I V vi IV": 5, "I IV": 1}
    assert plays([]) == {}


@pytest.mark.parametrize("label", ["Verse ๒", "Coro ২", "Verse ١٢", "Verse ፩", "Chorus ᧚"])
def test_a_number_is_ascii_digits_alone_another_scripts_digit_is_none_and_never_raises(label):
    assert section_number(label) is None
    fill_from([("Verse 1", True), (label, False)])


LONG_MAX = 9223372036854775807  # Sections.kt reads a number past a Long as Long.MAX_VALUE


@pytest.mark.parametrize("label, number", [
    ("Verse " + "1" * 5000, LONG_MAX), ("Verse " + "0" * 4999 + "2", 2), ("Verse 12345678901234567890", LONG_MAX),
    ("Verse 9223372036854775807", LONG_MAX), ("Verse 9223372036854775808", LONG_MAX),
    ("Verse 9223372036854775806", LONG_MAX - 1), ("Verse 00000000000000000000007", 7)],
    ids=["5000-ones", "5000-digits-zeros-then-2", "20-digits", "long-max", "long-max-plus-1", "long-max-less-1",
         "zeros-then-7"])
def test_a_number_past_a_long_is_the_phones_long_max_and_never_raises(label, number):
    assert section_number(label) == number
    fill_from([("Verse 1", True), (label, False)])


@pytest.mark.parametrize("label, kind, number", [
    ("Coro (2 veces)", "chorus", None), ("Chorus 2 times", "chorus", None), ("Coro 1 vez", "chorus", None),
    ("CORO (3 VECES)", "chorus", None), ("Verse 2 (2 times)", "verse", 2), ("Chorus 2 timestamp", "chorus", 2),
    ("Estribillo 2 veces 3", "chorus", 3)])
def test_a_number_before_vez_veces_or_times_is_a_repeat(label, kind, number):
    assert (section_kind(label), section_number(label)) == (kind, number)


def test_a_heading_alone_stays_as_written_and_repeated_ones_are_numbered():  # Review Focus 4
    assert part_names(["Intro", "Chorus", "Verse 1", " chorus ", None, "CHORUS", ""]) == [
        "Intro", "Chorus 1", "Verse 1", "chorus 2", "Section 5", "CHORUS 3", "Section 7"]


def test_a_group_that_would_meet_another_name_or_ends_in_a_digit_takes_brackets():
    assert part_names(["Chorus", "Chorus", "Chorus 2"]) == ["Chorus (1)", "Chorus (2)", "Chorus 2"]
    assert part_names(["Verse 1", "Verse 1", "Bridge"]) == ["Verse 1 (1)", "Verse 1 (2)", "Bridge"]


def test_a_chinese_heading_is_never_turned_to_the_other_script():
    assert part_names(["副歌", "主歌", "副歌"]) == ["副歌 1", "主歌", "副歌 2"]


def test_every_name_is_its_own():
    names = part_names(["Chorus", "Chorus 1", "Chorus", "Bridge", "Bridge"])
    assert len({fold(n) for n in names}) == len(names)
