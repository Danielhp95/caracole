"""A song's lyrics looked up under another name on the library page caracole serve serves, in a real browser.

A song's card has a panel (library.js ``lyricsPanel``, the served data's ``server.lyricsSearch``): open in what needs
you, above Transcribe the lyrics, for a song with no lyrics found, else folded right under its foot. Its Artist and Title are
the name last asked (``[lyrics]``' ``as``), else the song's own; only its Search, a press, sends ``POST
/lyrics/search`` (opening the card and typing send nothing). Its line says the sites are asked while the search runs,
then the panel reads ``GET /api/lyrics/search`` again and lists a row a record, the best fit first, each with Use
these lyrics (``POST /lyrics/pick`` in place, the song's line then following the pick); a site that failed is said,
never "nothing found"; a search over a week old lists no rows, its name and day alone; a record picked that gave no lyrics says
so, with Clear the pick (``POST /lyrics/clear``). The file on disk and the phone's page have none of it. A real
``caracole serve`` serves the page; its queue runs ``FakeLyrics``, which keeps a search as the command does.
"""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta

import pytest
from helpers import cards
from helpers.browser import CHROMIUM_MARKS
from test_autochords_transcript import youtube_song
from test_library_card import run
from test_library_page import attribute_of
import test_web_page_transcribe as transcribe_page
from test_web_page_transcribe import line, opened, read_again
from test_web_page_youtube import serve

from caracole import db, stamps
from caracole.db import kv_set_json
from caracole.get import PROGRESS_PREFIX
from caracole.library_page import WebControls
from caracole.lyrics_search import KV, Row, Search, last_line
from caracole.overrides import set_lyrics_name, set_lyrics_record
from caracole.songs import get_song, update_song

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here drives the page in Chromium
# test_web_page_transcribe's fixtures: a caracole that transcribes (``able``), and a Chromium to drive.
able, browser = transcribe_page.able, transcribe_page.browser

ARTIST, TITLE = "孟维来", "野人『不再借世人的手』『动态歌词MV』"
ASKED = ("孟维来", "野人")


def found_rows() -> tuple[Row, ...]:
    """What the three sites list under 孟维来 - 野人, as lyrics_search.py orders them: the best fit first."""
    return (Row("lrclib:28399373", "lrclib", *ASKED, "野人", 226.0, True, best=True, fits=True),
            Row("lrclib:31", "lrclib", "孟维来", "野人 (Live)", "野人 Live", 271.0, True),
            Row("megalobiz:8", "megalobiz", "", "野人", "", 224.0, True),
            Row("azlyrics:mengweilai/yeren", "azlyrics", *ASKED, "", None, False, fits=True))


def a_search(asked=ASKED, *, rows=None, state=None, said=None, at=None) -> Search:
    state = state or {"lrclib": "rows", "megalobiz": "rows", "azlyrics": "rows"}
    said = said or {"lrclib": "listed 2", "megalobiz": "listed 1", "azlyrics": "listed 1"}
    return Search(at=stamps.stamp(at or datetime.now(UTC)), asked=asked, length=225.0, lrclib={"q": " ".join(asked)},
                  rows=found_rows() if rows is None else rows, said=said, state=state, instrumental=2)


