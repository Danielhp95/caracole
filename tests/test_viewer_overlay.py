"""The overlay (overlay.js): from 1200 px, the rail on the left, headed by two menus, Sheet for (the instrument the
sheet is drawn for) and Showing (the pane open: every instrument, then Harmony), on a chord sheet (viewer.js) and a
songbook's song. A neck's pane is the rail of necks (test_viewer_necks.py's tests); Harmony,
the key's neck and each section's progression (test_viewer_harmony_tab.py's); Harmonica, the circle
of fifths that picks the harp, the key on that harp, each chord's holes on it, and the slim bar once the circle has
scrolled out of the rail. A harmonica tab's page has it too (test_viewer_harptab_browser.py); narrower, the phone's
sheet holds it (test_viewer_overlay_sheet.py)."""

from __future__ import annotations

import json
import re

from caracole.viewer import build_viewer

from helpers.browser import in_chromium
from helpers.viewer_pages import CHOSEN, show, viewer as open_viewer, written

SHAPES = ["Am", "E7", "G", "D", "F", "C", "Dm", "E"]
SOUNDS = ["Bm", "F#7", "A", "E", "G", "D", "Em", "F#"]  # the capo on 2
SONG = ("{title: Synthetic Song}\n{artist: Placeholder Band}\n{key: Am}\n{capo: 2}\n{comment: Verse}\n"
        "[Am]Made up [E7]words to [G]sing a[D]long\n[F]more made [C]up words [Dm]here and [E]there\n")
IN_C = "{title: In C}\n{artist: Placeholder Band}\n{key: C}\n{comment: Verse}\n[C]Made up [G]words to [Am]sing a[F]long\n"
DESKTOP = {"width": 1400, "height": 1000, "mobile": False}

# What the overlay shows: its tabs, the tab shown, and on Harmonica, the circle, the harp beside it, the key card,
# each chord's card and the slim bar.
OVERLAY = """(() => {
  const rail = document.getElementById('necks'), q = (s) => rail.querySelector(s), all = (s) => [...rail.querySelectorAll(s)];
  const text = (s) => (q(s) ? q(s).textContent : null);
  const notes = (card, row) => [...card.querySelectorAll('.hx[data-row="' + row + '"]')].map((g) => [g.dataset.note, g.dataset.role]);
  const slim = q('.ov-slim'), head = q('.nk-head');
  return {
    shown: !rail.hidden,
    tabs: all('[role=tab]').map((t) => [t.textContent, t.getAttribute('aria-selected')]),  // none: two menus
    menus: """ + CHOSEN + """,
    pane: q('.ov-pane') && q('.ov-pane').dataset.tab,
    necks: all('.nk-name').map((n) => n.textContent),
    centre: text('.hw-key'),
    chosen: all('.hw-harp[aria-checked=true]').map((g) => g.getAttribute('aria-label')),
    shaded: all('.hw-harp.good .hw-kn').map((t) => t.textContent),
    ordinals: all('.hw-ord').map((t) => t.textContent),
    ring: all('.hw-harp .hw-kn').map((t) => t.textContent),
    name: text('.hw-name'), position: text('.hw-pos'), tag: text('.hw-tag'), plays: text('.hw-plays'),
    hint: text('.hw-hint'), none: text('.hw-none'),
    card: text('.hk-name'), chips: all('.hk-switch .chip').map((c) => [c.textContent, c.getAttribute('aria-pressed')]),
    blow: q('.hk') ? notes(q('.hk'), 'blow') : [], draw: q('.hk') ? notes(q('.hk'), 'draw') : [],
    bends: q('.hk') ? notes(q('.hk'), 'bend') : [],
    legend: text('.hk-legend'), outside: text('.hk-out'),
    chords: all('.hc').map((c) => ({name: c.querySelector('.hc-name').firstChild.textContent,
      shape: c.querySelector('.hc-name small') ? c.querySelector('.hc-name small').textContent : '',
      run: c.querySelector('.hc-run').textContent, blow: notes(c, 'blow'), draw: notes(c, 'draw')})),
    slim: slim ? {on: slim.classList.contains('on'), text: slim.querySelector('.ov-harp').textContent,
      below: Math.round(slim.getBoundingClientRect().top - head.getBoundingClientRect().bottom)} : null,
    top: rail.scrollTop, focus: document.activeElement && (document.activeElement.getAttribute('aria-label')
      || document.activeElement.textContent),
  };
})()"""


