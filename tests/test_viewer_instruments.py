"""caracole.viewer.instruments: the instruments the viewer draws chords for (guitar, the ukuleles, piano), their
shapes, the piano's voicings, the easy keys, and what a page's data carries for them; version.py's capo folded in
for an instrument that takes none."""

from __future__ import annotations

import dataclasses
import json
import re

import pytest

from caracole.viewer import build_viewer, instruments, page
from caracole.viewer.instruments import (
    BARITONE,
    FLUTE,
    GUITAR,
    HANDPAN,
    INSTRUMENTS,
    PIANO,
    RECORDER,
    UKULELE,
    UKULELE_LOW_G,
    Instrument,
    Variant,
    chord_shapes,
    easy_keys,
    entries,
    is_easy,
    named,
    piano_key,
    piano_positions,
    stacked,
    ukulele_quality,
    variant_of,
    variants_data,
)
from caracole.viewer.page import key_line_text, viewer_key
from caracole.viewer.sheet import parse_sheet
from caracole.viewer.theory import QUALITIES, Chord, Key, parse_chord
from caracole.viewer.version import Version, _shapes, for_instrument, played_key
from caracole.viewer.voicings import LICENSE_FILE, load_voicings, notes_of, plays, subset_chords_db


def data_of(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))


# --- the instruments --------------------------------------------------------------------------------------


def test_the_instruments_the_viewer_offers_in_its_menus_order():
    assert [(i.id, i.name, i.kind) for i in INSTRUMENTS] == [
        ("guitar", "Guitar", "strings"), ("ukulele", "Ukulele", "strings"),
        ("ukulele-low-g", "Ukulele, low G", "strings"), ("baritone", "Baritone ukulele", "strings"),
        ("piano", "Piano", "keys"), ("harmonica", "Harmonica", "harmonica"), ("flute", "Flute", "wind"),
        ("recorder", "Recorder", "wind"), ("whistle", "Tin whistle", "wind"), ("low-whistle", "Low whistle", "wind"),
        ("handpan", "Handpan", "pan")]
    assert GUITAR.tuning == (40, 45, 50, 55, 59, 64)  # E2 A2 D3 G3 B3 E4
    assert UKULELE.tuning == (67, 60, 64, 69)  # G4 C4 E4 A4: the G string high, re-entrant
    assert UKULELE_LOW_G.tuning == (55, 60, 64, 69)  # G3
    assert BARITONE.tuning == (50, 55, 59, 64)  # D3 G3 B3 E4: the guitar's top four
    assert [i.capo for i in INSTRUMENTS] == [True] * 4 + [False] * (len(INSTRUMENTS) - 4)
    # the recorder an octave up
    assert PIANO.tuning == () and [i.sounds for i in INSTRUMENTS] == [0] * 7 + [12] + [0] * (len(INSTRUMENTS) - 8)
    assert [i.voice for i in INSTRUMENTS[5:]] == ["reed", "flute", "recorder", "whistle", "low-whistle", "handpan"]
    assert all(i.about for i in INSTRUMENTS)


def test_an_address_names_an_instrument_or_gets_the_guitar():
    assert instruments.instrument("ukulele") is UKULELE
    assert instruments.instrument("piano") is PIANO
    assert instruments.instrument(None) is GUITAR and instruments.instrument("kazoo") is GUITAR


# --- the ukuleles' shapes -----------------------------------------------------------------------------------

# chords-db's lib/ukulele.json, cut down: its roots spelled with flats, its own standard tuning.
UKE_DOC = {
    "main": {"strings": 4, "fretsOnChord": 4, "name": "ukulele"},
    "tunings": {"standard": ["G4", "C4", "E4", "A4"]},
    "chords": {
        "Db": [{"key": "Db", "suffix": "major", "positions": [
            {"frets": [1, 1, 1, 4], "fingers": [1, 1, 1, 4], "baseFret": 1, "barres": [1]},
            {"frets": [1, 1, 1, 1], "fingers": [1, 1, 1, 1], "baseFret": 1, "barres": [1]},  # Ab Db F Bb: not Db
        ]}],
        "C": [{"key": "C", "suffix": "minor", "positions": [
            {"frets": [0, 3, 3, 3], "fingers": [0, 1, 2, 3], "baseFret": 1, "barres": []},
        ]}, {"key": "C", "suffix": "13b9", "positions": [  # a quality caracole hasn't
            {"frets": [0, 0, 0, 3], "fingers": [0, 0, 0, 3], "baseFret": 1, "barres": []},
        ]}],
    },
}


