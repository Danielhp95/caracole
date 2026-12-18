"""The page caracole serve serves, in a real browser against a real server: requests answered on the page.

The queue runs a fake caracole (``FakeCaracole``) that does what the commands
would, with no request: ``add`` syncs wanted.txt into the database, ``fetch``
keeps a sheet once the page has asked twice how it goes (Chromium's virtual
clock runs the page's timers faster than the server's real one). The page gets
a test script after its own, allowed by its hash, that clicks or fills in the
forms and notes each line the page shows.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import threading
import time
from datetime import UTC, datetime

import pytest
from helpers import browser, cards
from helpers.browser import CHROMIUM_MARKS

from caracole import db
from caracole.library import song_dir
from caracole.overrides import override_key
from caracole.songs import find_song, update_song
from caracole.web.app import Request, Response, WebApp
from caracole.web.jobs import JobQueue, lookup_steps
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium


class Polls:
    """How many times the page asked /jobs.json; ``wait`` blocks until it asked ``n`` more times."""

    def __init__(self):
        self.count = 0
        self.changed = threading.Condition()

    def tick(self):
        with self.changed:
            self.count += 1
            self.changed.notify_all()

    def wait(self, n, timeout=10):
        with self.changed:
            target = self.count + n
            self.changed.wait_for(lambda: self.count >= target, timeout)


class FakeCaracole:
    """The job's commands, faked: ``add`` syncs wanted.txt, ``fetch`` keeps a sheet.pdf once the page has
    seen it run, ``review --pick`` settles the song's match on the candidate picked once the page has asked
    once. A lookup's ``get`` (Fetch it now, Fetch now) does what add and fetch do, its stages reported as
    ``caracole get --progress`` reports them. A song in ``fail`` fails its fetch with that error, as the CLI
    says one. With ``slow_add``, ``add`` (and a lookup's song stage) too waits for the page to ask twice; the
    next ``down`` times the page asks, the server answers 503. ``remove`` takes the song out of the database
    once the page has asked once. (The Songbooks tab's commands: tests/test_songbooks_tab.py's ``Fake``.)
    """

    def __init__(self, cfg, *, fail=None, slow_add=False, down=0):
        self.cfg = cfg
        self.fail = fail or {}
        self.slow_add = slow_add
        self.down = down
        self.polls = Polls()
        self.calls: list[list[str]] = []  # the commands run, in order
        self.posted: list[tuple[float, str, bytes]] = []  # each POST the page sent: when, where, its form

    def __call__(self, args, emit):
        from caracole.wanted import sync_wanted

        self.calls.append(list(args))

        conn = db.connect(self.cfg.db_path)
        try:
            if args[0] == "get":
                return self._get(conn, args, emit)
            if args[0] == "add":
                if self.slow_add:
                    self.polls.wait(2, timeout=30)
                sync_wanted(conn, self.cfg.wanted_file, datetime.now(UTC))
            elif args[0] == "review":
                said = dict(arg.removeprefix("--").split("=", 1) for arg in args[1:] if "=" in arg)
                self.polls.wait(1)
                artist_key, song_key = said["pick"].split("/")
                song = find_song(conn, override_key(said["song"]))
                update_song(conn, song.id, match_decision="accept", review=False, match_artist_key=artist_key,
                            match_song_key=song_key)
            elif args[0] == "remove":
                self.polls.wait(1)
                song = find_song(conn, override_key(args[-1]))
                conn.execute("DELETE FROM songs WHERE id = ?", (song.id,))
            elif args[0] == "fetch":
                display = args[-1].removeprefix("--song=")
                self.polls.wait(2)
                if display in self.fail:
                    emit(f"error: {self.fail[display]}")
                    return 1
                song = find_song(conn, override_key(display))
                folder = song_dir(self.cfg.library_dir, song)
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "sheet.pdf").write_bytes(b"%PDF-1.4")
                update_song(conn, song.id, status="found", ug_dirty=False)
            emit(f"ran {args[0]}")
            return 0
        finally:
            conn.close()


    def _get(self, conn, args, emit):
        from caracole.get import PROGRESS_PREFIX
        from caracole.wanted import sync_wanted

        def stage(name, state, detail=""):
            emit(PROGRESS_PREFIX + json.dumps({"stage": name, "state": state, "detail": detail}))

        display = f"{args[-2]} - {args[-1]}"
        stage("song", "running")
        if self.slow_add:
            self.polls.wait(2, timeout=30)
        sync_wanted(conn, self.cfg.wanted_file, datetime.now(UTC))
        stage("song", "done", "in the library")
        stage("sheet", "running")
        self.polls.wait(2)
        if display in self.fail:
            emit(f"error: {self.fail[display]}")
            return 1
        song = find_song(conn, override_key(display))
        folder = song_dir(self.cfg.library_dir, song)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "sheet.pdf").write_bytes(b"%PDF-1.4")
        update_song(conn, song.id, status="found", ug_dirty=False)
        stage("sheet", "done", "tab 1 from Ultimate Guitar")
        emit("ran get")
        return 0


def sha(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


def with_script(page: str, script: str) -> str:
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', page).group(1)
    page = page.replace(csp, csp.replace("script-src ", f"script-src {sha(script)} "))
    return page.replace("</body>", f"<script>{script}</script>\n</body>")


# The page's timers for a test that drives it on real time (``serve(..., timers=QUICK)``): it asks /jobs.json how
# its requests go every 100 ms, not every 1.5 s, and Remove's five seconds last half of one. The page users get
# keeps its own (test_the_page_users_get_counts_five_seconds_then_asks_every_second_and_a_half).
QUICK = {"poll": 100, "undo": 500}


@pytest.fixture
def serve(cfg, monkeypatch):
    """``serve(runner, script)``: the server on a free port, its page with ``script``; returns its address.
    ``before(app)`` runs before the queue starts; ``timers`` are the page's, in place of its own (QUICK)."""
    started = []

    def start(runner, script, *, before=None, timers=None):
        import caracole.library_page as library_page

        real = library_page.build_library_page
        monkeypatch.setattr(library_page, "build_library_page", lambda *a, **k: with_script(real(*a, **k), script))
        queue = JobQueue(runner)
        app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers=timers,
                     searches_lacuerda=False)
        answer = app.handle

        def handle(request):
            if request.method == "POST":
                runner.posted.append((time.monotonic(), request.target, request.body))
            if request.target.startswith("/jobs.json") and runner.down > 0:
                runner.down -= 1
                response = app.finish(Response(503, json.dumps({"error": "The database can't be read: locked."})
                                               .encode(), [("Content-Type", "application/json; charset=utf-8")]))
            else:
                response = answer(request)
            if request.target.startswith("/jobs.json"):
                runner.polls.tick()
            return response

        app.handle = handle
        if before is not None:
            before(app)
        server = make_server(app, "127.0.0.1", 0)
        # shutdown() returns at the next poll: every 10 ms, not every 500
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        queue.start()
        started.append((server, queue))
        return f"http://127.0.0.1:{server.server_address[1]}/"

    yield start
    for server, queue in started:
        queue.stop()
        server.shutdown()
        server.server_close()


def dump_dom(url: str, tmp_path, size: str = "1280,900") -> str:
    """The page's DOM once its timers ran for a minute of virtual time, in a browser context of its
    own (helpers/browser.py); a phone's width is laid out as a phone's screen (test_library_page.py)."""
    width, height = (int(n) for n in size.split(","))
    return browser.dump_dom(url, (width, height), hide_scrollbars=True, mobile=width < 500, budget_ms=60000)


# Notes each line the page shows, in order, and how wide the page ever got.
WATCH = cards.KIT + """
const seen = [];
const note = () => {
  for (const p of document.querySelectorAll(".progress")) {
    const text = p.textContent;
    if (!seen.includes(text)) seen.push(text);
  }
  document.body.setAttribute("data-seen", JSON.stringify(seen));
  const wide = Math.max(Number(document.body.getAttribute("data-wide") || 0), document.documentElement.scrollWidth);
  document.body.setAttribute("data-wide", String(wide));
  document.body.setAttribute("data-page", String(window.innerWidth));
};
new MutationObserver(note).observe(document.body, { subtree: true, childList: true, characterData: true });
const lineOf = (title, where) => Array.from(document.querySelectorAll((where || "#list") + " article"))
  .find((c) => c.querySelector("h3").textContent === title);
"""


def clicks(*titles: str) -> str:
    """The test script: Fetch now on each song's line titled so."""
    calls = "".join(f'lineOf({json.dumps(t)}).querySelector("form.fetch button").click();\n' for t in titles)
    return "(() => {\n" + WATCH + calls + "})();\n"


def clicks_in_turn(*titles: str) -> str:
    """The test script: Fetch now on each song's line titled so, each once the server has answered the one before
    (its line's button gone), so that the server takes them in that order: requests sent together are
    taken in whatever order its threads get to them."""
    return "(() => {\n" + WATCH + f"""
const titles = {json.dumps(list(titles))};
const next = () => {{
  const title = titles.shift();
  if (title === undefined) return;
  lineOf(title).querySelector("form.fetch button").click();
  const answered = () => lineOf(title).querySelector("form.fetch") ? setTimeout(answered, 10) : next();
  answered();
}};
next();
""" + "})();\n"