class FakeLyrics:
    """``caracole lyrics --song --as``: waits for ``hold``, then keeps ``search`` (made under the name asked) in kv
    as lyrics_search.py keeps it and says its last line. ``--record --progress``: the pick's stages, the record
    written under ``[lyrics]`` and the song's lyrics found, as lyrics_pick.py leaves them. ``--clear``: the record
    taken out and the song pending."""

    def __init__(self):
        self.ran: list[tuple[str, ...]] = []
        self.hold = threading.Event()
        self.hold.set()
        self.pick_hold = threading.Event()  # a pick waits for it once it has begun
        self.pick_hold.set()
        self.search = lambda asked: a_search(asked)
        self.renames = False  # the name noted and the question asked anew, as search_lyrics does
        self.cfg = None
        self.song = None

    def _in_the_book(self, change) -> None:
        conn = db.connect(self.cfg.db_path)
        try:
            change(conn, get_song(conn, self.song.id))
        finally:
            conn.close()

    def __call__(self, args, emit):
        self.ran.append(tuple(args))
        named = next((a.removeprefix("--song=") for a in args if a.startswith("--song=")), None)
        if named is not None and named != self.song.display:  # another song's: only a clear of it is asked here
            from caracole.lyrics_pick import clear_pick
            from caracole.overrides import load_overrides
            from caracole.songs import list_songs

            conn = db.connect(self.cfg.db_path)
            try:
                [other] = [song for song in list_songs(conn) if song.display == named]
                emit(str(clear_pick(self.cfg, conn, other, load_overrides(self.cfg.overrides_file))))
            finally:
                conn.close()
            return 0
        asked = next((a.removeprefix("--as=") for a in args if a.startswith("--as=")), None)
        record = next((a.removeprefix("--record=") for a in args if a.startswith("--record=")), None)
        if asked is not None:
            self.hold.wait(30)
            search = self.search(tuple(asked.split(" - ", 1)))
            if self.renames:
                from caracole.lyrics_search import ask_anew

                set_lyrics_name(self.cfg.overrides_file, self.song.display, asked)
                self._in_the_book(lambda conn, song: ask_anew(conn, song, renamed=True))
            self._in_the_book(lambda conn, song: kv_set_json(conn, f"{KV}{song.id}", search.as_json()))
            emit(last_line(search))
            return 0
        if record is not None:
            def stage(name, state, detail=""):
                emit(PROGRESS_PREFIX + json.dumps({"stage": name, "state": state, "detail": detail}))

            emit(PROGRESS_PREFIX + json.dumps({"song": {"id": self.song.id, "display": self.song.display}}))
            stage("song", "done", "in the library")
            self.pick_hold.wait(30)
            set_lyrics_record(self.cfg.overrides_file, self.song.display, record)
            self._in_the_book(lambda conn, song: update_song(conn, song.id, lyrics_status="found"))
            stage("lyrics", "done", "Timed lyrics from LRCLIB: 孟维来 - 野人 (野人, 3:46)")
            for name in ("chords", "pdf", "pages"):
                stage(name, "skipped", "no audio to make an auto sheet from")
            return 0
        from caracole.lyrics_pick import clear_pick
        from caracole.overrides import load_overrides

        said = []
        self._in_the_book(lambda conn, song: said.append(
            clear_pick(self.cfg, conn, song, load_overrides(self.cfg.overrides_file))))
        emit(str(said[0]))
        return 0


@pytest.fixture
def lyrics(able, tmp_path):
    made = FakeLyrics()
    conn = db.connect(able.db_path)
    try:
        made.cfg, made.song = able, youtube_song(conn, tmp_path, ARTIST, TITLE)  # no lyrics; offered a transcription
    finally:
        conn.close()
    yield made
    made.hold.set()
    made.pick_hold.set()


@pytest.fixture
def live(able, lyrics):
    server, queue, base, posted = serve(able, lyrics)
    yield base, posted, queue
    server.shutdown()
    server.server_close()
    lyrics.hold.set()
    lyrics.pick_hold.set()
    queue.stop()


def in_book(cfg, change):
    conn = db.connect(cfg.db_path)
    try:
        return change(conn)
    finally:
        conn.close()


PANEL = "details.lyrics-search"


def tone(song) -> str:
    """The tone of the song's request line, none before it has one."""
    return f"((document.querySelector({json.dumps(line(song) + ' .progress')}) || {{}}).dataset || {{}}).tone"


def panel_of(card: str) -> str:
    return json.dumps(f"{card} {PANEL}")


def drawn(page, card: str) -> None:
    """The card's panel opened (a song with no lyrics: its Search manually pressed, as a hand does), then waited for
    until it has drawn what GET /api/lyrics/search answered (its ``data-read``)."""
    assert page.wait(f"document.querySelector({panel_of(card)}) !== null")
    if not page.js(f"document.querySelector({panel_of(card)}).open"):
        page.click(f"{card} {PANEL} > summary")
    assert page.wait(f"(document.querySelector({panel_of(card)}) || {{dataset: {{}}}}).dataset.read === '1'")


def rows_of(card: str) -> str:
    """Each row of the panel's list (the drawer's version rows, ``.vrow``): its site's name, its facts, its marks,
    and its button's words and label (none: no button)."""
    return (f"[...document.querySelectorAll({json.dumps(card + ' ' + PANEL + ' > ol.vrows > li')})].map((li) => {{"
            "const b = li.querySelector('button'); "
            "return [li.querySelector('.ver').lastChild.textContent, li.querySelector('.note').textContent, "
            "[...li.querySelectorAll('.stars > *')].map((m) => m.textContent), "
            "b ? [b.textContent, b.getAttribute('aria-label')] : null]; })")


