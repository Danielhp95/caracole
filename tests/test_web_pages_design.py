"""caracole serve and the sheets' design (web/pages_routes.py, pages_design.py): the library page's question after an
upgrade that draws sheets in a new design (``server.redraw``), and its two answers, each a queued ``caracole render``."""

from __future__ import annotations

import json
import re
from contextlib import closing
from datetime import UTC, datetime
from urllib.parse import urlencode

import threading
import time

import pytest
from helpers import browser
from helpers.browser import in_chromium

from caracole import pages_design
from caracole.db import kv_set
from caracole.library_page import WebControls, build_library_page
from caracole.overrides import Overrides
from caracole.viewer import page
from caracole.web.app import Request, WebApp
from caracole.web.jobs import JobQueue
from caracole.web.jobs_routes import journal
from caracole.web.pages_routes import NOT_NOW, REDRAW, not_now_steps, redraw_steps

from conftest import add_song
from test_web_page import FakeCaracole, serve  # noqa: F401  (serve: a fixture)

HOST = "localhost:8737"
ALLOWED = frozenset({"localhost", "127.0.0.1", "::1"})
JSON_BLOCK = re.compile(r'<script type="application/json" id="songs">(.*?)</script>', re.S)
NOW = datetime(2026, 12, 4, tzinfo=UTC)


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, args, emit):
        self.calls.append(list(args))
        return 0


@pytest.fixture
def queue():
    return JobQueue(Recorder(), limit=3)


def post(app, path, fields=None, **headers):
    sent = {"host": HOST, "content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin",
            "origin": f"http://{HOST}", "accept": "application/json"} | headers
    return app.handle(Request("POST", path, sent, urlencode({"csrf": "tok"} | (fields or {})).encode("utf-8")))


def server_of(conn, cfg) -> dict:
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    return json.loads(JSON_BLOCK.search(html).group(1))["server"]


def _older_pages(conn, songs: int = 3) -> None:
    for n in range(1, songs + 1):
        kv_set(conn, f"render:files:{n}", "{}")
    kv_set(conn, pages_design.DESIGN_KEY, "1")


def test_the_served_page_asks_while_the_sheets_are_in_an_older_design(conn, cfg):
    _older_pages(conn)
    assert server_of(conn, cfg)["redraw"] == {"sheets": 3, "version": page.PAGES_VERSION, "here": "computer"}


def test_it_asks_nothing_once_answered_or_with_no_page(conn, cfg):
    assert "redraw" not in server_of(conn, cfg)  # no page yet
    _older_pages(conn)
    pages_design.decline(conn)
    assert "redraw" not in server_of(conn, cfg)
    pages_design.accept(conn)
    assert "redraw" not in server_of(conn, cfg)


def test_the_file_never_asks(conn, cfg):
    _older_pages(conn)
    html = build_library_page(conn, cfg, Overrides(), NOW)
    assert "server" not in json.loads(JSON_BLOCK.search(html).group(1))


@pytest.mark.parametrize("path, key, steps, args", [
    ("/pages/redraw", REDRAW, redraw_steps(), ["render", "--redraw", "--progress"]),
    ("/pages/not-now", NOT_NOW, not_now_steps(), ["render", "--not-now"]),
])
def test_each_answer_queues_its_caracole_render(cfg, queue, path, key, steps, args):
    app = WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")
    response = post(app, path)
    assert response.status == 200, response.body
    assert "job" in json.loads(response.body)
    [job] = queue.snapshot()
    assert job.song_key == key and [(s.label, s.args) for s in job.steps] == steps
    again = post(app, path)  # pressed twice: the one waiting is the answer
    assert again.status == 200 and len(queue.snapshot()) == 1
    queue.run_pending()
    assert queue._runner.calls == [args]


def test_an_answer_needs_the_form_token(cfg, queue):
    app = WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")
    sent = {"host": HOST, "content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin",
            "origin": f"http://{HOST}", "accept": "application/json"}
    response = app.handle(Request("POST", "/pages/redraw", sent, b"csrf=nope"))
    assert response.status == 403 and not queue.snapshot()


# --- the question on the served page, in Chromium -----------------------------------------------------------------

ASKED = ("This version draws sheets in a new design. Redraw your 312 sheets? "
         "It's all done on this computer, no data used.")
QUESTION = """(() => { const box = document.getElementById('say-box');
  return { hidden: box.hidden, text: document.getElementById('say-text').textContent,
    buttons: [...box.querySelectorAll('button')].filter((b) => !b.hidden).map((b) => b.textContent),
    links: [...box.querySelectorAll('a')].filter((a) => !a.hidden).length }; })()"""


