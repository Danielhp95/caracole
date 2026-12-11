"""A song's musical key: read from its tab, or estimated from its chords.

A key is written as its tonic, a letter with ``#`` or ``b``, followed by
" minor" for a minor key: "A minor", "C", "F#", "Bb minor". The spelling is
the source's ("Gb" stays "Gb"); ``same_key`` compares keys by sound. An
estimate is the key of the chords as the sheet writes them, the shapes you
play: with a capo, the song sounds higher, as ChordPro's ``{key}`` has it. A
tab's own key is as its transcriber gives it (the shapes' or the sound's), but for
a letter alone ("A", "La"): that is the parallel minor where the sheet's chords say
so, as ``viewer.theory.bare_key`` reads them, with the capo in sheet.json's ``meta``
(UG's "A" for Hotel California, capo 2, over Am E7 G D F C Dm E, is "A minor").

``song_key`` gives a song's key and where it came from, its ``source``, from
the sheets the library keeps, most trusted first:

- ``"tab"``: the human sheet's own word. UG's key for the version
  (``tonality_name``), else a key the sheet states (``key_in_text``): a
  ChordPro ``{key: Am}``, or a note such as "Key: G" or LaCuerda's
  "Tono: La menor". A letter alone is read with the sheet's chords (above).
- ``"chords"``: estimated from the human sheet's chords (``estimate_key``).
- ``"audio"``: for an auto-chords sheet, the key of the chords the model heard,
  weighted by how long each sounds, which auto-chords records with the sheet
  (``raw["key"]`` of its version); else estimated from the sheet it wrote.

``library.write_info`` writes it into the song's info.json as ``key`` and
``key_source``, and ``index.html`` embeds the same two fields.

A sheet's key is kept in memory (``_memo``, ``MEMO_SIZE`` of them, the oldest kept dropped first: a key asked for
again keeps its place), so that a library page reads and estimates each sheet once, not on every build: a human
sheet's under its version, the version of the sheet.json kept with it, its ``tonality_name`` and sheet.json's identity
(``_identity``: its inode, size and modification time, the file never followed through a link), an auto sheet's under
its version and its text file's identity. A sheet written again, by caracole or a synced device, is a new file
(``library.write_atomic``) or one of another size or time, so it is read again; the answer is what a fresh reading
gives (``forget_memo`` drops them all).
A key read from a file that had no identity, missing as it was asked, or that couldn't be read whole (an I/O error)
is never kept, for it is no function of its name.

``estimate_key`` finds the key of a chord progression, offline and with the
standard library, through the viewer's one key reader (``viewer.keyread.read_flat``,
in whole numbers): the tonic first, then its mode, a blues on its own tonic, a
lifted last chorus read back down. A chord name weighs 1000, a chord heard for
some seconds as many milliseconds. The key is said as major (Ionian, Lydian,
Mixolydian) or minor (the other four); chords whose key holds less than
``MIN_FIT`` thousandths of them give no estimate.
"""

from __future__ import annotations

import functools
import logging
import math
import os
import re
import sqlite3
import threading
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from caracole.chordpro import is_chord_line, normalize_chord, tag_forgotten
from caracole.db import kv_get_json, kv_set_json
from caracole.library import KeptFile, NotRegularFile, kept_files, read_json, read_regular, write_info
from caracole.songs import AUTO_SHEET, HUMAN_SHEET, Song, list_songs
from caracole.versions import get_version

log = logging.getLogger(__name__)

# What refresh_info_keys last brought every info.json up to: 2 reads a tab's letter alone with its chords (a minor key),
# 3 reads it so with capo 9 too (C major, a capo below A, has A minor's notes), 4 reads "C" over chords that centre on
# A minor as that relative minor, 5 reads every key through viewer.keyread (its mode, a blues, a lift)
INFO_VERSION = 5
INFO_VERSION_KEY = "keys:info_version"  # kv
SHEET_DOC = "sheet.json"  # the human sheet's markup, beside it
SOURCES = {"tab": "from the tab", "chords": "guessed from the chords", "audio": "from the audio"}
MEMO_SIZE = 8192  # the sheets' keys kept in memory (``_memo``), a library's worth and more

_LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_SOLFEGE = {"do": "C", "re": "D", "mi": "E", "fa": "F", "sol": "G", "la": "A", "si": "B"}
_ACCIDENTALS = {"#": "#", "♯": "#", "b": "b", "♭": "b", "": ""}
_SHIFT = {"#": 1, "b": -1, "": 0}

# A key at the start of a text: "Am", "A minor", "F#m", "La menor", "Sib", "Do mayor".
# A letter tonic is a capital; solfège names come in any case.
_KEY_TAIL = (
    r"(?P<acc>[#♯b♭])?"
    r"(?:\s*(?P<word>(?i:minor|menor|major|mayor|min|maj))|(?P<m>m))?"
    r"(?![\w#♯♭+/])"
)
_KEY_HEAD = re.compile(r"(?P<root>[A-G]|(?i:sol|do|re|mi|fa|la|si))" + _KEY_TAIL)
# After an English label, a solfège name only with its capital: "Key: do not use a capo" is no key.
_KEY_HEAD_ENGLISH = re.compile(r"(?P<root>[A-G]|Sol|Do|Re|Mi|Fa|La|Si)" + _KEY_TAIL)
# What introduces a key in a sheet's notes: "Key: G", "Key of Bb", "Tono: La menor".
_KEY_LABEL = re.compile(
    r"(?<!\w)(?:(?P<english>(?i:key\s*(?:of\s+|[:=–—-]\s*)|tonality\s*[:=–—-]\s*))"
    r"|(?i:(?:tono(?:\s+original)?|tonalidad)\s*[:=–—-]\s*))"
)
_DIRECTIVE = re.compile(r"\s*\{\s*(?i:key)\s*:\s*(.*?)\s*\}\s*")
_CHORD_TAG = re.compile(r"\[ch\](.*?)\[/ch\]")

# A chord name: a root, a quality and an optional bass ("F#m7b5", "C/G", "Fadd9").
_CHORD = re.compile(r"\s*([A-G])([#♯b♭]?)([^/\s]*)(?:/\S*)?\s*")
_QUALITY = re.compile(r"(?:maj|Maj|min|dim|aug|sus|add|alt|m|M|°|º|o|ø|Δ|\+|-|\d|[#b♯♭()^,.])*")
_ADDED = re.compile(r"add\d+")
_EXTENDED = re.compile(r"7|9|11|13")
# A major seventh: "maj7", "M9", "Maj13", "Δ", and Spanish and Portuguese sheets' "7M".
_MAJOR_SEVENTH = re.compile(r"(?:maj|Maj|M|Δ)(?:7|9|11|13)|7M|Δ")
_DIMINISHED = ("dim", "°", "º", "o")

MIN_FIT = 600  # in thousandths: the share of the weight the reading's mode holds, below which no key
_MAJOR_MODES = frozenset({"ionian", "lydian", "mixolydian"})  # read as major; the other four as minor
# Spellings for a tonic the chords never spell themselves.
_MAJOR_NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
_MINOR_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B")


def parse_key(text: str) -> str | None:
    """A key as caracole writes it, from the ways tabs write one; None if ``text`` is no key.

    "Am", "A min" and "La menor" are "A minor"; "C", "C major" and "Do" are "C";
    "E♭" is "Eb". A chord that isn't a triad ("Am7") is no key. A letter alone is
    its major key here: ``sheet_key`` reads a tab's again with its chords.
    """
    found = _named(text)
    return found[0] if found else None


