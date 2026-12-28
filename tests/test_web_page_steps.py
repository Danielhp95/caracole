"""A lookup's steps on the library page caracole serve serves, in a real browser: a segmented bar on the song's line.

While a song is looked up (Fetch now, a search result's Get it), once its request has run a second (none before it,
outcome.py's ``BAR_AFTER``, so a quick one draws none), its request line is a bar of its steps (outcome.py's, as
/jobs.json gives them), a segment a step: those done in the accent, the one that runs at half, pulsing (steady where
motion is unwelcome), those to come grey, a skipped one an outline, a failed one red, taller, with its "!"; then the
step in hand, the site it names in full and its place among them all, "Sheet · Ultimate Guitar · 3 of 7", which is
what a screen reader hears, in one row on a laptop and a phone alike, the segments square at their ends.
Ended Ready, the bar folds away and the line is the song's own, which opens its sheet; ended otherwise, the line says
how, and the bar stays under it, frozen, to show which step stopped, each in its place, with the step that failed and
its place ("Sheet · LaCuerda · 3 of 7"). The song's card, open, lists the steps in the bar's place, one a line: each
one's mark (done and plain ✓, the one that runs ◐, those to come ○, a failed one !, a skipped one –), its name, its
site and what it found; once the request is over, the skipped ones fold into one last line, "Skipped: PDF,
Songbooks". A real ``caracole serve`` answers on a socket with the page's timers quick (``WebApp(timers=...)``), and
its queue runs ``Staged``: ``caracole get --progress``'s lines, said a stage at a time, stopping where the test says
until it lets it go on.
"""
from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta

import pytest
from helpers import cards
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.looks import look, soft

from caracole import db
from caracole.get import MATCH_NOT_FOUND, NOT_IN_INDEX, PROGRESS_PREFIX, SHEET_FROM
from caracole.library import keep_file, song_dir
from caracole.overrides import override_key
from caracole.songs import find_song, update_song
from caracole.versions import upsert_version
from caracole.web import outcome
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here drives the page in Chromium

QUICK = {"poll": 100, "undo": 500}  # the page asks how its requests go every 100 ms (test_web_page.py's)
HOLD = object()  # in a script: stop here until the test lets it go on (``Staged.go``)


def stage(name: str, state: str, detail: str = "") -> dict:
    return {"stage": name, "state": state, "detail": detail}


def kept_from(provider: str):
    """A script's step: the song's sheet kept, as a fetch from ``provider`` keeps one (its version, its text, its
    PDF), and the song found."""

    def keep(conn, cfg, song):
        vid = upsert_version(conn, provider=provider, tab_id="1", song_id=song.id, slot="sheet", kind="chords",
                             rating=4.5, votes=12, version=1, label=None, url="https://example.com/1", raw={},
                             now="x")
        keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet.txt", data=b"Words\n", rank=1)
        (song_dir(cfg.library_dir, song) / "sheet.pdf").write_bytes(b"%PDF-1.4")
        update_song(conn, song.id, status="found", ug_dirty=False)

    return keep


def not_matched(conn, cfg, song):
    """A script's step: the offline index lacks the song."""
    update_song(conn, song.id, match_decision="not_found")


AFTER_THE_SHEET = [stage("lyrics", "done", "found"), stage("ug", "running"), stage("ug", "done", "sheet 1"),
                   stage("lacuerda", "running"), stage("lacuerda", "skipped", "not a song for LaCuerda: not Spanish, "
                                                                            "a complete sheet already, or asked this "
                                                                            "month"),
                   stage("gtptabs", "running"), stage("gtptabs", "skipped", "no file wanted, or gtptabs.com's index "
                                                                            "doesn't know the artist"),
                   stage("pages", "running"), stage("pages", "done", "_todo.md and index.html rewritten"),
                   stage("songbooks", "running"), stage("songbooks", "skipped", "in no songbook")]