def posted(runner, path: str, timeout: float = 10) -> list[bytes]:
    """The forms the page posted to ``path``, once it posted one (or the time ran out)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end and not any(target == path for _, target, _ in runner.posted):
        time.sleep(0.05)
    return [body for _, target, body in runner.posted if target == path]


@in_chromium
@pytest.mark.parametrize("answer, path", [("Redraw", "/pages/redraw"), ("Not now", "/pages/not-now")])
def test_the_served_page_asks_at_its_foot_and_each_answer_posts_its_form(serve, cfg, conn, tmp_path,  # noqa: F811
                                                                         answer, path):
    add_song(conn, "Traditional", "Greensleeves")
    _older_pages(conn, 312)
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers={"poll": 100, "say": 600})
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        assert page.wait("!document.getElementById('say-box').hidden")
        seen = page.js(QUESTION)
        assert seen == {"hidden": False, "text": ASKED, "buttons": ["Redraw", "Not now"], "links": 0}, seen
        assert not page.wait("document.getElementById('say-box').hidden", timeout=1.5)  # a question waits: 600 ms
        page.js(f"[...document.querySelectorAll('#say-box button')].find((b) => b.textContent === {answer!r})"
                ".click()")
        [body] = posted(runner, path)
        assert b"csrf=tok" in body
        assert page.wait(f"document.getElementById('say-text').textContent !== {ASKED!r}")
        assert page.js(QUESTION)["buttons"] == []


@in_chromium
def test_no_question_without_one(serve, cfg, conn, tmp_path):  # noqa: F811
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 600})
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        assert not page.wait("!document.getElementById('say-box').hidden", timeout=1)


def test_redraws_job_shows_its_stage_from_the_commands_progress_lines(cfg, queue):
    """The Journal's line of a Redraw: its one stage, ``redraw``, read from ``caracole render --redraw --progress``."""
    app = WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")
    post(app, "/pages/redraw")
    [job] = queue.snapshot()
    assert [(s.name, s.label) for s in job.stages] == [("redraw", "Redrawing the sheets")]


def test_a_redraws_view_counts_the_sheets_drawn_as_its_command_reports_them(cfg, queue):
    """The library page follows a Redraw by its view (/jobs.json, as every job): kind ``redraw``, its one step with
    how far it has got as numbers, and those numbers in words, read from ``caracole render --redraw --progress``."""
    from caracole.get import progress_line
    from caracole.web.jobs_routes import views

    app = WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")
    seen = []

    def view() -> dict:
        with app.db() as conn:
            return views(app, conn, None, queue.snapshot())[0]

    def runner(args, emit):
        emit(progress_line({"stage": "redraw", "state": "running", "detail": ""}))
        seen.append(view())
        for n in (1, 2):
            emit(progress_line({"stage": "redraw", "state": "running", "detail": f"Redrawing sheets · {n} of 3",
                                "done": n, "total": 3}))
            seen.append(view())
        return 0

    queue._runner = runner
    post(app, "/pages/redraw")
    queue.run_pending()
    assert [v["kind"] for v in seen] == ["redraw"] * 3
    assert [(v["steps"][0]["done"], v["steps"][0]["total"], v["count"]) for v in seen] == [
        (None, None, None), (1, 3, "1 / 3 sheets redrawn"), (2, 3, "2 / 3 sheets redrawn")]


class Redrawing(FakeCaracole):
    """``caracole render --redraw --progress``, faked: it reports each of ``total`` sheets drawn as the command does,
    one each time the test lets it (``go``), then its end."""

    def __init__(self, cfg, total: int = 3):
        super().__init__(cfg)
        self.total = total
        self.go = threading.Semaphore(0)

    def __call__(self, args, emit):
        if list(args[:2]) != ["render", "--redraw"]:
            return super().__call__(args, emit)
        from caracole.get import progress_line

        self.calls.append(list(args))
        from caracole import db

        with closing(db.connect(self.cfg.db_path)) as conn:
            pages_design.accept(conn)  # as the command takes this design first
        emit(progress_line({"stage": "redraw", "state": "running", "detail": ""}))
        for n in range(1, self.total + 1):
            self.go.acquire(timeout=30)
            emit(progress_line({"stage": "redraw", "state": "running",
                                "detail": f"Redrawing sheets · {n} of {self.total}", "done": n, "total": self.total}))
        self.go.acquire(timeout=30)
        emit(progress_line({"stage": "redraw", "state": "done", "detail": f"Sheets redrawn · {self.total} songs"}))
        return 0


FOOT = "document.getElementById('say-text').textContent"


