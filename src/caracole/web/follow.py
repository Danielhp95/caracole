"""What a sheet's page needs to follow its song's recording by, beat by beat: ``following``, worked out by caracole serve
as it sends the page (web/recording.py), of what the models heard in the audio (autochords ``Heard``) and of the page's
own lines and chords, read back from its bytes (``drawn_of``). Pure: no database, no file, no clock.

Every time is in milliseconds of the recording, and every beat an index into ``beats``:

- **The beats and the bars** (``beats_of``) are the grid the sheet of this hearing is laid out on, by merge.py's own
  functions (``_beat_grid``, ``_bar_starts``, ``snap_to_beats``, called and never copied), so the light and an auto
  sheet's chart agree. A beat is where it was heard and a bar has the beats it was heard to have: nothing here is a
  tempo. A hearing of fewer than two beats, of a time no recording has, or of beats no music has, is none to follow.
- **The chord sounding from a beat on**, by the name the sheet has for it: its own chord (an index into the data's
  ``chords``) where it writes that very chord, or one of its root and third (Am for the Am7 heard: ``_named``), so that
  the page says one name for one chord; else its root, as the sheet would write it, and its suffix. Heard chords sound
  and a sheet writes shapes, under a capo, for a guitar tuned down, or in another key: ``offset`` is how many semitones
  lie between, the capo's unless another puts clearly more of the time heard on chords the sheet writes.
- **The line sung** (``lines_of``) is the page's own (its data's ``sung``: viewer/sung.py), moved to the recording's
  clock. The page reads its sheet once, top to bottom, and lights a chorus written once the first time alone; here each
  run of timed lines it left out is matched again, two lines or more that come back in their order lighting the sheet's
  once more, the nearest ones where it writes them twice.
- **The chords lit in a line** (``marks_of``), right or none: a line's chords are timed by the ones heard while it is
  sung where they are the same, in order (root and third compared, neighbours alike being one). The chord that rang on
  into the line may be written there or not; the one its next line begins with may come before that line is sung; and
  after a line far longer than the others comes music, which it needn't write.
"""

from __future__ import annotations

import bisect
import itertools
import json
import re
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from html import unescape
from typing import TYPE_CHECKING, Any

from caracole.autochords.merge import _bar_starts, _beat_grid, snap_to_beats
from caracole.viewer.sung import LINE_MATCH, MAX_SECONDS, line_key
from caracole.viewer.theory import SHARPS, Chord, parse_chord

if TYPE_CHECKING:
    from caracole.autochords.sheet import Heard

LONGEST = 4 * 3600  # seconds: a time past it is no recording's
QUICKEST = 0.1  # seconds: beats closer than this, by their median, are none
CLEARLY = 0.15  # of the time heard: how much more another offset than the capo's must explain
KINDS = 3  # and how many different chords must fit, or one less where hardly anything (HARDLY) does by the capo
HARDLY = 0.25
LONG = 1.75  # times the median line: a line sung for longer has music after it
AGAIN = 2  # lines that come back in their order, at least, for the sheet's to light again


# --- the page, read back ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Line:
    """A line the page draws (page.py ``_drawn``): its words, "" for one of chords alone; its chords in order, each an
    index into the data's ``chords``; and whether it is a row of bars."""

    words: str
    chords: tuple[int, ...]
    bars: bool


@dataclass(frozen=True)
class Drawn:
    """A sheet as its page holds it: its chords as written (None for a name that is no chord), its own capo, the lines
    of its song, and the line sung from each time on, on the lyrics' clock (the data's ``sung``)."""

    chords: tuple[Chord | None, ...]
    capo: int
    lines: tuple[Line, ...]
    sung: tuple[tuple[int, int | None], ...]


