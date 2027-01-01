"""A sheet opened at a progression's parts (the spec's 3A, docs/superpowers/specs/2026-12-10-jump-to-parts-design.md):
the library's address names them (``#parts=0,1,3&part=1&lens=Axis``), and the page marks each (``section.sec.found``,
a wash of the accent, and a ``span.found-tag`` with the words in its heading), opens at the one it names, its heading
at the window's top, and steps between them with a pill over the bar (``#found-pill``: "Axis · part 2 of 3", ‹, ›
and ✕). The three members stay in the address while the marks show, and leave it when they are cleared; a place that
is no part drops, and with none left the sheet opens as before. The tests drive the page in Chromium
(helpers/viewer_pages.py's ``viewer``)."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager

import pytest
from helpers.browser import in_chromium
from helpers.version_pages import EVERY_KIND, WONDERWALL, with_versions
from helpers.viewer_pages import (AXIS, address, found_sections, members, pill, tags,
                                  viewer)

from caracole.viewer import build_viewer

PHONE = {"width": 390, "height": 844, "mobile": True}


def song_data(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))


def written(tmp_path, html: str, name: str = "Title") -> str:
    page = tmp_path / "Artist" / name / "sheet.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(html, encoding="utf-8")
    return page.as_uri()


@contextmanager
def open_at(tmp_path, cho: str, fragment: str, *, html: str | None = None, **size):
    """The sheet of ``cho`` (or ``html``) opened at ``fragment``, on a phone unless ``size`` says otherwise."""
    with viewer(tmp_path, written(tmp_path, html or build_viewer(cho)) + fragment, **(size or PHONE)) as b:
        yield b


def heading_at_top(b) -> str | None:
    """The heading of the first section whose heading is in sight, as written, where it is within the window's top
    80 px; else None."""
    return b.js("""(() => { const h = [...document.querySelectorAll('#sheet > section.sec > h2.lbl')]
      .find((x) => x.getBoundingClientRect().bottom > 0);
      return h && h.getBoundingClientRect().top >= 0 && h.getBoundingClientRect().top < 80
        ? h.firstChild.textContent : null; })()""")


def buttons(b) -> dict:
    """The pill's ‹, › and ✕: each one's name, whether it is shown and whether it is inert (aria-disabled)."""
    return b.js("""Object.fromEntries(['found-before', 'found-next', 'found-clear'].map((id) => {
      const x = document.getElementById(id);
      return [id, {said: x.getAttribute('aria-label'), shown: x.checkVisibility(),
        disabled: x.getAttribute('aria-disabled') === 'true'}]; }))""")


# Part 3's heading (Chorus 3, the song's last part) at the window's top, or as near it as the page's end lets it come.
AT_PART_3 = ("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3].querySelector('h2.lbl')"
             ".getBoundingClientRect(); const end = scrollY + innerHeight >= document.documentElement.scrollHeight - 1;"
             " return h.top >= 0 && (h.top < 80 || (end && h.bottom < innerHeight / 2)); })()")


@in_chromium
def test_the_address_marks_its_parts_and_opens_at_the_part_it_names(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        assert found_sections(b) == [0, 1, 3] and tags(b) == ["Axis", "Axis", "Axis"]
        assert heading_at_top(b) == "Chorus"  # the second section.sec, its heading at the window's top
        assert pill(b) == "Axis · part 2 of 3"
        assert b.js("document.getElementById('found-pill').getAttribute('aria-label')") == "Parts with Axis"
        assert b.js("document.getElementById('found-pill').getAttribute('role')") == "group"
        said = buttons(b)
        assert said["found-before"]["said"] == "The part before: Verse"
        assert said["found-next"]["said"] == "The next part: Chorus 3"
        assert said["found-clear"]["said"] == "Clear the marks"
        # The tag after the heading's own text: the heading itself still says "Chorus".
        assert b.js("document.querySelectorAll('#sheet > section.sec')[1].querySelector('h2.lbl').firstChild"
                    ".textContent") == "Chorus"
        assert members(b) == {"parts": "0,1,3", "part": "1", "lens": "Axis"}


@in_chromium
def test_the_pill_steps_to_the_next_part_and_the_address_follows(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        b.click("#found-next")
        assert pill(b) == "Axis · part 3 of 3"
        assert buttons(b)["found-next"]["disabled"] is True and buttons(b)["found-before"]["disabled"] is False
        assert address(b) == "parts=0,1,3&part=3&lens=Axis"  # commas as the library's links write them
        assert b.wait(AT_PART_3)
        b.click("#found-before")
        b.click("#found-before")
        assert pill(b) == "Axis · part 1 of 3"
        assert buttons(b)["found-before"]["disabled"] is True and buttons(b)["found-next"]["disabled"] is False
        assert members(b) == {"parts": "0,1,3", "lens": "Axis"}  # the first: no part=
        assert found_sections(b) == [0, 1, 3]  # a step moves no mark


@in_chromium
def test_clearing_the_marks_takes_them_and_the_three_members_off_the_address(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis&fs=20") as b:
        b.click("#found-clear")
        assert found_sections(b) == [] and tags(b) == [] and pill(b) is None
        assert members(b) == {} and address(b) == "fs=20"  # the rest of the address stays


# Every scroll of a document, from its first script on: the furthest down it went (window.furthest), and how many times
# its script brought an element into view (window.jumps), which a browser's restoring may undo before a scroll fires.
FURTHEST = """window.furthest = 0;
window.jumps = 0;
addEventListener("scroll", () => { window.furthest = Math.max(window.furthest, scrollY); }, true);
const into = Element.prototype.scrollIntoView;
Element.prototype.scrollIntoView = function (...args) { window.jumps += 1; return into.apply(this, args); };"""
# A place the reader scrolled to that is no part's: between Chorus 1 and Chorus 3.
READ_ON = "window.scrollTo(0, Math.round(document.querySelectorAll('#sheet > section.sec')[2].offsetTop))"


def at_part_3(tmp_path, html=None, **size):
    """The sheet opened at Axis's three parts and stepped to the third, as a reader reaches it."""
    cm = open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis&fs=20", html=html, **size)
    b = cm.__enter__()
    assert b.wait("scrollY > 0")  # opened at Chorus 1, below the window's top: a first opening jumps
    b.click("#found-next")
    assert pill(b) == "Axis · part 3 of 3"
    assert b.wait(AT_PART_3), b.js("scrollY")
    b.scroll_settled()  # the step's smooth scroll over, before a test scrolls the page itself: what is left of it would
    return cm, b        # go on moving the page after a test's scrollTo, which then reads a place the page leaves


