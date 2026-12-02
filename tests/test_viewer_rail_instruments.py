"""The rail's first tab, the instrument played's own (the instruments plan, docs/superpowers/specs/
2026-12-01-instruments-in-the-rail-design.md §3.4): an instrument whose script registers ``rail`` draws it there in
the guitar's necks' place, named for it; one that registers none keeps the guitar's necks. The tests use the
kazoo (helpers/kazoo.py) and open the viewer in a Chromium of their own (helpers/viewer_pages.py)."""

from __future__ import annotations

import pytest

from helpers.browser import CHROMIUM_MARKS
from helpers.kazoo import kazoo
from helpers.viewer_pages import harmony_tab, viewer as open_viewer, written

from test_viewer_instruments_page import CAPO_2, DESKTOP, SONG, TABS_FIT, choose

pytestmark = CHROMIUM_MARKS

PHONE = {"width": 390, "height": 844, "mobile": True}
PANE = """(() => { const p = document.querySelector('#necks .ov-pane'); return {
  tabs: [...document.querySelectorAll('#necks [role=tab]')].map((t) => t.textContent), tab: p.dataset.tab,
  inst: p.dataset.inst === undefined ? null : p.dataset.inst, necks: p.querySelectorAll('svg.neck').length,
  strings: [...p.querySelectorAll('svg.neck')].map((s) => s.querySelectorAll('.nk-string').length),
  own: p.querySelector('.kz-rail') ? p.querySelector('.kz-rail').textContent : null,
  count: p.childElementCount,
  named: document.getElementById('necks').getAttribute('aria-label'),
  hide: (document.querySelector('#necks .nk-hide') || {getAttribute: () => null}).getAttribute('aria-label') }; })()"""


def test_an_instrument_whose_script_draws_the_rail_has_the_first_tab(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
    assert seen["tabs"] == ["Kazoo", "Harmonica", "Harmony"] and seen["tab"] == "guitar"
    assert seen["inst"] == "kazoo" and seen["own"] == "Kazoo at 2 · 4 chords" and seen["necks"] == 0


def test_a_fretted_pane_carries_no_data_inst(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2), **DESKTOP) as b:
        seen = b.js(PANE)
    assert seen["tabs"][0] == "Guitar" and seen["inst"] is None and seen["necks"] > 0


def test_an_instrument_whose_script_draws_no_rail_keeps_the_guitars_necks(tmp_path, monkeypatch):
    kazoo(monkeypatch, rail=False)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
    assert seen["tabs"] == ["Guitar", "Harmonica", "Harmony"] and seen["inst"] is None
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


def test_switching_instruments_keeps_the_first_tab_shown_and_its_focus(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2), **DESKTOP) as b:
        b.js("document.getElementById('necks-tab-guitar').focus()")
        seen = []
        for name in ("Kazoo", "Guitar", "Kazoo"):
            choose(b, name)
            b.js("document.querySelector('#panel [data-close]').click()")
            seen.append(b.js("[document.querySelector('#necks [role=tab][aria-selected=true]').id, "
                             "document.querySelector('#necks [role=tab][aria-selected=true]').textContent]"))
    assert seen == [["necks-tab-guitar", "Kazoo"], ["necks-tab-guitar", "Guitar"], ["necks-tab-guitar", "Kazoo"]]


def test_the_rail_comes_back_on_the_own_tab(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo&necks=0", **DESKTOP) as b:
        hidden = b.js("document.getElementById('necks').hidden")
        b.click("#necks-toggle")
        assert b.wait("!document.getElementById('necks').hidden")
        seen = b.js(PANE)
    assert hidden and seen["own"] == "Kazoo at 0 · 8 chords" and seen["tab"] == "guitar"


def test_a_rail_hook_that_throws_leaves_an_empty_pane_and_the_other_tabs(tmp_path, monkeypatch):
    kazoo(monkeypatch, throws=True)
    with open_viewer(tmp_path, written(tmp_path, CAPO_2) + "#inst=kazoo", **DESKTOP) as b:
        seen = b.js(PANE)
        b.js("document.querySelector('#necks [role=tab][data-tab=harmonica]').click()")
        assert b.wait("document.querySelector('#necks .ov-pane').dataset.tab === 'harmonica'")
        harps = b.js("document.querySelector('#necks .ov-pane .hw') !== null")
    assert seen["count"] == 0 and len(seen["tabs"]) == 3 and seen["tabs"][0] == "Kazoo" and harps


NAMES = """[document.getElementById('necks').getAttribute('aria-label'),
  (document.querySelector('#necks .nk-hide') || {getAttribute: () => null}).getAttribute('aria-label'),
  document.getElementById('necks-toggle').title, document.getElementById('necks-open').title]"""


def test_the_rail_and_the_sheet_are_named_for_what_they_hold(tmp_path, monkeypatch):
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
    assert own == ["Kazoo and harps", "Hide kazoo and harps", "Kazoo and harps", "Kazoo and harps"]
    assert guitar == ["Chord necks", "Hide necks", "Chord necks", "Necks and harps"]  # as today
    assert phone[0] == "Kazoo and harps" and phone[3] == "Kazoo and harps"


def test_on_a_phone_the_sheet_opens_on_the_own_tab(tmp_path, monkeypatch):
    kazoo(monkeypatch)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **PHONE) as b:
        b.click("#necks-open")
        assert b.wait("document.querySelector('#necks[data-sheet]') !== null")
        seen = b.js(PANE)
        wide = b.js("document.documentElement.scrollWidth")
    assert seen["own"] == "Kazoo at 0 · 8 chords" and wide == 390


def test_on_an_own_tab_harmonys_key_neck_is_the_guitars_six_strings(tmp_path, monkeypatch):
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


@pytest.mark.parametrize(("name", "tab"), [("Flute", "Flute"), ("Recorder", "Recorder"), ("Tin whistle", "Whistle"),
                                         ("Low whistle", "Low wh.")])
def test_the_wind_tabs_fit_at_1200_px(tmp_path, name, tab):
    with open_viewer(tmp_path, written(tmp_path, SONG), width=1200, height=800, mobile=False) as b:
        choose(b, name)
        b.js("document.querySelector('#panel [data-close]').click()")
        assert b.wait("document.querySelector('#necks .inst-panel') !== null")
        found = b.js(TABS_FIT)
        tight = b.js("[...document.querySelectorAll('#necks [role=tab]')].every((t) => t.scrollWidth <= t.clientWidth)")
    assert found == [[tab, True], ["Harmonica", True], ["Harmony", True]] and tight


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
    assert first["tabs"][0] == "Flute" and first["inst"] == "flute"
    assert second["tabs"][0] == "Guitar" and second["necks"] > 0
