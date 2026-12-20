"""What a queued request's line (/jobs.json, jobs_routes.view) and the Journal (/requests.json, web/feed.py) count once
lookups run in a lane beside the queue (web/jobs.py ``JobQueue(lane=…)``): a lookup waits for the lookups before it,
any other request for every one before it and every lookup, and each says its place among those of its own place."""

from datetime import UTC, datetime

from caracole.web import jobs_routes
from caracole.web.feed import feed
from caracole.web.jobs import LANE, Job, JobQueue, Step, add_steps, lookup_steps
from caracole.web.status import job_line


class Runner:
    """Runs nothing: the jobs here are only placed, started (``_next``) and shown."""

    def __call__(self, args, emit):
        return 0


def requests(fed: dict, group: str) -> list[dict]:
    """The requests of one of the feed's groups (Now, Today, Earlier), in order; [] for a group not there."""
    return next((g["requests"] for g in fed["groups"] if g["name"] == group), [])


def by_id(fed: dict) -> dict[int, dict]:
    return {r["id"]: r for g in fed["groups"] for r in g["requests"]}


def add(queue: JobQueue, n: int) -> None:
    queue.submit(f"Add A - {n}", f"a|{n}", add_steps("A", str(n)), display=f"A - {n}")


def lookup(queue: JobQueue, n: int) -> None:
    queue.submit(f"Fetch B - {n}", f"b|{n}", lookup_steps("B", str(n)), fetching=True, display=f"B - {n}")


def scene(lane: int = LANE) -> JobQueue:
    """Five requests: 1 an add that runs, 2 a lookup that runs beside it, 3 a lookup waiting for a slot, 4 an add
    waiting in the queue, 5 a lookup after it; with ``lane`` 0, all five in the queue, 1 running."""
    queue = JobQueue(Runner(), lane=lane)
    add(queue, 1)
    assert queue._next(False).id == 1
    lookup(queue, 2)
    if lane:
        assert queue._next(True).id == 2
    lookup(queue, 3)
    add(queue, 4)
    lookup(queue, 5)
    return queue


def jobs_of(queue: JobQueue) -> dict[int, Job]:
    """The queue's snapshot by id; ``list(jobs_of(queue).values())`` is it newest first, as the routes give it."""
    return {job.id: job for job in queue.snapshot()}


def five(lane: int = LANE) -> dict[int, Job]:
    return jobs_of(scene(lane))


def test_a_lookup_waiting_for_a_slot_counts_the_lane_ahead_and_a_queued_request_the_lane_too():
    jobs = five()
    assert [jobs[n].lane for n in range(1, 6)] == [False, True, True, False, True]
    assert [jobs[n].state for n in range(1, 6)] == ["running", "running", "queued", "queued", "queued"]
    queue = list(jobs.values())
    assert [jobs_routes.view(jobs[n], queue, None, None)["line"]["text"] for n in (3, 5, 4)] == [
        "Queued · 1 request ahead", "Queued · 2 requests ahead", "Queued · 4 requests ahead"]


def test_queued_requests_say_their_place_in_their_lane_and_every_running_one_is_now():
    fed = feed(list(five().values()), {}, now=datetime.now(UTC))
    shown = by_id(fed)
    assert [shown[n]["says"]["text"] for n in (3, 5, 4)] == ["Queued · next", "Queued · 2nd",
                                                             "Queued · next, after the lookups"]
    assert [r["id"] for r in requests(fed, "Now")][:2] == [1, 2]  # every running one, in the order they were asked
    assert [shown[n]["says"]["text"] for n in (1, 2)] == ["Running", "Running"]
    assert fed["active"] == 5


def test_with_no_lane_every_request_counts_and_places_as_one_queue():
    jobs = five(lane=0)
    assert not any(job.lane for job in jobs.values())
    queue = list(jobs.values())
    assert [jobs_routes.view(jobs[n], queue, None, None)["line"]["text"] for n in (2, 3, 4, 5)] == [
        "Queued · 1 request ahead", "Queued · 2 requests ahead", "Queued · 3 requests ahead",
        "Queued · 4 requests ahead"]
    shown = by_id(feed(queue, {}, now=datetime.now(UTC)))
    assert [shown[n]["says"]["text"] for n in (2, 3, 4, 5)] == ["Queued · next", "Queued · 2nd", "Queued · 3rd",
                                                                "Queued · 4th"]


def test_the_queues_next_request_waits_for_the_lookups_and_is_next_once_they_are_over():
    queue = scene()
    add(queue, 6)
    shown = by_id(feed(list(jobs_of(queue).values()), {}, now=datetime.now(UTC)))
    assert [shown[n]["says"]["text"] for n in (4, 6)] == ["Queued · next, after the lookups", "Queued · 2nd"]
    with queue._lock:
        running = next(job for job in queue._jobs if job.id == 2)
    queue._run(running)  # the lookups over: 2, then 3 and 5 in their turn
    while (job := queue._next(True)) is not None:
        queue._run(job)
    jobs = jobs_of(queue)
    assert [jobs[n].state for n in range(1, 7)] == ["running", "done", "done", "queued", "done", "queued"]
    shown = by_id(feed(list(jobs.values()), {}, now=datetime.now(UTC)))
    assert [shown[n]["says"]["text"] for n in (4, 6)] == ["Queued · next", "Queued · 2nd"]


