"""sheet.html: one sheet as a page for a phone, written beside its PDF.

The page is one self-contained file. It opens from the synced library folder with
no server: it loads nothing (a Content-Security-Policy with the hashes of its scripts,
screen.js in its head, then strum.js, overlay.js, instruments.js, winds.js, handpan.js, layers.js, kinds.js, hold.js,
player.js and viewer.js after its body, and its stylesheet makes the browser enforce that) but, sent by caracole serve,
its song's recording (``RECORDING_PLACE``), once Play is pressed;
and links only to the PDF beside it and to the library's index.html two folders up: its ‹ (named Library), and the
artist's name under the title, to the library page on their songs (``artist_line``); and out, in the same tab, to
chords-db's credit and, on an auto sheet from YouTube, to the video its audio came from (``_VIDEO_FACT``, in
the head's facts: ``facts_html``).
A server may serve it too, only while it is the page caracole wrote, with
``viewer_csp(page)`` as its header.

The sheet itself is static HTML, so it reads without the script, and prints. What a tab
says before its first section or riff (its tabber's notes, a link, a chord legend) is
folded after two lines, in a ``<details>`` that opens without the script too. Every
text from the sheet is escaped. The script (viewer.js) relabels the chords from the
song data in a ``<script type="application/json">`` block, whose every ``<`` is
written ``\\u003c``:

- ``chords``: each chord of the sheet (by its ``data-c`` index) as
  ``[root, suffix, bass, fingerings, nearest, slash fingerings]`` (pitch classes,
  the suffix as written, ``voicings.voicing_keys``), or null when caracole can't
  read it: it then stays as written;
- ``key``: ``{"tonic", "mode", "from"}`` (where the key came from, in words), or
  null for a sheet without chords; ``transpose``: where the viewer starts (the
  song's ``[transpose]``, as the PDF, or its own version's); ``start``: the song's
  own version (overrides.toml's ``[version]``, "Make this my version"), as the
  viewer's address writes it (viewer/version.py), or null for none: the script starts
  there when its address names no version (``t``, ``mode``, ``capo``, ``alt``, ``at``);
  ``capoSheet``: the sheet's own capo; ``tempoSheet``: the song's tempo the sheet states (``sheet.parse_sheet``'s
  ``tempo``, an auto sheet's heard), where Play starts, or null; ``tuningName``: the tuning its notes name ("Drop D": ``sheet.split_preamble``,
  the PDF's rule), for the header's Tuning line (``facts_html``), where they name one;
- ``names[""]``: each pitch class's name with no key (``theory.spelling(None)``), on every page: the chords' names on a
  sheet with no key, and an instrument's strings on the header's Tuning line (viewer.js ``tuningNow``);
- for each mode of the key's tonic: ``mapped`` chords (``theory.map_chord``),
  their ``alts`` (``theory.alternatives``), ``names`` (each pitch class's name in
  that mode on each tonic, ``theory.spelling``), ``keyNames``, and ``capo`` hints
  for each transposition (``theory.capo_hints``: the fret the capo goes on, 0 for
  none, which may be below the sheet's own, and the shapes' key);
- ``voicings``: the fingerings of every chord the page can show, on every root: the guitar's by
  ``voicings.voicing_keys``, and each instrument's under its prefix (instruments.py ``page_voicings``:
  "ukulele:m7", "piano:m7|");
- ``instruments``: the instruments the viewer offers, in its menu's order (instruments.py ``entries``: each one's
  ``id``, ``name``, ``kind``, ``tuning``, whether it takes a ``capo``, where its ``shapes`` are, its ``offset``, its
  ``easy`` keys' table, its ``voice``, ``sounds``, ``about``, its ``tab`` (its name on the overlay's tab, in short),
  and a ukulele's ``near``); ``easy``, for a sheet with a
  key, each table's easy keys in every mode (``instruments.easy_keys``: ``[tonic, name]``), which the settings' Easy
  keys row offers on an instrument that has one;
- the harmonica's (harp.py ``tables``: ``harpKeys``, ``harps``, the harps for the song in each mode, ``harpForms``,
  ``harpChords``, ``harpAlts``, what each chord plays on each harp; and the overlay's Harmonica tab's, ``harpRing``,
  ``harpHoles``, ``harpScales``, ``harpOutside``, ``harpNotes``, ``harpAltNotes``) for a sheet with a key, with
  ``harpTabs``, the harps the song's harmonica tabs play on (each one's ``harp``, as harpfit.py chose it), as semitones
  above the key the sheet sounds in (its key, the capo added), and the flute's and the
  recorder's (winds.py ``tables``: ``windForms``, ``windChords``, ``windAlts``, each chord's notes), for winds.js;
  ``winds``, the same on every page: the fingerings (winds.py ``fingering_data``), each harp's notes (``harps``,
  harp.py ``layouts``), each instrument's variants (``variants``, instruments.py ``variants_data``) and each pan
  (``pans``, handpan.py ``static_data``: its name, its ding and its fields, a row each, note, angle, distance);
- ``shapes``: the fingerings the sheet gives its chords (its chord legend, its ``{define}``),
  first, before chords-db's (``voicings.sheet_shapes``: ``{"mine": how many are the sheet's,
  "list": positions}``), by the chord as shown: the script shows them for that very chord
  alone, not once it is transposed into another;
- what each chord is in the key, by mode (``numerals``, ``families``, ``relations``, ``explains``,
  ``places``, ``altNumerals``), each chord's notes (``tones``) and its scale for a solo
  (``solo``, ``altSolo``, ``scaleWords``, ``scales``), the key's scale (``keyScale``, ``pentatonic``) and
  each section's progression (``progressions``): harmony_tables.py says how;
- ``library``: the library's index.html, relative to the page;
- ``versions``: UG's chords versions of the song, for the version line beside the artist and the list it
  opens (``_VERSIONS``, ``_VERSION_LIST``, kinds.js), or null for none: ``sheet_versions.as_data``'s ``{"total",
  "list"}``, each entry's ``this`` saying whether it is this page's, ``coverage`` the share of the lyrics it has, ``sheet``, the provider of the
  sheet the title opens ("ug", "lacuerda", "auto"), and ``pinned``, whether a ``[pin]`` of yours chooses it:
  render.py's ``_versions_data``;
- ``kinds``, right after it: what else the song keeps to play from, as its library card names it (render.py
  ``_kinds_data``), for the version line's icons and its list: ``sheet``, its chord sheet's kind ("sheet",
  "ukulele" for UG's Ukulele Chords, null for none), ``page``, the page the sheet opens ("sheet.html", "sheet
  (auto).html", null), and ``groups``, each other kind it keeps a file of in the card's order (``guitar``, ``tab``,
  ``harmonica``, ``gametab``, ``score``), its ``items`` ``{"name", "label"}`` ("Guitar Pro 1 · gtptabs"), a Guitar
  Pro file's ``browser`` and ``download``, a harmonica tab's ``page``, a score's ``download`` but a PDF's; an auto
  sheet kept beside a human one has none;
- ``guitar``: the names of the song's Guitar Pro files beside the page that caracole serve shows in the browser
  (render.py, ``inbox.guitar_files``), for the settings' Guitar Pro row (``_GUITAR_ROW``) of a page whose version
  list has no Guitar Pro group (``lists_guitar``; else the list's group links them alone): served, each a link to
  caracole serve's Guitar Pro page; or none, and no row. ``guitarDownload``, beside it: the name each saves under,
  from a file (``download_names.download_name``, the title clean as caracole serve names it: "Eagles - Hotel California
  (2).gp5"), its link's ``download``;
- ``sung``, the last member, for a song whose timed lyrics meet the sheet's lines (render.py ``_timed_lyrics``,
  sung.py ``sung_lines``): for each timed line, in time order, ``[ms, n]``, its time in milliseconds and the index of
  the line it is sung on among those the page draws (``_drawn_lines``, as ``pinyin``'s), or null for one the sheet
  writes nowhere (a chorus sung again, a break); a song with no timed lyrics, or whose lyrics meet too few of its
  lines, has none;
- ``harmonicaTabs``: the song's harmonica tabs beside the page (render.py, ``inbox.harmonica_files``: kept from
  harptabs.com), each ``{"name": "harmonica-1.txt", "href": "harmonica-1.txt", "page": "harmonica-1.html"}`` (its
  text, and its page beside it: harptab_page.py), with the ``key`` its page's Key chip named ("C": the song's on
  some tabs, the harp's on others), if any, for the harmonica's panel; a song with none has none;
- ``video``: the YouTube video an auto sheet's audio came from (render.py ``_video_data``), ``{"title", "href",
  "channel", "mark"}``, its ``mark`` YouTube's as the library page draws it (icons.py ``page_icon``: ``name``,
  ``letters``, and its icon, ``src``, a ``data:`` URI, once caracole keeps it), which the script draws in the head's
  facts (``#credit``, ``facts_html``) in place of the sheet's line that names it, which render.py leaves out of
  the page's ChordPro text: the mark, the title a link to the video (a YouTube watch address alone; any other, no
  link), the channel; a sheet from a purchase, or a human one, has none;
- ``pinyin``, for a sheet whose song holds Chinese: each line of its sections as the page draws it (``#sheet
  section.sec > p.l``, in order: ``_drawn_lines``), the reading of each of its characters (pinyin.py: "" for a
  letter, a space or punctuation), or null for a line with none, for the settings' Pinyin row, which the script
  shows for such a sheet alone; a sheet with none has none;
- ``hanzi``, beside it: every text the sheet writes in its words (``_written_texts``: each line's words whole, the
  notes' before the song too, each section's label, each tab, each line of the notes' peek) in Simplified
  characters (``simplified``) and in Traditional ones (``traditional``), by the text, where that isn't the text as
  written (hanzi.py: as long as it, a character for a character), for the settings' Chinese characters, which the
  script shows where it shows Pinyin's row.

Beside the song's data, for a sheet whose song holds Chinese, a block ``song-names`` (``names_table``): its title, its
artist's name and the page's title (the browser's tab's) in Simplified characters and in Traditional ones, each
judged alone (``hanzi.names``), where that isn't the name as written; each element that shows one of them carries it
as written (``data-zh``), and the script shows it in the characters chosen, as it shows the words.
"""

from __future__ import annotations

import hashlib
import math
import re
import sys
import unicodedata
from collections.abc import Sequence
from functools import lru_cache
from html import escape, unescape
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping
from urllib.parse import quote

from caracole.autochords.merge import chart_rows, snap_to_beats
from caracole.download_names import download_name
from caracole.inline import json_block, sha256_source
from caracole.normalize import clean_title, has_han
from caracole.page_icon import LINK as PAGE_ICON
from caracole.viewer import handpan, hanzi, harmony_tables, harp, instruments, pinyin, winds
from caracole.viewer.sections import part_names
from caracole.viewer.sheet import (
    BEATS,
    Bars,
    Blank,
    ChordRow,
    Line,
    Lyrics,
    Section,
    Sheet,
    Tab,
    Text,
    bars,
    is_legend,
    parse_sheet,
    preamble_section,
    split_preamble,
    stated_tempo,
    written,
)
from caracole.viewer.sung import chart_lines, heard_chords, sung_lines
from caracole.viewer.theory import (
    DISPLAY,
    MODES,
    Chord,
    Key,
    alternatives,
    capo_hints,
    estimate_key,
    key_name,
    map_chord,
    named_key,
    parse_chord,
    parse_key,
    shapes_key,
    sounding,
    spelling,
)
from caracole.viewer.voicings import (
    LICENSE_FILE,
    Position,
    chord_legend,
    page_voicings,
    parse_define,
    sheet_shapes,
    voicing_keys,
)

if TYPE_CHECKING:
    from caracole.autochords.sheet import Heard

