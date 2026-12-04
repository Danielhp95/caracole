"""A message at the foot of the library page (message.js, message.css: the spec's 4.6): what a share or a sync came to,
said for a few seconds with one action at most, a link to this page; Open of a song's goes to its card."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import CHROMIUM_MARKS
from helpers.guitar import keep_guitar

from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides
from caracole.songs import get_song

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




def card(song_id: int) -> str:
    """The song's card's words, in its line or the pane beside the list; null while none is drawn."""
    return (f"(() => {{ const card = document.querySelector('#card-pane .song-card, "
            f"#list article[data-id=\"{song_id}\"] > .line-panel.song-card'); return card ? card.textContent : null; }})()")


def test_the_address_a_notification_loads_opens_the_songs_card_with_what_it_holds_now(serve, cfg, conn,  # noqa: F811
                                                                                       tmp_path):
    """A share's notification's Open the song (LibraryAt: ``#song=ID&open=1``) on the library page already shown, the
    app's usual case: a change of the address alone, which loads the page again, so the card holds the file filed."""
    green = add_song(conn, "Traditional", "Greensleeves")
    add_song(conn, "Radiohead", "Creep")
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 60000})
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        assert page.wait("document.querySelectorAll('#list article.line').length === 2")
        keep_guitar(conn, cfg, get_song(conn, green.id), b"FICHIER GUITAR PRO v5.00" + b"\0" * 64, name="guitar-1.gp5")
        conn.commit()
        page.js("window.before = true")
        page.js(f"location.href = location.href.split('#')[0] + '#song={green.id}&open=1'")
        assert page.wait(f"window.before === undefined && document.readyState === 'complete' && {expanded(green.id)}",
                         timeout=15)
        assert page.wait(f"/Guitar Pro/.test({card(green.id)})", timeout=5), page.js(card(green.id))


def test_open_shows_the_song_with_the_file_just_filed(serve, cfg, conn, tmp_path):  # noqa: F811
    """A share files a file for a song the page has already: Open shows the card as it is now, the file in it."""
    green = add_song(conn, "Traditional", "Greensleeves")
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 60000})
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        assert page.wait(f"document.querySelector('#list article[data-id=\"{green.id}\"]') !== null")
        keep_guitar(conn, cfg, get_song(conn, green.id), b"FICHIER GUITAR PRO v5.00" + b"\0" * 64, name="guitar-1.gp5")
        conn.commit()
        page.js(say("Filed in Greensleeves", "Open", f"#song={green.id}"))  # ShareAnswer.message()
        page.click("#say-go")
        assert page.wait(f"/Guitar Pro/.test({card(green.id)})", timeout=15), page.js(card(green.id))


def test_open_opens_the_song_whatever_the_box_holds(serve, cfg, conn, tmp_path):  # noqa: F811
    green = add_song(conn, "Traditional", "Greensleeves")
    add_song(conn, "Radiohead", "Creep")
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers={"poll": 100, "say": 60000})
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url + "#q=creep")
        assert page.wait("document.querySelectorAll('#list article.line').length === 1")
        page.js(say("Filed in Greensleeves", "Open", f"#song={green.id}"))
        page.click("#say-go")
        assert page.wait(f"{expanded(green.id)} && /Greensleeves/.test({card(green.id)})", timeout=15), page.js(
            "[location.hash, document.getElementById('q').value, document.getElementById('list').textContent.slice(0, 200)]")
        assert page.js("document.getElementById('q').value") == ""


@pytest.mark.parametrize("size", SIZES)
def test_a_message_said_while_select_is_on_is_above_the_select_bar(conn, cfg, tmp_path, size):
    """Select's bar is fixed at the page's foot too: the message is over it, read and pressed."""
    green = add_song(conn, "Traditional", "Greensleeves").id
    add_song(conn, "Radiohead", "Creep")
    url = write_library_page(cfg.library_dir, build_library_page(
        conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok", sync="tab", timers={"say": 60000}))).as_uri()
    width, height, mobile = size
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=mobile) as page:
        page.open(url)
        page.js("window.caracoleTabs.show('songbooks')")
        page.click(".new-book")  # Select: pick the songs of a new songbook
        assert page.wait("!document.querySelector('.pickbar').hidden")
        page.js(say("Filed in Greensleeves", "Open", f"#song={green}"))
        seen = page.js("""(() => { const r = (n) => { const q = n.getBoundingClientRect(); return [q.left, q.top, q.right, q.bottom]; };
          const go = document.getElementById('say-go'), g = go.getBoundingClientRect();
          const at = document.elementFromPoint(g.left + g.width / 2, g.top + g.height / 2);
          return { say: r(document.getElementById('say-box')), bar: r(document.querySelector('.pickbar')),
            at: at ? (at.id || at.className) : null, hit: at === go }; })()""")
        assert seen["hit"], seen  # the message's Open is what is at its own middle
        assert seen["say"][3] <= seen["bar"][1], seen  # above the bar, which it covers nothing of
