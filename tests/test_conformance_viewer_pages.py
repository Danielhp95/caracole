"""viewer/page.py for the phone: a sheet's page, byte for byte, for :viewer's ``viewer.pages.SheetPage``.

The logic is Kotlin's; what page.py states as data is written here from the module itself, and what it answers is
recorded, so a change to the page regenerates what the phone reads and compares. Every page here is built after the
print rules (viewer.css's light palette on paper and its ``@page`` margins), so the pages'
bytes are the stylesheet's as it is.

The data, ``tests/conformance/data/caracole/viewer/page.json`` (caracole/viewer/page.json on the phone's classpath,
``ViewerData.table("page")``; ``viewer_corpus.data_json``), page.py's HTML and its constants under their own names,
never retyped: ``LIBRARY_PAGE``, ``CREDIT_URL``, ``_TEMPO_FACT``, ``_MODEL_FACT``, ``_VIDEO_FACT``, ``_VERSIONS``, ``_VERSION_LIST``,
``_GUITAR_AFTER``, ``_GUITAR_ROW`` (``_with_guitar`` puts it after All chord shapes, once), ``_EXPORT_ROW``,
``_EXPORT_ASK``, ``_CONTROLS``, ``_SHEET_CONTROLS`` (the sheet's: the export row and its question), ``_PLAY_BEFORE``,
``_PLAY`` and ``_PLAYER`` (``_with_player`` puts the second right before the first, once, and the third after them all),
``RECORDING_PLACE`` (a sheet's empty place for its song's recording), ``_NOTHING`` (the header of a page whose policy can't be read), ``PAGES_VERSION`` (the sheets' design, which every page's head says) and
``PAGES_HEAD`` (the bytes a page's design is read in); ``credit_notice``, chords-db's notice as a page's comment holds it
(``_credit_notice()``); and ``patterns``: ``_META_POLICY`` and ``_PAGES_TAG`` (bytes patterns, written as their ASCII
text: the phone runs them over the page's bytes read as Latin-1, one character a byte) and ``_HEADER_TEXT``, as Python
writes them; and
``sung``, sung.py's ``LINE_MATCH``, ``MIN_SHARE``, ``MIN_LINES`` and ``MAX_SECONDS``. The page's icon is page_icon.py's
``LINK``, caracole/page/icon.json's ``link`` (M2's), which a test here holds to it.

The vectors (``helpers.corpus.jsonl``); a key is ``[tonic, mode]``, a sheet's section ``{"label", "chorus", "lines"}``
and a line one of ``{"lyrics": [[head, text], …]}`` (a head an int, a chord's index into the sheet's chords, a string,
a mark, or null), ``{"chords": [int or string, …]}``, ``{"text": …}``, ``{"tab": [line, …]}``, ``{"blank": true}``:

``vectors/viewer/pages_parts.jsonl``, the page's frame, function by function, with no sheet read:

- ``artist_line(artist, names)``, ``pdf_line(files)`` (``files`` as ``[[name, label, twin or null], …]``),
  ``zh_attr(text, names)``: their HTML; ``names_table(chinese, texts)``: the table, or null;
- ``_words(texts)`` (a batch): each text cut as the page cuts it (``_lyric_texts``);
- ``caracole.viewer.sung.line_key(texts)`` (a batch): each of those texts' key, then ``SUNG_KEYS``';
- ``caracole.viewer.sung.sung_lines(drawn, timed)``: the timed lyrics' lines matched to the sheet's (``timed`` as
  ``[[seconds, text], …]``, the answer ``[[ms, n or null], …]`` or null), for ``SUNG_SHEETS`` of the pages' sheets
  with timed lyrics (``sheet`` names it; ``drawn`` its ``page._drawn_lines``), then the edges (``_sung_edges``:
  tests/test_viewer_sung.py's cases, a time past a day or before 0, rounding half to even, either script), so a
  mismatch names the function before a page's ``sung`` digest does;
- ``caracole.viewer.sung.heard_chords(written, segments, shift)``: an auto sheet's chords heard on the lyrics' clock
  (``segments`` as ``[[start, end, label], …]``, snapped to the beats as build_viewer snaps them, the answer ``[[ms, c
  or null], …]`` or null), for every page drawn with ``heard`` (``sheet`` names it; ``written`` its chords as written),
  then the edges (``_heard_edges``: tests/test_viewer_sung.py's cases but NaN, which JSON doesn't hold, and the edges of
  a time), so a mismatch names the function before a page's ``heard`` digest does;
- ``caracole.viewer.sung.chart_lines(sung, rows, shift, whole)``: an auto sheet's chart rows timed bar by bar and
  merged into its ``sung`` (``sung`` ``sung_lines``' answer or null, ``rows`` ``[[n, [[start, end], …]], …]``), for
  every page drawn with ``heard`` whose rows ``page.chart_timing`` times (``sheet`` names it), then the edges
  (``_chart_inputs``), so a mismatch names the function before a page's ``sung`` digest does;
- ``facts_html(key, [[origin, capo, tuning, chords, suffix, tempo, model, video], …])``: the song's facts' HTML for
  each (``key`` null for a sheet with none, ``tuning`` null for one whose notes name none, one of ``TUNINGS``;
  ``tempo`` and ``model`` null for a sheet that says none, ``model`` one of ``MODELS``);
- ``_footer(links)``, ``_page(title, body, styles, scripts, names, head_scripts, media)``: their HTML;
- ``viewer_csp(page)``: ``page`` as ``{"base64": …}`` (a page's head, its hashes one stand-in), the header;
- ``shown_html(chords, pre, sections)`` (this module's): ``_preamble_html(pre, chords)`` (null for no ``pre``) and
  ``_section_html(section, chords)`` of each section, as ``page._sheet_html`` joins them: the sheet as
  ``page._shown`` shows it, for ``SHOWN_PER_TAG`` sheets of each tag of ``viewer_corpus.sheets()`` (``SHOWN_FIXTURES``
  fixtures', none of ``SHOWN_SKIPPED``'s) and every edge sheet.

``vectors/viewer/pages-1.jsonl`` to ``pages-<PAGE_FILES>.jsonl``, the pages shared out by their sheet's name's hash,
in order (each file a test of its own, a few seconds each): ``build_viewer(cho, **kw)`` for every sheet of ``viewer_corpus.sheets()`` (its
``key`` and ``key_source``, and options drawn by ``SEED`` and the sheet's name: ``transpose``, ``start``, ``pdf`` and ``pdf_traditional``,
``export``, ``versions``, ``kinds``, ``guitar``, ``harmonica`` with or without a ``harp``, ``video``, and for a third of
them ``timed``, the song's timed lyrics, ``[[seconds, text], …]``, drawn by the sheet's name, ``_timed``; and for
most auto sheets ``heard``, what the models heard, as an auto sheet's raw keeps it (``heard_record``'s, drawn by the
sheet's name on a stream of its own, ``_heard``, which ``_call`` reads with ``read_heard``), a third of them with a
``shift``), then
``EXTRA`` pages (every option at once, names to escape, a title that would end a script, an empty sheet) and auto
sheets laid out from their own hearing (``_laid``: their chart rows timed bar by bar). ``kw`` holds
what isn't build_viewer's default; ``sheet`` names the corpus sheet. A page is 200–650 KB, so a record holds its digests
(the corpus plan's page records): ``out`` is ``masked``, the SHA-256 of the page's UTF-8 with the viewer/ files it
inlines and its policy's hashes masked (``viewer_corpus.page_digest``: a stylesheet or script edited moves no record),
``body`` (the first ``PART``
hex digits of the SHA-256 of the markup between ``<body>\\n`` and the ``song`` block: ``_body``'s), ``data`` (each
member of the ``song`` block in its order as ``name=digest``, space-separated, the digest the first ``DIGEST`` hex
digits of the SHA-256 of ``json.dumps(value, ensure_ascii=False, separators=(",", ":"))``, so a mismatch names the
member at fault), ``names`` (the ``song-names`` block's JSON text's, as ``body``'s, or null), and ``written_script`` and
``is_chinese`` of the sheet.

``vectors/viewer/page_whole.json``: ``WHOLE``, one small page kept whole (a sheet with no chords, with a PDF, Guitar
Pro files, versions, its other kinds, a video and a start): ``pages``, each ``{"fn", "args", "kw", "pieces"}``, the
page masked as its pieces in order, each a text or ``{"asset": name}`` where it inlines viewer/'s file ``name`` whole
(ViewerAssets.text), its policy's hashes masked too (``helpers.corpus.masked``): the masked page is their
concatenation, byte for byte, with no byte of the scripts and styles every page inlines.

Regenerate: ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_viewer_pages.py``, then
``nix develop ./android -c gradle -p android :viewer:test``.
"""

