"""The text a sheet's PDF is made from: its .cho (``chordpro.to_chordpro``), made for paper.

sheet.cho stays as written, the viewer's input; render.py hands chordpro this text instead, in the
private copy it renders (``render._render_into``). It is the .cho with:

- the tab's notes before its first section left out: the viewer's preamble
  (``sheet.split_preamble``), the lines it folds away; a tab block after them stays;
- the shapes the sheet gives its chords as ``{define}``s, so the PDF's chord diagrams are the
  viewer's: for each chord the song plays that the sheet gives a shape for (its chord legend,
  wherever it is, or a ``{define}``), the first shape its viewer shows for it (``page.shapes_of``),
  under the name the song writes it by. The sheet's own ``{define}``s that the viewer reads go:
  chordpro draws a chord's last one. A version's text (``apply_version``: ``defined``) defines each chord
  in the shape its viewer shows, or the one chosen, and each of those is drawn as it is: a slash chord's
  too, whose shape may be its chord's alone, with the bass to add (``voicings.plays`` would leave it out
  of a sheet's own);
- ``{subtitle}`` under the title: the artist, the viewer's key line (``page.key_line_text``), a
  capo the notes name for a sheet with no capo of its own, where its chords are played where the
  sheet writes them (``notes_capo``: a version that moves them or the capo plays them elsewhere), and
  a tuning they name ("half step down", "Drop D") or give after a "Tuning:" label
  (``sheet.split_preamble``), so a song in another tuning never prints as if in standard tuning, and
  one in standard tuning never as if in another;
- its section names in capitals;
- ``{columns: N}`` after its header;
- with ``names`` (a version's ``nm``, the viewer's Chord names), each chord's Roman numeral in the key
  of its shapes (``viewer.harmony.numeral``, each read with the chord it goes to), by a ``{define}``
  ``"both"`` names each chord and its numeral ("D · V/V") by a ``{define}`` of the viewer's shape for
  it, which chordpro displays so (``display``) over the words and its diagram, a chord that plays two
  roles named twice (``D``, ``D~1``); ``"numerals"`` writes the numerals in the chords' place, each a
  chord defined with no shape (``{define: V/V}``), in the chords' style, and draws no diagrams
  (``{diagrams: off}``): a chart that works in any key. A chord theory.py can't
  read (N.C.) stays as written. Either says the key the numerals are read in under the title
  ("numerals in C major") and ends with a legend of the symbols the song uses (``harmony.glossary``).
  A sheet with no key has no numerals;
- in two columns, a ``{column_break}`` where the two end level, when the two columns of its first
  page hold the song (``_column_break``): chordpro fills one column, then the next, so the second
  column of a song a little longer than one held a single line now and then. Where that is comes
  from how tall chordpro prints each line in caracole's style (``layout``, ``line_heights``,
  ``column_height``, read from STYLE_FILE's sizes and spacings and pinned to the real chordpro's
  pages by test_render.py), in the PDF's fonts: a line wraps where its letters fill the column, by
  Helvetica's widths in the built-in fonts, by the font files' own in ``pdf_fonts``'s (pdf_fonts.py,
  ``fonts``). With ``names``, the legend is part of the song it levels, each chord as
  wide as the name chordpro displays for it ("D · V/V"), and a numerals chart has no diagrams' rows.

**On another instrument** than the guitar (``instrument``: a version's, ``version.played_on``), the text is
a version's (``apply_version``: its chords named, and defined, as the viewer shows them there), and:

- a ukulele (high G, low G, baritone) draws its four strings: the text starts with a song config of its own,
  ``##config: json`` and its lines (``instrument_config``), which chordpro 6.050.7 reads before the song's first
  line, naming the instrument and its ``tuning``, so each ``{define}`` gives four frets;
- the piano draws a keyboard (the config's ``instrument.type`` "keyboard", ``pdf.kbdiagrams`` set to
  ``KEYBOARD``): each chord's ``{define: C keys …}`` is its first position, the bass and the right hand, as the
  viewer shows it (``version.define_keys``);
- the harmonica draws none (``{diagrams: off}``): the song starts with the harps for it (``harp.header_line``,
  "Harmonica: C harp (2nd position) · G harp (1st)") and, under the first one's name, a line per chord with its
  holes there ("G7: draw 2–5", ``harp.play``);
- the flute and the recorder draw none: the song starts with the key's scale ("G major scale: G A B C D E F#
  G", ``winds.scale_notes``); a whistle the same, after the keys it plays well in, counted from its key
  (``variant``, the default's for None: "Plays well in C, F, Dm, Am", ``instruments.easy_names``);
- the handpan draws none: the song starts with its pan's notes, then a line a chord, every note of the pan it
  lights and the tones it lacks ("Handpan D Kurd 10: D3 · A3 Bb3 C4 D4 E4 F4 G4 A4 C5", "E7: D3 D4 E4 · no G#, B",
  ``handpan.pdf_lines``), its one pan whatever variant is asked.

Its subtitle names the instrument, and a whistle's key ("The Placeholders · Piano · Key A", "Tin whistle in C":
``instruments.named``), the harmonica's own line aside, and the
key line is the version's there: one with no capo says the key it sounds in. Without ``diagrams`` (a songbook's
PDF draws the diagrams of one number of strings: songbook.py), a fretted instrument's shapes are a line of frets
in place of its diagrams ("Ukulele: C 0003 · Am 2000"). ``column_height`` reads the song's config for the rows of
diagrams it draws: a keyboard's, or a ukulele's more to a row, and only the chords the text defines, as chordpro
then knows no other.

Each PDF's record (render.py) keeps the SHA-256 of this text, so a PDF is made again whenever it
would print otherwise (a key heard anew, a newer viewer's theory or shapes), and ``PDF_TEXT_VERSION``:
bump it to make every PDF again even so.
"""

