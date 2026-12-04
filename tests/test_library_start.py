"""Getting started on an empty library (library.js `startCard`, the spec's 4.4): on caracole serve's page a card first
in the list, from the data's ``server.start`` (`library_page.start_member`): Look up your first song, Sync with your
phone, each circle filled when done, gone for good once Hide is pressed (localStorage ``caracole-start``)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import CHROMIUM_MARKS

from caracole.db import kv_set
from caracole.library_page import WebControls, build_library_page, start_member, write_library_page
from caracole.overrides import Overrides

from conftest import add_song

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
SIZES = [(390, 844, True), (1280, 900, False)]
CARD = """(() => {
  const card = document.getElementById('start');
  const list = document.getElementById('list');
  const text = (n) => (n ? n.textContent : null);
  return {
    first: list.firstElementChild ? list.firstElementChild.id : null,
    head: card && text(card.querySelector('#start-head')),
    count: card && text(card.querySelector('.start-count > span')),
    hide: card && text(card.querySelector('button.start-hide')),
    rows: card && [...card.querySelectorAll('li.start-step')].map((li) =>
      [text(li.querySelector('.start-name')), text(li.querySelector('.start-detail'))]),
    done: card && [...card.querySelectorAll('li.start-step')].map((li) => li.dataset.done),
    empty: text(list.querySelector('p.empty')),
    hint: list.querySelector('.empty-hint') !== null,
    placeholder: document.getElementById('q').placeholder,
  };
})()"""


def chromium(test):
    """A test that starts a browser: ``CHROMIUM_MARKS``, which the first two tests here go without."""
    for mark in CHROMIUM_MARKS:
        test = mark(test)
    return test


def page_of(conn, cfg, controls: WebControls | None = WebControls(csrf="tok", sync="tab")) -> str:
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW,
                                                                  controls=controls)).as_uri()


def data_of(html: str) -> dict:
    start = html.index('<script type="application/json" id="songs">')
    return json.loads(html[html.index(">", start) + 1:html.index("</script>", start)])


def test_the_start_member_says_whether_this_caracole_ever_synced(conn, cfg):
    assert start_member(conn) == {"steps": ["song", "phone"], "done": {"phone": False}, "size": None,
                                  "go": {"phone": "#tab=sync"}}
    kv_set(conn, "sync:base:1234abcd", "{}")
    assert start_member(conn)["done"] == {"phone": True}
    served = data_of(build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", sync="tab")))
    assert served["server"]["start"] == start_member(conn)
    other = data_of(build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok")))
    assert "start" not in other["server"]


def test_a_peer_push_counts_as_a_sync_too(conn):
    kv_set(conn, "sync:other", "{}")  # neither prefix: no sync
    assert start_member(conn)["done"] == {"phone": False}
    kv_set(conn, "sync:peer:abcd", "{}")
    assert start_member(conn)["done"] == {"phone": True}


@pytest.mark.parametrize("size", SIZES)
@chromium
def test_an_empty_library_opens_on_getting_started(conn, cfg, tmp_path, size):
    url = page_of(conn, cfg)
    width, height, mobile = size
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=mobile) as page:
        page.open(url)
        seen = page.js(CARD)
        assert seen["first"] == "start" and seen["head"] == "Getting started", seen
        assert seen["count"] == "0 of 2" and seen["hide"] == "Hide", seen
        assert seen["rows"] == [["Look up your first song", "Type its name in the box above"],
                                ["Sync with your phone", "Optional"]], seen
        assert seen["done"] == ["false", "false"], seen
        assert seen["empty"] == "No songs yet" and seen["hint"] is False, seen
        assert seen["placeholder"] == "Search or add a song", seen
        tall = page.js("[...document.querySelectorAll('#start .start-go')].map((n) => n.getBoundingClientRect().height)")
        assert all(h >= 48 for h in tall), tall


@chromium
def test_its_steps_lead_where_they_say(conn, cfg, tmp_path):
    url = page_of(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        page.click('#start li[data-step="song"] .start-go')
        assert page.wait("document.activeElement && document.activeElement.id === 'q'"), page.js(
            "document.activeElement && document.activeElement.outerHTML")
        page.open(url)
        page.click('#start li[data-step="phone"] .start-go')
        assert page.wait("window.caracoleTabs.current() === 'sync'"), page.js("location.hash")


@chromium
def test_hide_puts_it_away_for_good(conn, cfg, tmp_path):
    url = page_of(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.click("#start button.start-hide")
        seen = page.js(CARD)
        assert page.js("document.getElementById('start')") is None, seen
        assert page.js("document.activeElement && document.activeElement.id") == "q"
        assert seen["empty"] == "No songs yet", seen
        page.open(url)
        assert page.js("document.getElementById('start')") is None
        assert page.js(CARD)["empty"] == "No songs yet"


@chromium
def test_hide_on_a_phone_leaves_it_out_of_search_mode(conn, cfg, tmp_path):
    """On a phone the box's focus is search mode and the keyboard, with a step of history: Hide gives the focus to the
    list's first thing instead, and its target is a finger's, 44 px."""
    url = page_of(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        hide = page.js("(() => { const r = document.querySelector('#start button.start-hide').getBoundingClientRect();"
                       " return [r.width, r.height]; })()")
        assert hide[0] >= 44 and hide[1] >= 44, hide
        before = page.js("history.length")
        page.click("#start button.start-hide")
        assert page.wait("document.getElementById('start') === null")
        seen = page.js("[document.body.classList.contains('search-mode'), history.length,"
                       " document.activeElement === document.getElementById('list').firstElementChild]")
        assert seen == [False, before, True], seen  # no search mode, no step of history, the focus on the list


@chromium
def test_a_step_done_fills_its_circle(conn, cfg, tmp_path):
    kv_set(conn, "sync:base:1234abcd", "{}")
    url = page_of(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        seen = page.js(CARD)
        assert seen["count"] == "1 of 2" and seen["done"] == ["false", "true"], seen
        colours = page.js("""(() => {
          const probe = document.createElement('i');
          probe.style.color = 'var(--accent)';
          document.body.appendChild(probe);
          const accent = getComputedStyle(probe).color;
          probe.remove();
          const mark = (step) => getComputedStyle(document.querySelector(
            '#start li[data-step="' + step + '"] .start-mark')).backgroundColor;
          return { accent, done: mark('phone'), open: mark('song') };
        })()""")
        assert colours["done"] == colours["accent"] != colours["open"], colours
        assert page.js("document.querySelector('#start li[data-step=\"phone\"]').textContent").endswith(", done")


@chromium
def test_a_library_with_songs_shows_none(conn, cfg, tmp_path):
    add_song(conn, "Traditional", "Greensleeves")
    url = page_of(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        seen = page.js(CARD)
        assert page.js("document.getElementById('start')") is None, seen
        # A library with songs keeps the box's words it had: "Search songs and sites" served on a wide screen.
        assert seen["placeholder"] == "Search songs and sites", seen


@chromium
def test_the_file_says_no_songs_yet_and_how_to_add_one(conn, cfg, tmp_path):
    url = page_of(conn, cfg, controls=None)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        seen = page.js(CARD)
        assert page.js("document.getElementById('start')") is None, seen
        assert seen["empty"] == "No songs yet" and seen["hint"] is True, seen
