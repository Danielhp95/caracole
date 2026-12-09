"""caracole.viewer.colours: a section's harmonic colours, found in its folded loop played twice across the song, as
rules stated as data; every rule matches its loop and misses one a chord away."""

from __future__ import annotations

from pathlib import Path

import pytest

from caracole.progressions import sheet_progressions
from caracole.viewer.colours import COLOURS, JAZZ, Rule, colours_of
from caracole.viewer.harmony import progression_key
from caracole.viewer.theory import Key, parse_key

C = Key(0, "ionian")
Am = Key(9, "aeolian")
SPEC = Path(__file__).resolve().parents[1] / "docs/superpowers/specs/2026-12-08-harmonic-sections.md"


def loop(text: str, repeats: int = 2, **more) -> dict:
    numerals = text.split()
    return {"numerals": numerals, "repeats": repeats, "key": progression_key(numerals), **more}


def heard(text: str, key: Key = C, *, uncertain: bool = False, auto: bool = False, ireal: bool = False,
          bass=()) -> list[str]:
    return colours_of([loop(text)], key, uncertain=uncertain, auto=auto, ireal=ireal, bass=bass)[0]


# The plan's tests (Task 14, with the steering after Milestone 3: a Key and ``uncertain``).

def test_a_colour_needs_its_loop_played_twice():
    once = [{"numerals": ["I", "♭VII", "IV", "I"], "repeats": 1, "key": "I IV ♭VII"}]
    twice = [dict(once[0], repeats=2)]
    assert "double-plagal" not in colours_of(once, C, uncertain=False, auto=False, ireal=False)[0]
    assert "double-plagal" in colours_of(twice, C, uncertain=False, auto=False, ireal=False)[0]


def test_two_sections_with_one_loop_count_together():
    s = {"numerals": ["i", "♭VII", "♭VI", "♭VII"], "repeats": 1, "key": "i ♭VI ♭VII ♭VII"}
    assert "aeolian-shuttle" in colours_of([s, dict(s, filled=True)], Am, uncertain=False, auto=False,
                                           ireal=False)[1]
    assert colours_of([s, dict(s, key="another loop")], Am, uncertain=False, auto=False, ireal=False) == [[], []]


def test_flat_seven_says_mixolydian_without_a_V_and_borrowed_with_one():
    assert heard("I ♭VII IV I")[:1] == ["flat-seven/mixolydian"]
    assert "flat-seven/borrowed" in heard("I ♭VII V I")


def test_flat_seven_is_borrowed_where_another_section_holds_V():
    found = colours_of([loop("I ♭VII IV I"), loop("I IV V I")], C, uncertain=False, auto=False, ireal=False)
    assert found[0][:1] == ["flat-seven/borrowed"]


def test_an_auto_sheet_has_no_bass_or_extension_colour_and_doubt_keeps_key_colours_back():
    assert "colour-chords" in heard("Imaj7 vi9 IVmaj7 V")
    assert "colour-chords" not in heard("Imaj7 vi9 IVmaj7 V", auto=True)
    assert "pedal" not in heard("I IV V I", auto=True, bass=[[0, 0, 0, 0]])
    assert heard("I ♭VII IV I", uncertain=True) == ["double-plagal"]


def test_jazz_gets_named_schemas_alone():
    assert set(heard("ii V I vi", ireal=True)) <= JAZZ
    assert "circle" in heard("ii V I vi", ireal=True)
    assert heard("I V vi IV", ireal=True) == []


