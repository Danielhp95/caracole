"""The one line a request shows on its song's card: its progress, then how it ended; the Requests tab says it its
own way.

It is read from the job (jobs.py) and, once the job is over, from what the
library knows of its song (``SongFacts``), never from which commands the job
ran. So a job of other commands reads the same way:

- **Queued**: "Queued", or "Queued · 2 requests ahead".
- **Running**: its running step's label, as "Adding to the library". A
  step's label is written to be this line. A lookup, one ``caracole get``,
  says its running stage's line instead (``STAGE_LINES``), as "Fetching from
  UG" ("Fetching from LaCuerda" while its sheet stage says it
  asks LaCuerda, ``get.SHEET_FROM``), or "Waiting for the library"
  while its lock is held by a nightly run that lets it go first at its next
  pause. A stage that takes minutes (``LONG_STAGES``: a sheet from a YouTube
  video's audio and chords, a transcription's vocals, words and chords, a
  sync's indexes and pages, an index merge) puts what it says it does after
  its line, as it goes: "Transcribing the lyrics · 1:20 of 3:45", so that a
  line of half an hour moves.
- **Cancelled**: taken out of the queue before it ran (``JobQueue.cancel``),
  whatever it was for.
- **Failed**: the error its failing command gave, in one short sentence (the
  log's last ``error:`` line, its first sentence; a lookup's, its failed
  stage's words). A command that printed no error is named by its step. A fetch that fails on a song with no sheet that
  needs review, or wasn't found, says so instead, as a done one would: those
  are the fetch's usual refusals, worded for a terminal.
- **Done**: "Ready", with a link to the song's sheet (the Requests tab's Open;
  on the library page the song's line opens it itself, and its request's line
  says "Ready" alone: ``song_line``); "Needs your pick", with a
  link to the song's picker when its review has candidates to pick from
  ("Pick"), else to the to-do page; "Not on the sites", with the to-do
  page's link, only for a song the
  fetch looked up during this request (``SongFacts.checked_now``); or "Not
  fetched yet", for one it didn't (a cooldown, a block, a spent budget or an
  error, all of which exit 0): an error is never a miss. A removal
  (``jobs.REMOVING``), whose song is gone once it is done, says "Removed";
  Make this my version (``jobs.EXPORTING``, export_routes.py), none of its
  song's own requests, what it made: "Your version", with a link to the
  song's sheet;
  a Redraw of every sheet (``caracole render --redraw --progress``, pages_routes.py), no song's, its command's
  last words ("Sheets redrawn · 312 songs"), in the Journal as at the page's foot;
  a songbook's change (songbooks.py), which has no song, what it did:
  "Made", "Moved", "Changed", "Renamed"…, "Made" and "Added" with a link to
  the songbook's page ("Open songbook") once caracole has written it (a move,
  a song taken out, a setting or a new name shows in the songbook's set list,
  beside its line); never a song's "Added"; and a LaCuerda artist page's read
  (``jobs.LACUERDA_ARTIST``), no song's, what LaCuerda answered, in the words
  ``caracole lacuerda --artist`` ends with ("Read: …", "Not found: …", or "Not
  read: …" for a cooldown, a block, a spent budget or an error), and a query
  of LaCuerda's search (``jobs.LACUERDA_SEARCH``) in the words ``caracole
  lacuerda --search`` ends with ("Searched: …", "Found already: …", "Nothing
  found: …", or "Not searched: …"); while it runs, "Searching LaCuerda"; and a
  harptabs.com artist page's read (``jobs.HARPTABS_ARTIST``), as a LaCuerda
  one's, in the words ``caracole harptabs --artist`` ends with, and a UG link's
  read (``jobs.UG_LINK``) in those ``caracole ug --link`` ends with. An add of a
  song whose sheet you picked on LaCuerda says that tonight's run gets that sheet.
  A sheet from a YouTube video (``jobs.YOUTUBE_SHEET``) says Ready once its
  chords stage made the sheet (an auto sheet of an earlier video is none of
  its doing), else "Not made yet" (a block, a cooldown, a spent budget or a
  site's error, which exit 0), the Requests tab saying which stage stopped it.
  A song's lyrics transcribed from its audio (``jobs.TRANSCRIBE``) says
  the same: Ready once its chords stage made the sheet over them, else
  "Not made yet"; it says why it failed in its failed stage's words ("no
  singing heard", "the GPU failed: …"). So does a sheet from an audio file
  you gave (``jobs.AUDIO_SHEET``). One only kept as the song's recording (``jobs.AUDIO_KEEP``) says "Recording
  kept", and that recording let go of (``jobs.AUDIO_REMOVE``) "Recording removed".
  A song's lyrics searched under a name (``jobs.LYRICS_SEARCH``), no song's, says
  while it runs its step's label ("Looking for lyrics under “Artist - Title”"),
  then the words ``caracole lyrics --as`` ends with, as LaCuerda's search's:
  "Searched: …", "Nothing found: …" or "Not searched: …" (a site failed or waited).
  A record of it picked (``jobs.LYRICS_PICK``) says Ready once its lyrics stage
  kept them, a sheet or none to open, else "Not kept" (a site waited or failed,
  a wait; or the record has no lyrics now, missing; each exits 0); failed after the keep (its
  chords, its PDF or info.json), it says so as the command's last line does
  ("Lyrics kept; the job failed after: …"), else in its failed stage's words.
  That record taken back (``jobs.LYRICS_CLEAR``), the song's, says while it runs
  its step's label, then its command's one line ("Cleared the record you picked
  for …"), and for a song with no record picked "Nothing to clear: …", an answer,
  never a failure.
  A sync with another caracole (``caracole peer sync``, the Sync tab's: sync_routes.py) says "Synced", and a push
  another caracole sent taken (``caracole peer take``, peer_routes.py) or a pull of its units "Taken"; with a unit
  left as it was (the owner skipped it, or it changed on a side since the comparison), "Synced · 2 changes left as
  they were", a wait; and a stage that failed though the command ended (a take with no backup first), in that stage's
  words, a wait too. While one runs, its running stage's line (``STAGE_LINES``: "Taking their entries").
  Another caracole's index pages merged (``caracole index merge --progress``) say "Merged".

A caracole with no to-do page (the phone's, ``job_line``'s ``todo=None``) says a Not on the sites and a review with
nothing to pick in the same words, with no link.

A line that ends in a failure or a wait also links to the job's output in
the library page's Requests tab (``Line.details``, ``#tab=requests&job=N``). Every link is relative to the
library page, which ``caracole serve`` serves at /. The Requests tab (feed.py) reads the same line and says
it as an outcome, a reason and the next step (outcome.py), and a lookup's steps
under it, which the library page draws under the song's line too.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

from caracole.get import SHEET_FROM
from caracole.logs import plural
from caracole.lyrics_pick import CLEARED, KEPT_FAILED_AFTER, NO_LYRICS_NOW, NOTHING_KEPT, NOTHING_TO_CLEAR
from caracole.web.jobs import (
    AUDIO_KEEP,
    AUDIO_REMOVE,
    AUDIO_SHEET,
    EXPORTING,
    INDEX_MERGE_COMMAND,
    INDEX_READS,
    INTERRUPTED,
    LYRICS_CLEAR,
    LYRICS_PICK,
    PEER,
    READING,
    REDRAW_COMMAND,
    REMOVING,
    TRANSCRIBE,
    YOUTUBE_SHEET,
    Job,
    Stage,
    Step,
)
from caracole.web.songbooks import DONE, OPENS, songbook_of

TODO = "_todo.md"
REQUESTS = "#tab=requests"  # the library page's Requests tab
READY = "Ready"  # a song's request that ended with its sheet there
NOTHING_PICKED = "Nothing to clear: no lyrics record is picked."  # a lyrics clear refused for a song with none
MAX_TEXT = 160  # characters of an error's sentence
_ERROR = re.compile(r"^(?:<\d>)?error: (.+)$")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s")
# What a song's card says while a stage of a lookup (get.STAGES) runs, as a step's label would.
STAGE_LINES = {
    "song": "Finding the song",
    "match": "Matching",
    "sheet": "Fetching from UG",
    "version": "Fetching the version from UG",  # caracole versions --keep's (jobs.KEEP_STAGES)
    "pdf": "Making the PDF",
    "lyrics": "Fetching lyrics",
    "ug": "Fetching from UG",
    "lacuerda": "Fetching from LaCuerda",
    "gtptabs": "Fetching from gtptabs",
    "harptabs": "Fetching from harptabs",
    "gametabs": "Fetching from gametabs",
    "pages": "Writing the library page",
    "songbooks": "Remaking its songbooks",
    "search": "Searching LaCuerda",  # caracole lacuerda --search's (jobs.SEARCH_STAGES)
    "audio": "Getting the audio",  # caracole youtube --sheet's (youtube_sheet.STAGES)
    "chords": "Working out the chords",
    "vocals": "Finding where the singing is",  # caracole transcribe's (transcribe_job.STAGES)
    "words": "Transcribing the lyrics",
    "video": "Searching YouTube",  # caracole youtube --search's (jobs.YOUTUBE_SEARCH_STAGES)
    "thumbnail": "Getting the thumbnail",
    "tab": "Reading the tab page on UG",  # caracole ug --link's (jobs.UG_LINK_STAGES)
    "artist": "Reading the artist's page on UG",
    "compare": "Comparing libraries",  # caracole peer sync --progress's (jobs.PEER_SYNC_STAGES), and the phone's sync's
    "take": "Taking their entries",
    "give": "Giving our entries",
    "mirror": "Copying the computer's pages",  # the phone's alone
    "agree": "Noting where the libraries agree",
    "index": "Updating the site catalogues",  # caracole peer sync's and import's, and the phone's
    "check": "Checking for changes since the compare",  # caracole peer take's and import's (jobs.PEER_TAKE_STAGES)
    "render": "Making pages of what was taken",
    "merge": "Merging the other caracole's catalogue pages",  # caracole index merge --progress's (jobs.INDEX_MERGE_STAGES)
}
# What a sync's or a take's command is (its first step's ``caracole peer`` subcommand), as the page names its kind.
PEER_KINDS = {"sync": "sync", "take": "peer-push", "pull": "peer-pull", "import": "sync"}  # import: a file's sync
INDEX_MERGE_KIND = "index-merge"  # ``caracole index merge --progress``: another caracole's index pages merged
# How each says it is done.
_PEER_DONE = {"sync": "Synced", "peer-push": "Taken", "peer-pull": "Taken", INDEX_MERGE_KIND: "Merged"}
_WAITING = "waiting for the library"  # how get.py's song stage begins while the lock is held
# The stages that take minutes and say how far they are while they run: their line says it after its words, and
# for a song's job the library page's bar beside the step (outcome.py ``progress``'s ``doing``). A sheet from a
# YouTube video's audio and chords and a transcription's vocals, words and chords (staged.py ``_doing``); and a sync's
# or an import's indexes (commands/peer.py ``_merging``), the phone's copy of the computer's pages, a take's or an
# import's pages (commands/peer.py ``_rendering``), and an index merge (commands/index.py ``Merging``).
LONG_STAGES = ("audio", "vocals", "words", "chords", "index", "mirror", "merge", "render")
_SHEET_LINES = {said: f"Fetching {said}" for said in SHEET_FROM.values()}  # a running sheet stage's, by its site
# How ``caracole lacuerda --artist`` and ``--search`` end, by what LaCuerda answered, and the tone of the line.
_READ_TONES = {"Read: ": "added", "Not found: ": "missing", "Not read: ": "waiting",
               "Searched: ": "added", "Found already: ": "added", "Nothing found: ": "missing",
               "Not searched: ": "waiting"}


def _harmonica_page(job: Job) -> str | None:
    """The page of the harmonica tab a pin's job names (``--tab=`` and the song's artist and title after "--"), as a
    link the library's pages follow (a sheet's link's shape: relative, each name quoted)."""
    from urllib.parse import quote

    from caracole.inbox import harmonica_page
    from caracole.library import song_folder

    args = job.steps[0].args if job.steps else ()
    tab = next((a.split("=", 1)[1] for a in args if a.startswith("--tab=")), "")
    page = harmonica_page(tab)
    if page is None or "--" not in args or len(args) < args.index("--") + 3:
        return None
    artist, title = args[args.index("--") + 1:args.index("--") + 3]
    return "/".join(quote(part) for part in (*song_folder(artist, title), page))


