"""The library page's one bar, served by a real ``caracole serve`` and driven in a real browser.

Typing lists your songs that match; asked (Search the sites, Enter, More by…), or for a query none of yours
match, the sites' results: your songs that match, then what the offline indexes hold of Ultimate Guitar, gtptabs.com
and the other sites (``/api/search``), all under the same artist headers, a song the
sites have twice one line with each site's mark; Get it looks a song up in its own line, and Enter only
moves to the first result. The queue runs ``FakeGet``, which does what ``caracole get`` does with no
request: it adds the song from wanted.txt and keeps a sheet.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.library_search import into_sites

from caracole import db
from caracole.get import PROGRESS_PREFIX
from caracole.library import song_dir
from caracole.overrides import override_key
from caracole.songs import find_song, mark_removed, update_song
from caracole.ug.index import mark_built, upsert_rows
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here drives the page in Chromium


class FakeGet:
    """``caracole get --progress``: the song added from wanted.txt, a sheet.pdf kept, its stages said."""

    def __init__(self, cfg):
        self.cfg = cfg

    def __call__(self, args, emit):
        from caracole.wanted import sync_wanted

        def stage(name, state, detail=""):
            emit(PROGRESS_PREFIX + json.dumps({"stage": name, "state": state, "detail": detail}))

        conn = db.connect(self.cfg.db_path)
        try:
            stage("song", "running")
            sync_wanted(conn, self.cfg.wanted_file, datetime.now(UTC))
            stage("song", "done", "in the library")
            stage("sheet", "running")
            time.sleep(0.3)  # long enough for the page to show it
            song = find_song(conn, override_key(f"{args[-2]} - {args[-1]}"))
            folder = song_dir(self.cfg.library_dir, song)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "sheet.pdf").write_bytes(b"%PDF-1.4")
            update_song(conn, song.id, status="found", ug_dirty=False)
            stage("sheet", "done", "tab 1 from Ultimate Guitar")
            return 0
        finally:
            conn.close()


class Asked(list):
    """The searches the server got; while ``held`` is an event, each next one (only those for the query ``only``,
    when it is set) answers once the test sets it. While ``lookups_held`` is one, each Get it's request is queued at
    once, and its answer to the page waits for the test to set it."""

    def __init__(self):
        super().__init__()
        self.held: threading.Event | None = None
        self.only: str | None = None
        self.lookups_held: threading.Event | None = None

    def queries(self) -> list[str]:
        return [parse_qs(urlsplit(target).query).get("q", [""])[0] for target in self]


@pytest.fixture
def live(cfg):
    """The library page on a socket, its queue running ``FakeGet``; ``asked`` lists the searches it got."""
    queue = JobQueue(FakeGet(cfg))
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
    asked = Asked()
    answer = app.handle

    def handle(request):
        if request.target.startswith("/api/search"):
            asked.append(request.target)
            held = asked.held
            q = parse_qs(urlsplit(request.target).query).get("q", [""])[0]
            if held is not None and (asked.only is None or q == asked.only):
                held.wait(10)
        response = answer(request)
        if request.method == "POST" and request.target.startswith("/lookup"):
            held = asked.lookups_held
            if held is not None:
                held.wait(10)
        return response

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # stops within 10 ms
    yield f"http://127.0.0.1:{server.server_address[1]}/", queue, asked
    server.shutdown()
    server.server_close()
    queue.stop()


def driven(tmp_path, **size):
    try:
        return Browser(tmp_path / "chrome", **size)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")


@pytest.fixture
def browser(tmp_path):
    page = driven(tmp_path)
    yield page
    page.close()


def sites(cfg, ug=(), gtptabs=()):
    """The offline indexes: UG's (artist key, song key, chords versions) and gtptabs.com's pages."""
    from caracole.gtptabs import parse_page_url

    conn = db.connect(cfg.db_path)
    when = datetime(2026, 10, 19, tzinfo=UTC)
    rows, n = [], 1000
    for artist, song, versions in ug:
        for _ in range(versions):
            n += 1
            rows.append((n, artist, song, "chords", f"{artist}/{song}-chords-{n}"))
    upsert_rows(conn, rows, "1", when)
    mark_built(conn, when)
    conn.executemany("INSERT INTO gtptabs_index (path, artist_path, artist_key, title_key, base_key, sitemap) "
                     "VALUES (?, ?, ?, ?, ?, '1')", [tuple(parse_page_url(u)) for u in gtptabs])
    conn.commit()
    conn.close()


def library(cfg, *songs):
    conn = db.connect(cfg.db_path)
    made = [add_song(conn, artist, title) for artist, title in songs]
    conn.close()
    return made


def removed(cfg, artist, title, when="2026-10-20T09:00:00+00:00"):
    """A song caracole removed: its tombstone, and no record."""
    conn = db.connect(cfg.db_path)
    song = add_song(conn, artist, title)
    mark_removed(conn, song, when)
    conn.execute("DELETE FROM songs WHERE id = ?", (song.id,))
    conn.commit()
    conn.close()
    return song


def posted(queue, timeout=10.0):
    """The arguments of the first lookup the page posted (which the page may not have heard back about yet:
    ``answered``)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        jobs = queue.snapshot()
        if jobs:
            return jobs[-1].steps[0].args
        time.sleep(0.05)
    raise AssertionError("the page posted no lookup")


