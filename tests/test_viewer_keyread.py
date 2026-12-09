"""caracole.viewer.keyread: the one key reader, the tonic first and then its mode, a blues pass,
lifts found before any key work, a key for a section only when its tonic holds it whole, and the
margin and doubt in whole numbers."""

from __future__ import annotations

import pytest

from caracole.viewer.keyread import Lift, find_lifts, read_key, section_keys
from caracole.viewer.theory import Key, parse_chord, scale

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
    assert (blues.score, blues.margin, blues.uncertain) == (280, 48, False)  # in eighths of a weight
    vamp = read_key([_section("C F C F C F")])
    assert (vamp.key, vamp.score, vamp.margin, vamp.uncertain) == (Key(5, "ionian"), 228, 12, True)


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
    # A lone diminished chord is no tonic's root weight, though it opens the song: the key that
    # holds it as its vii (C major) reads it, in doubt: a reading, no lift, no crash.
    alone = read_key([[(parse_chord("Bdim"), 1)]])
    assert (alone.key, alone.fit, alone.lifts, alone.blues) == (Key(0, "ionian"), 1000, (), False)
    assert alone.uncertain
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
    # Cut in 8 bars, no lift either and no shift carried on, and a key of C major's notes: the
    # sections that start on ii no longer each count for the tonic.
    halves = read_key([_section(s) for s in SATIN_DOLL])
    assert halves.lifts == () and _notes(halves.key) == C_MAJOR_NOTES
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
    r = read_key([_section("E7 A Gm E D7")])
    assert r.second is not None and (r.margin, r.uncertain) == (0, True)


# --- every song shape the reviews probed, in one table ----------------------------------------------

POP_VERSE, POP_CHORUS = "C G Am F C G Am F", "F G Em Am F G Em Am"  # a chorus that starts on IV
MINOR_VERSE, RELATIVE_CHORUS = "Am G F E Am G F E Am", "C G Am F C G F G"  # A minor, its chorus on C
C_MAJOR_NOTES = frozenset({0, 2, 4, 5, 7, 9, 11})
# A turnaround looped is no blues. Begun on its ii7 and played whole, it reads as the Dorian vamp "Dm7 G" does: the
# start of a loop played whole counts its whole weight (read_flat), and Dm7 G7 hold D Dorian's notes.
TURNAROUNDS = [("C A7 Dm7 G7 ", Key(0, "ionian")), ("Dm7 G7 Cmaj7 A7 ", Key(2, "dorian")),
               ("G E7 Am7 D7 ", Key(7, "ionian"))]
AABA_A, AABA_B = "Cmaj7 Am7 Dm7 G7", "E7 A7 D7 G7"  # an iReal Pro chart's A and its bridge
MINOR_BLUES = "Am7 Am7 Am7 A7 Dm7 Dm7 Am7 Am7 E7 Dm7 Am7 E7"
BLUES_IN_A = "A7 A7 A7 A7 D7 D7 A7 A7 E7 D7 A7 E7"
BLUES_IN_POWER_CHORDS = "A5 A5 A5 A5 D5 D5 A5 A5 E5 D5 A5 E5"


def _notes(key: Key) -> frozenset:
    return frozenset(scale(key))