def requests_song(artist: str, title: str, *, extra: str = "") -> str:
    """The test script: the request form, filled in and sent; ``extra`` runs first."""
    return "(() => {\n" + WATCH + extra + f"""
const form = document.querySelector("form.request-form");
form.elements.namedItem("artist").value = {json.dumps(artist)};
form.elements.namedItem("title").value = {json.dumps(title)};
form.querySelector('button[type="submit"]').click();
""" + "})();\n"


def attribute(dom: str, name: str):
    found = re.search(rf'<body[^>]*\b{name}="([^"]*)"', dom)
    assert found, dom[-3000:]
    return json.loads(html.unescape(found.group(1)))


def card(dom: str, title: str) -> str:
    """The song's line titled so (#requested's, or the list's: the first), then its card, wherever the page puts it."""
    found = re.search(r"<article[^>]*>(?:(?!</article>).)*?<h3[^>]*>" + re.escape(title) + r"</h3>.*?</article>", dom,
                      re.S)
    assert found, dom[-3000:]
    line, opened = found.group(0), cards.card_of(dom, title)
    return line if not opened or opened in line else line + opened


# A line's button of its sheet's PDF (card.js plays), which a fetched song's line has.
SHEET_BUTTON = r'<a class="play play-sheet" href="[^"]*sheet\.pdf"'


def test_fetch_now_shows_its_progress_on_the_line_then_its_files(serve, cfg, conn, tmp_path):
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep")
    add_song(conn, "Oasis", "Wonderwall")
    url = serve(FakeCaracole(cfg), clicks("Creep"))

    dom = dump_dom(url, tmp_path)

    assert '<main class="list" id="list">' in dom  # still the library: no other page
    seen = attribute(dom, "data-seen")
    assert "Fetching from UG…" in seen, seen
    shown = card(dom, "Creep")
    line = re.search(r'<p class="progress"[^>]*>.*?</p>', shown, re.S).group(0)
    assert 'role="status"' in line and 'data-tone="ready"' in line  # read out as it changes
    # Ready, alone: the line folds it away (a screen reader hears it), and the song's own line opens the sheet.
    assert "Ready" in line and "<a" not in line and "Open" not in line
    # Once done, the line shows what the library has now: the sheet's button, and no Fetch now.
    assert re.search(SHEET_BUTTON, shown) and 'action="/fetch"' not in shown
    assert 'data-status="found"' in shown
    assert 'action="/fetch"' in card(dom, "Wonderwall")  # the other line is as it was
    # The counts follow: one found song now, in the foot line and on the buttons.
    assert re.search(r'<p class="lib-foot" id="lib-foot"><b>2</b> songs · <a class="status-link"[^>]*>1 wanted</a></p>', dom)
    assert re.search(r'data-show="found"[^>]*>Found <span class="n">1</span>', dom)


# Notes each line's buttons of what its song holds, its badges and how many marks of where things came from it shows
# but on its buttons.
HOLDS = """
(() => {
  const held = {};
  for (const l of document.querySelectorAll("#list .line")) {
    held[l.querySelector("h3").textContent] = {
      holds: Array.from(l.querySelectorAll(".line-plays .play")).map((a) => a.dataset.kind),
      badges: Array.from(l.querySelectorAll(".line-status .badge")).map((b) => b.textContent),
      marks: l.querySelectorAll(".line-meta .source").length,
    };
  }
  document.body.setAttribute("data-held", JSON.stringify(held));
})();
"""


def test_a_served_line_says_what_its_song_holds_and_nothing_of_found(serve, cfg, conn, tmp_path):
    from helpers.library_songs import hotel_california

    hotel_california(conn, cfg)
    add_song(conn, "Eagles", "Desperado")
    held = attribute(dump_dom(serve(FakeCaracole(cfg), HOLDS), tmp_path), "data-held")
    assert held["Hotel California"] == {"holds": ["sheet", "guitar", "tab", "harmonica", "score"],
                                        "badges": [], "marks": 0}, held
    assert held["Desperado"] == {"holds": [], "badges": ["Wanted"], "marks": 0}, held


# Notes whether each song's request line is still the first node it showed one in (data-same, by where the song's
# line is and its title), and where the focus is, every 100 ms (data-focus).
FIRST_LINE_AND_FOCUS = """
const firsts = new Map();
const same = {};
new MutationObserver(() => {
  for (const p of document.querySelectorAll("article .progress")) {
    const card = p.closest("article");
    const where = (card.closest("#requested") ? "requested " : "list ") + card.querySelector("h3").textContent;
    if (!firsts.has(where)) firsts.set(where, p);
    same[where] = firsts.get(where) === p;
  }
  document.body.setAttribute("data-same", JSON.stringify(same));
}).observe(document.body, { subtree: true, childList: true, characterData: true });
setInterval(() => {
  const at = document.activeElement;
  const card = at && at.closest ? at.closest("article") : null;
  document.body.setAttribute("data-focus", JSON.stringify(
    [at ? at.tagName.toLowerCase() + "." + at.className : null, card ? card.querySelector("h3").textContent : null]));
}, 100);
"""


def test_a_songs_request_line_stays_the_same_live_region_until_its_request_ends(serve, cfg, conn, tmp_path):
    # A live region put in the page with its text in it isn't read out: the song's request line must be the node
    # that was there all along, its text changed in place. And the focus, on Fetch now, goes to it, never lost.
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep")
    script = ("(() => {\n" + WATCH + FIRST_LINE_AND_FOCUS
              + 'const go = lineOf("Creep").querySelector("form.fetch button");\ngo.focus();\ngo.click();\n})();\n')
    url = serve(FakeCaracole(cfg), script)

    dom = dump_dom(url, tmp_path)

    shown = card(dom, "Creep")
    assert re.search(r'<p class="progress"[^>]*data-tone="ready"', shown) and shown.count('class="progress"') == 1
    assert re.search(SHEET_BUTTON, shown)  # the line is the song's new one all the same
    assert attribute(dom, "data-same") == {"list Creep": True}
    # Ready, the request line folds away: the focus goes to the first of its buttons, its sheet's, on the same line.
    assert attribute(dom, "data-focus") == ["a.play play-sheet", "Creep"]


def test_a_requested_song_gets_a_line_of_its_own_on_the_page(serve, cfg, conn, tmp_path):
    add_song(conn, "Oasis", "Wonderwall")
    url = serve(FakeCaracole(cfg), requests_song("Radiohead", "Creep", extra=FIRST_LINE_AND_FOCUS))

    dom = dump_dom(url, tmp_path)

    # Its line under "Just requested" says how it goes; its sheet made, it leaves for its artist's place in the list,
    # a band made for their first song (the owner's word of 2026-12-18; test_web_page_made.py).
    requested = re.search(r'<section[^>]*id="requested"[^>]*>(.*?)</section>', dom, re.S)
    assert requested and "hidden" in requested.group(0)[:80] and "<article" not in requested.group(1), dom[-3000:]
    listed = re.search(r'<main[^>]*id="list"[^>]*>(.*?)</main>', dom, re.S)
    assert re.findall(r'<section class="artist[^"]*"[^>]*data-artist="([^"]*)"', listed.group(1)) == [
        "oasis", "radiohead"]
    shown = card(listed.group(1), "Creep")
    assert "Radiohead" in shown and "Ready" in shown and re.search(SHEET_BUTTON, shown)
    # Its line is the one "Sending…" was written in, there as here: a screen reader hears it change, to the end.
    assert shown.count('class="progress"') == 1
    assert attribute(dom, "data-same") == {"requested Creep": True, "list Creep": True}
    seen = attribute(dom, "data-seen")
    assert "Adding to the library…" in seen or "Queued…" in seen, seen
    assert "Radiohead - Creep" in cfg.wanted_file.read_text(encoding="utf-8")
    # The foot line counts the songs, the one requested among them, and what is wanted.
    assert re.search(r'<p class="lib-foot" id="lib-foot"><b>2</b> songs · <a class="status-link"[^>]*>1 wanted</a></p>',
                     dom) and 'placeholder="Search songs and sites"' in dom
    # One song: no list of requests.
    assert re.search(r'<aside[^>]*id="tray"[^>]*hidden', dom)