from __future__ import annotations

import bisect
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from caracole.autochords.merge import AUTO_MARKER
from caracole.chordpro import directive_text
from caracole.pdf_fonts import PdfFonts, metrics
from caracole.progressions import key_words
from caracole.viewer import harmony, instruments
from caracole.viewer.instruments import GUITAR, Instrument
from caracole.viewer.page import key_line_text, shapes_of
from caracole.viewer.sheet import COMMENTS, Preamble, directive, parse_sheet, split_preamble
from caracole.viewer.theory import Chord, Key, parse_chord, spelling
from caracole.viewer.voicings import Position, frets_from_nut, load_voicings, parse_define, shape_key, voicing_keys

PDF_TEXT_VERSION = 2  # 2: two columns that end level

# How the PDFs look (a ChordPro config; render.py says what it holds): its page's sizes and spacings
# are what ``layout`` reads.
STYLE_FILE = Path(__file__).with_name("chordpro-style.json")

# The directives of a sheet's header, as to_chordpro writes them (with an auto sheet's notice).
_HEADER = frozenset({"title", "t", "subtitle", "st", "artist", "key", "capo"})

# What a PDF names its chords by, as a version's ``nm`` says it: the chords alone (the default), the chords and
# their numerals, or the numerals alone.
NAMES = ("chords", "both", "numerals")
_CHORD = re.compile(r"\[([^\]*][^\]]*)\]")  # a chord on a line of the song; [*…] is an annotation
_NAMEABLE = re.compile(r"[^\s{}\[\]\"~]+")  # a chord name a {define} can carry, and display

# How a piano's chord is drawn (chordpro's pdf.kbdiagrams, in a keyboard song's config): above the song as the
# guitar's are, three octaves from a C (the bass and the right hand: version.define_keys), its keys pressed in the
# chords' colour.
KEYBOARD = {"show": "top", "width": 4, "height": 20, "keys": 21, "base": "C", "linewidth": 0.1,
            "pressed": "#b4441e", "hspace": 3.95, "vspace": 0.3}
_CONFIG_LINE = "##config: json"  # the first line of a song config chordpro reads in the song (Song.pm, 6.050.7)
_NOTES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def pdf_text(cho: str, *, key: Key | None, capo: int | None, columns: int = 2, names: str = "chords",
             notes_capo: bool = True, defined: bool = False, fonts: PdfFonts | None = None,
             instrument: Instrument = GUITAR, variant: str | None = None, diagrams: bool = True) -> str:
    """The text of the PDF of the .cho ``cho`` (see the module's docstring). ``key`` is the key of
    its shapes and ``capo`` its capo, None for none, as the viewer reads them (``page.viewer_key``);
    ``columns`` the song's columns, one for none; ``names``, one of ``NAMES``; ``notes_capo``, whether a
    capo the notes name is the one the chords are played at: not in a version of the sheet that moves
    them or the capo (``render._version_text``); ``defined``, whether ``cho``'s ``{define}``s are the
    shapes its viewer shows, a version's (``apply_version``), each drawn as it is; ``fonts``, the PDF fonts
    it is printed in (``pdf_fonts``), None for ChordPro's built-in ones; ``instrument``, the one it is played on
    (a version's, as ``cho`` is: the module's docstring), ``variant`` the variant of it played (a whistle's key: None
    for its default), and ``diagrams``, whether its fretted shapes are drawn (else written as frets)."""
    if names not in NAMES:
        raise ValueError(f"names: {names!r} is none of {', '.join(NAMES)}")
    drawn = diagrams and instrument.kind in ("strings", "keys")
    lines = cho.splitlines()
    its_defines: dict[str, str] = {}  # another instrument's {define}s, by chord: its frets, or its keys
    if instrument is not GUITAR:
        lines, its_defines = _pull_defines(lines)
    pre = split_preamble(lines)
    head = 0
    while head < len(lines) and _in_header(lines[head]):
        head += 1
    body = _song(lines[max(head, pre.end):])
    numbered = key if names != "chords" else None
    sheet = parse_sheet(cho)
    shapes = shapes_of(sheet)
    if defined:
        shapes |= _defined(sheet.defines)
    if numbered is not None:
        body, shown, played = _numbered(body, numbered, names, shapes)
    out = instrument_config(instrument) if drawn and instrument is not GUITAR else []
    out += lines[:head]
    named = "" if instrument is GUITAR or instrument.kind == "harmonica" else instruments.named(instrument, variant)
    if subtitle := _subtitle(lines[:head], key, capo, pre, numbered, notes_capo=notes_capo, instrument=named):
        out.append(f"{{subtitle: {directive_text(subtitle)}}}")
    # A directive among the notes stays (a {define} the viewer can't read, say)
    out += [line for line in lines[head:pre.end] if (found := directive(line)) and not _read_define(found)]
    song_chords = parse_sheet("\n".join(body)).chords
    if numbered is None and drawn and instrument is not GUITAR:
        out += [f"{{define: {name} {how}}}" for name, how in its_defines.items()]
    elif numbered is None and drawn:
        out += _defines(shapes, song_chords)
    elif numbered is not None:
        out += shown
    if (numbered is not None and names == "numerals") or not drawn:
        out.append("{diagrams: off}")
    if columns > 1:
        out.append(f"{{columns: {columns}}}")
    out += _instrument_lines(instrument, key, song_chords, shapes, drawn, its_defines, variant)
    out += body
    if numbered is not None:
        out += _legend(played, numbered)
    if columns == 2 and (at := _column_break(out, fonts)) is not None:
        out.insert(at, "{column_break}")
    return "\n".join(out) + "\n"


