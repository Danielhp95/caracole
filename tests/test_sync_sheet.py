"""The sync's one flow (library_assets/sync.js, sync-words.js, sync-sheet.html, sync-panel.html), in Chromium, on the
page caracole serve serves (``WebControls.sync`` "tab": the Sync tab, the last, and the sheet) and on the phone's
(``"sheet"``: the sheet alone), against a fake of the sync's routes (``FakeSync``), which answers the shapes both
servers answer (docs/superpowers/plans/2026-11-03-sync-redesign.md §3.4): GET /api/sync, POST
/sync/compare, GET /api/sync/unit, POST /sync/apply, GET /api/sync/sizes, POST /sync/export, GET /api/sync/export,
POST /sync/import/open, POST /sync/import/part and POST /sync/import/compare, and /jobs.json tells the sync's view a
stage at a time, as the page follows any request.

A conflict stops it, card by card, each
side's version told apart, with no Skip; Cancel queues nothing; Sync posts the parts and the conflicts' choices in one
field; a refusal says the server's words and compares again; the sync is followed to its end (and one on its way as
the page loads); what it counts to take is what it took; export offers the parts with their sizes and
downloads the file; import sends a file in parts, then syncs with it, with no arrow out; a sync whose give or indexes
failed is never "synced". test_web_sync.py checks the fake's answers are shaped as the real routes answer."""

from __future__ import annotations

import copy
import dataclasses
import json
import re
import threading
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from helpers.browser import Browser, in_chromium

from caracole.web.app import WebApp, json_response
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from test_web_page import with_script

QUICK = {"poll": 100, "undo": 500, "idle": 300}  # the page's timers, for a test on real time
JOB = 41  # the sync's request
ADDRESS = "http://10.0.0.7:8737"
# A day of November 2026 as the pages say it (rows.js caracoleDay, in Madrid's zone here): "3 Nov", its year when the
# clock's isn't 2026.
Y = "" if date.today().year == 2026 else " 2026"
MIB = 1024 * 1024

STATE = {"server": "a1b2c3d4e5f60718", "name": "Laptop", "device": "computer", "address": ADDRESS,
         "peers": [{"address": ADDRESS, "server": "0f1e2d3c4b5a6978", "name": "Studio",
                    "synced_at": "2026-11-02T21:04:00Z"},
                   {"address": "http://192.168.1.20:8737", "server": "9a8b7c6d5e4f3021", "name": "Desk",
                    "synced_at": "2026-10-30T08:00:00Z"}],
         "songs": 111, "songbooks": 2}
PHONE_STATE = dict(STATE, name="Phone", device="phone",
                   peers=[dict(STATE["peers"][0], name="horde_logbook")])


def difference(unit: str, label: str, proposal: str, why: str, change: tuple, *, names=None, listed=()) -> dict:
    """A difference as POST /sync/compare answers it: its digests made up, its names, each side's change, its part
    and the songbooks that list it."""
    kind = unit.split("/")[0]
    part = {"songbook": "songbooks"}.get(kind, "library")
    here = None if change[0] == "gone" or (change[0] is None and change[1] == "new") else "a1" * 32
    there = None if change[1] == "gone" or (change[1] is None and change[0] == "new") else "b2" * 32
    return {"id": unit, "label": label, "kind": kind, "proposal": proposal, "why": why, "here": here, "there": there,
            "names": names, "change": list(change), "part": part, "with": list(listed)}


def song(unit: str, artist: str, title: str, proposal: str, change: tuple, **more) -> dict:
    why = {"mine": "changed here since the last sync", "theirs": "changed there since the last sync",
           "conflict": "both libraries changed it since the last sync"}[proposal]
    return difference(unit, f"{artist} - {title}", proposal, why, change, names={"artist": artist, "title": title},
                      **more)


DIFFERENCES = [
    song("song/the beatles/let it be", "The Beatles", "Let It Be", "theirs", (None, "new")),
    song("song/pomme/mononoke", "Pomme", "Mononoke", "theirs", (None, "changed")),
    song("song/traditional/barbara allen", "Traditional", "Barbara Allen", "mine", ("new", None)),
    song("song/eagles/hotel california", "Eagles", "Hotel California", "conflict", ("changed", "changed"),
         listed=["songbook/campfire"]),
    song("song/oasis/wonderwall", "Oasis", "Wonderwall", "conflict", ("changed", "changed")),
    song("song/radiohead/creep", "Radiohead", "Creep", "theirs", (None, "changed"), listed=["songbook/campfire"]),
    difference("songbook/campfire", "songbook Campfire", "theirs", "changed there since the last sync",
               (None, "changed")),
    difference("songbook/wedding set", "songbook Wedding set", "theirs", "new there since the last sync",
               (None, "new")),
    difference("alias/soda-stereo", "alias of soda-stereo", "mine", "changed here since the last sync",
               ("changed", None)),
]
INDEXES = [{"site": "ug", "title": "Ultimate Guitar", "here": "2026-10-30T03:00:00Z", "there": "2026-11-03T03:00:00Z",
            "newer": "there"},
           {"site": "lacuerda", "title": "LaCuerda", "here": "2026-10-29T03:00:00Z", "there": "2026-11-02T03:00:00Z",
            "newer": "there"}]
CAMPFIRE_HERE = {"name": "Campfire", "songs": [["Eagles - Hotel California", {}], ["Radiohead - Creep", {"key": "G"}]]}
CAMPFIRE_THERE = {"name": "Campfire", "songs": [["Eagles - Hotel California", {}], ["Radiohead - Creep", {"key": "G"}],
                                                ["Pomme - Mononoke", {}], ["Oasis - Wonderwall", {}],
                                                ["The Beatles - Let It Be", {}]]}
WEDDING = {"name": "Wedding set", "songs": [[f"Artist {n} - Song {n}", {}] for n in range(12)]}
COMPARISON = {"comparison": "5a1c0ffee0ddba11",
              "peer": {"address": ADDRESS, "server": "0f1e2d3c4b5a6978", "caracole": "0.1.0", "name": "Studio",
                       "kind": "server", "made": None},
              "synced_before": "2026-11-02T21:04:00Z", "holds": ["library", "songbooks", "indexes"],
              "differences": DIFFERENCES,
              "songbooks": {"songbook/campfire": {"here": CAMPFIRE_HERE, "there": CAMPFIRE_THERE},
                            "songbook/wedding set": {"here": None, "there": WEDDING}},
              "indexes": INDEXES, "indexes_skipped": None}


def song_doc(artist: str, title: str, *, version: str | None = None, pick=("ug", "1234567"), more=(),
             lyrics="found", status="found", album=None) -> dict:
    """A song unit's document, as GET /api/sync/unit answers it (peer_sync.song_document): its sheet the version of
    the lowest pick rank, ``more`` versions after it."""
    versions = [{"provider": pick[0], "tab_id": pick[1], "slot": "chords", "kind": "chords", "rating": 4.8,
                 "votes": 120, "version": 1, "label": "", "coverage": 0.9, "url": "", "raw": None,
                 "fetched_at": "2026-11-01T10:00:00Z", "pick_rank": 1, "gone": 0,
                 "files": [{"name": "sheet.txt", "sha256": "c3" * 32, "kept_rank": 1}]}]
    for n, (provider, tab) in enumerate(more, start=2):
        versions.append(dict(versions[0], provider=provider, tab_id=tab, pick_rank=n, files=[]))
    return {"key": f"{artist.lower()}/{title.lower()}",
            "names": {"artist": artist, "artists": [artist], "title": title, "album": album, "duration_ms": None,
                      "variant": None},
            "song": {"status": status, "review": 0, "lyrics_status": lyrics},
            "versions": versions, "kv": {}, "overrides": {} if version is None else {"version": version}}


UNITS = {
    "song/eagles/hotel california": {"here": song_doc("Eagles", "Hotel California", version="key=Am&capo=2"),
                                     "there": song_doc("Eagles", "Hotel California", pick=("ug", "7654321"))},
    "song/oasis/wonderwall": {"here": song_doc("Oasis", "Wonderwall", lyrics="missing"),
                              "there": song_doc("Oasis", "Wonderwall", lyrics="found")},
}


def sync_view(state: str, stages: dict[str, tuple[str, str]], units=(), report=None, *, name="Studio",
              address=ADDRESS) -> dict:
    """The sync's job as /jobs.json gives it, jobs_routes.view's (§5.3's view) of a job of caracole serve's queue in
    ``state``, its stages as ``stages`` says (waiting else), its units as its command said them, and its report
    (§3.5) once over."""
    from caracole.web.jobs_routes import view

    from test_web_sync import peer_job

    job = peer_job("sync", state, stages, units=units, job_id=JOB, name=name, address=address)
    seen = view(job, [job], None, None)
    if report is not None and seen.get("outcome") is not None:
        seen["outcome"] = dict(seen["outcome"], report=report)
    return seen


REPORT = {"with": {"name": "Studio", "kind": "server", "address": ADDRESS}, "at": "2026-11-03T18:42:00Z",
          "parts": ["library", "songbooks", "indexes"],
          "indexes": [{"site": "ug", "title": "Ultimate Guitar", "direction": "taken", "before": 1503236,
                       "after": 1515576, "new": 12340, "checked": 117701, "read": "2026-11-03T03:00:00Z"},
                      {"site": "lacuerda", "title": "LaCuerda", "direction": "taken", "before": 23105,
                       "after": 22895, "new": -210, "checked": 22895, "read": "2026-11-02T03:00:00Z"}]}
TAKEN_GIVEN = [("song/the beatles/let it be", "taken", ""), ("song/pomme/mononoke", "taken", ""),
               ("song/radiohead/creep", "taken", ""), ("song/eagles/hotel california", "given", ""),
               ("song/oasis/wonderwall", "taken", ""), ("songbook/campfire", "taken", ""),
               ("songbook/wedding set", "taken", ""), ("song/traditional/barbara allen", "given", ""),
               ("alias/soda-stereo", "given", "")]
