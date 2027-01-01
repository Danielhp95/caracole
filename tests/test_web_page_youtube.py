"""A sheet from a YouTube video, asked for on the library page caracole serve serves, in a real browser.

A song not ignored has Sheet from a YouTube video under its line's "⋯": the video's address and Make the
sheet, which posts ``POST /youtube`` with the song, in place, its line then saying how the job goes, its stages as
steps. The request form has a YouTube video field, whose request makes the sheet in place of a lookup. Where this
caracole makes no such sheet, the card and the form say why, and offer nothing. A real ``caracole serve`` serves
the page; its queue runs ``FakeSheet``, which says the job's stages and makes nothing.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import parse_qs

import pytest
from helpers import cards
from helpers.browser import CHROMIUM_MARKS, OFFLINE, ONLINE, Browser, BrowserError
from helpers.fake_ytdlp import FakeYtDlp
from test_web_page_steps import bar_of, wait_for, words_of

import caracole.youtube_fetch as yf
from caracole import db
from caracole.config import AutochordsConfig
from caracole.get import PROGRESS_PREFIX
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here drives the page in Chromium

VIKINGOS = "lzN7Thn3FV4"
PASTED = f"https://www.youtube.com/watch?v={VIKINGOS}&pp=ygUQdmlraW5nb3MgdmVnYW5vcw%3D%3D"


JPEG = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xc0\x00\x0b\x08\x01\x68\x01\xe0\x01\x01\x11\x00\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x12\x34\xff\xd9")


VIKINGOS_VIDEO = {"id": VIKINGOS, "title": "Somos vikingos veganos - Hyperfanes", "channel": "kintanedu",
                  "duration": 222.0}
# YouTube's other two videos for that search: a cover of it, and another song of its singer's.
COVER_VIDEO = {"id": "CoverVideo2", "title": "Vikingos veganos (cover)", "channel": "Lumbre", "duration": 190.0}
TREGUA_VIDEO = {"id": "OtherSong03", "title": "Nick Cani - Tregua vegana", "channel": "Nick Cani", "duration": 3700.0}
SILVANA = "7e4wO8wrHh0"  # the owner's second example: the artist's own upload
SILVANA_VIDEO = {"id": SILVANA, "title": "Silvana Estrada — Qué Problema (Visualizer)", "channel": "Silvana Estrada",
                 "duration": 206.0}


def address(video) -> str:
    return f"https://www.youtube.com/watch?v={video['id']}"


class FakeSheet:
    """``caracole youtube --sheet --progress``: its stages said, up to the chords, which run until ``hold`` is set.
    ``caracole youtube --search --progress`` (``searches``: the queries asked), once ``cfg`` is set: what the real one
    keeps, YouTube's videos for it (``examples``: the one the owner gave, Vikingos veganos, and two more, unless a test
    sets others) and their thumbnails, at once. A pasted video is the first of them."""

    def __init__(self):
        self.ran: list[tuple[str, ...]] = []
        self.searches: list[str] = []
        self.videos: list[str] = []
        self.hold = threading.Event()
        self.cfg = None
        self.examples = [VIKINGOS_VIDEO, COVER_VIDEO, TREGUA_VIDEO]

    def search(self, query, stage):
        from caracole.youtube_search import KV_PREFIX, query_key, thumb_path

        self.searches.append(query)
        stage("video", "running")
        conn = db.connect(self.cfg.db_path)
        try:
            from caracole.db import kv_set_json

            kv_set_json(conn, KV_PREFIX + query_key(query), {
                "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "query": query,
                "videos": [{**v, "url": address(v), "thumb": True} for v in self.examples]})
            conn.commit()
        finally:
            conn.close()
        for video in self.examples:
            path = thumb_path(self.cfg, video["id"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(JPEG)
        stage("video", "done")
        stage("thumbnail", "done")
        return 0

    def video(self, video_id, stage):
        """``caracole youtube --video``: what the real one keeps of the owner's example video, and its thumbnail."""
        from caracole.db import kv_set_json
        from caracole.youtube_search import KV_PREFIX, thumb_path

        self.videos.append(video_id)
        stage("video", "running")
        conn = db.connect(self.cfg.db_path)
        try:
            kv_set_json(conn, f"{KV_PREFIX}video:{video_id}", {
                "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "videos": [{**self.examples[0], "id": video_id, "url": f"https://www.youtube.com/watch?v={video_id}",
                            "thumb": True}]})
            conn.commit()
        finally:
            conn.close()
        path = thumb_path(self.cfg, video_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(JPEG)
        stage("video", "done")
        stage("thumbnail", "done")
        return 0

    def __call__(self, args, emit):
        self.ran.append(tuple(args))

        def stage(name, state, detail=""):
            emit(PROGRESS_PREFIX + json.dumps({"stage": name, "state": state, "detail": detail}))

        searching = next((a.split("=", 1)[1] for a in args if a.startswith("--search=")), None)
        if searching is not None:
            return self.search(searching, stage)
        video = next((a.split("=", 1)[1] for a in args if a.startswith("--video=")), None)
        if video is not None:
            return self.video(video, stage)
        for name in ("song", "audio", "lyrics"):
            stage(name, "running")
            stage(name, "done")
        stage("vocals", "skipped", "not transcribed: its lyrics are found")
        stage("words", "skipped", "no vocals")
        stage("chords", "running")
        self.hold.wait(30)
        stage("chords", "done", "chords over LRCLIB's timed lyrics")
        return 0


class Posted(list):
    """The path and body of each POST the server got, in order; ``next`` waits for the one after ``n``."""

    def next(self, n: int, timeout: float = 10.0) -> tuple[str, dict]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self) > n:
                return self[n]
            time.sleep(0.05)
        raise AssertionError(f"the page posted nothing after {n}")