def answered(page, hit):
    """Whether the page has heard back about the request it posted from the result ``hit``: once it has, the
    request's line follows the job in the line, in place of its Get it, and the line is where its card comes from."""
    return page.wait(f"!document.querySelector({json.dumps(hit + ' .line-action button')})")


def search(page, query):
    """``query`` typed into the bar, a key at a time, and no Enter."""
    page.js("document.getElementById('q').focus()")
    page.js("document.getElementById('q').select()")
    page.type(query)


def answer_to(query):
    """The sites' answer to ``query`` drawn: typed a key at a time, a query may have the answer to its first keys drawn
    first, a key coming more than the page's pause after the one before it on a busy machine, and that answer holds
    much of what its own does."""
    return f"document.getElementById('found').dataset.query === {json.dumps(query)}"


GRID = "[...document.querySelectorAll('#list article')].map((a) => a.querySelector('h3').textContent)"
STATUS = "document.getElementById('bar-status').textContent"
HITS = "document.querySelectorAll('#results .hit').length"
# Each group of the results: its header, and its lines (a title, and whose: "yours", or the sites' marks).
GROUPS = "[...document.querySelectorAll('#results section.artist')].map((g) => g.querySelector('.artist-title').textContent)"
LINES = ("[...document.querySelectorAll('#results section.artist')].map((g) => [g.querySelector('.artist-name')"
         ".textContent, [...g.querySelectorAll('article.line')].map((a) => [a.querySelector('h3').textContent, "
         "a.dataset.id ? 'yours' : [...a.querySelectorAll('.line-sources .source')].map((m) => m.dataset.source)"
         ".join('+')])])")
TITLES = "[...document.querySelectorAll('#results .hit h3')].map((t) => t.textContent)"
WONDERWALL = dict(ug=[("oasis", "wonderwall", 9), ("ryan-adams", "wonderwall", 3), ("eagles", "hotel-california", 5)],
                  gtptabs=["https://gtptabs.com/tabs/15/oasis/wonderwall.html"])
RYAN = "#results .hit[data-ug='ryan-adams/wonderwall']"
# The row of marks under the search box (rows.js countMarks): each mark's site ("library" for yours, "rest" for the
# one mark of the sites that found nothing), its state (none for the rest), and the count beside it.
COUNTS = ("[...document.querySelectorAll('#bar-counts > li')].map((c) => [c.dataset.source, "
          "c.dataset.state === undefined ? null : c.dataset.state, "
          "c.dataset.n === undefined ? null : Number(c.dataset.n)])")


BUSY = "(document.getElementById('found').getAttribute('aria-busy') === 'true')"


def sent(asked, query, timeout=10.0):
    """Waits until the server got a search for ``query``."""
    deadline = time.monotonic() + timeout
    while query not in asked.queries():
        if time.monotonic() > deadline:
            raise AssertionError(f"the page never searched {query!r}: {asked.queries()}")
        time.sleep(0.02)


def test_typing_fast_shows_only_the_newest_answer(cfg, live, browser):
    # Review Focus 3: the newest query's answer alone, whatever comes late; and your songs that match show at once
    # and stay throughout, the sites' answer on its way, drawn, or an older one arriving late.
    base, _, asked = live
    sites(cfg, ug=[("radiohead", "creep", 4), ("radiohead", "karma-police", 2), ("muse", "hysteria", 3)])
    library(cfg, ("Radiohead", "Creep"), ("Easy Star All-Stars", "Karma Police"))
    yours = ("[...document.querySelectorAll('#results article.line[data-id]')].filter((a) => a.offsetParent !== null)"
             ".map((a) => a.querySelector('h3').textContent)")
    browser.open(base)
    first = asked.held = threading.Event()  # the first query's answer comes late
    asked.only = "creep"
    into_sites(browser, "creep", answered=False)
    sent(asked, "creep")
    assert browser.js(yours) == ["Creep"] and browser.js(TITLES) == []  # yours, while the sites' answer is on its way
    asked.held, asked.only = threading.Event(), None  # every later answer waits too, until the test lets it go
    search(browser, "karma police")  # typed over while the first answer is on its way
    sent(asked, "karma police")
    assert browser.js(yours) == ["Karma Police"] and browser.js(TITLES) == []  # at once, no answer yet
    assert browser.js(BUSY)
    asked.held.set()
    assert browser.wait(f"{TITLES}.join() === 'Karma Police'")
    assert browser.js(yours) == ["Karma Police"]
    first.set()  # the older answer, late: never drawn
    time.sleep(0.6)
    assert browser.js(f"{TITLES}.join()") == "Karma Police" and browser.js(yours) == ["Karma Police"]
    assert browser.js("document.getElementById('found').dataset.query") == "karma police"
    assert browser.js(LINES) == [["Easy Star All-Stars", [["Karma Police", "yours"]]],
                                 ["Radiohead", [["Karma Police", "ug"]]]]


