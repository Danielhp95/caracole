"""A search lists your songs first, the sites when you ask: the owner's choice of 2026-11-30.

Typing lists your songs alone and asks nothing, not even /api/search (a local read): one tile under them ("More by …"
when the query is an artist's name, else "Search the sites", over the query), or Enter, brings the sites'
results; a query none of yours match goes there by itself, so a request still takes one search. In the sites' results
every song of yours that matches comes before the sites' songs, and Escape goes back, keeping the query. Offline, the sites' results still list (the indexes are
local), and a site's Fetch waits for a network.
"""

from __future__ import annotations

import time
from dataclasses import replace

import pytest
from helpers.browser import CHROMIUM_MARKS
from helpers.library_search import IN_SITES, MORE_LINE, SITES_LINE, into_sites


from test_web_page_search import (  # noqa: F401  (fixtures)
    LINES, STATUS, browser, library, live, search, sites)

pytestmark = CHROMIUM_MARKS

EAGLES = [("eagles", "hotel-california", 3), ("eagles", "take-it-easy", 2)]


def tile(button):
    """A tile's name and the line under it."""
    return f"[...{button}.querySelector('.tile-words').children].map((c) => c.textContent)"


def quiet(page, seconds=2.0):
    """Long past the page's pause before it would search the sites (1.5 s once a query settles)."""
    time.sleep(seconds)
    return page


def test_typing_lists_your_songs_alone_and_asks_no_search(cfg, live, browser):  # noqa: F811
    base, queue, asked = live
    sites(cfg, ug=EAGLES)
    library(cfg, ("Eagles", "Hotel California"), ("Radiohead", "Creep"))
    browser.open(base)
    search(browser, "hotel")
    assert browser.wait(f"{SITES_LINE} !== null")
    quiet(browser)
    assert not browser.js(IN_SITES)
    assert asked.queries() == []
    assert browser.js("[...document.querySelectorAll('#list article h3')].map((h) => h.textContent)") == [
        "Hotel California"]
    assert browser.js(STATUS) == "Your songs only · Enter searches the sites too"
    assert browser.js(tile(SITES_LINE)) == ["Search the sites", "“hotel” · 6 sites"]


# A tile as a song's own play tiles: on the card's surface, its glyph in its square, a chevron at its end, the list's
# whole width, 54 px high or more.
LOOKS = """(() => { const b = %s, s = getComputedStyle(b), box = b.getBoundingClientRect();
  return { classes: b.className, glyph: Boolean(b.querySelector('.tile-ico svg.glyph')),
           chevron: b.lastElementChild.matches('svg.glyph'), filled: s.backgroundColor !== 'rgba(0, 0, 0, 0)',
           wide: Math.round(box.width) >= Math.round(document.querySelector('#list .lines').getBoundingClientRect().width),
           tall: box.height >= 54 }; })()"""
TILE = {"classes": "card-row search-tile", "glyph": True, "chevron": True, "filled": True, "wide": True, "tall": True}


def test_the_way_to_the_sites_is_a_tile(cfg, live, browser):  # noqa: F811
    # The owner's pick 1B of 2026-12-28: it was the accent's words alone, no button to be seen.
    base, _, asked = live
    sites(cfg, ug=EAGLES)
    library(cfg, ("Eagles", "Hotel California"), ("Radiohead", "Creep"))
    browser.open(base)
    search(browser, "hotel")
    assert browser.wait(f"{SITES_LINE} !== null")
    assert browser.js(LOOKS % SITES_LINE) == TILE
    # An artist's name: the same tile ends their group, for their songs on the sites; one tile, never both.
    search(browser, "eagles")
    assert browser.wait(f"{MORE_LINE} !== null")
    assert browser.js(tile(MORE_LINE)) == ["More by Eagles", "On 6 sites"]
    assert browser.js(LOOKS % MORE_LINE) == TILE and browser.js(f"{SITES_LINE}") is None
    assert asked.queries() == []
    browser.click("#list .more-sites button")
    assert browser.wait(IN_SITES)


@pytest.mark.parametrize("off, count", [(("ireal", "gametabs"), "4 sites"),
                                        (("ireal", "gametabs", "gtptabs", "harptabs", "lacuerda"), "1 site")])
