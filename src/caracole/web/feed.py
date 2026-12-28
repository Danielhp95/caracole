"""The library page's Requests tab, as data: every request the queue remembers, as library_assets/requests.js draws
it (``GET /requests.json``, jobs_routes.py).

Under **Needs you**, newest first, the finished requests that failed and still offer a next step (Try again, Compare
again), until a later request for the same thing (its ``song_key``) is done; then, in place of its day's. Under **Now**, the requests that run, in the order they were asked (the queue's one, and the lookups the lane runs
beside it), each with how long ago it started, its line and its steps (outcome.py's ``steps``, the chips the library
page draws under a song's line), and those queued under them in order, each with its place ("Queued · next", "Queued ·
2nd": a lookup's among the lookups queued in the lane, any other's among the queue's, ``Job.lane``; the queue's next
"Queued · next, after the lookups" while a lookup runs or waits, which goes first, ``AFTER_LOOKUPS``) and Cancel
(``POST /jobs/cancel``); then the finished ones, newest first under **Today** and
**Earlier** (by when each ended, in the server's local time zone), each with its outcome (outcome.py's
``Outcome``: a word in its tone, a reason, its next step and the one beside it), a lookup's or a sheet from a
YouTube video's steps as it left them, right after the reason (outcome.py's ``lists_steps``: one that started), and
when it ended ("3 Dec, 14:05", stamps.said: the pages' one form, in the server's zone). A next step is a link
(``href``) or a form the tab posts with the form token (``post`` and its ``fields``); the ones that are the
request's way on are ``primary`` (``PRIMARY``). A sheet from YouTube whose search answered no video that fits lists
those it did answer (``videos``: ``_videos``), each with why it was refused and a form that takes it.

Every request says what it is about (``about``: ``_about``, whose mark the tab draws) and, for a song's, the song as
data (``song``: its artist and its title, as its command or the library names them, never split out of its display).
It keeps what it ran (``output``): its title and when it was asked for ("3 Dec, 14:05", in the server's
time zone), a lookup's stages, each with its state and why, and each command it ran with its state; what each
command printed (``lines``) only for the requests the tab has opened (``opened``), so the answer the tab asks for
every second and a half while one runs stays small. A request that stopped only because its song needs a pick
first says so in its output ("Waits for a pick") rather than failed; its outcome's Pick opens the
picker's own page (``/review?song=ID``), and a song not found in the offline index gets what ``caracole search``
finds for it as a next step when its outcome has none that leads there.

The standard library, and outcome.py's words: no route, no database.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from caracole.stamps import said as said_at, stamp
from caracole.web.jobs import (
    AUDIO_KEEP,
    AUDIO_REMOVE,
    AUDIO_SHEET,
    EXPORTING,
    INDEX_READS,
    LYRICS_CLEAR,
    LYRICS_PICK,
    LYRICS_SEARCH,
    READING,
    REMOVING,
    TRANSCRIBE,
    YOUTUBE_SHEET,
)
from caracole.youtube_urls import watch_url

if TYPE_CHECKING:
    from caracole.web.jobs import Job, Stage, Step
    from caracole.web.outcome import Action, Chip, Outcome
    from caracole.web.pages import Pick
    from caracole.web.status import Line, SongFacts

STATE_TEXT = {"queued": "Queued", "running": "Running", "done": "Done", "failed": "Failed",
              "waiting": "Waiting", "skipped": "Skipped", "cancelled": "Cancelled", "interrupted": "Cut short"}
# What the Journal says of the videos a search answered, none of which fits its song (``_videos``)
NO_VIDEOS = "YouTube answered with no videos."
ONE_VIDEO = "YouTube answered with one video, and it doesn't fit."
SOME_VIDEOS = "YouTube answered with {n} videos, and none fits."
USE_VIDEO = "Use this one"
# The next steps that are the request's way on; the others (Try again, Ask by name…) are plain buttons.
PRIMARY = frozenset({"Open", "Pick", "Fetch from there", "Open songbook", "Search the catalogue"})
SEARCH = "Search the catalogue"
# What `caracole fetch --song` says of a song that needs review first (commands/fetch.py).
_NEEDS_REVIEW = "needs review first"
PICK_STAGE = "Not fetched: its UG sheet waits for the match. Pick it, with Fetch ticked, and we fetch it then."
PICK_STEP = "Not fetched: caracole fetch waits for the match. Pick it, with Fetch ticked, and we fetch it then."
# After the queue's next request's place while a lookup of the lane runs or waits: those go first (web/jobs.py).
AFTER_LOOKUPS = ", after the lookups"

# What a request is about (``about``), by how its key begins; a sync's is told by its command, any other is a song's.
ABOUT = ((REMOVING, "remove"), ("songbook\x1f", "songbook"), (LYRICS_SEARCH, "lyrics"), (LYRICS_PICK, "lyrics"),
         (LYRICS_CLEAR, "lyrics"), (TRANSCRIBE, "lyrics"), (YOUTUBE_SHEET, "sheet"), (AUDIO_SHEET, "sheet"),
         (AUDIO_KEEP, "sheet"), (AUDIO_REMOVE, "sheet"), (EXPORTING, "sheet"), (READING, "sheet"), ("pages:", "pages"),
         *((prefix, "search") for prefix in INDEX_READS))
_NAMES_ITS_SONG = ("add", "get", "versions")  # the commands whose words are a song's artist and title


def feed(jobs: list[Job], lines: Mapping[int, Line], *, outcomes: Mapping[int, Outcome] | None = None,
         facts: Mapping[int, SongFacts | None] | None = None, picks: Mapping[str, Pick] | None = None,
         songs: Mapping[int, tuple[str, str]] | None = None, opened: Collection[int] = (),
         now: datetime | None = None) -> dict[str, Any]:
    """Every request remembered (``jobs``, newest first), as the tab draws it: ``active``, how many wait or run (the
    tab's count), and ``groups``, Needs you, Now, Today and Earlier, each that has a request, with its ``requests``.

    ``lines`` are status.py's, by job id; ``outcomes`` outcome.py's for the finished ones (else read from their
    line); ``facts`` their songs' (where a lookup's sheet came from, running or over); ``picks`` the songs of finished
    requests that wait for a pick now, by song key (review_routes.py's ``picks_waiting``); ``songs``, the artist and
    title of each one's song in the library, for one whose command doesn't name them apart; ``opened``, the requests
    whose output comes with what each command printed; ``now``, the answer's time (the clock's).
    """
    from caracole.web.outcome import lists_steps, outcome, steps

    now = now or datetime.now(UTC)
    pending = _waiting_picks(jobs, picks or {})
    active = sorted((job for job in jobs if job.active), key=lambda job: (job.state != "running", job.id))
    queued = [job for job in active if job.state == "queued"]
    lookups = any(job.lane for job in active)  # the lane's go first: the queue's next waits for them
    groups: dict[str, list[dict[str, Any]]] = {"Needs you": [], "Now": [], "Today": [], "Earlier": []}
    for job in active:
        shown_job = (_running(job, lines.get(job.id), (facts or {}).get(job.id), now) if job.state == "running"
                     else _queued(job, [j for j in queued if j.lane == job.lane].index(job) + 1,
                                  after_lookups=lookups and not job.lane))
        groups["Now"].append(shown_job | _about(job, (songs or {}).get(job.id))
                             | {"output": _output(job, now, opened=job.id in opened)})
    today = now.astimezone().date()
    over = sorted((job for job in jobs if not job.active),
                  key=lambda job: (job.finished_at or job.queued_at, job.id), reverse=True)
    ends: dict[int, Outcome | None] = {}
    done: dict[str, int] = {}  # the newest request of each thing that is done
    for job in over:
        said = (outcomes or {}).get(job.id)
        if said is None and job.id in lines:
            said = outcome(job, lines[job.id])
        ends[job.id] = said
        if job.state == "done" and (said is None or said.tone != "failed"):
            done[job.song_key] = max(job.id, done.get(job.song_key, 0))
    for job in over:
        ended = (job.finished_at or job.queued_at).astimezone()
        pick = pending.get(job.id)
        picking = pick is not None and _waits_for_pick(job, pick)
        chips = steps(job, (facts or {}).get(job.id)) if lists_steps(job) else None
        shown_job = _finished(job, ends[job.id], ended, pick, chips, now)
        needs = shown_job["says"]["tone"] == "failed" and "actions" in shown_job and done.get(job.song_key, 0) < job.id
        groups["Needs you" if needs else "Today" if ended.date() == today else "Earlier"].append(
            shown_job | _about(job, (songs or {}).get(job.id))
            | {"output": _output(job, now, opened=job.id in opened, picking=picking)})
    return {"active": sum(job.active for job in jobs),
            "groups": [{"name": name, "requests": shown_jobs} for name, shown_jobs in groups.items() if shown_jobs]}


def _running(job: Job, line: Line | None, facts: SongFacts | None, now: datetime) -> dict[str, Any]:
    """The request that runs: its song, how long ago it started, its line, and its steps (outcome.steps), a running
    lookup's Sheet naming the site its song's sheet came from (``facts``)."""
    from caracole.web.outcome import steps

    shown_job = _head(job, "running", line.text if line is not None else STATE_TEXT["running"])
    if job.started_at is not None:
        shown_job["ago"] = f"started {_ago(job.started_at, now)}"
    shown_job["steps"] = [chip.as_json() for chip in steps(job, facts)]
    return shown_job


def _queued(job: Job, place: int, *, after_lookups: bool = False) -> dict[str, Any]:
    """A request that waits: its place among those queued in its own place, the lane's or the queue's ("Queued ·
    next", "Queued · 3rd"; the queue's next, ``after_lookups`` while a lookup runs or waits, "Queued · next, after the
    lookups"), and Cancel, which takes it out of the queue."""
    said = f"Queued · {_ordinal(place)}" + (AFTER_LOOKUPS if after_lookups and place == 1 else "")
    shown_job = _head(job, "queued", said)
    shown_job["actions"] = [{"label": "Cancel", "post": "/jobs/cancel", "fields": {"job": str(job.id)},
                             "aria": f"Cancel {job.display or job.title}", "primary": False}]
    return shown_job


def _finished(job: Job, said: Outcome | None, ended: datetime, pick: Pick | None, chips: list[Chip] | None,
              now: datetime) -> dict[str, Any]:
    """A finished request: its outcome in a word, the reason, its steps as it left them (``chips``: None for a request
    whose steps aren't listed), its next steps and when it ended ("3 Dec, 14:05", today's too)."""
    if said is None:
        shown_job = _head(job, job.state, STATE_TEXT.get(job.state, job.state))
        actions: list[dict[str, Any]] = []
    else:
        shown_job = _head(job, said.tone, said.word)
        if said.reason:
            shown_job["reason"] = said.reason
        actions = [a for a in (_action(said.action), _action(said.also, primary=False)) if a is not None]
    if chips is not None:
        shown_job["steps"] = [chip.as_json() for chip in chips]
    if job.videos is not None:
        shown_job["videos"] = _videos(job, job.videos)
    if pick is not None and pick.search:  # a song the index didn't match: what caracole search finds, if not there
        href = f"/review?song={pick.song_id}"
        if not any(a.get("href") == href for a in actions):
            actions.append({"label": SEARCH, "href": href, "primary": False})
    if actions:
        shown_job["actions"] = actions
    shown_job["when"] = {"stamp": stamp(ended), "text": said_at(ended, now)}
    return shown_job


def _videos(job: Job, videos: list[dict[str, str]]) -> dict[str, Any]:
    """The videos YouTube answered a sheet's search with, none of which fits (``Job.videos``): what is said of them,
    and each with its address, made of its id, why it was refused and its Use this one: ``POST /youtube`` of the song
    with that video, as its card's Make a sheet posts a pasted one; none for a request of no song known."""
    said = NO_VIDEOS if not videos else ONE_VIDEO if len(videos) == 1 else SOME_VIDEOS.format(n=len(videos))
    found: list[dict[str, Any]] = []
    for video in videos:
        href = watch_url(video["id"])
        entry: dict[str, Any] = {"title": video["title"] or href, "channel": video["channel"],
                                 "length": video["length"], "why": video["why"], "href": href}
        if job.song_id is not None and job.song_key.startswith(YOUTUBE_SHEET):
            entry["action"] = {"label": USE_VIDEO, "post": "/youtube",
                               "fields": {"song": str(job.song_id), "youtube": href,
                                          "identity": job.song_key.removeprefix(YOUTUBE_SHEET)},
                               "aria": f"{USE_VIDEO}: {entry['title']}", "primary": False}
        found.append(entry)
    return {"said": said, "found": found}


def _head(job: Job, tone: str, text: str) -> dict[str, Any]:
    return {"id": job.id, "display": job.display or job.title, "state": job.state,
            "says": {"tone": tone, "text": text}}


def _about(job: Job, song: tuple[str, str] | None) -> dict[str, Any]:
    """What a request is about (``about``: "song", "sync", or ``ABOUT``'s) and the song it names (``song``: its artist
    and title apart, its command's words, else ``song``, the library's), none for one of no song's."""
    from caracole.web.status import peer_kind

    about = ("sync" if peer_kind(job) is not None
             else next((name for prefix, name in ABOUT if job.song_key.startswith(prefix)), "song"))
    named = song
    for step in job.steps:
        if step.args[:1] and step.args[0] in _NAMES_ITS_SONG and "--" in step.args:
            words = step.args[step.args.index("--") + 1:]
            if len(words) == 2:
                named = (words[0], words[1])
                break
    shown: dict[str, Any] = {"about": about}
    if named is not None:
        shown["song"] = {"artist": named[0], "title": named[1]}
    return shown


def _action(a: Action | None, *, primary: bool = True) -> dict[str, Any] | None:
    """A next step as the tab draws it: a link, or a form it posts with the form token; None for none. ``primary``:
    drawn as the request's way on when it is one (``PRIMARY``); the one beside it is a plain button."""
    if a is None or (a.post is None and a.href is None):
        return None
    shown_action: dict[str, Any] = {"label": a.label, "primary": primary and a.label in PRIMARY}
    if a.post is not None:
        shown_action |= {"post": a.post, "fields": dict(a.fields)}
    else:
        shown_action["href"] = a.href
    return shown_action


def _output(job: Job, now: datetime, *, opened: bool, picking: bool = False) -> dict[str, Any]:
    """What the request ran: its title and when it was asked for, a lookup's stages, and each command with how it
    went; with ``opened``, what each printed (``lines``, those before them counted in their first). ``picking``: it
    stopped only because the song needs a pick first (``_waits_for_pick``), so its fetch waits for one rather than
    failed."""
    meta = f"{job.title} · asked {said_at(job.queued_at, now)}"
    if job.note:
        meta += f" · {job.note}"
    if job.seconds_to_sheet is not None:
        meta += f" · sheet readable after {job.seconds_to_sheet:.1f} s"
    output: dict[str, Any] = {"meta": meta, "opened": opened,
                              "stages": [_stage(s, picking=picking and s.name == "sheet" and s.state == "skipped")
                                         for s in job.stages],
                              "steps": [_step(step, opened=opened, picking=picking and step.state == "failed")
                                        for step in job.steps]}
    return output


def _stage(stage: Stage, *, picking: bool = False) -> dict[str, Any]:
    """A lookup's stage: its label, how it went and why; with ``picking``, the sheet that waits for a pick."""
    shown_stage: dict[str, Any] = {"label": stage.label, "badge": _badge(stage.state, picking=picking)}
    if picking:
        shown_stage["note"] = PICK_STAGE
    if stage.detail:
        shown_stage["detail"] = stage.detail
    return shown_stage


def _step(step: Step, *, opened: bool, picking: bool = False) -> dict[str, Any]:
    """A command it ran: its label, how it went and, ``opened``, the last lines it printed; with ``picking``, the
    fetch that waits for a pick: a note before its error."""
    shown_step: dict[str, Any] = {"label": step.label, "badge": _badge(step.state, picking=picking)}
    if picking:
        shown_step["note"] = PICK_STEP
    if opened:
        shown_step["lines"] = ([f"… {step.dropped} earlier lines"] if step.dropped else []) + list(step.output)
    return shown_step


def _badge(state: str, *, picking: bool = False) -> dict[str, str]:
    if picking:
        return {"tone": "review", "text": "Waits for a pick"}
    return {"tone": state, "text": STATE_TEXT.get(state, state)}


def _ago(then: datetime, now: datetime) -> str:
    seconds = max(0, int((now - then).total_seconds()))
    if seconds < 60:
        return f"{seconds} s ago"
    if seconds < 3600:
        return f"{seconds // 60} min ago"
    return f"{seconds // 3600} h ago"


def _ordinal(n: int) -> str:
    """A queued request's place: "next", then "2nd", "3rd", "4th"…"""
    if n <= 1:
        return "next"
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _waiting_picks(jobs: list[Job], picks: Mapping[str, Pick]) -> dict[int, Pick]:
    """The newest finished request of each song that waits for a pick now, and its song's pick."""
    pending: dict[int, Pick] = {}
    seen: set[str] = set()
    for job in jobs:  # newest first
        if job.song_key in seen:
            continue
        seen.add(job.song_key)
        pick = picks.get(job.song_key)
        if not job.active and pick is not None:
            pending[job.id] = pick
    return pending


def _waits_for_pick(job: Job, pick: Pick | None) -> bool:
    """Whether a finished request stopped only because its song needs a pick first: the one step that failed is its
    ``caracole fetch --song``, which refused the song as needing review, or, for a lookup (one ``caracole get``,
    Fetch it now's), its sheet stage was skipped; and the song has a picker (``pick``). Fetch it now is ticked by
    default, so a request whose match found only candidates ends this way."""
    if pick is None or pick.search:
        return False
    if job.stages:
        return job.state == "done" and any(s.name == "sheet" and s.state == "skipped" for s in job.stages)
    if job.state != "failed":
        return False
    failed = [step for step in job.steps if step.state == "failed"]
    return (len(failed) == 1 and failed[0].args[:1] == ("fetch",)
            and any(_NEEDS_REVIEW in line for line in failed[0].output))
