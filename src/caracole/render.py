"""ChordPro files and the PDFs the ``chordpro`` program renders from them.

The command line was checked against ChordPro 6.050.7 (nixpkgs
``perl5Packages.AppMusicChordPro``): ``--output=FILE`` picks the PDF backend by
its extension, and ``--define=a.b.c=VALUE`` sets one config item. chordpro
transposes nothing: its ``--transpose`` spells A# where the viewer shows Bb and
leaves ``{define}`` shapes where they were, so the text it is given names each
chord where the song is played (viewer/version.py ``apply_version``).

``--nodefaultconfigs`` is essential, not tidiness: for ``sheet.cho`` ChordPro
reads ``sheet.json`` beside it as a song config, and the library keeps UG's raw
JSON under exactly that name (ChordPro dies on it). The option also keeps a
stray ``chordpro.json`` in the working directory, or a user config, out of the
nightly run.

The PDFs are set in the fonts of ``pdf_fonts`` (pdf_fonts.py; the packages' Adwaita Sans and
Mono, nix/pdf-fonts.nix), each element in the one ``PDF_FONT_ELEMENTS`` names: the words regular,
the title, the chords and the section names bold, a repeat mark italic, a tab monospaced. Without
them, or when one of them is a font ChordPro draws wrongly (below; a variable font draws as its
default instance alone), ChordPro's built-in Helvetica and Courier, as before them.

Neither has CJK glyphs, so Chinese text vanishes from the PDF. ``font_file`` names a
TrueType/OpenType font for the lyrics and titles, and every element that derives its font
from theirs; the chords and a tab keep theirs (``fonts_options``). Which text needs it is judged
by the letters of the PDF's own fonts (``pdf_font``): Adwaita Sans has Latin, Greek and Cyrillic
and the curly apostrophes, the built-in fonts only WinAnsi's.
Two kinds of font come out wrong, so ``render_pdf`` refuses them up front:

- collections (``.ttc``), such as nixpkgs' Noto CJK fonts, variable or static:
  ChordPro 6.050.7 can't open them at all;
- TrueType fonts with odd-length glyph records, such as LXGW Neo XiHei. PDF::API2
  2.045 embeds a subset of the glyphs and writes it with short ``loca`` offsets,
  which can only point at even addresses, so every glyph after an odd-length one
  is read from the wrong place. Text extraction still works, but viewers show
  the glyphs missing.

``FusionKaiJ-Regular.ttf`` from nixpkgs' ``lxgw-fusionkai`` passes both checks
(every glyph record has an even length). A CFF-flavoured ``.otf`` works too;
PDF::API2 embeds those whole, so the PDFs are larger.

``render_all`` gives every kept sheet in the library (or a few songs', as a
lookup's) a ChordPro file, a PDF and a viewer (a phone-friendly page, see
caracole/viewer) beside it:

- a human sheet (``sheet.txt``, from UG or LaCuerda) is rendered from the
  ``content`` of the ``sheet.json`` next to it, with the key UG gives the
  version (``tonality_name``) and the capo in ``meta``, to ``sheet.cho``,
  ``sheet.pdf`` and ``sheet.html``;
- an auto-chords sheet (``sheet (auto).txt``) is rendered to
  ``sheet (auto).cho``, ``sheet (auto).pdf`` and ``sheet (auto).html``, so a
  human sheet never collides with them. The fetch steps keep the auto sheet
  until a complete human sheet arrives, so beside a partial human sheet it is
  rendered too. Once they retire it, its outputs are removed as soon as the
  human sheet's PDF is in place. The line after its song's name, where its audio came
  from (``merge.build_sheet``'s ``source``), is its ``credit``: the .cho writes it first,
  in words, and the PDF prints it as it prints that line (pdf_text.py: not with the notes
  before a first section). Made from a YouTube video's audio (the version's ``raw`` names
  the video), the credit is the video by its title and channel (``merge.youtube_credit``,
  in place of an older sheet's line, which gave the video's address too), and its viewer,
  made from the .cho without that line, draws the video from its data instead
  (``_video_data``: YouTube's mark, the title a link to the video, the channel).

The viewer is made from the .cho, needs no font, and is written at every pass
when it has changed (a new key, a PDF now there to link), and when the PDF
could not be rendered too. Each viewer takes its own sheet's musical key as
``keys.sheet_keys`` finds it, the key info.json records: the human sheet's
from the tab or its chords, the auto sheet's heard in the audio. It is an extra: one that
can't be built (a bug) or written (a link in its place) is logged as "no
viewer for", with the traceback of a bug, and counts the song as failed, but
never costs it a PDF. Its progressions are read then too, for finding the song by them
(progressions.py, kv ``render:progressions:<song id>``: the human sheet's, else the auto
sheet's; an extra, as the viewer is). kv ``render:files:<song id>`` keeps the SHA-256 and the
length of each .cho and viewer written (``written_file``), PDF or no PDF: a
server serves a viewer only while it is still those bytes.

Each page carries the design it is drawn in (viewer/page.py ``PAGES_VERSION``). While the library's pages are in an
older design than this caracole draws and Redraw isn't answered (pages_design.py), a pass keeps every page whose song
hasn't changed as it is (``_held``: kv ``render:<song id>:pages``, the SHA-256 of what each page was built from), and
draws in this design only a page that is new, or whose song changed; ``render_all`` notes the library's design before
it writes any page (``pages_design.settle``).

A sheet whose words are Chinese (``page.written_script``, its viewer's rule) has its PDF in Simplified characters,
as its viewer starts, and one in Traditional characters beside it, ``sheet (Traditional).pdf`` (``sheet (auto,
Traditional).pdf`` for an auto sheet: ``songs.TRADITIONAL_PDFS``), each printed from the same text converted as the
viewer converts the page (``hanzi.chordpro``: its words, its title and its artist, its chords where they were); its
.cho stays as written, which the viewer reads. The Traditional one is recorded as the sheet's own is, under kv
``render:<song id>:trad`` (``:auto:trad``), and goes, while it is still as written, once the sheet's words are no
Chinese or the sheet goes. A Chinese sheet's record names the characters its PDF is in (``script``), so one an older
caracole printed as written is made again, in Simplified characters; another sheet's record is as it was, and
nothing is made again for it. An export is in the characters its viewer showed (``trad=1``: ``render_version``).

Each UG version the fetch keeps beside the sheet (sheet_versions.py: ``version-<tab>.txt``
and ``.json``) gets a viewer of its own, ``version-<tab>.html``, made from its JSON as the
sheet's is from sheet.json, in its own key and as written, with no .cho or PDF and no
Export PDF, as an export is the one's (``export_viewer``) (``_render_versions``); it is
recorded like the sheet's viewer, and goes, while it is still as written, once the version
is no longer kept. Every viewer of the song (the one's, and each
version's) lists the song's UG chords versions in its data's ``versions`` (``_versions_data``), and what else it
keeps to play from in its ``kinds``, as its library card names them (``_kinds_data``: its sheet's kind and page, its
Guitar Pro files, its text tab, its harmonica tabs, its game music tabs, its scores); an auto sheet's beside a human
one has neither. Every viewer of the song, an auto sheet's too, lights the line being sung by the song's timed lyrics
(``_timed_lyrics``, read once a song), which it matches to its own lines (its data's ``sung``, viewer/sung.py);
an auto sheet made over a transcript lights by that transcript's instead (``_Sheet.timed``).

Each harmonica tab the song keeps (harptabs_fetch.py: ``harmonica-N.txt``) gets a page of its own,
``harmonica-N.html`` (viewer/harptab_page.py), made from its text with the song's chord sheet (its human
one, else its auto one), whose chords tell the harp that plays with the record (``_render_harmonica``),
whatever came of the sheet's PDF; it is recorded like a viewer, linked from the sheet's viewers (their data's
``harmonicaTabs``, each with its ``page``), and goes, while it is still as written, once the tab is no longer
kept or its text is gone from the folder.

A human sheet the song no longer keeps (the fetch drops one whose UG match was
undone when nothing replaces it) takes the ``sheet.cho``, ``sheet.pdf`` and
``sheet.html`` rendered from it along, at the next pass. Only what the records
say caracole wrote goes: the three when the PDF's record below names it, else
the .cho and the viewer while they are still as written. Files of yours by
those names stay.

The PDFs take caracole's look (``STYLE_FILE``, a ChordPro config) and are in
the song's own version (``own_version``): its ``[version]`` override ("Make
this my version": the key it plays in, its mode and its capo, so that a sheet
in another key in its place plays in that key too, and the shapes and swaps it
chose), else its ``[transpose]``, else the sheet as written; the viewer starts
there too. Each
is made from a text of its own (caracole/pdf_text.py), the .cho staying as the
viewer reads it: in a version, each chord named and shaped as the viewer shows
it there (``apply_version``); without the tab's notes, the shapes its viewer shows
(its chord legend's) as chord diagrams,
the viewer's key line under the title, section names in capitals, in two columns that end
level when the first page's two hold the song. That
text runs the viewer's code: a bug there fails that song's PDF alone, logged with its traceback,
as a chordpro failure does, and its viewer is still written. kv ``render:<song id>``
keeps what the song's PDF was made from (the SHA-256 of the .cho, the
version's transposition, the CJK font, the PDF fonts' folder, the SHA-256 of the style, the PDF's name,
``pdf_text.PDF_TEXT_VERSION`` and the SHA-256 of the text chordpro prints, whose
key line and chord diagrams come from more than the .cho) and what was
written (the PDF's length and SHA-256): its human sheet's, else its auto
sheet's. ``render:<song id>:auto`` does the same for an auto sheet's PDF
beside a human one. A PDF is rendered again only when one of those changes,
when it is missing or no longer what was written (cut short by a power cut,
changed on a synced device, a link in its place), or when forced: its length
is compared, then, when that matches, its SHA-256. A sheet whose letters the
PDF's fonts lack gets its .cho and viewer but no PDF until a usable CJK font is set:
one font error for the pass, naming each sheet's first such letter, not a
failure per song. A font that is set but unusable (a collection, a missing
file) counts as none. Cyrillic and Greek letters that look like Latin ones,
which UG transcribers type now and then ("(х2)" with a Cyrillic х), are
written as those Latin letters when they are a sheet's only such letters, so
the sheet keeps the built-in fonts.

Others can write to the library (the Syncthing group, every synced device), so
no sheet there is read through a symbolic link: a link or a FIFO in the place of
``sheet.json``, ``sheet (auto).txt``, a .cho or a viewer fails that song (a viewer's
alone: the PDFs are still rendered). chordpro reads the
PDF's text and writes the PDF in a private directory under the cache
directory, and the PDF then goes into the song's folder in one rename.

A song's turn (``_Turn``) is begun and finished apart. Begun, it reads the song's files and records, writes its .cho,
renders its PDFs and asks for its pages, nearly all of a pass's computing, which the pass's workers build
(page_workers.py); finished, once they are built, it puts each in its place and records it. So a pass over many songs
has several in hand (``_Hand``), finished one after another in the pass's order, while one thread alone has the
database and caracole's lock; it has none in hand when it hands the lock over or ends, however it ends.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import sqlite3
import struct
import subprocess
import tempfile
import unicodedata
from collections import deque
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import parse_qsl, quote, unquote

from caracole import page_workers, pages_design, progressions
from caracole.autochords.merge import AUTO_MARKER, youtube_credit
from caracole.chordpro import to_chordpro
from caracole.config import Config
from caracole.db import kv_delete, kv_get_json, kv_set_json
from caracole.download_names import download_name
from caracole.icons import INBOX, SOURCES, YOUTUBE, page_icon
from caracole.inbox import GAMETAB_FILE, HARMONICA_FILE, HARMONICA_PAGE, HarmonicaFile, guitar_files, harmonica_files
from caracole.library import (
    KeptFile,
    NotRegularFile,
    Staged,
    holds,
    kept_files,
    open_regular,
    read_json,
    read_regular,
    safe_name,
    song_dir,
    stage,
    sync_folder,
    write_atomic,
    write_info,
)
from caracole.keys import SongKey, letter_alone, sheet_capo, sheet_key, sheet_keys
from caracole.normalize import clean_title
from caracole.overrides import Overrides, OverridesError, add_version, load_overrides
from caracole.page_workers import Call, Work, Workers
from caracole.pdf_fonts import ROLES, PdfFonts, in_folder, metrics
from caracole.pdf_text import PDF_TEXT_VERSION, STYLE_FILE, pdf_text
from caracole.progress import Counted, Ticker
from caracole.sheet_versions import SheetVersion, as_data, in_library, sheet_kind, sheet_pins, tab_of, version_names
from caracole.songs import (
    AUTO_SHEET,
    HUMAN_SHEET,
    SHEET_OUTPUTS,
    TRADITIONAL_PDFS,
    Song,
    ensure_current_keys,
    get_song,
    is_export,
    list_songs,
)
from caracole.ug.page import decode_twice
from caracole.versions import get_version
from caracole.viewer import build_viewer, hanzi
from caracole.viewer import harpfit
from caracole.viewer.harptab import parse as parse_tab
from caracole.viewer.harptab import pinned as pinned_tab
from caracole.viewer.harptab_page import build_harmonica_viewer
from caracole.viewer.page import viewer_key, written_script
from caracole.viewer.sheet import parse_sheet
from caracole.viewer.theory import Key, key_name
from caracole.viewer.version import (
    KeyVersion,
    Version,
    apply_version,
    in_key,
    key_version,
    played_key,
    played_on,
    version_entry,
    version_from_query,
    version_label,
    version_query,
)
from caracole.youtube_urls import VIDEO_ID, watch_url

if TYPE_CHECKING:
    from caracole.autochords.sheet import Heard

log = logging.getLogger(__name__)

# Each kept sheet's .cho, .pdf and .html, named in songs.SHEET_OUTPUTS.
HUMAN_OUTPUTS = SHEET_OUTPUTS[HUMAN_SHEET]
AUTO_OUTPUTS = SHEET_OUTPUTS[AUTO_SHEET]
STATUS_KEY = "render:status"  # kv: the last pass, for the to-do page
FILES_KEY = "render:files:"  # kv, then the song's id: each .cho and viewer written (written_file)
EXPORT_KV = "render:export:"  # kv, then the song's id: {label: the export's PDF and what it was made from}
PAGES_KV = ":pages"  # kv render:<song id>:pages: {page: the SHA-256 of what it was built from} (_held)
FONT_HINT = "set cjk_font or CARACOLE_CJK_FONT"

TIMEOUT = 120  # seconds; a sheet renders in about one

# Every other text element (subtitle, comments, chorus, footer, ...) derives its
# font file from "text". Chords and tablature keep their own fonts: chord names
# are ASCII, and tablature needs the monospaced Courier.
FONT_ELEMENTS = ("text", "title")

# With ``pdf_fonts``, the font of the four each element is set in: STYLE_FILE's elements, and those chordpro
# derives from them (Output/PDF.pm's configurator: a chorus, an empty line, its own comment_italic and
# comment_box, the songbook's contents, a grid), which would take the font file of the one they derive from
# otherwise. Bold, italic and monospaced where the style has Helvetica-Bold, Helvetica-Oblique and Courier.
PDF_FONT_ELEMENTS = {
    "title": "bold", "subtitle": "regular", "text": "regular", "chorus": "regular", "empty": "regular",
    "chord": "bold", "annotation": "italic", "comment": "bold", "comment_italic": "italic",
    "comment_box": "regular", "tab": "mono", "footer": "regular", "toc": "regular", "diagram": "bold",
    "diagram_base": "regular", "grid": "bold", "grid_margin": "bold",
}
# Those a CJK font leaves to them, as it leaves them their built-in fonts: the chords, their annotations and a
# grid (chord names are Latin; none derives from "text") and a tab (monospaced). Every other takes the CJK font.
_KEPT_BESIDE_CJK = frozenset({"chord", "annotation", "grid", "tab"})
# Where render_version takes the PDF fonts from unless told: the config, as an export a command asks for does. A
# render pass hands over its own, checked once for the pass (``_usable_pdf_fonts``).
_CONFIG: Any = object()

# How the PDFs look (a ChordPro config): Helvetica (with ``pdf_fonts``, PDF_FONT_ELEMENTS' fonts), bold
# chords in caracole's rust, the chord diagrams above the song, section names in small rust capitals with no band,
# and under the title the text's {subtitle} (pdf_text.py: the artist, the viewer's key
# line, a capo or a tuning the notes name), as ChordPro prints neither the artist nor the
# capo by default: a capo the guitarist can't see means playing in the wrong key. Its
# SHA-256 is in each PDF's record, so a new look renders every PDF once more. It is
# pdf_text.STYLE_FILE, whose page sizes and spacings say where the PDF's two columns end level.

Runner = Callable[..., subprocess.CompletedProcess]


class RenderError(Exception):
    """``chordpro`` is missing, failed or wrote nothing; ``stderr`` holds what it said."""

    def __init__(self, message: str, *, stderr: str = ""):
        self.stderr = stderr
        detail = stderr.strip()
        super().__init__(f"{message}: {detail}" if detail else message)


def needs_font_file(text: str) -> bool:
    """Whether ChordPro's built-in fonts would lose some of this text.

    They are PDF core fonts in WinAnsi encoding, so anything cp1252 can't
    encode (Chinese, for one) renders as nothing unless ``font_file`` is given.
    """
    try:
        text.encode("cp1252")
    except UnicodeEncodeError:
        return True
    return False


# Cyrillic and Greek letters drawn exactly like Latin ones, by code point: written out, they
# would look like the Latin letters here too.
_LATIN_LOOKALIKES = str.maketrans({
    # Cyrillic capitals, then small letters
    0x0410: "A", 0x0412: "B", 0x0415: "E", 0x041A: "K", 0x041C: "M", 0x041D: "H", 0x041E: "O",
    0x0420: "P", 0x0421: "C", 0x0422: "T", 0x0425: "X", 0x0405: "S", 0x0406: "I", 0x0408: "J",
    0x0430: "a", 0x0435: "e", 0x043E: "o", 0x0440: "p", 0x0441: "c", 0x0443: "y", 0x0445: "x",
    0x0455: "s", 0x0456: "i", 0x0458: "j", 0x0501: "d", 0x04BB: "h",
    # Greek capitals, then small omicron
    0x0391: "A", 0x0392: "B", 0x0395: "E", 0x0396: "Z", 0x0397: "H", 0x0399: "I", 0x039A: "K",
    0x039C: "M", 0x039D: "N", 0x039F: "O", 0x03A1: "P", 0x03A4: "T", 0x03A5: "Y", 0x03A7: "X",
    0x03BF: "o",
})


def _lost_letter(ch: str) -> bool:
    """Whether ``ch`` is a letter ChordPro's built-in fonts would lose."""
    return unicodedata.category(ch).startswith("L") and needs_font_file(ch)