def test_several_requests_show_as_one_short_list(serve, cfg, conn, tmp_path):
    for artist, title in (("Radiohead", "Creep"), ("Oasis", "Wonderwall"), ("Muse", "Hysteria")):
        song = add_song(conn, artist, title)
        update_song(conn, song.id, match_decision="accept", match_artist_key=artist.lower(),
                    match_song_key=title.lower())
    url = serve(FakeCaracole(cfg), clicks_in_turn("Creep", "Wonderwall", "Hysteria"))

    dom = dump_dom(url, tmp_path)

    tray = re.search(r'<aside[^>]*id="tray"[^>]*>(.*?)</aside>', dom, re.S)
    assert tray and "hidden" not in tray.group(0)[:60], dom[-3000:]
    lines = re.findall(r'<li[^>]*><a class="tray-song" href="([^"]*)"[^>]*>([^<]*)</a><p class="progress"[^>]*>'
                       r"(.*?)</p>", tray.group(1), re.S)
    assert [name for _, name, _ in lines] == ["Muse - Hysteria", "Oasis - Wonderwall", "Radiohead - Creep"]
    # Each Ready, alone; its song's name opens its sheet, as its line's title does.
    assert [said for _, _, said in lines] == ["<span>Ready</span>"] * 3, lines
    assert [href for href, _, _ in lines] == ["Muse/Hysteria/sheet.pdf", "Oasis/Wonderwall/sheet.pdf",
                                              "Radiohead/Creep/sheet.pdf"]
    # One line each: the songs' lines have the steps, a bar or a list.
    assert 'class="steps"' not in tray.group(1) and "step-segs" not in tray.group(1)
    assert "step-chips" not in tray.group(1)
    assert "3 requests" in tray.group(1) and 'href="#tab=requests"' in tray.group(1)  # Journal: the Requests tab
    # One Journal link, the list's own: its lines say how each goes, and the cards link their details.
    assert tray.group(1).count(">Journal<") == 1 and "job=" not in tray.group(1)
    # The tray is the Journal's, to a screen reader too.
    assert 'aria-label="Journal"' in tray.group(0)[:80]
    # The lines in the list aren't read out a second time: the cards' are.
    assert 'role="status"' not in tray.group(1)
    # Folded, on a desktop too: a pill in the corner, over no card.
    assert 'aria-expanded="false"' in tray.group(1) and re.search(r'<ol[^>]*id="tray-list"[^>]*hidden', dom)


# Two songs requested by name, the second once the first's line is under the search box; then, once the tray shows,
# what shows of the two lists of requests.
TWO_REQUESTED = "(() => {\n" + WATCH + """
// Seen on the screen: drawn, and wider than a visually hidden element's pixel (whose live region still speaks).
const onScreen = (n) => Boolean(n && n.checkVisibility() && n.getBoundingClientRect().width > 1);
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
const both = () => {
  const tray = document.getElementById("tray");
  if (tray.hidden || document.querySelectorAll("#requested article").length < 2) return setTimeout(both, 50);
  const requested = document.getElementById("requested");
  document.body.setAttribute("data-lists", JSON.stringify({
    tray: tray.checkVisibility(), requested: onScreen(requested.querySelector(".subhead")),
    lines: requested.querySelectorAll("article").length,
    shown: Array.from(requested.querySelectorAll("article")).filter(onScreen).length,
    voiced: Array.from(requested.querySelectorAll("article [role='status']")).filter((n) => n.checkVisibility()).length,
    journal: Array.from(document.querySelectorAll("a[href='#tab=requests']")).filter((a) => a.checkVisibility())
      .map((a) => a.textContent) }));
  if (window.third) window.third();
};
both();
""" + "})();\n"

# Once the tray shows, a third request the server refuses (409, its words) or can't be reached for: its line, and
# whether its words show under the box beside the tray.
THIRD = """
window.third = () => {
  window.third = null;
  const real = window.fetch;
  window.fetch = (path, init) => (String(path).includes("request") && (init || {}).method === "POST"
    ? (MODE === "refused" ? Promise.resolve(new Response(JSON.stringify({ error: "Refused: the third, on purpose." }),
      { status: 409, headers: { "Content-Type": "application/json" } })) : Promise.reject(new TypeError("down")))
    : real(path, init));
  ask("Queen", "Bohemian Rhapsody");
  const said = () => {
    const line = Array.from(document.querySelectorAll("#requested article"))
      .find((a) => /Bohemian/.test(a.textContent) && !/Sending/.test(a.textContent));
    if (!line) return setTimeout(said, 50);
    const subhead = document.querySelector("#requested .subhead");
    document.body.setAttribute("data-third", JSON.stringify({ text: line.querySelector(".progress").textContent,
      seen: onScreen(line), subhead: onScreen(subhead), tray: document.getElementById("tray").checkVisibility(),
      others: Array.from(document.querySelectorAll("#requested article")).filter((a) => a !== line).map(onScreen) }));
  };
  said();
};
"""


def third_asked(mode: str) -> str:
    return TWO_REQUESTED.replace("(() => {\n", "(() => {\n" + f"const MODE = {mode!r};\n" + THIRD, 1)


