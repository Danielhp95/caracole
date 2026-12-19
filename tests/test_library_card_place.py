"""A song's card in the laptop's pane on the library page (stage 1d), in a real browser: what its actions post from
there (Look everything up again, Remove and its Undo, Add to a songbook). The tests find a card by its line's chevron, out of sight
(the keyboard's button, whose ``aria-controls`` names it), and open it as a hand does."""

from __future__ import annotations

import json

import pytest

import test_web_page_again as served_page
from conftest import add_song
from helpers import cards
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from test_library_page import put

from caracole.songs import update_song

pytestmark = CHROMIUM_MARKS
# test_web_page_again's fixtures: caracole serve with its queue's fake lookup (``live``), and a Chromium to drive.
browser, live, lookup = served_page.browser, served_page.live, served_page.lookup


# --- a song's card is built the first time it opens ----------------------------------------------------------------


def _line(song) -> str:
    return f'#list article.line[data-id="{song.id}"]'


# --- the card's parts, in the phone's order, with a head ---------------------------------------------------------


# --- a long card's head sticks under the search bar, and closing it brings its line back ---------------------------


# --- the laptop: one column under 1200 px, the list and the pane from 1200 px ---------------------------------------

# The page's script's names for a test's: a line by its title, the pane, whether a line's card is in it, and the
# focus's element.
PANE = r"""
window.lineOf = (title) => [...document.querySelectorAll('#list article.line')]
  .find((l) => l.querySelector('h3').textContent === title);
window.pane = () => document.getElementById('card-pane');
window.inPane = (title) => { const c = cardOf(lineOf(title)); return Boolean(c && pane().contains(c)); };
window.chevronOf = (title) => lineOf(title).querySelector(':scope > .line-more');
window.empty = () => pane().querySelector('.pane-empty');
"""


# Every other kind a line has a button for, beside a keyed sheet: a Guitar Pro file, a text tab, a harmonica tab, a tab
# of game music and a score. Six icon tiles, which don't fit beside a long name on a laptop's line beside the pane.
OTHER_KINDS = ("guitar-1.gp5", "tab.txt", "harmonica-1.txt", "gametab-1.txt", "score-1.mxl")


# --- the pane's forms act on the song's line (served) ------------------------------------------------------------

from test_web_page import QUICK, FakeCaracole, serve  # noqa: E402,F401  (serve: a fixture)


class _Held(FakeCaracole):
    """FakeCaracole whose ``get`` waits for ``release`` (a test sees the request running)."""

    def __init__(self, cfg):
        import threading

        super().__init__(cfg)
        self.release = threading.Event()

    def __call__(self, args, emit):
        if args[0] == "get":
            self.release.wait(30)
        return super().__call__(args, emit)


def _served_pane(serve, cfg, conn, tmp_path, runner, timers=QUICK):  # noqa: F811
    """Radiohead's Creep found and Karma Police, served at 1280 x 900, Creep selected: the page and the song.
    ``timers``: the page's (QUICK unless a test needs a countdown it can't outrun)."""
    creep = add_song(conn, "Radiohead", "Creep")
    put(cfg, creep, "sheet.pdf")
    update_song(conn, creep.id, status="found")
    other = add_song(conn, "Radiohead", "Karma Police")
    put(cfg, other, "sheet.pdf")
    update_song(conn, other.id, status="found")
    url = serve(runner, "(() => {})();\n", timers=timers)
    try:
        b = Browser(tmp_path / "chrome", width=1280, height=900)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    b.open(url)
    cards.install(b)
    b.js(PANE)
    b.js("openCardOf(lineOf('Creep'))")
    assert b.wait("inPane('Creep')")
    return b, creep


def _pane_form(b, selector):
    return f"document.querySelector('#card-pane {selector}')"


def test_fetch_again_from_the_pane_follows_on_the_songs_line(serve, cfg, conn, tmp_path):  # noqa: F811
    runner = _Held(cfg)
    b, creep = _served_pane(serve, cfg, conn, tmp_path, runner)
    try:
        b.click("#card-pane .actions.again button")
        progress = json.dumps(_line(creep) + " .progress")
        assert b.wait(f"(() => {{ const p = document.querySelector({progress}); return Boolean(p && "
                      "['queued', 'running'].includes(p.dataset.tone)); })()"), b.js("document.body.innerText.slice(0, 200)")
        sent = [p for p in runner.posted if p[1].startswith("/lookup")]
        assert len(sent) == 1
        from urllib.parse import parse_qs

        form = parse_qs(sent[0][2].decode())
        assert form["song"] == [str(creep.id)] and form["identity"] == [creep.key], form
        assert b.wait(f"{_pane_form(b, '.actions.again')} === null"), b.js("pane().outerHTML.slice(0, 300)")
        assert b.js("inPane('Creep')")
    finally:
        runner.release.set()
        b.close()


# Remove's countdown, long enough that no check below can outrun it on a loaded machine (QUICK's half second could
# end between the wait for "Removing in N s" and the disabled check or the Undo click).
SLOW_UNDO = {"poll": QUICK["poll"], "undo": 9000}


def test_remove_from_the_pane_counts_down_on_the_line_and_undo_keeps_it(serve, cfg, conn, tmp_path):  # noqa: F811
    runner = FakeCaracole(cfg)
    b, creep = _served_pane(serve, cfg, conn, tmp_path, runner, timers=SLOW_UNDO)
    try:
        b.click("#card-pane form.remove button")
        progress = json.dumps(_line(creep) + " .progress")
        assert b.wait(f"(() => {{ const p = document.querySelector({progress}); return Boolean(p && "
                      "/Removing in \\d s/.test(p.textContent) && p.textContent.includes('Undo')); })()"), \
            b.js(f"document.querySelector({progress}) && document.querySelector({progress}).textContent")
        assert b.js(f"{_pane_form(b, 'form.remove button')}.disabled") is True
        b.click(_line(creep) + " .progress button.undo")
        assert b.wait(f"document.querySelector({progress}).textContent.includes('Not removed')"), \
            b.js(f"document.querySelector({progress}).textContent")
        assert b.wait(f"{_pane_form(b, 'form.remove button')}.disabled === false")
        assert not [c for c in runner.calls if c[0] == "remove"]
    finally:
        b.close()


def test_add_to_a_songbook_from_the_pane_starts_select_with_the_song(serve, cfg, conn, tmp_path):  # noqa: F811
    runner = FakeCaracole(cfg)
    b, creep = _served_pane(serve, cfg, conn, tmp_path, runner)
    try:
        b.js("[...document.querySelectorAll('#card-pane button')].find((x) => /^Add to a songbook/.test(x.getAttribute('aria-label'))).dataset.pressMe = '1'")
        b.click("#card-pane button[data-press-me]")
        assert b.wait("document.body.classList.contains('selecting')")
        assert b.wait(f"(() => {{ const box = document.querySelector({json.dumps(_line(creep))} "
                      "+ ' input[type=checkbox]'); return Boolean(box && box.checked); })()"), \
            b.js(f"document.querySelector({json.dumps(_line(creep))}).outerHTML.slice(0, 400)")
    finally:
        b.close()
