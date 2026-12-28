"""A sheet from an audio file of yours, asked for on the library page caracole serve serves, in a real browser.

Where this caracole makes chords (the served data's ``server.audio``), the search bar has a "+": a file chosen (or
dropped on the Library) is sent at once to ``POST /audio/upload`` (its bytes, the form token in its header), and a
dialog shows what it is and the song it names, Artist and Title filled with that guess; Make sheet posts ``POST /audio``
as the request form posts a request, a line under the bar then saying how it goes; Cancel drops the file (``POST
/audio/drop``). A song's card, not ignored (a human sheet no matter: Make auto chords), has Sheet from an audio file, the same chooser and
dialog for that song, its Make sheet posting the song and its identity, and its Only keep it the same with ``keep``: the
file is the song's recording and nothing is made. A song's own recording is offered first, until its chords were heard in
it; a caracole that makes no chords takes a file as a recording alone. The file on disk has no "+". A
real ``caracole serve`` serves the page; its queue runs ``FakeAudio``, which says the job's stages and makes nothing.
"""

from __future__ import annotations

import base64
import json
import threading
import time
from dataclasses import replace
from types import SimpleNamespace
from urllib.parse import parse_qs, unquote_plus

import pytest
from helpers import cards
from helpers.audio_files import given, write
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from test_library_card import run
from test_library_page import attribute_of
from test_web_page_steps import bar_of, wait_for
from test_web_youtube import keep_human_sheet

import caracole.library_page as library_page
import caracole.youtube_fetch as yf
from caracole import audio_store, db
from caracole.config import AutochordsConfig
from caracole.get import PROGRESS_PREFIX
from caracole.library_page import WebControls
from caracole.songs import get_song, update_song
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here drives the page in Chromium

NICK = ("Nick Cani", "Vikingos veganos")


class FakeAudio:
    """``caracole audio --progress --upload=… --song=…``: its stages said, up to the chords, which run until ``hold``
    is set."""

    def __init__(self):
        self.ran: list[tuple[str, ...]] = []
        self.hold = threading.Event()
        self.cfg = None
        self.song = None  # with ``cfg``: its auto sheet written and its lyrics missing once the chords are done

    def __call__(self, args, emit):
        self.ran.append(tuple(args))

        def stage(name, state, detail=""):
            emit(PROGRESS_PREFIX + json.dumps({"stage": name, "state": state, "detail": detail}))

        for name, detail in (("song", "in the library"), ("audio", "kept as its audio: MP3, 3:18"),
                             ("lyrics", "found, timed")):
            stage(name, "running")
            stage(name, "done", detail)
        stage("vocals", "skipped", "not transcribed: its lyrics are found")
        stage("words", "skipped", "no vocals")
        stage("chords", "running")
        self.hold.wait(30)
        if self.song is not None:  # as the real one leaves a song no lyrics site has: chords only
            from caracole.library import song_dir

            conn = db.connect(self.cfg.db_path)
            try:
                update_song(conn, self.song.id, lyrics_status="missing", lyrics_at="2026-11-25T00:00:00Z")
                conn.commit()
            finally:
                conn.close()
            folder = song_dir(self.cfg.library_dir, self.song)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "sheet (auto).pdf").write_bytes(b"%PDF-1.4\n")
        stage("chords", "done", "chords only, no lyrics")
        for name in ("pdf", "pages"):
            stage(name, "done", "made" if name == "pdf" else "")
        return 0


class Posted(list):
    """Each POST the server got, in order: its target, headers and body; ``next`` waits for the one after ``n``."""

    def next(self, n: int, timeout: float = 10.0) -> SimpleNamespace:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self) > n:
                return self[n]
            time.sleep(0.05)
        raise AssertionError(f"the page posted nothing after {n}")


@pytest.fixture
def able(cfg, tmp_path, monkeypatch):
    """A config this caracole can make chords of audio with: auto-chords' packages taken to be there, its model files;
    no yt-dlp."""
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    files = {"btc_weights": tmp_path / "btc.pt", "beat_checkpoint": tmp_path / "final0.ckpt"}
    for path in files.values():
        path.write_bytes(b"model")
    return replace(cfg, ytdlp_bin=str(tmp_path / "no-yt-dlp"), autochords=AutochordsConfig(**files))