def _in_header(line: str) -> bool:
    found = directive(line)
    return found is not None and (found[0] in _HEADER or (found[0] in COMMENTS and found[1] == AUTO_MARKER))


def _subtitle(header: list[str], key: Key | None, capo: int | None, pre: Preamble,
              numbered: Key | None = None, *, notes_capo: bool = True, instrument: str = "") -> str:
    """The line under the title: the artist, the instrument (``instrument``: its name, "" for the guitar), the
    key line, the key the numerals are read in, the notes' capo (for a sheet with no capo, where the chords are
    played where it writes them: ``notes_capo``) and their tuning (the guitar's, which no other instrument has)."""
    artist = next((found[1] for line in header if (found := directive(line)) and found[0] == "artist"), "")
    read = f"numerals in {key_words(numbered)}" if numbered is not None else ""
    tuning = "" if instrument else pre.tuning
    parts = (artist, instrument, key_line_text(key, capo), read, "" if capo or not notes_capo else pre.capo_note,
             tuning)
    return " · ".join(part for part in parts if part)


# --- on another instrument ------------------------------------------------------------------------


def instrument_config(instrument: Instrument) -> list[str]:
    """The song config that has chordpro draw ``instrument``'s diagrams, as the first lines of a song's text
    (``##config: json``, then its JSON after "# "): a fretted instrument's ``tuning`` (its strings in the order a
    box draws them, as chordpro names notes: "G4"), the piano's keyboard (``KEYBOARD``)."""
    config: dict[str, Any] = {"instrument": {"type": instrument.id, "description": instrument.name}}
    if instrument.kind == "keys":
        config = {"instrument": {"type": "keyboard", "description": instrument.name},
                  "pdf": {"kbdiagrams": KEYBOARD}}
    else:
        config["tuning"] = [f"{_NOTES[n % 12]}{n // 12 - 1}" for n in instrument.tuning]
    return [_CONFIG_LINE, "# " + json.dumps(config, ensure_ascii=False)]


def song_config(lines: list[str]) -> dict[str, Any]:
    """The song config a text starts with (``instrument_config``), as chordpro reads it: the lines after
    ``##config: json`` that start with "# ", up to the first that doesn't; {} for none, or one that isn't JSON."""
    if not lines or lines[0].strip() != _CONFIG_LINE:
        return {}
    taken = []
    for line in lines[1:]:
        if not line.startswith("# "):
            break
        taken.append(line[2:])
    text = "\n".join(taken)
    try:
        found = json.loads(text)
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _pull_defines(lines: list[str]) -> tuple[list[str], dict[str, str]]:
    """``lines`` without the ``{define}``s of a version on another instrument than the guitar (``apply_version``:
    a ukulele's frets, the piano's keys), and those, by chord: what follows its name ("base-fret 1 frets 0 2 3 2
    fingers 0 1 3 2", "keys 0 12 16 19")."""
    kept, defines = [], {}
    for line in lines:
        found = _directive(line)
        parts = found[1].split(None, 1) if found is not None and found[0] == "define" else []
        if len(parts) == 2 and _INSTRUMENT_DEFINE.match(parts[1]):
            defines.setdefault(parts[0], parts[1])
            continue
        kept.append(line)
    return kept, defines


_INSTRUMENT_DEFINE = re.compile(r"(?:base-fret \d+ frets |keys )")
_FRETS = re.compile(r"base-fret (\d+) frets ((?:\S+ )+?)fingers")


def _instrument_lines(instrument: Instrument, key: Key | None, chords: list[str],
                      shapes: dict[str, dict[str, Any]], drawn: bool,
                      its_defines: dict[str, str] | None = None, variant: str | None = None) -> list[str]:
    """What the song starts with on ``instrument`` (the module's docstring): the harps and each chord's holes,
    the key's scale (after the keys a whistle in its key ``variant`` plays well in), or a fretted instrument's
    shapes as frets where they aren't ``drawn``; each followed by an empty line. ``chords`` are the song's, as it names them, ``shapes`` the ones the guitar's sheet gives them
    (``_defined``), ``its_defines`` another instrument's (``_pull_defines``)."""
    from caracole.viewer import handpan, harp, winds

    readable = {name: chord for name in dict.fromkeys(chords) if (chord := parse_chord(name, strict=False))}
    if instrument.kind == "pan":  # its one pan, whatever variant is asked
        return handpan.pdf_lines(handpan.PANS[instrument.layout], key, readable)
    if instrument.kind == "harmonica" and key is not None:
        names = spelling(key)
        best = harp.choices(key, list(readable.values()))[0]
        return [harp.header_line(key, list(readable.values())),
                f"{{comment: {directive_text(f'On the {best.name} harp'.upper())}}}",
                *(f"{name}: {harp.play(chord, best.harp).text(names)}" for name, chord in readable.items()), ""]
    if instrument.kind == "wind" and key is not None:
        names = spelling(key)
        scale = " ".join(names[n % 12] for n in winds.scale_notes(key))
        well = [f"Plays well in {', '.join(instruments.easy_names(instrument, variant))}"] if instrument.variants else []
        return [*well, f"{key_words(key)} scale: {scale}", ""]
    if instrument.kind == "strings" and not drawn:
        written = []
        for name, chord in readable.items():
            if instrument is GUITAR:
                shape = _shape(chord, shapes)
                frets = frets_from_nut(shape) if shape is not None else None
            else:
                found = _FRETS.match((its_defines or {}).get(name, ""))
                frets = None if found is None else frets_from_nut(
                    ["".join(found.group(2).split()), "", int(found.group(1)), []])
            if frets is not None:
                sep = "" if all(f is None or f < 10 for f in frets) else "-"
                written.append(f"{name} {sep.join('x' if f is None else str(f) for f in frets)}")
        return [f"{instrument.name}: " + " · ".join(written), ""] if written else []
    return []


