"""The instruments the sheet viewer draws a sheet's chords for: guitar, ukulele (high G, low G, baritone), piano,
harmonica, flute, recorder, tin whistle, low whistle and handpan.

The instrument is one setting of the viewer, the player's rather than a song's (viewer.js ``state.inst``, kept once
for every page as the rail of necks is, and in the address as ``inst=``). Switching it never moves the song: a
sheet's chord names play as they stand on every instrument, each drawing its own shapes for them. An instrument
with no capo (``capo`` False: the piano) plays the chords as they sound, the capo folded in (version.py
``for_instrument``), and the guitar's capo comes back with the guitar.

``INSTRUMENTS`` lists them in the menu's order, each an ``Instrument``:

- ``id``: its name in the address (``inst=ukulele``) and in the page's data; ``name``, the menu's;
- ``kind``: "strings", a fretted instrument drawn as a chord box (instruments.js ``box``) and a neck, whose
  ``tuning`` is each string's open note as MIDI, in the order a box draws them left to right (a guitar's low E
  first, a ukulele's 4th string first: G4, an octave above its C4 string, re-entrant); "keys", a keyboard strip
  (instruments.js ``keyboard``); any other kind is drawn by a script that registers it (instruments.js
  ``register``), and the viewer offers it only then: "harmonica" and "wind" (the flute, the recorder, the
  whistles) by winds.js, from harp.py's and winds.py's tables, and "pan" (the handpan) by handpan.js, from
  handpan.py's;
- ``capo``: whether it takes a capo;
- ``shapes``: where the page's ``voicings`` file its chord shapes: "" for the guitar's own keys (voicings.py),
  else the prefix of its table's keys ("ukulele:", "piano:"); ``offset``: its shapes for a root are its table's
  for the root this many semitones up (the baritone's, the ukulele's a fourth lower: 5);
- ``easy``: the name of its table of easy keys (``EASY``), whose chords sit well under the fingers, which the
  viewer's Easy keys row offers before the capo; None for none;
- ``voice``: the sound strum.js makes for it ("guitar", "ukulele", "piano", "reed", "flute", "recorder",
  "whistle", "low-whistle", "handpan");
- ``sounds``: how many semitones its notes sound above where its music is written (0: at concert pitch);
- ``about``: a line on it, the title of the settings' Instrument menu;
- ``tab``: its name in short, on the rail's first tab, its necks or its own drawing ("Baritone"), where its own is
  too long for the rail at its narrowest; "" for its ``name``;
- ``layout``: the entry of its family's table it plays ("flute", "recorder", "whistle": winds.py's fingerings;
  "d-kurd-10": handpan.py's ``PANS``), "" for none;
- ``variants``: the ways it comes that the player picks among (a whistle's keys), each a ``Variant``: ``id`` its
  name in the address (``var=``) and in the page's data, ``label`` its chip, ``name`` the words after the
  instrument's name ("in C": "Tin whistle in C"), ``bottom`` a whistle's lowest note as it sounds; () for none;
  ``variant``, the default one's ``id`` ("" for none). ``variant_of`` gives the one an id names (the default for
  an id it lacks), ``named`` the instrument's name with it, ``variants_data`` the page's static block's
  ``winds.variants``.

Their shapes, all from the chord's name alone:

- the ukuleles' are chords-db's (``voicings-ukulele.json``, voicings.py), filed by the guitar's keys
  (``voicings.voicing_keys``), so a page needs no other: a quality the ukulele file has is its own, one it has
  not (a power chord; a chord of five notes or more, whose four-string shapes leave the root out) its nearest
  (``ukulele_quality``), and a slash chord the plain chord, its bass left to the bass player. High G and low G
  share them: only the 4th string's octave differs. The baritone (DGBE) plays the same shapes a fourth lower
  (``offset``): a ukulele's C shape is its G, as the guitar's top four strings are tuned;
- the piano's are computed from the chord's notes (``piano_positions``): root position, then two inversions to
  step through as a guitar's shapes are, the right hand alone, in the two octaves from middle C every keyboard
  draws (C4 to B5), a slash chord's bass under it where it fits there.

``chord_shapes`` gives the shapes the viewer shows a chord on an instrument (viewer.js ``shapesOf``), for what
shows the same beside the page; ``page_voicings`` and ``entries`` are what a page's data carries (page.py).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any

from caracole.viewer.theory import MODES, QUALITIES, SCALES, Chord, Key, key_name
from caracole.viewer.voicings import TUNING, Position, _nearest, load_voicings, voicing_keys


@dataclass(frozen=True)
class Variant:
    """One way an instrument comes, which the player picks (the module's docstring: ``variants``)."""

    id: str
    label: str
    name: str
    bottom: int | None = None


@dataclass(frozen=True)
class Instrument:
    """An instrument the viewer draws chords for (the module's docstring)."""

    id: str
    name: str
    kind: str
    tuning: tuple[int, ...] = ()
    capo: bool = True
    shapes: str = ""
    easy: str | None = None
    voice: str = "guitar"
    sounds: int = 0
    offset: int = 0
    about: str = ""
    tab: str = ""
    layout: str = ""
    variants: tuple[Variant, ...] = ()
    variant: str = ""


GUITAR = Instrument("guitar", "Guitar", "strings", TUNING, about="Standard tuning, E A D G B E.")
UKULELE = Instrument("ukulele", "Ukulele", "strings", (67, 60, 64, 69), shapes="ukulele:", easy="ukulele",
                     voice="ukulele", about="G C E A, high G.")  # G4 C4 E4 A4: re-entrant
UKULELE_LOW_G = Instrument("ukulele-low-g", "Ukulele, low G", "strings", (55, 60, 64, 69), shapes="ukulele:",
                           easy="ukulele", voice="ukulele", about="G C E A, low G.",
                           tab="Ukulele")  # G3 C4 E4 A4
BARITONE = Instrument("baritone", "Baritone ukulele", "strings", (50, 55, 59, 64), shapes="ukulele:",
                      easy="baritone", voice="ukulele", offset=5, tab="Baritone",
                      about="D G B E, a guitar's top 4 strings: ukulele shapes, named a 4th lower.")
PIANO = Instrument("piano", "Piano", "keys", capo=False, shapes="piano:", voice="piano",
                   about="Chords as they sound, capo folded in: root position and 2 inversions, C4 to B5.")

# Drawn by viewer/winds.js, from harp.py's and winds.py's tables (page.py): none takes a capo.
HARMONICA = Instrument("harmonica", "Harmonica", "harmonica", capo=False, voice="reed",
                       about="10-hole diatonic, Richter tuned: the harps for the song in their positions, "
                             "each chord's holes on the one chosen.")
FLUTE = Instrument("flute", "Flute", "wind", capo=False, voice="flute", layout="flute",
                   about="Concert flute, as the song sounds: the key's scale and each chord's notes, fingered.")
RECORDER = Instrument("recorder", "Recorder", "wind", capo=False, voice="recorder", sounds=12, layout="recorder",
                      about="Soprano recorder, baroque or German fingering. Sounds an octave above the notes it reads.")

# The whistles, in the keys the makers sell (R6): the tin whistle's C to G in octave 5 and its A and Bb below the D
# whistle (A4, Bb4); the low whistle's in octave 4. Each fingered on winds.py's one chart, from its lowest note.
WHISTLE = Instrument("whistle", "Tin whistle", "wind", capo=False, voice="whistle", easy="whistle", tab="Whistle",
                     layout="whistle", variant="d", about="Tin whistle, six holes, in the key you choose: its lowest "
                                                          "note names it.",
                     variants=(Variant("c", "C", "in C", 72), Variant("d", "D", "in D", 74),
                               Variant("eb", "Eb", "in Eb", 75), Variant("f", "F", "in F", 77),
                               Variant("g", "G", "in G", 79), Variant("a", "A", "in A", 69),
                               Variant("bb", "Bb", "in Bb", 70)))
LOW_WHISTLE = Instrument("low-whistle", "Low whistle", "wind", capo=False, voice="low-whistle", easy="whistle",
                         layout="whistle", variant="d", tab="Low wh.",  # "Low whistle" overflows the rail at 1200 px
                         about="Low whistle: the tin whistle's fingerings, lower, in the key you choose.",
                         variants=(Variant("c", "C", "in C", 60), Variant("d", "D", "in D", 62),
                                   Variant("eb", "Eb", "in Eb", 63), Variant("e", "E", "in E", 64),
                                   Variant("f", "F", "in F", 65), Variant("g", "G", "in G", 67)))

# The handpan: its one pan, D Kurd 10 (the owner's decision of 2026-12-01), handpan.py's PANS entry its layout names.
HANDPAN = Instrument("handpan", "Handpan", "pan", capo=False, voice="handpan", easy="d-kurd", layout="d-kurd-10",
                     about="Handpan in D Kurd 10, seen from above as it sits on your lap: the ding in the centre, A3 "
                           "nearest you, Bb3 lower left, A4 farthest, C5 just right of it; the higher the note, the "
                           "smaller its field.")

INSTRUMENTS: tuple[Instrument, ...] = (GUITAR, UKULELE, UKULELE_LOW_G, BARITONE, PIANO, HARMONICA, FLUTE, RECORDER,
                                       WHISTLE, LOW_WHISTLE, HANDPAN)
_BY_ID = {i.id: i for i in INSTRUMENTS}


def instrument(name: str | None) -> Instrument:
    """The instrument an address names (``inst=ukulele``), the guitar for none or one caracole has not."""
    return _BY_ID.get(name or "", GUITAR)


def variant_of(inst: Instrument, id: str | None) -> Variant | None:
    """The variant of ``inst`` that ``id`` names; its default for None or an id it lacks; None for an instrument
    with no variants."""
    by_id = {v.id: v for v in inst.variants}
    return by_id.get(id or "", by_id.get(inst.variant)) if inst.variants else None


def named(inst: Instrument, id: str | None = None) -> str:
    """The instrument's name, with the name of its variant ``id`` (``variant_of``) where it has any: "Tin whistle
    in C"; a pan's with its pan's, whatever ``id`` asks: "Handpan D Kurd 10"."""
    if inst.kind == "pan":
        from caracole.viewer.handpan import PANS

        return f"{inst.name} {PANS[inst.layout].name}"
    v = variant_of(inst, id)
    return inst.name if v is None else f"{inst.name} {v.name}"


def variants_data() -> dict[str, list[list[Any]]]:
    """The page's static block's ``winds.variants``: for each instrument that has any, in the menu's order, its
    variants, each ``[id, label, name, bottom]``. A fresh copy."""
    return {inst.id: [[v.id, v.label, v.name, v.bottom] for v in inst.variants]
            for inst in INSTRUMENTS if inst.variants}


# The keys whose chords sit well on each table's instrument: the tonics of its easy major keys, then of its easy
# minor ones. The ukulele's C, F, G, Bb, Am, Dm; the baritone's, the same shapes a fourth lower: G, C, D, F, Em, Am.
# A whistle's is relative to its variant's lowest note: its own key and the fourth above, and their relative minors
# (a D whistle's D, G, Em, Bm).
EASY: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "ukulele": ((0, 5, 7, 10), (9, 2)),
    "baritone": ((7, 0, 2, 5), (4, 9)),
    "whistle": ((0, 5), (2, 9)),
    "d-kurd": ((5,), (2,)),  # the D Kurd: F major and D minor, whole on the pan (its other modes by their notes)
}


