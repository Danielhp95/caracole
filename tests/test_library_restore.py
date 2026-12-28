"""A library page shown again (the page-transitions spec's D4; library.js ``shownAgain``, requests.js), in Chromium,
through caracole serve: a page the browser restores alive from its back/forward cache (``pageshow`` ``persisted``)
asks its requests at once, with the library's token (``/jobs.json?page=1``), and a page drawn again from the browser's
HTTP cache by a Back (a ``back_forward`` load) asks the token once; either one loads again where the token says the
library moved on, or where the server no longer knows its form token (it restarted while the sheet showed), and the
browser keeps the reader's place through that reload. A restored page that sent requests of its own keeps what it is
(they move the token, and its poll has caught up with them). One reload a showing at most: the reloaded page
(``reload``) asks nothing. The file on disk, and a load or a reload, ask nothing. A page nobody left asks its token
when it is told to (``caracoleLibrary.check``): a sync over, or the app's Settings closed over it.

The library is test_viewer_back's (60 songs, one with a sheet); each document's ``pageshow`` is noted, in the tab's
sessionStorage, as its navigation's type and whether it was restored."""

from __future__ import annotations

import json
import re
import secrets
import threading
import time

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.library_search import into_sites
from helpers.viewer_pages import back
from test_viewer_back import LIBRARY_AGAIN, NAVIGATION, SHEET_SONG, library, link_of, opened_library, to_the_sheet

from caracole import pages_design
from caracole.db import kv_set
from caracole.get import progress_line
from caracole.overrides import override_key
from caracole.songs import find_song, update_song
from caracole.web.app import Response, WebApp
from caracole.web.jobs import JobQueue, lookup_steps
from caracole.web.pages_routes import REDRAW, redraw_steps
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
    target, in order), with ``moving`` a token in ``/jobs.json?page=1`` that is another at every answer, with
    ``failing`` that ask answered 500 (``failing`` times, or always for True), ``holding`` that ask's answer held until
    the event is set, and ``checking`` the first that many library pages saying ``server.check`` as the phone's does
    while it can't yet vouch for its data."""

    def __init__(self, cfg, queue: JobQueue, *, timers: dict | None = None, moving: bool = False,
                 failing: bool | int = False, holding: threading.Event | None = None, checking: int = 0):
        self.app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers=timers)
        self.asked: list[str] = []
        answer = self.app.handle

        fails = [failing]
        checks = [checking]

        def handle(request):
            self.asked.append(request.target)
            if page_asks(request.target) and holding is not None:
                holding.wait(30)
            if fails[0] and page_asks(request.target):
                if fails[0] is not True:
                    fails[0] -= 1
                return Response(500, b'{"error": "boom"}', [("Content-Type", "application/json")],
                                data={"error": "boom"})
            response = answer(request)
            if checks[0] and library_loads(request.target) and response.status == 200:
                checks[0] -= 1
                response.body, n = re.subn(rb'("page":\s*"[0-9a-f]+")', rb'\1, "check": true', response.body, count=1)
                assert n == 1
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


def test_a_load_and_a_reload_ask_nothing(serving, tmp_path):
    served = serving()
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        page.leave("location.reload()")
        assert page.wait(LIBRARY_AGAIN)
        settled(page, served, 0.5)
        assert page.js(SHOWN) == ["navigate:false", "reload:false"]
        assert served.count(0, page_asks) == 0


# --- restored alive from the back/forward cache -----------------------------------------------------------------------


def restored(page: Browser) -> None:
    """The library come back alive: its document the one left, its pageshow persisted."""
    assert page.wait(LIBRARY_AGAIN)
    assert page.js("window.caracoleLeftHere === true"), ("the library wasn't restored from the back/forward cache",
                                                        not_cached(page))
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


