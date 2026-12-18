"""caracole serve's requests: the library page's Requests tab, /jobs.json for the pages' scripts, and the API's jobs.

    GET  /requests.json   every request, as the library page's Requests tab draws it (feed.py), for the
                          page's script (?open=N,M: those requests' output with what each command printed)
    GET  /jobs.json       the requests, a line each, for the page's script (?jobs=N,M: only those
                          jobs, each with its song's card once it is over; ?page=1: and ``page``, the library
                          page's token as it is now, library_kept.page_token, which a library page shown from the
                          browser's cache compares with its own ``server.page``: library_routes.py)
    GET  /api/jobs[/<id>] the requests as data: each step with its state (Job.as_json)
    POST /jobs/cancel     a request that hasn't started (``job``), taken out of the queue: never one that
                          runs, nor one that is over; an add's wanted.txt line stays
    POST /jobs/again      a request that is over (``job``), its steps queued again: Try again

The Requests tab (feed.py, drawn by library_assets/requests.js) shows the request that runs with its steps and
those queued under it, each with Cancel, then the finished ones newest first, each as outcome.py says it: its
outcome, a reason, a lookup's steps (``outcome.lists_steps``), when it finished and its next step (Open, Pick the
match, Get it from there, Request by name, Try again…), read from its line and its song (``song_of``: for a song a
fetch left without a sheet, what the local indexes have elsewhere, ``outcome.elsewhere``). Cancel and Try again answer
a form with the tab (``REQUESTS``), and the page's script with data.

Each job is shown as the page's script reads it (``views``): its song (its id, and its identity key, which
an id songs.id gives again once the newest song is removed never shares), its line (status.py, as a song's
line says it: ``song_line``), a lookup's steps and the step in hand (outcome.py's ``progress``) and, once
it is over and the page asks (``?jobs=``), its song's card as the library page draws it now, and the
songbooks as its Songbooks tab has them now, which the page draws again: a songbook's change, a lookup
(``caracole get`` makes the songbooks its song is in again) and a removal each change them. A job says
what it is about (``kind``: a song's, a removal's, a songbook's), so the page shows each where it
belongs. A sync with another caracole (``caracole peer sync``, the Sync tab's: kind "sync") and a push another
caracole sent, taken (``caracole peer take``: "peer-push"), are no song's: their views carry their stages
(``steps``), no ``count``, and, once over, what they took, gave and left (``outcome``: ``peer_outcome``), as the Sync
tab draws them and the phone's views say them too (docs/superpowers/plans/2026-11-03-android-port-m1-m3.md §5.3); a
sync's ``details`` is the Sync tab. Every route that queues a job answers the page's script with its view
(``WebApp.queued``).
app.py checks that /jobs.json and /requests.json are asked for by the page's own script, as a write would be.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from caracole.web.app import (
    Response,
    Route,
    WebApp,
    address,
    json_response,
    overrides_or_none,
    query,
    redirect,
)
from caracole.web.jobs import (
    EXPORTING,
    INDEX_READS,
    LACUERDA_SEARCH,
    LOOKUP,
    READING,
    REDRAW_COMMAND,
    REMOVING,
    Job,
    JobStarted,
    ahead,
    song_key_of,
)
from caracole.web.pages import Refused
from caracole.web.review_routes import picks_waiting, review_first
from caracole.web.status import REQUESTS, Line, SongFacts, changes_left, details_href, job_line, peer_kind, song_line

if TYPE_CHECKING:
    from caracole.overrides import Overrides
    from caracole.songs import Song

MAX_ASKED = 50  # jobs one /jobs.json answer is asked about
SYNC_TAB = "#tab=sync"  # a sync's details: the library page's Sync tab, which follows it
# ``caracole peer sync``'s, ``take``'s and ``import``'s agree stage, done (commands/peer.py: "3 units the libraries agree on",
# an import's with ", 1 kept here" for the answers "keep mine" it remembered)
_AGREED = re.compile(r"^(\d+) units? the libraries agree on(?:, \d+ kept here)?$")


ROUTES = (
    Route("GET", "/requests.json", lambda app, asked: requests_json(app, query(asked)), script_only=True),
    Route("GET", "/jobs.json", lambda app, asked: jobs_json(app, query(asked)), script_only=True),
    Route("GET", "/api/jobs", lambda app, asked: api_jobs(app)),
    Route("GET", "/api/jobs/", lambda app, asked: api_job(app, address(asked)[len("/api/jobs/"):]), under=True),
    Route("POST", "/jobs/cancel", lambda app, asked, form: cancel(app, form)),
    Route("POST", "/jobs/again", lambda app, asked, form: again(app, form)),
)


def requests_json(app: WebApp, asked: dict[str, list[str]]) -> Response:
    """Every request, as the Requests tab draws it (feed.py): the one that runs and those queued, then the finished
    ones, each with its outcome and its next step (outcome.py); what each command printed only for the requests the
    tab has opened (``?open=N,M``). The database or overrides.toml unreadable, the lines say only how the jobs went."""
    opened = _job_ids(asked.get("open")) or frozenset()
    return json_response(200, journal(app, app.queue.snapshot(), opened))


def journal(app: WebApp, jobs: list[Job], opened: frozenset[int] | set[int]) -> dict[str, Any]:
    """``/requests.json``'s answer for ``jobs`` (the queue's snapshot), what each command printed for those of
    ``opened``: the Journal as it draws it, which the debugging files hold too (journal_export_routes.py)."""
    from caracole.web.feed import feed
    from caracole.web.outcome import outcome

    songs: dict[int, tuple[int | None, SongFacts | None]] = {}
    books: dict[int, str | None] = {}
    try:
        overrides = overrides_or_none(app.cfg)
        with closing(app.connect()) as conn:
            forget_ended(app, jobs)
            songs = {job.id: song_of(app, conn, overrides, job) for job in jobs}
            books = {job.id: _songbook_page(conn, job) for job in jobs}
    except (sqlite3.Error, OSError):  # the lines say only how the jobs went, then
        pass
    facts = {job_id: found[1] for job_id, found in songs.items()}
    lines = {job.id: job_line(job, facts.get(job.id), ahead=ahead(jobs, job), songbook_page=books.get(job.id))
             for job in jobs}
    outcomes = {job.id: outcome(job, lines[job.id], facts.get(job.id), song_id=songs.get(job.id, (None,))[0])
                for job in jobs if not job.active}
    return feed(jobs, lines, outcomes=outcomes, facts=facts, picks=picks_waiting(app, jobs), opened=opened)


def cancel(app: WebApp, form: dict[str, str]) -> Response:
    """A request that hasn't started, taken out of the queue (``JobQueue.cancel``); back to the Requests tab.
    One that runs is never stopped halfway, and one that is over stays in the history."""
    job_id = _form_job(form)
    try:
        job = app.queue.cancel(job_id)
    except JobStarted as e:
        if e.state == "running":
            raise Refused(409, "Running already", "Already running. We never stop a command halfway.") from None
        raise Refused(409, "Over already", "Already over: nothing to cancel.") from None
    if job is None:
        raise Refused(404, "No such request", "No longer queued.")
    response = redirect(f"/{REQUESTS}")
    response.data = {"cancelled": job.id}
    return response


def again(app: WebApp, form: dict[str, str]) -> Response:
    """A request that is over, its steps queued again as a new request (Try again); back to the Requests tab.
    It is queued as any request is (``JobQueue.submit``): a song's request waiting or running is the answer. A
    LaCuerda artist's read, or a query of its search, is one of ``app._reads``, as the search's Read is, so the
    answers the searches kept go once it is over; a search the page sent by itself is asked by hand now, past the
    share of those (no ``--auto``). A lookup Get the missing songs queued (``--no-songbooks``, its songbook made
    after them all) runs alone now, with nothing after it: it makes the songbooks its song is in again itself, as
    a song's Fetch now does. A failed removal's Try again asks what goes first (outcome.py: ``POST
    /remove``)."""
    job_id = _form_job(form)
    job = app.queue.job(job_id)
    if job is None:
        raise Refused(404, "No such request", "caracole serve no longer remembers that entry. Ask again from the "
                                              "library.")
    if job.active:
        raise Refused(409, "Not over yet", "Still queued or running.")
    steps = [(step.label, step.args) for step in job.steps]
    if job.song_key.startswith(LACUERDA_SEARCH):  # you ask for it now: by hand
        steps = [(label, tuple(arg for arg in args if arg != "--auto")) for label, args in steps]
    steps = [(label, _with_songbooks(args)) for label, args in steps]
    picked = any(step.args[:1] == ("review",) for step in job.steps)  # a pick comes after the song's own request
    queued, _ = app.submit(job.title, job.song_key, steps, fetching=job.fetching, note=job.note,
                           display=job.display, join=not picked, song_id=job.song_id)
    if job.song_key.startswith(INDEX_READS):  # once read, the searches' answers kept go, as a first read's
        with app._searching:
            app._reads.add(queued.id)
    return app.queued(queued, f"/{REQUESTS}")


def _with_songbooks(args: tuple[str, ...]) -> tuple[str, ...]:
    """A lookup's command with its songbooks stage (no ``--no-songbooks`` before ``--``): the render that followed
    it is no longer after it."""
    if args[:1] != (LOOKUP,) or "--" not in args:
        return args
    end = args.index("--")
    return tuple(arg for arg in args[:end] if arg != "--no-songbooks") + args[end:]


def _form_job(form: dict[str, str]) -> int:
    """The request a form names (``job``); Refused (400) when it names none."""
    text = form.get("job", "").strip()
    if not (text.isascii() and text.isdigit()) or len(text) > 12:
        raise Refused(400, "Not a request", "Which entry? The form names none.")
    return int(text)


def jobs_json(app: WebApp, asked: dict[str, list[str]]) -> Response:
    """The requests for the page's script."""
    ids = _job_ids(asked.get("jobs"))
    # The library page's token of now, taken as the page takes its own (library_routes.library: the queue's changes,
    # then the fingerprint), before the requests are read
    page = None
    if asked.get("page") == ["1"]:
        from caracole.web.library_kept import fingerprint, page_token

        changes = app.queue.changes
        page = page_token(fingerprint(app.cfg, app.queue.ended), changes)
    overrides = app.overrides(" Fix it, then reload this page.")
    jobs = app.queue.snapshot()
    only = None if ids is None else [job for job in jobs if job.id in ids]
    with app.db() as conn:
        forget_ended(app, jobs)
        shown = views(app, conn, overrides, jobs, only=only, cards=ids or frozenset())
    answer: dict[str, Any] = {"active": sum(j.active for j in jobs), "jobs": shown}
    if page is not None:
        answer["page"] = page
    return json_response(200, answer)