def is_easy(table: str, key: Key) -> bool:
    """Whether ``key`` is easy on the instruments of ``table`` (``EASY``): a major or minor key by its tonic, another
    mode by its notes, those of an easy major key (D dorian's are C major's)."""
    majors, minors = EASY[table]
    if key.mode == "ionian":
        return key.tonic in majors
    if key.mode == "aeolian":
        return key.tonic in minors
    return (key.tonic - SCALES["ionian"][MODES.index(key.mode)]) % 12 in majors


def easy_names(inst: Instrument, variant: str | None = None) -> list[str]:
    """The keys that sit well on ``inst`` by name: its table's easy major keys, then its minor ones, counted from its
    variant's lowest note where it has one (``variant_of``): a D whistle's ["D", "G", "Em", "Bm"]."""
    if inst.easy is None:
        return []
    v = variant_of(inst, variant)
    up = 0 if v is None or v.bottom is None else v.bottom % 12
    majors, minors = EASY[inst.easy]
    return ([key_name(Key((t + up) % 12, "ionian")) for t in majors]
            + [key_name(Key((t + up) % 12, "aeolian")) for t in minors])


def easy_keys(table: str) -> dict[str, list[list[Any]]]:
    """The easy keys of ``table`` in every mode, as the page's data gives them (``easy[table][mode]``): each
    ``[tonic, name]``, its pitch class and its name (``theory.key_name``), in the order of the pitch classes. The
    viewer offers them nearest the key played first. A copy of the answer kept."""
    return {mode: [list(entry) for entry in keys] for mode, keys in _easy_keys(table)}