def test_chords_db_ukulele_shapes_are_read_on_its_own_tuning_with_its_roots_spelled_flat():
    data = subset_chords_db(UKE_DOC)
    assert data[""][1] == [["1114", "1114", 1, [1]]]  # Db: Ab4 Db4 F4 Db5
    assert data["m"][0] == [["0333", "0123", 1, []]]  # Cm: G4 Eb4 G4 C5
    assert "13b9" not in data and all(len(roots) == 12 for roots in data.values())


def test_every_vendored_ukulele_shape_plays_its_chord_with_the_g_string_high_or_low():
    data = load_voicings("ukulele")
    assert len(data) >= 19 and sum(len(p) for roots in data.values() for p in roots) > 800
    for quality, roots in data.items():
        assert "/" not in quality  # chords-db's ukulele has no slash chords
        for root, positions in enumerate(roots):
            assert len(positions) <= 4
            chord = Chord(root, quality)
            for position in positions:
                assert len(position[0]) == 4, position
                for inst in (UKULELE, UKULELE_LOW_G):
                    assert plays(position, chord, inst.tuning), (inst.id, quality, root, position)


def test_the_baritone_plays_the_ukuleles_shapes_a_fourth_lower_each_one_its_chord():
    # Its strings are a ukulele's a fourth lower (DGBE, the 4th string low): a ukulele's shape for the root five
    # semitones up sounds the chord on it.
    data = load_voicings("ukulele")
    for quality in data:
        for root in range(12):
            shapes = chord_shapes(BARITONE, Chord(root, quality))
            assert shapes == data[quality][(root + 5) % 12]
            for position in shapes:
                assert plays(position, Chord(root, quality), BARITONE.tuning), (quality, root, position)
    assert chord_shapes(BARITONE, Chord(7, ""))[0][0] == "0003"  # G is a ukulele's C shape
    assert notes_of(["0003", "0003", 1, []], BARITONE.tuning) == [50, 55, 59, 67]  # D3 G3 B3 G4


def test_the_ukuleles_open_shapes_come_first():
    shape = lambda name: chord_shapes(UKULELE, parse_chord(name))[0][0]  # noqa: E731
    assert [shape(n) for n in ("C", "Am", "F", "G", "Dm", "G7", "Bb", "A")] == [
        "0003", "2000", "2010", "0232", "2210", "0212", "3211", "2100"]
    assert notes_of(["0003", "0003", 1, []], UKULELE.tuning) == [67, 60, 64, 72]  # G4 C4 E4 C5
    assert notes_of(["0003", "0003", 1, []], UKULELE_LOW_G.tuning) == [55, 60, 64, 72]


def test_a_quality_the_ukulele_has_no_shapes_for_shows_its_nearest():
    assert ukulele_quality("m7") == "m7" and ukulele_quality("") == ""
    assert ukulele_quality("5") == ""  # no power chords: the plain chord
    assert ukulele_quality("9") == "7" and ukulele_quality("m9") == "m7"
    assert ukulele_quality("13") == "6"  # the first of the largest it has, as the guitar's nearest is chosen
    assert ukulele_quality("add11") == ""
    # chords-db's four-string ninths, elevenths and thirteenths leave the root out: none is kept.
    assert not {"9", "11", "13", "m9", "maj9", "5", "add11"} & set(load_voicings("ukulele"))


def test_a_slash_chord_on_a_ukulele_shows_the_plain_chord():
    assert chord_shapes(UKULELE, parse_chord("C/E")) == chord_shapes(UKULELE, parse_chord("C"))
    assert chord_shapes(UKULELE, parse_chord("Am/G")) == chord_shapes(UKULELE, parse_chord("Am"))


def test_the_ukuleles_shapes_come_with_chords_dbs_licence():
    text = LICENSE_FILE.read_text(encoding="utf-8")
    assert "voicings-ukulele.json" in text and "lib/ukulele.json" in text
    assert "df06fa7b425cf5fd29485ff6591236b3557e3fac" in text and "MIT License" in text


# --- the piano's -------------------------------------------------------------------------------------------