@pytest.fixture
def able(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    return replace(cfg, ytdlp_bin=FakeYtDlp(tmp_path / "bin").bin, autochords=AutochordsConfig(**files))


def serve(cfg, runner):
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False,
                 timers={"poll": 100, "idle": 100, "undo": 100})
    posted = Posted()
    posted.read = []  # the addresses of every GET the server answered
    answer = app.handle

    def handle(request):
        if request.method == "POST":
            posted.append((request.target, {k: v[0] for k, v in parse_qs(request.body.decode()).items()}))
        else:
            posted.read.append(request.target)
        return answer(request)

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    return server, queue, f"http://127.0.0.1:{server.server_address[1]}/", posted


@pytest.fixture
def sheet():
    made = FakeSheet()
    yield made
    made.hold.set()


@pytest.fixture
def live(able, sheet):
    sheet.cfg = able
    server, queue, base, posted = serve(able, sheet)
    yield base, posted
    server.shutdown()
    server.server_close()
    sheet.hold.set()  # a sheet still held lets go first: the queue stops at once, not after its ten seconds
    queue.stop()


@pytest.fixture
def browser(tmp_path):
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


def wanted(cfg):
    conn = db.connect(cfg.db_path)
    try:
        song = add_song(conn, "Nick Cani", "Vikingos veganos")
        conn.commit()
        return song
    finally:
        conn.close()


def line(song) -> str:
    return f'article.line[data-id="{song.id}"]'


def opened(browser, song) -> None:
    assert browser.wait(f"document.querySelector({json.dumps(line(song) + ' .line-more')}) !== null")
    browser.click(cards.name_of(line(song)))


