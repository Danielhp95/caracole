"""caracole.viewer.keyread: the one key reader, the tonic first and then its mode, a blues pass,
lifts found before any key work, a key for a section only when its tonic holds it whole, and the
margin and doubt in whole numbers."""

from __future__ import annotations

import pytest

from caracole.viewer.keyread import read_key
from caracole.viewer.theory import Key, parse_chord

CASES = [  # one section, a weight of 1 a chord -> (tonic, mode, blues)
    ("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7", (0, "ionian", True)),
    ("Dm7 G Dm7 G Dm7 G Dm7 G", (2, "dorian", False)),
    ("C G Am F C G Am F", (0, "ionian", False)),
    ("G F C G G F C G", (7, "mixolydian", False)),
    ("Am G Am G Am G", (9, "aeolian", False)),
    ("Em D C D Em D C D", (4, "aeolian", False)),
    ("Am F C G Am F C G", (9, "aeolian", False)),
    ("Am Dm E7 Am", (9, "aeolian", False)),
    ("Am D Am D", (9, "dorian", False)),
    ("C D C D", (0, "lydian", False)),
    ("C Bb F C", (0, "mixolydian", False)),
    ("E A E B7 A E", (4, "ionian", False)),
]


def _section(names: str) -> list:
    return [(parse_chord(n), 1) for n in names.split()]


@pytest.mark.parametrize("names, want", CASES)
def test_the_tonic_then_its_mode(names, want):
    r = read_key([_section(names)])
    assert (r.key.tonic, r.key.mode, r.blues) == want


def test_the_score_margin_and_doubt_are_whole_numbers():
    blues = read_key([_section("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7")])
    assert (blues.score, blues.margin, blues.uncertain) == (31, 16, False)
    vamp = read_key([_section("C F C F C F")])
    assert (vamp.key, vamp.score, vamp.margin, vamp.uncertain) == (Key(5, "ionian"), 16, 1, True)


def test_weights_count_as_long_as_the_chord_sounds():
    rows = [("Am", 1000), ("C", 20000), ("G", 4000), ("F", 4000), ("C", 20000)]
    assert read_key([[(parse_chord(n), w) for n, w in rows]]).key == Key(0, "ionian")


def test_nothing_to_read_is_none():  # Review Focus 1
    assert read_key([]) is None and read_key([[]]) is None
    # A lone diminished chord is no tonic's root weight, but it opens the song, and on B it
    # leaves the minor-third modes, of which Locrian alone holds it: a reading, no lift, no crash.
    alone = read_key([[(parse_chord("Bdim"), 1)]])
    assert (alone.key, alone.fit, alone.lifts, alone.blues) == (Key(11, "locrian"), 1000, (), False)
    assert read_key([[(parse_chord("Bdim"), 0)]]) is None  # no weight: nothing sounds
