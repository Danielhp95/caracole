"""An instrument's own pane (the instruments plan, docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md
§3.4): an instrument whose script registers ``rail`` draws its pane, under Showing, in the guitar's necks' place, for
the sheet's instrument or another; one that registers none shows the guitar's necks. The tests use the
kazoo (helpers/kazoo.py) and open the viewer in a Chromium of their own (helpers/viewer_pages.py)."""

from __future__ import annotations

import pytest

from helpers.browser import CHROMIUM_MARKS
from helpers.kazoo import kazoo
from helpers.viewer_pages import harmony_tab, sheet_for, show, viewer as open_viewer, written

from test_viewer_instruments_page import CAPO_2, DESKTOP, MENUS_FIT, SONG, choose

pytestmark = CHROMIUM_MARKS

PHONE = {"width": 390, "height": 844, "mobile": True}
PANE = """(() => { const p = document.querySelector('#necks .ov-pane'); return {
  menus: [...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent), tab: p.dataset.tab,
  inst: p.dataset.inst === undefined ? null : p.dataset.inst, necks: p.querySelectorAll('svg.neck').length,
  strings: [...p.querySelectorAll('svg.neck')].map((s) => s.querySelectorAll('.nk-string').length),
  own: p.querySelector('.kz-rail') ? p.querySelector('.kz-rail').textContent : null,
  count: p.childElementCount,
  named: document.getElementById('necks').getAttribute('aria-label'),
  hide: (document.querySelector('#necks .nk-hide') || {getAttribute: () => null}).getAttribute('aria-label') }; })()"""


def test_an_instrument_whose_script_draws_the_rail_draws_its_pane(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
    assert seen["menus"] == ["Kazoo", "Kazoo"] and seen["tab"] == "kazoo"
    assert seen["inst"] == "kazoo" and seen["own"] == "Kazoo at 2 · 4 chords" and seen["necks"] == 0


def test_a_fretted_pane_carries_no_data_inst_and_showing_kazoo_draws_its_own(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2), **DESKTOP) as b:
        seen = b.js(PANE)
        show(b, "kazoo")
        shown = b.js(PANE)
        sheet = b.js("[location.hash, [...document.querySelectorAll('#sheet .c')].map((c) => c.textContent)]")
    assert seen["menus"] == ["Guitar", "Guitar"] and seen["inst"] is None and seen["necks"] > 0
    # the kazoo as it would play the song, the sheet still the guitar's
    assert shown["menus"] == ["Guitar", "Kazoo"] and shown["inst"] == "kazoo" and shown["own"] == "Kazoo at 2 · 4 chords"
    assert sheet == ["", ["Em", "C", "G", "D"]]


def test_an_instrument_whose_script_draws_no_rail_keeps_the_guitars_necks(tmp_path, monkeypatch):
    kazoo(monkeypatch, rail=False)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
    assert seen["menus"] == ["Kazoo", "Kazoo"] and seen["inst"] is None
    assert seen["strings"] and set(seen["strings"]) == {6}


def test_ui_again_draws_the_tab_again_and_keeps_the_focus(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        b.js("document.querySelector('#necks .kz-again').focus()")
        before = b.js("window.kzDrawn")
        b.click("#necks .kz-again")
        assert b.wait(f"window.kzDrawn === {before + 1}")
        focused = b.js("document.activeElement.classList.contains('kz-again')")
        fresh = b.js("document.activeElement.isConnected && document.querySelectorAll('#necks .kz-again').length")
    assert focused and fresh == 1


def test_switching_instruments_shows_each_and_keeps_the_focus_on_sheet_for(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2), **DESKTOP) as b:
        seen = []
        for id in ("kazoo", "guitar", "kazoo"):
            sheet_for(b, id)
            seen.append(b.js("[document.querySelector('#necks .ov-pane').dataset.tab, document.activeElement.id]"))
    assert seen == [["kazoo", "necks-sheet-for"], ["guitar", "necks-sheet-for"], ["kazoo", "necks-sheet-for"]]


def test_the_rail_comes_back_on_the_own_tab(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo&necks=0", **DESKTOP) as b:
        hidden = b.js("document.getElementById('necks').hidden")
        b.click("#necks-toggle")
        assert b.wait("!document.getElementById('necks').hidden")
        seen = b.js(PANE)
    assert hidden and seen["own"] == "Kazoo at 0 · 8 chords" and seen["tab"] == "kazoo"


def test_a_rail_hook_that_throws_leaves_an_empty_pane_and_the_other_panes(tmp_path, monkeypatch):
    kazoo(monkeypatch, throws=True)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
        show(b, "harmonica")
        harps = b.js("document.querySelector('#necks .ov-pane .hw') !== null")
    assert seen["count"] == 0 and seen["menus"] == ["Kazoo", "Kazoo"] and harps


NAMES = """[document.getElementById('necks').getAttribute('aria-label'),
  (document.querySelector('#necks .nk-hide') || {getAttribute: () => null}).getAttribute('aria-label'),
  document.getElementById('necks-toggle').title, document.getElementById('necks-open').title]"""


def test_the_rail_and_the_sheet_are_named_instruments_whatever_they_hold(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    url = written(tmp_path, SONG)
    with open_viewer(tmp_path, url + "#inst=kazoo", **DESKTOP) as b:
        own = b.js(NAMES)
    with open_viewer(tmp_path, url, **DESKTOP) as b:
        guitar = b.js(NAMES)
    with open_viewer(tmp_path, url + "#inst=kazoo", **PHONE) as b:
        b.click("#necks-open")
        assert b.wait("document.querySelector('#necks[data-sheet]') !== null")
        phone = b.js(NAMES)
    assert own == guitar == ["Instruments", "Hide instruments", "Instruments", "Instruments"]  # one name
    assert phone[0] == phone[3] == "Instruments"


def test_on_a_phone_the_sheet_opens_on_the_own_pane(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **PHONE) as b:
        b.click("#necks-open")
        assert b.wait("document.querySelector('#necks[data-sheet]') !== null")
        seen = b.js(PANE)
        wide = b.js("document.documentElement.scrollWidth")
    assert seen["own"] == "Kazoo at 0 · 8 chords" and wide == 390


def test_on_an_own_pane_harmonys_key_neck_is_the_guitars_six_strings(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        harmony_tab(b)
        neck = b.js("""[document.querySelectorAll('#harmony .kn svg .nk-string').length,
          document.querySelector('#harmony .kn svg').getAttribute('aria-label')]""")
        b.js("document.querySelectorAll('#harmony .kn-switch button')[1].click()")  # the pentatonic
        assert b.wait("document.querySelector('#harmony .kn svg').getAttribute('aria-label').includes('pentatonic')")
        pentatonic = b.js("document.querySelector('#harmony .kn svg').getAttribute('aria-label')")
    assert neck == [6, "Em scale, tonic E marked"]
    assert pentatonic == "Em minor pentatonic, tonic E marked"


@pytest.mark.parametrize("name", ["Flute", "Recorder", "Tin whistle", "Low whistle"])
def test_the_winds_menus_fit_at_1200_px(tmp_path, name):
    with open_viewer(tmp_path, written(tmp_path, SONG), width=1200, height=800, mobile=False) as b:
        choose(b, name)
        b.js("document.querySelector('#panel [data-close]').click()")
        assert b.wait("document.querySelector('#necks .inst-panel') !== null")
        found = b.js(MENUS_FIT)
    assert found == [[f"Sheet for: {name} ▾", True], [f"Showing: {name} ▾", True]]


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