def api_jobs(app: WebApp) -> Response:
    return json_response(200, {"jobs": [job.as_json() for job in app.queue.snapshot()]})


def api_job(app: WebApp, number: str) -> Response:
    job = app.queue.job(int(number)) if number.isascii() and number.isdigit() and len(number) <= 12 else None
    if job is None:
        return json_response(404, {"error": "no such request"})
    if job.song_key.startswith(INDEX_READS):  # no song's: its line says what the site answered
        return json_response(200, job.as_json() | {"line": job_line(job, None).as_json()})
    return json_response(200, job.as_json())


def views(app: WebApp, conn: sqlite3.Connection, overrides: Overrides | None, jobs: list[Job], *,
          only: list[Job] | None = None, cards: frozenset[int] = frozenset()) -> list[dict[str, Any]]:
    """Each job (of ``only``, else every one) as the page's script reads it: its song, its line and,
    for a job in ``cards`` that is over, its song's card as the page draws it now, and the songbooks
    as the Songbooks tab has them (``songbooks``): a songbook's change, a song's lookup, which makes
    the songbooks it is in again, and a removal all change them. A LaCuerda artist's read changes none.

    ``jobs`` is the whole queue, newest first, for the jobs ahead of a queued one (``jobs.ahead``: a lookup's in the
    lane, those before it there; any other's, every one before it and every lookup);
    ``overrides`` None (overrides.toml unreadable) leaves the cards out.
    """
    from caracole.library_page import song_cards
    from caracole.songs import get_song

    shown = []
    section: dict[str, Any] | None = None  # read once, for every job that asks
    now = datetime.now(UTC)  # one time an answer, for every job's steps
    for job in jobs if only is None else only:
        song_id, facts = song_of(app, conn, overrides, job)
        seen = view(job, jobs, song_id, facts, songbook_page=_songbook_page(conn, job), now=now)
        if (job.id in cards and not job.active and overrides is not None
                and not job.song_key.startswith(INDEX_READS)):
            section = section or _songbooks(app, conn, overrides)
            seen["songbooks"] = section
        if job.id in cards and not job.active and song_id is not None and overrides is not None:
            try:
                song = get_song(conn, song_id)  # as it is now
            except KeyError:
                shown.append(seen)
                continue
            card = song_cards(conn, app.cfg, overrides, now.replace(microsecond=0), [song])[0]
            card["fetchable"] = not review_first(song, overrides)
            seen["card"] = card
        shown.append(seen)
    return shown