SHAPES = [  # (id, sections as chord names, what the reading must be)
    *[(f"case {names}", [names], {"key": Key(t, m), "blues": b}) for names, (t, m, b) in CASES],
    ("blues in C", ["C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7"], {"key": Key(0, "ionian"), "blues": True}),
    ("Dm7 G", ["Dm7 G Dm7 G"], {"key": Key(2, "dorian")}),
    ("pop V CH V CH CH, chorus on IV", [POP_VERSE, POP_CHORUS, POP_VERSE, POP_CHORUS, POP_CHORUS],
     {"key": Key(0, "ionian"), "certain": True}),
    ("pop V CH V CH, chorus on IV", [POP_VERSE, POP_CHORUS, POP_VERSE, POP_CHORUS],
     {"key": Key(0, "ionian"), "certain": True}),
    *[(f"pop chorus {chorus}", [POP_VERSE, chorus, POP_VERSE, chorus],
       {"key": Key(0, "ionian"), "sections": (None,) * 4})
      for chorus in ("Am F C G", "Am G F G", "F C G Am", "F G C Am", "F G Am", "Dm G C Am")],
    ("Eb bridge", ["C Am F G C Am F G", "Eb Cm Ab Bb Eb Cm Ab Bb Eb", "C Am F G C Am F G"],
     {"key": Key(0, "ionian"), "sections": (None, Key(3, "ionian"), None)}),
    ("last chorus a semitone up", ["C G Am F C G Am F Db Ab Bbm Gb Db Ab Bbm Gb"],
     {"key": Key(0, "ionian"), "lifts": (Lift(0, 8, 1),)}),
    ("chorus a tone up", [VERSE, CHORUS_UP], {"key": Key(0, "ionian"), "lifts": (Lift(1, 0, 2),)}),
    ("V CHup V", [VERSE, CHORUS_UP, VERSE],
     {"key": Key(0, "ionian"), "lifts": (Lift(1, 0, 2, until=2),), "sections": (None,) * 3}),
    ("V CHup V CHup", [VERSE, CHORUS_UP, VERSE, CHORUS_UP],
     {"key": Key(0, "ionian"), "lifts": (Lift(1, 0, 2, until=2), Lift(3, 0, 2)), "sections": (None,) * 4}),
    ("two lifts", [VERSE, "Db Ab Bbm Gb Db Ab Bbm Gb", "D A Bm G D A Bm G"],
     {"key": Key(0, "ionian"), "lifts": (Lift(1, 0, 1), Lift(2, 0, 1))}),
    ("V CHup V bridge", [VERSE, CHORUS_UP, VERSE, "Eb Cm Ab Bb Eb Cm Ab Bb Eb"],
     {"key": Key(0, "ionian"), "sections": (None, None, None, Key(3, "ionian"))}),
    ("Satin Doll, 16 bars", [f"{a} {b}" for a, b in zip(SATIN_DOLL[::2], SATIN_DOLL[1::2])],
     {"family": C_MAJOR_NOTES, "lifts": ()}),
    ("Satin Doll, 8 bars", SATIN_DOLL, {"family_or_doubt": C_MAJOR_NOTES, "lifts": ()}),
    ("diminished alone", ["Bdim Ddim Fdim"], {"certain": False}),
    ("blues tonic outscored", ["E7 A Gm E D7"], {"margin": 0, "certain": False}),
    # The blues pass counts a blues's own chords alone: on I, IV and V with a major third or none (a power chord),
    # its I major or dominant. A turnaround's secondary dominants (I VI7 ii7 V7: D's ii is no I, its A7 its V) and
    # an AABA standard's bridge of them are no blues; nor is a minor blues, read in its minor.
    *[(f"turnaround {names}", [names * 4], {"key": key, "blues": False}) for names, key in TURNAROUNDS],
    ("AABA, a bridge of secondary dominants", [AABA_A, AABA_A, AABA_B, AABA_A],
     {"key": Key(0, "ionian"), "blues": False, "sections": (None,) * 4}),
    ("minor blues", [MINOR_BLUES], {"key": Key(9, "aeolian"), "blues": False}),
    ("blues in A", [BLUES_IN_A], {"key": Key(9, "ionian"), "blues": True, "certain": True}),
    ("blues in A, power chords and a seventh turnaround", [BLUES_IN_POWER_CHORDS.replace("E5 D5 A5 E5", "E7 D7 A5 E7")],
     {"key": Key(9, "ionian"), "blues": True, "certain": True}),
    # Power chords alone sound no dominant seventh, which the blues pass asks two of: a 12-bar read in A, its mode
    # the one that holds it.
    ("12-bar in power chords", [BLUES_IN_POWER_CHORDS], {"key": Key(9, "ionian"), "blues": False, "certain": True}),
    # Minor keys: natural minor's cadences (bVII-i, bVI-bVII-i, iv-i, v-i) and its harmonic V7-i. A Dorian vamp
    # (Dm G) and the loop Am F C G (A minor) are pinned above.
    ("minor i bVI bVII", ["Am F G Am F G Am F G"], {"key": Key(9, "aeolian"), "certain": True}),
    ("minor i bVII bVI bVII", ["Am G F G Am G F G"], {"key": Key(9, "aeolian"), "certain": True}),
    ("minor i iv v i", ["Am Dm Em Am Am Dm Em Am"], {"key": Key(9, "aeolian"), "certain": True}),
    # The Aeolian cadence looped from its bVI or bVII, every chord as long: the minor it arrives at, not the
    # Lydian bVI or the Mixolydian bVII it starts on.
    ("Aeolian loop from bVI, twice", ["F G Am F G Am"], {"key": Key(9, "aeolian"), "certain": True}),
    ("Aeolian loop from bVI, three times", ["F G Am F G Am F G Am"], {"key": Key(9, "aeolian"), "certain": True}),
    ("Aeolian loop from bVII, twice", ["G F Am G F Am"], {"key": Key(9, "aeolian"), "certain": True}),
    ("minor i bIII bVII i", ["Am C G Am Am C G Am"], {"key": Key(9, "aeolian"), "certain": True}),
    # The Andalusian cadence can be heard on its V as Phrygian: A minor, a doubtful reading accepted.
    ("Andalusian i bVII bVI V", ["Am G F E Am G F E Am"], {"key": Key(9, "aeolian")}),
    ("harmonic minor V7-i", ["Am Dm Am E7 Am Dm E7 Am", "F Dm E7 Am F Dm E7 Am"],
     {"key": Key(9, "aeolian"), "certain": True}),
    ("minor verse, chorus on the relative major", [*[MINOR_VERSE, RELATIVE_CHORUS] * 2, MINOR_VERSE],
     {"key": Key(9, "aeolian"), "certain": True, "sections": (None,) * 5}),
    # The verse ends on V and the chorus's C collects V-I credit: still A minor, a doubtful reading accepted.
    ("minor verse on V, chorus on the relative major", [*["Am G F G Am G F E", RELATIVE_CHORUS] * 2,
                                                        "Am G F G Am G F E"],
     {"key": Key(9, "aeolian"), "sections": (None,) * 5}),
]