def redrawing(conn, serving, go, ends):
    """The library served in an older design, so its card asks (after.js), its queue drawing the sheets until ``go``,
    then saying how it ``ends``, a state and its words."""
    kv_set(conn, "render:files:1", "{}")
    kv_set(conn, pages_design.DESIGN_KEY, "1")
    conn.commit()

    def runner(args, emit):  # caracole render --redraw --progress
        go.wait(30)
        emit(progress_line({"stage": "redraw", "state": ends[0], "detail": ends[1]}))
        return 0 if ends[0] == "done" else 1

    return serving(JobQueue(runner), timers=SLOW | {"say": 60_000})


def test_a_restored_page_that_found_a_redraw_running_reloads_and_says_how_it_ended(conn, serving, tmp_path):
    """The sheets being redrawn as the page loads, asked for elsewhere and followed by its card (after.js), and over once
    the page is back, a song changed meanwhile: it was no request of the page's own, so the page loads again for the
    song, and the redraw's end, which that answer alone brings, is said at its foot."""
    go = threading.Event()
    served = redrawing(conn, serving, go, ("done", "Sheets redrawn · 1 song"))
    queue = served.app.queue
    try:
        job, _ = queue.submit("Redraw the sheets", REDRAW, redraw_steps(), display="Redraw the sheets")
        with browser(tmp_path) as page:
            opened_library(page, served.url)
            assert page.wait("document.querySelector('#after [data-what=redraw] button').hidden")
            to_the_sheet(page)
            update_song(conn, filler(conn).id, status="ignored")  # the nightly run, a sync, another tab
            conn.commit()
            go.set()
            ended(served, job.id)
            back(page)
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert songs_status(page, FILLER[1]) == "ignored"
            assert page.wait("!document.getElementById('say-box').hidden")
            assert page.js("document.getElementById('say-text').textContent") == "Sheets redrawn · 1 song"
    finally:
        go.set()


def test_a_page_told_to_check_says_first_how_its_redraw_ended(conn, serving, tmp_path):
    """Redraw tapped on the card, the app's Settings opened over the page and closed once it has failed: the answer that
    says the library moved is the one that says why, and the page loaded again says it at its foot."""
    go = threading.Event()
    served = redrawing(conn, serving, go, ("failed", "Not redrawn: No space left on device"))
    try:
        with browser(tmp_path) as page:
            opened_library(page, served.url)
            page.click("#after [data-what=redraw] button")
            assert page.wait("document.querySelector('#after [data-what=redraw] button').hidden")
            job = served.app.queue.snapshot()[0]
            go.set()
            ended(served, job.id)
            page.js("window.caracoleLibrary.check()")
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert page.wait("!document.getElementById('say-box').hidden")
            assert page.js("['say-text', 'say-go'].map((id) => document.getElementById(id).textContent)") == [
                "Not redrawn: No space left on device.", "Journal"]
            assert page.js("document.getElementById('say-go').getAttribute('href')") == f"#tab=requests&job={job.id}"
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


# --- a page its server can't yet vouch for (the phone's server.check) ---------------------------------------------


def test_a_checks_ask_that_fails_is_asked_again_until_it_answers(serving, tmp_path):
    """The check's first ask answered 500, with no request of the page's to follow: it is asked again, with the
    token, and the page loads again once its answer says the token moved."""
    served = serving(moving=True, failing=1, checking=1, timers={"poll": 200})
    with browser(tmp_path, NO_CACHE) as page:
        opened_library(page, served.url)
        assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}", 10.0), (page.js(SHOWN), served.asked)
        assert served.count(0, page_asks) == 2
        settled(page, served)
        assert page.js(SHOWN) == ["navigate:false", "reload:false"]


