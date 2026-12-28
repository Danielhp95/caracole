"""caracole/web/status.py: the one line a request shows, on its card and on /jobs."""

from caracole.web.jobs import Job, Step
from caracole.web.status import Line, SongFacts, details_href, job_line, song_line

FETCH = [("Adding to the library", ("add", "--", "Radiohead", "Creep")),
         ("Matching", ("match",)),
         ("Fetching from UG", ("fetch", "--song=Radiohead - Creep")),
         ("Making the PDF", ("render",))]


def job(state="queued", steps=FETCH, *, fetching=True, states=None, outputs=None, job_id=3):
    made = [Step(label, args) for label, args in steps]
    for step, s in zip(made, states or []):
        step.state = s
    for step, out in zip(made, outputs or []):
        step.output = list(out)
    return Job(job_id, "Fetch Radiohead - Creep", "radiohead/creep", made, fetching=fetching, state=state)


READY = SongFacts(sheet="Radiohead/Creep/sheet.pdf")


def test_a_queued_request_says_how_many_wait_before_it():
    assert job_line(job(), None) == Line("queued", "Queued")
    assert job_line(job(), None, ahead=1) == Line("queued", "Queued · 1 request ahead")
    assert job_line(job(), None, ahead=3).text == "Queued · 3 requests ahead"


def test_a_running_request_says_its_running_steps_label_whatever_the_command():
    running = job("running", states=["done", "done", "running", "waiting"])
    assert job_line(running, None) == Line("running", "Fetching from UG")
    # A job of any other commands reads the same way: the label is the line.
    other = job("running", [("Searching every site", ("get", "Radiohead - Creep"))], states=["running"])
    assert job_line(other, None).text == "Searching every site"
    # Between two steps, the one about to run.
    between = job("running", states=["done", "waiting", "waiting", "waiting"])
    assert job_line(between, None).text == "Matching"


def test_a_removal_says_removing_while_it_runs_then_removed():
    from caracole.web.jobs import REMOVING, remove_steps

    def removal(state, states):
        made = job(state, remove_steps("Radiohead - Creep"), fetching=False, states=states)
        made.song_key = REMOVING + "radiohead/creep"
        return made

    assert job_line(removal("running", ["running"]), None) == Line("running", "Removing from the library")
    # Its song is gone once it is done: that is what it did, not a request that added the song.
    assert job_line(removal("done", ["done"]), None) == Line("removed", "Removed")
    failed = removal("failed", ["failed"])
    failed.steps[0].output = ["error: wanted.txt can't be read."]
    assert job_line(failed, None) == Line("failed", "wanted.txt can't be read.", details=details_href(3))


def test_a_songbook_change_links_its_page_once_made_or_added_to_only():
    # Made, or added to, the songbook's page is the next thing to open; moved, taken out of or renamed, the
    # songbook's own card, where its buttons are, shows it already: no link to repeat it.
    page = "_songbooks/Campfire/songbook.html"
    said = {}
    for action, args in [("make", ("Campfire", "Muse - Hysteria")), ("add", ("Campfire", "Muse - Hysteria")),
                         ("move", ("Campfire", "Muse - Hysteria", "2")), ("remove", ("Campfire", "Muse - Hysteria")),
                         ("rename", ("Picnic", "Campfire"))]:
        command = ("songbook", action, "--", *args)
        made = Job(4, action, "songbook\x1f" + "\x1f".join(command), [Step("Changing the songbook", command)],
                   state="done")
        made.steps[0].state = "done"
        line = job_line(made, None, songbook_page=page)
        said[action] = (line.text, line.link)
    assert said == {"make": ("Made", ("Open songbook", page)), "add": ("Added", ("Open songbook", page)),
                    "move": ("Moved", None), "remove": ("Taken out", None), "rename": ("Renamed", None)}


def test_a_done_request_whose_song_has_a_sheet_is_ready_with_a_link_to_it():
    done = job("done", states=["done"] * 4)
    assert job_line(done, READY) == Line("ready", "Ready", ("Open", "Radiohead/Creep/sheet.pdf"))
    # Asked only to add it, a song with a sheet already is ready too.
    added = job("done", FETCH[:1], fetching=False, states=["done"])
    assert job_line(added, READY).tone == "ready"


def test_a_songs_line_says_ready_alone_as_the_song_opens_its_sheet_itself():
    # On the library page, the song's line (its title, its Open) opens the sheet: its request's Ready has no link.
    # The requests page's outcome reads the line with its link (outcome.py: Open).
    done = job("done", states=["done"] * 4)
    assert song_line(job_line(done, READY)) == Line("ready", "Ready")
    # Any other line keeps its link: the next step is elsewhere.
    for line in (Line("review", "Needs your pick", ("Pick", "review?song=3")),
                 Line("missing", "Not on the sites", ("To-do page", "_todo.md")),
                 Line("ready", "Your version", ("Open", "a/b.html")),
                 Line("ready", "Made", ("Open songbook", "_songbooks/Campfire/songbook.html"))):
        assert song_line(line) == line


