"""A sheet's sections by their labels: what kind of section a label names, in every language the owner's
library has, and its number ("Verse 2", "2nd Verse", "CORO 2:"), so that the phone reads the same to the byte.

**The kind.** A label that is a single capital ``A``-``D`` alone (iReal Pro's ``[A]``, a jazz chart's
letters) is that letter, read before any folding: a lower-case "a" is no letter. Otherwise the label is
folded (``normalize.fold``: lower case, accents off) and cut into words: a run of ASCII letters, a run of
ASCII digits, and each other character a word of its own (a kana, a Han character: those scripts put no
space between words), with ASCII punctuation, spaces and ``_PUNCTUATION`` between words. The kind is that
of the longest run of words that is a phrase of ``SYNONYMS`` (folded and cut the same way: ``_FOLDED``),
then the earliest: "Pre-Chorus" is a pre-chorus, though "chorus" is in it. A phrase of ``MODIFIERS``
("final") is read only where the label has no other: "Final Chorus" and "Coro final" are choruses, "Final"
alone the outro.
A label none of whose words is such a phrase is unknown (None), and is kept so by its caller: a musical's
"ODYSSEUS" names a singer, not a kind.

**The number** is the first run of ASCII digits outside that phrase ("Middle 8" has none), but for one
after an ``x`` or ``×`` ("Chorus x2", "Chorus × 2": a repeat), written just before one ("Chorus (2x)") or
before the word "vez", "veces" or "times" (``_REPEATS``: "Coro (2 veces)", "Chorus 2 times"). A number past a
Long (more than 19 digits, leading zeros aside) is 9223372036854775807, as the phone reads it.
An ordinal's letters are words of their own, so "2nd Verse" is verse 2.

**Filled by label.** A section with no chords whose label names a kind plays the chords of the first earlier
section of that kind with chords and number 1 or none (``fill_from``): a chordless "Verse 2" is verse 1 again,
"Estribillo" after "Coro" the chorus again. A label of no kind ("ODYSSEUS") fills nothing.

**The song's form** (``song_form``): "12-bar" where a section is the 12-bar blues whole; else "AABA" or "ABAC"
where the sections are those letters, an intro, a coda and an ending left out but for an ending numbered 2 or
more, which plays again the letter before its ending 1 (iReal Pro's first and second endings); else none.

**A part's name** (``part_names``): what the library and the sheet call each of a sheet's sections, from its
heading, so that both pages say the same name for the same part. A heading is the label trimmed (``str.strip``:
Python's whitespace, which the phone reads from core's ``PyUnicode`` tables, never the platform's); none, or a blank
one, is "Section N", N its place from 1. Two headings are the same when their folded text is (``normalize.fold``); a
heading alone stays as written, and the same heading again and again is numbered in the song's order, each its own
text then its number: "Chorus 1", "chorus 2". A group's numbers go in brackets, "Chorus (1)", where its heading ends
in an ASCII digit ("Verse 1" twice) or where one of its plain names would fold to another part's (a heading alone, a
"Section N", another group's plain name: "Chorus", "Chorus", "Chorus 2"). A Chinese heading is never turned to the
other script. Two parts may still share a name in two cases: a bracketed name and a heading written so by hand
("Chorus (1)"), and a heading written "Section 2" beside an unlabelled second section; which part a link opens is its
place, never its name.

**Known gaps.** "Verse2x2" is a verse with no number: its 2 stands before an attached x, a repeat's. An iReal
Pro chart that writes its A once inside a repeat with no endings gives no AABA: the letters are read as written,
never as played.

No Unicode class is asked of the platform: only ASCII's letters and digits and the characters named here,
so that the phone's port (whose folding is core's ``Normalize.fold``) cuts every label as this does.
"""

from __future__ import annotations

from collections.abc import Sequence

from caracole.normalize import fold

KINDS = ("intro", "verse", "pre-chorus", "chorus", "post-chorus", "bridge", "solo", "instrumental", "interlude",
         "break", "drop", "outro", "coda", "tag", "ending")
LETTERS = ("A", "B", "C", "D")