def serve(cfg, runner):
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False,
                 timers={"poll": 100, "idle": 100, "undo": 100})
    posted = Posted()
    posted.read = []  # the address of every GET the server answered
    answer = app.handle

    def handle(request):
        if request.stream is not None:  # an upload's, read here to be kept for the test
            request = replace(request, body=request.stream.read(), stream=None)
        if request.method == "POST":
            posted.append(SimpleNamespace(target=request.target, headers=dict(request.headers), body=request.body))
        else:
            posted.read.append(request.target)
        return answer(request)

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    return server, queue, f"http://127.0.0.1:{server.server_address[1]}/", posted


@pytest.fixture
def made():
    fake = FakeAudio()
    yield fake
    fake.hold.set()


@pytest.fixture
def live(able, made):
    server, queue, base, posted = serve(able, made)
    yield base, posted
    server.shutdown()
    server.server_close()
    made.hold.set()
    queue.stop()


@pytest.fixture
def browser(tmp_path):
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.send("Page.setInterceptFileChooserDialog", enabled=True)  # a chooser opened is the test's, never a window
    yield page
    page.close()


def mp3(tmp_path, name="03 whatever.mp3", **tags):
    return write(tmp_path / "files" / name, "MP3", 198.2, **tags)


def choose(page: Browser, path) -> None:
    """A file picked in #audio-file, as the browser's chooser picks one."""
    root = page.send("DOM.getDocument")["root"]["nodeId"]
    node = page.send("DOM.querySelector", nodeId=root, selector="#audio-file")["nodeId"]
    page.send("DOM.setFileInputFiles", files=[str(path)], nodeId=node)


def form_of(post) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(post.body.decode()).items()}


def staged_ids(cfg) -> set[str]:
    folder = cfg.state_dir / "audio"
    return {p.name[len(".upload-"):][:16] for p in folder.iterdir()
            if p.name.startswith(".upload-")} if folder.exists() else set()


REPLACES_BOUGHT = "This file will replace its bought audio (the file in Music/ stays)."
SETTLED = "document.getAnimations().length === 0"  # a press lands where the dialog is, not where it slides from
SAID = "document.querySelector('#audio-sheet .audio-said').textContent"
FIELDS = "['artist', 'title'].map((n) => document.querySelector(`#audio-sheet [name=${n}]`).value)"

SITES_ONLY_HINT = "Chords from the file; lyrics from the lyrics sites. A few minutes."


def test_the_plus_shows_only_where_a_sheet_can_be_made_from_a_file(able, live, browser, conn, cfg, tmp_path,
                                                                  monkeypatch):
    base, _ = live
    browser.open(base)
    assert browser.wait("document.getElementById('add-audio') !== null")
    plus = browser.js("(() => { const b = document.getElementById('add-audio'); return [b.textContent, "
                      "b.getAttribute('aria-label'), b.title, b.nextElementSibling.id, "
                      "document.getElementById('audio-file').accept]; })()")
    assert plus == ["+", "Make a sheet from an audio file", "Make a sheet from an audio file", "filter",
                    "audio/*,.mp3,.m4a,.flac,.wav,.ogg,.aif,.aiff"]
    probe = 'note("plus", [!!document.getElementById("add-audio"), !!document.getElementById("audio-file")]);'
    # The file on disk: none.
    assert attribute_of(run(conn, cfg, tmp_path, probe), "data-plus") == [False, False]
    # Served where no chords are made: none, but a file is taken still, as a song's recording (its card's); with the
    # phone's member, neither.
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    assert attribute_of(run(conn, able, tmp_path, probe, controls=WebControls(csrf="tok")), "data-plus") == \
        [False, True]
    monkeypatch.setattr(yf, "autochords_missing", lambda: [])
    monkeypatch.setattr(library_page, "audio_member",
                        lambda cfg: {"ok": False, "why": "auto-chords isn't on the phone", "limit": 0})
    assert attribute_of(run(conn, able, tmp_path, probe, controls=WebControls(csrf="tok")), "data-plus") == \
        [False, False]


def test_a_file_chosen_uploads_with_the_token_and_shows_its_guess(able, live, browser, tmp_path):
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('audio-file') !== null")
    path = mp3(tmp_path, artist=NICK[0], title="Vikingos veganos (Official Audio)")
    choose(browser, path)
    sent = posted.next(0)
    assert unquote_plus(sent.target) == "/audio/upload?name=03 whatever.mp3"
    assert sent.headers["content-type"] == "application/octet-stream"  # never the file's own type, which is refused
    assert sent.headers["x-caracole-form-token"] == "tok" and sent.body == path.read_bytes()
    assert browser.wait("document.getElementById('audio-sheet').open")
    assert browser.wait(f"{SAID} === '03 whatever.mp3 · MP3 · 3:18'"), browser.js(SAID)
    assert browser.js(FIELDS) == list(NICK)
    assert browser.js("document.activeElement.name") == "title"
    hint = browser.js("document.querySelector('#audio-sheet .hint').textContent")
    assert hint == SITES_ONLY_HINT  # ``able`` transcribes nothing (no Whisper model configured)
    assert len(staged_ids(able)) == 1


