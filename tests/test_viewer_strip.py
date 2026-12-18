"""The strip of every chord's shape (viewer.js ``stripShown``): shown by default below 1200 px, where no rail holds the
shapes, above the song's first section; from 1200 px the rail holds them and the strip waits for its switch; hidden by
hand it stays hidden for that song alone."""

from __future__ import annotations

import pytest


from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import viewer as open_viewer, written
from test_viewer_necks import reload, reopen

pytestmark = CHROMIUM_MARKS

SONG = ("{title: Strip}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n"
        "[C]made [Am]up [F]words [G7]here\n[C]and [Am]some [F]more [G7]there\n")
OTHER = "{title: Other}\n{artist: Synthetic}\n{key: E}\n{comment: Verse}\n[E]la [A]la [B7]la [E]la\n"
STRIP = """(() => { const s = document.querySelector('#strip');
  const first = document.querySelector('section.sec');
  return {shown: !s.hidden && s.getClientRects().length > 0, buttons: s.querySelectorAll('button').length,
          names: [...s.querySelectorAll('button')].map((x) => x.lastChild.textContent),
          bottom: s.getBoundingClientRect().bottom, above: first.getBoundingClientRect().top,
          pressed: document.querySelector('#strip-toggle').getAttribute('aria-pressed'),
          wide: document.documentElement.scrollWidth <= window.innerWidth}; })()"""


def strip(b: Browser) -> dict:
    return b.js(STRIP)


def switch(b: Browser) -> None:
    b.js("(() => { if (document.getElementById('panel').hidden) document.getElementById('more').click();"
         " document.getElementById('strip-toggle').click(); })()")


def test_hidden_by_hand_it_stays_hidden_for_that_song_alone(tmp_path):
    url = written(tmp_path, SONG)
    other = written(tmp_path, OTHER, "Other")
    with open_viewer(tmp_path, url) as b:
        switch(b)
        assert not strip(b)["shown"]
        reload(b)
        assert not strip(b)["shown"]
        reopen(b, other)
        assert strip(b)["shown"]


@pytest.mark.parametrize("inst, drawn", [("ukulele", "svg"), ("piano", "svg.kb"), ("harmonica", "svg.hp")])
def test_the_strip_draws_the_instrument_shown(tmp_path, inst, drawn):
    with open_viewer(tmp_path, written(tmp_path, SONG) + f"#inst={inst}") as b:
        assert strip(b)["shown"]
        assert b.js(f"document.querySelectorAll('#strip button {drawn}').length") == 4
        if inst == "ukulele":  # a box of four strings
            assert b.js("""[...document.querySelectorAll('#strip button svg')].every((svg) =>
              new Set([...svg.querySelectorAll('[data-string]')].map((m) => m.dataset.string)).size === 4)""")
