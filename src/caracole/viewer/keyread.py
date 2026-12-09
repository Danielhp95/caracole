"""The one key reader: a song's tonic first, then its mode among the seven, a blues pass, and how
sure the reading is, all in whole numbers so that the phone reads the same key to the byte.

A song comes as its sections, each a list of ``(chord, weight)``: a weight of 1 a chord on a
sheet, the milliseconds a chord sounds on an auto sheet. ``W`` is the song's whole weight.

**The tonic.** A blues pass first: a tonic ``t`` is a blues tonic when dominant sevenths sit on
at least two of ``t``, ``t+5`` and ``t+7``, chords rooted on those three with a major third or
none (a power chord) hold at least three quarters of the weight, and every chord rooted on ``t``
is major or dominant (none minor); the blues tonics are then the only candidates, else all twelve.
A minor chord there is no blues's: counted, a turnaround's ii7 stood in for a I and its secondary
dominants for the IV and V (C A7 Dm7 G7 read as a blues in D, an AABA standard's bridge of them
too), and a minor blues (Am7 Dm7 E7, its A7 going to iv) read as A major. A minor blues is so no
blues here: it reads in its minor, its mode by its tonic's chords as any reading's (bug hunt,
2026-12-09). Each candidate scores

    8·(2·R + 2·A + V + IV + 2·H) + (8·W_first if the first section starts on t)
                                  + (2·W_last if the last ends on t)

with R the weight of chords rooted ``t`` that aren't diminished, A of those that come right
after a major chord a fifth above, or minor ones arrived at by the Aeolian cadence (the two held
chords before them major on ``t+8`` and ``t+10``, bVI-bVII-i or bVII-bVI-i), V of major chords on ``t+7``, IV of any chord on ``t+5``,
and H (``HELD``) the weight of the chords that ``t``'s major key holds, or its minor key
(``harmony._holds``: a raised sixth and seventh on its V and vii, a raised seventh on i), the
more of the two. The score is in eighths of a weight (``EIGHTHS``), so that the end's quarter
and ``read_flat``'s half are whole numbers: no floor, and chords weighing 1 or 1000 each (the
page's guess and keys.py's) read the same key, score for score a thousand times over.
The best is the highest score, then the song's first chord's root, then the lower pitch class.

H is what reads a minor key from its own chords. Without it, a song written from its bVI, IV, V
or vi (an intro, a loop begun on its second chord) took its first chord's root for the tonic, a
mode on the same notes (bVI as Lydian, V as Mixolydian) that its major or minor scale doesn't
hold; and a minor song's bIII and bVI collect V-I credit its own cadences (bVII-i, bVI-bVII-i,
iv-i, v-i) don't. Measured on the survey's stated keys (docs/superpowers/plans/
2026-12-08-harmonic-sections.md, "Milestone 2's minor round"): counting H once, three or four times
broke shapes of ``SHAPES``; twice reads every shape and the most tonics. Of minor's cadences,
crediting v-i, iv-i or any bVII-i read fewer tonics right; the Aeolian cadence alone (bVI and
bVII both, in either order, then i) reads more, and is what reads that loop played evenly from
its bVI or bVII ("F G Am" or "G F Am" over and over) as minor: there the start's whole weight
on F or G outweighed what H holds for A.
Only the song's first and last sections count for where it starts and ends: a bonus for every
section that starts on ``t`` let a chorus played more often than the verse (one that starts on
IV) carry the key away from the tonic its chords hold, and of the variants measured (each
section, each distinct loop, start and end a quarter, the first and last chord alone, none) this
is the one that reads every shape of test_viewer_keyread.py's ``SHAPES``.

**The mode.** A blues is Ionian (its I7 and IV7 are home, not borrowed). Otherwise the modes
whose third matches the thirds of the chords rooted on the tonic (all seven when none has one)
are tried, and the one that holds the most weight (``harmony._holds``) wins, then the earlier in
``MODE_ORDER``. ``fit`` is that weight in thousandths of ``W``; a blues's is the weight of its
chords rooted on ``t``, ``t+5`` and ``t+7`` with a major third or none (three quarters at least,
by the blues test).

**Lifts** are found before any of that (``find_lifts``): a last chorus a semitone or a tone up
is the same song lifted, not a new key, so its chords are scored transposed back down, until a
section plays what came before as it was first played (the lift's ``until``). A loop of fewer
than ``LIFT_DISTINCT`` chords a step up is a sequence (a jazz standard's ii–V chain), no lift.
A lifted run reaches its section's end and a lift ends only at a section's start, so a sheet
of one section finds no lift that comes back down within it (no lift at all: the chords read as
they are); and a lift that never ends adds to a later one, the later section read down by both.

**A section's own key** (``section_keys``) only when its tonic holds the section whole: a
section of at least ``LIFT_LEAST`` held chords, not lifted, read on its own as a certain key on
another tonic that it starts or ends on, scoring more than the song's tonic does on it by at
least a tenth of that, and with at least ``OWN_SHARE`` of its weight on chords the song's key
doesn't hold. Two borrowed chords are no modulation, nor is a chorus that starts on vi, IV or ii
of the song's own notes.

**No sections** (``read_flat``: a sheet's chords as played, an auto sheet's as heard): the chords
are one section, but where they start and end counts for at most ``FLAT_EDGE`` (half) of their
weight, as the first and last of two sections would: the whole song's weight on where it starts
read "F C G C F C G C C G Am F C G F C" in F. Half, measured on the survey's stated keys against
a quarter, an eighth, the whole, none and the first repeated loop, reads the most tonics right
and still reads a lone "Am F C G" in A minor. Chords that are one loop played over whole (their
held chords one cycle repeated) are the exception: there the start counts its whole weight, as in
a song of one section, for half let a minor loop that plays its bVII twice and ends on it ("Am G
F G", All Along the Watchtower's) read on the bVII once played twice or more.

**Doubt.** ``second`` is the runner-up tonic's key, ``margin`` the score between them, never
negative (0 when the blues pass kept a tonic the runner-up outscores), and 0 too when no chord
rooted on the tonic is other than diminished (nothing sounds the tonic as home); a reading is
uncertain when ``10 * margin < score``. No float is compared anywhere here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from caracole.viewer import harmony
from caracole.viewer.theory import Chord, Key

Weighted = tuple[Chord, int]
Token = tuple[int, str | None]  # a chord's root and its third

MODE_ORDER = ("ionian", "aeolian", "mixolydian", "dorian", "lydian", "phrygian", "locrian")
BLUES_SHARE = (3, 4)  # a blues tonic's I, IV and V hold at least three quarters of the weight
LIFT_STEPS = (1, 2)  # a lift is a semitone or a tone up
LIFT_LEAST = 4  # held chords a lifted run, or a section with a key of its own, has at least
LIFT_DISTINCT = 3  # different chords a lifted run's loop has at least: two a step up are a sequence
OWN_SHARE = (1, 4)  # a section's own key: at least a quarter of its weight outside the song's key
FLAT_EDGE = (1, 2)  # chords read with no sections: the start and end count for half the weight at most
HELD = 2  # a tonic's score counts twice the weight its major or minor key holds
EIGHTHS = 8  # the tonic step's unit: an eighth of a weight, so that a quarter and FLAT_EDGE's half are whole

_MAJOR_THIRD = ("ionian", "mixolydian", "lydian")


@dataclass(frozen=True)
class Lift:
    """A run lifted ``steps`` semitones from chord ``at`` (an index into section ``section``'s
    chords as given) on, to the start of section ``until``, where the music comes back down, or
    to the song's end (None)."""

    section: int
    at: int
    steps: int
    until: int | None = None


