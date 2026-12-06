"""What the Requests tab says of a request: the running one's steps, and how a finished one ended.

The library page's song lines keep status.py's ``Line``, and draw a lookup's steps under it (``progress``);
the Requests tab (feed.py) reads that same line and says it its own way, never from anything else than
the job and what the library knows of its song:

- **Steps** (``steps``), for the request that runs, and for a lookup, a sheet from a YouTube video or a
  transcription once it is over, as it left them (``lists_steps``: one that started): a lookup's stages (get.py's
  ``STAGES``) as a few steps in plain words, Song, Match, Sheet, PDF, Lyrics, Extras (Ultimate Guitar's second pass,
  its sheets scored and its tab, LaCuerda's sheet, gtptabs.com's Guitar Pro file, harptabs.com's harmonica tab and
  gametabs.net's tab of game music, from the first to the last) and Songbooks; a request of other commands, its
  commands, each by what it does ("Sheet" for ``caracole fetch``), else by its step's label, each skipped one not
  drawn. A step is running while one of its stages
  runs, or once some ran and others wait; done once all are over, failed when one failed. A lookup's steps are
  fixed when it starts: those of its command (no Songbooks for one that leaves them to a later job,
  ``--no-songbooks``), and a step whose every stage ended skipped, with nothing to do for the song, keeps its
  place, ``skipped``, over as a done one is. The sheet skipped for a block, a cooldown or a spent budget had
  something to do: it is the step that stopped the lookup, drawn failed, as a site's error leaves it, so a
  lookup that ends Not fetched yet shows it. Two steps name a site, in full (``Chip.site``, ``SITE_NAMES``): Match
  the offline index it matched in, Ultimate Guitar's ("Match Ultimate Guitar"), or, for a song that index lacks,
  "Match · not on UG", drawn plain (``plain``: over, and no failure, as the sheet may come from LaCuerda); Sheet no
  site until it asks one, then the one it asks (its running detail, get.py's ``SHEET_FROM``: "Sheet LaCuerda"),
  and once done where the song's sheet came from (``SongFacts.sheet_from``), never guessed. Each says what it found
  (``Chip.found``, ``_found``): its stages' words, those done as they said them ("in the library", "tab 1 from Ultimate
  Guitar"), one that failed as the outcome words it where it can ("Ultimate Guitar answered 502. The sheet waits
  until tonight."), joined by " · "; nothing for a plain step, a skipped one or one that waits, nor from a stage
  the server cut off, whose words are what it said while it ran.
- **A sheet from a YouTube video** (``YOUTUBE_STEPS``): Song, Audio (YouTube, the site it names), Lyrics, Words (the
  lyrics heard from the audio: its vocals and words stages), Chords and PDF, fixed as a lookup's are, a step with nothing to do skipped in its place, its audio skipped for a block,
  a cooldown or a spent budget drawn failed, as a lookup's sheet is; Ready
  says what the sheet holds (its chords stage's words: chords over the timed lyrics, a chart then the lyrics, or
  chords alone, or, its words failed, why they couldn't be heard), or why its lyrics wait, and Not made yet the stage that stopped it, in its words.
- **A song's lyrics transcribed from its audio** (``TRANSCRIBE_STEPS``): Song, Vocals, Words, Chords and PDF, as a sheet
  from a YouTube video's are, none naming a site; Ready says what the sheet holds ("chords over the transcribed
  lyrics"), and Not made yet the stage that stopped it, in its words (``_staged_holds``, ``_staged_stopped``: the
  jobs' rules, each given its stages).
- **A sheet from an audio file you gave** (``AUDIO_STEPS``): a YouTube sheet's steps, its Audio step the file kept
  ("kept as its audio: MP3, 3:18"), naming no site; Ready and Not made yet as a YouTube sheet's.
- **A record of a song's lyrics search picked** (``LYRICS_PICK_STEPS``): Song, Lyrics (the picked record's site, from
  its ``--record=``: "LRCLIB"), Chords and PDF; Ready says what its lyrics stage took and what it replaced ("Timed
  lyrics from LRCLIB: …; in place of AZLyrics' plain lyrics."), the stage whose words its Ready says being its lyrics,
  where the others' is their chords, then, its chords skipped but for no new lyrics, what became of the sheet ("No
  audio to make an auto sheet from."); Not kept the lyrics stage's words, with Try again for a wait or an error, none
  for a record gone (missing: the same record answers alike); interrupted after the keep, "Lyrics kept." first.
- **That record taken back** (``jobs.LYRICS_CLEAR``): Cleared, then its command's line after its first word ("The
  record you picked for … (lrclib 28399373); every lyrics site is asked again …"); for a song with no record picked,
  Nothing to clear, with no Try again.
- **Progress** (``progress``), for the library page: a lookup's steps, a bar on the song's line (or a search
  result's row) while it runs, with the step in hand (``_in_hand``: the one that runs, else the first that
  waits, between two steps, else the last), its place ``at`` and ``count``, "3 of 7", its place among every
  step the lookup has from its start, so the count only rises, and ``waits`` while that step waits for the library
  (a nightly run holds caracole's lock: "Waiting for the library · 1 of 7"); once it ends Ready they fold away, as
  the song's line opens its sheet itself; ended otherwise they stay, to show which step stopped, ``at`` and ``count``
  naming the first that failed, none when none did. While a long stage runs (status.py's ``LONG_STAGES``: a
  transcription's vocals, words and chords, a sheet from a YouTube video's audio and chords), ``doing``, what it says
  it does ("1:20 of 3:45"), which the bar says after the step's place, so that minutes of one step move.
  Nothing for its first second (``BAR_AFTER``), decided here,
  so a reload agrees: none while it has run less, and none ever for one over within it, frozen or not. A request
  that runs no lookup keeps its one line.
- **Outcome** (``outcome``), for one that is over: a word and its tone (Ready, Needs your pick, Not on the sites,
  Not fetched yet, Failed, Removed, a songbook's Made, Deleted…: the line's), a reason in one sentence
  when there is one, from the job's stages and the song's state (``SongFacts``), and the next step
  (``Action``): a link, or a form posted with the form token. Ready opens its sheet; Needs review picks
  the match (its picker's page), or, with no candidates, opens the song on the library page; Not found,
  with a sheet or a Guitar Pro file the local indexes have elsewhere (``elsewhere``: LaCuerda's index,
  gtptabs.com's), gets it from there with the lookup the search's Get it runs; else, for a song the
  offline index didn't match, shows what ``caracole search`` finds for it (the picker's page,
  ``/review?song=ID``), also offered beside Get it from there (``Outcome.also``), and for any other,
  requests it by name (the library page's request form, filled in: ``/#q=Artist - Title``); Failed and
  Not fetched yet try again (``POST /jobs/again``: the same steps, queued again), a failed removal by
  asking what goes again (``POST /remove``, its question, as of now); a songbook made opens it. A
  request cancelled before it ran says so, Cancelled, with no next step: you took it out of the queue. One the
  server stopped before it was over (jobs.py's ``INTERRUPTED``: a restart, a crash) says Interrupted, whether it
  ran or waited, and tries again, a removal by asking what goes again, as a failed one does; its step and stage
  that ran then are drawn failed.

- **A sync with another caracole** (``caracole peer sync``, the Sync tab's), a push another sent taken (``caracole peer
  take``) and a pull it asked for (``peer pull``; ``status.peer_kind``): their stages as steps (``PEER_STEPS``: Compare,
  Take, Give, Agree; Check, Take, Render, Agree), each skipped one not drawn; over, Synced or Taken, what it took
  and gave in a sentence, how many changes it left, and why no index went either way when its index stage skipped
  them for the other's database of another schema (``indexes_skipped``), and for a sync, the next step Compare again
  (the Sync tab), never Try again: a sync is made of the choices of one comparison, and a push is the other
  caracole's to send again.
  Another caracole's index pages merged (``caracole index merge --progress``, Merge): Merged, and what its stage
  said it did.

A reason is a site's own answer, worded for a person: a lookup's stage that ended in a wait or an error
says which site, what it answered and what waits ("LRCLIB answered 503. The lyrics wait until
tonight."); a Not found says Ultimate Guitar has no chords for it only when the fetch asked it
(``SongFacts.asked_ug``), its artist's page found (else that it wasn't: get.py's ``UG_PAGE_UNFOUND``), and else,
for a song the offline index didn't match, that the index doesn't have it under this name; then what the indexes
have elsewhere. A lookup that asked UG nothing, its page for the artist unknown, is no Not found: it is Not fetched
yet, in its sheet stage's words (``UG_PAGE_UNKNOWN``). A reason that can't be told from the job
is left out, never made up.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, NamedTuple
from urllib.parse import urlencode

from caracole.get import GTPTABS_KEPT, MATCH_NOT_FOUND, NAMES, SHEET_FROM, UG_PAGE_UNFOUND, UG_PAGE_UNKNOWN
from caracole.icons import AUTO, INBOX, tag
from caracole.logs import plural
from caracole.lyrics_pick import NO_NEW
from caracole.web.jobs import INDEX_READS, INTERRUPTED, LOOKUP, LYRICS_CLEAR, REMOVING, Job, Stage, song_key_of
from caracole.web.status import (_PEER_DONE, READY, _WAITING, Line, SongFacts, changes_left, cleared, doing,
                                 peer_kind)

if TYPE_CHECKING:
    from caracole.config import Config
    from caracole.songs import Song

# A lookup's steps: a name in plain words, and the stages (get.STAGES) it stands for. "pages" (index.html
# written again) is no step of its own: the line above the steps says it while it runs.
LOOKUP_STEPS = (
    ("Song", ("song",)),
    ("Match", ("match",)),
    ("Sheet", ("sheet",)),
    ("PDF", ("pdf",)),
    ("Lyrics", ("lyrics",)),
    ("Extras", ("ug", "lacuerda", "gtptabs", "harptabs", "gametabs")),
    ("Songbooks", ("songbooks",)),
)
# A sheet from a YouTube video's steps (youtube_sheet.STAGES): the audio, the lyrics, the words heard from it (the
# vocals and words stages, one step), the chords, the PDF.
YOUTUBE_STEPS = (
    ("Song", ("song",)),
    ("Audio", ("audio",)),
    ("Lyrics", ("lyrics",)),
    ("Words", ("vocals", "words")),
    ("Chords", ("chords",)),
    ("PDF", ("pdf",)),
)
YOUTUBE_SOURCE = tag("youtube")  # the site its Audio step names
# A song's lyrics transcribed from its audio's steps (transcribe_job.STAGES): where the singing is, the words, the
# chords, the PDF.
TRANSCRIBE_STEPS = (
    ("Song", ("song",)),
    ("Vocals", ("vocals",)),
    ("Words", ("words",)),
    ("Chords", ("chords",)),
    ("PDF", ("pdf",)),
)
# A sheet from an audio file you gave's steps (audio_sheet.STAGES): a YouTube sheet's, its Audio step the file kept,
# naming no site.
AUDIO_STEPS = YOUTUBE_STEPS
# A record of a song's lyrics search picked's steps (lyrics_pick.STAGES): the song, the lyrics kept, the chords made
# over them, the PDF.
LYRICS_PICK_STEPS = (
    ("Song", ("song",)),
    ("Lyrics", ("lyrics",)),
    ("Chords", ("chords",)),
    ("PDF", ("pdf",)),
)
# A staged job's steps, as the four tables above: each a name and the stages it stands for.
StepTable = tuple[tuple[str, tuple[str, ...]], ...]
# A step's site in full, by its tag (icons.tag): get.py's names, YouTube's, and where an auto sheet or a file you filed
# came from; a tag it lacks is named as it is.
SITE_NAMES = {tag(key): name for key, name in NAMES.items()} | {
    YOUTUBE_SOURCE: "YouTube", tag(AUTO): "auto-chords", tag(INBOX): "your inbox"}
# A request of other commands: each command's step, by what it does; any other by its step's label.
COMMAND_STEPS = {"add": "Add", "match": "Match", "fetch": "Sheet", "render": "PDF", "review": "Your pick",
                 "remove": "Remove", "lacuerda": "LaCuerda", "songbook": "Songbook", LOOKUP: "Fetch"}
_OVER = ("done", "skipped", "failed")
BAR_AFTER = timedelta(seconds=1)  # how long a request runs before the library page draws its steps
MATCHED_IN = "UG"  # the offline index a lookup's match stage matches in: Ultimate Guitar's
NOT_ON_UG = "Match · not on UG"  # its step, for a song that index lacks
_ASKS = {said: tag(provider) for provider, said in SHEET_FROM.items()}  # a running sheet stage's site, by its words

# What a stage leaves for tonight's run, when it ends in a wait or an error: its name, and its verb.
_WHAT = {"sheet": ("the sheet", "waits"), "lyrics": ("the lyrics", "wait"),
         "ug": ("its other versions and tab", "wait"), "lacuerda": ("LaCuerda's sheet", "waits"),
         "gtptabs": ("the Guitar Pro file", "waits"), "harptabs": ("the harmonica tab", "waits"),
         "gametabs": ("the game music tab", "waits")}
# How get.py words them (``_Lookup.asking``, ``_usable``).
_FAILED = re.compile(r"^(?P<site>.+?) failed \((?P<why>.*)\); tried again tonight$")
_STATUS = re.compile(r"^[\w.-]+: (\d{3})(?::|$)")  # http.ProviderError: "provider: status: url: message"
_BLOCKED = re.compile(r"^(?P<site>.+?) turned us back\b(?:.*?No more asks until (?P<until>.+?)\.(?:\s|$))?")
_COOLING = re.compile(r"^Waiting out (?P<site>.+?) until (?P<until>.+)$")
_SPENT = re.compile(r"^(?P<spent>.+); tonight's run does the rest$")

NO_CHORDS = "UG has no chords for it"
NOT_INDEXED = "Not in UG's catalogue under this name"
NOT_ASKED = "UG not asked this time: waiting out a block, no asks left, or an error. The output says which."
IN_REVIEW = "Not sure which UG song it is."
CANCELLED = "Cancelled before it ran."
INTERRUPTED_RAN = "The server stopped mid-way. Try again to finish."
INTERRUPTED_WAITED = "The server stopped before it ran. Try again runs it."
LYRICS_KEPT = "Lyrics kept."  # an interrupted lyrics pick's, its lyrics kept before the stop
# A sync's, whose next step is Compare again (COMPARE_AGAIN), never Try again: the action its entry offers named.
INTERRUPTED_SYNC_RAN = "The server stopped mid-way. Compare again to finish."
INTERRUPTED_SYNC_WAITED = "The server stopped before it ran. Compare again to run it."
# A take's (the other device pushed) and a pull's (the other caracole asked), whose entry offers no action: what the
# owner can do, from the other side.
INTERRUPTED_TAKE_RAN = "The server stopped mid-way. Sync again from the other device to finish."
INTERRUPTED_TAKE_WAITED = "The server stopped before it ran. Sync again from the other device to run it."
INTERRUPTED_PULL_RAN = "The server stopped mid-way. Sync again from the other caracole to finish."
INTERRUPTED_PULL_WAITED = "The server stopped before it ran. Sync again from the other caracole to run it."
# A merge of the phone's index pages (``POST /peer/index``), which offers none either: the phone forgets its notes of
# those pages only once their merge ends done, so its next sync sends them again by itself.
INTERRUPTED_MERGE_RAN = "The server stopped mid-way. The phone's next sync sends them again."
INTERRUPTED_MERGE_WAITED = "The server stopped before it ran. The phone's next sync sends them again."
_INTERRUPTED = {"sync": (INTERRUPTED_SYNC_RAN, INTERRUPTED_SYNC_WAITED),
                "peer-push": (INTERRUPTED_TAKE_RAN, INTERRUPTED_TAKE_WAITED),
                "peer-pull": (INTERRUPTED_PULL_RAN, INTERRUPTED_PULL_WAITED),
                "index-merge": (INTERRUPTED_MERGE_RAN, INTERRUPTED_MERGE_WAITED)}
# A give stopped after some of its pushes, in commands/peer.py's words (``given_so_far``): "3 given in the first 2
# pushes of 4; then …", the count of what was given said there, so its outcome says it once (test_web_outcome.py feeds
# it given_so_far's own words).
_GIVEN_SO_FAR = re.compile(r"\b\d+ given in the first ")
_ELSEWHERE = {"lacuerda": "LaCuerda has a sheet", "gtptabs": "gtptabs lists a page for it"}
# A sync's and a take's steps, by their stages' names (jobs.PEER_SYNC_STAGES, PEER_TAKE_STAGES; the phone's sync adds
# mirror and index).
PEER_STEPS = {"compare": "Compare", "check": "Check", "take": "Take", "give": "Give", "render": "Pages",
              "mirror": "Copy", "agree": "Agree", "index": "Catalogues",
              "merge": "Merge"}  # jobs.INDEX_MERGE_STAGES
# The kinds of no unit: another caracole's index pages merged.
_NO_UNITS = ("index-merge",)


@dataclass(frozen=True)
class Chip:
    """A step of a request: ``name``; ``state`` (waiting, running, done or failed; skipped, every stage of it ended
    skipped, over, in its place; or plain, over and neither, "Match · not on UG"); ``site``, the site it names in full
    (``SITE_NAMES``: "Ultimate Guitar", "LaCuerda", "YouTube"; "" for none); and ``found``, what it found (``_found``:
    its stages' words, those done and those failed as it reads them; "" for nothing, a plain step, a skipped one and
    one that waits). A step of a sync, a take or a request of other commands names no site and finds nothing."""

    name: str
    state: str
    site: str = ""
    found: str = ""

    def as_json(self) -> dict[str, str]:
        return {"name": self.name, "site": self.site, "state": self.state, "found": self.found}


@dataclass(frozen=True)
class Action:
    """The next step: a link (``href``), or a form posted to ``post`` with ``fields`` and the form token."""

    label: str
    href: str | None = None
    post: str | None = None
    fields: tuple[tuple[str, str], ...] = ()


COMPARE_AGAIN = Action("Compare again", href="/#tab=sync")  # a sync's next step: the Sync tab, a comparison afresh


@dataclass(frozen=True)
class Outcome:
    """How a finished request ended: ``tone`` (status.py's), ``word``, ``reason`` ("" for none), ``action``,
    and ``also``, a second way on beside it."""

    tone: str
    word: str
    reason: str = ""
    action: Action | None = None
    also: Action | None = None


# --- the running request's steps ------------------------------------------------------------------------


def steps(job: Job, facts: SongFacts | None = None) -> list[Chip]:
    """The request's steps, as the Requests tab draws the one that runs, and a finished one ``lists_steps`` takes;
    ``facts``: its song's, for where its sheet came from."""
    if peer_kind(job) is not None:  # a sync's or a take's: its stages, each skipped one not drawn
        return [Chip(PEER_STEPS.get(stage.name, stage.label), "failed" if stage.state == INTERRUPTED else stage.state)
                for stage in job.stages if stage.state != "skipped"]
    staged = _staged(job)
    if job.stages and staged is not None:
        return _staged_steps(job, staged)
    if job.stages:
        return _lookup_steps(job, facts)
    chips = []
    for step in job.steps:
        if step.state == "skipped":
            continue
        name = COMMAND_STEPS.get(step.args[0] if step.args else "", step.label)
        state = "failed" if step.state == INTERRUPTED else step.state
        chips.append(Chip(name, state if state in ("waiting", "running", "done", "failed") else "done"))
    return chips


def lists_steps(job: Job) -> bool:
    """Whether the Requests tab lists the steps of ``job`` once it is over: a lookup's, a sheet from a YouTube
    video's, a transcription's, a sheet from an audio file's or a lyrics pick's, that started, as it left them; never
    one cancelled before it ran, nor a request of other commands."""
    return not job.active and job.started_at is not None and (job.looks_up or _staged(job) is not None)


class Staged(NamedTuple):
    """A job of stages over one song (staged.py) as this module reads it: its steps (``table``); the stage of the words
    a Ready one says may wait (``waits``: a sheet's lyrics, a transcription's words); the stage whose words a Ready
    says (``holds``: the chords, or a lyrics pick's lyrics); and the step that names a site and that site in full
    (``sited``, ``site``: a YouTube sheet's Audio, YouTube; a lyrics pick's Lyrics, its record's site; "" for none)."""

    table: StepTable
    waits: str
    holds: str
    sited: str = ""
    site: str = ""


def _staged(job: Job) -> Staged | None:
    """``job`` as a job of stages over one song (``Staged``); None for any other job."""
    if job.from_youtube:
        return Staged(YOUTUBE_STEPS, "lyrics", "chords", "Audio", SITE_NAMES[YOUTUBE_SOURCE])
    if job.transcribes:
        return Staged(TRANSCRIBE_STEPS, "words", "chords")
    if job.from_audio:
        return Staged(AUDIO_STEPS, "lyrics", "chords")
    if job.picks_lyrics:
        return Staged(LYRICS_PICK_STEPS, "lyrics", "lyrics", "Lyrics", _picked_site(job))
    return None


def _picked_site(job: Job) -> str:
    """The site of the record a lyrics pick takes (its ``--record=SITE:ID``), in full (get.py's ``NAMES``: "LRCLIB");
    a site it doesn't know as it is; "" for a pick by its row (``--pick=``), which names none."""
    record = next((arg.removeprefix("--record=") for step in job.steps for arg in step.args
                   if arg.startswith("--record=")), "")
    site = record.partition(":")[0]
    return NAMES.get(site, site)


def _lookup_steps(job: Job, facts: SongFacts | None) -> list[Chip]:
    leaves_songbooks = any(step.args[:1] == (LOOKUP,) and "--no-songbooks" in step.args for step in job.steps)
    by_name = {stage.name: stage for stage in job.stages}
    chips = []
    for name, names in LOOKUP_STEPS:
        if name == "Songbooks" and leaves_songbooks:
            continue
        read = [(by_name[n], _sheet_waited(by_name[n])) for n in names if n in by_name]
        state = _state([s for _, s in read])
        if state is None:
            continue
        if name == "Match":
            chips.append(_match(by_name["match"], state, _found(read)))
        elif name == "Sheet":
            where = _sheet_source(by_name["sheet"], state, facts)
            chips.append(Chip(name, state, SITE_NAMES.get(where, where), _found(read)))
        else:
            chips.append(Chip(name, state, "", _found(read)))
    return chips


def _staged_steps(job: Job, staged: Staged) -> list[Chip]:
    """A staged job's steps, its table's (a sheet from a YouTube video's, a transcription's, a sheet from an audio
    file's, a lyrics pick's): a YouTube sheet's audio skipped for a block, a cooldown or a spent budget is the step that
    stopped it, drawn failed; its sited step names its site (a YouTube sheet's Audio YouTube, a lyrics pick's Lyrics
    its record's; none for a file you gave); a step every stage of which ended skipped, with nothing to do, keeps its
    place, skipped."""
    by_name = {stage.name: stage for stage in job.stages}
    chips = []
    for name, names in staged.table:
        read = [(by_name[n], "failed" if (n == "audio" and by_name[n].state == "skipped" and by_name[n].detail)
                 or by_name[n].state == INTERRUPTED else by_name[n].state) for n in names if n in by_name]
        state = _state([s for _, s in read])
        if state is not None:
            chips.append(Chip(name, state, staged.site if name == staged.sited else "", _found(read)))
    return chips


def _found(read: list[tuple[Stage, str]]) -> str:
    """What a step found, from its stages, each with its state as the step reads it (a sheet a wait stopped, or a
    YouTube sheet's audio, failed): each one done in its words, each one failed in the outcome's (``_stage_reason``)
    when they say something, else in its own; in order, joined by " · "; "" for none. A stage the server cut off
    (``INTERRUPTED``) found nothing: its words are what it said while it ran ("from UG"), no finding."""
    said = [stage.detail if state == "done" else _stage_reason(stage) or stage.detail
            for stage, state in read if state in ("done", "failed") and stage.state != INTERRUPTED]
    return " · ".join(s for s in said if s)


def _sheet_waited(stage: Stage) -> str:
    """A stage's state as its step reads it: the sheet's, skipped for a block, a cooldown or a spent budget, is
    ``failed``, as a site's error leaves it, never a step with nothing to do for the song: it is the step that stopped
    a lookup that ends Not fetched yet. A stage the server stopped (``INTERRUPTED``) is drawn failed too."""
    if stage.state == INTERRUPTED or (stage.name == "sheet" and stage.state == "skipped" and _waited(stage.detail)):
        return "failed"
    return stage.state


def _match(stage: Stage, state: str, found: str) -> Chip:
    """Match, in the offline index of Ultimate Guitar's, and what it ``found``; a song it lacks, plainly: no failure,
    its name saying it. It names that index in every other state, waiting or skipped too: the one index it ever
    matches in, so never a guess, as the Sheet's site would be before it asks one."""
    if state == "done" and stage.detail.startswith(MATCH_NOT_FOUND):
        return Chip(NOT_ON_UG, "plain")
    return Chip("Match", state, SITE_NAMES[MATCHED_IN], found)


def _sheet_source(stage: Stage, state: str, facts: SongFacts | None) -> str:
    """The site a Sheet step names, its tag ("UG", for ``SITE_NAMES``): none while it waits; while it runs, and once it
    failed, the one it said it asks (``SHEET_FROM``); done, where the song's sheet came from
    (``SongFacts.sheet_from``)."""
    if state == "running":
        return _ASKS.get(stage.detail, "")
    if state == "failed":
        return _ASKS.get(stage.running_detail, "")
    if state == "done" and facts is not None:
        return facts.sheet_from
    return ""


def progress(job: Job, line: Line, facts: SongFacts | None, *, now: datetime | None = None) -> dict[str, Any]:
    """What the library page draws under a song's request line (/jobs.json's view): a lookup's ``steps``
    (``Chip.as_json``, each its name, its site, its state and what it found, every step it has from its start) and the
    step in hand (``_in_hand``): its place, ``at``, and ``count``, "3 of 7", its place among them all, so the count only
    rises; ``doing``, right after them, what that step's stage says it does while it runs, a long one
    (status.py ``doing``: "1:20 of 3:45"), which the page says after its place; and ``waits``, true, while
    that step waits for the library (``_waits_for_the_book``: a nightly run holds caracole's lock), which the page says
    in place of its name, the step drawn waiting.
    Nothing (an empty dict) for a request that runs no lookup, one queued or cancelled, and one whose ``line``
    (status.py's) says Ready: its steps fold away, as its song's line opens the sheet. Ended otherwise, its steps
    stay, to show which step stopped: ``at`` and ``count`` name the one that failed, and are left out when none did.
    Nothing either until it has run ``BAR_AFTER`` (``_has_run``) at ``now`` (None: the clock's)."""
    if (not (job.looks_up or _staged(job) is not None) or job.state in ("queued", "cancelled")
            or (line.tone == "ready" and line.text == READY) or not _has_run(job, now)):
        return {}
    chips = steps(job, facts)
    if not chips:
        return {}
    shown: dict[str, Any] = {"steps": [chip.as_json() for chip in chips]}
    at = _in_hand(chips, running=job.state == "running")
    if at is not None:
        shown["at"] = at
        shown["count"] = f"{at + 1} of {len(chips)}"
        told = next((s for s in job.stages if s.state == "running"), None) if job.state == "running" else None
        if told is not None and doing(told):
            shown["doing"] = told.detail
        if job.state == "running" and _waits_for_the_book(job.stages):
            shown["waits"] = True
    return shown


def _waits_for_the_book(stages: list[Stage]) -> bool:
    """Whether the stage that runs waits for the library, a nightly run holding caracole's lock: its detail begins as
    status.py's ``_WAITING``, as ``_stage_line`` reads it for "Waiting for the library…"; the step in hand is that stage's
    (the song's, a lookup's, a sheet from a YouTube video's and a transcription's)."""
    stage = next((s for s in stages if s.state == "running"), None)
    return stage is not None and stage.detail.startswith(_WAITING)


def _has_run(job: Job, now: datetime | None) -> bool:
    """Whether ``job`` has run ``BAR_AFTER`` (read as it is asked, so a test may set it): never, one that never
    started; one over, from its start to its end (to ``now`` when it says no end); one that runs, to ``now``."""
    if job.started_at is None:
        return False
    if not job.active and job.finished_at is not None:
        end = job.finished_at
    else:
        end = now or datetime.now(UTC)
    return end - job.started_at >= BAR_AFTER


def _in_hand(chips: list[Chip], *, running: bool) -> int | None:
    """The place of the step in hand among ``chips``: while the request runs (``running``), the step that runs, else
    the first that waits (between two steps), else the last; once it is over, the first that failed, else none. A
    plain step is over, and a skipped one too."""
    states = [chip.state for chip in chips]
    if not running:
        return states.index("failed") if "failed" in states else None
    for state in ("running", "waiting"):
        if state in states:
            return states.index(state)
    return len(chips) - 1 if chips else None


def _state(states: list[str]) -> str | None:
    """A step's state from its stages'; ``skipped`` once every one ended skipped, with nothing to do for the song;
    None for a step with no stage, not drawn."""
    if not states:
        return None
    if all(s == "skipped" for s in states):
        return "skipped"
    if "running" in states:
        return "running"
    if all(s in _OVER for s in states):
        return "failed" if "failed" in states else "done"
    if any(s in _OVER for s in states):
        return "running"  # between two of its stages
    return "waiting"


# --- how a finished request ended ---------------------------------------------------------------------------


def outcome(job: Job, line: Line, facts: SongFacts | None = None, *, song_id: int | None = None) -> Outcome:
    """The request's outcome, read from its ``line`` (status.py's ``job_line``), its stages and ``facts``;
    ``song_id``: its song's, for the actions that name it, which post its identity key beside it (web/app.py
    ``same_song``: a page shown before its id was another song's does nothing to that one)."""
    again = Action("Try again", post="/jobs/again", fields=(("job", str(job.id)),))
    tone, text = line.tone, line.text
    if job.song_key.startswith(REMOVING) and (tone == "failed" or job.state == INTERRUPTED):
        # what goes is asked again, as of now: never removed unasked
        again = (Action("Try again", post="/remove", fields=(("song", str(job.song_id)),
                                                             ("identity", song_key_of(job.song_key))))
                 if job.song_id is not None else None)
    peer = peer_kind(job)
    if peer is not None and job.state != "cancelled":
        return _peer_outcome(job, peer, line)
    if job.state == INTERRUPTED:  # the server stopped before it was over; a pick's lyrics kept before it, said so
        said = INTERRUPTED_RAN if job.started_at else INTERRUPTED_WAITED
        kept = job.picks_lyrics and any(s.name == "lyrics" and s.state == "done" for s in job.stages)
        return Outcome("waiting", "Interrupted", f"{LYRICS_KEPT} {said}" if kept else said, again)
    if tone == "failed":
        return Outcome("failed", "Failed", _sentence(text), again)
    if tone == "removed":
        return Outcome("removed", text)
    if tone == "cancelled":  # you took it out of the queue: asked for again from the library, never from here
        return Outcome("cancelled", text, CANCELLED)
    staged = _staged(job)
    if tone == "ready":
        href = _href(line.link[1]) if line.link else None
        if text == "Ready":
            said = _staged_holds(job.stages, staged) if staged else _waits(job.stages, after_sheet=True)
            return Outcome("ready", "Ready", said, Action("Open", href=href) if href else None)
        return Outcome("ready", text, "", Action(line.link[0], href=href) if line.link and href else None)
    if tone == "review":
        picker = facts.picker if facts is not None else None
        action = Action("Pick", href=_href(picker)) if picker else _in_library(song_id)
        return Outcome("review", "Needs your pick", IN_REVIEW, action)
    if job.song_key.startswith(LYRICS_CLEAR) and tone == "added":  # "Cleared", "Nothing to clear"
        said = cleared(job)
        if said is not None:
            rest = said.removeprefix("Cleared ")
            return Outcome(tone, "Cleared", _sentence(rest[:1].upper() + rest[1:]))
        word, _, rest = text.partition(": ")
        return Outcome(tone, word.rstrip("."), _sentence(rest[:1].upper() + rest[1:]) if rest else "")
    if job.song_key.startswith(INDEX_READS):  # "Read: …", "Not read: …"
        word, _, rest = text.partition(": ")
        return Outcome(tone, word, _sentence(rest) if rest else "", again if tone == "waiting" else None)
    if tone == "missing" and staged is not None:  # a pick's record gone: asking it again answers alike
        return Outcome("missing", text, _staged_stopped(job.stages, staged.table))
    if tone == "missing":
        return _not_found(job, facts, song_id)
    if tone == "waiting" and staged is not None:
        return Outcome("waiting", text, _staged_stopped(job.stages, staged.table), again)
    if tone == "waiting":
        return Outcome("waiting", text, _waits(job.stages) or ("" if job.stages else NOT_ASKED), again)
    # "Added · fetched tonight": the word, then the reason; any other line ("Ignored · overrides.toml") whole
    word, _, rest = text.partition(" · ") if text.startswith("Added · ") else (text, "", "")
    return Outcome(tone, word, _sentence(rest[:1].upper() + rest[1:]) if rest else "")


def _peer_outcome(job: Job, kind: str, line: Line) -> Outcome:
    """A sync, a take or a pull over: Synced or Taken, what it took and gave, and what it left; else how it failed or
    was stopped. A sync's next step is a comparison afresh in the Sync tab, never Try again (its choices were made on a
    comparison that is past); a take's or a pull's is the other caracole's to send again."""
    action = COMPARE_AGAIN if kind == "sync" else None
    taken = sum(1 for _, said, _ in job.units if said == "taken")
    given = sum(1 for _, said, _ in job.units if said == "given")
    left = len(changes_left(job))
    parts = [f"{plural(taken, 'change')} taken"] if taken or kind != "sync" else []
    gave = [f"{plural(given, 'change')} given"] if given else []
    said = (", ".join(parts + gave)).capitalize() + "." if parts or gave else "Nothing changed in either library."
    kept = f" {plural(left, 'change')} left as {'it was' if left == 1 else 'they were'}." if left else ""
    # Changes taken or given, then a failure (any stage after them: the give, a push of several, the agreement, the
    # phone's copy of the pages, the indexes; or the server stopping it): what was shared said first, as the Sync
    # sheet titles it "Synced with", then the failure, never doubling what its words say already.
    shared = bool(taken or given)
    if job.state == INTERRUPTED:
        ran, waited = _INTERRUPTED.get(kind, (INTERRUPTED_RAN, INTERRUPTED_WAITED))
        stopped = ran if job.started_at else waited
        return Outcome("waiting", "Interrupted", f"{said}{kept} {stopped}" if shared else stopped, action)
    after = shared and (line.tone == "failed" or any(s.state == "failed" for s in job.stages))
    if line.tone == "failed" and not after:
        return Outcome("failed", "Failed", _sentence(line.text), action)
    if kind in _NO_UNITS:  # what its one stage said it did
        said = next((s.detail for s in job.stages if s.state == "done" and s.detail), "")
        return Outcome(line.tone, line.text, _sentence(said) if said else "")
    skipped = indexes_skipped(job.stages)
    also = f" {skipped}." if skipped else ""
    if after:
        failure = _sentence(line.text)
        if _GIVEN_SO_FAR.search(failure):  # the give's failure counts what it gave: said there alone
            said = (", ".join(parts)).capitalize() + "." if parts else ""
        reason = " ".join(words for words in ((said + kept).strip(), failure) if words)
        if line.tone == "failed":
            return Outcome("failed", "Failed", reason, action)
        return Outcome("waiting", _PEER_DONE[kind], reason, action)
    if line.tone == "ready":
        return Outcome("ready", line.text, said + also)
    word = line.text.partition(" · ")[0] if left else "Not taken"
    reason = f"{said} {plural(left, 'change')} left as {'it was' if left == 1 else 'they were'}." if left else (
        _sentence(line.text))
    return Outcome("waiting", word, reason + also, action)


def indexes_skipped(stages: list[Stage]) -> str | None:
    """Why a sync's index stage took and gave no index, when it skipped them for the other's database of another
    schema (its detail ``sync_routes.INDEXES_NEWER`` or ``INDEXES_OLDER``, as ``caracole peer sync`` said it); None
    for one skipped for nothing newer or left out, and for any other."""
    from caracole.web.sync_routes import INDEXES_NEWER, INDEXES_OLDER

    return next((s.detail for s in stages if s.name == "index" and s.state == "skipped"
                 and s.detail in (INDEXES_NEWER, INDEXES_OLDER)), None)


def _not_found(job: Job, facts: SongFacts | None, song_id: int | None) -> Outcome:
    """Not found: Ultimate Guitar has no chords for it once the fetch asked it (or, when the tab pages read for it
    named no page of the artist's, that their page wasn't found: ``UG_PAGE_UNFOUND``), else, for a song the offline
    index didn't match, the index lacks it under this name; then what the lookup got elsewhere, or what the
    local indexes have elsewhere. A song the index didn't match goes on to what caracole search finds for
    it; any other, with nothing elsewhere, is requested by name."""
    unmatched = facts is not None and facts.not_found
    unfound = any(s.name in ("sheet", "ug") and UG_PAGE_UNFOUND in s.detail for s in job.stages)
    head = (UG_PAGE_UNFOUND if unfound else NO_CHORDS) if facts is not None and facts.asked_ug else (
        NOT_INDEXED if unmatched else "")
    search = (Action("Search the catalogue", href=f"/review?song={song_id}")
              if unmatched and song_id is not None else None)
    if any(s.name == "gtptabs" and s.state == "done" and s.detail == GTPTABS_KEPT for s in job.stages):
        return Outcome("missing", "Not on the sites", _joined(head, "Got a Guitar Pro file from gtptabs"),
                       _in_library(song_id), search)
    where = facts.elsewhere if facts is not None else None
    if where is not None and song_id is not None and where[0] in _ELSEWHERE:
        source, url = where
        fields = (("song", str(song_id)), ("identity", song_key_of(job.song_key)),
                  *((("lacuerda", url),) if source == "lacuerda" else ()))
        return Outcome("missing", "Not on the sites", _joined(head, _ELSEWHERE[source]),
                       Action("Fetch from there", post="/lookup", fields=fields), search)
    return Outcome("missing", "Not on the sites", _sentence(head),
                   search or Action("Ask by name", href="/#" + urlencode({"q": job.display or job.title})))


def _joined(head: str, rest: str) -> str:
    return _sentence(f"{head}. {rest}" if head else rest)


def _in_library(song_id: int | None) -> Action | None:
    return Action("Open in the library", href=f"/#song={song_id}") if song_id is not None else None


def _waits(stages: list[Stage], *, after_sheet: bool = False) -> str:
    """The first stage's wait or error, in two short sentences ("LRCLIB answered 503. The lyrics wait until
    tonight."); "" for none. ``after_sheet``: the stages after the sheet only, for a song whose sheet is there."""
    names = [name for _, group in LOOKUP_STEPS[3 if after_sheet else 2:] for name in group]
    by_name = {stage.name: stage for stage in stages}
    return next((said for name in names if name in by_name and (said := _stage_reason(by_name[name]))), "")


def _staged_holds(stages: list[Stage], staged: Staged) -> str:
    """A staged job that is ready (a sheet from a YouTube video, a transcription, a lyrics pick): what it holds (its
    ``holds`` stage's words: a sheet's chords, a pick's lyrics), or, when the stage of its words (``waits``: the sheet's
    lyrics, the transcription's words) waits, why; and a sheet whose lyrics were done but whose words (the words stage
    of a YouTube sheet, which hears them after the lyrics) failed, its chords' words then why they couldn't be
    heard."""
    by_name = {stage.name: stage for stage in stages}
    waited, held = by_name.get(staged.waits), by_name.get(staged.holds)
    heard = next((by_name[n] for n in ("vocals", "words") if n in by_name and by_name[n].state == "failed"
                  and by_name[n].detail), None)  # whichever stage of the Words step failed
    if (staged.waits == "lyrics" and waited is not None and waited.state == "done" and heard is not None
            and held is not None and held.detail):
        return f"{_capital(held.detail).rstrip('.')}: the words couldn't be heard here ({heard.detail})."
    if waited is not None and waited.state in ("skipped", "failed") and waited.detail:
        return _capital(waited.detail)
    said = _capital(held.detail.removeprefix("up to date: ")) if held is not None and held.detail else ""
    chords = by_name.get("chords")
    if (staged.holds != "chords" and chords is not None and chords.state == "skipped" and chords.detail
            and chords.detail != NO_NEW):  # what became of the sheet: its own sentence after what was kept
        return f"{said} {_capital(chords.detail)}".strip()
    return said


def _staged_stopped(stages: list[Stage], table: StepTable) -> str:
    """A staged job not made: the first of its stages after the song's (``table``'s, its steps') that stopped it, in
    its words."""
    names = {name for _, group in table for name in group if name != "song"}
    return next((_capital(stage.detail) for stage in stages
                 if stage.name in names and stage.state in ("skipped", "failed") and stage.detail), "")


def _capital(text: str) -> str:
    return _sentence(text[:1].upper() + text[1:])


def _stage_reason(stage: Stage) -> str:
    detail = stage.detail.strip()
    if stage.name in ("pdf", "songbooks"):  # a refusal of caracole's own, in its own words
        return _sentence(detail) if stage.state == "failed" and detail else ""
    if stage.name not in _WHAT:
        return ""
    what, verb = _WHAT[stage.name]
    waits = f"{what[:1].upper()}{what[1:]} {verb}"  # the second sentence's start
    if stage.state == "failed" and (m := _FAILED.match(detail)):
        status = _STATUS.match(m["why"])
        answered = f"answered {status[1]}" if status else "failed"
        return f"{m['site']} {answered}. {waits} until tonight."
    if stage.state != "skipped":
        return ""
    if UG_PAGE_UNKNOWN in detail:  # UG asked nothing, its page for the artist unknown: no wait, the way on
        return _sentence(UG_PAGE_UNKNOWN)
    if m := _BLOCKED.match(detail):
        return f"{m['site']} turned us back. {waits} until {m['until'] or 'it cools down'}."
    if m := _COOLING.match(detail):
        return f"Waiting out {m['site']} until {m['until']}. {waits}."
    if m := _SPENT.match(detail):
        spent = m["spent"]
        return f"{spent[:1].upper()}{spent[1:]}. {waits} until tonight."
    return ""


def _sentence(text: str) -> str:
    text = text.strip()
    return text if not text or text.endswith((".", "!", "?", "…")) else text + "."


def _href(href: str) -> str:
    """A link of status.py's, relative to the library page at /, as an address from any page."""
    return href if href.startswith(("/", "https://", "http://")) else "/" + href


# --- what the local indexes have elsewhere -----------------------------------------------------------------


def elsewhere(conn: sqlite3.Connection, cfg: Config, song: Song, job: Job, now: datetime) -> tuple[str, str] | None:
    """For a song a fetch left without a sheet: a sheet LaCuerda's index holds of it (``("lacuerda", its
    page)``), else a gtptabs.com page whose title its index lists for a song with no Guitar Pro file
    (``("gtptabs", the page)``); None for neither. A site a new lookup would skip again is none: one the
    job's lookup asked already, one that cools down after a block now, one its stage skipped for a block,
    a cooldown or a spent budget, and LaCuerda once asked about the song this month (``asked_lately``),
    as gtptabs.com (``title_page``). It reads the local tables alone, and sends nothing."""
    from caracole.gtptabs_fetch import title_page
    from caracole.health import is_cooling
    from caracole.lacuerda_fetch import asked_lately
    from caracole.lacuerda_index import sheet_page

    if song.status == "ignored":
        return None
    by_name = {stage.name: stage for stage in job.stages}

    def may_ask(provider: str) -> bool:
        stage = by_name.get(provider)
        if stage is not None and (stage.state == "done" or stage.detail.startswith("asked already")
                                  or stage.state == "skipped" and _waited(stage.detail)):
            return False
        return not is_cooling(conn, provider, now)

    if may_ask("lacuerda") and not asked_lately(song, now):
        page = sheet_page(conn, song.artists or [song.artist], song.title)
        if page is not None:
            return "lacuerda", page
    if cfg.provider("gtptabs").enabled and may_ask("gtptabs"):
        page = title_page(conn, song, now)
        if page is not None:
            return "gtptabs", page
    return None


def _waited(detail: str) -> bool:
    """Whether a stage was skipped for a block, a cooldown or a spent budget, in get.py's words."""
    detail = detail.strip()
    return bool(_BLOCKED.match(detail) or _COOLING.match(detail) or _SPENT.match(detail))