def test_a_done_fetch_without_a_sheet_says_why_and_never_calls_a_wait_a_miss():
    done = job("done", states=["done"] * 4)
    # Looked up during the request (its fetch finished, or its artist's page was read): UG has no sheet.
    assert job_line(done, SongFacts(checked_now=True)) == Line(
        "missing", "Not on the sites", ("To-do page", "_todo.md"))
    # A cooldown, a block, a spent budget or an error exits 0 and looks nothing up: it waits, it isn't missing.
    assert job_line(done, SongFacts()) == Line("waiting", "Not fetched yet", details=details_href(3))
    assert job_line(done, SongFacts(not_found=True)).tone == "waiting"  # an earlier match's word, not this fetch's
    assert job_line(done, SongFacts(review=True)) == Line(
        "review", "Needs your pick", ("To-do page", "_todo.md"))
    assert job_line(done, SongFacts(ignored=True)).text == "Ignored · overrides.toml"


def test_a_done_add_says_the_nightly_run_looks_for_it():
    added = job("done", FETCH[:1], fetching=False, states=["done"])
    assert job_line(added, SongFacts()) == Line("added", "Added · fetched tonight")
    assert job_line(added, None) == Line("added", "Added · fetched tonight")


def test_a_done_add_of_a_song_picked_on_lacuerda_says_tonights_run_gets_that_sheet():
    added = job("done", FETCH[:1], fetching=False, states=["done"])
    picked = SongFacts(not_found=True, lacuerda=True)
    assert job_line(added, picked) == Line("added", "Added · your LaCuerda pick comes tonight")
    # A review of the artist's own songs is still one; a pick LaCuerda had no sheet for is the usual add.
    assert job_line(added, SongFacts(review=True, lacuerda=True)).text == "Needs your pick"
    assert job_line(added, SongFacts(not_found=True)) == Line("added", "Added · fetched tonight")


def test_reading_a_lacuerda_artists_page_says_what_lacuerda_answered():
    from caracole.web.jobs import LACUERDA_ARTIST, lacuerda_artist_steps

    def read(said, state="done"):
        made = job(state, lacuerda_artist_steps("caifanes", "Caifanes"), fetching=False, states=[state],
                   outputs=[["<6>caracole.http: GET https://acordes.lacuerda.net/caifanes/", said]])
        made.song_key = LACUERDA_ARTIST + "caifanes"
        return made

    details = details_href(3)
    assert job_line(read("Read: LaCuerda's page of Caifanes lists 88 songs, in the index now."), None) == Line(
        "added", "Read: LaCuerda's page of Caifanes lists 88 songs, in the index now.")
    assert job_line(read("Not found: LaCuerda has no artist page for Caifanes."), None) == Line(
        "missing", "Not found: LaCuerda has no artist page for Caifanes.", details=details)
    failed = "Not read: LaCuerda failed (ConnectError: [Errno 111] Connection refused); nothing changed: try again later."
    assert job_line(read(failed), None) == Line("waiting", "Not read: LaCuerda failed.", details=details)
    cooling = "Not read: LaCuerda is cooling down after a block until 21 Oct 03:00; caracole won't ask it before then."
    assert job_line(read(cooling), None).text == "Not read: LaCuerda is cooling down after a block until 21 Oct 03:00."
    spent = "Not read: this hour's 60 lookup requests to LaCuerda are spent; ask again later."
    assert job_line(read(spent), None).text == "Not read: this hour's 60 lookup requests to LaCuerda are spent."
    assert job_line(read("something else"), None) == Line("added", "Done", details=details)  # an older caracole's


def test_a_failed_request_says_its_error_in_one_short_sentence_with_a_link_to_the_details():
    error = ('error: Ultimate Guitar lists Joaquín Sabina only by bare tab ids, which caracole can\'t see. Find '
             "the artist's page on UG, or one of their tab pages, and paste its address under [artist_url].")
    failed = job("failed", states=["done", "done", "failed", "skipped"],
                 outputs=[["Added"], [], ["Ultimate Guitar GET … → 200", error], []])
    line = job_line(failed, None)
    assert line == Line("failed", "Ultimate Guitar lists Joaquín Sabina only by bare tab ids, which caracole "
                                  "can't see.", details="#tab=requests&job=3")
    # Under systemd the log's lines start with their priority.
    journal = job("failed", states=["failed"], outputs=[["<3>error: wanted.txt can't be written."]])
    assert job_line(journal, None).text == "wanted.txt can't be written."