def test_a_requests_times_are_said_in_the_pages_one_form_in_the_servers_zone():
    # When it was asked, in its output, and when it ended, the day even for today: "3 Dec, 14:05" (stamps.said).
    from helpers.zones import local_zone

    job = Job(1, "Fetch Radiohead - Creep", "radiohead|creep", [Step("Looking up", ("get",), state="done")],
              state="done", display="Radiohead - Creep", queued_at=datetime(2026, 12, 3, 13, 5, tzinfo=UTC),
              finished_at=datetime(2026, 12, 3, 13, 6, tzinfo=UTC))
    with local_zone("Europe/Madrid"):
        fed = feed([job], {}, now=datetime(2026, 12, 3, 18, tzinfo=UTC))
    shown = by_id(fed)[1]
    assert shown["output"]["meta"] == "Fetch Radiohead - Creep · asked 3 Dec, 14:05"
    assert shown["when"] == {"stamp": "2026-12-03T13:06:00Z", "text": "3 Dec, 14:06"}


# --- what needs you, and what each request is about ------------------------------------------------------------------


def over(job_id: int, key: str, state: str, args: tuple[str, ...], *, day: int = 3, display: str = "") -> Job:
    ended = datetime(2026, 12, day, 10, job_id, tzinfo=UTC)
    return Job(job_id, display or key, key, [Step("Doing it", args, state=state, output=["error: It broke."])],
               state=state, display=display or key, queued_at=ended, started_at=ended, finished_at=ended)


def told(jobs: list[Job], **kw) -> dict:
    lines = {job.id: job_line(job, None) for job in jobs}
    return feed(jobs, lines, now=datetime(2026, 12, 3, 12, tzinfo=UTC), **kw)


def test_a_failure_that_offers_something_needs_you_until_a_later_request_for_the_same_thing_is_done():
    get = ("get", "--", "A", "B")
    first, second = over(1, "a|b", "failed", get, day=2), over(3, "c|d", "failed", ("get", "--", "C", "D"))
    fed = told([second, over(2, "e|f", "done", ("get", "--", "E", "F")), first])
    assert [g["name"] for g in fed["groups"]] == ["Needs you", "Today"]
    assert [r["id"] for r in requests(fed, "Needs you")] == [3, 1]  # newest first, yesterday's too, in no other group
    assert [r["id"] for r in requests(fed, "Today")] == [2]
    # Asked again: it stays while that waits, runs or fails too, and goes to its day once it is done.
    for state, where in (("queued", "Needs you"), ("running", "Needs you"), ("failed", "Needs you"),
                         ("cancelled", "Needs you"), ("done", "Earlier")):
        again = over(4, "a|b", state, get)
        assert 1 in [r["id"] for r in requests(told([again, first]), where)], state
    # An earlier one done says nothing of a later failure.
    assert [r["id"] for r in requests(told([over(5, "a|b", "failed", get), over(4, "a|b", "done", get)]),
                                      "Needs you")] == [5]


def test_a_failure_with_nothing_to_offer_belongs_to_its_day():
    fed = feed([over(1, "a|b", "failed", ("get", "--", "A", "B"))], {}, now=datetime(2026, 12, 3, 12, tzinfo=UTC))
    assert [g["name"] for g in fed["groups"]] == ["Today"]  # no outcome known: no Try again


def test_each_request_says_what_it_is_about_and_its_song_as_data_never_split_from_its_name():
    jobs = [over(1, "a - b|c", "done", ("get", "--progress", "--", "A - B", "C"), display="A - B - C"),
            over(2, "remove:a|b", "done", ("remove", "--yes", "--", "A - B"), display="A - B"),
            over(3, "transcribe:a|b", "done", ("transcribe", "--progress"), display="A - B"),
            over(4, "sync:http://x", "done", ("peer", "sync", "--progress", "http://x")),
            over(5, "songbook\x1fdelete\x1f--\x1fx", "done", ("songbook", "delete", "--", "x")),
            over(6, "lacuerda-search:x", "done", ("lacuerda", "--search=x")),
            over(7, "pages:redraw", "done", ("render", "--redraw", "--progress"))]
    shown = by_id(told(jobs[::-1], songs={3: ("A", "B")}))
    assert [shown[n]["about"] for n in range(1, 8)] == ["song", "remove", "lyrics", "sync", "songbook", "search", "pages"]
    assert shown[1]["song"] == {"artist": "A - B", "title": "C"}
    assert shown[3]["song"] == {"artist": "A", "title": "B"}  # the library's
    assert not any("song" in shown[n] for n in (2, 4, 5, 6, 7))  # a song gone, or of no song's: its display alone


def test_a_sheet_whose_search_found_no_video_that_fits_lists_them_each_with_its_form():
    from test_web_outcome import youtube_job

    job = youtube_job("failed", {"audio": ("failed", "no video fits; give it one")})
    assert "videos" not in by_id(feed([job], {}))[6]  # a request of before, or that searched nothing
    job.song_id = 7
    job.videos = [{"id": "dQw4w9WgXcQ", "title": "<b>Otra</b>", "channel": "Nick Cani", "length": "3:20",
                   "why": "another title"}]
    shown = by_id(feed([job], {}))[6]["videos"]
    [video] = shown["found"]
    href = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert (video["title"], video["channel"], video["length"], video["why"], video["href"]) == (
        "<b>Otra</b>", "Nick Cani", "3:20", "another title", href)
    assert (video["action"]["post"], video["action"]["fields"]) == (
        "/youtube", {"song": "7", "youtube": href, "identity": "nick cani/vikingos veganos"})
    job.song_id = None  # no song known: nothing to make it for
    assert "action" not in by_id(feed([job], {}))[6]["videos"]["found"][0]
    job.videos = []
    assert by_id(feed([job], {}))[6]["videos"] == {"said": "YouTube answered with no videos.", "found": []}