from __future__ import annotations

import base64
import copy
import functools
import hashlib
import json
import random
import re
from typing import Any

import pytest

from caracole import page_icon
from caracole.autochords.merge import ChordSegment, build_sheet, snap_to_beats
from caracole.autochords.sheet import read_heard
from caracole.render import _chordpro_text
from caracole.viewer import page, sung
from caracole.viewer.sheet import Blank, ChordRow, Lyrics, Section, Tab, Text, parse_sheet
from caracole.viewer.theory import Key
from helpers import viewer_corpus
from helpers.corpus import DATA, batched, bucket_of, check, draws, json_document, jsonl

MADE_BY = "tests/test_conformance_viewer_pages.py"
HELPER = "test_conformance_viewer_pages."
P = "caracole.viewer.page."
S = "caracole.viewer.sung."
SEED = viewer_corpus.SEED + 700
DIGEST = 8  # hex digits of a data member's digest: enough to name the member at fault, an eighth of a SHA-256's
PART = 16  # those of the body's and the names' digests: the page's own SHA-256 is whole
PAGE_FILES = 6  # pages-1.jsonl to pages-6.jsonl: each generator test a few seconds
SHOWN_PER_TAG = 1
SHOWN_FIXTURES = 2
WORDS_BATCH = 100
WORDS_EVERY = (12, 4)  # of the sheets' texts, one in this many ASCII ones, one in this many others
SHOWN_SKIPPED = ("qualities", "catalogue")  # tags whose sheets show nothing the others don't
# The constants of page.py the phone reads, in this order.
CONSTANTS = ("LIBRARY_PAGE", "CREDIT_URL", "_TEMPO_FACT", "_MODEL_FACT", "_VIDEO_FACT", "_VERSIONS", "_VERSION_LIST", "_GUITAR_AFTER",
             "_GUITAR_ROW", "_EXPORT_ROW", "_EXPORT_ASK", "_CONTROLS", "_SHEET_CONTROLS", "_PLAY_BEFORE", "_PLAY", "_PLAYER",
             "RECORDING_PLACE", "_NOTHING", "PAGES_VERSION", "PAGES_HEAD")
# build_viewer's keywords and their defaults: a record's kw holds the others alone.
DEFAULTS: dict[str, Any] = {"key": None, "key_source": None, "transpose": 0, "start": None, "pdf": None,
                            "export": True, "versions": None, "guitar": (), "harmonica": (), "pdf_traditional": None,
                            "video": None, "kinds": None, "timed": (), "heard": None, "shift": None, "model": None}
# The model an auto sheet's record names, as render.py hands it to its page (autochords/sheet.py chord_model).
MODELS = ("BTC", "my_finetune", "another <model> & \"co\"", "模型")
STARTS = ("t=2", "t=-1&mode=dorian", "t=0&mode=aeolian&capo=3", "capo=2&alt=0.1-1", "t=5&at=3.2&inst=ukulele")
GUITARS = (["guitar-1.gp5"], ["guitar-1.gp5", "guitar-2.gpx"], ["guitar-3.gp"],
           ["guitar-1.ptb", "guitar-2.gp4", "guitar-10.gp5"])
HARPS = (0, 7, 2, 10, 19, -5)
# The tunings facts_html is given: none named, the sheet's notes', one to escape.
TUNINGS = (None, "Drop D", 'Open <G> & "low"')
CHANNELS = ("Placeholder Records", "Canal Inventado", "合成频道", "")
EDGE_ARTISTS = ("", "AC/DC", "Guns N' Roses", "Simon & Garfunkel", "宋冬野", "a b/c?d#e%f&g=h+i", "Ünïcødé Ñame",
                "<script>alert(1)</script>", '"Quoted" Band', "~._-", "李宗盛 (Jonathan Lee)", "  spaced  ", "💿 Emoji",
                "Ⅳ Roman", "東京事変")
EDGE_WORDS = ("", " ", "  ", "a", "a b", "a  b ", " a", "\ta\tb", "我们一起", "我 们", "a我b", "我a b们", "ｆｕｌｌ ｗｉｄｔｈ",
              "カタカナ テスト", "한국어 노래", "a\u3000b", "\u3000", "x\u00a0y", "😀 smile", "a😀b", "ﾊﾝｶｸ", "—dash—",
              "rock'n'roll", "end. ", "(oh) yeah!", "斑马，斑马", "「引用」です", "x\u200by")
# sung.py's: the constants the phone reads, its edges' keys, and how many corpus sheets' matches are recorded whole
SUNG_CONSTANTS = ("LINE_MATCH", "MIN_SHARE", "MIN_LINES", "MAX_SECONDS")
SUNG_KEYS = ("The river and the sea", "THE", "and", "Driftin' slowly", "drifting  slowly!", "ÀÉÎ Ñandú", "斑馬，斑馬",
             "愛情說話 聽見", "再給我看看你受傷的尾巴", "我们一起 唱歌", "(…)", "♪ ♪", "1, 2, 3, 4",
             "斑 马 斑 马 你 不 要 睡 着 啦", "妳好嗎", "等著妳回來", "我们 love you", "沈むように溶けてゆくように")
SUNG_SHEETS = 20
SUNG_TAGS = ("chinese", "kana", "auto", "preamble", "legend", "tab", "define", "capo", "edge", "fixture", "catalogue",
             "mode")
# Lines of no corpus song: a run of them leaves a sheet's timed lyrics too few matches
UNRELATED = ("Zebra quartz vexing jumbo fjord", "Nightly crawlers hum beneath pavement",
             "Quixotic lanterns blink offshore", "Brisk walruses juggle plywood", "Muffled oboes drift past sycamores",
             "Glowing kettles whistle at dusk")


def constants() -> dict[str, Any]:
    out: dict[str, Any] = {name: getattr(page, name) for name in CONSTANTS}
    out["credit_notice"] = page._credit_notice()
    assert page._META_POLICY.flags == 0 and page._HEADER_TEXT.flags & ~re.UNICODE == 0
    assert page._PAGES_TAG.flags == 0
    out["patterns"] = {"_META_POLICY": page._META_POLICY.pattern.decode("ascii"),
                       "_HEADER_TEXT": page._HEADER_TEXT.pattern,
                       "_PAGES_TAG": page._PAGES_TAG.pattern.decode("ascii")}
    out["sung"] = {name: getattr(sung, name) for name in SUNG_CONSTANTS}
    return out


