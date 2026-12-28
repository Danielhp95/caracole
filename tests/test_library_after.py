"""After the update (after.js, after.css: the owner's pick 5D of 2026-12-28): one card over the search box for what an
update, or a newer file of the site catalogues, leaves to do, a row each, answered on its own. The sheets' new design is
``server.redraw`` (pages_design.py, the phone's PagesDesign), a newer file ``server.catalogues`` (the phone's alone,
CataloguesCheck). Each row says how far its job has got, so the two are seen side by side; a job's end is said at the
page's foot. The answers a server takes: test_web_pages_design.py."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import in_chromium
from helpers.looks import EDGE, look

from caracole import pages_design
from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides

from conftest import add_song

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
REDRAW = {"sheets": 150, "version": 22, "here": "phone"}
NEWER = {"said": "1 Dec · 52 MB"}
CARD = """(() => {
  const card = document.getElementById('after');
  if (!card) return null;
  const seen = (n) => (n && n.checkVisibility() ? n.textContent : null);
  return {
    head: seen(document.getElementById('after-head')),
    no: seen(card.querySelector('.after-no')),
    rows: [...card.querySelectorAll('.after-row')].map((row) => {
      const act = row.querySelector('button, a'), bar = row.querySelector('.how-far');
      return [row.dataset.what, seen(row.querySelector('.after-name')), seen(row.querySelector('.after-said')), seen(act),
              bar.checkVisibility() ? (bar.classList.contains('moving') ? 'moving' : bar.firstChild.style.width) : null];
    }),
  };
})()"""
FOOT = """(() => { const go = document.getElementById('say-go');
  return document.getElementById('say-box').hidden ? null
    : [document.getElementById('say-text').textContent, go.hidden ? null : [go.textContent, go.getAttribute('href')]]; })()"""


def page_of(conn, cfg, redraw=None, catalogues=None) -> str:
    """The page with ``server.redraw`` and ``server.catalogues`` as given (None: not there), as the phone's server
    writes both."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pages_design, "question", lambda conn: redraw)
        html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(
            csrf="tok", in_app=True, catalogues=catalogues, timers={"say": 60_000}))
    return write_library_page(cfg.library_dir, html).as_uri()


def news(page, kind: str, state: str, text: str, *, id: int = 7, done=None, total=None, count=None, tone=None) -> None:
    """A view of a job as the page hears one (library.js ``apply``, "caracole:job")."""
    view = {"id": id, "kind": kind, "state": state, "line": {"text": text, "tone": tone or state}, "at": 0,
            "steps": [{"name": "Its step", "state": state, "done": done, "total": total}], "count": count}
    page.js("document.dispatchEvent(new CustomEvent('caracole:job', { detail: " + json.dumps(view) + " }))")


@pytest.fixture
def phone(conn, cfg, tmp_path):
    """A page open on a phone's screen, with what is ``asked``."""
    add_song(conn, "Traditional", "Greensleeves")
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        def opened(**asked):
            page.open(page_of(conn, cfg, **asked))
            return page
        yield opened


@in_chromium
def test_both_are_asked_at_once_in_one_card_over_the_search_box(phone):
    page = phone(redraw=REDRAW, catalogues=NEWER)
    assert page.js(CARD) == {"head": "After the update", "no": "Not now", "rows": [
        ["redraw", "Redraw 150 sheets", "New design · no data used", "Redraw", None],
        ["catalogues", "Newer site catalogues", "1 Dec · 52 MB", "Download", None]]}
    assert page.js("document.querySelector('#after [data-what=catalogues] a').getAttribute('href')") == "/app/catalogues"
    for press in (".after-no", "[data-what=redraw] button", "[data-what=catalogues] a"):
        assert page.js(look("#after " + press)) == EDGE, press
    seen = page.js("""(() => { const box = (s) => document.querySelector(s).getBoundingClientRect();
      const card = box('#after'), bar = box('.searchbar');
      return { over: card.bottom <= bar.top, wide: card.left >= 0 && card.right <= innerWidth,
               fingers: [...document.querySelectorAll('#after button, #after a')].map((b) => b.getBoundingClientRect().height),
               covers: document.getElementById('say-box').hidden }; })()""")
    assert seen["over"] and seen["wide"] and seen["covers"] and min(seen["fingers"]) >= 44, seen


@in_chromium
@pytest.mark.parametrize("asked, head, row", [
    ({"redraw": {**REDRAW, "sheets": 1}}, "After the update",
     ["redraw", "Redraw your sheet", "New design · no data used", "Redraw", None]),
    ({"catalogues": NEWER}, "New to download",
     ["catalogues", "Newer site catalogues", "1 Dec · 52 MB", "Download", None]),
])
def test_one_alone_has_a_row_of_its_own(phone, asked, head, row):
    assert phone(**asked).js(CARD) == {"head": head, "no": "Not now", "rows": [row]}