HERE = Path(__file__).parent
# Library/<artist>/<title>/sheet.html and Library/_songbooks/<name>/songbook.html -> Library/index.html
LIBRARY_PAGE = "../../index.html"
CREDIT_URL = "https://github.com/tombatossals/chords-db"

# Where a key came from (``keys.SongKey.source``), in words for the page: keys.SOURCES, copied, since
# importing keys.py would bring db.py, songs.py and the rest into BUILD_FILES (test_viewer.py checks
# that the two agree).
GUESSED = "guessed from the chords"  # where a key the chords gave came from, in words
_SOURCES = {"tab": "from the tab", "chords": GUESSED, "audio": "from the audio"}
# Those whose key is the key of the chords as the sheet writes them, the shapes played (keys.py): estimated from
# them, or heard in the chords an auto sheet writes. Never one that may name the sound, as a tab's own word may.
_OF_THE_SHAPES = frozenset({"chords", "audio"})


# The sheets' design: what a page looks like and does for its reader (its layout, its controls, its words), stamped
# into the head of every page caracole writes (``_page``: a sheet's, a version's, a harmonica tab's, a songbook's) as
# ``<meta name="caracole-pages" content="N">``, on the phone too (PageFrame.kt reads it from the corpus). Bumped by hand,
# by a change a reader would see, never by one of bytes alone (the root AGENTS.md says when); a page without the tag
# is design 1. The phone serves the computer's page of a song only while it is at least as new as the design the
# phone draws in, and a library drawn in an older one is asked before it is redrawn (pages_design.py).
PAGES_VERSION = 23  # 3: the design pass of 2026-12-04 (the piano two a row, C4 to B5, no left hand); 4: the
# Instruments sheet dragged, the handpan's chords two a row, a chord on the harp two rows of holes (2026-12-04); 5:
# the Harmony tab plays at the tempo the sheet states, an auto sheet's heard (2026-12-06); 6: an auto sheet's chords
# played along with the song as it scrolls, the pill's ♪ (2026-12-06); 7: played along, the chord sounding on a card
# above the pill with its shape, and a bar under the line lit filling with its time (2026-12-07); 8: an auto sheet's
# chart rows lit as they play, the bar playing marked and its own bar filling (2026-12-07); 9: the Harmony tab's
# sections each say their harmonic colours and what each is often heard as, a chip's with its songs (2026-12-09); 10:
# a sheet opened at a progression's parts marks them and steps between them; the Harmony tab a row a progression, its
# parts as chips (2026-12-10); 11: a sheet's ‹ goes back to the library behind it, and a link pressed is tinted until
# its page shows (2026-12-11); 12: a row of bars at its bars' own width, each as wide as its section's widest, its
# beats in even slots, and lines, sections and the columns' margins closer (2026-12-18); 13: the head's facts on one row, the toolbar's
# from 1200 px: Key, Capo, Tuning, Tempo, "Chords from <model>" and the video, no notice band (2026-12-18); 14: from
# 1200 px the toolbar an overlay, fading away over the song while idle and keeping it no room, so more songs fit in
# columns, and the byline (artist, kind, rating, files) on its row too where it has the room; columns at most 18 em
# asked, 20 px apart from three, 1 % of the room each side; a sung line a little too long drawn closer onto one row,
# one that wraps hanging its next rows, those with no chord keeping no chords' row (2026-12-18); 15: the toolbar's row
# within its room as a rail comes or goes, its facts seen whole or left in the head, a touch that wakes it pressing
# no tool, the focus keeping it awake, and a phone's long lines laid out again in a moment (2026-12-18); 16: the song
# card's look: the versions list's kinds as tiles that open, Default and Use on its rows; Instruments' two choices as
# icons, its Harmony a row a progression with its chords; a songbook's contents as rows under its two files (2026-12-19); 17: one look with
# the library: its greys, corners and shadow, and what is picked in the accent's words on a wash of it (2026-12-19); 18: a
# link held copies it, the video's address at the sheet's head among them (2026-12-19); 19: the settings and the
# harmonica page's More say that a double tap beside the song hides the controls (2026-12-20); 20: a glyph a meaning:
# Scroll two chevrons down, no longer Export PDF's arrow onto a line; the versions list's Guitar Pro file, text tab and
# game tab each a glyph of its own, no longer one guitar (2026-12-20); 21: Play, where caracole serve sends the page with
# its song's recording: the recording heard, its beats in a strip at the foot, the line, chord and bar sounding lit
# (2026-12-27); 22: the Mode menu marks the song's mode "original", no longer "the song's own"; the
# capo's Reset and the settings' Reset all are buttons to be seen; the versions list, opened from a file, says Make it
# the default and Let caracole pick (2026-12-28); 23: the bar's Tuner, served, left of Instruments (2026-12-31)
# A sheet's empty place for its song's recording, the block ``recording`` (viewer/player.js reads it): caracole serve
# fills it as it sends the page (web/recording.py), so nothing of a recording is ever in the library, and a page opened
# from its file, or in the app's copy, finds null there and offers no Play.
RECORDING_PLACE = json_block("recording", None)
PAGES_HEAD = 8192  # the bytes of a page its design is read in, at most: the tag is in the head's first lines
_PAGES_TAG = re.compile(rb'<meta name="caracole-pages" content="([1-9][0-9]{0,8})">')


def pages_meta() -> str:
    """The head's line that says the design a page is drawn in: ``PAGES_VERSION``'s."""
    return f'<meta name="caracole-pages" content="{PAGES_VERSION}">\n'


def pages_version(page: bytes) -> int:
    """The design ``page`` was drawn in, read from its tag in its head (``pages_meta``, within its first
    ``PAGES_HEAD`` bytes, before ``</head>``); 1 for a page without one, as every page written before the tag was."""
    head = page[:PAGES_HEAD].split(b"</head>", 1)[0]
    found = _PAGES_TAG.search(head)
    return int(found.group(1)) if found else 1


# What a page is made from besides its song: this module, those it imports and the files they read.
# A module the viewer comes to import goes here too (test_viewer_book.py checks).
BUILD_FILES = (
    *(HERE / name for name in ("page.py", "sheet.py", "theory.py", "harmony.py", "harmony_tables.py",
                               "voicings.py", "voicings.json", "voicings-ukulele.json", "instruments.py",
                               "version.py", "pinyin.py", "hanzi.py", "viewer.js", "viewer.css",
                               "LICENSE-chords-db")),
    HERE / "strum.js",  # hearing a chord: the synthesis, its own script before viewer.js
    HERE / "instruments.js",  # a chord's box and keyboard, and the instruments a script registers, before viewer.js
    HERE / "harp.py", HERE / "winds.py", HERE / "winds.js",  # the harmonica, the flute and the recorder
    HERE / "handpan.py", HERE / "handpan.js",  # the handpan: its pans, and the script that draws it
    HERE / "overlay.js",  # the rail on a wide screen, Guitar and Harmonica, on a sheet and a harmonica tab's page
    HERE / "layers.js",  # a page's layers in the browser's history, Back closing the one on top, on every viewer page
    HERE / "kinds.js",  # the version line, its icons and its list, on a sheet's and a harmonica tab's page
    HERE / "hold.js",  # a link held copies it, on every viewer page (and the library page)
    HERE / "player.js",  # the song's recording played and followed, on a sheet's page
    HERE / "screen.js",  # the screen's choices, in the head of every viewer page
    HERE / "sung.py",  # the song's timed lyrics matched to the sheet's lines, the data's sung
    HERE / "keyread.py",  # the one key reader: tonic, mode, blues, lifts, a section's own key, the margin
    HERE / "sections.py",  # a section's label read as its kind and number
    HERE / "colours.py",  # a section's harmonic colours: the progressions record keeps them
    HERE / "colour_shares.json",  # the dry run's shares, which colours.CHIPS reads
    # A harmonica tab's page, harmonica-N.html: the tab read, the harp it plays on, the page, its script and style
    *(HERE / name for name in ("harptab.py", "harpfit.py", "harptab_page.py", "harptab.js", "harptab.css")),
    HERE.parent / "inline.py",  # sha256_source, json_block
    HERE.parent / "download_names.py",  # download_name, a Guitar Pro link's download attribute
    HERE.parent / "normalize.py",  # has_han, clean_title
    HERE.parent / "page_icon.py",  # the icon in the page's head
    HERE.parent / "autochords" / "merge.py",  # AUTO_MARKER, which sheet.py reads
)


@lru_cache(maxsize=1)
def build_version() -> str:
    """What this caracole's viewer is, as a SHA-256 of the Python running it (``sys.version``:
    unicodedata, html.escape and json.dumps go with it) and of every file in ``BUILD_FILES``, in
    their order, and of pypinyin's version, whose dictionaries read a Chinese sheet's pinyin, and OpenCC's, whose
    dictionaries write it in either script. An upgrade that could change a page changes it: a page made with
    another one is made again (songbook.html, through ``book.assets_version``)."""
    digest = hashlib.sha256(sys.version.encode("utf-8"))
    for path in BUILD_FILES:
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    digest.update(_pypinyin_version().encode("utf-8"))
    digest.update(b"\0" + _opencc_version().encode("utf-8"))
    return digest.hexdigest()


def _pypinyin_version() -> str:
    """pypinyin's version, read from its metadata without importing it (pinyin.py imports it to read)."""
    return _installed("pypinyin")


def _opencc_version() -> str:
    """OpenCC's version, read from its metadata without importing it (hanzi.py imports it to convert)."""
    return _installed("opencc")


def _installed(distribution: str) -> str:
    """The version of ``distribution`` installed, or "" for none."""
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version(distribution)
    except PackageNotFoundError:
        return ""