def _first_lost_letter(text: str, fonts: PdfFonts | None = None) -> str | None:
    """The letter a font file is needed for: the first the PDF's fonts lose (``_lacks``) with no Latin twin, if
    any."""
    lacks = _lacks(fonts)
    lost = [ch for ch in text if unicodedata.category(ch).startswith("L") and lacks(ch)]
    return next((ch for ch in lost if ord(ch) not in _LATIN_LOOKALIKES), lost[0] if lost else None)


def _as_latin(text: str) -> str:
    """``text`` with its look-alike letters written in Latin, when they are its only lost letters.

    A stray "х2" in an English sheet then needs no font file. Text with other
    such letters (a Russian or a Chinese sheet) is left as written.
    """
    lost = {ch for ch in set(text) if _lost_letter(ch)}
    if lost and all(ord(ch) in _LATIN_LOOKALIKES for ch in lost):
        return text.translate(_LATIN_LOOKALIKES)
    return text


def write_chordpro(
    markup: str,
    cho_path: Path,
    *,
    title: str,
    artist: str,
    key: str | None = None,
    capo: int | str | None = None,
    auto: bool = False,
) -> Path:
    """Convert UG sheet markup and write it to ``cho_path``.

    An existing file with the same content is left alone, so Syncthing has
    nothing to sync; otherwise the file is replaced in one rename
    (``library.write_atomic``). Stray letters that only look foreign are
    written in Latin (``_as_latin``). Raises RenderError when something other
    than a regular file, such as a symbolic link, is in the file's place: the
    old file is read only to compare, but never through a link (``read_regular``).
    """
    path = Path(cho_path)
    text = _chordpro_text(markup, title=title, artist=artist, key=key, capo=capo, auto=auto)
    _write_if_changed(path, text.encode("utf-8"))
    return path


def _chordpro_text(markup: str, *, title: str, artist: str, key: str | None = None,
                   capo: int | str | None = None, auto: bool = False) -> str:
    """The .cho text of a sheet: its UG markup in ChordPro (``to_chordpro``), then its stray
    look-alike letters written in Latin (``_as_latin``)."""
    return _as_latin(to_chordpro(markup, title=title, artist=artist, key=key, capo=capo, auto=auto))


