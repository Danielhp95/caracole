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
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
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
SILVANA = "7e4wO8wrHh0"  # the owner's second example: the artist's own upload
SILVANA_VIDEO = {"id": SILVANA, "title": "Silvana Estrada — Qué Problema (Visualizer)", "channel": "Silvana Estrada",
                 "duration": 206.0}


class FakeSheet:
    """``caracole youtube --sheet --progress``: its stages said, up to the chords, which run until ``hold`` is set.
    ``caracole youtube --search --progress`` (``searches``: the queries asked), once ``cfg`` is set: what the real one
    keeps, the video the owner gave as YouTube's first (``example``: Vikingos veganos, unless a test sets another) and
    its thumbnail, at once."""

    def __init__(self):
        self.ran: list[tuple[str, ...]] = []
        self.searches: list[str] = []
        self.videos: list[str] = []
        self.hold = threading.Event()
        self.cfg = None
        self.example = VIKINGOS_VIDEO

    def search(self, query, stage):
        from caracole.youtube_search import KV_PREFIX, query_key, thumb_path

        self.searches.append(query)
        stage("video", "running")
        conn = db.connect(self.cfg.db_path)
        try:
            from caracole.db import kv_set_json

            kv_set_json(conn, KV_PREFIX + query_key(query), {
                "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "query": query, "thumb": True,
                "video": {**self.example, "url": f"https://www.youtube.com/watch?v={self.example['id']}"}})
            conn.commit()
        finally:
            conn.close()
        path = thumb_path(self.cfg, self.example["id"])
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
                "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "thumb": True,
                "video": {**self.example, "id": video_id, "url": f"https://www.youtube.com/watch?v={video_id}"}})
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
        "Make a sheetFrom a YouTube video or an audio file")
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


def test_a_song_with_a_sheet_makes_auto_chords_beside_it_after_its_own_tiles(able, live, sheet, browser):
    # The owner's widening of 2026-12-04: a song that has a sheet offers its auto chords too, in words of their own,
    # the row after the song's own tiles (the sheets a song has stay the top of its card).
    from test_render_all import human_sheet

    base, posted = live
    conn = db.connect(able.db_path)
    try:
        song = add_song(conn, "Nick Cani", "Vikingos veganos")
        human_sheet(conn, able, song)
        conn.commit()
    finally:
        conn.close()
    browser.open(base)
    opened(browser, song)
    card = cards.open_card(browser, line(song))
    opener = json.dumps(card + " button.make-open")
    assert browser.wait(f"document.querySelector({opener}) !== null")
    assert browser.js(f"document.querySelector({opener}).textContent") == (
        "Make auto chordsBeside its sheet, from a YouTube video or an audio file")
    # After the tiles: its card's parts in order, the tiles before the row.
    order = browser.js(f"(() => {{ const c = document.querySelector({json.dumps(card)}); "
                       "const t = c.querySelector('.tiles'), m = c.querySelector('div.make-sheet'); "
                       "return Boolean(t && m && (t.compareDocumentPosition(m) & Node.DOCUMENT_POSITION_FOLLOWING)); "
                       "})()")
    assert order is True
    cards.make_sheet(browser, card)
    dialog = f"document.querySelector({json.dumps(card + ' dialog.make-sheet')})"
    assert browser.js(f"{dialog}.querySelector('h2').textContent") == "Auto chords for Vikingos veganos"
    assert browser.js(f"{dialog}.querySelector('form.youtube-sheet button[type=submit]').textContent") == (
        "Make auto chords")
    assert browser.js(f"{dialog}.querySelector('form.audio-sheet button').textContent") == "Choose an audio file"
    assert browser.js(f"{dialog}.querySelector('.make-hint').textContent") == (
        "Chords from the audio, lyrics from the lyrics sites. A few minutes.")
    browser.type(PASTED)
    browser.click(card + ' form.youtube-sheet button[type="submit"]')
    path, fields = posted.next(0)
    assert (path, fields) == ("/youtube", {"csrf": "tok", "song": str(song.id), "identity": song.key,
                                           "youtube": PASTED})