# The slim bar slid all the way in, under the head (its slide takes a moment).
SLID_IN = """Math.abs(document.querySelector('#necks .ov-slim').getBoundingClientRect().top
  - document.querySelector('#necks .nk-head').getBoundingClientRect().bottom) < 1"""


def seen(b) -> dict:
    return b.js(OVERLAY)


def harmonica(b) -> None:
    show(b, "harmonica")


def harp(b, name: str) -> None:
    """The harp ``name`` ("D") tapped on the circle."""
    b.click(f"#necks .hw-harp[aria-label^='{name} harp,']")
    assert b.wait(f"document.querySelector('#necks .hw-name').textContent === '{name} harp'")


# --- the two menus ------------------------------------------------------------------------------------------------

SHEET = """({chords: [...document.querySelectorAll('#sheet .c')].map((c) => c.textContent),
  facts: document.getElementById('facts').textContent,
  kept: (() => { try { return localStorage.getItem('caracole-viewer-instrument'); } catch (e) { return 'none'; } })(),
  hash: location.hash})"""


@in_chromium
def test_showing_another_instrument_never_changes_the_sheet(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        before = b.js(SHEET)
        show(b, "ukulele")
        uke = seen(b)
        strings = b.js("[...document.querySelectorAll('#necks .nk svg.neck')].map((n) => n.querySelectorAll('.nk-string').length)")
        during = b.js(SHEET)
        show(b, "piano")
        piano = seen(b)
        after = b.js(SHEET)
    assert before == during == after and before["kept"] is None and "inst=" not in before["hash"]
    assert uke["menus"] == [["Sheet for", "Guitar"], ["Showing", "Ukulele"]] and uke["pane"] == "ukulele"
    assert strings and set(strings) == {4}
    assert piano["menus"] == [["Sheet for", "Guitar"], ["Showing", "Piano"]] and piano["pane"] == "piano"


@in_chromium
def test_the_arrows_go_from_one_instrument_to_the_next_and_the_focus_with_them(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        show(b, "guitar")
        seen_at = []
        for key in ("ArrowRight", "ArrowLeft", "ArrowLeft"):  # past the first, the last: Harmony
            b.press(key)
            seen_at.append(b.js("[document.querySelector('#necks .ov-pane').dataset.tab, document.activeElement.dataset.id,"
                                " document.querySelectorAll('#necks-showing [tabindex=\"0\"]').length]"))
    assert seen_at == [["ukulele", "ukulele", 1], ["guitar", "guitar", 1], ["harmony", "harmony", 1]]


# --- the circle, and the harp chosen --------------------------------------------------------------------------


@in_chromium
def test_the_harmonica_tab_starts_on_the_first_harp_for_the_song_as_it_sounds(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, SONG), **DESKTOP) as b:
        harmonica(b)
        now = seen(b)
    # The 12 harps round Bm, the 1st (B) at the top, a fifth down at each step (counted ↺)
    assert now["centre"] == "Bm" and now["ring"] == ["B", "E", "A", "D", "G", "C", "F", "Bb", "Eb", "Ab", "Db", "F#"]
    # harp.py's choices for B minor and these chords: the A harp (3rd), then the D (4th) and the G (5th)
    assert now["chosen"] == ["A harp, 3rd position, dorian"] and sorted(now["shaded"]) == ["D", "G"]
    assert sorted(now["ordinals"]) == ["3rd", "4th", "5th"]
    assert (now["name"], now["position"], now["tag"]) == ("A harp", "3rd position, dorian", None)
    assert now["plays"] == "Plays Bm, A and E."
    assert now["hint"] == "Tap a harp. Shaded: harps that play the song's chords."
    assert now["card"] == "Bm on an A harp3rd position, dorian"
    assert now["chips"] == [["Scale", "true"], ["Minor pentatonic", "false"], ["Blues", "false"]]
    assert now["outside"] == "Outside B minor: G#."
    assert [c["name"] for c in now["chords"]] == SOUNDS
    assert [c["shape"] for c in now["chords"]] == [s + " shape" for s in SHAPES]
    assert now["chords"][0]["run"] == "draw 4–6" and now["chords"][2]["run"] == "blow 1–3"


@in_chromium
def test_a_transposition_moves_every_harp_and_a_capo_none(tmp_path):
    url = written(tmp_path, SONG)
    with open_viewer(tmp_path, url, **DESKTOP) as b:
        harmonica(b)
        harp(b, "D")
        b.click("#t-up")
        b.click("#t-up")
        assert b.wait("document.querySelector('#necks .hw-key').textContent === 'C#m'")
        up = seen(b)
    with open_viewer(tmp_path, url + "#capo=0", **DESKTOP) as b:  # Bm shapes, no capo: the song sounds the same
        harmonica(b)
        capo = seen(b)
    # The harp chosen goes with the song: D is the 4th position in B minor, E in C# minor
    assert up["name"] == "E harp" and up["position"] == "4th position, aeolian"
    assert up["plays"] == "Plays B, E and F#m; F# as F#m." and up["chords"][0]["name"] == "C#m"
    assert up["chords"][0]["shape"] == "Bm shape"  # +2 on Am shapes: Bm shapes, capo 2
    assert capo["centre"] == "Bm" and capo["name"] == "A harp" and capo["chords"][0]["name"] == "Bm"
    assert capo["chords"][0]["shape"] == ""  # Bm shapes sound Bm: no other shape to name


# --- the harp's rows: draw above the comb, blow below, as the owner holds a harp -----------------------------------

# Each harp diagram the overlay draws: the middle (on the screen) of each note of its draw row and of its blow row, of
# its comb of hole numbers and of its row labels; each bent note's breath, hole, depth and middle; the run's band.
ROWS = """(() => [...document.querySelectorAll('#necks svg.harp')].map((svg) => {
  const mid = (el) => { const r = el.getBoundingClientRect(); return (r.top + r.bottom) / 2; };
  const label = (word) => { const t = [...svg.querySelectorAll('.hx-lab')].find((l) => l.textContent === word);
    return t ? mid(t) : null; };
  const run = svg.querySelector('.hx-run');
  return {draw: [...svg.querySelectorAll('.hx[data-row=draw]')].map(mid),
    blow: [...svg.querySelectorAll('.hx[data-row=blow]')].map(mid), comb: mid(svg.querySelector('.hx-comb')),
    labels: [label('draw'), label('blow')],
    bends: [...svg.querySelectorAll('.hx[data-row=bend]')].map((g) => [g.classList.contains('draw') ? 'draw' : 'blow',
      Number(g.dataset.hole), Number(g.dataset.depth), mid(g)]),
    run: run && [run.classList.contains('draw') ? 'draw' : 'blow', mid(run)]};
}))()"""


# --- the slim bar -----------------------------------------------------------------------------------------------


# --- the rail's look --------------------------------------------------------------------------------------------


# --- a songbook's song, and a sheet with a harmonica tab --------------------------------------------------------


def song_data(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))


def test_the_harps_a_songs_tabs_play_on_are_its_overlays_by_the_key_it_sounds_in():
    tabs = [{"name": "harmonica-1.txt", "href": "harmonica-1.txt", "page": "harmonica-1.html", "harp": 2},
            {"name": "harmonica-2.txt", "href": "harmonica-2.txt", "page": "harmonica-2.html"}]
    data = song_data(build_viewer(SONG, key="Am", key_source="tab", harmonica=tabs))
    assert data["harpTabs"] == [3]  # a D harp, three above B, the key Am shapes sound in with the capo on 2
    assert [t for t in data["harmonicaTabs"] if "harp" in t] == []  # the links' list keeps its own fields
    assert "harpTabs" not in song_data(build_viewer(SONG, key="Am", key_source="tab", harmonica=tabs[1:]))