class Held(FakeCaracole):
    """FakeCaracole whose lookups wait for ``hold`` (set by the test once it has seen what it needs)."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.hold = threading.Event()

    def __call__(self, args, emit):
        if args[0] == "get":
            self.hold.wait(30)
        return super().__call__(args, emit)


def test_two_requests_show_in_the_tray_alone_never_also_under_just_requested(serve, cfg, conn, tmp_path):
    # One way to each thing (the owner's ask of 2026-12-01): "Just requested" lists your requests while there is one,
    # the tray from two (its Journal link with it); never both at once.
    add_song(conn, "Oasis", "Wonderwall")
    runner = Held(cfg)  # both requests still on their way: each its line under the search box
    url = serve(runner, TWO_REQUESTED)
    try:
        lists = attribute(dump_dom(url, tmp_path), "data-lists")
    finally:
        runner.hold.set()
    assert lists["tray"] is True and lists["lines"] == 2, lists  # the lines are there, for the page's own work
    assert lists["requested"] is False and lists["shown"] == 0, lists  # out of sight: the tray lists them
    assert lists["voiced"] == 2, lists  # their lines still say how each goes to a screen reader (the tray's don't)
    assert lists["journal"] == ["Journal"], lists


def test_tab_from_the_box_never_lands_on_a_line_the_tray_hides(serve, cfg, conn, tmp_path):
    # The lines of "Just requested" the tray lists are out of sight but still speak: their controls are out of the tab
    # order meanwhile, so a keyboard never lands on a button no one can see.
    add_song(conn, "Oasis", "Wonderwall")
    runner = Held(cfg)
    url = serve(runner, TWO_REQUESTED)
    try:
        with browser.Browser(tmp_path / "chrome") as page:
            page.open(url)
            assert page.wait("document.body.hasAttribute('data-lists')", 30)
            page.js("document.getElementById('q').focus()")
            landed = []
            for _ in range(40):
                page.press("Tab")
                landed.append(page.js("""(() => { const a = document.activeElement;
                  const line = a && a.closest && a.closest('#requested article');
                  return line ? [a.tagName, a.textContent.trim(), line.checkVisibility()
                    && line.getBoundingClientRect().width > 1] : null; })()"""))
            hidden = [x for x in landed if x is not None and not x[2]]
            assert hidden == [], hidden
            # Their live regions still speak.
            assert page.js("document.querySelectorAll('#requested article [role=\"status\"]').length") == 2
    finally:
        runner.hold.set()


@pytest.mark.parametrize("mode", ["refused", "unreachable"])
def test_a_request_the_tray_doesnt_list_says_its_words_under_the_box_beside_the_tray(serve, cfg, conn, tmp_path,
                                                                                      mode):
    # The tray lists jobs alone: a request refused (409, the server's words) or that never reached the server has its
    # line under the box, "Just requested" over it, while the lines the tray lists stay out of sight.
    add_song(conn, "Oasis", "Wonderwall")
    runner = Held(cfg)
    url = serve(runner, third_asked(mode))
    try:
        third = attribute(dump_dom(url, tmp_path), "data-third")
    finally:
        runner.hold.set()
    assert third["tray"] is True and third["seen"] is True and third["subhead"] is True, third
    assert third["others"] == [False, False], third
    if mode == "refused":
        assert "Refused: the third, on purpose." in third["text"], third
    else:
        assert third["text"] == "No answer from caracole serve. Is it running?", third


OPENS_THE_TRAY = """
const opened = () => {
  const tray = document.getElementById("tray");
  if (tray.hidden || !/· done/.test(tray.textContent)) return setTimeout(opened, 50);
  const folded = tray.getBoundingClientRect();
  document.getElementById("tray-toggle").click();
  const head = document.querySelector(".tray-head").getBoundingClientRect();
  const list = document.getElementById("tray-list").getBoundingClientRect();
  document.body.setAttribute("data-tray", JSON.stringify({
    folded: [folded.width, folded.height, folded.bottom], head: [head.top, head.bottom], list: [list.top, list.bottom],
    page: [innerWidth, innerHeight], expanded: document.getElementById("tray-toggle").getAttribute("aria-expanded"),
  }));
};
opened();
"""


@pytest.mark.parametrize("size", ["1280,900", "390,844"])
def test_the_list_of_requests_is_a_pill_that_opens_upwards(serve, cfg, conn, tmp_path, size):
    for artist, title in (("Radiohead", "Creep"), ("Oasis", "Wonderwall")):
        song = add_song(conn, artist, title)
        update_song(conn, song.id, match_decision="accept", match_artist_key=artist.lower(),
                    match_song_key=title.lower())
    script = clicks_in_turn("Creep", "Wonderwall").replace("next();\n})();", "next();\n" + OPENS_THE_TRAY + "})();")
    url = serve(FakeCaracole(cfg), script)

    tray = attribute(dump_dom(url, tmp_path, size=size), "data-tray")
    width, height, bottom = tray["folded"]
    assert width <= 340 and height <= 56, tray  # one line, as narrow as its words (the box was 416 px)
    assert bottom >= tray["page"][1] - 40, tray  # in the corner
    assert tray["expanded"] == "true" and tray["list"][1] <= tray["head"][0] + 1, tray  # open: above its head


# The list of requests opened, then Filter's popover over it: whether they overlap, and each of the popover's buttons
# whose middle it shows that isn't the topmost there (the tray's, a tap on it landing on the tray).
FILTER_OVER_THE_TRAY = """
const opened = () => {
  const tray = document.getElementById("tray");
  if (tray.hidden || !/· done/.test(tray.textContent)) return setTimeout(opened, 50);
  document.getElementById("tray-toggle").click();
  document.getElementById("filter").click();
  const panel = document.getElementById("filter-panel");
  const p = panel.getBoundingClientRect(), t = tray.getBoundingClientRect();
  const overlap = Math.min(p.right, t.right) > Math.max(p.left, t.left) &&
    Math.min(p.bottom, t.bottom) > Math.max(p.top, t.top);
  const covered = [...panel.querySelectorAll("button")].filter((b) => b.checkVisibility()).filter((b) => {
    const r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (y <= p.top || y >= p.bottom) return false;  // scrolled out of the popover's sight
    const hit = document.elementFromPoint(x, y);
    return !(hit && panel.contains(hit));
  }).map((b) => b.textContent.trim());
  document.body.setAttribute("data-over", JSON.stringify({ open: panel.open, modal: panel.matches(":modal"), overlap,
    covered, boxes: [p, t].map((b) => [b.left, b.top, b.right, b.bottom].map(Math.round)) }));
};
opened();
"""


@pytest.mark.parametrize("size", ["1280,640", "900,700"])
def test_filters_popover_is_over_the_list_of_requests(serve, cfg, conn, tmp_path, size):
    # The popover is the search bar's, which sticks over the page: opened over the list of requests in the corner, it
    # is drawn over it and takes its own taps, the requests' song names (links to their sheets) under it. Songs with
    # something for each instrument and a key (test_library_text_size's), so that the popover shows all it has.
    from test_library_text_size import songs

    songs(conn, cfg)
    for artist, title in (("Muse", "Hysteria"), ("Oasis", "Wonderwall"), ("Muse", "Uprising")):
        song = add_song(conn, artist, title)
        update_song(conn, song.id, match_decision="accept", match_artist_key=artist.lower(),
                    match_song_key=title.lower())
    script = clicks_in_turn("Hysteria", "Wonderwall", "Uprising").replace(
        "next();\n})();", "next();\n" + FILTER_OVER_THE_TRAY + "})();")
    url = serve(FakeCaracole(cfg), script)

    over = attribute(dump_dom(url, tmp_path, size=size), "data-over")
    assert over["open"] and not over["modal"] and over["overlap"], json.dumps(over)
    assert over["covered"] == [], json.dumps(over)


def test_a_failed_request_says_why_in_one_sentence_with_its_details(serve, cfg, conn, tmp_path):
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep")
    runner = FakeCaracole(cfg, fail={"Radiohead - Creep": "UG answered 503 for Radiohead's page. It waits."})
    url = serve(runner, clicks("Creep"))

    dom = dump_dom(url, tmp_path)

    line = re.search(r'<p class="progress"[^>]*>.*?</p>', card(dom, "Creep"), re.S).group(0)
    assert 'data-tone="failed"' in line and "UG answered 503 for Radiohead's page." in line
    assert "It waits" not in line and 'href="#tab=requests&amp;job=1"' in line and "Details" in line
    assert 'action="/fetch"' in card(dom, "Creep")  # it can be asked for again


def test_a_refused_request_says_why_on_its_line(serve, cfg, conn, tmp_path):
    url = serve(FakeCaracole(cfg), requests_song("Simon - Garfunkel", "Mrs Robinson"))

    dom = dump_dom(url, tmp_path)

    shown = card(dom, "Mrs Robinson")
    assert 'data-tone="failed"' in shown and "Can't add this song" in shown
    assert not cfg.wanted_file.exists()


def test_the_progress_fits_a_phone(serve, cfg, conn, tmp_path):
    long = "Matador de la Noche Interminable que Nunca Termina en Buenos Aires"
    for artist, title in (("Radiohead", "Creep"), ("Los Fabulosos Cadillacs y la Orquesta de Todos", long)):
        song = add_song(conn, artist, title)
        update_song(conn, song.id, match_decision="accept", match_artist_key="x", match_song_key=title.lower())
    url = serve(FakeCaracole(cfg), clicks("Creep", long))

    dom = dump_dom(url, tmp_path, size="390,844")

    assert attribute(dom, "data-wide") <= attribute(dom, "data-page")  # nothing wider than the screen
    assert re.search(r'<aside[^>]*id="tray"(?![^>]*hidden)', dom)
    # Folded: only its one line shows ("2 requests · done"), over cards that say the same.
    assert re.search(r'<button[^>]*id="tray-toggle"[^>]*aria-expanded="false"', dom)
    assert re.search(r'<ol[^>]*id="tray-list"[^>]*hidden', dom)


def test_a_new_songs_request_shows_after_a_reload(serve, cfg, conn, tmp_path):
    # Asked for before the page loaded, and still on its way: the library has no card for it yet.
    def request(app):
        sent = {"host": "127.0.0.1", "content-type": "application/x-www-form-urlencoded",
                "sec-fetch-site": "same-origin"}
        body = b"csrf=tok&artist=Radiohead&title=Creep&fetch=1"
        assert app.handle(Request("POST", "/request", sent, body)).status == 303

    url = serve(FakeCaracole(cfg, slow_add=True), "(() => {\n" + WATCH + "})();\n", before=request)

    dom = dump_dom(url, tmp_path)

    requested = re.search(r'<section[^>]*id="requested"[^>]*>(.*?)</section>', dom, re.S)
    assert requested and "hidden" not in requested.group(0)[:80], dom[-3000:]
    shown = card(requested.group(1), "Creep")
    assert "Radiohead" in shown and "Ready" in shown and re.search(SHEET_BUTTON, shown)
    assert "Adding to the library…" in attribute(dom, "data-seen")


def test_a_server_that_doesnt_answer_says_so_on_the_line_then_goes_on(serve, cfg, conn, tmp_path):
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep")
    url = serve(FakeCaracole(cfg, down=3), clicks("Creep"))

    dom = dump_dom(url, tmp_path)

    seen = attribute(dom, "data-seen")
    assert "The database can't be read: locked. Trying again…" in seen, seen
    line = re.search(r'<p class="progress"[^>]*>.*?</p>', card(dom, "Creep"), re.S).group(0)
    assert 'data-tone="ready"' in line and "Trying again" not in line


ASKS_THREE_TIMES = """
const form = document.querySelector("form.request-form");
const ask = (artist, title) => {
  form.elements.namedItem("artist").value = artist;
  form.elements.namedItem("title").value = title;
  form.querySelector('button[type="submit"]').click();
};
const once = (test, then) => {
  const timer = setInterval(() => {
    if (test()) {
      clearInterval(timer);
      then();
    }
  }, 50);
};
const tones = () => Array.from(document.querySelectorAll("#requested .progress")).map((p) => p.dataset.tone);
ask("Simon - Garfunkel", "Mrs Robinson");
once(() => tones().includes("failed"), () => {
  ask("Simon & Garfunkel", "Mrs Robinson");
  once(() => tones().includes("ready"), () => {
    document.body.setAttribute("data-cards", String(document.querySelectorAll("#requested article").length));
    ask("Simon & Garfunkel", "Mrs Robinson");
    once(() => document.body.hasAttribute("data-cards") && tones().includes("queued"), () => {
      document.body.setAttribute("data-again", JSON.stringify(tones()));
    });
  });
});
"""


def test_asking_again_shows_on_the_same_line(serve, cfg, conn, tmp_path):
    # Refused first ("Simon - Garfunkel" can't be an artist), then asked for right, then asked for again once
    # done: one line, the song's.
    url = serve(FakeCaracole(cfg), "(() => {\n" + WATCH + ASKS_THREE_TIMES + "})();\n")

    dom = dump_dom(url, tmp_path)

    requested = re.search(r'<section[^>]*id="requested"[^>]*>(.*?)</section>', dom, re.S).group(1)
    assert attribute(dom, "data-cards") == 1  # the refused request's line went at the next request
    assert attribute(dom, "data-again") == ["queued"]  # asked again: the same line says so
    assert len(re.findall(r"<article", requested)) == 1, requested
    assert "Simon &amp; Garfunkel" in requested and 'data-tone="ready"' in requested


def test_a_request_cancelled_elsewhere_ends_on_the_line_and_its_fetch_now_comes_back(serve, cfg, conn, tmp_path):
    # The page is open while Creep's lookup waits behind another, its Fetch now gone; the request is cancelled on
    # the requests page, in another tab or on another device. The line says so, Fetch now is back, and the list of
    # requests counts it as over, all without a reload.
    import urllib.request

    other = add_song(conn, "Oasis", "Wonderwall")
    creep = add_song(conn, "Radiohead", "Creep")
    for song, artist, title in ((other, "oasis", "wonderwall"), (creep, "radiohead", "creep")):
        update_song(conn, song.id, match_decision="accept", match_artist_key=artist, match_song_key=title)
    go = threading.Event()

    class Held(FakeCaracole):  # the first lookup runs until the test lets it go: Creep's waits behind it
        def __call__(self, args, emit):
            go.wait(60)
            return super().__call__(args, emit)

    def before(app):
        app.queue.submit("Fetch Oasis - Wonderwall", other.key, lookup_steps("Oasis", "Wonderwall"), fetching=True,
                         display="Oasis - Wonderwall")
        app.queue.submit("Fetch Radiohead - Creep", creep.key, lookup_steps("Radiohead", "Creep"), fetching=True,
                         display="Radiohead - Creep")

    url = serve(Held(cfg), "(() => {})();\n", before=before, timers=QUICK)
    item = f'#list [data-id="{creep.id}"]'
    line, fetch = f"document.querySelector('{item} .progress')", f"document.querySelector('{item} form.fetch')"
    tray = "document.getElementById('tray-sum').textContent"
    try:
        with browser.Browser(tmp_path / "chrome") as page:
            page.open(url)
            assert page.wait(f"{line} !== null && {line}.textContent.startsWith('Queued') && {fetch} === null")
            assert page.wait(f"{tray} === '2 of 2 requests to go'"), page.js(tray)
            cancel = urllib.request.Request(url + "jobs/cancel", data=b"csrf=tok&job=2", headers={
                "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
                "Origin": url.rstrip("/"), "Sec-Fetch-Site": "same-origin"})
            assert json.loads(urllib.request.urlopen(cancel).read()) == {"cancelled": 2}
            assert page.wait(f"{line} !== null && {line}.textContent === 'Cancelled'"), page.js(f"{line}.textContent")
            assert page.wait(f"{fetch} !== null && !{fetch}.querySelector('button').disabled")
            assert page.wait(f"{tray} === '1 of 2 requests to go'"), page.js(tray)
            go.set()
            assert page.wait(f"{tray} === '2 requests · done'"), page.js(tray)
            assert page.js(f"{line}.textContent") == "Cancelled"
    finally:
        go.set()


# --- the picker on a line ---------------------------------------------------------------------------

CANDIDATES = [{"artist_key": "radiohead", "song_key": "creep", "score": 88, "step": "fuzzy"},
              {"artist_key": "radiohead", "song_key": "creep-acoustic", "score": 86, "step": "fuzzy"}]


def in_review(conn):
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, match_decision="review", match_candidates=CANDIDATES, review=True)
    return creep


def picks(title: str, ref: str) -> str:
    """The test script: on the line titled so, the picker opened, the candidate ``ref`` chosen, and Pick; it
    notes (data-both) if the line ever offered a pick while its request line said how the request goes."""
    return "(() => {\n" + WATCH + f"""