SITES_FIRST = "Chords from the audio, lyrics from the lyrics sites, else heard from the audio. A few minutes."
SITES_ONLY = "Chords from the audio, lyrics from the lyrics sites. A few minutes."  # where no words are heard
SLOW = " (up to half an hour when they're heard)"


@pytest.mark.parametrize("member, title", [
    ({"ok": True, "hears": True, "why": None, "songs": [], "time": "up to half an hour"}, SITES_FIRST + SLOW),
    ({"ok": True, "hears": True, "why": None, "songs": [], "time": "a couple of minutes"}, SITES_FIRST),
    ({"ok": True, "hears": False, "why": None, "songs": [], "time": "a couple of minutes"}, SITES_ONLY),
    ({"ok": False, "why": "no GPU", "songs": [], "time": ""}, SITES_ONLY),
    (None, SITES_ONLY),
], ids=["cpu", "gpu", "turned-off", "cannot", "no-member"])
def test_make_a_sheet_says_what_a_sheet_is_made_of_by_where_the_words_are_heard(able, live, sheet, browser,
                                                                                monkeypatch, member, title):
    # ``server.transcribe`` (library_page.transcribe_member) says whether and how long a transcription takes here;
    # only a CPU's "up to half an hour" is added to the dialog's line, never where it can't or the member is absent;
    # and the words are said heard from the audio only where it transcribes, `hears` (never on the phone, nor with
    # `[autochords] transcribe` off).
    import caracole.library_page as library_page

    monkeypatch.setattr(library_page, "transcribe_member", lambda conn, cfg, overrides: member)
    base, posted = live
    song = wanted(able)
    browser.open(base)
    opened(browser, song)
    card = cards.open_card(browser, line(song))
    cards.make_sheet(browser, card)
    assert browser.js(f"document.querySelector({json.dumps(card + ' .make-hint')}).textContent") == title


def test_make_a_sheet_closes_by_its_close_by_escape_and_by_back(able, live, sheet, browser):
    # Its dialog is a step of the page's history while it is open: × and Escape take it back, Back closes it; the
    # focus goes back to Make a sheet, and nothing is sent.
    base, posted = live
    song = wanted(able)
    browser.open(base)
    opened(browser, song)
    card = cards.open_card(browser, line(song))
    dialog = f"document.querySelector({json.dumps(card + ' dialog.make-sheet')})"
    opener = f"document.querySelector({json.dumps(card + ' button.make-open')})"
    for how in ("close", "escape", "back"):
        cards.make_sheet(browser, card)
        assert browser.js("history.state && history.state.make") == 1, how
        if how == "close":
            browser.click(card + " dialog.make-sheet .make-close")
        elif how == "escape":
            browser.press("Escape")
        else:
            browser.js("history.back()")
        assert browser.wait(f"!{dialog}.open"), how
        assert browser.wait("!(history.state && history.state.make)"), how
        assert browser.wait(f"document.activeElement === {opener}"), how
        assert browser.js("document.documentElement.classList.contains('sheet-open')") is False
    assert posted == []


def test_make_a_sheet_on_a_phone_is_a_sheet_from_the_bottom_its_targets_a_thumbs(able, live, sheet, tmp_path):
    from test_web_page_steps import driven

    base, _ = live
    song = wanted(able)
    page = driven(tmp_path, 390)
    try:
        page.open(base)
        opened(page, song)
        card = cards.open_card(page, line(song))
        opener = json.dumps(card + " button.make-open")
        assert page.wait(f"document.querySelector({opener}) !== null")
        assert page.js(f"document.querySelector({opener}).getBoundingClientRect().height") >= 44
        cards.make_sheet(page, card)
        sheet = f"document.querySelector({json.dumps(card + ' dialog.make-sheet')})"
        assert page.wait(f"{sheet}.getAnimations().every((a) => a.playState === 'finished')")  # risen
        box = page.js(f"(() => {{ const r = {sheet}.getBoundingClientRect(); "
                      "return [r.left, Math.round(r.bottom), r.width]; })()")
        assert box == [0, 844, 390], box
        small = page.js(f"[...document.querySelectorAll({json.dumps(card + ' dialog.make-sheet button')})]"
                        ".filter((b) => b.getBoundingClientRect().height < 44).map((b) => b.className)")
        assert small == [], small
    finally:
        page.close()