def _named(text: str) -> tuple[str, bool] | None:
    """``parse_key``'s key, and whether ``text`` named it by its letter alone, with no mode ("A", "La")."""
    m = _KEY_HEAD.fullmatch(text.strip())
    return _canonical(m) if m else None


def key_name(key: str) -> str:
    """The key with its mode spelled out, for people: "C major", "A minor"."""
    return key if key.endswith(" minor") else f"{key} major"


def same_key(a: str, b: str) -> bool:
    """Whether two keys sound the same: "F# minor" is "Gb minor"."""
    pa, pb = _pitch(a), _pitch(b)
    return pa is not None and pa == pb


def key_in_text(sheet: str) -> str | None:
    """The key a sheet states itself, in UG markup or plain text; None if it states none.

    A ChordPro ``{key: …}`` directive anywhere, or a note before the first chords:
    "Key: G", "Key of Bb", "Tono: La menor", "Tonalidad: Re". The chords start at a
    line of chords, or at any line with a chord tag ("Intro: [ch]Am[/ch]"), which
    can still state the key itself ("Key: [ch]F#m[/ch]"). Later notes are left
    alone, as they often describe a key change. A letter alone is its major key here,
    as for ``parse_key``.
    """
    found = _stated(sheet)
    return found[0] if found else None


def _stated(sheet: str) -> tuple[str, bool] | None:
    """``key_in_text``'s key, and whether the sheet named it by its letter alone (``_named``)."""
    for raw in sheet.splitlines():
        directive = _DIRECTIVE.fullmatch(raw)
        if directive:
            found = _named(directive.group(1))
            if found:
                return found
    for raw in sheet.splitlines():
        if is_chord_line(raw):
            return None
        line = _CHORD_TAG.sub(lambda m: m.group(1), raw)
        for label in _KEY_LABEL.finditer(line):
            m = (_KEY_HEAD_ENGLISH if label.group("english") else _KEY_HEAD).match(line, label.end())
            if m:
                return _canonical(m)
        if _CHORD_TAG.search(raw):  # the chords have started
            return None
    return None


def chords_in_sheet(markup: str) -> list[str]:
    """The chords of a sheet in UG markup (``[ch]X[/ch]``), in order, with letter names."""
    names = (m.group(1).strip() for line in markup.splitlines() for m in _CHORD_TAG.finditer(tag_forgotten(line)))
    return [normalize_chord(name) for name in names if name]


def estimate_key(chords: Iterable[str | tuple[str, float]]) -> str | None:
    """The key a progression is most likely in, or None (see the module's notes).

    Each item is a chord name, a weight of 1000, or a chord name and how long it sounds, in
    seconds, its weight ``floor(seconds * 1000 + 0.5)`` milliseconds. Names are read as the viewer
    reads them (``parse_chord(name, strict=False)``), a solfège name in letters first ("Lam" is Am);
    those that aren't chords ("N.C.", "x2"), and any of no weight, are skipped.
    """
    from caracole.viewer.keyread import read_flat  # the viewer's music, for the same answer
    from caracole.viewer.theory import parse_chord

    played = []
    names: list[str] = []
    for item in chords:
        name, weight = (item, 1000) if isinstance(item, str) else (item[0], math.floor(item[1] * 1000 + 0.5))
        chord = parse_chord(normalize_chord(name.strip()), strict=False)
        if chord is None or weight <= 0:
            continue
        played.append((chord, weight))
        names.append(name)
    reading = read_flat(played)
    if reading is None or reading.fit < MIN_FIT:
        return None
    tonic, minor = reading.key.tonic, reading.key.mode not in _MAJOR_MODES
    spellings = Counter(c[1] for name in names if (c := _chord(name)) is not None and c[0] == tonic)
    if spellings:  # the chords' own spelling wins
        name = spellings.most_common(1)[0][0]
    else:
        name = (_MINOR_NAMES if minor else _MAJOR_NAMES)[tonic]
    return f"{name} minor" if minor else name