def test_a_fetch_that_fails_on_a_song_in_review_or_not_found_says_so_not_the_commands_words():
    # `caracole fetch --song` refuses these (exit 1); its error is for a terminal, the line for the card.
    review = job("failed", states=["done", "done", "failed", "skipped"],
                 outputs=[[], [], ['error: "Radiohead - Creep" needs review first: run `caracole review`.'], []])
    assert job_line(review, SongFacts(review=True)) == Line(
        "review", "Needs your pick", ("To-do page", "_todo.md"), details=details_href(3))
    bare = job("failed", states=["done", "done", "failed", "skipped"],
               outputs=[[], [], ["error: Ultimate Guitar lists Obscure Band only by bare tab ids, which …"], []])
    assert job_line(bare, SongFacts(not_found=True)) == Line(
        "missing", "Not on the sites", ("To-do page", "_todo.md"), details=details_href(3))
    # Reviewed on its title alone (other artists' songs of it), it needs review too.
    assert job_line(bare, SongFacts(review=True)).tone == "review"
    # Any other failure, or a song that has its sheet, says the error.
    assert job_line(bare, SongFacts()).tone == "failed"
    assert job_line(bare, SongFacts(sheet="a/sheet.pdf", not_found=True)).tone == "failed"
    added = job("failed", FETCH[:1], fetching=False, states=["failed"], outputs=[["error: no"]])
    assert job_line(added, SongFacts(not_found=True)).tone == "failed"  # it fetched nothing


def test_a_song_in_review_with_candidates_links_to_its_picker_not_the_to_do_page():
    # Its picker (the card's, or /review?song=ID) answers the review: that is where to go next.
    picker = "review?song=7"
    review = job("failed", states=["done", "done", "failed", "skipped"],
                 outputs=[[], [], ['error: "Radiohead - Creep" needs review first: run `caracole review`.'], []])
    assert job_line(review, SongFacts(review=True, picker=picker)) == Line(
        "review", "Needs your pick", ("Pick", picker), details=details_href(3))
    done = job("done", states=["done"] * 4)
    assert job_line(done, SongFacts(review=True, picker=picker)) == Line(
        "review", "Needs your pick", ("Pick", picker))
    # A review without candidates has nothing to pick: its card's Drop the review answers it.
    assert job_line(done, SongFacts(review=True)).link == ("To-do page", "_todo.md")


def test_a_failure_without_an_error_line_names_its_step():
    crashed = job("failed", states=["done", "failed", "skipped", "skipped"], outputs=[[], ["Traceback …"]])
    assert job_line(crashed, None).text == "Matching failed."
    stopped = job("failed", states=["done", "skipped", "skipped", "skipped"])
    assert job_line(stopped, None).text == "Stopped before the end."


def test_a_long_error_is_cut_to_a_short_sentence():
    words = "error: " + " ".join(["word"] * 80)
    failed = job("failed", states=["failed"], outputs=[[words]])
    text = job_line(failed, None).text
    assert len(text) <= 160 and text.endswith("…") and " wor…" not in text


def test_a_line_as_json():
    assert Line("ready", "Ready", ("Open", "a/b.pdf")).as_json() == {
        "tone": "ready", "text": "Ready", "link": {"label": "Open", "href": "a/b.pdf"}, "details": None}
    assert Line("queued", "Queued").as_json() == {"tone": "queued", "text": "Queued", "link": None,
                                                    "details": None}
    # Details: the request's output in the library page's Requests tab, after the line's own link.
    assert Line("failed", "No.", details="#tab=requests&job=2").as_json()["details"] == "#tab=requests&job=2"


# --- a lookup: one `caracole get`, its stages on the line -------------------------------------------


def lookup_job(state="running", stages=None):
    from caracole.web.jobs import JobQueue, lookup_steps

    queue = JobQueue(lambda args, emit: 0)
    made, _ = queue.submit("Fetch Radiohead - Creep", "radiohead/creep", lookup_steps("Radiohead", "Creep"),
                           fetching=True)
    made.state = state
    made.steps[0].state = {"queued": "waiting", "running": "running"}.get(state, state)
    for stage in made.stages:
        stage.state, stage.detail = (stages or {}).get(stage.name, ("waiting", ""))
    return made


def test_a_running_lookup_says_its_running_stage_as_a_steps_label_would():
    # One `caracole get` does what match, fetch and render did: the card still says which part runs.
    assert job_line(lookup_job(), SongFacts()) == Line("running", "Finding the song")
    assert job_line(lookup_job(), None) == Line("running", "Adding to the library")  # a song new to the library
    sheet = lookup_job(stages={"song": ("done", "in the library"), "match": ("done", "matched to radiohead/creep"),
                               "sheet": ("running", "")})
    assert job_line(sheet, None) == Line("running", "Fetching from UG")
    pdf = lookup_job(stages={"song": ("done", ""), "match": ("done", ""), "sheet": ("done", ""),
                             "pdf": ("running", "")})
    assert job_line(pdf, None).text == "Making the PDF"
    lyrics = lookup_job(stages={name: ("done", "") for name in ("song", "match", "sheet", "pdf")})
    assert job_line(lyrics, None).text == "Fetching lyrics"  # between two: the one about to run