def test_the_request_form_sends_its_youtube_video(able, live, sheet, browser):
    # The song searched for and not found: Request opens the form, filled in from the query; the video pasted.
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "Nick Cani - Vikingos veganos")
    request = "document.querySelector('#results section.nothing .miss-request')"
    assert browser.wait(f"{answer_to('Nick Cani - Vikingos veganos')} && {request} !== null")
    browser.js(f"{request}.click()")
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


# The video YouTube has for the search, picked in the request form (library.js pickVideo): its tile's thumbnail, its
# title's address, its channel and length, whether the plain field shows, and the address the form will send.
FOUND = "document.querySelector('#found .youtube-found')"
PICKED = """(() => {
  const form = document.querySelector('form.request-form'), tile = form.querySelector('.yt-picked');
  const field = form.elements.namedItem('youtube');
  if (!tile) return { tile: false, field: field.closest('label').checkVisibility(), sends: field.value };
  const img = tile.querySelector('img.yt-thumb');
  return { tile: true, thumb: img ? img.getAttribute('src') : null, served: img ? img.naturalWidth : 0,
           title: tile.querySelector('.yt-title a').getAttribute('href'), meta: tile.querySelector('.yt-meta').textContent,
           drop: tile.querySelector('button.yt-drop').getAttribute('aria-label'),
           field: field.closest('label').checkVisibility(), sends: field.value };
})()"""
# Every button under the results that requests or makes something, by its words: one Request where the sites found
# nothing, the form's own once it is open, and no Make sheet.
ASKS = ("[...document.querySelectorAll('#results button')].filter((b) => b.checkVisibility() && "
        "/Request|Make/.test(b.textContent)).map((b) => b.textContent.trim())")


