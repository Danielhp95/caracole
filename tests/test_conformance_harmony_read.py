"""viewer/keyread.py, viewer/sections.py and viewer/colours.py for the phone, the area ``harmony-read``: what the one key reader answers, for :viewer's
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

``vectors/harmony/sections.jsonl``: viewer/sections.py's answers, for :viewer's viewer.harmony.Sections (the same
replay). Each record is one of:

- ``section_of(label)``: ``[section_kind(label), section_number(label)]``;
- ``fill_from_of(sections)``: ``fill_from(sections)``, each section ``[label, has chords]``;
- ``song_form_of(labels, names)``: ``song_form(labels, names)``;
- ``plays_of(loops)``: ``plays(loops)`` as ``[[key, plays], …]`` in its order, each loop ``[key, repeats]``.
- ``part_names_of(labels)``: ``part_names(labels)``, each label a text or null.

The labels: every heading of the corpus sheets, tests/test_viewer_sections.py's, each phrase of ``SYNONYMS`` as it is
written, upper case, numbered, repeated and bracketed, and ``ODD_LABELS`` (the owner's library's unknown ones, other
scripts, a character past the BMP, digits around a repeat's x or before "vez", "veces" or "times", numbers past a
Long). The fills: each corpus sheet's sections, the test file's, and ``SEEDED`` seeded runs of labels with chords or
none; the part names: the test file's, a few edges (a lone null, none, "Verse2", a heading that meets a
"Section N", headings blank, padded or of another case) and the labels of every run of the fills; the forms: the test file's and seeded runs of letters, endings, an intro, a coda and other kinds, now and then
a section named the 12-bar blues.

``vectors/harmony/colours.jsonl``: viewer/colours.py's answers, for :viewer's viewer.harmony.Colours (the same
replay). Each record is ``colours_of(sections, key, uncertain, auto, ireal, bass)``, its answer each section's colour
ids: the sections as a record holds them (what colours_of reads of each, ``READ``; odd types as an older caracole
may have written them), the key a key or what is no key (a text, null), ``bass`` as given (an odd one too). The
inputs: every rule's case of tests/test_viewer_colours.py and its near miss a chord away, each case also in doubt, on
an auto sheet and on an iReal Pro chart; the cases of a chord with no third; that file's songs (played once or twice,
two sections of one loop, a section in its own key, runs in a section played once, doubt); its records of odd types;
and the record of each corpus sheet and of the progressions' hand sheets (tests/test_conformance_viewer_version.py
``HAND_PROGRESSIONS``, iReal Pro's charts among them), as render reads them.

Regenerate: ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_harmony_read.py``, then
``nix develop ./android -c gradle -p android :viewer:test``.
"""

from __future__ import annotations

import functools
import random
from dataclasses import replace

from test_conformance_viewer_harmony import chord_row, key_row

from caracole.viewer import keyread, sections as section_labels
from caracole.viewer.keyread import KeyReading, Lift, read_flat, read_key, section_keys
from caracole.viewer.sheet import ChordRow, Lyrics, parse_sheet, written
from caracole.viewer.theory import MODES, Chord, Key, parse_chord
from caracole.viewer.voicings import chord_legend
from helpers import viewer_corpus
from helpers.corpus import VECTORS, check, frozen, jsonl

MADE_BY = "tests/test_conformance_harmony_read.py"
GENERATOR = "test_conformance_harmony_read"
# The cases of the viewer's tests this reads, frozen in tests/conformance/inputs/ (helpers.corpus.frozen): editing
# those tests moves no vector. tests/test_viewer_keyread.py's CASES (their chords) and SHAPES (their sections).
CASES = frozen(GENERATOR, ["test_viewer_keyread.py:CASES"])
SHAPES = frozen(GENERATOR, ["test_viewer_keyread.py:SHAPES"])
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
    for names in CASES:
        out.append(("read_key_of", [_ones(names)]))
        heard = [(c, rng.randint(*HEARD)) for c in _chords(names)]
        out += [("read_key_of", [heard]), ("read_flat_of", _ones(names)), ("read_flat_of", heard)]
    for sections in SHAPES:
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


# --- sections.py --------------------------------------------------------------------------------------------------