# As page.py writes them, every "<" of a song's own text escaped (``json_block``, ``escape``).
_DATA = re.compile(rb'<script type="application/json" id="song">(.*?)</script>', re.S)
_SECTION = re.compile(r'<section class="sec[^"]*">(.*?)</section>', re.S)
_LINE = re.compile(r'<p class="l([^"]*)">(.*?)</p>', re.S)
_CHORD = re.compile(r'<b class="c" data-c="(\d+)"')
_NO_WORDS = re.compile(r"<([bi]) [^>]*>.*?</\1>|<[^>]*>", re.S)  # a chord, a mark, a tag


def drawn_of(page: bytes) -> Drawn | None:
    """The sheet of a page caracole wrote (page.py ``build_viewer``), read back from its bytes: a kept version's page
    has no other text beside it. None for bytes that hold no such sheet."""
    found = _DATA.search(page)
    if found is None:
        return None
    try:
        data = json.loads(found.group(1))
        chords = tuple(None if c is None else _chord(*c[:3]) for c in data["chords"])
        sung = tuple((int(ms), n) for ms, n in data.get("sung") or ())
        text = page.decode("utf-8")
    except (ValueError, LookupError, TypeError):
        return None
    lines = []
    for section in _SECTION.findall(text):
        for kind, body in _LINE.findall(section):
            kinds = kind.split()
            lines.append(Line("" if "chords" in kinds else unescape(_NO_WORDS.sub("", body)),
                              tuple(map(int, _CHORD.findall(body))), "bars" in kinds))
    return Drawn(chords, data.get("capoSheet") or 0, tuple(lines), sung)


def _chord(root: int, suffix: str, bass: int | None) -> Chord | None:
    """A chord of the data's ``chords``, as page.py read it off the sheet."""
    chord = parse_chord(SHARPS[root] + suffix, strict=False)
    return None if chord is None else replace(chord, bass=bass)


# --- the beats, the bars and the chords --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Beats:
    """What was heard, on its beats: each beat's time; the beats that begin a bar; and the chord sounding from each beat
    it changes on, by the name it was heard by, None where none sounds."""

    at: tuple[int, ...]
    bars: tuple[int, ...]
    chords: tuple[tuple[int, str | None], ...]


def beats_of(heard: Heard) -> Beats | None:
    """``heard`` on its beats (the module's docstring), or None where there are none to follow."""
    times = [t for s in heard.segments for t in (s.start, s.end)] + [*heard.beats, *heard.downbeats]
    if not all(0 <= t <= LONGEST for t in times):
        return None
    found = sorted(set(heard.beats))
    if len(found) < 2 or statistics.median(b - a for a, b in itertools.pairwise(found)) < QUICKEST:
        return None
    segments = snap_to_beats(heard.segments, heard.beats)
    grid = _beat_grid(heard.beats, until=max((s.end for s in segments), default=0.0))
    index = {t: k for k, t in enumerate(grid)}
    bars = sorted({index[t] for t in _bar_starts(grid, [s.start for s in segments], heard.downbeats)})
    chords: list[tuple[int, str | None]] = []
    for s in segments:
        if chords and chords[-1][0] == index[s.start]:
            chords.pop()  # no rest before it
        chords += [(index[s.start], s.label), (index[s.end], None)]
    return Beats(tuple(round(t * 1000) for t in grid), tuple(bars), tuple(chords))


def _third(chord: Chord) -> int | None:
    """What tells a chord major from minor: the third above its root, in semitones; None for one with none (sus4, 5)."""
    return next((third for third in (4, 3) if third in chord.intervals), None)


def _alike(a: tuple[int, int | None], b: tuple[int, int | None]) -> bool:
    """Whether two chords, each its root and third, are one chord to the eye that follows them: a Dsus4 is the D or the
    Dm beside it."""
    return a[0] == b[0] and (a[1] == b[1] or a[1] is None or b[1] is None)


def _key(chord: Chord, down: int = 0) -> tuple[int, int | None]:
    return (chord.root - down) % 12, _third(chord)


