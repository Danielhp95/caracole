"""What a sheet's page follows its song's recording by (web/follow.py), for the phone's ``viewer.follow.Follow``, whose
server fills the same pages with it.

**vectors/viewer/follow.jsonl**, a header, then a record a page, ``following_of(page, heard, timed, shift, auto)``:
``following`` of the sheet read back from it (``drawn_of``), null for a page that holds none. ``page`` is a page caracole
wrote (``build_viewer``) cut to what is read of it (``cut``); ``heard`` what was heard in the recording (autochords
``heard_record``), or null; ``timed`` the song's timed lines, ``[[seconds, text], …]``; ``shift`` the seconds they are
moved by, or null. Over ``edges``, ``SONGS`` seeded songs (``song``: a sheet of verses and choruses, sung by a band that
leaves the sheet now and then, its beats uneven, some of them missed, its bars of 2, 3 and 4) and ``CHARTS`` auto sheets
laid out of such a hearing.

Regenerate: ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_follow.py``, then
``nix develop ./android -c gradle -p android :viewer:test``.
"""

from __future__ import annotations

import json
import random
from typing import Any

from helpers.corpus import VECTORS, check, draws, jsonl

from caracole.autochords.merge import ChordSegment, build_sheet
from caracole.autochords.sheet import Heard, heard_record
from caracole.viewer import build_viewer
from caracole.viewer.theory import SHARPS, parse_chord
from caracole.web.follow import _DATA, _SECTION, drawn_of, following

MADE_BY = "tests/test_conformance_follow.py"
VECTOR = VECTORS / "viewer" / "follow.jsonl"
SEED = 20261227
SONGS = (*range(90), 302, 415)  # the last two: a run of lines come back in two parts, and in the nearer of two ways
CHARTS = 14

HEAD = "{title: Synthetic}\n{artist: Nobody}\n"
WORDS = ("paper boats drift over the water nobody counts hours lanterns sway slow morning comes home river away carry me "
         "back la la don't rock&roll <oh> (hey) l'été corazón 斑马 你睡吧").split()
CHORDS = ("G", "D", "Em", "C", "Am7", "Am", "Dsus4", "F#m", "Bm7b5", "A7", "G5", "Bb", "C/E", "Dmaj7", "E+", "D", "Gsus4",
          "E7#9", "CM7")


def cut(page: str) -> str:
    """``page`` as its sheet is read back from it (``drawn_of``): the data's three members and the song's sections."""
    data = json.loads(_DATA.search(page.encode("utf-8")).group(1))
    said = json.dumps({k: data[k] for k in ("chords", "capoSheet", "sung") if k in data}, ensure_ascii=False)
    out = f'<script type="application/json" id="song">{said.replace("<", chr(92) + "u003c")}</script>' + "".join(
        m.group(0) for m in _SECTION.finditer(page))
    assert drawn_of(out.encode("utf-8")) == drawn_of(page.encode("utf-8"))
    return out


def following_of(page: str, heard: Heard | None, timed: list, shift: float | None, auto: bool = False) -> dict[str, Any]:
    drawn = drawn_of(page.encode("utf-8"))
    return {"fn": "test_conformance_follow.following_of",
            "args": [page, None if heard is None else heard_record(heard), timed, shift, auto],
            "out": None if drawn is None else following(drawn, heard, timed, shift, auto=auto)}


# --- songs ---------------------------------------------------------------------------------------------------------


def _line(rng: random.Random, pool: list[str]) -> tuple[str, str, list[str]]:
    """A line of a sheet as ChordPro, its words, and its chords."""
    words = rng.choices(WORDS, k=rng.randrange(2, 6))
    on = sorted(rng.sample(range(len(words)), min(len(words), rng.choice((0, 1, 2, 2, 2, 3)))))
    chords = {k: rng.choice(pool) for k in on}
    return " ".join(f"[{chords[k]}]{w}" if k in chords else w for k, w in enumerate(words)), " ".join(words), [
        chords[k] for k in on]


def _heard_as(name: str, up: int, rng: random.Random) -> str:
    """The chord ``name`` of the sheet as a model hears it, ``up`` semitones higher: now and then another, or with its
    seventh, or with no third."""
    chord = parse_chord(rng.choice(CHORDS) if rng.random() < 0.06 else name)
    root, minor = SHARPS[(chord.root + up) % 12], 3 in chord.intervals
    return root + rng.choice(("m", "m", "m", "m7") if minor else ("", "", "", "", "7", "M7", "sus4"))