def test_a_songs_card_makes_its_sheet_from_the_video_pasted_and_its_line_follows_it(able, live, sheet, browser):
    base, posted = live
    song = wanted(able)
    browser.open(base)
    opened(browser, song)
    card = cards.open_card(browser, line(song))
    # One row, Make a sheet, its line naming what it offers; pressed, its dialog: the video's field and Make sheet,
    # "or", Choose an audio file, and what a sheet is made of.
    opener = json.dumps(card + " button.make-open")
    assert browser.wait(f"document.querySelector({opener}) !== null")
    assert browser.js(f"document.querySelector({opener}).textContent") == (
        "Make a sheetFrom YouTube or a file")
    assert browser.js(f"document.querySelector({json.dumps(card + ' form.youtube-sheet')}).checkVisibility()") is False
    cards.make_sheet(browser, card)
    dialog = f"document.querySelector({json.dumps(card + ' dialog.make-sheet')})"
    assert browser.js(f"{dialog}.querySelector('h2').textContent") == "Make the sheet of Vikingos veganos"
    assert browser.js(f"[...{dialog}.querySelectorAll('.make-body > *')].map((n) => n.tagName + '.' + n.className)"
                      ) == ["FORM.youtube-sheet", "P.make-or", "FORM.audio-sheet", "P.hint make-hint"]
    assert browser.js(f"{dialog}.querySelector('input[name=youtube]').placeholder") == "Paste a YouTube link"
    assert browser.js(f"{dialog}.querySelector('form.audio-sheet button').textContent") == "Choose an audio file"
    assert browser.js(f"{dialog}.querySelector('.make-hint').textContent") == (
        "Chords from the audio, lyrics from the lyrics sites. A few minutes.")
    form = json.dumps(card + " form.youtube-sheet")
    assert browser.js(f"document.activeElement === document.querySelector({form} + ' input[name=youtube]')")
    browser.type(PASTED)
    browser.click(card + ' form.youtube-sheet button[type="submit"]')
    path, fields = posted.next(0)
    assert (path, fields) == ("/youtube", {"csrf": "tok", "song": str(song.id), "identity": song.key,
                                       "youtube": PASTED})
    assert browser.wait(f"!{dialog} || !{dialog}.open")  # closed as the job starts
    # The line is a bar of the job's steps while it runs (Song, Audio, Lyrics, Words, Chords, PDF), the form gone.
    wait_for(browser, bar_of(line(song)), ["done", "done", "done", "skipped", "running", "waiting"])
    wait_for(browser, words_of(line(song)), ["Chords", " · 5 of 6"])
    assert browser.js(f"document.querySelector({form})") is None
    assert sheet.ran == [("youtube", "--sheet", "--progress", f"--url=https://www.youtube.com/watch?v={VIKINGOS}",
                          "--song=Nick Cani - Vikingos veganos")]


def test_the_request_form_sends_its_youtube_video(able, live, sheet, browser):
    # The song searched for and not found: Request opens the form, filled in from the query; the video pasted.
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "Nick Cani - Vikingos veganos")
    assert browser.wait(answer_to("Nick Cani - Vikingos veganos"))
    assert browser.wait("document.getElementById('request-box').open")
    fields = browser.js("['artist', 'title'].map((n) => document.querySelector(`form.request-form [name=${n}]`).value)")
    assert fields == ["Nick Cani", "Vikingos veganos"]
    browser.js("document.querySelector('form.request-form input[name=youtube]').focus()")
    browser.type(PASTED)
    browser.click('form.request-form button[type="submit"]')
    path, fields = posted.next(0)
    assert path == "/request" and fields["youtube"] == PASTED and fields["artist"] == "Nick Cani"
    # A line under the bar says how it goes, and the form is empty again, and closed.
    assert browser.wait("(document.querySelector('#requested-list .progress') || {}).dataset.tone === 'running'")
    assert browser.js("document.querySelector('form.request-form input[name=youtube]').value") == ""
    assert browser.js("document.getElementById('request-box').open") is False


def test_where_no_sheet_can_be_made_the_form_says_why_and_nothing_offers_one(cfg, sheet, browser, monkeypatch):
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    server, queue, base, _ = serve(cfg, sheet)
    try:
        song = wanted(cfg)
        browser.open(base)
        opened(browser, song)
        card = cards.open_card(browser, line(song))
        assert browser.wait(f"!document.querySelector({json.dumps(card)}).hidden")
        assert browser.js(f"document.querySelector({json.dumps(card + ' .youtube-sheet')})") is None
        assert browser.js("document.querySelector('form.request-form input[name=youtube]')") is None
        hints = browser.js("[...document.querySelectorAll('form.request-form .hint')].map((p) => p.textContent)")
        assert "No sheets from YouTube here: auto-chords isn't installed." in hints, hints
    finally:
        server.shutdown()
        server.server_close()
        queue.stop()


# YouTube's videos under the sites' results, a button each: its words, whether it is the one picked, its thumbnail's
# width once caracole serve sent it, and where its way out to YouTube goes.
FOUND = "document.querySelector('#found button[aria-pressed] img')"
VIDEOS = """[...document.querySelectorAll('#found .youtube-box button[aria-pressed]')].map((b) => ({
  words: b.textContent, picked: b.getAttribute('aria-pressed') === 'true',
  thumb: b.querySelector('img') ? b.querySelector('img').getAttribute('src') : null,
  served: b.querySelector('img') ? b.querySelector('img').naturalWidth : 0,
  out: b.closest('li').querySelector('a').getAttribute('href') }))"""