def test_make_sheet_with_names_corrected_posts_and_shows_the_requests_line(able, live, made, browser, tmp_path):
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('audio-file') !== null")
    choose(browser, mp3(tmp_path, "07 - Nick Cani - Vikingos.mp3"))
    assert browser.wait("document.querySelector('#audio-sheet [name=title]') !== null")
    assert browser.js(FIELDS) == ["Nick Cani", "Vikingos"]
    browser.js("const t = document.querySelector('#audio-sheet [name=title]'); t.focus(); t.select()")
    browser.type("Vikingos veganos")
    assert browser.wait(SETTLED)
    browser.click("#audio-sheet button[type=submit]")
    sent = posted.next(1)
    fields = form_of(sent)
    assert sent.target == "/audio" and fields.pop("csrf") == "tok"
    assert set(fields) == {"upload", "artist", "title"} and (fields["artist"], fields["title"]) == NICK
    assert fields["upload"] in staged_ids(able)
    assert browser.wait("!document.getElementById('audio-sheet').open")
    # A line under the bar says how it goes, the job's steps as a bar while it runs.
    assert browser.wait("(document.querySelector('#requested-list .progress') || {}).dataset.tone === 'running'")
    wait_for(browser, bar_of("#requested-list article"), ["done", "done", "done", "skipped", "running", "waiting"])
    assert made.ran == [("audio", "--progress", f"--upload={fields['upload']}",
                         "--song=Nick Cani - Vikingos veganos")]
    assert "Nick Cani - Vikingos veganos" in able.wanted_file.read_text(encoding="utf-8")


def test_cancel_drops_it(able, live, browser, tmp_path):
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('audio-file') !== null")
    choose(browser, mp3(tmp_path))
    assert browser.wait("document.querySelector('#audio-sheet [name=title]') !== null")
    [upload] = staged_ids(able)
    assert browser.wait(SETTLED)
    browser.click("#audio-sheet .audio-form button[type=button]")  # Cancel
    sent = posted.next(1)
    assert sent.target == "/audio/drop" and json.loads(sent.body) == {"upload": upload}
    assert sent.headers["x-caracole-form-token"] == "tok"
    assert browser.wait("!document.getElementById('audio-sheet').open")
    deadline = time.monotonic() + 10
    while staged_ids(able) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert staged_ids(able) == set()
    assert browser.js("document.activeElement.id") == "add-audio"  # the focus back where the dialog came from


