"""The song's header: the title block's ‹ (viewer.css `.back`), a back arrow alone, its words in aria-label and title, a
thumb's target; and the song's facts on one row, Key, Capo and Tuning (page.py ``facts_html``, ``dl.facts``), as
viewer.js draws them again for the song as it is played (``drawFacts``): the capo set, the transposition, the
instrument's strings, no Tuning or Capo line on one with no strings or no capo, and an instrument's own line."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from caracole.viewer import build_viewer, page
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.harp import header_line
from caracole.viewer.harptab_page import build_harmonica_viewer
from caracole.viewer.theory import Key, parse_chord

from helpers.browser import in_chromium
from helpers.viewer_pages import viewer as open_viewer, written
from test_viewer_instruments_page import choose

UG_CHO = (Path(__file__).parent / "fixtures" / "chordpro" / "ug_sheet.cho").read_text(encoding="utf-8")  # G, capo 2
# The facts as the page shows them: each line's name and its value's text.
ROWS = "[...document.querySelectorAll('#facts .fact')].map((r) => [r.dataset.fact, r.querySelector('dd').textContent])"
SAYS = "document.querySelector('#key-now .k').textContent"  # the bar's key, with how far the chords moved


def test_the_back_arrow_and_the_title_share_a_row():
    html = build_viewer("{title: T}\n{artist: A}\n[Am]la la\n")
    assert ('<header class="head">\n<div class="title-row"><a class="back" href="../../index.html" aria-label="Library"'
            ' title="Library">‹</a>\n<h1>T</h1></div>\n<div class="byline"><p class="artist">') in html
    # the artist and the version line on one line, the byline, then the facts
    assert '</p>\n' + page._VERSIONS + '</div>\n<dl class="facts" id="facts">' in html
    harp = build_harmonica_viewer("4 5 6\n", title="T", artist="A", tab_file="harmonica-1.txt", back="sheet.html")
    assert ('<header class="head">\n<div class="title-row"><a class="back" href="sheet.html" data-sheet'
            ' aria-label="Chord sheet" title="Chord sheet">‹</a>\n<h1>T</h1></div>\n<div class="byline">'
            '<p class="artist">') in harp
    assert '</p>\n' + page._VERSIONS + '</div>\n' in harp
    assert ">‹ Library</a>" not in html and ">‹ Chord sheet</a>" not in harp


@in_chromium
def test_the_back_arrow_is_48_px(tmp_path):
    url = written(tmp_path, "{title: T}\n[Am]la la\n")
    for width in (320, 390):
        with open_viewer(tmp_path, url, width=width) as b:
            box = b.js("(() => { const r = document.querySelector('.head .back').getBoundingClientRect();"
                       " return [r.width, r.height, r.left]; })()")
            assert box[0] == 48 and box[1] == 48 and box[2] >= 0, (width, box)


# A sheet in Am, its key from the tab, with versions: the head the spec draws (1.5), three short lines.
HEADED = ("{title: Head Song}\n{artist: The Placeholders}\n{key: Am}\n"
          + "".join(f"{{comment: Verse {n}}}\n[Am]Words to sing [F]here and [C]there [G]again\n" for n in range(6)))
HEAD = """(() => {
  const box = (s) => document.querySelector(s).getBoundingClientRect();
  const back = box('.head .back'), h1 = box('.head h1'), artist = box('.head .artist'), ver = box('#ver-now');
  const now = getComputedStyle(document.querySelector('#ver-now')), facts = document.querySelector('#facts');
  const fs = getComputedStyle(facts), line = document.createRange();
  line.selectNodeContents(facts.querySelector('dt'));
  return { back: (back.top + back.bottom) / 2, h1: [h1.top, h1.bottom],
    artist: (artist.top + artist.bottom) / 2, ver: (ver.top + ver.bottom) / 2,
    border: now.borderTopWidth, fill: now.backgroundColor,
    facts: [...facts.querySelectorAll('.fact')].map((f) => [f.querySelector('dt').textContent,
                                                            f.querySelector('dd').textContent]),
    tall: facts.clientHeight - parseFloat(fs.paddingTop) - parseFloat(fs.paddingBottom),
    lh: line.getBoundingClientRect().height,
    sec: box('#sheet .sec').top, height: innerHeight };
})()"""


@in_chromium
def test_the_head_is_three_short_lines(tmp_path):
    from helpers.version_pages import KINDS, WONDERWALL, with_versions

    where = tmp_path / "Artist" / "Head Song"
    where.mkdir(parents=True)
    (where / "sheet.html").write_text(with_versions(build_viewer(HEADED, key="Am", key_source="tab"), WONDERWALL,
                                                    "sheet.html", KINDS), encoding="utf-8")
    for width, height, mobile in ((390, 844, True), (1280, 800, False)):
        with open_viewer(tmp_path, (where / "sheet.html").as_uri(), width=width, height=height, mobile=mobile) as b:
            seen = b.js(HEAD)
        assert seen["h1"][0] <= seen["back"] <= seen["h1"][1], (width, seen)  # ‹ beside the title
        assert abs(seen["artist"] - seen["ver"]) <= 4, (width, seen)  # the artist and the version on one line
        assert seen["border"] == "0px" and seen["fill"] == "rgba(0, 0, 0, 0)", (width, seen)  # no box
        assert seen["facts"] == [["Key", "Am"], ["Capo", "none"], ["Tuning", "E A D G B E"]], (width, seen)
        assert seen["tall"] < 1.6 * seen["lh"], (width, seen)  # one line
        if width == 390:
            assert seen["sec"] < 0.4 * seen["height"], seen  # the first verse higher up (46 % before)


# --- the song's facts: Key, Capo and Tuning (page.py facts_html) ------------------------------------------------------

TUNED = ("{title: Tuned}\n{artist: The Placeholders}\n{key: Dm}\nTuning: Drop D\n\n"
         "{comment: Verse}\n[Dm]Words to sing\n{comment: Chorus}\n[F]More words\n")


def _data(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))


def test_the_facts_are_key_capo_and_tuning():
    from caracole.viewer.page import GUITAR_STRINGS, facts_html

    assert GUITAR_STRINGS == "E A D G B E"
    assert facts_html(Key(9, "aeolian"), "from the tab", 0, None, chords=True) == (
        '<dl class="facts" id="facts">\n<div class="fact" data-fact="key"><dt>Key</dt><dd><b>Am</b></dd></div>\n'
        '<div class="fact" data-fact="capo"><dt>Capo</dt><dd>none</dd></div>\n<div class="fact" data-fact="tuning"><dt>'
        'Tuning</dt><dd>E A D G B E</dd></div>\n</dl>\n')
    assert 'class="from"' not in facts_html(Key(9, "aeolian"), "from the tab", 2, None, chords=True)
    # where the key came from unknown: the key alone; a value escaped
    plain = facts_html(Key(9, "aeolian"), None, 0, 'Open <G> & "low"', chords=True)
    assert '<dd>Open &lt;G&gt; &amp; &quot;low&quot;</dd>' in plain and "<dd><b>Am</b></dd>" in plain


def test_with_a_capo_the_key_says_the_shapes_and_the_sound():
    from caracole.viewer.page import facts_html

    html = facts_html(Key(4, "aeolian"), "from the tab", 2, None, chords=True)
    assert '<div class="fact" data-fact="capo"><dt>Capo</dt><dd>2</dd></div>' in html
    assert ('<div class="fact" data-fact="key"><dt>Key</dt>'
            '<dd><b>Em</b> shapes · sounds <b>F#m</b></dd></div>') in html
    assert "Key <b>" not in html and "capo <b>" not in html  # "Key Em" never alone; the Capo row says the capo


def test_a_tuning_the_sheet_names_is_its_tuning_line():
    html = build_viewer(TUNED)
    assert '<div class="fact" data-fact="tuning"><dt>Tuning</dt><dd>Drop D</dd></div>' in html
    assert _data(html)["tuningName"] == "Drop D"
    plain = build_viewer(TUNED.replace("Tuning: Drop D\n\n", ""))
    assert "tuningName" not in _data(plain) and "<dd>E A D G B E</dd>" in plain
    assert '<dl class="facts" id="facts">' in html and '<p class="facts"' not in html


TAB_ALONE = "{title: T}\n{artist: A}\n{capo: 2}\n{start_of_tab}\ne|--0--2--3--|\nB|--1--3--3--|\n{end_of_tab}\n"


def test_no_key_no_key_line_and_no_chords_no_facts_but_a_capo():
    from caracole.viewer.page import facts_html

    html = facts_html(None, None, 3, None, chords=True)
    assert re.findall(r'data-fact="(\w+)"', html) == ["capo", "tuning"] and "<dd>3</dd>" in html
    # A sheet with no chords (a tab alone) says its capo as the PDF does ("Capo 2"), and nothing else.
    assert facts_html(Key(0, "ionian"), "from the sheet", 2, "Drop D", chords=False) == (
        '<dl class="facts" id="facts">\n<div class="fact" data-fact="capo"><dt>Capo</dt><dd>2</dd></div>\n</dl>\n')
    assert facts_html(None, None, 5, None, chords=False, suffix="-3").startswith('<dl class="facts" id="facts-3">\n')
    assert facts_html(None, None, 0, None, chords=False, suffix="-3") == ""
    assert 'id="facts"' not in build_viewer("{title: T}\n{artist: A}\nOnly words\n")
    tab = build_viewer(TAB_ALONE)
    assert '<dl class="facts" id="facts">\n<div class="fact" data-fact="capo"><dt>Capo</dt><dd>2</dd></div>\n</dl>\n' in tab
    assert '<dd>3</dd>' in build_viewer("{title: T}\n{artist: A}\n{capo: 3}\nOnly words\n")


def test_a_songbook_song_has_the_three_lines():
    from caracole.viewer.book import BookSong, build_songbook

    html = build_songbook("Campfire", [BookSong("Minor Song", "Placeholders", cho="{title: Minor Song}\n[Am]la [E]la\n",
                                                key="Am", key_source="tab"),
                                       BookSong("Tuned", "The Placeholders", cho=TUNED, id="b")])
    song = re.search(r'<section class="song" id="song-2".*?</header>', html, re.S).group(0)
    assert ('<dl class="facts" id="facts-2">\n<div class="fact" data-fact="key"><dt>Key</dt><dd><b>Dm</b></dd></div>\n'
            '<div class="fact" data-fact="capo"><dt>Capo</dt><dd>none</dd></div>\n<div class="fact" data-fact="tuning">'
            '<dt>Tuning</dt><dd>Drop D</dd></div>\n</dl>\n</header>') in song
    assert '<dl class="facts" id="facts-1">' in html and '<p class="facts"' not in html


# --- the facts as the song is played (viewer.js drawFacts) ----------------------------------------------------------


def _page(tmp_path: Path, html: str, name: str = "Title") -> str:
    """``html`` written as Artist/<name>/sheet.html under ``tmp_path``; its address."""
    page = tmp_path / "Artist" / name / "sheet.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(html, encoding="utf-8")
    return page.as_uri()


@in_chromium
def test_the_facts_follow_the_capo_and_the_transposition(tmp_path):
    html = build_viewer(UG_CHO, key="G", key_source="tab")  # G shapes, capo 2: the song sounds in A
    up = _data(html)["keyNames"][_data(html)["key"]["mode"]][10]  # A up one, as the page names it
    with open_viewer(tmp_path, _page(tmp_path, html)) as b:
        first = b.js(ROWS)
        b.click("#more")
        b.click("#capo-down")
        b.click("#capo-down")
        off = [b.js(ROWS), b.js(SAYS)]
        b.click("#t-up")
        moved = [b.js(ROWS), b.js(SAYS)]
        bold = b.js("document.querySelector('#facts [data-fact=key] dd b').textContent")
    assert first == [["key", "G shapes · sounds A"], ["capo", "2"], ["tuning", "E A D G B E"]]
    # No capo: the key the song sounds in, alone, and the Capo line says none; the chords you see moved two frets up
    # (A for G), which the Key line says as the bar does.
    assert off == [[["key", "A (+2)"], ["capo", "none"], ["tuning", "E A D G B E"]], "A (+2)"]
    # Moved: the key it sounds in now, how far the chords moved after it.
    assert moved == [[["key", f"{up} (+3)"], ["capo", "none"], ["tuning", "E A D G B E"]],
                     f"{up} (+3)"]
    assert bold == up


@in_chromium
def test_a_tab_alone_keeps_its_capo_line_as_written(tmp_path):
    # No chords: nothing to transpose or to play on another instrument (the piano chosen on another page), so the
    # page's script leaves the facts page.py wrote, the capo the tab is played at.
    piano = "localStorage.setItem('caracole-viewer-instrument', 'piano')"
    with open_viewer(tmp_path, _page(tmp_path, build_viewer(TAB_ALONE)), before=[piano]) as b:
        rows = b.js(ROWS)
    assert rows == [["capo", "2"]]


def _harps(b, key: Key) -> str:
    """The harps for the song as the page names its chords, as harp.py's header line names them, without its label:
    the facts' Harmonica row says that."""
    names = b.js("[...document.querySelectorAll('#sheet .c')].map((c) => c.textContent)")
    return header_line(key, [parse_chord(n) for n in names]).removeprefix("Harmonica: ")