PICKED = f"{VIDEOS}.findIndex((v) => v.picked)"  # which one; -1 for none
# The request form: open or not, its names, and the address it will send.
FORM = """(() => {
  const form = document.querySelector('form.request-form'), value = (n) => form.elements.namedItem(n).value;
  return { open: document.getElementById('request-box').open, names: [value('artist'), value('title')],
           sends: value('youtube'), typed: form.elements.namedItem('youtube').checkVisibility() };
})()"""
QUERY = "Nick Cani - Vikingos veganos"


def press(browser, n: int) -> None:
    """The ``n``-th of YouTube's videos pressed, the focus on it first as a key's press has it."""
    browser.js(f"(() => {{ const b = document.querySelectorAll('#found .youtube-box button[aria-pressed]')[{n}]; "
               "b.focus({ preventScroll: true }); b.click(); })()")


def found_for(browser, query: str) -> None:
    from test_web_page_search import answer_to

    assert browser.wait(f"{answer_to(query)} && {FOUND} !== null", timeout=20), \
        browser.js("document.getElementById('found').textContent")


def test_a_song_the_sites_have_is_offered_youtubes_three_videos_and_a_press_picks_one(able, live, sheet, browser):
    # The owner's words of 2027-01-01. The query settles on the sites' results: YouTube is asked once, and its three
    # videos come under what the sites found, none picked and the form folded, as the sites have the song.
    from test_web_page_search import search, sites

    base, posted = live
    sites(able, ug=[("nick-cani", "vikingos-veganos", 4)])
    browser.open(base)
    search(browser, QUERY)
    found_for(browser, QUERY)
    assert sheet.searches == [QUERY] and [p for p, _ in posted] == ["/youtube/search"]
    assert browser.js("document.querySelectorAll('#results .hit').length") == 1
    assert browser.wait(f"{VIDEOS}.every((v) => v.served === 480)")
    videos = browser.js(VIDEOS)
    assert [v["thumb"] for v in videos] == [f"/youtube/thumb/{v['id']}.jpg" for v in sheet.examples]
    assert [v["out"] for v in videos] == [address(v) for v in sheet.examples]
    for said, video, length in zip(videos, sheet.examples, ("3:42", "3:10", "1:01:40"), strict=True):
        assert all(part in said["words"] for part in (video["title"], video["channel"], length)), said
    assert browser.js(PICKED) == -1 and browser.js(FORM)["open"] is False
    # Pressed: the form opens in view with that video and the names read from it, the focus still on the video.
    press(browser, 2)
    assert browser.js(PICKED) == 2
    assert browser.js(FORM) == {"open": True, "names": ["Nick Cani", "Tregua vegana"], "sends": address(TREGUA_VIDEO),
                                "typed": False}
    assert browser.js("document.activeElement.getAttribute('aria-pressed')") == "true"
    assert browser.wait("(() => { const r = document.querySelector('.request-go').getBoundingClientRect(); "
                        "return r.top >= 0 && r.bottom <= innerHeight; })()")
    # Another pressed takes its place; that one pressed again is let go, and the query's own names come back.
    press(browser, 1)
    assert browser.js(PICKED) == 1 and browser.js(FORM)["sends"] == address(COVER_VIDEO)
    press(browser, 1)
    assert browser.js(PICKED) == -1
    assert browser.js(FORM) == {"open": True, "names": ["Nick Cani", "Vikingos veganos"], "sends": "", "typed": True}
    assert len(posted) == 1  # nothing sent until you press Request
    # The answer drawn again keeps what you did: the video picked, the very button the focus is on.
    press(browser, 2)
    browser.js("document.activeElement.dataset.same = '1'; window.dispatchEvent(new Event('online'))")
    time.sleep(0.5)
    assert browser.js(PICKED) == 2 and browser.js("document.activeElement.dataset.same") == "1"
    assert browser.js(FORM)["sends"] == address(TREGUA_VIDEO)
    browser.click('form.request-form button[type="submit"]')
    path, fields = posted.next(1)
    assert path == "/request" and (fields["artist"], fields["title"], fields["youtube"]) == (
        "Nick Cani", "Tregua vegana", address(TREGUA_VIDEO))
    assert browser.wait(f"!{FORM}.open && {PICKED} === -1 && {FORM}.sends === ''")