def test_a_piano_chord_is_its_root_position_then_two_inversions_in_the_two_octaves_from_c4():
    # No left hand (the owner's pick of 2026-12-04): each position is what the right hand plays, every note C4 to B5.
    assert piano_positions(parse_chord("C")) == [
        [60, 64, 67],  # C4 E4 G4
        [64, 67, 72],  # E4 G4 C5
        [67, 72, 76],  # G4 C5 E5
    ]
    assert piano_positions(parse_chord("Am")) == [[69, 72, 76], [60, 64, 69], [64, 69, 72]]
    assert piano_positions(parse_chord("C5")) == [[60, 67], [67, 72]]  # two notes: one inversion
    assert (instruments.LOW, instruments.HIGH) == (60, 83) and not hasattr(instruments, "BASS")


def test_a_slash_chords_bass_is_played_under_the_chord_where_it_fits_the_window():
    # C/E: E under the chord, the chord an octave up where E3 is out of the window; its 1st inversion has E lowest.
    assert piano_positions(parse_chord("C/E")) == [[64, 72, 76, 79], [64, 67, 72], [64, 67, 72, 76]]
    assert piano_positions(parse_chord("Am/G"))[0] == [67, 69, 72, 76]  # G4; A4 C5 E5
    assert piano_positions(parse_chord("D/F#"))[0] == [66, 74, 78, 81]  # F#4; D5 F#5 A5


def test_a_wide_chord_folds_its_top_notes_into_the_window():
    # B13 from B4: its 9th (C#6) and 13th (G#6) an octave down, every note of it still there.
    b13 = piano_positions(parse_chord("B13"))[0]
    assert max(b13) <= 83 and b13 == sorted(b13) and {n % 12 for n in b13} == {11, 3, 6, 9, 1, 8}


@pytest.mark.parametrize(("name", "stack"), [
    ("C13", [0, 4, 7, 10, 2, 9]),  # C E G Bb, then D and A above the octave
    ("Cadd9", [0, 4, 7, 2]),
    ("C6", [0, 4, 7, 9]),
    ("C6/9", [0, 4, 7, 9, 2]),
    ("Csus2", [0, 2, 7]),
    ("C9sus4", [0, 5, 7, 10, 2]),
    ("C7#9", [0, 4, 7, 10, 3]),
    ("Cdim7", [0, 3, 6, 9]),
    ("Cm7b5", [0, 3, 6, 10]),
    ("Cmaj7#11", [0, 4, 7, 11, 6]),
    ("C11", [0, 4, 7, 10, 2, 5]),
])
def test_a_pianist_stacks_a_chord_up_from_its_root(name, stack):
    assert stacked(parse_chord(name)) == stack
    root_position = piano_positions(parse_chord(name))[0]
    assert [(n - 60) % 12 for n in root_position] == stack and root_position == sorted(root_position)


def test_every_piano_position_plays_its_chord_in_the_window():
    for quality in QUALITIES:
        for root in range(12):
            for bass in (None, (root + 4) % 12, (root + 10) % 12):
                chord = Chord(root, quality, bass)
                positions = piano_positions(chord)
                assert len(positions) == min(3, len(chord.intervals)), chord
                own = {(root + i) % 12 for i in chord.intervals}
                for notes in positions:
                    assert notes == sorted(notes) and len(set(notes)) == len(notes)
                    assert 60 <= notes[0] and notes[-1] <= 83, (chord, notes)
                    # A slash chord's bass lowest where it fits the window, else left out: the chord's notes either way.
                    assert {n % 12 for n in notes} in (own, own | {bass}), chord
                    if bass is not None and bass not in own and bass in {n % 12 for n in notes}:
                        assert notes[0] % 12 == bass, (chord, notes)
                assert len({tuple(p) for p in positions}) == len(positions)


def test_the_piano_files_a_chord_by_its_suffix_and_its_bass():
    assert piano_key(parse_chord("Am7")) == "piano:m7|"
    assert piano_key(parse_chord("C/E")) == "piano:|4"
    assert piano_key(parse_chord("Dm/C")) == "piano:m|10"
    assert chord_shapes(PIANO, parse_chord("C"), 2) == piano_positions(parse_chord("D"))


def test_an_answer_kept_is_handed_out_as_a_copy():
    table = instruments.piano_table(parse_chord("C"))
    table[0][0].append(99)
    table[1].clear()
    keys = easy_keys("ukulele")
    keys["ionian"][0].append("changed")
    keys["aeolian"].clear()
    assert instruments.piano_table(parse_chord("C"))[0][0] == [60, 64, 67]
    assert instruments.piano_table(parse_chord("C"))[1] == piano_positions(parse_chord("Db"))
    assert easy_keys("ukulele")["ionian"][0] == [0, "C"] and easy_keys("ukulele")["aeolian"]


