"""viewer/keyread.py for the phone, the area ``harmony-read``: what the one key reader answers, for :viewer's
viewer.harmony.KeyReader (HarmonyReadReplay). Its constants are data in harmony.json's ``keyread``
(tests/test_conformance_viewer_harmony.py).

``vectors/harmony/keyread.jsonl`` (``helpers.corpus.jsonl``). A chord is ``[root, quality, bass, shown, tones]`` with
its trailing nulls left out, a key ``[tonic, mode]`` (test_conformance_viewer_harmony.py's rows). A record's chords
are given once, ``chords``, and its sections ``[[[index in chords, weight], …], …]``. A reading is ``[key, blues,
score, second, margin, fit, uncertain, lifts, sections]`` (``KeyReading``, its ``uncertain`` with it), each lift
``[section, at, steps, until]`` (``Lift``), each section's own key a key or null; null for no reading. Each record is
one of:

- ``read_key_of(chords, sections)``: ``read_key(sections)``;
- ``read_flat_of(chords, played)``: ``read_flat(played)``, ``played`` one section's ``[[index, weight], …]``;
- ``section_keys_of(chords, sections, key, lifts)``: ``section_keys(sections, key, lifts)``, a song's key it may not
  read itself (seeded, and ``SECTION_KEYS`` by hand).

The inputs: tests/test_viewer_keyread.py's ``CASES`` and ``SHAPES`` (every song shape the reviews probed), a weight
of 1 a chord and, for ``CASES``, of seconds heard as milliseconds; the edges (nothing, nothing weighed, a lone
diminished chord, a lifted slash chord); each progression of ``viewer_corpus.progressions()`` as one section and as
played with ``SYNTHETIC`` seeded shapes around it (a chorus lifted a semitone or a tone, coming back down or not, two
lifts, a bridge in another key, a sequence a step up, slash chords and weights of an auto sheet's); and every corpus
sheet's sections as ``progressions.sheet_progressions`` reads them, and its chords as played, flat.

Regenerate: ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_harmony_read.py``, then
``nix develop ./android -c gradle -p android :viewer:test``.
"""

from __future__ import annotations

import functools
import random
from dataclasses import replace

from test_conformance_viewer_harmony import chord_row, key_row
from test_viewer_keyread import CASES, SHAPES

from caracole.viewer import keyread
from caracole.viewer.keyread import KeyReading, Lift, read_flat, read_key, section_keys
from caracole.viewer.sheet import ChordRow, Lyrics, parse_sheet, written
from caracole.viewer.theory import MODES, Chord, Key, parse_chord
from caracole.viewer.voicings import chord_legend
from helpers import viewer_corpus
from helpers.corpus import VECTORS, check, jsonl

MADE_BY = "tests/test_conformance_harmony_read.py"
HELPER = "test_conformance_harmony_read."
SEED = viewer_corpus.SEED + 300
SYNTHETIC = 160
OTHER_KEYS_EVERY = 2  # a section_keys_of record for every this many readings of several sections
HEARD = (250, 20_000)  # an auto sheet's chord, in milliseconds

Weighted = tuple[Chord, int]


def _chords(names: str) -> list[Chord]:
    return [c for n in names.split() if (c := parse_chord(n, strict=False)) is not None]


def _ones(names: str) -> list[Weighted]:
    return [(c, 1) for c in _chords(names)]


def lift_row(lift: Lift) -> list:
    return [lift.section, lift.at, lift.steps, lift.until]


def reading_row(r: KeyReading | None) -> list | None:
    if r is None:
        return None
    return [key_row(r.key), r.blues, r.score, key_row(r.second), r.margin, r.fit, r.uncertain,
            [lift_row(x) for x in r.lifts], [key_row(k) for k in r.sections]]


def sections_args(sections: list[list[Weighted]]) -> tuple[list, list]:
    """A record's sections, small: each chord once, and each section ``[[index, weight], …]``."""
    index: dict[Chord, int] = {}
    rows = []
    for section in sections:
        for c, _ in section:
            if c not in index:
                index[c] = len(index)
                rows.append(chord_row(c))
    return rows, [[[index[c], w] for c, w in section] for section in sections]