@dataclass(frozen=True)
class KeyReading:
    key: Key
    blues: bool
    score: int
    second: Key | None
    margin: int
    fit: int
    lifts: tuple[Lift, ...] = ()
    sections: tuple[Key | None, ...] = ()

    @property
    def uncertain(self) -> bool:
        return 10 * self.margin < self.score


def _third(chord: Chord) -> str | None:
    iv = chord.intervals
    return "M" if 4 in iv else "m" if 3 in iv else None


def _diminished(chord: Chord) -> bool:
    iv = chord.intervals
    return 3 in iv and 6 in iv and 7 not in iv


def _dominant_seventh(chord: Chord) -> bool:
    iv = chord.intervals
    return 4 in iv and 10 in iv and 11 not in iv


def _blues_held(t: int, chords: Sequence[Weighted]) -> int:
    """The weight of chords rooted on ``t``, ``t+5`` and ``t+7`` with a major third or none (a
    power chord): a blues's fit, as its I7 and IV7 hold notes no one mode holds. A minor chord there
    is no blues's (colours.py's blues rule reads the same thirds)."""
    degrees = {t, (t + 5) % 12, (t + 7) % 12}
    return sum(w for c, w in chords if c.root in degrees and _third(c) != "m")


def _blues(t: int, chords: Sequence[Weighted], whole: int) -> bool:
    degrees = {t, (t + 5) % 12, (t + 7) % 12}
    sevenths = {c.root for c, _ in chords if c.root in degrees and _dominant_seventh(c)}
    tonic = [c for c, _ in chords if c.root == t]
    if not tonic or any(_third(c) == "m" for c in tonic):
        return False  # its I major or dominant: a minor ii (C A7 Dm7 G7's Dm7) stands in for no I
    held = _blues_held(t, chords)
    return len(sevenths) >= 2 and BLUES_SHARE[1] * held >= BLUES_SHARE[0] * whole