@in_chromium
def test_a_redraw_shows_how_far_it_has_got_where_it_was_asked_then_its_end(serve, cfg, conn, tmp_path):  # noqa: F811
    """Redraw answered, the question's place follows the job: its view's count as it goes (jobs_routes.redraw_progress),
    then its end, the job's line; a page loaded while it runs follows it too."""
    from caracole.web.jobs_routes import REDRAW_KIND

    add_song(conn, "Traditional", "Greensleeves")
    _older_pages(conn, 3)
    runner = Redrawing(cfg)
    url = serve(runner, "(() => {})();\n", timers={"poll": 100, "say": 600})
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        assert page.wait("document.querySelectorAll('#say-box button').length === 2")
        page.js("[...document.querySelectorAll('#say-box button')].find((b) => b.textContent === 'Redraw').click()")
        for n in (1, 2):
            runner.go.release()
            counted = f"{n} / 3 sheets redrawn"
            assert page.wait(f"{FOOT} === {counted!r}"), page.js(FOOT)
            assert page.js("document.querySelector('#say-box progress').value") == pytest.approx(n / 3)
        page.open(url)  # loaded again mid-way: the server's jobs name the Redraw
        assert page.wait(f"{FOOT} === '2 / 3 sheets redrawn'"), page.js(FOOT)
        assert page.js("JSON.parse(document.getElementById('songs').textContent).server.jobs[0].kind") == REDRAW_KIND
        page.js("window.said = []; new MutationObserver(() => said.push(" + FOOT + "))"
                ".observe(document.getElementById('say'), { subtree: true, childList: true, characterData: true })")
        runner.go.release()
        runner.go.release()
        assert page.wait("said.includes('Sheets redrawn · 3 songs')"), page.js("said")
        assert not page.js("!!document.querySelector('#say-box progress')")


def test_the_journal_says_what_a_finished_redraw_did(cfg, queue):
    """The foot's end of a Redraw links to the Journal (#tab=requests&job=N), whose line of that request says what the
    Redraw did, as the foot does, never a song's "Added"."""
    from caracole.get import progress_line

    app = WebApp(cfg, queue, allowed=ALLOWED, csrf="tok")

    def runner(args, emit):
        emit(progress_line({"stage": "redraw", "state": "running", "detail": "Redrawing sheets · 3 of 3",
                            "done": 3, "total": 3}))
        emit(progress_line({"stage": "redraw", "state": "done", "detail": "Sheets redrawn · 3 songs"}))
        return 0

    queue._runner = runner
    post(app, "/pages/redraw")
    queue.run_pending()
    [request] = journal(app, queue.snapshot(), set())["groups"][0]["requests"]
    said = (request["says"]["text"], request.get("reason"))
    assert "Added" not in said[0] and "tonight" not in str(said[1]), said
    assert "redrawn" in said[0], said


@in_chromium
def test_a_message_with_an_action_said_during_a_redraw_stays_to_be_read(serve, cfg, conn, tmp_path):  # noqa: F811
    """While a Redraw runs, another message at the foot (a sync's end with its Choose, Link copied) stays its time,
    the count coming back after it, rather than taking its place at the next poll."""
    add_song(conn, "Traditional", "Greensleeves")
    _older_pages(conn, 3)
    runner = Redrawing(cfg)
    url = serve(runner, "(() => {})();\n", timers={"poll": 100, "say": 3000})
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        assert page.wait("document.querySelectorAll('#say-box button').length === 2")
        page.js("[...document.querySelectorAll('#say-box button')].find((b) => b.textContent === 'Redraw').click()")
        runner.go.release()
        assert page.wait(f"{FOOT} === '1 / 3 sheets redrawn'")
        # As sync.js says a sync's end that left differences to choose (foot.say(…, "Choose", "#sheet=sync")).
        page.js("window.caracoleMessage.say('Synced · 2 differences to choose', 'Choose', '#sheet=sync')")
        page.wait("false", timeout=1.0)  # a third of its time
        try:
            assert page.js(FOOT) == "Synced · 2 differences to choose", page.js(FOOT)
            page.js("document.getElementById('say-go').click()")  # gone: the count comes back
            assert page.wait(f"/sheets redrawn$/.test({FOOT})")
        finally:
            for _ in range(4):
                runner.go.release()


@in_chromium
def test_a_redraw_found_running_as_the_page_loads_is_left_out_of_the_list_of_requests(serve, cfg, conn, tmp_path):  # noqa: F811
    """A Redraw is the foot's to follow, left out of the tray (the list of requests, from two), found running as the
    page loads as when it was answered: one song asked for beside it, and there is no tray."""
    from test_web_page_made import request

    add_song(conn, "Traditional", "Greensleeves")
    _older_pages(conn, 3)
    runner = Redrawing(cfg)
    url = serve(runner, "(() => {})();\n", timers={"poll": 100, "say": 600})
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        assert page.wait("document.querySelectorAll('#say-box button').length === 2")
        page.js("[...document.querySelectorAll('#say-box button')].find((b) => b.textContent === 'Redraw').click()")
        runner.go.release()
        assert page.wait(f"{FOOT} === '1 / 3 sheets redrawn'")
        page.open(url)  # loaded again mid-way
        assert page.wait(f"{FOOT} === '1 / 3 sheets redrawn'")
        request(page, "Muse", "Uprising")
        assert page.wait("document.querySelectorAll('#requested-list article').length === 1")
        page.wait("false", timeout=0.6)
        try:
            seen = page.js("[document.getElementById('tray').hidden, document.getElementById('tray-sum').textContent,"
                           " [...document.querySelectorAll('#tray .tray-song')].map((n) => n.textContent)]")
            assert seen[0] is True and "Redraw the sheets" not in seen[2], seen
        finally:
            for _ in range(4):
                runner.go.release()