@dataclass(frozen=True)
class SongFacts:
    """What the library knows of a job's song now: once the job is over, how it ended; while it runs, where its
    sheet came from once its sheet stage is done.

    ``sheet`` is the link to its sheet (its card's main file), ``review`` says
    its match needs review, ``not_found`` that its match found it nowhere in
    the index, ``checked_now`` that a fetch looked it up since the job started
    (``ug.fetch.checked_since``), or that a lookup found Ultimate Guitar can't be
    asked about it at all (not in the index, its artist's page unknown, which
    ``caracole fetch --song`` refuses as such), and ``ignored`` that
    overrides.toml ignores it.
    ``picker`` is the link to its picker (``review?song=ID``) while its review
    has candidates to pick from. ``lacuerda`` says the sheet you picked on
    LaCuerda (``[lacuerda]``) is still to be asked for. ``elsewhere`` is, for a song a
    fetch left without a sheet, what the local indexes have of it on another site (a
    source and its page: ``outcome.elsewhere``), and ``asked_ug`` that the fetch
    itself asked Ultimate Guitar (``checked_since``), so that what the song lacks, UG
    lacks; both the Requests tab alone says, and the line here never reads them.
    ``sheet_from`` is where its sheet came from,
    the site's tag ("UG", "LaCuerda": ``icons.tag``, its kept sheet's version), for a
    lookup's Sheet step (outcome.py); "" without a sheet.
    """

    sheet: str | None = None
    review: bool = False
    not_found: bool = False
    checked_now: bool = False
    ignored: bool = False
    picker: str | None = None
    lacuerda: bool = False
    elsewhere: tuple[str, str] | None = None
    asked_ug: bool = False
    sheet_from: str = ""