def _performance(rng: random.Random, sung: list[tuple[str, list[str]]], up: int):
    """``sung`` (each line's words and chords) as a band plays it: what is heard, and when each line begins."""
    gap, bar = rng.choice((0.42, 0.5, 0.61)), rng.choice((4, 4, 4, 3, 2))
    missed = rng.choice((0, 0, 0.04))
    now = rng.choice((0.0, 0.3, 2.4))
    beats: list[float] = []
    segments: list[ChordSegment] = []
    starts: list[float] = []

    def play(name: str, count: int) -> None:
        nonlocal now
        begin = now
        for _ in range(count):
            if rng.random() >= missed:
                beats.append(round(now, 2))
            now += gap * rng.choice((1, 1, 1, 1.13, 0.88))
        segments.append(ChordSegment(round(begin + rng.choice((0, 0, 0.04)), 3), round(now, 3), name))

    for k, (_, chords) in enumerate(sung):
        if k and rng.random() < 0.12:  # an interlude
            for _ in range(rng.choice((2, 4, 6))):
                play(_heard_as(rng.choice(CHORDS), up, rng), bar)
        starts.append(max(0.0, now + rng.choice((0, 0, 0.2, -0.2, 0.4))))
        if not chords:
            now_on = segments[-1].label if segments else "N"
            play(now_on, 2 * bar)
        for name in chords:
            play(_heard_as(name, up, rng), rng.choice((bar, bar, 2)))
        if rng.random() < 0.05:
            now += 1.7  # nothing heard at all
        elif rng.random() < 0.05:
            play("N", bar)
    downbeats = [t for k, t in enumerate(beats) if k % bar == 0 and rng.random() >= missed]
    return Heard(segments, beats, downbeats if rng.random() < 0.9 else [], round(now, 2)), starts


def song(n: int) -> dict[str, Any]:
    rng = draws(SEED, "song", n)
    pool = rng.sample(CHORDS, rng.randrange(1, 6))
    parts = {name: [_line(rng, pool) for _ in range(rng.randrange(1, 5))] for name in ("Verse 1", "Chorus", "Verse 2")}
    written = rng.choice((("Verse 1", "Chorus", "Verse 2"), ("Verse 1", "Chorus", "Verse 2", "Chorus"),
                          ("Chorus", "Verse 1"), ("Verse 1",)))
    cho = []
    for name in written:
        cho += [f"{{comment: {name}}}", *(line for line, _, _ in parts[name])]
        if rng.random() < 0.2:
            cho.append(rng.choice(("[G] [D] [Em]", "[*|] [G] [*|] [D] [*|]", "[Hm] what")))
        cho.append("")
    sung = [line for name in (*written, *rng.choice(((), ("Chorus",), ("Chorus", "Verse 1", "Chorus", "Chorus"))))
            for line in ((words, chords) for _, words, chords in parts[name])]
    if rng.random() < 0.2:
        sung.insert(rng.randrange(len(sung) + 1), ("somebody else sings here now", rng.sample(pool, 1)))
    up = rng.choice((0, 0, 0, 0, 2, 11, 5))
    capo = up if rng.random() < 0.6 else rng.choice((0, 0, 3))
    heard, starts = _performance(rng, sung, up)
    shift = rng.choice((0.0, 0.0, 0.7996, -1.35, None))
    timed = [[round(at - (shift or 0.0), 3), rng.choice(("", "la", words + " oh", words[1:])) if rng.random() < 0.15 else words]
             for at, (words, _) in zip(starts, sung)]
    page = build_viewer(HEAD + (f"{{capo: {capo}}}\n" if capo else "") + "\n".join(cho) + "\n", timed=timed)
    return following_of(cut(page), heard, timed, shift)


def chart(n: int) -> dict[str, Any]:
    """An auto sheet laid out of a hearing with no words (its rows of bars), or over some of them."""
    from caracole.render import _chordpro_text

    rng = draws(SEED, "chart", n)
    lines = [_line(rng, list(CHORDS)) for _ in range(rng.randrange(3, 7))]
    heard, starts = _performance(rng, [(words, chords) for _, words, chords in lines], 0)
    shift = rng.choice((0.0, 1.2345, -0.6))
    timed = [] if n % 2 else [[round(at - shift, 3), words] for at, (_, words, _) in zip(starts, lines)]
    sheet = build_sheet(heard.segments, title="Synthetic", artist="Nobody", beats=heard.beats, downbeats=heard.downbeats)
    cho = _chordpro_text("\n".join(sheet.splitlines()[2:]), title="Synthetic", artist="Nobody", auto=True)
    return following_of(cut(build_viewer(cho, heard=heard, shift=shift, timed=timed)), heard, timed, shift, True)


# --- the edges -----------------------------------------------------------------------------------------------------


