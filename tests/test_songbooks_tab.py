"""The library page's Songbooks tab, in a real browser: served by a real ``caracole serve`` (its queue running
``Fake``, caracole's commands done here with no request), and as the file on disk.

On the left the songbooks as lines, on the right the one opened as a set list: drag a song (or move it with
the keyboard), open it as a card to change where it plays or take it out, get the songs without a sheet, add a song from
your library or the offline indexes, rename or delete the songbook, open its files. Each change is one
``caracole songbook`` command, and the tab says how it goes on the songbook and on the song.
"""

from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import parse_qs

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.looks import look, soft
from helpers.songbooks import FakeChordPro, keep_sheet, render_sheets

from caracole import db
from caracole.get import PROGRESS_PREFIX
from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides, load_overrides, override_key
from caracole.songbook import (
    Setting,
    add_to_songbook,
    delete_songbook,
    load_songbooks,
    make_songbook,
    move_in_songbook,
    remove_from_songbook,
    rename_songbook,
    render_songbooks,
    set_song_setting,
    songbooks_file,
)
from caracole.songs import find_song, update_song
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium

QUICK = {"poll": 100, "undo": 500}  # the page asks /jobs.json every 100 ms
NOW = datetime(2026, 10, 18, 3, 41, tzinfo=UTC)
CAMPFIRE = "#tab=songbooks&book=Campfire"
# How long each of Fake's commands takes at least. caracole's take seconds, and a browser counts a layout shift as
# the tap's (``hadRecentInput``) for half a second after it: each takes longer, so that what a change does once it
# is over is never taken for the tap's, on a busy machine or an idle one.
TAKES = 0.6


class Fake:
    """caracole's commands, done here with no request. ``songbook`` changes songbooks.toml as the command does,
    then makes the songbooks' files again (a stand-in chordpro); ``get`` adds the song from wanted.txt and keeps
    a sheet, its stages said as ``caracole get --progress`` says them. Each takes ``TAKES`` at least, so the page
    sees it run; a songbook named in ``fail`` fails with that error; with ``hold``, an event, each waits for it
    first."""

    def __init__(self, cfg, *, fail=None, hold=None):
        self.cfg = cfg
        self.fail = fail or {}
        self.hold = hold  # an event: each command waits for it
        self.calls: list[list[str]] = []

    def __call__(self, args, emit):
        if self.hold is not None:
            self.hold.wait(20)
        self.calls.append(list(args))
        time.sleep(TAKES)
        conn = db.connect(self.cfg.db_path)
        try:
            if args[0] == "get":
                return self._get(conn, args, emit)
            if args[0] == "songbook":
                return self._songbook(conn, args, emit)
            emit(f"ran {args[0]}")
            return 0
        finally:
            conn.close()

    def _songbook(self, conn, args, emit):
        toml = songbooks_file(self.cfg.library_dir)
        action, rest = args[1], list(args[2:])
        options, words = rest[:rest.index("--")], rest[rest.index("--") + 1:]
        name, others = words[0], words[1:]
        if name in self.fail:
            emit(f"error: {self.fail[name]}")
            return 1
        if action == "make":
            make_songbook(toml, name, others)
        elif action == "add":
            add_to_songbook(toml, name, others)
        elif action == "remove":
            remove_from_songbook(toml, name, others)
        elif action == "move":
            move_in_songbook(toml, name, others[0], int(others[1]))
        elif action == "set":
            said = dict(zip(options[::2], options[1::2]))
            setting = None if "--clear" in options else Setting(
                said.get("--key"), said.get("--mode"), int(said["--capo"]) if "--capo" in said else None,
                said.get("--instrument"), said.get("--variant"))
            set_song_setting(toml, name, others[0], setting)
        elif action == "rename":
            rename_songbook(toml, name, others[0])
        elif action == "delete":
            delete_songbook(toml, name)
        render_songbooks(conn, self.cfg, load_overrides(self.cfg.overrides_file), runner=FakeChordPro())
        emit(f"ran songbook {action}")
        return 0

    def _get(self, conn, args, emit):
        from caracole.wanted import sync_wanted

        def stage(name, state, detail=""):
            emit(PROGRESS_PREFIX + json.dumps({"stage": name, "state": state, "detail": detail}))

        stage("song", "running")
        sync_wanted(conn, self.cfg.wanted_file, datetime.now(UTC))
        stage("song", "done", "in the library")
        stage("sheet", "running")
        time.sleep(0.2)
        song = find_song(conn, override_key(f"{args[-2]} - {args[-1]}"))
        keep_sheet(conn, self.cfg, song, tab_id=700 + song.id)
        render_sheets(conn, self.cfg)
        update_song(conn, song.id, status="found", ug_dirty=False)
        stage("sheet", "done", "tab 1 from Ultimate Guitar")
        return 0


@pytest.fixture
def library(conn, cfg):
    """Creep and De Música Ligera with sheets (both in A minor), Hysteria without one; the songbook Campfire
    of the three, and Road trip of De Música Ligera alone, their files made."""
    songs = {}
    for artist, title, sheet in (("Radiohead", "Creep", True), ("Muse", "Hysteria", False),
                                 ("Soda Stereo", "De Música Ligera", True)):
        songs[title] = add_song(conn, artist, title)
        if sheet:
            keep_sheet(conn, cfg, songs[title], tab_id=len(songs))
    render_sheets(conn, cfg)
    make_songbook(songbooks_file(cfg.library_dir), "Campfire",
                  ["Radiohead - Creep", "Muse - Hysteria", "Soda Stereo - De Música Ligera"])
    make_songbook(songbooks_file(cfg.library_dir), "Road trip", ["Soda Stereo - De Música Ligera"])
    render_songbooks(conn, cfg, Overrides(), runner=FakeChordPro())
    conn.commit()
    return songs


@pytest.fixture
def serve(cfg):
    """``serve(runner)``: caracole serve on a free port, its queue running ``runner`` (``before(app)`` runs before
    it starts; with ``alphatab``, alphaTab's folder, it shows Guitar Pro files in the browser); returns its address
    and the forms the page posted, each (its address, its fields)."""
    started = []

    def start(runner, *, before=None, alphatab=None):
        queue = JobQueue(runner)
        app = WebApp(cfg if alphatab is None else replace(cfg, alphatab_dir=alphatab), queue,
                     allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers=QUICK, searches_lacuerda=False)
        posted: list[tuple[str, dict[str, str]]] = []
        answer = app.handle

        def handle(request):
            if request.method == "POST":
                fields = parse_qs(request.body.decode("utf-8"))
                posted.append((request.target, {k: v[0] for k, v in fields.items() if k != "csrf"}))
            return answer(request)

        app.handle = handle
        if before is not None:  # what is queued before the queue starts: waiting when the page loads
            before(app)
        server = make_server(app, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # stops within 10 ms
        queue.start()
        started.append((server, queue))
        return f"http://127.0.0.1:{server.server_address[1]}/", posted

    yield start
    for server, queue in started:
        queue.stop()
        server.shutdown()
        server.server_close()


def opened(tmp_path, width=1280, height=800, *, dark=False):
    """A Chromium of the test's own, ``width`` × ``height`` (narrower than 500: a phone's, with touch)."""
    try:
        page = Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 500)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    if dark:
        page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
    return page


SIZES = pytest.mark.parametrize("size", [(390, 844), (1280, 800)], ids=["phone", "laptop"])
PHONE = pytest.mark.parametrize("size", [(390, 844)], ids=["phone"])  # the phone's way, a step more than a laptop's

BOOKS = """Array.from(document.querySelectorAll('#songbooks .book-line'))
  .map((b) => [b.querySelector('.book-name').textContent, b.querySelector('.book-meta').textContent])"""