@dataclass(frozen=True)
class Line:
    """``tone``: queued, running, ready, added, removed, review, waiting (an interrupted job's too), missing, failed or
    cancelled; ``link``: (label, href),
    where to go next; ``details``: the job's output in the Requests tab, for a line that ends in a failure or a
    wait."""

    tone: str
    text: str
    link: tuple[str, str] | None = None
    details: str | None = None

    def as_json(self) -> dict[str, Any]:
        link = {"label": self.link[0], "href": self.link[1]} if self.link else None
        return {"tone": self.tone, "text": self.text, "link": link, "details": self.details}


def peer_kind(job: Job) -> str | None:
    """What a job of ``caracole peer`` is, as the page names it: "sync" (``peer sync``, the Sync tab's, and ``peer
    import``, its sync with a file), "peer-push" (``peer take``, a push another caracole sent) or "peer-pull" (``peer
    pull``, units another caracole asked this one to take); "index-merge" for ``caracole index merge --progress``
    (another caracole's index pages, ``POST /peer/index``); None for any other job."""
    args = job.steps[0].args if job.steps else ()
    if tuple(args[:2]) == INDEX_MERGE_COMMAND and "--progress" in args:
        return INDEX_MERGE_KIND
    return PEER_KINDS.get(args[1]) if len(args) > 1 and args[0] == PEER else None