# --- a song's key ------------------------------------------------------------------------


@dataclass(frozen=True)
class SongKey:
    """A song's key ("A minor", "C") and where it came from: one of ``SOURCES``."""

    key: str
    source: str

    def describe(self) -> str:
        """For people: "A minor (from the tab)", "C major (guessed from the chords)"."""
        return f"{key_name(self.key)} ({SOURCES[self.source]})"


def song_key(conn: sqlite3.Connection, library_dir: Path, song: Song) -> SongKey | None:
    """The song's key from the sheets it keeps, and its source (see the module's notes); None
    without a sheet, or when no source gives one: the human sheet's key, else the auto sheet's.

    Sheets are read from the library only as regular files (``library.read_regular``): one
    that can't be read, isn't UTF-8 or isn't JSON gives nothing, and the next source is tried.
    """
    human, auto = sheet_keys(conn, library_dir, song)
    return human or auto


def sheet_keys(conn: sqlite3.Connection, library_dir: Path, song: Song) -> tuple[SongKey | None, SongKey | None]:
    """The key of each sheet the song keeps, as ``song_key`` finds it: (the human sheet's, the
    auto sheet's). Each sheet's viewer takes its own (render.py): the chords the model heard may
    be in another key than the tab, by a transposition or the capo."""
    kept = {f.name: f for f in kept_files(conn, song.id)}
    return _human_key(conn, library_dir, kept), _auto_key(conn, library_dir, kept)


def _human_key(conn: sqlite3.Connection, library_dir: Path, kept: Mapping[str, KeptFile]) -> SongKey | None:
    human = kept.get(HUMAN_SHEET)
    if human is None:
        return None
    raw = get_version(conn, human.version_id).raw
    named = _named_in(raw)
    if named is not None and not named[1]:  # a key with its mode: neither its markup nor its capo is needed
        return SongKey(named[0], "tab")
    doc = kept.get(SHEET_DOC)
    tonality = raw.get("tonality_name")
    identity = _identity(library_dir / doc.path) if doc is not None else None
    name = ("human", human.version_id, doc.version_id if doc is not None else None,
            tonality if isinstance(tonality, str) else None,  # all sheet_key reads of raw
            identity)

    def read() -> tuple[SongKey | None, bool]:
        markup, capo, failed = _markup_read(library_dir, doc, human)
        # kept only where sheet.json, if the sheet keeps one, had an identity and was read whole
        return sheet_key(raw, markup, capo), (doc is None or identity is not None) and not failed

    return _memo(name, read)


def letter_alone(conn: sqlite3.Connection, library_dir: Path, song: Song) -> str | None:
    """The letter the song's human sheet names its key by alone, as ``sheet_key`` finds the tab's word (UG's
    ``tonality_name``, else the key its markup states) and caracole writes a key ("A", "Bb"), which caracole read as
    its major key, whatever the chords, until ``INFO_VERSION`` 2; None for a key named with its mode, or none."""
    kept = {f.name: f for f in kept_files(conn, song.id)}
    human = kept.get(HUMAN_SHEET)
    if human is None:
        return None
    named = _named_in(get_version(conn, human.version_id).raw)
    if named is None:
        markup, _ = _markup(library_dir, kept.get(SHEET_DOC), human)
        named = _stated(markup) if markup is not None else None
    return named[0] if named is not None and named[1] else None


def sheet_key(raw: Mapping[str, Any], markup: str | None, capo: int | None = None) -> SongKey | None:
    """The key of a human sheet from its version's data (``raw``), its ``markup`` and its ``capo``: UG's
    ``tonality_name``, else the key the markup states, else the one its chords suggest. A key named by
    its letter alone is the parallel minor where the chords say so (``_read_bare``). A version kept beside
    the sheet (render.py's ``version-<tab>.html``) takes its own so."""
    named = _named_in(raw)
    if named is None and markup is not None:
        named = _stated(markup)
    if named is not None:
        key, bare = named
        return SongKey(_read_bare(key, markup, capo) if bare else key, "tab")
    if markup is None:
        return None
    estimated = estimate_key(chords_in_sheet(markup))
    return SongKey(estimated, "chords") if estimated is not None else None