SEEDED = 160
# Labels the tables don't hold, the library's and others: a singer, a word of a sheet's own, other scripts, a
# character past the BMP, digits beside a repeat's x, a number past 32 bits, other scripts' digits (no number).
ODD_LABELS = (
    "ODYSSEUS", "Chords", "Lyrics", "Strumming Pattern", "Caesura", "Ren:", "Sam:", "Harmonica", "Pre-Verse",
    "2x Chorus", "Chorus 2x", "Chorus x 2", "Chorus (x2)", "Chorus ×3 2", "x2", "3x", "Verse2", "Verse 02", "Verse 2b",
    "Verse 1 & 2", "Verse-2", "VERSE TWO", "Refrain:", "【サビ】", "「Aメロ」", "サビ 2", "大サビ前", "Cメロ", "Ｃメロ",
    "Intro 🎸", "🎸 Solo 2", "Puente (x2)", "Coro – final", "Pré-refrão 2", "Ponte", "Strophe 2", "Zwischenspiel",
    "Ritornello", "Strofa 1", "主歌 1", "副歌×2", "导歌", "桥段", "尾奏", "前奏", "Instrumental Break", "Break Down",
    "Drop", "Tag", "Coda", "Ending", "Ending 3", "Middle Eight", "Post-Chorus", "postchorus", "Pre chorus", "ab",
    "A:", "(B)", "[C]", "D.", " A ", "Bb", "AB", "Final Final", "Verse 99999999999", "Verse 1x", "Outro\u00a02",
    "Verse\u30002", "Hook:", "Hooks", "Verses", "Verse ๒", "Coro ২", "Verse ١٢", "Verse ፩", "Chorus ᧚",
    "Verse " + "1" * 5000, "Verse " + "0" * 4999 + "2", "Verse 12345678901234567890", "Verse 9223372036854775808",
    "Coro (2 veces)", "Chorus 2 times", "Coro 1 vez", "CORO (3 VECES)", "Verse 2 (2 times)", "Chorus 2 timestamp",
    "Estribillo 2 veces 3", "Verse2x2",
)


def _test_labels() -> list[str | None]:
    """tests/test_viewer_sections.py's labels, frozen."""
    return frozen(GENERATOR, ["test_viewer_sections.py"])


@functools.cache
def labels() -> tuple[str | None, ...]:
    out: list[str | None] = []
    for s in viewer_corpus.sheets():
        out += [section.label for section in parse_sheet(s.cho).sections]
    out += _test_labels()
    for phrase in section_labels.SYNONYMS:
        out += [phrase, phrase.upper(), f"{phrase} 2", f"2nd {phrase}", f"{phrase} x2", f"[{phrase}]:"]
    out += list(ODD_LABELS)
    return tuple(dict.fromkeys(out))


_POOL = ("Verse", "Verse 1", "Verse 2", "Verse 3", "Chorus", "Chorus 2", "Coro", "Estribillo", "Bridge", "Intro",
         "Outro", "ODYSSEUS", None, "", "A", "B", "Ending 1", "Ending 2", "サビ", "Pre-Chorus", "Final")
_FORM_POOL = ("A", "A", "B", "C", "D", "Ending 1", "Ending 2", "Ending 3", "Ending", "Intro", "Coda", "Verse", None,
              "[A]")


@functools.cache
def fill_inputs() -> tuple[tuple[tuple[str | None, bool], ...], ...]:
    rng = random.Random(SEED + 2)
    out = [
        (("Verse 1", True), ("Chorus", True), ("Verse 2", False), ("ODYSSEUS", False)),
        (("Verse 2", True), ("Verse", True), ("Verse 3", False)), (("Coro", True), ("Estribillo", False), ("Chorus 2", False)),
        (("Verse", False), ("Verse", True)), (("A", True), ("B", True), ("A", False)),
        ((None, True), (None, False), ("", False)), (("Verse 1", False), ("Verse 2", False)), (),
    ]
    for s in viewer_corpus.sheets():
        sheet = parse_sheet(s.cho)
        out.append(tuple((section.label or None, bool(played))
                         for section, played in zip(sheet.sections, sheet_sections(s.cho), strict=True)))
    for _ in range(SEEDED):
        out.append(tuple((rng.choice(_POOL), rng.random() < 0.5) for _ in range(rng.randint(1, 8))))
    return tuple(out)