def offset(beats: Beats, drawn: Drawn) -> int:
    """How many semitones the recording sounds above the chords the sheet writes, 0 to 11: its capo, unless another
    makes at least ``CLEARLY`` more of the time heard fall on chords it writes (of several, the nearest the capo). Two
    chords a fourth apart fit almost any song somewhere: ``KINDS`` different ones must say so, or two where as good as
    nothing fits by the capo (``HARDLY``)."""
    capo = drawn.capo % 12
    written = [_key(c) for c in drawn.chords if c is not None]
    ends = [*(beat for beat, _ in beats.chords[1:]), len(beats.at) - 1]
    held: Counter[tuple[int, int | None]] = Counter()
    for (beat, name), end in zip(beats.chords, ends):
        if name is not None and (chord := parse_chord(name, strict=False)) is not None:
            held[_key(chord)] += beats.at[end] - beats.at[beat]
    total = held.total()
    if not written or not total:
        return capo

    def fits(k: int) -> list[int]:  # how long each chord heard that the sheet writes sounds
        return [ms for (root, third), ms in held.items()
                if any(_alike(((root - k) % 12, third), own) for own in written)]

    shares = [sum(fits(k)) / total for k in range(12)]
    best = max(range(12), key=lambda k: (shares[k], -min((k - capo) % 12, (capo - k) % 12)))
    kinds = sum(ms >= total / 50 for ms in fits(best)) + (shares[capo] < HARDLY)
    return best if kinds >= KINDS and shares[best] >= shares[capo] + CLEARLY else capo


def _named(name: str, down: int, drawn: Drawn) -> int | list[int | str] | None:
    """A chord heard as the sheet names it, ``down`` semitones lower: the index of the sheet's own chord, the very one,
    else one of its root and third (a triad first, then the first written), a chord with no third being the one the
    sheet writes on its root where that is one; else ``[root, suffix]``."""
    chord = parse_chord(name, strict=False)
    if chord is None:
        return None
    key = _key(chord, down)
    own = [(n, c) for n, c in enumerate(drawn.chords) if c is not None and _alike(_key(c), key)]
    if own and len({_third(c) for _, c in own} - {None}) <= 1:
        return min(own, key=lambda it: (it[1].intervals != chord.intervals, it[1].quality not in ("", "m"),
                                        it[1].bass is not None, it[0]))[0]
    return [key[0], chord.suffix]


# --- the lines ----------------------------------------------------------------------------------------------------------


def lines_of(drawn: Drawn, timed: Sequence[Sequence], shift: float | None) -> list[list[int | None]] | None:
    """The page's lines on the recording's clock, ``[[ms, n or None], …]``: its data's ``sung``, ``shift`` seconds later
    (the lyrics' times and the recording's: autochords ``raw["lyrics_shift"]``), and the lines that come back among the
    song's timed ones (``timed``: ``(seconds, text)``) lit again. None for a page with none, or lyrics that aren't
    timed for this recording (no ``shift``)."""
    if shift is None or not drawn.sung:
        return None
    moved = round(shift * 1000)
    again = _sung_again(drawn, timed)
    return [[ms + moved, again.get(ms) if n is None else n] for ms, n in drawn.sung]


def _sung_again(drawn: Drawn, timed: Sequence[Sequence]) -> dict[int, int]:
    """The sheet's line for each timed line, by its time, that the page's own match left out and that comes back."""
    lit = {ms: n for ms, n in drawn.sung if n is not None}
    left = {ms for ms, n in drawn.sung if n is None}
    keys: list[str] | None = None
    out: dict[int, int] = {}
    run: list[tuple[int, str]] = []
    near = 0  # the sheet's line lit before the run
    for seconds, text in [*timed, (None, "")]:
        ms = round(seconds * 1000) if seconds is not None and 0 <= seconds < MAX_SECONDS else None
        if ms in left:
            if words := line_key(text):
                run.append((ms, words))
        elif ms in lit or seconds is None:
            if len(run) >= AGAIN:
                keys = keys if keys is not None else [line_key(line.words) for line in drawn.lines]
                _come_back(keys, run, near, out)
            run = []
            near = lit.get(ms, near)
    return out


