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
from helpers.viewer_pages import (AXIS, HARMONY_TAB, LEAVE_HARMONY, SHOW, address, found_sections, members, pill, tags,
                                  viewer)

from caracole.viewer import build_viewer

PHONE = {"width": 390, "height": 844, "mobile": True}
DESKTOP = {"width": 1280, "height": 800, "mobile": False}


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


def pill_step(b) -> int:
    return int(re.search(r"part (\d+) of", pill(b)).group(1))


def buttons(b) -> dict:
    """The pill's ‹, › and ✕: each one's name, whether it is shown and whether it is inert (aria-disabled)."""
    return b.js("""Object.fromEntries(['found-before', 'found-next', 'found-clear'].map((id) => {
      const x = document.getElementById(id);
      return [id, {said: x.getAttribute('aria-label'), shown: x.checkVisibility(),
        disabled: x.getAttribute('aria-disabled') === 'true'}]; }))""")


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
def test_the_tag_comes_before_the_progressions_name_with_the_numerals_shown(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&lens=Axis&nm=both") as b:
        order = b.js("[...document.querySelectorAll('#sheet > section.sec')[1].querySelector('h2.lbl').children]"
                     ".map((c) => c.className)")
        assert order[:2] == ["found-tag", "prog-of"], order


@in_chromium
def test_the_pill_steps_to_the_next_part_and_the_address_follows(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        b.click("#found-next")
        assert pill(b) == "Axis · part 3 of 3"
        assert buttons(b)["found-next"]["disabled"] is True and buttons(b)["found-before"]["disabled"] is False
        assert address(b) == "parts=0,1,3&part=3&lens=Axis"  # commas as the library's links write them
        assert b.wait("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3]"
                      ".querySelector('h2.lbl').getBoundingClientRect(); return h.top >= 0 && h.top < 80; })()")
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


@in_chromium
def test_places_that_are_no_part_drop_and_none_left_opens_as_today(tmp_path):  # Review Focus 2
    for fragment in ("#parts=99", "#parts=x", "#parts=", "#part=1&lens=Axis"):
        with open_at(tmp_path, AXIS, fragment) as b:
            assert found_sections(b) == [] and pill(b) is None and address(b) == "", fragment
            assert b.js("scrollY") == 0, fragment
    with open_at(tmp_path, AXIS, "#parts=3,2,x,3,-1&part=7&lens=" + "%3Cb%3E" + "A" * 60) as b:
        assert found_sections(b) == [2, 3] and tags(b)[0] == "<b>" + "A" * 37 and pill_step(b) == 1
        assert b.js("document.querySelector('.found-tag b')") is None  # text, never markup
        assert members(b) == {"parts": "2,3", "lens": "<b>" + "A" * 37}


@in_chromium
def test_words_cut_at_forty_code_points_never_halving_a_character(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0&lens=" + "%F0%9F%8E%B8" * 45) as b:
        assert tags(b) == ["🎸" * 40]


# Every scroll of a document, from its first script on: the furthest down it went (window.furthest), and how many times
# its script brought an element into view (window.jumps), which a browser's restoring may undo before a scroll fires.
FURTHEST = """window.furthest = 0;
window.jumps = 0;
addEventListener("scroll", () => { window.furthest = Math.max(window.furthest, scrollY); }, true);
const into = Element.prototype.scrollIntoView;
Element.prototype.scrollIntoView = function (...args) { window.jumps += 1; return into.apply(this, args); };"""
# Part 3's heading (Chorus 3) at the window's top.
AT_PART_3 = ("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3].querySelector('h2.lbl')"
             ".getBoundingClientRect(); return h.top >= 0 && h.top < 80; })()")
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
    cm, b = at_part_3(tmp_path, html=html)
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


@in_chromium
@pytest.mark.parametrize("how", ["reload", "back"])
def test_come_back_to_where_nothing_restores_the_place_the_page_goes_to_the_part(tmp_path, how):
    # Nothing restores the scroll (Firefox's reload of a page served with a sandbox and COOP; a layer's entry, layers.js;
    # "manual" stands in for both): the page goes to the part the pill names, rather than leaving "part 3 of 3" over
    # the song's top.
    cm, b = at_part_3(tmp_path)
    try:
        b.js(READ_ON)
        b.js("history.scrollRestoration = 'manual'")
        come_back(b, how, elsewhere_page(tmp_path))
        assert pill(b) == "Axis · part 3 of 3"
        assert b.wait(AT_PART_3), b.js("scrollY")
    finally:
        cm.__exit__(None, None, None)


@in_chromium
def test_a_reload_at_the_songs_top_goes_to_the_part_but_never_after_the_readers_own_hand(tmp_path):
    # At the song's top after a reload nothing tells a restored top from none: the page goes to the part. A key, a
    # touch, a press or a wheel before the load settles is the reader's, and the page then stays where it is.
    cm, b = at_part_3(tmp_path)
    try:
        b.js("window.scrollTo(0, 0)")
        b.scroll_settled()
        assert b.js("scrollY") == 0
        come_back(b, "reload")
        assert b.wait(AT_PART_3), b.js("scrollY")
        b.js("window.scrollTo(0, 0)")
        b.scroll_settled()
        assert b.js("scrollY") == 0
        b.send("Page.addScriptToEvaluateOnNewDocument", source=FURTHEST + """
document.addEventListener("DOMContentLoaded", () => dispatchEvent(new KeyboardEvent("keydown", { key: "j" })));""")
        come_back(b, "reload")
        assert b.js("[scrollY, window.jumps]") == [0, 0]
    finally:
        cm.__exit__(None, None, None)


@in_chromium
def test_back_from_a_page_a_layers_link_opened_goes_to_the_part_as_nothing_restores_the_place(tmp_path):
    # The settings open (a layer: history.scrollRestoration "manual" from its entry on, layers.js), the reader follows
    # one of their links (a Guitar Pro page), then Back: a WebView that keeps no page in its cache loads the sheet
    # again at the layer's entry, where the browser restores no scroll. The page goes to the part the reader was at.
    elsewhere = elsewhere_page(tmp_path)
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        b.click("#found-next")
        assert pill(b) == "Axis · part 3 of 3"
        b.click("#more")
        assert b.wait("!document.getElementById('panel').hidden && history.scrollRestoration === 'manual'")
        b.leave(f"location.href = {json.dumps(elsewhere.as_uri())}")
        assert b.js("location.href").endswith("elsewhere.html")
        b.leave("history.back()")
        assert b.wait("document.documentElement.dataset.ready === '1' && document.getElementById('found-pill') !== null")
        assert pill(b) == "Axis · part 3 of 3"
        assert b.wait(AT_PART_3), b.js("scrollY")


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


@in_chromium
def test_one_part_has_no_arrows_and_the_pill_hides_while_harmony_shows(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=2&lens=I%E2%80%93IV") as b:
        assert pill(b) == "I–IV · part 1 of 1"
        shown = buttons(b)
        assert not shown["found-before"]["shown"] and not shown["found-next"]["shown"]
        assert shown["found-clear"]["shown"]
        b.js(HARMONY_TAB)
        assert b.wait("document.querySelector('#necks #harmony') !== null"
                      " && document.getElementById('necks').getAnimations().length === 0")
        assert pill(b) is None
        b.js(LEAVE_HARMONY)
        assert b.wait("document.querySelector('#necks #harmony') === null"
                      " && document.getElementById('necks').getAnimations().length === 0")
        assert pill(b) == "I–IV · part 1 of 1"


@in_chromium
def test_with_the_settings_open_the_pill_sits_on_their_top_edge(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&lens=Axis") as b:
        b.click("#more")
        assert b.wait("!document.getElementById('panel').hidden")
        edge = b.js("""(() => { const p = document.getElementById('found-pill').getBoundingClientRect(),
          s = document.getElementById('panel').getBoundingClientRect(); return [p.bottom, s.top]; })()""")
        assert edge[0] <= edge[1], edge


@in_chromium
def test_on_a_wide_screen_the_pill_is_over_the_sheets_column_at_the_windows_foot(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&lens=Axis", **DESKTOP) as b:
        box = b.js("""(() => { const p = document.getElementById('found-pill').getBoundingClientRect(),
          c = document.querySelector('.page').getBoundingClientRect();
          return {left: p.left, right: p.right, bottom: p.bottom, cl: c.left, cr: c.right, h: innerHeight}; })()""")
        assert box["left"] >= box["cl"] - 1 and box["right"] <= box["cr"] + 1, box
        assert box["h"] - 40 <= box["bottom"] <= box["h"], box


@pytest.mark.parametrize("width", [1200, 1205, 1210])
@in_chromium
def test_from_1200_px_with_the_rail_beside_the_pill_sits_in_the_songs_column_and_its_last_line_clear(tmp_path, width):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=3&lens=Axis", width=width, height=800, mobile=False) as b:
        b.js("window.scrollTo(0, 1e7)")
        box = b.js("""(() => { const p = document.getElementById('found-pill').getBoundingClientRect(),
          c = document.querySelector('.page').getBoundingClientRect();
          return {left: p.left, right: p.right, bottom: p.bottom, cl: c.left, cr: c.right, h: innerHeight}; })()""")
        seen = b.js(ROOM)
    assert box["left"] >= box["cl"] - 1 and box["right"] <= box["cr"] + 1, box  # within the song's column
    assert box["h"] - 40 <= box["bottom"] <= box["h"], box  # at the window's foot
    assert seen["lastBottom"] <= seen["pillTop"], seen  # the song's last line clear of it


@in_chromium
def test_a_sheet_opened_with_no_marks_has_no_pill(tmp_path):
    with open_at(tmp_path, AXIS, "") as b:
        assert pill(b) is None and found_sections(b) == [] and address(b) == ""


def test_the_sheets_data_names_its_parts():
    assert song_data(build_viewer(AXIS))["parts"] == ["Verse", "Chorus 1", "Chorus 2", "Chorus 3"]
    keys = list(song_data(build_viewer(AXIS)))
    assert keys[keys.index("shapes") + 1] == "parts"  # right after shapes, as the phone puts it


# --- the pill's room, its keyboard and the scroll's pill ------------------------------------------------------------

ROOM = """(() => { const p = document.getElementById('found-pill'), page = document.querySelector('.page');
  const lines = [...document.querySelectorAll('#sheet p.l')], last = lines[lines.length - 1];
  return {pillTop: p && p.checkVisibility() ? p.getBoundingClientRect().top : null,
    lastBottom: last.getBoundingClientRect().bottom,
    room: parseFloat(getComputedStyle(page).paddingBottom), h: innerHeight}; })()"""


@in_chromium
def test_the_page_keeps_room_for_the_pill_at_its_foot_and_lets_it_go_when_cleared(tmp_path):
    for size in (PHONE, DESKTOP):
        with open_at(tmp_path, AXIS, "", **size) as b:
            bare = b.js(ROOM)["room"]
        with open_at(tmp_path, AXIS, "#parts=0,1,3&part=3&lens=Axis", **size) as b:
            b.js("window.scrollTo(0, 1e7)")
            seen = b.js(ROOM)
            assert seen["lastBottom"] <= seen["pillTop"], (size, seen)  # the song's last line clear of the pill
            # The song's room ends above the pill: what layout() lays the song out in leaves it free.
            assert seen["h"] - seen["room"] <= seen["pillTop"], (size, seen)
            b.click("#found-clear")
            assert b.js(ROOM)["room"] == bare, size  # the room goes with the marks


@in_chromium
def test_at_its_end_a_step_is_inert_and_the_focus_stays_and_the_words_are_said(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        assert b.js("document.querySelector('#found-pill .found-words').getAttribute('aria-live')") == "polite"
        b.js("document.getElementById('found-next').focus()")
        b.js("document.getElementById('found-next').click()")
        assert pill(b) == "Axis · part 3 of 3"
        state = b.js("""(() => { const n = document.getElementById('found-next');
          return {aria: n.getAttribute('aria-disabled'), disabled: n.disabled, said: n.getAttribute('aria-label'),
            focus: document.activeElement.id}; })()""")
        assert state == {"aria": "true", "disabled": False, "said": "The next part", "focus": "found-next"}, state
        b.js("document.getElementById('found-next').click()")  # at its end: nothing
        assert pill(b) == "Axis · part 3 of 3" and members(b)["part"] == "3"
        assert b.js("document.getElementById('found-before').getAttribute('aria-disabled')") == "false"


@in_chromium
def test_clearing_the_marks_from_the_keyboard_leaves_the_focus_on_the_part_it_was_at(tmp_path):
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis") as b:
        b.js("document.getElementById('found-clear').focus(); document.getElementById('found-clear').click()")
        assert pill(b) is None
        at = b.js("""(() => { const a = document.activeElement;
          return a === document.body ? 'body' : a.closest('section.sec') ?
            [...document.querySelectorAll('#sheet > section.sec')].indexOf(a.closest('section.sec')) : a.id; })()""")
        assert at == 1, at


@in_chromium
def test_the_scrolls_pill_hides_the_parts_pill_on_a_phone_and_on_a_wide_screen_both_show(tmp_path):
    shown = "document.getElementById('pill').checkVisibility()"
    with open_at(tmp_path, AXIS, "#parts=0,1,3&lens=Axis") as b:
        b.click("#scroll")
        assert b.wait(shown)
        assert pill(b) is None
        b.click("#pill-end")
        assert b.wait("!" + shown)
        assert pill(b) == "Axis · part 1 of 3"
    with open_at(tmp_path, AXIS, "#parts=0,1,3&lens=Axis", **DESKTOP) as b:
        b.click("#scroll")
        assert b.wait(shown)
        assert pill(b) == "Axis · part 1 of 3"
        boxes = b.js("""[document.getElementById('pill'), document.getElementById('found-pill')]
          .map((p) => { const r = p.getBoundingClientRect(); return [r.top, r.bottom]; })""")
        assert boxes[0][1] <= boxes[1][0] or boxes[1][1] <= boxes[0][0], boxes  # never over one another
        seen = b.js(ROOM)
        assert seen["h"] - seen["room"] <= seen["pillTop"], seen  # the foot's room is the parts pill's


# --- a part chip of the Harmony tab beside the sheet, or docked under it ---------------------------------------------

PRESS = "[...document.querySelectorAll('#harmony .part')].find((c) => c.textContent === %r).click()"
SETTLED = "document.getElementById('necks').getAnimations().length === 0"


@in_chromium
def test_from_1200_px_a_chip_in_the_rail_marks_its_parts_and_the_pill_waits_for_the_rail_to_leave_harmony(tmp_path):
    # The rail beside the sheet: no pane docked at the foot (no data-dock); the spec's pill hides while Harmony shows.
    with open_at(tmp_path, AXIS, "", **DESKTOP) as b:
        b.js(HARMONY_TAB)
        assert b.wait(f"document.querySelector('#necks #harmony') !== null && {SETTLED}")
        b.js(PRESS % "Chorus 3")
        assert found_sections(b) == [1, 3] and pill(b) is None
        assert b.js("document.documentElement.dataset.dock || null") is None
        assert b.wait("(() => { const h = document.querySelectorAll('#sheet > section.sec')[3].querySelector('h2.lbl')"
                      ".getBoundingClientRect(); return h.top >= 0 && h.top < 120; })()")
        b.js("(" + SHOW + ")('guitar')")  # the rail on another pane: the pill over the song's column, at the foot
        assert b.wait(f"document.querySelector('#necks #harmony') === null && {SETTLED}")
        assert pill(b) == "Axis · part 2 of 2"
        box = b.js("""(() => { const p = document.getElementById('found-pill').getBoundingClientRect(),
          c = document.querySelector('.page').getBoundingClientRect(), r = document.getElementById('necks').getBoundingClientRect();
          return {left: p.left, right: p.right, bottom: p.bottom, cl: c.left, cr: c.right, rail: r.right, h: innerHeight}; })()""")
        assert box["left"] >= max(box["cl"] - 1, box["rail"]) and box["right"] <= box["cr"] + 1, box
        assert box["h"] - 40 <= box["bottom"] <= box["h"], box
        b.js("window.scrollTo(0, 1e7)")
        seen = b.js(ROOM)
        assert seen["lastBottom"] <= seen["pillTop"] and seen["h"] - seen["room"] <= seen["pillTop"], seen


@in_chromium
def test_under_1200_px_a_chip_in_the_docked_pane_then_another_pane_puts_the_pill_on_its_top_edge(tmp_path):
    # From 900 to 1199 px the Instruments sheet docks at the foot (html[data-dock]): the pill rides its top edge, and
    # the page's foot keeps the pane's room and the pill's.
    with open_at(tmp_path, AXIS, "", width=1000, height=800, mobile=False) as b:
        b.js(HARMONY_TAB)
        assert b.wait(f"document.querySelector('#necks #harmony') !== null && {SETTLED}")
        b.js(PRESS % "Chorus 1")
        assert found_sections(b) == [1, 3] and pill(b) is None
        b.js("(" + SHOW + ")('guitar')")
        assert b.wait(f"document.querySelector('#necks #harmony') === null && {SETTLED}")
        assert b.js("document.documentElement.dataset.dock") == "necks"
        assert pill(b) == "Axis · part 1 of 2"
        seen = b.js("""(() => { const p = document.getElementById('found-pill').getBoundingClientRect(),
          n = document.getElementById('necks').getBoundingClientRect(), cs = getComputedStyle(document.documentElement);
          return {pill: p.bottom, pane: n.top, room: parseFloat(getComputedStyle(document.querySelector('.page')).paddingBottom),
            dock: parseFloat(cs.getPropertyValue('--dock')), want: parseFloat(cs.getPropertyValue('--pill'))}; })()""")
        assert seen["pill"] <= seen["pane"], seen
        assert seen["room"] >= seen["dock"] + seen["want"], seen
        b.js("window.scrollTo(0, 1e7)")
        room = b.js(ROOM)
        assert room["lastBottom"] <= room["pillTop"], room



@in_chromium
@pytest.mark.parametrize("size", ["phone", "desktop"])
def test_a_keyboard_meets_the_parts_pill_before_the_song(tmp_path, size):
    # The pill is fixed on the screen, so its place in the document moves nothing there: it comes right before the song
    # (after the toolbar where the bar is one, from 1200 px), so a keyboard reader meets ‹ before the sheet's own
    # stops, not after the whole sheet, the settings and the credit's links.
    with open_at(tmp_path, AXIS, "#parts=0,1,3&part=1&lens=Axis", **(PHONE if size == "phone" else DESKTOP)) as b:
        order = b.js("""(() => { const p = document.getElementById('found-pill'), s = document.getElementById('sheet'),
          bar = document.getElementById('bar');
          return { beforeSheet: Boolean(p.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING),
                   afterBar: Boolean(bar.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING) }; })()""")
        assert order["beforeSheet"], order
        if size == "desktop":
            assert order["afterBar"], order  # the toolbar first, then the pill, then the song
        b.js("document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0)")
        stops = []
        for _ in range(80):
            b.press("Tab")
            at = b.js("(() => { const a = document.activeElement; return a.id || a.tagName + '.' + a.className; })()")
            stops.append(at)
            if at == "found-before" or b.js("document.getElementById('sheet').contains(document.activeElement)"):
                break
        assert stops[-1] == "found-before", stops
        assert b.js("document.getElementById('found-pill').querySelector('.found-words').getAttribute('aria-live')") \
            == "polite"
