"""A library page shown again (the page-transitions spec's D4; library.js ``shownAgain``, requests.js), in Chromium,
through caracole serve: a page the browser restores alive from its back/forward cache (``pageshow`` ``persisted``)
asks its requests at once, with the library's token (``/jobs.json?page=1``), and a page drawn again from the browser's
HTTP cache by a Back (a ``back_forward`` load) asks the token once; either one loads again where the token says the
library moved on, or where the server no longer knows its form token (it restarted while the sheet showed), and the
browser keeps the reader's place through that reload. A restored page that sent requests of its own keeps what it is
(they move the token, and its poll has caught up with them). One reload a showing at most: the reloaded page
(``reload``) asks nothing. The file on disk, and a load or a reload, ask nothing.

The library is test_viewer_back's (60 songs, one with a sheet); each document's ``pageshow`` is noted, in the tab's
sessionStorage, as its navigation's type and whether it was restored."""

from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import UTC, datetime

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.library_search import into_sites
from helpers.viewer_pages import back
from test_viewer_back import LIBRARY_AGAIN, NAVIGATION, SHEET_SONG, library, link_of, opened_library, to_the_sheet

from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides, override_key
from caracole.songs import find_song, update_song
from caracole.web.app import Response, WebApp
from caracole.web.jobs import JobQueue, lookup_steps
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

pytestmark = CHROMIUM_MARKS

NO_CACHE = "--disable-back-forward-cache"  # a Back draws the library from the HTTP cache, as a WebView that let it go
# Each library document's pageshow, "<navigation type>:<persisted>", in the order shown, kept across its reloads.
SHOWS = """addEventListener('pageshow', (e) => {
  if (!['/', '/index.html'].includes(location.pathname)) return;
  let type = 'none';
  try { type = performance.getEntriesByType('navigation')[0].type; } catch (err) {}
  const shown = JSON.parse(sessionStorage.getItem('shows') || '[]').concat(type + ':' + e.persisted);
  sessionStorage.setItem('shows', JSON.stringify(shown));
});
addEventListener('pagehide', () => {
  if (!['/', '/index.html'].includes(location.pathname)) return;
  sessionStorage.setItem('left', JSON.stringify(JSON.parse(sessionStorage.getItem('left') || '[]').concat(scrollY)));
});"""
SHOWN = "JSON.parse(sessionStorage.getItem('shows') || '[]')"
LEFT = "JSON.parse(sessionStorage.getItem('left') || '[]')"  # where each library document was as it went, in order
# Every fetch a library page sends, by its address, in the document's window.
FETCHES = """if (['/', '/index.html'].includes(location.pathname) || location.protocol === 'file:') {
  const send = window.fetch;
  window.fetched = [];
  window.fetch = (what, ...rest) => { window.fetched.push(String(what)); return send(what, ...rest); };
}"""
SLOW = {"poll": 60000}  # the page's poll, far off: what comes at once comes from a showing, never from a poll's turn
FILLER = ("Artist 05", "Song 05")
LINE = f"""(() => {{ const line = [...document.querySelectorAll('#list article')]
  .find((a) => a.querySelector('h3') && a.querySelector('h3').textContent === {json.dumps(FILLER[1])});
  const p = line && line.querySelector('.progress'); return p ? p.textContent : null; }})()"""


class Served:
    """caracole serve on a free port, for the test to change under the page: its app, what it was asked (each
    target, in order), with ``moving`` a token in ``/jobs.json?page=1`` that is another at every answer, and with
    ``failing`` that ask answered 500."""

    def __init__(self, cfg, queue: JobQueue, *, timers: dict | None = None, moving: bool = False,
                 failing: bool = False):
        self.app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers=timers)
        self.asked: list[str] = []
        answer = self.app.handle

        def handle(request):
            self.asked.append(request.target)
            if failing and request.target.startswith("/jobs.json") and "page=1" in request.target:
                return Response(500, b'{"error": "boom"}', [("Content-Type", "application/json")],
                                data={"error": "boom"})
            response = answer(request)
            if moving and request.target.startswith("/jobs.json") and "page=1" in request.target:
                said = json.loads(response.body)
                said["page"] = secrets.token_hex(8)
                response.body = json.dumps(said).encode()
            return response

        self.app.handle = handle
        queue.start()
        self.server = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"

    def count(self, since: int, test) -> int:
        return sum(1 for target in self.asked[since:] if test(target))

    def close(self) -> None:
        self.app.queue.stop()
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def serving(conn, cfg):
    """``serving(queue, **options)``: test_viewer_back's library served (``Served``); shut down after the test."""
    library(conn, cfg)
    started = []

    def start(queue: JobQueue | None = None, **options) -> Served:
        served = Served(cfg, queue or JobQueue(lambda args, emit: 0), **options)
        started.append(served)
        return served

    yield start
    for served in started:
        served.close()


