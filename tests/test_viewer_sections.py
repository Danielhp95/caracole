"""caracole.viewer.sections: a section's label read as its kind in every language the library has, and its
number; a label it doesn't know is kept as unknown, never dropped."""

from __future__ import annotations

import pytest

from caracole.normalize import fold
from caracole.viewer.sections import _FOLDED, KINDS, LETTERS, MODIFIERS, SYNONYMS, section_kind, section_number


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
