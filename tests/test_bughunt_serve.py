"""Bug hunt of 2026-12-18 (branch bughunt-library): reproductions in caracole serve's jobs. Each fails on main."""

from __future__ import annotations

import pytest
from helpers import browser
from helpers.browser import in_chromium
from test_web_page import FakeCaracole, serve  # noqa: F401  (serve: a fixture)
from test_web_pages_design import ALLOWED, FOOT, Recorder, Redrawing, _older_pages, post

from caracole.get import progress_line
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.jobs_routes import journal

from conftest import add_song


@pytest.fixture
def queue():
    return JobQueue(Recorder(), limit=3)


def test_the_journal_says_what_a_finished_redraw_did(cfg, queue):
    """The foot's "Sheets redrawn · 3 songs" links to the Journal (#tab=requests&job=N), whose line of that request
    says "Added" / "Fetched tonight.", a song's words."""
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


@in_chromium
def test_a_message_with_an_action_said_during_a_redraw_stays_to_be_read(serve, cfg, conn, tmp_path):  # noqa: F811
    """While a Redraw runs, each poll's count takes the place of whatever else the foot says (a sync's end with its
    Choose, Link copied): the other message lasts a poll (1.5 s on the real page), not its six seconds."""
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
        finally:
            for _ in range(4):
                runner.go.release()


@in_chromium
def test_a_redraw_found_running_as_the_page_loads_is_left_out_of_the_list_of_requests(serve, cfg, conn, tmp_path):  # noqa: F811
    """Followed from its answer, a Redraw is quiet: the tray (the list of requests, from two) leaves it out. Found
    running as the page loads, it is counted there: one song asked for, and the tray says two requests."""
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