def _read_bare(key: str, markup: str | None, capo: int | None) -> str:
    """A key a tab names by its letter alone (``key``, read as major), as ``viewer.theory.bare_key`` reads it with the
    sheet's chords (its ``markup``) and its capo: "A minor" for Hotel California's "A", and for a "C" over chords
    that centre on A minor, C major's relative minor (its tonic spelled as the chords spell it, as an estimate's
    is); ``key`` as it is without chords to tell. The viewer reads a sheet's ``{key}`` so too (``page.viewer_key``),
    so the two agree."""
    if not markup:
        return key
    from caracole.viewer.theory import Key, bare_key, parse_chord  # the viewer's music, for the same answer

    names = chords_in_sheet(markup)
    played = [c for c in (parse_chord(name, strict=False) for name in names) if c is not None]
    pitch = _pitch(key)
    read = bare_key(Key(pitch[0], "ionian"), capo or 0, played) if pitch is not None else None
    if read is None or read.mode != "aeolian":
        return key
    if read.tonic == pitch[0]:
        return f"{key} minor"
    spellings = Counter(chord[1] for name in names if (chord := _chord(name)) is not None and chord[0] == read.tonic)
    return f"{spellings.most_common(1)[0][0] if spellings else _MINOR_NAMES[read.tonic]} minor"


def _auto_key(conn: sqlite3.Connection, library_dir: Path, kept: Mapping[str, KeptFile]) -> SongKey | None:
    auto = kept.get(AUTO_SHEET)
    if auto is None:
        return None
    heard = _tonality(get_version(conn, auto.version_id).raw, "key")
    if heard is not None:
        return SongKey(heard, "audio")

    path = library_dir / auto.path
    identity = _identity(path)

    def read() -> tuple[SongKey | None, bool]:
        try:
            text = _text(path)
        except OSError:  # a file missing or unreadable as it was read: its answer is kept nowhere
            return None, False
        estimated = estimate_key(chords_in_sheet(text)) if text is not None else None
        return (SongKey(estimated, "audio") if estimated is not None else None), identity is not None

    return _memo(("auto", auto.version_id, identity), read)


_memo_lock = threading.Lock()
_memo_kept: dict[tuple, SongKey | None] = {}  # in the order kept, the oldest first


def _identity(path: Path) -> tuple[int, int, int] | None:
    """The identity of the file at ``path`` as a sheet's key is kept by: its inode, size and modification time (in
    ns), of the link itself where it is one (which is never read); None where nothing can be asked of it. Taken
    before the file is read, so that a file replaced meanwhile is read again next time."""
    try:
        st = os.stat(path, follow_symlinks=False)
    except (OSError, ValueError):
        return None
    return st.st_ino, st.st_size, st.st_mtime_ns


def _memo(name: tuple, read: Callable[[], tuple[SongKey | None, bool]]) -> SongKey | None:
    """The key kept under ``name``, everything the key is read from, else ``read``'s, kept (None too) where ``read``
    says it may be: at most ``MEMO_SIZE``, the oldest kept dropped first (a key found here keeps its place, as first
    kept). ``read`` says no for a key read from a file that had no identity when it was asked (``_identity`` None:
    missing at that moment) or couldn't be read whole (an I/O error, a file unreadable): that answer is no function of
    its name, so it is given and kept nowhere, and the next asking reads again. Two threads may read one at once; both
    answers are the same."""
    with _memo_lock:
        if name in _memo_kept:
            return _memo_kept[name]
    found, keep = read()
    if keep:
        with _memo_lock:
            _memo_kept[name] = found
            while len(_memo_kept) > MEMO_SIZE:
                del _memo_kept[next(iter(_memo_kept))]
    return found


