"""A message at the foot of the library page (message.js, message.css: the spec's 4.6): what a share or a sync came to,
said for a few seconds with one action at most, a link to this page; Open of a song's goes to its card."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import CHROMIUM_MARKS

from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides

from conftest import add_song
from test_web_page import FakeCaracole, serve  # noqa: F401  (serve: a fixture)

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
SIZES = [(390, 844, True), (1280, 900, False)]
BOX = """(() => { const box = document.getElementById('say-box'); const r = box.getBoundingClientRect();
  return { hidden: box.hidden, text: document.getElementById('say-text').textContent,
    links: [...box.querySelectorAll('a')].filter((a) => !a.hidden).map((a) => a.textContent),
    role: document.getElementById('say').getAttribute('role'), rect: [r.left, r.top, r.right, r.bottom],
    page: [innerWidth, innerHeight], dialogs: document.querySelectorAll('dialog[open]').length,
    region: document.getElementById('say').textContent }; })()"""


def say(text: str, label: str | None = None, href: str | None = None) -> str:
    return f"window.caracoleMessage.say({json.dumps(text)}, {json.dumps(label)}, {json.dumps(href)})"


def expanded(song_id: int) -> str:
    """Whether the song's line's chevron says its card is open."""
    return (f"(() => {{ const m = document.querySelector('#list article[data-id=\"{song_id}\"] > .line-more');"
            " return Boolean(m) && m.getAttribute('aria-expanded') === 'true'; })()")


def library(conn, cfg) -> tuple[str, int]:
    """The served page, as a file, with two songs; its address and Greensleeves' id."""
    green = add_song(conn, "Traditional", "Greensleeves").id
    add_song(conn, "Radiohead", "Creep")
    page = write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", sync="tab", timers={"say": 600})))
    return page.as_uri(), green


@pytest.mark.parametrize("size", SIZES)
def test_a_message_says_its_words_with_one_action_and_leaves_by_itself(conn, cfg, tmp_path, size):
    url, green = library(conn, cfg)
    width, height, mobile = size
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=mobile) as page:
        page.open(url)
        page.js(say("Filed in Greensleeves", "Open", f"#song={green}"))
        seen = page.js(BOX)
        assert seen["hidden"] is False and seen["text"] == "Filed in Greensleeves", seen
        assert seen["links"] == ["Open"] and seen["role"] == "status" and seen["dialogs"] == 0, seen
        left, top, right, bottom = seen["rect"]
        assert left >= 0 and top >= 0 and right <= width and bottom <= height - 16 + 0.5, seen  # over its foot's 16 px
        assert page.wait("document.getElementById('say-box').hidden", timeout=5)
        assert page.js(BOX)["region"] == ""


def test_open_opens_the_songs_card(conn, cfg, tmp_path):
    url, green = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        before = page.js("location.hash")
        page.js(say("Filed in Greensleeves", "Open", f"#song={green}"))
        page.click("#say-go")
        assert page.wait(expanded(green)), page.js("document.getElementById('list').innerHTML.slice(0, 400)")
        assert page.js("document.getElementById('say-box').hidden") is True
        assert page.js("location.hash") == before


def test_the_message_stays_while_the_focus_is_in_it(conn, cfg, tmp_path):
    url, green = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.js(say("Filed in Greensleeves", "Open", f"#song={green}"))
        page.js("document.getElementById('say-go').focus()")
        assert not page.wait("document.getElementById('say-box').hidden", timeout=1.5)  # the timer is 600 ms
        page.js("document.getElementById('say-go').blur()")
        assert page.wait("document.getElementById('say-box').hidden", timeout=2)


def test_an_action_that_leaves_the_page_is_none(conn, cfg, tmp_path):
    url, _ = library(conn, cfg)
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        page.js(say("x", "Go", "https://example.org/"))
        assert page.js("document.getElementById('say-go').hidden") is True
        assert page.js("document.getElementById('say-box').hidden") is False
        page.js(say("x", "Settings", "/app/settings?card=computer"))
        assert page.js("document.getElementById('say-go').hidden") is False
        assert page.js("document.getElementById('say-go').href").endswith("/app/settings?card=computer")


def test_open_for_a_song_filed_since_the_page_loaded_reloads_onto_its_card(serve, cfg, conn, tmp_path):  # noqa: F811
    add_song(conn, "Traditional", "Greensleeves")
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 5000})
    with browser.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        late = add_song(conn, "Traditional", "Shenandoah").id  # filed after the page loaded: not on it
        assert page.js(f"document.querySelector('#list article[data-id=\"{late}\"]')") is None
        page.js("window.before = true")
        page.js(say("Filed in Shenandoah", "Open", f"#song={late}"))
        page.click("#say-go")
        assert page.wait(f"window.before === undefined && document.readyState === 'complete' && {expanded(late)}",
                         timeout=15)


TRAY_THEN_SAY = """(() => {
  const ask = (artist, title) => {
    const form = document.querySelector("form.request-form");
    form.elements.namedItem("artist").value = artist;
    form.elements.namedItem("title").value = title;
    form.querySelector('button[type="submit"]').click();
  };
  ask("Radiohead", "Creep");
  const second = () => (/Creep/.test(document.getElementById("requested").textContent)
    && !document.querySelector('form.request-form button[type="submit"]').disabled ? ask("Muse", "Hysteria")
    : setTimeout(second, 20));
  second();
})();
"""


class Held(FakeCaracole):
    """Lookups that wait for ``hold``, so both requests stay in the tray."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.hold = threading.Event()

    def __call__(self, args, emit):
        if args[0] == "get":
            self.hold.wait(30)
        return super().__call__(args, emit)


@pytest.mark.parametrize("size", SIZES)
def test_the_message_never_covers_the_tray(serve, cfg, conn, tmp_path, size):  # noqa: F811
    add_song(conn, "Oasis", "Wonderwall")
    runner = Held(cfg)
    url = serve(runner, TRAY_THEN_SAY, timers={"poll": 100, "say": 30000})
    width, height, mobile = size
    try:
        with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=mobile) as page:
            page.open(url)
            assert page.wait("!document.getElementById('tray').hidden", timeout=15)
            page.js(say("Filed in Wonderwall", "Open", "#song=1"))
            tray, box = page.js("""(() => [document.getElementById('tray'), document.getElementById('say-box')]
              .map((n) => { const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }))()""")
            apart = tray[2] <= box[0] or box[2] <= tray[0] or tray[3] <= box[1] or box[3] <= tray[1]
            assert apart, (tray, box)
    finally:
        runner.hold.set()