@functools.cache
def form_inputs() -> tuple[tuple[tuple[str | None, ...], tuple[str | None, ...]], ...]:
    rng = random.Random(SEED + 3)
    out = [
        (("A", "Ending 1", "Ending 2", "B", "A"), (None,) * 5), (("A", "B", "A", "C"), (None,) * 4),
        (("Verse",), ("the 12-bar blues",)), (("Verse", "Chorus"), (None, None)),
        (("Intro", "A", "A", "B", "A", "Coda"), (None,) * 6), (("[A]", "A", "B", "A"), (None,) * 4),
        ((None, "B", "Ending 1", "Ending 2"), (None,) * 4), (("A", "B", "A"), (None,) * 3),
        (("A", "A", "B", "A", "A"), (None,) * 5), (("A", "Ending 2", "B", "A"), (None,) * 4), ((), ()),
        (("A", "B"), (None, "the 12-bar blues")), (("Ending 1", "Ending 2", "B", "A"), (None,) * 4),
    ]
    for _ in range(SEEDED):
        if rng.random() < 0.5:
            letters = list(rng.choice(("AABA", "ABAC")))
            if rng.random() < 0.5:
                at = letters.index("A")
                letters[at + 1:at + 1] = ["Ending 1", "Ending 2"]
            if rng.random() < 0.4:
                letters.insert(rng.randint(0, len(letters)), rng.choice(_FORM_POOL))
        else:
            letters = [rng.choice(_FORM_POOL) for _ in range(rng.randint(1, 7))]
        names = [rng.choice((None, None, "the pop progression", "the 12-bar blues")) if rng.random() < 0.15 else None
                 for _ in letters]
        out.append((tuple(letters), tuple(names)))
    return tuple(out)


PARTS = (
    ("Intro", "Chorus", "Verse 1", " chorus ", None, "CHORUS", ""), ("Chorus", "Chorus", "Chorus 2"),
    ("Verse 1", "Verse 1", "Bridge"), ("副歌", "主歌", "副歌"), ("Chorus", "Chorus 1", "Chorus", "Bridge", "Bridge"),
    (None,), (), ("Verse2",), ("Verse2", "Verse2", "Verse 2"), ("Section", None, "Section"), ("  ", "\t", "Coda"),
    ("Coro", "CORO", "Coro 1", "Coro (1)", "coro"), ("Puente", "Pùente", "Bridge"),
    # Python's str.strip trims an ideographic space and the separators \x1c-\x1f; a full-width digit is no ASCII one.
    ("\u3000副歌 ", "副歌", "\x1cChorus\x1f"), ("Verse １", "Verse １"),
)


def part_inputs() -> tuple[tuple[str | None, ...], ...]:
    return PARTS + tuple(tuple(label for label, _ in given) for given in fill_inputs())


PLAYS = (
    (("I V vi IV", 2), ("I IV", 1), ("I V vi IV", 3)), (), (("ii V I", 1),), (("I IV", 4), ("vi IV", 2), ("I IV", 0)),
)


def section_records() -> list[dict]:
    out = [{"fn": HELPER + "section_of", "args": [label],
            "out": [section_labels.section_kind(label), section_labels.section_number(label)]} for label in labels()]
    out += [{"fn": HELPER + "fill_from_of", "args": [[list(x) for x in given]],
             "out": section_labels.fill_from(given)} for given in fill_inputs()]
    out += [{"fn": HELPER + "song_form_of", "args": [list(names), list(given)],
             "out": section_labels.song_form(names, given)} for names, given in form_inputs()]
    out += [{"fn": HELPER + "plays_of", "args": [[list(x) for x in loops]],
             "out": [[k, n] for k, n in section_labels.plays(loops).items()]} for loops in PLAYS]
    out += [{"fn": HELPER + "part_names_of", "args": [list(labels_)], "out": section_labels.part_names(labels_)}
            for labels_ in part_inputs()]
    return out