# Every rule: a loop that plays it, and one a chord away that must not match.
CASES = [
    # id, key, the loop, the near miss, bass of each (None: none)
    ("flat-seven/mixolydian", C, "I ♭VII IV I", "I V IV I", None),
    ("flat-seven/borrowed", C, "I ♭VII V I", "I vii V I", None),
    ("double-plagal", C, "I ♭VII IV I", "I ♭VII V I", None),
    ("extended-plagal", C, "♭VI ♭III ♭VII IV I", "♭VI ♭III ♭VII V I", None),
    ("aeolian-shuttle", Am, "i ♭VII ♭VI ♭VII", "i ♭VII ♭VI V", None),
    ("aeolian-shuttle", Am, "i ♭VII", "i ♭VI", None),
    ("aeolian-cadence", C, "♭VI ♭VII I", "♭VI V I", None),
    ("aeolian-cadence", Am, "iv ♭VI ♭VII I", "iv ♭VI ♭VII i", None),
    ("dorian-shuttle", Am, "i IV", "i iv", None),
    ("lydian-shuttle", C, "I II", "I V/V V", None),
    ("lament", Am, "i ♭VII ♭VI V", "i ♭VII ♭VI V", ([0, 10, 8, 7], [0, 10, 9, 7])),
    ("andalusian", Am, "i ♭VII ♭VI V", "i ♭VII ♭VI v", None),
    ("minor-iv", C, "I IV iv I", "I IV vi I", None),
    ("borrowed", C, "I ♭VI IV I", "I vi IV I", None),
    ("borrowed", C, "I ii° V I", "I ii V I", None),
    ("picardy", Am, "i iv V I", "i iv V i", None),
    # A last chord written as a secondary dominant (I7 going round to iv) is no brightened tonic, an ending.
    ("picardy", Am, "i iv V7 I", "i iv V7 V7/iv", None),
    ("doo-wop", C, "I vi IV V", "I vi ii V", None),
    ("axis", C, "I V vi IV", "I V vi ii", None),
    ("axis", C, "vi IV I V", "vi IV ii V", None),
    ("axis", Am, "i ♭VI ♭III ♭VII", "i ♭VI ♭III V", None),
    ("hopscotch", C, "IV V vi I", "IV V iii I", None),
    ("royal-road", C, "IV V iii vi", "IV V I vi", None),
    ("circle", C, "vi ii V I", "vi ii V IV", None),
    ("chromatic-mediant", C, "I ♭VI IV I", "I vi IV I", None),
    # In a minor key its own V is no chromatic chord: ♭III–V is the key's.
    ("chromatic-mediant", Am, "i ♭VI IV i", "i ♭III V i", None),
    ("neo-riemannian", C, "I ♭VI iv I", "I ♭VI ii I", None),
    # In a minor key v–V is the key's own; a diminished chord takes no part in P, L or R.
    ("neo-riemannian", Am, "i iv IV i", "i v V i", None),
    ("neo-riemannian", C, "I ii II I", "I ii° II I", None),
    ("secondary-dominant", C, "I V/vi vi IV", "I iii vi IV", None),
    ("tritone-sub", C, "ii7 ♭II7 I", "ii7 ♭II I", None),
    ("backdoor", C, "iv7 ♭VII7 I", "ii7 ♭VII7 I", None),
    ("ii-v-chain", C, "iii7 V7/ii ii7 V7", "iii7 vi7 ii7 V7", None),
    ("deceptive", C, "I ii V vi", "I ii V iii", None),
    # No V–vi where a loop on vi comes round again: its seam is no cadence.
    ("deceptive", C, "ii IV V vi", "vi I V", None),
    ("deceptive", Am, "i iv V ♭VI", "♭VI iv V", None),
    ("retrogression", C, "I V IV I", "I IV V I", None),
    ("colour-chords", C, "Imaj7 vi9 IVmaj7 V", "I7 vi7 IV7 V7", None),
    ("colour-chords", C, "Isus4 I IV V", "I IV V7 I", None),
    ("pedal", C, "I IV V I", "I IV V I", ([0, 0, 0, 0], [0, 0, 5, 0])),
    ("blues", C, "I7 IV7 I7 V7 IV7 I7", "I IV I V IV I", None),
]


@pytest.mark.parametrize("colour, key, hit, miss, bass", CASES, ids=[f"{c[0]}:{c[2]}" for c in CASES])
def test_every_rule_matches_its_loop_and_misses_one_a_chord_away(colour, key, hit, miss, bass):
    with_bass, without = bass or ((), ())
    assert colour in heard(hit, key, bass=[with_bass] if bass else ())
    assert colour not in heard(miss, key, bass=[without] if bass else ())


# A chord with no third (sus2, sus4, a power chord) borrows nothing: a colour that turns on a chord's third needs it
# written.
NO_THIRD = [
    ("borrowed", C, "I Vsus4 vi IV"),
    ("minor-iv", C, "I IVsus2 vi V"),
    ("borrowed", C, "I IVsus2 vi V"),
    ("borrowed", C, "I V5 IV I"),
    ("dorian-shuttle", Am, "i IVsus4"),
    ("picardy", Am, "i iv V I5"),
    ("deceptive", C, "I ii V vi5"),
]