def test_a_cards_entry_makes_a_sheet_for_that_song_from_a_file(able, live, made, browser, tmp_path):
    base, posted = live
    conn = db.connect(able.db_path)
    try:
        song = add_song(conn, *NICK)
        update_song(conn, song.id, audio_path=str(tmp_path / "Music" / "vikingos.flac"), audio_mtime=1.0)  # bought
        sheeted = add_song(conn, "Radiohead", "Creep")
        keep_human_sheet(conn, able, sheeted)
        conn.commit()
    finally:
        conn.close()

    line = f'article.line[data-id="{song.id}"]'
    browser.open(base)
    assert browser.wait(f"document.querySelector({json.dumps(line + ' .line-more')}) !== null")
    browser.click(cards.name_of(line))
    card = cards.open_card(browser, line)
    entry = card + " form.audio-sheet button"
    assert browser.wait(f"document.querySelector({json.dumps(card + ' button.make-open')}) !== null")
    # Make a sheet's line names the audio file alone where no sheet from a video is made (no auto-chords route here).
    assert browser.js(f"document.querySelector({json.dumps(card + ' .make-from')}).textContent") in (
        "From a file", "From YouTube or a file")
    cards.make_sheet(browser, card)
    assert browser.js(f"document.querySelector({json.dumps(entry)}).textContent") == "Choose an audio file"
    browser.click(entry)
    # Make a sheet's dialog gives way to the chooser, then the "+"'s dialog, for this song.
    assert browser.wait(f"!document.querySelector({json.dumps(card + ' dialog.make-sheet')}).open")
    choose(browser, mp3(tmp_path, "anything.mp3"))  # a name that points to no song: the card's song is the one
    assert browser.wait(f"{SAID} === 'anything.mp3 · MP3 · 3:18'"), browser.js(SAID)
    assert unquote_plus(posted.next(0).target) == \
        f"/audio/upload?name=anything.mp3&song={song.id}&identity={song.key}"
    assert browser.js("document.querySelector('#audio-sheet .audio-replaces').textContent") == REPLACES_BOUGHT
    names = browser.js("document.querySelector('#audio-sheet .audio-names').textContent")
    assert names == "Nick Cani - Vikingos veganos"
    assert browser.js("document.querySelector('#audio-sheet [name=title]')") is None  # its names, not to edit
    assert browser.wait(SETTLED)
    browser.click("#audio-sheet button[type=submit]")
    sent = posted.next(1)
    fields = form_of(sent)
    assert sent.target == "/audio"
    assert fields == {"csrf": "tok", "song": str(song.id), "identity": song.key, "upload": fields["upload"]}
    assert len(fields["upload"]) == 16
    wait_for(browser, bar_of(line), ["done", "done", "done", "skipped", "running", "waiting"])
    assert made.ran[0][-1] == "--song=Nick Cani - Vikingos veganos"
    # A song with a human sheet offers its auto chords beside it (the owner's choice of 2026-12-04).
    other = f'article.line[data-id="{sheeted.id}"]'
    browser.click(cards.name_of(other))
    card = cards.open_card(browser, other)
    assert browser.wait(f"document.querySelector({json.dumps(card + ' form.audio-sheet')}) !== null")
    assert browser.js(f"document.querySelector({json.dumps(card + ' .make-name')}).textContent") == "Make auto chords"
    assert browser.js(f"document.querySelector({json.dumps(card + ' form.audio-sheet button')})"
                      ".getAttribute('aria-label')") == "Make auto chords of Creep by Radiohead from an audio file"


class Keeper(FakeAudio):
    """FakeAudio that does what a recording kept (``--only-keep``) or let go of (``--remove``) does to the library."""

    def __call__(self, args, emit):
        if not {"--only-keep", "--remove"} & set(args):
            return super().__call__(args, emit)
        self.ran.append(tuple(args))
        conn = db.connect(self.cfg.db_path)
        try:
            song = get_song(conn, self.song.id)
            if "--remove" in args:
                audio_store.let_go(self.cfg, conn, song)
            else:
                [upload] = [a.partition("=")[2] for a in args if a.startswith("--upload=")]
                audio_store.keep(self.cfg, conn, song, audio_store.staged(self.cfg, upload).path, move=True)
            conn.commit()
        finally:
            conn.close()
        return 0


@pytest.fixture
def keeper(able, monkeypatch):
    """Creep, with a sheet of its own and no recording, on a page whose queue keeps and removes for real."""
    monkeypatch.setattr(audio_store, "disk_usage", lambda path: SimpleNamespace(total=10**15, used=0, free=10**15))
    conn = db.connect(able.db_path)
    try:
        song = add_song(conn, "Radiohead", "Creep")
        keep_human_sheet(conn, able, song)
        conn.commit()
    finally:
        conn.close()
    fake = Keeper()
    fake.cfg, fake.song = able, song
    server, queue, base, posted = serve(able, fake)
    yield SimpleNamespace(base=base, posted=posted, fake=fake, song=song, line=f'article.line[data-id="{song.id}"]')
    server.shutdown()
    server.server_close()
    fake.hold.set()
    queue.stop()


def card_of(browser, keeper) -> str:
    """The song's card, opened; its selector."""
    browser.open(keeper.base)
    assert browser.wait(f"document.querySelector({json.dumps(keeper.line + ' .line-more')}) !== null")
    return cards.open_card(browser, keeper.line)


def there(selector: str) -> str:
    return f"document.querySelector({json.dumps(selector)}) !== null"


def again(browser, keeper, selector: str) -> str:
    """The song's card as it is drawn once its job is over, with ``selector`` in it: that one's selector."""
    assert browser.wait(f"({cards.card_js(keeper.line)} || document).querySelector({json.dumps(selector)}) !== null"), \
        keeper.fake.ran
    return f"{cards.open_card(browser, keeper.line)} {selector}"


