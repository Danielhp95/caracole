"""The results of the sites as a newer answer to the same query comes, in a real browser.

LaCuerda is always asked for what its index can't answer, and once it has answered the bar searches again: a second
answer, seconds after the first, whatever you did in the meantime. What you had by then stays: a song you fetched whose
sheet is made keeps its own line, to play it from, and is in the library once you leave the search (as it is once you
search for another); the songs you listed ("More by C Tangana") stay listed; a song's card you opened stays open; and a
press whose answer was on its way does what it said.

The server is a real ``caracole serve``, its queue's commands ``Commands``: LaCuerda's search as
test_web_page_lacuerda_search.py's ``FakeSearch`` runs it, over once ``answers`` is set, and a lookup as
test_songbooks_tab.py's ``Fake`` makes one.
"""

from __future__ import annotations

import threading

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from test_songbooks_tab import Fake
from test_web_page_lacuerda import lacuerda
from test_web_page_lacuerda_search import LINE, FakeSearch, put
from test_web_page_search import HITS, answer_to, library, sites

from caracole import db
from caracole.overrides import override_key
from caracole.songs import find_song
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

pytestmark = CHROMIUM_MARKS

SONG = "los tontos"
ARTIST = "tangana"
# The songs the results show, and what each line is: the song's own (its id), else a site's row.
SHOWN = ("[...document.querySelectorAll('#results article.line')].map((a) => [a.querySelector('h3').textContent, "
         "a.dataset.id ? 'yours' : 'a site\\'s'])")
SHEET = "document.querySelector('#results article.line[data-id] a.play') !== null"
OPEN = ("[...document.querySelectorAll('#results .line-more[aria-expanded=\"true\"]')]"
        ".map((b) => b.closest('article').querySelector('h3').textContent)")
# The songs the library page shows once the search is left: its list's, and those made since it loaded.
LEFT = "[...document.querySelectorAll('#list article, #requested article')].map((a) => a.querySelector('h3').textContent)"
OVER = f"{LINE}.startsWith('Searched: LaCuerda')"  # LaCuerda's answer is in, and the newer answer of the sites drawn


class Commands(FakeSearch):
    """LaCuerda's search, over once ``answers`` is set, a lookup that makes the song's sheet, and a removal."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.answers = threading.Event()
        self.lookups = Fake(cfg)

    def __call__(self, args, emit):
        if args[0] == "get":
            return self.lookups(args, emit)
        if args[0] == "remove":
            conn = db.connect(self.cfg.db_path)
            try:
                conn.execute("DELETE FROM songs WHERE id = ?", (find_song(conn, override_key(args[-1])).id,))
            finally:
                conn.close()
            return 0
        assert self.answers.wait(30)
        return super().__call__(args, emit)


@pytest.fixture
def live(cfg):
    """The page's address, its commands, and ``held``: a path's start -> the event its answers wait for."""
    runner = Commands(cfg)
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers={"poll": 100, "undo": 300, "gone": 300})
    held: dict[str, threading.Event] = {}
    answer = app.handle

    def handle(request):
        for start, event in list(held.items()):
            if request.target.startswith(start):
                event.wait(20)
        return answer(request)

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/", runner, held
    runner.answers.set()
    for event in held.values():
        event.set()
    server.shutdown()
    server.server_close()
    queue.stop()


@pytest.fixture
def browser(tmp_path):
    try:
        page = Browser(tmp_path / "chrome", width=360, height=740, mobile=True)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


def tangana(cfg, more: int = 0) -> None:
    """The sites' catalogues: C Tangana's Los Tontos and ``more`` songs of theirs on Ultimate Guitar, and LaCuerda's
    index without them, so that LaCuerda is asked; a library of one song."""
    library(cfg, ("Radiohead", "Creep"))
    sites(cfg, ug=[("c-tangana", "los-tontos", 3), *(("c-tangana", f"song-number-{n}", 1) for n in range(more))])
    lacuerda(cfg)


def fetched(browser, base) -> None:
    """Los Tontos looked for, and fetched from the first answer: its line the song's, its sheet to play on it."""
    browser.open(base)
    put(browser, SONG)
    assert browser.wait(answer_to(SONG))
    browser.click("#results .hit .line-fetch")
    assert browser.wait(SHEET), browser.js(SHOWN)
    assert browser.js(SHOWN) == [["Los Tontos", "yours"]]


def leave(browser) -> None:
    """Out of the search, as its ← goes: the box empty, the library's list back."""
    put(browser, "")
    assert browser.wait("!document.body.classList.contains('searching-all')")