@pytest.mark.parametrize("colour, key, miss", NO_THIRD, ids=[f"{c[0]}:{c[2]}" for c in NO_THIRD])
def test_a_colour_of_a_chords_third_misses_a_chord_with_none(colour, key, miss):
    assert colour not in heard(miss, key)


def test_every_rule_has_a_case():
    assert {c[0].split("/")[0] for c in CASES} == {r.id for r in COLOURS}


def test_a_rule_waits_for_its_mode():
    assert "aeolian-shuttle" not in heard("i ♭VII ♭VI ♭VII", C)  # a major key's numerals: no shuttle
    assert "andalusian" not in heard("i ♭VII ♭VI V", C)
    assert "flat-seven/mixolydian" not in heard("i ♭VII ♭VI ♭VII", Am)  # ♭VII is a minor key's own
    assert "doo-wop" not in heard("I vi IV V", Am)


def test_the_bass_rules_never_fire_without_the_bass():
    assert "lament" not in heard("i ♭VII ♭VI V", Am)
    assert "pedal" not in heard("I IV V I")
    assert heard("I V vi IV", bass=None) == ["axis"]  # type: ignore[arg-type]


# Task 16b: the rule flaws the precision check found.

CM = Key(0, "mixolydian")


def test_borrowed_is_ionians_alone_a_mode_with_the_chord_its_own_borrows_nothing():
    assert "borrowed" in heard("I ♭VII IV I")
    assert "borrowed" not in heard("I ♭VII IV I", CM)
    assert "borrowed" not in heard("I ♭VII IV I", Key(0, "lydian"))
    in_mixolydian = colours_of([loop("I ♭VII IV I", **{"in": "C Mixolydian"})], C, uncertain=False, auto=False,
                               ireal=False)[0]
    assert "borrowed" not in in_mixolydian
    assert "flat-seven/mixolydian" in heard("I ♭VII IV I", CM)


def test_the_flat_sevens_V_is_a_V_written_with_its_third_in_the_songs_own_key():
    def first(*sections: dict) -> list[str]:
        return colours_of(list(sections), C, uncertain=False, auto=False, ireal=False)[0]

    assert first(loop("I ♭VII IV I"), loop("I IV V I"))[:1] == ["flat-seven/borrowed"]
    assert first(loop("I ♭VII IV I"), loop("I IV V5 I"))[:1] == ["flat-seven/mixolydian"]
    assert first(loop("I ♭VII IV I"), loop("I IV Vsus4 I"))[:1] == ["flat-seven/mixolydian"]
    assert first(loop("I ♭VII IV I"), loop("I IV V I", **{"in": "G major"}))[:1] == ["flat-seven/mixolydian"]


def test_deceptive_waits_for_a_cadence_not_the_seam_of_a_loop_on_vi():
    def once(text: str) -> list[str]:
        return colours_of([loop(text, 1), loop(text, 1)], C, uncertain=False, auto=False, ireal=False)[0]

    assert "deceptive" in once("I ii V vi I ii V vi")
    assert "deceptive" not in once("vi I V vi I V vi")  # Am C G, home on vi
    assert "deceptive" not in heard("vi I V")
    assert "deceptive" in heard("I ii V vi")


def test_every_struck_colour_is_a_colour_and_the_chips_are_the_six_shipped():
    import json
    from importlib.resources import files

    from caracole.viewer.colours import CHIPS, SHARES_FILE

    shares = json.loads(files("caracole.viewer").joinpath(SHARES_FILE).read_text("utf-8"))
    assert set(shares["struck"]) <= {rule.id for rule in COLOURS}
    assert all(isinstance(why, str) and why for why in shares["struck"].values())
    assert {"flat-seven", "borrowed", "chromatic-mediant", "neo-riemannian", "deceptive",
            "retrogression"} <= set(shares["struck"])
    assert CHIPS == ("aeolian-shuttle", "andalusian", "axis", "royal-road", "circle", "colour-chords")


def test_the_rules_mended_on_2026_12_09_stay_struck_and_say_they_wait_for_a_check_by_hand():
    from caracole.viewer.colours import CHIPS, SHARES

    for colour in ("chromatic-mediant", "deceptive", "neo-riemannian"):
        why = SHARES["struck"][colour]
        assert colour not in CHIPS
        assert why.endswith("; the rule was mended on 2026-12-09 and waits for a new check by hand"), why