SYNONYMS: dict[str, str] = {
    **{kind: kind for kind in KINDS},
    # English
    "introduction": "intro", "verses": "verse", "prechorus": "pre-chorus", "pre chorus": "pre-chorus",
    "choruses": "chorus", "refrain": "chorus", "hook": "chorus", "postchorus": "post-chorus",
    "post chorus": "post-chorus", "middle 8": "bridge", "middle eight": "bridge", "breakdown": "break",
    "pre-hook": "pre-chorus", "outo": "outro",  # the owner's library (Task 8's labels check): a hook's lead-in, a typo
    # Spanish
    "verso": "verse", "estrofa": "verse", "coro": "chorus", "estribillo": "chorus", "precoro": "pre-chorus",
    "pre-coro": "pre-chorus", "puente": "bridge", "interludio": "interlude", "final": "outro",
    # Portuguese
    "refrão": "chorus", "ponte": "bridge", "pré-refrão": "pre-chorus",
    # French
    "couplet": "verse", "pont": "bridge",
    # Italian
    "strofa": "verse", "ritornello": "chorus",
    # German
    "strophe": "verse", "zwischenspiel": "interlude",
    # Japanese
    "aメロ": "verse", "a-melo": "verse", "bメロ": "pre-chorus", "b-melo": "pre-chorus", "サビ": "chorus",
    "sabi": "chorus", "大サビ": "chorus", "cメロ": "bridge", "イントロ": "intro", "間奏": "interlude",
    "アウトロ": "outro",
    # Chinese
    "主歌": "verse", "副歌": "chorus", "前奏": "intro", "间奏": "interlude", "尾奏": "outro", "桥段": "bridge",
    "橋段": "bridge", "导歌": "pre-chorus",
}

# Phrases that are a kind only alone: "final" names the outro, but in "Final Chorus" it says which chorus.
MODIFIERS = ("final",)

# Between two words, besides ASCII's punctuation and spaces: brackets, dots, dashes and spaces that fold keeps.
_PUNCTUATION = frozenset("【】「」『』〔〕《》〈〉・、。–—‘’“”…·•\u00a0\u2009\u200b\u3000")
_TIMES = ("x", "×")
# A word after a number that makes it a repeat's, folded: "Coro (2 veces)", "Chorus 2 times".
_REPEATS = ("vez", "veces", "times")
_LONG_MAX = "9223372036854775807"  # Sections.kt's Long.MAX_VALUE, which a number past a Long reads as


def _words(label: str) -> list[str]:
    """A folded label cut into words: ASCII letter runs, ASCII digit runs, every other character alone."""
    words: list[str] = []
    run = ""
    for c in label:
        ascii_ = c < "\x80"
        kind = "a" if ascii_ and c.isalpha() else "d" if ascii_ and c.isdigit() else ""
        if run and (not kind or kind != ("a" if run[0].isalpha() else "d")):
            words.append(run)
            run = ""
        if kind:
            run += c
        elif not ascii_ and c not in _PUNCTUATION:
            words.append(c)
    if run:
        words.append(run)
    return words


_FOLDED: dict[str, str] = {" ".join(_words(fold(phrase))): kind for phrase, kind in SYNONYMS.items()}
_MODIFIERS: frozenset[str] = frozenset(" ".join(_words(fold(phrase))) for phrase in MODIFIERS)
_LONGEST = max(len(phrase.split(" ")) for phrase in _FOLDED)


def _phrase(words: list[str]) -> tuple[int, int, str] | None:
    """The longest run of ``words`` that is a phrase of ``_FOLDED``, then the earliest: (start, end, kind); a
    phrase of ``_MODIFIERS`` only when no other is there."""
    for modifiers in (False, True):
        for size in range(min(_LONGEST, len(words)), 0, -1):
            for start in range(len(words) - size + 1):
                phrase = " ".join(words[start:start + size])
                kind = _FOLDED.get(phrase)
                if kind is not None and (phrase in _MODIFIERS) == modifiers:
                    return start, start + size, kind
    return None


def _letter(label: str) -> str | None:
    bare = label.strip(" \t:.[]()")
    return bare if bare in LETTERS else None


def section_kind(label: str | None) -> str | None:
    """The kind of section ``label`` names (one of ``KINDS``), or its letter (one of ``LETTERS``); None for none
    or a label not known."""
    if label is None:
        return None
    if (letter := _letter(label)) is not None:
        return letter
    found = _phrase(_words(fold(label)))
    return found[2] if found is not None else None