@lru_cache(maxsize=None)
def _easy_keys(table: str) -> tuple[tuple[str, tuple[tuple[int, str], ...]], ...]:
    return tuple((mode, tuple((tonic, key_name(Key(tonic, mode))) for tonic in range(12)
                              if is_easy(table, Key(tonic, mode)))) for mode in MODES)


# --- the ukuleles' shapes ---------------------------------------------------------------------------------


def ukulele_quality(fingering: str) -> str:
    """The quality the ukulele shows for a chord the guitar files under ``fingering`` (a quality,
    ``voicings.voicing_keys``): the same where the ukulele file has it, else its nearest (``voicings._nearest``):
    C5 is C, C9 C7."""
    data = load_voicings("ukulele")
    if fingering in data:
        return fingering
    return _nearest(Chord(0, fingering) if fingering in QUALITIES else Chord(0, ""), data)


def ukulele_shapes(fingering: str) -> list[list[Position]]:
    """The ukulele's shapes for a chord the guitar files under ``fingering``, on every root (pitch class 0, C,
    first), as high G and low G play them; the baritone's for a root are those of the root five semitones up."""
    return load_voicings("ukulele")[ukulele_quality(fingering)]


# --- the piano's -------------------------------------------------------------------------------------------

LOW, HIGH = 60, 83  # the keyboard's window, C4 to B5: every note a position plays, as every keyboard draws it