VIEWS = [
    sync_view("queued", {}),
    sync_view("running", {"compare": ("done", "9 differences"), "take": ("running", "6 changes")}),
    sync_view("running", {"compare": ("done", "9 differences"), "take": ("done", "took 6"),
                          "give": ("running", "3 changes")}),
    sync_view("done", {"compare": ("done", "9 differences"), "take": ("done", "took 6"), "give": ("done", "gave 3"),
                       "agree": ("done", "312 units the two agree on"), "index": ("done", "2 indexes")},
              TAKEN_GIVEN, REPORT),
]
# The phone's: the computer it syncs with, by its library's name.
PHONE_REPORT = dict(REPORT, **{"with": {"name": "Studio", "kind": "computer", "address": ADDRESS}})
PHONE_VIEWS = VIEWS[:-1] + [dict(VIEWS[-1], outcome=dict(VIEWS[-1]["outcome"], report=PHONE_REPORT))]
SIZES = {"name": "Laptop", "songs": 111, "songbooks": 2, "made": "2026-11-03T18:42:00Z", "library": 34_000_000,
         "indexes": 207_000_000, "tabs": 1515576}
EXPORTED = {"export": "0123456789abcdef", "name": "Laptop-03-11-26.caracole", "size": 34_200_000}
FILE_COMPARISON = dict(COMPARISON, comparison="f11ec0ffee0ddba1",
                       peer={"address": None, "server": "1234abcd5678ef90", "caracole": "0.1.0", "name": "Phone",
                             "kind": "file", "made": "2026-11-03T20:10:00Z"},
                       holds=["library", "songbooks"], indexes=[],
                       differences=[d for d in DIFFERENCES if d["proposal"] != "mine"])
FILE_REPORT = {"with": {"name": "Phone", "kind": "file", "address": None}, "at": "2026-11-03T20:14:00Z",
               "parts": ["library", "songbooks"], "indexes": []}


class FakeSync:
    """The sync's routes, faked in front of a real WebApp (§3.4's shapes): ``state`` for GET /api/sync, ``comparison``
    for POST /sync/compare, ``units`` for GET /api/sync/unit, a job of ``views``
    for POST /sync/apply, whose view /jobs.json gives is ``views[at]`` (``auto``: the next one at each ask); and the
    export's and the import's (``sizes``, ``exported``, ``file_comparison``), one import open at a time, as caracole
    serve stages them (409 for another until it is dropped, or refused at its comparison, which deletes it).
    ``refuse[path]`` holds refusals (status, words), each answered once in its turn; ``hold_on(path)`` holds the next
    answer to a post there until the event it gives is set. It records what the page asked (``asked``: each GET's
    path and query) and posted (``posts``: each form's fields, each JSON document, each part's place and size)."""

    def __init__(self, *, state=None, comparison=None, views=None):
        self.state = copy.deepcopy(state or STATE)
        self.comparison = copy.deepcopy(comparison or COMPARISON)
        self.units = copy.deepcopy(UNITS)
        self.views = list(views or VIEWS)
        self.sizes = dict(SIZES)
        self.exported = dict(EXPORTED)
        self.file_comparison = copy.deepcopy(FILE_COMPARISON)
        self.at = 0
        self.auto = False
        self.refuse: dict[str, list[tuple[int, str]]] = {}
        self.asked: list[str] = []
        self.posts: list[tuple[str, object]] = []
        self.received = bytearray()
        self.size = 0
        self.opened: str | None = None  # the import open now
        self.imports = 0
        self.held: dict[str, threading.Event] = {}
        self.lock = threading.Lock()

    def hold_on(self, path: str) -> threading.Event:
        """The next post to ``path`` answered only once the event this gives is set."""
        event = threading.Event()
        with self.lock:
            self.held[path] = event
        return event

    def posted(self, path: str) -> list:
        with self.lock:
            return [body for where, body in self.posts if where == path]

    def awaited(self, path: str, n: int = 1, timeout: float = 10.0) -> list:
        """What the page posted to ``path``, once it has posted ``n`` times there (a view may change before its
        request reaches the server)."""
        import time

        deadline = time.monotonic() + timeout
        while len(self.posted(path)) < n and time.monotonic() < deadline:
            time.sleep(0.02)
        return self.posted(path)

    def gets(self, path: str) -> list[str]:
        with self.lock:
            return [a for a in self.asked if urlsplit(a).path == path]

    def view(self) -> dict:
        with self.lock:
            seen = self.views[min(self.at, len(self.views) - 1)]
            if self.auto:
                self.at += 1
            return seen

    def _refused(self, path: str):
        with self.lock:
            waiting = self.refuse.get(path)
            return waiting.pop(0) if waiting else None

    def wrap(self, app: WebApp) -> None:
        real, limit = app.handle, app.body_limit

        def body_limit(method, target):
            return 8 * MIB if urlsplit(target).path == "/sync/import/part" else limit(method, target)

        def answer(status, body):
            return app.finish(json_response(status, body))

        def handle(request):
            parts = urlsplit(request.target)
            path, query = parts.path, parse_qs(parts.query)
            if request.method == "GET" and (path.startswith("/api/sync") or path == "/jobs.json"
                                            and str(JOB) in query.get("jobs", [""])[0].split(",")):
                with self.lock:
                    self.asked.append(request.target)
                refused = self._refused(path)
                if refused is not None:
                    return answer(refused[0], {"error": refused[1]})
                if path == "/api/sync":
                    return answer(200, self.state)
                if path == "/jobs.json":
                    view = self.view()
                    return answer(200, {"active": int(view["state"] in ("queued", "running")), "jobs": [view]})
                if path == "/api/sync/unit":  # the page's own script's alone: the token in its header
                    if request.headers.get("x-caracole-form-token") != "tok":
                        return answer(403, {"error": "Refused", "reload": True})
                    unit = query.get("id", [""])[0]
                    if unit not in self.units:
                        return answer(404, {"error": "Not compared."})
                    return answer(200, {"id": unit, **self.units[unit]})
                if path == "/api/sync/sizes":
                    return answer(200, self.sizes)
                if path == "/api/sync/export":
                    from caracole.download_names import content_disposition

                    return app.finish(type(json_response(200, {}))(200, b"PK\x03\x04 a .caracole file", [
                        ("Content-Type", "application/vnd.caracole+zip"),
                        ("Content-Disposition", content_disposition(self.exported["name"]))]))
                return answer(404, {"error": "No such route."})
            if request.method == "POST" and path.startswith("/sync/"):
                kind = request.headers.get("content-type", "").split(";")[0]
                if kind == "application/x-www-form-urlencoded":
                    body: object = parse_qs(request.body.decode("utf-8"), keep_blank_values=True)
                    token = body.get("csrf", [""])[0]
                elif kind == "application/json":
                    body = json.loads(request.body)
                    token = request.headers.get("x-caracole-form-token", "")
                else:
                    body = {"at": int(query.get("at", ["-1"])[0]), "size": len(request.body),
                            "import": query.get("import", [""])[0]}
                    token = request.headers.get("x-caracole-form-token", "")
                with self.lock:
                    self.posts.append((path, body))
                    held = self.held.pop(path, None)
                if held is not None:
                    held.wait(20)
                if token != "tok":
                    return answer(403, {"error": "Refused", "reload": True})
                refused = self._refused(path)
                if refused is not None:
                    if path == "/sync/import/compare":  # a file refused is deleted: another may be opened
                        with self.lock:
                            self.opened = None
                    return answer(refused[0], {"error": refused[1]})
                if path == "/sync/compare":
                    return answer(200, self.comparison)
                if path == "/sync/import/compare":
                    return answer(200, self.file_comparison)
                if path == "/sync/apply":
                    return answer(200, {"job": self.views[0]})
                if path == "/sync/export":
                    return answer(200, self.exported)
                if path == "/sync/import/open":
                    with self.lock:
                        if self.opened is not None:
                            return answer(409, {"error": "A file is being sent here already: try again once it is "
                                                         "taken, or in an hour."})
                        self.opened = format(0xfedcba9876543210 - self.imports, "016x")
                        self.imports += 1
                        self.size = int(body["size"])
                        self.received = bytearray()
                        opened_ = self.opened
                    return answer(200, {"import": opened_, "part": 8 * MIB})
                if path == "/sync/import/part":
                    with self.lock:
                        if body["import"] != self.opened:
                            return answer(404, {"error": "No such import is open here: choose the file again."})
                        if body["at"] != len(self.received):
                            return answer(400, {"error": "That part isn't the next one."})
                        self.received.extend(request.body)
                        have = len(self.received)
                    return answer(200, {"have": have})
                if path == "/sync/import/drop":
                    with self.lock:
                        if body.get("import") != self.opened:
                            return answer(404, {"error": "No such import is open here: choose the file again."})
                        self.opened = None
                    return answer(200, {"dropped": body["import"]})
                return answer(404, {"error": "No such route."})
            return real(request)

        app.handle = handle
        app.body_limit = body_limit