def _come_back(keys: Sequence[str], run: Sequence[tuple[int, str]], near: int, out: dict[int, int]) -> None:
    """Into ``out``, by their times, the sheet's lines (``keys``: their words) that ``run`` (timed lines, each its time
    and its words) sings again: the most of them going down the sheet, then the closest together, then the nearest
    ``near``; and so on with what is left of the run before, between and after them. Fewer than ``AGAIN``: none."""
    from rapidfuzz import fuzz

    # for each sheet line, the best way so far to end on it: how many lines, the first of them (the lower, the closer
    # together), and the way itself, last pair first
    ending: list[tuple[int, int, Any] | None] = [None] * len(keys)
    for j, (_, words) in enumerate(run):
        above: tuple[int, int, Any] | None = None
        row = []
        for i, own in enumerate(keys):
            if own and fuzz.ratio(own, words) >= LINE_MATCH:
                count, first, way = above or (0, i, None)
                row.append((i, (count + 1, first, ((j, i), way))))
            if (here := ending[i]) is not None and (above is None or here[:2] > above[:2]):
                above = here
        for i, found in row:
            if (here := ending[i]) is None or found[:2] > here[:2]:
                ending[i] = found
    ways = [(count, count - (i - first), -abs(first - near), way)
            for i, found in enumerate(ending) if found is not None for count, first, way in [found]]
    if not ways or (best := max(ways, key=lambda way: way[:3]))[0] < AGAIN:
        return
    pairs = []
    way = best[3]
    while way is not None:
        pair, way = way
        pairs.append(pair)
    start = 0
    for j, i in [*reversed(pairs), (len(run), None)]:
        if j - start >= AGAIN:
            _come_back(keys, run[start:j], near, out)
        if i is not None:
            out[run[j][0]] = near = i
        start = j + 1


# --- the chords of a line sung --------------------------------------------------------------------------------------------


def marks_of(drawn: Drawn, beats: Beats, lines: Sequence[Sequence] | None,
             chords: Sequence[Sequence]) -> list[list[Any]]:
    """The chords lit on the page from each beat on: ``[[beat, n, [j, …]], …]``, the ``j``-th chords of line ``n``
    (none in a rest), and ``[beat, None, []]`` where they go out. ``chords`` are the ones heard, as the sheet names them
    (``following``). A line whose chords aren't the ones heard has none lit (the module's docstring)."""
    if not lines or not chords:
        return []
    heard: list[list[Any]] = []  # the chords heard one after another, rests aside: [root and third, first beat]
    which: list[int | None] = []  # and, for each entry of ``chords``, the one it is, or None for a rest
    for beat, chord in chords:
        if chord is None:
            which.append(None)
            continue
        _join(heard, _key(drawn.chords[chord] if isinstance(chord, int) else _chord(*chord, None)), beat)
        which.append(len(heard) - 1)
    changes = [beat for beat, _ in chords]
    half = statistics.median(b - a for a, b in itertools.pairwise(beats.at)) / 2
    ends = [*(ms for ms, _ in lines[1:]), beats.at[-1] + 2 * half]
    spans = [(n, ms, end) for (ms, n), end in zip(lines, ends)]
    long = LONG * statistics.median(end - ms for _, ms, end in spans)
    written = [_written(drawn, n) for n, _, _ in spans]
    lit: list[tuple[int, tuple[int, ...]] | None] = [None] * len(beats.at)
    early = None  # the chord the last line left to this one
    for k, (n, ms, end) in enumerate(spans):
        own, left, early = written[k], early, None
        if not own:
            continue
        first, last = (bisect.bisect_left(beats.at, t - half) for t in (ms, end))
        at = bisect.bisect_right(changes, first) - 1
        ringing = which[at] if at >= 0 else None
        if ringing is None:  # a rest: the next chord heard
            starts = [next((g for g, (_, beat) in enumerate(heard) if beat >= first), len(heard))]
        else:
            starts = [ringing, ringing + 1] if heard[ringing][1] < first else [ringing]
        for s in starts:
            after = s + len(own)
            if after > len(heard) or heard[s][1] >= last or not all(
                    _alike(a, b) for (a, _), (b, _) in zip(own, heard[s:after])):
                continue
            to = min(heard[after][1], last) if after < len(heard) else last
            if to < last and end - ms <= long:  # a chord heard that the line doesn't write: its next line's, or none
                follows = written[k + 1] if k + 1 < len(spans) else []
                more = heard[after + 1][1] if after + 1 < len(heard) else last
                if more < last or not follows or not _alike(follows[0][0], heard[after][0]):
                    continue
                early = after
            start = heard[s][1] if s == left else max(heard[s][1], first)
            for e in range(bisect.bisect_right(changes, start) - 1, len(changes)):
                if changes[e] >= to:
                    break
                group = which[e]
                for beat in range(max(changes[e], start), min(changes[e + 1] if e + 1 < len(changes) else to, to)):
                    lit[beat] = (n, () if group is None else tuple(own[group - s][1]))
            break
    out: list[list[Any]] = []
    for beat, (was, now) in enumerate(itertools.pairwise([None, *lit])):
        if now != was:
            out.append([beat, None, []] if now is None else [beat, now[0], list(now[1])])
    return out