REDRAW_KIND = "redraw"  # the view's kind of a Redraw (web/pages_routes.py), the phone's PhoneKinds.REDRAW's word


def redraws(job: Job) -> bool:
    """Whether a job is a Redraw of every sheet (``caracole render --redraw --progress``, pages_routes.py)."""
    args = tuple(job.steps[0].args) if job.steps else ()
    return args[:2] == REDRAW_COMMAND and "--progress" in args


def redrawn(job: Job) -> Line:
    """A Redraw's line once it is done: its stage's last words ("Sheets redrawn · 312 songs"), as the phone's
    PhoneKinds.REDRAW says its own."""
    stage = next((s for s in job.stages if s.name == "redraw"), None)
    return Line("ready", stage.detail if stage is not None and stage.detail else "Done")


def details_href(job_id: int) -> str:
    """The job's output in the library page's Requests tab, open (relative to the library page, as every link here
    is: ``/`` before it from any other page)."""
    return f"{REQUESTS}&job={job_id}"


def job_line(job: Job, song: SongFacts | None, *, ahead: int = 0, songbook_page: str | None = None,
             todo: str | None = TODO) -> Line:
    """The job's line; ``song`` is None while the library has no such song; ``ahead``: the jobs before it;
    ``songbook_page``: for a songbook's change, its songbook's page (``songbooks.songbook_page``), if any;
    ``todo``: the to-do page a Not found or a review with nothing to pick links, None for a caracole with none (the
    phone's): the same words, with no link."""
    if job.state == "queued":
        return Line("queued", f"Queued · {plural(ahead, 'request')} ahead" if ahead else "Queued")
    if job.state == "running":
        if job.stages:
            return Line("running", _stage_line(job.stages, new=song is None))
        step = next((s for s in job.steps if s.state == "running"), None) or next(
            (s for s in job.steps if s.state == "waiting"), None)
        return Line("running", f"{step.label}" if step else "Running")
    if job.state == "cancelled":  # it never ran: nothing to read from its song
        return Line("cancelled", "Cancelled")
    details = details_href(job.id)
    if job.state == INTERRUPTED:  # the server stopped before it was over: never read as done from its song
        return Line("waiting", "Interrupted", details=details)
    if job.state == "failed":
        if job.fetching and song is not None and not song.sheet:
            if song.review:
                return Line("review", "Needs your pick", _review_link(song, todo), details)
            if song.not_found:
                return Line("missing", "Not on the sites", _todo_link(todo), details)
        if job.song_key.startswith(LYRICS_PICK) and _lyrics_kept(job):  # kept, then failed: said kept
            return Line("failed", _kept_failed(job), details=details)
        if job.song_key.startswith(LYRICS_CLEAR) and _nothing_to_clear(job):  # an answer, never a failure
            return Line("added", NOTHING_PICKED)
        return Line("failed", _stage_failure(job.stages) or _failure(job.steps), details=details)
    kind = peer_kind(job)
    if kind is not None:  # no song's: what it took, gave and left
        return _peer_done(job, kind, details)
    if redraws(job):  # no song's: what its command said at its end, never a song's "Added"
        return redrawn(job)
    if job.song_key.startswith(REMOVING):  # no song to read once it is done: that is what it did
        return Line("removed", "Removed")
    if job.song_key.startswith(EXPORTING):  # Make this my version, none of the song's own requests: what it made
        return Line("ready", "Your version", ("Open", song.sheet) if song and song.sheet else None)
    if job.song_key.startswith(READING):  # a harmonica tab's reading pinned or cleared (harmonica_routes.py)
        page = _harmonica_page(job)
        said = "read as we guess" if any("--clear" in s.args for s in job.steps) else "read as you set it"
        return Line("ready", f"Tab {said}", ("Open tab", page) if page else None)
    songbook = songbook_of(job.song_key)
    if songbook is not None:  # a songbook's change: no song at all; a deletion says so as a removal does
        action = str(songbook["action"])
        if action == "delete":
            return Line("removed", DONE[action])
        opens = songbook_page if action in OPENS else None  # moved, set or renamed: its set list is right there
        return Line("ready", DONE[action], ("Open songbook", opens) if opens else None)
    if job.song_key.startswith(INDEX_READS):  # no song's: its command's last word says what the site answered
        return _artist_read(job.steps, details)
    if job.song_key.startswith((YOUTUBE_SHEET, TRANSCRIBE, AUDIO_SHEET)):  # Ready once its chords are made, never an earlier sheet
        made = any(stage.name == "chords" and stage.state == "done" for stage in job.stages)
        if made and song is not None and song.sheet:
            return Line("ready", READY, ("Open", song.sheet))
        return Line("waiting", "Not made yet", details=details)
    if job.song_key.startswith((AUDIO_KEEP, AUDIO_REMOVE)):  # what it did, whatever sheet the song has
        return Line("added", "Recording kept" if job.song_key.startswith(AUDIO_KEEP) else "Recording removed")
    if job.song_key.startswith(LYRICS_CLEAR):  # its command's one line, whatever sheet the song has
        said = cleared(job)
        return Line("added", _short(said.split("; ", 1)[0].rstrip(".") + ".") if said else "Cleared.")
    if job.song_key.startswith(LYRICS_PICK):  # Ready once its lyrics are kept, whatever sheet there is to open
        if _lyrics_kept(job):
            return Line("ready", READY, ("Open", song.sheet) if song and song.sheet else None)
        return Line("missing" if record_gone(job) else "waiting", "Not kept", details=details)
    if song is not None and song.sheet:
        return Line("ready", READY, ("Open", song.sheet))
    if song is not None and song.ignored:
        return Line("added", "Ignored · overrides.toml")
    if song is not None and song.review:
        return Line("review", "Needs your pick", _review_link(song, todo))
    if not job.fetching and song is not None and song.lacuerda:
        return Line("added", "Added · your LaCuerda pick comes tonight")
    if not job.fetching or song is None:
        return Line("added", "Added · fetched tonight")
    if song.checked_now:
        return Line("missing", "Not on the sites", _todo_link(todo))
    return Line("waiting", "Not fetched yet", details=details)