def test_a_lookups_sheet_stage_says_lacuerda_while_it_asks_lacuerda_for_the_sheet():
    # The sheet you picked on LaCuerda, or LaCuerda's when Ultimate Guitar has none, comes from LaCuerda: the line
    # says so (get.py's SHEET_FROM), and Ultimate Guitar's again once the stage turns to it.
    from caracole.get import SHEET_FROM

    before = {"song": ("done", "in the library"), "match": ("done", "matched to radiohead/creep")}
    lacuerda = lookup_job(stages={**before, "sheet": ("running", SHEET_FROM["lacuerda"])})
    assert job_line(lacuerda, None) == Line("running", "Fetching from LaCuerda")
    back = lookup_job(stages={**before, "sheet": ("running", SHEET_FROM["ug"])})
    assert job_line(back, None) == Line("running", "Fetching from UG")


def test_a_lookup_remaking_a_songbook_names_it():
    done = {name: ("done", "") for name in ("song", "match", "sheet", "pdf", "lyrics", "ug", "lacuerda", "gtptabs",
                                              "pages")}
    remaking = lookup_job(stages={**done, "songbooks": ("running", "Campfire")})
    assert job_line(remaking, None).text == "Remaking songbook Campfire"


def test_a_lookup_waiting_for_the_lock_says_so():
    waiting = lookup_job(stages={"song": ("running", "waiting for the library (pid 42: run); a fetch goes first "
                                                     "at its next pause")})
    assert job_line(waiting, None).text == "Waiting for the library"


def test_a_refused_lookup_says_why_in_its_stages_words():
    refused = lookup_job("failed", stages={
        "song": ("failed", "Radiohead - Creep is ignored in overrides.toml: take it out of [ignore] to look it up"),
        "match": ("skipped", "")})
    assert job_line(refused, None) == Line(
        "failed", "Radiohead - Creep is ignored in overrides.toml: take it out of [ignore] to look it up.",
        details=details_href(1))


# --- a sheet from a YouTube video ------------------------------------------------------------------------


def youtube_job(state="running", stages=None):
    from caracole.web.jobs import YOUTUBE_SHEET, Stage, youtube_sheet_steps
    from caracole.youtube_sheet import STAGES

    said = stages or {}
    made = [Step(label, tuple(args)) for label, args in
            youtube_sheet_steps("Nick Cani - Vikingos veganos", "https://www.youtube.com/watch?v=lzN7Thn3FV4")]
    if state != "running":
        made[0].state = "done" if state == "done" else "failed"
    return Job(5, "YouTube sheet", YOUTUBE_SHEET + "nick cani/vikingos veganos", made, state=state,
               display="Nick Cani - Vikingos veganos",
               stages=[Stage(name, label, *said.get(name, ("waiting", ""))) for name, label in STAGES])


def test_a_sheet_from_youtube_says_its_running_stage():
    lines = {"song": "Adding to the library", "audio": "Getting the audio",
             "lyrics": "Fetching lyrics", "chords": "Working out the chords",
             "pdf": "Making the PDF"}
    for name, text in lines.items():
        assert job_line(youtube_job(stages={name: ("running", "")}), None) == Line("running", text)
    waiting = youtube_job(stages={"song": ("running", "waiting for the library (pid 9: run)")})
    assert job_line(waiting, None).text == "Waiting for the library"


def test_a_sheet_from_youtube_is_ready_once_its_chords_are_made():
    every = {"song": ("done", ""), "audio": ("done", "downloaded"), "lyrics": ("done", "found, timed"),
             "chords": ("done", "chords over the lyrics"), "pdf": ("done", "made"), "pages": ("done", "")}
    sheet = SongFacts(sheet="Nick%20Cani/Vikingos%20veganos/sheet%20%28auto%29.html")
    assert job_line(youtube_job("done", every), sheet) == Line("ready", "Ready", ("Open", sheet.sheet))
    # An auto sheet of an earlier video, kept while YouTube cooled down: no new sheet, so not Ready.
    waited = every | {"audio": ("skipped", "YouTube is paused after a block, until 2026-10-30 20:00 UTC"),
                      "chords": ("skipped", "no audio")}
    assert job_line(youtube_job("done", waited), sheet) == Line("waiting", "Not made yet", details=details_href(5))
    failed = youtube_job("failed", every | {"audio": ("failed", "can't download this video; try another")})
    assert job_line(failed, None) == Line("failed", "can't download this video; try another.", details=details_href(5))


# --- a song's lyrics transcribed from its audio ---------------------------------------------------------------