def test_a_message_said_while_the_check_is_asked_is_said_again_after_its_reload(serving, tmp_path):
    """The app's message at the foot, said as the page was drawn while its check was on its way (a newer catalogues'
    note): the token moved, the page loads again, and the message shows on the page loaded."""
    go = threading.Event()
    served = serving(moving=True, holding=go, checking=1)
    try:
        with browser(tmp_path, NO_CACHE) as page:
            opened_library(page, served.url)
            assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
            page.js("window.caracoleMessage.say('A note', 'Go', '/app/somewhere')")
            go.set()
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}", 10.0), page.js(SHOWN)
            assert page.wait("document.getElementById('say-text').textContent === 'A note'")
            assert page.js("document.getElementById('say-go').getAttribute('href')") == "/app/somewhere"
            assert page.js("sessionStorage.getItem('caracole:say')") is None
    finally:
        go.set()


# --- unsent text ----------------------------------------------------------------------------------------------------

ARTIST = "#sync-address"  # the Sync tab's computer's address, a form's field
# The address field focused as the library is restored alive, before its showing asks anything (a task of its own,
# after the pageshow), and whether it then had the focus: a page left with a text field focused is kept out of
# Chromium's back/forward cache about half the time (IgnoreEventAndEvict), however long the focus was held before, so
# the case gives the field its focus at the showing and leaves the page with none.
FOCUS_AT_SHOWING = f"""addEventListener('pageshow', (e) => {{
  const field = e.persisted && document.querySelector({json.dumps(ARTIST)});
  if (!field) return;
  field.focus();
  sessionStorage.setItem('focused', String(document.activeElement === field && !field.value));
}});"""


def blurred(page: Browser, before: str = "") -> None:
    """The focused field let go (after ``before``, a script), and two frames drawn since: the renderer tells the
    browser a text field lost the focus on the frame after, and a page that tells it once left is evicted from the
    back/forward cache as it was put there (IgnoreEventAndEvict)."""
    page.js(f"""{before}; document.activeElement.blur();
      new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))""")


def not_cached(page: Browser) -> list:
    """Why Chromium kept each page out of its back/forward cache, as it said (``Page.backForwardCacheNotUsed``)."""
    return [e["params"].get("notRestoredExplanations") for e in page.events
            if e.get("method") == "Page.backForwardCacheNotUsed"]


@pytest.mark.parametrize(("how", "waits"), [("typed", True), ("focused", False), ("search", False), ("query", False)])
def test_a_restored_page_with_unsent_text_waits_for_its_next_showing(conn, serving, tmp_path, how, waits):
    """A page shown again whose library changed is not loaded again while a text field of it holds what the reader
    typed and hasn't sent (the Sync tab's address): it catches up at its next showing once none does. A field that only
    has the focus doesn't count, nor does a query box (type search): the library's own, whose words are in the page's
    address, which a reload keeps, or one like the Songbooks tab's Add a song, which keeps its query."""
    served = serving()
    with browser(tmp_path) as page:
        if how == "focused":
            page.send("Page.addScriptToEvaluateOnNewDocument", source=FOCUS_AT_SHOWING)
        opened_library(page, served.url)
        link = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        sheet = page.js(f"document.querySelector('{link}').href")
        if how == "search":
            page.js("document.getElementById('q').focus()")
            page.type("Pine")
            blurred(page)
        elif how == "query":  # a query box of its own, as songbooks.js's #add-q: type search, in no form
            page.js("""(() => { const box = document.body.insertBefore(document.createElement('input'),
              document.body.firstChild); box.type = 'search'; box.id = 'test-query'; box.focus(); })()""")
            page.type("Muse")
            assert page.js("document.getElementById('test-query').value") == "Muse"
            blurred(page)
        else:
            page.js("location.hash = '#tab=sync'")
            assert page.wait("document.body.dataset.tab === 'sync'")
            page.js(f"document.querySelector('{ARTIST}').value = ''; document.querySelector('{ARTIST}').focus()")
            assert page.js(f"document.activeElement === document.querySelector('{ARTIST}')")
            if how == "typed":
                page.type("Muse")
                assert page.js(f"document.querySelector('{ARTIST}').value") == "Muse"
            blurred(page)  # focused: again as the page is shown (FOCUS_AT_SHOWING)
        page.js("window.caracoleLeftHere = true")
        page.leave(f"location.assign({json.dumps(sheet)})")
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        update_song(conn, filler(conn).id, status="ignored")  # elsewhere
        conn.commit()
        back(page)
        if not waits:
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert page.js(SHOWN) == ["navigate:false", "navigate:true", "reload:false"], not_cached(page)
            if how == "focused":
                assert page.js("sessionStorage.getItem('focused')") == "true"  # reloaded with the field focused
            return
        restored(page)
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served)
        assert page.js("window.caracoleLeftHere === true")  # kept, with what was typed
        assert page.js(SHOWN) == ["navigate:false", "navigate:true"]
        assert page.js(f"document.querySelector('{ARTIST}').value") == ("Muse" if how == "typed" else "")
        blurred(page, f"document.querySelector('{ARTIST}').value = ''")  # sent, or let go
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
        blurred(page)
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