def test_two_people_searching_at_once_each_get_their_answer(cfg, live, browser, tmp_path, monkeypatch):
    # A sing-along: two search on the library page, each on their own phone, at the same moment, and each search
    # takes a while (common words, a slow host). Neither page's search stops the other's: each waits its turn and
    # shows its answer, where they used to stop each other's, and both pages asked again for ever.
    import caracole.search

    base, _, asked = live
    sites(cfg, ug=[("love", "night-song", 3), ("blue", "heart-song", 2)])
    real = caracole.search.find_index

    def slow(conn, query, **kwargs):  # long enough for the other page's search to come in while it reads
        time.sleep(0.4)
        conn.execute("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < 200000) "
                     "SELECT count(*) FROM n").fetchone()  # SQLite looks for a newer search on the way
        return real(conn, query, **kwargs)

    monkeypatch.setattr(caracole.search, "find_index", slow)
    other = driven(tmp_path / "other")
    try:
        browser.open(base)
        other.open(base)
        typed = ("(() => {{ const q = document.getElementById('q'); q.focus(); q.value = {}; "
                 "q.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")
        browser.js(typed.format(json.dumps("love night")))
        other.js(typed.format(json.dumps("blue heart")))
        assert browser.wait(f"{TITLES}.join() === 'Night Song'", timeout=20), asked.queries()
        assert other.wait(f"{TITLES}.join() === 'Heart Song'", timeout=20), asked.queries()
    finally:
        other.close()
    boxes = {parse_qs(urlsplit(target).query).get("box", [""])[0] for target in asked}
    assert len(boxes) == 2 and "" not in boxes, asked  # each page's box: an id of its own
    assert len(asked) <= 6, asked  # an answer each, at most a search or two asked again while typing settled


def test_typing_never_asks_a_music_site(cfg, live, browser):
    # The page asks its own server alone, and the server reads its indexes: typing looks nothing up.
    base, queue, asked = live
    sites(cfg, **WONDERWALL)
    browser.open(base)
    search(browser, "wonderwall")
    assert browser.wait(f"{HITS} === 2")  # Oasis's (on UG and gtptabs.com: one line), Ryan Adams's
    search(browser, "hotel california")
    assert browser.wait("document.getElementById('found').dataset.query === 'hotel california'")
    origins = browser.js("[...new Set(performance.getEntriesByType('resource').map((r) => new URL(r.name).origin))]")
    assert origins == [base.rstrip("/")], origins
    assert queue.snapshot() == [] and len(asked) >= 2


def test_get_it_looks_the_song_up_and_its_line_says_how_it_goes(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, **WONDERWALL)
    browser.open(base + "#q=wonderwall&all=1")  # the address keeps the search, as it keeps the rest
    assert browser.wait(f"{HITS} >= 2")
    browser.click(f"{RYAN} .line-action button")
    args = posted(queue)
    assert args[:3] == ("get", "--progress", "--ug=ryan-adams/wonderwall") and args[-2:] == ("Ryan Adams", "Wonderwall")
    line = "document.querySelector('#results .progress').closest('article')"
    assert browser.wait("!!document.querySelector('#results .progress')")
    assert browser.wait(f"{line}.querySelector('.progress').dataset.tone === 'ready'", timeout=20)
    # Once done, the result's line is the song's own line, around its request line: its sheet's button on it.
    assert browser.js(f"{line}.querySelector('h3').textContent") == "Wonderwall"
    assert browser.wait(f"{line}.querySelector('.line-plays .play-sheet') && "
                        f"/sheet[.]pdf$/.test({line}.querySelector('.line-plays .play-sheet').getAttribute('href'))")
    # Escape in the box, back to your songs: the new song has a line of its own above the list.
    browser.js("document.getElementById('q').focus()")
    browser.press("Escape")
    assert browser.wait("document.getElementById('results').hidden")
    assert browser.wait("!document.getElementById('requested').hidden && "
                        "document.querySelector('#requested article h3').textContent === 'Wonderwall'")


