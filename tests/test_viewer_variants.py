"""An instrument's variant (the instruments plan, docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md
§3.6): the one way an instrument that comes in several (a whistle's keys) is played in one of them, chosen in its
tab, kept for every page by instrument (localStorage ``caracole-viewer-variant``) and in the address (``var=``) while
it is not the default, carried to the song's other pages, a songbook's next song and Export PDF; an id the
instrument lacks is its default. The tests play the kazoo (helpers/kazoo.py), "in A" or "in B", B the default.
"""

from __future__ import annotations

from contextlib import nullcontext

import pytest

from caracole.viewer import build_viewer, viewer_csp
from caracole.viewer.book import BookSong, build_songbook, songbook_csp

from helpers.browser import CHROMIUM_MARKS
from helpers.kazoo import kazoo
from helpers.viewer_pages import viewer as open_viewer, written

from test_viewer_instruments_page import DESKTOP, IN_E, SONG, THREE, choose
from test_viewer_necks import STORAGE, follow, reload, reopen, served, to_song

pytestmark = CHROMIUM_MARKS

VAR = "document.querySelector('#necks .kz-var').textContent"
KEPT = "localStorage.getItem('caracole-viewer-variant')"
HASH = "location.hash"


def pick(b, variant: str) -> None:
    """The kazoo's variant ``variant`` chosen in its tab, by a hand."""
    b.click(f"#necks [data-var={variant}]")
    assert b.wait(f"document.querySelector('#necks [data-var={variant}]').getAttribute('aria-pressed') === 'true'")


def closed(b) -> None:
    """The settings closed, as after a choice there."""
    b.js("(() => { const x = document.querySelector('#panel [data-close]'); if (!document.getElementById('panel').hidden) x.click(); })()")


def test_the_default_variant_is_played_and_the_address_names_none(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **DESKTOP) as b:
        seen = [b.js(VAR), b.js(HASH)]
    assert seen == ["in B", "#inst=kazoo"]


def test_a_variant_chosen_is_kept_for_every_page_and_in_the_address(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    other = written(tmp_path, IN_E, name="Other")
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **DESKTOP) as b:
        pick(b, "a")
        seen = [b.js(VAR), b.js(HASH), b.js(KEPT), b.js("document.activeElement.dataset.var")]
        reopen(b, other + "#inst=kazoo")
        there = [b.js(VAR), b.js(HASH)]
    assert seen == ["in A", "#inst=kazoo&var=a", '{"kazoo":"a"}', "a"]
    assert there[0] == "in A" and "var=a" in there[1]