def browser(tmp_path, *args: str) -> Browser:
    try:
        page = Browser(tmp_path / "chrome", width=390, height=844, mobile=True, args=args)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.send("Page.addScriptToEvaluateOnNewDocument", source=SHOWS)
    page.send("Page.addScriptToEvaluateOnNewDocument", source=FETCHES)
    return page


def page_asks(target: str) -> bool:
    return target.startswith("/jobs.json") and "page=1" in target


def library_loads(target: str) -> bool:
    return target.split("#")[0].split("?")[0] in ("/", "/index.html")


def songs_status(page: Browser, title: str) -> str:
    return page.js(f"""JSON.parse(document.getElementById('songs').textContent).songs
      .find((s) => s.title === {json.dumps(title)}).status""")


def filler(conn):
    song = find_song(conn, override_key(" - ".join(FILLER)))
    assert song is not None
    return song


def held_lookup(conn, served: Served, go: threading.Event):
    """A lookup of FILLER queued and running until ``go`` is set: its job."""
    song = filler(conn)
    job, _ = served.app.queue.submit(f"Fetch {FILLER[0]} - {FILLER[1]}", song.key, lookup_steps(*FILLER),
                                     fetching=True, display=f"{FILLER[0]} - {FILLER[1]}", song_id=song.id)
    deadline = time.monotonic() + 10
    while served.app.queue.job(job.id).state != "running":
        assert time.monotonic() < deadline
        time.sleep(0.02)
    return job


def ended(served: Served, job_id: int) -> None:
    deadline = time.monotonic() + 10
    while served.app.queue.job(job_id).state in ("queued", "running"):
        assert time.monotonic() < deadline
        time.sleep(0.02)


def kept_its_place(page: Browser) -> None:
    """The page loaded again where the page shown again was as it reloaded (its place, as the browser put it back: the
    reader's), well down the list."""
    left = page.js(LEFT)[-1]
    assert left > 500, page.js(LEFT)
    assert page.wait(f"Math.abs(window.scrollY - {left}) < 2"), (page.js("window.scrollY"), page.js(LEFT))


def settled(page: Browser, served: Served, seconds: float = 1.0) -> None:
    """A moment for anything the page would still do of itself (a reload, a second ask)."""
    time.sleep(seconds)
    assert page.wait(LIBRARY_AGAIN)


# --- drawn again from the HTTP cache by a Back ------------------------------------------------------------------------


def test_a_page_shown_again_from_the_cache_reloads_when_the_library_changed(conn, serving, tmp_path):
    served = serving()
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        to_the_sheet(page)
        song = filler(conn)
        update_song(conn, song.id, status="ignored")  # the nightly run, a sync, another tab: no request of this page
        conn.commit()
        since = len(served.asked)
        back(page)
        assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
        assert page.js(SHOWN) == ["navigate:false", "back_forward:false", "reload:false"]
        assert songs_status(page, FILLER[1]) == "ignored"
        kept_its_place(page)
        settled(page, served)
        assert served.count(since, page_asks) == 1  # the reloaded page asks nothing
        assert page.js(SHOWN) == ["navigate:false", "back_forward:false", "reload:false"]


def test_a_page_shown_again_with_nothing_changed_stays(serving, tmp_path):
    served = serving()
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        to_the_sheet(page)
        since = len(served.asked)
        back(page)
        assert page.wait(LIBRARY_AGAIN)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served)
        assert page.js(SHOWN) == ["navigate:false", "back_forward:false"]
        assert page.js(NAVIGATION) == "back_forward"
        assert served.count(since, page_asks) == 1