@in_chromium
def test_another_instrument_has_its_own_strings_and_one_with_none_has_no_tuning_or_capo(tmp_path):
    html = build_viewer(UG_CHO, key="G", key_source="tab")
    with open_viewer(tmp_path, _page(tmp_path, html)) as b:
        choose(b, "Ukulele")
        uke = b.js(ROWS)
        choose(b, "Baritone ukulele")
        baritone = b.js(ROWS)
        choose(b, "Piano")
        piano = b.js(ROWS)
        choose(b, "Harmonica")
        harmonica = [b.js(ROWS), b.js("document.querySelector('#facts [data-fact=inst] dt').textContent"),
                     _harps(b, Key(9, "ionian"))]
        choose(b, "Flute")
        flute = b.js(ROWS)
        choose(b, "Guitar")
        guitar = b.js(ROWS)
    key = ["key", "G shapes · sounds A"]
    assert uke == [key, ["capo", "2"], ["tuning", "G C E A"]]  # a ukulele keeps the capo
    assert baritone == [key, ["capo", "2"], ["tuning", "D G B E"]]
    # The piano takes no capo and has no strings: the key the song sounds in, the capo folded in.
    assert piano == [["key", "A"]]
    # The harmonica, no strings and no capo either, has its own line, under the key: the harps for the song.
    assert harmonica[0] == [["key", "A"], ["inst", harmonica[2]]] and harmonica[1] == "Harmonica"
    assert harmonica[2].startswith("A harp (1st position) · D harp (2nd)")
    assert flute == [["key", "A"]]  # the winds have no line of their own
    assert guitar == [key, ["capo", "2"], ["tuning", "E A D G B E"]]