def test_the_flat_sevens_sub_labels_are_one_tuple_each_named_by_its_heading():
    from caracole.viewer.colours import SUB_LABELS

    assert SUB_LABELS == (("flat-seven/mixolydian", "♭VII, Mixolydian"), ("flat-seven/borrowed", "♭VII, borrowed"))
    found = {c for loop_ in ("I ♭VII IV I", "I ♭VII V I") for c in heard(loop_) if c.startswith("flat-seven")}
    assert found == {sub for sub, _ in SUB_LABELS}


def test_the_longest_match_wins():
    assert "double-plagal" not in heard("♭VI ♭III ♭VII IV I")  # within the chain of fourths
    assert "deceptive" not in heard("I V vi IV")  # V–vi within the axis loop
    assert "aeolian-cadence" not in heard("i ♭VII ♭VI ♭VII", Am)  # ♭VI–♭VII–i within the shuttle played round
    assert "deceptive" not in heard("IV V vi I")  # within hopscotch


def test_a_run_in_a_section_played_once_counts_where_it_ends_the_section_or_is_played_twice():
    def once(text: str) -> list[str]:
        return colours_of([loop(text, 1), loop(text, 1)], C, uncertain=False, auto=False, ireal=False)[0]

    assert "double-plagal" in once("V ♭VII IV I")
    assert "double-plagal" not in once("♭VII IV I V")
    assert "double-plagal" in once("♭VII IV I V ♭VII IV I vi")
    # Played round, a run may cross the seam where the cycle starts again.
    assert "double-plagal" in heard("I ♭VII IV")


def test_doubt_keeps_back_the_key_colours_and_keeps_the_loop_names():
    assert "axis" in heard("I V vi IV", uncertain=True)
    assert "aeolian-shuttle" in heard("i ♭VII ♭VI ♭VII", Am, uncertain=True)
    for text, key, colour in [("i IV", Am, "dorian-shuttle"), ("I ♭VI IV I", C, "borrowed"),
                              ("I V/vi vi IV", C, "secondary-dominant"), ("I V IV I", C, "retrogression"),
                              ("♭VI ♭VII I", C, "aeolian-cadence"), ("iv7 ♭VII7 I", C, "backdoor")]:
        assert colour in heard(text, key)
        assert colour not in heard(text, key, uncertain=True)


def test_a_minor_section_inside_a_major_song_is_read_in_its_own_key():
    verse = loop("I V vi IV")
    bridge = loop("i ♭VII ♭VI ♭VII", **{"in": "A minor"})
    found = colours_of([verse, bridge], C, uncertain=False, auto=False, ireal=False)
    assert "axis" in found[0]
    assert "aeolian-shuttle" in found[1]
    assert "flat-seven/mixolydian" not in found[1] and "borrowed" not in found[1]
    # The same numerals with no key of their own are read in C major: no shuttle, a borrowed ♭VII.
    alone = colours_of([verse, loop("i ♭VII ♭VI ♭VII")], C, uncertain=False, auto=False, ireal=False)
    assert "aeolian-shuttle" not in alone[1]
    assert "borrowed" in alone[1]


def test_a_sheet_with_a_stated_key_is_read_in_it():
    cho = "{title: x}\n[G]a [F]b [C]c [G]d [F]b [C]c [G]e\n"
    in_g = sheet_progressions(cho, "G", "tab")
    assert colours_of(in_g["sections"], parse_key(in_g["key"]), uncertain=False, auto=False,
                      ireal=False)[0][:2] == ["flat-seven/mixolydian", "double-plagal"]
    in_c = sheet_progressions(cho, "C", "tab")
    found = colours_of(in_c["sections"], parse_key(in_c["key"]), uncertain=False, auto=False, ireal=False)[0]
    assert "retrogression" in found
    assert not any(c.startswith("flat-seven") for c in found)