def test_a_newer_answer_keeps_the_line_whose_request_runs_and_its_request_line(cfg, live, browser):
    # Typed on, the list on the screen is the older answer's until the newer comes. A Get it tapped there keeps its
    # line, and the line its request line, when the newer answer is drawn; back to your songs, its card.
    base, queue, asked = live
    sites(cfg, **WONDERWALL)
    browser.open(base + "#q=wonderwall&all=1")
    assert browser.wait(f"{HITS} >= 2")
    browser.js(f"window.row = document.querySelector(\"{RYAN}\")")
    asked.held = threading.Event()  # the next answer waits until the page has the request
    search(browser, "ryan adams wonderwall")
    assert browser.wait(BUSY)  # the newer search on its way
    browser.click(f"{RYAN} .line-action button")  # on the older answer's line, as the newer is on its way
    posted(queue)
    assert browser.wait("!!window.row.querySelector('.progress')")
    assert answered(browser, RYAN)
    asked.held.set()
    assert browser.wait(f"!{BUSY} && document.getElementById('found').dataset.query === 'ryan adams wonderwall'")
    kept = browser.js(f"[document.querySelector(\"{RYAN}\") === window.row, window.row.isConnected, "
                      "!!window.row.querySelector('.progress')]")
    assert kept == [True, True, True]  # the same line, in the newer list, with its request line
    assert browser.wait("window.row.querySelector('.progress').dataset.tone === 'ready'", timeout=20)
    browser.js("document.getElementById('q').focus()")
    browser.press("Escape")  # in the box: back to your songs
    assert browser.wait("!document.getElementById('requested').hidden && "
                        "document.querySelector('#requested article h3').textContent === 'Wonderwall'")


def test_an_open_hit_lists_each_version_with_its_own_fetch(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=[*WONDERWALL["ug"]],
          gtptabs=[*WONDERWALL["gtptabs"], "https://gtptabs.com/tabs/18/ryan-adams/wonderwall.html"])
    library(cfg, ("Oasis", "Wonderwall"))
    browser.open(base + "#q=wonderwall&all=1")
    assert browser.wait(f"!!document.querySelector(\"{RYAN}\")")
    # Yours already: the sites' rows of it are your own line, whose card has all it offers.
    assert browser.js(LINES)[0] == ["Oasis", [["Wonderwall", "yours"]]]
    assert browser.js(f"[...document.querySelectorAll(\"{RYAN} .line-sources .source\")].map((m) => m.dataset.source)"
                      ) == ["ug", "gtptabs"]  # Ultimate Guitar's and gtptabs.com's, one line
    browser.click(f"{RYAN} .line-more")
    assert queue.snapshot() == []  # looking asks nothing
    one = f"document.querySelector(\"{RYAN} .line-panel .tile-sheet\")"
    if browser.js(f"!!{one}.querySelector('.tile-more')"):
        browser.click(f"{RYAN} .tile-sheet .tile-more")
        browser.click(f"{RYAN} .drawer .site-row button")
    else:
        browser.click(f"{RYAN} .tile-sheet .tile-ends button")
    args = posted(queue)
    assert args[0] == "get" and any(a.startswith("--tab=") for a in args) and args[-2:] == ("Ryan Adams", "Wonderwall")
    assert browser.wait(f"!!document.querySelector(\"{RYAN} .progress\")")


def test_a_removed_song_shows_among_the_results_and_add_again_brings_it_back(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=[("radiohead", "karma-police", 2)])
    gone = removed(cfg, "Radiohead", "Creep")
    browser.open(base)
    search(browser, "radiohead")
    assert browser.wait(f"{answer_to('radiohead')} && !!document.querySelector('#results .removed-hit')")
    assert browser.js(LINES) == [["Radiohead", [["Creep", ""], ["Karma Police", "ug"]]]]  # its artist's group
    line = "#results .removed-hit"
    assert browser.js(f"document.querySelector('{line} .line-status').textContent") == (
        "Removed 20 Oct" + ("" if datetime.now().year == 2026 else " 2026"))
    assert browser.js(f"document.querySelector('{line} .line-action button.line-fetch').getAttribute('aria-label')"
                      ) == "Add Radiohead - Creep again"  # the download glyph, named for what it does
    browser.press("Enter")  # never what Enter acts on: it moves to the first result, and asks for nothing
    assert browser.js("document.activeElement.closest('article') && document.activeElement.closest('article')"
                      ".querySelector('h3').textContent") == "Creep"
    time.sleep(0.3)
    assert queue.snapshot() == []
    browser.click(f"{line} .line-action button")  # asked for again as the request form asks: a wanted.txt line
    args = posted(queue)
    assert args[0] == "get" and args[-2:] == ("Radiohead", "Creep")
    assert "Radiohead - Creep" in cfg.wanted_file.read_text(encoding="utf-8")
    assert browser.wait("document.querySelector('#results .progress') && "
                        "document.querySelector('#results .progress').dataset.tone === 'ready'", timeout=20)
    conn = db.connect(cfg.db_path)
    try:
        assert find_song(conn, gone.key) is not None  # back in the library
    finally:
        conn.close()


# A result's song name, its line's own as its blank space, which opens what the line holds (rows.js foldMore), never a
# Get it: the owner's choice of 2026-11-22, its chevron gone, so that a tap a little off the line's button never spends a
# site's request.
NAME = "{} > .line-title h3"
# Whether the line's panel is open, by its chevron (out of sight, the keyboard's) and the panel it names.
OPEN = ("(() => {{ const m = document.querySelector(\"{} > .line-more\"); const p = m && "
        "document.getElementById(m.getAttribute('aria-controls')); return Boolean(p && !p.hidden && "
        "m.getAttribute('aria-expanded') === 'true'); }})()")