@in_chromium
def test_a_tuning_the_sheet_names_stays_the_guitars_and_goes_on_a_ukulele(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, TUNED)) as b:
        first = b.js(ROWS)
        choose(b, "Ukulele")
        uke = b.js(ROWS)
        choose(b, "Guitar")
        guitar = b.js(ROWS)
    assert first == guitar == [["key", "Dm"], ["capo", "none"], ["tuning", "Drop D"]]
    assert uke[-1] == ["tuning", "G C E A"]  # the sheet's tuning is the guitar's


# A Chinese sheet (test_viewer_pinyin.py's), with a capo, its title and its artist 120 characters long.
LONG_ZH = ("{title: " + "长城和成长" * 24 + "}\n{artist: " + "示例乐队" * 30 + "}\n{key: C}\n{capo: 2}\n"
           "{comment: Verse}\n[C]这是一[G]个合成的[Am]例子，ok\n[F]  [G]\n没有和弦的一行\nla [C]la la\n\n"
           "{comment: Chorus}\n[F]长城和[C]成长\n")
FIT = """(() => {
  const h1 = document.querySelector('.head h1'), lines = document.createRange();
  lines.selectNodeContents(h1);
  return { scroll: document.documentElement.scrollWidth, width: innerWidth,
    dds: [...document.querySelectorAll('#facts dd')].map((d) => [d.getBoundingClientRect().left,
      d.getBoundingClientRect().right]),
    lines: new Set([...lines.getClientRects()].map((r) => Math.round(r.top))).size,
    h1: h1.textContent, artist: document.querySelector('.head .artist').textContent.trim() };
})()"""


