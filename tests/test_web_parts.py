"""The frame and the parts of the pages caracole serve writes itself (web/pages.py, web/parts.py): one column under an ×,
drawn from the library page's own tiles, rows and glyphs, with no script."""

from __future__ import annotations

import json
import re

import pytest

from caracole import library_assets
from caracole.library_name import LibraryName
from caracole.web import pages, parts

from helpers.browser import Browser, in_chromium

ROWS = library_assets.read("rows.js")
MADE_HERE = {"right", "pencil", "stop", "person", "note"}  # the small pages' own: no part of the library page's draws them


def rows_glyphs() -> dict[str, tuple[str, ...]]:
    """rows.js's GLYPHS, read as its text: its comments off, its joined strings one, its names quoted."""
    text = ROWS[ROWS.index("const GLYPHS = {") + len("const GLYPHS = "):]
    text = text[:text.index("\n  };") + 4]
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r'"\s*\+\s*"', "", text)
    text = re.sub(r"(\w+):\s*\[", r'"\1": [', text)
    return {name: tuple(paths) for name, paths in json.loads(re.sub(r",(\s*[}\]])", r"\1", text)).items()}


def test_a_glyph_of_the_library_page_is_drawn_the_same_on_a_small_page():
    theirs = rows_glyphs()
    assert set(parts.GLYPHS) - set(theirs) == MADE_HERE
    assert {name: paths for name, paths in parts.GLYPHS.items() if name in theirs} == {
        name: theirs[name] for name in parts.GLYPHS if name in theirs}
    assert parts.glyph("check") == (
        '<svg class="glyph glyph-check" viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" focusable="false" aria-hidden="true">'
        '<path d="M5 12.5l4.5 4.5L19 7.5"></path></svg>')


# --- the frame --------------------------------------------------------------------------------------------------------


def head_of(html: str) -> str:
    return re.search(r'<header class="head">(.*?)</header>', html, re.S).group(1)


def test_a_small_pages_head_is_an_x_and_its_name_and_nothing_of_the_old_header():
    html = pages.page("Another version · Soda Stereo - De Música Ligera", "<p>x</p>", heading="Another version",
                      close="/Soda%20Stereo/sheet.html?a=1&b=2", library_name=LibraryName("Tabs"))
    head = head_of(html)
    assert head.count("<a ") == 1 and '<a class="close" href="/Soda%20Stereo/sheet.html?a=1&amp;b=2" ' in head
    assert 'aria-label="Close"' in head and parts.glyph("close") in head
    assert "<h1>Another version</h1>" in head and "Tabs" not in head and "scratch" not in head
    assert "<title>Another version · Soda Stereo - De Música Ligera · caracole · Tabs</title>" in html
    assert '<main class="in">\n<p>x</p>\n</main>' in html
    for old in ('class="top"', 'class="navlink"', 'class="word"', "<script"):
        assert old not in html, old


def test_a_scratch_librarys_badge_stays_in_the_head_and_the_phones_own_only_in_the_tab():
    demo = pages.page("Pick the match", "", library_name=LibraryName("Tabs", "Demo"))
    assert '<span class="scratch" title="Scratch">Demo</span>' in head_of(demo) and "<title>Demo · Pick" in demo
    phone = pages.page("Pick the match", "", library_name=LibraryName("Tabs", "Phone"))
    assert "Phone" not in head_of(phone) and "<title>Phone · Pick the match · caracole · Tabs</title>" in phone


# --- a message --------------------------------------------------------------------------------------------------------


def main_of(html: str) -> str:
    return re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1)


def test_a_message_is_said_plainly_with_the_way_back_as_its_one_button():
    html = pages.message_page("Not found", "No page <here>.")
    head, said = head_of(html), main_of(html)
    assert "<h1>" not in head  # the message's own heading is the page's
    assert "<h1>Not found</h1>" in said and "<p>No page &lt;here&gt;.</p>" in said and parts.glyph("info") in said
    assert re.findall(r'<a class="(wide[^"]*)" href="([^"]*)">', said) == [("wide", "/")]
    assert "Back to your library</a>" in said


def test_a_message_with_somewhere_better_to_go_leads_there_first():
    said = main_of(pages.message_page("That version is gone", "It's gone.", link=("/a/sheet.html?x=1&y", "Open Greensleeves")))
    assert re.findall(r'<a class="(wide[^"]*)" href="([^"]*)">', said) == [
        ("wide", "/a/sheet.html?x=1&amp;y"), ("wide second", "/")]
    assert parts.glyph("sheet") in said and "Open Greensleeves</a>" in said and "Back to your library</a>" in said


# --- its parts --------------------------------------------------------------------------------------------------------


def test_a_tile_is_the_song_cards_tile_and_everything_in_it_is_escaped():
    tile = parts.tile("sheet", "Ver <1>", "4 & 5", "<b>end</b>", href="/a?b&c")
    assert tile == (f'<div class="tile"><a class="tile-open" href="/a?b&amp;c"><span class="tile-ico">{parts.glyph("sheet")}'
                    '</span><span class="tile-words"><span class="tile-name">Ver &lt;1&gt;</span>'
                    '<span class="tile-from">4 &amp; 5</span></span></a><b>end</b></div>')
    plain = parts.tile("sheet", "Creep", "")
    assert '<div class="tile-open">' in plain and "tile-from" not in plain  # it opens nothing: no link, no empty line


@pytest.mark.parametrize("held, end", [("", "</p></div>"), ("best first", '</p><span class="versions-held">best first</span></div>')])
def test_a_section_is_its_heading_over_its_parts(held, end):
    said = parts.section("Ways to read it", "<i>1</i>", held=held)
    assert said.startswith('<section class="card-sect"><div class="versions-head"><p class="card-label">Ways to read it' + end)
    assert said.endswith("<i>1</i></section>")


# --- as they are drawn, in Chromium -----------------------------------------------------------------------------------

WORD = "Donaudampfschifffahrtselektrizitätenhauptbetriebswerkbauunterbeamtengesellschaft"
PICK = pages.Pick(1, f"{WORD} - {WORD}", WORD, WORD, [
    {"artist": WORD, "title": WORD, "ref": "a/b", "tabs": "Chords ×1", "href": "https://tabs.ultimate-guitar.com/tab/a/b"}])
# How far right the words of each tile and button go, and where what comes after them starts: the tile's mark, else the page's edge
WORDS = """[...document.querySelectorAll('.tile-name, .tile-from, .wide')].map((n) => {
  const said = document.createRange(), after = n.closest('.tile')?.querySelector('.tile-source');
  said.selectNodeContents(n);
  return [Math.round(said.getBoundingClientRect().right),
          Math.round(after ? after.getBoundingClientRect().left : document.documentElement.clientWidth)]; })"""


@in_chromium
@pytest.mark.parametrize("html", [pages.review_page(PICK, "tok"),
                                  pages.message_page("Gone", "It's gone.", link=("/a", f"Open {WORD}"))],
                         ids=["the match", "a message"])
def test_a_word_longer_than_its_line_is_broken_never_run_past_its_tile_or_button(tmp_path, html):
    # The title ran under the site's mark and out of the page, which could then be pushed sideways.
    (tmp_path / "page.html").write_text(html, encoding="utf-8")
    with Browser(tmp_path / "chrome", width=360, height=780, mobile=True) as page:
        page.open((tmp_path / "page.html").as_uri())
        assert page.js("document.documentElement.scrollWidth") == 360
        ends = page.js(WORDS)
        assert ends and all(right <= after for right, after in ends), ends
