"""Each song's progressions, for finding songs by them: the library page's ``#prog=``, the served
search and ``caracole search --progression``.

**Read as the sheet is rendered.** render.py hands this module each song's sheet as it writes its
.cho (the human sheet, else the auto one), and ``record`` keeps what ``sheet_progressions`` reads
of it in kv ``render:progressions:<song id>``: the key the viewer reads the sheet in
(``page.viewer_key``, the song's own key first), and each section's progression
(``viewer.harmony.progressions``): its numerals, one cycle, its repeats, its name from
``harmony.CATALOGUE``, how it ends, ``harmony.progression_key``, the same in every key and
rotation, and the named progressions it plays within it (``contains``: each one's name, its name's key
and its numerals the first time). A song with no sheet, or one whose sheet has no chord caracole can
read, has no record.
So the library page reads one kv row a song, never a sheet; a library rendered by an older caracole
has its records after the next render, which a new viewer (``page.BUILD_FILES``) brings anyway.

**For searching**, a progression is a section's cycle of two chords or more (a section held on one
chord is none). ``read_progression`` reads what you type: numerals ("vi IV I V", "vi–IV–I–V",
"bVII" for ♭VII, the chord's quality and extensions ignored, as the key ignores them; in a minor key's
own way, "i VII VI V" is i–♭VII–♭VI–V: ``harmony.read_typed``), or a
catalogue name or a word of one ("andalusian", "the pop progression", "blues"; words of fewer than
five letters, "pop" or "the road", are too common to be a name unless "progression" or "cadence" says
one is meant, "pop progression", and so are "minor" alone and the song's title a name is after,
"creep", which means the song). Numerals typed are named as a section's are (``harmony.name_of``:
"III7 VI7 II7 V7" is the ragtime progression; a progression that goes somewhere from its first chord
alone, so "iii vi IV V" is no royal road). A progression the catalogue names stands for every
progression of that name: the pop progression is I–V–vi–IV and, read in the relative minor,
i–♭VI–♭III–♭VII, so a song whose key caracole read as A minor rather than C major is found either
way, and so is a song that plays it within a longer section. ``songs_with`` gives the songs that play
it, with the sections that do.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from caracole.db import kv_delete, kv_get_json, kv_set_json
from caracole.normalize import fold

if TYPE_CHECKING:
    from caracole.songs import Song

KV = "render:progressions:"  # kv, then the song's id: its sheet's progressions (``record``)

# What a section with no heading is called where its name is said.
UNNAMED = "untitled section"

_ROMAN = r"(?:VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i)"
# A numeral as you type it: an accidental, the Roman numeral, its quality and extensions, a slash's.
_TYPED = re.compile(rf"[♭♯b#]?{_ROMAN}(?:maj|add|sus|dim|aug|[°ø+o0-9♭♯#b])*(?:/[♭♯b#]?(?:{_ROMAN}|[0-9]+))*")
_SEPARATORS = re.compile(r"[\s,–—-]+")
_WORD = re.compile(r"[^\W_]+")
_APOSTROPHES = re.compile(r"['’‘`´ʼ]")
# Words every name has, which name none alone; what a name's other words must come to, letters alone, so
# that a title's words ("The Road", "the bar") name nothing, unless a word says a progression is meant ("pop
# progression"); and words that name nothing alone, a key's.
_GENERIC = frozenset({"the", "a", "of", "progression", "cadence", "chords"})
_SAYS_PROGRESSION = frozenset({"progression", "cadence"})
_NAME_LETTERS = 5
_NOT_ALONE = frozenset({"minor", "major"})
# The words of a name that is a song's title ("the Creep progression"): typed alone, they are the song's, not the
# progression's, unless a word says a progression is meant ("creep progression").
_TITLES = frozenset({"creep"})


@dataclass(frozen=True)
class Wanted:
    """A progression asked for: ``key``, its own (``harmony.progression_key``), the first of ``keys``,
    every key a song may play it as (each of its name's); ``name``, the catalogue's; ``label``, how
    it is said: "I–V–vi–IV" typed, "the Andalusian cadence" named, "ii–V–I" for a name that is numerals."""

    key: str
    keys: frozenset[str]
    name: str | None
    label: str


def label(key: str) -> str:
    """A progression's key as it is written: "I V vi IV" -> "I–V–vi–IV"."""
    return "–".join(key.split())


def catalogue() -> dict[str, str]:
    """Each progression of ``harmony.CATALOGUE`` by its key, in its own key and read in the relative one
    (``harmony.catalogue_keys``): {"I V vi IV": "the pop progression", "i ♭VI ♭III ♭VII": "the pop
    progression", ...}, each name's first key its first row's."""
    from caracole.viewer.harmony import catalogue_keys

    return catalogue_keys()


def key_words(key: Any) -> str:
    """"C major", "A minor", "D Dorian"."""
    from caracole.viewer.theory import spelling

    mode = {"ionian": "major", "aeolian": "minor"}.get(key.mode, key.mode.capitalize())
    return f"{spelling(key)[key.tonic]} {mode}"


def sheet_progressions(cho: str, key: str | None, key_source: str | None = None,
                       provider: str | None = None, *, auto: bool = False) -> dict[str, Any] | None:
    """What a ChordPro sheet plays, as ``record`` keeps it: ``{"key": "C major", "sections": [{"section",
    "at", "part", "numerals", "repeats", "name", "ending", "key", "contains": [{"name", "key", "numerals"}]}]}``,
    each section's ``section`` its heading (None for none), in the key its viewer reads it in (``key``, the
    song's, from ``key_source``, else the sheet's own, else estimated). ``cho`` is the text the sheet's page is
    drawn from: a section's ``at`` is its part, its place among the page's sections (``page.section_places``), and
    ``part`` that part's name (``page.part_names_of``); a section the page shows as no part (the notes before the
    song) has neither. A lifted section's halves share their section's part; a filled section is at its own, never
    at the one it plays again.
    The chords of a chord legend's line (its fingerings) are no chords played; one caracole can't read
    (N.C.) is left out. None for a sheet with no chord it can read.

    What ``keyread.read_key`` reads of the sections (a weight of 1 a chord) adds, each only when so: the part
    of a section after a lift (``keyread.find_lifts``) is a section of its own, with the same heading, read in
    the key ``lift`` semitones up (``"lift": n``); a section in a key of its own is read in it (``"in": "E♭
    major"``), and the record says ``"blues": true``, both only where the reading's tonic is the viewer's; and
    ``"uncertain": true`` where the viewer's key is that reading's guess and the reading is in doubt. The
    sheet's ``provider`` ("ug", "ireal", ...), when given, is kept as ``"provider"``.

    A section's heading of a known kind is kept as ``"kind"`` (``sections.section_kind``); a section with no
    chords plays the parts of the earlier section its heading names (``sections.fill_from``), each ``"filled":
    true``; the key is read from the chords as written all the same. The sections' ``"form"`` (``sections.song_form``:
    "AABA", "ABAC", "12-bar") is kept where there is one.

    The lean record (the plan's Milestone 5), each member only where it carries something: a section's
    ``"steps"`` (``section_steps``: the key-free intervals of its cycle), its ``"tonic"`` (``section_tonic``: its
    numerals turned to start on the tonic) and its ``"colours"`` (``colours.colours_of``, read in the viewer's key
    with the record's own doubt, ``auto`` for an auto sheet, an iReal Pro chart's ``provider`` "ireal"); and
    ``"heard": true`` at the top for an auto sheet (``auto``), whose colours come from audio. A filled section's are
    those of the section it plays, as its numerals are."""
    from caracole.viewer.colours import colours_of
    from caracole.viewer.harmony import progression_key, progressions
    from caracole.viewer.keyread import read_key
    from caracole.viewer.page import GUESSED, _song_key, part_names_of, section_places
    from caracole.viewer.sections import fill_from, section_kind, song_form
    from caracole.viewer.sheet import ChordRow, Lyrics, parse_sheet, written
    from caracole.viewer.theory import Key, parse_chord
    from caracole.viewer.voicings import chord_legend

    sheet = parse_sheet(cho)
    shapes, origin = _song_key(sheet, [parse_chord(name, strict=False) for name in sheet.chords], key, key_source)
    if shapes is None:
        return None
    sections = []
    for section in sheet.sections:
        played = []
        for line in section.lines:
            if not isinstance(line, (Lyrics, ChordRow)) or chord_legend(written(line, sheet.chords)):
                continue
            items = [c for c, _ in line.parts] if isinstance(line, Lyrics) else line.items
            played += [c for i in items if isinstance(i, int)
                       and (c := parse_chord(sheet.chords[i], strict=False)) is not None]
        sections.append((section.label or "", played))
    reading = read_key([[(c, 1) for c in played] for _, played in sections])
    ours = reading is not None and reading.key.tonic == shapes.tonic
    # Each section cut where the lifts running change; each part (name, chords, its key, its lift, its own key).
    steps: dict[tuple[int, int], int] = {}
    for lift in reading.lifts if reading is not None else ():
        steps[lift.section, lift.at] = steps.get((lift.section, lift.at), 0) + lift.steps
        if lift.until is not None:
            steps[lift.until, 0] = steps.get((lift.until, 0), 0) - lift.steps
    # Each part: (name, chords, its key, its lift, its own key, filled, its section's place on the page); a
    # chordless section of a known kind plays the parts of the section its label names (sections.fill_from).
    fills = fill_from([(name or None, bool(played)) for name, played in sections])
    places, names = section_places(sheet), part_names_of(sheet)
    parts: list[tuple[str, list[Any], Any, int, Any, bool, int | None]] = []
    of_section: list[list[tuple[str, list[Any], Any, int, Any, bool, int | None]]] = []
    shift = 0
    for s, (name, played) in enumerate(sections):
        own = reading.sections[s] if ours and reading is not None and s < len(reading.sections) else None
        mine: list[tuple[str, list[Any], Any, int, Any, bool, int | None]] = []
        start = 0
        for i in range(len(played) + 1):
            change = steps.get((s, i), 0) if i < len(played) else 0
            if i == len(played) or (change and i > start):
                lifted = Key((shapes.tonic + shift) % 12, shapes.mode) if shift else None
                mine.append((name, played[start:i], own or lifted, shift, own, False, places[s]))
                start = i
            shift += change
        if (source := fills[s]) is not None:
            mine = [(name, chords, k, lift, o, True, places[s]) for _, chords, k, lift, o, _, _ in of_section[source]]
        of_section.append(mine)
        parts += mine
    found = progressions([(name, chords) for name, chords, *_ in parts], shapes, [k for _, _, k, *_ in parts])
    if not found:
        return None
    extras = [(lift, own, filled, at) for _, chords, _, lift, own, filled, at in parts if chords]
    out: dict[str, Any] = {"key": key_words(shapes), "sections": [
        {"section": name or None, **({"at": at, "part": names[at]} if at is not None else {}),
         "numerals": list(p.numerals), "repeats": p.repeats, "name": p.name,
         "ending": p.ending, "key": progression_key(p.numerals),
         "contains": [{"name": c.name, "key": c.key, "numerals": list(c.numerals)} for c in p.contains],
         **({"lift": lift} if lift else {}), **({"in": key_words(own)} if own is not None else {}),
         **({"kind": kind} if (kind := section_kind(name or None)) is not None else {}),
         **({"filled": True} if filled else {})}
        for (name, p), (lift, own, filled, at) in zip(found, extras, strict=True)
    ]}
    form = song_form([name or None for s, (name, played) in enumerate(sections) if played or fills[s] is not None],
                     [p.name for _, p in found])
    if form is not None:
        out["form"] = form
    if reading is not None and ours and reading.blues:
        out["blues"] = True
    uncertain = reading is not None and ours and origin == GUESSED and reading.uncertain
    found_colours = colours_of(out["sections"], shapes, uncertain=uncertain, auto=auto, ireal=provider == "ireal")
    for section, found_here in zip(out["sections"], found_colours, strict=True):
        if cycle := section_steps(section["numerals"]):
            section["steps"] = cycle
        if (turned := section_tonic(section["numerals"])) is not None:
            section["tonic"] = turned
        if found_here:
            section["colours"] = found_here
    if uncertain:
        out["uncertain"] = True
    if provider is not None:
        out["provider"] = provider
    if auto:
        out["heard"] = True
    return out


def section_steps(numerals: list[str]) -> str:
    """A section's cycle as steps that need no key, so that a song whose key was misread still finds its likes:
    "2m 8M 7M 7M" for vi–IV–I–V (and for I–V–vi–IV, in any key).

    Pinned, as :viewer's Progressions ports it to the byte:

    - the chords are the section's folded cycle, the ones its ``key`` (``harmony.progression_key``) is made from:
      each numeral's core (``harmony._core``), a chord held (the same core again) once, a last chord that is the first
      again dropped while two or more are left, the shortest period that repeats the rest whole; each held chord
      read from the first numeral written of it;
    - each chord's root is ``harmony._token``'s, the chord's own, never a slash's bass ("I/3" is I; "V7/V" II), and
      its third is as written: "M", "m", or "?" for a sus or power chord (``_token``'s, as ``colours._Want.strict``
      reads it, never the key's);
    - step i is ``(root[i+1] - root[i]) mod 12``, a whole number, then chord i+1's third, the last step going round to
      the first chord; a cycle of one chord gives its one step, to itself ("0M", "0m");
    - the steps are joined with one space and turned to the smallest rotation of the joined texts, compared by code
      point (so "10M 2M" comes before "2M 10M": text, not numbers);
    - "" where a numeral is none ``_token`` reads (no root), or there are none."""
    from caracole.viewer.harmony import _NO_TOKEN, _core, _period, _token

    held: list[tuple[str, str]] = []  # each chord held: its core, the first numeral written of it
    for n in numerals:
        core = _core(n)
        if not held or held[-1][0] != core:
            held.append((core, n))
    while len(held) > 1 and held[0][0] == held[-1][0]:
        held.pop()
    if not held:
        return ""
    tokens = [_token(n) for _, n in held[:_period([c for c, _ in held])]]
    if _NO_TOKEN in tokens:
        return ""
    k = len(tokens)
    each = [f"{(tokens[(i + 1) % k][0] - tokens[i][0]) % 12}{tokens[(i + 1) % k][1]}" for i in range(k)]
    return min(" ".join(each[i:] + each[:i]) for i in range(k))


def section_tonic(numerals: list[str]) -> list[str] | None:
    """A section's numerals turned to start on the first one rooted on the tonic (``harmony._token``'s root 0: the
    chord's own root, "I/3" and "V7/IV" among them), the numerals as written otherwise; None where none is, or where
    they start there already."""
    from caracole.viewer.harmony import _token

    at = next((i for i, n in enumerate(numerals) if _token(n)[0] == 0), None)
    return None if not at else numerals[at:] + numerals[:at]


def record(conn: sqlite3.Connection, song_id: int, cho: str, key: str | None, key_source: str | None = None,
           provider: str | None = None, *, auto: bool = False) -> None:
    """Keep what the song's sheet ``cho`` plays (``sheet_progressions``), in the key ``key`` (from ``key_source``),
    from ``provider`` (``auto``: an auto sheet's, heard), in kv ``render:progressions:<song id>``, written only when it
    changed; a sheet that plays nothing leaves no record."""
    found = sheet_progressions(cho, key, key_source, provider, auto=auto)
    if found is None:
        forget(conn, song_id)
    elif kv_get_json(conn, f"{KV}{song_id}") != found:
        kv_set_json(conn, f"{KV}{song_id}", found)


def forget(conn: sqlite3.Connection, song_id: int) -> None:
    """The song keeps no sheet: no progressions."""
    kv_delete(conn, f"{KV}{song_id}")


def _searchable(record: Any) -> list[dict[str, Any]]:
    """A record's sections that are progressions to search: a cycle of two chords or more, its key
    and numerals well formed (a record is the database's, but read as data all the same)."""
    sections = record.get("sections") if isinstance(record, dict) else None
    found = []
    for s in sections if isinstance(sections, list) else []:
        if not isinstance(s, dict) or not isinstance(s.get("key"), str) or " " not in s["key"]:
            continue
        numerals = s.get("numerals")
        if not isinstance(numerals, list) or not all(isinstance(n, str) for n in numerals):
            continue
        found.append(s)
    return found


def _rows(conn: sqlite3.Connection) -> dict[int, Any]:
    """Every song's record as it is kept, by song id, those that read as JSON."""
    import json

    found: dict[int, Any] = {}
    rows = conn.execute("SELECT key, value FROM kv WHERE substr(key, 1, ?) = ?", (len(KV), KV))
    for key, value in rows:
        number = key[len(KV):]
        if not (number.isascii() and number.isdigit()):
            continue
        try:
            found[int(number)] = json.loads(value)
        except ValueError:
            continue
    return found


def _records(conn: sqlite3.Connection, *, whole: bool = False) -> dict[int, Any]:
    """Every song's searchable sections, by song id, those of a song with some; with ``whole``, each
    song's record as it is kept."""
    found: dict[int, Any] = {}
    for song_id, record in _rows(conn).items():
        if sections := _searchable(record):
            found[song_id] = record if whole else sections
    return found


def any_recorded(conn: sqlite3.Connection) -> bool:
    """Whether any song's progressions were read: a library rendered by an older caracole has none
    until its next render."""
    return conn.execute("SELECT 1 FROM kv WHERE substr(key, 1, ?) = ? LIMIT 1", (len(KV), KV)).fetchone() is not None


def _contained(section: dict[str, Any]) -> list[dict[str, Any]]:
    """The named progressions a record's section plays within it, those well formed."""
    contains = section.get("contains")
    return [c for c in contains if isinstance(c, dict) and isinstance(c.get("name"), str)
            and isinstance(c.get("key"), str) and " " in c["key"]
            and isinstance(c.get("numerals"), list) and all(isinstance(n, str) for n in c["numerals"])
            ] if isinstance(contains, list) else []


def library_progressions(conn: sqlite3.Connection) -> dict[int, list[dict[str, Any]]]:
    """What the library page's data gives each song: its progressions, each once, in the order its
    sheet plays them, ``{"key": "I V vi IV", "plays": "vi–IV–I–V", "steps": "2m 8M 7M 7M", "parts": [[0, "Verse"],
    …], "colours": ["axis"]}`` (as its first section that plays it does): each section's cycle, then those of the
    catalogue it plays within it, by their name's key, and a section that is a named progression whole by its name's
    key too, where its own is none of that name's (a sus chord's: "I V VI IV"), so that ``#prog=`` finds it by its
    name. ``steps`` is the section's (``section_steps``), "" for one played within a section, or a record that has none
    (an older caracole's), or none that is text; an item first met within a section takes the steps of a later section
    that plays it whole (its plays stay the first's).

    ``parts`` are the parts that play it (``_part``: each ``[at, name]`` once, in the song's order), every section
    that gave the item: those whose own cycle it is, those that play it within them, and, for a name's key, those of
    that name; ``[]`` for a record with no part (an older caracole's). ``colours``, left out where there is none, are
    the chip colours (``colours.CHIPS``, base ids, in ``CHIPS``' order) of the sections that play it whole."""
    from caracole.viewer.colours import CHIPS

    names = catalogue()
    keys = {name: key for key, name in reversed(names.items())}  # each name's first key
    found: dict[int, list[dict[str, Any]]] = {}
    for song_id, sections in _records(conn).items():
        seen: dict[str, tuple[str, str]] = {}
        parts: dict[str, dict[int, str]] = {}
        bases: dict[str, set[str]] = {}

        def played(key: str, part: tuple[int, str] | None) -> None:
            if part is not None:
                parts.setdefault(key, {}).setdefault(*part)

        def whole(key: str, plays: str, cycle: str, part: tuple[int, str] | None, colours: list[str]) -> None:
            if key not in seen:
                seen[key] = (plays, cycle)
            elif cycle and not seen[key][1]:
                seen[key] = (seen[key][0], cycle)
            played(key, part)
            bases.setdefault(key, set()).update(c.split("/")[0] for c in colours)

        for s in sections:
            plays = "–".join(s["numerals"])
            cycle = s.get("steps") if isinstance(s.get("steps"), str) else ""
            part = _part(s)
            colours = _coloured(s)
            whole(s["key"], plays, cycle, part, colours)
            name = s.get("name")
            if isinstance(name, str) and name in keys and names.get(s["key"]) != name:
                whole(keys[name], plays, cycle, part, colours)
            for c in _contained(s):
                seen.setdefault(c["key"], ("–".join(c["numerals"]), ""))
                played(c["key"], part)
        items: list[dict[str, Any]] = []
        for k, (plays, cycle) in seen.items():
            item: dict[str, Any] = {"key": k, "plays": plays, "steps": cycle,
                                    "parts": [[at, name] for at, name in sorted(parts.get(k, {}).items())]}
            if chips := [c for c in CHIPS if c in bases.get(k, ())]:
                item["colours"] = chips
            items.append(item)
        found[song_id] = items
    return found


def _part(section: Any) -> tuple[int, str] | None:
    """A record's section's part, ``(at, name)``: its place among the page's sections, a whole number (never a bool),
    and its name, a text; None for a section with none (the notes before the song, or a record an older caracole
    wrote) or with either of odd types."""
    if not isinstance(section, dict):
        return None
    at, name = section.get("at"), section.get("part")
    if not isinstance(at, int) or isinstance(at, bool) or at < 0 or not isinstance(name, str):
        return None
    return at, name


def library_parts(conn: sqlite3.Connection) -> dict[int, dict[str, Any]]:
    """What the library page's data gives each song whose record names any part: ``{"colourParts": {"axis": [[0,
    "Verse", "I V vi IV"], …]}, "partCount": 4}``. ``colourParts`` are its colours that are chips (``colours.CHIPS``,
    base ids, in ``CHIPS``' order), each with the parts whose section has it, ``[at, name, key]``, in the song's order,
    each part once (a lifted part's first half that has it gives its ``key``), ``key`` that section's own cycle's;
    ``partCount`` how many parts its record has with a progression. Both read the record's progressions alone
    (``_searchable``: a cycle of two chords or more, as ``library_progressions`` does), each with its part
    (``_part``): a part held on one chord is none, so a loop every other part plays is played in every part ("Every
    part"), and a colour's ``key`` is always an item of the song's progressions. A song with none is left out."""
    from caracole.viewer.colours import CHIPS

    found: dict[int, dict[str, Any]] = {}
    for song_id, record in _rows(conn).items():
        places: set[int] = set()
        by_colour: dict[str, dict[int, list[Any]]] = {}
        for s in _searchable(record):
            if (part := _part(s)) is None:
                continue
            at, name = part
            places.add(at)
            for colour in _coloured(s):
                by_colour.setdefault(colour.split("/")[0], {}).setdefault(at, [at, name, s["key"]])
        if places:
            found[song_id] = {"colourParts": {c: [by_colour[c][at] for at in sorted(by_colour[c])]
                                              for c in CHIPS if c in by_colour},
                              "partCount": len(places)}
    return found


def _coloured(section: Any) -> list[str]:
    """A record's section's colour ids: none where it is no section, or its ``colours`` no list of texts."""
    found = section.get("colours") if isinstance(section, dict) else None
    return found if isinstance(found, list) and all(isinstance(c, str) for c in found) else []


def _sections(record: Any) -> list[Any]:
    sections = record.get("sections") if isinstance(record, dict) else None
    return sections if isinstance(sections, list) else []


def library_colours(conn: sqlite3.Connection) -> dict[int, list[str]]:
    """What the library page's data gives each song with any: its colours that are chips (``colours.CHIPS``), each
    base id once ("flat-seven" for either of its sub-labels), in ``CHIPS``' order, from any of its sections."""
    from caracole.viewer.colours import CHIPS

    found: dict[int, list[str]] = {}
    for song_id, record in _rows(conn).items():
        bases = {c.split("/")[0] for s in _sections(record) for c in _coloured(s)}
        if chips := [c for c in CHIPS if c in bases]:
            found[song_id] = chips
    return found


def colours_table() -> dict[str, dict[str, str]]:
    """The page's colours: each chip's name and how it is often heard, by its id, in ``CHIPS``' order."""
    from caracole.viewer.colours import CHIPS, COLOURS

    rules = {r.id: r for r in COLOURS}
    return {c: {"name": rules[c].name, "heard_as": rules[c].heard_as} for c in CHIPS}


def colours_not_chips(shares: Any = None) -> dict[str, dict[str, str]]:
    """Every colour the page offers no chip for, by its id in ``COLOURS``' order: its name and why (``#colour=`` typed
    by hand says it, as ``caracole search --colour`` does): the reason the dry run struck it (the shares' ``struck``),
    else, for one it counted, that it is too rare or too common on your songs, with its count, else "not checked on
    your songs". ``shares`` are the dry run's, ``colours.SHARES`` by default."""
    from caracole.viewer.colours import COLOURS, HIGH_PERMILLE, SHARES, _chips, _whole

    shares = SHARES if shares is None else shares
    chips = _chips(shares)
    shares = shares if isinstance(shares, dict) else {}
    struck, counts, songs = shares.get("struck"), shares.get("counts"), _whole(shares.get("songs"))
    struck = struck if isinstance(struck, dict) else {}
    counts = counts if isinstance(counts, dict) else {}

    def why(rule_id: str) -> str:
        if isinstance(said := struck.get(rule_id), str):
            return said
        count = _whole(counts.get(rule_id))
        if count is None or not songs:
            return "not checked on your songs"
        often = "common" if 1000 * count // songs > HIGH_PERMILLE else "rare"
        return f"too {often} on your songs (found in {count} of {songs})"

    return {r.id: {"name": r.name, "why": why(r.id)} for r in COLOURS if r.id not in chips}


def read_progression(text: str) -> Wanted | None:
    """The progression ``text`` asks for: numerals, two chords or more ("vi IV I V"), or a catalogue
    name or words of one ("andalusian"); None for anything else."""
    from caracole.viewer.harmony import name_of, progression_key, read_typed

    names = catalogue()
    tokens = [t for t in _SEPARATORS.split(text.strip()) if t]
    if tokens and all(_TYPED.fullmatch(t) for t in tokens):
        tokens = list(read_typed(tokens))
        key = progression_key(tokens)
        if " " not in key:
            return None
        name = name_of(tokens)
        # A name that is numerals ("ii–V–I", whose key is "I ii V") says them as they are played.
        said = name if name is not None and progression_key(name) == key else label(key)
        return Wanted(key, frozenset({key, *_named(names, {name})}), name, said)
    words = _words(text)
    rest = [w for w in words if w not in _GENERIC]
    says = bool(_SAYS_PROGRESSION & set(words))
    short = sum(map(len, rest)) < _NAME_LETTERS and not says
    if not rest or short or (len(rest) == 1 and rest[0] in _NOT_ALONE) or (set(rest) <= _TITLES and not says):
        return None
    found = [name for name in dict.fromkeys(names.values()) if set(words) <= set(_words(name))]
    if not found:
        return None
    keys = [k for k, name in names.items() if name in found]
    return Wanted(keys[0], frozenset(keys), found[0], " or ".join(found))


def _named(names: dict[str, str], wanted: set[str | None]) -> list[str]:
    return [k for k, name in names.items() if name in wanted]


def _words(text: str) -> list[str]:
    return _WORD.findall(_APOSTROPHES.sub("", fold(text)))


@dataclass(frozen=True)
class Playing:
    """A song of yours that plays a progression: the sections that do (``UNNAMED`` for one with no
    heading), and the key its sheet was read in ("C major")."""

    song: Song
    sections: list[str]
    key: str
    uncertain: bool = False  # the key its sheet was read in is in doubt (the record's "uncertain")


def _plays(section: dict[str, Any], wanted: Wanted) -> bool:
    """A record's section plays ``wanted``: its cycle is one of its keys, or, for a named progression, the
    section is it whole or plays it within it."""
    if section["key"] in wanted.keys:
        return True
    if wanted.name is None:
        return False
    return section.get("name") == wanted.name or any(c["name"] == wanted.name for c in _contained(section))


def songs_with(conn: sqlite3.Connection, wanted: Wanted) -> list[Playing]:
    """Your songs that play ``wanted`` (any of its keys, or its name within a section), by name."""
    from caracole.songs import list_songs

    records = _records(conn, whole=True)
    found = []
    for song in sorted(list_songs(conn), key=lambda s: (s.display.casefold(), s.id)):
        record = records.get(song.id)
        sections = [s.get("section") or UNNAMED for s in _searchable(record) if _plays(s, wanted)]
        if sections:
            key = record.get("key")
            found.append(Playing(song, list(dict.fromkeys(str(s) for s in sections)),
                                 key if isinstance(key, str) else ""))
    return found


def _has_colour(found: str, colour: str) -> bool:
    """A section's colour ``found`` is ``colour``: the same id, or a sub-label of a base id asked for."""
    return found == colour or ("/" not in colour and found.startswith(colour + "/"))


def songs_with_colour(conn: sqlite3.Connection, colour: str) -> list[Playing]:
    """Your songs that play ``colour`` (a colour id; a base id finds its sub-labels: "flat-seven" finds
    "flat-seven/borrowed"), by name, each with the sections that do, its key and whether that key is in doubt. Any
    colour recorded, a chip or not; a record of odd types has none."""
    from caracole.songs import list_songs

    records = _rows(conn)
    found = []
    for song in sorted(list_songs(conn), key=lambda s: (s.display.casefold(), s.id)):
        record = records.get(song.id)
        sections = [s.get("section") or UNNAMED for s in _sections(record)
                    if any(_has_colour(c, colour) for c in _coloured(s))]
        if sections:
            key = record.get("key")
            found.append(Playing(song, list(dict.fromkeys(str(s) for s in sections)),
                                 key if isinstance(key, str) else "", record.get("uncertain") is True))
    return found