def song_line(line: Line) -> Line:
    """The line as the library page says it under a song's line, or a result's row (/jobs.json's view): "Ready"
    alone, with no link, as the song's line opens its sheet itself (its title, its Open), and the list of requests
    by the song's name; any other line as it is, its link the next step."""
    return replace(line, link=None) if line.tone == "ready" and line.text == READY else line


def _artist_read(steps: list[Step], details: str) -> Line:
    """A LaCuerda artist page's read, or a query of its search, or a harptabs.com artist page's read, or a UG link's,
    over: the sentence ``caracole lacuerda --artist`` (or ``--search``, ``caracole harptabs --artist``, ``caracole ug
    --link``) ends with (commands/lyrics.py, commands/ug.py), up to its first "; " or bracket outside a “quoted” name
    (``_cut``: a lyrics search's name is said whole, "(Live)" and all). "Read: …", "Searched: …" and
    "Found already: …" are done, "Not found: …" and "Nothing found: …" LaCuerda's answer that it has no such page or
    song, and "Not read: …" and "Not searched: …" a cooldown, a block, a spent budget or an error, each a wait; any
    other ending, "Done"."""
    said = next((line.strip() for step in reversed(steps) for line in reversed(step.output)
                 if line.startswith(tuple(_READ_TONES))), None)
    if said is None:
        return Line("added", "Done", details=details)
    tone = next(t for prefix, t in _READ_TONES.items() if said.startswith(prefix))
    text = _cut(said).rstrip(".") + "."
    return Line(tone, _short(text), details=None if tone == "added" else details)