def transcribe_job(state="running", stages=None):
    from caracole.transcribe_job import STAGES
    from caracole.web.jobs import TRANSCRIBE, Stage, transcribe_steps

    said = stages or {}
    made = [Step(label, tuple(args)) for label, args in transcribe_steps("Nick Cani - Vikingos veganos")]
    if state != "running":
        made[0].state = "done" if state == "done" else "failed"
    return Job(8, "Lyrics from the audio: Nick Cani - Vikingos veganos", TRANSCRIBE + "nick cani/vikingos veganos",
               made, state=state, display="Nick Cani - Vikingos veganos",
               stages=[Stage(name, label, *said.get(name, ("waiting", ""))) for name, label in STAGES])


def test_a_transcription_says_its_running_stage():
    song = SongFacts()  # a song of the library: a transcription never adds one
    lines = {"song": "Finding the song", "vocals": "Finding where the singing is",
             "words": "Transcribing the lyrics", "chords": "Working out the chords", "pdf": "Making the PDF",
             "pages": "Writing the library page"}
    for name, text in lines.items():
        assert job_line(transcribe_job(stages={name: ("running", "")}), song) == Line("running", text)
    waiting = transcribe_job(stages={"song": ("done", "in the library"),
                                     "vocals": ("running", "waiting for the library (pid 9: run)")})
    assert job_line(waiting, song).text == "Waiting for the library"


def test_a_long_stage_says_how_far_it_is_on_the_line():
    # The models take minutes (half an hour on a CPU): a line that never moves reads as no progress. The long stages
    # (status.LONG_STAGES) put what they say while they run after their line; any other stage's running words stay
    # its own, and a wait for the library is said as ever.
    from caracole.web.status import LONG_STAGES

    assert LONG_STAGES == ("audio", "vocals", "words", "chords", "index", "mirror", "merge", "render")
    song = SongFacts()
    said = {"vocals": "2 of ~12 min", "words": "1:20 of 3:45",
            "chords": "finding the beats"}
    lines = {"vocals": "Finding where the singing is · 2 of ~12 min",
             "words": "Transcribing the lyrics · 1:20 of 3:45",
             "chords": "Working out the chords · finding the beats"}
    for name, text in lines.items():
        assert job_line(transcribe_job(stages={name: ("running", said[name])}), song) == Line("running", text)
    assert job_line(youtube_job(stages={"song": ("done", ""), "audio": ("running", "downloading the video's audio")}),
                    song).text == "Getting the audio · downloading the video's audio"
    assert job_line(youtube_job(stages={"lyrics": ("running", "from LRCLIB")}), song).text == "Fetching lyrics"
    waiting = transcribe_job(stages={"vocals": ("running", "waiting for the library (pid 9: run)")})
    assert job_line(waiting, song).text == "Waiting for the library"
    # Between two stages, the next one's line, with nothing it said yet.
    assert job_line(transcribe_job(stages={"song": ("done", "in the library"), "vocals": ("done", "sung")}),
                    song).text == "Transcribing the lyrics"


def test_a_syncs_take_s_and_a_merges_long_stages_say_what_they_do_on_the_line():
    # The stages other lanes give running words to (a sync's and an import's indexes, the phone's mirror, a take's
    # and an import's pages, an index merge): their line says them as a transcription's does.
    from test_web_sync import peer_job

    from caracole.web.jobs import Stage
    from caracole.web.status import _stage_line

    sync = peer_job("sync", "running", {"compare": ("done", "4 differences"), "take": ("done", "took 1"),
                                        "give": ("done", "gave 1"), "agree": ("done", "12 units"),
                                        "index": ("running", "taking 2, giving 1")})
    assert job_line(sync, None).text == "Updating the site catalogues · taking 2, giving 1"
    take = peer_job("peer-push", "running", {"check": ("done", "1 change"), "take": ("done", "took 1"),
                                             "render": ("running", "12 of 20 songs")})
    assert job_line(take, None).text == "Making pages of what was taken · 12 of 20 songs"
    merge = peer_job("index-merge", "running", {"merge": ("running", "Ultimate Guitar · 600,000 of 1,367,059 tabs")})
    assert job_line(merge, None).text == ("Merging the other caracole's catalogue pages · Ultimate Guitar · 600,000 of "
                                          "1,367,059 tabs")
    mirror = [Stage("compare", "Comparing", "done"), Stage("mirror", "Copying", "running", "120 of 640 pages")]
    assert _stage_line(mirror) == "Copying the computer's pages · 120 of 640 pages"
    assert job_line(peer_job("sync", "running", {"index": ("running", "")}), None).text == "Updating the site catalogues"


