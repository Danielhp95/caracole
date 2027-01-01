"""The sheet's Tuner (viewer/page.py ``_CONTROLS``, viewer.js ``tunerLink``) in Chromium, through caracole serve: what
it tells the tuner's page of the sheet it is on, that the page it opens is given the microphone (a sheet, in its sandbox,
never is), and the way back. The page itself is test_web_tuner_browser.py's."""

import threading
from urllib.parse import parse_qsl, quote, urlsplit

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.songbooks import FakeChordPro, keep_sheet, render_sheets
from helpers.viewer_pages import written

from caracole.overrides import Overrides
from caracole.songbook import make_songbook, render_songbooks, songbooks_file
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song
from test_render_versions import B, song_with_versions

pytestmark = CHROMIUM_MARKS

# Chromium's own microphone, which beeps, given without asking: the page asks for it as on any browser.
MICROPHONE = ("--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")
LONG = "[Verse]\n" + "[tab][ch]Am[/ch]          [ch]F[/ch]\nUna línea de prueba[/tab]\n" * 60
LISTENS = ("['waiting', 'low', 'near', 'high', 'tuned', 'last', 'dumb'].includes(document.documentElement.dataset.tuner)")


@pytest.fixture
def site(conn, cfg):
    """caracole serve with two songs, a long sheet each, a songbook of both, and a song with a kept version."""
    song_with_versions(conn, cfg)
    for artist, title in (("Lantern", "Pine Needles"), ("Harbor", "Reed Song")):
        keep_sheet(conn, cfg, add_song(conn, artist, title), LONG, tab_id=85053 + len(title))
    render_sheets(conn, cfg)
    make_songbook(songbooks_file(cfg.library_dir), "Set", ["Lantern - Pine Needles", "Harbor - Reed Song"])
    made = render_songbooks(conn, cfg, Overrides(), runner=FakeChordPro())
    assert not made.failed and not made.error, made
    conn.commit()
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def page(tmp_path):
    try:
        browser = Browser(tmp_path / "chrome", width=390, height=844, mobile=True, args=MICROPHONE)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield browser
    browser.close()


SHEET = "/Lantern/Pine%20Needles/sheet.html"
DRAWN = "document.documentElement.dataset.ready === '1'"


def asked(page):
    """What the Tuner's link tells its page: its address, and its fragment's names and values."""
    url = urlsplit(page.js("document.getElementById('tuner').href"))
    return url.path, dict(parse_qsl(url.fragment))


def test_a_sheet_opened_as_a_file_has_no_tuner(page, tmp_path):
    page.open(written(tmp_path, "{title: T}\n{key: G}\n[G]la\n"))
    assert page.wait(DRAWN)
    assert page.js("document.getElementById('tuner').checkVisibility()") is False


def test_it_hands_over_the_sheets_tuning_theme_and_address(page, site):
    page.open(site + SHEET)
    assert page.wait(DRAWN)
    assert page.js("document.getElementById('tuner').checkVisibility()") is True
    assert asked(page) == ("/tuner", {"from": SHEET, "tuning": "E A D G B E"})
    page.open(site + SHEET + "?a=1#inst=ukulele&theme=dark")
    assert page.wait(DRAWN)
    path, said = asked(page)
    assert said == {"from": SHEET + "?a=1#" + urlsplit(page.js("location.href")).fragment, "tuning": "G C E A", "theme": "dark"}
    assert "inst=ukulele" in said["from"]
    page.js("document.getElementById('t-up').click()")  # what changes on the sheet changes there
    assert "t=1" in asked(page)[1]["from"]


def test_an_instrument_with_no_strings_hands_over_no_tuning(page, site):
    page.open(site + SHEET + "#inst=piano")
    assert page.wait(DRAWN)
    assert "tuning" not in asked(page)[1]


def test_a_kept_versions_page_hands_over_its_own_address(page, site):
    page.open(f"{site}/Placeholder%20Band/Synthetic%20Song/version-{B}.html#t=2")
    assert page.wait(DRAWN)
    assert page.js("document.getElementById('tuner').checkVisibility()") is True
    assert asked(page) == ("/tuner", {"from": f"/Placeholder%20Band/Synthetic%20Song/version-{B}.html#t=2",
                                      "tuning": "E A D G B E"})


def test_the_tuner_hears_and_back_finds_the_sheet_as_it_was_left(page, site):
    page.open(site + SHEET)
    assert page.wait(DRAWN)
    page.click("#t-up")
    page.js("scrollTo(0, 700); 0")
    page.scroll_settled()
    page.js("scrollTo(0, 640); 0")  # up again: the bar is back
    page.scroll_settled()
    page.js("window.caracoleLeft = true")
    page.click("#tuner")
    assert page.wait(f"window.caracoleLeft === undefined && location.pathname === '/tuner' && {LISTENS}"), (
        page.js("[location.href, document.documentElement.dataset.tuner]"))
    page.js("window.caracoleLeft = true")
    page.click("#back")
    assert page.wait(f"location.pathname === {SHEET!r} && {DRAWN}")
    assert page.js("location.hash") == "#t=1"
    assert page.wait("Math.abs(scrollY - 640) < 2"), page.js("scrollY")


def test_from_a_songbook_back_is_at_its_song(page, site):
    page.open(site + "/_songbooks/" + quote("Set") + "/songbook.html#song-2")
    assert page.wait("document.readyState === 'complete' && document.getElementById('tuner').checkVisibility()")
    said = asked(page)[1]
    assert said["from"].startswith("/_songbooks/Set/songbook.html#song-2") and said["tuning"] == "E A D G B E"
    page.click("#tuner")
    assert page.wait(f"location.pathname === '/tuner' && {LISTENS}")
    page.click("#back")
    assert page.wait("location.pathname.endsWith('/songbook.html') && location.hash.startsWith('#song-2')")