def notes_of(card: str) -> str:
    """The panel's lines of the sites that listed none, as the route gave them."""
    return (f"[...document.querySelectorAll({json.dumps(card + ' ' + PANEL + ' > div > p.hint[data-state]')})]"
            ".map((p) => p.textContent)")


def text_of(card: str, selector: str) -> str:
    return f"(document.querySelector({json.dumps(card + ' ' + PANEL + ' ' + selector)}) || {{}}).textContent"


def fields_of(card: str) -> str:
    return (f"['artist', 'title'].map((n) => document.querySelector({panel_of(card)} + "
            "` form.link-form input[name=${n}]`).value)")


def type_into(page, card: str, name: str, text: str) -> None:
    page.js(f"(() => {{ const f = document.querySelector({panel_of(card)} + ' input[name={name}]'); "
               "f.focus(); f.select(); })()")
    page.type(text)


def test_the_lyrics_name_kept_fills_the_fields(able, live, lyrics, browser):
    base, posted, _ = live
    set_lyrics_name(able.overrides_file, lyrics.song.display, "孟维来 - 野人")
    browser.open(base)
    card = opened(browser, lyrics.song)
    drawn(browser, card)
    assert browser.js(fields_of(card)) == list(ASKED)
    assert posted == []


def test_searching_says_it_asks_then_lists_one_row_a_record_best_fit_first(able, live, lyrics, browser):
    base, posted, queue = live
    song = lyrics.song
    lyrics.hold.clear()
    browser.open(base)
    card = opened(browser, song)
    drawn(browser, card)
    type_into(browser, card, "title", "野人")
    browser.press("Enter")  # Enter in its fields submits it: a press
    path, fields = posted.next(0)
    assert (path, fields) == ("/lyrics/search", {"csrf": "tok", "song": str(song.id), "identity": song.key,
                                                 "artist": ARTIST, "title": "野人"})
    said = text_of(card, "p.lyrics-said")
    assert browser.wait(f"{said} === 'Asking LRCLIB, Megalobiz and AZLyrics under “孟维来 - 野人”…'"), browser.js(said)
    # Waiting, Search stays where the focus can be (aria-disabled), and refuses a press.
    assert browser.js(f"document.querySelector({panel_of(card)} + ' form.link-form button')"
                      ".getAttribute('aria-disabled')") == "true"
    assert browser.js(f"document.querySelector({panel_of(card)} + ' p.lyrics-said').getAttribute('role')") == \
        "status"
    browser.press("Enter")  # pressed again while it runs: nothing more is sent
    # A negative needs a window: half a second, five of the page's polls, for a second POST to arrive.
    assert not browser.wait("false", timeout=0.5) and len(posted) == 1
    lyrics.hold.set()
    line_words = "Searched: LRCLIB, Megalobiz and AZLyrics list 4 records for “孟维来 - 野人”."
    assert browser.wait(f"{said} === {json.dumps(line_words)}"), browser.js(said)
    assert browser.wait(f"{rows_of(card)}.length === 4")
    assert browser.js(rows_of(card)) == [
        ["LRCLIB", "孟维来 - 野人 · 野人 · 3:46 · timed", ["Best fit"],
         ["Use these lyrics", "Use LRCLIB's timed lyrics of 野人 by 孟维来"]],
        ["LRCLIB", "孟维来 - 野人 (Live) · 野人 Live · 4:31, audio 3:45 · timed", [],
         ["Use these lyrics", "Use LRCLIB's timed lyrics of 野人 (Live) by 孟维来"]],
        ["Megalobiz", "(no artist) - 野人 · 3:44 · timed", [],
         ["Use these lyrics", "Use Megalobiz's timed lyrics of 野人"]],
        ["AZLyrics", "孟维来 - 野人", [],
         ["Use these lyrics", "Use AZLyrics' plain lyrics of 野人 by 孟维来"]]]
    assert browser.js(text_of(card, "> p.hint")).startswith("Asked as “孟维来 - 野人”")
    assert browser.js(notes_of(card)) == ["2 records marked instrumental aren't listed."]
    assert browser.js(f"document.querySelector({panel_of(card)} + ' form.link-form button')"
                      ".getAttribute('aria-disabled')") is None
    assert lyrics.ran == [("lyrics", f"--song={song.display}", "--as=孟维来 - 野人")] and len(posted) == 1


