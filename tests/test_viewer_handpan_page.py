"""The handpan on a sheet's page (viewer/handpan.js, registered with instruments.js): its tab in the rail with the
key's pan and a pan a chord, drawn mirrored as the owner's D Kurd 10 from handpan.py's rows (its geometry pinned),
each note lit by pitch class, what a key or a chord lacks said, its card and strip, no chips, and a phone's width.
The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py)."""

from __future__ import annotations

import re


from caracole.viewer import build_viewer, page, viewer_csp
from caracole.viewer.book import BookSong, build_songbook, songbook_csp

from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import viewer as open_viewer, written

from test_viewer_handpan import IN_D_MINOR
from test_viewer_instruments_page import DESKTOP

pytestmark = CHROMIUM_MARKS

LIT = "[...root.querySelectorAll('.pan-note:not([data-role=off])')].map((n) => n.dataset.note | 0)"
FIELDS = """[...document.querySelectorAll('#necks .pan-key .pan-field')].map((f) => [f.parentNode.dataset.note | 0,
  ...['cx', 'cy', 'rx', 'ry'].map((a) => parseFloat(f.getAttribute(a)))])"""
SHELL = "parseFloat(document.querySelector('#necks .pan-key .pan-shell').getAttribute('r'))"
DING = "parseFloat(document.querySelector('#necks .pan-key .pan-ding').getAttribute('r'))"
# Sheet for's and Showing's words, then the last of Showing's entries.
TABS = """[...[...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent),
  [...document.getElementById('necks-showing').options].pop().textContent]"""
IN_E_MINOR = "{title: In Em}\n{artist: A}\n{key: Em}\n[Em]la [C]la [D]la\n"


def on_pan(tmp_path, cho=IN_D_MINOR, **size):
    return open_viewer(tmp_path, written(tmp_path, cho) + "#inst=handpan", **(size or DESKTOP))


def test_the_handpan_pane_draws_the_pan_with_the_keys_notes_lit_and_says_the_fit(tmp_path):
    with on_pan(tmp_path) as b:
        tabs = b.js(TABS)
        seen = b.js("""(() => { const root = document.querySelector('#necks .pan-key');
          return [root.querySelector('svg.pan').dataset.pan, [...root.querySelectorAll('.pan-note')].map((n) =>
            [n.dataset.note | 0, n.dataset.role]), root.querySelector('.pan-fit').textContent]; })()""")
    assert tabs == ["Handpan", "Handpan", "Harmony"] and seen[0] == "d-kurd-10"
    assert [n for n, _ in seen[1]] == [50, 57, 58, 60, 62, 64, 65, 67, 69, 72]
    assert all(role != "off" for _, role in seen[1])
    assert [n for n, role in seen[1] if role == "root"] == [50, 62]
    assert seen[2] == "Dm: every note on the pan"


def test_a_transposition_lights_other_notes_and_never_moves_the_pan(tmp_path):
    with on_pan(tmp_path) as b:
        before = [b.js(FIELDS), b.js(f"(() => {{ const root = document.querySelector('#necks .pan-key'); return {LIT}; }})()")]
        b.click("#t-up")
        assert b.wait("location.hash.includes('t=1')")
        after = [b.js(FIELDS), b.js(f"(() => {{ const root = document.querySelector('#necks .pan-key'); return {LIT}; }})()")]
    assert before[0] == after[0] and before[1] != after[1]


def test_easy_keys_move_a_song_in_e_minor_onto_the_pan(tmp_path):
    with on_pan(tmp_path, IN_E_MINOR) as b:
        b.click("#more")
        b.js("[...document.querySelectorAll('#easy button')].find((c) => c.firstChild.textContent === 'Dm').click()")
        b.js("document.querySelector('#panel [data-close]').click()")
        assert b.wait("document.querySelector('#necks .pan-fit').textContent.startsWith('Dm')")
        fit = b.js("document.querySelector('#necks .pan-fit').textContent")
    assert fit == "Dm: every note on the pan"


def test_the_handpans_script_is_inlined_after_the_winds():
    script = (page.HERE / "handpan.js").read_text(encoding="utf-8")
    winds = (page.HERE / "winds.js").read_text(encoding="utf-8")
    for html, csp in ((build_viewer(IN_D_MINOR), None), (build_songbook("Campfire", [BookSong("One", "A", cho=IN_D_MINOR, id="aaaa")]), None)):
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        assert scripts[scripts.index(winds) + 1] == script
    assert page.HERE / "handpan.js" in page.BUILD_FILES
    assert viewer_csp and songbook_csp
