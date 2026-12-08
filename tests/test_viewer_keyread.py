"""caracole.viewer.keyread: the one key reader, the tonic first and then its mode, a blues pass,
lifts found before any key work, a key for a section only when its tonic holds it whole, and the
margin and doubt in whole numbers."""

from __future__ import annotations

import pytest

from caracole.viewer.keyread import Lift, find_lifts, read_key, section_keys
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


def test_a_blues_fit_is_the_weight_its_i_iv_and_v_hold():
    # Its I7 and IV7 hold notes outside Ionian: a blues's fit is what its three degrees hold, at
    # least three quarters by the blues test, so a reading of tabs or audio keeps it.
    for name, tonic in (("C", 0), ("A", 9)):
        at = {"C": ("C7", "F7", "G7"), "A": ("A7", "D7", "E7")}[name]
        i, iv, v = at
        blues = read_key([_section(f"{i} {i} {i} {i} {iv} {iv} {i} {i} {v} {iv} {i} {v}")])
        assert (blues.key, blues.blues, blues.fit) == (Key(tonic, "ionian"), True, 1000)
    with_a_turn = read_key([_section("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 Am")])
    assert with_a_turn.blues and with_a_turn.fit == 1000 * 11 // 12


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


# --- lifts ---------------------------------------------------------------------------------------


def test_a_last_chorus_a_semitone_up_is_a_lift_not_a_new_key():
    names = "C G Am F C G Am F Db Ab Bbm Gb Db Ab Bbm Gb".split()
    r = read_key([[(parse_chord(n), 1) for n in names]])
    assert r.lifts == (Lift(0, 8, 1),) and r.key == Key(0, "ionian")


def test_a_lift_of_a_whole_section_and_a_tone():
    verse, chorus = "C G Am F C G Am F".split(), "D A Bm G D A Bm G".split()
    assert find_lifts([[(parse_chord(n), 1) for n in verse],
                       [(parse_chord(n), 1) for n in chorus]]) == (Lift(1, 0, 2),)


def test_a_bridge_on_other_chords_is_no_lift():
    assert find_lifts([_section("C G Am F C G Am F Dm Em F G")]) == ()


def test_a_lift_is_found_where_the_held_chord_starts_and_lifts_add_up():
    # A chord held over two lines is one chord: the lift's ``at`` is the first of them, as given.
    held = _section("C G Am F C G Am F Db Db Ab Bbm Gb")
    assert find_lifts([held]) == (Lift(0, 8, 1),)
    # Two lifts, a semitone each: the second is found on the first's chords read back.
    twice = [_section("C G Am F C G Am F"), _section("Db Ab Bbm Gb Db Ab Bbm Gb"),
             _section("D A Bm G D A Bm G")]
    r = read_key(twice)
    assert r.lifts == (Lift(1, 0, 1), Lift(2, 0, 1)) and r.key == Key(0, "ionian")


@pytest.mark.parametrize("names, want", CASES)
def test_none_of_the_plain_cases_is_lifted(names, want):
    assert read_key([_section(names)]).lifts == ()


# --- a section's own key -------------------------------------------------------------------------


def test_a_bridge_wholly_in_another_key_has_its_own():
    verse = [(parse_chord(n), 1) for n in "C Am F G C Am F G".split()]
    bridge = [(parse_chord(n), 1) for n in "Eb Cm Ab Bb Eb Cm Ab Bb Eb".split()]
    assert read_key([verse, bridge, verse]).sections == (None, Key(3, "ionian"), None)


def test_two_borrowed_chords_are_no_modulation():
    verse = [(parse_chord(n), 1) for n in "C Am F G C Ab Bb C".split()]
    assert read_key([verse]).sections == (None,)
    assert read_key([_section("C Am F G C Am F G"), verse]).sections == (None, None)


def test_a_short_section_or_a_lifted_one_has_no_key_of_its_own():
    verse, short = _section("C Am F G C Am F G"), _section("Eb Bb Eb")
    assert section_keys([verse, short], Key(0, "ionian"), ()) == (None, None)
    chorus = _section("D A Bm G D A Bm G")
    r = read_key([_section("C G Am F C G Am F"), chorus])
    assert r.lifts == (Lift(1, 0, 2),) and r.sections == (None, None)