def test_nothing_found_says_where_it_looked(able, live, lyrics, browser):
    base, posted, _ = live
    lyrics.search = lambda asked: a_search(asked, rows=(), state={s: "none" for s in ("lrclib", "megalobiz",
                                                                                       "azlyrics")},
                                           said={"lrclib": "nothing listed", "megalobiz": "nothing listed",
                                                 "azlyrics": "no artist page for 孟维来"})
    browser.open(base)
    card = opened(browser, lyrics.song)
    drawn(browser, card)
    type_into(browser, card, "title", "野人")
    browser.click(f"{card} {PANEL} form.link-form button[type=submit]")
    posted.next(0)
    said = text_of(card, "p.lyrics-said")
    assert browser.wait(f"{said} === 'Nothing found: LRCLIB, Megalobiz and AZLyrics list nothing for “孟维来 - 野人”.'"
                        ), browser.js(said)
    assert browser.js(f"{rows_of(card)}.length") == 0
    assert browser.js(fields_of(card)) == [ARTIST, "野人"]  # left for another name


def test_a_failed_site_is_said_never_nothing_found(able, live, lyrics, browser):
    base, posted, _ = live
    lyrics.search = lambda asked: a_search(asked, rows=(), state={"lrclib": "failed", "megalobiz": "none",
                                                                  "azlyrics": "cooling"},
                                           said={"lrclib": "LRCLIB failed (lrclib: 502: Bad Gateway)",
                                                 "megalobiz": "nothing listed",
                                                 "azlyrics": "waiting out AZLyrics until 26/11 18:00"})
    browser.open(base)
    card = opened(browser, lyrics.song)
    drawn(browser, card)
    browser.click(f"{card} {PANEL} form.link-form button[type=submit]")
    posted.next(0)
    said = text_of(card, "p.lyrics-said")
    assert browser.wait(f"{said}.startsWith('Not searched: ')"), browser.js(said)
    assert "Nothing found" not in browser.js(said)
    # The command's words, as `caracole lyrics --as` prints them (lyrics_search.notes): the page composes none.
    assert browser.js(notes_of(card)) == ["LRCLIB failed (lrclib: 502: Bad Gateway).", "Megalobiz: nothing listed.",
                                          "Waiting out AZLyrics until 26/11 18:00.",
                                          "2 records marked instrumental aren't listed."]


def test_use_these_posts_the_record_in_place_and_the_line_follows_the_pick(able, live, lyrics, browser):
    base, posted, queue = live
    song = lyrics.song
    in_book(able, lambda conn: kv_set_json(conn, f"{KV}{song.id}", a_search().as_json()))
    browser.open(base)
    browser.js("window.notReloaded = true")
    card = opened(browser, song)
    drawn(browser, card)
    assert browser.wait(f"{rows_of(card)}.length === 4")  # its rows drawn before a press lands in them
    browser.click(f"{card} {PANEL} > ol.vrows > li:first-child button[type=submit]")
    path, fields = posted.next(0)
    assert (path, fields) == ("/lyrics/pick", {"csrf": "tok", "song": str(song.id), "identity": song.key,
                                               "record": "lrclib:28399373"})
    # The song's line follows the pick to Ready, drawn again from the song as it is now: its lyrics found, the
    # panel folded under its foot, the record In use with Clear the pick, and no transcription offered.
    assert browser.wait(f"{tone(song)} === 'ready'"), browser.js(f"{tone(song)}")
    again = cards.card_js(line(song))
    assert browser.wait(f"{again} !== null && {again}.querySelector('.card-rows > details.lyrics-search') !== null")
    read_again(posted)  # the offers read again: GET /transcribe
    assert browser.js("window.notReloaded === true")
    assert browser.wait(f"{again}.querySelector('form.transcribe') === null")  # once the offers' answer is drawn
    browser.js(f"{again}.querySelector('details.lyrics-search').open = true")
    shown = "#" + browser.js(f"{again}.id")
    drawn(browser, shown)
    assert browser.wait(f"{rows_of(shown)}.length === 4")
    first = browser.js(rows_of(shown))[0]
    assert first[2] == ["Best fit", "In use"] and first[3] == [
        "Clear the pick", "Clear the pick of LRCLIB's lyrics for 野人『不再借世人的手』『动态歌词MV』"]