def forget_memo() -> None:
    """Drop every sheet's key kept (``_memo``)."""
    with _memo_lock:
        _memo_kept.clear()


def refresh_info_keys(conn: sqlite3.Connection, library_dir: Path) -> int:
    """Rewrite the info.json of every song that keeps files, once per ``INFO_VERSION``; return how
    many are up to date (``write_info`` leaves one that holds the same bytes alone).

    An info.json changes whenever its song's files do, so this only brings those an older
    caracole wrote up to date: their ``key`` was the song's identity key, and they had no
    ``key_source``, or read a tab's letter alone as its major key whatever its chords (version 2 reads
    it with them, version 3 with capo 9 too, version 4 as the relative minor its chords centre on, version 5 through ``viewer.keyread``). Bump ``INFO_VERSION`` when what ``song_key`` gives can change for files that
    haven't (a better estimate, say). An info.json that can't be written is logged and tried
    again next time, which leaves the others, written already, as they are; the pages go on.
    """
    if kv_get_json(conn, INFO_VERSION_KEY) == INFO_VERSION:
        return 0
    written, failed = 0, False
    for song in list_songs(conn):
        if not kept_files(conn, song.id):
            continue
        try:
            write_info(conn, library_dir, song)
        except OSError as e:
            log.warning("%s: can't write info.json: %s", song.display, e)
            failed = True
            continue
        written += 1
    if not failed:
        kv_set_json(conn, INFO_VERSION_KEY, INFO_VERSION)
    return written


def _tonality(raw: Mapping[str, Any], field: str = "tonality_name") -> str | None:
    """The key a version's data gives (UG's ``tonality_name``, often empty), if it is a key."""
    found = _named_in(raw, field)
    return found[0] if found else None


def _named_in(raw: Mapping[str, Any], field: str = "tonality_name") -> tuple[str, bool] | None:
    """``_tonality``'s key, and whether it is a letter alone (``_named``)."""
    value = raw.get(field)
    return _named(value) if isinstance(value, str) else None


def _markup(library_dir: Path, doc: KeptFile | None, sheet: KeptFile) -> tuple[str | None, int | None]:
    """The human sheet's markup and its capo: the ``content`` of the sheet.json kept with it, and the
    capo in its ``meta`` (``sheet_capo``).

    Any synced device can write that file, so whatever it holds gives None at worst
    (``library.read_json``).
    """
    markup, capo, _ = _markup_read(library_dir, doc, sheet)
    return markup, capo


def _markup_read(library_dir: Path, doc: KeptFile | None, sheet: KeptFile) -> tuple[str | None, int | None, bool]:
    """``_markup``'s markup and capo, and whether sheet.json couldn't be read whole: missing as it was read, or an
    I/O error (not a link or another file in its place, which is refused unread, nor bytes that aren't JSON: both are
    what the file is)."""
    if doc is None or doc.version_id != sheet.version_id:
        return None, None, False
    try:
        data = read_json(library_dir / doc.path)
    except NotRegularFile:
        return None, None, False
    except OSError:
        return None, None, True
    except ValueError:
        return None, None, False
    if not isinstance(data, dict):
        return None, None, False
    content = data.get("content")
    return (content if isinstance(content, str) else None), sheet_capo(data.get("meta")), False


def sheet_capo(meta: Any) -> int | None:
    """The capo fret in UG's ``meta`` (sheet.json's, a version's JSON): a whole number, written as a number or a
    string ("2", "2.0"), else no capo, as for 0 and for a fret past a guitar's (``sheet.CAPO_FRETS``). The key is read
    with it, and render.py writes it in the sheet's .cho (``render._capo``), so the two read one capo."""
    from caracole.ug.page import json_int  # a number as UG's JSON writes one
    from caracole.viewer.sheet import CAPO_FRETS

    value = meta.get("capo") if isinstance(meta, Mapping) else None
    fret = None if isinstance(value, bool) else json_int(value)
    return fret if fret is not None and 0 < fret <= CAPO_FRETS else None