def test_a_file_is_only_kept_as_the_songs_recording_then_played_and_removed(keeper, browser, tmp_path):
    card = card_of(browser, keeper)
    assert not browser.js(there(card + " .tile-recording"))
    cards.make_sheet(browser, card)
    browser.click(card + " form.audio-sheet button")
    choose(browser, mp3(tmp_path, "creep live.mp3"))
    keep = "#audio-sheet .audio-form button[type=submit]:not(.primary)"
    assert browser.wait(there(keep)) and browser.wait(SETTLED)
    browser.click(keep)
    fields = form_of(keeper.posted.next(1))
    assert fields == {"csrf": "tok", "song": str(keeper.song.id), "identity": keeper.song.key, "keep": "1",
                      "upload": fields["upload"]}
    browser.click(again(browser, keeper, ".tile-recording button.tile-open"))  # its card has it once it is kept
    assert browser.wait("!document.querySelector('audio').paused")
    browser.click(again(browser, keeper, ".tile-recording button.tile-more"))
    browser.click(again(browser, keeper, ".drawer form button"))
    sent = keeper.posted.next(2)
    assert sent.target == "/audio/remove" and form_of(sent) == {
        "csrf": "tok", "song": str(keeper.song.id), "identity": keeper.song.key}
    assert browser.js("document.querySelector('audio').paused")  # no sound without a way to stop it
    gone = f"{cards.card_js(keeper.line)}.querySelector('.tile-recording') === null"
    assert browser.wait(gone), keeper.fake.ran


def test_the_next_press_plays_a_recording_that_failed_to_load(keeper, browser, able):
    conn = db.connect(able.db_path)
    try:
        kept = given(conn, able.state_dir, keeper.song, "MP3", 2.0)
        conn.commit()
    finally:
        conn.close()
    tile = card_of(browser, keeper) + " .tile-recording button.tile-open"
    # As in Firefox, and the standard: a load that fails leaves ``paused`` false.
    browser.js("""(() => {
      const { get } = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, "paused");
      Object.defineProperty(HTMLMediaElement.prototype, "paused", { get() { return !this.error && get.call(this); } });
    })()""")
    sound = kept.read_bytes()
    kept.unlink()
    browser.click(tile)
    assert browser.wait(f"document.querySelector({json.dumps(tile + ' .tile-from')}).textContent.startsWith(\"Can't\")")
    kept.write_bytes(sound)
    browser.click(tile)
    assert browser.wait("document.querySelector('audio').currentTime > 0")


def test_the_sound_goes_on_as_a_card_is_drawn_again_and_its_new_tile_stops_it(keeper, browser, able):
    conn = db.connect(able.db_path)
    try:
        given(conn, able.state_dir, keeper.song, "MP3", 60.0)
        conn.commit()
    finally:
        conn.close()
    card = card_of(browser, keeper)
    browser.click(card + " .tile-recording button.tile-open")
    assert browser.wait("!document.querySelector('audio').paused")
    cards.make_sheet(browser, card)
    keeper.fake.hold.set()  # the sheet from it is made at once, and the song's line and card drawn again
    browser.click(card + " dialog.make-sheet form button")
    assert browser.wait(f"{cards.card_js(keeper.line)} && !document.querySelector({json.dumps(card)})"), keeper.fake.ran
    assert not browser.js("document.querySelector('audio').paused")
    browser.click(again(browser, keeper, ".tile-recording button.tile-open"))
    assert browser.js("document.querySelector('audio').paused")


def test_a_library_that_moved_waits_for_the_sound_to_stop(keeper, browser, able):
    conn = db.connect(able.db_path)
    try:
        given(conn, able.state_dir, keeper.song, "MP3", 60.0)
        conn.commit()
        browser.click(card_of(browser, keeper) + " .tile-recording button.tile-open")
        assert browser.wait("!document.querySelector('audio').paused")
        add_song(conn, "Artist", "Come by a sync")
        conn.commit()
    finally:
        conn.close()
    browser.js("window.here = true; window.caracoleLibrary.check()")
    time.sleep(0.7)
    assert browser.js("window.here === true && !document.querySelector('audio').paused")
    browser.js("document.querySelector('audio').pause(); window.caracoleLibrary.check()")
    assert browser.wait("window.here === undefined && document.readyState === 'complete'")


def test_why_a_recording_cant_be_played_is_read_whole_on_a_phone(keeper, browser, able):
    conn = db.connect(able.db_path)
    try:
        kept = given(conn, able.state_dir, keeper.song, "MP3", 2.0)
        conn.commit()
    finally:
        conn.close()
    browser.send("Emulation.setDeviceMetricsOverride", width=360, height=800, deviceScaleFactor=1, mobile=True)
    card = card_of(browser, keeper)
    kept.unlink()
    browser.click(card + " .tile-recording button.tile-open")
    said = f"document.querySelector({json.dumps(card + ' .tile-recording .tile-from')})"
    assert browser.wait(f"{said}.textContent.startsWith(\"Can't\")")
    assert browser.js(f"{said}.scrollWidth <= {said}.clientWidth"), browser.js(f"{said}.textContent")