# The page's fetch, each POST noted (its path and form) and never sent: its line stays "Sending".
NOTE_POSTS = ("(() => { window.posts = []; const real = window.fetch; window.fetch = (url, init) => { "
              "if (init && init.method === 'POST') { window.posts.push([String(url), String(init.body)]); "
              "return new Promise(() => {}); } return real(url, init); }; })()")
# An Ultimate Guitar song alone, one UG and gtptabs.com have (one line, two marks), and a gtptabs.com song alone.
OASIS = "#results .hit[data-ug='oasis/wonderwall']"
NOEL = "#results .hit[data-source='gtptabs']"


def test_a_results_name_opens_what_it_holds_and_its_get_it_posts_its_lookup(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=WONDERWALL["ug"], gtptabs=[*WONDERWALL["gtptabs"],
                                            "https://gtptabs.com/tabs/20/noel-gallagher/wonderwall.html"])
    browser.open(base + "#q=wonderwall&all=1")
    assert browser.wait(f"{HITS} >= 3 && !!document.querySelector(\"{NOEL}\")")
    browser.js(NOTE_POSTS)
    for hit in (RYAN, OASIS, NOEL):
        assert browser.js(OPEN.format(hit)) is False
        browser.click(NAME.format(hit))  # its name: what the line holds, opened, and nothing asked
        assert browser.wait(OPEN.format(hit)), hit
        browser.click(NAME.format(hit))  # and closed again
        assert browser.wait(f"!{OPEN.format(hit)}"), hit
    assert browser.js("window.posts") == []
    # The name is the heading's text, no button of its own: its Get it is the line's one way to look it up.
    assert browser.js(f"document.querySelector(\"{RYAN} h3\").textContent") == "Wonderwall"
    assert browser.js("document.querySelectorAll('#results article.line h3 button').length") == 0
    for hit in (RYAN, OASIS, NOEL):
        browser.click(f"{hit} .line-action button")
        assert browser.wait(f"window.posts.length && !!document.querySelector(\"{hit} .progress\")")
    posts = browser.js("window.posts")
    assert [path for path, _ in posts] == ["lookup"] * 3
    forms = [parse_qs(body) for _, body in posts]
    assert forms[0]["ug"] == ["ryan-adams/wonderwall"] and forms[1]["ug"] == ["oasis/wonderwall"]
    assert forms[2]["artist"] == ["Noel Gallagher"] and "ug" not in forms[2]
    assert queue.snapshot() == []  # noted, never sent


def test_a_results_get_it_looks_the_song_up_once_and_its_name_meanwhile_asks_nothing(cfg, live, browser):
    base, queue, asked = live
    sites(cfg, **WONDERWALL)
    browser.open(base + "#q=wonderwall&all=1")
    assert browser.wait(f"{HITS} >= 2")
    get_it = f"document.querySelector(\"{RYAN} .line-action button\")"
    asked.lookups_held = threading.Event()  # the page hears back once the test says so
    browser.js(f"{get_it}.focus()")
    browser.press("Enter")
    args = posted(queue)
    assert args[:3] == ("get", "--progress", "--ug=ryan-adams/wonderwall") and args[-2:] == ("Ryan Adams", "Wonderwall")
    assert browser.wait(f"{get_it}.disabled")
    browser.click(NAME.format(RYAN))  # its name while its request is on its way: its versions, and nothing more asked
    assert browser.wait(OPEN.format(RYAN))
    asked.lookups_held.set()
    assert answered(browser, RYAN)  # its request line in its Get it's place
    assert browser.wait("document.querySelector('#results .progress').dataset.tone === 'ready'", timeout=20)
    assert len(queue.snapshot()) == 1


@pytest.mark.parametrize("leave", ["clear", "escape", "typed over"])
def test_a_get_it_whose_line_leaves_the_results_before_the_page_hears_back_still_gets_its_card(cfg, live, browser,
                                                                                               leave):
    # Get it, then at once the ×, Escape or a newer search without the song, before the server's answer reaches the
    # page: once it does, the request has its card under the bar, its line going on there, as it would have had
    # if the answer had come first.
    base, queue, asked = live
    sites(cfg, **WONDERWALL)
    browser.open(base + "#q=wonderwall&all=1")
    assert browser.wait(f"{HITS} >= 2")
    asked.lookups_held = threading.Event()
    browser.click(f"{RYAN} .line-action button")
    posted(queue)  # queued; the page hasn't heard back
    if leave == "clear":
        browser.click("#clear")
        assert browser.wait("document.getElementById('results').hidden")
    elif leave == "escape":
        browser.js("document.getElementById('q').focus()")
        browser.press("Escape")
        assert browser.wait("document.getElementById('results').hidden")
    else:
        search(browser, "hotel california")
        assert browser.wait("document.getElementById('found').dataset.query === 'hotel california'")
        assert browser.js(f"document.querySelector(\"{RYAN}\")") is None  # not in the newer answer
    assert browser.js("document.getElementById('requested').hidden") is True  # nothing to show yet
    asked.lookups_held.set()
    assert browser.wait("!document.getElementById('requested').hidden && "
                        "document.querySelector('#requested article h3').textContent === 'Wonderwall' && "
                        "!!document.querySelector('#requested article .progress')")
    assert browser.wait("document.querySelector('#requested article .progress').dataset.tone === 'ready'",
                        timeout=20)
    assert browser.js("document.querySelectorAll('#requested article').length") == 1