def shape_misses(sections: list[str], want: dict) -> list[str]:
    """What the reading of ``sections`` gets wrong against ``want``: none when it is right."""
    r = read_key([_section(s) for s in sections])
    got = {"key": r.key, "blues": r.blues, "certain": not r.uncertain, "sections": r.sections,
           "lifts": r.lifts, "margin": r.margin}
    misses = [f"{k} {got[k]!r}, not {v!r}" for k, v in want.items() if k in got and got[k] != v]
    if "family" in want and _notes(r.key) != want["family"]:
        misses.append(f"key {r.key!r} out of the family")
    if "family_or_doubt" in want and _notes(r.key) != want["family_or_doubt"] and not r.uncertain:
        misses.append(f"key {r.key!r} out of the family, and certain")
    return misses


@pytest.mark.parametrize("sections, want", [s[1:] for s in SHAPES], ids=[s[0] for s in SHAPES])
def test_every_shape_the_reviews_probed_reads_as_it_should(sections, want):
    assert shape_misses(sections, want) == []


# --- what a lift's end can't see -------------------------------------------------------------------


def test_a_sheet_of_one_section_finds_no_lift_that_comes_back_down():
    # A lift runs to its section's end and ends only at a section's start: in one section, the
    # chorus a tone up and the verse back home after it are no one loop a tone up, so no lift.
    one = _section(f"{VERSE} {CHORUS_UP} {VERSE}")
    assert find_lifts([one]) == ()
    assert find_lifts([_section(f"{VERSE} {CHORUS_UP}")]) == (Lift(0, 8, 2),)


def test_a_lift_that_never_ends_adds_to_a_later_one():
    # A semitone up and then a semitone more: the third section is read two down, by both.
    r = read_key([_section(VERSE), _section("Db Ab Bbm Gb Db Ab Bbm Gb"), _section("D A Bm G D A Bm G")])
    assert r.lifts == (Lift(1, 0, 1), Lift(2, 0, 1)) and all(x.until is None for x in r.lifts)


def test_a_tonic_with_no_chord_but_diminished_ones_is_in_doubt():
    r = read_key([_section("Bdim Ddim Fdim")])
    assert (r.margin, r.uncertain) == (0, True)
    assert read_key([[(parse_chord("Bdim"), 1)]]).uncertain


CADENCES_IN_C = "F C G C F C G C C G Am F C G F C".split()  # three G→C, ends on C, starts on IV


def test_a_flat_reading_gives_its_start_no_more_than_half_the_song():
    """A song read with no sections (the page's guessed key, keys.py's, an auto sheet's) is read
    as the same chords cut in two halves are: its first chord's root doesn't win by the start alone;
    a lone loop starting on vi still reads its minor."""
    from caracole.viewer.keyread import read_flat

    flat = read_flat([(parse_chord(n), 1) for n in CADENCES_IN_C])
    halves = read_key([[(parse_chord(n), 1) for n in CADENCES_IN_C[:8]],
                       [(parse_chord(n), 1) for n in CADENCES_IN_C[8:]]])
    assert flat is not None and halves is not None
    assert flat.key == halves.key == Key(0, "ionian")
    assert read_flat([(parse_chord(n), 1) for n in "Am F C G".split()]).key.tonic == 9


def test_the_shipped_estimators_read_a_song_starting_on_iv_in_its_cadences_key():
    from caracole import keys
    from caracole.viewer import theory

    assert theory.estimate_key([parse_chord(n) for n in CADENCES_IN_C]) == Key(0, "ionian")
    assert keys.estimate_key(CADENCES_IN_C) == "C"


