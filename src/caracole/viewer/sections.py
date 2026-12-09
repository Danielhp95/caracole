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
after an ``x`` or ``×`` ("Chorus x2", "Chorus × 2": a repeat) or written just before one ("Chorus (2x)").
An ordinal's letters are words of their own, so "2nd Verse" is verse 2.

No Unicode class is asked of the platform: only ASCII's letters and digits and the characters named here,
so that the phone's port (whose folding is core's ``Normalize.fold``) cuts every label as this does.
"""

from __future__ import annotations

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

# Between two words, besides ASCII's punctuation and spaces: brackets, dots, dashes and spaces that fold keeps.
# Phrases that are a kind only alone: "final" names the outro, but in "Final Chorus" it says which chorus.
MODIFIERS = ("final",)

_PUNCTUATION = frozenset("【】「」『』〔〕《》〈〉・、。–—‘’“”…·•\u00a0\u2009\u200b\u3000")
_TIMES = ("x", "×")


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
    digit of its kind's name ("Middle 8"); None for none."""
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
        if not word.isdigit() or (found is not None and found[0] <= i < found[1]):
            continue
        if i > 0 and words[i - 1] in _TIMES:
            continue
        if i + 1 < len(words) and words[i + 1] in _TIMES and folded.startswith(words[i + 1], ends[i]):
            continue
        return int(word)
    return None