@in_chromium
def test_with_nothing_to_do_there_is_no_card(phone):
    assert phone().js(CARD) is None


@in_chromium
def test_search_takes_a_phones_whole_screen_the_card_away_meanwhile(phone):
    page = phone(redraw=REDRAW)
    page.js("document.getElementById('q').focus()")
    assert page.wait("document.body.classList.contains('search-mode')")
    assert page.js("document.getElementById('after').checkVisibility()") is False


@in_chromium
def test_the_two_go_side_by_side_each_in_its_row_and_each_end_is_said_at_the_foot(phone):
    page = phone(redraw=REDRAW, catalogues=NEWER)
    news(page, "redraw", "running", "Redrawing sheets · 84 of 150", id=7, done=84, total=150, count="84 of 150")
    news(page, "catalogues", "running", "Downloading · 31 of 52 MB", id=8, done=31, total=52)
    both = page.js(CARD)
    assert both == {"head": "After the update", "no": None, "rows": [
        ["redraw", "Redraw 150 sheets", "84 of 150 · no data used", None, "56%"],
        ["catalogues", "Newer site catalogues", "Downloading · 31 of 52 MB", None, "60%"]]}
    assert page.js(FOOT) is None, "the rows say it: nothing at the foot"
    news(page, "catalogues", "running", "Making the search index ready", id=8)
    assert page.js(CARD)["rows"][1][2:] == ["Making the search index ready", None, "moving"]
    news(page, "redraw", "done", "Sheets redrawn · 150 songs", id=7)
    assert page.js(FOOT) == ["Sheets redrawn · 150 songs", ["Journal", "#tab=requests&job=7"]]
    assert [row[0] for row in page.js(CARD)["rows"]] == ["catalogues"]
    news(page, "catalogues", "done", "Catalogues of 1 Dec", id=8)
    assert page.js(FOOT) == ["Catalogues of 1 Dec", ["Journal", "#tab=requests&job=8"]]
    assert page.js(CARD) is None


@in_chromium
@pytest.mark.parametrize("state, tone, text", [
    ("failed", "failed", "Not imported: GitHub didn't answer."),
    ("done", "waiting", "52 MB to download: waiting for your go-ahead in Settings (a metered network)"),
    ("done", "waiting", "Stopped: nothing was installed"),
])
def test_one_that_came_to_nothing_is_offered_again_and_the_foot_says_why(phone, state, tone, text):
    page = phone(catalogues=NEWER)
    news(page, "catalogues", "running", "Downloading · 1 of 52 MB", done=1, total=52)
    assert page.js(CARD)["no"] is None
    news(page, "catalogues", state, text, tone=tone)
    assert page.js(FOOT)[0] == text
    assert page.js(CARD) == {"head": "New to download", "no": "Not now", "rows": [
        ["catalogues", "Newer site catalogues", "1 Dec · 52 MB", "Download", None]]}


@in_chromium
def test_why_one_came_to_nothing_leaves_the_foot_as_it_goes_again(phone):
    """The app's question on a metered network answered Download while the foot still says the wait: it's over. The
    words of another stay."""
    page = phone(catalogues=NEWER)
    wait = "52 MB to download: waiting for your go-ahead in Settings (a metered network)"
    news(page, "catalogues", "done", wait, id=8, tone="waiting")
    assert page.js(FOOT)[0] == wait
    news(page, "catalogues", "running", "Starting", id=9)
    assert page.js(FOOT) is None
    news(page, "catalogues", "failed", "Not imported: no room", id=9, tone="failed")
    page.js("window.caracoleMessage.say('Up to date')")
    news(page, "catalogues", "running", "Starting", id=10)
    assert page.js(FOOT)[0] == "Up to date"


@in_chromium
def test_a_redraw_asked_for_elsewhere_shows_here_and_a_first_download_only_says_its_end(phone):
    """Settings' Redraw sheets, or the Journal's Try again: its row, with nothing to answer. The catalogues' first
    download (Getting started's, Settings') has no row here: its end is said at the foot all the same, as the app's."""
    page = phone()
    news(page, "catalogues", "running", "Downloading · 31 of 52 MB", id=8, done=31, total=52)
    assert page.js(CARD) is None
    news(page, "catalogues", "done", "Catalogues of 1 Dec", id=8)
    assert page.js(FOOT)[0] == "Catalogues of 1 Dec"
    news(page, "redraw", "running", "Redrawing sheets · 1 of 3", id=9, done=1, total=3, count="1 of 3")
    assert page.js(CARD) == {"head": "Your sheets", "no": None, "rows": [
        ["redraw", "Redraw your sheets", "1 of 3 · no data used", None, "33%"]]}
    news(page, "redraw", "failed", "Not redrawn: no room", id=9)
    assert page.js(CARD) is None and page.js(FOOT)[0] == "Not redrawn: no room"