def test_a_search_with_no_sheet_finds_youtubes_first_video_and_the_request_form_has_it_picked(able, live, sheet,
                                                                                            browser):
    # The owner's pick 2B of 2026-12-18. The query settles: the page asks YouTube once (POST /youtube/search, a job);
    # the video found has no card and no button of its own: one quiet line in the box of what found nothing says so,
    # and Request opens the form with the video picked in it, its thumbnail from caracole serve.
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "Nick Cani - Vikingos veganos")
    assert browser.wait(f"{answer_to('Nick Cani - Vikingos veganos')} && {FOUND} !== null", timeout=20), \
        browser.js("document.getElementById('found').textContent")
    assert sheet.searches == ["Nick Cani - Vikingos veganos"]
    assert [p for p, _ in posted] == ["/youtube/search"]
    assert browser.js(f"{FOUND}.textContent") == "A video was found on YouTube"
    assert browser.js(f"{FOUND}.parentElement.matches('#found section.nothing .miss-box .miss-text')")
    assert browser.js(f"{FOUND}.querySelector('button, a') === null")
    assert browser.js("document.querySelector('#found .youtube-row, #found .youtube-box > *') === null")
    assert browser.js(ASKS) == ["Request"]  # the miss's, the one way
    browser.click("#found section.nothing .miss-request")
    assert browser.wait("document.getElementById('request-box').open")
    fields = browser.js("['artist', 'title', 'youtube'].map((n) => "
                        "document.querySelector(`form.request-form [name=${n}]`).value)")
    address = f"https://www.youtube.com/watch?v={VIKINGOS}"
    assert fields == ["Nick Cani", "Vikingos veganos", address]
    assert browser.wait(f"{PICKED}.served === 480")  # its thumbnail, served
    assert browser.js(PICKED) == {"tile": True, "thumb": f"/youtube/thumb/{VIKINGOS}.jpg", "served": 480,
                                  "title": address, "meta": "kintanedu · 3:42", "drop": "Don't use this video",
                                  "field": False, "sends": address}
    assert browser.js(ASKS) == ["Request", "Request"]  # and the form's own, which sends it
    assert len(posted) == 1  # nothing sent until you press Request
    # ×: the video dropped, the plain field back, empty, the focus in it; the search's next answer picks it no more.
    browser.click("form.request-form .yt-drop")
    assert browser.js(PICKED) == {"tile": False, "field": True, "sends": ""}
    assert browser.js("document.activeElement === document.querySelector('form.request-form [name=youtube]')")
    search(browser, "Nick Cani - Vikingos veganos")  # typed again: its answer drawn again
    assert browser.wait(f"{answer_to('Nick Cani - Vikingos veganos')} && {FOUND} !== null")
    time.sleep(0.3)
    assert browser.js(PICKED)["tile"] is False and browser.js(PICKED)["sends"] == ""
    # Searched otherwise, the video comes back from what was kept ("found": the page sends nothing for it), picked.
    browser.press("Escape")
    search(browser, "vikingos veganos - nick cani")
    assert browser.wait(f"{answer_to('vikingos veganos - nick cani')} && {FOUND} !== null && {PICKED}.tile")
    assert sheet.searches == ["Nick Cani - Vikingos veganos"] and len(posted) == 1
    # A query YouTube was asked nothing about: no video stays picked from the one before.
    browser.press("Escape")
    search(browser, "zz")
    assert browser.wait(f"!{PICKED}.tile && {PICKED}.sends === ''")


def test_the_one_request_sends_the_video_picked_and_the_form_closes(able, live, sheet, browser):
    # Request in the box, then the form's Request: POST /request with the names and the video found; the form closes,
    # nothing stays picked, and the song's line under "Just requested" says how it goes.
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "Nick Cani - Vikingos veganos")
    assert browser.wait(f"{answer_to('Nick Cani - Vikingos veganos')} && {FOUND} !== null", timeout=20)
    browser.click("#found section.nothing .miss-request")
    assert browser.wait(f"document.getElementById('request-box').open && {PICKED}.tile")
    browser.click('form.request-form button[type="submit"]')
    path, fields = posted.next(1)
    assert path == "/request" and fields["youtube"] == f"https://www.youtube.com/watch?v={VIKINGOS}"
    assert (fields["artist"], fields["title"]) == ("Nick Cani", "Vikingos veganos")
    assert browser.wait("!document.getElementById('request-box').open")
    assert browser.wait("(document.querySelector('#requested-list .progress') || {}).dataset.tone === 'running'")
    assert browser.js(PICKED) == {"tile": False, "field": False, "sends": ""}  # folded away with the form, empty
    assert browser.js("document.activeElement === document.querySelector('#requested-list .progress')")


def test_a_video_found_beside_results_is_said_under_them_and_picked_in_the_form(able, live, sheet, browser):
    # "Silvana Estrada Que problema": the artist Ultimate Guitar's index knows, the title it lacks. The sites found
    # something, so no box says they found nothing: the line that a video was found is under the results, and the
    # form under them, opened, has the video picked and the names as its own guess has them (/api/search's names),
    # never the query cut at its first space.
    from test_web_page_search import SILVANA, answer_to, search, sites

    base, posted = live
    sites(able, ug=SILVANA)
    browser.open(base)
    search(browser, "Silvana Estrada Que problema")
    assert browser.wait(f"{answer_to('Silvana Estrada Que problema')} && {FOUND} !== null", timeout=20)
    assert browser.js("document.querySelector('#found section.nothing') === null")
    assert browser.js(f"{FOUND}.parentElement.matches('#found .youtube-box')")
    browser.click("#request-box > summary")
    assert browser.wait("document.getElementById('request-box').open")
    fields = browser.js("['artist', 'title', 'youtube'].map((n) => "
                        "document.querySelector(`form.request-form [name=${n}]`).value)")
    assert fields == ["Silvana Estrada", "Que problema", f"https://www.youtube.com/watch?v={VIKINGOS}"]
    assert browser.js(PICKED)["tile"] is True
    assert [p for p, _ in posted] == ["/youtube/search"]  # nothing sent until you press Request