def edges() -> list[dict[str, Any]]:
    words = ["Paper boats are drifting", "Nobody counts the hours", "Lanterns sway in the harbour", "Morning comes too early"]
    timed = [[2.0 * k, text] for k, text in enumerate(words)]
    page = cut(build_viewer(HEAD + "\n".join(f"[{c}]{w}" for c, w in zip(("G", "D", "Em", "C"), words)) + "\n", timed=timed))
    beats = [0.5 * k for k in range(17)]
    chords = [ChordSegment(2.0 * k, 2.0 * k + 2, name) for k, name in enumerate(("G", "D", "Em", "C"))]

    def heard(segments=chords, beats=beats, downbeats=beats[::4]) -> Heard:
        return Heard(list(segments), list(beats), list(downbeats), 8.0)

    none = cut(build_viewer(HEAD + "Paper boats\n"))
    written = cut(build_viewer(HEAD + "wo[G]r[D]d &amp; <a> \"b\"[Em]\n[Dsus4]斑马[D]斑马 [*x2]\n[C/E] [C] \n[*|] [G] [*|] [*x3]\n"
                                      "{start_of_tab}\ne|--3--|\n{end_of_tab}\n", timed=timed))
    no_chord = cut(build_viewer(HEAD + "{capo: 14}\n" + "\n".join(  # a name that is no chord, in a line sung
        f"[{c}]{w}" for c, w in zip(("Hm][G", "D", "Em", "C"), words)) + "\n", timed=timed))

    def written_as(names: str, played: str, capo: int = 0, auto: bool = False) -> dict[str, Any]:
        """A sheet that writes ``names``, while ``played`` is heard: each chord with the beats it is held."""
        at, segments = 0, []
        for name, held in (one.split(":") for one in played.split()):
            segments.append(ChordSegment(0.5 * at, 0.5 * (at + int(held)), name))
            at += int(held)
        times = [0.5 * k for k in range(at + 1)]
        sheet = HEAD + (f"{{capo: {capo}}}\n" if capo else "") + " ".join(f"[{name}]la" for name in names.split()) + "\n"
        return following_of(cut(build_viewer(sheet)), Heard(segments, times, times[::4], times[-1]), [], None, auto)

    return [
        following_of(page, heard(), timed, 0.0),
        following_of(page, heard(), timed, None),
        following_of(page, None, timed, 0.5),
        following_of(page, heard([]), timed, 0.0),  # beats and no chord
        following_of(page, heard([ChordSegment(0.0, 8.0, "N")]), timed, 0.0),
        following_of(page, heard([ChordSegment(0.0, 3.0, "G"), ChordSegment(3.0, 9.0, "nonsense")]), timed, 0.0),
        following_of(page, heard(beats=[]), timed, 0.0),
        following_of(page, heard(beats=[1.0, 1.0]), timed, 0.0),
        following_of(page, heard(beats=[0.05 * k for k in range(40)]), timed, 0.0),  # no music's beats
        following_of(page, heard([ChordSegment(0.0, 1e9, "G")]), timed, 0.0),  # times no recording has
        following_of(page, heard(beats=[*beats, 1e9]), timed, 0.0),
        following_of(page, heard(downbeats=[-1.0]), timed, 0.0),
        following_of(page, heard(beats=[1.0, 1.5, 2.0, 4.0, 4.5, 6.0], downbeats=[1.0]), timed, 0.0),
        following_of(none, heard(), timed, 0.0),
        following_of(written, heard(), timed, 0.0),
        following_of(no_chord, heard(), timed, 0.0),
        following_of(page, heard(beats=[t for t in beats for _ in range(3)]), timed, 0.0),  # each heard three times
        # the chords the sheet writes against the ones heard: another key's by enough of the time, or not
        written_as("F C D", "G:60 D:60 E:1"), written_as("F C D", "G:60 D:60 E:9"), written_as("F C D", "G:20 D:60 E:4"),
        written_as("F C", "G:8 D:8"), written_as("F C D", "G:8 D:8"), written_as("G G# A D D# E", "C:4 C#:4 D:4"),
        written_as("G G# A D D# E", "C:4 C#:4 D:4", capo=7), written_as("F C D", "G:8 D:8 E:8", auto=True),
        written_as("Am D7 G7 C", "Am:4 D7:4 G7:4 C:8 Dm:2", capo=2),
        following_of("<!doctype html><title>x</title>", heard(), timed, 0.0),
        following_of('<script type="application/json" id="song">{</script>', heard(), timed, 0.0),
        following_of('<script type="application/json" id="song">{"chords": 3}</script>', heard(), timed, 0.0),
        following_of('<script type="application/json" id="song">{"chords": [[99, "", null]]}</script>', heard(), timed, 0.0),
        following_of('<script type="application/json" id="song">{}</script>', heard(), timed, 0.0),
    ]


def test_what_a_page_follows_a_recording_by():
    records = [*edges(), *(song(n) for n in SONGS), *(chart(n) for n in range(CHARTS))]
    lit = [r["out"] for r in records if r["out"] and r["out"].get("marks")]
    assert len(lit) > len(SONGS) / 2  # most of the songs light chords, so that the records say where
    check(VECTOR, jsonl(records, corpus="viewer/follow", made_by=MADE_BY))