@in_chromium
def test_a_long_name_and_a_chinese_sheet_fit_a_320_px_phone(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LONG_ZH) + "#py=1&trad=1", width=320, height=640) as b:
        rows = b.js(ROWS)
        seen = b.js(FIT)
    assert rows == [["key", "C shapes · sounds D"], ["capo", "2"], ["tuning", "E A D G B E"]]
    assert seen["scroll"] <= seen["width"] == 320, seen  # no sideways scroll
    assert seen["dds"] and all(0 <= left and right <= 320 for left, right in seen["dds"]), seen["dds"]
    assert seen["lines"] > 1  # the title wrapped
    assert seen["h1"] == "長城和成長" * 24 and seen["artist"] == "示例樂隊" * 30  # in the characters chosen


@in_chromium
def test_a_songbook_song_draws_its_facts_too(tmp_path):
    minor = "{title: Minor Song}\n{artist: Placeholders}\n[Am]la [F]la [C]la [G]la\n"
    html = build_songbook("Campfire", [BookSong("Synthetic Test Song", "The Placeholders", cho=UG_CHO, id="aaaa"),
                                       BookSong("Minor Song", "Placeholders", cho=minor, key="Am", key_source="tab",
                                                transpose=2, id="bbbb")])
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    with open_viewer(tmp_path, path.as_uri() + "#song-2") as b:
        second = b.js(ROWS)
    with open_viewer(tmp_path, path.as_uri() + "#song-1") as b:
        first = b.js(ROWS)
        b.click("#more")
        b.click("#capo-down")
        lower = b.js(ROWS)
    data = json.loads(re.search(r'<script type="application/json" id="data-1">(.*?)</script>', html, re.S).group(1))
    shapes = data["keyNames"][data["key"]["mode"]][8]  # G's shapes a fret lower, as the page names them
    # Its [transpose]: two up, as the bar says it.
    assert second == [["key", "Bm (+2)"], ["capo", "none"], ["tuning", "E A D G B E"]]
    assert first == [["key", "G shapes · sounds A"], ["capo", "2"], ["tuning", "E A D G B E"]]
    # A fret lower, the chords you see a semitone up from the sheet's G, as the bar's "capo 1 · +1": the shapes moved,
    # the song still sounds in A
    assert lower == [["key", f"{shapes} shapes (+1) · sounds A"], ["capo", "1"],
                     ["tuning", "E A D G B E"]]