def test_every_branch_of_sections_is_in_the_vectors():
    read = [(section_labels.section_kind(x), section_labels.section_number(x)) for x in labels()]
    kinds = {k for k, _ in read}
    assert set(section_labels.KINDS) | set(section_labels.LETTERS) | {None} == kinds
    assert any(n is not None and n > 2**31 for _, n in read), "a number past 32 bits"
    fills = [section_labels.fill_from(x) for x in fill_inputs()]
    assert any(i is not None for f in fills for i in f)
    forms = {section_labels.song_form(n, g) for n, g in form_inputs()}
    assert forms == {"AABA", "ABAC", "12-bar", None}
    names = [section_labels.part_names(x) for x in part_inputs()]
    assert any("(1)" in n and "(1)" not in (x[i] or "") for x, ns in zip(part_inputs(), names) for i, n in
               enumerate(ns)), "a bracketed group"
    assert any(n.startswith("Section ") and not (x[i] or "").strip() for x, ns in zip(part_inputs(), names)
               for i, n in enumerate(ns)), "a section with no heading"
    assert any(n.endswith(" 3") and (x[i] or "").strip() != n for x, ns in zip(part_inputs(), names)
               for i, n in enumerate(ns)), "a group of three"


def test_harmony_sections_vectors_are_sections_pys_answers():
    check(VECTORS / "harmony/sections.jsonl",
          jsonl(section_records(), corpus="harmony/sections", made_by=MADE_BY))


# --- colours.py ---------------------------------------------------------------------------------------------------

# What colours_of reads of a record's section: the rest of the record (its names, contains, ...) is left out.
READ = ("numerals", "repeats", "key", "in")


def _read_of(sections: list) -> list:
    return [{k: v for k, v in s.items() if k in READ} for s in sections]


def _older_records() -> list:
    """tests/test_viewer_colours.py's records an older caracole wrote, frozen."""
    return frozen(GENERATOR, ["test_viewer_colours.py:older"])


C = Key(0, "ionian")
Am = Key(9, "aeolian")


def loop(text: str, repeats: int = 2, **more) -> dict:
    """A section of a record playing ``text`` (tests/test_viewer_colours.py's own)."""
    from caracole.viewer.harmony import progression_key

    numerals = text.split()
    return {"numerals": numerals, "repeats": repeats, "key": progression_key(numerals), **more}


def _sheet_inputs() -> list[tuple]:
    """Each corpus sheet's record and the hand sheets of the progressions' vectors, as render reads them: the record's
    sections (what colours_of reads of them), its key, its doubt, the sheet's being auto or iReal Pro's."""
    from test_conformance_viewer_version import HAND_PROGRESSIONS, text_of

    from caracole.progressions import sheet_progressions
    from caracole.viewer.theory import parse_key

    given = [(s.cho, s.key, s.key_source, None, s.auto) for s in viewer_corpus.sheets()]
    given += [(text_of(item[0]), *item[1:3], item[3] if len(item) > 3 else None, len(item) > 4 and item[4])
              for item in HAND_PROGRESSIONS]
    out = []
    for cho, key, source, provider, auto in given:
        record = sheet_progressions(cho, key, source, provider, auto=auto)
        if record is None:
            continue
        out.append((_read_of(record["sections"]), parse_key(record["key"]), bool(record.get("uncertain")), auto,
                    provider == "ireal", ()))
    return out