def test_a_songs_own_recording_is_offered_first_until_its_chords_were_heard_in_it(keeper, browser, able):
    from helpers.recording import give, played

    conn = db.connect(able.db_path)
    try:
        given(conn, able.state_dir, keeper.song, "MP3", 2.0)
        conn.commit()
        card = card_of(browser, keeper)
        cards.make_sheet(browser, card)
        browser.click(card + " dialog.make-sheet form button")
        sent = keeper.posted.next(0)
        assert sent.target == "/audio" and form_of(sent) == {
            "csrf": "tok", "song": str(keeper.song.id), "identity": keeper.song.key, "linked": "1"}
        assert browser.wait("document.querySelector('dialog.make-sheet[open]') === null")
        keeper.fake.hold.set()
        give(conn, able, keeper.song, played([("G", 4)]))
        conn.commit()
    finally:
        conn.close()
    card = card_of(browser, keeper)
    cards.make_sheet(browser, card)
    assert not browser.js(there(card + " input[name=linked]")) and browser.js(there(card + " form.audio-sheet"))


def test_the_app_offers_no_sheet_of_its_copy_of_the_computers_recording(keeper, browser, able, monkeypatch):
    # ("on", the computer's name: Cards.kt.) The phone hears its own audio alone: ``linked`` refuses the copy.
    from caracole import library_page

    told = library_page._recording
    monkeypatch.setattr(library_page, "_recording", lambda *asked: (rec := told(*asked)) and rec | {"on": "Desk"})
    conn = db.connect(able.db_path)
    try:
        given(conn, able.state_dir, keeper.song, "MP3", 2.0)
        conn.commit()
    finally:
        conn.close()
    card = card_of(browser, keeper)
    assert browser.js(there(card + " .tile-recording"))
    cards.make_sheet(browser, card)
    assert not browser.js(there(card + " input[name=linked]")) and browser.js(there(card + " form.audio-sheet"))


def test_the_plus_only_keeps_a_file_for_a_song_it_names_that_has_a_sheet(keeper, browser, tmp_path):
    browser.open(keeper.base)
    assert browser.wait("document.getElementById('audio-file') !== null")
    choose(browser, mp3(tmp_path, artist="Radiohead", title="Creep"))
    make, keep = ("#audio-sheet .audio-form button[type=submit]" + which for which in (".primary", ":not(.primary)"))
    assert browser.wait(there(keep))
    off = "['.primary', ':not(.primary)'].map((w) => document.querySelector(" \
          "'#audio-sheet .audio-form button[type=submit]' + w).disabled)"
    assert browser.js(off) == [True, False]  # it has a sheet: nothing to make
    browser.js("const t = document.querySelector('#audio-sheet [name=title]'); t.focus(); t.select()")
    browser.type("Creep (Acoustic)")
    assert browser.js(off) == [False, True]  # another song: one to make a sheet of first
    browser.js("document.querySelector('#audio-sheet [name=title]').select()")
    browser.type("Creep")
    assert browser.js(off) == [True, False] and browser.wait(SETTLED)
    browser.click(keep)
    fields = form_of(keeper.posted.next(1))
    assert fields == {"csrf": "tok", "song": str(keeper.song.id), "identity": keeper.song.key, "keep": "1",
                      "upload": fields["upload"]}


def test_where_no_chords_are_made_a_card_still_takes_a_recording(keeper, browser, tmp_path, monkeypatch):
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    card = card_of(browser, keeper)
    assert not browser.js(there("#add-audio")) and not browser.js(there(card + " dialog.make-sheet"))
    browser.events.clear()
    browser.click(card + " form.audio-sheet button")
    assert browser.event("Page.fileChooserOpened") is not None
    choose(browser, mp3(tmp_path, "creep live.mp3"))
    assert browser.wait(there("#audio-sheet .audio-form button[type=submit]")) and browser.wait(SETTLED)
    browser.click("#audio-sheet .audio-form button[type=submit]")
    assert form_of(keeper.posted.next(1))["keep"] == "1"
    again(browser, keeper, ".tile-recording button.tile-open")


