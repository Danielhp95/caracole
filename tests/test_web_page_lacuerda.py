"""LaCuerda's offline index in the library page's bar and on the lookup page, in a real browser.

A real ``caracole serve`` (as test_web_page_search.py's ``live``) serves the page, whose bar searches as you
type and puts LaCuerda's artists and songs in the artist groups with the other sites'; its queue runs
``FakeCaracole``: ``caracole get`` as ``FakeGet`` does it, and ``caracole lacuerda --artist`` as
the index would take the artist's page in, with no request. LaCuerda's index holds Estopa, whose
page caracole has read, and Joaquín Sabina, whose page it hasn't; a name under a letter its
listings aren't read to yet (Bunbury's B) is read by name, and Caifanes has no page. The file on
disk, which can ask nothing, names the line to run, which searches LaCuerda's index too, and a
song picked on LaCuerda says on its card that tonight's run gets that sheet.
"""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime

import pytest
from helpers import cards
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.lacuerda_site import artist_page
from test_web_page_search import GROUPS, FakeGet, answer_to, library, posted, sites

from caracole import db
from caracole import lacuerda_index as li
from caracole.db import kv_set_json
from caracole.lacuerda import LCArtist
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

pytestmark = CHROMIUM_MARKS

LC = "https://acordes.lacuerda.net/"
SABINA = artist_page("Joaquín Sabina", "joaquin_sabina", ("y_nos_dieron_las_diez", "Y Nos Dieron Las Diez", "R-1"),
                     ("19_dias_y_500_noches", "19 Días y 500 Noches", "RT-12"))
BUNBURY = artist_page("Bunbury", "bunbury", ("lady_blue", "Lady Blue", "R-1"), ("infinito", "Infinito", "RT-2"))


class FakeCaracole(FakeGet):
    """The queue's caracole: ``get`` as FakeGet does it; ``lacuerda --artist`` takes Joaquín Sabina's page into the
    index, as the command does, with no request."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.ran: list[tuple[str, ...]] = []

    def __call__(self, args, emit):
        self.ran.append(tuple(args))
        if args[0] == "lacuerda":
            time.sleep(0.3)  # long enough for the page to say it reads
            if args[1] == "--artist=caifanes":  # the page LaCuerda doesn't have
                emit("Not found: LaCuerda has no artist page for caifanes.")
                return 0
            conn = db.connect(self.cfg.db_path)
            try:
                if args[1] == "--artist=joaquin_sabina":
                    li.store_artist_page(conn, "joaquin_sabina", SABINA)
                else:  # a page read by name: Bunbury's, whose B LaCuerda's listings haven't reached
                    li.store_artist_page(conn, "bunbury", BUNBURY)
                conn.commit()
            finally:
                conn.close()
            emit("Read: LaCuerda's page lists 2 songs, in the index now.")
            return 0
        if args[0] == "add":
            return 0
        return super().__call__(args, emit)


@pytest.fixture
def live(cfg):
    runner = FakeCaracole(cfg)
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/", queue, runner
    server.shutdown()
    server.server_close()
    queue.stop()


@pytest.fixture
def browser(tmp_path):
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


def lacuerda(cfg, *, complete=True):
    """LaCuerda's index: Estopa (their page read) and Joaquín Sabina (not yet), E and J read whole."""
    conn = db.connect(cfg.db_path)
    li.store_artists(conn, "tabs/e/index0.html", [LCArtist("estopa", "Estopa", 159)])
    li.store_artists(conn, "tabs/j/index0.html", [LCArtist("joaquin_sabina", "Joaquín Sabina", 241)])
    li.store_artist_page(conn, "estopa", artist_page(
        "Estopa", "estopa", ("como_camaron", "Como Camarón", "RRT-213"), ("tu_calorro", "Tu Calorro", "R-1")))
    kv_set_json(conn, li.PAGES_KEY, {f"tabs/{x}/index0.html": {"pages": ["index0.html"]} for x in "ej"})
    if complete:
        db.kv_set(conn, li.COMPLETE_KEY, "2026-10-19T03:00:00Z")
    conn.commit()
    conn.close()