def test_the_tile_counts_the_sites_that_are_on(cfg, live, browser, off, count):  # noqa: F811
    base, _, _ = live
    for site in off:
        cfg.providers[site] = replace(cfg.providers[site], enabled=False)
    library(cfg, ("Eagles", "Hotel California"))
    browser.open(base)
    search(browser, "hotel")
    assert browser.wait(f"{SITES_LINE} !== null")
    assert browser.js(tile(SITES_LINE))[1] == f"“hotel” · {count}"
    search(browser, "eagles")
    assert browser.wait(f"{MORE_LINE} !== null")
    assert browser.js(tile(MORE_LINE))[1] == f"On {count}"


def test_every_song_of_yours_comes_before_the_sites(cfg, live, browser):  # noqa: F811
    base, _, _ = live
    titles = [f"Song {n}" for n in range(1, 9)]
    sites(cfg, ug=[("eagles", f"site-only-{n}", 1) for n in range(1, 4)])
    library(cfg, *[("Eagles", t) for t in titles])
    browser.open(base)
    into_sites(browser, "eagles")
    assert browser.wait(f"{LINES}[0][1].length === 11"), browser.js(LINES)
    eagles = browser.js(LINES)[0]
    assert eagles[0] == "Eagles"
    assert [line[1] for line in eagles[1][:8]] == ["yours"] * 8
    assert sorted(line[0] for line in eagles[1][:8]) == titles
    assert [line[1] for line in eagles[1][8:]] == ["ug"] * 3
    assert browser.js("!/All \\d+ of your songs/.test(document.getElementById('found').textContent)")
    # One way back to your songs alone, the query kept: Escape (the box's ← ends the search); no "‹ Your songs only"
    # over them (the owner's ask of 2026-12-01: never two ways side by side).
    assert browser.js("document.querySelector('#found .yours-only')") is None
    browser.js("document.getElementById('q').focus()")
    browser.press("Escape")
    assert browser.wait(f"!{IN_SITES} && document.getElementById('q').value === 'eagles'")
    assert browser.js("document.querySelectorAll('#list article').length") == 8


OFFLINE = ("Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => false });"
           "window.dispatchEvent(new Event('offline'))")
ONLINE = ("Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => true });"
          "window.dispatchEvent(new Event('online'))")
FETCHES = ("[...document.querySelectorAll('#found .line-action button')].map((b) => "
           "[b.getAttribute('aria-disabled'), b.title])")


def test_offline_the_sites_view_still_lists_and_fetch_is_disabled(cfg, live, browser):  # noqa: F811
    # Offline as the browser says it (navigator.onLine, its offline event): the page's own server still answers (the
    # phone's is in the app), so the sites' results list from the local indexes; a site's Fetch says it needs a
    # network and posts nothing, until the browser is online again.
    base, queue, _ = live
    sites(cfg, ug=EAGLES)
    library(cfg, ("Eagles", "Hotel California"))
    browser.open(base)
    browser.js(OFFLINE)
    into_sites(browser, "eagles")
    assert browser.wait("document.querySelectorAll('#found .line-action button').length >= 1")
    assert browser.js("document.body.classList.contains('offline')")
    fetches = browser.js(FETCHES)
    assert fetches and all(f == ["true", "needs a network"] for f in fetches), fetches
    browser.js("document.querySelector('#found .line-action button').click()")
    quiet(browser, 1.0)
    assert queue.snapshot() == []
    browser.js(ONLINE)
    assert browser.wait("!document.body.classList.contains('offline')")
    assert all(f[0] is None and f[1] != "needs a network" for f in browser.js(FETCHES)), browser.js(FETCHES)


def test_offline_a_pasted_link_is_read_by_no_site(cfg, live, browser):  # noqa: F811
    # A UG link or a YouTube video pasted offline: its panel, and no read queued (a read sent offline fails, and a
    # failed UG link waits an hour: review, 2026-11-30).
    base, queue, _ = live
    browser.open(base)
    browser.js(OFFLINE)
    for link in ("https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169",
                 "https://www.youtube.com/watch?v=dQw4w9WgXcQ"):
        search(browser, link)
        assert browser.wait(IN_SITES)
        quiet(browser, 1.0)
        assert queue.snapshot() == [], link