def test_make_a_sheets_dialog_stays_modal_as_its_card_moves_between_the_pane_and_its_line(able, live, browser):
    base, _ = live
    conn = db.connect(able.db_path)
    try:
        song = add_song(conn, *NICK)
        conn.commit()
    finally:
        conn.close()

    def width(pixels):
        browser.send("Emulation.setDeviceMetricsOverride", width=pixels, height=900, deviceScaleFactor=1, mobile=False)

    line = f'article.line[data-id="{song.id}"]'
    width(1280)
    browser.open(base)
    assert browser.wait(f"document.querySelector({json.dumps(line + ' .line-more')}) !== null")
    browser.click(cards.name_of(line))
    cards.make_sheet(browser, cards.open_card(browser, line))
    modal = "document.querySelectorAll('dialog.make-sheet:modal').length"
    in_pane = "document.querySelector('dialog.make-sheet').closest('#card-pane') !== null"
    assert browser.wait(f"{modal} === 1 && {in_pane}")
    for pixels, there in ((1000, "false"), (1280, "true")):
        width(pixels)
        assert browser.wait(f"{in_pane} === {there} && {modal} === 1"), pixels
    browser.js("document.querySelector('dialog.make-sheet:modal').dispatchEvent(new Event('cancel'))")
    assert browser.wait("document.querySelector('dialog.make-sheet[open]') === null")


def test_a_file_dropped_on_the_open_dialog_after_a_refusal_starts_the_new_upload(able, live, browser, tmp_path):
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('add-audio') !== null")
    drop_on(browser, "#list", [("notes.mp3", base64.b64encode(b"<html>not a song</html>").decode())])
    assert browser.wait(f"{SAID} === {json.dumps(audio_store.NOT_AUDIO)}"), browser.js(SAID)
    good = base64.b64encode(mp3(tmp_path, artist=NICK[0], title=NICK[1]).read_bytes()).decode()
    assert drop_on(browser, "#audio-sheet", [("second.mp3", good)]) == [True, True]
    assert browser.wait(f"{SAID} === 'second.mp3 · MP3 · 3:18'"), browser.js(SAID)
    assert unquote_plus(posted.next(1).target) == "/audio/upload?name=second.mp3"


def test_a_file_dropped_on_another_tab_never_leaves_the_page(able, live, browser, tmp_path):
    # A browser opens a file dropped on a page that doesn't take it, in the tab, the library page gone: on the Sites
    # tab's panel the page takes its dragover and drop (their defaults prevented, nothing sent, no dialog), and the
    # document is the same one after. A link dropped there is kept from loading in its place too; text dropped into
    # the search box is the browser's to insert. (DevTools' own drag events reach no page in headless Chromium, so the
    # events are the page's own.)
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('add-audio') !== null")
    browser.js("location.hash = '#tab=sites'; window.stayed = true")
    assert browser.wait("document.getElementById('sites').checkVisibility()")
    data = base64.b64encode(mp3(tmp_path).read_bytes()).decode()
    assert drop_on(browser, "#sites", [("dropped.mp3", data)]) == [True, True]
    link = """(() => { const t = new DataTransfer(); t.setData("text/uri-list", "https://example.com/");
      const at = document.querySelector(%s);
      const drop = new DragEvent("drop", { dataTransfer: t, bubbles: true, cancelable: true });
      at.dispatchEvent(drop); return drop.defaultPrevented; })()"""
    assert browser.js(link % json.dumps("#sites")) is True
    browser.js("location.hash = '#tab=library'")
    assert browser.js(link % json.dumps("#q")) is False  # into a field: the browser's
    assert browser.js("window.stayed === true") and not browser.js("document.getElementById('audio-sheet').open")
    assert len(posted) == 0


def test_choose_another_file_opens_the_chooser_and_its_file_is_sent(able, live, browser, tmp_path):
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('add-audio') !== null")
    browser.events.clear()
    browser.click("#add-audio")
    assert browser.event("Page.fileChooserOpened") is not None  # the "+" opens it
    bad = tmp_path / "files" / "notes.mp3"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"<html>not a song</html>")
    choose(browser, bad)
    again = "#audio-sheet .audio-acts .btn.primary"
    assert browser.wait(f"(document.querySelector({json.dumps(again)}) || {{}}).textContent === 'Choose another file'")
    assert browser.wait(SETTLED)
    browser.events.clear()
    browser.click(again)
    assert browser.event("Page.fileChooserOpened") is not None, "the chooser behind the dialog didn't open"
    choose(browser, mp3(tmp_path))
    assert browser.wait(f"{SAID} === '03 whatever.mp3 · MP3 · 3:18'"), browser.js(SAID)
    assert [unquote_plus(p.target) for p in posted] == ["/audio/upload?name=notes.mp3",
                                                   "/audio/upload?name=03 whatever.mp3"]