SET = """Array.from(document.querySelectorAll('#songbooks .book .set-line:not(.gone)')).map((li) => [
  li.querySelector('.set-n').textContent, li.querySelector('h3').textContent, li.querySelector('.set-by').textContent,
  (li.querySelector('.plays, .set-missing') || {}).textContent || ''])"""
TITLES = "Array.from(document.querySelectorAll('#songbooks .book .set-line:not(.gone) h3')).map((h) => h.textContent)"
# The titles as they show, top to bottom: a drag moves the lines it passes before it moves any in the page.
SEEN = """Array.from(document.querySelectorAll('#songbooks .book .set-line:not(.gone)'))
  .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)
  .map((li) => li.querySelector('h3').textContent)"""
STATUS = "((document.querySelector('#songbooks .book .book-status') || {}).textContent || '')"
SHOWN = "((s) => { const n = document.querySelector(s); return Boolean(n && n.checkVisibility()); })"

# Notes every layout shift that no input brought about (buffered: since the page loaded), what moved, and when (``at``,
# by the page's clock).
SHIFTS = """(() => {
  window.shifts = [];
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) {
      if (e.hadRecentInput) continue;
      const moved = (e.sources || []).map((s) => (s.node ? s.node.id || String(s.node.className || s.node.nodeName) : "?"));
      window.shifts.push({ value: Math.round(e.value * 10000) / 10000, moved, at: Math.round(e.startTime) });
    }
  }).observe({ type: "layout-shift", buffered: true });
  return true;
})()"""
# The shifts but the masthead's Requests count's, which counts what runs, as on every page that asks for something.
MOVED = "window.shifts.filter((s) => s.value > 0 && JSON.stringify(s.moved) !== '[\"links\"]')"
# The page's clock once the frames under way are drawn: a shift after it (``at``) came after what was drawn by then.
DRAWN = "new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(performance.now()))))"
# When the page hears the server's answer to a form it posts (``window.answered``, by its clock), before its script does.
ANSWERED = """(() => {
  const real = window.fetch;
  window.fetch = (url, init) => real(url, init).then((r) => {
    if (init && init.method === "POST") window.answered = performance.now();
    return r;
  });
  return true;
})()"""
# What a Select's change moved on its own: none of what the tab's opening moved, on the server's answer to the tap
# (``window.answered``, and the frames drawn by ``tab``), which is the tap's, however late a busy machine gives it.
OWN_MOVES = "{moved}.filter((s) => s.at <= window.answered || s.at > {tab})"
STILL = "new Promise((done) => setTimeout(() => requestAnimationFrame(() => requestAnimationFrame(done)), 400))"


def books_toml(cfg):
    return load_songbooks(songbooks_file(cfg.library_dir))