# A song Ultimate Guitar has: its sheet from there; the test holds it while the sheet is asked for, then while the
# lyrics are.
FROM_UG = [stage("song", "running"), stage("song", "done", "in the library"), stage("match", "running"),
           stage("match", "done", "matched to it"), stage("sheet", "running"),
           stage("sheet", "running", SHEET_FROM["ug"]), HOLD, kept_from("ug"),
           stage("sheet", "done", "tab 1 from Ultimate Guitar"), stage("pdf", "running"), stage("pdf", "done", "made"),
           stage("lyrics", "running"), HOLD, *AFTER_THE_SHEET]
# A song Ultimate Guitar's index lacks, whose sheet LaCuerda fails to give: held while LaCuerda is asked.
LACUERDA_FAILS = "LaCuerda failed (lacuerda: 503: https://acordes.lacuerda.net/x: HTTP 503); the nightly run tries again"
NOT_ON_UG = [stage("song", "running"), stage("song", "done", "in the library"), stage("match", "running"),
             not_matched, stage("match", "done", MATCH_NOT_FOUND), stage("sheet", "running"),
             stage("sheet", "running", SHEET_FROM["lacuerda"]), HOLD, stage("sheet", "failed", LACUERDA_FAILS),
             stage("pdf", "running"), stage("pdf", "skipped", "no sheet yet"), stage("lyrics", "running"),
             stage("lyrics", "done", "found"), stage("ug", "running"), stage("ug", "skipped", NOT_IN_INDEX),
             stage("lacuerda", "running"), stage("lacuerda", "failed", "asked already, for the sheet: " + LACUERDA_FAILS),
             stage("gtptabs", "running"), stage("gtptabs", "skipped", "no file wanted"), stage("pages", "running"),
             stage("pages", "done", ""), stage("songbooks", "running"), stage("songbooks", "skipped", "no songbook")]


class Staged:
    """``caracole get --progress``, said a stage at a time from ``script``: an event is printed as the command prints
    it, a function is what the command does to the library then (``f(conn, cfg, song)``), and ``HOLD`` stops it until
    the test lets it go on (``go``). The song is the one its names find, added from wanted.txt first, as the lookup's
    song stage adds one the server wrote there."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.script: list = []
        self.gate = threading.Semaphore(0)

    def __call__(self, args, emit):
        from caracole.wanted import sync_wanted

        conn = db.connect(self.cfg.db_path)
        try:
            sync_wanted(conn, self.cfg.wanted_file, datetime.now(UTC))
            song = find_song(conn, override_key(f"{args[-2]} - {args[-1]}"))
            for step in self.script:
                if step is HOLD:
                    if not self.gate.acquire(timeout=30):
                        return 1
                elif callable(step):
                    step(conn, self.cfg, song)
                else:
                    emit(PROGRESS_PREFIX + json.dumps(step))
            return 0
        finally:
            conn.close()

    def go(self) -> None:
        self.gate.release()


@pytest.fixture
def live(cfg):
    """The library page on a socket, its timers quick; its queue runs ``Staged`` (``runner.script``, set by the
    test before the page asks)."""
    runner = Staged(cfg)
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers=QUICK, searches_lacuerda=False)
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # stops within 10 ms
    yield f"http://127.0.0.1:{server.server_address[1]}/", runner
    for _ in range(4):  # a test that stopped halfway leaves no lookup waiting
        runner.go()
    server.shutdown()
    server.server_close()
    queue.stop()


def driven(tmp_path, width: int) -> Browser:
    try:
        return Browser(tmp_path / f"chrome-{width}", width=width, height=900 if width > 500 else 844,
                       mobile=width < 500)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")


def bar_of(item: str) -> str:
    """The expression for the segments of ``item``'s bar (its running one, else its frozen one): each one's state."""
    segs = f"{item} .progress.barred .step-segs > i, {item} .steps > .step-bar .step-segs > i"
    return f"[...document.querySelectorAll({json.dumps(segs)})].map((s) => s.className.replace('seg ', ''))"


def words_of(item: str) -> str:
    """The expression for the words beside ``item``'s bar: [the step and its site, the count]."""
    bar = json.dumps(f"{item} .progress.barred, {item} .step-bar")
    return (f"(() => {{ const b = document.querySelector({bar}); "
            "const t = (s) => (b && b.querySelector(s) || {}).textContent || ''; "
            "return [t('.step-at'), t('.step-count')]; })()")