def test_a_server_whose_token_moves_at_every_answer_reloads_the_page_once(serving, tmp_path):
    served = serving(moving=True)
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        to_the_sheet(page)
        since = len(served.asked)
        back(page)
        assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}")
        kept_its_place(page)
        settled(page, served, 1.5)
        assert page.js(SHOWN) == ["navigate:false", "back_forward:false", "reload:false"]
        assert served.count(since, page_asks) == 1
        assert served.count(since, library_loads) <= 2  # the Back's (none from the cache, or one), and the reload


def test_a_load_and_a_reload_ask_nothing(serving, tmp_path):
    served = serving()
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        page.leave("location.reload()")
        assert page.wait(LIBRARY_AGAIN)
        settled(page, served, 0.5)
        assert page.js(SHOWN) == ["navigate:false", "reload:false"]
        assert served.count(0, page_asks) == 0


def test_the_file_page_asks_nothing(conn, cfg, tmp_path):
    library(conn, cfg)
    index = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), datetime.now(UTC)), conn)
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, index.as_uri())
        page.click(link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')"))
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        back(page)
        assert page.wait("location.pathname.endsWith('/index.html') && document.readyState === 'complete'")
        assert page.js(NAVIGATION) == "back_forward"
        time.sleep(0.5)
        assert page.js("window.fetched") == []
        assert page.js(NAVIGATION) == "back_forward"


# --- restored alive from the back/forward cache -----------------------------------------------------------------------


def restored(page: Browser) -> None:
    """The library come back alive: its document the one left, its pageshow persisted."""
    assert page.wait(LIBRARY_AGAIN)
    assert page.js("window.caracoleLeftHere === true"), "the library wasn't restored from the back/forward cache"
    assert page.js(SHOWN)[-1].endswith(":true"), page.js(SHOWN)


def held(go: threading.Event):
    """A runner whose commands run until ``go`` is set."""
    def runner(args, emit):
        go.wait(30)
        return 0

    return runner


def followed_here(page: Browser, job_id: int) -> None:
    """The job followed by the page as one it asked for itself (``caracoleLibrary.track``, as its forms and the
    Songbooks tab do), its view read as the page's poll reads it."""
    page.js(f"""fetch('jobs.json?jobs={job_id}', {{ headers: {{ Accept: 'application/json',
      'X-Caracole-Form-Token': 'tok' }} }}).then((r) => r.json())
      .then((b) => window.caracoleLibrary.track(b.jobs.find((v) => v.id === {job_id})))""")
    assert page.wait(f"{LINE} !== null")


# Whether the page ever says the server can't answer, on the list or in the Requests tab, kept across its reload.
SAID = """new MutationObserver(() => { const t = document.body.innerText;
  if (t.includes('Reload it') || t.includes('Reload the page')) sessionStorage.setItem('said', 'yes'); })
  .observe(document.body, { subtree: true, childList: true, characterData: true })"""


def test_a_restored_page_asks_its_jobs_at_once(conn, serving, tmp_path):
    """Its own request still running as it left, over while it was away: its line says so at once, with one ask, and
    the page is kept (the request moved the token). (The jobs asked at once on a restore were asked so before this
    work too, by visibilitychange; what this pins is the one ask, with the token, and no reload.)"""
    go = threading.Event()
    served = serving(JobQueue(held(go)), timers=SLOW)
    try:
        with browser(tmp_path) as page:
            opened_library(page, served.url)
            job = held_lookup(conn, served, go)
            followed_here(page, job.id)
            running = page.js(LINE)
            page.js("window.caracoleLeftHere = true")
            to_the_sheet(page)
            go.set()
            ended(served, job.id)
            since = len(served.asked)
            back(page)
            restored(page)
            assert page.wait(f"{LINE} !== {json.dumps(running)}", 2.0), page.js(LINE)
            settled(page, served, 0.5)
            assert page.js("window.caracoleLeftHere === true")  # its own request moved the token: no reload for it
            assert served.count(since, page_asks) == 1
            assert served.count(since, lambda t: t.startswith("/jobs.json")) == 1  # its visibilitychange's poll too
    finally:
        go.set()


def test_a_restored_page_whose_own_request_ended_before_it_left_reloads_on_a_change_elsewhere(conn, serving,
                                                                                              tmp_path):
    go = threading.Event()
    served = serving(JobQueue(held(go)))
    try:
        with browser(tmp_path) as page:
            opened_library(page, served.url)
            job = held_lookup(conn, served, go)
            followed_here(page, job.id)
            running = page.js(LINE)
            go.set()
            ended(served, job.id)
            assert page.wait(f"{LINE} !== {json.dumps(running)}", 10)  # its poll saw it over, here
            page.js("window.caracoleLeftHere = true")
            to_the_sheet(page)
            update_song(conn, filler(conn).id, status="ignored")  # elsewhere
            conn.commit()
            back(page)
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert page.js(SHOWN) == ["navigate:false", "navigate:true", "reload:false"]
            assert songs_status(page, FILLER[1]) == "ignored"
            kept_its_place(page)
    finally:
        go.set()


def test_a_restored_page_whose_job_from_elsewhere_ended_reloads(conn, serving, tmp_path):
    """A job busy as the page loaded (another tab's, the phone's, the queue's) is no request of the page's: over
    while it was away, it moved the token, and the page loads again."""
    go = threading.Event()
    served = serving(JobQueue(held(go)), timers=SLOW)
    try:
        job = held_lookup(conn, served, go)
        with browser(tmp_path) as page:
            opened_library(page, served.url)
            assert page.wait(f"{LINE} !== null")  # followed on its line, from the page's own data
            to_the_sheet(page)
            go.set()
            ended(served, job.id)
            back(page)
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert page.js(SHOWN) == ["navigate:false", "navigate:true", "reload:false"]
    finally:
        go.set()


@pytest.mark.parametrize(("tab", "args", "shown"), [
    ("", (), "navigate:true"),
    ("#tab=requests", (), "navigate:true"),
    ("#tab=requests", (NO_CACHE,), "back_forward:false"),  # drawn again from the HTTP cache with its old form token
], ids=["list", "requests-tab", "requests-tab-from-the-cache"])
def test_a_restored_page_whose_server_restarted_reloads_once(conn, serving, tmp_path, tab, args, shown):
    go = threading.Event()
    served = serving(JobQueue(held(go)), timers=SLOW)
    try:
        held_lookup(conn, served, go)
        with browser(tmp_path, *args) as page:
            opened_library(page, served.url + tab)
            assert page.wait(f"{LINE} !== null")
            if tab:
                assert page.wait("document.body.dataset.tab === 'requests'")
                assert page.wait("window.fetched.some((f) => f.startsWith('requests.json'))")
            page.js("window.caracoleLeftHere = true")
            page.js(SAID)
            if tab:  # the list hidden behind the tab: its sheet opened by its address
                link = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
                page.leave(f"location.assign(document.querySelector('{link}').href)")
                assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
            else:
                to_the_sheet(page)
            served.app.csrf = "restarted"  # its form token another, as caracole serve's after a restart
            since = len(served.asked)
            back(page)
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert page.js(SHOWN) == ["navigate:false", shown, "reload:false"]
            if not tab:
                kept_its_place(page)
            settled(page, served)
            assert page.js(SHOWN) == ["navigate:false", shown, "reload:false"]  # once
            assert served.count(since, library_loads) == 1
            assert page.js("sessionStorage.getItem('said')") is None  # never "can't answer: reload the page"
            if tab:
                assert served.count(since, lambda t: t.startswith("/requests.json")) >= 1  # the tab asked, restored
    finally:
        go.set()


def test_a_failed_ask_neither_reloads_nor_says_anything(conn, serving, tmp_path):
    served = serving(failing=True)  # /jobs.json?page=1 answered 500, once a showing asks it
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        page.js(SAID.replace("'said'", "'failed'").replace(
            "t.includes('Reload it') || t.includes('Reload the page')",
            "t.includes('answered 500') || t.includes('No answer') || t.includes('boom')"))
        to_the_sheet(page)
        update_song(conn, filler(conn).id, status="ignored")
        conn.commit()
        since = len(served.asked)
        back(page)
        assert page.wait(LIBRARY_AGAIN)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served)
        assert served.count(since, page_asks) == 1
        assert page.js(SHOWN) == ["navigate:false", "back_forward:false"]  # no reload
        said = "['answered 500', 'No answer', 'boom'].some((w) => document.body.innerText.includes(w))"
        assert page.js(said) is False  # the words as shown, not the inline scripts' text
        assert page.js("sessionStorage.getItem('failed')") is None  # nor said for a moment, on either document