def _score(t: int, sections: Sequence[Sequence[Weighted]], edge: int | None = None) -> int:
    """The tonic ``t``'s score, in ``EIGHTHS`` of a weight (the end's quarter and ``FLAT_EDGE``'s
    half of a weight are whole numbers there); ``edge``, when given, in eighths too, the most the
    first and last sections' weights count for where the song starts and ends (``read_flat``)."""
    fifth, fourth = (t + 7) % 12, (t + 5) % 12
    aeolian = {((t + 8) % 12, "M"), ((t + 10) % 12, "M")}  # bVI and bVII, major
    major, minor = Key(t, "ionian"), Key(t, "aeolian")
    score = held_major = held_minor = 0
    before: Chord | None = None  # the chord played before, across a section's end too
    played: list[Token] = []  # the held chords played before, a chord held over several lines once
    for section in sections:
        for chord, w in section:
            token = (chord.root, _third(chord))
            if chord.root == t:
                if not _diminished(chord):
                    score += 2 * w
                if before is not None and before.root == fifth and _third(before) == "M":
                    score += 2 * w
                if token[1] == "m" and played and played[-1] != token and set(played[-2:]) == aeolian:
                    score += 2 * w  # the Aeolian cadence, bVI-bVII-i or bVII-bVI-i
            elif chord.root == fifth and _third(chord) == "M":
                score += w
            elif chord.root == fourth:
                score += w
            held_major += w if harmony._holds(major, chord) else 0
            held_minor += w if harmony._holds(minor, chord) else 0
            before = chord
            if not played or played[-1] != token:
                played.append(token)
    score = EIGHTHS * (score + HELD * max(held_major, held_minor))
    given = [section for section in sections if section]
    if given:
        first, last = (EIGHTHS * sum(w for _, w in given[i]) for i in (0, -1))
        if edge is not None:
            first, last = min(first, edge), min(last, edge)
        if given[0][0][0].root == t:
            score += first
        if given[-1][-1][0].root == t:
            score += last // 4
    return score


def _mode(t: int, chords: Sequence[Weighted]) -> tuple[str, int]:
    """The mode on ``t`` and the weight it holds."""
    thirds = {_third(c) for c, _ in chords if c.root == t} - {None}
    modes = [m for m in MODE_ORDER if not thirds or ("M" if m in _MAJOR_THIRD else "m") in thirds]
    best: tuple[int, int, str] | None = None
    for m in modes:
        fit = sum(w for c, w in chords if harmony._holds(Key(t, m), c))
        if best is None or (fit, -MODE_ORDER.index(m)) > best[:2]:
            best = (fit, -MODE_ORDER.index(m), m)
    assert best is not None
    return best[2], best[0]