def _numbered(body: list[str], key: Key, names: str,
              shapes: dict[str, dict[str, Any]]) -> tuple[list[str], list[str], list[Chord]]:
    """The song's lines with its numerals (``names``: "both" or "numerals"), the ``{define}``s that display
    them beside the chords, in the viewer's shapes ("both"), and the chords it plays, in order, for the
    legend. Each chord is read with the chord it goes to, the next on another root (D D7 G: both D chords
    go to G). With both, a chord that plays two roles is two chords for chordpro (``D``, ``D~1``); with
    the numerals alone, each is its numeral, a chord defined with no shape (``{define: V/V}``: a
    ``display`` must start with a note's letter, and a chord chordpro doesn't know prints in the
    annotations' faint style). One theory.py can't read (N.C.) stays as written."""
    found: list[tuple[int, re.Match[str], Chord | None]] = []
    tab = False
    for n, line in enumerate(body):
        d = directive(line)
        if tab:  # a tab's lines are as written
            tab = not (d is not None and d[0] in ("end_of_tab", "eot"))
            continue
        if d is not None:
            tab = d[0] in ("start_of_tab", "sot")
            continue
        found += [(n, m, parse_chord(m.group(1).strip(), strict=False)) for m in _CHORD.finditer(line)]
    played = [c for _, _, c in found if c is not None]
    after: list[Chord | None] = []
    upcoming: Chord | None = None
    for chord in reversed(played):
        after.append(after[-1] if upcoming is not None and upcoming.root == chord.root else upcoming)
        upcoming = chord
    goes = iter(after[::-1])
    texts: dict[tuple[int, int], str] = {}
    roles: dict[str, dict[str, str]] = {}  # a chord's name -> its numeral -> what the song calls it there
    defines: list[str] = []
    for n, m, chord in found:
        name = m.group(1).strip()
        numeral = None if chord is None else harmony.numeral(chord, key, next(goes)).text
        if numeral is not None and names == "numerals":
            texts[(n, m.start())] = f"[{numeral}]"
            if f"{{define: {numeral}}}" not in defines:  # a chord of no shape, which chordpro prints as a chord
                defines.append(f"{{define: {numeral}}}")
            continue
        if numeral is None or not _NAMEABLE.fullmatch(name):
            texts[(n, m.start())] = m.group(0)  # as written
            continue
        named = roles.setdefault(name, {})
        if numeral not in named:
            named[numeral] = name if not named else f"{name}~{len(named)}"
            defines.append(_display(named[numeral], f"{name} · {numeral}", _shape(chord, shapes)))
        texts[(n, m.start())] = f"[{named[numeral]}]"
    out = list(body)
    for n in sorted({n for n, _ in texts}):
        out[n] = _CHORD.sub(lambda m, n=n: texts[(n, m.start())], body[n])
    return out, defines, played


def _shape(chord: Chord, shapes: dict[str, dict[str, Any]]) -> Position | None:
    """The shape the viewer shows first for ``chord``: the sheet's own for that very chord, else
    chords-db's for its slash chord, else for its quality (viewer.js ``shapesOf``)."""
    entry = shapes.get(shape_key(chord))
    if entry is not None and entry["list"]:
        return entry["list"][0]
    data = load_voicings()
    fingering, _, slash = voicing_keys(chord)
    for filed in (slash, fingering):
        if filed is not None and filed in data and data[filed][chord.root]:
            return data[filed][chord.root][0]
    return None


def _display(name: str, display: str, shape: Position | None) -> str:
    """A ``{define}`` of the chord ``name``, in ``shape`` when it has one, that chordpro shows as ``display``."""
    if shape is None:
        return f'{{define: {name} display "{display}"}}'
    frets, fingers, base, _ = shape
    return (f"{{define: {name} base-fret {base} frets {' '.join(frets)} fingers {' '.join(fingers)} "
            f'display "{display}"}}')


def _legend(played: list[Chord], key: Key) -> list[str]:
    """The legend after the song: each symbol its numerals use, what it means, and the song's first chord
    that shows it (``harmony.glossary``)."""
    rows = harmony.glossary(played, key)
    if not rows:
        return []
    heading = f"THE NUMERALS, IN {key_words(key).upper()}"
    return ["", f"{{comment: {directive_text(heading)}}}", *(f"{symbol}: {meaning} ({example})"
                                                             for symbol, meaning, example in rows)]