def test_a_restored_page_whose_library_changed_reloads(conn, serving, tmp_path):
    served = serving()
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        page.js("window.caracoleLeftHere = true")
        to_the_sheet(page)
        song = filler(conn)
        update_song(conn, song.id, status="ignored")  # no request of this page's
        conn.commit()
        back(page)
        assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
        assert page.js(SHOWN) == ["navigate:false", "navigate:true", "reload:false"]
        assert songs_status(page, FILLER[1]) == "ignored"
        kept_its_place(page)


def test_a_restored_page_with_nothing_changed_stays(serving, tmp_path):
    served = serving()
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        page.js("window.caracoleLeftHere = true")
        to_the_sheet(page)
        since = len(served.asked)
        back(page)
        restored(page)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served)
        assert page.js("window.caracoleLeftHere === true")
        assert page.js(SHOWN) == ["navigate:false", "navigate:true"]
        assert served.count(since, page_asks) == 1
        assert served.count(since, library_loads) == 0


def test_a_restored_requests_tab_asks_its_requests_once_at_once(serving, tmp_path):
    served = serving(timers={"idle": 60000, "poll": 60000})
    with browser(tmp_path) as page:
        opened_library(page, served.url + "#tab=requests")
        assert page.wait("document.body.dataset.tab === 'requests'")
        assert page.wait("window.fetched.some((f) => f.startsWith('requests.json'))")
        page.js("window.caracoleLeftHere = true")
        page.leave(f"location.assign({json.dumps(served.url + 'Lantern/Pine%20Needles/sheet.html')})")
        assert page.wait("location.pathname.endsWith('/sheet.html')")
        since = len(served.asked)
        back(page)
        restored(page)
        settled(page, served, 0.5)
        assert served.count(since, lambda t: t.startswith("/requests.json")) == 1