@functools.cache
def colour_inputs() -> tuple[tuple, ...]:
    """(sections, key, uncertain, auto, ireal, bass): every rule's case of tests/test_viewer_colours.py with its near
    miss (each case also in doubt, on an auto sheet and on an iReal Pro chart), the cases of no third, each of its
    tests' songs, records of odd types, and the corpus sheets' records."""
    cases = [(Key(*key), hit, miss, bass) for key, hit, miss, bass in frozen(GENERATOR, ["test_viewer_colours.py:CASES"])]
    no_third = [(Key(*key), miss) for key, miss in frozen(GENERATOR, ["test_viewer_colours.py:NO_THIRD"])]
    out: list[tuple] = []
    for key, hit, miss, bass in cases:
        with_bass, without = bass or ((), ())
        out.append(([loop(hit)], key, False, False, False, [with_bass] if bass else ()))
        out.append(([loop(miss)], key, False, False, False, [without] if bass else ()))
        for flags in ((True, False, False), (False, True, False), (False, False, True)):
            out.append(([loop(hit)], key, *flags, [with_bass] if bass else ()))
    out += [([loop(miss)], key, False, False, False, ()) for key, miss in no_third]
    once = {"numerals": ["I", "♭VII", "IV", "I"], "repeats": 1, "key": "I IV ♭VII"}
    shuttle = {"numerals": ["i", "♭VII", "♭VI", "♭VII"], "repeats": 1, "key": "i ♭VI ♭VII ♭VII"}
    songs = [
        ([once], C), ([dict(once, repeats=2)], C), ([shuttle, dict(shuttle, filled=True)], Am),
        ([shuttle, dict(shuttle, key="another loop")], Am), ([loop("I ♭VII IV I"), loop("I IV V I")], C),
        ([loop("i ♭VII ♭VI ♭VII")], C), ([loop("i ♭VII ♭VI V")], C), ([loop("I vi IV V")], Am),
        ([loop("♭VI ♭III ♭VII IV I")], C), ([loop("I V vi IV")], C), ([loop("IV V vi I")], C),
        ([loop("i ♭VII ♭VI ♭VII")], Am), ([loop("I ♭VII IV")], C),
        ([loop("I V vi IV"), loop("i ♭VII ♭VI ♭VII", **{"in": "A minor"})], C),
        ([loop("I V vi IV"), loop("i ♭VII ♭VI ♭VII")], C),
        ([loop("I V vi IV", **{"in": "D Dorian"}), loop("i IV", **{"in": "E♭ major"})], C),
    ]
    for text in ("V ♭VII IV I", "♭VII IV I V", "♭VII IV I V ♭VII IV I vi", "I ii V vi I ii V vi",
                 "vi I V vi I V vi"):
        songs.append(([loop(text, 1), loop(text, 1)], C))
    # Task 16b: the ♭VII's V written with its third in the song's own key, borrowed in Ionian alone.
    flat_seven = loop("I ♭VII IV I")
    for v in ("I IV V5 I", "I IV Vsus4 I"):
        songs.append(([flat_seven, loop(v)], C))
    songs.append(([flat_seven, loop("I IV V I", **{"in": "G major"})], C))
    songs += [([flat_seven], Key(0, "mixolydian")), ([flat_seven], Key(0, "lydian")),
              ([loop("I ♭VII IV I", **{"in": "C Mixolydian"})], C)]
    out += [(sections, key, False, False, False, ()) for sections, key in songs]
    for text, key in (("i IV", Am), ("I ♭VI IV I", C), ("I V/vi vi IV", C), ("I V IV I", C), ("I V vi IV", C),
                      ("♭VI ♭VII I", C), ("iv7 ♭VII7 I", C)):
        out.append(([loop(text)], key, True, False, False, ()))
    out.append(([loop("I V vi IV")], C, False, False, False, None))
    for sections in _older_records():
        out.append((sections, C, False, False, False, [[None, "x", 3.0]]))
    good = loop("I V vi IV", **{"in": 7, "kind": 3, "filled": "yes"})
    out += [([good], C, False, False, False, "nope"), ([good], "C major", False, False, False, ()),
            ([good], None, False, False, False, ())]
    out += _sheet_inputs()
    return tuple(out)


def colour_records() -> list[dict]:
    from caracole.viewer.colours import colours_of

    out = []
    for sections, key, uncertain, auto, ireal, bass in colour_inputs():
        found = colours_of(sections, key, uncertain=uncertain, auto=auto, ireal=ireal, bass=bass)
        out.append({"fn": HELPER + "colours_of",
                    "args": [sections, key_row(key) if isinstance(key, Key) else key, uncertain, auto, ireal,
                             list(bass) if isinstance(bass, tuple) else bass],
                    "out": found})
    return out


def test_every_colour_and_its_near_miss_is_in_the_vectors():
    from caracole.viewer.colours import COLOURS

    found = {c.split("/")[0] for r in colour_records() for section in r["out"] for c in section}
    assert found == {r.id for r in COLOURS}
    assert sum(1 for _ in _sheet_inputs()) >= len(viewer_corpus.sheets()) // 2, "the corpus sheets' records"


def test_harmony_colours_vectors_are_colours_pys_answers():
    check(VECTORS / "harmony/colours.jsonl",
          jsonl(colour_records(), corpus="harmony/colours", made_by=MADE_BY))