def test_it_is_ready_once_its_chords_are_made():
    every = {"song": ("done", "in the library"), "vocals": ("done", "sung from 9.3 s, 4 stretches"),
             "words": ("done", "212 words in 31 lines (es), 3 dropped"),
             "chords": ("done", "chords over the transcribed lyrics"), "pdf": ("done", "made"),
             "pages": ("done", "")}
    sheet = SongFacts(sheet="Nick%20Cani/Vikingos%20veganos/sheet%20%28auto%29.pdf")
    assert job_line(transcribe_job("done", every), sheet) == Line("ready", "Ready", ("Open", sheet.sheet))
    # The song's auto sheet of before (chords only): no chords made over the words, so not Ready.
    unmade = every | {"chords": ("skipped", "no transcript")}
    assert job_line(transcribe_job("done", unmade), sheet) == Line("waiting", "Not made yet", details=details_href(8))
    failed = transcribe_job("failed", every | {"words": ("failed", "no singing heard"),
                                               "chords": ("skipped", "no transcript")})
    assert job_line(failed, sheet) == Line("failed", "no singing heard.", details=details_href(8))
    gpu = transcribe_job("failed", every | {"words": ("failed", "the GPU failed: CUDA out of memory"),
                                            "chords": ("skipped", "no transcript")})
    assert job_line(gpu, sheet).text == "the GPU failed: CUDA out of memory."


def test_a_caracole_with_no_to_do_page_says_the_same_line_with_no_link_to_it():
    # The phone has no to-do page (todo=None): a Not found or a Needs review with no candidates says the same words,
    # with nothing to open; its picker's link stays, and the to-do page is the computer's default.
    done = job("done", states=["done"] * 4)
    assert job_line(done, SongFacts(review=True), todo=None) == Line("review", "Needs your pick")
    assert job_line(done, SongFacts(review=True, picker="review?song=7"), todo=None).link == (
        "Pick", "review?song=7")
    assert job_line(done, SongFacts(checked_now=True), todo=None) == Line("missing", "Not on the sites")
    bare = job("failed", states=["done", "done", "failed", "skipped"], outputs=[[], [], ["error: no"], []])
    assert job_line(bare, SongFacts(not_found=True), todo=None) == Line("missing", "Not on the sites",
                                                                        details=details_href(3))
    assert job_line(bare, SongFacts(review=True), todo=None) == Line("review", "Needs your pick",
                                                                     details=details_href(3))
    assert job_line(done, SongFacts(checked_now=True), todo="_todo.md") == job_line(done, SongFacts(checked_now=True))
    assert job_line(done, SongFacts(checked_now=True), todo="elsewhere.md").link == ("To-do page",
                                                                                     "elsewhere.md")


def test_an_import_of_a_file_is_a_sync_and_says_its_stages_and_once_over_synced():
    from caracole.commands.peer import PEER_IMPORT_STAGES
    from caracole.web.jobs import JobQueue
    from caracole.web.status import peer_kind

    queue = JobQueue(lambda args, say: 0)
    shown = "Sync with a file from Desk"
    args = ("peer", "import", "--yes", "--progress", "--compared=" + "0" * 64, "--",
            "/state/peer/import-0123456789abcdef")
    made, _ = queue.submit(shown, "import:0123456789abcdef", [(shown, args)], display=shown, join=False)
    assert peer_kind(made) == "sync"
    assert [(s.name, s.label) for s in made.stages] == list(PEER_IMPORT_STAGES)
    made.state, made.stages[0].state = "running", "running"
    assert job_line(made, None).text == "Checking for changes since the compare"
    made.state = "done"
    for s in made.stages:
        s.state = "done"
    assert job_line(made, None) == Line("ready", "Synced")


# --- a song's lyrics searched under a name, and a record of it picked --------------------------------------------

YEREN = "孟维来 - 野人"


def lyrics_search_job(state="running", said=None):
    from caracole.web.jobs import LYRICS_SEARCH, lyrics_search_steps

    made = job(state, lyrics_search_steps(f"{YEREN} (官方MV)", YEREN), fetching=False, states=[
        {"running": "running", "done": "done", "failed": "failed"}[state]],
               outputs=[["Asked as 孟维来 - 野人 (its audio is 3:46); noted under [lyrics].", said]
                        if said else []])
    made.song_key = LYRICS_SEARCH + "孟维来/野人"
    return made


def test_a_lyrics_search_ends_in_its_last_lines_words():
    # No stages and no song: while it runs, its step's label; over, what its last line says, as LaCuerda's search's.
    assert job_line(lyrics_search_job(), None) == Line("running", f"Looking for lyrics under “{YEREN}”")
    details = details_href(3)
    searched = f"Searched: LRCLIB and AZLyrics list 3 records for “{YEREN}”."
    assert job_line(lyrics_search_job("done", searched), None) == Line("added", searched)
    nothing = f"Nothing found: LRCLIB, Megalobiz and AZLyrics list nothing for “{YEREN}”."
    assert job_line(lyrics_search_job("done", nothing), None) == Line("missing", nothing, details=details)
    waited = ("Not searched: LRCLIB failed (lrclib: 503: https://lrclib.net/api/search: busy); waiting out "
              "Megalobiz until 27 Nov 03:00; try again later.")
    assert job_line(lyrics_search_job("done", waited), None) == Line("waiting", "Not searched: LRCLIB failed.",
                                                                    details=details)
    failed = lyrics_search_job("failed", "error: The library's database can't be read.")
    assert job_line(failed, None) == Line("failed", "The library's database can't be read.", details=details)