@pytest.mark.parametrize("order", [("pageshow", "visibilitychange"), ("visibilitychange", "pageshow")])
def test_a_restored_requests_tab_asks_once_whichever_of_its_two_events_comes_first(serving, tmp_path, order):
    """A showing asks the Requests tab's requests once, whether its pageshow or its visibilitychange comes first (the
    order a browser gives them is its own)."""
    served = serving(timers={"idle": 60000, "poll": 60000})
    with browser(tmp_path) as page:
        opened_library(page, served.url + "#tab=requests")
        assert page.wait("document.body.dataset.tab === 'requests'")
        assert page.wait("window.fetched.some((f) => f.startsWith('requests.json'))")
        settled(page, served, 0.5)
        since = len(served.asked)
        page.js(f"""(() => {{
          dispatchEvent(new PageTransitionEvent('pagehide', {{ persisted: true }}));
          for (const kind of {json.dumps(list(order))}) {{
            if (kind === 'pageshow') dispatchEvent(new PageTransitionEvent('pageshow', {{ persisted: true }}));
            else document.dispatchEvent(new Event('visibilitychange'));
          }}
        }})()""")
        settled(page, served, 1.0)
        assert served.count(since, lambda t: t.startswith("/requests.json")) == 1, order


def test_a_page_shown_again_whose_server_restarted_much_later_says_so_in_the_requests_tab(serving, tmp_path):
    """A page restored alive, its showing's ask answered (nothing changed), its Requests tab never shown: a 403 there much
    later, its server restarted meanwhile, is said in its words, as on any page, and loads nothing by itself."""
    served = serving(timers={"idle": 60000, "poll": 60000})
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        page.js("window.caracoleLeftHere = true")
        to_the_sheet(page)
        since = len(served.asked)
        back(page)
        restored(page)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served)
        assert served.count(since, page_asks) == 1
        served.app.csrf = "restarted"  # much later, the server restarted
        page.js("location.hash = '#tab=requests'")
        assert page.wait("document.body.dataset.tab === 'requests'")
        said = "['Reload the page', 'Reload it'].some((w) => document.body.innerText.includes(w))"
        assert page.wait(said), page.js("document.body.innerText")  # the server's words, or the page's own
        settled(page, served)
        assert page.js("window.caracoleLeftHere === true")  # not loaded again
        assert page.js(SHOWN) == ["navigate:false", "navigate:true"]


# --- unsent text ----------------------------------------------------------------------------------------------------

ARTIST = "#sync-address"  # the Sync tab's computer's address, a form's field