def test_only_the_first_of_several_files_is_used_and_the_dialog_says_so(able, live, browser, tmp_path):
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('add-audio') !== null")
    one = base64.b64encode(mp3(tmp_path, "one.mp3").read_bytes()).decode()
    two = base64.b64encode(mp3(tmp_path, "two.mp3").read_bytes()).decode()
    drop_on(browser, "#list", [("one.mp3", one), ("two.mp3", two)])
    assert browser.wait(f"{SAID} === 'one.mp3 · MP3 · 3:18'"), browser.js(SAID)
    assert browser.js("document.querySelector('#audio-sheet .audio-note').textContent") == \
        "Only the first file is used: one.mp3."
    assert [unquote_plus(p.target) for p in posted] == ["/audio/upload?name=one.mp3"]


def test_a_file_past_the_limit_is_refused_unsent_in_the_routes_words(able, live, browser, tmp_path, monkeypatch):
    monkeypatch.setattr(library_page, "audio_member",
                        lambda cfg: {"ok": True, "why": None, "limit": 1000, "too_big": audio_store.TOO_BIG})
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('audio-file') !== null")
    choose(browser, mp3(tmp_path))
    assert browser.wait(f"{SAID} === {json.dumps(audio_store.TOO_BIG)}"), browser.js(SAID)
    assert len(posted) == 0


def drop_on(page: Browser, selector: str, files: list[tuple[str, str]]) -> list[bool]:
    """Files (name, base64 bytes) dragged over and dropped on ``selector``: whether each event's default was
    prevented."""
    return page.js(f"""(() => {{ const t = new DataTransfer();
      for (const [name, data] of {json.dumps(files)}) {{
        const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
        t.items.add(new File([bytes], name, {{ type: "audio/mpeg" }}));
      }}
      const at = document.querySelector({json.dumps(selector)});
      const over = new DragEvent("dragover", {{ dataTransfer: t, bubbles: true, cancelable: true }});
      at.dispatchEvent(over);
      const drop = new DragEvent("drop", {{ dataTransfer: t, bubbles: true, cancelable: true }});
      at.dispatchEvent(drop);
      return [over.defaultPrevented, drop.defaultPrevented]; }})()""")


def test_a_video_is_sent_and_its_sound_shown_and_one_past_its_own_limit_is_refused_unsent(able, live, browser, tmp_path,
                                                                                       monkeypatch):
    from caracole import video

    taken = threading.Event()

    def sound_of(cfg, path, into, kind, **kw):
        assert taken.wait(30)
        return mp3(tmp_path, "sound.mp3", artist=NICK[0], title=NICK[1])

    monkeypatch.setattr(video, "programs", lambda cfg: ("ffmpeg", "ffprobe"))
    monkeypatch.setattr(video, "sound_of", sound_of)
    member = library_page.audio_member(able)
    monkeypatch.setattr(library_page, "audio_member", lambda cfg: member | {"limit": 1000, "video_limit": 3000})
    base, posted = live
    browser.open(base)
    assert browser.wait("document.getElementById('audio-file') !== null")
    assert "video/*" in browser.js("document.getElementById('audio-file').accept")
    # As in Firefox, whose upload says ``load`` only once the answer is there: its last ``progress`` says it is sent.
    browser.js("Object.defineProperty(XMLHttpRequestUpload.prototype, 'onload', { set() {}, get: () => null }); 1")
    film = tmp_path / "files" / "clip.mkv"
    film.parent.mkdir(parents=True, exist_ok=True)
    film.write_bytes(b"\x1a\x45\xdf\xa3" + b"x" * 2500)
    choose(browser, film)
    assert browser.wait(f"{SAID}.startsWith('Taking the sound out')"), browser.js(SAID)
    taken.set()
    assert browser.wait(f"{SAID} === 'clip.mkv · MP3 · 3:18'"), browser.js(SAID)
    assert browser.js(FIELDS) == list(NICK) and posted[0].body == film.read_bytes()
    film.write_bytes(b"\x1a\x45\xdf\xa3" + b"x" * 3000)
    choose(browser, film)
    assert browser.wait(f"{SAID} === {json.dumps(audio_store.VIDEO_TOO_BIG)}"), browser.js(SAID)
    assert not [p for p in posted[1:] if p.target.startswith("/audio/upload")]