# --- easy keys --------------------------------------------------------------------------------------------


def test_the_ukuleles_easy_keys_and_the_baritones():
    uke = easy_keys("ukulele")
    assert uke["ionian"] == [[0, "C"], [5, "F"], [7, "G"], [10, "Bb"]]
    assert uke["aeolian"] == [[2, "Dm"], [9, "Am"]]
    assert uke["dorian"] == [[0, "C dorian"], [2, "D dorian"], [7, "G dorian"], [9, "A dorian"]]  # C, F, G, Bb's notes
    bari = easy_keys("baritone")
    assert bari["ionian"] == [[0, "C"], [2, "D"], [5, "F"], [7, "G"]]
    assert bari["aeolian"] == [[4, "Em"], [9, "Am"]]
    assert is_easy("ukulele", Key(9, "aeolian")) and not is_easy("ukulele", Key(4, "aeolian"))
    assert is_easy("baritone", Key(4, "aeolian"))


# --- what a chord shows, as viewer.js shows it ---------------------------------------------------------------


def test_the_guitars_shapes_are_versions():
    sheet = parse_sheet("{title: T}\n{define: G base-fret 1 frets 3 2 0 0 3 3}\n[G]la [C/E]la [Cmaj7#11]la\n")
    given = page.shapes_of(sheet)
    for name in ("G", "C/E", "Cmaj7#11", "Am"):
        for shift in (0, 2):
            assert chord_shapes(GUITAR, parse_chord(name), shift, given) == _shapes(parse_chord(name), shift, given)
    assert chord_shapes(GUITAR, parse_chord("G"), 0, given)[0][0] == "320033"  # the sheet's own first


# --- the page's data ----------------------------------------------------------------------------------------

SHEET = ("{title: Instruments}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n"
         "[C]made [Am]up [F/A]words [G7]here [C5]and [Cmaj9]there\n")


def test_a_page_carries_the_instruments_and_their_shapes_for_its_chords():
    data = data_of(build_viewer(SHEET))
    assert [i["id"] for i in data["instruments"]] == [i.id for i in INSTRUMENTS]
    uke = next(i for i in data["instruments"] if i["id"] == "ukulele")
    assert uke["tuning"] == [67, 60, 64, 69] and uke["shapes"] == "ukulele:" and uke["offset"] == 0
    assert uke["easy"] == "ukulele" and uke["voice"] == "ukulele" and uke["capo"] is True
    # What the ukulele shows for the guitar's C5 and Cmaj9, and for a chord offered instead (G9: G7).
    assert uke["near"]["5"] == "" and uke["near"]["maj9"] == "maj7"
    assert uke["near"] == {k: ukulele_quality(k) for k in uke["near"]} and "" not in uke["near"]
    baritone = next(i for i in data["instruments"] if i["id"] == "baritone")
    assert baritone["shapes"] == "ukulele:" and baritone["offset"] == 5
    piano = next(i for i in data["instruments"] if i["id"] == "piano")
    assert piano["capo"] is False and piano["kind"] == "keys" and "tuning" not in piano
    voicings = data["voicings"]
    for quality in ("", "m", "7", "maj7"):
        assert voicings["ukulele:" + quality] == load_voicings("ukulele")[quality]
    assert "ukulele:5" not in voicings and "ukulele:/9" not in voicings
    # The piano: every kind of chord the page may show (as written, in another mode, an alternative), on every root.
    for name in ("C", "Am", "F/A", "G7", "C5", "Cmaj9"):
        chord = parse_chord(name)
        assert voicings[piano_key(chord)] == [piano_positions(instruments.on_root(chord, r)) for r in range(12)]
    assert voicings["piano:m7|"] and voicings["piano:maj7|"]  # alternatives: Am7, Cmaj7, Fmaj7
    assert data["easy"]["ukulele"]["ionian"] == easy_keys("ukulele")["ionian"]
    assert set(data["easy"]) == {"ukulele", "baritone", "whistle", "d-kurd"}


def test_a_page_without_a_key_has_no_easy_keys():
    data = data_of(build_viewer("{title: T}\n[N.C.]la\n"))
    assert "easy" not in data and [i["id"] for i in data["instruments"]][0] == "guitar"