new MutationObserver(() => {{
  const c = lineOf({json.dumps(title)});
  const p = c && c.querySelector(".progress");
  if (p && /Queued|Writing|Fetching/.test(p.textContent) && cardOf(c).querySelector("form.pick-form")) {{
    document.body.setAttribute("data-both", "1");
  }}
}}).observe(document.body, {{ subtree: true, childList: true, characterData: true }});
const card = openCardOf(lineOf({json.dumps(title)}));
card.querySelector("details.picker").open = true;
card.querySelector('input[name="pick"][value={json.dumps(ref)}]').checked = true;
card.querySelector("form.pick-form button[type=submit]").click();
""" + "})();\n"


def test_a_pick_on_a_line_shows_how_it_goes_there_then_the_sheet(serve, cfg, conn, tmp_path):
    # As Fetch now: the page stays where it is, the picker gives way to the line's request line, and the line is
    # drawn again once the request is over, from what the library has then.
    in_review(conn)
    url = serve(FakeCaracole(cfg), picks("Creep", "radiohead/creep"))

    dom = dump_dom(url, tmp_path)

    assert '<main class="list" id="list">' in dom  # still the library: no other page
    seen = attribute(dom, "data-seen")
    assert "Noting your answer in overrides.toml…" in seen and "Fetching from UG…" in seen, seen
    shown = card(dom, "Creep")
    line = re.search(r'<p class="progress"[^>]*>.*?</p>', shown, re.S).group(0)
    assert 'data-tone="ready"' in line and "Open" not in line  # folded away: the line opens the sheet
    assert re.search(SHEET_BUTTON, shown) and 'class="picker"' not in shown and "Needs your pick" not in shown
    assert not re.search(r"<body[^>]*data-both", dom)  # no second pick while the first one ran


# Clicks the "Pick" of Creep's request line once it shows, then notes where the page is, whether the
# song's picker is open (its "⋯" with it), and which candidate has the focus.
FOLLOWS_THE_LINE = """
const timer = setInterval(() => {
  const go = Array.from(lineOf("Creep").querySelectorAll(".progress a")).find((a) => a.textContent === "Pick");
  if (!go) return;
  clearInterval(timer);
  go.click();
  setTimeout(() => {
    const at = document.activeElement;
    document.body.setAttribute("data-after", JSON.stringify({
      path: location.pathname, href: go.getAttribute("href"),
      open: cardOf(lineOf("Creep")).querySelector("details.picker").open &&
        !cardOf(lineOf("Creep")).hidden,
      focus: at && at.name === "pick" ? at.value : null,
    }));
  }, 300);
}, 50);
"""


def test_a_request_that_ends_in_a_review_offers_its_picker_on_the_line(serve, cfg, conn, tmp_path):
    # Its fetch refused the song as needing review: the song's request line says Needs review, and its link opens
    # the line's own picker, under its "⋯", here, rather than its page.
    creep = in_review(conn)

    def fetch_it(app):
        from caracole.web.jobs import fetch_steps

        app.queue.submit("Fetch Radiohead - Creep", creep.key, fetch_steps(creep.display), fetching=True,
                         display=creep.display)

    error = '"Radiohead - Creep" needs review first: run `caracole review`.'
    url = serve(FakeCaracole(cfg, fail={"Radiohead - Creep": error}), "(() => {\n" + WATCH + FOLLOWS_THE_LINE
                + "})();\n", before=fetch_it)

    dom = dump_dom(url, tmp_path)

    shown = card(dom, "Creep")
    line = re.search(r'<p class="progress"[^>]*>.*?</p>', shown, re.S).group(0)
    assert 'data-tone="review"' in line and "Needs your pick" in line and "needs review first" not in line
    assert attribute(dom, "data-after") == {"path": "/", "href": f"review?song={creep.id}", "open": True,
                                            "focus": "radiohead/creep"}
    assert 'action="/review"' in shown and 'action="/fetch"' not in shown


# --- a line's own button ------------------------------------------------------------------------------


def listed(dom: str) -> str:
    return re.search(r'<main[^>]*id="list"[^>]*>(.*?)</main>', dom, re.S).group(1)


def test_a_lines_pick_opens_its_picker_there_and_the_line_shows_how_it_goes(serve, cfg, conn, tmp_path):
    in_review(conn)
    script = "(() => {\n" + WATCH + """
new MutationObserver(() => {
  const r = lineOf("Creep");
  const p = r && r.querySelector(".progress");
  if (p && /Queued|Writing|Fetching/.test(p.textContent) && (r.querySelector(".line-pick") || cardOf(r).querySelector("form.pick-form"))) {
    document.body.setAttribute("data-both", "1");
  }
}).observe(document.body, { subtree: true, childList: true, characterData: true });
const r = lineOf("Creep");
r.querySelector(".line-action .line-pick").click();
const panel = cardOf(r);
document.body.setAttribute("data-opened", JSON.stringify({
  panel: !panel.hidden, picker: panel.querySelector("details.picker").open }));