def test_where_nothing_was_found_the_first_video_is_picked_and_dropped_stays_dropped(able, live, sheet, browser):
    from test_web_page_search import search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, QUERY)
    found_for(browser, QUERY)
    assert sheet.searches == [QUERY]
    assert browser.js(PICKED) == 0
    assert browser.js(FORM) == {"open": True, "names": ["Nick Cani", "Vikingos veganos"],
                                "sends": address(VIKINGOS_VIDEO), "typed": False}
    # ×: let go, the plain field back, empty, the focus in it; the search's next answer picks it no more.
    browser.click("form.request-form .yt-drop")
    assert browser.js(PICKED) == -1 and browser.js(FORM)["sends"] == "" and browser.js(FORM)["typed"] is True
    assert browser.js("document.activeElement === document.querySelector('form.request-form [name=youtube]')")
    search(browser, QUERY)  # typed again: its answer drawn again
    found_for(browser, QUERY)
    time.sleep(0.3)
    assert browser.js(PICKED) == -1 and browser.js(FORM)["sends"] == ""
    # Searched otherwise, the videos come back from what was kept (the page sends nothing for them).
    browser.press("Escape")
    search(browser, "vikingos veganos - nick cani")
    found_for(browser, "vikingos veganos - nick cani")
    assert browser.js(PICKED) == 0 and sheet.searches == [QUERY] and len(posted) == 1
    # A query YouTube was asked nothing about: none of the one before's.
    browser.press("Escape")
    search(browser, "zz")
    assert browser.wait(f"!document.querySelector('.youtube-box').checkVisibility() && {FORM}.sends === ''")


def test_the_one_request_sends_the_video_picked_and_the_form_closes(able, live, sheet, browser):
    # The form's Request: POST /request with the names and the video found; the form closes,
    # nothing stays picked, and the song's line under "Just requested" says how it goes.
    from test_web_page_search import search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, QUERY)
    found_for(browser, QUERY)
    assert browser.wait(f"{FORM}.open && {PICKED} === 0")
    browser.click('form.request-form button[type="submit"]')
    path, fields = posted.next(1)
    assert path == "/request" and fields["youtube"] == f"https://www.youtube.com/watch?v={VIKINGOS}"
    assert (fields["artist"], fields["title"]) == ("Nick Cani", "Vikingos veganos")
    assert browser.wait(f"!{FORM}.open")
    assert browser.wait("(document.querySelector('#requested-list .progress') || {}).dataset.tone === 'running'")
    assert browser.js(PICKED) == -1 and browser.js(FORM)["sends"] == ""
    assert browser.js("document.activeElement === document.querySelector('#requested-list .progress')")


def test_a_video_you_pasted_in_the_form_yourself_gives_way_to_one_you_press_alone(able, live, sheet, browser):
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "radiohead")  # an artist's name: YouTube is asked nothing for it
    assert browser.wait(f"{answer_to('radiohead')} && document.getElementById('request-box').checkVisibility()")
    browser.click("#request-box > summary")
    browser.js("document.querySelector('form.request-form input[name=youtube]').focus()")
    browser.type(PASTED)
    time.sleep(2)  # past the 1.5 s a query settles in
    assert sheet.searches == [] and browser.js(VIDEOS) == []
    search(browser, QUERY)
    found_for(browser, QUERY)
    assert browser.js(PICKED) == -1 and browser.js(FORM)["sends"] == PASTED
    press(browser, 1)
    assert browser.js(PICKED) == 1 and browser.js(FORM)["sends"] == address(COVER_VIDEO)


def test_where_youtube_cant_be_asked_now_the_page_says_why_and_offers_nothing(able, live, sheet, browser):
    from caracole.health import record_block
    from test_web_page_search import answer_to, search

    conn = db.connect(able.db_path)
    try:
        record_block(conn, "youtube", datetime.now(UTC), "bot check")
        conn.commit()
    finally:
        conn.close()
    base, posted = live
    browser.open(base)
    search(browser, QUERY)
    assert browser.wait(f"{answer_to(QUERY)} && document.getElementById('found').textContent.includes("
                        "'YouTube turned us back')")
    assert browser.js("document.querySelector('.youtube-box').checkVisibility()") is False
    time.sleep(2)
    assert posted == [] and browser.js(VIDEOS) == []


def test_offline_youtube_is_asked_once_the_network_is_back(able, live, sheet, browser):
    from test_web_page_search import answer_to, search

    base, posted = live
    browser.open(base)
    browser.js(OFFLINE)
    search(browser, QUERY)
    assert browser.wait(answer_to(QUERY))
    time.sleep(2)
    assert posted == [] and browser.js("document.querySelector('.youtube-box').checkVisibility()") is False
    browser.js(ONLINE)
    found_for(browser, QUERY)
    assert sheet.searches == [QUERY]