def view(job: Job, jobs: list[Job], song_id: int | None, facts: SongFacts | None, *,
         songbook_page: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """A job as /jobs.json gives it; ``jobs`` is the whole queue. ``kind`` says what it is about: a song
    ("song"), a song's removal ("remove"), an export of a song's sheet ("export", which is no song's line: its
    ``songId`` is None), or a songbook ("songbook", which ``songbook`` names), whose ``songbook_page`` its line
    links once it is done; a sync with another caracole ("sync"), a push it sent, taken ("peer-push"), and a pull
    it asked for ("peer-pull"), no song's (``status.peer_kind``), a sync's ``details`` the Sync tab and the first two's
    ``steps``, ``count`` and ``outcome`` (``peer_outcome``) §5.3's. A song's job names it by its id (``songId``) and its identity key (``identity``, the
    job's key: ``song_of`` finds the song by it): songs.id has no AUTOINCREMENT, so once the newest song is
    removed the next one added gets its id again, and a page that knew the one by that id tells the other by its
    identity.

    Its ``line`` is as a song's line says it (``song_line``): Ready alone, and its sheet as ``sheet``, which the
    list of requests opens by the song's name. A lookup's ``steps`` and the step in hand, ``at`` and ``count``, are
    outcome.py's ``progress`` at ``now`` (None: the clock's): none once it ends Ready, nor for its first second."""
    from caracole.web.outcome import PEER_STEPS, progress
    from caracole.web.songbooks import songbook_of

    songbook = songbook_of(job.song_key)
    peer = peer_kind(job)
    kind = peer or (REDRAW_KIND if redraws(job) else "remove" if job.song_key.startswith(REMOVING) else "export"
                    if job.song_key.startswith((EXPORTING, READING)) else "songbook" if songbook is not None else "song")
    line = job_line(job, facts, ahead=ahead(jobs, job), songbook_page=songbook_page)
    if kind == REDRAW_KIND and job.state == "done":  # no song's: what its command said at its end
        line = redrawn(job)
    shown = song_line(line) if kind == "song" else line
    seen = {"id": job.id, "display": job.display or job.title, "songId": song_id, "kind": kind,
            "state": job.state, "fetching": job.fetching, "line": shown.as_json(),
            "details": SYNC_TAB if kind == "sync" else details_href(job.id)}
    if peer in ("sync", "peer-push", "index-merge"):  # its stages, each a step named as the
        # Requests tab names it, and once over what it took, gave and left (none for a job of no unit)
        seen["steps"] = [{"name": s.name, "label": PEER_STEPS.get(s.name, s.label), "state": s.state,
                          "detail": s.detail} for s in job.stages]
        seen["count"] = None
        seen["outcome"] = peer_outcome(job) if peer in ("sync", "peer-push") else None
    if kind == REDRAW_KIND:
        seen.update(redraw_progress(job))
    if shown is not line and line.link is not None:
        seen["sheet"] = line.link[1]
    if kind == "song":
        seen.update(progress(job, line, facts, now=now))
    if song_id is not None and songbook is None:
        seen["identity"] = song_key_of(job.song_key)
    if songbook is not None:
        seen["songbook"] = songbook
    return seen


REDRAW_KIND = "redraw"  # the view's kind of a Redraw (web/pages_routes.py), the phone's PhoneKinds.REDRAW's word


def redraws(job: Job) -> bool:
    """Whether a job is a Redraw of every sheet (``caracole render --redraw --progress``, pages_routes.py)."""
    args = tuple(job.steps[0].args) if job.steps else ()
    return args[:2] == REDRAW_COMMAND and "--progress" in args


def redraw_progress(job: Job) -> dict[str, Any]:
    """A Redraw's progress as the library page follows it (library.js, at its foot where it asked): its one step,
    ``steps``, with how far it has got as numbers (``done`` of ``total``, its stage's, None before it counts any), the
    step in hand (``at``) and its count in words, ``count``, "120 / 312 sheets redrawn" (None before it counts any);
    the phone's JobViews gives its own Redraw's alike."""
    stage = next((s for s in job.stages if s.name == "redraw"), None)
    state = stage.state if stage is not None else "waiting"
    done, total = (stage.done, stage.total) if stage is not None else (None, None)
    counted = done is not None and total is not None
    return {"steps": [{"name": "Sheets", "state": state, "done": done, "total": total}], "at": 0,
            "count": f"{done:,} / {total:,} sheet{'' if total == 1 else 's'} redrawn" if counted else None}


def redrawn(job: Job) -> Line:
    """A Redraw's line once it is done: its stage's last words ("Sheets redrawn · 312 songs"), as the phone's
    PhoneKinds.REDRAW says its own."""
    stage = next((s for s in job.stages if s.name == "redraw"), None)
    return Line("ready", stage.detail if stage is not None and stage.detail else "Done")


def peer_outcome(job: Job) -> dict[str, Any] | None:
    """What a sync or a take did, once it is over (None while it waits or runs): the units it took here (``taken``),
    gave there (``given``) and left as they were, each with why (``left``, ``status.changes_left``: a removal whose
    song is here is none), as its command said them (``Job.units``);
    how many units the two agree on now (``agreed``, its agree stage's count; None when it didn't agree), and the sites
    whose indexes it brought up to date (``indexed``: none on a computer, the phone's sync's); and, when its command
    said one at its end, its ``report`` (``Job.report``: whom it synced with, when, the parts and each index taken
    or given), for the Sync tab's summary, so the view of a job with none is as it was."""
    if job.active:
        return None
    agree = next((s for s in job.stages if s.name == "agree" and s.state == "done"), None)
    count = _AGREED.match(agree.detail.strip()) if agree is not None else None
    outcome = {"taken": [u for u, said, _ in job.units if said == "taken"],
               "given": [u for u, said, _ in job.units if said == "given"],
               "left": [[u, why] for u, why in changes_left(job)],
               "agreed": int(count[1]) if count else None, "indexed": []}
    if job.report is not None:
        outcome["report"] = job.report
    return outcome


def _songbooks(app: WebApp, conn: sqlite3.Connection, overrides: Overrides) -> dict[str, Any]:
    """The songbooks as the library page's Songbooks tab has them now (songbook_section.py), which its Select
    bar's menu follows too."""
    from caracole.songbook_section import songbooks_data

    return songbooks_data(conn, app.cfg, overrides)


def song_of(app: WebApp, conn: sqlite3.Connection, overrides: Overrides | None,
            job: Job) -> tuple[int | None, SongFacts | None]:
    """The id of the job's song, and what its line needs to know of it; None while the library has
    no such song.

    A fetch that is over and left no sheet is "Not found" only if it looked the
    song up during the job (``ug.fetch.checked_since``): a cooldown, a block, a
    spent budget or an error looks nothing up, and the song isn't missing; for the
    Requests tab, it says whether that fetch asked Ultimate Guitar at all
    (``asked_ug``: not for a song the offline index lacks whose artist's page isn't
    known) and what the local indexes have of the song elsewhere
    (``outcome.elsewhere``). Make this my version (``jobs.EXPORTING``) is about the
    song its job names (``Job.song_id``) and is none of its requests: no id. A job
    that is over doesn't change, so its answer is worked out once (``app._ended``),
    and kept while its song keeps its id: songs.id is given again once the newest
    song is removed, so an answer whose id is another song's now is worked out
    again (``_still_its``), never a next step that names that other song.
    """
    if peer_kind(job) is not None:  # a sync's, a take's or a pull's: no song's
        return None, None
    over = not job.active
    removal = job.song_key.startswith(REMOVING)
    if over:
        with app._ended_lock:
            ended = app._ended.get(job.id)
        if ended is not None and _still_its(conn, job, ended[0], removal):
            return ended
    from caracole.library_page import sheet_href
    from caracole.songs import find_song

    export = job.song_key.startswith((EXPORTING, READING))  # a change of the song's own: by its id
    song = _song_by_id(conn, job.song_id) if export else find_song(conn, song_key_of(job.song_key))
    facts = None
    if song is not None:
        ignored = song.status == "ignored" or (overrides is not None and song.key in overrides.ignore)
        sheet = sheet_href(app.cfg.library_dir, song)
        checked_now = asked_ug = False
        if over and job.fetching and not sheet and job.started_at is not None:
            from caracole.ug.fetch import checked_since

            asked_ug = checked_since(conn, song, job.started_at)
            checked_now = asked_ug or (bool(job.stages) and _nothing_to_ask(conn, song, overrides))
        picker = None
        if song.review and not ignored:
            from caracole.review import candidates_of

            picker = f"review?song={song.id}" if candidates_of(song) else None  # the card's, or its page
        picked = overrides is not None and song.key in overrides.lacuerda and song.lacuerda_checked_at is None
        sheet_from = _sheet_from(conn, song) if sheet and job.stages else ""
        elsewhere = None
        if over and job.fetching and not sheet and not song.review and not ignored:
            from caracole.web.outcome import elsewhere as other_sites

            elsewhere = other_sites(conn, app.cfg, song, job, datetime.now(UTC))
        facts = SongFacts(sheet=sheet, review=bool(song.review), not_found=song.match_decision == "not_found",
                          checked_now=checked_now, ignored=ignored, picker=picker, lacuerda=picked,
                          elsewhere=elsewhere, asked_ug=asked_ug, sheet_from=sheet_from)
    # A removal's song is gone once it is done: the job knows which it was.
    answer = (None if export else song.id if song is not None else job.song_id if removal else None, facts)
    if over and overrides is not None:  # with overrides.toml unreadable, "ignored" isn't known
        with app._ended_lock:
            app._ended[job.id] = answer
    return answer


def _still_its(conn: sqlite3.Connection, job: Job, song_id: int | None, removal: bool) -> bool:
    """Whether the id a finished job's answer names is still its song's: none, the song of the job's key, or, for a
    removal, no song at all (the one it removed)."""
    if song_id is None:
        return True
    song = _song_by_id(conn, song_id)
    if song is None:
        return removal
    return song.key == song_key_of(job.song_key)


def _sheet_from(conn: sqlite3.Connection, song: Song) -> str:
    """Where the song's kept sheet came from, its site's tag ("UG", "LaCuerda": icons.py), for a lookup's Sheet step;
    "" without one."""
    from caracole.get import kept_sheet
    from caracole.icons import tag
    from caracole.versions import get_version

    kept = kept_sheet(conn, song)
    return tag(get_version(conn, kept.version_id).provider) if kept is not None else ""


def _song_by_id(conn: sqlite3.Connection, song_id: int | None) -> Song | None:
    from caracole.songs import get_song

    if song_id is None:
        return None
    try:
        return get_song(conn, song_id)
    except KeyError:
        return None


def forget_ended(app: WebApp, jobs: list[Job]) -> None:
    """Let go of the jobs the queue no longer remembers (``jobs``: the whole queue)."""
    kept = {job.id for job in jobs}
    with app._ended_lock:
        for job_id in [i for i in app._ended if i not in kept]:
            del app._ended[job_id]


def _songbook_page(conn: sqlite3.Connection, job: Job) -> str | None:
    """A songbook's change that is done: its songbook's page, for its line to open; None for any other job."""
    from caracole.web.songbooks import songbook_page

    return songbook_page(conn, job.song_key) if job.state == "done" else None


def _nothing_to_ask(conn: sqlite3.Connection, song: Song, overrides: Overrides | None) -> bool:
    """Whether Ultimate Guitar can't be asked about the song at all: the offline index doesn't have it, and
    its artist's UG page isn't known. ``caracole fetch --song`` refuses such a song; a lookup's sheet stage
    skips it, and what it lacks, UG lacks as far as caracole can tell: not found, not a wait."""
    from caracole.ug.fetch import artist_is_known

    return (song.match_decision == "not_found" and overrides is not None
            and not artist_is_known(conn, song, overrides))


def _job_ids(values: list[str] | None) -> frozenset[int] | None:
    """The jobs ``?jobs=N,M`` asks about (plain digits only, ``MAX_ASKED`` at most); None when the
    address asks about none in particular."""
    if values is None:
        return None
    ids: set[int] = set()
    for part in values[0].split(","):
        part = part.strip()
        if part.isascii() and part.isdigit() and len(part) <= 12 and len(ids) < MAX_ASKED:
            ids.add(int(part))
    return frozenset(ids)