@pytest.fixture
def served(cfg, monkeypatch):
    """``served(fake, script="", sync="tab", jobs=(), **more)``: caracole serve on a free port, its library page with
    the sync as ``sync`` says (``"tab"``: the computer's; ``"sheet"``: the phone's), ``script`` after its own, the
    sync's routes ``fake``'s, ``jobs`` among the requests the page loads with, ``more`` the page's other controls
    (``in_app``, ``start``: the phone's); returns the page's address."""
    import caracole.library_page as library_page

    started = []
    real = library_page.build_library_page  # each start's page its own, the last start's settings

    def start(fake: FakeSync, script: str = "", *, sync: str = "tab", jobs: tuple[dict, ...] = (), **more) -> str:
        def build(*args, controls=None, **kwargs):
            if controls is not None:
                controls = dataclasses.replace(controls, sync=sync, jobs=tuple(controls.jobs) + tuple(jobs),
                                               badge="Phone" if sync == "sheet" else controls.badge, **more)
            page = real(*args, controls=controls, **kwargs)
            return with_script(page, script) if script else page

        monkeypatch.setattr(library_page, "build_library_page", build)
        queue = JobQueue(lambda args, emit: 0)
        app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers=QUICK, searches_lacuerda=False)
        fake.wrap(app)
        server = make_server(app, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        queue.start()
        started.append((server, queue))
        return f"http://127.0.0.1:{server.server_address[1]}/"

    yield start
    for server, queue in started:
        queue.stop()
        server.shutdown()
        server.server_close()


# --- the tab bar, and which page has what -------------------------------------------------------------------------


def test_the_fake_labels_its_units_as_the_real_state_does(conn):
    import types

    from caracole.overrides import Overrides
    from caracole.peer_sync import library_state

    overrides = Overrides(alias={"soda-stereo": ["soda_stereo"]})
    books = [types.SimpleNamespace(name=n, songs=[]) for n in ("Campfire", "Wedding set")]
    real = {u.id: u.label for u in library_state(conn, overrides, books).values()}
    for d in DIFFERENCES:
        if not d["id"].startswith("song/"):
            assert d["label"] == real[d["id"]], d["id"]


def test_the_sheet_asks_nothing_of_another_site():
    # Never markup from a text: test_page_scripts.py's scan, of every page script.
    from caracole.library_assets import HERE

    for name in ("sync.js", "sync-words.js"):
        path = HERE / name
        if not path.exists():
            continue
        script = path.read_text(encoding="utf-8")
        # Every request it makes is to the server that served it, by a path of its own: a literal relative path,
        # or the one its helpers pass on.
        for call in re.findall(r"fetch\(\s*([^,)]*)", script):
            assert call.strip() == "path" or re.fullmatch(r'"[a-z][a-z/.]*(\?[a-z=]*)?"( \+ .*)?', call.strip()), (
                name, call)
        for call in re.findall(r"\b(?:ask|post|send)\(\s*([^,)]*)", script):
            if call.strip().startswith('"'):
                assert re.fullmatch(r'"[a-z][a-z/.]*(\?[a-z=&]*)?"( \+ .*)?', call.strip()), (name, call)


# --- the Sync tab's panels -------------------------------------------------------------------------------------


# --- the flow, driven as the owner drives it --------------------------------------------------------------------

SHEET = "document.getElementById('sync-sheet')"
GO = "document.getElementById('sync-go')"
COMPARED = f"!{GO}.disabled && {GO}.textContent === 'Sync'"  # the comparison drawn: Sync offered
HEAD = "['sync-title', 'sync-sub'].map((id) => document.getElementById(id).textContent)"
PARTS_SAID = """Array.from(document.querySelectorAll('#sync-parts .sync-part')).map((p) => [
  p.querySelector('.sync-part-name').textContent + ' · ' + p.querySelector('.sync-part-said').textContent,
  p.querySelector('input').checked, p.querySelector('input').disabled])"""
WAITS = """Object.fromEntries(Array.from(document.querySelectorAll('#sync-parts .sync-part'), (p) => [
  p.dataset.part, p.querySelector('.sync-part-said').textContent]))"""
# The row of what changed on both, its two lines; null where nothing did in the parts switched on.
BOTH = """(() => { const row = document.getElementById('sync-both');
  return row.hidden ? null : [row.querySelector('.row-name').textContent, row.querySelector('.sync-line').textContent];
})()"""
CARD = """(() => {
  const text = (id) => document.getElementById(id).textContent;
  const lines = (id) => Array.from(document.querySelectorAll('#' + id + ' .sync-lines > *')).map((n) => n.textContent);
  const head = (id) => document.querySelector('#' + id + ' .sync-side-head').textContent;
  const keep = (id) => [text(id), document.getElementById(id).getAttribute('aria-label')];
  return {by: text('sync-card-by'), name: text('sync-card-name'), at: text('sync-card-at'),
          heads: [head('sync-card-here'), head('sync-card-there')],
          here: lines('sync-card-here'), there: lines('sync-card-there'),
          keep: [keep('sync-keep-here'), keep('sync-keep-there')],
          same: document.getElementById('sync-same-row').hidden ? null : text('sync-same-said')};
})()"""
# A sync on its way or over, a row a part: its state (now, done, waiting, failed, or "" for one that came in part),
# what is said of it, how full its bar is ("moving" where no count says) while it runs, and the lists it opens on.
ROWS = """Array.from(document.querySelectorAll('#sync-rows .sync-item')).map((r) => {
  const bar = r.querySelector('.sync-bar'), shown = bar && bar.getClientRects().length > 0;
  const tick = r.querySelector('.sync-ok');
  return {part: r.dataset.part, name: r.querySelector('.row-name').textContent, state: r.dataset.state,
          said: r.querySelector('.sync-line').textContent, tick: tick.getClientRects().length > 0,
          bar: !shown ? null : bar.classList.contains('moving') ? 'moving' : bar.firstElementChild.style.width,
          open: r.tagName === 'DETAILS' ? r.open : null,
          lists: Array.from(r.querySelectorAll('.sync-list')).map((l) => ({
            kind: l.dataset.kind, head: l.querySelector('h3').textContent,
            rows: Array.from(l.querySelectorAll('li')).map((li) => Array.from(li.children).map((c) => c.textContent))}))};
})"""
STATUS = "document.getElementById('sync-status').textContent"


def at_view(page: Browser, view: str, timeout: float = 10.0) -> None:
    assert page.wait(f"{SHEET}.open && {SHEET}.dataset.view === '{view}'", timeout), (
        page.js(f"[{SHEET}.open, {SHEET}.dataset.view, {STATUS}]"))


def rows(page: Browser) -> dict:
    """A sync on its way or over: each part's row (``ROWS``), by its part."""
    return {row["part"]: row for row in page.js(ROWS)}


def lists(row: dict) -> dict:
    """What a part's row opens on: each list's rows, by its kind."""
    return {found["kind"]: found["rows"] for found in row["lists"]}


def at_card(page: Browser) -> None:
    """A conflict's card, its two versions read: nothing on it moves any more under a click."""
    at_view(page, "conflict")
    assert page.wait("document.querySelector('#sync-card-here .sync-lines').dataset.state !== 'reading'")


def opened(tmp_path, url: str, *, width=1280, height=900, mobile=False) -> Browser:
    page = Browser(tmp_path / "chrome", width=width, height=height, mobile=mobile)
    page.send("Emulation.setTimezoneOverride", timezoneId="Europe/Madrid")
    # No sheet sliding up while a test clicks in it: a click lands where its button is.
    page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    page.open(url)
    return page


def tab_drawn(page: Browser) -> None:
    """The Sync tab as GET /api/sync's answer draws it: its address the one it synced with last, and its last-sync
    line, which takes room only once drawn (sync.css ``.sync-last:empty``) and so moves the panels' buttons down.
    A click on one of them waits for it, else it may land where the button was (escape-flake.md)."""
    assert page.wait(f"document.getElementById('sync-address').value === '{ADDRESS}'")
    assert page.wait("document.getElementById('sync-last').textContent.startsWith('Last synced with Studio ')")


@in_chromium
@pytest.mark.parametrize("device", ["computer", "phone"])
def test_a_conflict_stops_it_card_by_card_with_each_sides_lines_and_the_sides_named(served, tmp_path, device):
    fake = FakeSync(state=PHONE_STATE if device == "phone" else STATE)
    url = served(fake, sync="sheet" if device == "phone" else "tab") + "#sheet=sync"
    with opened(tmp_path, url, **({"width": 390, "height": 844, "mobile": True} if device == "phone" else {})) as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        page.click("#sync-go")
        at_card(page)
        assert page.js(HEAD) == ["Which version to keep?", "Both sides changed it"]
        on = ("On this computer", "On Studio") if device == "computer" else ("On the phone", "On the computer")
        assert page.js(CARD) == {
            "by": "Eagles", "name": "Hotel California", "at": "1 of 2", "heads": list(on),
            "here": ["Its own key", "A minor, capo 2", "Its sheet", "UG · tab 1234567"],
            "there": ["Its own key", "as the sheet's", "Its sheet", "UG · tab 7654321"],
            "keep": [["Keep", f"Keep the version {side[0].lower()}{side[1:]}"] for side in on],
            "same": "Same for the other 1"}
        assert fake.gets("/api/sync/unit") == ["/api/sync/unit?comparison=5a1c0ffee0ddba11&id=song%2Feagles%2Fhotel%20"
                                               "california"]
        assert page.js("document.querySelector('#sync-conflict').textContent").count("Skip") == 0  # no Skip
        page.click("#sync-keep-here")
        assert page.wait("document.getElementById('sync-card-at').textContent === '2 of 2'")
        assert page.wait("document.querySelector('#sync-card-here .sync-lines').dataset.state === ''")
        card = page.js(CARD)
        assert (card["by"], card["name"], card["here"], card["there"], card["same"]) == (
            "Oasis", "Wonderwall", ["Its lyrics", "missing"], ["Its lyrics", "found"], None)
        assert fake.posted("/sync/apply") == []  # nothing sent until the last card is answered


OLDER = {"said": "Studio's caracole is older (0.9.0). Update it.", "named": "The computer's caracole is older"}
NEWER = {"said": "This app is older than Studio's caracole (9.0.0). Update the app.",
         "named": "This app is older than the computer's caracole"}


@in_chromium
@pytest.mark.parametrize(("loaded", "now"), [(OLDER, None), (OLDER, NEWER), (None, OLDER)],
                         ids=["updated", "newer than the app", "older"])
def test_the_side_behind_is_the_comparisons_word_not_the_last_syncs(served, tmp_path, loaded, now):
    """The phone's page loads with what its last sync learned of the computer: one updated since was still called older
    at the sheet's top, and by the dot of the tab row's Sync, until the page loaded again."""
    fake = FakeSync(state=PHONE_STATE, comparison=dict(COMPARISON, **({"behind": now} if now else {})))
    url = served(fake, sync="sheet", in_app=True, behind=loaded) + "#sheet=sync"
    with opened(tmp_path, url, width=390, height=844, mobile=True) as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")  # compared
        name = "Sync · " + now["named"] if now else "Sync"
        assert page.js("""(() => { const line = document.getElementById('sync-behind'), dot = document.getElementById('app-sync');
            return [line.hidden ? null : line.textContent, dot.classList.contains('behind'), dot.getAttribute('aria-label'),
                    dot.title]; })()""") == [now["said"] if now else None, bool(now), name, name]


def auto_sheet_doc(raw: dict, *, lyrics="found", lyrics_json=None) -> dict:
    """A song's document whose one sheet is its auto sheet, its version's raw record ``raw``."""
    doc = song_doc("Eagles", "Hotel California", pick=("auto", "42"), lyrics=lyrics)
    doc["versions"][0].update(raw=json.dumps(raw), files=[{"name": "sheet (auto).txt", "sha256": "e5" * 32,
                                                           "kept_rank": 1}])
    doc["song"]["lyrics_json"] = lyrics_json
    return doc


@in_chromium
def test_same_for_the_other_n_settles_every_conflict_left_and_sync_posts_one_field_of_choices(served, tmp_path):
    fake = FakeSync()
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        page.click("#sync-go")
        at_card(page)
        page.click("#sync-same")
        page.click("#sync-keep-here")
        at_view(page, "going")
        [form] = fake.awaited("/sync/apply")
        assert form == {"csrf": ["tok"], "comparison": ["5a1c0ffee0ddba11"], "prefer": [""],
                        "choices": ["here\tsong/eagles/hotel california\nhere\tsong/oasis/wonderwall"],
                        "parts": ["library,songbooks,indexes"]}
        assert len(fake.gets("/api/sync/unit")) == 1  # the one card shown
        assert page.js(HEAD) == ["Syncing with Studio", "You can close this. It goes on."]
        assert page.wait("document.activeElement.id === 'sync-title'")  # what it is doing now, read out


@in_chromium
def test_cancel_on_a_card_queues_nothing(served, tmp_path):
    fake = FakeSync()
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        page.click("#sync-go")
        at_card(page)
        page.click("#sync-keep-there")
        assert page.wait("document.getElementById('sync-card-at').textContent === '2 of 2'")
        page.click("#sync-cancel")
        assert page.wait(f"!{SHEET}.open")
        assert fake.posted("/sync/apply") == []
        assert page.js("document.documentElement.classList.contains('sheet-open')") is False
        # Opened again, it compares afresh and starts at the beginning: Cancel forgot the side chosen on a card too.
        page.js("location.hash = '#sheet=sync'")
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        assert len(fake.posted("/sync/compare")) == 2
        page.click("#sync-go")
        at_card(page)
        assert page.js(CARD)["name"] == "Hotel California" and page.js(CARD)["at"] == "1 of 2"
        page.press("Escape")  # Escape on a card is Cancel too
        assert page.wait(f"!{SHEET}.open")
        assert fake.posted("/sync/apply") == []


@in_chromium
def test_unticked_parts_are_sent_and_their_differences_counted_out(served, tmp_path):
    fake = FakeSync()
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        assert page.js(WAITS) == {"library": "3 to take · 2 to give", "songbooks": "2 to take",
                                  "indexes": f"Newer on Studio · read 3 Nov{Y}"}
        assert page.js(BOTH) == ["2 songs changed on both", "You pick which version to keep"]
        page.click(".sync-part[data-part=library] input")
        page.click(".sync-part[data-part=indexes] input")
        # Songbooks alone: its two songbooks, and the songs they list, which come along with them.
        assert page.js(WAITS)["songbooks"] == "3 to take"
        assert page.js(BOTH) == ["1 song changed on both", "You pick which version to keep"]
        page.click(".sync-part[data-part=songbooks] input")
        assert page.js("document.getElementById('sync-go').disabled") is True  # nothing ticked, nothing to sync
        page.click(".sync-part[data-part=songbooks] input")
        page.click("#sync-go")
        at_card(page)
        assert page.js("document.getElementById('sync-card-at').textContent") == "1 of 1"
        page.click("#sync-keep-there")
        at_view(page, "going")
        [form] = fake.awaited("/sync/apply")
        assert form["parts"] == ["songbooks"] and form["choices"] == ["there\tsong/eagles/hotel california"]


@in_chromium
def test_a_song_a_songbook_lists_comes_along_with_songbooks_but_is_never_removed_by_them(served, tmp_path):
    """peer_sync.in_scope, as POST /sync/apply reads it: with Songbooks alone, a song a songbook lists comes along to
    the side that lacks it, but a removal of it (a side that lacks it, and the sync not to bring it there), given or
    changed on both, is the library's: neither counted, nor carded, nor sent."""
    comparison = copy.deepcopy(COMPARISON)
    by = {d["id"]: d for d in comparison["differences"]}
    # Creep, which Campfire lists, removed here: the sync would remove it there (given). Hotel California, listed
    # too, removed here and changed there: a conflict whose one side is a removal.
    by["song/radiohead/creep"].update(song("song/radiohead/creep", "Radiohead", "Creep", "mine", ("gone", None),
                                           listed=["songbook/campfire"]))
    by["song/eagles/hotel california"].update(song("song/eagles/hotel california", "Eagles", "Hotel California",
                                                   "conflict", ("gone", "changed"), listed=["songbook/campfire"]))
    assert by["song/radiohead/creep"]["here"] is None and by["song/eagles/hotel california"]["here"] is None
    # Wonderwall, newly listed there and here alone: it comes along (here has it, the sync brings it there).
    by["song/oasis/wonderwall"].update(song("song/oasis/wonderwall", "Oasis", "Wonderwall", "mine", ("new", None),
                                            listed=["songbook/campfire"]))
    fake = FakeSync(comparison=comparison)
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        # Every part: both removals counted, the conflict among them.
        assert page.js(WAITS)["library"] == "2 to take · 4 to give" and page.js(WAITS)["songbooks"] == "2 to take"
        assert page.js(BOTH)[0] == "1 song changed on both"
        page.click(".sync-part[data-part=library] input")
        page.click(".sync-part[data-part=indexes] input")
        # Songbooks alone: its two songbooks taken and Wonderwall given; neither removal.
        assert page.js(WAITS)["songbooks"] == "2 to take · 1 to give" and page.js(BOTH) is None
        fake.auto = True
        page.click("#sync-go")
        at_view(page, "done", timeout=15)  # no card: the one conflict is out of these parts
        [form] = fake.awaited("/sync/apply")
        assert form["parts"] == ["songbooks"] and form["choices"] == [""]
        assert fake.gets("/api/sync/unit") == []
        # A row for the one part synced, and nothing in it kept over the other side's.
        assert [r["part"] for r in page.js(ROWS)] == ["songbooks"]
        assert "version kept" not in json.dumps(page.js(ROWS))


@in_chromium
def test_a_refusal_says_the_servers_words_and_compares_again(served, tmp_path):
    from caracole.web import sync_routes

    fake = FakeSync()
    fake.refuse["/sync/apply"] = [(409, sync_routes.STALE)]
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        page.click("#sync-go")
        at_card(page)
        page.click("#sync-same")
        page.click("#sync-keep-there")
        at_view(page, "what")
        assert page.wait(f"{STATUS} === {json.dumps(sync_routes.STALE)} && "
                         "!document.getElementById('sync-go').disabled")
        assert page.js("document.getElementById('sync-status').dataset.tone") == "failed"
        assert len(fake.posted("/sync/compare")) == 2 and len(fake.posted("/sync/apply")) == 1
        # Compared again, the conflicts as they were keep their choices: Sync sends them, no card asked again.
        page.click("#sync-go")
        at_view(page, "going")
        assert fake.awaited("/sync/apply", 2)[1]["choices"] == [
            "there\tsong/eagles/hotel california\nthere\tsong/oasis/wonderwall"]
    # A refusal of the comparison itself: its words, and Compare again.
    fake = FakeSync()
    fake.refuse["/sync/compare"] = [(502, "The caracole at http://10.0.0.7:8737 can't be reached.")]
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait(f"{STATUS} === \"The caracole at http://10.0.0.7:8737 can't be reached.\"")
        assert page.js("document.getElementById('sync-go').textContent") == "Compare again"
        page.click("#sync-go")
        assert page.wait(COMPARED)

# A song removed on one side is two units, the song gone and its removal's record: one change, as a person counts it.

def answered_by_its_song_cases() -> list[dict]:
    """vectors/sync/kept.jsonl's answered_by_its_song records, which peer_sync and the phone's Compare answer."""
    from helpers.corpus import VECTORS

    with open(VECTORS / "sync" / "kept.jsonl", encoding="utf-8") as lines:
        found = [json.loads(line) for line in lines if line.strip()]
    return [r for r in found if r.get("fn") == "answered_by_its_song"]


def unit_difference(d: dict, proposal: str) -> dict:
    """A vector's difference (decide's lists') as POST /sync/compare answers it, its proposal ``proposal``."""
    change = {"theirs": (None, "new"), "mine": ("changed", None), "conflict": ("changed", "gone")}[proposal]
    return difference(d["id"], d["label"], proposal, "", change)


@in_chromium
def test_a_removal_is_counted_with_its_song_and_never_to_take_where_its_song_is_given(served, tmp_path):
    """Each answered_by_its_song case of kept.jsonl, its ``kept`` a proposed give (``decide``'s second list) and its
    ``take`` to take: the panel counts no removal its song's give answers, as the sync takes none, and one taken with
    its song as that one change."""
    cases = answered_by_its_song_cases()
    assert len(cases) >= 12, len(cases)
    fake = FakeSync()
    with opened(tmp_path, served(fake)) as page:
        for case in cases:
            take, kept = case["in"]["take"], case["in"]["kept"]
            fake.comparison = dict(copy.deepcopy(COMPARISON), indexes=[], songbooks={}, differences=[
                *(unit_difference(d, "mine") for d in kept), *(unit_difference(d, "theirs") for d in take)])
            page.js("location.hash = '#sheet=sync'")
            at_view(page, "what")
            assert page.wait(COMPARED)
            ids = {d["id"] for d in [*take, *kept]}
            with_song = {i for i in ids if i.startswith("removed/") and "song/" + i.partition("/")[2] in ids}
            answered = {d["id"] if isinstance(d, dict) else d for d in case["out"]}
            assert answered <= with_song, case["case"]  # what the sync itself leaves out, and those its song brings
            for part, book in (("library", False), ("songbooks", True)):
                there, here = (len([d for d in found if d["id"].startswith("songbook/") == book
                                    and d["id"] not in with_song]) for found in (take, kept))
                said = " · ".join([f"{there} to take"] * bool(there) + [f"{here} to give"] * bool(here))
                assert page.js(WAITS)[part] == (said or "Up to date"), (case["case"], part)
            page.press("Escape")
            assert page.wait(f"!{SHEET}.open")


REMOVED_THERE = [
    song("song/oasis/wonderwall", "Oasis", "Wonderwall", "conflict", ("changed", "gone")),
    difference("removed/oasis/wonderwall", "Oasis - Wonderwall (removed)", "theirs",
               "removed there since the last sync", (None, "new")),
    song("song/eagles/hotel california", "Eagles", "Hotel California", "conflict", ("changed", "changed")),
    song("song/the beatles/let it be", "The Beatles", "Let It Be", "theirs", (None, "new")),
]


@in_chromium
@pytest.mark.parametrize("device", ["computer", "phone"])
def test_what_changed_on_both_can_be_picked_before_sync_and_picked_again(served, tmp_path, device):
    """The amber row opens the cards and comes back to the panel, whose lines count each pick on its side (Wonderwall,
    changed here and removed there: its removal goes with it); picked again, the other way; Sync then goes at once,
    with what was picked, no card asked again."""
    fake = FakeSync(state=PHONE_STATE if device == "phone" else STATE,
                    comparison=dict(copy.deepcopy(COMPARISON), indexes=[], songbooks={}, differences=REMOVED_THERE))
    size = {"width": 390, "height": 844, "mobile": True} if device == "phone" else {}
    with opened(tmp_path, served(fake, sync="sheet" if device == "phone" else "tab") + "#sheet=sync", **size) as page:
        at_view(page, "what")
        assert page.wait(COMPARED)
        assert page.js(WAITS)["library"] == "1 to take"  # Let It Be: the rest is asked
        assert page.js(BOTH) == ["2 songs changed on both", "You pick which version to keep"]
        for side, then in (("here", "1 to take · 2 to give"), ("there", "3 to take")):
            page.click("#sync-both")
            for at in ("1 of 2", "2 of 2"):
                assert page.wait(f"document.getElementById('sync-card-at').textContent === '{at}'")
                at_card(page)
                page.click(f"#sync-keep-{side}")
            at_view(page, "what")
            assert page.js(WAITS)["library"] == then, side
            assert page.js(BOTH) == ["2 songs changed on both", "Picked · pick again"]
        assert fake.posted("/sync/apply") == [] and len(fake.posted("/sync/compare")) == 1  # nothing sent by a pick
        page.click("#sync-go")
        at_view(page, "going")
        [form] = fake.awaited("/sync/apply")
        assert form["choices"] == ["there\tsong/oasis/wonderwall\nthere\tsong/eagles/hotel california"]


@in_chromium
@pytest.mark.parametrize("side", ["here", "there"])
def test_what_the_panel_counts_is_what_the_done_view_says_the_sync_took_and_gave(served, tmp_path, side):
    """Each conflict picked ``side``: what the panel counts to take and to give as Sync goes is what peer_sync.decide
    and answered_by_its_song take and give over the choices posted, as the done view counts them. The done view is fed
    that take itself (no server takes anything here): this guards the panel's count against those rules, and that the
    done view shows each unit of it, never the server's own take."""
    from types import SimpleNamespace

    from caracole import peer_sync as sync

    fake = FakeSync(comparison=dict(copy.deepcopy(COMPARISON), indexes=[], songbooks={}, differences=REMOVED_THERE))
    held = fake.hold_on("/sync/apply")
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        at_view(page, "what")
        assert page.wait(COMPARED)
        page.click("#sync-both")
        for at in ("1 of 2", "2 of 2"):
            assert page.wait(f"document.getElementById('sync-card-at').textContent === '{at}'")
            at_card(page)
            page.click(f"#sync-keep-{side}")
        at_view(page, "what")
        counted = page.js(WAITS)["library"]
        page.click("#sync-go")
        [form] = fake.awaited("/sync/apply")
        chosen = dict(reversed(line.split("\t")) for line in form["choices"][0].splitlines())
        found = [SimpleNamespace(id=d["id"], proposal=d["proposal"]) for d in REMOVED_THERE]
        take, give = sync.decide(found, None, lambda d: {"here": sync.MINE, "there": sync.THEIRS}[chosen[d.id]])
        took = [d for d in take if d not in sync.answered_by_its_song(take, give)]
        over = sync_view("done", {"compare": ("done", "4 differences"), "take": ("done", f"took {len(took)}"),
                                  "give": ("done", f"gave {len(give)}"), "agree": ("done", "4 units")},
                         [(d.id, "taken", "") for d in took] + [(d.id, "given", "") for d in give], REPORT)
        fake.views = [over]
        held.set()
        at_view(page, "done", timeout=15)
        library = rows(page)["library"]
        assert library["said"] == counted.replace("to take", "taken").replace("to give", "given")
        names = {"oasis/wonderwall": "Wonderwall – Oasis", "eagles/hotel california": "Hotel California – Eagles",
                 "the beatles/let it be": "Let It Be – The Beatles"}
        for kind, units in (("taken", took), ("given", give)):
            shown = [r[0] for r in lists(library).get(kind, [])]
            assert sorted(shown) == sorted({names[d.id.partition("/")[2]] for d in units}), kind


# --- following it, and what it did ------------------------------------------------------------------------------

def sync_through(page: Browser, fake: FakeSync, sides=("here", "there")) -> None:
    """Sync, each conflict answered in turn, and the job followed to its end."""
    at_view(page, "what")
    assert page.wait("!document.getElementById('sync-go').disabled")
    fake.auto = True
    page.click("#sync-go")
    for side in sides:
        at_card(page)
        before = page.js("document.getElementById('sync-card-at').textContent")
        assert page.wait("document.querySelector('#sync-card-here .sync-lines').dataset.state === ''")
        page.click(f"#sync-keep-{side}")
        assert page.wait(f"document.getElementById('sync-card-at').textContent !== {json.dumps(before)} || "
                         f"{SHEET}.dataset.view !== 'conflict'")
    at_view(page, "done", timeout=15)


@in_chromium
def test_a_sync_on_its_way_as_the_page_loads_is_followed_to_its_summary(served, tmp_path):
    fake = FakeSync(state=PHONE_STATE, views=PHONE_VIEWS)
    fake.at = 1
    url = served(fake, sync="sheet", jobs=(VIEWS[1],)) + "#sheet=sync"
    with opened(tmp_path, url, width=390, height=844, mobile=True) as page:
        at_view(page, "going")
        assert page.js("document.getElementById('sync-going-line').textContent") == "Taking their entries"  # read out
        assert page.js(HEAD) == ["Syncing with Studio", "You can close this. It goes on."]
        assert [(r["part"], r["state"], r["said"], r["bar"], r["tick"]) for r in page.js(ROWS)] == [
            ("library", "now", "Taking 6 changes", "moving", False), ("songbooks", "waiting", "Waiting", None, False),
            ("indexes", "waiting", "Waiting", None, False)]
        assert page.js(f"{GO}.hidden") is True  # nothing to press but the ×
        # Hidden, it goes on; opened again, it is that sync, never another.
        page.click("#sync-cancel")
        assert page.wait(f"!{SHEET}.open")
        page.js("location.hash = '#sheet=sync'")
        at_view(page, "going")
        fake.at = 2
        assert page.wait("document.querySelector('#sync-rows .sync-line').textContent === 'Giving 3 changes'")
        fake.at = 3
        at_view(page, "done", timeout=15)
        assert fake.posted("/sync/compare") == [] and fake.posted("/sync/apply") == []
        assert page.js(HEAD) == ["Synced with Studio", f"3 Nov{Y}, 19:42"]
        found = page.js(ROWS)
        assert [(r["name"], r["state"], r["said"], r["tick"], r["open"]) for r in found] == [
            ("Library", "done", "4 taken · 3 given", True, False), ("Songbooks", "done", "2 taken", True, False),
            ("Site catalogues", "done", f"Updated · 3 Nov{Y}", True, False)]
        assert [[(one["kind"], one["head"]) for one in r["lists"]] for r in found] == [
            [("taken", "Taken from Studio"), ("given", "Given to Studio")], [("taken", "Taken from Studio")],
            [("indexes", "2 catalogues taken · +12,340 new tabs")]]
        # Names from the library's own cards where it has them, else the song's key.
        assert lists(found[0])["taken"][0] == ["let it be – the beatles"]
        page.click("#sync-rows .sync-item[data-part=library] > summary")
        assert page.js(ROWS)[0]["open"] is True


def under_way(stages: dict[str, tuple[str, str]]) -> dict:
    return sync_view("running", stages)


@in_chromium
def test_a_sync_under_way_says_how_far_it_is_as_a_bar_and_ticks_each_part_that_is_up_to_date(served, tmp_path):
    """The running stage's own count fills its part's bar ("9 of 15 songs"); a part with nothing to bring is ticked from
    the start, the catalogues wait until their stage; the library done, it is ticked too."""
    compared = ("done", "2 differences")
    fake = FakeSync(state=PHONE_STATE, comparison=dict(COMPARISON, songbooks={}, differences=DIFFERENCES[:2]), views=[
        sync_view("queued", {}),
        under_way({"compare": compared, "take": ("running", "9 of 15 songs")}),
        under_way({"compare": compared, "take": ("done", "took 2"), "give": ("skipped", ""), "agree": ("done", "9 units"),
                   "index": ("running", "Merging Ultimate Guitar: 600,000 of 1,200,000 tabs")}), PHONE_VIEWS[-1]])
    with opened(tmp_path, served(fake, sync="sheet") + "#sheet=sync", width=390, height=844, mobile=True) as page:
        at_view(page, "what")
        assert page.wait(COMPARED)
        assert page.js(WAITS) == {"library": "2 to take", "songbooks": "Up to date",
                                  "indexes": f"Newer on Studio · read 3 Nov{Y}"}
        assert page.js(BOTH) is None
        page.click("#sync-go")
        at_view(page, "going")
        fake.at = 1
        assert page.wait("document.querySelector('#sync-rows .sync-line').textContent === '9 of 15 songs'")
        seen = {part: (r["state"], r["said"], r["bar"], r["tick"]) for part, r in rows(page).items()}
        assert seen == {"library": ("now", "9 of 15 songs", "60%", False), "songbooks": ("done", "Up to date", None, True),
                        "indexes": ("waiting", "Waiting", None, False)}
        fake.at = 2
        assert page.wait("document.querySelector('#sync-rows [data-part=indexes]').dataset.state === 'now'")
        seen = {part: (r["state"], r["said"], r["bar"], r["tick"]) for part, r in rows(page).items()}
        assert seen == {"library": ("done", "Up to date", None, True), "songbooks": ("done", "Up to date", None, True),
                        "indexes": ("now", "Merging Ultimate Guitar: 600,000 of 1,200,000 tabs", "50%", False)}


@in_chromium
def test_the_catalogues_synced_alone_say_how_it_goes_from_the_start(served, tmp_path):
    """With nothing else ticked their row has the sync's words and its bar while it queues and compares: "Waiting", with
    no bar on the sheet, said that nothing was on its way."""
    fake = FakeSync(state=PHONE_STATE, views=[sync_view("queued", {}), under_way({"compare": ("running", "")})])
    with opened(tmp_path, served(fake, sync="sheet") + "#sheet=sync", width=390, height=844, mobile=True) as page:
        at_view(page, "what")
        assert page.wait(COMPARED)
        for part in ("library", "songbooks"):
            page.click(f".sync-part[data-part={part}] input")
        page.click("#sync-go")
        at_view(page, "going")
        assert page.wait("document.querySelector('#sync-rows .sync-line').textContent === 'Queued'"), rows(page)
        assert [(r["state"], r["bar"]) for r in rows(page).values()] == [("now", "moving")]
        fake.at = 1
        assert page.wait("document.querySelector('#sync-rows .sync-line').textContent === 'Comparing'"), rows(page)
        assert [(r["state"], r["bar"]) for r in rows(page).values()] == [("now", "moving")]


@in_chromium
def test_the_panel_is_rows_in_a_box_over_one_wide_button_at_a_phones_width(served, tmp_path):
    """The approved look (docs/superpowers/specs/2026-12-28-buttons-to-be-seen.md): each part a row of the song card's
    kind, its glyph in a square, its switch at the end; what changed on both a row of its own; Sync as wide as they
    are; the × a thumb's; nothing wider than the screen."""
    fake = FakeSync(state=PHONE_STATE)
    with opened(tmp_path, served(fake, sync="sheet") + "#sheet=sync", width=390, height=844, mobile=True) as page:
        at_view(page, "what")
        assert page.wait(COMPARED)
        assert page.js(HEAD) == ["Sync with Studio", f"Last synced 2 Nov{Y}, 22:04"]
        looks = page.js("""(() => {
          const box = (s) => { const r = document.querySelector(s).getBoundingClientRect();
                               return [r.left, r.right, r.width, r.height].map(Math.round); };
          const parts = Array.from(document.querySelectorAll('#sync-parts .sync-part'));
          const style = (s, p) => getComputedStyle(document.querySelector(s))[p];
          return {parts: box('#sync-parts'), both: box('#sync-both'), go: box('#sync-go'), x: box('#sync-cancel'),
                  rows: parts.map((p) => Math.round(p.getBoundingClientRect().height)),
                  switches: parts.map((p) => { const r = p.querySelector('input').getBoundingClientRect();
                                               return r.width > r.height && r.right > p.getBoundingClientRect().right - 20; }),
                  glyphs: parts.every((p) => p.querySelector('.tile-ico svg.glyph') !== null),
                  amber: style('#sync-both .sync-line', 'color') !== style('.sync-part-said', 'color'),
                  own: style('#sync-sheet', 'backgroundColor') !== style('#sync-parts', 'backgroundColor'),
                  over: document.getElementById('sync-sheet').scrollWidth - document.getElementById('sync-sheet').clientWidth};
        })()""")
        assert looks["parts"][:3] == looks["both"][:3] == looks["go"][:3], looks
        assert looks["parts"][0] >= 12 and looks["parts"][1] <= 378 and looks["over"] == 0, looks
        assert min(looks["rows"]) >= 54 and looks["go"][3] >= 48 and min(looks["x"][2:]) >= 40, looks
        assert looks["switches"] == [True, True, True] and looks["glyphs"] and looks["amber"] and looks["own"], looks


@in_chromium
@pytest.mark.parametrize("how", ["done", "hidden"])
def test_the_list_has_what_a_sync_brought_once_it_is_over(served, conn, tmp_path, how):
    """The library page behind the sheet, whose list says "No songs yet": once the sync is over it has the songs, as
    the sheet closes (Done) or, the sheet hidden before the end, as the end is said at the foot, its words kept."""
    from conftest import add_song

    fake = FakeSync(state=PHONE_STATE, comparison=dict(COMPARISON, differences=[]), views=PHONE_VIEWS)
    titles = "Array.from(document.querySelectorAll('#list article h3'), (h) => h.textContent)"
    with opened(tmp_path, served(fake, sync="sheet") + "#sheet=sync", width=390, height=844, mobile=True) as page:
        at_view(page, "what")
        assert page.js(titles) == []
        assert page.wait("!document.getElementById('sync-go').disabled")
        page.click("#sync-go")
        at_view(page, "going")
        if how == "hidden":
            page.click("#sync-cancel")
            assert page.wait(f"!{SHEET}.open")
        add_song(conn, "The Beatles", "Let It Be")
        conn.commit()
        fake.at = len(PHONE_VIEWS) - 1
        if how == "done":
            at_view(page, "done", timeout=15)
            assert page.js(titles) == []  # nothing changes behind an open sheet
            page.click("#sync-go")
        assert page.wait(f"{titles}.includes('Let It Be')", 15.0), page.js(titles)
        assert page.js(f"{SHEET}.open") is False
        if how == "hidden":
            assert page.wait("document.getElementById('say-text').textContent.startsWith('Synced')"), \
                page.js("document.getElementById('say-text').textContent")


# --- export and import ------------------------------------------------------------------------------------------

@in_chromium
def test_export_offers_the_parts_with_their_sizes_indexes_unticked_and_downloads_the_file(served, tmp_path):
    fake = FakeSync()
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    with opened(tmp_path, served(fake) + "#tab=sync") as page:
        page._send("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))
        tab_drawn(page)
        page.click("#sync-export")
        at_view(page, "what")
        assert page.wait("!document.getElementById('sync-go').disabled")
        assert page.js("[document.getElementById('sync-title').textContent, "
                       "document.getElementById('sync-sub').textContent]") == ["Export this library",
                                                                               f"Laptop · 111 songs · 3 Nov{Y}"]
        assert page.js(PARTS_SAID) == [["Library · Your songs and their sheets · 34 MB", True, False],
                                       ["Songbooks · 2 songbooks", True, False],
                                       ["Site catalogues · For searching offline · 207 MB", False, False]]
        assert page.js(BOTH) is None
        assert page.js("document.getElementById('sync-go').textContent") == "Export"
        page.click("#sync-go")
        link = "document.querySelector('#sync-status a[download]')"
        assert page.wait(f"{link} !== null")
        assert fake.posted("/sync/export") == [{"parts": ["library", "songbooks"]}]
        assert page.js(f"[{link}.getAttribute('href'), {link}.getAttribute('download')]") == [
            "api/sync/export?export=0123456789abcdef", "Laptop-03-11-26.caracole"]
        assert page.js(STATUS) == "Made Laptop-03-11-26.caracole · 34 MB"
        assert _saved(downloads) == ["Laptop-03-11-26.caracole"]
        assert fake.gets("/api/sync/export") == ["/api/sync/export?export=0123456789abcdef"]  # once
        assert page.js("document.getElementById('sync-go').textContent") == "Done"
        # caracole serve sends it once: clicked again, the link says so, and asks nothing.
        page.click("#sync-status a[download]")
        assert page.wait(f"{STATUS}.endsWith('sent once already: Export again for another copy')")
        assert len(fake.gets("/api/sync/export")) == 1 and _saved(downloads) == ["Laptop-03-11-26.caracole"]
        page.click("#sync-go")
        assert page.wait(f"!{SHEET}.open")
        # The indexes' size unknown: their tabs instead; neither library nor songbooks: no export.
        fake.sizes["indexes"] = None
        page.click("#sync-export")
        assert page.wait("document.querySelector('.sync-part[data-part=indexes] .sync-part-said').textContent === "
                         "'For searching offline · 1,515,576 tabs'")
        page.click(".sync-part[data-part=library] input")
        page.click(".sync-part[data-part=songbooks] input")
        page.click(".sync-part[data-part=indexes] input")
        assert page.js("document.getElementById('sync-go').disabled") is True


def _saved(folder, timeout: float = 10.0) -> list[str]:
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        names = sorted(p.name for p in folder.iterdir() if not p.name.endswith(".crdownload"))
        if names:
            return names
        time.sleep(0.05)
    return []


def choose_file(page: Browser, path) -> None:
    """A file picked in #sync-file, as the browser's chooser picks one."""
    root = page.send("DOM.getDocument")["root"]["nodeId"]
    node = page.send("DOM.querySelector", nodeId=root, selector="#sync-file")["nodeId"]
    page.send("DOM.setFileInputFiles", files=[str(path)], nodeId=node)


@in_chromium
def test_import_sends_the_file_in_parts_then_syncs_as_with_a_file_with_no_arrow_out(served, tmp_path):
    file_views = [sync_view(v["state"], {s["name"]: (s["state"], s["detail"]) for s in v.get("steps", [])}, name="a file "
                            "from Phone") for v in VIEWS[:-1]]
    file_views.append(sync_view("done", {"compare": ("done", "6 differences"), "take": ("done", "took 6"),
                                         "agree": ("done", "300 units the two agree on")},
                                [u for u in TAKEN_GIVEN if u[1] == "taken"] + [("song/eagles/hotel california", "left",
                                                                                "kept here")], FILE_REPORT))
    fake = FakeSync(views=file_views)
    # Two auto sheets alike but for who made them, the file's from another computer: named by the file's library's
    # name, never "the file", and that one line alone.
    made = {"made_on": "computer", "audio_name": "song.mp3", "lyrics": "none"}
    fake.units["song/eagles/hotel california"] = {
        "here": auto_sheet_doc(dict(made, made_by=STATE["server"]), lyrics="missing"),
        "there": auto_sheet_doc(dict(made, made_by=FILE_COMPARISON["peer"]["server"]), lyrics="missing")}
    picked = tmp_path / "Phone-03-11-26.caracole"
    picked.write_bytes(bytes(range(256)) * (20 * MIB // 256))
    with opened(tmp_path, served(fake) + "#tab=sync") as page:
        assert page.wait("document.getElementById('sync-address').value !== ''")
        choose_file(page, picked)
        at_view(page, "what")
        assert page.wait(COMPARED, 20)
        assert fake.posted("/sync/import/open") == [{"size": 20 * MIB, "name": "Phone-03-11-26.caracole"}]
        assert fake.posted("/sync/import/part") == [{"at": 0, "size": 8 * MIB, "import": "fedcba9876543210"},
                                                    {"at": 8 * MIB, "size": 8 * MIB, "import": "fedcba9876543210"},
                                                    {"at": 16 * MIB, "size": 4 * MIB, "import": "fedcba9876543210"}]
        assert bytes(fake.received) == picked.read_bytes()
        assert fake.posted("/sync/import/compare") == [{"csrf": ["tok"], "import": ["fedcba9876543210"]}]
        assert page.js("document.getElementById('sync-title').textContent") == "Sync with a file from Phone"
        assert page.js("document.getElementById('sync-sub').textContent").startswith(
            f"Phone-03-11-26.caracole · exported 3 Nov{Y}, 21:10")
        assert page.js(PARTS_SAID) == [["Library · 3 to take", True, False], ["Songbooks · 2 to take", True, False],
                                       ["Site catalogues · Not in this file", False, True]]  # nothing to give
        assert page.js(BOTH) == ["2 songs changed on both", "You pick which version to keep"]
        fake.auto = True
        page.click("#sync-go")
        at_card(page)
        assert page.js(CARD)["heads"] == ["On this computer", "In the file"]
        assert [label for _, label in page.js(CARD)["keep"]] == ["Keep the version on this computer",
                                                                 "Keep the version in the file"]
        assert (page.js(CARD)["here"], page.js(CARD)["there"]) == (
            ["Its auto sheet", "made on this computer from “song.mp3”, chords only"],
            ["Its auto sheet", "made on Phone from “song.mp3”, chords only"])
        page.click("#sync-same")
        page.click("#sync-keep-here")
        at_view(page, "done", timeout=15)
        assert fake.posted("/sync/apply")[0]["parts"] == ["library,songbooks"]
        assert page.js("document.getElementById('sync-title').textContent") == "Synced with a file from Phone"
        found = rows(page)
        assert {part: (r["said"], r["tick"]) for part, r in found.items()} == {
            "library": ("4 taken · 1 left", True), "songbooks": ("2 taken", True)}  # nothing given
        assert [one["head"] for one in found["library"]["lists"]] == ["Taken from the file", "Left as it was"]
        # A conflict it left as it was (changed since) is no version kept: said with why, apart; the other, kept here
        # and taken all the same (this fake's sync), says whose version it is.
        assert lists(found["library"])["left"] == [["Hotel California – Eagles", "kept here"]]
        assert [r for r in lists(found["library"])["taken"] if "version kept" in json.dumps(r)] == []
        assert page.js("document.getElementById('sync-file-note').hidden") is False
        assert page.js("document.getElementById('sync-file-note').textContent").split() == (
            "A file takes nothing back. To give your changes, export a file of your own.".split())


@in_chromium
def test_a_version_kept_here_over_a_files_is_said_though_a_file_takes_nothing(served, tmp_path):
    """Both conflicts kept here at an import: the file takes nothing back, so neither is taken nor given; the row says
    how many were kept, and its list whose version each is."""
    over = sync_view("done", {"compare": ("done", "6 differences"), "take": ("done", "took 5"),
                              "agree": ("done", "300 units the two agree on")},
                     [u for u in TAKEN_GIVEN if u[1] == "taken" and u[0] != "song/oasis/wonderwall"], FILE_REPORT)
    fake = FakeSync(views=[sync_view("queued", {}), over])
    picked = tmp_path / "Phone-03-11-26.caracole"
    picked.write_bytes(b"PK\x03\x04 a small file")
    with opened(tmp_path, served(fake) + "#sheet=import") as page:
        at_view(page, "what")
        choose_file(page, picked)
        assert page.wait(COMPARED, 20)
        fake.auto = True
        page.click("#sync-go")
        at_card(page)
        page.click("#sync-same")
        page.click("#sync-keep-here")
        at_view(page, "done", timeout=15)
        library = rows(page)["library"]
        assert library["said"] == "3 taken · 2 kept" and library["tick"]
        assert lists(library)["kept"] == [
            ["Hotel California – Eagles", "Changed on both, this computer's version kept: its own key A minor, capo 2; "
                                          "its sheet UG · tab 1234567"],
            ["Wonderwall – Oasis", "Changed on both, this computer's version kept"]]  # its card was never read


@in_chromium
def test_a_file_cancelled_left_or_refused_is_let_go_so_the_next_one_is_sent_at_once(served, tmp_path):
    """caracole serve stages one import at a time: a file cancelled while it is sent, or whose sheet is closed after
    its comparison, is dropped at once (POST /sync/import/drop), and one refused at its comparison is deleted there,
    so that the next file chosen is sent right after, with no hour to wait."""
    from caracole.peer_file import OLDER

    fake = FakeSync()
    big, small = tmp_path / "Phone-03-11-26.caracole", tmp_path / "Phone-04-11-26.caracole"
    big.write_bytes(bytes(range(256)) * (20 * MIB // 256))
    small.write_bytes(b"PK\x03\x04 a small file")
    first = fake.hold_on("/sync/import/part")
    with opened(tmp_path, served(fake) + "#sheet=import") as page:
        at_view(page, "what")
        choose_file(page, big)
        fake.awaited("/sync/import/part")  # its first part on its way
        page.click("#sync-cancel")
        assert page.wait(f"!{SHEET}.open")
        assert fake.awaited("/sync/import/drop") == [{"import": "fedcba9876543210"}]
        first.set()
        # The next file, at once; then the sheet closed after its comparison, never synced: dropped too.
        for n, shut in ((1, "#sync-cancel"), (2, None)):
            page.js("location.hash = '#sheet=import'")
            at_view(page, "what")
            choose_file(page, small)
            assert page.wait(COMPARED, 20), page.js(STATUS)
            if shut:
                page.click(shut)
                assert page.wait(f"!{SHEET}.open")
                assert fake.awaited("/sync/import/drop", 2)[1] == {"import": format(0xfedcba9876543210 - n, "016x")}
            else:
                page.press("Escape")
                assert page.wait(f"!{SHEET}.open")
                assert len(fake.awaited("/sync/import/drop", 3)) == 3
        # A file refused at its comparison is deleted there: the next one is sent right after.
        older = OLDER.format(name="horde_logbook", day="3 Nov")
        fake.refuse["/sync/import/compare"] = [(409, older)]
        page.js("location.hash = '#sheet=import'")
        at_view(page, "what")
        choose_file(page, small)
        assert page.wait(f"{STATUS} === {json.dumps(older)}")
        choose_file(page, small)
        assert page.wait(COMPARED, 20), page.js(STATUS)
        assert len(fake.posted("/sync/import/open")) == 5 and fake.posted("/sync/apply") == []


@in_chromium
@pytest.mark.parametrize("flow", ["sync", "export", "import"])
def test_the_sheet_opened_alone_from_settings_goes_back_to_settings_as_it_closes(served, tmp_path, flow):
    """The phone's Settings opens the sheet alone over itself (``#sheet=sync&alone=1``, Export's and Import a file's
    the same, the app's SyncSheetActivity):
    closing the sheet, Cancel or Done, goes to ``/app/settings``, which the app answers by closing the sheet's screen;
    the page loaded again in that screen (a new form token, the page shown again) stays alone, its sheet open again at
    its flow (a sync on its way followed instead), never back to Settings with the flow lost.
    The computer's page has no Settings: the word changes nothing there."""
    fake = FakeSync(state=PHONE_STATE)
    base = served(fake, sync="sheet", in_app=True)
    with opened(tmp_path, base + f"#sheet={flow}&alone=1", width=390, height=844, mobile=True) as page:
        at_view(page, "what")
        assert "alone" not in page.js("location.hash")  # taken out of the address with ``sheet``
        # The page loaded again under the sheet, its address no longer asking for it: still alone, the same flow open.
        page.js("window.__before = 1; location.reload()")
        assert page.wait("window.__before === undefined && document.readyState === 'complete'")
        at_view(page, "what")
        assert page.js(f"{SHEET}.dataset.flow") == flow and page.js("location.pathname") == "/"
        # Closed: back to Settings, and the tab no longer alone after it: a sheet opened there closes onto the page.
        page.click("#sync-cancel")
        assert page.wait("location.pathname === '/app/settings'"), page.js("location.href")
        page.open(base + f"#sheet={flow}")
        at_view(page, "what")
        page.click("#sync-cancel")
        assert page.wait(f"!{SHEET}.open")
        assert page.js("location.pathname") == "/"


@in_chromium
def test_alone_changes_nothing_on_the_computers_page(served, tmp_path):
    fake = FakeSync()
    with opened(tmp_path, served(fake) + "#sheet=export&alone=1") as page:
        at_view(page, "what")
        page.click("#sync-cancel")
        assert page.wait(f"!{SHEET}.open")
        assert page.js("location.pathname") == "/"


INDEX_FAILED = "Couldn't download the computer's indexes: the connection was reset"
MIRROR_FAILED = "No answer from http://192.168.1.20:8737: timed out"


@in_chromium
@pytest.mark.parametrize("failed", ["phone index", "phone mirror", "computer index"])
def test_a_sync_whose_indexes_or_pages_failed_says_so_with_no_tick_and_a_row_of_its_own(served, tmp_path, failed):
    # The phone's sync goes on past a failed index or mirror stage (SyncEngine: either's failure "stops nothing"), its
    # job done, its line the stage's words in a waiting tone; the computer's exits 1, its job failed. Both say it.
    phone = failed.startswith("phone")
    done = {"compare": ("done", "9 differences"), "take": ("done", "took 6"), "give": ("done", "gave 3"),
            "agree": ("done", "312 units the two agree on")}
    mirror = failed.endswith("mirror")
    if not mirror:
        done["index"] = ("failed", INDEX_FAILED)
    over = sync_view("done" if phone else "failed", done, TAKEN_GIVEN, dict(PHONE_REPORT if phone else REPORT,
                                                                            indexes=[]))
    if mirror:  # the phone's own stage, which caracole serve's sync has none of
        over["steps"].insert(3, {"name": "mirror", "label": "Copy", "state": "failed", "detail": MIRROR_FAILED})
        over["line"] = dict(over["line"], tone="waiting", text=MIRROR_FAILED + ".")
    words = MIRROR_FAILED if mirror else INDEX_FAILED
    assert over["line"]["tone"] == ("waiting" if phone else "failed")
    fake = FakeSync(state=PHONE_STATE if phone else STATE, views=(PHONE_VIEWS if phone else VIEWS)[:-1] + [over])
    url = served(fake, sync="sheet" if phone else "tab") + "#sheet=sync"
    with opened(tmp_path, url, width=390 if phone else 1280, height=844, mobile=phone) as page:
        sync_through(page, fake)
        # Its changes were taken and given: synced, on either device, though a later stage failed.
        assert page.js("document.getElementById('sync-title').textContent") == "Synced with Studio"
        assert page.js(STATUS) == words + "."
        assert page.js("document.getElementById('sync-status').dataset.tone") == "failed"
        found = rows(page)
        assert {part: r["tick"] for part, r in found.items()} == {
            "library": not mirror, "songbooks": True, "indexes": mirror}, "no tick over a failure, one where all came"
        assert found["library"]["said"] == "4 taken · 3 given" and found["songbooks"]["said"] == "2 taken"
        if mirror:
            assert lists(found["library"])["pages"] == [["Copy", words]] and found["indexes"]["said"] == "Nothing new"
        else:
            assert (found["indexes"]["said"], found["indexes"]["state"]) == ("Not brought up to date", "failed")
            assert lists(found["indexes"])["indexes"] == [["Catalogues", words]]


@in_chromium
def test_a_sync_refused_before_any_change_lists_no_conflict_as_kept(served, tmp_path):
    # POST /sync/apply queued it; by the time it ran the two had changed: its compare stage refuses it before any
    # change (commands/peer.py STALE). Nothing was taken or given, so no chosen version was kept.
    stale = "Both libraries changed since that comparison. Compare again, then choose again."
    over = sync_view("failed", {"compare": ("failed", stale)})
    fake = FakeSync(views=[sync_view("queued", {}), over])
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        sync_through(page, fake)
        assert page.js("document.getElementById('sync-title').textContent") == "Not synced with Studio"
        assert [(r["part"], r["said"], r["state"], r["tick"], r["lists"]) for r in page.js(ROWS)] == [
            ("library", "Nothing taken or given", "failed", False, []),
            ("songbooks", "Nothing taken or given", "failed", False, []),
            ("indexes", "Not brought up to date", "failed", False, [])]


@in_chromium
def test_a_conflict_is_kept_only_where_its_side_was_taken_or_given(served, tmp_path):
    # A give that failed after the take: the conflict chosen there (taken) was kept, the one chosen here (never given)
    # wasn't, and is no "version kept".
    units = [u for u in TAKEN_GIVEN if u[1] == "taken"]
    over = sync_view("failed", {"compare": ("done", "9 differences"), "take": ("done", "took 6"),
                                "give": ("failed", "Couldn't give them 3: timed out")}, units)
    fake = FakeSync(views=VIEWS[:-1] + [over])
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        sync_through(page, fake)
        library = rows(page)["library"]
        kept = [r for one in library["lists"] for r in one["rows"] if "version kept" in json.dumps(r)]
        assert kept == [["Wonderwall – Oasis", "Changed on both, Studio's version kept: its lyrics found"]]
        assert library["said"] == "4 taken" and library["tick"] is False


@in_chromium
@pytest.mark.parametrize("phone", [True, False], ids=["phone", "computer"])
def test_a_sync_that_took_and_gave_nothing_before_its_indexes_failed_is_not_synced(served, tmp_path, phone):
    done = {"compare": ("done", "0 differences"), "take": ("done", "took 0"), "give": ("done", "gave 0"),
            "agree": ("done", "312 units the two agree on"), "index": ("failed", INDEX_FAILED)}
    over = sync_view("done" if phone else "failed", done, (), dict(PHONE_REPORT if phone else REPORT, indexes=[]))
    fake = FakeSync(state=PHONE_STATE if phone else STATE, views=(PHONE_VIEWS if phone else VIEWS)[:-1] + [over])
    url = served(fake, sync="sheet" if phone else "tab") + "#sheet=sync"
    with opened(tmp_path, url, width=390 if phone else 1280, height=844, mobile=phone) as page:
        sync_through(page, fake)
        assert page.js("document.getElementById('sync-title').textContent") == "Not synced with Studio"
        assert {part: (r["said"], r["tick"]) for part, r in rows(page).items()} == {
            "library": ("Nothing new", True), "songbooks": ("Nothing new", True),
            "indexes": ("Not brought up to date", False)}
        assert page.js(STATUS) == INDEX_FAILED + "."


GIVE_FAILED = "Couldn't give them 3: timed out"


def journal(state: str, stages: dict[str, tuple[str, str]], units=()) -> tuple[str, str]:
    """The word and the reason the Journal says of the same job ``sync_view`` views (outcome.outcome of its line)."""
    from caracole.web.outcome import outcome
    from caracole.web.status import job_line

    from test_web_sync import peer_job

    job = peer_job("sync", state, stages, units=units, job_id=JOB)
    said = outcome(job, job_line(job, None))
    return said.word, said.reason


@in_chromium
@pytest.mark.parametrize("phone", [True, False], ids=["phone", "computer"])
def test_a_sync_whose_give_failed_after_its_take_is_synced_on_the_sheet_and_shared_first_in_the_journal(
        served, tmp_path, phone):
    # The take ran before the give, which failed: the job failed. The sheet's title and the same view's outcome (the
    # Journal's words) say one thing: the changes taken, then the failure; never "Synced with" over a bare "Failed".
    units = [u for u in TAKEN_GIVEN if u[1] == "taken"]
    stages = {"compare": ("done", "9 differences"), "take": ("done", "took 6"), "give": ("failed", GIVE_FAILED)}
    over = sync_view("failed", stages, units, dict(PHONE_REPORT if phone else REPORT, indexes=[]))
    assert journal("failed", stages, units) == ("Failed", f"{len(units)} changes taken. {GIVE_FAILED}.")
    fake = FakeSync(state=PHONE_STATE if phone else STATE, views=(PHONE_VIEWS if phone else VIEWS)[:-1] + [over])
    url = served(fake, sync="sheet" if phone else "tab") + "#sheet=sync"
    with opened(tmp_path, url, width=390 if phone else 1280, height=844, mobile=phone) as page:
        sync_through(page, fake)
        assert page.js("document.getElementById('sync-title').textContent") == "Synced with Studio"
        assert not any(r["tick"] for r in page.js(ROWS))


@in_chromium
def test_a_sync_whose_give_failed_with_nothing_shared_is_not_synced_on_the_sheet_and_failed_in_the_journal(
        served, tmp_path):
    stages = {"compare": ("done", "3 differences"), "take": ("done", "took 0"), "give": ("failed", GIVE_FAILED)}
    over = sync_view("failed", stages)
    assert journal("failed", stages) == ("Failed", f"{GIVE_FAILED}.")
    fake = FakeSync(views=VIEWS[:-1] + [over])
    with opened(tmp_path, served(fake) + "#sheet=sync") as page:
        sync_through(page, fake)
        assert page.js("document.getElementById('sync-title').textContent") == "Not synced with Studio"


# --- one side behind (docs/superpowers/specs/2026-12-04-behind-and-starting.md, part 1) ------------------------------