def _write_if_changed(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` (as ``write_atomic`` does) unless the file holds it already."""
    if (staged := _stage_if_changed(path, data)) is not None:
        staged.put()


def _stage_if_changed(path: Path, data: bytes) -> Staged | None:
    """``data`` beside ``path``, to be put there (``library.stage``), or None when the file holds it already.

    The old file is read only to compare, never through a link: RenderError when
    something other than a regular file is in its place.
    """
    try:
        if read_regular(path) == data:
            return None
    except NotRegularFile as e:
        raise RenderError(f"cannot read {path}: {e}") from e
    except OSError:
        pass
    return stage(path, data)


@lru_cache(maxsize=1)
def _style() -> str:
    """The SHA-256 of the PDF style (STYLE_FILE), which each PDF's record keeps."""
    return hashlib.sha256(STYLE_FILE.read_bytes()).hexdigest()


def render_pdf(
    cho: Path,
    pdf: Path,
    *,
    chordpro_bin: str = "chordpro",
    font_file: Path | None = None,
    fonts: PdfFonts | None = None,
    runner: Runner = subprocess.run,
) -> None:
    """Render ``cho`` to ``pdf``, its chords where it names them (chordpro transposes nothing), in the PDF
    fonts ``fonts`` (None: ChordPro's built-in ones), its words in the CJK font ``font_file`` when one is given
    (``fonts_options``).

    Raises RenderError when the binary is missing, exits non-zero, times out
    or writes no PDF, or when a font is one chordpro would draw wrongly.
    """
    cmd = [chordpro_bin, "--nodefaultconfigs", f"--config={STYLE_FILE}"]
    cmd += fonts_options(fonts, Path(font_file) if font_file is not None else None)
    cmd += [f"--output={pdf}", str(cho)]
    run_chordpro(cmd, Path(pdf), runner=runner, timeout=TIMEOUT, chordpro_bin=chordpro_bin, on=f" on {cho}",
                 nothing=f"no PDF for {cho}")


def run_chordpro(cmd: list[str], out: Path, *, runner: Runner, timeout: float, chordpro_bin: str, on: str = "",
                 nothing: str | None = None) -> None:
    """Run the chordpro command ``cmd``, which writes ``out``, for at most ``timeout`` seconds (a sheet's PDF,
    a songbook's files). RenderError when ``chordpro_bin`` is missing or can't be run, times out, exits
    non-zero (with its stderr) or writes nothing: ``on`` ends the messages of a run on one sheet
    (" on sheet.cho"), and ``nothing`` says what it didn't write ("no PDF for sheet.cho"; "no <out's name>"
    without it)."""
    try:
        result = runner(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    except FileNotFoundError as e:
        raise RenderError(f"chordpro not found: {chordpro_bin}") from e
    except subprocess.TimeoutExpired as e:
        raise RenderError(f"chordpro timed out after {timeout} s{on}") from e
    except OSError as e:
        raise RenderError(f"cannot run {chordpro_bin}: {e}") from e
    stderr = result.stderr or ""
    if result.returncode != 0:
        raise RenderError(f"chordpro failed{on} (exit {result.returncode})", stderr=stderr)
    if not out.is_file():
        raise RenderError(f"chordpro wrote {nothing or 'no ' + out.name}", stderr=stderr)


def _font_options(font: Path, elements: tuple[str, ...] = FONT_ELEMENTS) -> list[str]:
    """chordpro's options that print ``elements`` in the font file ``font``; RenderError when it is
    missing or chordpro can't use it (``_font_problem``)."""
    font = font.expanduser().absolute()
    if not font.is_file():
        raise RenderError(f"font file not found: {font}")
    stat = font.stat()
    if problem := _font_problem(str(font), stat.st_size, stat.st_mtime_ns):
        raise RenderError(f"{font} {problem}")
    return [f"--define=pdf.fonts.{element}.file={font}" for element in elements]


def fonts_options(fonts: PdfFonts | None, cjk: Path | None, elements: tuple[str, ...] = FONT_ELEMENTS) -> list[str]:
    """chordpro's options that set the PDF in the fonts ``fonts`` (``PDF_FONT_ELEMENTS``), the CJK font ``cjk``
    taking every element but the chords' and the tab's (``_KEPT_BESIDE_CJK``); without ``fonts``, the built-in
    fonts, ``cjk`` taking ``elements`` and those derived from them. RenderError for a font chordpro can't use."""
    if fonts is None:
        return _font_options(cjk, elements) if cjk is not None else []
    out: list[str] = []
    for element, role in PDF_FONT_ELEMENTS.items():
        font = cjk if cjk is not None and element not in _KEPT_BESIDE_CJK else getattr(fonts, role)
        out += _font_options(font, (element,))
    return out


def _pdf_fonts(folder: Path | None) -> tuple[PdfFonts | None, str | None]:
    """The fonts of the folder ``pdf_fonts`` when chordpro can use each; otherwise None, and what is wrong with
    them: the PDFs then keep the built-in fonts. A font missing, a collection, one with odd-length glyph records
    (``_font_problem``) or a variable one, which chordpro draws as its default instance alone."""
    if folder is None:
        return None, None
    try:
        fonts = in_folder(folder)
        for role in ROLES:
            font = getattr(fonts, role)
            _font_options(font)
            if metrics(font).variable:
                raise RenderError(f"{font} is a variable font; ChordPro 6.050.7 draws only its default instance, "
                                  "so use a static one (fonttools varLib.instancer makes one)")
    except (RenderError, OSError, ValueError) as e:
        return None, f"pdf_fonts is unusable ({e}): the PDFs keep ChordPro's built-in fonts"
    return fonts, None


_SFNT_VERSIONS = (b"\x00\x01\x00\x00", b"OTTO", b"true")


@lru_cache(maxsize=16)
def _font_problem(path: str, size: int, mtime_ns: int) -> str | None:
    """Why ChordPro would render this font wrongly, or None. Size and mtime key the cache."""
    try:
        with open(path, "rb") as f:
            header = f.read(12)
            if header[:4] == b"ttcf":
                return "is a font collection; ChordPro 6.050.7 reads only single .ttf/.otf fonts"
            if len(header) < 12 or header[:4] not in _SFNT_VERSIONS:
                return "is not a TrueType/OpenType font"
            (count,) = struct.unpack(">H", header[4:6])
            tables = {
                tag: (offset, length)
                for tag, _, offset, length in struct.iter_unpack(">4sIII", f.read(16 * count))
            }
            if b"glyf" not in tables:
                return None  # CFF outlines: PDF::API2 embeds them whole, unsubsetted
            f.seek(tables[b"head"][0] + 50)
            (long_offsets,) = struct.unpack(">h", f.read(2))
            if not long_offsets:
                return None  # short offsets can only describe even-length records
            f.seek(tables[b"loca"][0])
            loca = f.read(tables[b"loca"][1])
    except (OSError, KeyError, struct.error) as e:
        return f"cannot be read as a TrueType/OpenType font ({e})"
    offsets = struct.unpack(f">{len(loca) // 4}I", loca[: len(loca) // 4 * 4])
    odd = sum((end - start) & 1 for start, end in pairwise(offsets))
    if odd:
        return (
            f"has {odd} odd-length glyph records; PDF::API2 2.045 (ChordPro's PDF library) "
            "corrupts subsets of such fonts and the PDF shows glyphs missing. Use a font with "
            "even-length glyph records, such as FusionKaiJ-Regular.ttf from nixpkgs "
            "lxgw-fusionkai, or a CFF-based .otf"
        )
    return None


# --- the library ---------------------------------------------------------------------

Outcome = Literal["rendered", "skipped", "no font"]


@dataclass
class RenderStats:
    """What one pass over the library did.

    ``rendered`` PDFs were written, ``skipped`` ones were already up to date and
    ``failed`` songs could not be rendered. ``font_error`` says, once for the
    pass, which sheets have no PDF for want of a usable CJK font. ``given`` auto
    sheets took lyrics that came after they were made, or were laid out again over
    other words (autochords/sheet_lyrics.py).
    """

    rendered: int = 0
    skipped: int = 0
    failed: int = 0
    font_error: str | None = None
    given: int = 0


def render_all(
    conn: sqlite3.Connection,
    cfg: Config,
    overrides: Overrides,
    *,
    runner: Runner = subprocess.run,
    force: bool = False,
    now: datetime | None = None,
    between: Callable[[], bool] | None = None,
    waiting: Callable[[], bool] | None = None,
    song_ids: Collection[int] | None = None,
    on_song: Callable[[int, int, Song], None] | None = None,
    workers: int | None = None,
) -> RenderStats:
    """Write every kept sheet as ChordPro and render it to a PDF in the song's key.

    Ignored songs are left alone. A song that fails (a ``RenderError``, or a
    file that can't be read or written) is logged and counted, and the others
    go on. The pass is recorded in kv ``render:status`` for the to-do page:
    ``{"at", "rendered", "failed": [display keys], "font_error", "no_font":
    {display key: the first letter its sheet needs a CJK font for}}``, stamped
    with ``now`` (by default the current time). ``force`` renders every PDF
    again, up to date or not; ``runner`` runs chordpro (tests pass a fake).

    First, an auto sheet made before its song had lyrics takes them
    (``sheet_lyrics.lyrics_onto_sheets``), and one that keeps what was heard is laid out
    again over its song's words where they changed, with no model
    (``sheet_lyrics.relay_onto_sheets``), so every path to a page gives it its lyrics.

    With ``song_ids``, only those songs (``caracole get`` and ``caracole render
    --song`` render their one song), and the stats are theirs alone. The record
    stays the last full pass's (``_status_after``): their names leave its
    ``failed`` list and ``no_font``, and go back on, at the end, as this pass
    found them; the next full pass puts them back in the library's order.

    ``between`` is called between two songs, and between two auto sheets the re-lay lays out again, in no
    transaction: bulk work hands caracole's lock to a waiting lookup there (``_common.hand_over``), as a pass that
    renders many PDFs takes minutes. When it says it did, overrides.toml and each song after are read again, since
    the lookup may have changed them. The pass has no song in hand then, as the lookup may change any: so that it
    needn't wait for its pages between every two songs, ``waiting`` says whether ``between`` would hand the lock over
    now (``_common.hand_over_due``), and it is called only then.

    ``on_song(n, total, song)`` hears each song's turn as it starts, the ``n``-th
    of the ``total`` listed, an ignored one's too: how far the pass is, which
    ``caracole render`` and the run's render step show as it goes (progress.py).

    The songs' pages are built by ``workers`` processes (by default ``page_workers.count``: none for a few songs),
    several songs in hand at once (``_Hand``), while this thread alone reads and writes the database, renders the
    PDFs, puts each page in its place and records it, song after song: what is written, recorded, counted and logged
    is what it is with none.
    """
    from caracole.autochords.sheet_lyrics import lyrics_onto_sheets, relay_onto_sheets

    pages_design.settle(conn)  # before any page is written: a library with none takes this design silently
    given = lyrics_onto_sheets(conn, cfg, overrides, only=song_ids)
    handed = False

    def relay_between() -> bool:  # the re-lay's hand-overs are the pass's too: what it renders after is read again
        nonlocal handed
        if between is not None and between():
            handed = True
            return True
        return False

    given += relay_onto_sheets(conn, cfg, overrides, only=song_ids,
                               between=None if between is None else relay_between)
    if handed:
        overrides = _overrides_again(cfg, overrides)
    stats = RenderStats(given=len(given))
    tally = _Tally(stats)
    font, font_problem = _cjk_font(cfg.cjk_font)
    fonts = _usable_pdf_fonts(cfg)
    overrides = own_versions_upgraded(conn, cfg, overrides)
    songs = list_songs(conn) if song_ids is None else _songs_of(conn, song_ids)
    many = page_workers.count(len(songs)) if workers is None else workers
    with Workers(many) as builders, _Hand(tally, 2 * many) as hand:
        for n, (song, overrides) in enumerate(_songs_in_turn(conn, cfg, songs, overrides, between, waiting, hand), 1):
            if on_song is not None:
                on_song(n, len(songs), song)
            if song.status == "ignored" or song.key in overrides.ignore:
                continue
            turn = hand.take(_Turn(conn, song, builders))
            try:
                _render_song(turn, cfg, overrides, cjk_font=font, fonts=fonts, runner=runner, force=force)
            except (RenderError, OSError) as e:
                turn.error = e
            hand.settle()
    tally.record(conn, font_problem, now=now, names=None if song_ids is None else {s.display for s in songs})
    return stats


RENDER_PACE = 0.5  # seconds a song's PDFs take, about, before it is measured; one up to date takes none


def rendering(ticker: Ticker) -> Callable[[int, int, Song], None]:
    """``render_all``'s ``on_song`` on a ``progress.Ticker``: "PDFs · 37 of 214 songs · Artist - Title", with the
    time the rest should take."""
    counted = Counted(ticker, per_step=RENDER_PACE)

    def on_song(n: int, total: int, song: Song) -> None:
        counted(f"PDFs · {n:,} of {total:,} songs · {song.display}", n - 1, total)

    return on_song


def _songs_in_turn(conn: sqlite3.Connection, cfg: Config, songs: Iterable[Song], overrides: Overrides,
                   between: Callable[[], bool] | None, waiting: Callable[[], bool] | None,
                   hand: _Hand) -> Iterator[tuple[Song, Overrides]]:
    """Each of ``songs`` in its turn, with overrides.toml as the pass knows it then. ``between`` is called before
    each turn but the first, where ``waiting`` says so (always, without it), once every turn before is over
    (``hand`` empty), in no transaction; once it says it handed caracole's lock
    to a lookup, overrides.toml is read again, and so is each song after, as the lookup may have changed them: one
    merged into another meanwhile is passed over."""
    handed = False
    for n, listed in enumerate(songs):
        if n and between is not None and (waiting is None or waiting()):
            hand.empty()
            if between():
                handed = True
                overrides = _overrides_again(cfg, overrides)
        song = listed
        if handed:
            try:
                song = get_song(conn, listed.id)
            except KeyError:  # merged into another song meanwhile
                continue
        yield song, overrides


def _overrides_again(cfg: Config, overrides: Overrides) -> Overrides:
    """overrides.toml read again after a lookup had the lock; the one read before, if it can't be."""
    try:
        return load_overrides(cfg.overrides_file)
    except OverridesError as e:
        log.info("overrides.toml couldn't be read again (%s); the render goes on with what it read.", e)
        return overrides


@dataclass
class _Tally:
    """What a pass finds, song by song: its ``stats``, the songs that ``failed`` (their display names, in the
    pass's order) and those whose sheet waits for a font (``no_font``: the first letter it needs one for)."""

    stats: RenderStats
    failed: list[str] = field(default_factory=list)
    no_font: dict[str, str] = field(default_factory=dict)

    def count(self, turn: _Turn) -> None:
        """A song's turn, over: its PDFs rendered and those up to date, a viewer that failed (the song's a failure,
        its PDFs counted all the same), and the first letter a sheet waits for a font for; or the error that cost it
        its PDFs, logged, and nothing else counted."""
        if turn.error is not None:
            log.warning("no PDF for %s: %s", turn.song.display, turn.error)
            self.failed.append(turn.song.display)
            return
        self.stats.rendered += sum(1 for d in turn.done if d.outcome == "rendered")
        self.stats.skipped += sum(1 for d in turn.done if d.outcome == "skipped")
        if turn.viewer_failed:
            self.failed.append(turn.song.display)
        if missing := next((d.missing for d in turn.done if d.outcome == "no font"), None):
            self.no_font[turn.song.display] = missing

    def record(self, conn: sqlite3.Connection, font_problem: str | None, *, now: datetime | None,
               names: set[str] | None) -> None:
        """The pass over: its failures counted, its one font error said, and kv ``render:status`` written, stamped
        with ``now``: this pass's record, or after a pass over some songs (``names``: theirs), the last full pass's
        brought up to date for them (``_status_after``)."""
        stats = self.stats
        stats.failed = len(self.failed)
        if self.no_font:
            stats.font_error = _font_error(self.no_font, font_problem)
            log.warning("%s", stats.font_error)
        at = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        status = {"at": at, "rendered": stats.rendered, "failed": self.failed, "font_error": stats.font_error,
                  "no_font": self.no_font}
        if names is not None:
            status = _status_after(kv_get_json(conn, STATUS_KEY, default=None), status, names, font_problem)
        kv_set_json(conn, STATUS_KEY, status)


def _songs_of(conn: sqlite3.Connection, song_ids: Collection[int]) -> list[Song]:
    """The songs of ``song_ids`` the library still has, newest first as ``list_songs`` gives them."""
    ensure_current_keys(conn)
    songs = []
    for song_id in song_ids:
        try:
            songs.append(get_song(conn, song_id))
        except KeyError:  # merged into another song, or removed
            continue
    return sorted(songs, key=lambda s: (s.added_at, s.id), reverse=True)


def _status_after(stored: Any, status: dict[str, Any], names: set[str], font_problem: str | None) -> dict[str, Any]:
    """kv ``render:status`` after a pass over some songs (``names``: theirs), whose own record is
    ``status``: the last full pass's record, with those songs' failures, and the sheets that wait
    for a font, brought up to date. With no record yet, ``status`` itself."""
    if not isinstance(stored, dict):
        return status
    before = stored.get("failed")
    if isinstance(before, list):
        failed: list[Any] | int = [name for name in before if str(name) not in names] + status["failed"]
    elif isinstance(before, int) and not isinstance(before, bool):
        failed = before  # an older caracole's count, naming no song: the last full pass's until the next
    else:
        failed = status["failed"]
    waiting = stored.get("no_font")
    if isinstance(waiting, dict):
        no_font = {name: letter for name, letter in waiting.items()
                   if name not in names and isinstance(letter, str) and len(letter) == 1} | status["no_font"]
        font = {"no_font": no_font, "font_error": _font_error(no_font, font_problem) if no_font else None}
    else:  # recorded by a caracole that kept no "no_font": the font error this pass hit, if any
        font = {"font_error": status["font_error"] or stored.get("font_error")}
    return {**stored, "failed": failed, **font}


@dataclass(frozen=True)
class _Done:
    """What came of one sheet's PDF; for "no font", ``missing`` is its first letter the built-in fonts lack."""

    outcome: Outcome
    missing: str | None = None


class _Turn:
    """One song's turn in a pass: what came of its sheets' PDFs (``done``), the ``error`` that cost it them, if any,
    and whether a viewer of it couldn't be built or written (``viewer_failed``, its reason logged).

    Its pages are built by the pass's ``workers`` while the pass goes on with the next songs, so what the pass does
    with a page waits until it is there, and what comes after that page waits with it, in the order it was asked for
    (``then``): put in its place and recorded as the turn is finished (``finish``), by the pass's own thread, the one
    that has the database and caracole's lock."""

    def __init__(self, conn: sqlite3.Connection, song: Song, workers: Workers):
        self.conn, self.song, self.workers = conn, song, workers
        self.done: list[_Done] = []
        self.error: RenderError | OSError | None = None
        self.viewer_failed = False
        self.folders: set[Path] = set()  # where it put pages
        self._works: list[Work] = []
        self._steps: deque[tuple[Callable[[], None], Work | None]] = deque()
        self._stopped = False

    def begin(self, work: Callable[[Call], Any]) -> Work:
        """Work for the pass's workers (``Workers.begin``), which the turn's end waits for."""
        begun = self.workers.begin(work)
        self._works.append(begun)
        return begun

    def then(self, step: Callable[[], None], work: Work | None = None) -> None:
        """Do ``step`` as the turn is finished, after the steps before it; one that waits for what ``work`` gives is
        left out of a turn stopped before it was there (``stop``)."""
        self._steps.append((step, work))

    def page(self, path: Path, inputs: str, build: Callable[..., str], *args: Any, **kwargs: Any) -> None:
        """The page at ``path``, as ``build(*args, **kwargs)`` gives it, from ``inputs`` (``_inputs``): built by a
        worker, written only when its bytes change, and recorded (``_note_inputs``, ``_note_written``). While the
        library's pages wait for Redraw, one built from what it was built from before is kept as it is (``_held``).

        A page is an extra: one that can't be built (a bug, with its traceback) or written (a link or a FIFO in its
        place) is logged as "no viewer for" and fails its song, whose PDFs and other pages go on all the same; the
        last one written stays."""
        conn, song = self.conn, self.song
        if (held := _held(conn, song, path, inputs)) is not None:
            self.then(lambda: _note_written(conn, song.id, path.name, held))
            return

        def make(call: Call) -> tuple[bytes, Staged | None, Exception | None]:
            data = call(build, *args, **kwargs).encode("utf-8")
            try:
                return data, _stage_if_changed(path, data), None
            except (RenderError, OSError) as e:
                return data, None, e

        made = self.begin(make)

        def keep() -> None:
            try:
                data, staged, error = made.result()
            except Exception:  # a page that can't be built must never cost the PDFs
                log.warning("no viewer for %s: cannot build %s", song.display, path.name, exc_info=True)
                self.viewer_failed = True
                return
            try:
                if error is not None:
                    raise error
                if staged is not None:
                    staged.put()
                    self.folders.add(path.parent)
            except (RenderError, OSError) as e:
                log.warning("no viewer for %s: %s", song.display, e)
                self.viewer_failed = True
                return
            _note_inputs(conn, song.id, path.name, inputs)
            _note_written(conn, song.id, path.name, data)

        self.then(keep, made)

    def ready(self) -> bool:
        """Whether the turn can be finished with nothing to wait for."""
        return all(work.done() for work in self._works)

    def finish(self) -> None:
        """Wait for the turn's pages, then do what waited for them."""
        for work in self._works:
            work.wait()
        while self._steps:
            step, work = self._steps.popleft()
            if self._stopped and work is not None and not work.there():
                continue
            try:
                step()
            except (RenderError, OSError) as e:
                self.error = self.error or e

    def let_go(self) -> None:
        """Begin no page of it any more."""
        self._stopped = True
        for work in self._works:
            work.let_go()

    def stop(self) -> None:
        """Finish it as its pass is stopped: the pages that are there are put in their place, the others left as they
        were, so that what is recorded is what the folder holds."""
        try:
            self.finish()
        except Exception:  # what stopped the pass is what its caller hears
            log.warning("%s: what was written isn't all recorded", self.song.display, exc_info=True)


class _Hand:
    """The songs a pass has in hand: each one's turn (``_Turn``), in the pass's order, finished in that order as soon
    as its pages are there, and counted then (``tally``); ``most`` at a time, so with 0 each before the next. As a
    context manager, none is left in hand: the pass over, or stopped (an interrupt, a bug).

    The folders its pages went into are synced together, once none is in hand (``library.sync_folder``). A power cut
    before that may leave a page as it was beside the record of the new one: caracole serves no page but the one it
    recorded, and the next render writes it again."""

    def __init__(self, tally: _Tally, most: int):
        self._tally, self._most = tally, most
        self._turns: deque[_Turn] = deque()
        self._folders: set[Path] = set()

    def take(self, turn: _Turn) -> _Turn:
        """``turn``, in hand from before it starts, so that whatever stops it finds it."""
        self._turns.append(turn)
        return turn

    def settle(self) -> None:
        """Finish the turns that are ready, and those past ``most``."""
        while self._turns and (len(self._turns) > self._most or self._turns[0].ready()):
            self._finish_first()

    def empty(self) -> None:
        """Finish every turn, and wait until their pages are on the disk."""
        while self._turns:
            self._finish_first()
        self._sync()

    def _finish_first(self) -> None:
        turn = self._turns[0]
        turn.finish()
        self._turns.popleft()
        self._folders |= turn.folders
        self._tally.count(turn)

    def _sync(self) -> None:
        for folder in self._folders:
            try:
                sync_folder(folder)
            except OSError as e:  # gone since, say: what is there is what is there
                log.warning("cannot sync %s: %s", folder, e)
        self._folders.clear()

    def __enter__(self) -> _Hand:
        return self

    def __exit__(self, kind: type[BaseException] | None, *_: Any) -> None:
        try:
            if kind is None:
                self.empty()
        finally:  # stopped: none left, otherwise
            for turn in self._turns:
                turn.let_go()
            for turn in self._turns:
                turn.stop()
                self._folders |= turn.folders
            self._sync()


def _render_song(
    turn: _Turn,
    cfg: Config,
    overrides: Overrides,
    *,
    cjk_font: Path | None,
    runner: Runner,
    force: bool,
    fonts: PdfFonts | None = None,
) -> None:
    """Render every sheet the song of ``turn`` keeps, the human one first, after the pages of the versions kept beside
    it, then the pages of its harmonica tabs: each PDF now (what came of it goes in ``turn.done``), its pages as the
    turn is finished.

    ``cjk_font`` is a usable font or None, and ``fonts`` the PDF fonts (``_pdf_fonts``) or None. The auto sheet is kept, and so
    rendered, until the fetch steps retire it for a complete human sheet; its
    outputs go once that has happened and the human sheet's PDF is in place.
    A human sheet the song no longer keeps takes its outputs along
    (``_drop_human_outputs``).

    Each viewer takes its own sheet's key, as ``keys.sheet_keys`` finds it and info.json
    records it: the human sheet's from the tab or its chords, the auto sheet's heard in the audio.

    The versions kept beside the sheet get their pages first (``_render_versions``), so a sheet
    whose PDF fails costs them nothing. The song's UG chords versions are in the viewer of the
    one (the human sheet's, else an auto sheet's standing alone), in each version page and in each harmonica tab's
    page, and so is what else it keeps to play from (``_kinds_data``).
    Its harmonica tabs get theirs last (``_render_harmonica``), whatever came of the sheets, with the
    text of the sheet it reads (the human one, else the auto one) when that was read.

    Its timed lyrics (``_timed_lyrics``), read once, go to every viewer of its sheets and of its versions, each of
    which matches them to its own lines (``build_viewer``'s ``timed``, viewer/sung.py).
    """
    conn, song, done = turn.conn, turn.song, turn.done
    files = {f.name: f for f in kept_files(conn, song.id)}
    human, auto = files.get(HUMAN_SHEET), files.get(AUTO_SHEET)
    folder = song_dir(cfg.library_dir, song)
    versions = in_library(conn, song.id, cfg.rank)
    listed = _versions_data(conn, versions, human or auto,
                            pinned=bool(sheet_pins(conn, song.id, overrides.pin.get(song.key, ()))))
    # Its Guitar Pro files caracole serve shows in the browser, which each of its viewers links (viewer/page.py).
    guitar = tuple(f.name for f in guitar_files(conn, song.id) if f.in_browser)
    # Its harmonica tabs (harptabs_fetch.py), which its sheet's viewers name for the harmonica's panel, each with the
    # page written beside it (_render_harmonica).
    tabs = harmonica_files(conn, song.id)
    harmonica = tuple({"name": f.name, "href": quote(f.name, safe=""), "page": quote(f.page, safe=""),
                       **({"key": f.key} if f.key else {})} for f in tabs)
    # What else it keeps to play from, which the viewers of its sheet and of its versions name (not an auto sheet's
    # beside a human one, which lists no version either)
    kinds = _kinds_data(conn, song, files, tabs)
    # Its timed lyrics, which each of its viewers matches to its own sheet's lines (viewer/sung.py)
    timed = _timed_lyrics(song)
    _render_versions(turn, cfg, files, versions, listed, guitar, kinds, timed)
    human_key, auto_key = sheet_keys(conn, cfg.library_dir, song) if human or auto else (None, None)
    chosen = next((v.tab_id for v in versions if v.chosen), None)
    primary: list[tuple[str, tuple[str | None, str | None]]] = []  # the sheet the harmonica tabs' pages read
    harps: dict[str, int] = {}  # each harmonica tab's harp, with that sheet: its viewers' overlay starts on it

    def render(kept: KeptFile, sheet: _Sheet, state_key: str, *, beside: bool = False,
               listed: dict[str, Any] | None = None) -> None:
        found = auto_key if sheet.auto else human_key
        mine = (found.key, found.source) if found is not None else (None, None)
        text = _sheet_cho(song, sheet)
        if not sheet.auto or human is None:
            primary.append((text, mine))
            harps.update(_tab_harps(cfg, overrides, song, tabs, files, text, mine))
        # Each sheet in its own place: a version kept by its key moves each by what puts it in that key
        played = own_version(overrides, song, text, *mine)
        if beside:
            # Beside the human sheet, the version's shapes and swaps were chosen on that sheet, and an export is
            # that sheet's (export_viewer): its viewer offers none
            played = replace(played, at={}, alt={})
        # An auto sheet from YouTube: its viewer draws the video (its data's) in place of the credit's line
        video = _video_data(cfg.cache_dir, sheet.video) if sheet.video is not None else None
        own, twin = _render_sheet(turn, cfg, folder, kept, text, state_key, played,
                                  start=export_query(played) if song.key in overrides.version else None,
                                  cjk_font=cjk_font, fonts=fonts, runner=runner, force=force, key=mine,
                                  export=not beside,
                                  primary=not sheet.auto or human is None, versions=listed,
                                  kinds=None if beside else kinds, guitar=guitar,
                                  harmonica=tuple({**h, "harp": harps[h["name"]]} if h["name"] in harps else h
                                                  for h in harmonica),
                                  video=video, viewer_text=_sheet_cho(song, sheet, credit=False) if video else None,
                                  timed=timed if sheet.timed is None else sheet.timed,
                                  heard=sheet.heard, shift=sheet.shift, model=sheet.model)
        done.extend([twin, own] if twin is not None else [own])  # the sheet's own last: done[-1] below
        if done[-1].outcome == "rendered":
            _say_if_keyless(overrides, song, text, mine[0], Path(kept.name).stem + ".pdf")

    try:
        if human is not None:
            render(human, _human_sheet(conn, cfg.library_dir, human), _state_key(song.id),
                   listed=_on_page(listed, chosen))
            if auto is None and done[-1].outcome != "no font":  # its PDF is in place
                for name in (*AUTO_OUTPUTS, TRADITIONAL_PDFS[AUTO_SHEET]):
                    (folder / name).unlink(missing_ok=True)
                kv_delete(conn, _state_key(song.id, auto=True))
                kv_delete(conn, _state_key(song.id, auto=True, traditional=True))
                _forget_written(conn, song.id, AUTO_OUTPUTS)
        else:
            _drop_human_outputs(conn, cfg.library_dir, song, folder)
            if auto is None:
                progressions.forget(conn, song.id)
        if auto is not None:
            beside = human is not None
            render(auto, _auto_sheet(conn, cfg.library_dir, auto), _state_key(song.id, auto=beside), beside=beside,
                   listed=None if beside else _on_page(listed, None))
        if human is not None or auto is not None:
            _remake_exports(conn, cfg, overrides, song, cjk_font=cjk_font, fonts=fonts, runner=runner, force=force)
    finally:  # the tabs' pages, whatever came of the sheet's PDF: with the sheet's text read, if it was
        back = HUMAN_OUTPUTS[2] if human is not None else AUTO_OUTPUTS[2] if auto is not None else None
        _render_harmonica(turn, cfg, overrides, folder, tabs, files, primary[0] if primary else None, back, listed,
                          kinds)


def _timed_lyrics(song: Song) -> tuple[tuple[float, str], ...]:
    """The song's timed lyrics, its stored lyrics' LRC as lyrics.py ``synced_lines`` reads it (``(seconds, text)``, in
    time order), which its viewers match to their lines; none for a song with no lyrics, or none timed, or whose stored
    lyrics can't be read (not an object, a stamp past what a float holds): an extra, as the viewer is, which costs the
    song nothing else."""
    from caracole.lyrics import song_lyrics, synced_lines

    try:
        lyrics = song_lyrics(song)
        return tuple(synced_lines(lyrics.synced)) if lyrics is not None and lyrics.synced else ()
    except (TypeError, ValueError, OverflowError, RecursionError):
        return ()


# --- the versions kept beside the sheet: a viewer each ----------------------------------


def _versions_data(conn: sqlite3.Connection, versions: list[SheetVersion], one: KeptFile | None, *,
                   pinned: bool = False) -> dict[str, Any] | None:
    """What every viewer of the song says of its UG chords versions: ``sheet_versions.as_data``, its
    ``total`` every version listed (gone ones too), each entry's ``coverage`` (how much of the lyrics it has, None for
    one never scored), ``sheet``, the provider of the sheet the title
    opens ("ug", "lacuerda", "auto"; None when it keeps none), and ``pinned``, whether a ``[pin]`` of yours
    chooses it (``sheet_versions.sheet_pins``: what ``caracole versions --clear`` takes out, so the viewer
    offers Let caracole pick). None when UG lists no chords version of the song: then no viewer has a
    ``versions`` (and shows no switcher)."""
    if not versions:
        return None
    provider = get_version(conn, one.version_id).provider if one is not None else None
    data = as_data(versions, len(versions))
    listed = [{**entry, "coverage": v.coverage} for v, entry in zip(versions, data["list"], strict=True)]
    return {**data, "list": listed, "sheet": provider, "pinned": pinned}


# What a song keeps to play from beside its chord sheet, as its library card names it (library_page.py ``_label``,
# library_assets/card.js ``things``): its kinds in the card's order, a kind's files by these names, the scores' formats
# by their extension, in the order the card lists them (library_page._SCORE_FORMATS', which test_render_kinds.py holds
# equal to this copy, and inbox.SCORE_EXTENSIONS').
_KINDS = ("guitar", "tab", "harmonica", "gametab", "score")
_KIND_GUITAR = re.compile(r"guitar-(\d+)(\.[A-Za-z0-9]+)")
_KIND_SCORE = re.compile(r"score-(\d+)(\.[a-z]+)")
_SCORE_FORMATS = {".mscz": "MuseScore", ".mxl": "MusicXML", ".musicxml": "MusicXML", ".pdf": "PDF", ".mid": "MIDI",
                  ".midi": "MIDI"}
_TAB = "tab.txt"  # UG's text tab (ug/fetch.py)


def _kinds_data(conn: sqlite3.Connection, song: Song, files: Mapping[str, KeptFile],
                tabs: list[HarmonicaFile]) -> dict[str, Any]:
    """What every viewer of the song says of what it keeps to play from (its data's ``kinds``), as its library card
    names it: ``sheet``, its chord sheet's kind ("ukulele" for one of UG's Ukulele Chords,
    ``sheet_versions.sheet_kind``; "sheet" for any other; None for none); ``page``, the viewer its sheet opens in
    ("sheet.html" with a human sheet, else "sheet (auto).html", else None); and ``groups``, each other kind
    (``_KINDS``) of its kept ``files`` (``kept_files``) it keeps one of, in the card's order: ``guitar``
    (``inbox.guitar_files``), ``tab`` (UG's text tab), ``harmonica`` (its harmonica ``tabs``), ``gametab`` and
    ``score`` (inbox.py's formats). Each group's ``items``, in the card's order (by N, then by name; a score's formats
    by N, then in ``_SCORE_FORMATS``' order, inbox.SCORE_EXTENSIONS': library_page.py ``_numbered`` and ``_scores``),
    are ``{"name", "label"}``, the card's label ("Guitar Pro 1 · gtptabs", "Power Tab 2", "Guitar tab · UG",
    "Score 1 (PDF)"), with the source its version came from as ``icons.SOURCES`` names it (none for the inbox, nor for
    a score, as the card's); a Guitar Pro or Power Tab file's with its ``browser`` (``GuitarFile.in_browser``) and its
    ``download``, the name it downloads under (download_names.py), as a score's but a PDF's; a harmonica tab's with its
    ``page``, written beside it (``_render_harmonica``)."""

    def said(label: str, kept: KeptFile) -> str:
        provider = get_version(conn, kept.version_id).provider
        return f"{label} · {SOURCES[provider].name}" if provider in SOURCES and provider != INBOX else label

    def download(name: str) -> str:
        return download_name(song.artist, clean_title(song.title), name)

    # Each item by (N, then its place among a score's formats, 0 for the other kinds, then its name)
    found: dict[str, list[tuple[int, int, str, dict[str, Any]]]] = {kind: [] for kind in _KINDS}
    for f in guitar_files(conn, song.id):
        if f.name in files and (m := _KIND_GUITAR.fullmatch(f.name)):
            kind = "Power Tab" if m.group(2).lower() == ".ptb" else "Guitar Pro"
            found["guitar"].append((int(m.group(1)), 0, f.name, {
                "name": f.name, "label": said(f"{kind} {m.group(1)}", files[f.name]), "browser": f.in_browser,
                "download": download(f.name)}))
    if _TAB in files:
        found["tab"].append((0, 0, _TAB, {"name": _TAB, "label": said("Guitar tab", files[_TAB])}))
    for t in tabs:
        if t.name in files and (m := HARMONICA_FILE.fullmatch(t.name)):
            found["harmonica"].append((int(m.group(1)), 0, t.name, {
                "name": t.name, "label": said(f"Harmonica tab {m.group(1)}", files[t.name]), "page": t.page}))
    for name, kept in files.items():
        if m := GAMETAB_FILE.fullmatch(name):
            found["gametab"].append((int(m.group(1)), 0, name, {
                "name": name, "label": said(f"Game music tab {m.group(1)}", kept)}))
        elif (m := _KIND_SCORE.fullmatch(name)) and m.group(2) in _SCORE_FORMATS:
            found["score"].append((int(m.group(1)), list(_SCORE_FORMATS).index(m.group(2)), name, {
                "name": name, "label": f"Score {m.group(1)} ({_SCORE_FORMATS[m.group(2)]})",
                **({} if m.group(2) == ".pdf" else {"download": download(name)})}))
    groups = [{"kind": kind, "items": [item for *_, item in sorted(items, key=lambda each: each[:3])]}
              for kind, items in found.items() if items]
    human, auto = files.get(HUMAN_SHEET), files.get(AUTO_SHEET)
    sheet = None if human is None and auto is None else "ukulele" if sheet_kind(conn, song.id) == "ukulele" else "sheet"
    page = HUMAN_OUTPUTS[2] if human is not None else AUTO_OUTPUTS[2] if auto is not None else None
    return {"sheet": sheet, "page": page, "groups": groups}


def _on_page(listed: dict[str, Any] | None, tab: str | None) -> dict[str, Any] | None:
    """``listed`` as one page holds it: each entry's ``this`` says whether it is the page's own (``tab``'s;
    with None, the page of a sheet that is none of them, a LaCuerda or an auto sheet)."""
    if listed is None:
        return None
    return {**listed, "list": [{**v, "this": tab is not None and v["tab"] == tab} for v in listed["list"]]}


def _render_versions(turn: _Turn, cfg: Config, files: Mapping[str, KeptFile],
                     versions: list[SheetVersion], listed: dict[str, Any] | None,
                     guitar: tuple[str, ...] = (), kinds: Mapping[str, Any] | None = None,
                     timed: tuple[tuple[float, str], ...] = ()) -> None:
    """Write a viewer page for each version kept beside the sheet, ``version-<tab>.html`` (its ``page``),
    from its ``version-<tab>.json`` as the sheet's is from sheet.json, and no ChordPro file or PDF. It offers
    no export: an export is made from the sheet ``export_viewer`` names, so this page's would be the one's PDF.
    Each page starts as the version is written, in its own key (``keys.sheet_key``), names what else the song keeps
    as the sheet's viewer does (``kinds``, ``_kinds_data``), lights its own lines by the song's ``timed`` lyrics
    (``_timed_lyrics``), and is written and recorded as every page is (``_Turn.page``).

    The page of a version no longer kept (the fetch let it go) goes while it still holds what caracole wrote
    (``_forget_written``): one changed since, on a synced device, stays, and is forgotten. A page that can't
    be made (its JSON unreadable, a bug) is logged as "no viewer for" and fails the song, as a sheet's viewer
    does; the last one written stays."""
    conn, song = turn.conn, turn.song
    folder = song_dir(cfg.library_dir, song)
    pages = {v.page: v for v in versions if v.page == version_names(v.tab_id)[2]}  # kept, and not the one
    for v in pages.values():
        _render_version(turn, cfg, folder, files, v, _on_page(listed, v.tab_id), guitar, kinds, timed)
    left = tuple(name for name in _written(conn, song.id) if tab_of(name) is not None and name not in pages)
    _forget_written(conn, song.id, left, folder)


def _render_version(turn: _Turn, cfg: Config, folder: Path, files: Mapping[str, KeptFile],
                    v: SheetVersion, listed: dict[str, Any] | None, guitar: tuple[str, ...] = (),
                    kinds: Mapping[str, Any] | None = None, timed: tuple[tuple[float, str], ...] = ()) -> None:
    """Write the kept version ``v``'s viewer page; the song's failure, logged, when it can't be made or written."""
    song = turn.song
    _, doc, page = version_names(v.tab_id)
    kept = files.get(doc)
    if kept is None:
        log.warning("no viewer for %s: %s isn't kept", song.display, doc)
        turn.viewer_failed = True
        return
    raw = get_version(turn.conn, kept.version_id).raw
    try:
        sheet = _ug_sheet(cfg.library_dir / kept.path, raw)
    except RenderError as e:
        log.warning("no viewer for %s: %s", song.display, e)
        turn.viewer_failed = True
        return
    found = sheet_key(raw, sheet.markup, sheet.capo)
    text = _chordpro_text(sheet.markup, title=clean_title(song.title), artist=song.artist,
                          key=sheet.key, capo=sheet.capo)
    _write_viewer(turn, text, folder / page, None, key=(found.key, found.source) if found else (None, None),
                  transpose=0, start=None, export=False, versions=listed, kinds=kinds, guitar=guitar, timed=timed)


# --- the harmonica tabs kept: a page each --------------------------------------------


def _tab_harps(cfg: Config, overrides: Overrides, song: Song, tabs: list[HarmonicaFile],
               files: Mapping[str, KeptFile], cho: str, key: tuple[str | None, str | None]) -> dict[str, int]:
    """The harp each harmonica tab the song keeps is played on, by its file's name, as its page chooses it with the
    song's chord sheet ``cho`` (in ``key``, keys.py's, and where it came from), the tab read as its page reads it
    (``overrides``' ``[harmonica]``, ``_harmonica_pin``): the one that plays with the record, else the one the tab's
    words name (harpfit.py ``Choice.tabs_harp``). A tab with neither, or whose text can't be read, has none: its
    sheet's overlay starts on harp.py's first harp."""
    out: dict[str, int] = {}
    for tab in tabs:
        kept = files.get(tab.name)
        if kept is None:
            continue
        try:
            text = read_regular(cfg.library_dir / kept.path).decode("utf-8", errors="replace")
            pin = _harmonica_pin(overrides, song, tab)
            read = parse_tab(text, harp=tab.harp, notation=pinned_tab(pin, text) if pin is not None else None)
            found = harpfit.choose(read, cho=cho, key=key[0], key_source=key[1], page_key=tab.key)
        except OSError:
            continue  # its page says why (_render_harmonica)
        except Exception:  # a tab the overlay can't read must never cost the sheet's viewer
            log.warning("%s: cannot tell the harp %s plays on", song.display, tab.name, exc_info=True)
            continue
        if found.tabs_harp is not None:
            out[tab.name] = found.tabs_harp
    return out



def _harmonica_pin(overrides: Overrides, song: Song, tab: HarmonicaFile) -> str | Mapping[str, str] | None:
    """How overrides.toml's ``[harmonica]`` has the song's tab read, or None: as caracole guesses."""
    return overrides.harmonica.get(song.key, {}).get(tab.name)


def _render_harmonica(turn: _Turn, cfg: Config, overrides: Overrides, folder: Path,
                      tabs: list[HarmonicaFile], files: Mapping[str, KeptFile],
                      sheet: tuple[str, tuple[str | None, str | None]] | None, back: str | None,
                      listed: dict[str, Any] | None = None, kinds: Mapping[str, Any] | None = None) -> None:
    """Write a page for each harmonica tab the song keeps (harptabs_fetch.py), ``harmonica-N.html`` beside its
    ``harmonica-N.txt`` (viewer/harptab_page.py), from the tab's text and what its version says of it (its page, its
    key, its harp, its difficulty, its views, its rating), read as overrides.toml's ``[harmonica]`` has it, else as
    caracole guesses, with the song's chord sheet ``sheet`` (its ChordPro and its key as
    keys.py found it: the human one, else the auto one), for the harp that plays with the record. ``back`` names the
    song's sheet viewer, which its ‹ opens (named Chord sheet). Its version line names the song's UG chords versions
    (``listed``, ``_versions_data``, none of them the page's: ``_on_page`` with no tab) and what else it keeps
    (``kinds``, ``_kinds_data``), as its sheet's viewer does. Each page is written and recorded as every page is
    (``_Turn.page``).

    The page of a tab no longer kept, or whose text is no longer in the folder (deleted on a synced device), goes
    while it still holds what caracole wrote (``_forget_written``). A page that can't be made or written (its text
    read through a link, a bug) is logged as "no viewer for" and fails the song, as a sheet's viewer does; the last
    one written stays."""
    conn, song = turn.conn, turn.song
    cho, (key, key_source) = sheet if sheet is not None else (None, (None, None))
    pages: set[str] = set()
    for tab in tabs:
        kept = files.get(tab.name)
        if kept is None or not tab.page:
            continue
        try:
            text = read_regular(cfg.library_dir / kept.path).decode("utf-8", errors="replace")
        except FileNotFoundError:  # deleted from the folder: its page goes too
            continue
        except OSError as e:
            log.warning("no viewer for %s: cannot read %s: %s", song.display, tab.name, e)
            pages.add(tab.page)
            turn.viewer_failed = True
            continue
        pages.add(tab.page)
        version = get_version(conn, kept.version_id)
        raw = version.raw if isinstance(version.raw, dict) else {}
        given = {"title": clean_title(song.title), "artist": song.artist, "tab_file": tab.name, "url": version.url,
                 "page_key": tab.key, "harp": tab.harp, "pin": _harmonica_pin(overrides, song, tab), "facts": raw,
                 "cho": cho, "key": key, "key_source": key_source, "back": back, "versions": _on_page(listed, None),
                 "kinds": kinds}
        turn.page(folder / tab.page, _inputs(text, given), build_harmonica_viewer, text, **given)
    left = tuple(name for name in _written(conn, song.id) if HARMONICA_PAGE.fullmatch(name) and name not in pages)
    _forget_written(conn, song.id, left, folder)


# --- an export: the sheet's PDF in another version ------------------------------------


# What of a viewer's address names where the song is played (viewer/version.py), besides its text size and the rest
_VERSION_NAMES = frozenset({"t", "mode", "capo", "alt", "at"})


def own_version(overrides: Overrides, song: Song, cho: str, key: str | None, key_source: str | None = None) -> Version:
    """The song's own version on its sheet ``cho`` (its ChordPro as caracole writes it; ``key``, the sheet's,
    ``keys.sheet_keys``, and ``key_source`` where it came from), where its PDF, its viewer and its songbooks
    start: its ``[version]`` ("Make this my version"), else its ``[transpose]`` alone, else the sheet as written
    (``Version()``).

    A ``[version]`` kept by its key (``key=Gm&mode=dorian&capo=0``, as Make this my version writes it) plays in
    that key on whatever sheet the song has, by a songbook setting's rule, its chords read in the notes of the
    sheet's key (``version.in_key``): as written on a
    sheet with no key, or one the viewer's code can't read (a bug, logged with its traceback). One without a key
    (``t=2&mode=dorian``, as caracole wrote it before) is a move from the sheet, as the viewer's address writes
    it, at the song's ``[transpose]`` when it names no ``t``."""
    own = _own(overrides, song)
    if isinstance(own, Version):
        return own
    try:
        return in_key(own, cho, key=viewer_key(cho, key, key_source), capo_sheet=parse_sheet(cho).capo)
    except Exception:  # a sheet the viewer's code can't read (a bug) never stops the song's other files
        log.warning("%s: cannot place it in its own version", song.display, exc_info=True)
        return Version()


OWN_VERSIONS_KEY = "keys:own_versions"  # kv: the [version] entries rewritten for a letter alone read minor


def own_versions_upgraded(conn: sqlite3.Connection, cfg: Config, overrides: Overrides) -> Overrides:
    """``overrides`` with the song's own versions as they play now, after the upgrade that reads a tab's letter
    alone as its minor key where the chords say so (``keys.INFO_VERSION`` 2): once, overrides.toml's ``[version]``
    entries kept by a major key named by its letter alone (``key=B&capo=2``), made while caracole read such a sheet
    as major, are rewritten in the minor key that plays the sheet where they did (``key=Bm&capo=2``: its parallel
    minor; for a tab that named the sound, a capo above the shapes, the minor key as far from the shapes as the
    entry was), the rest of each entry, and of the file, as it was (``overrides.add_version``). Only an entry that no
    longer plays where it did is rewritten: one whose key's notes read the sheet the same either way (a relative
    minor) stays. kv ``keys:own_versions`` records what was rewritten, ``{song key: [entry, new entry]}``, so a copy
    of the file read before (a caller's ``overrides``) is played as the file is now; with no record, the file is
    read again and rewritten first. A file that can't be read or written leaves no record: the next pass tries
    again, and finds an entry rewritten already (a pass cut short) to be as it should.

    Called before every song's PDFs and viewers (``render_all``) and songbooks (``songbook.render_songbooks``), which
    play each song in its own version."""
    record = kv_get_json(conn, OWN_VERSIONS_KEY)
    if not isinstance(record, Mapping):
        rewritten = _rewrite_own_versions(conn, cfg)
        if rewritten is None:
            return overrides
        record = {"rewritten": rewritten}
        kv_set_json(conn, OWN_VERSIONS_KEY, record)
    rewritten = record.get("rewritten")
    if not isinstance(rewritten, Mapping):
        return overrides
    version = dict(overrides.version)
    for key, pair in rewritten.items():
        if isinstance(pair, list) and len(pair) == 2 and version.get(key) == pair[0] and isinstance(pair[1], str):
            version[key] = pair[1]
    return overrides if version == dict(overrides.version) else replace(overrides, version=version)


def _rewrite_own_versions(conn: sqlite3.Connection, cfg: Config) -> dict[str, list[str]] | None:
    """Rewrite the ``[version]`` entries ``own_versions_upgraded`` rewrites, in overrides.toml as it is now; return
    what was rewritten, or None when the file can't be read or written."""
    try:
        current = load_overrides(cfg.overrides_file)
    except (OverridesError, OSError) as e:
        log.info("overrides.toml can't be read (%s): its own versions are looked at again next time", e)
        return None
    songs = {s.key: s for s in list_songs(conn)} if current.version else {}
    rewritten: dict[str, list[str]] = {}
    for key, entry in current.version.items():
        song = songs.get(key)
        new = _minor_entry(conn, cfg, song, entry) if song is not None else None
        if new is None:
            continue
        try:
            add_version(cfg.overrides_file, song.display, new)
        except (OverridesError, OSError) as e:
            log.warning("%s: can't write its own version in its minor key (%s): tried again next time", song.display, e)
            return None
        log.info("%s: your version %s is %s now, as its sheet is read in a minor key", song.display, entry, new)
        rewritten[key] = [entry, new]
    return rewritten


_LETTER = re.compile(r"[A-G][#b]?")


def _minor_entry(conn: sqlite3.Connection, cfg: Config, song: Song, entry: str) -> str | None:
    """The song's ``[version]`` ``entry`` in the minor key that plays its human sheet where it played while caracole
    read the tab's letter alone as major (``own_versions_upgraded``), or None for one to leave as it is."""
    parts = entry.split("&")
    at = next((n for n, part in enumerate(parts) if part.partition("=")[0] == "key"), None)
    if at is None or "t" in {part.partition("=")[0] for part in parts}:
        return None
    named = parts[at].partition("=")[2]
    try:
        kept = key_version(entry)
        if kept is None or not _LETTER.fullmatch(unquote(named, errors="strict")):
            return None  # a key named with its mode: as named
        letter = letter_alone(conn, cfg.library_dir, song)
        human = next((f for f in kept_files(conn, song.id) if f.name == HUMAN_SHEET), None)
        if letter is None or human is None:
            return None
        text = _sheet_cho(song, _human_sheet(conn, cfg.library_dir, human))
        before, now = viewer_key(text, letter, "tab"), viewer_key(text, *_key_of(sheet_keys(conn, cfg.library_dir,
                                                                                               song)[0]))
        if before is None or now is None or (before.mode, now.mode) != ("ionian", "aeolian"):
            return None
        capo = parse_sheet(text).capo
        was = in_key(kept, text, key=before, capo_sheet=capo)
        if _where(in_key(kept, text, key=now, capo_sheet=capo)) == _where(was):
            return None
        tonic = (kept.key.tonic + now.tonic - before.tonic) % 12
        parts[at] = f"key={named}m" if tonic == kept.key.tonic else f"key={key_name(Key(tonic, 'aeolian'))}"
        new = "&".join(parts)
        moved = key_version(new)
        if moved is None or _where(in_key(moved, text, key=now, capo_sheet=capo)) != _where(was):
            return None
        return new
    except (RenderError, ValueError, UnicodeDecodeError):
        return None
    except Exception:  # a sheet the viewer's code can't read (a bug) leaves the entry as it is
        log.warning("%s: can't tell where its own version played", song.display, exc_info=True)
        return None


def _where(v: Version) -> tuple[int, str | None, int | None, str | None]:
    """Where a version plays the sheet: its move, its mode, its capo and its instrument."""
    return v.t, v.mode, v.capo, v.inst


def _own(overrides: Overrides, song: Song) -> Version | KeyVersion:
    """The song's own version as overrides.toml holds it: kept by its key (``KeyVersion``), which each sheet
    places, or a move from the sheet (``own_version``)."""
    transpose = overrides.transpose.get(song.key, 0)
    query = overrides.version.get(song.key)
    if query is None:
        return Version(t=transpose)
    if (kept := key_version(query)) is not None:
        return kept
    version = version_from_query(query)
    return version if "t" in _names(query) else replace(version, t=transpose)


def _say_if_keyless(overrides: Overrides, song: Song, cho: str, key: str | None, pdf: str) -> None:
    """Log, as a PDF is made, that it is as written where the song's own version is kept by a key (``KeyVersion``)
    its sheet ``cho`` has none to place by: no chord caracole can read, none to estimate one from."""
    own = _own(overrides, song)
    if isinstance(own, KeyVersion) and _no_key(cho, key):
        log.warning("%s: %s is as written, not in your version (%s): its sheet has no key caracole can read",
                    song.display, pdf, own.label())


def _no_key(cho: str, key: str | None) -> bool:
    try:
        return viewer_key(cho, key) is None
    except Exception:  # a bug in the viewer's code: said where it stopped the version (own_version)
        return False


def keeps_key(overrides: Overrides, song: Song) -> bool:
    """Whether the song's own version is kept by its key (a ``[version]`` with one), which a sheet with no key
    can't take: it is then as written, and a songbook says so (``songbook.KEY_UNKNOWN``)."""
    return isinstance(_own(overrides, song), KeyVersion)


def pdf_transpose(conn: sqlite3.Connection, overrides: Overrides, song: Song) -> int:
    """How many semitones the song's PDF is moved by, as its line on the library page says: its own version's
    ``t``, which needs no sheet (``own_version``); for one kept by its key, which moves each sheet by its own, the
    PDF's as it was last made (kv ``render:<song id>``), 0 before it is made."""
    own = _own(overrides, song)
    if isinstance(own, Version):
        return own.t
    made = kv_get_json(conn, _state_key(song.id))
    t = made.get("transpose") if isinstance(made, Mapping) else None
    return t if isinstance(t, int) and not isinstance(t, bool) else 0


def on_the_guitar(v: Version) -> Version:
    """The version ``v`` as the song's own PDF plays it: on the guitar, whatever instrument ``v`` is on (its viewer
    starts there; another instrument's PDF is an export's or a songbook's), without the shapes chosen on that one."""
    return v if v.inst is None and v.variant is None else replace(v, inst=None, variant=None, at={})


def _names(query: str) -> set[str]:
    """The names an address's query or fragment holds, as the viewer's URLSearchParams reads them."""
    return {name for name, _ in parse_qsl(query[1:] if query[:1] in ("#", "?") else query, keep_blank_values=True)}


def export_version(query: str, own: Version) -> Version:
    """The version an address ``query`` holds (``version_from_query``), for an export, as the viewer reads its
    own address: one that names none of the version (its ``t``, ``mode``, ``capo``, ``alt`` or ``at``) is the
    song's own, ``own`` (``ExportSheet.own``), where the viewer starts, and one that names no ``t`` is at the own
    version's, which the viewer leaves out of its address. Its instrument is the one ``inst`` names (the guitar's
    too: ``inst=guitar``, which the viewer writes when the song's own is on another); with none named, the own
    version's where the address names none of the version, else the guitar; with it the variant ``var`` names of
    it (none named: the instrument's default)."""
    names = _names(query)
    version = version_from_query(query)
    if not names & _VERSION_NAMES:
        return own if "inst" not in names else replace(own, inst=version.inst, variant=version.variant,
                                                       at={} if version.inst != own.inst else own.at)
    return version if "t" in names else replace(version, t=own.t)


@dataclass(frozen=True)
class ExportSheet:
    """The sheet the song's exports are made from (``export_viewer``: the human one, else the auto one), read once
    for what a request asks of it (``export_sheet``): its ChordPro text, its key (``keys.sheet_keys``), and the key
    of its shapes and its capo as its viewer reads them. Its methods raise RenderError for a sheet the viewer's code
    can't read (a bug)."""

    song: Song
    text: str
    found: SongKey | None
    shapes: Key | None
    capo: int | None

    def own(self, overrides: Overrides) -> Version:
        """The song's own version (``own_version``) on this sheet, where its viewer starts."""
        return own_version(overrides, self.song, self.text, *_key_of(self.found))

    def label(self, v: Version, *, traditional: bool = False) -> str:
        """The name of the version ``v`` of this sheet ("G Dorian, capo 0"), as its export is recorded under; in
        Traditional characters (``traditional``), for a sheet whose words are Chinese, it says so ("G Dorian, capo 0,
        Traditional")."""
        named = self._read(lambda: version_label(v, self.shapes, self.capo))
        return f"{named}, {TRADITIONAL}" if traditional and self.chinese() else named

    def chinese(self) -> bool:
        """Whether this sheet's words are Chinese, so that an export of it is in the characters its viewer shows them
        in (``page.written_script``)."""
        return self._read(lambda: written_script(self.text) is not None)

    def query(self, v: Version, *, traditional: bool = False) -> str:
        """The version ``v`` as an export's address (``export_query``), ``trad=1`` in it for one in Traditional
        characters of a sheet whose words are Chinese."""
        return export_query(v, traditional=traditional and self.chinese())

    def entry(self, v: Version) -> str:
        """The ``[version]`` entry Make this my version writes for the version ``v`` of this sheet: ``v`` kept by its
        key (``version.version_entry``: ``key=Gm&mode=dorian&capo=0``), so that a sheet in another key in its place
        plays there too; for a sheet with no key, a move from it, as an address that names its ``t``
        (``export_query``), which the song's ``[transpose]`` never takes the place of. Two versions with one entry
        play this sheet alike. No variant is kept: the instrument's alone, the player's on a page."""
        v = replace(v, variant=None)
        found = self._read(lambda: version_entry(v, self.text, key=self.shapes, capo_sheet=self.capo))
        return export_query(v) if found is None else found

    def kept(self, v: Version, overrides: Overrides) -> str | None:
        """What Make this my version leaves in the song's ``[version]`` for ``v`` (``entry``), or None where ``v``
        plays this sheet where the song plays without one (its ``[transpose]``, else as written): the entry goes,
        and the song follows its sheet again."""
        entry = self.entry(v)
        return None if entry == self.entry(Version(t=overrides.transpose.get(self.song.key, 0))) else entry

    def _read(self, read):
        try:
            return read()
        except Exception as e:
            raise RenderError(f"cannot read the sheet: {type(e).__name__}: {e}") from e


def export_sheet(conn: sqlite3.Connection, cfg: Config, song: Song) -> ExportSheet:
    """The sheet the song's exports are made from, as its viewer reads it (``ExportSheet``). Raises RenderError
    when the song keeps no sheet, or keeps one the viewer's code can't read (a bug)."""
    _, text, found = _export_source(conn, cfg, song)
    try:
        shapes = viewer_key(text, *_key_of(found))
        capo = parse_sheet(text).capo
    except Exception as e:
        raise RenderError(f"cannot read the sheet: {type(e).__name__}: {e}") from e
    return ExportSheet(song, text, found, shapes, capo)


def export_query(v: Version, *, traditional: bool = False) -> str:
    """The version as an address that always says its ``t``, so reading it back needs no song; with
    ``traditional``, an export's in Traditional characters, ``trad=1`` last, as the viewer's address says it."""
    rest = [part for part in version_query(v).split("&") if part and not part.startswith("t=")]
    return "&".join([f"t={v.t}", *rest, *(["trad=1"] if traditional else [])])


TRADITIONAL = "Traditional"  # what an export's label says of one in Traditional characters


def export_traditional(query: str) -> bool:
    """Whether a viewer's address ``query`` shows its Chinese in Traditional characters (``trad=1``, the first
    ``trad`` as URLSearchParams.get reads it), for an export in them."""
    found = [value for name, value in parse_qsl(query[1:] if query[:1] in ("#", "?") else query,
                                                keep_blank_values=True) if name == "trad"]
    return bool(found) and found[0] == "1"


def export_viewer(conn: sqlite3.Connection, song: Song) -> str | None:
    """The viewer of the sheet the song's exports are made from: the human sheet's ("sheet.html"), else the auto
    sheet's ("sheet (auto).html"); None when it keeps no sheet. An auto sheet kept beside a human one shows
    other chords, so its viewer offers no export (``_render_song``), and caracole serve refuses one from it."""
    names = {f.name for f in kept_files(conn, song.id)}
    if HUMAN_SHEET in names:
        return HUMAN_OUTPUTS[2]
    return AUTO_OUTPUTS[2] if AUTO_SHEET in names else None


def _export_source(conn: sqlite3.Connection, cfg: Config, song: Song):
    """The sheet an export is made from (the human one, else the auto one: ``export_viewer``), its ChordPro text
    and its key. Raises RenderError when the song keeps no sheet."""
    files = {f.name: f for f in kept_files(conn, song.id)}
    if (kept := files.get(HUMAN_SHEET)) is not None:
        sheet = _human_sheet(conn, cfg.library_dir, kept)
    elif (kept := files.get(AUTO_SHEET)) is not None:
        sheet = _auto_sheet(conn, cfg.library_dir, kept)
    else:
        raise RenderError(f"{song.display} keeps no sheet to export")
    found = sheet_keys(conn, cfg.library_dir, song)[1 if sheet.auto else 0]
    return sheet, _sheet_cho(song, sheet), found


def _key_of(found: SongKey | None) -> tuple[str | None, str | None]:
    """A sheet's key as ``keys.sheet_keys`` finds it, and where it came from (its ``source``), for the viewer's code
    (``page.viewer_key``): (None, None) for none."""
    return (found.key, found.source) if found is not None else (None, None)


def _sheet_cho(song: Song, sheet: _Sheet, *, credit: bool = True) -> str:
    """The ChordPro text of one of the song's sheets, as ``sheet.cho`` (or ``sheet (auto).cho``) is written: an auto
    sheet's credit its first line; without ``credit``, none (its viewer's, which draws its video instead)."""
    markup = f"{sheet.credit}\n{sheet.markup}" if credit and sheet.credit else sheet.markup
    return _chordpro_text(markup, title=clean_title(song.title), artist=song.artist,
                          key=sheet.key, capo=sheet.capo, auto=sheet.auto)


def render_version(
    conn: sqlite3.Connection,
    cfg: Config,
    overrides: Overrides,
    song: Song,
    v: Version,
    *,
    runner: Runner = subprocess.run,
    force: bool = False,
    pdf_fonts: Any = _CONFIG,
    traditional: bool = False,
) -> Path:
    """Render the song's sheet in the version ``v`` (its key, capo, mode, chosen shapes and swaps, as the
    viewer shows it: ``apply_version``) to ``sheet (<label>).pdf`` in its folder, and return the path. A sheet whose
    words are Chinese is in Simplified characters, or in Traditional ones with ``traditional`` (its label then says
    so, ``ExportSheet.label``, and its query ``trad=1``), as its viewer showed them; another sheet is as written.

    The sheet is the human one, else the auto one. The export is recorded in kv ``render:export:<song id>``
    under its label (``version_label``): {"pdf", "query", "source_sha", "style", "printed_sha", "pdf_text",
    "font", "fonts", "pdf_sha256", "pdf_size"}; another export with the same label replaces the file and the record,
    and one whose record says it was made from this very text and is still on disk is not rendered again
    (unless ``force``). A render pass remakes the exports whose sheet or style changed (``_remake_exports``).
    It is set in the PDF fonts ``pdf_fonts`` hands over (a pass's), else ``cfg``'s when chordpro can use them.
    Raises RenderError: no sheet kept, a sheet that can't be read or made, a CJK font needed and missing, or
    chordpro failing.
    """
    made = _export_text(conn, cfg, song, v, pdf_fonts, traditional=traditional)
    pdf = song_dir(cfg.library_dir, song) / made.name
    state = {
        "pdf": pdf.name,
        "query": export_query(v, traditional=made.traditional),
        "source_sha": hashlib.sha256(made.text.encode("utf-8")).hexdigest(),
        "style": _style(),
        "pdf_text": PDF_TEXT_VERSION,
        "printed_sha": hashlib.sha256(made.printed.encode("utf-8")).hexdigest(),
        "font": str(made.font) if made.font else None,
        "fonts": _fonts_record(made.fonts),
    }
    key = f"{EXPORT_KV}{song.id}"
    record = kv_get_json(conn, key)
    record = {k: e for k, e in record.items() if isinstance(e, Mapping)} if isinstance(record, Mapping) else {}
    if not force and _up_to_date(pdf, record.get(made.label), state):
        return pdf
    sha, size = _render_into(made.printed, pdf, work_dir=cfg.cache_dir, chordpro_bin=cfg.chordpro_bin,
                             font_file=made.font, fonts=made.fonts, runner=runner)
    # The label names the file, so another label never names the same one; a name that sorts the same
    # after safe_name is the same file, and its older record goes.
    record = {k: e for k, e in record.items() if e.get("pdf") != pdf.name}
    record[made.label] = {**state, "pdf_sha256": sha, "pdf_size": size}
    kv_set_json(conn, key, record)
    return pdf


def version_pdf(
    conn: sqlite3.Connection,
    cfg: Config,
    song: Song,
    v: Version,
    *,
    runner: Runner = subprocess.run,
    pdf_fonts: Any = _CONFIG,
    traditional: bool = False,
) -> tuple[str, bytes]:
    """The PDF ``render_version`` makes of the song's sheet in the version ``v`` (in Traditional characters with
    ``traditional``, a Chinese sheet's), as its label ("A Major, capo 0", "A Major, capo 0, Traditional")
    and its bytes, for caracole serve's Export PDF to download at once: made in a private folder under the cache
    (``_render_bytes``) and written nowhere else, recorded nowhere, no lock taken, so two at once never meet. Raises
    RenderError as ``render_version`` does."""
    made = _export_text(conn, cfg, song, v, pdf_fonts, traditional=traditional)
    data = _render_bytes(made.printed, made.name, work_dir=cfg.cache_dir, chordpro_bin=cfg.chordpro_bin,
                         font_file=made.font, fonts=made.fonts, runner=runner)
    return made.label, data


@dataclass(frozen=True)
class _ExportText:
    """What an export's PDF is made from (``_export_text``): the sheet's ChordPro text, the version's label and the
    PDF's name by it, the text chordpro prints, and the fonts it prints it in; and whether it is in Traditional
    characters (a Chinese sheet's, asked so)."""

    text: str
    label: str
    printed: str
    font: Path | None
    fonts: PdfFonts | None
    traditional: bool = False

    @property
    def name(self) -> str:
        return f"sheet ({safe_name(self.label)}).pdf"


def _export_text(conn: sqlite3.Connection, cfg: Config, song: Song, v: Version, pdf_fonts: Any, *,
                 traditional: bool = False) -> _ExportText:
    """The text an export of the song's sheet in the version ``v`` prints, in the PDF fonts ``pdf_fonts`` hands over,
    else ``cfg``'s when chordpro can use them (``render_version``, ``version_pdf``); a Chinese sheet's in Simplified
    characters, or in Traditional ones with ``traditional``, its label then saying so; another sheet's as written.
    RenderError: no sheet kept, a sheet that can't be read or made, or a CJK font needed and missing."""
    _, text, found = _export_source(conn, cfg, song)
    fonts = _pdf_fonts(cfg.pdf_fonts)[0] if pdf_fonts is _CONFIG else pdf_fonts
    try:
        shapes = viewer_key(text, *_key_of(found))
        capo = parse_sheet(text).capo
        written = written_script(text)
        traditional = traditional and written is not None
        label = version_label(v, shapes, capo) + (f", {TRADITIONAL}" if traditional else "")
        printed = _in_script(_version_text(text, v, shapes, capo, fonts=fonts), written,
                             "traditional" if traditional else "simplified")
    except Exception as e:  # a sheet the viewer's code can't read
        log.warning("%s: cannot make the export %s", song.display, version_query(v), exc_info=True)
        raise RenderError(f"cannot make the export: {type(e).__name__}: {e}") from e
    font, lost = pdf_font(printed, _cjk_font(cfg.cjk_font)[0], fonts)
    made = _ExportText(text, label, printed, font, fonts, traditional)
    if lost is not None:
        raise RenderError(f"{made.name} needs a CJK font: {FONT_HINT}")
    return made


def _remake_exports(conn: sqlite3.Connection, cfg: Config, overrides: Overrides, song: Song, *,
                    cjk_font: Path | None, runner: Runner, force: bool, fonts: PdfFonts | None = None) -> None:
    """Render the song's exports again that its sheet, the style or the viewer's theory changed; the others
    are left (``render_version``). One that can't be made is logged, and the rest go on.

    An export whose version is named otherwise now (a sheet in another key or capo took the old one's place, an
    auto sheet's key was heard again) is made under its new name, and the PDF under the old one goes with its
    record (``_drop_export``)."""
    record = kv_get_json(conn, f"{EXPORT_KV}{song.id}")
    if not isinstance(record, Mapping):
        return
    for label, entry in list(record.items()):
        query = entry.get("query") if isinstance(entry, Mapping) else None
        if not isinstance(query, str):
            continue
        try:
            pdf = render_version(conn, cfg, overrides, song, version_from_query(query), runner=runner, force=force,
                                 pdf_fonts=fonts, traditional=export_traditional(query))
        except (RenderError, OSError) as e:
            log.warning("no export for %s (%s): %s", song.display, query, e)
            continue
        if pdf.name != entry.get("pdf"):
            _drop_export(conn, cfg.library_dir, song, label, entry)


def _drop_export(conn: sqlite3.Connection, library_dir: Path, song: Song, label: str, entry: Mapping[str, Any]) -> None:
    """Forget the export recorded under ``label`` as ``entry``, made again under another name, and delete its PDF
    while it holds what caracole wrote (``_delete_as_written``). Neither when another export has taken that
    label or that file since: two exports can swap names."""
    key = f"{EXPORT_KV}{song.id}"
    record = kv_get_json(conn, key)
    record = {k: e for k, e in record.items() if isinstance(e, Mapping)} if isinstance(record, Mapping) else {}
    if record.get(label) == entry:
        del record[label]
        if record:
            kv_set_json(conn, key, record)
        else:
            kv_delete(conn, key)
    name = entry.get("pdf")
    if isinstance(name, str) and is_export(name) and all(e.get("pdf") != name for e in record.values()):
        _delete_as_written(library_dir, song, name, entry.get("pdf_sha256"), entry.get("pdf_size"))


def _delete_as_written(library_dir: Path, song: Song, name: str, sha256: Any, size: Any) -> None:
    """Delete the file ``name`` in the song's folder while it holds what caracole wrote there (``sha256``,
    ``size``), as removal.py deletes: each folder opened from the library down and the file by name, none
    through a link. A file changed since (on a synced device, say) is yours and stays, and so does a link."""
    if not isinstance(sha256, str) or not isinstance(size, int) or "/" in name:
        return
    fds: list[int] = []
    try:
        fds.append(os.open(library_dir, os.O_RDONLY | os.O_DIRECTORY))
        for part in song_dir(library_dir, song).relative_to(library_dir).parts:
            fds.append(os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fds[-1]))
        with open(open_regular(Path(name), dir_fd=fds[-1]), "rb") as f:
            if os.fstat(f.fileno()).st_size != size or hashlib.file_digest(f, "sha256").hexdigest() != sha256:
                return
        os.unlink(name, dir_fd=fds[-1])
    except OSError as e:  # gone already, a link or no regular file in its place, a folder that is a link
        log.info("%s: the export %s stays (%s)", song.display, name, e)
    finally:
        for fd in fds:
            os.close(fd)


def _render_sheet(
    turn: _Turn,
    cfg: Config,
    folder: Path,
    kept: KeptFile,
    text: str,
    state_key: str,
    version: Version,
    *,
    start: str | None,
    cjk_font: Path | None,
    runner: Runner,
    force: bool,
    fonts: PdfFonts | None = None,
    key: tuple[str | None, str | None] = (None, None),
    export: bool = True,
    primary: bool = False,
    versions: dict[str, Any] | None = None,
    kinds: Mapping[str, Any] | None = None,
    guitar: tuple[str, ...] = (),
    harmonica: tuple[Mapping[str, Any], ...] = (),
    video: Mapping[str, Any] | None = None,
    viewer_text: str | None = None,
    timed: tuple[tuple[float, str], ...] = (),
    heard: Heard | None = None,
    shift: float = 0.0,
    model: str | None = None,
) -> tuple[_Done, _Done | None]:
    """Write one sheet's .cho, ``text`` (``_sheet_cho``), render its PDF in ``version`` unless kv ``state_key``
    says it is up to date, and, for a sheet whose words are Chinese, its PDF in Traditional characters beside it
    (``_render_traditional``: the sheet's own is in Simplified ones), then write its viewer (``_write_viewer``), which
    needs no PDF: a failed render, or a sheet waiting for a CJK font, still gets one. Return what came of the PDF,
    and of the Traditional one (None for a sheet in no Chinese). ``key`` is the sheet's (``keys.sheet_keys``); ``start``, the
    song's own version as the viewer's address writes it, where the viewer starts, or None for none;
    ``export``, whether the viewer offers an export (``export_viewer``); ``primary``, whether this is the
    song's sheet the library finds it by (its human one, else its auto one: ``_note_progressions``);
    ``versions``, the song's versions as this viewer lists them (``_on_page``), or None; ``kinds``, what else the song
    keeps to play from (``_kinds_data``), or None (an auto sheet beside a human one); ``guitar``, the names of the
    song's Guitar Pro files its viewer links; ``harmonica``, its harmonica tabs, which its viewer names; ``video``, the
    YouTube video an auto sheet's audio came from (``_video_data``), which its viewer draws, made from ``viewer_text``
    (the .cho without the credit's line that names it) in place of ``text``, as the record of what it plays is, so
    that each part the record names is the page's; ``timed``, the song's timed lyrics
    (``_timed_lyrics``), which its viewer matches to its lines; ``heard`` and ``shift``, an auto sheet's hearing and
    its lyrics' shift, which its viewer plays along with the song; ``model``, the model that heard its chords, which
    its viewer names.

    The PDF, the viewer and the records of the .cho are made from the text written, never read
    back: a synced device may write there a moment later."""
    conn, song = turn.conn, turn.song
    stem = Path(kept.name).stem
    cho = folder / f"{stem}.cho"
    data = text.encode("utf-8")
    _write_if_changed(cho, data)
    turn.then(lambda: _note_written(conn, song.id, cho.name, data))  # after the versions' pages, as they are recorded
    if primary:
        human = kept.name == HUMAN_SHEET
        _note_progressions(turn, viewer_text or text, *key, auto=not human,
                           provider=get_version(conn, kept.version_id).provider if human else None)
    pdf = folder / f"{stem}.pdf"
    twin = folder / TRADITIONAL_PDFS[kept.name]

    def viewer() -> None:
        _write_viewer(turn, viewer_text or text, folder / f"{stem}.html", pdf, key=key, transpose=version.t,
                      start=start, export=export, versions=versions, kinds=kinds, guitar=guitar, harmonica=harmonica,
                      twin=twin, video=video, timed=timed, heard=heard, shift=shift, model=model)

    try:
        done = _render_sheet_pdf(conn, cfg, song, text, pdf, state_key, on_the_guitar(version), key=key,
                                 cjk_font=cjk_font, fonts=fonts, runner=runner, force=force)
        traditional = _render_traditional(conn, cfg, song, text, twin, state_key, on_the_guitar(version), key=key,
                                          cjk_font=cjk_font, fonts=fonts, runner=runner, force=force)
    except RenderError:
        viewer()  # the PDF's error is the song's; the viewer's own, if any, is logged
        raise
    viewer()
    return done, traditional


def _render_traditional(conn: sqlite3.Connection, cfg: Config, song: Song, text: str, twin: Path, state_key: str,
                        version: Version, *, key: tuple[str | None, str | None], cjk_font: Path | None,
                        runner: Runner, force: bool, fonts: PdfFonts | None = None) -> _Done | None:
    """The sheet ``text``'s PDF in Traditional characters, ``twin`` (``songs.TRADITIONAL_PDFS``), for a sheet whose
    words are Chinese (``page.written_script``), recorded as its own PDF is, under kv ``<state_key>:trad``; for any
    other sheet, None, and a Traditional PDF caracole made of it before goes while it is as written."""
    traditional_key = f"{state_key}:trad"
    if written_script(text) is None:
        _drop_traditional(conn, twin.parent, traditional_key)
        return None
    return _render_sheet_pdf(conn, cfg, song, text, twin, traditional_key, version, key=key, cjk_font=cjk_font,
                             fonts=fonts, runner=runner, force=force, script="traditional")


def _drop_traditional(conn: sqlite3.Connection, folder: Path, key: str,
                      names: Collection[str] = tuple(TRADITIONAL_PDFS.values())) -> None:
    """Forget the Traditional PDF kv ``key`` records, and delete it while it holds what caracole wrote: only one of
    ``names`` (a record naming another is left alone). One changed since, on a synced device, is yours and stays."""
    record = kv_get_json(conn, key)
    if record is None:
        return
    name = record.get("pdf") if isinstance(record, Mapping) else None
    if isinstance(name, str) and name not in names:
        return
    if isinstance(name, str) and isinstance(sha := record.get("pdf_sha256"), str) and holds(
            folder / name, sha, record.get("pdf_size") if isinstance(record.get("pdf_size"), int) else None):
        (folder / name).unlink(missing_ok=True)
    kv_delete(conn, key)


def _note_progressions(turn: _Turn, text: str, key: str | None, key_source: str | None = None, *,
                       provider: str | None = None, auto: bool = False) -> None:
    """Record what the sheet ``text`` (the text its page is drawn from, so that each section's part is the page's)
    plays, in its key (``key``, from ``key_source``), for finding the song by its
    progressions (``progressions.sheet_progressions``, read by a worker; ``progressions.record``), with the human
    sheet's ``provider`` (None for the auto one, ``auto``, whose record says it was heard). An extra,
    as the viewer is: a sheet its code can't read leaves no record, logged with its traceback, and costs the song
    nothing else."""
    conn, song = turn.conn, turn.song
    read = turn.begin(lambda call: call(progressions.sheet_progressions, text, key, key_source, provider, auto=auto))

    def note() -> None:
        try:
            progressions.record(conn, song.id, read.result())
        except Exception:  # a bug in the theory must never cost the PDFs
            log.warning("no progressions for %s", song.display, exc_info=True)
            progressions.forget(conn, song.id)

    turn.then(note, read)


def _render_sheet_pdf(
    conn: sqlite3.Connection,
    cfg: Config,
    song: Song,
    text: str,
    pdf: Path,
    state_key: str,
    version: Version,
    *,
    key: tuple[str | None, str | None],
    cjk_font: Path | None,
    runner: Runner,
    force: bool,
    fonts: PdfFonts | None = None,
    script: str = "simplified",
) -> _Done:
    """Render the ChordPro ``text`` to ``pdf`` in ``version`` unless kv ``state_key`` says it is up to date:
    chordpro prints the PDF's own text (``_sheet_text``, in ``key``: the sheet's and where it came from), its Chinese
    in ``script``'s characters (``_in_script``), in the
    PDF fonts ``fonts``, and the CJK font is there when that text needs it (``pdf_font``). A text that can't be made (a bug in the viewer's code it runs) is a
    RenderError, logged with its traceback: this PDF fails, and the pass goes on."""
    try:
        written = written_script(text)
        printed = _in_script(_sheet_text(text, key=key[0], key_source=key[1], version=version, fonts=fonts),
                             written, script)
    except Exception as e:  # a sheet the viewer's code can't read must never cost the other PDFs
        log.warning("%s: cannot make the text of %s", song.display, pdf.name, exc_info=True)
        raise RenderError(f"cannot make the text of {pdf.name}: {type(e).__name__}: {e}") from e
    font, lost = pdf_font(printed, cjk_font, fonts)
    if lost is not None:
        return _Done("no font", missing=lost)
    state = {
        "source_sha": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "transpose": version.t,  # info.json's; the rest of the version is in the text printed
        "font": str(font) if font else None,
        "fonts": _fonts_record(fonts),
        "style": _style(),
        "pdf": pdf.name,
        "pdf_text": PDF_TEXT_VERSION,
        # What chordpro prints, made from more than the .cho: the sheet's key (an auto sheet's is
        # heard, in its version's data) and the viewer's theory and shapes, which a newer caracole changes
        "printed_sha": hashlib.sha256(printed.encode("utf-8")).hexdigest(),
        # A Chinese sheet's PDF, in the characters it is in; none for another, whose record is as it was
        **({"script": script} if written is not None else {}),
    }
    if not force and _up_to_date(pdf, kv_get_json(conn, state_key), state):
        return _Done("skipped")
    sha, size = _render_into(printed, pdf, work_dir=cfg.cache_dir, chordpro_bin=cfg.chordpro_bin, font_file=font,
                             fonts=fonts, runner=runner)
    kv_set_json(conn, state_key, {**state, "pdf_sha256": sha, "pdf_size": size})
    write_info(conn, cfg.library_dir, song)  # its "render" entry: the PDF, the transposition
    return _Done("rendered")


def chinese_songs(conn: sqlite3.Connection) -> set[int]:
    """The songs whose sheet's PDF (their human sheet's, else their auto sheet's) is a Chinese sheet's: its record
    names the characters it is in (``script``). The library page shows their names in the characters the viewer
    shows Chinese in (library_page.py), as their viewers do; another song's are as written."""
    rows = conn.execute("SELECT key FROM kv WHERE key GLOB 'render:[0-9]*' AND key NOT GLOB 'render:*:*' "
                        "AND json_valid(value) AND json_type(value, '$.script') = 'text'")
    return {int(key.removeprefix("render:")) for (key,) in rows if key.removeprefix("render:").isdigit()}


def _in_script(printed: str, written: str | None, script: str) -> str:
    """A PDF's text ``printed`` with its Chinese in ``script``'s characters, as its sheet's viewer shows it there
    (``hanzi.chordpro``), its sheet written in ``written`` (``page.written_script``); as it is for a sheet in no
    Chinese (``written`` None)."""
    return printed if written is None else hanzi.chordpro(printed, script, traditional=written == "traditional")


def _sheet_text(text: str, *, key: str | None, version: Version, key_source: str | None = None,
                fonts: PdfFonts | None = None, diagrams: bool = True) -> str:
    """The text chordpro prints of the sheet ``text`` in ``version``: the sheet as written (``Version()``) as it
    is (``_printed``), else in that version as its viewer shows it (``_version_text``), on its instrument.
    ``key`` is the sheet's (``keys.sheet_keys``), and ``key_source`` where it came from; ``fonts``, the PDF fonts
    its columns are levelled in (``pdf_text``); ``diagrams``, whether a fretted instrument's are drawn."""
    if version == Version() and diagrams:
        return _printed(text, key=key, key_source=key_source, capo=parse_sheet(text).capo, fonts=fonts)
    return _version_text(text, version, viewer_key(text, key, key_source), parse_sheet(text).capo, fonts=fonts,
                         diagrams=diagrams)


def _version_text(text: str, v: Version, shapes: Key | None, capo: int | None, *,
                  fonts: PdfFonts | None = None, diagrams: bool = True) -> str:
    """The text chordpro prints of the sheet ``text`` in the version ``v``: each chord named and shaped as the
    viewer shows it there (``apply_version``), then the PDF's own text of that (``pdf_text``), each chord's diagram
    the shape its ``{define}`` gives, with the key line of the shapes the version plays and its capo. A capo the
    sheet's notes name is printed only where the version plays its chords where the sheet writes them, at the
    sheet's capo: one that moves them or the capo plays them elsewhere (A shapes with the capo off a sheet whose
    notes say capo 2 sound A). ``shapes`` and ``capo`` are the sheet's, as its viewer reads them
    (``page.viewer_key``, its ``{capo}``). On the version's instrument (``v.inst``: pdf_text.py), its fretted
    shapes drawn unless not ``diagrams`` (a songbook's PDF draws one number of strings)."""
    played, played_capo = played_key(v, shapes, capo)
    in_place = v.t == 0 and played_capo == (capo or 0)  # no move: the chords' shift is t less the capo's move
    return _as_latin(pdf_text(apply_version(text, v, key=shapes, capo_sheet=capo), key=played, capo=played_capo,
                              notes_capo=in_place, defined=True, fonts=fonts, instrument=played_on(v),
                              variant=v.variant, diagrams=diagrams))


def _printed(text: str, *, key: str | None, capo: int | None, key_source: str | None = None,
             fonts: PdfFonts | None = None) -> str:
    """The text chordpro prints of the sheet ``text`` as written (``pdf_text``), with the key of its shapes as
    its viewer names it from ``key`` (the sheet's, ``keys.sheet_keys``, from ``key_source``), and the look-alike
    letters capitals can make written in Latin (``_as_latin``)."""
    return _as_latin(pdf_text(text, key=viewer_key(text, key, key_source), capo=capo, fonts=fonts))


def _write_viewer(turn: _Turn, text: str, page: Path, pdf: Path | None, *,
                  key: tuple[str | None, str | None],
                  transpose: int, start: str | None, export: bool = True,
                  versions: dict[str, Any] | None = None, kinds: Mapping[str, Any] | None = None,
                  guitar: tuple[str, ...] = (), harmonica: tuple[Mapping[str, Any], ...] = (),
                  twin: Path | None = None, video: Mapping[str, Any] | None = None,
                  timed: tuple[tuple[float, str], ...] = (), heard: Heard | None = None,
                  shift: float = 0.0, model: str | None = None) -> None:
    """Write the sheet's viewer (``viewer.build_viewer``, as every page is written: ``_Turn.page``) beside its PDF,
    linking the PDF when there is one (a version page has none: ``pdf`` None). It starts where the
    PDF is: at ``transpose``, in the song's own version (``start``) when it has one, and takes the sheet's
    key (``keys.sheet_keys``) when it has one; with ``export``, it offers Export PDF of this version;
    ``versions`` lists the song's versions, ``kinds`` what else it keeps to play from (``_kinds_data``), and
    ``guitar`` its Guitar Pro files caracole serve shows in the browser (``inbox.guitar_files``), and ``harmonica``
    its harmonica tabs (``inbox.harmonica_files``); ``twin``, the sheet's PDF in Traditional characters, which the
    PDF's link opens while the viewer shows them, when it is there;
    ``video``, the YouTube video an auto sheet's audio came from, which it draws among its head's facts; ``timed``, the
    song's timed lyrics (``_timed_lyrics``), which it matches to its lines, lighting the one being sung; ``heard``,
    what was heard in an auto sheet's audio, and ``shift``, its lyrics' shift, which it plays the chords along with the
    song by (``build_viewer``'s); ``model``, the model that heard an auto sheet's chords, which it names among
    its head's facts. None of the three is in the inputs a page is held by (``_inputs``): what was heard, and by which
    model, is what the sheet's text was laid out from, which changes with it."""
    linked = pdf.name if pdf is not None and pdf.is_file() and not pdf.is_symlink() else None
    traditional = twin.name if linked and twin is not None and twin.is_file() and not twin.is_symlink() else None
    inputs = _inputs(text, key, transpose, start, linked, export, versions, guitar, harmonica, traditional, video,
                     kinds, timed)
    turn.page(page, inputs, build_viewer, text, key=key[0], key_source=key[1], transpose=transpose, start=start,
              pdf=linked, export=export, versions=versions, guitar=guitar, harmonica=harmonica,
              pdf_traditional=traditional, video=video, kinds=kinds, timed=timed, heard=heard, shift=shift, model=model)


def _inputs(*parts: Any) -> str:
    """The SHA-256 of what a page is built from (its song's text and the builder's arguments), never of how this
    caracole draws it: what tells a page whose song changed from one only a newer design would draw otherwise."""
    text = json.dumps(parts, ensure_ascii=False, sort_keys=True,
                      default=lambda o: dict(o) if isinstance(o, Mapping) else repr(o))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _held(conn: sqlite3.Connection, song: Song, page: Path, inputs: str) -> bytes | None:
    """The page at ``page`` as it is, kept, while this library's pages are in an older design than this caracole
    draws and Redraw isn't answered (``pages_design.pending``: the spec's "nothing redraws existing pages by
    itself"): the page caracole wrote there, still as written, built from these ``inputs`` (kv
    ``render:<song id>:pages``) or from inputs never noted (a page an older caracole wrote, taken as made of the song
    as it is now: they are noted). None, to build and write it, for a page that is new, changed on disk or made of a
    song that changed since, and whenever the pages are in this design."""
    if not pages_design.pending(conn):
        return None
    entry = written_entry(_written(conn, song.id).get(page.name))
    if entry is None or not holds(page, *entry):
        return None
    if _pages_inputs(conn, song.id).get(page.name, inputs) != inputs:
        return None
    try:
        data = read_regular(page)
    except OSError:
        return None
    _note_inputs(conn, song.id, page.name, inputs)
    return data


def _pages_inputs(conn: sqlite3.Connection, song_id: int) -> dict[str, str]:
    """kv ``render:<song id>:pages``: {page: the SHA-256 of what it was built from}, its odd entries left out."""
    record = kv_get_json(conn, f"render:{song_id}{PAGES_KV}")
    if not isinstance(record, Mapping):
        return {}
    return {name: digest for name, digest in record.items() if isinstance(digest, str)}


def _note_inputs(conn: sqlite3.Connection, song_id: int, name: str, inputs: str) -> None:
    """Note what the page ``name`` was built from (``_inputs``), where it changed."""
    noted = _pages_inputs(conn, song_id)
    if noted.get(name) != inputs:
        noted[name] = inputs
        kv_set_json(conn, f"render:{song_id}{PAGES_KV}", noted)


def written_file(conn: sqlite3.Connection, song_id: int, name: str) -> tuple[str, int] | None:
    """The SHA-256 and the length of the .cho or the viewer ``name`` caracole last wrote in the
    song's folder ("sheet.html", "sheet (auto).cho"), or None when it wrote none there.

    For a server: anyone with a synced device can put a page in the library, so a viewer is
    served only while ``library.holds`` says it is still these bytes, and with
    ``viewer.viewer_csp(page)``, the policy of those bytes, as its Content-Security-Policy header.
    """
    return written_entry(_written(conn, song_id).get(name))


def written_entry(entry: Any) -> tuple[str, int] | None:
    """The SHA-256 and the length a record's entry of a file written says (``{"sha256", "size"}``), or None
    for an entry that says neither (a device's edit of the database's JSON, an older shape): the one
    reading of those records, a sheet's .cho and viewer's (``written_file``) and a songbook's files'."""
    if not isinstance(entry, Mapping):
        return None
    sha, size = entry.get("sha256"), entry.get("size")
    return (sha, size) if isinstance(sha, str) and type(size) is int else None


def _written(conn: sqlite3.Connection, song_id: int) -> dict[str, dict[str, Any]]:
    """kv ``render:files:<song id>``: {name: {"sha256", "size"}}, its odd entries left out."""
    record = kv_get_json(conn, f"{FILES_KEY}{song_id}")
    if not isinstance(record, Mapping):
        return {}
    return {name: entry for name, entry in record.items() if written_entry(entry) is not None}


def _note_written(conn: sqlite3.Connection, song_id: int, name: str, data: bytes) -> None:
    """Record that the file ``name`` in the song's folder holds ``data``, as caracole wrote it."""
    written = _written(conn, song_id)
    entry = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    if written.get(name) != entry:
        written[name] = entry
        kv_set_json(conn, f"{FILES_KEY}{song_id}", written)


def _forget_written(conn: sqlite3.Connection, song_id: int, names: tuple[str, ...],
                    folder: Path | None = None) -> None:
    """Forget the files ``names``; with ``folder``, first remove each one still as written there
    (``library.holds``): one of yours by that name stays."""
    written = _written(conn, song_id)
    gone = [name for name in names if name in written]
    if not gone:
        return
    for name in gone:
        entry = written.pop(name)
        if folder is not None and holds(folder / name, entry["sha256"], entry["size"]):
            (folder / name).unlink(missing_ok=True)
    if written:
        kv_set_json(conn, f"{FILES_KEY}{song_id}", written)
    else:
        kv_delete(conn, f"{FILES_KEY}{song_id}")


def _up_to_date(pdf: Path, record: Any, state: Mapping[str, Any]) -> bool:
    """Whether the kv ``record`` says the PDF was rendered from ``state``, and the PDF is still what was
    written: its length, then its SHA-256 (``library.holds``). A record without those predates them,
    and its PDF is rendered once more."""
    if not isinstance(record, Mapping) or any(record.get(k) != v for k, v in state.items()):
        return False
    sha, size = record.get("pdf_sha256"), record.get("pdf_size")
    return isinstance(sha, str) and isinstance(size, int) and holds(pdf, sha, size)


def _drop_human_outputs(conn: sqlite3.Connection, library_dir: Path, song: Song, folder: Path) -> None:
    """The song keeps no human sheet now (the fetch dropped one whose UG match was undone, say): the
    .cho, the PDF and the viewer rendered from the one it kept go, with their record, before an
    auto sheet's PDF takes the record's place. Only when the record says caracole rendered them: a
    ``sheet.cho`` or ``sheet.pdf`` of yours, in a folder caracole never rendered a human sheet in,
    stays. A sheet that never got a PDF (waiting for a font, or chordpro failed on it) still had
    its .cho and viewer written: each goes while it is still as written (``_forget_written``)."""
    _forget_written(conn, song.id, (HUMAN_OUTPUTS[0], HUMAN_OUTPUTS[2]), folder)
    _drop_traditional(conn, folder, _state_key(song.id, traditional=True), (TRADITIONAL_PDFS[HUMAN_SHEET],))
    key = _state_key(song.id)
    record = kv_get_json(conn, key)
    if not isinstance(record, Mapping) or record.get("pdf") != HUMAN_OUTPUTS[1]:
        return
    for name in HUMAN_OUTPUTS:
        (folder / name).unlink(missing_ok=True)
    kv_delete(conn, key)
    write_info(conn, library_dir, song)  # its "render" entry is gone too


def _state_key(song_id: int, *, auto: bool = False, traditional: bool = False) -> str:
    """kv: what a PDF was made from (written here; ``library.write_info`` reads the song's own).

    ``auto`` names the record of an auto sheet's PDF rendered beside a human sheet's; ``traditional``, that of the
    sheet's PDF in Traditional characters (``_render_traditional``).
    """
    return (f"render:{song_id}:auto" if auto else f"render:{song_id}") + (":trad" if traditional else "")


# --- where a sheet comes from ----------------------------------------------------------


@dataclass(frozen=True)
class _Video:
    """The YouTube video an auto sheet's audio came from, as autochords/run.py keeps it in the version's ``raw``."""

    id: str
    title: str
    channel: str

    @property
    def url(self) -> str:
        return watch_url(self.id)


@dataclass(frozen=True)
class _Sheet:
    """What a song's ChordPro file is made from: an auto sheet's ``credit`` too, the line on where its audio came
    from, and the ``video`` it came from, if any (``_auto_sheet``); ``timed``, the lines of the transcript it was
    made over, if any, which it lights by in place of the song's timed lyrics; ``heard``, what was heard in its audio,
    and ``shift``, the seconds its timed lyrics were shifted by, which its viewer plays its chords along with the
    song by; ``model``, the model that heard an auto sheet's chords, as its version's raw names it
    (autochords/sheet.py ``chord_model``), which its viewer says the chords are from."""

    markup: str
    key: str | None = None
    capo: int | None = None
    auto: bool = False
    credit: str | None = None
    video: _Video | None = None
    timed: tuple[tuple[float, str], ...] | None = None  # over a transcript: its timed lines, in place of the song's
    heard: Heard | None = None  # an auto sheet's: what was heard, which its viewer plays along with the song
    shift: float = 0.0  # and the seconds its timed lyrics were shifted by to fit the audio (raw["lyrics_shift"])
    model: str | None = None  # an auto sheet's: the model that heard its chords, in the page's words ("BTC")


def _read_text(path: Path) -> str:
    """A file in the library as UTF-8 text, never read through a symbolic link (``read_regular``).

    Others can write to the library (the Syncthing group, every synced device). A
    link planted there to one of caracole's private files would have it printed into
    the .cho and the PDF, and a FIFO would hold up the pass. Raises RenderError.
    """
    try:
        return read_regular(path).decode("utf-8")
    except (OSError, ValueError) as e:  # NotRegularFile is an OSError; ValueError: not UTF-8
        raise RenderError(f"cannot read {path}: {e}") from e


def _human_sheet(conn: sqlite3.Connection, library_dir: Path, kept: KeptFile) -> _Sheet:
    """The sheet the fetch step kept: the markup in sheet.json, the key UG gives the version."""
    return _ug_sheet((library_dir / kept.path).with_name("sheet.json"), get_version(conn, kept.version_id).raw)


def _ug_sheet(path: Path, raw: Mapping[str, Any]) -> _Sheet:
    """A sheet from the JSON the fetch keeps beside its text (sheet.json, a version's
    ``version-<tab>.json``): its markup and its capo, and the key UG gives the version (``raw``)."""
    try:
        doc = read_json(path)
    except (OSError, ValueError) as e:  # ValueError: not UTF-8, not JSON, or nested too deep
        raise RenderError(f"cannot read {path}: {e}") from e
    content = doc.get("content") if isinstance(doc, Mapping) else None
    if not isinstance(content, str) or not content.strip():
        raise RenderError(f"{path} holds no sheet content")
    try:  # JSON may escape a lone surrogate ("\ud83d"), which no .cho, PDF or page can hold
        content.encode("utf-8")
    except UnicodeEncodeError as e:
        raise RenderError(f"cannot read {path}: {e}") from e
    return _Sheet(decode_twice(content), key=_key(raw), capo=_capo(doc.get("meta")))


def _key(raw: Mapping[str, Any]) -> str | None:
    """The key UG gives a version (``tonality_name``, often empty)."""
    value = raw.get("tonality_name")
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def _capo(meta: Any) -> int | None:
    """The capo fret in UG's ``tab_view.meta``, as the sheet's key is read with it (``keys.sheet_capo``)."""
    return sheet_capo(meta)


def _auto_sheet(conn: sqlite3.Connection, library_dir: Path, kept: KeptFile) -> _Sheet:
    """An auto-chords sheet without its two header lines, which to_chordpro writes as directives, nor the line after
    them that says where its audio came from, if any (``merge.build_sheet``'s ``source``), which is its ``credit``
    (``_sheet_cho`` writes it first). Its ``video``, the YouTube video its version names (autochords/run.py), makes
    the credit as autochords writes one now (``merge.youtube_credit``): an older sheet's gave the video's address.
    What was heard in its audio (``sheet.heard_of``: none where its raw keeps none it can read) and its lyrics' shift
    (``_shift_of``) go to its viewer, which plays the chords along with the song, and so does the model that heard
    them, as its raw names it (``sheet.chord_model``: this build's own for a raw that names none)."""
    from caracole.autochords.sheet import chord_model, heard_of

    lines = _read_text(library_dir / kept.path).splitlines()
    credit = None
    if lines and lines[0].strip() == AUTO_MARKER:
        lines = lines[2:]  # the marker, then "Artist - Title"
        if lines and lines[0].strip():  # then where the audio came from, when it said
            credit, lines = lines[0].strip(), lines[1:]
    raw = get_version(conn, kept.version_id).raw
    video = _video_of(raw)
    if video is not None and credit is not None:
        credit = youtube_credit(video.title, video.channel, video.id)
    return _Sheet("\n".join(lines), auto=True, credit=credit, video=video, timed=_transcript_timed(raw),
                  heard=heard_of(raw), shift=_shift_of(raw), model=chord_model(raw))


def _shift_of(raw: Mapping[str, Any]) -> float:
    """The seconds an auto sheet's timed lyrics were shifted by to fit its audio (``raw["lyrics_shift"]``), which
    its viewer takes off the times heard to play them on the lyrics' clock; 0 for none, or one that isn't a number
    (a bool, a text, an infinity)."""
    value = raw.get("lyrics_shift")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    try:
        found = float(value)
    except OverflowError:
        return 0.0
    return found if math.isfinite(found) else 0.0


def _transcript_timed(raw: Mapping[str, Any]) -> tuple[tuple[float, str], ...] | None:
    """The timed lines of the transcript an auto sheet was made over (``raw``'s ``transcript``, its LRC, kept with
    ``lyrics_source`` "transcript"), which only that sheet lights its lines from; None for a sheet over a site's
    lyrics or none, and for a transcript that can't be read (as ``_timed_lyrics`` reads none)."""
    from caracole.lyrics import synced_lines

    lrc = raw.get("transcript")
    if raw.get("lyrics_source") != "transcript" or not isinstance(lrc, str):
        return None
    try:
        return tuple(synced_lines(lrc))
    except (TypeError, ValueError, OverflowError, RecursionError):
        return ()


def _video_of(raw: Mapping[str, Any]) -> _Video | None:
    """The YouTube video an auto sheet's version names (``raw``'s ``youtube``: youtube.py's ``Video.as_json``), by
    its id; None for none, or one with no id YouTube could give."""
    found = raw.get("youtube")
    if not isinstance(found, Mapping) or not isinstance(found.get("id"), str) or not VIDEO_ID.fullmatch(found["id"]):
        return None
    return _Video(found["id"], _one_line(found.get("title")), _one_line(found.get("channel")))


def _one_line(value: Any) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def _video_data(cache_dir: Path, video: _Video) -> dict[str, Any]:
    """The video an auto sheet's audio came from, as its viewer's data gives it (viewer/page.py's ``video``): its
    title (its id, for one with none), its address, its channel, and YouTube's mark as the library page draws it
    (``icons.page_icon``: its icon, once caracole keeps it, else its letters)."""
    return {"title": video.title or video.id, "href": video.url, "channel": video.channel,
            "mark": page_icon(cache_dir, YOUTUBE)}


# --- the PDF ---------------------------------------------------------------------------


def _render_into(
    text: str,
    pdf: Path,
    *,
    work_dir: Path,
    chordpro_bin: str,
    font_file: Path | None,
    runner: Runner,
    fonts: PdfFonts | None = None,
) -> tuple[str, int]:
    """``_render_bytes`` of the ChordPro ``text`` (a PDF's own, ``_printed``), then the PDF to ``pdf``; return the
    SHA-256 and the length of the PDF written. It goes there through ``write_atomic``, so a failed run leaves the
    last good one in place, and another caracole rendering the same sheet isn't in the way."""
    data = _render_bytes(text, pdf.name, work_dir=work_dir, chordpro_bin=chordpro_bin, font_file=font_file,
                         fonts=fonts, runner=runner)
    return write_atomic(pdf, data), len(data)


def _render_bytes(
    text: str,
    name: str,
    *,
    work_dir: Path,
    chordpro_bin: str,
    font_file: Path | None,
    runner: Runner,
    fonts: PdfFonts | None = None,
) -> bytes:
    """``render_pdf`` of the ChordPro ``text`` in a private directory, to a PDF named ``name``; its bytes.

    chordpro opens its input and its output by name and follows symbolic links, and
    others can write to the song's folder: either file could be swapped for a link
    while it runs, to print one of caracole's private files into the PDF or to write
    over it. So chordpro reads the text, as a file, and writes the PDF in a directory
    of its own under ``work_dir`` (the cache), which only caracole can enter (mode
    0700), and which goes once done. Both files keep the sheet's names: chordpro picks
    its backend by the extension, and its messages then say which sheet failed.
    """
    with private_dir(work_dir, "render-") as tmp:
        cho, out = tmp / f"{Path(name).stem}.cho", tmp / name
        cho.write_bytes(text.encode("utf-8"))
        render_pdf(cho, out, chordpro_bin=chordpro_bin, font_file=font_file, fonts=fonts, runner=runner)
        return out.read_bytes()


@contextmanager
def private_dir(cache_dir: Path, prefix: str) -> Iterator[Path]:
    """A folder of its own under ``cache_dir``, named from ``prefix``, which only caracole can enter (mode
    0700), and gone once done: where chordpro reads copies and writes its file (``_render_into``, a
    songbook's files), as it follows links and the library is anyone's to write."""
    cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=prefix, dir=cache_dir) as tmp:
        yield Path(tmp)


_INVISIBLE = frozenset({"Cc", "Cf"})  # controls, zero-width spaces, byte-order marks


def pdf_font(text: str, cjk_font: Path | None, fonts: PdfFonts | None = None) -> tuple[Path | None, str | None]:
    """The font file chordpro prints the words of the PDF text ``text`` in, and the first letter it would lose:
    the CJK font ``cjk_font`` (one ``_cjk_font`` found usable, or None) when the PDF's fonts lose some of
    ``text``, else none; a letter lost only when they lose letters (``_font_need``) and no font is set,
    and the PDF then waits for one.

    The PDF's fonts are ``fonts`` (``_pdf_fonts``), judged by the letters their regular font has: Latin,
    Greek and Cyrillic, curly quotes and a modifier letter's apostrophe (ʼ) need no CJK font, so a Latin
    sheet is never set in its brush face; Chinese still does, and a symbol they lack only blemishes the PDF.
    Without them, ChordPro's built-in fonts, which lose anything WinAnsi lacks, and a lost symbol takes the
    CJK font too."""
    need = _font_need(text, fonts)
    if need == "letters" and cjk_font is None:
        return None, _first_lost_letter(text, fonts)
    if fonts is not None:
        return (cjk_font if need == "letters" else None), None
    return (cjk_font if need else None), None


def _font_need(text: str, fonts: PdfFonts | None = None) -> Literal["letters", "symbols"] | None:
    """What the PDF's fonts would lose of ``text``: ``fonts``' regular one, else ChordPro's built-in fonts.

    Invisible characters don't count, as there is nothing to lose. Lost letters
    (Chinese lyrics, say) leave a sheet unsingable; a lost symbol, such as a
    music note, only blemishes it.
    """
    lacks = _lacks(fonts)
    lost = {unicodedata.category(ch) for ch in set(text) if lacks(ch)} - _INVISIBLE
    if any(category.startswith("L") for category in lost):
        return "letters"
    return "symbols" if lost else None


def _lacks(fonts: PdfFonts | None) -> Callable[[str], bool]:
    """Whether the PDF's fonts lack a character: ``fonts``' regular one (its characters, ``pdf_fonts.metrics``),
    else ChordPro's built-in fonts (``needs_font_file``)."""
    if fonts is None:
        return needs_font_file
    have = metrics(fonts.regular).widths
    return lambda ch: ch not in have


def _fonts_record(fonts: PdfFonts | None) -> str | None:
    """What a PDF's record keeps of the PDF fonts it was set in: their folder, None for the built-in fonts (a
    record from before ``pdf_fonts`` has none, and is still up to date without them: ``_up_to_date``)."""
    return str(fonts.folder) if fonts is not None else None


def _usable_pdf_fonts(cfg: Config) -> PdfFonts | None:
    """``cfg.pdf_fonts`` when chordpro can use them (``_pdf_fonts``), checked once for a pass, which says once
    why it can't: the PDFs keep the built-in fonts."""
    fonts, problem = _pdf_fonts(cfg.pdf_fonts)
    if problem:
        log.warning("%s", problem)
    return fonts


def _cjk_font(path: Path | None) -> tuple[Path | None, str | None]:
    """The CJK font when ChordPro can use it; otherwise None, and what is wrong with the one set.

    Checked once per pass: an unusable font (a .ttc collection, a missing file)
    then counts as none, instead of failing every sheet that needs it.
    """
    if path is None:
        return None, None
    try:
        _font_options(path)
    except RenderError as e:
        return None, f"cjk_font is unusable: {e}"
    return path, None


def _font_error(songs: Mapping[str, str], problem: str | None = None, shown: int = 3) -> str:
    """One line for every sheet that has no PDF for want of a usable CJK font (``songs``: each one's
    first letter that needs it)."""
    listed = [f"{name} ({letter} U+{ord(letter):04X})" for name, letter in songs.items()]
    names = ", ".join(listed[:shown])
    more = f" and {len(listed) - shown} more" if len(listed) > shown else ""
    reason = f"{problem}; " if problem else ""
    return f"{reason}{FONT_HINT} to render {names}{more}"