def _defines(shapes: dict[str, dict[str, Any]], names: list[str]) -> list[str]:
    """A ``{define}`` for each chord the song plays (``names``, as it writes them) that the sheet gives
    a shape for: the first one its viewer shows (``shapes``, ``page.shapes_of``), fingers and all."""
    out = []
    for name in names:
        chord = parse_chord(name, strict=False)  # as the viewer reads the song's chords
        entry = shapes.get(shape_key(chord)) if chord is not None else None
        if entry is not None and entry["mine"]:
            frets, fingers, base, _ = entry["list"][0]
            out.append(f"{{define: {name} base-fret {base} frets {' '.join(frets)} fingers {' '.join(fingers)}}}")
    return out


def _defined(defines: list[str]) -> dict[str, dict[str, Any]]:
    """The shape each ``{define}`` (``defines``, their values) gives its chord, as it is, filed as ``page.shapes_of``
    files the shapes the viewer shows: a version's, each the one its viewer shows for that chord (``apply_version``),
    a slash chord in its chord's shape too."""
    out: dict[str, dict[str, Any]] = {}
    for value in defines:
        if (found := parse_define(value)) is not None:
            chord, position = found
            out.setdefault(shape_key(chord), {"mine": 1, "list": [position]})
    return out


def _read_define(found: tuple[str, str]) -> bool:
    """Whether a directive is a ``{define}`` whose shape the viewer reads (``voicings.parse_define``)."""
    return found[0] == "define" and parse_define(found[1]) is not None


def _song(lines: list[str]) -> list[str]:
    """The song's lines for the PDF: its section names in capitals, its own ``{define}``s that the
    viewer reads left out, and a tab's lines as they are."""
    out, tab = [], False
    for line in lines:
        found = directive(line)
        if tab:
            tab = not (found is not None and found[0] in ("end_of_tab", "eot"))
        elif found is not None and found[0] in ("start_of_tab", "sot"):
            tab = True
        elif found is not None and _read_define(found):
            continue
        elif found is not None and found[0] in COMMENTS and found[1]:
            line = f"{{{found[0]}: {directive_text(found[1].upper())}}}"
        out.append(line)
    return out


# --- two columns that end level ----------------------------------------------------------------

# The share of a column each part of a song may fill, by the estimate, to be sure chordpro's column
# holds it (else the second part would start the next page): the estimate is exact for the PDF's fonts
# (test_render.py), but a songbook with a Chinese song prints its other songs in the CJK font too,
# whose Latin letters are wider, and wrap sooner.
_FILL = 0.85
# What may move to the second column: a section, else a stanza.
_SECTION_STARTS = frozenset({*COMMENTS, "start_of_chorus", "soc"})
_FLOW = frozenset({"column_break", "colb", "new_page", "np", "new_physical_page", "npp", "columns", "col"})


def _column_break(lines: list[str], fonts: PdfFonts | None = None) -> int | None:
    """Where a ``{column_break}`` levels the two columns of the song ``lines`` (the PDF's text, its
    ``{columns: 2}`` in it, printed in ``fonts``), or None to leave chordpro's flow, which fills the first
    column and puts the rest in the second: a single line, now and then. Only a song whose first page's two
    columns hold it gets one, and only before a section (between two stanzas in a song without any heading),
    never inside one or a tab: there, the one that leaves the taller column shortest. A song one column holds
    stays in one, a longer one than two hold keeps chordpro's flow, and so does a song that sets its
    own columns or pages."""
    if sum(1 for line in lines if (found := _directive(line)) and found[0] in _FLOW) > 1:
        return None
    shape = layout(fonts)
    heights = line_heights(lines, shape)
    column, total = column_height(lines, shape), sum(heights)
    if total <= column:
        return None
    room = column * _FILL
    best: tuple[float, int] | None = None
    for at in _starts(lines):
        above = sum(heights[:at])
        # The empty lines before the section end the first column: chordpro prints nothing there.
        first = above - sum(heights[blank] for blank in _blanks_before(lines, at))
        if 0 < first <= room and total - above <= room and (best is None or max(first, total - above) < best[0]):
            best = (max(first, total - above), at)
    return None if best is None else best[1]


def _starts(lines: list[str]) -> list[int]:
    """Where a section starts in ``lines`` (``_SECTION_STARTS``), outside a tab; in a song without any,
    where a stanza does: after the empty lines between two, the longer runs of them when every line
    has one after it (the most common run, then, is inside a stanza)."""
    sections: list[int] = []
    runs: list[tuple[int, int]] = []  # (empty lines, the line after them)
    tab, empty = False, 0
    for at, line in enumerate(lines):
        found = _directive(line)
        if tab:
            tab = not (found is not None and found[0] in ("end_of_tab", "eot"))
        elif not line.strip():
            empty += 1
            continue
        else:
            if found is not None and found[0] in _SECTION_STARTS and found[1] != AUTO_MARKER:
                sections.append(at)
            if empty:
                runs.append((empty, at))
            tab = found is not None and found[0] in ("start_of_tab", "sot")
        empty = 0
    if sections or not runs:
        return sections
    common = Counter(length for length, _ in runs).most_common(1)[0][0]
    return [at for length, at in runs if length > common] or [at for _, at in runs]


def _directive(line: str) -> tuple[str, str] | None:
    """``sheet.directive``, quicker on the many lines that hold no brace."""
    return directive(line) if "{" in line else None


def _blanks_before(lines: list[str], at: int) -> range:
    """The empty lines just before line ``at``."""
    start = at
    while start > 0 and not lines[start - 1].strip():
        start -= 1
    return range(start, at)


# --- how tall chordpro prints it ----------------------------------------------------------------