def _tonics(sections: Sequence[Sequence[Weighted]],
            edge: int | None = None) -> tuple[int, int, int | None, int] | None:
    """(tonic, its score, the runner-up, its score), or None for no weight."""
    chords = [x for section in sections for x in section]
    whole = sum(w for _, w in chords)
    if not chords or whole <= 0:
        return None
    first = chords[0][0].root
    blues = [t for t in range(12) if _blues(t, chords, whole)]
    candidates = blues or list(range(12))
    scores = {t: _score(t, sections, edge) for t in range(12)}

    def rank(t: int) -> tuple[int, bool, int]:
        return scores[t], t == first, -t

    best = max(candidates, key=rank)
    others = [t for t in range(12) if t != best]
    second = max(others, key=rank)
    return best, scores[best], second, scores[second]


# --- lifts ---------------------------------------------------------------------------------------


def _held(section: Sequence[Weighted]) -> list[tuple[Token, int]]:
    """The section's tokens, a chord held over several lines once, each with the index of its
    first chord as given."""
    held: list[tuple[Token, int]] = []
    for i, (chord, _) in enumerate(section):
        token = (chord.root, _third(chord))
        if not held or held[-1][0] != token:
            held.append((token, i))
    return held


def _down(token: Token, steps: int) -> Token:
    return (token[0] - steps) % 12, token[1]


def _cycle(tokens: Sequence[Token]) -> tuple[Token, ...]:
    """The tokens folded to their shortest whole period (the whole run when none repeats)."""
    return tuple(tokens[: harmony._period(tokens)])  # type: ignore[arg-type]


def _rotation(a: tuple[Token, ...], b: tuple[Token, ...]) -> bool:
    return len(a) == len(b) and any(a[i:] + a[:i] == b for i in range(len(a)))


def find_lifts(sections: Sequence[Sequence[Weighted]]) -> tuple[Lift, ...]:
    """The runs lifted a semitone or a tone (``LIFT_STEPS``, tried in that order): from a start
    ``p`` of a section (never the song's first chord), the rest of the section, at least
    ``LIFT_LEAST`` held chords, folded to its cycle, which shifted down is a rotation of an earlier
    section's folded cycle or of the cycle the section played before ``p``, and has at least
    ``LIFT_DISTINCT`` different chords. The scan goes on with its chords read back down, so a
    second lift adds to it; every lift running ends (``until``) at a section whose folded cycle,
    as played, is a rotation of an earlier one's read back down: the music came home."""
    lifts: list[Lift] = []
    earlier: list[tuple[Token, ...]] = []  # each section's folded cycle, read back
    shift = 0
    for s, section in enumerate(sections):
        held = _held(section)
        tokens = [token for token, _ in held]
        if shift and tokens and any(_rotation(_cycle(tokens), c) for c in earlier):
            lifts = [replace(x, until=s) if x.until is None else x for x in lifts]
            shift = 0
        tokens = [_down(token, shift) for token in tokens]
        for p in range(0 if s else 1, len(tokens) - LIFT_LEAST + 1):
            cycle = _cycle(tokens[p:])
            if len(set(cycle)) < LIFT_DISTINCT:
                continue
            pool = [*earlier, _cycle(tokens[:p])] if p else earlier
            for d in LIFT_STEPS:
                lowered = tuple(_down(token, d) for token in cycle)
                if any(_rotation(lowered, c) for c in pool):
                    lifts.append(Lift(s, held[p][1], d))
                    shift += d
                    tokens[p:] = [_down(token, d) for token in tokens[p:]]
                    break
        if tokens:
            earlier.append(_cycle(tokens))
    return tuple(lifts)