def key(page, name, code):
    for kind in ("keyDown", "keyUp"):
        page.send("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code)


def middles(page, *selectors):
    """Where the middle of each is on the screen, the first scrolled to the screen's middle first."""
    return page.js(f"""(() => {{ const all = {json.dumps(list(selectors))}.map((s) => document.querySelector(s));
        all[0].scrollIntoView({{block: 'center'}});
        return all.map((n) => {{ const r = n.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }});
    }})()""")


# --- the list -----------------------------------------------------------------------------------------------


@PHONE
def test_opening_a_songbook_shows_its_set_list_with_each_songs_setting(serve, cfg, library, tmp_path, size):
    set_song_setting(songbooks_file(cfg.library_dir), "Campfire", "Radiohead - Creep", Setting("G", "dorian", 0))
    url, _ = serve(Fake(cfg))
    with opened(tmp_path, *size) as page:
        page.open(url + "#tab=songbooks")
        page.click('#songbooks .book-line[data-book="Road trip"]')
        assert page.js("document.querySelector('#songbooks .book h2').textContent") == "Road trip"
        if size[0] < 900:  # on a phone the set list takes the screen, and its way back is the list's
            assert not page.js(f"{SHOWN}('#songbooks .book-list')")
            page.click("#songbooks .book-back")
            assert page.js(f"{SHOWN}('#songbooks .book-list')") and not page.js(f"{SHOWN}('#songbooks .book')")
        page.click('#songbooks .book-line[data-book="Campfire"]')
        assert page.js(SET) == [["1", "Creep", "Radiohead", "G Dorian"],
                                ["2", "Hysteria", "Muse", "No sheet yet"],
                                ["3", "De Música Ligera", "Soda Stereo", "Am"]]
        # Creep plays where the songbook says; De Música Ligera as its own version: its line says so to a reader.
        said = page.js("Array.from(document.querySelectorAll('#songbooks .set-open')).map((c) => c.ariaLabel)")
        assert "G Dorian" in said[0] and "original" not in said[0] and "A Minor, its original key" in said[2], said
        titles = page.js("Array.from(document.querySelectorAll('#songbooks .plays')).map((c) => c.title)")
        assert titles == ["Where this songbook plays it", "The original key"], titles
        page.click("#songbooks .set-line .set-open")  # a tap opens the song: its sheet, and where it plays
        assert page.js("document.querySelector('#songbooks .set-card .set-sheet').getAttribute('href')") == \
            "Radiohead/Creep/sheet.html"
        page.click("#songbooks .set-line .set-open")  # and closes it
        assert page.js("document.querySelector('#songbooks .set-card')") is None
        # Its title is its sheet's link, pressed with no card opened; a song with no sheet has its card alone.
        assert page.js("Array.from(document.querySelectorAll('#songbooks .set-line')).map((li) => {"
                       " const a = li.querySelector('h3 a'); return a && a.getAttribute('href'); })")[:2] == \
            ["Radiohead/Creep/sheet.html", None]
        page.js("document.addEventListener('click', (e) => { window.pressed = e.target.closest('a, button').tagName;"
                " e.preventDefault(); }, { once: true })")
        page.click("#songbooks .set-line h3 a")
        assert page.js("window.pressed") == "A"
        assert page.js("document.querySelector('#songbooks .set-card')") is None
        assert "book=Campfire" in page.js("location.hash")
        page.js("window.before = true; location.reload()")
        assert page.wait("window.before === undefined && document.readyState === 'complete'")
        assert page.js("document.querySelector('#songbooks .book h2').textContent") == "Campfire"
        assert page.js("document.documentElement.scrollWidth <= innerWidth")


# --- the set list ---------------------------------------------------------------------------------------------


@SIZES
def test_dragging_a_song_moves_it_and_the_keyboard_can_too(serve, cfg, library, tmp_path, size):
    url, posted = serve(Fake(cfg))
    with opened(tmp_path, *size) as page:
        page.open(url + CAMPFIRE)
        assert page.js(SHIFTS)
        grip = '#songbooks .set-line[data-entry="Radiohead - Creep"] .grip'
        (x, y), (_, below) = middles(page, grip, '#songbooks .set-line[data-entry="Muse - Hysteria"]')
        finger = size[0] < 500  # a phone's drag is a finger's: touch events; a laptop's, the mouse's
        if finger:
            page.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        else:
            page.send("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
        for n in range(1, 9):
            at = y + (below + 12 - y) * n / 8
            if finger:
                page.send("Input.dispatchTouchEvent", type="touchMove", touchPoints=[{"x": x, "y": at}])
            else:
                page.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=at, button="left", buttons=1)
            time.sleep(0.02)
        assert page.js(SEEN) == ["Hysteria", "Creep", "De Música Ligera"]  # it follows the pointer
        if finger:
            page.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        else:
            page.send("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=below + 12, button="left",
                      clickCount=1)
        assert page.wait(f"{STATUS} === 'Moved'", timeout=20), page.js(STATUS)
        assert ("/songbook/move", {"name": "Campfire", "song": "Radiohead - Creep", "position": "2"}) in posted
        assert books_toml(cfg)[0].texts == ("Muse - Hysteria", "Radiohead - Creep", "Soda Stereo - De Música Ligera")
        assert page.js(SET)[1][:2] == ["2", "Creep"]  # numbered by its place now
        # The keyboard: the grip takes ↑ and ↓, the focus stays on it, and a reader hears where the song went.
        page.js("document.querySelector('#songbooks .set-line[data-entry=\"Soda Stereo - De Música Ligera\"] .grip')"
                ".focus()")
        key(page, "ArrowUp", 38)
        assert page.js(TITLES) == ["Hysteria", "De Música Ligera", "Creep"]
        assert page.js("document.activeElement.closest('.set-line').dataset.entry") == "Soda Stereo - De Música Ligera"
        assert page.js("document.querySelector('#songbooks .set-said').textContent") == "De Música Ligera: 2 of 3"
        deadline = time.monotonic() + 20  # sent a moment after the last key, so that ↑ ↑ ↑ is one move
        while len([p for p in posted if p[0] == "/songbook/move"]) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert page.wait(f"{STATUS} === 'Moved'", timeout=20), page.js(STATUS)
        assert books_toml(cfg)[0].texts == ("Muse - Hysteria", "Soda Stereo - De Música Ligera", "Radiohead - Creep")
        assert page.js(TITLES) == ["Hysteria", "De Música Ligera", "Creep"]
        moves = [fields for where, fields in posted if where == "/songbook/move"]
        assert moves[-1] == {"name": "Campfire", "song": "Soda Stereo - De Música Ligera", "position": "2"}
        assert len(moves) == 2  # one move each: a drag sends its drop alone
        page.js(STILL)
        assert page.js(MOVED) == [], page.js("window.shifts")
        assert page.js("document.documentElement.scrollWidth <= innerWidth")


def test_a_drag_the_browser_cancels_puts_the_line_back_and_sends_nothing(serve, cfg, library, tmp_path):
    url, posted = serve(Fake(cfg))
    with opened(tmp_path, 390, 844) as page:
        page.open(url + CAMPFIRE)
        grip = '#songbooks .set-line[data-entry="Radiohead - Creep"] .grip'
        (x, y), (_, below) = middles(page, grip, '#songbooks .set-line[data-entry="Muse - Hysteria"]')
        page.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        for n in range(1, 9):
            page.send("Input.dispatchTouchEvent", type="touchMove",
                      touchPoints=[{"x": x, "y": y + (below + 12 - y) * n / 8}])
            time.sleep(0.02)
        assert page.js(SEEN) == ["Hysteria", "Creep", "De Música Ligera"]  # it follows the finger
        page.send("Input.dispatchTouchEvent", type="touchCancel", touchPoints=[])
        assert page.wait(f"{SEEN}[0] === 'Creep'", timeout=5), page.js(SEEN)
        time.sleep(0.5)  # a move, if one were sent, is posted by now
        assert page.js(TITLES) == ["Creep", "Hysteria", "De Música Ligera"]
        assert [p for p in posted if p[0] == "/songbook/move"] == []
        assert books_toml(cfg)[0].texts[0] == "Radiohead - Creep"


CREEP = '#songbooks .set-line[data-entry="Radiohead - Creep"]'
# Where Creep plays, as its line says it, whole, to a screen reader.
PLAYS = f"document.querySelector('{CREEP} .set-open').ariaLabel.match(/plays in (.*?)(, its original key| here)/)[1]"
MODE = f"document.querySelector('{CREEP} .set-mode')"


def choose(page, control, value):
    """A menu of Creep's card set to ``value``, as a hand sets it."""
    page.js(f"""(() => {{ const s = document.querySelector('{CREEP} {control}'); s.value = {json.dumps(value)};
        s.dispatchEvent(new Event('change', {{ bubbles: true }})); }})()""")


def settings(posted):
    return [fields for where, fields in posted if where == "/songbook/set"]


def until(true, timeout=20.0):
    """Waits for ``true()``, what the server was sent or wrote; returns what it said last."""
    deadline = time.monotonic() + timeout
    while not true() and time.monotonic() < deadline:
        time.sleep(0.02)
    return true()


@PHONE
def test_a_songs_card_changes_its_key_mode_and_capo_at_once(serve, cfg, library, tmp_path, size):
    url, posted = serve(Fake(cfg))
    with opened(tmp_path, *size) as page:
        page.open(url + CAMPFIRE)
        assert page.js(PLAYS) == "A Minor"
        page.click(f"{CREEP} .set-open")
        assert page.js(SHIFTS)
        for _ in range(2):  # A, down to G
            page.click(f"{CREEP} .steps-of:has(.set-mode) .step-minus")
        choose(page, ".set-mode", "dorian")
        page.click(f"{CREEP} .steps-of:has(.set-capo) .step-plus")
        assert page.js(PLAYS) == "G Dorian, capo 1"  # said at once, nothing answered yet
        assert page.wait(f"{STATUS} === 'Changed'", timeout=20), page.js(STATUS)
        assert settings(posted) == [{"name": "Campfire", "song": "Radiohead - Creep", "key": "G", "mode": "dorian",
                                     "capo": "1"}]  # four taps, one command
        assert books_toml(cfg)[0].songs[0].setting == Setting("G", "dorian", 1)
        assert page.js(PLAYS) == "G Dorian, capo 1" and page.js(f"{MODE}.value") == "dorian"
        # Back to the original key: the setting goes.
        assert page.js(f"document.querySelector('{CREEP} .as-own .row-name').textContent") == "Use the original key"
        page.click(f"{CREEP} .as-own")
        assert page.js(PLAYS) == "A Minor"
        assert until(lambda: books_toml(cfg)[0].songs[0].setting is None)
        assert settings(posted)[1:] == [{"name": "Campfire", "song": "Radiohead - Creep", "clear": "1"}]
        assert page.wait(f"{STATUS} === 'Changed'", timeout=20), page.js(STATUS)
        page.js(STILL)
        assert page.js(MOVED) == [], page.js("window.shifts")
        assert page.js("document.documentElement.scrollWidth <= innerWidth")


def test_keys_are_spelt_at_once_as_the_songbook_spells_them(serve, cfg, library, tmp_path):
    from caracole.viewer.theory import MODES, Key, spelling
    from caracole.viewer.version import MODE_NAMES

    url, _ = serve(Fake(cfg, hold=threading.Event()))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        seen = {}
        for n in range(1, 13):
            page.js(f"document.querySelector('{CREEP} .steps-of:has(.set-mode) .step-plus').click()")
            seen[(9 + n) % 12] = page.js(f"[...{MODE}.options].map((o) => o.textContent)")
    assert seen == {t: [f"{spelling(Key(t, m))[t]} {MODE_NAMES[m]}" for m in MODES] for t in range(12)}


def test_taps_while_a_change_runs_go_as_one_more(serve, cfg, library, tmp_path):
    hold = threading.Event()
    url, posted = serve(Fake(cfg, hold=hold))
    up = f"document.querySelector('{CREEP} .steps-of:has(.set-mode) .step-plus').click()"
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        page.js(up)
        assert until(lambda: len(settings(posted)) == 1)
        for _ in range(3):  # each after the one before has settled, the first still running
            page.js(up)
            time.sleep(0.8)
        assert len(settings(posted)) == 1 and page.js(PLAYS) == "C# Minor"
        hold.set()
        assert until(lambda: (books_toml(cfg)[0].songs[0].setting or Setting()).key == "C#")
        assert [x["key"] for x in settings(posted)] == ["Bb", "C#"]
        assert page.wait(f"{STATUS} === 'Changed'", timeout=20) and page.js(PLAYS) == "C# Minor"


def test_a_change_there_and_back_sends_nothing(serve, cfg, library, tmp_path):
    url, posted = serve(Fake(cfg))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        page.click(f"{CREEP} .steps-of:has(.set-mode) .step-plus")
        page.click(f"{CREEP} .steps-of:has(.set-mode) .step-minus")
        time.sleep(1)  # a change, if one were sent, is posted by now
        assert posted == [] and page.js(PLAYS) == "A Minor"


def test_a_change_that_fails_says_so_on_its_song_and_shows_what_the_songbook_has(serve, cfg, library, tmp_path):
    why = "songbooks.toml can't be written: read-only file system."
    url, _ = serve(Fake(cfg, fail={"Campfire": why}))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        page.click(f"{CREEP} .steps-of:has(.set-mode) .step-plus")
        assert page.js(PLAYS) == "Bb Minor"
        assert page.wait(f"(document.querySelector('{CREEP} .progress') || {{}}).textContent?.includes("
                         f"{json.dumps(why)})", timeout=20), page.js(STATUS)
        assert page.js(PLAYS) == "A Minor" and why in page.js(STATUS)
        assert page.js(f"{MODE}.options[{MODE}.selectedIndex].textContent") == "A Minor"


def test_leaving_the_page_or_renaming_sends_a_change_not_sent_yet(serve, cfg, library, tmp_path):
    url, posted = serve(Fake(cfg))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        page.click(f"{CREEP} .steps-of:has(.set-mode) .step-plus")
        page.js(f"document.querySelector('{CREEP} .set-sheet').click()")  # its sheet, at once
        assert until(lambda: settings(posted)) and settings(posted)[0]["key"] == "Bb"
        assert until(lambda: (books_toml(cfg)[0].songs[0].setting or Setting()).key == "Bb")
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        page.js(f"""(() => {{ document.querySelector('{CREEP} .steps-of:has(.set-mode) .step-plus').click();
            const form = document.querySelector('#songbooks form[action="/songbook/rename"]');
            form.elements.new.value = 'Beach nights'; form.requestSubmit(); }})()""")
        assert until(lambda: books_toml(cfg)[0].name == "Beach nights")
        assert [where for where, _ in posted] == ["/songbook/set", "/songbook/set", "/songbook/rename"]
        assert books_toml(cfg)[0].songs[0].setting.key == "B"


def test_a_songs_card_plays_it_on_another_instrument(serve, cfg, library, tmp_path):
    # On an instrument with no capo the key is the key the song sounds in: G dorian at capo 2 is A dorian on the
    # piano, with no capo to set; the instrument is sent once it changes
    set_song_setting(songbooks_file(cfg.library_dir), "Campfire", "Radiohead - Creep", Setting("G", "dorian", 2))
    url, posted = serve(Fake(cfg))
    capo_off = f"document.querySelector('{CREEP} .steps-of:has(.set-capo) .step-plus').ariaDisabled === 'true'"
    with opened(tmp_path, 390, 844) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        choose(page, ".set-inst", "piano")
        assert page.js(PLAYS) == "A Dorian, piano" and page.js(capo_off)
        assert page.wait(f"{STATUS} === 'Changed'", timeout=20), page.js(STATUS)
        assert settings(posted) == [{"name": "Campfire", "song": "Radiohead - Creep", "key": "A", "mode": "dorian",
                                     "instrument": "piano"}]
        assert books_toml(cfg)[0].songs[0].setting == Setting("A", "dorian", None, "piano")  # no capo sent
        # on a ukulele, which takes a capo, from the key it sounds in, with none
        page.click(f"{CREEP} .switch-ukulele")
        assert page.js(PLAYS) == "A Dorian, ukulele" and not page.js(capo_off)
        assert until(lambda: books_toml(cfg)[0].songs[0].setting == Setting("A", "dorian", 0, "ukulele"))
        assert page.js("document.documentElement.scrollWidth <= innerWidth")


def test_a_songs_card_offers_the_variants_of_its_instrument(serve, cfg, library, tmp_path):
    # A whistle comes in several keys: a menu of them, on its default; one is sent with the instrument, Default as the
    # instrument alone, which takes the key off; an instrument with none has no such menu
    url, posted = serve(Fake(cfg))
    shown = f"{SHOWN}('{CREEP} .set-variant')"
    with opened(tmp_path, 390, 844) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        assert not page.js(shown)
        choose(page, ".set-inst", "whistle")
        menu = page.js(f"""(() => {{ const s = document.querySelector('{CREEP} .set-variant');
          return [[...s.options].map((o) => o.textContent), s.options[s.selectedIndex].textContent]; }})()""")
        assert menu == [["Default", "in C", "in D", "in Eb", "in F", "in G", "in A", "in Bb"], "Default"]
        choose(page, ".set-variant", "c")
        assert until(lambda: books_toml(cfg)[0].songs[0].setting is not None)
        assert page.wait(f"{STATUS} === 'Changed'", timeout=20), page.js(STATUS)
        assert settings(posted)[0]["instrument"] == "whistle" and settings(posted)[0]["variant"] == "c"
        choose(page, ".set-variant", "")
        assert until(lambda: len(settings(posted)) == 2)
        assert settings(posted)[1]["instrument"] == "whistle" and "variant" not in settings(posted)[1]
        choose(page, ".set-inst", "piano")
        assert not page.js(shown)


def index(cfg, *songs):
    """The offline Ultimate Guitar index: each (artist key, song key) with a chords version."""
    from caracole.ug.index import mark_built, upsert_rows

    conn = db.connect(cfg.db_path)
    when = datetime(2026, 10, 19, tzinfo=UTC)
    rows = [(1000 + n, a, s, "chords", f"{a}/{s}-chords-{1000 + n}") for n, (a, s) in enumerate(songs)]
    upsert_rows(conn, rows, "1", when)
    mark_built(conn, when)
    conn.commit()
    conn.close()


@PHONE
def test_add_a_song_searches_everything_and_a_site_song_is_looked_up_then_added(serve, cfg, library, tmp_path, size):
    index(cfg, ("oasis", "wonderwall"), ("radiohead", "creep"))
    runner = Fake(cfg)
    url, posted = serve(runner)
    results = """Array.from(document.querySelectorAll('#songbooks .add-results .line')).map((l) => [
      l.querySelector('h3').textContent, (l.querySelector('.line-action button') || {}).textContent || '',
      Boolean(l.querySelector('.line-action button') && l.querySelector('.line-action button').disabled)])"""
    with opened(tmp_path, *size) as page:
        page.open(url + CAMPFIRE)
        page.click("#songbooks .add-song input")
        page.type("crep")  # your songs as you type, a typo and all, by the search's own rules
        assert page.wait(f"{results}.some((r) => r[0] === 'Creep')", timeout=10), page.js(results)
        assert [r for r in page.js(results) if r[0] == "Creep"][0][1:] == ["In it", True]  # in this songbook already
        page.js("document.querySelector('#songbooks .add-song input').select()")
        page.type("wonderwall")
        assert page.wait(f"{results}.some((r) => r[0] === 'Wonderwall')", timeout=10), page.js(results)
        assert posted == []  # typing posts nothing, and asks no site: /api/search reads the local indexes
        boxes = page.js("[...new Set(performance.getEntriesByType('resource').map((r) => new URL(r.name))"
                        ".filter((u) => u.pathname === '/api/search').map((u) => u.searchParams.get('box')))]")
        assert len(boxes) == 1 and boxes[0], boxes  # Add a song's own box: typed on, it stops its own searches alone
        assert page.js(SHIFTS)
        page.js(STILL)
        page.js("window.shifts = []")  # (typed here without keys, the results coming in count as shifts): from Add on
        n = page.js("Array.from(document.querySelectorAll('#songbooks .add-results .line'))"
                    ".findIndex((l) => l.querySelector('h3').textContent === 'Wonderwall')")
        page.click(f"#songbooks .add-results .line:nth-child({n + 1}) .line-action button")
        assert page.wait(f"{TITLES}.length === 4", timeout=5)  # at once, in its place at the end
        assert page.wait(f"{STATUS} === 'Added·Open songbook'", timeout=30), page.js(STATUS)
        assert posted == [("/songbook/add-song", {"name": "Campfire", "artist": "Oasis", "title": "Wonderwall",
                                                  "ug": "oasis/wonderwall"})]
        assert [c[0] for c in runner.calls] == ["get", "songbook"]  # looked up, then put in the songbook
        assert runner.calls[1][:2] == ["songbook", "add"]
        assert page.wait(f"{SET}[3][3] === 'Am'", timeout=10), page.js(SET)
        assert page.js(SET)[3][:3] == ["4", "Wonderwall", "Oasis"]
        assert books_toml(cfg)[0].texts[-1] == "Oasis - Wonderwall"
        page.js(STILL)
        assert page.js(MOVED) == [], page.js("window.shifts")


# --- the songbook's files, and the file on disk -----------------------------------------------------------------


@PHONE
def test_exports_are_the_pdf_the_phone_page_and_chordpro(serve, cfg, library, tmp_path, size):
    url, _ = serve(Fake(cfg))
    with opened(tmp_path, *size) as page:
        page.open(url + CAMPFIRE)
        links = page.js("Array.from(document.querySelectorAll('#songbooks .book-files a'))"
                        ".map((a) => [a.textContent, a.getAttribute('href'), a.getAttribute('target')])")
        assert links == [["PDF", "_songbooks/Campfire/songbook.pdf", None],
                         ["Phone", "_songbooks/Campfire/songbook.html", None],
                         ["ChordPro", "_songbooks/Campfire/songbook.cho", None]]  # each in the same tab
        statuses = page.js("Promise.all(Array.from(document.querySelectorAll('#songbooks .book-files a'))"
                           ".map((a) => fetch(a.href).then((r) => r.status)))")
        assert statuses == [200, 200, 200]  # served, the phone page as the page caracole wrote
        page.click('#songbooks .book-files a[href$="songbook.html"]')
        assert page.wait("location.pathname === '/_songbooks/Campfire/songbook.html'")


@PHONE
def test_the_file_page_shows_the_songbooks_read_only_with_their_commands(conn, cfg, library, tmp_path, size):
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    with opened(tmp_path, *size) as page:
        page.open(path.as_uri() + CAMPFIRE)
        assert page.js(SET) == [["1", "Creep", "Radiohead", "Am"],
                                ["2", "Hysteria", "Muse", "No sheet yet"],
                                ["3", "De Música Ligera", "Soda Stereo", "Am"]]
        # Nothing on it changes anything, and a song is a link to its sheet.
        assert page.js("document.querySelectorAll('#songbooks .book :is(form, input, select, .grip, .set-open, "
                       ".set-get, .book-more-open)').length") == 0
        assert page.js("Array.from(document.querySelectorAll('#songbooks a.set-title')).map((a) => "
                       "a.getAttribute('href'))")[0] == "Radiohead/Creep/sheet.html"
        assert page.js("Array.from(document.querySelectorAll('#songbooks .book-files a'))"
                       ".map((a) => a.textContent)") == ["PDF", "Phone", "ChordPro"]
        commands = page.js("Array.from(document.querySelectorAll('#songbooks .book-commands code'))"
                           ".map((c) => c.textContent)")
        assert commands == [
            "caracole songbook add 'Campfire' 'ARTIST - TITLE'",
            "caracole songbook move 'Campfire' 'Radiohead - Creep' 2",
            "caracole songbook set 'Campfire' 'Radiohead - Creep' --key G --mode dorian --capo 0",
            "caracole songbook remove 'Campfire' 'Radiohead - Creep'",
            "caracole songbook rename 'Campfire' 'NEW NAME'",
            "caracole songbook delete 'Campfire'"], commands
        # + New songbook: Select, on the library, which shows the command to run.
        if size[0] < 900:
            page.click("#songbooks .book-back")  # on a phone, the list is the set list's way back
        page.click("#songbooks .new-book")
        assert page.js(f"{SHOWN}('#list')") and page.js("document.body.classList.contains('selecting')")
        assert page.js("document.documentElement.scrollWidth <= innerWidth")


def test_the_file_pages_commands_run_for_names_that_start_with_a_dash(conn, cfg, tmp_path):
    # The songbook "-M- nights" of a song by -M-, a French artist: each line, run as shown, reaches its command with
    # those names, none taken for an option ("No such option: -M").
    from urllib.parse import quote

    from helpers.cli_lines import parsed

    add_song(conn, "-M-", "Je dis aime")
    make_songbook(songbooks_file(cfg.library_dir), "-M- nights", ["-M- - Je dis aime"])
    conn.commit()
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    with opened(tmp_path) as page:
        page.open(path.as_uri() + "#tab=songbooks&book=" + quote("-M- nights"))
        assert page.wait("document.querySelectorAll('#songbooks .book-commands code').length === 6")
        commands = page.js("Array.from(document.querySelectorAll('#songbooks .book-commands code'))"
                           ".map((c) => c.textContent)")
    name, song = "-M- nights", "-M- - Je dis aime"
    assert [parsed(line) for line in commands] == [
        (("songbook", "add"), {"name": name, "songs": ("ARTIST - TITLE",)}),
        (("songbook", "move"), {"name": name, "song": song, "position": 2}),
        (("songbook", "set"), {"name": name, "song": song, "key": "G", "mode": "dorian", "capo": 0, "instrument": None,
                                  "variant": None, "clear": False}),
        (("songbook", "remove"), {"name": name, "songs": (song,)}),
        (("songbook", "rename"), {"name": name, "new": "NEW NAME"}),
        (("songbook", "delete"), {"name": name})], commands


# --- touch, contrast, dark mode ---------------------------------------------------------------------------------


# --- a song's Guitar Pro mark -----------------------------------------------------------------------------------


# --- the songbooks' changes: where they come from, and how they end ---------------------------------------------


def new_songbook(page):
    """+ New songbook, from wherever the page is: the Songbooks tab, its list (on a phone, back from a set list), then
    its button, which turns Select on, on the library, its bar ready for the name (unfolded on a phone)."""
    page.click("#tab-songbooks")
    if not page.js(f"{SHOWN}('#songbooks .new-book')"):
        page.click("#songbooks .book-back")
    page.click("#songbooks .new-book")
    assert page.wait("document.body.classList.contains('selecting')")


def test_select_makes_a_songbook_and_the_tab_opens_on_it(serve, cfg, library, tmp_path):
    hold = threading.Event()
    url, posted = serve(Fake(cfg, hold=hold))
    with opened(tmp_path, 390, 844) as page:
        page.open(url)
        assert page.js(SHIFTS) and page.js(ANSWERED)
        new_songbook(page)
        page.click('#list [data-id="%d"] .pick' % library["Hysteria"].id)
        page.click('#list [data-id="%d"] .pick' % library["Creep"].id)
        page.click(".pick-name")
        page.type("Beach nights")
        page.click(".pickbar-form button[type=submit]")
        # The tab opens on the songbook at once, its songs in the order picked, and says how it goes.
        assert page.wait(f"{SHOWN}('#songbooks') && document.querySelector('#songbooks .book h2').textContent === "
                         "'Beach nights'", timeout=10)
        # It opens on the server's answer to the tap (OWN_MOVES). The make is held until then, and ends after.
        tab = page.js(DRAWN)
        hold.set()
        assert page.js(TITLES) == ["Hysteria", "Creep"]
        assert page.wait(f"{STATUS} === 'Made·Open songbook'", timeout=20), page.js(STATUS)
        assert page.js(TITLES) == ["Hysteria", "Creep"] and "book=Beach+nights" in page.js("location.hash")
        assert [b[0] for b in page.js(BOOKS)] == ["Campfire", "Road trip", "Beach nights"]
        assert not page.js("document.body.classList.contains('selecting')")
        assert page.js("Array.from(document.querySelectorAll('.pick-into input')).map((o) => o.value)") == [
            "", "Campfire", "Road trip", "Beach nights"]
        assert posted[0][0] == "/songbook/make"
        page.js(STILL)
        assert page.js(OWN_MOVES.format(moved=MOVED, tab=tab)) == [], page.js("window.shifts")


def test_new_songbook_takes_the_step_out_of_the_library_back_so_one_back_after_make_is_the_library(
        serve, cfg, library, tmp_path):
    # The page's history, from the library as it opened (A): the Songbooks tab is a step out of it (B, tabs.js's
    # { tab: 1 }); + New songbook takes that step back, as the Library tab does, the library shown at once and its
    # name field ready (A again, B after it); Make opens the songbook made, a step out again (C in B's place). So
    # one Back is the library, and the one after leaves the page: never a second library entry for a Back that
    # changes nothing.
    url, _ = serve(Fake(cfg))
    marked = "Boolean(history.state && history.state.tab)"
    with opened(tmp_path, 390, 844) as page:
        page.open(url)
        n = page.js("history.length")
        page.click("#tab-songbooks")
        assert page.wait("window.caracoleTabs.current() === 'songbooks'")
        assert page.js(f"[history.length, {marked}]") == [n + 1, True]
        page.click("#songbooks .new-book")
        assert page.wait(f"document.body.classList.contains('selecting') && !{marked}")
        assert page.js(f"[window.caracoleTabs.current(), history.length, {SHOWN}('#list')]") == ["library", n + 1, True]
        assert page.js("document.activeElement === document.querySelector('.pick-name')")
        page.click('#list [data-id="%d"] .pick' % library["Creep"].id)
        page.click(".pick-name")
        page.type("Beach nights")
        page.click(".pickbar-form button[type=submit]")
        assert page.wait(f"{SHOWN}('#songbooks') && document.querySelector('#songbooks .book h2').textContent === "
                         "'Beach nights'", timeout=10)
        assert page.js(f"[history.length, {marked}]") == [n + 1, True]
        page.js("window.before = true; history.back()")
        assert page.wait(f"window.caracoleTabs.current() === 'library' && {SHOWN}('#list')")
        assert page.js(f"[history.length, {marked}, window.before]") == [n + 1, False, True]
        page.js("setTimeout(() => history.back(), 0)")  # nothing of the page's left before it: the browser's blank page
        assert page.wait("window.before === undefined && document.readyState === 'complete'")


def test_requests_under_way_leave_the_panel_of_the_songs_picked_alone(serve, cfg, conn, library, tmp_path):
    # Two requests or more have a list of their own at the page's lower right, where the panel is: it stuck out from
    # under it, and took the room the page's end keeps for the panel.
    add_song(conn, "Muse", "Uprising")
    conn.commit()
    hold = threading.Event()
    url, _ = serve(Fake(cfg, hold=hold))
    boxes = """(() => { const r = (n) => n.getBoundingClientRect(); const tray = document.getElementById('tray');
      return {tray: tray.checkVisibility() ? r(tray).bottom : null, panel: r(document.querySelector('.pickbar')).top,
        end: r(document.querySelector('.lib-about')).bottom}; })()"""
    try:
        with opened(tmp_path, 800, 700) as page:
            page.open(url)
            for title in ("Hysteria", "Uprising"):
                page.js(f"[...document.querySelectorAll('#list article')].find((a) => a.querySelector('h3').textContent "
                        f"=== '{title}').querySelector('form.fetch button').click()")
            assert page.wait(f"{SHOWN}('#tray')", timeout=10)
            new_songbook(page)
            # The page's end scrolls clear of the panel.
            assert page.wait(f"(window.scrollTo(0, document.documentElement.scrollHeight), {boxes}.end <= {boxes}.panel)"), (
                page.js(boxes))
            assert page.js(boxes)["tray"] is None
            page.click(".pick-done")
            assert page.js(f"{SHOWN}('#tray')")
    finally:
        hold.set()


def test_select_adds_to_a_songbook_there_is_and_the_tab_opens_on_it(serve, cfg, library, tmp_path):
    hold = threading.Event()
    url, posted = serve(Fake(cfg, hold=hold))
    with opened(tmp_path) as page:
        page.open(url)
        assert page.js(SHIFTS) and page.js(ANSWERED)
        new_songbook(page)
        page.click('#list [data-id="%d"] .pick' % library["Creep"].id)
        page.click('.pick-into input[value="Road trip"]')
        page.click(".pickbar-form button[type=submit]")
        assert page.wait(f"{SHOWN}('#songbooks') && document.querySelector('#songbooks .book h2').textContent === "
                         "'Road trip'", timeout=10)
        tab = page.js(DRAWN)  # opened on the server's answer to the tap, as a make's is
        hold.set()
        assert page.js(TITLES) == ["De Música Ligera", "Creep"]  # at its end, at once
        assert page.wait(f"{STATUS} === 'Added·Open songbook'", timeout=20), page.js(STATUS)
        assert page.js(SET)[1] == ["2", "Creep", "Radiohead", "Am"]
        assert posted == [("/songbook/add", {"name": "Road trip", "songs": str(library["Creep"].id)})]
        page.js(STILL)
        assert page.js(OWN_MOVES.format(moved=MOVED, tab=tab)) == [], page.js("window.shifts")


def test_select_refused_says_why_in_its_bar_and_keeps_the_picks(serve, cfg, library, tmp_path):
    url, _ = serve(Fake(cfg))
    with opened(tmp_path) as page:
        page.open(url)
        new_songbook(page)
        page.click('#list [data-id="%d"] .pick' % library["Creep"].id)
        page.click(".pick-name")
        page.type("CAMPFIRE")
        page.click(".pickbar-form button[type=submit]")
        assert page.wait("document.querySelector('.pick-error').textContent !== ''", timeout=10)
        assert "is there already" in page.js("document.querySelector('.pick-error').textContent")
        assert page.js("document.body.classList.contains('selecting')") and page.js(f"{SHOWN}('#list')")
        assert page.js("document.querySelector('.pick-count').textContent") == "1 song picked"
        assert not page.js("document.querySelector('.pickbar-form button[type=submit]').disabled")


@PHONE
def test_a_make_that_fails_keeps_its_songbook_says_why_and_gives_the_picks_back(serve, cfg, library, tmp_path, size):
    # Select's make, queued, then failed where it ran: songbooks.toml hasn't got the songbook, which was never deleted.
    # Its line and its set list stay, its status line says why (with Details), and Select's panel has its ticks again.
    why = "songbooks.toml can't be written: read-only file system."
    runner = Fake(cfg, fail={"Brand new": why})
    url, _ = serve(runner)
    with opened(tmp_path, *size) as page:
        page.open(url)
        new_songbook(page)
        page.click('#list [data-id="%d"] .pick' % library["Hysteria"].id)
        page.click('#list [data-id="%d"] .pick' % library["Creep"].id)
        page.click(".pick-name")
        page.type("Brand new")
        page.click(".pickbar-form button[type=submit]")
        assert page.wait(f"{SHOWN}('#songbooks') && document.querySelector('#songbooks .book h2').textContent === "
                         "'Brand new'", timeout=5)
        assert page.wait(f"{STATUS}.includes(\"songbooks.toml can't be written\")", timeout=20), page.js(STATUS)
        page.js(STILL)
        page.click("#songbooks .book h2")  # a click, and a key: nothing that says so goes
        page.press("Tab")
        assert "Details" in page.js(STATUS) and why in page.js(STATUS)
        assert page.js("document.querySelector('#songbooks .book h2').textContent") == "Brand new"
        assert page.js(TITLES) == ["Hysteria", "Creep"]
        books = page.js(BOOKS)
        assert [b[0] for b in books] == ["Campfire", "Road trip", "Brand new"], books
        assert books[2][1] == "2 songs · not made", books
        # Nothing on it to change but by making it again, from Select (+ New songbook), which has the picks
        # and says why.
        assert page.js("document.querySelector('#songbooks .book .book-files .hint').textContent") == (
            "Not made. + New songbook makes it again.")
        assert page.js("document.querySelectorAll('#songbooks .book .set-line button:not([disabled]), "
                       "#songbooks .book .book-more button:not([disabled])').length") == 0
        assert page.js(f"!{SHOWN}('#songbooks .book .add-song')")
        assert page.js("document.querySelector('.pick-count').textContent") == "2 songs picked"
        assert page.js("document.querySelector('.pick-name').value") == "Brand new"
        assert why in page.js("document.querySelector('.pick-error').textContent")
        assert [b.name for b in books_toml(cfg)] == ["Campfire", "Road trip"]
        # Made again once the file can be written: the songbook as new, its controls back.
        runner.fail.clear()
        new_songbook(page)
        assert page.js("document.querySelector('.pick-name').value") == "Brand new"
        page.click(".pickbar-form button[type=submit]")
        assert page.wait(f"{STATUS} === 'Made·Open songbook'", timeout=20), page.js(STATUS)
        assert page.js(TITLES) == ["Hysteria", "Creep"] and page.js(f"{SHOWN}('#songbooks .book .add-song')")
        assert page.js("document.querySelectorAll('#songbooks .book .set-line .grip:not([disabled])').length") == 2
        assert re.fullmatch(r"2 songs · 1 without a sheet · " + MADE_DAY, page.js(BOOKS)[2][1]), page.js(BOOKS)
    assert [b.name for b in books_toml(cfg)] == ["Campfire", "Road trip", "Brand new"]


@PHONE
def test_a_songbook_that_couldnt_be_made_goes_once_made_under_another_name_or_forgotten(serve, cfg, library,
                                                                                        tmp_path, size):
    # Its picks given back, made under another name: the one that couldn't be made goes, the new one in its place.
    # Another that couldn't be made, not made again: Forget it takes it off the tab, the list back.
    why = "songbooks.toml can't be written: read-only file system."
    runner = Fake(cfg, fail={"Brand new": why, "Other": why})
    url, _ = serve(runner)

    def make(name, *titles):
        new_songbook(page)
        for title in titles:
            page.click('#list [data-id="%d"] .pick' % library[title].id)
        page.js("document.querySelector('.pick-name').value = ''")
        page.click(".pick-name")
        page.type(name)
        page.click(".pickbar-form button[type=submit]")
        assert page.wait(f"{SHOWN}('#songbooks') && document.querySelector('#songbooks .book h2').textContent === "
                         f"{json.dumps(name)}", timeout=5)

    with opened(tmp_path, *size) as page:
        page.open(url)
        make("Brand new", "Hysteria", "Creep")
        assert page.wait(f"{STATUS}.includes(\"songbooks.toml can't be written\")", timeout=20), page.js(STATUS)
        make("Beach nights")  # the picks it gave back, under another name
        assert page.wait(f"{STATUS} === 'Made·Open songbook'", timeout=20), page.js(STATUS)
        assert page.js(TITLES) == ["Hysteria", "Creep"]
        assert [b[0] for b in page.js(BOOKS)] == ["Campfire", "Road trip", "Beach nights"], page.js(BOOKS)
        make("Other", "De Música Ligera")
        assert page.wait(f"{STATUS}.includes(\"songbooks.toml can't be written\")", timeout=20), page.js(STATUS)
        assert page.js(BOOKS)[3] == ["Other", "1 song · not made"], page.js(BOOKS)
        page.click("#songbooks .book .book-forget")
        open_now = "((document.querySelector('#songbooks .book h2') || {}).textContent || '')"
        assert page.wait(f"{open_now} !== 'Other'", timeout=5)
        assert page.js(open_now) == ("" if size[0] < 900 else "Campfire")  # the list; beside it, the first one
        assert [b[0] for b in page.js(BOOKS)] == ["Campfire", "Road trip", "Beach nights"], page.js(BOOKS)
        assert "book=" not in page.js("location.hash")
        assert page.js("document.activeElement.closest('#songbooks') !== null")  # the focus stays on the tab
    assert [b.name for b in books_toml(cfg)] == ["Campfire", "Road trip", "Beach nights"]


def test_renaming_then_deleting_a_songbook_stay_on_the_tab(serve, cfg, library, tmp_path):
    url, _ = serve(Fake(cfg))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        assert page.js(SHIFTS)
        page.click("#songbooks .book-more-open")
        page.click('#songbooks form[action="/songbook/rename"] input[name="new"]')
        page.js("document.querySelector('#songbooks form[action=\"/songbook/rename\"] input[name=\"new\"]').select()")
        page.type("Beach nights")
        page.click('#songbooks form[action="/songbook/rename"] button')
        assert page.wait(f"{STATUS} === 'Renamed'", timeout=20), page.js(STATUS)
        assert page.js("document.querySelector('#songbooks .book h2').textContent") == "Beach nights"
        assert [b[0] for b in page.js(BOOKS)] == ["Beach nights", "Road trip"]
        assert "book=Beach+nights" in page.js("location.hash")
        assert page.js("Array.from(document.querySelectorAll('.pick-into input')).map((o) => o.value)") == [
            "", "Beach nights", "Road trip"]
        if page.js("document.querySelector('#songbooks .book-more').hidden"):
            page.click("#songbooks .book-more-open")
        page.click('#songbooks form[action="/songbook/delete"] input[type="checkbox"]')
        page.click('#songbooks form[action="/songbook/delete"] button')
        assert page.wait(f"{STATUS} === 'Deleted'", timeout=20), page.js(STATUS)
        # Deleted: it says so where it was, nothing left on it to change, until your next click or key.
        assert page.js("document.querySelectorAll('#songbooks .book form, #songbooks .book .grip').length") == 0
        assert books_toml(cfg) == [books_toml(cfg)[0]] and books_toml(cfg)[0].name == "Road trip"
        page.js(STILL)
        assert page.js(MOVED) == [], page.js("window.shifts")


def test_a_refused_change_says_why_where_it_was_asked(serve, cfg, library, tmp_path):
    url, _ = serve(Fake(cfg))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click("#songbooks .book-more-open")
        page.js("document.querySelector('#songbooks form[action=\"/songbook/rename\"] input[name=\"new\"]').value = "
                "'.hidden'")
        page.click('#songbooks form[action="/songbook/rename"] button')
        assert page.wait(f"{STATUS}.includes('dot')", timeout=10), page.js(STATUS)
        assert page.js("document.querySelector('#songbooks .book-status').dataset.tone") == "failed"
        assert page.js("Array.from(document.querySelectorAll('#songbooks .book button')).every((b) => !b.disabled)")


def test_a_failed_change_says_why_on_its_songbook_with_its_details(serve, cfg, library, tmp_path):
    url, _ = serve(Fake(cfg, fail={"Campfire": "songbooks.toml can't be written: read-only file system."}))
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click('#songbooks .set-line[data-entry="Muse - Hysteria"] .set-open')
        page.click('#songbooks .set-line[data-entry="Muse - Hysteria"] .set-out')
        assert page.wait(f"{STATUS}.includes(\"songbooks.toml can't be written\")", timeout=20), page.js(STATUS)
        assert "Details" in page.js(STATUS)
        assert page.js(TITLES) == ["Creep", "Hysteria", "De Música Ligera"]  # still in it


def test_a_change_on_its_way_when_the_page_loads_shows_on_its_songbook(serve, cfg, library, tmp_path):
    from caracole.web.app import Request

    def move(app):  # from another tab, say
        sent = {"host": "127.0.0.1", "content-type": "application/x-www-form-urlencoded",
                "sec-fetch-site": "same-origin"}
        body = "csrf=tok&name=Campfire&song=Muse+-+Hysteria&position=3".encode()
        assert app.handle(Request("POST", "/songbook/move", sent, body)).status == 303

    hold = threading.Event()
    url, _ = serve(Fake(cfg, hold=hold), before=move)
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        assert page.js(STATUS) in ("Queued", "Moving the song")
        hold.set()
        assert page.wait(f"{STATUS} === 'Moved'", timeout=20), page.js(STATUS)
        assert page.js(TITLES) == ["Creep", "De Música Ligera", "Hysteria"]


@PHONE
def test_get_the_missing_songs_looks_each_up_then_makes_the_songbook_again(serve, cfg, conn, library, tmp_path, size):
    uprising = add_song(conn, "Muse", "Uprising")
    add_to_songbook(songbooks_file(cfg.library_dir), "Campfire", ["Pixies - Debaser", "Muse - Uprising"])
    conn.commit()
    runner = Fake(cfg)
    url, posted = serve(runner)
    get = "#songbooks .book form.get-missing button"
    lines = """Array.from(document.querySelectorAll('#songbooks .set-line')).map((li) => [
      li.querySelector('h3').textContent, (li.querySelector('.progress') || {}).textContent || '',
      (li.querySelector('.plays, .set-missing') || {}).textContent || ''])"""
    with opened(tmp_path, *size) as page:
        page.open(url + CAMPFIRE)
        assert page.js(f"document.querySelector({json.dumps(get)}).textContent") == "Fetch the 2 missing songs"
        assert page.js(SHIFTS)
        page.click(get)
        assert page.wait(f"{STATUS}.startsWith('Made')", timeout=30), (page.js(STATUS), page.js(lines))
        assert page.wait(f"{lines}[4][1].startsWith('Ready')", timeout=10), page.js(lines)
        shown = page.js(lines)
        assert [s[0] for s in shown] == ["Creep", "Hysteria", "De Música Ligera", "Debaser", "Uprising"]
        assert shown[1][1].startswith("Ready") and shown[4][1].startswith("Ready"), shown
        assert shown[1][2] == "Am" and shown[3][2] == "Not in the library", shown
        # Nothing left to get: its button goes (its room kept until your next click, so nothing moves).
        assert page.js(f"((b) => !b || getComputedStyle(b).visibility === 'hidden')(document.querySelector("
                       f"{json.dumps(get)}))")
        assert [c[:2] for c in runner.calls] == [["get", "--progress"], ["get", "--progress"], ["songbook", "render"]]
        assert runner.calls[1][-1] == "Uprising" and uprising
        # One at a time on the set list's Get it: that song alone, then the songbook again.
        assert posted == [("/songbook/get", {"name": "Campfire"})]
        assert page.js("document.getElementById('tray').hidden")  # the songbook says how they go: no tray
        page.js(STILL)
        assert page.js(MOVED) == [], page.js("window.shifts")


# A songbook's "made" day as the pages say a day (rows.js caracoleDay): "26 Nov", its year when not this one's.
MADE_DAY = r"made \d{1,2} [A-Z][a-z]{2}(?: \d{4})?"


def test_a_song_fetched_from_the_library_shows_with_its_sheet_in_its_songbooks(serve, cfg, library, tmp_path):
    # Fetch now on the library's line: a lookup alone, no songbook's change. Once it is over the set list it is in
    # draws again, so it offers no Get it the server would refuse ("has a sheet already").
    runner = Fake(cfg)
    url, posted = serve(runner)
    hysteria = '#songbooks .set-line[data-entry="Muse - Hysteria"]'
    line = f'#list [data-id="{library["Hysteria"].id}"]'
    get = "#songbooks .book form.get-missing button"
    with opened(tmp_path, 1280, 800) as page:
        page.open(url + CAMPFIRE)
        assert page.js(SET)[1] == ["2", "Hysteria", "Muse", "No sheet yet"]
        assert page.js(f"document.querySelector('{hysteria} .set-get') !== null")
        page.click("#tab-library")
        page.click(f"{line} form.fetch button")
        assert page.wait(f"document.querySelector('{line} .progress').textContent.startsWith('Ready')", timeout=30)
        page.click("#tab-songbooks")
        assert page.js(SET)[1] == ["2", "Hysteria", "Muse", "Am"], page.js(SET)
        assert page.js(f"document.querySelector('{hysteria} .set-get') === null")
        assert page.js(f"((b) => !b || getComputedStyle(b).visibility === 'hidden')(document.querySelector("
                       f"{json.dumps(get)}))")
        assert [p[0] for p in posted] == ["/fetch"] and [c[0] for c in runner.calls] == ["get"]


def test_one_missing_song_is_fetched_from_its_own_line_alone(serve, cfg, library, tmp_path):
    # One way to each thing (the owner's ask of 2026-12-01): with one song missing, its line's Get it is the way, and
    # the songbook offers no "Fetch the missing song" beside it (from two, "Fetch the 2 missing songs" too:
    # test_get_the_missing_songs_looks_each_up_then_makes_the_songbook_again).
    url, _ = serve(Fake(cfg))
    hysteria = '#songbooks .set-line[data-entry="Muse - Hysteria"]'
    with opened(tmp_path, 1280, 800) as page:
        page.open(url + CAMPFIRE)
        assert page.js(look(f"{hysteria} .set-get")) == soft("download")
        assert page.js("document.querySelector('#songbooks .book form.get-missing')") is None


def test_a_set_lists_get_it_looks_that_song_up(serve, cfg, library, tmp_path):
    runner = Fake(cfg)
    url, posted = serve(runner)
    hysteria = '#songbooks .set-line[data-entry="Muse - Hysteria"]'
    with opened(tmp_path, 390, 844) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{hysteria} .set-get")
        assert page.wait(f"document.querySelector('{hysteria} .plays') !== null", timeout=30)
        assert page.js(f"document.querySelector('{hysteria} .progress').textContent").startswith("Ready")
        assert posted == [("/songbook/get", {"name": "Campfire", "song": str(library["Hysteria"].id),
                                             "identity": library["Hysteria"].key})]
        assert [c[0] for c in runner.calls] == ["get", "songbook"]


def test_a_rename_locks_the_songbook_until_it_is_over_and_a_card_stays_open(serve, cfg, library, tmp_path):
    set_song_setting(songbooks_file(cfg.library_dir), "Campfire", "Radiohead - Creep",
                     Setting("A", "dorian", None, "piano"))
    url, _ = serve(Fake(cfg))
    capo = f"document.querySelector('{CREEP} .steps-of:has(.set-capo) .step-plus')"
    form = '#songbooks form[action="/songbook/rename"]'
    with opened(tmp_path) as page:
        page.open(url + CAMPFIRE)
        page.click(f"{CREEP} .set-open")
        page.click("#songbooks .book-more-open")
        page.js(f"document.querySelector('{form} input[name=\"new\"]').value = 'Beach nights'")
        page.click(f"{form} button")
        assert page.wait("document.querySelector('#songbooks .book').classList.contains('sb-busy')")
        time.sleep(0.2)  # its POST answered: the rename waits or runs, the songbook locked
        locked = page.js(f"[{capo}.disabled, document.querySelector('{form} button').disabled]")
        assert page.wait(f"{STATUS} === 'Renamed'", timeout=20), page.js(STATUS)
        after = page.js(f"[{capo}.disabled, {capo}.ariaDisabled]")  # no capo on a piano, still
    assert locked == [True, True]
    assert after == [False, "true"]