@lru_cache(maxsize=1)
def _assets() -> tuple[str, str]:
    return (HERE / "viewer.css").read_text(encoding="utf-8"), (HERE / "viewer.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _sound() -> str:
    """strum.js: a chord's shape strummed in Web Audio (``window.caracoleSound``), inlined before viewer.js,
    which calls it, in a sheet.html and a songbook.html alike."""
    return (HERE / "strum.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _winds() -> str:
    """winds.js: the harmonica, the flute and the recorder, registered with instruments.js (their header line,
    their chords' pictures, their settings row and their notes), inlined after instruments.js and before viewer.js,
    in a sheet.html and a songbook.html alike."""
    return (HERE / "winds.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _handpan() -> str:
    """handpan.js: the handpan, registered with instruments.js (its rail's tab, its chords' pictures and their notes),
    inlined after winds.js and before viewer.js, in a sheet.html and a songbook.html alike."""
    return (HERE / "handpan.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _overlay() -> str:
    """overlay.js: the rail of a wide screen, its Guitar and Harmonica tabs (``window.caracoleOverlay``), inlined
    after strum.js and before the rest, before viewer.js, which draws it, in a sheet.html and a songbook.html alike,
    and before harptab.js in a harmonica tab's page (harptab_page.py)."""
    return (HERE / "overlay.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _layers() -> str:
    """layers.js: a page's layers in the browser's history (``window.caracoleLayers``: an entry a layer open, Back
    closing the one on top), inlined after winds.js and before viewer.js, which calls it, in a sheet.html and a
    songbook.html alike, and after overlay.js, before harptab.js, in a harmonica tab's page (harptab_page.py)."""
    return (HERE / "layers.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _kinds() -> str:
    """kinds.js: the version line beside the artist, an icon for each kind the song keeps to play from, the library
    card's glyphs, and the list it opens (``window.caracoleKinds``), inlined after layers.js and before viewer.js,
    which attaches it, in a sheet.html and a kept version's page, and before harptab.js in a harmonica tab's page
    (harptab_page.py); never in a songbook (book.py), whose songs have no versions."""
    return (HERE / "kinds.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _hold() -> str:
    """hold.js: a link held copies it (another site's address, a file's name), inlined on every viewer page before its
    own script, viewer.js or harptab.js, and on the library page (``library_page.SCRIPTS``)."""
    return (HERE / "hold.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _player() -> str:
    """player.js: the song's recording, played and followed (``window.caracolePlayer``), inlined before viewer.js, which
    attaches it, in a sheet.html and a kept version's page alone (``RECORDING_PLACE``); a songbook and a harmonica
    tab's page have no recording."""
    return (HERE / "player.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _screen() -> str:
    """screen.js: the screen's choices kept for every viewer page, the theme (``window.caracoleScreen``), inlined in
    the head of each (``_page``'s ``head_scripts``: a sheet.html and a kept version's page, a songbook.html, book.py,
    and a harmonica tab's page, harptab_page.py), so the theme is the page's before its body is drawn; the page's
    own script, viewer.js or harptab.js, calls it."""
    return (HERE / "screen.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _instruments() -> str:
    """instruments.js: a chord's box on any fretted instrument and a piano's keyboard, and the instruments another
    script registers (``window.caracoleInstruments``), inlined after strum.js and before viewer.js, which calls it,
    in a sheet.html and a songbook.html alike."""
    return (HERE / "instruments.js").read_text(encoding="utf-8")


def build_viewer(
    cho: str,
    *,
    key: str | None = None,
    key_source: str | None = None,
    transpose: int = 0,
    start: str | None = None,
    pdf: str | None = None,
    export: bool = True,
    versions: dict[str, Any] | None = None,
    guitar: tuple[str, ...] | list[str] = (),
    harmonica: tuple[Mapping[str, Any], ...] | list[Mapping[str, Any]] = (),
    pdf_traditional: str | None = None,
    video: Mapping[str, Any] | None = None,
    kinds: Mapping[str, Any] | None = None,
    timed: Sequence[Sequence] = (),
    heard: Heard | None = None,
    shift: float | None = None,
    model: str | None = None,
) -> str:
    """The page for a ChordPro sheet (as caracole writes it).

    The key comes from ``key`` (the song's, ``keys.sheet_keys``, with ``key_source``, one
    of ``keys.SOURCES``), else from the sheet's own ``{key}``, else it is estimated from
    the chords. ``transpose`` is where the viewer starts, and ``start`` the song's own version
    (``t=2&mode=dorian&capo=0``), in which it starts when its address names none; ``pdf`` names
    the PDF beside the page, linked when given, and ``pdf_traditional`` the one in Traditional characters beside it
    (render.py), which the link opens while the page shows its Chinese so (its ``data-trad``). Without ``export``, its settings offer no Export PDF of
    this version (an auto sheet kept beside a human one, or a version's page, whose exports are the
    sheet's: render.py ``export_viewer``). ``versions``, the song's UG chords versions (render.py ``_versions_data``:
    ``sheet_versions.as_data`` with ``sheet``, the provider of the one, and ``this`` on each entry,
    true on the page's own), goes in the page's data as ``versions``; without it, the data has none. ``kinds``, what
    else the song keeps to play from (render.py ``_kinds_data``: its chord sheet's kind and page, and each other kind
    it keeps a file of, as its library card names them), goes in its data as ``kinds``, right after ``versions``;
    without it (an auto sheet kept beside a human one), the data has none. ``guitar``, the
    names of the song's Guitar Pro files beside the page that caracole serve shows in the browser (render.py), goes
    in its data as ``guitar``, and, on a page whose version list has no Guitar Pro group (``lists_guitar``: an auto
    sheet kept beside a human one has no ``kinds``), its settings get a Guitar Pro row (``_GUITAR_ROW``): one way to
    each file, never two and never none (the owner's ask of 2026-12-01). Without any, neither.
    ``harmonica``, the song's harmonica tabs beside the page (render.py, ``inbox.harmonica_files``: ``{"name",
    "href", "page"}`` and the ``key`` its page named, if any), goes in its data as ``harmonicaTabs``; without any,
    the data has none. A tab's ``harp``, the pitch class of the harp it plays on (render.py, harpfit.py), is the
    data's ``harpTabs`` instead, by the sheet's key. ``video``, the YouTube video an auto sheet's audio came from
    (render.py ``_video_data``: ``{"title", "href", "channel", "mark"}``), goes in its data as ``video``, and the page
    gets a place for it in its head's facts, ``#credit``, which the script fills; without it, neither.
    ``model``, the model that heard an auto sheet's chords as its record names it (render.py, autochords/sheet.py
    ``chord_model``), is what the facts say the chords are from; without it, this build's own. ``timed``, the
    song's timed lyrics (render.py ``_timed_lyrics``: lyrics.py ``synced_lines``' ``(seconds, text)``), matched to
    the lines the page draws (``_drawn_lines``, the data's ``pinyin``'s), goes in its data as ``sung``, the last
    member, ``sung.sung_lines``' ``[[ms, n or null], …]``; without them, or where they meet too few of its lines,
    the data has none. ``heard``, what the models heard in an auto sheet's audio (autochords/sheet.py ``Heard``, its
    version's ``raw["heard"]``), its chords snapped to its beats as the sheet was laid out (merge.py
    ``snap_to_beats``), goes in its data as ``heard``, right before ``sung``: ``sung.heard_chords``' ``[[ms, c or
    null], …]``, each time on the lyrics' clock, the audio's less ``shift`` (``raw["lyrics_shift"]``, the seconds its
    timed lyrics were shifted by to fit the audio; none, 0), which the page plays along with the song; without it, or
    with no chord heard, the data has none. With it, the sheet's chart rows (its lines of chords alone) are timed bar
    by bar in ``sung`` too (``_with_chart``: ``sung.chart_lines`` of merge.py ``chart_rows``), where the layout run
    again writes them as the sheet does, so that a sheet of a chart alone has a ``sung`` of its own.
    Last comes the empty place for the song's recording (``RECORDING_PLACE``), and the page's policy lets it load
    sound from the server that sent it (``_page``'s ``media``).
    """
    sheet, song_key, origin, data = _read_song(cho, key, key_source, transpose)
    data["start"] = start
    if versions is not None:
        data["versions"] = versions
    if kinds is not None:
        data["kinds"] = dict(kinds)
    if video is not None:
        data["video"] = dict(video)
    if harmonica:
        data["harmonicaTabs"] = [{k: v for k, v in tab.items() if k != "harp"} for tab in harmonica]
        harps = [tab["harp"] for tab in harmonica if isinstance(tab.get("harp"), int)]
        if song_key is not None and harps:
            sounds = song_key.tonic + (sheet.capo or 0)  # a harmonica takes no capo: the key the song sounds in
            data["harpTabs"] = list(dict.fromkeys((h - sounds) % 12 for h in harps))
    if guitar:
        data["guitar"] = list(guitar)
        clean = clean_title(sheet.title or "")
        data["guitarDownload"] = [download_name(sheet.artist or "", clean, name) for name in guitar]
    if heard is not None and (chords := heard_chords(sheet.chords, snap_to_beats(heard.segments, heard.beats),
                                                     shift or 0.0)) is not None:
        data["heard"] = chords
    sung = sung_lines(_drawn_lines(sheet), timed) if timed else None
    if heard is not None:
        sung = _with_chart(sheet, heard, shift or 0.0, timed, sung)
    if sung is not None:
        data["sung"] = sung
    style, script = _assets()
    title = sheet.title or "Untitled"
    page_title = f"{title} · {sheet.artist}" if sheet.artist else title
    names = names_table("hanzi" in data, [title, sheet.artist, page_title])
    return _page(
        page_title,
        _body(sheet, title, song_key, origin, pdf, tuning=data.get("tuningName"), export=export,
              guitar=bool(guitar) and not lists_guitar(kinds), names=names, pdf_traditional=pdf_traditional,
              credit=video is not None, model=model)
        + json_block("song", data) + (json_block("song-names", names) if names else "") + RECORDING_PLACE,
        styles=(style,),
        scripts=(_sound(), _overlay(), _instruments(), _winds(), _handpan(), _layers(), _kinds(), _hold(), _player(),
                 script),
        names=names,
        head_scripts=(_screen(),),
        media=True,
    )


_CHORD_MARKUP = re.compile(r"\[/?ch\]")


def _with_chart(sheet: Sheet, heard: Heard, shift: float, timed: Sequence[Sequence],
                sung: list[list[int | None]] | None) -> list[list[int | None]] | None:
    """``sung`` with an auto sheet's chart rows timed bar by bar (``sung.chart_lines``): the layout run again over what
    was heard (merge.py ``chart_rows``), over the timed lyrics as it laid them out (on the audio's clock, the lyrics'
    plus ``shift``, to the millisecond; none before 0), then over none (a chart of the whole song, whose rows alone
    light); the first whose rows are the sheet's lines of chords alone as written, in order, times them. Neither:
    ``sung`` as it was (the sheet was edited, or laid out over other lyrics). Right or nothing."""
    found = chart_timing(sheet, heard, shift, timed)
    return sung if found is None else chart_lines(sung, found[0], shift, found[1])


def chart_timing(sheet: Sheet, heard: Heard, shift: float, timed: Sequence[Sequence]
                 ) -> tuple[list[tuple[int, tuple[tuple[float, float], ...]]], bool] | None:
    """``_with_chart``'s rows: each of the sheet's lines of chords alone, its index among the lines the page draws
    (``_drawn``) and the bars it stands for (merge.py ``ChartRow.bars``), and whether the sheet is a chart of the whole
    song (laid out over no timed lines); None where neither layout writes the sheet's rows, or it writes none."""
    drawn = _drawn(sheet)
    written_rows = [(n, written(line, sheet.chords)) for n, line in enumerate(drawn) if isinstance(line, ChordRow)]
    times = [x for s in heard.segments for x in (s.start, s.end)] + list(heard.beats) + list(heard.downbeats)
    if not written_rows or not all(math.isfinite(x) for x in times):
        return None  # a hearing no model gives (NaN, an infinity) is laid out by no rule both sides share
    laid = [(at, text) for t, text in timed if (at := round(t + shift, 3)) >= 0]
    for lines in ([laid, []] if laid else [[]]):
        rows = chart_rows(heard.segments, heard.beats, heard.downbeats, lines)
        if [_CHORD_MARKUP.sub("", row.text) for row in rows] == [text for _, text in written_rows]:
            return [(n, row.bars) for (n, _), row in zip(written_rows, rows)], not any(text for _, text in lines)
    return None


def names_table(chinese: bool, texts: list[str]) -> dict[str, dict[str, str]] | None:
    """The page's ``names`` block: ``texts`` (a song's title, its artist's name, the page's title) in either script
    (``hanzi.names``), for a page whose sheet is Chinese (``chinese``: its data has ``hanzi``); None for any other
    page, or one whose names are the same in either script."""
    if not chinese:
        return None
    found = hanzi.names([text for text in texts if text])
    return found if any(found.values()) else None


def written_script(cho: str) -> str | None:
    """"simplified" or "traditional": the characters a ChordPro sheet's Chinese is written in, as its page judges them
    (``hanzi.written_in_traditional`` of the texts it writes, ``_written_texts``), for its PDFs in either (render.py);
    None for a sheet in no Chinese (``is_chinese``)."""
    sheet = parse_sheet(cho)
    if not pinyin.is_chinese(_drawn_lines(sheet)):
        return None
    return "traditional" if hanzi.written_in_traditional(_written_texts(sheet)) else "simplified"


def is_chinese(cho: str) -> bool:
    """Whether a ChordPro sheet's words are Chinese, as its page judges them for its Pinyin and its Chinese characters
    (``pinyin.is_chinese`` of the lines it draws): the rule for its names (``names_table``) and its PDFs too."""
    return pinyin.is_chinese(_drawn_lines(parse_sheet(cho)))


def zh_attr(text: str, names: Mapping[str, Mapping[str, str]] | None) -> str:
    """`` data-zh="…"``, the name ``text`` as written, on an element that shows it, where the page's ``names``
    convert it; "" elsewhere, and on every page whose names they don't."""
    if names is None or not any(text in table for table in names.values()):
        return ""
    return f' data-zh="{escape(text)}"'


def viewer_csp(page: bytes) -> str:
    """The Content-Security-Policy header a server sends with ``page``, a viewer caracole wrote:
    a sheet.html, or a songbook.html (``book.songbook_csp`` is this function).

    It is the page's own policy, as its ``<meta>`` tag holds it (its scripts and stylesheets,
    by their hashes, and nothing else to load, no form to send, no base to change), with a
    sandbox, which a ``<meta>`` policy can't set: the page then runs in an origin of its own,
    with no cookie and no way to ask the server for anything. Its scripts still run; they have
    no storage there, and keep the transposition, the mode, the capo, the text size and the
    scroll speed in the address (``#t=2&mode=aeolian&fs=20&speed=8``; a songbook's song too,
    ``#song-3``) alone, as they do everywhere besides their storage. It may download what a
    link it follows answers as an attachment (``allow-downloads``): Export PDF's link is the
    download itself (web/export_routes.py), and the page stays where it is.

    The policy is the page's, not this caracole's: a page written before an upgrade carries
    the hashes of the scripts and styles it was written with, and keeps them until the next
    render writes it again. A page whose policy can't be read, or would not fit in a header,
    gets a sandbox that runs and loads nothing (``_NOTHING``).

    Serve only a page still as caracole wrote it (``render.written_file``, ``library.holds``;
    ``songbook.pages_written``): anyone with a synced device can put a page of their own in the
    library, and its policy too.
    """
    found = _META_POLICY.search(page)
    try:
        policy = unescape(found.group(1).decode("utf-8")) if found else ""
    except UnicodeDecodeError:
        policy = ""
    return "sandbox allow-scripts allow-downloads; " + policy if _HEADER_TEXT.fullmatch(policy) else _NOTHING


# The page's own policy, as ``_page`` writes it; what a header may hold (no line break);
# and the header for a page whose policy can't be read: a sandbox that runs and loads nothing.
_META_POLICY = re.compile(rb'<meta http-equiv="Content-Security-Policy" content="([^"<>]*)">')
_HEADER_TEXT = re.compile(r"[ -~]+")
_NOTHING = "sandbox; default-src 'none'; base-uri 'none'; form-action 'none'"


def _page(title: str, body: str, *, styles: tuple[str, ...], scripts: tuple[str, ...],
          names: Mapping[str, Mapping[str, str]] | None = None, head_scripts: tuple[str, ...] = (),
          media: bool = False) -> str:
    """A whole page, sheet.html or songbook.html: its head (its design, ``pages_meta``; ``title``, the icon, the stylesheets, then
    ``head_scripts``, which run before the body is read, and the policy that allows exactly them and the scripts, an
    image from a data: URI, the icon, and nothing to load, no form to send, no base to change), ``body``, then the
    scripts, which run once the page is read, in their order. The policy names the scripts in the page's order, the
    head's first; with ``media`` it lets the page load sound from where the page itself came from. The title is marked as a name the page's ``names`` convert (``zh_attr``)."""
    policy = (
        f"default-src 'none'; script-src {' '.join(map(sha256_source, head_scripts + scripts))}; "
        f"style-src {' '.join(map(sha256_source, styles))}; img-src data:; "
        f"{"media-src 'self'; " if media else ''}base-uri 'none'; form-action 'none'"
    )
    # One join, so the page is copied once: its script and stylesheet alone are some 66 kB.
    return "".join((
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '<meta name="color-scheme" content="light dark">\n<meta name="referrer" content="same-origin">\n',
        pages_meta(),
        f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n',
        PAGE_ICON,
        f"<title{zh_attr(title, names)}>{escape(title)}</title>\n",
        *(f"<style>{style}</style>\n" for style in styles),
        *(f"<script>{script}</script>\n" for script in head_scripts),
        "</head>\n<body>\n",
        body,
        *(f"<script>{script}</script>\n" for script in scripts),
        "</body>\n</html>\n",
    ))


# --- the key and the data ------------------------------------------------------------------------


def _read_song(cho: str, key: str | None, key_source: str | None,
               transpose: int) -> tuple[Sheet, Key | None, str | None, dict[str, Any]]:
    """A ChordPro sheet as its page shows it: the sheet read, the key of its shapes and where that came
    from in words (``_song_key``), and the data its block gives the script (``_data``), with ``tuningName``, the
    tuning its notes name (``split_preamble``, the PDF's rule: pdf_text.py), when they name one."""
    sheet = parse_sheet(cho)
    chords = [parse_chord(name, strict=False) for name in sheet.chords]
    song_key, origin = _song_key(sheet, chords, key, key_source)
    data = _data(sheet, chords, song_key, origin, transpose)
    if (tuning := split_preamble(cho.splitlines()).tuning) is not None:
        data["tuningName"] = tuning
    return sheet, song_key, origin, data


def viewer_key(cho: str, key: str | None = None, key_source: str | None = None) -> Key | None:
    """The key of a ChordPro sheet's shapes as its page names it (``build_viewer`` given ``key`` and
    ``key_source``), for what says the same beside the page: the PDF's key line (``key_line_text``)."""
    sheet = parse_sheet(cho)
    return _song_key(sheet, [parse_chord(name, strict=False) for name in sheet.chords], key, key_source)[0]


def _song_key(sheet: Sheet, chords: list[Chord | None], key: str | None,
              source: str | None) -> tuple[Key | None, str | None]:
    """The key of the shapes the sheet's chords are, and where it came from in words. A key named
    for a sheet with a capo may be the one the song sounds in (``theory.shapes_key``); one the chords
    gave (``_OF_THE_SHAPES``) is their shapes', whatever the capo. A letter alone, the sheet's ``{key}`` or
    one from no source keys.py names, is its parallel minor where the chords say so (``theory.named_key``);
    keys.py has read a tab's so already (``keys.sheet_key``), and its "A" is A major, as "A major" is."""
    played = [chords[i] for i in _played(sheet) if chords[i] is not None]
    capo = sheet.capo or 0
    if (found := parse_key(key)) is not None:
        if source in _OF_THE_SHAPES:
            return found, _origin(source)
        if source not in _SOURCES:
            found = named_key(key, capo, played) or found
        return shapes_key(found, capo, played), _origin(source)
    if (found := named_key(sheet.key, capo, played)) is not None:
        return shapes_key(found, capo, played), "from the sheet"
    found = estimate_key(played)
    return found, GUESSED if found else None


def _origin(source: str | None) -> str:
    if source is None:
        return "from the song's entry"
    words = " ".join(str(source).split())[:40]
    return _SOURCES.get(words.lower(), f"from {words}")


def _played(sheet: Sheet) -> list[int]:
    """The sheet's chords in the order they are played, repeats and all."""
    return [c for section in sheet.sections for c in _chords_in(section)]


def _data(sheet: Sheet, chords: list[Chord | None], key: Key | None, origin: str | None,
          transpose: int) -> dict[str, Any]:
    needed: set[str] = set()
    kinds: dict[str, Chord] = {}  # each kind of chord the page shows, by its piano key: the piano's positions

    def rep(chord: Chord | None) -> list[Any] | None:
        if chord is None:
            return None
        kinds.setdefault(instruments.piano_key(chord), chord)
        fingering, nearest, slash = voicing_keys(chord)
        needed.add(fingering)
        if slash:
            needed.add(slash)
        return [chord.root, chord.suffix, chord.bass, fingering, int(nearest), slash]

    data: dict[str, Any] = {
        "chords": [rep(c) for c in chords],
        "key": None if key is None else {"tonic": key.tonic, "mode": key.mode, "from": origin},
        "transpose": transpose,
        "capoSheet": sheet.capo,
        "tempoSheet": sheet.tempo,
        "modes": [],
        "mapped": {},
        "alts": {},
        "names": {"": " ".join(spelling(None))},
        "keyNames": {},
        "capo": {},
        "qualities": DISPLAY,
    }
    mapped_by_mode: dict[str, list[Chord | None]] = {}
    alts_by_mode: dict[str, list[list[Chord]]] = {}
    if key is not None:
        data["modes"] = list(MODES)
        for mode in MODES:
            in_mode = Key(key.tonic, mode)
            mapped = mapped_by_mode[mode] = [None if c is None else map_chord(c, key, mode) for c in chords]
            alts_by_mode[mode] = [[] if c is None else alternatives(c, in_mode) for c in mapped]
            data["mapped"][mode] = [rep(c) for c in mapped]
            data["alts"][mode] = [[rep(a) for a in options] for options in alts_by_mode[mode]]
            data["names"][mode] = [" ".join(spelling(Key(t, mode))) for t in range(12)]
            data["keyNames"][mode] = [key_name(Key(t, mode)) for t in range(12)]
            data["capo"][mode] = [
                [[fret, key_name(shapes)]
                 for fret, shapes in capo_hints(Key((key.tonic + t) % 12, mode), capo=sheet.capo or 0)]
                for t in range(12)
            ]
    data["voicings"] = page_voicings(needed) | instruments.page_voicings(needed, list(kinds.values()))
    data["instruments"] = instruments.entries(needed)
    if key is not None:
        data["easy"] = {table: instruments.easy_keys(table) for table in instruments.EASY}
    data["shapes"] = shapes_of(sheet)
    data["parts"] = part_names_of(sheet)  # each part's name, by its place: the marks' pill names them (viewer.js)
    data.update(harmony_tables.tables(chords, key, _places(sheet), mapped_by_mode, alts_by_mode))
    data.update(harp.tables(key, mapped_by_mode, alts_by_mode))
    data.update(winds.tables(chords, key, mapped_by_mode, alts_by_mode))
    data["winds"] = {**winds.fingering_data(), "harps": harp.layouts(), "variants": instruments.variants_data(),
                     "pans": handpan.static_data()}
    data["library"] = LIBRARY_PAGE
    if (readings := pinyin.readings(_drawn_lines(sheet))) is not None:
        data["pinyin"] = readings
        data["hanzi"] = hanzi.scripts(_written_texts(sheet))
    return data


def _drawn_lines(sheet: Sheet) -> list[str]:
    """The text of each line of the song's sections as the page draws one (a ``p.l``: a sung line's words, none
    for a line of chords alone, a line of text's), in the page's order: the lines the data's ``pinyin`` reads.
    The notes before the song are none of them."""
    return [_words_of(line) for line in _drawn(sheet)]


def _drawn(sheet: Sheet) -> list[Line]:
    """The lines of the song's sections the page draws as a ``p.l`` (``_drawn_lines``' lines), in the page's order."""
    return [line for section in _shown(sheet)[1] for line in section.lines
            if isinstance(line, (Lyrics, ChordRow, Text))]


def _words_of(line: Line) -> str:
    """A line's words as its page writes them (a ``p.l``'s, its chords left out; a tab whole), "" for a line of
    chords alone or a blank one."""
    if isinstance(line, Lyrics):
        return "".join(text for _, text in line.parts)
    if isinstance(line, Text):
        return line.text
    if isinstance(line, Tab):
        return "\n".join(line.lines)
    return ""


def _written_texts(sheet: Sheet) -> list[str]:
    """Every text the sheet's page writes in its words, which the data's ``hanzi`` gives in either script: the
    notes before the song (each line of their peek, and each line), then each section's label and each line's
    words, a tab's whole."""
    pre, sections = _shown(sheet)
    out = [*_peek(pre, sheet.chords), *(_words_of(line) for line in pre.lines)] if pre else []
    for section in sections:
        out += [section.label] if section.label else []
        out += [_words_of(line) for line in section.lines]
    return out


def _peek(section: Section, names: list[str]) -> list[str]:
    """The lines the folded notes before the song show in their summary: their first two, chords and all, for
    notes of more than two lines; none for fewer, which aren't folded."""
    lines = [line for line in section.lines if not isinstance(line, Blank)]
    return [written(line, names).strip() for line in lines[:2]] if len(lines) > 2 else []


def _shown(sheet: Sheet) -> tuple[Section | None, list[Section]]:
    """The sheet as its page shows it: the notes before the song (``preamble_section``), or None, and the
    song's sections, each a ``section.sec`` on the page (what follows the notes in their section, a riff
    and on, stays a section of the song). The notes are without the line that states the sheet's tempo
    (``_tempo_line``), which the head's facts say (``facts_html``): None where it was their only one."""
    sections = list(sheet.sections)
    pre = preamble_section(sheet)
    if pre is not None:
        rest = sections[0].lines[len(pre.lines):]
        while rest and isinstance(rest[0], Blank):
            rest = rest[1:]
        sections[:1] = [Section(None, lines=rest)] if rest else []
        if (n := _tempo_line(pre, sheet.tempo)) is not None:
            pre = _without(pre, n)
    return pre, sections


def _tempo_line(pre: Section, tempo: int | None) -> int | None:
    """Where among the notes before the song the sheet's tempo is stated: the place of their first line of text
    that states it (``sheet.stated_tempo``: the notes are the sheet's first lines, so the line that gave it its
    ``tempo``), or None for notes that state none (a sheet with no tempo, or one stated in the song)."""
    if tempo is None:
        return None
    return next((n for n, line in enumerate(pre.lines) if isinstance(line, Text) and stated_tempo(line.text) == tempo),
                None)


def _without(pre: Section, n: int) -> Section | None:
    """The notes before the song without their line ``n``: the blank lines around it go with it, but for one where
    it stood between two notes with a blank line on either side of it; None for no line left."""
    before, after = list(pre.lines[:n]), list(pre.lines[n + 1:])
    gap = bool(before and isinstance(before[-1], Blank)) or bool(after and isinstance(after[0], Blank))
    while before and isinstance(before[-1], Blank):
        before.pop()
    while after and isinstance(after[0], Blank):
        after.pop(0)
    lines = before + ([Blank()] if gap and before and after else []) + after
    return Section(None, lines=lines) if lines else None


def noted_tempo(sheet: Sheet) -> int | None:
    """The sheet's tempo where the notes before the song state it, which the head's facts say in their
    place (``facts_html``); None for a sheet that states none, or states it in the song, where its line stays."""
    pre = preamble_section(sheet)
    return sheet.tempo if pre is not None and _tempo_line(pre, sheet.tempo) is not None else None


def section_places(sheet: Sheet) -> list[int | None]:
    """Each of ``sheet.sections``' place among the song's sections its page shows (``_shown``: a part, counted from
    0), None for one the page shows as no part: the first, where the notes before the song take it whole. What
    follows the notes in their section is the first part, and the later sections count on from it."""
    dropped = len(sheet.sections) - len(_shown(sheet)[1])  # 1 where the notes take the first section whole
    return [None if n < dropped else n - dropped for n in range(len(sheet.sections))]


def part_names_of(sheet: Sheet) -> list[str]:
    """The name of each part of the sheet's page (``_shown``'s song sections), from its heading
    (``sections.part_names``): what the library and the sheet call it."""
    return part_names([section.label for section in _shown(sheet)[1]])


def _chords_in(section: Section) -> list[int]:
    order: list[int] = []
    for line in section.lines:
        if isinstance(line, Lyrics):
            order += [c for c, _ in line.parts if isinstance(c, int)]
        elif isinstance(line, ChordRow):
            order += [c for c in line.items if isinstance(c, int)]
    return order


def _places(sheet: Sheet) -> list[tuple[int, int]]:
    """Each chord's place on the page, in the page's order (the script's ``#sheet .c``): (its index, its
    section among the song's ``section.sec``, -1 in the notes before the song)."""
    pre, sections = _shown(sheet)
    places = [(c, -1) for c in _chords_in(pre)] if pre else []
    for n, section in enumerate(sections):
        places += [(c, n) for c in _chords_in(section)]
    return places


def shapes_of(sheet: Sheet) -> dict[str, dict[str, Any]]:
    """The shapes the sheet's page shows for its chords (its data's ``shapes``: ``voicings.sheet_shapes``,
    by ``voicings.shape_key``), for what shows the same beside the page: the PDF's chord diagrams."""
    return sheet_shapes(_given_shapes(sheet))


def _given_shapes(sheet: Sheet) -> list[tuple[Chord, Position]]:
    """The fingerings the sheet gives its chords, in order: its ``{define}``s, then its chord
    legend's lines, wherever they are (a legend's line in a tab too)."""
    given = [found for value in sheet.defines if (found := parse_define(value))]
    for section in sheet.sections:
        for line in section.lines:
            if isinstance(line, Tab):
                given += [entry for text in line.lines for entry in chord_legend(text)]
            elif not isinstance(line, Blank):
                given += chord_legend(written(line, sheet.chords))
    return given


# --- the page ------------------------------------------------------------------------------------


# The guitar's open strings, low to high, as the Tuning line names them for a sheet that names no tuning of its own
GUITAR_STRINGS = " ".join(spelling(None)[n % 12] for n in instruments.GUITAR.tuning)


def facts_html(key: Key | None, origin: str | None, capo: int, tuning: str | None, *, chords: bool,
               suffix: str = "", tempo: int | None = None, model: str | None = None, video: bool = False) -> str:
    """The song's facts under its title, as HTML, for the sheet as written on the guitar: a ``dl.facts`` (``#facts``,
    a songbook's song's ``#facts-N`` by ``suffix``) of its lines, each a ``div.fact`` named by its ``data-fact``, a
    ``dt`` and a ``dd``, as viewer.js redraws them for the song as it is played. One row where the window has the
    room, in this order (the owner's of 2026-12-18: the head as short as it can be, every fact of the sheet on the
    one row):

    - Key, where the sheet has one: with no capo the key ("Am"), with one the key of the shapes played and the key the
      song sounds in, as Cifra Club's key line says it ("Em shapes · sounds F#m"): "Key Em" alone would read as the
      song's key. Where the key came from (``origin``) is the key list's to say (``_KEY_LIST``'s ``#key-from``), not
      the head's, which keeps to one line.
    - Capo: "none", or its fret.
    - Tuning: ``tuning``, the one the sheet's notes name (``sheet.split_preamble``, the PDF's rule), else the guitar's
      strings (``GUITAR_STRINGS``).

    Then what the sheet says of itself (``sheet_facts`` gives the three), which the script keeps as written:

    - Tempo: ``tempo``, the tempo the notes before the song state ("136 bpm": ``noted_tempo``), whose line the notes
      are drawn without (``_shown``); the ChordPro text keeps the line, and so do the PDF and a songbook's PDF.
    - Chords from: ``model``, the model that heard an auto sheet's chords ("BTC": autochords/sheet.py
      ``chord_model``).
    - with ``video``, the place for the YouTube video an auto sheet's audio came from (``#credit``), which the script
      fills: YouTube's mark, the video's title a plain link to it, which a sandbox, a file and the app follow in the
      same tab as the page's other links (a new window is a popup, which the sandbox refuses: ``viewer_csp``), and
      its channel.

    A sheet with no chords (``chords``: a tab alone, words alone) has its Capo line alone of the first three, where
    it names a capo (the fret its tab is played at, "2"). No fact at all: "". Nothing here is part of the sheet
    (``article.sheet``), so none of it counts in whether the window shows the song whole (viewer.js ``layout()``).
    """
    rows = []
    if chords and key is not None:
        if not capo:
            said = f"<b>{escape(key_name(key))}</b>"
        else:
            said = f"<b>{escape(key_name(key))}</b> shapes · sounds <b>{escape(key_name(sounding(key, capo)))}</b>"
        rows.append(_FACT.format("key", "Key", said))
    if chords:
        rows.append(_FACT.format("capo", "Capo", str(capo) if capo else "none"))
        rows.append(_FACT.format("tuning", "Tuning", escape(tuning or GUITAR_STRINGS)))
    elif capo:
        rows.append(_FACT.format("capo", "Capo", str(capo)))
    if tempo is not None:
        rows.append(_TEMPO_FACT.format(tempo))
    if model is not None:
        rows.append(_MODEL_FACT.format(escape(model)))
    if video:
        rows.append(_VIDEO_FACT)
    if not rows:
        return ""
    return f'<dl class="facts" id="facts{suffix}">\n' + "".join(rows) + "</dl>\n"


# A fact of the head's row (``facts_html``): its name, its label, its value;
_FACT = '<div class="fact" data-fact="{}"><dt>{}</dt><dd>{}</dd></div>\n'
# the tempo the sheet's notes state, its beats a minute in the ``{}``;
_TEMPO_FACT = '<div class="fact tempo" data-fact="tempo"><dt>Tempo</dt><dd>{} bpm</dd></div>\n'
# which model heard an auto sheet's chords, its name in the ``{}``;
_MODEL_FACT = '<div class="fact notice" data-fact="model"><dt>Chords from</dt><dd>{}</dd></div>\n'
# and the place of the YouTube video the recording came from (the data's ``video``), which the script fills.
_VIDEO_FACT = '<div class="fact credit" data-fact="video" id="credit" hidden><dt></dt><dd></dd></div>\n'


def sheet_facts(sheet: Sheet, *, model: str | None = None, credit: bool = False) -> dict[str, Any]:
    """What a sheet says of itself in its head's row, as ``facts_html``'s keywords: the ``tempo`` its notes state;
    for an auto sheet, the ``model`` that heard its chords: ``model``, as the sheet's record names it (render.py,
    autochords/sheet.py ``chord_model``), else this build's own (a songbook's song, read from its .cho, which names
    none); and with ``credit``, the ``video``'s place."""
    if sheet.auto and model is None:
        from caracole.autochords.sheet import chord_model

        model = chord_model()
    return {"tempo": noted_tempo(sheet), "model": model if sheet.auto else None, "video": credit}


def key_line_text(key: Key | None, capo: int | None) -> str:
    """The key line in words, the PDF's (pdf_text.py's subtitle): the page's Capo and Key lines (``facts_html``) on
    one line, without where the key came from: "Em shapes · capo 2 · sounds F#m", "Key Em", "Capo 2" for a sheet with
    no key, else ""."""
    capo = capo or 0
    if key is None:
        return f"Capo {capo}" if capo else ""
    if not capo:
        return f"Key {key_name(key)}"
    return f"{key_name(key)} shapes · capo {capo} · sounds {key_name(sounding(key, capo))}"


def _body(sheet: Sheet, title: str, key: Key | None, origin: str | None, pdf: str | None, *,
          tuning: str | None = None, export: bool = True, guitar: bool = False,
          names: Mapping[str, Mapping[str, str]] | None = None, pdf_traditional: str | None = None,
          credit: bool = False, model: str | None = None) -> str:
    pdf_link = pdf_line([(pdf, "PDF", pdf_traditional)]) if pdf else ""
    return (
        '<div class="page">\n<header class="head">\n<div class="title-row">'
        f'<a class="back" href="{LIBRARY_PAGE}" aria-label="Library" title="Library">‹</a>\n'
        f"<h1{zh_attr(title, names)}>{escape(title)}</h1></div>\n"
        + byline(sheet.artist, names)
        + facts_html(key, origin, sheet.capo or 0, tuning, chords=bool(sheet.chords),
                     **sheet_facts(sheet, model=model, credit=credit))
        + "</header>\n"
        + _song_html(sheet)
        + _footer(pdf_link)
        + "</div>\n"
        + _with_player(_with_guitar(_SHEET_CONTROLS if export else _CONTROLS, guitar))
        + _VERSION_LIST
    )


def pdf_line(files: list[tuple[str, str, str | None]]) -> str:
    """The links to the files beside a page, as its foot lists them: each ``(name, label, the name of its twin in
    Traditional characters or None)``, the twin as the link's ``data-trad``, which the script follows while the page
    shows its Chinese in Traditional characters."""
    return "".join(f'<a class="pdf" href="{escape(quote(name))}"'
                   + (f' data-trad="{escape(quote(twin))}"' if twin else "") + f">{label}</a>\n"
                   for name, label, twin in files)


def byline(artist: str, names: Mapping[str, Mapping[str, str]] | None = None) -> str:
    """The head's second line, on sheet.html, a kept version's page and a harmonica tab's page: the artist
    (``artist_line``) and the version line (``_VERSIONS``) side by side, a dot between them where both show
    (viewer.css ``.byline``)."""
    return '<div class="byline">' + artist_line(artist, names) + _VERSIONS + "</div>\n"


def artist_line(artist: str, names: Mapping[str, Mapping[str, str]] | None = None) -> str:
    """The artist's line under a song's title, on sheet.html, a kept version's page and a songbook's song alike, as
    HTML: their name, a link to the library page on their songs (``LIBRARY_PAGE``, with ``#by=`` and the name, every
    character of it but a letter, a digit and -._~ percent-encoded), as pressing their name there does: served by
    caracole serve, the search for them, which asks no site; from a file and in the Android app's copy, their songs
    alone (library.js reads ``by``). A plain link, which a sandbox, a file and the app follow with no script; the name
    in a span of its own, which the focus ring goes round (viewer.css), marked as a name the page's ``names`` convert
    (``zh_attr``). None for a sheet that names no artist."""
    if not artist:
        return ""
    href = f"{LIBRARY_PAGE}#by={quote(artist, safe='')}"
    return (f'<p class="artist"><a href="{escape(href)}" title="{escape(f"Songs by {artist}")}">'
            f"<span{zh_attr(artist, names)}>{escape(artist)}</span></a></p>\n")


def _song_html(sheet: Sheet, suffix: str = "", named: str = "") -> str:
    """What follows a song's header, on sheet.html and in a songbook alike: the rail of necks (a wide screen's: a
    neck per chord) and the strip of chord shapes the script fills in, and the sheet, marked Chinese when its words
    or names are (``named``: what a songbook calls the song). ``suffix`` tells a songbook's songs apart ("-3"). What
    the sheet says of itself (the model that heard an auto sheet's chords, its video, its tempo) is the head's to say
    (``facts_html``), nothing here."""
    lang = ' lang="zh"' if has_han(named + sheet.title + "".join(_texts(sheet))) else ""
    return (
        f'<aside class="necks" id="necks{suffix}" hidden aria-label="Instruments"></aside>\n'
        + f'<div class="strip" id="strip{suffix}" hidden></div>\n'
        + f'<article class="sheet" id="sheet{suffix}"{lang}>\n{_sheet_html(sheet)}</article>\n'
    )


def _footer(links: str) -> str:
    """The foot of a page: ``links`` to the files beside it, chords-db's credit and licence (MIT: it
    goes with every copy of its fingerings), and a word on keeping the page private."""
    return (
        '<footer class="foot">\n'
        + links
        + f'<p>Chord shapes from <a href="{CREDIT_URL}">chords-db</a>, © 2016 David Rubert, MIT licence.</p>\n'
        + f'<details class="licence"><summary>chords-db licence</summary><pre>{escape(_credit_notice())}</pre></details>\n'
        + "<p>Private page: the lyrics and chords are other people's work.</p>\n"
        + "</footer>\n"
    )


@lru_cache(maxsize=1)
def _credit_notice() -> str:
    """chords-db's copyright and permission notice (MIT): it goes with every copy of its
    fingerings, and each page holds some."""
    text = LICENSE_FILE.read_text(encoding="utf-8")
    return text[text.index("MIT License"):].strip()


def _texts(sheet: Sheet) -> list[str]:
    out = []
    for section in sheet.sections:
        for line in section.lines:
            if isinstance(line, Lyrics):
                out += [text for _, text in line.parts]
            elif isinstance(line, Text):
                out.append(line.text)
    return out


def _sheet_html(sheet: Sheet) -> str:
    pre, sections = _shown(sheet)
    return ((_preamble_html(pre, sheet.chords) if pre else "")
            + "".join(_section_html(s, sheet.chords) for s in sections))


def _preamble_html(section: Section, names: list[str]) -> str:
    """The preamble in small, muted type, folded after its first two lines: those two as plain text
    in the summary of a ``<details>``, to read at a glance, and every line inside; open, the summary
    names it, beside Less. A preamble of two lines has nothing more to show, and isn't folded."""
    body = "\n".join(_line_html(line, names) for line in section.lines)
    if not (lines := _peek(section, names)):
        return f'<div class="pre">\n{body}\n</div>\n'
    peek = "<br>".join(escape(line) for line in lines)
    return (
        f'<details class="pre">\n<summary><span class="peek">{peek}</span><span class="named">Notes</span>'
        '<span class="more">More</span><span class="less">Less</span></summary>\n'
        f'<div class="pre-body">\n{body}\n</div>\n</details>\n'
    )


def _section_html(section: Section, names: list[str]) -> str:
    cls = "sec chorus" if section.chorus else "sec"
    out = [f'<section class="{cls}">']
    if section.label:
        out.append(f'<h2 class="lbl">{escape(section.label)}</h2>')
    out += [_line_html(line, names) for line in section.lines]
    out.append("</section>\n")
    return "\n".join(out)


def _chord_html(index: int, names: list[str]) -> str:
    return f'<b class="c" data-c="{index}" tabindex="0" role="button">{escape(names[index])}</b>'


def _mark_html(mark: str) -> str:
    return f'<i class="m">{escape(mark)}</i>'


_BEAT = '<span class="beat" aria-hidden="true">·</span>'


def _bars_html(found: Bars, names: list[str]) -> str:
    """A line of chords alone that writes bars, as a row of bar cells (``sheet.bars``): the marks before its first
    chord, a ``barcell`` for each bar, each item in it followed by a dot for each of its beats after its first (an
    empty bar's four), then the marks after its last chord. One ``p.l``, as a line of chords is."""
    def item(it: int | str) -> str:
        return _chord_html(it, names) if isinstance(it, int) else _mark_html(it)

    cells = ("".join(item(it) + _BEAT * (beats - 1) for it, beats in cell) if cell else _BEAT * BEATS
             for cell in found.cells)
    return ('<p class="l chords bars">' + "".join(_mark_html(m) for m in found.lead)
            + "".join(f'<span class="barcell">{cell}</span>' for cell in cells)
            + "".join(_mark_html(m) for m in found.tail) + "</p>")


def _line_html(line, names: list[str]) -> str:
    """A line of the sheet as HTML: a chord legend's line (``sheet.is_legend``) is a ``legend``, whose chords
    viewer.js leaves as written, whatever the version. A line of chords alone that writes bars, and is no legend,
    is a row of bar cells (``_bars_html``).

    A sung line is a column for each chord (``s``: the chord over its first word) and for each other word (``w``),
    where a narrow screen may wrap the line. A word a chord falls inside (``_glued``: "dis[E]courteously",
    "[C]a[G]la[D]bama", "wo[G][D]rd") is one ``span.word`` of its columns, which wraps whole."""
    legend = " legend" if is_legend(line, names) else ""
    if isinstance(line, Lyrics):
        texts = [text for _, text in line.parts]
        groups: list[list[str]] = []  # the columns, a group a word: one alone, or those a chord falls inside
        for k, (head, text) in enumerate(line.parts):
            words = _words(text)
            if head is not None:
                top = _chord_html(head, names) if isinstance(head, int) else _mark_html(head)
                first = escape(words.pop(0)) if words else ""
                column = f'<span class="s">{top}<span class="y">{first}</span></span>'
                # the nearest texts either side of the chord, through a part with no text ("wo[G][D]rd")
                before = next((t for t in reversed(texts[:k]) if t), "")
                after = next((t for t in texts[k:] if t), "")
                if groups and _glued(before, after):
                    groups[-1].append(column)
                else:
                    groups.append([column])
            groups += [[f'<span class="w">{escape(w)}</span>'] for w in words]
        out = (group[0] if len(group) == 1 else f'<span class="word">{"".join(group)}</span>' for group in groups)
        return f'<p class="l{legend}">{"".join(out)}</p>'
    if isinstance(line, ChordRow):
        if not legend and (found := bars(line)) is not None:
            return _bars_html(found, names)
        items = [_chord_html(i, names) if isinstance(i, int) else _mark_html(i) for i in line.items]
        return f'<p class="l chords{legend}">{" ".join(items)}</p>'
    if isinstance(line, Text):
        return f'<p class="l">{escape(line.text)}</p>'
    if isinstance(line, Tab):
        return f'<pre class="tab">{escape(chr(10).join(line.lines))}</pre>'
    assert isinstance(line, Blank)
    return '<div class="gap"></div>'


def _wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in ("W", "F")


def _glued(before: str, after: str) -> bool:
    """Whether a chord between ``before`` and ``after``, the nearest texts either side of it, sits inside a word:
    both are texts, and ``_words`` would cut neither at the end of ``before`` nor at the start of ``after`` (no space
    and no wide character on either side)."""
    return bool(before) and bool(after) and not any(ch.isspace() or _wide(ch) for ch in (before[-1], after[0]))


def _words(text: str) -> list[str]:
    """``text`` cut where a line may wrap: after each word's trailing spaces, and around each
    wide (CJK) character, which wraps on its own."""
    words: list[str] = []
    word = ""
    for ch in text:
        if not ch.isspace() and word and (_wide(ch) or word[-1].isspace() or _wide(word[-1])):
            words.append(word)
            word = ""
        word += ch
    if word:
        words.append(word)
    return words


# The bar at the foot of the page, the settings, the key list and the chord card the script fills in; hidden
# until it runs. The bar, in the order a keyboard reaches it: the song a semitone down or up, its key in short
# between them (for the eye; whole for a screen reader), a button that opens the key list (``_KEY_LIST``: the twelve
# keys a tap away; disabled on a sheet with no key); right after it, the rail of necks shown or hidden (from
# 1200 px, where there is a rail: pressed while it shows, as the rail's own Hide says; a sidebar, drawn as a path),
# or in its place a neck, the overlay's sheet opened or closed (below 1200 px, where there is no rail: a dialog that
# is not modal, Guitar and Harmonica, overlay.js; frets and a dot, drawn as a path); two chevrons down in a
# disc (``_SCROLL_ICON``), scrolling by itself, pressed while it is on (counting down, scrolling or paused:
# viewer.js); ⋯, the settings, the text size and the theme first (their Text line), where All chord shapes is the
# strip's one switch. Each of those after the key has its word under its icon (``bw``: Instruments, Scroll, More),
# which its name holds (WCAG 2.5.3): the necks' two and ⋯ are named by their words alone, with what they do in their
# titles; Scroll keeps a name that holds its word (Auto-scroll).
# The pill steers the scroll once it starts, above the bar's place, the bar out of the way while the song moves: its
# first button counts down (a ring and the seconds), pauses (❚❚) and resumes (▶); on an auto sheet that keeps what
# was heard (the data's ``heard``), ♪ after it plays the chords along with the song, pressed while it is on, − and +
# its tempo then, and the chord sounding on a small card just above the pill, its name and its shape on the instrument
# played (``along-card``, the pill's last child, out of its row: viewer.js); the status line says so to a screen reader, and the key's (``key-status``, beside it and outside the bar, which is hidden while it is away and in full
# screen) says the key's whole line as − and + move it, the key being a button and no live region. The settings, the
# key list and the card are dialogs that are not modal: nothing dims the song or takes it out of reach while they are
# open (viewer.js).
# The bar is marked data-controls, what full screen hides (html[data-full], viewer.css), with the header's facts and
# the rail of necks; full screen's handle (``_HANDLE``, after the pill: a thin bar at the window's foot, "Show
# controls") brings them back.
#
# The settings, top to bottom (the owner's pick of 2026-12-01, option A): the head, "Settings", then Hide controls
# (``_FULL_OPEN``, full screen), on a sheet Export PDF (``_EXPORT_ROW``: served a link to the PDF, from a file a button
# that unfolds the command under the head, ``_EXPORT_FILE``; the version's words in its title) and ×, each an icon
# named and titled; four sections, each under a small heading, which stays under the head while its rows are in
# view (viewer.css, --panel-head): Text (the size and the theme), Key (Capo, a stepper with a Reset by its label while
# its value differs; the easier capos and an instrument's easy keys; Mode, a menu of the modes, the song's own said
# in it, what the mode played sounds like its title and description), Show (the chord names, Chords, + Numerals,
# Numerals, why there are no numerals for a song with no key, and a switch for each thing on or off, a toggle button
# pressed while it is on: Role colours, its legend in its title and description, All chord shapes, the strip's one
# switch, the song's Guitar Pro files where the version list has no Guitar Pro group, ``_GUITAR_ROW`` after
# ``_GUITAR_AFTER``, and on a sheet with Chinese its characters, Simplified or Traditional, each named in its own
# characters too, then Pinyin, then Strum volume, its label and four speakers on one line: the instrument is the
# rail's Sheet for), Screen (Keep the screen on, the minutes the screen stays on after
# the last touch in a stepper at its right, "Off", "10 min" … "60 min": screen.js keeps them for every page, viewer.js
# draws them; under it a hint, the double tap that hides the controls, said nowhere else); after a rule, Reset all,
# quiet. No Transpose here: the bar's − and + and the key list transpose, the
# key list's key as written and Reset all bring it back. A section none of whose rows shows hides (viewer.js). Harmony
# is no place here: it is the overlay's third tab, which viewer.js draws (``harmonyPane``).
# Each kind of control has one look: a stepper for a number, a segmented control for one of a few, pills or a menu
# for one of many, a switch for on or off, an icon in the head for an action, a row with ↗ for a file to open.
#
# A chord's card heads with the chord, Circle & keyboard (an icon: the chord's notes in a numeral's tooltip, which the
# card closes for; viewer.js shows it where the tooltip has notes to draw) and ×; then one row of small diagrams (the
# owner's pick of 2026-12-01, 6 G), the chord as written first, then every chord to play instead, a tap on one using
# it, on the one shown its next shape; the shape's note; Play … for every …; and one line of the chord's notes and the
# scale for a solo over it.
#
# A numeral's tooltip, top to bottom: the chord as the sheet names it, its numeral and its role in words; the
# numeral's line and the key it is read in; the chord's notes (viewer.js draws them: a twelve-note circle beside
# their list, or tiles over a keyboard), and a line naming a note from outside the key; the button to the other
# view, its two dots beside it marking the one shown, and ▶ Hear it after them, on the same row.
_UNDO = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 1 0 2.6-6.4L3 8"/>'
         '<path d="M3 3v5h5"/></svg>')  # ↺, a Reset's: an arc and its arrowhead
# Scrolling by itself, the bar's (and the harmonica page's, harptab_page._BAR): two chevrons down, stroked. Never an
# arrow down onto a line, which is a copy brought here (Export PDF, the library's Fetch and downloads).
_SCROLL_ICON = ('<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 3l4.5 4.5L12.5 3M3.5 8.5l4.5 4.5 4.5-4.5" '
                'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
                '</svg>')
# Hide controls: full screen, the controls hidden for reading (viewer.js), an icon in the settings' head: four corners
# going out.
_FULL_OPEN = ('<button type="button" class="head-icon" id="full-open" aria-label="Hide controls" title="Hide controls">'
              '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>'
              '</button>')
# Where the Guitar Pro row goes, in Show: after All chord shapes, the strip's switch.
_GUITAR_AFTER = ('<button type="button" class="switch" id="strip-toggle" aria-pressed="false" aria-controls="strip">'
                 'All chord shapes</button>\n')
# Full screen's handle at the window's foot, hidden until it is on: a tap on it brings the controls back.
_HANDLE = '<button type="button" class="handle" id="handle" hidden aria-label="Show controls"></button>\n'
# Export PDF of this version, an icon in the settings' head after Hide controls, the version in words in its title
# (viewer.js): served, a link to the PDF itself, caracole serve's download; from a file, a button that unfolds the
# command that makes it, with Copy, under the head (``_EXPORT_FILE``). An arrow down onto a line, the library's
# download: a copy brought here.
_EXPORT_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>')
_EXPORT_ROW = ('<a class="head-icon" id="export" aria-label="Export PDF" title="Export PDF">' + _EXPORT_ICON + '</a>'
               '<button type="button" class="head-icon" id="export-fold" hidden aria-expanded="false" '
               'aria-controls="export-file" aria-label="Export PDF" title="Export PDF">' + _EXPORT_ICON + '</button>')
_EXPORT_FILE = """<div class="export-file" id="export-file" hidden><p class="hint" id="export-hint"></p>
<code class="cmd" id="export-cmd" hidden></code><button type="button" class="chip" id="export-copy" hidden>Copy</button></div>
"""


# The key list, which the bar's key opens: the twelve keys in the song's mode, the key as written first (on an
# instrument with no capo, the key the song sounds in), across its row, the one played pressed; a tap on one transposes
# the song there (viewer.js drawKeyList, chooseKey). Under its head, where the key came from ("The sheet's key Am,
# from the tab": #key-from, which the head's Key line no longer says). A dialog that is not modal, as the settings are: docked on the bar
# on a phone, the right-hand rail in the settings' place from 900 px. The harmonica tab's page has none.
_KEY_LIST = """<section class="sheet-ui panel keylist" id="key-list" hidden role="dialog" aria-labelledby="key-list-title">
<header class="ui-head"><h2 id="key-list-title" tabindex="-1">Key</h2>
<button type="button" class="x" data-close aria-label="Close">×</button></header>
<p class="hint" id="key-from" hidden></p>
<div class="keys12" id="key-items" role="group" aria-labelledby="key-list-title"></div>
</section>
"""


_CONTROLS = """<div class="bar" id="bar" data-controls hidden role="region" aria-label="Controls">
<div class="bar-in">
<span class="keys" id="keys" role="group" aria-label="Transpose">
<button type="button" class="step" id="t-down" aria-label="Down a semitone">−</button>
<button type="button" class="now" id="key-now" aria-haspopup="dialog" aria-controls="key-list" aria-expanded="false"><span class="k" aria-hidden="true"></span><span class="d" aria-hidden="true"></span><span class="vh" id="key-full"></span></button>
<button type="button" class="step" id="t-up" aria-label="Up a semitone">+</button>
</span>
<a class="tool" id="tuner" hidden title="Tuner"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.25 1h1.5v5.25a2.25 2.25 0 0 0 4.5 0V1h1.5v5.25a3.75 3.75 0 0 1-3 3.675V15h-1.5V9.925a3.75 3.75 0 0 1-3-3.675z"/></svg><span class="bw">Tuner</span></a>
<button type="button" class="tool necks-toggle" id="necks-toggle" hidden title="Instruments" aria-pressed="true" aria-controls="necks"><svg viewBox="0 0 16 16" aria-hidden="true"><path fill-rule="evenodd" d="M3 2h10a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm0 1.5a.5.5 0 0 0-.5.5v8a.5.5 0 0 0 .5.5h10a.5.5 0 0 0 .5-.5V4a.5.5 0 0 0-.5-.5zM3.5 4.5h3v7h-3z"/></svg><span class="bw">Instruments</span></button>
<button type="button" class="tool necks-open" id="necks-open" hidden title="Instruments" aria-haspopup="dialog" aria-controls="necks" aria-expanded="false"><svg viewBox="0 0 16 16" aria-hidden="true"><path fill-rule="evenodd" d="M2.75 4.25h10.5a1.5 1.5 0 0 1 1.5 1.5v4.5a1.5 1.5 0 0 1-1.5 1.5H2.75a1.5 1.5 0 0 1-1.5-1.5v-4.5a1.5 1.5 0 0 1 1.5-1.5zM2.5 5.5v5h11v-5zm2.25 0h1v5h-1zM8 5.5h1v5H8zm3.25 0h1v5h-1zM6.875 7a1 1 0 1 0 0 2a1 1 0 1 0 0-2z"/></svg><span class="bw">Instruments</span></button>
<button type="button" class="tool play" id="scroll" aria-label="Auto-scroll" aria-pressed="false"><span class="disc">""" + _SCROLL_ICON + """</span><span class="bw">Scroll</span></button>
<button type="button" class="tool" id="more" title="Settings" aria-haspopup="dialog" aria-controls="panel" aria-expanded="false"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="2.5" cy="8" r="1.6"/><circle cx="8" cy="8" r="1.6"/><circle cx="13.5" cy="8" r="1.6"/></svg><span class="bw">More</span></button>
</div>
</div>
<div class="pill" id="pill" role="group" aria-label="Auto-scroll" hidden>
<button type="button" class="go" id="go" aria-label="Pause"><svg class="ring" viewBox="0 0 44 44" aria-hidden="true"><circle class="track" cx="22" cy="22" r="19"/><circle class="arc" cx="22" cy="22" r="19" pathLength="100"/></svg><svg class="i-pause" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.6" height="12" rx="1"/><rect x="9.4" y="2" width="3.6" height="12" rx="1"/></svg><svg class="i-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z"/></svg><span class="tick" id="tick"></span></button>
<button type="button" class="along" id="pill-along" aria-pressed="false" aria-label="Play along" title="Play the chords along with the song" hidden>♪</button>
<button type="button" class="step" id="pill-slower" data-speed="-1" aria-label="Slower">−</button>
<output id="pill-speed">6</output>
<button type="button" class="step" id="pill-faster" data-speed="1" aria-label="Faster">+</button>
<button type="button" class="end" id="pill-end" aria-label="Stop scrolling">×</button>
<div class="along-card" id="along-card" hidden><span class="along-chord" id="along-chord"></span><span class="diagram" id="along-shape"></span></div>
</div>
""" + _HANDLE + """<p class="vh" id="scroll-status" role="status"></p>
<p class="vh" id="key-status" role="status"></p>
<section class="sheet-ui panel" id="panel" hidden role="dialog" aria-labelledby="panel-title">
<header class="ui-head"><h2 id="panel-title" tabindex="-1">Settings</h2>
<span class="head-acts">""" + _FULL_OPEN + """<button type="button" class="x" data-close aria-label="Close">×</button></span></header>
<div class="set" id="set-text" role="group" aria-labelledby="set-text-head"><h3 class="set-head" data-hint id="set-text-head">Text</h3><div class="text-line" id="text-line">
<span class="size-row" role="group" aria-label="Text size">
<button type="button" id="smaller" aria-label="Smaller text" aria-disabled="false">A−</button>
<output id="fs-now">18 px</output>
<button type="button" id="bigger" aria-label="Bigger text" aria-disabled="false">A+</button>
</span>
<span class="seg theme" id="theme" role="group" aria-label="Theme">
<button type="button" id="theme-auto" aria-pressed="true">Auto</button>
<button type="button" id="theme-light" aria-pressed="false">Light</button>
<button type="button" id="theme-dark" aria-pressed="false">Dark</button>
</span>
</div></div>
<div class="set" id="set-key" role="group" aria-labelledby="set-key-head"><h3 class="set-head" data-hint id="set-key-head">Key</h3>
<div class="num" id="capo-row"><div class="num-top"><span id="capo-lab">Capo</span>
<button type="button" class="undo" id="reset-capo" hidden aria-label="Reset capo">""" + _UNDO + """Reset</button></div>
<span class="stepper" role="group" aria-labelledby="capo-lab"><button type="button" id="capo-down" aria-label="Capo down a fret">−</button>
<output id="capo-at">0</output><button type="button" id="capo-up" aria-label="Capo up a fret">+</button></span></div>
<div class="opts" id="capo-opts" hidden><span class="opts-lab">Easier shapes</span><span class="chips" id="capo"></span></div>
<div class="opts" id="easy-row" hidden><span class="opts-lab">Easy keys</span><span class="chips" id="easy"></span>
<p class="hint" id="easy-hint"></p></div>
<div class="modes" id="mode-row" hidden><label class="lab" id="mode-lab" for="mode-pick">Mode</label>
<span class="pick"><select id="mode-pick" aria-describedby="mode-hint"></select></span><span class="vh" id="mode-hint"></span></div></div>
<div class="set chords" id="names-row" role="group" aria-labelledby="set-show-head"><h3 class="set-head" data-hint id="set-show-head">Show</h3>
<div class="seg" id="names" role="group" aria-label="Chord names"></div>
<p class="hint" id="names-hint" data-hint></p>
<button type="button" class="switch" id="roles" aria-pressed="true" aria-describedby="roles-said" title="Role colours: home, away and pull, each in its colour">Role colours</button>
<span class="vh" id="roles-said" data-hint>Home, away and pull, each in its colour.</span>
""" + _GUITAR_AFTER + """<div id="hanzi-row" hidden><div class="seg" id="hanzi" role="group" aria-label="Chinese characters"><button type="button" id="hanzi-s" aria-pressed="true" aria-controls="sheet"><span>Simplified <span class="zh" lang="zh-Hans">简体</span></span></button>
<button type="button" id="hanzi-t" aria-pressed="false" aria-controls="sheet"><span>Traditional <span class="zh" lang="zh-Hant">繁體</span></span></button></div></div>
<div id="pinyin-row" hidden><button type="button" class="switch" id="pinyin-chip" aria-pressed="false" aria-controls="sheet" aria-describedby="pinyin-hint">Pinyin</button>
<p class="hint" id="pinyin-hint">Each character's reading, above it.</p></div>
<div class="duo" id="sound-row" hidden><span id="vol-lab">Strum volume</span><span class="seg icons" id="volumes" role="group" aria-labelledby="vol-lab" aria-describedby="strum-hint"></span><span class="vh" id="strum-hint">Tap a chord or its shape to hear it.</span></div></div>
<div class="set" id="set-screen" role="group" aria-labelledby="set-screen-head"><h3 class="set-head" data-hint id="set-screen-head">Screen</h3>
<div class="awake" id="awake-row"><span id="awake-lab">Keep the screen on</span>
<span class="stepper" role="group" aria-labelledby="awake-lab"><button type="button" id="awake-down" aria-label="Fewer minutes" aria-disabled="false">−</button>
<output id="awake-at">10 min</output><button type="button" id="awake-up" aria-label="More minutes" aria-disabled="false">+</button></span></div>
<p class="hint" id="full-hint" data-hint>A double tap beside the song hides the controls.</p></div>
<div class="panel-end ruled"><button type="button" class="edge" id="reset-all">Reset all</button></div>
</section>
""" + _KEY_LIST + """<section class="sheet-ui card" id="card" hidden role="dialog" aria-labelledby="card-name">
<header class="ui-head"><h2 id="card-name" tabindex="-1"></h2>
<span class="head-acts"><button type="button" class="head-icon card-tip" id="card-tip" hidden aria-label="Circle &amp; keyboard" title="Circle &amp; keyboard"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v3M20.5 12h-3M12 20.5v-3M3.5 12h3"/></svg></button>
<button type="button" class="x" data-close aria-label="Close">×</button></span></header>
<div class="alt-row" id="alts" role="group" aria-label="Chords to play"></div>
<p class="hint" id="shape-note"></p>
<div class="actions"><button type="button" class="btn primary" id="use" hidden></button></div>
<p class="notes" id="card-notes"><span id="card-tones"></span><span id="card-scale"></span></p>
</section>
<div class="tip" id="tip" role="tooltip" hidden>
<div class="tip-head"><span class="tip-chord" id="tip-chord"></span><span class="tip-nm" id="tip-nm"></span><span class="tip-role" id="tip-role"></span></div>
<p class="tip-line" id="tip-line"></p><p class="tip-key" id="tip-key"></p>
<div class="tip-pic" id="tip-pic"><div class="tip-circle" id="tip-circle"><div class="tip-clock" id="tip-clock" aria-hidden="true"></div><ul class="tip-notes" id="tip-notes"></ul></div>
<div class="tip-keys" id="tip-keys" hidden><ul class="tip-tiles" id="tip-tiles"></ul><div class="tip-kb" id="tip-kb" aria-hidden="true"></div></div></div>
<p class="tip-off" id="tip-off" hidden></p>
<div class="tip-switch" id="tip-switch"><span class="tip-dots" id="tip-dots" aria-hidden="true"><span></span><span></span></span><button type="button" class="tip-btn tip-view" id="tip-view"></button>
<button type="button" class="tip-btn tip-hear" id="tip-hear"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15l12-7.5z"/></svg>Hear it</button></div></div>
<noscript><p class="noscript">Turn on JavaScript to transpose, change mode and see chord shapes.</p></noscript>
"""

# A sheet viewer's version line (its data's ``versions`` and ``kinds``), beside the artist (``byline``), hidden until
# kinds.js fills it in: which of the song's versions this page is, its kind first and its rating last ("Chords · Ver 3 of 13 · ★ 4.86
# (408)"), then an icon for each kind of thing the song keeps to play from, with how many of it; it opens the list, a
# dialog that is not modal, like the settings (a sheet from the bottom on a phone, a popover under the line from 900 px
# wide, beside the settings): a group a kind in #kind-groups, which kinds.js draws, Chords first (every version UG has,
# with #ver-acts and #ver-items), then each other kind the song keeps, in the library card's order. The songbook has
# neither: its songs have no versions.
_VERSIONS = """<div class="versions" id="versions" hidden>
<button type="button" class="vnow" id="ver-now" aria-haspopup="dialog" aria-controls="version-list" aria-expanded="false"><span id="ver-line"></span><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.6 5.6 8 11l5.4-5.4-1.2-1.2L8 8.6 3.8 4.4z"/></svg><span class="kinds" id="kinds"></span></button>
</div>
"""

_VERSION_LIST = """<section class="sheet-ui panel vlist" id="version-list" hidden role="dialog" aria-labelledby="version-list-title">
<header class="ui-head"><h2 id="version-list-title" tabindex="-1">Versions</h2>
<span class="ui-count" id="version-count"></span>
<button type="button" class="x" data-close aria-label="Close">×</button></header>
<div id="kind-groups"></div>
</section>
"""

# A sheet viewer's Guitar Pro files, in its settings, for a song that has some: the script fills in a row for each
# (viewer.js: caracole serve's Guitar Pro page, served; the file itself, from a file).
_GUITAR_ROW = '<div id="guitar-row" hidden><div id="guitar-links"></div></div>\n'


def lists_guitar(kinds: Mapping[str, Any] | None) -> bool:
    """Whether the version list ``kinds`` gives the page holds a Guitar Pro group (render.py ``_kinds_data``), which
    then links the song's Guitar Pro files in place of the settings' row."""
    groups = kinds.get("groups") if isinstance(kinds, Mapping) else None
    return isinstance(groups, list) and any(isinstance(g, Mapping) and g.get("kind") == "guitar"
                                            and isinstance(g.get("items"), list) and len(g["items"]) > 0
                                            for g in groups)


# A sheet's recording (player.js), out of sight until the page's place holds one (RECORDING_PLACE): Play among the bar's
# tools, right before Scroll, whose disc it takes; and the player at the window's foot: ❚❚ or ▶, where it is in the song
# and how long it is, a slider, ×, and beside or over them its beats, or what is said in their place. Over its edge the
# chord sounding, as over the scroll's pill. The songbook has neither.
_PLAY_ICON = '<path d="M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z"/>'
_PLAY_BEFORE = '<button type="button" class="tool play" id="scroll"'
_PLAY = ('<button type="button" class="tool play" id="play" aria-label="Play the recording" aria-pressed="false" hidden>'
         f'<span class="disc"><svg viewBox="0 0 16 16" aria-hidden="true">{_PLAY_ICON}</svg></span>'
         '<span class="bw">Play</span></button>\n')
_PLAYER = f"""<section class="player" id="player" aria-label="Recording" hidden>
<div class="along-card" id="player-card" hidden><span class="along-chord"></span><span class="diagram"></span></div>
<div class="player-in">
<div class="player-row">
<button type="button" class="go" id="player-go" aria-label="Play"><svg class="i-pause" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.6" height="12" rx="1"/><rect x="9.4" y="2" width="3.6" height="12" rx="1"/></svg><svg class="i-play" viewBox="0 0 16 16" aria-hidden="true">{_PLAY_ICON}</svg></button>
<span class="player-time" id="player-at">0:00</span>
<input type="range" id="player-seek" min="0" max="1" step="1" value="0" aria-label="Place in the recording">
<span class="player-time" id="player-length"></span>
<button type="button" class="end" id="player-end" aria-label="Close the player">×</button>
</div>
<div class="beats" id="beats" aria-hidden="true"></div>
<p class="player-said" id="player-said" role="status"></p>
</div>
</section>
"""


def _with_player(controls: str) -> str:
    """``controls`` with a sheet's Play before Scroll and the player after them all."""
    return controls.replace(_PLAY_BEFORE, _PLAY + _PLAY_BEFORE, 1) + _PLAYER


def _with_guitar(controls: str, guitar: bool) -> str:
    """``controls`` with the Guitar Pro row after All chord shapes, when the song has Guitar Pro files."""
    return controls.replace(_GUITAR_AFTER, _GUITAR_AFTER + _GUITAR_ROW, 1) if guitar else controls


# Export PDF's question, served, pressed on a version other than the song's own (viewer.js fills it in and opens it): a
# modal dialog, its focus kept inside, Escape, × and Cancel closing it, that asks whether to make this version the
# song's own ("Make this your version of <title>?", the version in words, what that does), with Make mine (the
# download's link with mine=1), Download only (the link) and Cancel. Its content in a box of its own, so
# that a tap on the dialog itself is a tap beside it, on the backdrop.
_EXPORT_ASK = """<dialog class="ask" id="export-ask" aria-labelledby="ask-title" aria-describedby="ask-version ask-what">
<div class="ask-in"><header class="ui-head"><h2 id="ask-title" tabindex="-1"></h2>
<button type="button" class="x" id="ask-x" aria-label="Close">×</button></header>
<p class="ask-v" id="ask-version"></p>
<p class="hint" id="ask-what">Its PDF, sheet and songbooks start there.</p>
<div class="ask-acts"><a class="btn primary" id="ask-mine">Make mine</a>
<a class="btn" id="ask-just">Download only</a>
<button type="button" class="btn" id="ask-cancel">Cancel</button></div></div>
</dialog>
"""


# The sheet viewer's controls: the shared ones, Export PDF in the settings' head after Hide controls (its command's
# box under the head), and its question. The songbook has none: no song owns it.
_SHEET_CONTROLS = (_CONTROLS.replace(_FULL_OPEN, _FULL_OPEN + _EXPORT_ROW, 1)
                   .replace('</span></header>\n<div class="set" id="set-text"',
                            '</span></header>\n' + _EXPORT_FILE + '<div class="set" id="set-text"', 1)) + _EXPORT_ASK