def _cut(said: str) -> str:
    """``said`` up to its first "; " or " (" outside a “quoted” name (a quote opened and not closed runs to the end)."""
    depth = 0
    for i, c in enumerate(said):
        if c == "“":
            depth += 1
        elif c == "”":
            depth = max(depth - 1, 0)
        elif depth == 0 and said.startswith(("; ", " ("), i):
            return said[:i]
    return said


def _lyrics_kept(job: Job) -> bool:
    """Whether a lyrics pick's lyrics stage kept the record's lyrics."""
    return any(stage.name == "lyrics" and stage.state == "done" for stage in job.stages)


def record_gone(job: Job) -> bool:
    """Whether a lyrics pick kept nothing because its record has no lyrics now (lyrics_pick.py ``NO_LYRICS_NOW``): an
    answer, which asking the same record again answers alike, never a wait or an error."""
    return any(stage.name == "lyrics" and stage.state == "skipped"
               and stage.detail.endswith(NO_LYRICS_NOW + NOTHING_KEPT) for stage in job.stages)


def cleared(job: Job) -> str | None:
    """A lyrics clear's line, as ``caracole lyrics --clear`` ends ("Cleared the record you picked for …",
    lyrics_pick.py ``CLEARED``); None with no such line (its output lost)."""
    return next((line.strip() for step in reversed(job.steps) for line in reversed(step.output)
                 if line.startswith(CLEARED + " ")), None)


def _nothing_to_clear(job: Job) -> bool:
    """Whether a lyrics clear failed for a song with no record picked (lyrics_pick.py ``NOTHING_TO_CLEAR``)."""
    return any((m := _ERROR.match(line)) is not None and m.group(1).strip().endswith(NOTHING_TO_CLEAR)
               for step in job.steps for line in step.output)


def _kept_failed(job: Job) -> str:
    """A lyrics pick that failed after its lyrics were kept: the command's last line ("Lyrics kept; the job failed
    after: …", lyrics_pick.py ``KEPT_FAILED_AFTER``), its first sentence; with no such line (its output lost), the
    same words over its failed stage's."""
    said = next((line.strip() for step in reversed(job.steps) for line in reversed(step.output)
                 if line.startswith(KEPT_FAILED_AFTER + ": ")), None)
    if said is None:
        failed = _stage_failure(job.stages)
        said = f"{KEPT_FAILED_AFTER}: {failed}" if failed else f"{KEPT_FAILED_AFTER}."
    said = _short(_SENTENCE_END.split(said, maxsplit=1)[0])
    return said if said.endswith((".", "!", "?", "…")) else said + "."