def test_a_section_on_the_songs_tonic_in_another_mode_keeps_the_songs_key():
    verse = _section("C Am F G C Am F G")
    minor = _section("Cm Ab Bb Eb Cm Ab Bb Eb Cm")  # C minor: borrowed chords, the same tonic
    assert section_keys([verse, minor], Key(0, "ionian"), ()) == (None, None)


# --- a lift ends where the music comes back down, and a sequence is no lift -----------------------

VERSE, CHORUS_UP = "C G Am F C G Am F", "D A Bm G D A Bm G"


def test_a_verse_back_home_after_a_chorus_a_tone_up_ends_the_lift():
    r = read_key([_section(VERSE), _section(CHORUS_UP), _section(VERSE)])
    assert r.key == Key(0, "ionian") and r.sections == (None, None, None)
    assert r.lifts == (Lift(1, 0, 2, until=2),)


def test_verse_chorus_verse_chorus_lifts_each_chorus_and_reads_the_verses_home():
    r = read_key([_section(VERSE), _section(CHORUS_UP), _section(VERSE), _section(CHORUS_UP)])
    assert r.key == Key(0, "ionian") and r.sections == (None, None, None, None)
    assert r.lifts == (Lift(1, 0, 2, until=2), Lift(3, 0, 2))


def test_a_lift_that_ended_leaves_a_later_bridge_its_own_key():
    bridge = _section("Eb Cm Ab Bb Eb Cm Ab Bb Eb")
    r = read_key([_section(VERSE), _section(CHORUS_UP), _section(VERSE), bridge])
    assert r.key == Key(0, "ionian") and r.sections == (None, None, None, Key(3, "ionian"))


SATIN_DOLL = [  # in 8-bar sections, AABA
    "Dm7 G7 Dm7 G7 Em7 A7 Em7 A7", "Am7 D7 Abm7 Db7 Cmaj7 Cmaj7",
    "Dm7 G7 Dm7 G7 Em7 A7 Em7 A7", "Am7 D7 Abm7 Db7 Cmaj7 Cmaj7",
    "Gm7 C7 Gm7 C7 Fmaj7 Fmaj7", "Am7 D7 Am7 D7 Dm7 G7 Dm7 G7",
    "Dm7 G7 Dm7 G7 Em7 A7 Em7 A7", "Am7 D7 Abm7 Db7 Cmaj7 Cmaj7",
]


def test_a_two_chord_sequence_a_tone_up_is_no_lift():
    # Satin Doll: ii-V chains a tone apart are a sequence, not the song lifted.
    whole = read_key([_section(f"{a} {b}") for a, b in zip(SATIN_DOLL[::2], SATIN_DOLL[1::2])])
    assert whole.lifts == () and whole.key.tonic in (0, 2) and whole.sections[0] is None
    # Cut in 8 bars, no lift either and no shift carried on; the tonic is then in doubt, said so.
    halves = read_key([_section(s) for s in SATIN_DOLL])
    assert halves.lifts == () and halves.uncertain
    assert find_lifts([_section("Dm7 G7 Dm7 G7 Em7 A7 Em7 A7")]) == ()


# --- a chorus on the song's own notes has not modulated -------------------------------------------


@pytest.mark.parametrize("chorus", ["Am F C G", "Am G F G", "F C G Am", "F G C Am", "F G Am",
                                    "Dm G C Am"])
def test_a_chorus_the_songs_key_holds_has_no_key_of_its_own(chorus):
    # Starting on vi, IV or ii reads a relative mode on the same seven notes: nothing modulated.
    verse = _section("C G Am F C G Am F")
    r = read_key([verse, _section(chorus), verse, _section(chorus)])
    assert r.key == Key(0, "ionian") and r.sections == (None, None, None, None)


# --- the margin is never negative ------------------------------------------------------------------


def test_a_runner_up_that_scores_more_leaves_a_margin_of_0_and_doubt():
    # The blues pass keeps A as the only candidate though E, a tonic it leaves out, scores more.
    r = read_key([_section("E7 A Gm Em D7")])
    assert r.second is not None and (r.margin, r.uncertain) == (0, True)