def test_a_song_just_fetched_keeps_its_line_as_lacuerdas_answer_comes_and_is_in_the_library(cfg, live, browser):
    base, runner, _ = live
    tangana(cfg)
    fetched(browser, base)
    runner.answers.set()
    assert browser.wait(OVER, 15)
    assert browser.js(SHOWN) == [["Los Tontos", "yours"]]  # not Ultimate Guitar's row again, its Fetch beside it
    assert browser.js(SHEET)
    leave(browser)
    assert sorted(browser.js(LEFT)) == ["Creep", "Los Tontos"]


def test_a_song_just_fetched_is_in_the_library_after_a_search_for_another(cfg, live, browser):
    base, _, _ = live
    tangana(cfg, more=3)
    fetched(browser, base)
    put(browser, "song number 2")
    assert browser.wait(answer_to("song number 2"))
    leave(browser)
    assert sorted(browser.js(LEFT)) == ["Creep", "Los Tontos"]


def test_a_song_fetched_and_then_removed_is_not_brought_back_by_a_search(cfg, live, browser):
    base, _, _ = live
    tangana(cfg, more=3)
    fetched(browser, base)
    leave(browser)
    line = "[...document.querySelectorAll('#requested article')].find((a) => /Los Tontos/.test(a.textContent))"
    browser.js(f"{line}.querySelector('.line-more').click()")
    browser.js(f"{line}.querySelector('form.remove button').click()")
    assert browser.wait(f"{line} === undefined"), browser.js(f"{line}.textContent")  # Removed, and gone in a moment
    put(browser, "song number 2")
    assert browser.wait(answer_to("song number 2"))
    leave(browser)
    assert browser.js(LEFT) == ["Creep"]


def test_songs_listed_and_a_card_opened_stay_as_lacuerdas_answer_comes(cfg, live, browser):
    base, runner, _ = live
    tangana(cfg, more=30)
    browser.open(base)
    put(browser, ARTIST)
    assert browser.wait(answer_to(ARTIST))
    first = browser.js(HITS)
    browser.click(".more-by")
    assert browser.wait(f"{HITS} === 31"), (first, browser.js(HITS))
    line = "[...document.querySelectorAll('#results .hit')].find((a) => /Song Number 25/.test(a.textContent))"
    browser.js(f"{line}.querySelector('.line-more').click()")
    browser.js(f"{line}.scrollIntoView({{block: 'start'}})")
    assert browser.js(OPEN) == ["Song Number 25"]
    at = browser.js("Math.round(scrollY)")
    assert at > 300
    runner.answers.set()
    assert browser.wait(OVER, 15)
    assert browser.js(HITS) == 31
    assert browser.js(OPEN) == ["Song Number 25"]
    assert abs(browser.js("Math.round(scrollY)") - at) < 5
    assert browser.js("document.querySelector('.more-by') === null")  # all listed: no row that lists them again


def test_the_focus_stays_on_its_song_as_lacuerdas_answer_adds_its_sheet_to_it(cfg, live, browser):
    base, runner, _ = live
    library(cfg, ("Radiohead", "Creep"))
    sites(cfg, ug=[("joaquin-sabina", "contigo", 2), ("joaquin-sabina", "y-nos-dieron-las-diez", 3)])
    lacuerda(cfg)
    browser.open(base)
    put(browser, "joaquin sabina")
    assert browser.wait(answer_to("joaquin sabina"))
    line = "[...document.querySelectorAll('#results .hit')].find((a) => a.querySelector('h3').textContent === '{}')"
    marks = f"[...{line}.querySelectorAll('.line-sources .source')].map((m) => m.dataset.source)"
    song = "Y Nos Dieron Las Diez"
    assert browser.js(marks.format(song)) == ["ug"]
    browser.js(f"{line.format(song)}.querySelector('.line-more').focus()")
    runner.answers.set()
    assert browser.wait(f"{marks.format(song)}.length === 2", 15), browser.js(marks.format(song))
    assert browser.js(f"{line.format(song)}.contains(document.activeElement)"), browser.js(
        "document.activeElement.outerHTML.slice(0, 120)")


def test_a_press_on_its_way_lists_the_songs_though_lacuerdas_answer_came_first(cfg, live, browser):
    base, runner, held = live
    tangana(cfg, more=30)
    browser.open(base)
    put(browser, ARTIST)
    assert browser.wait(answer_to(ARTIST))
    slow = held["/api/artist"] = threading.Event()
    browser.click(".more-by")
    runner.answers.set()
    assert browser.wait(OVER, 15)
    slow.set()
    assert browser.wait(f"{HITS} === 31", 5), browser.js(HITS)
