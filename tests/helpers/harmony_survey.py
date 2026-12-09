"""The harmony survey: the owner's library read from caracole serve, to measure the key readers (and, later, the
harmonic colours) against it before anything is built on them (docs/superpowers/specs/2026-12-08-harmonic-sections.md,
"Measure before building").

A developer tool, never a ``caracole`` command: ``python -m tests.helpers.harmony_survey`` from the repository's root,
in ``nix develop``. It reads, and writes nothing but the report it is asked for (``--json``):

- ``GET /api/offline``, the manifest (offline_routes.py), and of its entries those of a song's unit (``unit``
  ``song/<identity key>``) named ``info.json``, ``sheet.cho`` or ``sheet (auto).cho``, each by its ``url``;
- ``GET /api/peer/unit?id=<unit>`` for a song with an auto sheet: its auto version's ``raw`` gives what was heard
  (``raw["heard"]``, autochords/sheet.py ``heard_record``), None where the sheet kept none.

It then scores a key reader (``READERS``, ``--reader``: "theory" and "keys" the two modules' ``estimate_key``, which
read through ``viewer.keyread`` since it replaced both, over the sheet's chords at once; "read" ``keyread.read_key``
over its sections, as progressions.py reads them) against three gold sets, each apart (``score_keys``):
the keys tabs state (a song whose ``key_source`` is "tab", against its human sheet's chords), the songs with both a
human and an auto sheet (one sheet's reading against the other's), and the owner's own list, a TOML file outside the
library and the repository (``$XDG_CONFIG_HOME/caracole/harmony-gold.toml``, ``read_gold``; none is fine), and says
each number against its target (``TARGETS``)::

    nix develop -c python -m tests.helpers.harmony_survey --reader theory --json .superpowers/harmony/baseline-theory.json

Only GETs, only to loopback (``serve_fetch``: a ``ValueError`` for any other host, a redirect refused, no proxy). A
song whose file answers an error, isn't UTF-8 or JSON, or whose entry names no unit, is skipped and said with why
(``library_songs``' second list); the run goes on.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from caracole.viewer.theory import Chord, Key

Fetch = Callable[[str], bytes]  # a path on caracole serve ("/api/offline") to the bytes a GET of it answers

LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
TIMEOUT = 10  # seconds a request may take
NAMES = {"info.json": "info", "sheet.cho": "human", "sheet (auto).cho": "auto"}


class FetchError(Exception):
    """A GET that answered no file: its HTTP status ("404"), or why ("redirect", a refused connection, a timeout)."""


class _Skip(Exception):
    def __init__(self, path: str, why: str):
        super().__init__(path, why)
        self.path, self.why = path, why


@dataclass(frozen=True)
class SurveySong:
    """A song of the library as the survey reads it: its identity key, its key and where that came from (info.json),
    the provider of its human sheet (info.json's ``sheet.txt``), its human and auto sheets' ChordPro, and what was
    heard of its audio (the auto version's ``raw["heard"]``)."""

    identity: str
    key: str | None
    key_source: str | None
    provider: str | None
    human: str | None
    auto: str | None
    heard: dict | None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        raise FetchError(f"redirect to {newurl}")


def serve_fetch(base: str) -> Fetch:
    """A fetch of caracole serve at ``base`` ("http://127.0.0.1:8737"): a GET of each path, nothing else, with no
    proxy and no redirect followed. A ``ValueError`` for a ``base`` that isn't http(s) on loopback."""
    parts = urllib.parse.urlsplit(base)
    if parts.scheme not in ("http", "https") or parts.hostname not in LOOPBACK:
        raise ValueError(f"the survey reads caracole serve on loopback alone, not {base!r}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    root = base.rstrip("/")

    def fetch(path: str) -> bytes:
        request = urllib.request.Request(root + path, method="GET")
        try:
            with opener.open(request, timeout=TIMEOUT) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            raise FetchError(str(error.code)) from None
        except urllib.error.URLError as error:  # refused, no route: one song's failure skips that song
            raise FetchError(str(error.reason)) from None
        except (TimeoutError, OSError) as error:  # no answer in TIMEOUT, or a connection hung up mid-answer
            raise FetchError(str(error) or type(error).__name__) from None

    return fetch


def _text(fetch: Fetch, path: str) -> str:
    try:
        return fetch(path).decode("utf-8")
    except UnicodeDecodeError:
        raise FetchError("not UTF-8") from None


def _json(fetch: Fetch, path: str) -> object:
    try:
        return json.loads(_text(fetch, path))
    except json.JSONDecodeError:
        raise FetchError("not JSON") from None


def _heard(unit: object) -> dict | None:
    """What was heard, of a unit's first auto version that kept it."""
    versions = unit.get("unit", {}).get("versions") if isinstance(unit, dict) else None
    for version in versions if isinstance(versions, list) else []:
        if not isinstance(version, dict) or version.get("kind") != "auto" or not isinstance(version.get("raw"), str):
            continue
        try:
            raw = json.loads(version["raw"])
        except json.JSONDecodeError:
            continue
        if isinstance(raw, dict) and isinstance(raw.get("heard"), dict):
            return raw["heard"]
    return None


def _provider(info: dict) -> str | None:
    files = info.get("files")
    for entry in files if isinstance(files, list) else []:
        if isinstance(entry, dict) and entry.get("name") == "sheet.txt":
            provider = entry.get("provider")
            return provider if isinstance(provider, str) else None
    return None


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def library_songs(fetch: Fetch) -> tuple[list[SurveySong], list[tuple[str, str]]]:
    """Every song of the library caracole serve lists that has an info.json, in the manifest's order, and what was
    skipped, ``(path, why)``: an entry with no unit, a file that answered an error or isn't UTF-8 (or JSON), a song
    with no info.json."""
    manifest = _json(fetch, "/api/offline")
    entries = manifest.get("files") if isinstance(manifest, dict) else None
    skipped: list[tuple[str, str]] = []
    units: dict[str, dict[str, tuple[str, str]]] = {}  # unit -> {"info"|"human"|"auto": (path, url)}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            continue
        path = entry["path"]
        role = NAMES.get(path.rsplit("/", 1)[-1])
        if role is None:
            continue
        unit, url = entry.get("unit"), entry.get("url")
        if not isinstance(unit, str):
            skipped.append((path, "no unit"))
            continue
        if not unit.startswith("song/"):
            continue
        if not isinstance(url, str):
            skipped.append((path, "no url"))
            continue
        units.setdefault(unit, {}).setdefault(role, (path, url))
    songs = []
    for unit, files in units.items():
        if "info" not in files:
            skipped.append((unit, "no info.json"))
            continue
        read: dict[str, str] = {}
        info: object = None
        heard = None
        try:
            for role in ("info", "human", "auto"):
                if role in files:
                    path, url = files[role]
                    try:
                        read[role] = _text(fetch, url)
                        if role == "info":
                            info = json.loads(read[role])
                    except FetchError as why:
                        raise _Skip(path, str(why)) from None
                    except json.JSONDecodeError:
                        raise _Skip(path, "not JSON") from None
            if "auto" in read:
                at = "/api/peer/unit?" + urllib.parse.urlencode({"id": unit})
                try:
                    heard = _heard(_json(fetch, at))
                except FetchError as why:
                    raise _Skip(at, str(why)) from None
        except _Skip as skip:
            skipped.append((skip.path, skip.why))
            continue
        if not isinstance(info, dict) or not isinstance(info.get("identity_key"), str):
            skipped.append((files["info"][0], "no identity_key"))
            continue
        songs.append(SurveySong(identity=info["identity_key"], key=_str(info.get("key")),
                                key_source=_str(info.get("key_source")), provider=_provider(info),
                                human=read.get("human"), auto=read.get("auto"), heard=heard))
    return songs, skipped


# --- the gold set, its targets and the report ------------------------------------------------------------------

TARGETS = {"tonic": 900, "key": 800, "major_minor": 900, "colour_precision": 800}  # per mille, the owner's to confirm
MAJOR = frozenset({"ionian", "lydian", "mixolydian"})  # the modes read as major; the other four as minor
_GOLD_MEMBERS = frozenset({"identity", "key", "blues", "colours", "not_colours", "sections", "lift"})


@dataclass(frozen=True)
class GoldSong:
    """A song of the owner's list as they hear it: its key (tonic and mode, as it sounds, never a capo's shapes),
    whether it is a blues, the colours it has and has not (ids of colours.COLOURS), its sections' names in order,
    and its lift in semitones."""

    identity: str
    key: Key | None
    blues: bool
    colours: frozenset[str]
    not_colours: frozenset[str]
    sections: tuple[str, ...] | None
    lift: int | None


def _words(name: str, value: object, member: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"{name}: {member} is not a list of texts")
    return tuple(value)


def read_gold(text: str) -> list[GoldSong]:
    """The owner's list (``[[song]]`` tables, the plan's Task 2), each song as a ``GoldSong``; a ``ValueError``
    naming the entry for a member it doesn't know, a value of the wrong type, or a key ``theory.parse_key`` can't
    read."""
    from caracole.viewer.theory import parse_key

    document = tomllib.loads(text)
    unknown = set(document) - {"song"}
    if unknown:
        raise ValueError(f"the gold file: unknown table {sorted(unknown)[0]!r}")
    entries = document.get("song", [])
    if not isinstance(entries, list):
        raise ValueError("the gold file: song is not a list of [[song]] tables")
    gold = []
    for number, entry in enumerate(entries, 1):
        identity = entry.get("identity") if isinstance(entry, dict) else None
        if not isinstance(identity, str) or not identity:
            raise ValueError(f"song {number}: identity missing")
        for member in entry:
            if member not in _GOLD_MEMBERS:
                raise ValueError(f"{identity}: unknown member {member!r}")
        key = None
        if "key" in entry:
            key = parse_key(entry["key"])
            if key is None:
                raise ValueError(f"{identity}: key {entry['key']!r} is no key")
        blues = entry.get("blues", False)
        if not isinstance(blues, bool):
            raise ValueError(f"{identity}: blues is not true or false")
        lift = entry.get("lift")
        if lift is not None and (isinstance(lift, bool) or not isinstance(lift, int)):
            raise ValueError(f"{identity}: lift is not a whole number")
        gold.append(GoldSong(
            identity=identity, key=key, blues=blues,
            colours=frozenset(_words(identity, entry.get("colours", []), "colours")),
            not_colours=frozenset(_words(identity, entry.get("not_colours", []), "not_colours")),
            sections=_words(identity, entry["sections"], "sections") if "sections" in entry else None,
            lift=lift))
    return gold


def sheet_sections(cho: str) -> list[tuple[str, list[Chord]]]:
    """A ChordPro sheet's chords as progressions.py's ``sheet_progressions`` reads them: each section's label and
    its chords in the order played, repeats and all, a chord legend's line and a chord caracole can't read (N.C.)
    left out."""
    from caracole.viewer.sheet import ChordRow, Lyrics, parse_sheet, written
    from caracole.viewer.theory import parse_chord
    from caracole.viewer.voicings import chord_legend

    sheet = parse_sheet(cho)
    sections = []
    for section in sheet.sections:
        played: list[Chord] = []
        for line in section.lines:
            if not isinstance(line, (Lyrics, ChordRow)) or chord_legend(written(line, sheet.chords)):
                continue
            items = [c for c, _ in line.parts] if isinstance(line, Lyrics) else line.items
            played += [c for i in items if isinstance(i, int)
                       and (c := parse_chord(sheet.chords[i], strict=False)) is not None]
        sections.append((section.label or "", played))
    return sections


def _played_names(cho: str) -> list[str]:
    """The sheet's chords as written, in the order played, for keys.py's reader, which reads names."""
    from caracole.viewer.sheet import ChordRow, Lyrics, parse_sheet, written
    from caracole.viewer.voicings import chord_legend

    sheet = parse_sheet(cho)
    names = []
    for section in sheet.sections:
        for line in section.lines:
            if not isinstance(line, (Lyrics, ChordRow)) or chord_legend(written(line, sheet.chords)):
                continue
            items = [c for c, _ in line.parts] if isinstance(line, Lyrics) else line.items
            names += [sheet.chords[i] for i in items if isinstance(i, int)]
    return names


def _theory(cho: str) -> Key | None:
    from caracole.viewer.theory import estimate_key

    return estimate_key([c for _, chords in sheet_sections(cho) for c in chords])


def _keys(cho: str) -> Key | None:
    from caracole.keys import estimate_key
    from caracole.viewer.theory import parse_key

    return parse_key(estimate_key(_played_names(cho)))


def _read(cho: str) -> Key | None:
    from caracole.viewer.keyread import read_key

    reading = read_key([[(c, 1) for c in chords] for _, chords in sheet_sections(cho)])
    return reading.key if reading is not None else None


# "theory" and "keys" read through keyread since it replaced both estimators (flat, as their callers read a
# sheet); "read" reads the sheet's sections as progressions.py does.
READERS: dict[str, Callable[[str], Key | None]] = {"theory": _theory, "keys": _keys, "read": _read}


def _major(key: Key) -> bool:
    return key.mode in MAJOR


def _sounding(cho: str, reading: Key | None) -> Key | None:
    """A sheet's reading at the pitch it sounds: the shapes' key raised by the sheet's capo. An auto sheet's
    chords are at concert pitch with no capo, and the owner's key is the one they hear, so a human sheet is
    compared with either at this pitch; the stated set alone stays at the shapes' (a tab states those)."""
    from caracole.viewer.sheet import parse_sheet

    capo = parse_sheet(cho).capo or 0
    return None if reading is None else Key((reading.tonic + capo) % 12, reading.mode)


def _stated(song: SurveySong) -> Key | None:
    """The key a tab states for the song, as its sheet's viewer reads it: the shapes' key (page.py ``viewer_key``)."""
    from caracole.viewer.page import viewer_key

    assert song.human is not None
    return viewer_key(song.human, song.key, "tab")


class _Tally:
    """One gold set's counts: tonic, major/minor and key right, of ``n``, and the songs whose key was missed."""

    def __init__(self) -> None:
        self.n = self.tonic = self.major_minor = self.key = 0
        self.misses: list[str] = []

    def add(self, identity: str, truth: Key, reading: Key | None, *, mode: bool) -> None:
        """A song whose key is ``truth`` read as ``reading``; its key right when tonic and major/minor are, and its
        mode too where ``mode``."""
        self.n += 1
        tonic = reading is not None and reading.tonic == truth.tonic
        major_minor = reading is not None and _major(reading) == _major(truth)
        key = tonic and (reading == truth if mode else major_minor)
        self.tonic += tonic
        self.major_minor += major_minor
        self.key += key
        if not key:
            self.misses.append(identity)

    def report(self) -> dict:
        def per_mille(count: int) -> int | None:
            return 1000 * count // self.n if self.n else None

        return {"n": self.n, "tonic": per_mille(self.tonic), "major_minor": per_mille(self.major_minor),
                "key": per_mille(self.key), "misses": self.misses}


def score_keys(songs: Sequence[SurveySong], gold: Sequence[GoldSong], reader: str) -> dict:
    """The reader ``READERS[reader]`` scored against three gold sets apart, each ``{"n", "tonic", "major_minor",
    "key", "misses"}``, in per mille (floored; None of none):

    - ``stated``: a song whose key a tab states (``key_source`` "tab") and that has a human sheet, the stated key
      against the reading of that sheet; tabs state major or minor, so its key is right with tonic and major/minor;
    - ``pairs``: a song with a human and an auto sheet, the reading of one against the other's, the mode too;
    - ``owner``: the owner's list, each song's key against the reading of its human sheet, else its auto one, the
      mode too (a song the library doesn't hold, or with no key, isn't counted).

    Pairs and the owner's list compare keys as they sound (``_sounding``: a human sheet's reading raised by its
    capo), the stated set the shapes' key a tab states.

    Major/minor reads ionian, lydian and mixolydian as major and the other modes as minor. A song read as no key is
    a miss."""
    read = READERS[reader]
    stated, pairs, owner = _Tally(), _Tally(), _Tally()
    by_identity = {song.identity: song for song in songs}
    for song in songs:
        if song.key_source == "tab" and song.human is not None and (truth := _stated(song)) is not None:
            stated.add(song.identity, truth, read(song.human), mode=False)
        if song.human is not None and song.auto is not None:
            human = _sounding(song.human, read(song.human))
            if human is None:
                pairs.n += 1
                pairs.misses.append(song.identity)
            else:
                pairs.add(song.identity, human, _sounding(song.auto, read(song.auto)), mode=True)
    for entry in gold:
        song = by_identity.get(entry.identity)
        sheet = song and (song.human or song.auto)
        if entry.key is not None and sheet:
            owner.add(entry.identity, entry.key, _sounding(sheet, read(sheet)), mode=True)
    return {"stated": stated.report(), "pairs": pairs.report(), "owner": owner.report()}


def song_colours(song: SurveySong) -> tuple[dict, list[list[str]]] | None:
    """The record of the song's primary sheet (its human one, else its auto one), as render writes it
    (``progressions.sheet_progressions``), and each of its sections' colours (``colours.colours_of``) in the key
    the record numbers it in; None for a song with no sheet, or none with a chord."""
    from caracole.progressions import sheet_progressions
    from caracole.viewer.colours import colours_of
    from caracole.viewer.theory import parse_key

    cho, auto = (song.human, False) if song.human else (song.auto, True)
    if not cho:
        return None
    record = sheet_progressions(cho, song.key, song.key_source, song.provider)
    key = parse_key(record["key"]) if record is not None else None
    if record is None or key is None:
        return None
    found = colours_of(record["sections"], key, uncertain=bool(record.get("uncertain")), auto=auto,
                       ireal=song.provider == "ireal")
    return record, found


def _found(song: SurveySong) -> set[str] | None:
    read = song_colours(song)
    return None if read is None else {c.split("/")[0] for section in read[1] for c in section}


def colour_shares(songs: Sequence[SurveySong], today: str | None = None) -> dict:
    """The dry run of the colours: ``{"measured": "YYYY-MM-DD", "songs": N, "counts": {colour: songs}}``, N the
    songs with a record (a sheet with a chord), each song counted once per colour (its base id: "flat-seven" for
    either sub-label) found in any of its sections, the colours in alphabetical order."""
    import datetime

    counts: dict[str, int] = {}
    n = 0
    for song in songs:
        found = _found(song)
        if found is None:
            continue
        n += 1
        for colour in found:
            counts[colour] = counts.get(colour, 0) + 1
    return {"measured": today or datetime.date.today().isoformat(), "songs": n,
            "counts": dict(sorted(counts.items()))}


def score_colours(songs: Sequence[SurveySong], gold: Sequence[GoldSong]) -> dict:
    """The colours found against the owner's list, per colour any entry names (``colours`` or ``not_colours``):
    ``{"precision", "recall", "n"}`` in per mille (floored; None of none), ``n`` the entries naming it. A colour
    found where the owner hears it is right, where they say it isn't wrong; one they hear and isn't found a miss.
    A sub-label the owner writes ("flat-seven/mixolydian") is scored as its base id, as the colours found are. A song
    the library doesn't hold, or with no record, isn't counted."""
    by_identity = {song.identity: song for song in songs}
    tally: dict[str, list[int]] = {}  # colour -> [right, wrong, missed, n]
    for entry in gold:
        song = by_identity.get(entry.identity)
        found = _found(song) if song is not None else None
        if found is None:
            continue
        heard = {c.split("/")[0] for c in entry.colours}
        for colour in sorted(heard | {c.split("/")[0] for c in entry.not_colours}):
            counts = tally.setdefault(colour, [0, 0, 0, 0])
            counts[3] += 1
            if colour in heard:
                counts[0 if colour in found else 2] += 1
            elif colour in found:
                counts[1] += 1

    def per_mille(part: int, whole: int) -> int | None:
        return 1000 * part // whole if whole else None

    return {colour: {"precision": per_mille(right, right + wrong), "recall": per_mille(right, right + missed), "n": n}
            for colour, (right, wrong, missed, n) in sorted(tally.items())}


_SETS = (("stated", "keys tabs state"), ("pairs", "human and auto sheets of one song"), ("owner", "owner's list"))


def _lines(report: dict) -> list[str]:
    lines = []
    for name, words in _SETS:
        found = report[name]
        lines.append(f"{words}, {found['n']} song{'' if found['n'] == 1 else 's'}")
        if not found["n"]:
            continue
        for measure in ("tonic", "major_minor", "key"):
            value, target = found[measure], TARGETS[measure]
            lines.append(f"  {measure} {value}‰ (target {target}‰): {'met' if value >= target else 'below'}")
        if found["misses"]:
            lines.append(f"  missed: {', '.join(found['misses'])}")
    return lines


def _default_gold() -> Path:
    config = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(config) / "caracole" / "harmony-gold.toml"


def main(argv: list[str]) -> int:
    """The survey: read the library from caracole serve, score ``--reader`` against the gold sets, print the report
    (and write it as JSON to ``--json``)."""
    parser = argparse.ArgumentParser(prog="python -m tests.helpers.harmony_survey", description=__doc__.split("\n")[0])
    parser.add_argument("--serve", default="http://127.0.0.1:8737", help="caracole serve's address, on loopback")
    parser.add_argument("--gold", type=Path, default=None, help="the owner's list (default: $XDG_CONFIG_HOME/caracole/harmony-gold.toml; none is fine)")
    parser.add_argument("--reader", choices=sorted(READERS), default="theory", help="the key reader scored")
    parser.add_argument("--json", type=Path, default=None, help="write the report here too")
    parser.add_argument("--write-shares", type=Path, default=None,
                        help="write the colours' dry run here (src/caracole/viewer/colour_shares.json), "
                             "keeping its struck colours")
    args = parser.parse_args(argv)
    gold_path = args.gold or _default_gold()
    gold = read_gold(gold_path.read_text("utf-8")) if gold_path.is_file() else []
    songs, skipped = library_songs(serve_fetch(args.serve))
    report = score_keys(songs, gold, args.reader) | {"colours": score_colours(songs, gold)}
    print(f"reader {args.reader}: {len(songs)} songs read from {args.serve}, {len(skipped)} skipped; "
          f"gold file {gold_path if gold_path.is_file() else 'none'}")
    for path, why in skipped:
        print(f"  skipped {path}: {why}")
    print("\n".join(_lines(report)))
    for colour, found in report["colours"].items():
        print(f"  colour {colour}: precision {found['precision']}‰, recall {found['recall']}‰ of {found['n']} "
              f"(target {TARGETS['colour_precision']}‰)")
    if args.write_shares is not None:
        shares = colour_shares(songs)
        struck: object = {}
        if args.write_shares.is_file():
            struck = json.loads(args.write_shares.read_text("utf-8")).get("struck", {})
        shares["struck"] = struck if isinstance(struck, dict) else {}
        args.write_shares.write_text(json.dumps(shares, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(f"colours of {shares['songs']} songs with a sheet, written to {args.write_shares}:")
        for colour, count in sorted(shares["counts"].items(), key=lambda c: (-c[1], c[0])):
            print(f"  {colour} {count} songs, {1000 * count // shares['songs']}‰")
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        document = {"reader": args.reader, "serve": args.serve, "songs": len(songs),
                    "skipped": [list(s) for s in skipped], "gold": len(gold), "targets": TARGETS, **report}
        args.json.write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