PASTE = ("(() => { const q = document.getElementById('q'); q.focus(); q.value = %s; "
         "q.dispatchEvent(new Event('input', { bubbles: true })); })()")


def paste(browser, text):
    """``text`` pasted into the search box: one input event, as a paste is."""
    browser.js(PASTE % json.dumps(text))


def test_a_pasted_youtube_link_is_a_song_to_add_its_name_guessed_and_one_press_adds_it(able, live, sheet, browser):
    base, posted = live
    browser.open(base)
    paste(browser, PASTED)
    panel = "document.querySelector('#found .link-panel')"
    names = f"['artist', 'title'].map((n) => {panel}.querySelector(`input[name=${{n}}]`).value)"
    assert browser.wait(f"{panel} !== null && {panel}.querySelector('img.yt-thumb') !== null", timeout=20), \
        browser.js("document.getElementById('found').textContent")
    assert sheet.videos == [VIKINGOS] and [p for p, _ in posted] == ["/youtube/video"]
    assert browser.js(names) == ["Somos vikingos veganos", "Hyperfanes"]  # guessed: the owner checks it
    assert browser.js(f"{panel}.querySelector('.yt-meta').textContent") == "kintanedu · 3:42"
    # A link is no words to search: no site search, no LaCuerda, no YouTube suggestion for it.
    assert not any(t.startswith("/api/search") for t in posted.read)
    assert browser.js("document.getElementById('bar-status').textContent") == "Extract from YouTube video"
    # In words, which show: no site was searched, so no mark says what one found.
    assert browser.js("document.getElementById('bar-status').getBoundingClientRect().width") > 1
    assert browser.js("document.getElementById('bar-counts').checkVisibility()") is False
    # The owner puts the name right, and adds it: the request, with the video's plain address.
    browser.js(f"{panel}.querySelector('input[name=artist]').focus()")
    browser.js(f"{panel}.querySelector('input[name=artist]').select()")
    browser.type("Nick Cani")
    browser.js(f"{panel}.querySelector('input[name=title]').focus()")
    browser.js(f"{panel}.querySelector('input[name=title]').select()")
    browser.type("Vikingos veganos")
    browser.click("#found .link-panel button[type=submit]")
    path, fields = posted.next(1)
    assert path == "/request" and (fields["artist"], fields["title"], fields["youtube"]) == (
        "Nick Cani", "Vikingos veganos", PASTED)  # as pasted: the server keeps its plain address
    assert browser.wait("(document.querySelector('#requested-list .progress') || {}).dataset.tone === 'running'")
    assert sheet.ran[-1][:2] == ("youtube", "--sheet")
    assert f"--url=https://www.youtube.com/watch?v={VIKINGOS}" in sheet.ran[-1]


def test_a_pasted_link_youtube_cant_be_asked_about_now_is_offered_unnamed(able, live, sheet, browser):
    from caracole.health import record_block

    conn = db.connect(able.db_path)
    try:
        record_block(conn, "youtube", datetime.now(UTC), "bot check")
        conn.commit()
    finally:
        conn.close()
    base, posted = live
    browser.open(base)
    paste(browser, f"youtu.be/{VIKINGOS}?si=abc")
    note = "document.querySelector('#found .link-note')"
    assert browser.wait(f"{note} !== null && {note}.textContent.startsWith(\"Couldn't read\")")
    assert browser.js(f"{note}.textContent") == "Couldn't read the video (YouTube turned us back). Name it, then add it."
    assert browser.js("[...document.querySelectorAll('#found .link-panel input')].map((i) => i.value)") == ["", ""]
    assert posted == [] and sheet.videos == []


def test_a_link_pasted_offline_is_read_once_the_network_is_back(able, live, sheet, browser):
    base, posted = live
    browser.open(base)
    browser.js(OFFLINE)
    paste(browser, PASTED)
    assert browser.wait("!!document.querySelector('#found .link-panel')")
    time.sleep(1.0)
    assert posted == []
    browser.js(ONLINE)
    assert posted.next(0) == ("/youtube/video", {"csrf": "tok", "id": VIKINGOS})


