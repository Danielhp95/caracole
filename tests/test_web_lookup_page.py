"""caracole/web/lookup_page.py: the page that searches as you type and shows a sheet the moment it's kept.

The page is served by a real ``caracole serve`` app on a socket and run in a headless
Chromium, when this machine has one. The queue's runner stands in for ``caracole get``:
it writes the sheet into the library and prints the progress the real one prints.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from urllib.parse import quote

import helpers.browser
import pytest
from helpers.browser import in_chromium

from caracole import db
from caracole.get import PROGRESS_PREFIX
from caracole.ug.index import mark_built, upsert_rows
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue, lookup_steps
from caracole.web.lookup_page import LOOKUP_CSP, SCRIPT, STYLE, lookup_page
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

SHEET = "[Intro]\nAm   F   C   G\nwalking down the river road tonight\n"


def test_the_page_carries_its_token_and_allows_its_own_script_and_style_alone():
    page = lookup_page('to"k<')
    assert 'data-csrf="to&quot;k&lt;"' in page and 'value="to&quot;k&lt;"' in page
    assert f"<script>{SCRIPT}</script>" in page and f"<style>{STYLE}</style>" in page
    assert "default-src 'none'" in LOOKUP_CSP and "connect-src 'self'" in LOOKUP_CSP
    assert "innerHTML" not in SCRIPT and "eval(" not in SCRIPT


class FakeGet:
    """``caracole get``: keeps the sheet in the library, and says so as the real one does."""

    def __init__(self, cfg):
        self.cfg = cfg

    def __call__(self, args, emit):
        folder = self.cfg.library_dir / "Radiohead" / "Creep"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "sheet.txt").write_text(SHEET + "<b>not markup</b>\n", encoding="utf-8")
        for event in ({"stage": "song", "state": "done", "detail": "added to wanted.txt, line 1"},
                      {"song": {"id": 1, "display": "Radiohead - Creep"}},
                      {"stage": "sheet", "state": "done", "detail": "tab 4169 from Ultimate Guitar"},
                      {"files": {"sheet": "Radiohead/Creep/sheet.txt"}, "seconds": 1.8}):
            emit(PROGRESS_PREFIX + json.dumps(event))
        return 0


@pytest.fixture
def served(cfg):
    queue = JobQueue(FakeGet(cfg))
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # stops within 10 ms
    yield server, queue
    server.shutdown()
    server.server_close()


def dump_dom(url: str, tmp_path) -> str:
    """The page's DOM once its timers ran for 5 s of virtual time, in a browser context of its own
    (helpers/browser.py)."""
    return helpers.browser.dump_dom(url, (1000, 900), budget_ms=5000)


def shown(dom: str, element: str, until: str | None = None) -> str:
    """What the browser shows in an element (up to ``until``, for one that holds others of its kind)."""
    end = re.escape(until) if until else f"</{element.split()[0]}>"
    found = re.search(rf'<{element}[^>]*>(.*?){end}', dom, re.S)
    assert found, dom[-3000:]
    return found.group(1)


@in_chromium
def test_a_lookup_shows_its_stages_and_the_sheet_in_a_real_browser(cfg, served, tmp_path):
    server, queue = served
    queue.submit("Fetch Radiohead - Creep", "radiohead/creep", lookup_steps("Radiohead", "Creep"), fetching=True)
    queue.run_pending()

    dom = dump_dom(f"http://127.0.0.1:{server.server_address[1]}/lookup?job=1", tmp_path)

    reader = shown(dom, 'section class="reader"')
    assert "Radiohead - Creep" in reader and "Done." in reader
    assert "walking down the river road tonight" in shown(dom, 'pre class="sheet"')
    assert "&lt;b&gt;not markup&lt;/b&gt;" in reader and "<b>not markup</b>" not in reader  # text, never markup
    assert re.search(r'class="stage done"[^>]*>Sheet<', reader)
    assert 'href="/Radiohead/Creep/sheet.txt"' in reader


@in_chromium
def test_a_lookup_cancelled_on_the_requests_page_says_so(cfg, served, tmp_path):
    server, queue = served
    queue.submit("Fetch Radiohead - Creep", "radiohead/creep", lookup_steps("Radiohead", "Creep"), fetching=True)
    queue.cancel(1)

    dom = dump_dom(f"http://127.0.0.1:{server.server_address[1]}/lookup?job=1", tmp_path)

    reader = shown(dom, 'section class="reader"')
    assert "Cancelled before it ran. Look it up again to get it." in reader and "No sheet this time" not in reader


@in_chromium
def test_the_search_lists_the_offline_index_as_you_type_in_a_real_browser(cfg, served, tmp_path):
    server, _ = served
    conn = db.connect(cfg.db_path)
    when = datetime(2026, 10, 19, tzinfo=UTC)
    upsert_rows(conn, [(4169, "radiohead", "creep", "chords", "radiohead/creep-chords-4169"),
                       (5001, "stone-temple-pilots", "creep", "chords", "stone-temple-pilots/creep-chords-5001")],
                "1", when)
    mark_built(conn, when)
    conn.close()

    dom = dump_dom(f"http://127.0.0.1:{server.server_address[1]}/lookup?q={quote('creep')}", tmp_path)

    results = shown(dom, 'div id="results"', until='<details class="by-name"')
    assert "On UG" in results
    assert results.index("Radiohead") < results.index("Stone Temple Pilots")
    assert results.count(">Fetch<") == 2 and "1 chords" in results
    # A screen reader moving through the buttons hears which song each one gets.
    assert 'aria-label="Fetch Radiohead - Creep from UG"' in results
    assert 'aria-label="Versions of Stone Temple Pilots - Creep"' in results
    # Each version numbered in its kind, with a link to preview it on UG before picking it.
    assert ">Chords 1 of 1<" in results
    assert 'href="https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169"' in results


# --- typing, pressing Enter, picking: a page driven as you would ----------------------------------------


def index_songs(cfg, songs):
    """The offline index: each (artist key, song key, how many chords versions)."""
    conn = db.connect(cfg.db_path)
    when = datetime(2026, 10, 19, tzinfo=UTC)
    rows, n = [], 1000
    for artist, song, versions in songs:
        for _ in range(versions):
            n += 1
            rows.append((n, artist, song, "chords", f"{artist}/{song}-chords-{n}"))
    upsert_rows(conn, rows, "1", when)
    mark_built(conn, when)
    conn.close()


@pytest.fixture
def live(cfg):
    """The lookup page on a socket, its queue running the fake ``caracole get``."""
    queue = JobQueue(FakeGet(cfg))
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # stops within 10 ms
    yield f"http://127.0.0.1:{server.server_address[1]}", queue
    server.shutdown()
    server.server_close()
    queue.stop()


@pytest.fixture
def browser(tmp_path):
    from helpers.browser import Browser, BrowserError

    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


def posted(queue, timeout=10.0):
    """The arguments of the first lookup the page posted."""
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        jobs = queue.snapshot()
        if jobs:
            return jobs[-1].steps[0].args
        time.sleep(0.05)
    raise AssertionError("the page posted no lookup")


HITS = "document.querySelectorAll('#results .hit').length"


@in_chromium
def test_enter_right_after_typing_looks_up_what_you_typed_not_the_results_before(cfg, live, browser):
    import time

    base, queue = live
    index_songs(cfg, [("eagles", "hotel-california", 9), ("eagles", "desperado", 3), ("eagles", "take-it-easy", 2)])
    browser.open(base + "/lookup")
    browser.type("eagles")
    assert browser.wait(f"{HITS} > 0")
    # An artist's name alone: the artist comes first, its most tabbed song said.
    assert browser.js("document.querySelector('#results .hit .row-title').textContent") == "Eagles"
    assert "Hotel California" in browser.js("document.querySelector('#results .artist-hit').textContent")
    browser.type(" desperado")
    browser.js("document.getElementById('q').dispatchEvent(new KeyboardEvent('keydown', "
               "{ key: 'Enter', keyCode: 229, isComposing: true, bubbles: true, cancelable: true }))")
    time.sleep(0.5)
    assert queue.snapshot() == []  # the Enter that ends a pinyin word is still typing
    browser.press("Enter")  # at once: the results on the screen are still the ones for "eagles"
    args = posted(queue)
    assert args[-2:] == ("Eagles", "Desperado"), args


@in_chromium
def test_a_page_left_open_across_a_restart_says_to_reload_it(cfg, browser):
    queue = JobQueue(FakeGet(cfg))
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # stops within 10 ms
    try:
        index_songs(cfg, [("radiohead", "creep", 2)])
        browser.open(f"http://127.0.0.1:{server.server_address[1]}/lookup")
        app.csrf = "the restarted server's"  # the page still holds the old form token
        browser.type("creep")
        assert browser.wait(f"{HITS} > 0")
        browser.click("#results .hit button.primary")
        assert browser.wait("/reload/i.test(document.getElementById('said').textContent)")
        said = browser.js("document.getElementById('said').textContent")
        link = browser.js("[...document.querySelectorAll('#files a')].map(a => a.textContent).join()")
    finally:
        server.shutdown()
        server.server_close()
    assert "older than the server" in said and "Unexpected token" not in said
    assert link == "Reload the page"
    assert queue.snapshot() == []


@in_chromium
def test_your_librarys_song_found_on_ug_under_another_name_is_looked_up_as_itself(cfg, live, browser):
    from caracole.songs import update_song

    from conftest import add_song

    base, queue = live
    index_songs(cfg, [("acdc", "back-in-black", 4)])
    conn = db.connect(cfg.db_path)
    acdc = add_song(conn, "AC/DC", "Back In Black")  # its line taken off wanted.txt since
    update_song(conn, acdc.id, match_decision="accept", match_artist_key="acdc", match_song_key="back-in-black")
    conn.close()
    browser.open(base + "/lookup")
    browser.type("back in black")
    assert browser.wait("[...document.querySelectorAll('#results .hit button')].some(b => /again/.test(b.textContent))")
    browser.click("#results .hit:last-child button.primary")
    args = posted(queue)
    assert args[-3:] == ("--", "AC/DC", "Back In Black") and "--ug=acdc/back-in-black" in args
    assert not cfg.wanted_file.exists()  # no second song, and no line back for it


@in_chromium
def test_the_results_are_the_librarys_rows_and_a_song_you_have_opens_its_viewer(cfg, live, browser):
    from helpers.rendered import rendered_song

    base, queue = live
    conn = db.connect(cfg.db_path)
    rendered_song(conn, cfg)  # Soda Stereo - De Música Ligera, its viewer the one caracole wrote
    conn.close()
    index_songs(cfg, [("soda-stereo", "de-musica-ligera", 2)])
    browser.open(base + "/lookup")
    browser.type("musica ligera")
    assert browser.wait(f"{HITS} >= 2")
    # index.html's own row renderer and source marks (library_page.ROWS_SCRIPT): one look for every list.
    assert browser.js("Object.keys(window.caracole).sort().join()") == "icons,resultRow,sourceMark"
    assert browser.js("document.querySelectorAll('#results .rows > article.row.hit').length") >= 2
    marks = browser.js("[...document.querySelectorAll('#results .hit > .source')].map(m => m.dataset.source)")
    assert marks == ["ug", "ug"]  # your song's sheet came from UG, and so does the UG song
    main = browser.js("document.querySelector('#results .hit .row-action .primary').getAttribute('href')")
    assert main == "Soda%20Stereo/De%20M%C3%BAsica%20Ligera/sheet.html"
    # Its title opens the same, as in index.html; an Ultimate Guitar song's title is no link: it gets it, as Get it does.
    titles = browser.js("[...document.querySelectorAll('#results .hit .title-link')].map(a => a.getAttribute('href'))")
    assert titles == [main]
    browser.press("Enter")  # the first result: your song, opened as its card opens it
    assert browser.wait("location.pathname.endsWith('/sheet.html')")
    assert browser.wait("document.querySelector('h1') && document.querySelector('h1').textContent === "
                        "'De Música Ligera'")
    assert queue.snapshot() == []  # opening it asked for nothing


# The page's fetch, each POST noted (its path and form) and never sent.
NOTE_POSTS = ("(() => { window.posts = []; const real = window.fetch; window.fetch = (url, init) => { "
              "if (init && init.method === 'POST') { window.posts.push([String(url), String(init.body)]); "
              "return new Promise(() => {}); } return real(url, init); }; })()")


@in_chromium
def test_a_songs_name_looks_it_up_as_its_get_it_does(cfg, live, browser):
    base, queue = live
    index_songs(cfg, [("radiohead", "creep", 3)])
    pressed = {}
    for what in ("get it", "name"):
        browser.js("window.before = true")
        browser.open(base + "/lookup")
        assert browser.wait("!window.before")
        browser.type("creep")
        assert browser.wait("!!document.querySelector(\"#results .hit[data-ug='radiohead/creep']\")")
        browser.js(NOTE_POSTS)
        hit = "#results .hit[data-ug='radiohead/creep']"
        browser.click(f"{hit} .row-title button.title-get" if what == "name" else f"{hit} .row-action button")
        assert browser.wait("window.posts.length === 1 && document.getElementById('reader-title').textContent === "
                            "'Radiohead - Creep'")
        pressed[what] = browser.js("window.posts")
    assert pressed["name"] == pressed["get it"] and pressed["name"][0][0] == "/lookup"
    name = "document.querySelector(\"#results .hit[data-ug='radiohead/creep'] .row-title button\")"
    assert browser.js(f"{name}.getAttribute('aria-label')") == "Fetch Radiohead - Creep"
    assert browser.js(f"{name}.closest('h2').textContent") == "Creep"
    assert queue.snapshot() == []  # noted, never sent


ARTIST_NAME = "(document.querySelector('#results .artist-head h2') || {}).textContent"


@in_chromium
def test_enter_on_an_artists_name_lists_their_songs_and_asks_for_nothing(cfg, live, browser):
    base, queue = live
    index_songs(cfg, [("eagles", "hotel-california", 9), ("eagles", "desperado", 3), ("third-day", "eagles", 2)])
    browser.open(base + "/lookup")
    browser.type("eagles")
    assert browser.wait(f"{HITS} > 0")
    browser.press("Enter")
    assert browser.wait(f"{ARTIST_NAME} === 'Eagles'")
    titles = browser.js("[...document.querySelectorAll('#results .hit .row-title')].map(t => t.textContent)")
    assert titles == ["Hotel California", "Desperado"]  # theirs, the most tabbed first: not Third Day's Eagles
    # In words under the box, in place of the search's marks: what is listed is no longer the search's answer.
    assert browser.js("document.getElementById('status').textContent") == "Eagles: 2 songs."
    assert browser.js("document.getElementById('status').getBoundingClientRect().width") > 1
    assert browser.js("document.getElementById('bar-counts').checkVisibility()") is False
    browser.press("Enter")  # again: still nothing asked for
    import time

    time.sleep(0.5)
    assert queue.snapshot() == []
    browser.click("#results .artist-head button")  # All results
    assert browser.wait("document.querySelector('#results .artist-hit') !== null")
    assert browser.js("document.activeElement.id") == "q"
    assert browser.wait("document.getElementById('bar-counts').checkVisibility()")  # the search's marks again
    # Ultimate Guitar's mark counts its songs: the Eagles' two, and Third Day's Eagles.
    assert browser.js("document.querySelector('#bar-counts li[data-source=ug]').dataset.n") == "3"


@in_chromium
def test_the_songs_of_an_artist_row_can_be_listed_and_got(cfg, live, browser):
    base, queue = live
    index_songs(cfg, [("wonderwall", "in-april", 2), ("oasis", "wonderwall", 9), ("ryan-adams", "wonderwall", 3)]
                + [("wonderwall", f"song-{n:02d}", 1) for n in range(60)])
    browser.open(base + "/lookup")
    browser.type("wonderwall")
    assert browser.wait(f"{HITS} > 0")
    rows = browser.js("[...document.querySelectorAll('#results .hit .row-title')].map(t => t.textContent)")
    assert rows == ["Wonderwall", "Wonderwall", "Wonderwall"] and browser.js(
        "[...document.querySelectorAll('#results .hit')].pop().classList.contains('artist-hit')")  # after the songs
    browser.click("#results .artist-hit button.primary")  # Songs
    assert browser.wait(f"{ARTIST_NAME} === 'Wonderwall'")
    assert browser.js("document.activeElement.textContent") == "Wonderwall"  # the list's heading, for a reader
    assert browser.js(HITS) == 50 and browser.js("document.querySelector('.more-songs button').textContent") == (
        "Show more (11 left)")
    browser.click(".more-songs button")
    assert browser.wait(f"{HITS} === 61 && !document.querySelector('.more-songs')")
    browser.click("#results .hit button.primary")  # its most tabbed song, In April: looked up now
    args = posted(queue)
    assert args[-2:] == ("Wonderwall", "In April") and "--ug=wonderwall/in-april" in args


@in_chromium
def test_enter_with_no_clear_best_asks_for_nothing_and_says_so(cfg, live, browser):
    import time

    base, queue = live
    index_songs(cfg, [("radiohead", "karma-police", 3)])
    browser.open(base + "/lookup")
    browser.type("police karma")
    assert browser.wait(f"{HITS} > 0")
    browser.press("Enter")
    assert browser.wait("/Nothing stands out/.test(document.getElementById('status').textContent)")
    # Said in words beside the marks, which stay: the answer does.
    assert browser.js("document.getElementById('status').getBoundingClientRect().width") > 1
    assert browser.js("document.getElementById('bar-counts').checkVisibility()")
    time.sleep(0.5)
    assert queue.snapshot() == []


class Held:
    """The lookup page on a socket, whose answers to ``target`` wait until the test lets them go (``go``): a slow
    network, a poll or a sheet on its way. ``asked`` notes each request, and ``answered`` each held one sent."""

    def __init__(self, cfg, queue, target):
        import time

        self.go = threading.Event()
        self.asked: list[tuple[float, str]] = []
        self.answered: list[float] = []
        app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
        real = app.handle

        def handle(request):
            self.asked.append((time.monotonic(), request.target))
            if request.target != target:
                return real(request)
            self.go.wait(20)
            try:
                return real(request)
            finally:
                self.answered.append(time.monotonic())

        app.handle = handle
        self.server = make_server(app, "127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def polls(self, target, since=0.0):
        return sum(1 for at, asked in self.asked if asked == target and at > since)

    def until(self, check, timeout=10.0):
        import time

        deadline = time.monotonic() + timeout
        while not check():
            assert time.monotonic() < deadline, self.asked
            time.sleep(0.02)

    def close(self):
        self.go.set()
        self.server.shutdown()
        self.server.server_close()


ASKS_BY_NAME = ("(() => { const f = document.getElementById('by-name'); f.artist.value = 'Soda Stereo'; "
                "f.title.value = 'Musica Ligera'; f.requestSubmit(); })()")
TITLE = "document.getElementById('reader-title').textContent"


@in_chromium
def test_a_new_lookup_stops_following_the_one_before_even_with_its_answer_on_the_way(cfg, browser):
    # Job 1 waits in the queue, the page following it; its poll is on its way (a phone's slow Wi-Fi) when you look
    # another song up. Its answer, come late, is the old request's: the reader stays on the new one, and job 1 is
    # never asked about again.
    queue = JobQueue(FakeGet(cfg))  # never started: every job waits
    queue.submit("Fetch Radiohead - Creep", "radiohead/creep", lookup_steps("Radiohead", "Creep"), fetching=True,
                 display="Radiohead - Creep", song_id=1)
    held = Held(cfg, queue, "/api/jobs/1")
    try:
        browser.open(held.base + "/lookup?job=1")
        held.until(lambda: held.polls("/api/jobs/1"))  # its poll is on its way
        browser.js(ASKS_BY_NAME)
        assert browser.wait(f"{TITLE} === 'Soda Stereo - Musica Ligera'")
        held.until(lambda: held.polls("/api/jobs/2") >= 1)
        held.go.set()
        held.until(lambda: held.answered)
        heard = held.answered[0]
        held.until(lambda: held.polls("/api/jobs/2", since=heard) >= 3)  # the page has gone on a while since
        assert browser.js(TITLE) == "Soda Stereo - Musica Ligera"
        assert browser.js("document.getElementById('said').textContent") == "Waiting for the one before…"
        assert held.polls("/api/jobs/1", since=heard) == 0, held.asked
    finally:
        held.close()


@in_chromium
def test_a_new_lookup_never_shows_the_sheet_of_the_one_before_come_late(cfg, browser):
    queue = JobQueue(FakeGet(cfg))
    queue.submit("Fetch Radiohead - Creep", "radiohead/creep", lookup_steps("Radiohead", "Creep"), fetching=True,
                 display="Radiohead - Creep")
    queue.run_pending()  # Creep's sheet is kept: the page reads it once it follows job 1
    held = Held(cfg, queue, "/Radiohead/Creep/sheet.txt")
    try:
        browser.open(held.base + "/lookup?job=1")
        held.until(lambda: held.polls("/Radiohead/Creep/sheet.txt"))  # its sheet is on its way
        browser.js(ASKS_BY_NAME)
        assert browser.wait(f"{TITLE} === 'Soda Stereo - Musica Ligera'")
        held.go.set()
        held.until(lambda: held.answered)
        held.until(lambda: held.polls("/api/jobs/2", since=held.answered[0]) >= 2)
        assert browser.js(TITLE) == "Soda Stereo - Musica Ligera"
        assert browser.js("[document.getElementById('sheet').hidden, document.getElementById('sheet').textContent]") \
            == [True, ""]
    finally:
        held.close()