class _Widths(dict):
    """A font's advance widths, in thousandths of its size, by character. One it lacks (``__missing__``) is a
    square when it is a wide East Asian letter, as wide as its letter without its accent when it has one, else
    as wide as a digit; and kept."""

    def __missing__(self, ch: str) -> float:
        if unicodedata.east_asian_width(ch) in "WF":
            width: float = 1000
        else:
            width = dict.get(self, unicodedata.normalize("NFKD", ch)[:1], dict.get(self, "0", 556))
        self[ch] = width
        return width


# Helvetica's advance widths, in thousandths of the size, for " " to "~" (Adobe's core-font metrics):
# the lyrics' font, and the bold one the chords are in, with the "·" a chord's numeral is named after
# (WinAnsi's, "D · V/V"). Helvetica-Oblique's are Helvetica's.
_HELVETICA = _Widths(zip(map(chr, range(32, 127)), map(int, """
278 278 355 556 556 889 667 222 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 278 278
584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944
667 667 611 278 278 278 469 556 222 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500
278 556 500 722 500 500 500 334 260 334 584""".split()), strict=True), **{"\u00b7": 278})
_HELVETICA_BOLD = _Widths(zip(map(chr, range(32, 127)), map(int, """
278 333 474 556 556 889 722 278 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 333 333
584 584 584 611 975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778 667 778 722 667 611 722 667 944
667 667 611 333 278 333 584 556 278 556 611 556 611 556 333 611 611 278 278 556 278 889 611 611 611 611 389 556
333 611 556 778 556 556 500 389 280 389 584""".split()), strict=True), **{"\u00b7": 278})
_TOKEN = re.compile(r"\[([^\]]*)\]")
_BREAK = re.compile(r"[-_,.:;\s]")  # where chordpro may wrap a line
_STRINGS = 6  # a guitar's, for the width of a chord diagram
_DISPLAY = re.compile(r'\bdisplay\s+"([^"]*)"')  # what a {define} has chordpro print for its chord
_BOX = frozenset({"comment_box", "cb"})
_ITALIC = frozenset({"comment_italic", "ci"})
# The size of chordpro's own fonts for the headings caracole's style leaves as they are (its
# comment_italic and comment_box).
_CHORDPRO_SIZE = 12


@dataclass(frozen=True)
class Layout:
    """What caracole's style (STYLE_FILE) makes of a page, in points, as chordpro lays it out: the paper,
    its margins, two columns and the space between them, and how tall each kind of line is (a font's
    size times its spacing). ``diagram_row`` is a row of chord diagrams above the song, ``per_row`` how
    many a row holds (``strings_per_row`` for another number of strings than the guitar's: each diagram's
    ``diagram_width`` a string, then ``diagram_space``), ``keyboard_row`` and ``keyboard_per_row`` the same for a
    piano's keyboards (``KEYBOARD``); ``wrap_indent`` is how far a wrapped line's next part is indented (an "x"). A
    heading is its font's size times ``heading_spacing``: a {comment}'s (``comment``), a
    {comment_italic}'s or a {comment_box}'s (``italic_size``, ``box_size``). ``regular``, ``bold`` and
    ``italic`` are its fonts' widths (``_Widths``): the words', the chords' and section names', and the
    repeat marks' and a {comment_italic}'s."""

    width: float
    height: float
    left: float
    right: float
    top: float
    bottom: float
    column_space: float
    text_size: float
    chord_size: float
    annotation_size: float
    comment_size: float
    italic_size: float
    box_size: float
    heading_spacing: float
    lyrics: float
    chords: float
    comment: float
    tab: float
    empty: float
    diagram_row: float
    per_row: int
    diagram_width: float
    diagram_space: float
    keyboard_row: float
    keyboard_per_row: int
    regular: _Widths = field(compare=False, repr=False)
    bold: _Widths = field(compare=False, repr=False)
    italic: _Widths = field(compare=False, repr=False)

    @property
    def column_width(self) -> float:
        return (self.width - self.left - self.right - self.column_space) / 2

    @property
    def second_column(self) -> float:
        """Where the second column starts, from the page's left edge."""
        return self.left + self.column_width + self.column_space

    @property
    def wrap_indent(self) -> float:
        return _width("x", self.text_size, self.regular)

    def strings_per_row(self, strings: int) -> int:
        """How many chord diagrams of ``strings`` strings a row above the song holds (``per_row``, the guitar's six)."""
        inner = self.width - self.left - self.right
        return int((inner + self.diagram_space) / ((strings - 1) * self.diagram_width + self.diagram_space))