def _join(groups: list[list[Any]], key: tuple[int, int | None], held: Any) -> None:
    """``key`` (a chord's root and third) put after ``groups``: into the last one where that is alike, else as one of its
    own, ``[key, held]``."""
    if groups and _alike(groups[-1][0], key):
        groups[-1][0] = (key[0], groups[-1][0][1] or key[1])
    else:
        groups.append([key, held])


def _written(drawn: Drawn, n: int | None) -> list[list[Any]]:
    """Line ``n``'s chords one after another, neighbours alike as one: ``[root and third, [their places in the line]]``;
    none for no line, a row of bars (whose cells the page lights), or one that writes a name that is no chord."""
    if n is None or n >= len(drawn.lines) or drawn.lines[n].bars:
        return []
    out: list[list[Any]] = []
    for j, c in enumerate(drawn.lines[n].chords):
        if (chord := drawn.chords[c]) is None:
            return []
        places: list[int] = []
        _join(out, _key(chord), places)
        out[-1][1].append(j)
    return out


# --- the whole --------------------------------------------------------------------------------------------------------------


def following(drawn: Drawn, heard: Heard | None, timed: Sequence[Sequence] = (), shift: float | None = None, *,
              auto: bool = False) -> dict[str, Any]:
    """What ``drawn``'s page follows its recording by (the module's docstring): ``beats``, ``bars``, ``chords``
    (``[[beat, c], …]``: an index into the data's ``chords``, ``[root, suffix]``, or None), ``lines`` (``lines_of``, a
    chart's bars each on its beat) and ``marks`` (``marks_of``); its ``lines`` alone where nothing was heard to follow.
    ``auto``: the page is the sheet made of this hearing, whose chords sound as written."""
    lines = lines_of(drawn, timed, shift)
    beats = beats_of(heard) if heard is not None else None
    if beats is None:
        return {"lines": lines}
    if lines is not None:
        on = {near: ms for ms in beats.at for near in range(ms - 2, ms + 3)}  # a bar's time was rounded twice
        lines = [[on.get(ms, ms) if n is not None and drawn.lines[n].bars else ms, n] for ms, n in lines]
    down = 0 if auto else offset(beats, drawn)
    chords: list[list[Any]] = []
    for beat, name in beats.chords:
        chord = None if name is None else _named(name, down, drawn)
        if not chords or chords[-1][1] != chord:
            chords.append([beat, chord])
    marks = marks_of(drawn, beats, lines, chords)
    # The grid closes where the last chord ends, which is no beat unless one was heard there.
    count = len(beats.at) - (beats.at[-1] not in {round(t * 1000) for t in heard.beats})
    return {"beats": list(beats.at[:count]), "bars": [b for b in beats.bars if b < count],
            "chords": [c for c in chords if c[0] < count], "lines": lines, "marks": [m for m in marks if m[0] < count]}
