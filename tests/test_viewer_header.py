"""The song's header: the title block's ‹ (viewer.css `.back`), a back arrow alone, its words in aria-label and title, a
thumb's target; and the song's facts on one row, Key, Capo and Tuning (page.py ``facts_html``, ``dl.facts``), as
viewer.js draws them again for the song as it is played (``drawFacts``): the capo set, the transposition, the
instrument's strings, no Tuning or Capo line on one with no strings or no capo, and an instrument's own line."""

from __future__ import annotations

import json
import re
from pathlib import Path


from caracole.viewer import build_viewer
from caracole.viewer.harp import header_line
from caracole.viewer.theory import Key, parse_chord

from helpers.browser import in_chromium
from helpers.viewer_pages import viewer as open_viewer
from test_viewer_instruments_page import choose

UG_CHO = (Path(__file__).parent / "fixtures" / "chordpro" / "ug_sheet.cho").read_text(encoding="utf-8")  # G, capo 2
# The facts as the page shows them: each line's name and its value's text.
ROWS = "[...document.querySelectorAll('#facts .fact')].map((r) => [r.dataset.fact, r.querySelector('dd').textContent])"
SAYS = "document.querySelector('#key-now .k').textContent"  # the bar's key, with how far the chords moved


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


# --- a separator only between two facts on one line -------------------------------------------------------------------