@pytest.mark.parametrize("sections", [
    None, "I V", 5, [None], ["I V"], [{}], [{"numerals": None}], [{"numerals": "I V vi IV"}],
    [{"numerals": [1, 2], "repeats": 2}], [{"numerals": [], "repeats": 2}],
    [{"numerals": ["I", "V", "vi", "IV"], "repeats": "2", "key": "I V vi IV"}],
    [{"numerals": ["I", "V", "vi", "IV"], "repeats": True, "key": 5}],
    [{"numerals": ["I", "V", "vi", "IV"], "repeats": 2.0, "in": 7}],
    [{"numerals": ["I", "zzz", "", "IV"], "repeats": 2, "in": "nothing"}],
])
def test_a_record_an_older_caracole_wrote_reads_as_no_colours_and_never_raises(sections):
    found = colours_of(sections, C, uncertain=False, auto=False, ireal=False, bass=[[None, "x", 3.0]])
    assert found == ([[] for _ in sections] if isinstance(sections, (list, tuple)) else [])


def test_odd_members_beside_good_ones_are_read_as_none():
    good = loop("I V vi IV", **{"in": 7, "kind": 3, "filled": "yes"})
    assert colours_of([good], C, uncertain=False, auto=False, ireal=False, bass="nope") == [["axis"]]
    assert colours_of([good], "C major", uncertain=False, auto=False, ireal=False) == [[]]  # type: ignore[arg-type]
    assert colours_of([good], None, uncertain=False, auto=False, ireal=False) == [[]]  # type: ignore[arg-type]


def test_the_rules_are_data():
    ids = [r.id for r in COLOURS]
    assert len(ids) == len(set(ids))
    assert ids[0] == "flat-seven"
    assert JAZZ <= set(ids)
    for rule in COLOURS:
        assert isinstance(rule, Rule)
        assert rule.kind in ("loop", "run", "chord", "pair", "falls", "ending", "quality", "bass", "count", "blues")
        assert rule.mode in ("major", "minor", "any", "ionian")
        assert rule.needs in ("key", "bass", "extension", None)
        assert rule.heard_as.startswith("often heard as ")
        assert rule.pattern and rule.name and rule.source
    assert {r.id for r in COLOURS if r.needs == "bass"} == {"lament", "pedal"}
    assert {r.id for r in COLOURS if r.mode == "ionian"} == {"borrowed"}


@pytest.mark.skipif(not SPEC.exists(), reason="the spec is in docs/, which the package's build leaves out")
def test_each_rules_source_and_how_it_is_heard_are_the_specs():
    spec = SPEC.read_text("utf-8")
    for rule in COLOURS:
        assert rule.source in spec, rule.id
        assert rule.heard_as.removeprefix("often heard as ") in spec, rule.id


# Task 15: the chips, from the dry run's shares of the library.

def test_a_chip_ships_between_two_and_twenty_five_percent():
    from caracole.viewer.colours import _chips

    shares = {"songs": 200, "counts": {"axis": 60, "flat-seven": 30, "lament": 3, "blues": 4}}
    assert _chips(shares) == ("flat-seven", "blues")
    assert _chips({"songs": 0, "counts": {}}) == ()


def test_the_edges_are_inclusive_and_a_chip_comes_in_the_rules_order():
    from caracole.viewer.colours import HIGH_PERMILLE, LOW_PERMILLE, _chips

    assert (LOW_PERMILLE, HIGH_PERMILLE) == (20, 250)
    shares = {"songs": 1000, "counts": {"blues": 20, "axis": 250, "doo-wop": 19, "circle": 251}}
    assert _chips(shares) == ("axis", "blues")


def test_a_struck_colour_is_no_chip():
    from caracole.viewer.colours import _chips

    shares = {"songs": 100, "counts": {"axis": 10, "deceptive": 10}, "struck": {"deceptive": "precision 600‰"}}
    assert _chips(shares) == ("axis",)


def test_shares_of_odd_types_give_no_chip_and_never_raise():
    from caracole.viewer.colours import _chips

    for shares in ({}, {"songs": "200"}, {"songs": True, "counts": {"axis": 1}}, {"songs": 100, "counts": []},
                   {"songs": 100, "counts": {"axis": "10", "blues": True, "circle": -5}}, [], None):
        assert _chips(shares) == ()


def test_chips_are_read_from_the_committed_shares_file():
    import json
    from importlib.resources import files

    from caracole.viewer.colours import CHIPS, SHARES_FILE, _chips

    shares = json.loads(files("caracole.viewer").joinpath(SHARES_FILE).read_text("utf-8"))
    assert set(shares) >= {"measured", "songs", "counts", "struck"}
    assert CHIPS == _chips(shares)
    assert set(shares["counts"]) <= {rule.id for rule in COLOURS}
    assert not set(CHIPS) & set(shares["struck"])