panel.querySelector('input[name="pick"][value="radiohead/creep"]').checked = true;
panel.querySelector("form.pick-form button[type=submit]").click();
})();
"""
    url = serve(FakeCaracole(cfg), script)

    dom = dump_dom(url, tmp_path)

    assert attribute(dom, "data-opened") == {"panel": True, "picker": True}
    seen = attribute(dom, "data-seen")
    assert "Noting your answer in overrides.toml…" in seen and "Fetching from UG…" in seen, seen
    assert '<article class="card' not in listed(dom) and '<article class="row' not in listed(dom)
    shown = card(dom, "Creep")
    line = re.search(r'<p class="progress"[^>]*>.*?</p>', shown, re.S).group(0)
    assert 'data-tone="ready"' in line and "Open" not in line  # folded away: the line opens the sheet
    assert re.search(SHEET_BUTTON, shown)
    assert 'class="picker"' not in shown and "line-pick" not in shown and "Needs your pick" not in shown
    assert not re.search(r"<body[^>]*data-both", dom)  # no second pick while the first one ran


# --- nothing moves ---------------------------------------------------------------------------------------

# The page's last frames, and any shift in them: true once, for 600 ms, nothing on the page changed (no element,
# attribute or text: what a timer of the page's could still move) and nothing shifted, and ten frames in a row (a
# sixth of a second) scrolled nothing and ran no animation that ends (a smooth scroll into view, a transition);
# false if the page never settles in ten seconds.
SETTLED = """new Promise((done) => {
  const QUIET = 600;
  const began = performance.now();
  let changed = began, last = null, still = 0;
  const seen = () => { changed = performance.now(); };
  const changes = new MutationObserver(seen);
  changes.observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
  const shifts = new PerformanceObserver(seen);
  shifts.observe({ type: "layout-shift" });
  const frame = () => {
    const now = performance.now();
    const moving = document.getAnimations().some((a) => a.playState === "running" &&
      a.effect && a.effect.getComputedTiming().endTime !== Infinity);
    still = !moving && scrollY === last ? still + 1 : 0;
    last = scrollY;
    const settled = still >= 10 && now - changed >= QUIET;
    if (settled || now - began > 10000) {
      changes.disconnect();
      shifts.disconnect();
      done(settled);
    } else {
      requestAnimationFrame(frame);
    }
  };
  requestAnimationFrame(frame);
})"""


# Notes every layout shift that no input brought about since the page loaded (buffered): how much, and what
# moved. A request's answer that comes seconds after its tap moves nothing on the screen, and nor does the page's
# load (test_the_page_moves_nothing_as_it_loads_even_on_a_slow_machine).
SHIFTS = """(() => {
  window.shifts = [];
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) {
      if (e.hadRecentInput) continue;
      const moved = (e.sources || []).map((s) => (s.node ? s.node.id || String(s.node.className || s.node.nodeName) : "?"));
      window.shifts.push({ value: Math.round(e.value * 10000) / 10000, moved, at: e.startTime });
    }
  }).observe({ type: "layout-shift", buffered: true });
  return true;
})()"""


@pytest.mark.parametrize("size", ["390,844", "1280,800"])
@pytest.mark.parametrize("left", ["", "#tab=songbooks&book=Campfire"], ids=["library", "songbooks"])
def test_the_page_moves_nothing_as_it_loads_even_on_a_slow_machine(serve, cfg, conn, tmp_path, size, left):
    # On a slow machine (Chromium's processor slowed twentyfold), the page may be painted before its script has
    # run: were it seen then, the list would be empty, the request form open under the bar and the library shown
    # though you left the Songbooks tab open, and all of it would move once the script has drawn them.
    from caracole.songbook import make_songbook, songbooks_file

    for n in range(40):
        add_song(conn, "Band", f"Song {n:02}")
    make_songbook(songbooks_file(cfg.library_dir), "Campfire", [f"Band - Song {n:02}" for n in range(6)])
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    width, height = (int(n) for n in size.split(","))
    shown = "#songbooks .set-line" if left else "#list article"
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 500) as page:
        page.open(url + left)  # as you left it
        page.send("Emulation.setCPUThrottlingRate", rate=20)
        page.js("window.before = true; location.reload()")
        assert page.wait("window.before === undefined && document.readyState === 'complete' && "
                         f"document.querySelector('{shown}') !== null", timeout=30)
        assert page.js(SHIFTS)
        page.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")
        shifts = page.js("window.shifts")
        page.send("Emulation.setCPUThrottlingRate", rate=1)
        shown = page.js("getComputedStyle(document.querySelector('.page')).visibility")
    assert shifts == [], shifts
    assert shown == "visible"


# --- Remove ---------------------------------------------------------------------------------------------


def press_remove(page, item):
    """Remove, the red trash bin at the card's foot, pressed."""
    card = cards.open_card(page, item)
    page.click(f"{card} form.remove button")

# The library in numbers, as the foot line, the Filter panel's Status and the count over the list say it.
COUNTS = """(() => ({
  foot: Array.from(document.querySelectorAll("#lib-foot a.status-link")).map((a) => a.textContent),
  chips: Object.fromEntries(Array.from(document.querySelectorAll("#filter-panel [data-show]"))
    .map((c) => [c.dataset.show, c.querySelector(".n").textContent])),
  count: (document.querySelector("#count .visually-hidden") || { textContent: "" }).textContent }))()"""


# Every line the song's own line shows, in order (window.lines), and, once it says what goes while it counts down,
# what its countdown is like (window.counting): its words, its role, where the focus is, Undo's name and size,
# and whether Remove… waits.
COUNTDOWN = """(() => {
  window.lines = [];
  window.counting = null;
  new MutationObserver(() => {
    const p = window.song.querySelector('.progress');
    if (!p) return;
    if (window.lines[window.lines.length - 1] !== p.textContent) window.lines.push(p.textContent);
    if (window.sentAt === undefined && p.textContent.startsWith('Removing…')) {  // sent: Undo gone, its card closed
      window.sentAt = performance.now();
      const card = cardOf(window.song);
      window.cardAtSend = Boolean(card && card.checkVisibility());
    }
    const undo = p.querySelector('button.undo');
    if (window.counting || !undo || !p.textContent.includes('never touches Music/.')) return;
    const r = undo.getBoundingClientRect();
    window.counting = { text: p.textContent, role: p.getAttribute('role'), focus: document.activeElement === undo,
                        undo: undo.getAttribute('aria-label'), big: r.width >= 44 && r.height >= 44,
                        remove: cardOf(window.song).querySelector('form.remove button').disabled };
  }).observe(window.song, { subtree: true, childList: true, characterData: true });
  return true;
})()"""


@pytest.mark.parametrize("left,size", [("#show=wanted", "390,844"), ("#sort=title", "390,844"), ("#q=creep", "1280,800")])
def test_remove_counts_down_on_the_line_then_removes_the_song_there(serve, cfg, conn, tmp_path, left, size):
    # One tap: the song's own line says "Removing in 5 s · Undo" and what goes, the focus on Undo, and nothing is
    # sent for those five seconds (half a second here: QUICK) but the question of what goes; then the removal, its
    # card closed as it is sent, and the line alone follows it to Removed. The page never leaves the library as you
    # left it (its filter or order here), and nothing on the screen moves while Undo can still keep the song.
    for n in range(8):
        add_song(conn, "Band", f"Song {n:02}")
    creep = add_song(conn, "Radiohead", "Creep")
    for n in range(4):  # under Creep, on the screen with it
        add_song(conn, "Wilco", f"Tune {n}")
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    item = f'#list [data-id="{creep.id}"]'
    line = "window.song.querySelector('.progress')"  # its line's, the same node once it is gone
    width, height = (int(n) for n in size.split(","))
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 500) as page:
        page.open(url + left)
        page.click(cards.name_of(item))  # its card: Remove… waits under its "⋯"
        page.js(f"window.song = document.querySelector('{item}'); window.song.scrollIntoView({{ block: 'center' }})")
        cards.install(page)
        assert page.js(SHIFTS) and page.js(COUNTDOWN)
        tapped = time.monotonic()
        press_remove(page, item)
        assert page.wait(f"{line} !== null && {line}.textContent === 'Removed'", timeout=20), page.js("window.lines")
        gone = page.js("""(() => { const c = window.song;
            return [c.querySelector('h3').textContent, c.querySelectorAll('a, button, form').length,
                    c.querySelector('.progress').getAttribute('role'), location.pathname, location.hash]; })()""")
        page.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")
        shifts, counts = page.js("window.shifts"), page.js(COUNTS)
        sent_at, card_at_send = page.js("window.sentAt"), page.js("window.cardAtSend")
        lines, counting = page.js("window.lines"), page.js("window.counting")
    # Its seconds, counted down one by one, then the removal's own line to its end.
    said = [text for text in lines if text]
    counted = [int(m.group(1)) for m in map(re.compile(r"Removing in (\d) s").match, said) if m]
    assert said[0].startswith("Removing in 5 s") and counted == sorted(counted, reverse=True), said
    assert set(counted) == {5, 4, 3, 2, 1}, said
    then = said[len(counted):]
    assert then[0].startswith("Removing…") and then[-1] == "Removed", said
    assert not any(text.startswith("Removing in") for text in then), said
    assert counting, said  # what goes came while it counted down
    assert counting["role"] == "status" and counting["focus"] and counting["remove"]  # Remove… waits, Undo has it
    assert counting["undo"] == "Undo: keep Creep by Radiohead"
    assert re.match(r"Removing in [1-5] s", counting["text"]) and "Undo" in counting["text"], counting["text"]
    assert counting["text"].endswith("Deletes its record; never touches Music/."), counting["text"]  # no file yet
    assert counting["big"] or width >= 500  # a thumb's target on a phone
    # Nothing sent but the question for its seconds; then the removal, of that song, by its key.
    removals = [(at - tapped, body) for at, target, body in runner.posted if target == "/remove"]
    asked, confirmed = [r for r in removals if b"confirm=1" not in r[1]], [r for r in removals if b"confirm=1" in r[1]]
    window = QUICK["undo"] / 1000  # (five seconds would be the page's own: under four, it took QUICK's)
    assert len(asked) == 1 and len(confirmed) == 1 and asked[0][0] < confirmed[0][0] - window / 2, removals
    assert window - 0.02 <= confirmed[0][0] < 4, removals
    assert f"key={creep.key.replace('/', '%2F')}".encode() in confirmed[0][1]
    assert ["remove", "--yes", "--", "Radiohead - Creep"] in runner.calls
    assert gone == ["Creep", 0, "status", "/", left]  # still the library, as you left it; nothing left to open
    assert find_song(conn, creep.key) is None
    # Nothing on the screen moves while it counts down (the line's dot, by a pixel, as its words change: no shift at
    # all; nor the masthead, whose Requests tab counts what runs); as the removal is sent its card closes (the owner's
    # ruling of 2026-11-26: one line waits), and the line says Removed for a moment before it leaves the list
    # (test_library_remove.py).
    assert sent_at is not None and card_at_send is False, (sent_at, card_at_send)
    assert [s for s in shifts if s["value"] > 0 and s["at"] < sent_at] == [], (shifts, sent_at)
    # It counts no more: the foot line, the buttons and the count agree on twelve songs left.
    searched = left == "#q=creep"
    assert counts == {"foot": ["12 wanted"],
                      "chips": {"all": "0" if searched else "12", "found": "0", "device": "0",
                                "wanted": "0" if searched else "12",
                                "review": "0"},
                      "count": "0 of 12 songs" if searched else ""}, counts  # said once the list is narrowed