def test_a_video_you_pasted_in_the_form_yourself_is_never_replaced_by_the_one_found(able, live, sheet, browser):
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "radiohead")  # an artist the index names whole: YouTube is asked nothing for it
    assert browser.wait(f"{answer_to('radiohead')} && document.getElementById('request-box').checkVisibility()")
    browser.click("#request-box > summary")
    browser.js("document.querySelector('form.request-form input[name=youtube]').focus()")
    browser.type(PASTED)
    search(browser, "Nick Cani - Vikingos veganos")
    assert browser.wait(f"{answer_to('Nick Cani - Vikingos veganos')} && {FOUND} !== null", timeout=20)
    assert browser.js(PICKED) == {"tile": False, "field": True, "sends": PASTED}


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


def test_where_no_sheet_can_be_made_a_pasted_link_says_why(cfg, sheet, browser, monkeypatch):
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    server, queue, base, posted = serve(cfg, sheet)
    try:
        browser.open(base)
        paste(browser, PASTED)
        note = "document.querySelector('#found .link-note')"
        assert browser.wait(f"{note} !== null && {note}.textContent.startsWith('No sheets')")
        assert browser.js(f"{note}.textContent") == "No sheets from YouTube here: auto-chords isn't installed."
        assert browser.js("document.querySelector('#found .link-form').hidden") is True
        assert posted == []
    finally:
        server.shutdown()
        server.server_close()
        queue.stop()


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
    # artist the video's channel names at the query's start and the title after her, the video picked in it; the
    # pasted link's panel with the name its title gives. Never artist "Silvana" and title "Estrada".
    from test_web_page_search import answer_to, search

    base, posted = live
    sheet.example = SILVANA_VIDEO
    browser.open(base)
    query = "silvana estrada que problema"
    search(browser, query)
    assert browser.wait(f"{answer_to(query)} && {FOUND} !== null", timeout=20), \
        browser.js("document.getElementById('found').textContent")
    assert browser.wait("(document.querySelector('form.request-form [name=artist]') || {}).value === 'Silvana Estrada'")
    browser.click("#found section.nothing .miss-request")
    assert browser.wait("document.getElementById('request-box').open")
    assert browser.js(PICKED)["meta"] == "Silvana Estrada · 3:26"
    fields = browser.js("['artist', 'title', 'youtube'].map((n) => "
                        "document.querySelector(`form.request-form [name=${n}]`).value)")
    assert fields[:2] != ["Silvana", "Estrada"]
    assert fields == ["Silvana Estrada", "que problema", f"https://www.youtube.com/watch?v={SILVANA}"]
    assert [p for p, _ in posted] == ["/youtube/search"]  # nothing sent until you press Request
    # The link pasted: its panel, the name read from the video's title.
    paste(browser, f"https://www.youtube.com/watch?v={SILVANA}")
    panel = "document.querySelector('#found .link-panel')"
    names = f"['artist', 'title'].map((n) => {panel}.querySelector(`input[name=${{n}}]`).value)"
    assert browser.wait(f"{panel} !== null && {names}.join('|') === 'Silvana Estrada|Qué Problema'", timeout=20), \
        browser.js(f"{panel} && {names}")
    assert [p for p, _ in posted] == ["/youtube/search", "/youtube/video"]