def sheet_sections(cho: str) -> list[list[Weighted]]:
    """A sheet's sections as ``progressions.sheet_progressions`` reads them: each section's chords played (a chord
    legend's line none), those it can read, a weight of 1 a chord."""
    sheet = parse_sheet(cho)
    out = []
    for section in sheet.sections:
        played: list[Weighted] = []
        for line in section.lines:
            if not isinstance(line, (Lyrics, ChordRow)) or chord_legend(written(line, sheet.chords)):
                continue
            items = [c for c, _ in line.parts] if isinstance(line, Lyrics) else line.items
            played += [(c, 1) for i in items if isinstance(i, int)
                       and (c := parse_chord(sheet.chords[i], strict=False)) is not None]
        out.append(played)
    return out


def _up(chords: list[Chord], d: int) -> list[Chord]:
    return [replace(c, root=(c.root + d) % 12, bass=None if c.bass is None else (c.bass + d) % 12) for c in chords]


def _dressed(rng: random.Random, chords: list[Chord]) -> list[Chord]:
    """Now and then a bass under a triad, or a seventh on it, as a sheet writes them."""
    out = []
    for c in chords:
        if c.quality in ("", "m") and rng.random() < 0.2:
            c = replace(c, bass=(c.root + rng.choice((3, 4, 7, 10))) % 12, shown=None)
        elif c.quality == "" and rng.random() < 0.1:
            c = Chord(c.root, "7")
        out.append(c)
    return out


def _synthetic(rng: random.Random) -> list[list[list[Weighted]]]:
    """Song shapes around the corpus's progressions: lifts that come back down or don't, two lifts, a bridge in
    another key, a sequence a step up, a chorus on another loop, each a weight of 1 a chord or heard."""
    rows = viewer_corpus.progressions()
    out = []
    for _ in range(SYNTHETIC):
        verse = _dressed(rng, _chords(" ".join(rng.choice(rows).chords))) * rng.randint(1, 2)
        chorus = _dressed(rng, _chords(" ".join(rng.choice(rows).chords))) * rng.randint(1, 2)
        d = rng.choice((1, 2, 1, 2, 3, 5, 7))
        shape = rng.randrange(8)
        if shape == 0:
            song = [verse, _up(verse, d)]
        elif shape == 1:
            song = [verse, _up(verse, d), verse]
        elif shape == 2:
            song = [verse, chorus, verse, _up(chorus, d)]
        elif shape == 3:
            song = [verse, _up(verse, 1), _up(verse, 2)]
        elif shape == 4:
            song = [verse + _up(verse, d)]
        elif shape == 5:
            song = [verse, chorus, _up(chorus, d), verse, chorus]
        elif shape == 6:
            song = [verse, _up(chorus, d) + [_up(chorus, d)[0]], verse]
        else:
            song = [verse[:2] + _up(verse[:2], 2) + _up(verse[:2], 4), chorus]
        heard = rng.random() < 0.3
        out.append([[(c, rng.randint(*HEARD) if heard else 1) for c in section] for section in song])
    return out


def _edges() -> list[list[list[Weighted]]]:
    slash = [Chord(0, ""), Chord(7, "", bass=11), Chord(9, "m"), Chord(5, "", bass=9)]
    return [
        [], [[]], [[(Chord(11, "dim"), 1)]], [[(Chord(11, "dim"), 0)]],
        [_ones("C G Am F"), [(c, 0) for c in _chords("Eb Cm Ab Bb Eb")]],  # a section of no weight
        [[(c, 1) for c in slash * 2], [(c, 1) for c in _up(slash, 1) * 2]],  # a lifted slash chord
        [_ones("C G Am F C G Am F"), _ones("D A Bm G D A Bm G"), _ones("C G Am F C G Am F"),
         _ones("Eb Bb Cm Ab Eb Bb Cm Ab"), _ones("C G Am F")],  # down, then up again by another step
        [_ones("C G Am F"), _ones("N.C. C# G# A#m F#")],
        [_ones("C G Am"), _ones("Bdim Bdim Bdim Bdim")],
        [_ones("C Am F G C Am F G"), _ones("E A E A B")],  # an own key that ends elsewhere
        [_ones("C Am F G C Am F G"), _ones("Am Em Am Em F")],  # a section starting on the song's relative
        [_ones("Bm Bm7b5 F")],  # a tonic whose fifth falls, over the flat fifth's chord: Locrian
    ]