def test_enter_moves_to_the_first_result_and_never_requests_a_song(cfg, live, browser):
    base, queue, asked = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "radiohead creep")
    assert browser.wait(f"{answer_to('radiohead creep')} && {HITS} >= 1")
    browser.press("Enter")  # on a clear best: the focus on its line, never a request
    assert browser.js("document.activeElement.matches('#results article.hit')")
    browser.press("Enter")  # again: still nothing asked for
    time.sleep(0.6)
    assert queue.snapshot() == [] and len(asked) >= 1


def played(cfg, *songs):
    """Songs of yours whose last render read a progression in their sheets: (artist, title, chords, key)."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    conn = db.connect(cfg.db_path)
    for artist, title, chords, key in songs:
        song = add_song(conn, artist, title)
        sheet = "{title: X}\n{comment: Verse}\n" + " ".join(f"[{c}]la" for c in chords.split()) + "\n"
        kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(sheet, key))
    conn.commit()
    conn.close()


PROG_NOTE = "document.querySelector('#results .prog-found:not([hidden])')"


def test_a_progression_typed_or_named_finds_your_songs_that_play_it(cfg, live, browser):
    base, queue, asked = live
    played(cfg, ("Placeholder Band", "Synthetic Song", "Am F C G", "C"),
           ("Another Band", "Minor Song", "Am F C G", "Am"), ("Third Band", "Spanish Song", "Am G F E", "Am"))
    library(cfg, ("Radiohead", "Creep"))
    browser.open(base)
    search(browser, "vi IV I V")
    assert browser.wait(f"{answer_to('vi IV I V')} && {PROG_NOTE} !== null")
    assert browser.js(f"{PROG_NOTE}.textContent") == "Your songs with I–V–vi–IV, the pop progression: 2Show them"
    # Your songs that play it are among the results, as your songs are: under their artists.
    assert browser.wait(same("[...document.querySelectorAll('#results article.line[data-id] h3')]"
                             ".map((h) => h.textContent).sort()", ["Minor Song", "Synthetic Song"]))
    browser.click("#results .prog-found button")  # Show them: the list, of those songs alone
    assert browser.wait("document.getElementById('results').hidden")
    assert browser.wait(same(f"{GRID}.sort()", ["Minor Song", "Synthetic Song"]))
    assert browser.js("document.getElementById('prog').textContent") == (
        "Songs with I–V–vi–IV, the pop progression · Show all")
    assert browser.js("location.hash.includes('prog=I+V+vi+IV')") and browser.js("document.getElementById('q').value") == ""
    browser.click("#prog button")
    assert browser.wait(f"{GRID}.length === 4")
    search(browser, "andalusian")  # a name from the catalogue
    assert browser.wait(f"{answer_to('andalusian')} && {PROG_NOTE} !== null && "
                        f"{PROG_NOTE}.textContent.includes('Andalusian')")
    assert browser.js(f"{PROG_NOTE}.textContent") == "Your songs with the Andalusian cadence: 1Show them"
    assert queue.snapshot() == []


def same(expression, value):
    """A JavaScript condition: the expression's value, as JSON, is ``value``'s."""
    return f"JSON.stringify({expression}) === {json.dumps(json.dumps(value, separators=(',', ':'), ensure_ascii=False))}"


def test_not_in_the_list_requests_a_song_by_name_filled_in_from_the_query(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=[("radiohead", "creep", 4), ("muse", "hysteria-live", 2)])  # a result: the form is under it
    browser.open(base)
    search(browser, "Muse - Hysteria")
    # Under the sites' answer, once it is in: shown before it, the answer would push it down.
    assert browser.wait(f"{answer_to('Muse - Hysteria')} && "
                        "document.getElementById('request-box').getClientRects().length > 0")
    browser.click("#request-box > summary")
    fields = browser.js("['artist', 'title'].map((n) => document.querySelector(`form.request-form [name=${n}]`).value)")
    assert fields == ["Muse", "Hysteria"]
    browser.click("form.request-form button[type=submit]")
    args = posted(queue)
    assert args[-2:] == ("Muse", "Hysteria")
    assert browser.wait("!document.getElementById('requested').hidden && "
                        "document.querySelector('#requested article h3').textContent === 'Hysteria'")


SILVANA = [("silvana-estrada", "tregua", 1), ("silvana-estrada", "te-guardo", 2), ("silvanas", "adio-maria", 1),
           ("marisa-monte", "na-estrada", 2), ("que", "algo", 1)]
REQUEST_FIELDS = "['artist', 'title'].map((n) => document.querySelector(`form.request-form [name=${n}]`).value)"


def test_a_query_with_no_dash_fills_the_request_form_in_with_the_artist_an_index_knows(cfg, live, browser):
    # The owner's "Silvana Estrada Que problema": the artist the Ultimate Guitar index knows, then the title it lacks,
    # never the query cut at its first space; a query no known artist starts is the title alone, to be edited.
    base, queue, _ = live
    sites(cfg, ug=SILVANA)
    browser.open(base)
    for query, fields in (("Que problema", ["", "Que problema"]),
                          ("Silvana Estrada Qué problema", ["Silvana Estrada", "Qué problema"])):
        search(browser, query)
        assert browser.wait(answer_to(query))
        assert browser.js(REQUEST_FIELDS) == fields, query  # filled in as the answer is drawn
    assert browser.js("document.getElementById('request-box').getClientRects().length > 0")  # under the results
    browser.click("#request-box > summary")
    browser.click("form.request-form button[type=submit]")
    assert posted(queue)[-2:] == ("Silvana Estrada", "Qué problema")
    assert browser.wait("!document.getElementById('requested').hidden && "
                        "document.querySelector('#requested article h3').textContent === 'Qué problema'")


NOTHING = "#results .nothing"
REQUEST_BOX = "document.getElementById('request-box')"


def test_the_request_form_opens_by_itself_once_where_nothing_is_found_and_folds_where_something_is(cfg, live, browser):
    base, queue, _ = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "camilo sesto")
    assert browser.wait(f"!!document.querySelector('{NOTHING}') && {REQUEST_BOX}.open")
    assert browser.js("document.activeElement.id") == "q"  # you may be typing still: the focus stays in the box
    assert browser.js("[...document.querySelectorAll('#results button')].filter((b) => b.checkVisibility() && "
                      "/Request/.test(b.textContent)).length") == 1
    search(browser, "radiohead")
    assert browser.wait(f"{answer_to('radiohead')} && !{REQUEST_BOX}.open")
    # Folded by hand, it stays so while the same query is drawn again.
    search(browser, "camilo sesto")
    assert browser.wait(f"{answer_to('camilo sesto')} && {REQUEST_BOX}.open")
    browser.click("#request-box > summary")
    search(browser, "camilo sesto")
    assert browser.wait(f"{answer_to('camilo sesto')} && !!document.querySelector('{NOTHING}')")
    time.sleep(0.3)
    assert browser.js(f"{REQUEST_BOX}.open") is False
    assert queue.snapshot() == []


def test_the_request_form_you_typed_in_stays_open_with_what_you_typed(cfg, live, browser):
    base, _, _ = live
    sites(cfg, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "camilo sesto")
    assert browser.wait(f"{REQUEST_BOX}.open")
    browser.click("form.request-form [name=artist]")
    browser.type("Camilo")
    typed = browser.js(REQUEST_FIELDS)[0]
    search(browser, "radiohead")
    assert browser.wait(answer_to("radiohead"))
    assert browser.js(f"{REQUEST_BOX}.open") is True and browser.js(REQUEST_FIELDS)[0] == typed


EAGLES = [("eagles", "hotel-california", 6), ("eagles", "take-it-easy", 2), ("gipsy-kings", "hotel-california", 1)]
MEANT_LINE = "#results section.meant article.hit"


def test_a_title_spelled_close_is_a_line_in_its_artists_band_whose_get_it_looks_it_up(cfg, live, browser):
    base, queue, asked = live
    sites(cfg, ug=EAGLES)
    browser.open(base)
    search(browser, "hotl califronia")
    assert browser.wait(f"{answer_to('hotl califronia')} && !!document.querySelector('{MEANT_LINE}')")
    # The song it may have meant: a line in its artist's band, their songs on UG counted, then the miss's band.
    assert browser.js(GROUPS) == ["Did you mean Eagles · 2 songs on UG"]
    assert browser.js(LINES) == [["Eagles", [["Hotel California", "ug"]]]]
    assert browser.js("[...document.querySelectorAll('#results .groups > section')].map((s) => s.className)") == [
        "artist meant", "nothing"]
    assert browser.js(STATUS) == "Nothing in your songs or the site catalogues · did you mean Hotel California by Eagles?"
    assert browser.js(f"document.querySelector('{MEANT_LINE} .line-facts').textContent") == "chords ×6"
    assert browser.js(f"document.querySelector('{MEANT_LINE} .line-action button.line-fetch').getAttribute("
                      "'aria-label')") == "Fetch Eagles - Hotel California from UG"
    assert browser.js(f"document.querySelector('{MEANT_LINE} h3 button')") is None  # its name opens what it holds
    their = "document.querySelector('#results section.meant .their-songs')"
    assert browser.js(f"[...{their}.children].map((c) => c.textContent)") == ["", "Their songs on UG", "2"]
    assert browser.js(f"{their}.getAttribute('aria-label')") == "List their 2 songs on UG"
    browser.press("Enter")  # to the first line: a suggestion is never what Enter asks for
    assert browser.wait(f"document.activeElement === document.querySelector('{MEANT_LINE}')")
    time.sleep(0.3)
    assert queue.snapshot() == []
    searched = len(asked)
    browser.click(f"{MEANT_LINE} .line-action button")  # Get it: the search's lookup of that Ultimate Guitar song
    args = posted(queue)
    assert args[:3] == ("get", "--progress", "--ug=eagles/hotel-california") and args[-2:] == ("Eagles",
                                                                                                 "Hotel California")
    assert len(asked) == searched


# --- an artist's name searches for them -------------------------------------------------------------------------


# --- a sheet's artist searches for them too -----------------------------------------------------------------------


def test_a_title_that_names_a_key_is_searched_on_the_sites(cfg, conn, tmp_path):
    # "Canon in D major": a key with other words beside it is a title's words too (library.js ``keyed``), so the
    # sites are searched as you type; a key alone ("d major") still filters your songs alone.
    add_song(conn, "Band", "Song")
    conn.commit()
    heard = []
    queue = JobQueue(lambda args, emit: 0)
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", searches_lacuerda=False)
    real = app.handle

    def handle(request):
        heard.append(request.target)
        return real(request)

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    queue.start()
    try:
        with Browser(tmp_path / "chrome", width=1280, height=900) as page:
            page.open(f"http://127.0.0.1:{server.server_address[1]}/")
            page.js("document.getElementById('q').focus()")
            page.type("d major")
            time.sleep(1)
            alone = [t for t in heard if t.startswith("/api/search")]
            assert page.js("document.getElementById('bar-status').textContent") == "No local or remote matches"
            page.type(" canon")
            assert page.wait("!document.getElementById('results').hidden")
            assert page.wait("document.getElementById('found').dataset.query === 'd major canon'")
    finally:
        queue.stop()
        server.shutdown()
        server.server_close()
    assert alone == []
    assert [t for t in heard if t.startswith("/api/search")]


@pytest.mark.parametrize("size", [(360, 740), (1280, 800)], ids=["phone", "laptop"])
def test_songs_of_yours_among_the_sites_results_are_picked_for_a_songbook(cfg, live, tmp_path, size):
    # Songbook on a song's card there turns Select on, on the results: each of your songs has its box, the one picked
    # its place on it, and a tap on a line picks it. A site's song, which no songbook holds, stays as it was.
    url, _, _ = live
    sites(cfg, ug=[("radiohead", "creep", 3), ("radiohead", "paranoid-android", 2)])
    library(cfg, ("Radiohead", "Creep"), ("Radiohead", "Lucky"))
    line = "[...document.querySelectorAll('#found article')].find((a) => a.querySelector('h3').textContent === '{}')"
    # What the site's line shows, each part's place in it.
    parts = (f"(() => {{ const a = {line.format('Paranoid Android')}; const at = a.getBoundingClientRect(); "
             "return [...a.children].filter((c) => c.checkVisibility()).map((c) => { const r = c.getBoundingClientRect(); "
             "return [c.className, r.left, r.top - at.top, r.width, r.height].map((n) => Math.round(n) || n); }); })()")
    ticked = "[...document.querySelectorAll('#found .pick')].filter((p) => p.checkVisibility()).map((p) => p.innerText.trim())"
    with driven(tmp_path, width=size[0], height=size[1], mobile=size[0] < 500) as page:
        page.open(url)
        into_sites(page, "radiohead")
        before = page.js(parts)
        page.js(f"{line.format('Creep')}.querySelector('.line-more').click()")
        songbook = "[...document.querySelectorAll('button')].find((b) => b.textContent === 'Songbook' && b.checkVisibility())"
        assert page.wait(f"{songbook} !== undefined")
        page.js(f"{songbook}.click()")
        assert page.wait("document.querySelector('.pick-count').textContent === '1 song picked'")
        numbers = [t.split("\n")[0] for t in page.js(ticked)]
        assert numbers == ["1", "Pick Lucky by Radiohead"], numbers
        assert not page.js("[...document.querySelectorAll('#found .line-panel')].some((p) => p.checkVisibility())")
        x, y = page.js(f"(() => {{ const r = {line.format('Lucky')}.querySelector('h3').getBoundingClientRect(); "
                       "return [r.left + 4, r.top + r.height / 2]; })()")
        for kind in ("mousePressed", "mouseReleased"):
            page.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
        assert page.wait("document.querySelector('.pick-count').textContent === '2 songs picked'")
        assert page.js(parts) == before