def come_back(b, how: str, elsewhere=None) -> None:
    """The page loaded again by ``how``: "reload", or "back" (from another page its link opened)."""
    if how == "reload":
        b.leave("location.reload()")
    else:
        b.leave(f"location.href = {json.dumps(elsewhere.as_uri())}")
        assert b.js("location.href").endswith("elsewhere.html")
        b.leave("history.back()")
    assert b.wait("document.documentElement.dataset.ready === '1' && document.getElementById('found-pill') !== null")
    b.js("new Promise((done) => setTimeout(done, 400))")  # the load settled, and anything it would do done
    b.scroll_settled()


def elsewhere_page(tmp_path):
    page = tmp_path / "elsewhere.html"
    page.write_text("<!doctype html><title>Elsewhere</title><p>A Guitar Pro page</p>", encoding="utf-8")
    return page


@in_chromium
@pytest.mark.parametrize("how", ["reload", "back"])
def test_come_back_to_where_the_browser_restores_the_place_the_page_stays_there(tmp_path, how):
    # A reload, or Back into the sheet, keeps the marks and the part the reader was at, and leaves the page where the
    # browser put the reader back: only a first opening, or a page nothing restored, goes to the part.
    html = with_versions(build_viewer(AXIS), WONDERWALL, "sheet.html", EVERY_KIND)
    cm, b = at_part_3(tmp_path, html=html, **{**PHONE, "height": 600})  # short: the place read on to isn't the page's end
    try:
        b.js(READ_ON)  # read on, past Chorus 1, before Chorus 3
        assert b.wait("scrollY > 0")
        b.scroll_settled()
        y = b.js("scrollY")
        assert b.js("history.scrollRestoration") == "auto"  # the browser puts the reader back
        b.send("Page.addScriptToEvaluateOnNewDocument", source=FURTHEST)
        come_back(b, how, elsewhere_page(tmp_path))
        assert found_sections(b) == [0, 1, 3] and pill(b) == "Axis · part 3 of 3"
        assert members(b) == {"parts": "0,1,3", "part": "3", "lens": "Axis"}
        assert b.js("[Math.abs(scrollY - %d) <= 1, window.jumps]" % y) == [True, 0], b.js("scrollY")
        links = b.js("[...document.querySelectorAll('a[href]')].map((a) => a.getAttribute('href'))")
        assert any("#fs=20" in h for h in links), links  # links that carry the text size, and none of these
        assert not [h for h in links if re.search(r"[#&?](parts|part|lens)=", h)], links
        command = b.js("document.getElementById('export-cmd').textContent")
        assert "parts" not in command and "lens" not in command, command
    finally:
        cm.__exit__(None, None, None)


# AXIS in Chinese words (Simplified), so the settings offer Traditional: a script to change to.
WORDS = dict(zip("abcd", "头发后来"))
CHINESE = re.sub(r"\](\w)", lambda m: "]" + WORDS[m[1]], AXIS)


@in_chromium
def test_the_marks_survive_a_transpose_and_a_change_of_script(tmp_path):
    with open_at(tmp_path, CHINESE, "#parts=0,1,3&part=1&lens=Axis") as b:
        b.click("#t-up")  # the sheet drawn again a semitone up
        assert b.wait("location.hash.includes('t=1')")
        transposed = [found_sections(b), tags(b), pill(b), members(b)]
        b.click("#more")
        assert b.wait("!document.getElementById('panel').hidden")
        b.click("#hanzi-t")  # its words drawn again in Traditional characters
        assert b.wait("document.getElementById('sheet').textContent.includes('頭')")
        b.click("#panel [data-close]")
        traditional = [found_sections(b), tags(b), pill(b), members(b)]
    marked = [[0, 1, 3], ["Axis"] * 3, "Axis · part 2 of 3", {"parts": "0,1,3", "part": "1", "lens": "Axis"}]
    assert transposed == marked and traditional == marked, (transposed, traditional)


def test_the_sheets_data_names_its_parts():
    assert song_data(build_viewer(AXIS))["parts"] == ["Verse", "Chorus 1", "Chorus 2", "Chorus 3"]
    keys = list(song_data(build_viewer(AXIS)))
    assert keys[keys.index("shapes") + 1] == "parts"  # right after shapes, as the phone puts it


# --- the pill's room, its keyboard and the scroll's pill ------------------------------------------------------------


# --- a part chip of the Harmony tab beside the sheet, or docked under it ---------------------------------------------