def test_a_refused_pick_says_why_in_the_panel(able, live, lyrics, browser):
    base, posted, _ = live
    song = lyrics.song
    in_book(able, lambda conn: kv_set_json(conn, f"{KV}{song.id}", a_search().as_json()))
    browser.open(base)
    card = opened(browser, song)
    drawn(browser, card)
    assert browser.wait(f"{rows_of(card)}.length === 4")
    # The search replaced meanwhile (another device searched): its record is no row of it now.
    in_book(able, lambda conn: kv_set_json(conn, f"{KV}{song.id}", a_search(rows=found_rows()[2:]).as_json()))
    browser.click(f"{card} {PANEL} > ol.vrows > li:first-child button[type=submit]")
    posted.next(0)
    said = text_of(card, "p.lyrics-said")
    assert browser.wait(f"{said} === \"Search again: that record isn't among its last search's, or the search is "
                        "over a week old.\""), browser.js(said)
    assert browser.js(f"document.querySelector({panel_of(card)}).hidden") is False


def test_a_stale_search_lists_no_rows_and_says_to_search_again(able, live, lyrics, browser):
    base, posted, _ = live
    song = lyrics.song
    old = datetime.now(UTC) - timedelta(days=8)
    in_book(able, lambda conn: kv_set_json(conn, f"{KV}{song.id}", a_search(at=old).as_json()))
    browser.open(base)
    card = opened(browser, song)
    drawn(browser, card)
    assert browser.wait(f"{text_of(card, '> p.hint')} !== ''")
    assert browser.js(f"{rows_of(card)}.length") == 0
    asked = browser.js(text_of(card, "> p.hint"))
    assert asked == f"Asked as “孟维来 - 野人” on {stamps.said_day(old, datetime.now(UTC))}: over a week ago. Search again to pick one."
    assert posted == []


def test_none_on_the_phones_page_or_the_file(conn, cfg, tmp_path):
    add_song(conn, ARTIST, TITLE)
    update_song(conn, 1, lyrics_status="missing")
    probe = (f'const l = lineOf({json.dumps(TITLE)}); openCardOf(l); '
             f'note("lyrics", !!cardOf(l).querySelector({json.dumps(PANEL)}));')
    assert attribute_of(run(conn, cfg, tmp_path, probe), "data-lyrics") is False  # the file on disk
    phone = WebControls(csrf="tok")  # the phone's member: lyricsSearch false
    assert attribute_of(run(conn, cfg, tmp_path, probe, controls=phone), "data-lyrics") is False
    served = WebControls(csrf="tok", lyrics_search=True)
    assert attribute_of(run(conn, cfg, tmp_path, probe, controls=served), "data-lyrics") is True


FOCUSED = "(() => { const a = document.activeElement; return a && a !== document.body ? a.tagName + '.' + " \
          "(a.getAttribute('name') || a.textContent.trim().slice(0, 20)) : null; })()"


def tab_to(page, expression: str, most: int = 40) -> None:
    """Tab until ``expression`` (of ``document.activeElement``, ``a``) is true; the focus never on nothing."""
    for _ in range(most):
        if page.js(f"(() => {{ const a = document.activeElement; return !!a && ({expression}); }})()"):
            return
        page.press("Tab")
        assert page.js(FOCUSED) is not None
    raise AssertionError(f"Tab never reached {expression}: {page.js(FOCUSED)}")