# --- a separator only between two facts on one line -------------------------------------------------------------------

# Each of #facts' facts as laid out: whether a separator shows before it (the room left of its first word, a dot drawn
# there, where the head's edge, or their own box's on the toolbar's row, doesn't cut it away), and whether its first word shares a line with the previous fact's
# last; each fact's lines.
SEPARATORS = """(() => {
  const facts = document.querySelector('#facts'), own = facts.getBoundingClientRect();
  // the edge their lines start at: the head's, or on the toolbar's row from 1200 px their own box past its dot's room
  const lent = !facts.closest('header'), sep = parseFloat(getComputedStyle(facts.querySelector('.fact')).paddingLeft);
  const head = lent ? {left: own.left + sep, right: own.right} : facts.closest('header').getBoundingClientRect();
  const rows = (rects) => [...new Set([...rects].filter((r) => r.width > 0).map((r) => Math.round(r.top)))];
  const near = (a, b) => Math.abs(a - b) <= 3;
  const laid = [...facts.querySelectorAll(':scope > .fact')].map((f) => {
    const sep = f.querySelector(':scope > .sep'), words = document.createRange();
    words.setStart(f, sep ? [...f.childNodes].indexOf(sep) + 1 : 0);
    words.setEnd(f, f.childNodes.length);
    const rects = [...words.getClientRects()].filter((r) => r.width > 0), box = f.getBoundingClientRect();
    const first = rects[0], last = rects[rects.length - 1];
    // the separator's room: the fact's box left of its first word, a dot in it (its ::before, or its span.sep)
    const dot = sep ? sep.textContent.trim() : getComputedStyle(f, '::before').content.replace(/^"|"( \\/ .*)?$/g, '');
    const room = [Math.max(box.left, head.left - 0.5), first.left];
    const shows = dot === '·' && room[1] - room[0] >= 4 && box.left >= head.left - 0.5 && first.left <= head.right;
    return {text: words.toString(), shows, top: first.top, end: last.top, lines: rows(rects).length,
            left: first.left, starts: near(first.left, head.left) || first.left < head.left + 4};
  });
  return laid.map((f, i) => ({text: f.text, shows: f.shows, lines: f.lines, starts: f.starts,
                              sameLine: i > 0 && near(laid[i - 1].end, f.top)}));
})()"""

