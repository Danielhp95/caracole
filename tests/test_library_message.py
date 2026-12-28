"""A message at the foot of the library page (message.js, message.css: the spec's 4.6): what a share or a sync came to,
said for a few seconds with one action at most, a link to this page; Open of a song's goes to its card."""

from __future__ import annotations

import json
import time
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


def test_a_message_waits_for_a_page_out_of_sight(conn, cfg, tmp_path):
    """Said while another tab, another app or the app's Settings is over the page, it still shows as the page comes
    back, then leaves as ever: how a download asked for here ended isn't said to nobody."""
    url, _ = library(conn, cfg)
    shows = "!document.getElementById('say-box').hidden"
    with browser.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        targets = page._send("Target.getTargets")["targetInfos"]
        mine = next(t["targetId"] for t in targets if t["type"] == "page" and t["url"].startswith(url))
        other = page._send("Target.createTarget", url="about:blank")["targetId"]
        page._send("Target.activateTarget", targetId=other)
        assert page.wait("document.hidden")
        page.js(say("Not imported: no room"))
        time.sleep(1.5)  # more than twice what it shows for
        assert page.js(shows)
        page._send("Target.activateTarget", targetId=mine)
        assert page.wait("!document.hidden")
        assert page.js(shows)
        assert page.wait("document.getElementById('say-box').hidden")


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


@pytest.mark.parametrize("size", [(390, 844), (1280, 900)], ids=["phone", "laptop"])
def test_a_message_stands_over_the_panel_of_the_songs_picked_as_it_folds_opens_and_goes(conn, cfg, tmp_path, size):
    url, _ = library(conn, cfg)
    # How far the message's foot is over the panel's top, and over the window's foot.
    over = ("(() => { const r = (s) => document.querySelector(s).getBoundingClientRect(); const say = r('#say-box'); "
            "return [r('.pickbar').top - say.bottom, innerHeight - say.bottom]; })()")
    with browser.Browser(tmp_path / "chrome", width=size[0], height=size[1], mobile=size[0] < 500) as page:
        page.open(url)
        page.js("window.caracoleMessage.leaveAfter(60000)")
        page.click("#tab-songbooks")
        page.click("#songbooks .new-book")
        page.js("Promise.all(document.querySelector('.pickbar').getAnimations().map((a) => a.finished)).then(() => true)")
        if size[0] < 720:
            page.click(".pick-fold")
        page.js(say("Synced with your laptop: 3 songs are new"))
        assert page.wait(f"Math.abs({over}[0] - 16) < 1"), page.js(over)
        if size[0] < 720:
            page.click(".pick-fold")  # its songbooks, its name and its button again, none of them under the message
            assert page.wait(f"Math.abs({over}[0] - 16) < 1"), page.js(over)
        page.click(".pick-done")
        assert page.wait(f"Math.abs({over}[1] - 16) < 1"), page.js(over)