def test_the_viewer_is_made_from_the_instruments_too():
    for name in ("instruments.py", "voicings-ukulele.json", "instruments.js"):
        assert page.HERE / name in page.BUILD_FILES
    script = (page.HERE / "instruments.js").read_text(encoding="utf-8")
    html = build_viewer(SHEET)
    assert f"<script>{script}</script>" in html
    assert html.index(script) < html.index((page.HERE / "viewer.js").read_text(encoding="utf-8"))
    for word in ("innerHTML", "fetch(", "XMLHttpRequest", "import(", "eval(", "new Function"):
        assert word not in script, word



# --- an instrument's layout and variants ----------------------------------------------------------------------

KAZOO = Instrument("kazoo", "Kazoo", "kazoo", capo=False, variant="b",
                   variants=(Variant("a", "A", "in A", 69), Variant("b", "B", "in B", 71)))


def test_an_instrument_may_name_its_layout_and_its_variants():
    assert (FLUTE.layout, RECORDER.layout, GUITAR.layout) == ("flute", "recorder", "")
    assert GUITAR.variants == () and GUITAR.variant == ""
    assert [f.name for f in dataclasses.fields(Instrument)][-4:] == ["tab", "layout", "variants", "variant"]


def test_a_variant_asked_by_an_id_the_instrument_lacks_is_its_default():
    assert variant_of(KAZOO, "a").bottom == 69 and variant_of(KAZOO, None).id == "b"
    assert variant_of(KAZOO, "zz").id == "b" and variant_of(GUITAR, "a") is None
    assert (named(KAZOO, "a"), named(KAZOO), named(GUITAR)) == ("Kazoo in A", "Kazoo in B", "Guitar")


def test_an_entry_appends_its_layout_and_its_default_variant(monkeypatch):
    monkeypatch.setattr(instruments, "INSTRUMENTS", (*INSTRUMENTS, KAZOO))
    by = {e["id"]: e for e in entries(set())}
    assert list(by["flute"])[-1] == "layout" and by["flute"]["layout"] == "flute"
    assert "layout" not in by["guitar"] and "variant" not in by["guitar"]
    assert list(by["kazoo"])[-1] == "variant" and by["kazoo"]["variant"] == "b" and "variants" not in by["kazoo"]


def test_the_static_block_lists_each_instruments_variants(monkeypatch):
    assert data_of(build_viewer(SHEET))["winds"]["variants"] == variants_data()
    assert list(variants_data()) == ["whistle", "low-whistle"]  # the instruments that have any, in the menu's order
    monkeypatch.setattr(instruments, "INSTRUMENTS", (*INSTRUMENTS, KAZOO))
    assert variants_data()["kazoo"] == [["a", "A", "in A", 69], ["b", "B", "in B", 71]]
    assert data_of(build_viewer(SHEET))["winds"]["variants"] == variants_data()

# --- the capo, folded in for an instrument that takes none ----------------------------------------------------

CAPO_2 = "{title: Capo}\n{artist: Synthetic}\n{key: Em}\n{capo: 2}\n[Em]la [C]la [G]la [D]la\n"


def test_an_instrument_with_no_capo_plays_the_version_as_it_sounds():
    key, capo_sheet = viewer_key(CAPO_2), 2
    guitar = played_key(for_instrument(Version(), GUITAR), key, capo_sheet)
    piano = played_key(for_instrument(Version(), PIANO), key, capo_sheet)
    assert guitar == (Key(4, "aeolian"), 2) and key_line_text(*guitar) == "Em shapes · capo 2 · sounds F#m"
    assert piano == (Key(6, "aeolian"), 0) and key_line_text(*piano) == "Key F#m"
    # Another capo and a move: the piano plays where they sound; the guitar's version keeps its capo.
    moved = Version(t=1, capo=4)
    assert played_key(for_instrument(moved, PIANO), key, capo_sheet) == (Key(7, "aeolian"), 0)  # Gm
    assert for_instrument(moved, GUITAR) is moved and for_instrument(moved, UKULELE) is moved
    assert for_instrument(moved, PIANO).capo == 0 and for_instrument(moved, PIANO).t == 1



def test_the_handpan_reads_one_pan_and_has_no_variants():
    assert (HANDPAN.layout, HANDPAN.variants, HANDPAN.variant) == ("d-kurd-10", (), "")
    entry = {e["id"]: e for e in entries(set())}["handpan"]
    assert list(entry)[-1] == "layout" and entry["layout"] == "d-kurd-10" and "variant" not in entry
    assert "handpan" not in variants_data()
    assert named(HANDPAN) == named(HANDPAN, "d-kurd-9") == "Handpan D Kurd 10"