def _text(path: Path) -> str | None:
    """A library file as UTF-8 text, never read through a link: None for a link or another file in its place, or bytes
    that aren't UTF-8 (what the file is); a file missing or that can't be read (an I/O error) raises its OSError."""
    try:
        return read_regular(path).decode("utf-8")
    except NotRegularFile:
        return None
    except UnicodeDecodeError:
        return None


# --- helpers -----------------------------------------------------------------------------


def _canonical(m: re.Match[str]) -> tuple[str, bool]:
    """The key a match names, as caracole writes it, and whether it named no mode (a letter alone)."""
    root = m.group("root")
    letter = _SOLFEGE.get(root.lower(), root)
    tonic = letter + _ACCIDENTALS[m.group("acc") or ""]
    word = (m.group("word") or "").lower()
    minor = bool(m.group("m")) or word in ("minor", "menor", "min")
    return (f"{tonic} minor" if minor else tonic), not (m.group("m") or word)


def _pitch(key: str) -> tuple[int, bool] | None:
    """The tonic's pitch class (C is 0) and whether the key is minor."""
    canonical = parse_key(key)
    if canonical is None:
        return None
    tonic = canonical.removesuffix(" minor")
    return (_LETTERS[tonic[0]] + _SHIFT[tonic[1:]]) % 12, tonic != canonical


@functools.lru_cache(maxsize=1024)
def _chord(name: str) -> tuple[int, str, str | None, tuple[tuple[int, float], ...]] | None:
    """A chord's root (pitch class) and its spelling, its triad, and its notes with their weights.

    The triad is "major", "minor", "open" (a power chord or a sus chord, with no
    third) or None (diminished, augmented). A bass note under a slash is left out.
    A "sus" anywhere replaces the third ("A7sus4"); "7M" is a major seventh, as Spanish and
    Portuguese sheets write Cmaj7. Cached, as a sheet repeats a handful of chords: every
    caller shares the answer, so it is all tuples.
    """
    m = _CHORD.fullmatch(normalize_chord(name.strip()))
    if not m or not _QUALITY.fullmatch(m.group(3)):
        return None
    letter, accidental, quality = m.group(1), _ACCIDENTALS[m.group(2)], m.group(3)
    root = (_LETTERS[letter] + _SHIFT[accidental]) % 12
    q = quality.lower()
    triad: str | None
    if q.startswith(("m7b5", "m7-5", "ø")):
        triad, third, fifth = None, 3, 6
    elif "sus2" in q:
        triad, third, fifth = "open", 2, 7
    elif "sus" in q:
        triad, third, fifth = "open", 5, 7
    elif quality.startswith(("maj", "M", "Δ")):
        triad, third, fifth = "major", 4, 7
    elif q.startswith(("min", "m", "-")):
        triad, third, fifth = "minor", 3, 7
    elif q.startswith(_DIMINISHED):
        triad, third, fifth = None, 3, 6
    elif q.startswith(("aug", "+")):
        triad, third, fifth = None, 4, 8
    elif q.startswith("5"):
        triad, third, fifth = "open", None, 7
    else:
        triad, third, fifth = "major", 4, 7
    tones: list[tuple[int, float]] = [(0, 1.0), (fifth, 1.0)]
    if third is not None:
        tones.append((third, 1.0))
    extended = _ADDED.sub("", quality)
    if _MAJOR_SEVENTH.search(extended):
        tones.append((11, 0.5))
    elif q.startswith(_DIMINISHED) and "7" in extended:
        tones.append((9, 0.5))
    elif _EXTENDED.search(extended):
        tones.append((10, 0.5))
    return root, letter + accidental, triad, tuple(tones)