def _lowered(sections: Sequence[Sequence[Weighted]], lifts: Sequence[Lift]) -> list[list[Weighted]]:
    """The sections with each lifted chord transposed down by the steps of the lifts running."""
    at: dict[tuple[int, int], int] = {}
    for lift in lifts:
        at[lift.section, lift.at] = at.get((lift.section, lift.at), 0) + lift.steps
        if lift.until is not None:
            at[lift.until, 0] = at.get((lift.until, 0), 0) - lift.steps
    shift = 0
    out: list[list[Weighted]] = []
    for s, section in enumerate(sections):
        row: list[Weighted] = []
        for i, (chord, w) in enumerate(section):
            shift += at.get((s, i), 0)
            if shift:
                bass = None if chord.bass is None else (chord.bass - shift) % 12
                chord = replace(chord, root=(chord.root - shift) % 12, bass=bass)
            row.append((chord, w))
        out.append(row)
    return out


# --- a section's own key -------------------------------------------------------------------------


def section_keys(sections: Sequence[Sequence[Weighted]], song: Key,
                 lifts: tuple[Lift, ...]) -> tuple[Key | None, ...]:
    """Each section's own key where its tonic holds it whole, else None. A section is lifted when
    a lift starts in it or before it and hasn't ended: its chords are read back down, and it
    keeps the song's."""
    def lifted(s: int) -> bool:
        return any(x.section <= s and (x.until is None or s < x.until) for x in lifts)

    return tuple(None if lifted(s) else _own_key(section, song) for s, section in enumerate(sections))


def _own_key(section: Sequence[Weighted], song: Key) -> Key | None:
    if len(_held(section)) < LIFT_LEAST:
        return None
    own = read_key([section])
    if own is None or own.key.tonic == song.tonic or own.uncertain:
        return None
    if own.key.tonic not in (section[0][0].root, section[-1][0].root):
        return None
    weight = sum(w for _, w in section)
    outside = sum(w for c, w in section if not harmony._holds(song, c))
    if OWN_SHARE[1] * outside < OWN_SHARE[0] * weight:
        return None  # the song's own notes: a relative mode, nothing modulated
    theirs = _score(song.tonic, [section])
    if own.score <= theirs or 10 * (own.score - theirs) < theirs:
        return None
    return own.key


def read_key(sections: Sequence[Sequence[Weighted]]) -> KeyReading | None:
    """The song's key, read from its sections with their lifts read back down; None when there is
    nothing to read."""
    return _read(sections, None)


def read_flat(chords: Sequence[Weighted]) -> KeyReading | None:
    """The key of chords given with no sections (a sheet's played chords, an auto sheet's heard
    ones), read as one section whose start and end count for at most ``FLAT_EDGE`` of its weight,
    as the first and last of two sections would (the module's notes); chords that are one loop
    played over whole, at least twice, count where they start at their whole weight, as one
    section does."""
    whole = sum(w for _, w in chords)
    tokens = [token for token, _ in _held(chords)]
    if len(tokens) > 1 and harmony._period(tokens) < len(tokens):  # type: ignore[arg-type]
        return _read([list(chords)], EIGHTHS * whole)
    return _read([list(chords)], EIGHTHS * whole * FLAT_EDGE[0] // FLAT_EDGE[1])


def _read(sections: Sequence[Sequence[Weighted]], edge: int | None) -> KeyReading | None:
    lifts = find_lifts(sections)
    secs = _lowered(sections, lifts)
    found = _tonics(secs, edge)
    if found is None:
        return None
    best, score, second, second_score = found
    chords = [x for s in secs for x in s]
    whole = sum(w for _, w in chords)
    blues = _blues(best, chords, whole)
    if blues:
        mode, fit = "ionian", _blues_held(best, chords)
    else:
        mode, fit = _mode(best, chords)
    runner: Key | None = None
    if second is not None:
        runner = Key(second, "ionian" if _blues(second, chords, whole) else _mode(second, chords)[0])
    key = Key(best, mode)
    rooted = any(c.root == best and not _diminished(c) for c, _ in chords)
    margin = max(0, score - second_score) if rooted else 0
    # One section's own key is the song's: none to read again (and no reading reads itself).
    own = section_keys(sections, key, lifts) if len(secs) > 1 else (None,)
    return KeyReading(key, blues, score, runner, margin, 1000 * fit // whole, lifts, own)