# --- moved under a page nobody left -----------------------------------------------------------------------------------


def moved(conn) -> None:
    """The library changed by no request of the page's: a sync, the nightly run, another tab."""
    update_song(conn, filler(conn).id, status="ignored")
    conn.commit()


def test_a_page_told_to_check_loads_again_only_where_the_library_moved(conn, serving, tmp_path):
    """A sync over (sync.js, the app's own) or the app's Settings closed: the page's token asked once, at once; the
    page loaded again at the reader's place where it moved, else left as it is."""
    served = serving(timers=SLOW)
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        page.js("window.scrollTo(0, 1500)")
        page.js("window.caracoleLibrary.check()")
        assert page.wait("window.fetched.some((f) => f.includes('page=1'))")
        settled(page, served, 0.5)
        assert page.js(SHOWN) == ["navigate:false"]
        moved(conn)
        since = len(served.asked)
        page.js("window.caracoleLibrary.check()")
        assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
        assert songs_status(page, FILLER[1]) == "ignored"
        kept_its_place(page)
        settled(page, served)
        assert served.count(since, page_asks) == 1
        assert page.js(SHOWN) == ["navigate:false", "reload:false"]


@pytest.mark.parametrize(("over", "unasked", "waits"), [
    ("dialog", False, True), ("dialog", True, True), ("removal", False, True), ("card", True, True),
    ("card", False, False), ("nothing", True, False)])
def test_a_check_cuts_nothing_short(conn, serving, tmp_path, over, unasked, waits):
    """No dialog closed, nor a removal counting down undone (as any going of the page undoes it), nor, for a sync
    nobody here asked for (``unasked``: the app's Sync on Wi-Fi), a card closed under its reader; after a sync of the
    reader's own, or Settings, the list comes first."""
    served = serving(timers=SLOW)
    with browser(tmp_path) as page:
        opened_library(page, served.url)
        if over == "dialog":
            page.js("document.body.appendChild(document.createElement('dialog')).showModal()")
        elif over in ("card", "removal"):
            page.js("document.querySelector('#list article .line-more').click()")
            assert page.wait("document.querySelector('.line-more[aria-expanded=\"true\"]') !== null")
        if over == "removal":
            assert page.wait("!!document.querySelector('form.remove button')")
            page.js("document.querySelector('form.remove button').click()")
            assert page.wait("document.body.innerText.includes('Removing in')")
        moved(conn)
        page.js(f"window.caracoleLibrary.check({{ unasked: {json.dumps(unasked)} }})")
        if waits:
            settled(page, served, 0.7)
            assert page.js(SHOWN) == ["navigate:false"]
            assert over != "removal" or page.js("document.body.innerText.includes('Removing in')")
        else:
            assert page.wait(f"{NAVIGATION} === 'reload' && {LIBRARY_AGAIN}"), page.js(SHOWN)
            assert songs_status(page, FILLER[1]) == "ignored"