def page_json() -> str:
    return viewer_corpus.data_json(constants())


def test_page_json_is_page_pys_html_and_constants():
    check(viewer_corpus.VIEWER_DATA / "page.json", page_json())


def test_the_data_reads_back_as_page_py_holds_it():
    data = json.loads(page_json())
    for name in CONSTANTS:
        assert data[name] == getattr(page, name), name
    # _with_guitar's one replacement, on either set of controls; the sheet's are the shared ones and the export's
    for controls in ("_CONTROLS", "_SHEET_CONTROLS"):
        assert data[controls].count(data["_GUITAR_AFTER"]) == 1
        assert (data[controls].replace(data["_GUITAR_AFTER"], data["_GUITAR_AFTER"] + data["_GUITAR_ROW"], 1)
                == page._with_guitar(getattr(page, controls), True))
        assert data[controls].count(data["_PLAY_BEFORE"]) == 1  # and _with_player's
        assert (data[controls].replace(data["_PLAY_BEFORE"], data["_PLAY"] + data["_PLAY_BEFORE"], 1) + data["_PLAYER"]
                == page._with_player(getattr(page, controls)))
    assert data["_EXPORT_ROW"] in data["_SHEET_CONTROLS"] and data["_SHEET_CONTROLS"].endswith(data["_EXPORT_ASK"])
    assert re.compile(data["patterns"]["_META_POLICY"].encode("ascii")).pattern == page._META_POLICY.pattern
    assert data["sung"] == {name: getattr(sung, name) for name in SUNG_CONSTANTS}
    # The icon is M2's data: caracole/page/icon.json's link is page_icon.LINK, as the page inlines it.
    icon = json.loads((DATA / "page" / "icon.json").read_text(encoding="utf-8"))
    assert icon["link"] == page_icon.LINK == page.PAGE_ICON


# --- the frame's parts --------------------------------------------------------------------------------------------


def line_json(line) -> dict[str, Any]:
    if isinstance(line, Lyrics):
        return {"lyrics": [[head, text] for head, text in line.parts]}
    if isinstance(line, ChordRow):
        return {"chords": list(line.items)}
    if isinstance(line, Text):
        return {"text": line.text}
    if isinstance(line, Tab):
        return {"tab": list(line.lines)}
    assert isinstance(line, Blank)
    return {"blank": True}


def section_json(section: Section) -> dict[str, Any]:
    return {"label": section.label, "chorus": section.chorus, "lines": [line_json(line) for line in section.lines]}


def key_json(key: Key | None) -> list[Any] | None:
    return None if key is None else [key.tonic, key.mode]


def shown_html(chords: list[str], pre: Section | None, sections: list[Section]) -> dict[str, Any]:
    return {"pre": page._preamble_html(pre, chords) if pre else None,
            "sections": [page._section_html(s, chords) for s in sections]}


def _shown_sheets() -> list[viewer_corpus.CorpusSheet]:
    """SHOWN_PER_TAG sheets of each tag but SHOWN_SKIPPED, SHOWN_FIXTURES fixtures' and every edge sheet, in the
    corpus's order."""
    sheets = viewer_corpus.sheets()
    picked: dict[str, None] = {}
    tags: dict[str, int] = {}
    for sheet in sheets:
        for tag in sheet.tags:
            if tag in SHOWN_SKIPPED:
                continue
            if tags.get(tag, 0) < (SHOWN_FIXTURES if tag == "fixture" else SHOWN_PER_TAG) or tag == "edge":
                tags[tag] = tags.get(tag, 0) + 1
                picked[sheet.name] = None
    return [s for s in sheets if s.name in picked]


def _names_tables() -> list[tuple[bool, list[str]]]:
    """names_table's inputs: each Chinese or kana sheet's title, artist and page title, and edges."""
    out: list[tuple[bool, list[str]]] = []
    for sheet in viewer_corpus.sheets():
        if {"chinese", "kana", "fixture"} & set(sheet.tags) or "斑马" in sheet.title:
            title = sheet.title or "Untitled"
            out.append((True, [title, sheet.artist, f"{title} · {sheet.artist}" if sheet.artist else title]))
    out += [(False, ["斑马", "宋冬野", "斑马 · 宋冬野"]), (True, ["Latin", "Only", "Latin · Only"]),
            (True, ["愛情故事", "", "愛情故事"]), (True, ["說話", "聽見", "說話 · 聽見"]), (True, ["发", "髮", "發"]),
            (True, []), (True, ["著", "着", "著 · 着"])]
    return out


def _lyric_texts() -> list[str]:
    """_words' inputs: EDGE_WORDS, then the sheets' texts (a line's parts, a line of text), one in WORDS_EVERY of
    each kind."""
    found: dict[str, None] = {}
    for sheet in viewer_corpus.sheets():
        for section in parse_sheet(sheet.cho).sections:
            for line in section.lines:
                if isinstance(line, Lyrics):
                    found.update(dict.fromkeys(text for _, text in line.parts))
                elif isinstance(line, Text):
                    found[line.text] = None
    texts = [t for n, t in enumerate(found) if n % WORDS_EVERY[not t.isascii()] == 0]
    return list(dict.fromkeys([*EDGE_WORDS, *texts]))


_HASH = re.compile(rb"'sha256-[A-Za-z0-9+/]+={0,2}'")
STAND_IN = b"'sha256-" + b"A" * 43 + b"='"


def _csp_inputs() -> list[bytes]:
    heads = []
    for cho in ("{title: A}\n", viewer_corpus.EDGE_SHEETS[6]):
        built = page.build_viewer(cho).encode("utf-8")
        # its policy's hashes as one stand-in, so that a stylesheet or script edited moves no record
        heads.append(_HASH.sub(STAND_IN, built[:built.index(b"<title")]))
    meta = b'<meta http-equiv="Content-Security-Policy" content="%s">'
    return heads + [
        meta % b"default-src &#39;none&#39;; script-src &amp; &lt;x&gt;",
        meta % b"default-src 'none'\xff",
        meta % b"default-src 'none';\nscript-src 'self'",
        meta % "default-src 'none'; é".encode("utf-8"),
        b"<html><head><title>No policy</title></head></html>",
        meta % b"first-src 'none'" + meta % b"second-src 'none'",
        meta % b"",
        meta % b"default-src 'none'&#x0a;img-src data:",
        b'<META HTTP-EQUIV="Content-Security-Policy" CONTENT="default-src \'none\'">',
        meta % b"default-src &amp 'none' &copy",
        meta % b"default-src 'none'; style-src 'sha256-abc='" + b"\n<p>after</p>",
        b'<meta http-equiv="Content-Security-Policy" content="a"b">',
        meta % b"\t default-src 'none'",
        meta % b"~ !\"",
    ]


def _swapped(rng: random.Random, text: str) -> str:
    """``text`` with two letters side by side swapped, as a lyrics site's typo; a text of fewer than two as it is."""
    if len(text) < 2:
        return text
    at = rng.randrange(len(text) - 1)
    return text[:at] + text[at + 1] + text[at] + text[at + 2:]


