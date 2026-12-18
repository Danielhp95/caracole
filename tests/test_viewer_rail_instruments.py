"""An instrument's own pane (the instruments plan, docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md
§3.4): an instrument whose script registers ``rail`` draws its pane, under Showing, in the guitar's necks' place, for
the sheet's instrument or another; one that registers none shows the guitar's necks. The tests use the
kazoo (helpers/kazoo.py) and open the viewer in a Chromium of their own (helpers/viewer_pages.py)."""

from __future__ import annotations


from helpers.browser import CHROMIUM_MARKS
from helpers.kazoo import kazoo
from helpers.viewer_pages import sheet_for, show, viewer as open_viewer, written

from test_viewer_instruments_page import CAPO_2, DESKTOP, SONG

pytestmark = CHROMIUM_MARKS

PANE = """(() => { const p = document.querySelector('#necks .ov-pane'); return {
  menus: [...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent), tab: p.dataset.tab,
  inst: p.dataset.inst === undefined ? null : p.dataset.inst, necks: p.querySelectorAll('svg.neck').length,
  strings: [...p.querySelectorAll('svg.neck')].map((s) => s.querySelectorAll('.nk-string').length),
  own: p.querySelector('.kz-rail') ? p.querySelector('.kz-rail').textContent : null,
  count: p.childElementCount,
  named: document.getElementById('necks').getAttribute('aria-label'),
  hide: (document.querySelector('#necks .nk-hide') || {getAttribute: () => null}).getAttribute('aria-label') }; })()"""


def test_switching_instruments_shows_each_and_keeps_the_focus_on_sheet_for(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2), **DESKTOP) as b:
        seen = []
        for id in ("kazoo", "guitar", "kazoo"):
            sheet_for(b, id)
            seen.append(b.js("[document.querySelector('#necks .ov-pane').dataset.tab, document.activeElement.id]"))
    assert seen == [["kazoo", "necks-sheet-for"], ["guitar", "necks-sheet-for"], ["kazoo", "necks-sheet-for"]]


def test_a_rail_hook_that_throws_leaves_an_empty_pane_and_the_other_panes(tmp_path, monkeypatch):
    kazoo(monkeypatch, throws=True)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
        show(b, "harmonica")
        harps = b.js("document.querySelector('#necks .ov-pane .hw') !== null")
    assert seen["count"] == 0 and seen["menus"] == ["Kazoo", "Kazoo"] and harps


def test_a_songbook_goes_from_a_song_on_the_flute_to_the_guitars_necks(tmp_path):
    from caracole.viewer.book import BookSong, build_songbook

    from test_viewer_necks import to_song

    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa", start="inst=flute"),
             BookSong("Two", "Synthetic", cho=CAPO_2, id="bbbb")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(build_songbook("Campfire", songs), encoding="utf-8")
    with open_viewer(tmp_path, path.as_uri() + "#song-1", **DESKTOP) as b:
        first = b.js(PANE)
        to_song(b, 2)
        second = b.js(PANE)
    assert first["menus"][0] == "Flute" and first["inst"] == "flute"
    assert second["menus"][0] == "Guitar" and second["necks"] > 0