def stacked(chord: Chord) -> list[int]:
    """The chord's intervals as a pianist stacks them up from the root: the third (or a sus chord's second or
    fourth), the fifth, the seventh or sixth, then what is left above the octave, a ninth, an eleventh, a
    thirteenth (C13: C E G Bb D A; Cadd9: C E G D; C6: C E G A)."""
    intervals = chord.intervals
    third = 4 if 4 in intervals else 3 if 3 in intervals else None
    if third is None:
        third = 5 if 5 in intervals else 2 if 2 in intervals else None  # sus4, sus2
    fifth = 7 if 7 in intervals else 6 if 6 in intervals else 8 if 8 in intervals else None
    seventh = 10 if 10 in intervals else 11 if 11 in intervals else 9 if 9 in intervals else None
    ranks = {0: 0, third: 1, fifth: 2, seventh: 3}
    return sorted(intervals, key=lambda i: (ranks[i], i) if i in ranks else (4, i + 12))


def piano_positions(chord: Chord) -> list[list[int]]:
    """The piano's positions of a chord, each the right hand's MIDI notes, low to high, within C4 to B5 (``LOW``,
    ``HIGH``): root position, then its first and second inversions (fewer for a chord of two notes), each moved by
    octaves so that its lowest note is from C4 to B4. No left hand (the owner's pick of 2026-12-04): a slash chord's
    bass is played under the chord where it fits the window, the chord an octave up if that makes room, else it is
    left out (``_with_bass``); a note past B5 (a wide chord's ninth or thirteenth) an octave lower (``_in_window``)."""
    root_position = []
    for interval in stacked(chord):
        pc = (chord.root + interval) % 12
        if not root_position:
            root_position.append(LOW + (pc - LOW) % 12)
        else:
            last = root_position[-1]
            root_position.append(last + ((pc - last) % 12 or 12))
    positions = [root_position]
    for _ in range(min(3, len(root_position)) - 1):
        before = positions[-1]
        moved = sorted(before[1:] + [before[0] + 12])
        octaves = -12 * ((moved[0] - LOW) // 12)
        positions.append([note + octaves for note in moved])
    return [_with_bass(chord.bass, _in_window(notes)) for notes in positions]


def _with_bass(bass: int | None, notes: list[int]) -> list[int]:
    """``notes`` with a slash chord's ``bass`` (a pitch class) under them: the nearest below their lowest, where it is
    in the window, else under the notes an octave up where they fit; else ``notes`` as they are."""
    if bass is None or notes[0] % 12 == bass:
        return notes
    for moved in (notes, [n + 12 for n in notes]):
        under = moved[0] - ((moved[0] - bass) % 12 or 12)
        if under >= LOW and moved[-1] <= HIGH:
            return [under, *moved]
    return notes


def _in_window(notes: list[int]) -> list[int]:
    """``notes`` with each past ``HIGH`` an octave lower (or more), once each, low to high."""
    folded = {n - 12 * -(-(n - HIGH) // 12) if n > HIGH else n for n in notes}
    return sorted(folded)


def piano_key(chord: Chord) -> str:
    """Where the page's ``voicings`` file a chord's piano positions on every root: "piano:" and its suffix as shown,
    then "|" and its bass's interval above the root, if any ("piano:m7|", "piano:|4" for C/E). viewer.js builds the
    same from the chord's data."""
    bass = "" if chord.bass is None else str((chord.bass - chord.root) % 12)
    return f"piano:{chord.suffix}|{bass}"


def on_root(chord: Chord, root: int) -> Chord:
    """``chord`` with ``root`` as its root, its bass moved with it."""
    if chord.bass is None:
        return replace(chord, root=root)
    return replace(chord, root=root, bass=(chord.bass - chord.root + root) % 12)


def piano_table(chord: Chord) -> list[list[list[int]]]:
    """The piano's positions of ``chord``'s kind on every root (pitch class 0, C, first): a copy of the answer
    kept."""
    return [[list(p) for p in positions] for positions in _piano_table(chord)]


@lru_cache(maxsize=4096)
def _piano_table(chord: Chord) -> tuple[tuple[tuple[int, ...], ...], ...]:
    return tuple(tuple(map(tuple, piano_positions(on_root(chord, root)))) for root in range(12))


# --- what a chord shows, and what a page carries ------------------------------------------------------------


def chord_shapes(inst: Instrument, chord: Chord, shift: int = 0,
                 given: dict[str, dict[str, Any]] | None = None) -> list[Any]:
    """The shapes the viewer shows ``chord`` moved ``shift`` semitones on ``inst`` (viewer.js ``shapesOf``), in its
    order: on the guitar the shapes the sheet gives that very chord first (``given``: ``voicings.sheet_shapes``),
    else chords-db's for its slash chord, else for its quality; on a ukulele the ukulele's for its quality
    (``ukulele_shapes``, at the instrument's ``offset``); on the piano its positions (``piano_positions``)."""
    root = (chord.root + shift) % 12
    if inst.kind == "keys":
        return piano_positions(on_root(chord, root))
    fingering, _, slash = voicing_keys(chord)
    if inst.shapes == "ukulele:":
        return list(ukulele_shapes(fingering)[(root + inst.offset) % 12])
    shown = f"{root},{chord.suffix},{'' if chord.bass is None else (chord.bass + shift) % 12}"
    if given and shown in given:
        return list(given[shown]["list"])
    data = load_voicings()
    if slash is not None and slash in data and data[slash][root]:
        return list(data[slash][root])
    return list(data[fingering][root]) if fingering in data else []


def page_voicings(fingerings: set[str], chords: list[Chord]) -> dict[str, Any]:
    """What the instruments add to a page's ``voicings``, beside the guitar's (``voicings.page_voicings``): the
    ukulele's shapes of each quality it shows for a guitar key the page's chords use (``fingerings``,
    ``voicings.voicing_keys``; ``ukulele_quality``; a slash key has none, as the plain chord is shown), under
    "ukulele:" ("ukulele:m7"), and for each chord's kind (``chords``) the piano's positions (``piano_key``), each on
    every root."""
    out: dict[str, Any] = {}
    uke = load_voicings("ukulele")
    for fingering in sorted(fingerings):
        if "/" not in fingering:
            quality = ukulele_quality(fingering)
            out["ukulele:" + quality] = uke[quality]
    for chord in chords:
        out.setdefault(piano_key(chord), piano_table(on_root(chord, 0)))
    return out


def entries(fingerings: set[str]) -> list[dict[str, Any]]:
    """The instruments as the page's data lists them (``instruments``), in the menu's order: each one's fields (the
    module's docstring), a fretted one's ``tuning``, and, for a ukulele, ``near``: each guitar key of the page's
    (``fingerings``) whose chords it shows as another quality, with that quality (``ukulele_quality``), where its
    shapes are filed ("ukulele:" and it) and what the card's note names ("No shape for this chord. Closest:
    C."); then its ``layout`` where it names one, and its default ``variant`` where it has variants (their list is
    the static block's, ``variants_data``)."""
    out = []
    for inst in INSTRUMENTS:
        entry: dict[str, Any] = {"id": inst.id, "name": inst.name, "kind": inst.kind, "capo": inst.capo,
                                 "shapes": inst.shapes, "offset": inst.offset, "easy": inst.easy, "voice": inst.voice,
                                 "sounds": inst.sounds, "about": inst.about, "tab": inst.tab or inst.name}
        if inst.tuning:
            entry["tuning"] = list(inst.tuning)
        if inst.shapes == "ukulele:":
            entry["near"] = {f: q for f in sorted(fingerings) if "/" not in f and (q := ukulele_quality(f)) != f}
        if inst.layout:
            entry["layout"] = inst.layout
        if inst.variants:
            entry["variant"] = inst.variant
        out.append(entry)
    return out