def shown(item: str, part: str) -> str:
    """The expression for whether ``item``'s ``part`` (a selector under it) is drawn: there, and displayed."""
    return (f"(() => {{ const e = document.querySelector({json.dumps(item + ' ' + part)}); "
            "return !!e && getComputedStyle(e).display !== 'none'; })()")


def wait_for(page: Browser, expression: str, expected, timeout: float = 15.0) -> None:
    """Wait until ``expression`` is ``expected``, as JSON says them."""
    shown = json.dumps(expected, separators=(",", ":"), ensure_ascii=False)  # as JSON.stringify writes it
    assert page.wait(f"JSON.stringify({expression}) === {json.dumps(shown)}", timeout=timeout), page.js(expression)


def creep(cfg):
    """Creep, a song Ultimate Guitar's index matched."""
    conn = db.connect(cfg.db_path)
    try:
        song = add_song(conn, "Radiohead", "Creep")
        update_song(conn, song.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep")
        return song
    finally:
        conn.close()


def line_of(song) -> str:
    return f'#list article.line[data-id="{song.id}"]'


def test_a_queued_request_says_its_place_with_cancel_beside_it(cfg, live, tmp_path):
    base, runner = live
    runner.script = FROM_UG
    creep_line = line_of(creep(cfg))
    conn = db.connect(cfg.db_path)
    try:
        wonder = add_song(conn, "Oasis", "Wonderwall")
    finally:
        conn.close()
    wonderwall = line_of(wonder)
    with driven(tmp_path, 1280) as page:
        page.open(base)
        page.click(cards.name_of(creep_line))
        page.click(f"{creep_line} .line-action form.fetch button")
        wait_for(page, bar_of(creep_line), ["done", "done", "running", "waiting", "waiting", "waiting", "waiting"])
        page.click(cards.name_of(wonderwall))
        page.click(f"{wonderwall} .line-action form.fetch button")
        # Behind Creep's lookup, held at its sheet: its place, and Cancel beside it.
        wait_for(page, f"document.querySelector('{wonderwall} .progress').textContent",
                 "Queued · 1 request ahead·Cancel")
        button = f"{wonderwall} .progress button.cancel"
        assert page.js(f"document.querySelector('{button}').getAttribute('aria-label')") == "Cancel Oasis - Wonderwall"
        assert page.js(look(button)) == soft("close")
        page.click(button)
        wait_for(page, f"document.querySelector('{wonderwall} .progress').textContent", "Cancelled")
        assert page.wait(f"!!document.querySelector('{wonderwall} form.fetch button')")  # its Fetch is back
        assert page.js(bar_of(creep_line))[2] == "running"  # the one that runs is never stopped
        runner.go()
        runner.go()


def _queued_behind_creep(cfg, runner, page, base):
    """Creep looked up and held; Wonderwall's Fetch queued behind it. Returns Wonderwall's line selector."""
    runner.script = FROM_UG
    creep_line = line_of(creep(cfg))
    conn = db.connect(cfg.db_path)
    try:
        wonder = add_song(conn, "Oasis", "Wonderwall")
    finally:
        conn.close()
    wonderwall = line_of(wonder)
    page.open(base)
    page.click(cards.name_of(creep_line))
    page.click(f"{creep_line} .line-action form.fetch button")
    wait_for(page, bar_of(creep_line), ["done", "done", "running", "waiting", "waiting", "waiting", "waiting"])
    page.click(cards.name_of(wonderwall))
    page.click(f"{wonderwall} .line-action form.fetch button")
    wait_for(page, f"document.querySelector('{wonderwall} .progress').textContent",
             "Queued · 1 request ahead·Cancel")
    return wonderwall


@pytest.mark.parametrize("refusal", ["409", "none"])
def test_a_cancel_the_server_refuses_or_never_answers_says_so_and_leaves_no_dead_button(cfg, live, tmp_path, refusal):
    base, runner = live
    with driven(tmp_path, 1280) as page:
        wonderwall = _queued_behind_creep(cfg, runner, page, base)
        answer = ("Promise.resolve(new Response(JSON.stringify({error: 'Already over: nothing to cancel.'}), "
                  "{status: 409}))" if refusal == "409" else "Promise.reject(new TypeError('offline'))")
        page.js("(() => { const real = window.fetch; window.fetch = (u, o) => String(u).includes('/jobs/cancel') ? "
                f"{answer} : real(u, o); return true; }})()")
        # The poll draws the queued line again within 100 ms: watch every text the line takes.
        page.js("(() => { window.texts = []; const p = document.querySelector("
                f"'{wonderwall} .progress'); new MutationObserver(() => window.texts.push(p.textContent))"
                ".observe(p, {subtree: true, childList: true, characterData: true}); return true; })()")
        page.click(f"{wonderwall} .progress button.cancel")
        said = ("Already over: nothing to cancel." if refusal == "409"
                else "No answer from caracole serve. Is it running?")
        assert page.wait(f"window.texts.includes({json.dumps(said)})"), page.js("window.texts")
        # The next view of the job draws its queued line again, with a Cancel that works.
        wait_for(page, f"document.querySelector('{wonderwall} .progress').textContent",
                 "Queued · 1 request ahead·Cancel")
        assert page.js(f"document.querySelector('{wonderwall} .progress button.cancel').disabled") is False
        # While it said so, no button was left on the line (a dead, disabled one).
        assert all("Cancel" not in t for t in page.js("window.texts") if t == said)
        runner.go()
        runner.go()


SEEN = ("new MutationObserver(() => { if (document.querySelector('#list .step-segs, #list .steps')) "
        "window.barSeen = true; }).observe(document.getElementById('list'), {subtree: true, childList: true})")
TIMED = ("window.clicked = 0; window.barAt = 0; document.addEventListener('click', () => { "
         "if (!window.clicked) window.clicked = performance.now(); }, true); new MutationObserver(() => { "
         "if (!window.barAt && document.querySelector('#list .step-segs')) window.barAt = performance.now(); })"
         ".observe(document.getElementById('list'), {subtree: true, childList: true})")


def test_the_bar_comes_after_a_second_and_a_quick_request_draws_none(cfg, live, tmp_path, monkeypatch):
    base, runner = live
    conn = db.connect(cfg.db_path)
    quick = add_song(conn, "Estopa", "Tu Calorro")
    conn.close()
    held = creep(cfg)
    # Quick, with no hold: over within its first second (the server, in this process, waits half a minute for it, so
    # that a busy machine is no slower than that), its line drew no bar, nor any step.
    runner.script = [s for s in NOT_ON_UG if s is not HOLD]
    monkeypatch.setattr(outcome, "BAR_AFTER", timedelta(seconds=30))
    with driven(tmp_path, 1280) as page:
        page.open(base)
        page.js(SEEN)
        page.click(f"{line_of(quick)} form.fetch button")
        wait_for(page, f"document.querySelector('{line_of(quick)} .progress').textContent",
                 "Not on the sites·To-do page")
        assert page.js("window.barSeen") is not True
        # Held: the bar a second or more after Fetch, never before.
        monkeypatch.setattr(outcome, "BAR_AFTER", timedelta(seconds=1))
        runner.script = FROM_UG
        page.js(TIMED)
        page.click(f"{line_of(held)} form.fetch button")
        assert page.wait("window.barAt > 0", timeout=15)
        assert page.js("window.barAt - window.clicked") >= 950, page.js("[window.clicked, window.barAt]")