def test_a_song_that_gets_a_removed_songs_id_is_a_new_song_on_the_page(serve, cfg, conn, tmp_path):
    # songs.id has no AUTOINCREMENT: the song added once your newest one is removed gets its id again. On the page
    # that loaded with the song removed, the id names it no more: the removed song's line says Removed, then leaves
    # the list, its artist's with it, and the new song comes once, as new, under the form; neither Select nor Add a
    # song takes the one for the other.
    from caracole.songbook import make_songbook, songbooks_file

    add_song(conn, "Band", "Song")
    creep = add_song(conn, "Radiohead", "Creep")  # the newest
    make_songbook(songbooks_file(cfg.library_dir), "Campfire", ["Band - Song"])
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    item = f'#list [data-id="{creep.id}"]'
    yours = ("Array.from(document.querySelectorAll('#songbooks .add-results .line'))"
             ".filter((l) => l.textContent.includes('Yours')).map((l) => l.querySelector('h3').textContent)")
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        page.click(cards.name_of(item))  # its card: Remove… waits under its "⋯"
        page.js(f"window.song = document.querySelector('{item}')")
        press_remove(page, item)
        assert page.wait("window.song.querySelector('.progress')?.textContent === 'Removed'", timeout=20)
        assert page.wait("!window.song.isConnected", timeout=10)  # then it leaves the list
        page.js("""(() => { const form = document.querySelector("form.request-form");
          form.elements.namedItem("artist").value = "Muse"; form.elements.namedItem("title").value = "Uprising";
          form.querySelector('button[type="submit"]').click(); })()""")
        assert page.wait("(document.querySelector('#requested article .progress') || {}).textContent === "
                         "'Ready'", timeout=20), page.js("document.getElementById('requested').innerText")
        shown = page.js("""(() => ({
          artists: Array.from(document.querySelectorAll('#list section.artist')).map((g) => g.dataset.artist),
          list: Array.from(document.querySelectorAll('#list h3')).map((h) => h.textContent),
          requested: Array.from(document.querySelectorAll('#requested article h3')).map((h) => h.textContent),
          foot: Array.from(document.querySelectorAll('#lib-foot a.status-link')).map((a) => a.textContent) }))()""")
        page.click("#tab-songbooks")
        page.click("#songbooks .new-book")  # Select, on the library
        picks = page.js("Array.from(document.querySelectorAll('#list .pick-label')).map((l) => l.textContent)")
        page.click(".pick-done")
        page.click("#tab-songbooks")  # Campfire, open beside the list: Add a song offers the removed song no more
        page.click("#songbooks .add-song input")
        page.type("Creep")
        note = "document.querySelector('#songbooks .add-status').textContent"
        assert page.wait(f"{note} === 'Nothing found yet.' || {yours}.length > 0", timeout=10)
        creeps = page.js(yours)
        page.js("document.querySelector('#songbooks .add-song input').select()")
        page.type("Uprising")
        assert page.wait(f"{yours}.length > 0", timeout=10), page.js(note)
        uprisings = page.js(yours)
    uprising = find_song(conn, override_key("Muse - Uprising"))
    assert uprising.id == creep.id  # its id again
    assert shown == {"artists": ["band"], "list": ["Song"], "requested": ["Uprising"], "foot": ["1 wanted"]}, shown
    assert picks == ["Pick Song by Band"]
    assert (creeps, uprisings) == ([], ["Uprising"])


def test_a_song_removed_elsewhere_whose_id_comes_back_is_a_new_song_on_the_page(serve, cfg, conn, tmp_path):
    # The newest song removed elsewhere (another tab, another device, caracole remove) while the page was open: the
    # page never saw it go. The song asked for next gets its id again, and comes on the page as a new song, once,
    # under the form, while it is looked up as once it is in: never on the removed song's line, under its artist, or
    # on its line in a songbook's set list, and the removed song's line says Removed, then leaves the list. Neither
    # Select nor Add a song takes the one for the other.
    from caracole.songbook import make_songbook, songbooks_file

    add_song(conn, "Band", "Song")
    creep = add_song(conn, "Radiohead", "Creep")  # the newest
    make_songbook(songbooks_file(cfg.library_dir), "Campfire", ["Band - Song", "Radiohead - Creep"])
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    yours = ("Array.from(document.querySelectorAll('#songbooks .add-results .line'))"
             ".filter((l) => l.textContent.includes('Yours')).map((l) => l.querySelector('h3').textContent)")
    # The removed song's line in the list, under its artist, and in Campfire's set list.
    creeps_line = """(Array.from(document.querySelectorAll('#list section.artist'))
      .find((g) => g.querySelector('.artist-name').textContent === 'Radiohead') || null)?.querySelector('article')"""
    record = """(() => {
      const line = () => %s;  // its node, kept once it has left the list too
      let creep = line();
      window.said = { list: [], set: [] };
      const note = (where, p) => {
        const t = p ? p.textContent : '';
        const seen = window.said[where];
        if (t && seen[seen.length - 1] !== t) seen.push(t);
      };
      new MutationObserver(() => {  // every text they show, as it changes
        if (line()) creep = line();
        note('list', creep && creep.querySelector('.progress'));
        const setLine = Array.from(document.querySelectorAll('#songbooks .set-line'))
          .find((li) => (li.querySelector('h3') || {}).textContent === 'Creep');
        note('set', setLine && setLine.querySelector(':scope > .progress'));
      }).observe(document.body, { subtree: true, childList: true, characterData: true });
    })()""" % creeps_line
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        page.click("#tab-songbooks")
        page.click("#songbooks .new-book")  # Creep picked for a songbook: the picks stay once Select is left
        page.click(f'#list [data-id="{creep.id}"] .pick')
        page.click(".pick-done")
        page.click("#tab-songbooks")
        page.click('#songbooks .book-line[data-book="Campfire"]')
        assert page.wait("document.querySelectorAll('#songbooks .set-line').length === 2")
        page.js(record)
        conn.execute("DELETE FROM songs WHERE id = ?", (creep.id,))  # removed on another device
        page.js("""(() => { const form = document.querySelector("form.request-form");
          form.elements.namedItem("artist").value = "Muse"; form.elements.namedItem("title").value = "Uprising";
          form.requestSubmit(); })()""")
        assert page.wait("(document.querySelector('#requested article .progress') || {}).textContent === "
                         "'Ready'", timeout=20), page.js("document.getElementById('requested').innerText")
        page.click("#tab-library")  # the step out of the library taken back: shown once Back is
        assert page.wait("window.caracoleTabs.current() === 'library'")
        assert page.wait(f"!{creeps_line}", timeout=10)  # it has left the list, its artist with it
        shown = page.js("""(() => { return {
          list: Array.from(document.querySelectorAll('#list h3')).map((h) => h.textContent),
          requested: Array.from(document.querySelectorAll('#requested article h3')).map((h) => h.textContent),
          foot: Array.from(document.querySelectorAll('#lib-foot a.status-link')).map((a) => a.textContent),
          said: window.said }; })()""")
        page.click("#tab-songbooks")
        page.click("#songbooks .new-book")
        picks = page.js("[document.querySelector('.pick-count').textContent].concat(Array.from("
                        "document.querySelectorAll('#list .pick-label')).map((l) => l.textContent))")
        page.click(".pick-done")
        page.click("#tab-songbooks")
        page.click("#songbooks .add-song input")
        page.type("Creep")
        note = "document.querySelector('#songbooks .add-status').textContent"
        assert page.wait(f"{note} === 'Nothing found yet.' || {yours}.length > 0", timeout=10)
        creeps = page.js(yours)
    uprising = find_song(conn, override_key("Muse - Uprising"))
    assert uprising.id == creep.id  # its id again
    said = shown.pop("said")
    # (Uprising, made, has left "Just requested" for a band of Muse's own in the list: test_web_page_made.py)
    assert shown == {"list": ["Song", "Uprising"], "requested": [], "foot": ["1 wanted"]}, shown
    # Its line says Removed, never another song's line (Uprising's request is never on it), then leaves; its line in
    # Campfire's set list says nothing.
    assert said == {"list": ["Removed"], "set": []}, said
    assert picks == ["0 selected", "Pick Song by Band"]  # Creep's pick gone with it: its id is Uprising's now
    assert creeps == []