def changes_left(job: Job) -> list[tuple[str, str]]:
    """The units a sync, a take or a pull left as they were (``Job.units``), each with why: but a removal left because
    its song is here (``peer_sync.SONG_HERE``, its song's difference left unsettled), which is the sync's answer, the
    song kept, and no change left. Its line, its outcome and its view (``jobs_routes.peer_outcome``) count these."""
    from caracole.peer_sync import SONG_HERE

    return [(unit, why) for unit, said, why in job.units if said == "left" and why != SONG_HERE]


def _peer_done(job: Job, kind: str, details: str) -> Line:
    """A sync, a take or a pull that is done: "Synced" or "Taken"; with a unit left as it was (``changes_left``), how
    many, a wait; a stage that failed though its command ended (``caracole peer take`` with no backup first), its
    words."""
    failed = _stage_failure(job.stages)
    if failed is not None:
        return Line("waiting", failed, details=details)
    left = len(changes_left(job))
    if left:
        return Line("waiting", f"{_PEER_DONE[kind]} · {plural(left, 'change')} left as "
                               f"{'it was' if left == 1 else 'they were'}", details=details)
    return Line("ready", _PEER_DONE[kind])


def _review_link(song: SongFacts, todo: str | None) -> tuple[str, str] | None:
    """Where a song in review goes next: its picker, or, with no candidates to pick, the to-do page (none
    without one)."""
    return ("Pick", song.picker) if song.picker else _todo_link(todo)


def _todo_link(todo: str | None) -> tuple[str, str] | None:
    """The to-do page's link, or None for a caracole with no to-do page (``todo`` None, the phone's)."""
    return ("To-do page", todo) if todo is not None else None


def _stage_line(stages: list[Stage], *, new: bool = False) -> str:
    """A running lookup's line: its running stage's, else the next one's, as between two steps. ``new``: a
    song the library doesn't have yet, which the song stage adds, as ``caracole add`` would."""
    stage = next((s for s in stages if s.state == "running"), None) or next(
        (s for s in stages if s.state == "waiting"), None)
    if stage is None:
        return "Running"
    if stage.state == "running" and stage.detail.startswith(_WAITING):
        return "Waiting for the library"
    if stage.name == "song" and new:
        return "Adding to the library"
    if stage.state == "running" and stage.name == "sheet" and stage.detail in _SHEET_LINES:
        return f"{_SHEET_LINES[stage.detail]}"
    if stage.state == "running" and stage.name == "songbooks" and stage.detail:
        return f"Remaking songbook {stage.detail}"
    if doing(stage):
        return f"{STAGE_LINES.get(stage.name, stage.label)} · {stage.detail}"
    return f"{STAGE_LINES.get(stage.name, stage.label)}"


def doing(stage: Stage) -> bool:
    """Whether ``stage`` is a long one (``LONG_STAGES``) that says what it does while it runs, and not that it waits
    for the library."""
    return (stage.state == "running" and stage.name in LONG_STAGES and bool(stage.detail)
            and not stage.detail.startswith(_WAITING))


def _stage_failure(stages: list[Stage]) -> str | None:
    """A lookup's failure, in its failed stage's words (a refusal, a bug); None without one. A stage the queue ended
    failed, its command gone before it said why (a crash, a refusal said only as an ``error:`` line), still says what
    it said while it ran ("2 changes"), which is no failure's words: none then, and the line is the error's."""
    failed = next((s for s in stages if s.state == "failed" and s.detail and s.detail != s.running_detail), None)
    if failed is None:
        return None
    said = _short(_SENTENCE_END.split(failed.detail.strip(), maxsplit=1)[0])
    return said if said.endswith((".", "!", "?", "…")) else said + "."


def _failure(steps: list[Step]) -> str:
    failed = next((s for s in steps if s.state == "failed"), None)
    if failed is None:
        return "Stopped before the end."
    said = next((m.group(1).strip() for line in reversed(failed.output) if (m := _ERROR.match(line))), None)
    if not said:
        return f"{failed.label} failed."
    return _short(_SENTENCE_END.split(said, maxsplit=1)[0])


def _short(text: str) -> str:
    if len(text) <= MAX_TEXT:
        return text
    cut = text[: MAX_TEXT - 1].rsplit(" ", 1)[0].rstrip(" ,;:")
    return cut + "…"