@pytest.mark.parametrize(("how", "waits"), [("typed", True), ("focused", False), ("search", False), ("query", False)])
def test_a_restored_page_with_unsent_text_waits_for_its_next_showing(conn, serving, tmp_path, how, waits):
    """A page shown again whose library changed is not loaded again while a text field of it holds what the reader
    typed and hasn't sent (the Sync tab's address): it catches up at its next showing once none does. A field that only
    has the focus doesn't count, nor does a query box (type search): the library's own, whose words are in the page's
    address, which a reload keeps, or one like the Songbooks tab's Add a song, which keeps its query."""
    served = serving()
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        link = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        sheet = page.js(f"document.querySelector('{link}').href")
        if how == "search":
            page.js("document.getElementById('q').focus()")
            page.type("Pine")
            page.js("document.activeElement.blur()")
        elif how == "query":  # a query box of its own, as songbooks.js's #add-q: type search, in no form
            page.js("""(() => { const box = document.body.insertBefore(document.createElement('input'),
              document.body.firstChild); box.type = 'search'; box.id = 'test-query'; box.focus(); })()""")
            page.type("Muse")
            assert page.js("document.getElementById('test-query').value") == "Muse"
            page.js("document.activeElement.blur()")
        else:
            page.js("location.hash = '#tab=sync'")
            assert page.wait("document.body.dataset.tab === 'sync'")
            page.js(f"document.querySelector('{ARTIST}').value = ''; document.querySelector('{ARTIST}').focus()")
            assert page.js(f"document.activeElement === document.querySelector('{ARTIST}')")
            if how == "typed":
                page.type("Muse")
                assert page.js(f"document.querySelector('{ARTIST}').value") == "Muse"
                page.js("document.activeElement.blur()")
        page.js("window.caracoleLeftHere = true")
        page.leave(f"location.assign({json.dumps(sheet)})")
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        update_song(conn, filler(conn).id, status="ignored")  # elsewhere
        conn.commit()
        back(page)
        if not waits:
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert page.js(SHOWN) == ["navigate:false", "navigate:true", "reload:false"]
            return
        restored(page)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served)
        assert page.js("window.caracoleLeftHere === true")  # kept, with what was typed
        assert page.js(SHOWN) == ["navigate:false", "navigate:true"]
        assert page.js(f"document.querySelector('{ARTIST}').value") == ("Muse" if how == "typed" else "")
        page.js(f"document.querySelector('{ARTIST}').value = ''; document.activeElement.blur()")  # sent, or let go
        page.leave(f"location.assign({json.dumps(sheet)})")
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        back(page)
        assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
        assert page.js(SHOWN) == ["navigate:false", "navigate:true", "navigate:true", "reload:false"]
        assert songs_status(page, FILLER[1]) == "ignored"


def test_a_request_the_server_refused_keeps_its_typed_text_unsent(conn, serving, tmp_path):
    """The request form sent and refused (its text stays in the box, the refusal said on its line): what was typed is
    still unsent, so a showing whose library changed meanwhile doesn't load the page again over it."""
    served = serving()
    answer = served.app.handle

    def refusing(request):
        if request.method == "POST" and request.target == "/request":
            served.asked.append(request.target)
            return Response(400, b'{"error": "nope"}', [("Content-Type", "application/json")], data={"error": "nope"})
        return answer(request)

    served.app.handle = refusing
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        link = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        sheet = page.js(f"document.querySelector('{link}').href")
        into_sites(page, "Zzyzx Qwv")  # the request form shows under the sites' results
        page.js("document.getElementById('request-box').open = true")
        for name, text in (("artist", "Muse"), ("title", "Hysteria")):
            page.js(f"""(() => {{ const f = document.querySelector('form.request-form input[name={name}]');
              f.value = ''; f.focus(); }})()""")
            page.type(text)
        page.js("document.querySelector('form.request-form button[type=submit]').click()")
        assert page.wait("document.querySelector('#requested .progress') && "
                         "document.querySelector('#requested .progress').textContent.includes('nope')"), \
            (page.js("document.getElementById('requested').innerHTML"), served.asked[-5:])
        assert page.js("document.querySelector('form.request-form input[name=artist]').value") == "Muse"
        page.js("document.activeElement.blur()")
        page.js("window.caracoleLeftHere = true")
        page.leave(f"location.assign({json.dumps(sheet)})")
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        update_song(conn, filler(conn).id, status="ignored")  # elsewhere
        conn.commit()
        back(page)
        assert page.wait("document.readyState === 'complete' && !!window.fetched")
        assert page.js("window.caracoleLeftHere === true"), "the library wasn't restored from the back/forward cache"
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        time.sleep(1.0)  # a moment for a reload the page would still begin
        assert page.wait("document.readyState === 'complete'")
        assert page.js("window.caracoleLeftHere === true")  # kept, with what was typed
        assert page.js(SHOWN) == ["navigate:false", "navigate:true"]
        assert page.js("document.querySelector('form.request-form input[name=artist]').value") == "Muse"


