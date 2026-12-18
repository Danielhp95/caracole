"""A sheet made from a request by name, on the served library page (the owner's pick 3B of 2026-12-18): the song's line
under "Just requested" says its step and its place and draws a thin bar while its request runs; done, a tick and an
orange wash, and the line joins its artist's songs in the list, where its artist has a band.

The page is caracole serve's own, driven in Chromium; the commands a fake's (test_web_page.py's ``FakeCaracole``),
whose lookup is held at its sheet until the test lets it go.
"""

from __future__ import annotations

import threading

from helpers import browser
from helpers.browser import CHROMIUM_MARKS
from test_web_page import FakeCaracole, serve  # noqa: F401  (the fixture)

from conftest import add_song

pytestmark = CHROMIUM_MARKS

# The page asks how its requests go every 100 ms; a line made stays under "Just requested" for 1.2 s before it joins.
TIMERS = {"poll": 100, "undo": 500, "made": 1200}
# A line made: its tick, its wash and its accent edge.
MADE = """((line) => {
  const css = getComputedStyle, probe = document.createElement('i');
  probe.style.cssText = 'background: color-mix(in srgb, var(--accent) 22%, var(--bg)); color: var(--accent)';
  document.body.appendChild(probe);
  const wash = css(probe).backgroundColor, accent = css(probe).color;
  probe.remove();
  const tick = css(line.querySelector('h3'), '::after');
  return { made: line.classList.contains('made'), wash: css(line).backgroundColor === wash,
           edge: css(line).boxShadow.includes('inset') && css(line).boxShadow.includes('4px'),
           tick: tick.content.includes('✓') && tick.color === accent,
           heard: line.querySelector('.progress').textContent };
})"""
BAND = "document.querySelector('#list section.artist[data-artist=\"radiohead\"]')"


class Held(FakeCaracole):
    """The fake's lookup, its sheet stage running until ``hold`` is set."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.hold = threading.Event()
        self.polls.wait = lambda *a, **k: self.hold.wait(30)


def request(page, artist: str, title: str) -> None:
    """The request form opened, filled in and sent."""
    page.js("document.getElementById('request-box').open = true")
    page.js(f"""(() => {{ const form = document.querySelector("form.request-form");
      form.elements.namedItem("artist").value = {artist!r}; form.elements.namedItem("title").value = {title!r};
      form.querySelector('button[type="submit"]').click(); }})()""")


def test_a_song_whose_artist_has_no_band_gets_one_made_for_it_in_their_place(serve, cfg, conn, tmp_path):  # noqa: F811
    # The owner's word of 2026-12-18: a song made is always under its artist, never left under "Just requested". Their
    # first song: a band of its own, among the artists in their order (a one-song artist's, folded into its line).
    add_song(conn, "Abba", "Waterloo")
    add_song(conn, "Radiohead", "Creep")
    runner = Held(cfg)
    runner.hold.set()
    url = serve(runner, "(() => {})();\n", timers={**TIMERS, "made": 300})
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        request(page, "Muse", "Uprising")
        muse = "document.querySelector('#list section.artist[data-artist=\"muse\"]')"
        assert page.wait(f"{muse} !== null && {muse}.querySelector('article.line.made') !== null", timeout=20)
        assert page.js(f"{MADE}({muse}.querySelector('article.line'))")["tick"] is True
        assert page.js("[...document.querySelectorAll('#list section.artist')].map((s) => s.dataset.artist)") == [
            "abba", "muse", "radiohead"]
        assert page.js(f"{muse}.classList.contains('folded') && {muse}.querySelector('.line-by').textContent") == "Muse"
        assert page.js("document.getElementById('requested').hidden") is True
        assert page.js("document.querySelectorAll('#requested-list article').length") == 0


def test_a_song_asked_for_where_the_sites_found_nothing_is_under_its_artist_there_and_counted_as_yours(serve, cfg, conn,  # noqa: F811
                                                                                                       tmp_path):
    # The owner's case: searched, nothing on the sites, requested by name. Made, the line leaves "Just requested" for a
    # band of its artist's in the results, washed, and the results are drawn again as of a library that has the song:
    # "In your songs · 1", and the box says the site catalogues alone had nothing. The search left, it is with its
    # artist's songs in the list.
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Radiohead", "Karma Police")
    runner = Held(cfg)
    runner.hold.set()
    url = serve(runner, "(() => {})();\n", timers={**TIMERS, "made": 300})
    typed = ("(() => {{ const q = document.getElementById('q'); q.focus(); q.value = {0!r}; "
             "q.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")
    said = "document.querySelector('#found section.nothing .miss-said').textContent"
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        page.js(typed.format("high and dry"))
        assert page.wait("document.body.classList.contains('searching-all') && "
                         "!!document.querySelector('#found section.nothing')", timeout=20)
        assert page.js(said) == "Nothing for “high and dry” in your songs or the site catalogues"
        request(page, "Radiohead", "High and Dry")
        there = "document.querySelector('#found .groups > section.artist article.line.made')"
        assert page.wait(f"{there} !== null", timeout=20), page.js("document.getElementById('results').innerText")
        assert page.js(f"{there}.querySelector('h3').textContent") == "High and Dry"
        assert page.js(f"{MADE}({there})") == {"made": True, "wash": True, "edge": True, "tick": True,
                                               "heard": "Ready"}
        assert page.js("[...document.querySelector('#found .groups').children].map((n) => n.className)") == [
            "subhead yours-head", "artist folded", "nothing"]
        assert page.js("document.querySelector('#found .yours-head').textContent") == "In your songs · 1"
        assert page.js(said) == "Nothing for “high and dry” in the site catalogues"
        assert page.js("document.querySelector('#found .miss-head').textContent") == "On the sites · 0"
        assert page.js("document.getElementById('requested').hidden") is True
        # The search left: with Radiohead's songs in the list, by title, once, the wash over.
        page.js(typed.format(""))
        assert page.wait(f"{BAND} !== null && {BAND}.querySelectorAll('article.line').length === 3")
        assert page.js(f"[...{BAND}.querySelectorAll('article.line h3')].map((h) => h.textContent)") == [
            "Creep", "High and Dry", "Karma Police"]
        assert page.js("document.querySelectorAll('#requested-list article').length") == 0
        assert page.js("document.querySelector('article.line.made')") is None