def _timed(rng: random.Random, cho: str, *, unrelated: bool | None = None) -> list[list[Any]]:
    """Timed lyrics of a sheet as a lyrics site might time them: the lines the page draws with words, its first section
    with words sung again at the end, one line in five with two letters swapped, one dropped, an empty line (a break)
    in the middle, 3.5 s apart from 8.0 s; or, for one in four (``unrelated``), its first lines and then a run of
    another song's, which leaves too few matched."""
    sections = [[text for text in (page._words_of(line) for line in section.lines
                                   if isinstance(line, (Lyrics, ChordRow, Text))) if text.strip()]
                for section in page._shown(parse_sheet(cho))[1]]
    lines = [text for section in sections for text in section]
    if unrelated is None:
        unrelated = rng.random() < 0.25
    if unrelated:
        lines = lines[:sung.MIN_LINES - 1] + [f"{rng.choice(UNRELATED)} {n}" for n in range(max(6, len(lines)))]
    else:
        lines = lines + next((section for section in sections if section), [])
        lines = [_swapped(rng, text) if rng.random() < 0.2 else text for text in lines]
        if len(lines) > 2:
            del lines[rng.randrange(len(lines))]
        lines.insert(len(lines) // 2, "")
    return [[8.0 + 3.5 * n, text] for n, text in enumerate(lines)]


def _heard(rng: random.Random, cho: str) -> dict[str, Any]:
    """What the models might have heard in a sheet's song, as an auto sheet's raw keeps it (``heard_record``'s): its
    chords as written in their order, a chord now and then the sheet never writes and "N" (none heard), each one to
    eight beats long and off the beat by up to 80 ms, a gap left now and then; beats a period apart from 0, now and then
    one missed (the grid fills it); every fourth a downbeat; times in seconds to the millisecond, as the models give
    them."""
    written = parse_sheet(cho).chords or ["C"]
    period = rng.choice((0.4, 0.5, 0.625, 0.7))
    chords, at = [], round(rng.uniform(0.0, 3.0), 3)
    for n in range(min(60, 2 * len(written) + 4)):
        label = rng.choice(("N", "Bbmaj7#11")) if rng.random() < 0.1 else written[n % len(written)]
        end = round(at + period * rng.randint(1, 8) + rng.uniform(-0.08, 0.08), 3)
        chords.append([at, end, label])
        at = round(end + (period * rng.randint(1, 3) if rng.random() < 0.1 else 0.0), 3)
    beats = [round(period * k, 3) for k in range(int(at / period) + 3) if rng.random() > 0.05]
    return {"contract": 1, "duration": rng.choice((None, round(at + 1.0, 3))), "chords": chords, "beats": beats,
            "downbeats": beats[::4]}


def _heard_rng(name: str) -> random.Random:
    """The draws of a sheet's hearing, by its name: a stream of their own, as ``_timed_rng``'s."""
    return random.Random(f"{SEED}:heard:{name}")


def _heard_edges() -> list[tuple[list[str], list[list[Any]], float]]:
    """test_viewer_sung.py's cases (but NaN, which JSON doesn't hold), and the edges of a time."""
    written = ["G", "D", "Em", "C"]
    return [
        (written, [[0.5, 2.5, "G"], [2.5, 4.5, "D"], [4.5, 6.0, "Em"]], 0.0),
        (written, [[1.0, 2.0, "G"], [3.0, 4.0, "F#m7"], [4.0, 5.0, "C"]], 0.0),  # a rest, a chord never written
        (written, [[1.0, 2.0, "G"], [2.0, 3.0005, "D"]], 1.5),  # the lyrics' clock: before 0 too
        (written, [], 0.0), (written, [[0.0, 86400.0, "G"]], 0.0), ([], [[0.0, 1.0, "G"]], 0.0),
        (written, [[1.0, 1.0002, "G"], [2.0, 1.0, "D"]], 0.0),  # no millisecond left
        (written, [[0.0, 2.0, "G"], [1.0, 3.0, "D"], [2.5, 2.9, "Em"]], 0.0),  # never back
        (written, [[-86400.5, 1.0, "G"], [1.0, 1e300, "D"], [1.0, 2.0, "C"]], 0.0),  # a day either way
        (written, [[0.0005, 0.0015, "G"], [0.0015, 0.0025, "D"], [0.0025, 12.3456, "Em"]], 0.0),  # half to even
        (written, [[10.0, 11.0, "G"], [11.0, 12.0, "G"]], -0.0005),
        (["Am", "Am"], [[0.0, 1.0, "Am"]], 86399.0),  # a name written twice: its last place
    ]


def _heard_inputs() -> list[tuple[str | None, list[str], list[list[Any]], float]]:
    """heard_chords' records: every page drawn with ``heard`` (its chords snapped as build_viewer snaps them), then the
    edges."""
    out: list[tuple[str | None, list[str], list[list[Any]], float]] = []
    for name, cho, kw in _pages():
        if "heard" in kw:
            heard = read_heard(kw["heard"])
            snapped = [[x.start, x.end, x.label] for x in snap_to_beats(heard.segments, heard.beats)]
            out.append((name, parse_sheet(cho).chords, snapped, kw.get("shift") or 0.0))
    return out + [(None, written, segments, shift) for written, segments, shift in _heard_edges()]


def _chart_inputs() -> list[tuple[str | None, list[list[Any]] | None, list[list[Any]], float, bool]]:
    """chart_lines' records: every page drawn with ``heard`` whose chart rows the page times (``page.chart_timing``),
    its ``sung`` before them (``sung_lines``' answer, or null), each row ``[n, [[start, end], …]]``, its shift and
    whether it is a whole chart; then the edges (tests/test_viewer_sung.py's cases, a time past a day)."""
    out: list[tuple[str | None, list[list[Any]] | None, list[list[Any]], float, bool]] = []
    for name, cho, kw in _pages():
        if "heard" not in kw:
            continue
        sheet, shift, timed = parse_sheet(cho), kw.get("shift") or 0.0, [tuple(x) for x in kw.get("timed", [])]
        found = page.chart_timing(sheet, read_heard(kw["heard"]), shift, timed)
        if found is not None:
            before = sung.sung_lines(page._drawn_lines(sheet), timed) if timed else None
            out.append((name, before, [[n, [list(bar) for bar in bars]] for n, bars in found[0]], shift, found[1]))

    def bars(start: float, n: int, length: float = 2.0) -> list[list[float]]:
        return [[start + length * k, start + length * (k + 1)] for k in range(n)]

    return out + [(None, *edge) for edge in (
        (None, [[0, bars(0.0, 12)], [2, bars(24.0, 2)]], 0.0, True),
        ([[0, None], [4000, 1], [8000, 3]], [[2, bars(5.5, 2, 1.0)]], 1.5, False),
        ([[1000, 0], [4500, None], [6000, None], [8000, 3]], [[2, bars(4.0, 2)]], 0.0, False),
        ([[1000, 4], [5000, 5]], [[0, bars(0.0, 4)]], 0.0, True),
        ([[9000, 3]], [[0, bars(0.0, 2)], [2, bars(10.0, 1)]], 0.0, False),
        ([[5000, 3]], [[0, bars(0.0, 2)]], 0.0, False), ([[1000, 1]], [], 0.0, False), (None, [], 0.0, False),
        (None, [[0, [[0.0, 1.0], [2.0, 2.0], [1.0, 86400.5]]]], 0.0, True),  # no millisecond, past a day
        (None, [[0, [[0.0005, 0.0015], [0.0015, 0.0025], [0.0025, 1.0]]], [1, bars(1.5, 3, 0.75)]], -0.25, True),
        (None, [[0, bars(0.0, 1, 1.5)], [1, bars(3.0, 1, 1.0)]], 0.0, False),  # a median of two bars, half a ms
    )]


def _timed_rng(name: str) -> random.Random:
    """The draws of a sheet's timed lyrics, by its name: a stream of their own, so the pages' other options stay as
    they were drawn before ``timed``."""
    return random.Random(f"{SEED}:timed:{name}")


def _sung_edges() -> list[tuple[list[str], list[list[Any]]]]:
    """test_viewer_sung.py's cases, and the edges of a time."""
    drawn = ["Synthetic morning on the river", "", "Paper boats are drifting slowly", "Nobody counts the hours",
             "Sing it back to me", "Over the hills and home"]
    five = [t for t in drawn if t]
    ten = [*five, "A sixth line of words", "The seventh one here", "Eight is enough now", "Nine lines and counting",
           "Ten makes a long song"]
    zh = ["斑马 斑马 你不要睡着啦", "再给我看看你受伤的尾巴", "我不想去触碰你伤口的疤", "我只想掀起你的头发",
          "斑马 斑马 你回到了你的家"]
    zh_trad = ["斑馬，斑馬，你不要睡著啦", "再給我看看你受傷的尾巴", "我不想去觸碰你傷口的疤", "我只想掀起你的頭髮",
               "斑馬，斑馬，你回到了你的家"]

    def lrc(*lines: str, start: float = 8.0, gap: float = 4.0) -> list[list[Any]]:
        return [[start + gap * k, text] for k, text in enumerate(lines)]

    return [
        (drawn, lrc(*five)),
        (drawn, lrc(five[0], five[1], five[2], five[3], five[4], five[3], five[4])),  # a chorus sung again
        (drawn, lrc(five[0], "Paper boats are driftin' slowly", "Something else entirely here", five[2], five[3])),
        (drawn, lrc(*five, five[0])),  # never back up
        (drawn, lrc(five[0], five[1], "", five[2], five[3], five[4])),  # a break
        (drawn, lrc(*five[:3], "Other words", "And more of them")),  # 3: under MIN_LINES
        (drawn, lrc(*five[:4])),
        (ten, lrc(*ten[:4])),  # 4 of 10: under MIN_SHARE
        (ten, lrc(*ten[:5])),
        (drawn, []), ([], lrc(*five)), (["", ""], lrc("", "", "", "", "")),
        (zh, lrc(*zh_trad)), (zh_trad, lrc(*zh)),
        # Chinese as its pinyin: a tabber's spaces, 妳 for 你, 著 for 着; and a word changed, 我恨你 for 我爱你
        (["斑 马 斑 马 你 不 要 睡 着 啦", "你好吗", "你在哪里", "等着你回来", "我爱你"],
         lrc("斑马斑马你不要睡着啦", "妳好嗎", "妳在哪裡", "等著妳回來", "我恨你")),
        (drawn, [[0.0, five[0]], [1.5, five[1]], [2.5, five[2]], [86399.999, five[3]], [86400.0, five[4]],
                 [1e300, five[4]], [-0.5, five[4]]]),  # a time from 0 to under a day alone
        (drawn, [[0.0005, five[0]], [0.0015, five[1]], [0.0025, five[2]], [12.3456, five[3]], [20, five[4]]]),
        (drawn, [[s, t] for s, t in lrc(*five, start=0.0, gap=0.1)]),
        (drawn, lrc(*[t.upper() for t in five])),
    ]


def _sung_inputs() -> list[tuple[str | None, list[str], list[list[Any]]]]:
    """sung_lines' records: SUNG_SHEETS of the pages' sheets with timed lyrics (one of each of SUNG_TAGS first, one
    that lights its lines where there is one, then the rest in the corpus's order), then the edges."""
    timed = {name: kw["timed"] for name, _, kw in _pages() if "timed" in kw and not name.startswith("extra:")}
    sheets = [s for s in viewer_corpus.sheets() if s.name in timed]
    lit = {s.name for s in sheets if sung.sung_lines(page._drawn_lines(parse_sheet(s.cho)), timed[s.name])}
    picked: dict[str, None] = {}
    for tag in SUNG_TAGS:
        tagged = [s.name for s in sheets if tag in s.tags and s.name not in picked]
        found = next((name for name in tagged if name in lit), tagged[0] if tagged else None)
        if found is not None:
            picked[found] = None
    for s in sheets:
        if len(picked) >= SUNG_SHEETS:
            break
        picked[s.name] = None
    out: list[tuple[str | None, list[str], list[list[Any]]]] = [
        (s.name, page._drawn_lines(parse_sheet(s.cho)), timed[s.name]) for s in sheets if s.name in picked]
    return out + [(None, drawn, edge) for drawn, edge in _sung_edges()]


def parts_records() -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    records: list[dict[str, Any]] = []
    tables = [(chinese, texts, page.names_table(chinese, texts)) for chinese, texts in _names_tables()]
    for chinese, texts, names in tables:
        records.append({"fn": P + "names_table", "args": [chinese, texts], "out": names})
    named = [names for _, _, names in tables if names] + [None]
    artists = list(dict.fromkeys([s.artist for s in viewer_corpus.sheets()] + list(EDGE_ARTISTS)))
    for artist in artists:
        names = draws(SEED, "artist_line", artist).choice(named)
        records.append({"fn": P + "artist_line", "args": [artist, names], "out": page.artist_line(artist, names)})
    for _, texts, names in tables:
        if names is not None:
            for text in dict.fromkeys([*texts, "斑马", "Latin", ""]):
                records.append({"fn": P + "zh_attr", "args": [text, names], "out": page.zh_attr(text, names)})
    records.append({"fn": P + "zh_attr", "args": ["斑马", None], "out": page.zh_attr("斑马", None)})
    for files in ([], [("sheet.pdf", "PDF", None)], [("sheet.pdf", "PDF", "sheet (Traditional).pdf")],
                  [("sheet (auto).pdf", "PDF", "sheet (auto, Traditional).pdf"), ("a b&c\"d'.pdf", "A & B", None)],
                  [("songbook.pdf", "Songbook PDF", None), ("songbook (Traditional).pdf", "繁體 PDF", None)],
                  [("ünï/cødé #1?.pdf", "<b>PDF</b>", "x%20y.pdf")]):
        records.append({"fn": P + "pdf_line", "args": [[list(f) for f in files]], "out": page.pdf_line(files)})
    texts = _lyric_texts()
    for batch in batched(texts, WORDS_BATCH):
        records.append({"fn": P + "_words", "args": [batch], "out": [page._words(t) for t in batch]})
    keys = list(dict.fromkeys([*texts, *SUNG_KEYS]))
    for batch in batched(keys, WORDS_BATCH):
        records.append({"fn": S + "line_key", "args": [batch], "out": [sung.line_key(t) for t in batch]})
    for name, drawn, timed in _sung_inputs():
        records.append({"fn": S + "sung_lines", **({"sheet": name} if name else {}), "args": [drawn, timed],
                        "out": sung.sung_lines(drawn, timed)})
    for name, written, segments, shift in _heard_inputs():
        records.append({"fn": S + "heard_chords", **({"sheet": name} if name else {}),
                        "args": [written, segments, shift],
                        "out": sung.heard_chords(written, [ChordSegment(*x) for x in segments], shift)})
    for name, before, rows, shift, whole in _chart_inputs():
        records.append({"fn": S + "chart_lines", **({"sheet": name} if name else {}),
                        "args": [before, rows, shift, whole],
                        "out": sung.chart_lines(before, [(n, [tuple(bar) for bar in spans]) for n, spans in rows],
                                                shift, whole)})
    origins = (None, "from the tab", "estimated from the chords", "from the sheet", "from <b>x & y</b>")
    for n, key in enumerate([None, *viewer_corpus.keys()]):
        # capos 0 and 2, and one higher drawn; each a tuning, whether the sheet has chords and a suffix drawn; the
        # first two keys every way
        if n < 2:
            cases = [[rng.choice(origins), capo, tuning, chords, suffix] for capo in (0, 2) for tuning in TUNINGS
                     for chords in (True, False) for suffix in ("", "-3")]
        else:
            cases = [[rng.choice(origins), capo, rng.choice(TUNINGS), rng.random() > 0.1, rng.choice(("", "-3"))]
                     for capo in (0, 2, rng.choice((1, 3, 5, 7, 9, 11, 12)))]
        # what the sheet says of itself, from draws of their own: none of it in the first case, all of it in the
        # second (the first two keys: with chords, and a tab alone), then each drawn
        said = _heard_rng(f"facts:{n}")
        for m, case in enumerate(cases):
            if m < 4 and n < 2:
                case += [None, None, False] if m % 2 == 0 else [136, MODELS[2], True]
            else:
                case += [said.choice((None, 40, 96, 136, 240)), said.choice((None, *MODELS)), said.random() < 0.5]
        records.append({"fn": P + "facts_html", "args": [key_json(key), cases],
                        "out": [page.facts_html(key, origin, capo, tuning, chords=chords, suffix=suffix, tempo=tempo,
                                                model=model, video=video)
                                for origin, capo, tuning, chords, suffix, tempo, model, video in cases]})
    for links in ("", page.pdf_line([("sheet.pdf", "PDF", "sheet (Traditional).pdf")])):
        records.append({"fn": P + "_footer", "args": [links], "out": page._footer(links)})
    frames = [("Song · Artist", "<p>x</p>\n", ("a{}",), ("1", "2"), None, (), False),
              ("A <b> & \"c\"", "", ("a{}", "b{color:red}"), (), None, ("0",), True),
              ("斑马 · 宋冬野", "<div>\n</div>\n", ("é{}",), ("console.log('ü')",),
               page.names_table(True, ["斑马", "宋冬野", "斑马 · 宋冬野"]), ("let ü = 1;", "2"), True),
              ("Untitled", "body", (), ("",), {"simplified": {}, "traditional": {"Untitled": "x"}}, (), False)]
    for title, body, styles, scripts, names, head, media in frames:
        records.append({"fn": P + "_page",
                        "args": [title, body, list(styles), list(scripts), names, list(head), media],
                        "out": page._page(title, body, styles=styles, scripts=scripts, names=names,
                                          head_scripts=head, media=media)})
    for raw in _csp_inputs():
        records.append({"fn": P + "viewer_csp", "args": [{"base64": base64.b64encode(raw).decode("ascii")}],
                        "out": page.viewer_csp(raw)})
    for sheet in _shown_sheets():
        parsed = parse_sheet(sheet.cho)
        pre, sections = page._shown(parsed)
        records.append({"fn": HELPER + "shown_html", "sheet": sheet.name,
                        "args": [parsed.chords, section_json(pre) if pre else None,
                                 [section_json(s) for s in sections]],
                        "out": shown_html(parsed.chords, pre, sections)})
    return records


def test_the_frames_parts_are_page_pys():
    check(viewer_corpus.VIEWER_VECTORS / "pages_parts.jsonl",
          jsonl(parts_records(), corpus="viewer/pages_parts", made_by=MADE_BY))


# --- whole pages --------------------------------------------------------------------------------------------------


def _versions(rng: random.Random, tab: str) -> dict[str, Any]:
    total = rng.randint(1, 14)
    entries = []
    for n in range(min(total, rng.randint(1, 2))):
        entries.append({"tab": str(1000 + n) if n else tab, "number": n + 1, "rating": rng.choice((4.86, 5, 3.5, None)),
                        "votes": rng.choice((408, 12, 0)), "label": rng.choice(("", "Ver 2", "acoustic", "Versión")),
                        "note": rng.choice((None, "the one", "kept by you")), "rank": n + 1, "kept": n < 2,
                        "chosen": n == 0, "gone": n == 3, "page": f"version-{1000 + n}.html" if n else None,
                        "url": f"https://tabs.ultimate-guitar.com/tab/x/y-chords-{1000 + n}", "this": n == 0})
    return {"total": total, "list": entries, "sheet": rng.choice(("ug", "lacuerda", "auto", None)),
            "pinned": rng.random() < 0.3}


# What a song keeps beside its sheet, as render.py's _kinds_data names it: a group's items to draw from, by kind.
KIND_ITEMS = {
    "guitar": ({"name": "guitar-1.gp5", "label": "Guitar Pro 1 · gtptabs", "browser": True,
                "download": "Placeholder Band - Synthetic Song.gp5"},
               {"name": "guitar-2.ptb", "label": "Power Tab 2", "browser": False,
                "download": "Placeholder Band - Synthetic Song (2).ptb"}),
    "tab": ({"name": "tab.txt", "label": "Guitar tab · UG"},),
    "harmonica": ({"name": "harmonica-1.txt", "label": "Harmonica tab 1 · harptabs", "page": "harmonica-1.html"},
                  {"name": "harmonica-2.txt", "label": "Harmonica tab 2 · harptabs", "page": "harmonica-2.html"}),
    "gametab": ({"name": "gametab-1.txt", "label": "Game music tab 1 · gametabs"},),
    "score": ({"name": "score-1.mscz", "label": "Score 1 (MuseScore)", "download": "Canción <inventada> & más.mscz"},
              {"name": "score-1.pdf", "label": "Score 1 (PDF)"}),
}


def _kinds(rng: random.Random) -> dict[str, Any]:
    """A ``kinds`` as render.py's ``_kinds_data`` gives one: the sheet's kind and page, then some of the groups."""
    sheet = rng.choice(("sheet", "sheet", "ukulele", None))
    page = None if sheet is None else rng.choice(("sheet.html", "sheet (auto).html"))
    groups = [{"kind": kind, "items": list(items[:rng.randint(1, len(items))])}
              for kind, items in KIND_ITEMS.items() if rng.random() < 0.4]
    return {"sheet": sheet, "page": page, "groups": groups}


def _video(rng: random.Random) -> dict[str, Any]:
    mark: dict[str, Any] = {"name": "YouTube", "letters": "YT"}
    if rng.random() < 0.5:
        mark["src"] = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    return {"title": rng.choice(("Placeholder Song (Official Video)", "Canción <inventada> & más", "合成歌曲")),
            "href": rng.choice(("https://www.youtube.com/watch?v=abcdefghijk", "https://youtu.be/abcdefghijk",
                                "https://example.com/video")),
            "channel": rng.choice(CHANNELS), "mark": mark}


def _harmonica(rng: random.Random) -> list[dict[str, Any]]:
    tabs = []
    for n in range(1, rng.randint(1, 3) + 1):
        tab: dict[str, Any] = {"name": f"harmonica-{n}.txt", "href": f"harmonica-{n}.txt",
                               "page": f"harmonica-{n}.html"}
        if rng.random() < 0.5:
            tab["key"] = rng.choice(("C", "G", "A minor", "Bb"))
        if rng.random() < 0.7:
            tab["harp"] = rng.choice(HARPS)
        tabs.append(tab)
    return tabs


def _options(rng: random.Random, sheet: viewer_corpus.CorpusSheet) -> dict[str, Any]:
    kw: dict[str, Any] = {"key": sheet.key, "key_source": sheet.key_source}
    kw["transpose"] = rng.choice((0, 0, 0, 0, 2, -3, 5, 11, -12))
    if rng.random() < 0.25:
        kw["start"] = rng.choice(STARTS)
    if rng.random() < 0.7:
        kw["pdf"] = "sheet (auto).pdf" if sheet.auto else "sheet.pdf"
        if "chinese" in sheet.tags and rng.random() < 0.7:
            kw["pdf_traditional"] = "sheet (auto, Traditional).pdf" if sheet.auto else "sheet (Traditional).pdf"
    kw["export"] = rng.random() < 0.8
    if rng.random() < 0.3:
        kw["versions"] = _versions(rng, str(rng.randint(100, 9999)))
    if rng.random() < 0.25:
        kw["guitar"] = rng.choice(GUITARS)
    if rng.random() < 0.25:
        kw["harmonica"] = _harmonica(rng)
    if (sheet.auto and rng.random() < 0.7) or rng.random() < 0.05:
        kw["video"] = _video(rng)
    if rng.random() < 0.3:
        kw["kinds"] = _kinds(rng)
    draws = _timed_rng(sheet.name)
    if draws.random() < 1 / 3:
        kw["timed"] = _timed(draws, sheet.cho)
    heard = _heard_rng(sheet.name)
    if sheet.auto and heard.random() < 0.8:
        kw["heard"] = _heard(heard, sheet.cho)
        if heard.random() < 1 / 3:
            kw["shift"] = heard.choice((0.5, -1.25, 2.0, 0.333))
    if sheet.auto and heard.random() < 0.6:
        kw["model"] = heard.choice(MODELS)
    return {k: v for k, v in kw.items() if v != DEFAULTS[k] and not (v in ((), []) and DEFAULTS[k] == ())}


EXTRA_SHEETS = (
    ("escapes", "{title: Rock & Roll <Live> \"Take 2\" 'b'}\n{artist: AC/DC & Friends #1 ~ é}\n{key: E}\n"
                "{comment: Verse <1> & \"2\"}\n[E]Words & <things> [A]\"quoted\" 'single'\n[*x2] [B7]\n"),
    ("script", "{title: </script><!-- x}\n{artist: <!--</script>-->}\n{comment: Verse}\n[C]</script> [G]<!--\n"),
    ("empty", ""),
    ("no-artist", "{title: Alone}\n{comment: Verse}\nWords with no chords at all\n"),
    ("untitled", "{artist: Somebody}\n[Am]La [Dm]la\n"),
    # the tuning the notes name: the header's Tuning line and the data's tuningName
    ("tuned", "{title: Tuned}\n{artist: The Placeholders}\n{key: Dm}\nTuning: Drop D\n\n"
              "{comment: Verse}\n[Dm]Words to sing\n{comment: Chorus}\n[F]More words\n"),
    ("tuning-label", "{title: Open}\n{capo: 2}\n(Tuning: DADGAD & <low>)\n\n{comment: Verse}\n[D]La [G]la\n"),
)


def _extra(rng: random.Random) -> list[tuple[str, str, dict[str, Any]]]:
    """Every option at once on a Chinese, a kana and an auto sheet, and EXTRA_SHEETS."""
    out: list[tuple[str, str, dict[str, Any]]] = []
    for tag in ("chinese", "kana", "auto", "legend", "capo"):
        sheet = next(s for s in viewer_corpus.sheets() if tag in s.tags)
        kw = {"key": sheet.key, "key_source": sheet.key_source, "transpose": 3, "start": STARTS[2],
              "pdf": "sheet.pdf", "pdf_traditional": "sheet (Traditional).pdf", "export": True,
              "versions": _versions(rng, "777"), "guitar": GUITARS[3], "harmonica": _harmonica(rng),
              "video": _video(rng), "kinds": {"sheet": "sheet", "page": "sheet.html",
                                              "groups": [{"kind": k, "items": list(v)} for k, v in KIND_ITEMS.items()]}}
        kw["harmonica"].append({"name": "harmonica-9.txt", "href": "harmonica-9.txt", "page": "harmonica-9.html",
                                "harp": 4})
        kw["timed"] = _timed(_timed_rng(f"extra:{sheet.name}"), sheet.cho, unrelated=False)
        if tag == "auto":
            kw["heard"] = _heard(_heard_rng(f"extra:{sheet.name}"), sheet.cho)
            kw["shift"] = 1.0
            kw["model"] = MODELS[2]
        out.append((sheet.name, sheet.cho, {k: v for k, v in kw.items() if v is not None}))
    for name, cho in EXTRA_SHEETS:
        out.append((f"extra:{name}", cho, {"pdf": "sheet.pdf", "guitar": GUITARS[1], "export": name != "empty"}))
        out.append((f"extra:{name}", cho, {"key": "C", "key_source": "tab", "video": _video(rng)}))
    return out + _laid()


LAID = ["Walking down the river road", "Singing to the morning light", "Paper boats are drifting by",
        "Nobody counts the hours", "Over the hills and home", "Sing it back to me", "Lanterns swaying slowly"]


def _laid_cho(segs: list[ChordSegment], beats: list[float], **lyrics: Any) -> str:
    """An auto sheet laid out by merge.py from a hearing, as render.py makes its ChordPro (its head lines dropped)."""
    text = build_sheet(segs, title="Laid Out", artist="The Placeholders", beats=beats, downbeats=beats[::4], **lyrics)
    return _chordpro_text("\n".join(text.splitlines()[2:]), title="Laid Out", artist="The Placeholders", auto=True)


def _laid_heard(segs: list[ChordSegment], beats: list[float]) -> dict[str, Any]:
    return {"contract": 1, "duration": None, "chords": [[s.start, s.end, s.label] for s in segs], "beats": beats,
            "downbeats": beats[::4]}


def _laid() -> list[tuple[str, str, dict[str, Any]]]:
    """Auto sheets laid out from their own hearing, whose chart rows the page times bar by bar (page.py
    ``chart_timing``): a chart of the whole song (a row played three times, two chords in a bar, a bar where nothing
    sounds); a sheet over timed lyrics with an intro, an instrumental (a break inside one of its bars) and an outro,
    its lyrics shifted to fit the audio; a chart over plain lyrics with the song's timed lyrics, which light nothing
    but its rows; a row written otherwise than the hearing lays it out, which times nothing; and a seeded hearing off
    the beat, over timed lyrics shifted the other way."""
    rng = random.Random(f"{SEED}:laid")
    beats = [0.5 * k for k in range(161)]
    four = ["G", "D", "Em", "C"]
    whole = [ChordSegment(2.0 * k, 2.0 * k + 2.0, four[k % 4]) for k in range(12)] + [
        ChordSegment(24.0, 25.0, "Am"), ChordSegment(25.0, 26.0, "F"), ChordSegment(28.0, 30.0, "G")]
    chart = _laid_cho(whole, beats[:65])
    out = [("laid:chart", chart, {"heard": _laid_heard(whole, beats[:65])})]
    out.append(("laid:edited", chart.replace("[*x3]", "[*x2]"), {"heard": _laid_heard(whole, beats[:65])}))
    plain = "\n".join(LAID)
    out.append(("laid:plain", _laid_cho(whole, beats[:65], plain=plain),
                {"heard": _laid_heard(whole, beats[:65]), "timed": [[1.0 + 3.0 * k, t] for k, t in enumerate(LAID)]}))
    song = [ChordSegment(2.0 * k + 0.5, 2.0 * k + 2.5, four[k % 4]) for k in range(36)]
    stamps = [8.5, 12.5, 16.5, 20.5, 36.5, 40.5, 44.5]
    laid = [(t, text) for t, text in zip(stamps, LAID)] + [(29.0, "")]
    laid.sort()
    synced = "".join(f"[00:{t:05.2f}]{text}\n" for t, text in laid)
    for name, shift in (("laid:gaps", 1.25), ("laid:early", -0.5)):
        out.append((name, _laid_cho(song, beats, synced=synced),
                    {"heard": _laid_heard(song, beats), "shift": shift,
                     "timed": [[round(t - shift, 3), text] for t, text in laid if t - shift >= 0]}))
    jitter = [ChordSegment(round(s.start + rng.uniform(-0.08, 0.08), 3), round(s.end + rng.uniform(-0.08, 0.08), 3),
                           s.label) for s in song]
    jitter = [ChordSegment(s.start, max(s.end, s.start + 0.1), s.label) for s in jitter]
    missed = [b for b in beats if rng.random() > 0.05]
    out.append(("laid:jitter", _laid_cho(jitter, missed, synced=synced),
                {"heard": _laid_heard(jitter, missed), "shift": 0.75,
                 "timed": [[round(t - 0.75, 3), text] for t, text in laid]}))
    return out


def _call(cho: str, kw: dict[str, Any]) -> str:
    """build_viewer of ``cho`` given ``kw`` as the record holds it: a corpus writes an object's members sorted
    (helpers.corpus), and the phone builds the page from what it reads, so the page's ``versions``, ``video`` and
    ``harmonicaTabs`` keep the members in that order on both sides."""
    given = json.loads(json.dumps(kw, sort_keys=True))
    if "heard" in given:  # as render.py hands it: read from the raw (sheet.heard_of)
        given["heard"] = read_heard(given["heard"])
    return page.build_viewer(cho, **given)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_SONG = '<script type="application/json" id="song">'
_NAMES = '<script type="application/json" id="song-names">'


def page_out(html: str, cho: str) -> dict[str, Any]:
    """A page's record: its digests, its body's, each data member's and its names' (the module's docstring)."""
    start = html.index("<body>\n") + len("<body>\n")
    song = html.index(_SONG, start)
    payload = html[song + len(_SONG):html.index("</script>", song)]
    data = json.loads(payload)
    names = None
    if _NAMES in html:
        at = html.index(_NAMES) + len(_NAMES)
        names = _sha(html[at:html.index("</script>", at)])
    members = " ".join(f"{name}={_sha(json.dumps(value, ensure_ascii=False, separators=(',', ':')))[:DIGEST]}"
                       for name, value in data.items())
    return {"masked": viewer_corpus.page_digest(html), "body": _sha(html[start:song])[:PART],
            "data": members, "names": names and names[:PART], "written_script": page.written_script(cho),
            "is_chinese": page.is_chinese(cho)}


@functools.cache
def _pages() -> tuple[tuple[str, str, dict[str, Any]], ...]:
    """Every page's (sheet's name, cho, kw), in order: the corpus's sheets', then the extra ones."""
    pages = [(sheet.name, sheet.cho, _options(draws(SEED + 1, sheet.name), sheet)) for sheet in viewer_corpus.sheets()]
    return tuple(pages + _extra(draws(SEED + 1, "extra")))


def page_records(part: int) -> list[dict[str, Any]]:
    """The records of ``pages-<part>.jsonl``: the pages whose sheet's name falls to ``part`` of PAGE_FILES by its
    hash, in order (a sheet added adds its page to one file alone)."""
    return [{"fn": P + "build_viewer", "sheet": name, "args": [cho], "kw": copy.deepcopy(kw),
             "out": page_out(_call(cho, kw), cho)}
            for name, cho, kw in _pages() if bucket_of(name, PAGE_FILES) == part - 1]


@pytest.mark.parametrize("part", range(1, PAGE_FILES + 1))
def test_every_page_is_page_pys(part):
    check(viewer_corpus.VIEWER_VECTORS / f"pages-{part}.jsonl",
          jsonl(page_records(part), corpus=f"viewer/pages-{part}", made_by=MADE_BY))


def test_the_pages_cover_every_option():
    pages = _pages()
    assert {bucket_of(name, PAGE_FILES) for name, _, _ in pages} == set(range(PAGE_FILES))  # no file left empty
    used = {k for _, _, kw in pages for k in kw}
    assert used == set(DEFAULTS), set(DEFAULTS) - used
    scripts = {page.written_script(cho) for _, cho, _ in pages}
    assert {None, "simplified", "traditional"} <= scripts
    named = [page.names_table(page.is_chinese(cho), [parse_sheet(cho).title, parse_sheet(cho).artist])
             for _, cho, _ in pages]
    assert any(named)
    tags = {t for s in viewer_corpus.sheets() for t in s.tags}
    assert {"chinese", "kana", "auto", "preamble", "legend", "tab", "define", "capo"} <= tags
    harped = [(cho, kw) for _, cho, kw in pages
              if any(isinstance(t.get("harp"), int) for t in kw.get("harmonica", ()))]
    assert any(page.viewer_key(cho, kw.get("key"), kw.get("key_source")) is not None for cho, kw in harped)
    # timed lyrics that light a sheet's lines, and some too few to (an unrelated run, a sheet of few lines), in
    # either script
    lit = {name: sung.sung_lines(page._drawn_lines(parse_sheet(cho)), kw["timed"]) is not None
           for name, cho, kw in pages if "timed" in kw}
    assert any(lit.values()) and not all(lit.values())
    assert any(lit.get(s.name) for s in viewer_corpus.sheets() if "chinese" in s.tags)
    named = [(name, out) for name, drawn, timed in _sung_inputs() if name
             for out in [sung.sung_lines(drawn, timed)]]
    assert len(named) == SUNG_SHEETS and any(out is None for _, out in named)
    assert any(out and "chinese" in viewer_corpus.sheet(name).tags for name, out in named)


# --- a page kept whole --------------------------------------------------------------------------------------------

WHOLE = (
    "{title: Whole Page}\n{artist: The Placeholders}\nA note before the song\n\n{comment: Verse}\nWords alone, "
    "no chords\n\n{comment: Chorus}\nMore words\n",
    {"pdf": "sheet.pdf", "guitar": ["guitar-1.gp5"], "start": "t=2",
     "versions": {"total": 1, "list": [{"tab": "1", "number": 1, "rating": 4.5, "votes": 3, "label": "",
                                        "note": None, "rank": 1, "kept": True, "chosen": True, "gone": False,
                                        "page": None, "url": "https://tabs.ultimate-guitar.com/tab/x/y-chords-1",
                                        "this": True}], "sheet": "ug", "pinned": False},
     "video": {"title": "Whole Page (Official Video)", "href": "https://www.youtube.com/watch?v=abcdefghijk",
               "channel": "Placeholder Records", "mark": {"name": "YouTube", "letters": "YT"}},
     "kinds": {"sheet": "sheet", "page": "sheet.html", "groups": [
         {"kind": "guitar", "items": [{"name": "guitar-1.gp5", "label": "Guitar Pro 1 · gtptabs", "browser": True,
                                       "download": "The Placeholders - Whole Page.gp5"}]}]}},
)


def whole_json() -> str:
    cho, kw = WHOLE
    return json_document({"pages": [{"fn": P + "build_viewer", "args": [cho], "kw": kw,
                                     "pieces": viewer_corpus.pieces(_call(cho, kw))}]},
                         corpus="viewer/page_whole", made_by=MADE_BY)


def test_a_small_page_is_kept_whole():
    check(viewer_corpus.VIEWER_VECTORS / "page_whole.json", whole_json())