# --- a removal counting down ------------------------------------------------------------------------------------------

VICTIM = "Song 07"
VICTIMS_LINE = f"""[...document.querySelectorAll('#list article.line')]
  .find((a) => a.querySelector('h3').textContent === {json.dumps(VICTIM)})"""


@pytest.mark.parametrize("changed", [False, True])
def test_a_page_left_with_a_removal_counting_down_undoes_it_and_says_so_on_its_return(conn, serving, tmp_path,
                                                                                     changed):
    """Remove pressed ("Removing in 5 s · Undo"), then a sheet opened within the five seconds: the removal is undone as
    the page goes (``pagehide``), never sent minutes later on a page nobody looks at, nor dropped without a word by
    the catch-up's reload. On the page's return its line says "Not removed", the song is there and Remove can be
    pressed again; a library changed meanwhile is caught up at the next showing, as over unsent text."""
    served = serving()
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        link = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        sheet = page.js(f"document.querySelector('{link}').href")
        assert page.js(f"""(() => {{ const line = {VICTIMS_LINE};
          line.scrollIntoView({{ block: 'center' }}); line.querySelector('.line-more').click(); return true; }})()""")
        assert page.wait("!!document.querySelector('form.remove button')")
        page.js("document.querySelector('form.remove button').click()")
        assert page.wait("document.body.innerText.includes('Removing in')")
        page.js("window.caracoleLeftHere = true")
        page.leave(f"location.assign({json.dumps(sheet)})")
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        if changed:
            update_song(conn, filler(conn).id, status="ignored")  # elsewhere
            conn.commit()
        since = len(served.asked)
        back(page)
        restored(page)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served, 6.5)  # past the five seconds the countdown had left
        assert page.js("window.caracoleLeftHere === true")  # not loaded again over the word
        assert page.js(SHOWN) == ["navigate:false", "navigate:true"]
        assert served.count(since, lambda t: t.startswith("/remove")) == 0
        assert page.js(f"{VICTIMS_LINE}.querySelector('.progress').textContent") == "Not removed"
        assert page.js("document.body.innerText.includes('Removing')") is False
        assert page.js("document.querySelector('form.remove button').disabled") is False
        if changed:  # caught up at the next showing
            page.leave(f"location.assign({json.dumps(sheet)})")
            assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
            back(page)
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert songs_status(page, FILLER[1]) == "ignored"
        assert served.count(since, lambda t: t.startswith("/remove")) == 0


# --- the reader's place drawn on the first frame after a restore ---------------------------------------------------


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    """big_library's library of 300 songs, built once for the module: its index.html's address."""
    from helpers.big_library import build

    return build(tmp_path_factory.mktemp("kept") / "lib", 300).resolve().as_uri()


# A frame of the page's: the promise of the next requestAnimationFrame.
FRAME = "new Promise((done) => requestAnimationFrame(() => done()))"


def kept_page(page: Browser, big: str) -> int:
    """big_library's page, filled, scrolled to its middle, the line at the middle of the window marked test-here: the
    place it is at."""
    opened_library(page, big)
    assert page.wait("document.body.dataset.filled === '1'", 20)
    page.js("scrollTo(0, document.scrollingElement.scrollHeight / 2)")
    page.scroll_settled()
    page.js(f"{FRAME}.then(() => {FRAME})")
    y = page.js("scrollY")
    assert y > 3000
    page.js("""(() => { const line = document.elementFromPoint(innerWidth / 2, innerHeight / 2).closest('article');
      line.id = 'test-here'; })()""")
    return y