def test_a_lyrics_searchs_line_is_never_cut_inside_the_quoted_name():
    # A name of its own with a bracket or a semicolon (the owner's "(Live)"): the quote is said whole; what follows
    # its closing quote is cut as ever.
    live = "Searched: LRCLIB lists 3 records for “Eagles - Hotel California (Live; 1994)”."
    assert job_line(lyrics_search_job("done", live), None) == Line("added", live)
    cut = "Nothing found: LRCLIB lists nothing for “A (B)” (its audio is 3:46); try again."
    assert job_line(lyrics_search_job("done", cut), None).text == "Nothing found: LRCLIB lists nothing for “A (B)”."


def lyrics_pick_job(state="running", stages=None, *, output=()):
    from caracole.lyrics_pick import STAGES
    from caracole.web.jobs import LYRICS_PICK, Stage, lyrics_pick_steps

    said = stages or {}
    made = [Step(label, tuple(args)) for label, args in lyrics_pick_steps(f"{YEREN} (官方MV)", "lrclib:28399373")]
    if state != "running":
        made[0].state = "done" if state == "done" else "failed"
    made[0].output = list(output)
    return Job(6, f"Lyrics for {YEREN} (官方MV)", LYRICS_PICK + "孟维来/野人", made, state=state,
               display=f"{YEREN} (官方MV)",
               stages=[Stage(name, label, *said.get(name, ("waiting", ""))) for name, label in STAGES])


TAKEN = {"song": ("done", "in the library; its last search's lrclib:28399373"),
         "lyrics": ("done", f"timed lyrics from LRCLIB: {YEREN} (野人, 3:46); in place of AZLyrics' plain lyrics"),
         "chords": ("done", "chords over the lyrics"), "pdf": ("done", "made"), "pages": ("done", "")}
OPEN = SongFacts(sheet="%E5%AD%9F%E7%BB%B4%E6%9D%A5/%E9%87%8E%E4%BA%BA/sheet%20%28auto%29.html")


def test_a_lyrics_pick_is_ready_once_its_lyrics_are_kept():
    lines = {"song": "Finding the song", "lyrics": "Fetching lyrics", "chords": "Working out the chords",
             "pdf": "Making the PDF", "pages": "Writing the library page"}
    for name, text in lines.items():
        assert job_line(lyrics_pick_job(stages={name: ("running", "")}), SongFacts()) == Line("running", text)
    assert job_line(lyrics_pick_job("done", TAKEN), OPEN) == Line("ready", "Ready", ("Open", OPEN.sheet))
    # Kept with no sheet to open (no audio, auto-chords not here): Ready all the same, its lyrics being what it did.
    alone = TAKEN | {"chords": ("skipped", "no audio to make an auto sheet from"), "pdf": ("skipped", "no sheet")}
    assert job_line(lyrics_pick_job("done", alone), SongFacts()) == Line("ready", "Ready")
    # The job failed after the keep (the chords, the PDF, info.json): failed, saying the lyrics are kept.
    chords = lyrics_pick_job("failed", TAKEN | {"chords": ("failed", "auto-chords can't read the audio"),
                                                "pdf": ("skipped", "no new lyrics")},
                             output=["Lyrics kept; the job failed after: auto-chords can't read the audio."])
    assert job_line(chords, OPEN) == Line("failed", "Lyrics kept; the job failed after: auto-chords can't read the "
                                                    "audio.", details=details_href(6))
    info = lyrics_pick_job("failed", TAKEN | {"lyrics": ("done", TAKEN["lyrics"][1] + "; info.json couldn't be "
                                                                 "written ([Errno 28] No space left on device)")},
                           output=["Lyrics kept; the job failed after: info.json couldn't be written ([Errno 28] "
                                   "No space left on device)."])
    assert job_line(info, OPEN).text == ("Lyrics kept; the job failed after: info.json couldn't be written ([Errno 28] "
                                         "No space left on device).")
    # Its output lost (an older server's history), the stage that failed still says why.
    assert job_line(lyrics_pick_job("failed", chords_stages := TAKEN | {"chords": ("failed", "auto-chords failed")}),
                    OPEN).text == "Lyrics kept; the job failed after: auto-chords failed."
    assert chords_stages["lyrics"][0] == "done"