@in_chromium
def test_two_ends_the_page_hears_at_once_are_both_said(phone):
    """Both ended while a song was open over the library: one answer says both as it is shown again."""
    page = phone(redraw=REDRAW, catalogues=NEWER)
    news(page, "redraw", "running", "Redrawing sheets · 84 of 150", id=7, done=84, total=150, count="84 of 150")
    news(page, "catalogues", "running", "Downloading · 31 of 52 MB", id=8, done=31, total=52)
    page.js("window.heard = (views) => views.forEach((detail) => "
            "document.dispatchEvent(new CustomEvent('caracole:job', { detail })))")
    ends = [{"id": 8, "kind": "catalogues", "state": "failed", "line": {"text": "Not imported: no room", "tone": "failed"}},
            {"id": 7, "kind": "redraw", "state": "done", "line": {"text": "Sheets redrawn · 150 songs", "tone": "done"}}]
    page.js("heard(" + json.dumps(ends) + ")")
    said = page.js(FOOT)
    assert "Not imported: no room" in said[0] and "Sheets redrawn · 150 songs" in said[0], said
    assert said[1] == ["Journal", "#tab=requests"]


@in_chromium
def test_a_view_that_brings_no_row_nor_takes_one_leaves_them_where_they_are(phone):
    """A view comes every second and a half: the rows stay the page's (a bar that only moves goes on moving, a screen
    reader keeps its place), and so does a press begun on Not now."""
    page = phone(redraw=REDRAW, catalogues=NEWER)
    news(page, "catalogues", "running", "Making the search index ready", id=8)
    page.js("""window.gone = []; new MutationObserver((all) => all.forEach((m) => m.removedNodes.forEach((n) =>
      gone.push(n.className || n.nodeName)))).observe(document.getElementById('after'), { childList: true })""")
    for _ in range(3):
        news(page, "catalogues", "running", "Making the search index ready", id=8)
    assert page.js("gone") == []


@in_chromium
def test_a_redraw_a_page_finds_running_beside_a_newer_file_is_headed_as_both(phone):
    """The page loaded again while the sheets are redrawn: the design is this one by then, its row the job's alone."""
    page = phone(catalogues=NEWER)
    news(page, "redraw", "running", "Redrawing sheets · 1 of 3", id=9, done=1, total=3, count="1 of 3")
    seen = page.js(CARD)
    assert [row[0] for row in seen["rows"]] == ["redraw", "catalogues"] and seen["head"] == "After the update", seen
    news(page, "catalogues", "done", "Catalogues of 1 Dec", id=10)
    assert page.js(CARD)["head"] == "Your sheets"


@in_chromium
def test_not_now_answers_what_is_unanswered_and_leaves_what_runs(phone):
    page = phone(redraw=REDRAW, catalogues=NEWER)
    page.js("""window.sent = []; window.fetch = (path, how) => { sent.push([String(path), String(how.body)]);
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ kept: true }) }); }""")
    news(page, "redraw", "running", "Redrawing sheets · 84 of 150", done=84, total=150, count="84 of 150")
    page.click("#after .after-no")
    assert page.wait("document.querySelectorAll('.after-row').length === 1")
    assert page.js("sent") == [["/pages/not-now", "csrf=tok"]]
    assert page.js(CARD)["rows"][0][0] == "redraw" and page.js(CARD)["no"] is None
    assert page.js(FOOT)[0] == "Not now. You can still do it in Settings."
    page = phone(redraw=REDRAW, catalogues=NEWER)
    page.js("window.fetch = () => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) })")
    page.click("#after .after-no")
    assert page.wait("!document.getElementById('after')")
    assert page.js("document.activeElement.id") == "list", "the focus goes to the songs, not to the top of the page"


@in_chromium
def test_an_answer_the_server_refuses_leaves_the_card_as_it_was(phone):
    page = phone(redraw=REDRAW)
    for press, said in ((".after-no", "The queue is full."), ("[data-what=redraw] button", "The queue is full.")):
        page.js("""window.fetch = () => Promise.resolve({ ok: false, status: 503,
          json: () => Promise.resolve({ error: 'The queue is full.' }) })""")
        page.click("#after " + press)
        assert page.wait("!document.getElementById('say-box').hidden"), press
        assert page.js(FOOT)[0] == said
        assert page.wait(f"!document.querySelector('#after {press}').disabled")
        assert page.js(CARD)["rows"][0][3] == "Redraw"
        page.js("window.fetch = () => Promise.reject(new Error('gone'))")
        page.click("#after " + press)
        assert page.wait("/couldn't be sent/.test(document.getElementById('say-text').textContent)"), press