def test_the_search_and_a_pick_from_the_keyboard_alone_never_leave_the_focus_on_nothing(able, live, lyrics, browser):
    base, posted, _ = live
    song = lyrics.song
    lyrics.hold.clear()
    browser.open(base)
    assert browser.wait(f"document.querySelector({json.dumps(line(song) + ' .line-more')}) !== null")
    browser.js(f"document.querySelector({json.dumps(line(song) + ' .line-more')}).focus()")
    browser.press("Enter")  # the line's disclosure, as Tab reaches it
    card = "#" + browser.js(f"document.querySelector({json.dumps(line(song) + ' .line-more')})"
                            ".getAttribute('aria-controls')")
    drawn(browser, card)
    tab_to(browser, "a.name === 'title'")
    browser.js("document.activeElement.select()")
    browser.type("野人")
    browser.press("Enter")
    posted.next(0)
    said = text_of(card, "p.lyrics-said")
    assert browser.wait(f"{said}.startsWith('Asking')"), browser.js(said)
    assert browser.js(FOCUSED) == "INPUT.title"
    browser.press("Tab")  # to Search, which waits and keeps the focus
    assert browser.js(FOCUSED) == "BUTTON.Search"
    browser.press("Enter")  # refused while it waits: nothing more sent, the focus where it was
    lyrics.hold.set()
    assert browser.wait(f"{rows_of(card)}.length === 4")
    assert browser.js(FOCUSED) == "BUTTON.Search" and len(posted) == 1
    tab_to(browser, "a.textContent === 'Use these lyrics'")
    browser.press("Enter")
    path, fields = posted.next(1)
    assert (path, fields["record"]) == ("/lyrics/pick", "lrclib:28399373")
    progress = json.dumps(line(song) + " .progress")
    # Once the server answered, the line following it (before, the pressed button, waiting, keeps it).
    assert browser.wait(f"document.activeElement === document.querySelector({progress})"), browser.js(FOCUSED)
    assert browser.wait(f"{tone(song)} === 'ready'")
    assert browser.js(f"document.activeElement === document.querySelector({progress})")  # and still, once Ready


def test_a_card_opened_while_a_pick_of_its_song_waits_or_runs_has_no_panel_and_no_clear(able, live, lyrics, browser):
    base, posted, queue = live
    song = lyrics.song
    in_book(able, lambda conn: kv_set_json(conn, f"{KV}{song.id}", a_search().as_json()))
    lyrics.pick_hold.clear()
    browser.open(base)
    assert browser.wait(f"document.querySelector({json.dumps(line(song) + ' .line-more')}) !== null")
    browser.js(f"fetch('lyrics/pick', {{method: 'POST', headers: {{Accept: 'application/json'}}, body: new "
               f"URLSearchParams({{csrf: 'tok', song: '{song.id}', identity: {json.dumps(song.key)}, "
               "record: 'lrclib:28399373'})}).then((r) => r.json()).then((b) => window.caracoleLibrary.track(b.job))")
    assert browser.wait(f"{tone(song)} === 'running'"), browser.js(tone(song))
    card = opened(browser, song)
    assert browser.wait(f"document.querySelector({json.dumps(card + ' .card-head')}) !== null")
    assert browser.js(f"document.querySelector({panel_of(card)})") is None
    assert browser.js(f"document.querySelector({json.dumps(card + ' form.lyrics-clear')})") is None
    lyrics.pick_hold.set()
    assert browser.wait(f"{tone(song)} === 'ready'")


def test_a_double_press_of_use_these_or_clear_the_pick_sends_one_post(able, live, lyrics, browser):
    base, posted, queue = live
    song = lyrics.song
    in_book(able, lambda conn: kv_set_json(conn, f"{KV}{song.id}", a_search().as_json()))
    set_lyrics_record(able.overrides_file, song.display, "megalobiz:8")
    lyrics.pick_hold.clear()
    browser.open(base)
    card = opened(browser, song)
    drawn(browser, card)
    assert browser.wait(f"{rows_of(card)}.length === 4")
    use = json.dumps(f"{card} {PANEL} > ol.vrows > li:first-child button[type=submit]")
    browser.js(f"(() => {{ const b = document.querySelector({use}); b.click(); b.click(); }})()")
    # A negative needs a window: half a second, five of the page's polls, for a second POST to arrive.
    assert not browser.wait("false", timeout=0.5)
    assert [p[0] for p in posted] == ["/lyrics/pick"]
    lyrics.pick_hold.set()
    assert browser.wait(f"{tone(song)} === 'ready'")
    again = "#" + browser.js(f"{cards.card_js(line(song))}.id")
    browser.js(f"document.querySelector({panel_of(again)}).open = true")
    drawn(browser, again)
    clear = json.dumps(f"{again} {PANEL} form.lyrics-clear button")
    assert browser.wait(f"document.querySelector({clear}) !== null")
    browser.js(f"(() => {{ const b = document.querySelector({clear}); b.click(); b.click(); }})()")
    assert not browser.wait("false", timeout=0.5)  # the same window, for a second clear
    assert [p[0] for p in posted] == ["/lyrics/pick", "/lyrics/clear"]