@lru_cache(maxsize=4)
def layout(pdf_fonts: PdfFonts | None = None) -> Layout:
    """The page STYLE_FILE describes (see ``Layout``), in the PDF fonts ``pdf_fonts`` (None: the built-in ones)."""
    pdf = json.loads(STYLE_FILE.read_text(encoding="utf-8"))["pdf"]
    fonts, spacing, d = pdf["fonts"], pdf["spacing"], pdf["diagrams"]
    width, height = pdf["papersize"]
    inner = width - pdf["marginleft"] - pdf["marginright"]
    # chordpro's StringDiagram: the name, the nut, the grid and the space below it; a diagram's width
    # and the space after it.
    row = (fonts["diagram"]["size"] * spacing["diagramchords"] + d["nutwidth"] * d["linewidth"] * d["width"]
           + 0.4 * d["width"] + d["vcells"] * d["height"] + d["vspace"] * d["height"])
    across = (_STRINGS - 1) * d["width"] + d["hspace"] * d["width"]
    # chordpro's KeyboardDiagram: the name, the keys and a line; a keyboard's width, its keys', and the space after
    kb, kb_line = KEYBOARD, KEYBOARD["linewidth"] * KEYBOARD["width"]
    kb_row = fonts["diagram"]["size"] * 1.2 + kb["height"] + kb_line + kb["vspace"] * kb["height"]
    kb_space = kb["hspace"] * kb["width"]
    return Layout(
        width=width, height=height, left=pdf["marginleft"], right=pdf["marginright"], top=pdf["margintop"],
        bottom=pdf["marginbottom"], column_space=pdf["columnspace"], text_size=fonts["text"]["size"],
        chord_size=fonts["chord"]["size"], annotation_size=fonts["annotation"]["size"],
        comment_size=fonts["comment"]["size"],
        italic_size=fonts.get("comment_italic", {}).get("size", _CHORDPRO_SIZE),
        box_size=fonts.get("comment_box", {}).get("size", _CHORDPRO_SIZE), heading_spacing=spacing["lyrics"],
        lyrics=fonts["text"]["size"] * spacing["lyrics"], chords=fonts["chord"]["size"] * spacing["chords"],
        comment=fonts["comment"]["size"] * spacing["lyrics"], tab=fonts["tab"]["size"] * spacing["tab"],
        empty=fonts["text"]["size"] * spacing["empty"],  # an empty line's font is the text's
        diagram_row=row, per_row=int((inner + d["hspace"] * d["width"]) / across),
        diagram_width=d["width"], diagram_space=d["hspace"] * d["width"], keyboard_row=kb_row,
        keyboard_per_row=int((inner + kb_space) / (kb_line + kb["keys"] * kb["width"] + kb_space)),
        **_font_widths(pdf_fonts),
    )


def _font_widths(fonts: PdfFonts | None) -> dict[str, _Widths]:
    """``Layout``'s widths in the PDF fonts ``fonts``: their files' own (``pdf_fonts.metrics``), else Helvetica's."""
    if fonts is None:
        return {"regular": _HELVETICA, "bold": _HELVETICA_BOLD, "italic": _HELVETICA}
    return {role: _Widths(metrics(getattr(fonts, role)).widths) for role in ("regular", "bold", "italic")}