THREE = ("{title: Scarborough Fair}\n{artist: Traditional}\n{key: Am}\n{capo: 2}\n"
         + "".join(f"{{comment: Verse {n}}}\n[Am]Are you going to [G]Scarborough [Am]Fair\n" for n in range(4)))


def _laid_out(tmp_path: Path, width: int) -> dict:
    from test_viewer_harpfit import a_sheet, a_tab

    harp = tmp_path / "Placeholder Band" / "Synthetic Song" / "harmonica-1.html"
    harp.parent.mkdir(parents=True, exist_ok=True)
    harp.write_text(build_harmonica_viewer(a_tab(), title="Synthetic Song", artist="Placeholder Band",
                                           tab_file="harmonica-1.txt", cho=a_sheet("D", key="D"), page_key="C"),
                    encoding="utf-8")
    (harp.parent / "harmonica-1.txt").write_text(a_tab(), encoding="utf-8")
    book = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    book.parent.mkdir(parents=True, exist_ok=True)
    book.write_text(build_songbook("Campfire", [BookSong("Scarborough Fair", "Traditional", cho=THREE, id="aaaa")]),
                    encoding="utf-8")
    pages = {"three": _page(tmp_path, build_viewer(THREE, key="Am", key_source="tab"), "Three"),
             "one": _page(tmp_path, build_viewer(TAB_ALONE), "One"),
             "songbook": book.as_uri() + "#song-1", "harmonica": harp.as_uri()}
    seen = {}
    for name, url in pages.items():
        with open_viewer(tmp_path, url, width=width, height=800, mobile=width < 1200) as b:
            seen[name] = b.js(SEPARATORS)
    return seen


@in_chromium
@pytest.mark.parametrize("width", [320, 360, 390, 1280])
def test_a_separator_shows_only_between_two_facts_on_one_line(tmp_path, width):
    # The head's facts wrap between them on a phone: a dot between two facts on one line, never at a line's start or
    # end; a fact broken only where it alone is wider than the line (and then on a line of its own); at 1280 px each
    # head's facts on one line, a dot between each two.
    seen = _laid_out(tmp_path, width)
    assert [f["text"] for f in seen["three"]] == ["KeyAm shapes · sounds Bm", "Capo2", "TuningE A D G B E"], seen
    assert [f["text"] for f in seen["one"]] == ["Capo2"], seen
    assert [f["text"] for f in seen["songbook"]] == [f["text"] for f in seen["three"]], seen
    for name, facts in seen.items():
        for i, fact in enumerate(facts):
            assert fact["shows"] == fact["sameLine"], (width, name, i, facts)  # a dot exactly where one is between
            assert fact["sameLine"] != fact["starts"], (width, name, i, facts)
            if fact["lines"] > 1:  # broken: wider than a line alone, on lines of its own
                assert fact["starts"] and (i + 1 == len(facts) or not facts[i + 1]["sameLine"]), (width, name, facts)
        if width == 1280:
            assert all(f["sameLine"] for f in facts[1:]) and all(f["lines"] == 1 for f in facts), (name, facts)
    # the harmonica tab's: "Harmonica tab", then its harp and why
    assert len(seen["harmonica"]) >= 2 and seen["harmonica"][0]["text"] == "Harmonica tab", seen