def section_number(label: str | None) -> int | None:
    """The section's number its label gives ("Verse 2", "2nd Verse"), never a repeat's ("Chorus x2") nor a
    digit of its kind's name ("Middle 8"), nor another script's digits ("Verse ๒": the phone reads ASCII alone);
    None for none."""
    if label is None:
        return None
    folded = fold(label)
    words = _words(folded)
    found = _phrase(words)
    # Where each word ends in the folded label, to tell "2x" (a repeat) from "2 x".
    ends, at = [], 0
    for word in words:
        at = folded.index(word, at) + len(word)
        ends.append(at)
    for i, word in enumerate(words):
        if not (word.isascii() and word.isdigit()) or (found is not None and found[0] <= i < found[1]):
            continue
        if i > 0 and words[i - 1] in _TIMES:
            continue
        if i + 1 < len(words) and words[i + 1] in _TIMES and folded.startswith(words[i + 1], ends[i]):
            continue
        if i + 1 < len(words) and words[i + 1] in _REPEATS:
            continue
        return _number(word)
    return None


def _number(digits: str) -> int:
    """A run of ASCII digits as the phone reads it: past a Long, Long.MAX_VALUE; never int() of a long run, which
    raises past 4300 digits."""
    bare = digits.lstrip("0")
    if len(bare) > len(_LONG_MAX) or (len(bare) == len(_LONG_MAX) and bare > _LONG_MAX):
        return int(_LONG_MAX)
    return int(bare or "0")


def _kind_and_number(label: str | None) -> tuple[str | None, int | None]:
    return section_kind(label), section_number(label)


def fill_from(sections: Sequence[tuple[str | None, bool]]) -> list[int | None]:
    """For each ``(label, has chords)``, the index of the section a chordless one of a known kind plays: the first
    earlier one of that kind with chords, numbered 1 or not at all; None for every other section."""
    read = [_kind_and_number(label) for label, _ in sections]
    found: list[int | None] = []
    for i, (_, chords) in enumerate(sections):
        kind = read[i][0]
        source = None
        if not chords and kind is not None:
            source = next((j for j in range(i) if sections[j][1] and read[j][0] == kind and read[j][1] in (None, 1)),
                          None)
        found.append(source)
    return found


TWELVE_BAR = "the 12-bar blues"  # harmony.CATALOGUE's name for it
_LEFT_OUT = frozenset({"intro", "coda"})
_FORMS = frozenset({"AABA", "ABAC"})


def song_form(labels: Sequence[str | None], names: Sequence[str | None]) -> str | None:
    """The song's form from its sections' ``labels`` and their progressions' ``names`` (``harmony.CATALOGUE``'s):
    "12-bar", "AABA", "ABAC" or None."""
    if TWELVE_BAR in names:
        return "12-bar"
    letters: list[str] = []
    before_first: str | None = None  # the letter played before the last Ending 1
    for label in labels:
        kind, number = _kind_and_number(label)
        if kind in LETTERS:
            letters.append(kind)
        elif kind == "ending":
            if number == 1:
                before_first = letters[-1] if letters else None
            elif number is not None and number > 1:
                if before_first is None:
                    return None
                letters.append(before_first)
        elif kind not in _LEFT_OUT:
            return None
    form = "".join(letters)
    return form if form in _FORMS else None


def plays(loops: Sequence[tuple[str, int]]) -> dict[str, int]:
    """How often each loop is played across the song: the repeats of every section that plays it, by its key
    (``harmony.progression_key``), from ``(key, repeats)`` in the sheet's order."""
    found: dict[str, int] = {}
    for key, repeats in loops:
        found[key] = found.get(key, 0) + repeats
    return found


_DIGITS = "0123456789"


def part_names(labels: Sequence[str | None]) -> list[str]:
    """Each section's name, from its heading ``labels`` in order: as written when its heading is alone, numbered
    where the same heading repeats, "Section N" where it has none (the module's docstring: "A part's name")."""
    headings = [label.strip() if label is not None else "" for label in labels]
    groups: dict[str, list[int]] = {}
    for i, heading in enumerate(headings):
        if heading:
            groups.setdefault(fold(heading), []).append(i)
    names = [heading if heading else f"Section {i + 1}" for i, heading in enumerate(headings)]
    plain = {key: [f"{headings[i]} {n}" for n, i in enumerate(places, 1)]
             for key, places in groups.items() if len(places) > 1}
    alone = {fold(names[i]) for i, heading in enumerate(headings) if not heading or len(groups[fold(heading)]) == 1}
    for key, written in plain.items():
        others = alone | {fold(name) for other, names_ in plain.items() if other != key for name in names_}
        places = groups[key]
        brackets = (any(headings[i][-1] in _DIGITS for i in places)
                    or any(fold(name) in others for name in written))
        for n, i in enumerate(places, 1):
            names[i] = f"{headings[i]} ({n})" if brackets else written[n - 1]
    return names