@functools.cache
def inputs() -> tuple[tuple[str, tuple], ...]:
    """(fn, sections) in the records' order: the readings, then the flat readings."""
    rng = random.Random(SEED)
    out: list[tuple[str, list]] = []
    for names, _ in CASES:
        out.append(("read_key_of", [_ones(names)]))
        heard = [(c, rng.randint(*HEARD)) for c in _chords(names)]
        out += [("read_key_of", [heard]), ("read_flat_of", _ones(names)), ("read_flat_of", heard)]
    for _, sections, _ in SHAPES:
        song = [_ones(s) for s in sections]
        out += [("read_key_of", song), ("read_flat_of", [x for s in song for x in s])]
    for song in _edges():
        out += [("read_key_of", song), ("read_flat_of", [x for s in song for x in s])]
    for p in viewer_corpus.progressions():
        once = _ones(" ".join(p.chords))
        out += [("read_key_of", [once]), ("read_key_of", [once * 2]), ("read_flat_of", once * 3)]
    for song in _synthetic(rng):
        out += [("read_key_of", song), ("read_flat_of", [x for s in song for x in s])]
    for s in viewer_corpus.sheets():
        song = sheet_sections(s.cho)
        out += [("read_key_of", song), ("read_flat_of", [x for section in song for x in section])]
    return tuple((fn, tuple(map(tuple, song)) if fn == "read_key_of" else tuple(song)) for fn, song in out)


def records() -> list[dict]:
    rng = random.Random(SEED + 1)
    out = []
    several = 0
    for fn, given in inputs():
        if fn == "read_flat_of":
            chords, (played,) = sections_args([list(given)])
            out.append({"fn": HELPER + fn, "args": [chords, played], "out": reading_row(read_flat(given))})
            continue
        sections = [list(s) for s in given]
        reading = read_key(sections)
        chords, rows = sections_args(sections)
        out.append({"fn": HELPER + fn, "args": [chords, rows], "out": reading_row(reading)})
        if reading is not None and len(sections) > 1:
            several += 1
            if several % OTHER_KEYS_EVERY == 0:
                key = Key(rng.randrange(12), rng.choice(MODES))
                out.append({"fn": HELPER + "section_keys_of",
                            "args": [chords, rows, key_row(key), [lift_row(x) for x in reading.lifts]],
                            "out": [key_row(k) for k in section_keys(sections, key, reading.lifts)]})
    for sections, key in SECTION_KEYS:
        chords, rows = sections_args(sections)
        out.append({"fn": HELPER + "section_keys_of", "args": [chords, rows, key_row(key), []],
                    "out": [key_row(k) for k in section_keys(sections, key, ())]})
    return out


# section_keys asked of a song's key by hand: a section read in a certain key it neither starts nor ends on.
SECTION_KEYS = [
    ([_ones("A D E A"), _ones("Bdim G A7 Dm Bb")], Key(9, "ionian")),
]


def test_every_branch_of_the_reader_is_in_the_vectors():
    readings = [read_key([list(s) for s in given]) for fn, given in inputs() if fn == "read_key_of"]
    found = [r for r in readings if r is not None]
    assert None in readings and any(r.blues for r in found) and any(r.uncertain for r in found)
    assert any(not r.uncertain for r in found)
    assert {r.key.mode for r in found} == set(keyread.MODE_ORDER)
    lifts = [x for r in found for x in r.lifts]
    assert {x.steps for x in lifts} == set(keyread.LIFT_STEPS)
    assert any(x.until is not None for x in lifts) and any(x.until is None for x in lifts)
    assert any(x.at > 0 for x in lifts) and any(len(r.lifts) > 1 for r in found)
    assert any(k is not None for r in found for k in r.sections)
    flats = [read_flat(list(given)) for fn, given in inputs() if fn == "read_flat_of"]
    assert None in flats and any(r is not None and r.lifts for r in flats)


def test_harmony_read_vectors_are_keyreads_answers():
    check(VECTORS / "harmony/keyread.jsonl",
          jsonl(records(), corpus="harmony/keyread", made_by=MADE_BY))