@pytest.mark.parametrize("left", ["", "#show=review"])
def test_a_removed_song_counts_no_more_under_needs_review(serve, cfg, conn, tmp_path, left):
    # A song in review, removed: Needs review counts it no more, as All and Wanted don't, and goes once nothing needs it
    # (unless it is the button pressed). Pressed then, it shows no line: a removed song counts nowhere.
    creep = in_review(conn)
    add_song(conn, "Oasis", "Wonderwall")
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    item = f'#list [data-id="{creep.id}"]'
    chip = "document.querySelector('#filter-panel [data-show=review]')"
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url + left)
        assert page.js(COUNTS)["chips"]["review"] == "1" and page.js(f"{chip}.hidden") is False
        page.click(cards.name_of(item))  # its card: Remove… waits under its "⋯"
        page.js(f"window.song = document.querySelector('{item}')")
        press_remove(page, item)
        assert page.wait("window.song.querySelector('.progress')?.textContent === 'Removed'", timeout=20)
        counts, hidden = page.js(COUNTS), page.js(f"{chip}.hidden")
        page.js("document.querySelector('#filter-panel [data-show=all]').click()")
        page.js(f"{chip}.click()")  # chosen all the same
        listed = page.js("Array.from(document.querySelectorAll('#list article h3')).map((h) => h.textContent)")
        count = page.js("(document.querySelector('#count .visually-hidden') || { textContent: '' }).textContent")
    assert counts["foot"] == ["1 wanted"]
    assert counts["chips"] == {"all": "1", "found": "0", "device": "0", "wanted": "1", "review": "0"}, counts
    assert hidden is (left == ""), hidden
    assert (listed, count) == ([], "0 of 1 song")


@pytest.mark.parametrize("size", ["390,844", "1280,800"])
def test_undo_keeps_the_song_and_nothing_is_sent(serve, cfg, conn, tmp_path, size):
    creep = add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Oasis", "Wonderwall")
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    item = f'#list [data-id="{creep.id}"]'
    line = f"document.querySelector('{item} .progress')"
    width, height = (int(n) for n in size.split(","))
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 500) as page:
        page.open(url)
        page.click(cards.name_of(item))  # its card: Remove… waits under its "⋯"
        tapped = time.monotonic()
        press_remove(page, item)
        assert page.wait(f"{line} !== null && !!{line}.querySelector('button.undo')")
        page.press("Enter")  # the focus is on Undo
        assert page.wait(f"{line}.textContent === 'Not removed'"), page.js(f"{line}.textContent")
        time.sleep(max(0.0, tapped + QUICK["undo"] / 1000 + 0.3 - time.monotonic()))  # past its seconds
        card = cards.open_card(page, item)
        after = page.js(f"""(() => {{ const go = document.querySelector('{card} form.remove button');
            return {{ line: {line}.textContent, enabled: !go.disabled,
                      focus: document.activeElement === go,  // back on Remove
                      gone: document.querySelectorAll('.gone').length }}; }})()""")
    assert after == {"line": "Not removed", "enabled": True, "focus": True, "gone": 0}, after
    assert not any(b"confirm=1" in body for _, target, body in runner.posted), runner.posted
    assert runner.calls == [] and find_song(conn, creep.key) is not None


def test_a_removal_drops_the_similar_songs_the_page_worked_out(serve, cfg, conn, tmp_path, monkeypatch):
    # Song B is like Song A alone (I–IV–V): the page shows it so (#like=), then Show all. Once A is removed, B's card
    # offers no Similar songs: the page's grams, weights and likeness are worked out again from the songs as they are.
    # The page as it would be with its Similar songs offered (it ships without: offering_similar).
    from urllib.parse import quote

    from test_library_card import colour_library, offering_similar

    import caracole.library_page as library_page
    from caracole.songs import list_songs

    colour_library(conn, cfg)
    songs = {s.title: s for s in list_songs(conn)}
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    served = library_page.build_library_page
    monkeypatch.setattr(library_page, "build_library_page", lambda *a, **k: offering_similar(served(*a, **k)))
    a, b = f'#list [data-id="{songs["Song A"].id}"]', f'#list [data-id="{songs["Song B"].id}"]'
    titles = "Array.from(document.querySelectorAll('#list .line h3')).map((h) => h.textContent)"
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url + "#like=" + quote(songs["Song B"].key))
        liked = page.js(titles)
        page.click("#prog button")  # Show all
        assert page.wait(f"document.querySelector('{a}') !== null && document.querySelector('{b}') !== null")
        page.js("window.song = document.querySelector('" + a + "')")
        press_remove(page, a)
        assert page.wait("window.song.querySelector('.progress')?.textContent === 'Removed'", timeout=20)
        card = cards.open_card(page, b)
        after = page.js(f"document.querySelector('{card}').querySelector('button.similar') !== null")
    assert liked == ["Song A"] and after is False, (liked, after)


def test_the_page_users_get_counts_five_seconds_then_asks_every_second_and_a_half(serve, cfg, conn, tmp_path):
    # Its own timers, which the tests on real time shorten (QUICK), on Chromium's virtual clock: Remove counts its
    # five seconds a second at a time, sends the removal once they are over, then asks how it goes every 1.5 s.
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Oasis", "Wonderwall")
    script = "(() => {\n" + WATCH + """
const sent = [];
const ticks = [];
const real = window.fetch;
window.fetch = (url, init) => {
  sent.push([performance.now() - tapped, String(url), String((init && init.body) || "")]);
  document.body.setAttribute("data-sent", JSON.stringify(sent));
  return real(url, init);
};
new MutationObserver(() => {
  const left = lineOf("Creep") ? lineOf("Creep").querySelector(".progress .left") : null;
  if (!left || (ticks.length && ticks[ticks.length - 1][1] === left.textContent)) return;
  ticks.push([performance.now() - tapped, left.textContent]);
  document.body.setAttribute("data-ticks", JSON.stringify(ticks));
}).observe(document.body, { subtree: true, childList: true, characterData: true });
const tapped = performance.now();
openCardOf(lineOf("Creep")).querySelector("form.remove button").click();
})();
"""
    url = serve(FakeCaracole(cfg), script)

    dom = dump_dom(url, tmp_path)

    assert '"timers"' not in dom  # the page's own
    ticks = attribute(dom, "data-ticks")
    assert [left for _, left in ticks] == ["5", "4", "3", "2", "1"], ticks
    assert all(abs(at - 1000 * n) < 50 for n, (at, _) in enumerate(ticks)), ticks
    sent = attribute(dom, "data-sent")
    removals = [(at, body) for at, where, body in sent if where == "/remove"]
    assert [round(at / 1000) for at, _ in removals] == [0, 5] and "confirm=1" in removals[1][1], removals
    assert abs(removals[1][0] - 5000) < 50, removals
    polls = [at for at, where, _ in sent if where.startswith("jobs.json")]
    assert len(polls) >= 2 and all(abs(b - a - 1500) < 50 for a, b in zip(polls, polls[1:])), polls
    assert polls[0] - removals[1][0] < 1600, (removals, polls)
    assert "Removed" in attribute(dom, "data-seen")


def test_a_song_asked_for_on_the_page_then_removed_there_is_drawn_as_gone(serve, cfg, conn, tmp_path):
    # A song new to the page (its line under "Just requested", library.js's ``arrived``) removed from that line is
    # drawn as one the page was loaded with is: nothing left to open, fetch or pick, counted no more, then gone.
    add_song(conn, "Band", "Song")
    runner = FakeCaracole(cfg)
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    line = "document.querySelector('#requested article')"
    stats = "document.getElementById('lib-foot').textContent"
    with browser.Browser(tmp_path / "chrome", width=1280, height=800) as page:
        page.open(url)
        before = page.js(stats)
        page.js("""(() => { const form = document.querySelector("form.request-form");
          form.elements.namedItem("artist").value = "Muse"; form.elements.namedItem("title").value = "Uprising";
          form.requestSubmit(); })()""")
        assert page.wait(f"({line}.querySelector('.progress') || {{}}).textContent === 'Ready'", timeout=20)
        page.click(cards.name_of("#requested article"))
        card = cards.open_card(page, "#requested article")
        page.click(f"{card} form.remove button")
        assert page.wait(f"({line}.querySelector('.progress') || {{}}).textContent === 'Removed'", timeout=20)
        left = page.js(f"{line}.querySelectorAll('a, button, form').length")
        gone = page.js(f"{line}.classList.contains('gone')")
        after = page.js(stats)
        assert page.wait(f"{line} === null", timeout=10)  # then it leaves "Just requested"
    assert find_song(conn, override_key("Muse - Uprising")) is None
    assert left == 0 and gone
    assert after == before