def test_a_lyrics_pick_that_kept_none_is_not_kept():
    details = details_href(6)
    gone = TAKEN | {"lyrics": ("skipped", "LRCLIB's record 28399373 has no lyrics now; nothing kept"),
                    "chords": ("skipped", "no new lyrics"), "pdf": ("skipped", "no new lyrics")}
    # The record gone is an answer, never a wait: missing, as a search's Nothing found.
    assert job_line(lyrics_pick_job("done", gone), OPEN) == Line("missing", "Not kept", details=details)
    for said in ("waiting out LRCLIB until 27 Nov 03:00; nothing kept",
                 "LRCLIB turned us back (lrclib: 429: x); no asks until 27 Nov 03:00, nothing kept",
                 "LRCLIB failed (lrclib: 503: https://lrclib.net/api/get/28399373: busy); nothing kept"):
        state = "failed" if " failed (" in said else "skipped"
        kept_none = TAKEN | {"lyrics": (state, said), "chords": ("skipped", "no new lyrics"),
                             "pdf": ("skipped", "no new lyrics")}
        # An auto sheet of before is none of its doing: never Ready.
        assert job_line(lyrics_pick_job("done", kept_none), OPEN) == Line("waiting", "Not kept", details=details)
    # A refusal fails the job in its song stage's words.
    refused = lyrics_pick_job("failed", {"song": ("failed", "its last search is over a week old: search again")})
    assert job_line(refused, OPEN) == Line("failed", "its last search is over a week old: search again.",
                                           details=details)


def test_a_recording_kept_or_removed_says_so_whatever_sheet_the_song_has():
    from caracole.web.jobs import AUDIO_KEEP, AUDIO_REMOVE, audio_keep_steps, audio_remove_steps

    for key, steps, running, done in (
        (AUDIO_KEEP, audio_keep_steps(YEREN, "0123456789abcdef"), "Keeping the recording", "Recording kept"),
        (AUDIO_REMOVE, audio_remove_steps(YEREN), "Removing the recording", "Recording removed"),
    ):
        made = [Step(label, tuple(args), state="running") for label, args in steps]
        job = Job(9, f"…: {YEREN}", key + "孟维来/野人", made, state="running", display=YEREN)
        assert job_line(job, OPEN) == Line("running", running)
        job.state = made[0].state = "done"
        assert job_line(job, OPEN) == job_line(job, None) == Line("added", done)
        job.state = made[0].state = "failed"
        made[0].output = ["error: that upload is gone: it was left over an hour. Choose it again"]
        assert job_line(job, OPEN) == Line("failed", "that upload is gone: it was left over an hour.",
                                           details=details_href(9))


# --- a record picked for a song's lyrics taken back ---------------------------------------------------------------

CLEARED = ("Cleared the record you picked for 孟维来 - 野人 (官方MV) (lrclib 28399373); its lyrics from it dropped; every "
           "lyrics site is asked again under “孟维来 - 野人”, tonight or at a lookup.")


def lyrics_clear_job(state="running", output=()):
    from caracole.web.jobs import LYRICS_CLEAR, lyrics_clear_steps

    made = [Step(label, tuple(args)) for label, args in lyrics_clear_steps(f"{YEREN} (官方MV)")]
    made[0].state = {"running": "running", "done": "done", "failed": "failed"}.get(state, "waiting")
    made[0].output = list(output)
    return Job(8, f"Clear the lyrics record: {YEREN} (官方MV)", LYRICS_CLEAR + "孟维来/野人", made, state=state,
               display=f"{YEREN} (官方MV)")


def test_a_lyrics_clear_says_the_commands_one_line_and_a_refusal_has_nothing_to_clear():
    # No stages: while it runs its step's label; done, its command's one line, to its first "; " (whatever sheet the
    # song has: a clear makes no sheet); refused for a song with no record picked, nothing to clear, no failure.
    assert job_line(lyrics_clear_job(), OPEN) == Line("running", "Clearing the lyrics record you picked")
    done = lyrics_clear_job("done", ["Wrote index.html", CLEARED])
    assert job_line(done, OPEN) == Line("added", "Cleared the record you picked for 孟维来 - 野人 (官方MV) (lrclib "
                                                 "28399373).")
    assert job_line(lyrics_clear_job("done"), OPEN) == Line("added", "Cleared.")  # its output lost
    refused = lyrics_clear_job("failed", [f"error: {YEREN} (官方MV) has no lyrics record picked under [lyrics]: "
                                          "nothing to clear."])
    assert job_line(refused, OPEN) == Line("added", "Nothing to clear: no lyrics record is picked.")
    broken = lyrics_clear_job("failed", ["error: Can't read overrides.toml: line 3."])
    assert job_line(broken, OPEN) == Line("failed", "Can't read overrides.toml: line 3.", details=details_href(8))