# --- the readings with no sections scale with the weights ------------------------------------------


@pytest.mark.parametrize("sections, want", [s[1:] for s in SHAPES], ids=[s[0] for s in SHAPES])
def test_a_flat_reading_is_the_same_at_any_weight_a_chord(sections, want):
    """theory.py weighs a chord 1 and keys.py 1000: no floor in the tonic step makes them read
    another key, or another doubt, of the same chords."""
    from caracole.viewer.keyread import read_flat

    chords = [parse_chord(n) for s in sections for n in s.split()]
    one, thousand = (read_flat([(c, w) for c in chords]) for w in (1, 1000))
    assert (thousand.key, thousand.second, thousand.uncertain) == (one.key, one.second, one.uncertain)
    assert (thousand.score, thousand.margin) == (1000 * one.score, 1000 * one.margin)


@pytest.mark.parametrize("sections, want", [s[1:] for s in SHAPES], ids=[s[0] for s in SHAPES])
def test_the_shipped_estimators_agree_on_every_shape(sections, want):
    from caracole import keys
    from caracole.viewer import theory

    names = [n for s in sections for n in s.split()]
    page = theory.estimate_key([parse_chord(n) for n in names])
    info = theory.parse_key(keys.estimate_key(names) or "")
    if info is not None:  # keys.py gives none below its MIN_FIT
        assert (info.tonic, info.mode == "aeolian") == (page.tonic, theory._major_or_minor(page).mode == "aeolian")


@pytest.mark.parametrize("names", ["F G Am F G Am", "F G Am F G Am F G Am", "G F Am G F Am"])
def test_the_shipped_estimators_read_an_aeolian_loop_begun_on_its_bvi_or_bvii_in_its_minor(names):
    from caracole import keys
    from caracole.viewer import theory

    assert theory.estimate_key([parse_chord(n) for n in names.split()]) == Key(9, "aeolian")
    assert keys.estimate_key(names.split()) == "A minor"


def test_a_minor_song_that_starts_on_its_bvi_reads_its_minor_not_a_lydian_bvi():
    """The start counts, but so does the scale that holds the chords: F Am G read from F holds
    A minor's notes, and F's own key would need Lydian's raised fourth for the G."""
    from caracole import keys
    from caracole.viewer import theory

    names = "F Am G F Am G Am G F Am".split()
    assert theory.estimate_key([parse_chord(n) for n in names]) == Key(9, "aeolian")
    assert keys.estimate_key(names) == "A minor"


@pytest.mark.parametrize("sections, key", [
    *[([names * 4], key) for names, key in TURNAROUNDS],
    ([AABA_A, AABA_A, AABA_B, AABA_A], Key(0, "ionian")),
    ([f"{AABA_A} {AABA_A}", f"{AABA_A} {AABA_A}", f"{AABA_B} {AABA_B}", f"{AABA_A} {AABA_A}"], Key(0, "ionian")),
])
def test_secondary_dominants_on_a_minor_ii_are_no_blues(sections, key):
    """A blues's I, IV and V are major or dominant: a ii7 with a V7 above and below it (C A7 Dm7 G7: D's i, iv and
    V) is a turnaround in C, no blues in D, as the flat readers, the page's and keys.py's, read it too."""
    from caracole import keys
    from caracole.viewer import theory
    from caracole.viewer.keyread import read_flat

    names = [n for s in sections for n in s.split()]
    flat = read_flat([(parse_chord(n), 1) for n in names])
    assert flat is not None and (flat.key, flat.blues) == (key, False)
    assert theory.estimate_key([parse_chord(n) for n in names]) == key
    stated = theory.parse_key(keys.estimate_key(names) or "")
    assert stated is not None and (stated.tonic, stated.mode == "aeolian") == (key.tonic, key.mode == "dorian")


def test_a_minor_blues_reads_in_its_minor_and_a_blues_in_power_chords_in_its_tonic():
    from caracole import keys
    from caracole.viewer.keyread import read_flat

    minor = read_flat(_section(f"{MINOR_BLUES} {MINOR_BLUES}"))
    assert minor is not None and (minor.key, minor.blues) == (Key(9, "aeolian"), False)
    assert keys.estimate_key(MINOR_BLUES.split()) == "A minor"
    for names in (BLUES_IN_A, BLUES_IN_POWER_CHORDS.replace("E5 D5 A5 E5", "E7 D7 A5 E7")):
        blues = read_flat(_section(names))
        assert blues is not None and (blues.key, blues.blues, blues.fit) == (Key(9, "ionian"), True, 1000)
    assert read_flat(_section(BLUES_IN_POWER_CHORDS)).key == Key(9, "ionian")