HIDE = "dispatchEvent(new PageTransitionEvent('pagehide', { persisted: PERSISTED }))"
SHOW = "dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))"
KEPT = "document.querySelectorAll('#list .cv.kept').length"
HERE_DRAWN = "document.getElementById('test-here').checkVisibility({ contentVisibilityAuto: true })"


def test_a_page_kept_for_a_restore_draws_the_readers_place_on_the_first_frame(big, tmp_path):
    """A page left for the browser's back/forward cache (``pagehide`` persisted) holds the runs of its list near the
    screen laid out (``.cv.kept``, ``content-visibility: visible``) until two frames after the first scroll that lands
    back at its place once it is shown again, so that, shown at its top for a few frames first (a WebView reset it
    before its pageshow, so nothing put it back), the line at the reader's place is drawn on the first frame after the
    app's scroll back. Only the runs near the screen: never the whole list, none on a page left for good (a
    ``pagehide`` not persisted), none when the list has no box (another tab shown); and let go a second after a
    showing that never moved."""
    with browser(tmp_path) as page:
        y = kept_page(page, big)
        runs = page.js("document.querySelectorAll('#list .cv').length")
        page.js(HIDE.replace("PERSISTED", "false"))
        assert page.js(KEPT) == 0  # left for good: nothing held
        page.js(HIDE.replace("PERSISTED", "true"))
        kept = page.js(KEPT)
        assert 0 < kept < runs / 3, (kept, runs)  # the runs near the screen alone
        assert page.js("document.getElementById('test-here').closest('.cv.kept') !== null")
        assert page.js("document.querySelector('#list .cv').classList.contains('kept')") is False  # the top: far
        # At its top already as it is shown, four frames there, then put back at the reader's place by the app.
        drawn = page.js(f"""(async () => {{
          scrollTo(0, 0);
          {SHOW};
          for (let n = 0; n < 4; n++) await {FRAME};
          const held = {KEPT};
          scrollTo(0, {y});
          await {FRAME};
          return [held, {HERE_DRAWN}, {KEPT}];
        }})()""")
        assert drawn == [kept, True, kept]
        page.js(f"{FRAME}.then(() => {FRAME}).then(() => {FRAME})")
        assert page.js(KEPT) == 0  # the browser's again
        # A showing that never moves: let go a second on.
        page.js(HIDE.replace("PERSISTED", "true"))
        page.js(SHOW)
        time.sleep(0.5)
        assert page.js(KEPT) == kept
        assert page.wait(f"{KEPT} === 0", 2)
        # The list hidden behind another tab: nothing measured, nothing held.
        page.js("location.hash = '#tab=songbooks'")
        assert page.wait("document.body.dataset.tab === 'songbooks'")
        assert page.js("document.getElementById('list').getClientRects().length") == 0
        page.js(HIDE.replace("PERSISTED", "true"))
        assert page.js(KEPT) == 0
        page.js(SHOW)


def test_a_restored_page_put_back_at_its_top_goes_back_to_its_place_before_the_frame(big, tmp_path):
    """Shown again at the reader's place, a page the WebView then resets to its top (a scripted scroll to 0 here) is
    put back at that place by its next frame, the line there drawn: once a showing, never after the reader's own touch,
    wheel, key or pointer, and a later reset is left alone (the app re-places a page it finds at the top)."""
    with browser(tmp_path) as page:
        y = kept_page(page, big)
        reset = f"""(async () => {{
          {HIDE.replace("PERSISTED", "true")};
          {SHOW};
          BEFORE
          scrollTo(0, 0);
          await {FRAME};
          return [scrollY, {HERE_DRAWN}];
        }})()"""
        assert page.js(reset.replace("BEFORE", "")) == [y, True]
        page.js(f"scrollTo(0, 0); {FRAME}.then(() => {FRAME})")  # a second reset, later: left alone
        assert page.js("scrollY") == 0
        for touch in ("new TouchEvent('touchstart')", "new WheelEvent('wheel')"):
            page.js(f"scrollTo(0, {y})")
            page.scroll_settled()
            assert page.js(reset.replace("BEFORE", f"dispatchEvent({touch});"))[0] == 0, touch  # the reader's own
        # A place at the top as it is shown: nothing to put back.
        page.js(f"scrollTo(0, 0); {HIDE.replace('PERSISTED', 'true')}; {SHOW}")
        page.js(f"scrollTo(0, 0); {FRAME}.then(() => {FRAME})")
        assert page.js("scrollY") == 0
