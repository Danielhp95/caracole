"""caracole.viewer.handpan: the D Kurd 10 handpan, its notes and where its fields sit (mirrored, as the owner's own
pan), a chord's and a key's notes on it by pitch class, its easy keys, and the page's static block."""

from __future__ import annotations

import json
import math
import re

from caracole.viewer import build_viewer
from caracole.viewer.handpan import PANS, chord_on_pan, key_on_pan, pan_notes, static_data
from caracole.viewer.instruments import easy_keys
from caracole.viewer.theory import SCALES, Key, parse_chord

IN_D_MINOR = "{title: T}\n{artist: A}\n{key: Dm}\n[Dm]la [Gm]la [C]la [E7]la [F#]la [B]la\n"
PAN = PANS["d-kurd-10"]
ROWS = {note: (angle, distance) for note, angle, distance in PAN.fields}


def data_of(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))


def right(note: int) -> float:
    """How far to the player's right a field's centre is, the shell's radius 1."""
    return ROWS[note][1] / 100 * math.sin(math.radians(ROWS[note][0]))


def far(note: int) -> float:
    """How far from the player, the ding at 0."""
    return ROWS[note][1] / 100 * math.cos(math.radians(ROWS[note][0]))


def test_the_handpan_is_d_kurd_10_alone_a_d3_ding_and_a3_to_c5_in_d_minor():
    assert list(PANS) == ["d-kurd-10"] and (PAN.name, PAN.ding) == ("D Kurd 10", 50)
    assert PAN.fields == ((57, 180, 73), (58, 226, 73), (60, 130, 71), (62, 270, 75), (64, 90, 79),
                          (65, 310, 79), (67, 56, 79), (69, 354, 80), (72, 22, 79))
    assert all(type(n) is int for row in PAN.fields for n in row)  # hundredths: no decimal reaches a page
    assert pan_notes(PAN) == [50, 57, 58, 60, 62, 64, 65, 67, 69, 72]
    assert {n % 12 for n in pan_notes(PAN)} == {(2 + s) % 12 for s in SCALES["aeolian"]}


def test_the_fields_sit_mirrored_as_on_the_owners_pan():
    assert right(58) < 0 < right(60)  # Bb3 on the left, C4 on the right
    assert min(ROWS, key=far) == 57  # A3 the nearest (on the axis: no side)
    assert sorted(ROWS, key=far)[-2:] == [72, 69]  # C5, then A4: the farthest pair,
    assert right(69) < 0 < right(72)  # either side of the axis
    assert abs(far(62)) < 1e-9 and abs(far(64)) < 1e-9  # D4 level with E4 and the ding,
    assert right(62) < 0 < right(64)  # D4 on the left
    assert far(67) < far(65) < far(67) + 0.1  # F4 a little above G4


def test_a_chord_lights_every_note_of_the_pan_that_plays_one_of_its_tones():
    assert chord_on_pan(PAN, parse_chord("Dm")) == ([50, 57, 62, 65, 69], [])
    assert chord_on_pan(PAN, parse_chord("Gm")) == ([50, 58, 62, 67], [])
    assert chord_on_pan(PAN, parse_chord("C")) == ([60, 64, 67, 72], [])


def test_a_chord_says_the_tones_the_pan_lacks():
    assert chord_on_pan(PAN, parse_chord("E7")) == ([50, 62, 64], [4, 7])
    assert chord_on_pan(PAN, parse_chord("F#")) == ([58], [0, 7])  # its A# is the pan's Bb3
    assert chord_on_pan(PAN, parse_chord("B")) == ([], [0, 4, 7])  # B, D# and F#: none on the pan


def test_d_minor_and_f_major_are_whole_on_the_pan_and_e_major_has_two_of_its_seven():
    for key in (Key(2, "aeolian"), Key(5, "ionian"), Key(7, "dorian")):
        assert key_on_pan(PAN, key) == (pan_notes(PAN), [])
    assert key_on_pan(PAN, Key(4, "ionian")) == ([57, 64, 69], [2, 4, 7, 9, 11])


def test_the_handpans_easy_keys_are_f_major_and_d_minor():
    assert easy_keys("d-kurd")["ionian"] == [[5, "F"]] and easy_keys("d-kurd")["aeolian"] == [[2, "Dm"]]


def test_the_static_block_carries_the_pan_once_and_a_copy():
    assert static_data() == {"d-kurd-10": {"name": "D Kurd 10", "ding": 50,
                                           "fields": [list(row) for row in PAN.fields]}}
    static_data()["d-kurd-10"]["fields"].append([0, 0, 0])
    assert len(static_data()["d-kurd-10"]["fields"]) == 9
    assert data_of(build_viewer(IN_D_MINOR))["winds"]["pans"] == static_data()
    assert "." not in json.dumps(static_data()["d-kurd-10"]["fields"])