LC_ROWS = "[...document.querySelectorAll('#results .hit[data-source=\"lacuerda\"]')]"
TITLES = f"{LC_ROWS}.map((h) => h.querySelector('h3').textContent)"


def search(browser, base, query):
    """The library page, ``query`` typed into its bar: it searches as you type, no Enter needed."""
    browser.open(base)
    browser.js("document.getElementById('q').focus()")
    browser.type(query)


def test_estopa_is_lacuerdas_artist_with_their_songs_whose_get_it_keeps_that_sheet(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    lacuerda(cfg)
    search(browser, base, "estopa")
    assert browser.wait(f"{answer_to('estopa')} && {LC_ROWS}.length === 2")
    # Their group: how many songs LaCuerda lists, and the songs the index holds of theirs, the most popular first.
    assert browser.js(GROUPS) == ["Estopa · LaCuerda 159"]
    assert sorted(browser.js(TITLES)) == ["Como Camarón", "Tu Calorro"]
    assert browser.js(f"{LC_ROWS}[0].querySelector('.line-sources .source').dataset.source") == "lacuerda"
    assert "on LaCuerda" in browser.js("document.getElementById('bar-status').textContent")
    assert browser.js("document.querySelector('#results .more-by, #results .read-page')") is None  # all it holds
    assert queue.snapshot() == []
    # Get it: the song looked up now, keeping that LaCuerda sheet.
    browser.js(f"{LC_ROWS}.find((h) => h.querySelector('h3').textContent === 'Como Camarón')"
               ".querySelector('.line-action button').click()")
    args = posted(queue)
    assert args[:3] == ("get", "--progress", f"--lacuerda={LC}estopa/como_camaron")
    assert args[-2:] == ("Estopa", "Como Camarón")
    assert browser.wait("!!document.querySelector('#results .progress')")
    assert browser.wait("document.querySelector('#results .progress').dataset.tone === 'ready'", timeout=20)


def test_an_artist_whose_page_caracole_never_read_is_read_on_asking_then_listed_in_their_group(cfg, live, browser):
    base, queue, runner = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    lacuerda(cfg, complete=False)
    search(browser, base, "joaquin sabina")
    assert browser.wait(f"{answer_to('joaquin sabina')} && "
                        "!!document.querySelector('#results section.artist .read-page button')")
    assert browser.js(GROUPS) == ["Joaquín Sabina · LaCuerda 241"]
    mark = browser.js("(() => { const c = document.querySelector('#bar-counts li[data-state=partial]'); "
                      "return [c.dataset.source, c.firstElementChild.getAttribute('aria-label'), c.title]; })()")
    assert mark[:2] == ["lacuerda", "1 on LaCuerda · catalogue in part, E, J only"] and "being read" in mark[2]
    assert "E, J read whole" in mark[2]
    assert "241 songs" in browser.js("document.querySelector('#results .read-page').textContent")
    assert queue.snapshot() == []  # the search asks nothing: reading their page is a button of its own
    browser.click("#results .read-page button")
    assert browser.wait(f"{TITLES}.length === 2", timeout=20)
    assert ("lacuerda", "--artist=joaquin_sabina") in runner.ran
    assert sorted(browser.js(TITLES)) == ["19 Días y 500 Noches", "Y Nos Dieron Las Diez"]
    assert browser.js(GROUPS) == ["Joaquín Sabina · LaCuerda 241"]  # in their group, the offer gone
    assert browser.js("document.querySelector('#results .read-page')") is None
    assert "2 songs on LaCuerda" in browser.js("document.getElementById('bar-status').textContent")


def test_a_name_under_a_letter_lacuerda_hasnt_listed_yet_is_read_on_asking_then_listed(cfg, live, browser):
    # The owner's "estopa", with LaCuerda's listings read as far as E and J only: the index can't tell, the page can.
    base, queue, runner = live
    sites(cfg, ug=[("radiohead", "creep", 4)], gtptabs=["https://gtptabs.com/tabs/2/bunbury/el-extranjero.html"])
    lacuerda(cfg, complete=False)
    search(browser, base, "bunbury")
    ask = "#results .notes-line .ask-lacuerda"  # gtptabs.com has a song of theirs: under the results
    assert browser.wait(f"{answer_to('bunbury')} && !!document.querySelector('{ask}')")
    offer = browser.js(f"document.querySelector('{ask}').title")
    assert offer.startswith("LaCuerda's list doesn't reach B yet") and "“bunbury”" in offer
    assert browser.js(f"document.querySelector('{ask}').textContent") == "Ask LaCuerda: “bunbury” · 1 request"
    assert queue.snapshot() == []  # the search asked nothing: reading the page is the button's
    browser.click(ask)
    assert browser.wait(f"{TITLES}.length === 2", timeout=20)
    assert ("lacuerda", "--artist=bunbury") in runner.ran
    assert sorted(browser.js(TITLES)) == ["Infinito", "Lady Blue"]
    header = browser.js(GROUPS)[0]  # a group of their own, first, which counts their songs on gtptabs.com too
    assert header.startswith("Bunbury · LaCuerda") and header.endswith(" · Guitar Pro 1"), header
    assert browser.js("document.querySelector('#results .ask-lacuerda')") is None
    # A name LaCuerda has no page for, which nothing else has either: Ask LaCuerda, under the box of what found
    # nothing, says what LaCuerda answered, there, and rests.
    search(browser, base, "caifanes")
    ask = "#results .nothing .ask-lacuerda"
    assert browser.wait(f"{answer_to('caifanes')} && !!document.querySelector('{ask}')")
    browser.click(ask)
    assert browser.wait("!!document.querySelector('#results .nothing .read-outcome')", timeout=20)
    said = browser.js("document.querySelector('#results .read-outcome').textContent")
    assert said.startswith("Not found: LaCuerda has no artist page for caifanes.") and "See it in the Journal" in said
    assert browser.js(f"document.querySelector('{ask}').disabled")


def test_a_lacuerda_song_can_be_added_for_tonights_run_with_its_pick(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    lacuerda(cfg)
    library(cfg, ("Estopa", "Tu Calorro"))
    search(browser, base, "estopa como camaron")
    assert browser.wait(f"{answer_to('estopa como camaron')} && {TITLES}.includes('Como Camarón')")
    row = "#results .hit[data-source='lacuerda'][data-hit$='/como-camaron']"
    assert browser.js(f"document.querySelector(\"{row} .line-facts\").textContent") == "LaCuerda ×3"
    # Your Tu Calorro, which LaCuerda's Estopa lists too, is your own line in their group.
    assert browser.js("[...document.querySelectorAll('#results section.artist .line[data-id] h3')]"
                      ".map((h) => h.textContent)") == ["Tu Calorro"]
    browser.click(cards.name_of(row))
    browser.click(f"{row} .line-panel .later button")
    assert posted(queue) == ("add", f"--lacuerda={LC}estopa/como_camaron", "--", "Estopa", "Como Camarón")
    assert "Estopa - Como Camarón" in cfg.wanted_file.read_text(encoding="utf-8")


def test_a_song_picked_on_lacuerda_says_on_its_card_that_tonights_run_gets_that_sheet(cfg, browser):
    # UG has no song of theirs by that name, which is no matter: the card says what comes, not that it's missing.
    from caracole.library_page import build_library_page, write_library_page
    from caracole.overrides import LaCuerdaPick, Overrides
    from caracole.songs import update_song
    from conftest import add_song

    conn = db.connect(cfg.db_path)
    song = add_song(conn, "Andrés Calamaro", "Flaca")
    update_song(conn, song.id, match_decision="not_found")
    picked = Overrides(lacuerda={song.key: LaCuerdaPick("andres_calamaro", "flaca")})
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, picked, datetime.now(UTC)))
    conn.close()
    browser.open(path.as_uri())
    cards.open_card(browser, "#list article.line")  # its card, made as it opens
    assert browser.wait("!!document.querySelector('.lacuerda-pick')")
    assert browser.js("document.querySelector('.lacuerda-pick').textContent").startswith(
        "Tonight's run fetches ")
    assert browser.js("document.querySelector('.lacuerda-pick a').href") == LC + "andres_calamaro/flaca"
    assert not browser.js("!!document.querySelector('.pick-hint')")  # not "Not in the offline Ultimate Guitar index"
