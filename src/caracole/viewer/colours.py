"""A song's harmonic colours, beyond home, away and pull: the Mixolydian ♭VII, the double plagal, the Aeolian
shuttle, the axis, the backdoor ii–V..., found in each section's folded loop as the progressions record keeps it
(``progressions.sheet_progressions``), so that the library can be filtered by them (the harmonic sections plan,
Milestone 4).

**The rules are data** (``COLOURS``): each row says what it matches (its ``kind`` and ``pattern``), in which keys
(``mode``: "major" for a key with a major third, Ionian, Mixolydian or Lydian, "minor" for the others, "any", or
one mode by its name: "ionian" for the borrowed chord, as Mixolydian's ♭VII and Lydian's II are their own),
what it needs (``needs``), its name, how it is ``heard_as`` and its ``source``, both copied from the spec's colour
table (docs/superpowers/specs/2026-12-08-harmonic-sections.md, section 3). A pattern is a tuple of alternatives, each
written in this module's numerals (harmony.py's: "♭VII", "iv", "V7/V"), matched on a chord's root and third
(``harmony._token``; a chord with no third, a sus2, a sus4 or a power chord, fits either, but where the rule turns
on the third: a ``chord``, ``ending`` or ``pair`` rule's numerals and a ``loop`` that ``needs`` the key, the modal
shuttles, need the third written, so that a G5 or a Dsus4 borrows nothing), and also on its sign where a pattern
writes one ("ii°": ° or ø) and on its dominant seventh where it writes 7 ("♭II7": a 7th, 9th, 11th or 13th, no maj).
"V/*" is any secondary dominant, V of any chord of the key (harmony.py names one only where it goes to that chord).

The kinds, each on a section's chords held once (``harmony._merged``):

- ``loop``: the section's cycle (``harmony._closed``) is an alternative, in any rotation;
- ``run``: an alternative is played as consecutive chords; ``pair``: the same, of two chords, or of a relation:
  "M M" a major chord to a major one a third away (3 or 4 semitones, up or down) outside the key, "P", "L" or "R"
  two triads a neo-Riemannian step apart (sharing two notes), one of them outside the key, neither written with ° or
  ø; in a minor key its V and vii° are the key's (``_in_key``), so that ♭III–V or v–V is no chromatic step;
- ``falls``: as many roots in a row, each a perfect fifth below the last, as the alternative has letters, each a
  chord's third ("m", "M", "?" for any): the circle of fifths is "? ? ? ?", a ii–V chain "m M m M";
- ``chord``: a chord fits an alternative;
- ``ending``: the section's last chord fits the alternative's last, and each other chord of it is played before; a
  last chord written as a secondary chord ("V7/iv", the tonic's root going on to iv) ends nothing;
- ``quality``: a chord's extensions hold one of the alternatives ("sus4", "maj7", "9");
- ``count``: the first alternative is played, and the first two together more often than the third (rock's
  retrogression: V–IV and IV–I more than V–I);
- ``bass``: an alternative of bass degrees played in a row ("1 ♭7 ♭6 5"), or "x x x", one bass under that many
  chords in a row;
- ``blues``: three quarters of the chords on I, IV and V (``keyread.BLUES_SHARE``), and two of those three played as
  a dominant seventh (I7 written V7/IV where it goes to IV).

A run, a pair or falls in a section played round (``repeats`` two or more) may cross the seam where the cycle starts
again, which is played; in a section played once, it counts only when it is played twice there or ends the section.
Overlaps: a match all of whose chords are within a longer match's is left out, as ``harmony._contained`` reads the
longest progression (a deceptive V–vi within the axis loop, the double plagal within the chain of fourths).
A deceptive cadence is no seam: never across the one where a section played round starts again, nor in a section
whose first chord is its own last (a loop on vi: Am C G has no V–vi cadence).

**What a colour needs** (``colours_of``):

- its section's loop played at least twice across the song: the repeats of the sections that play it (their
  ``key``, ``harmony.progression_key``) summed (``sections.plays``), a filled section counting as any;
- the section read in its key: the viewer's ``key`` (the one ``sheet_progressions`` numbers the sheet in), or the
  section's own (``"in"``), whose mode decides a rule's ``mode``;
- ``needs == "key"`` rules wait while the key is ``uncertain`` (the record's own doubt): a single chord's colour, a
  cadence, a two-chord modal shuttle (i–IV or ii–V is the whole question) depend on which chord is home; a named loop
  does not, and stays;
- an auto sheet (``auto``) gets no colour that ``needs`` the bass or the extensions: BTC writes no slash chord and no
  9th;
- an iReal Pro chart (``ireal``) gets ``JAZZ`` alone, the named schemas, as jazz would flood every other filter;
- ``needs == "bass"`` rules (the lament, the pedal) need the sections' basses (``bass``), which no caller passes yet:
  they never fire, and never become chips.

The ♭VII colour says how it is read: ``"flat-seven/mixolydian"`` where no section read in the song's own key (no
``"in"`` of its own) holds a V written with its major third, ``"flat-seven/borrowed"`` where one does. Coltrane
changes are left out: no rule tells key centres a third apart from chords alone without local keys.

A record an older caracole or a device wrote is read as it is: a section whose ``numerals`` is no list of texts has
no colours, a ``repeats`` that is no whole number above 0 plays none, a ``key`` that is no text shares with no other,
an ``"in"`` that names no key is the song's, a ``bass`` that is no list none; nothing raises.

Whole numbers and fixed orders only, so the phone can read the same colours to the byte: :viewer's
viewer.harmony.Colours ports ``colours_of`` function for function, its rules and tables harmony.json's ``colours``
(tests/test_conformance_viewer_harmony.py), its answers ``vectors/harmony/colours.jsonl``
(tests/test_conformance_harmony_read.py).

**The chips** (``CHIPS``), the colours the library page offers as filters, are measured, never guessed: the dry run
(``python -m tests.helpers.harmony_survey --write-shares``) counts the songs of the owner's library each colour
is found in, and writes ``colour_shares.json`` beside this module (``SHARES_FILE``: ``{"measured", "songs",
"counts", "struck"}``). A colour is a chip when it is found in from ``LOW_PERMILLE`` to ``HIGH_PERMILLE`` of the
songs (``_chips``), fewer being no filter worth a chip and more no filter at all, and it isn't ``struck``: a
colour whose hits were judged by hand right less than 800‰ of the time, its reason beside it. Every colour is
still found and recorded; the chips are what the page shows. The phone reads ``CHIPS`` and the shares from
harmony.json, never measuring them (``_chips`` is unported).
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

from caracole.viewer.harmony import _NO_TOKEN, _NUMERAL, _ROMAN_ONLY, Token, _closed, _fits, _merged, _token, _tokens
from caracole.viewer.sections import plays
from caracole.viewer.theory import MODES, SCALES, Key


@dataclass(frozen=True)
class Rule:
    """A colour: what it matches (``kind``, ``pattern``, ``mode``), what it needs, and how it is said."""

    id: str
    kind: str  # loop, run, pair, falls, chord, ending, quality, count, bass, blues
    pattern: tuple[str, ...]  # alternatives
    mode: str  # major, minor, any
    needs: str | None  # key, bass, extension, or None
    name: str
    heard_as: str
    source: str


_OMT = "Open Music Theory (OMT) §7.12; Biamonte 2010"

COLOURS: tuple[Rule, ...] = (
    Rule("flat-seven", "chord", ("♭VII",), "major", "key", "Mixolydian ♭VII",
         "often heard as bluesy, open, rock instead of a pull home", _OMT),
    Rule("double-plagal", "run", ("♭VII IV I",), "major", None, "Double plagal",
         "often heard as anthemic arrival without a dominant", "OMT §7.12–13; Biamonte 2010"),
    Rule("extended-plagal", "run", ("♭VI ♭III ♭VII IV I",), "major", None, 'Chain of fourths ("Hey Joe")',
         "often heard as a long rolling approach home", "OMT §7.13"),
    Rule("aeolian-shuttle", "loop", ("i ♭VII", "i ♭VII ♭VI ♭VII"), "minor", None, "Aeolian shuttle",
         "often heard as brooding, no tension and release", "OMT §7.12"),
    Rule("aeolian-cadence", "run", ("♭VI ♭VII I",), "any", "key", "Aeolian cadence",
         "often heard as heroic, triumphant", "OMT §7.12"),
    Rule("dorian-shuttle", "loop", ("i IV",), "minor", "key", "Dorian shuttle",
         "often heard as cool, funky minor, not sad", "OMT §7.12"),
    Rule("lydian-shuttle", "loop", ("I II",), "major", "key", "Lydian shuttle",
         "often heard as floating, dreamy", "OMT §7.12; Spicer 2017"),
    Rule("lament", "bass", ("1 ♭7 ♭6 5",), "any", "bass", "Lament",
         "often heard as mournful descent", "OMT §7.10"),
    Rule("andalusian", "run", ("i ♭VII ♭VI V",), "minor", None, "Andalusian",
         "often heard as Spanish, dramatic", "Manuel 2002, JAMS 55(2)"),
    Rule("minor-iv", "chord", ("iv",), "major", "key", "Minor iv",
         "often heard as bittersweet sigh", "OMT; Moore 1992"),
    Rule("borrowed", "chord", ("♭III", "♭VI", "♭VII", "iv", "ii°", "v"), "ionian", "key", "Borrowed chord (general)",
         "often heard as darker shading in a happy key", "Moore 1992; Everett 2004"),
    Rule("picardy", "ending", ("i I",), "minor", "key", "Picardy third",
         "often heard as sudden brightening", "Maimon et al. 2021 (preprint)"),
    Rule("doo-wop", "loop", ("I vi IV V",), "major", None, "Doo-wop",
         "often heard as 1950s sweetness", "OMT §7.9"),
    Rule("axis", "loop", ("I V vi IV", "i ♭VI ♭III ♭VII"), "any", None, "Axis",
         "often heard as hovers between major and relative minor", "Richards 2017, MTO 23(3)"),
    Rule("hopscotch", "loop", ("IV V vi I",), "major", None, "Hopscotch",
         "often heard as lifting, post-2010 pop", "OMT §7.9"),
    Rule("royal-road", "run", ("IV V iii vi",), "major", None, "Royal Road (王道進行)",
         "often heard as yearning, bittersweet (J-pop)", "Ramage 2023, MTS 45(2)"),
    Rule("circle", "falls", ("? ? ? ?",), "any", None, "Circle of fifths",
         "often heard as rolling, inevitable", "OMT §7.10"),
    Rule("chromatic-mediant", "pair", ("M M",), "any", "key", "Chromatic mediant",
         "often heard as cinematic lift", "Capuzzo 2004; Li 2026 (MTO 32.1)"),
    Rule("neo-riemannian", "pair", ("P", "L", "R"), "any", "key", "Neo-Riemannian P/L/R, hexatonic",
         "often heard as eerie glide", "Capuzzo 2004"),
    Rule("secondary-dominant", "chord", ("V/*",), "any", "key", "Secondary dominant",
         "often heard as extra push", "standard theory"),
    Rule("tritone-sub", "pair", ("♭II7 I", "♭II7 i"), "any", "key", "Tritone substitution",
         "often heard as slinky jazz slide", "Biamonte 2008, MTO 14(2)"),
    Rule("backdoor", "run", ("iv ♭VII7 I",), "major", "key", "Backdoor ii–V",
         "often heard as warm, soft homecoming", "Coker 1997 (not checked)"),
    Rule("ii-v-chain", "falls", ("m M m M",), "any", None, "ii–V chains",
         "often heard as restless", "Demsey 1991"),
    Rule("deceptive", "pair", ("V vi", "V ♭VI"), "any", "key", "Deceptive cadence",
         "often heard as surprise, poignancy", "OMT §7.9"),
    Rule("retrogression", "count", ("V IV", "IV I", "V I"), "any", "key", "Rock retrogression",
         "often heard as laid back, rock rather than classical", "de Clercq & Temperley 2011"),
    Rule("colour-chords", "quality", ("sus2", "sus4", "add9", "maj7", "maj9", "9", "11", "13"), "any", "extension",
         "Colour chords", "often heard as sus open; maj7 tender; m9 mellow", "Lahdelma & Eerola 2016 (measured)"),
    Rule("pedal", "bass", ("x x x",), "any", "bass", "Pedal point",
         "often heard as hypnotic, building", "Capuzzo 2004"),
    Rule("blues", "blues", ("I7", "IV7", "V7"), "major", None, "Blues",
         "often heard as I7 and IV7 home", "Open Music Theory 6.8"),
)

# The named schemas an iReal Pro chart gets, and no other colour.
JAZZ = frozenset({"ii-v-chain", "tritone-sub", "backdoor", "circle", "blues"})

_MAJOR_THIRD = frozenset({"ionian", "mixolydian", "lydian"})
_DOMINANT = re.compile(r"(?:7|9|11|13)")
# A chromatic mediant: a major chord to a major chord a third away, up or down.
_THIRDS = frozenset({3, 4, 8, 9})
# The bass's degrees above the key's tonic, as a bass pattern writes them.
_DEGREES = {"1": 0, "♭2": 1, "2": 2, "♭3": 3, "3": 4, "4": 5, "♯4": 6, "♭5": 6, "5": 7, "♭6": 8, "6": 9, "♭7": 10,
            "7": 11}
_MODE_WORDS = {"major": "ionian", "minor": "aeolian"}
# A minor key's own chords beyond its scale's: its V and vii° (the raised seventh's), for the chromatic steps.
_MINOR_OWN = frozenset({(7, "M"), (11, "m")})
_POSITIONAL = frozenset({"loop", "run", "pair", "falls"})


@dataclass(frozen=True)
class _Want:
    token: Token
    sign: bool  # a diminished or half-diminished chord
    dominant: bool  # a dominant seventh, ninth, eleventh or thirteenth
    secondary: str | None  # "V" of "V/*": that numeral of any chord of the key
    strict: bool = False  # the chord's third as written: a chord with none doesn't fit


# Where a rule turns on a chord's third: a chord with none (sus2, sus4, a power chord) fits none of its numerals.
_STRICT_KINDS = frozenset({"chord", "ending", "pair"})


def _strict(rule: Rule) -> bool:
    return rule.kind in _STRICT_KINDS or (rule.kind == "loop" and rule.needs == "key")


@functools.cache
def _want(text: str, strict: bool = False) -> _Want:
    if text.endswith("/*"):
        return _Want(_NO_TOKEN, False, False, text[:-2])
    m = _NUMERAL.match(text)
    rest = m.group(3) if m else ""
    return _Want(_token(text), "°" in rest, rest == "7", None, strict)


def _parts(text: str) -> tuple[str, str, str, str] | None:
    m = _NUMERAL.match(text)
    return None if m is None else m.groups()  # type: ignore[return-value]


def _dominant(text: str) -> bool:
    parts = _parts(text)
    if parts is None:
        return False
    _, roman, rest, _ = parts
    return roman.isupper() and "maj" not in rest and not any(s in rest for s in "°ø+") and bool(_DOMINANT.match(rest))


def _secondary(text: str, roman: str) -> bool:
    parts = _parts(text)
    if parts is None or parts[0] or parts[1] != roman:
        return False
    return any(_ROMAN_ONLY.match(part) for part in parts[3].split("/")[1:])


def _written_secondary(text: str) -> bool:
    """A numeral written as a secondary chord, V of another ("V7/iv"; not an inversion's "I/3")."""
    parts = _parts(text)
    return parts is not None and any(_ROMAN_ONLY.match(part) for part in parts[3].split("/")[1:])


def _fit(texts: Sequence[str], token: Token, want: _Want) -> bool:
    """A chord held (its texts as written, its token) fits a pattern's numeral."""
    if want.secondary is not None:
        return any(_secondary(t, want.secondary) for t in texts)
    if token == _NO_TOKEN or not _fits(token, want.token) or (want.strict and token[1] != want.token[1]):
        return False
    if want.sign and not _signed(texts):
        return False
    return not want.dominant or any(_dominant(t) for t in texts)


def _signed(texts: Sequence[str]) -> bool:
    """A chord held written diminished or half-diminished (° or ø)."""
    return any((p := _parts(t)) is not None and ("°" in p[2] or "ø" in p[2]) for t in texts)


def _in_key(token: Token, mode: str) -> bool:
    """A triad the key's own scale makes: its root a degree of it, its third the scale's; in a minor key its V and
    vii° too."""
    if mode not in _MAJOR_THIRD and token in _MINOR_OWN:
        return True
    scale = SCALES[mode]
    if token[0] not in scale:
        return False
    d = scale.index(token[0])
    third = (scale[(d + 2) % 7] - scale[d]) % 12
    return token[1] == "?" or token[1] == ("M" if third == 4 else "m")


def _plr(a: Token, b: Token, which: str) -> bool:
    """Two triads a neo-Riemannian P, L or R apart: sharing two notes."""
    if "?" in (a[1], b[1]) or a[1] == b[1]:
        return False
    step = (b[0] - a[0]) % 12
    if which == "P":
        return step == 0
    if which == "L":
        return step == (4 if a[1] == "M" else 8)
    return step == (9 if a[1] == "M" else 3)


@dataclass(frozen=True)
class _Section:
    groups: tuple[tuple[str, ...], ...]  # each chord held: the numerals written for it
    tokens: tuple[Token, ...]
    firsts: tuple[int, ...]  # each held chord's first numeral's index
    cyclic: bool  # played round: a run may cross the seam
    mode: str
    bass: tuple[int | None, ...]  # each numeral's bass above the tonic, None for none known

    @functools.cached_property
    def sequence(self) -> int:
        """How many chords the runs are read on: the cycle's when played round, else every chord held."""
        return len(_closed(self.tokens)) if self.cyclic else len(self.tokens)


def _section(texts: list[str], cyclic: bool, mode: str, bass: Sequence[Any]) -> _Section:
    merged = _merged(texts)
    groups = []
    for n, (_, first) in enumerate(merged):
        end = merged[n + 1][1] if n + 1 < len(merged) else len(texts)
        groups.append(tuple(texts[first:end]))
    basses = tuple(b if isinstance(b, int) and not isinstance(b, bool) else None for b in bass)
    return _Section(tuple(groups), tuple(t for t, _ in merged), tuple(f for _, f in merged), cyclic, mode, basses)


def _runs(sec: _Section, k: int, fits, seam: bool = True) -> list[frozenset[int]]:
    """Every run of ``k`` chords held whose j-th chord ``fits(j, i)`` (i its index), as the set of its chords; one
    across the seam of a section played round only with ``seam``."""
    m = sec.sequence
    if k < 1 or k > m:
        return []
    starts = range(m) if sec.cyclic and seam else range(m - k + 1)
    found = [frozenset((s + j) % m for j in range(k)) for s in starts
             if all(fits(j, (s + j) % m) for j in range(k))]
    if sec.cyclic or not found:
        return found
    # Played once: it counts where it is played twice, or ends the section.
    apart = sorted(found, key=min)
    twice = len(apart) > 1 and max(min(r) for r in apart) >= min(apart[0]) + k
    return found if twice else [r for r in found if max(r) == m - 1]


def _positional(rule: Rule, sec: _Section) -> list[frozenset[int]]:
    """Where a loop, run, pair or falls rule matches, as sets of the section's chords held."""
    m = sec.sequence
    found: list[frozenset[int]] = []
    if rule.kind == "loop":
        cycle = _closed(sec.tokens)
        n = len(cycle)
        for alt in rule.pattern:
            wants = [_want(w, _strict(rule)) for w in alt.split()]
            if n == len(wants) and n >= 2 and any(
                    all(_fit(sec.groups[(r + j) % n], cycle[(r + j) % n], wants[j]) for j in range(n))
                    for r in range(n)):
                found.append(frozenset(range(m)))
                break
        return found
    if rule.kind == "falls":
        for alt in rule.pattern:
            thirds = alt.split()
            found += _runs(sec, len(thirds), lambda j, i, thirds=thirds: (
                sec.tokens[i] != _NO_TOKEN and thirds[j] in ("?", sec.tokens[i][1])
                and (j == 0 or (sec.tokens[i][0] - sec.tokens[(i - 1) % m][0]) % 12 == 5)))
        return found
    for alt in rule.pattern:
        if alt == "M M":
            found += _runs(sec, 2, lambda j, i: sec.tokens[i][1] == "M" and (
                j == 0 or ((sec.tokens[i][0] - sec.tokens[(i - 1) % m][0]) % 12 in _THIRDS
                           and not _in_key(sec.tokens[i], sec.mode))))
        elif alt in ("P", "L", "R"):
            found += _runs(sec, 2, lambda j, i, which=alt: sec.tokens[i] != _NO_TOKEN and not _signed(sec.groups[i])
                           and (j == 0 or (_plr(sec.tokens[(i - 1) % m], sec.tokens[i], which)
                                           and not (_in_key(sec.tokens[i], sec.mode)
                                                    and _in_key(sec.tokens[(i - 1) % m], sec.mode)))))
        else:
            wants = [_want(w, _strict(rule)) for w in alt.split()]
            cadence = rule.id == "deceptive"
            if cadence and _fit(sec.groups[0], sec.tokens[0], wants[-1]):
                continue  # a loop on its own last chord: no cadence there
            found += _runs(sec, len(wants), lambda j, i, wants=wants: _fit(sec.groups[i], sec.tokens[i], wants[j]),
                           seam=not cadence)
    return found


def _pairs(sec: _Section, alt: str) -> int:
    """How often the section plays the two chords of ``alt`` one after the other (across the seam when round)."""
    a, b = (_want(w) for w in alt.split())
    m = sec.sequence
    ends = range(m) if sec.cyclic else range(m - 1)
    return sum(1 for i in ends if m >= 2 and _fit(sec.groups[i], sec.tokens[i], a)
               and _fit(sec.groups[(i + 1) % m], sec.tokens[(i + 1) % m], b))


def _bass_run(sec: _Section, alt: str) -> bool:
    words = alt.split()
    if all(w == "x" for w in words):  # one bass under that many chords held in a row
        held = [sec.bass[f] if f < len(sec.bass) else None for f in sec.firsts]
        return any(held[i] is not None and all(held[i + j] == held[i] for j in range(len(words)))
                   for i in range(len(held) - len(words) + 1))
    want = [_DEGREES.get(w) for w in words]
    line: list[int | None] = []
    for b in sec.bass:
        if not line or b != line[-1]:
            line.append(b)
    return any(line[i:i + len(want)] == want for i in range(len(line) - len(want) + 1))


def _matches(rule: Rule, sec: _Section) -> bool:
    """A rule that isn't positional matches the section."""
    if rule.kind == "chord":
        wants = [_want(w, True) for w in rule.pattern]
        return any(_fit(g, t, w) for g, t in zip(sec.groups, sec.tokens, strict=True) for w in wants)
    if rule.kind == "ending":
        if sec.tokens and any(_written_secondary(text) for text in sec.groups[-1]):
            return False  # a V7/iv on the tonic's root goes on to iv: no chord the section ends on
        for alt in rule.pattern:
            *before, last = (_want(w, True) for w in alt.split())
            if sec.tokens and _fit(sec.groups[-1], sec.tokens[-1], last) and all(
                    any(_fit(g, t, w) for g, t in zip(sec.groups[:-1], sec.tokens[:-1], strict=True)) for w in before):
                return True
        return False
    if rule.kind == "quality":
        return any(token in rule.pattern for g in sec.groups for text in g
                   if (p := _parts(text)) is not None for token in _tokens(p[2]))
    if rule.kind == "count":
        first, second, fewer = (_pairs(sec, alt) for alt in rule.pattern)
        return first > 0 and first + second > fewer
    if rule.kind == "bass":
        return any(_bass_run(sec, alt) for alt in rule.pattern)
    if rule.kind == "blues":
        roots = {_token(w)[0] for w in rule.pattern}
        on = sum(1 for t in sec.tokens if t[0] in roots and t[1] in ("M", "?"))
        dominant = {t[0] for g, t in zip(sec.groups, sec.tokens, strict=True)
                    if t[0] in roots and any(_dominant(x) for x in g)}
        return len(sec.tokens) > 0 and 4 * on >= 3 * len(sec.tokens) and len(dominant) >= 2
    return False


def _own_mode(words: object) -> str | None:
    """The mode of a section's own key as the record says it ("E♭ major", "D Dorian"); None where it names none."""
    if isinstance(words, str) and words.split():
        last = words.split()[-1].lower()
        mode = _MODE_WORDS.get(last, last)
        if mode in MODES:
            return mode
    return None


def _mode_fits(rule: Rule, mode: str) -> bool:
    """A rule's ``mode`` holds for a section read in ``mode``."""
    if rule.mode == "any":
        return True
    if rule.mode in ("major", "minor"):
        return (rule.mode == "major") == (mode in _MAJOR_THIRD)
    return rule.mode == mode


def _numerals(section: object) -> list[str] | None:
    if not isinstance(section, dict):
        return None
    numerals = section.get("numerals")
    if not isinstance(numerals, list) or not numerals or not all(isinstance(n, str) for n in numerals):
        return None
    return numerals


def _repeats(section: dict) -> int:
    repeats = section.get("repeats")
    return repeats if isinstance(repeats, int) and not isinstance(repeats, bool) and repeats > 0 else 0


# The ♭VII colour's two sub-labels, each (its id, its heading), in the order ``caracole search --colour`` lists them:
# Mixolydian where no section in the song's own key holds a V, borrowed where one does.
SUB_LABELS: tuple[tuple[str, str], ...] = (("flat-seven/mixolydian", "♭VII, Mixolydian"),
                                            ("flat-seven/borrowed", "♭VII, borrowed"))


@functools.lru_cache(maxsize=4096)
def _heard_in(sec: _Section, uncertain: bool, auto: bool, ireal: bool) -> tuple[str, ...]:
    """The ids of the colours a section has by itself, in ``COLOURS`` order: a song's verses have the same ones."""
    rules = [r for r in COLOURS
             if _mode_fits(r, sec.mode)
             and not (r.needs == "key" and uncertain)
             and not (auto and r.needs in ("bass", "extension"))
             and not (ireal and r.id not in JAZZ)]
    found: dict[str, list[frozenset[int]]] = {}
    for rule in rules:
        if rule.kind in _POSITIONAL:
            if runs := _positional(rule, sec):
                found[rule.id] = runs
        elif _matches(rule, sec):
            found[rule.id] = []
    return tuple(rule.id for rule in rules if (runs := found.get(rule.id)) is not None and not (
        runs and all(any(len(longer) > len(run) and run <= longer
                         for other, theirs in found.items() if other != rule.id for longer in theirs)
                     for run in runs)))


def colours_of(sections: Sequence[Any], key: Key, *, uncertain: bool, auto: bool, ireal: bool,
               bass: Sequence[Sequence[int | None]] = ()) -> list[list[str]]:
    """Each section's colour ids, in ``COLOURS`` order (the ♭VII colour as ``"flat-seven/mixolydian"`` or
    ``"flat-seven/borrowed"``), for the record's ``sections`` read in the viewer's ``key``; the module's docstring
    says what each needs. ``bass[i]``, where given, is the i-th section's bass under each of its numerals, in
    semitones above its key's tonic (None for none written)."""
    if not isinstance(sections, (list, tuple)):
        return []
    if not isinstance(bass, (list, tuple)):
        bass = ()
    out: list[list[str]] = [[] for _ in sections]
    if not isinstance(key, Key) or key.mode not in MODES:
        return out
    loops: list[tuple[str, int]] = []
    for i, section in enumerate(sections):
        k = section.get("key") if isinstance(section, dict) else None
        r = _repeats(section) if isinstance(section, dict) else 0
        loops.append((k if isinstance(k, str) else f"\0{i}", r if _numerals(section) is not None else 0))
    played = plays(loops)
    read: list[_Section | None] = []
    own_key: list[bool] = []  # read in the song's own key: no "in" of its own
    for i, section in enumerate(sections):
        numerals = _numerals(section)
        if numerals is None:
            read.append(None)
            own_key.append(False)
            continue
        own = bass[i] if i < len(bass) and isinstance(bass[i], (list, tuple)) else ()
        mode = _own_mode(section.get("in"))
        read.append(_section(numerals, _repeats(section) >= 2, mode or key.mode, own))
        own_key.append(mode is None)
    (mixolydian, _), (borrowed, _) = SUB_LABELS
    v = _want("V", True)
    with_v = any(_fit(s.groups[j], t, v) for s, mine in zip(read, own_key, strict=True) if s is not None and mine
                 for j, t in enumerate(s.tokens))
    for i, sec in enumerate(read):
        if sec is None or played[loops[i][0]] < 2:
            continue
        out[i] = [(borrowed if with_v else mixolydian) if c == "flat-seven" else c
                  for c in _heard_in(sec, uncertain, auto, ireal)]
    return out


# --- the chips, from the dry run's shares ----------------------------------------------------------------------

SHARES_FILE = "colour_shares.json"
LOW_PERMILLE = 20  # a chip's share of the songs, at least
HIGH_PERMILLE = 250  # and at most


def _whole(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _chips(shares: object) -> tuple[str, ...]:
    """The colours (base ids, in ``COLOURS`` order) found in from ``LOW_PERMILLE`` to ``HIGH_PERMILLE`` of the
    songs the dry run read (``1000 * count // songs``), none ``struck``; shares of odd types give none."""
    if not isinstance(shares, dict):
        return ()
    songs, counts, struck = _whole(shares.get("songs")), shares.get("counts"), shares.get("struck", {})
    if not songs or not isinstance(counts, dict):
        return ()
    struck = struck if isinstance(struck, dict) else {}
    chips = []
    for rule in COLOURS:
        count = _whole(counts.get(rule.id))
        if count is not None and rule.id not in struck and LOW_PERMILLE <= 1000 * count // songs <= HIGH_PERMILLE:
            chips.append(rule.id)
    return tuple(chips)


# The dry run's shares as committed (``caracole search --colour`` says a struck colour's reason from them).
SHARES: Any = json.loads(files("caracole.viewer").joinpath(SHARES_FILE).read_text("utf-8"))
CHIPS: tuple[str, ...] = _chips(SHARES)