def test_the_box_knows_a_videos_link_in_every_shape_and_nothing_else(able, live, sheet, browser):
    # The page reads a link as youtube_urls.video_id_from_url does: a video's link is a song to add (its panel), any
    # other text words to search.
    base, posted = live
    browser.open(base)
    mode = "document.getElementById('results').classList.contains('link-mode')"
    for text, video in [
        (PASTED, True), (f"youtu.be/{VIKINGOS}?si=abc", True), (f"https://m.youtube.com/watch?v={VIKINGOS}", True),
        (f"music.youtube.com/watch?v={VIKINGOS}&list=RD", True), (f"https://www.youtube.com/shorts/{VIKINGOS}", True),
        (f"youtube.com/watch?feature=share&v={VIKINGOS}", True), ("https://www.youtube.com/@nickcani", False),
        ("https://www.youtube.com/watch?v=short", False), ("https://vimeo.com/76979871", False),
        ("nick cani vikingos", False), (f"https://youtube.com.evil.example/watch?v={VIKINGOS}", False),
    ]:
        paste(browser, text)
        if video:
            assert browser.wait(mode), text
        else:
            assert browser.wait(f"!{mode} && document.getElementById('found').dataset.query === {json.dumps(text)}"), text


def test_the_owners_silvana_estrada_never_comes_out_as_silvana_and_estrada(able, live, sheet, browser):
    # The owner's session, as caracole serve's requests kept it: no Ultimate Guitar index at all; the query typed in
    # lower case, "silvana estrada que problema", whose first video on YouTube is Silvana Estrada's own upload, "Silvana
    # Estrada — Qué Problema (Visualizer)"; then that video's link pasted. The request form is filled in with the
    # artist and the title the video's own title names, the video picked; the
    # pasted link's panel with the name its title gives. Never artist "Silvana" and title "Estrada".
    from test_web_page_search import search

    base, posted = live
    sheet.examples = [SILVANA_VIDEO]
    browser.open(base)
    query = "silvana estrada que problema"
    search(browser, query)
    found_for(browser, query)
    assert browser.wait(f"{PICKED} === 0")
    assert browser.js(FORM) == {"open": True, "names": ["Silvana Estrada", "Qué Problema"],
                                "sends": address(SILVANA_VIDEO), "typed": False}
    assert [p for p, _ in posted] == ["/youtube/search"]  # nothing sent until you press Request
    # The link pasted: its panel, the name read from the video's title.
    paste(browser, f"https://www.youtube.com/watch?v={SILVANA}")
    panel = "document.querySelector('#found .link-panel')"
    names = f"['artist', 'title'].map((n) => {panel}.querySelector(`input[name=${{n}}]`).value)"
    assert browser.wait(f"{panel} !== null && {names}.join('|') === 'Silvana Estrada|Qué Problema'", timeout=20), \
        browser.js(f"{panel} && {names}")
    assert [p for p, _ in posted] == ["/youtube/search", "/youtube/video"]


def test_names_typed_by_hand_for_another_song_are_not_sent_with_the_video_found_for_a_later_search(
        able, live, sheet, browser):  # noqa: F811
    """The form holds a song typed by hand (Radiohead - Creep), unsent. A later search that finds nothing on the
    sites has a video on YouTube: it is picked into that form by itself, and Request sends Creep with the video of
    another song (caracole youtube --sheet: its audio taken, an auto sheet of the wrong song made)."""
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "radiohead")
    assert browser.wait(f"{answer_to('radiohead')} && document.getElementById('request-box').checkVisibility()")
    browser.click("#request-box > summary")
    for name, text in (("artist", "Radiohead"), ("title", "Creep")):
        browser.js(f"document.querySelector('form.request-form input[name={name}]').focus()")
        browser.js(f"document.querySelector('form.request-form input[name={name}]').select()")
        browser.type(text)
    search(browser, QUERY)
    found_for(browser, QUERY)
    names = browser.js("['artist', 'title'].map((n) => document.querySelector(`form.request-form [name=${n}]`).value)")
    assert names == ["Radiohead", "Creep"]  # left as typed
    assert browser.wait("document.getElementById('request-box').open")
    assert browser.js(PICKED) == -1
    press(browser, 0)  # one you press goes with the names you typed
    assert browser.js(FORM)["names"] == ["Radiohead", "Creep"]
    press(browser, 0)
    browser.click('form.request-form button[type="submit"]')
    path, fields = posted.next(1)
    assert path == "/request" and (fields["artist"], fields["title"]) == ("Radiohead", "Creep")
    assert "youtube" not in fields, fields