def column_height(lines: list[str], shape: Layout) -> float:
    """How tall the columns of the first page of the song ``lines`` are: the page less its margins and
    the rows of chord diagrams above the song, none with ``{diagrams: off}`` (a numerals chart). A
    chord gets a diagram from chordpro when the text defines it or chordpro knows its shape; chordpro
    knows no chord over another bass ("C/E"), so every other chord counts (one chordpro lacks only
    makes the estimate short of room). A song config (``song_config``) names the instrument the rows are
    drawn for: a keyboard's rows (every chord counts: chordpro works out any one's keys), or a ukulele's,
    whose four strings make more to a row, its chords the text defines alone (its tuning sets chordpro's own
    chords aside)."""
    played: dict[str, None] = {}  # the chords sung, each once, in order (as parse_sheet's)
    defined, tab, diagrams = set(), False, True
    for line in lines:
        found = _directive(line)
        if tab:
            tab = not (found is not None and found[0] in ("end_of_tab", "eot"))
        elif found is not None:
            tab = found[0] in ("start_of_tab", "sot")
            if found[0] in ("define", "chord") and found[1].split():
                defined.add(found[1].split()[0])
            elif found[0] == "diagrams":
                diagrams = found[1].strip().lower() not in ("off", "false")
        elif not line.startswith("#"):
            played.update(dict.fromkeys(name.strip() for name in _TOKEN.findall(line) if not name.startswith("*")))
    config = song_config(lines)
    kind = config.get("instrument", {}).get("type") if isinstance(config.get("instrument"), dict) else None
    tuning = config.get("tuning") if isinstance(config.get("tuning"), list) else None
    if kind == "keyboard":
        drawn, per_row, row = [name for name in played if name], shape.keyboard_per_row, shape.keyboard_row
    elif tuning is not None:
        drawn, per_row, row = [n for n in played if n in defined], shape.strings_per_row(len(tuning)), shape.diagram_row
    else:
        drawn = [name for name in played if name and (name in defined or "/" not in name)]
        per_row, row = shape.per_row, shape.diagram_row
    rows = -(-len(drawn) // per_row) if diagrams else 0
    return shape.height - shape.top - shape.bottom - rows * row


def line_heights(lines: list[str], shape: Layout) -> list[float]:
    """How tall chordpro prints each of ``lines`` (a ChordPro text's), in caracole's style ``shape``:
    a chord row and a lyric row for a line of chords over words, either alone for a line with only one
    of them; a heading's row ({comment}, as caracole writes a section, and a chorus recalled, which
    chordpro heads "Chorus" or by its label); a tab's line, an empty line (none before the song's first
    line); nothing for any other directive. A line too wide for its column takes the rows chordpro
    wraps it onto, as its ``wrap`` does: on the lyrics' widths alone, and a chord that doesn't fit
    where its words end, by the name chordpro prints for it (a {define}'s ``display``), starts the
    next part."""
    out: list[float] = []
    tab = started = False
    displays: dict[str, str] = {}
    for line in lines:
        found = _directive(line)
        height = 0.0
        if tab:
            tab = not (found is not None and found[0] in ("end_of_tab", "eot"))
            height = shape.tab if tab else 0.0
        elif found is not None:
            tab = found[0] in ("start_of_tab", "sot")
            text = found[1] or ("Chorus" if found[0] == "chorus" else "")
            if found[0] in ("define", "chord") and (shown := _DISPLAY.search(found[1])) and found[1].split():
                displays[found[1].split()[0]] = shown.group(1)
            elif (found[0] in COMMENTS or found[0] == "chorus") and text:
                size, widths = ((shape.box_size, shape.regular) if found[0] in _BOX
                                else (shape.italic_size, shape.italic) if found[0] in _ITALIC
                                else (shape.comment_size, shape.bold))
                height = size * shape.heading_spacing * _wrapped(text, size, shape, widths)
        elif line.startswith("#"):
            pass
        elif not line.strip():
            height = shape.empty if started else 0.0
        else:
            height = sum((shape.chords if chords else 0.0) + (shape.lyrics if words else 0.0)
                         for chords, words in _parts(line, shape, displays))
        started = started or (height > 0 and bool(line.strip()))
        out.append(height)
    return out


def _width(text: str, size: float, widths: _Widths) -> float:
    """The width of ``text`` in the font of ``widths`` at ``size``, a letter it lacks as ``_Widths`` says."""
    return sum(map(widths.__getitem__, text)) * size / 1000


def _fit(text: str, room: float, size: float, widths: _Widths) -> tuple[str, str]:
    """chordpro's Writer::wrap: as much of ``text`` as fits in ``room``, broken after its last break
    that lets it fit (a space there goes), and the rest.

    chordpro drops the text's last break (``_BREAK``) while it doesn't fit, a space there going, a dash or a comma
    staying, and stops where none is left but at its first or last letter. Each start it tries is shorter than the
    one before, so the first that fits is the first no longer than the longest start that fits (``_fitting``),
    measured once: never the whole line again for each word (one line of lyrics with no breaks in it, thousands of
    letters long, took minutes so)."""
    fitting = _fitting(text, room, size, widths)
    breaks = [m.start() for m in _BREAK.finditer(text)]
    end, space = len(text), ""
    while end > fitting:
        at = bisect.bisect_right(breaks, end - 2) - 1  # a letter before it and after it
        if at < 0 or breaks[at] < 1:
            break
        mark = text[breaks[at]]
        end, space = (breaks[at], mark) if not mark.strip() else (breaks[at] + 1, "")
    return text[:end], text[end + len(space):]


def _fitting(text: str, room: float, size: float, widths: _Widths) -> int:
    """How long the longest start of ``text`` that fits in ``room`` is, -1 for none (a room below nothing): found
    by doubling, then halving, each start measured as ``_fit`` measures it, so that its work grows with what fits."""
    def fits(n: int) -> bool:
        return _width(text[:n], size, widths) <= room

    if not fits(0):
        return -1
    low, high = 0, 1
    while high < len(text) and fits(high):
        low, high = high, high * 2
    if high >= len(text):
        if fits(len(text)):
            return len(text)
        high = len(text)
    while high - low > 1:  # fits(low), not fits(high)
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def _wrapped(text: str, size: float, shape: Layout, widths: _Widths) -> int:
    """How many lines chordpro wraps a line of ``text`` alone onto (a heading's, say)."""
    count, room = 1, shape.column_width
    while True:
        _, text = _fit(text, room, size, widths)
        if not text:
            return count
        count, room = count + 1, shape.column_width - shape.wrap_indent


def _parts(line: str, shape: Layout, displays: dict[str, str] | None = None) -> list[tuple[bool, bool]]:
    """The parts chordpro's ``wrap`` draws a line of chords and words in, each as (whether it has a chord,
    whether it has words): the words fill the column, a chord placed where its words would start, as
    wide as the name chordpro prints for it (``displays``: a chord's, by a {define}), or a repeat mark
    ("*x2") as wide as its words in the annotations' font."""
    shown = displays or {}
    pieces = _TOKEN.split(line)
    names, sung = pieces[1::2], "".join(pieces[0::2])

    def wide(chord: str) -> float:
        if chord.startswith("*"):
            return _width(chord[1:], shape.annotation_size, shape.italic)
        return _width(shown.get(chord, chord), shape.chord_size, shape.bold)

    # No chord can fail to fit where its words start when the words and the widest chord fit together.
    if _width(sung, shape.text_size, shape.regular) + max(map(wide, names), default=0) <= shape.column_width:
        return [(any(name.strip() for name in names), bool(sung.strip()))]
    pairs = ([("", pieces[0])] if pieces[0] else []) + list(zip(pieces[1::2], pieces[2::2]))
    parts: list[tuple[bool, bool]] = []
    x, placed, chords, words = 0.0, 0, False, ""
    while pairs:
        chord, phrase = pairs.pop(0)
        rest = ""
        if placed and chord and wide(chord) > shape.column_width - x:
            rest = phrase
        if not rest:
            head, rest = _fit(phrase, shape.column_width - x, shape.text_size, shape.regular)
            width = _width(head, shape.text_size, shape.regular)
            if width > shape.column_width - x and placed > 1:
                rest = phrase
            else:
                placed, chords, words, chord, x = placed + 1, chords or bool(chord.strip()), words + head, "", x + width
        if rest:
            pairs.insert(0, (chord, rest))
            parts.append((chords, bool(words.strip())))
            x, placed, chords, words = shape.wrap_indent, 0, False, ""
    parts.append((chords, bool(words.strip())))
    return parts
