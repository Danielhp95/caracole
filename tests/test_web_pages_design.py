"""caracole serve and the sheets' design (web/pages_routes.py, pages_design.py): the library page's question after an
upgrade that draws sheets in a new design (``server.redraw``), and its two answers, each a queued ``caracole render``."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from urllib.parse import urlencode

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
def test_the_question_says_one_sheet_so(serve, cfg, conn, tmp_path):  # noqa: F811
    _older_pages(conn, 1)
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 600})
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        assert page.wait("!document.getElementById('say-box').hidden")
        assert page.js(QUESTION)["text"] == ("This version draws sheets in a new design. Redraw your sheet? "
                                             "It's all done on this computer, no data used.")


@in_chromium
@pytest.mark.parametrize("width, height", [(360, 780), (390, 844), (1280, 900)])
def test_a_questions_answers_sit_in_a_row_under_its_words(serve, cfg, conn, tmp_path, width, height):  # noqa: F811
    """The owner's ask of 2026-12-04: "the buttons should be at the bottom of the notification, otherwise it looks
    weird if they take up half the notification vertical space". The words have the box's width; the answers a row
    under them, at the box's end, each a thumb's target."""
    add_song(conn, "Traditional", "Greensleeves")
    _older_pages(conn, 312)
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 600})
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 1000) as page:
        page.open(url)
        assert page.wait("document.querySelectorAll('#say-box button').length === 2")
        at = page.js("""(() => {
            const r = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
            const box = document.getElementById('say-box');
            return { box: r(box), text: r(document.getElementById('say-text')),
                     buttons: [...box.querySelectorAll('button')].map(r),
                     lift: getComputedStyle(document.documentElement).getPropertyValue('--say-h').trim() };
        })()""")
        box, text, (first, second) = at["box"], at["text"], at["buttons"]
        assert first[1] >= text[3] and second[1] >= text[3], at  # under the words
        assert abs(first[1] - second[1]) < 1 and first[2] <= second[0] + 1, at  # one row, in their order
        assert (text[2] - text[0]) >= (box[2] - box[0]) - 40, at  # the words have the box's width
        assert box[2] - second[2] <= 12, at  # at the box's end
        assert all(b[3] - b[1] >= 44 for b in at["buttons"]), at  # a thumb's target
        assert box[0] >= 0 and box[2] <= width and box[3] <= height, at
        assert at["lift"] == f"{round(box[3] - box[1])}px", at  # the tray rises by the box's height as it is now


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