def test_on_a_reload_the_browsers_variant_wins_over_the_address(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo&var=a", **DESKTOP) as b:
        named = b.js(VAR)
        pick(b, "b")
        b.js("history.replaceState(history.state, '', '#inst=kazoo&var=a')")
        reload(b)
        again = b.js(VAR)
    assert named == "in A" and again == "in B"


def test_an_unknown_variant_in_the_address_or_the_browser_is_the_default(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo&var=zz", **DESKTOP) as b:
        named = [b.js(VAR), b.js(HASH)]
        b.js("localStorage.setItem('caracole-viewer-variant', '{\"kazoo\":\"zz\"}')")
        reload(b)
        kept = [b.js(VAR), b.js(HASH)]
    assert named[0] == "in B" and "var" not in named[1]
    assert kept[0] == "in B" and "var" not in kept[1]


def test_a_variant_belongs_to_its_instrument(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    url = written(tmp_path, SONG)
    with open_viewer(tmp_path, url, **DESKTOP) as b:
        b.js("localStorage.setItem('caracole-viewer-variant', '{\"kazoo\":\"a\"}')")
        reopen(b, url + "#var=a")
        guitar = b.js(HASH)
        choose(b, "Kazoo")
        closed(b)
        kazooed = [b.js(VAR), b.js(HASH)]
    assert "var" not in guitar
    assert kazooed[0] == "in A" and "var=a" in kazooed[1]


def test_served_in_its_sandbox_the_address_keeps_the_variant(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    sheet = "/Artist/Title/sheet.html"
    with served({sheet: (build_viewer(SONG), viewer_csp)}) as site, \
            open_viewer(tmp_path, site + sheet + "#inst=kazoo", **DESKTOP) as b:
        sandboxed = b.js(STORAGE)
        pick(b, "a")
        reload(b)
        seen = [b.js(VAR), b.js(HASH)]
    assert sandboxed is False and seen == ["in A", "#inst=kazoo&var=a"]


def test_reset_everything_keeps_the_players_variant(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **DESKTOP) as b:
        pick(b, "a")
        b.click("#more")
        assert b.wait("!document.getElementById('panel').hidden")
        b.js("document.getElementById('reset-all').click()")
        seen = [b.js(VAR), b.js(HASH)]
    assert seen[0] == "in A" and "var=a" in seen[1]


EASY = """[[...document.querySelectorAll('#easy button')].map((c) => c.firstChild.textContent),
  document.getElementById('easy-hint').textContent]"""


def test_easy_keys_are_counted_from_the_variants_lowest_note(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **DESKTOP) as b:
        b.click("#more")
        in_b = b.js(EASY)
        closed(b)
        pick(b, "a")
        b.click("#more")
        in_a = b.js(EASY)
    assert sorted(in_b[0]) == ["B", "E"]
    assert sorted(in_a[0]) == ["A", "D"]
    assert in_a[1] == "Keys that sit well on the kazoo in A. Each transposes the song there."


def test_export_pdfs_title_names_the_variant(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    with open_viewer(tmp_path, written(tmp_path, SONG) + "#inst=kazoo", **DESKTOP) as b:
        pick(b, "a")
        titles = b.js("[...document.querySelectorAll('#export, #export-fold')].map((e) => e.title)")
    assert titles and all(t.endswith(", Kazoo in A") for t in titles), titles


def test_a_link_to_another_page_of_the_song_and_the_export_take_the_variant_on(tmp_path, monkeypatch):
    from helpers.version_pages import KINDS, WONDERWALL, folder

    kazoo(monkeypatch, variants=True)
    pages = folder(tmp_path, WONDERWALL, kinds=KINDS)
    with open_viewer(tmp_path, pages["sheet.html"].as_uri() + "#inst=kazoo", **DESKTOP) as b:
        pick(b, "a")
        cmd = b.js("document.getElementById('export-cmd').textContent")
        b.click("#ver-now")
        assert b.wait("!document.querySelector('#version-list').hidden")
        href = b.js("document.querySelector('#version-list a[href^=\"version-39144.html\"]').getAttribute('href')")
    assert "inst=kazoo&var=a" in cmd
    assert href.endswith("inst=kazoo&var=a")


def _three(tmp_path, start: str | None):
    songs = [BookSong("One", "Synthetic", cho=SONG, id="aaaa"),
             BookSong("Two", "Synthetic", cho=IN_E, id="bbbb", start=start),
             BookSong("Three", "Synthetic", cho=THREE, id="cccc")]
    html = build_songbook("Campfire", songs)
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(html, encoding="utf-8")
    return html, path


@pytest.mark.parametrize("where", ["file", "served"])
def test_a_songbook_song_on_its_own_variant_opens_on_it_and_the_next_on_the_players(tmp_path, monkeypatch, where):
    kazoo(monkeypatch, variants=True)
    html, path = _three(tmp_path, "t=0&inst=kazoo&var=b")
    with served({"/_songbooks/Campfire/songbook.html": (html, songbook_csp)}) if where == "served" \
            else nullcontext() as site:
        page = site + "/_songbooks/Campfire/songbook.html" if site else path.as_uri()
        with open_viewer(tmp_path, page + "#song-1", **DESKTOP) as b:
            choose(b, "Kazoo")
            closed(b)
            pick(b, "a")  # the player's
            to_song(b, 2)  # its own: in B
            two = [b.js(VAR), b.js(HASH)]
            reload(b)
            again = [b.js(VAR), b.js(HASH)]
            to_song(b, 3)
            three = [b.js(VAR), b.js(HASH)]
            to_song(b, 1)
            one = b.js(VAR)
    for seen in (two, again):
        assert seen[0] == "in B" and all(p in seen[1] for p in ("var=b", "player=kazoo", "pvar=a")), seen
    assert three[0] == "in A" and "var=a" in three[1], three
    assert "player" not in three[1] and "pvar" not in three[1], three
    assert one == "in A"


def test_a_served_songbook_carries_the_variant_from_song_to_song(tmp_path, monkeypatch):
    kazoo(monkeypatch, variants=True)
    html, _ = _three(tmp_path, None)
    page = "/_songbooks/Campfire/songbook.html"
    with served({page: (html, songbook_csp)}) as site, \
            open_viewer(tmp_path, site + page + "#song-1=&inst=kazoo&var=a", **DESKTOP) as b:
        one = b.js(VAR)
        follow(b, "document.querySelector('#song-1 a[rel=next]').click()")
        two = [b.js(VAR), b.js(HASH)]
    assert one == "in A" and two[0] == "in A" and "var=a" in two[1]


def test_a_harmonica_tabs_page_takes_the_variant_back_to_its_sheet(tmp_path):
    from test_viewer_harptab_browser import with_sheet

    url = with_sheet(tmp_path, back="sheet.html")
    with open_viewer(tmp_path, url + "#inst=whistle&var=c", **DESKTOP) as b:
        back = b.js("document.querySelector('a.back').getAttribute('href')")
    assert back.endswith("inst=whistle&var=c"), back





def test_a_var_named_for_another_instrument_than_the_one_a_song_starts_on_is_none(tmp_path):
    book = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    book.parent.mkdir(parents=True)
    book.write_text(build_songbook("Campfire", [BookSong("One", "Synthetic", cho=SONG, id="aaaa", start="inst=whistle")]),
                    encoding="utf-8")
    with open_viewer(tmp_path, book.as_uri() + "#song-1=&inst=low-whistle&var=c", **DESKTOP) as b:
        tabs = b.js("[...document.querySelectorAll('#necks .ov-val')].map((t) => t.textContent)")
        pressed = b.js("[...document.querySelectorAll('#necks [data-wind-chip^=\"var-\"]')]"
                       ".filter((c) => c.getAttribute('aria-pressed') === 'true').map((c) => c.firstChild.textContent)")
        hash_ = b.js(HASH)
    from urllib.parse import parse_qs

    said = parse_qs(hash_.lstrip("#"), keep_blank_values=True)
    assert tabs == ["Tin whistle", "Tin whistle"] and pressed == ["D"] and "var" not in said, hash_
    assert said["player"] == ["low-whistle"] and said["pvar"] == ["c"]  # the player's own, kept for the songs after
