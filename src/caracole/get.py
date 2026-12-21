"""One song looked up now: ``caracole get``, which caracole serve's lookups run too.

The nightly run fills the library in bulk; a lookup is the one song you want to
play now, so it does the whole run's work for that song alone, in one process,
sheet first, at the interactive pace (commands/_common.py): a quarter of a second
between two requests to a site, a few requests per site, and an hourly budget.
Its stages, in order, each reported as it starts and ends (``Progress``):

- ``song``: the song, found in the library or added to wanted.txt as
  ``caracole add`` adds it, then synced; the Ultimate Guitar song you picked
  recorded under ``[match]`` in overrides.toml, and the tab under ``[pin]``,
  in place of the song's pin of its kind group alone (``_other_pins``); the
  LaCuerda song or version you picked under ``[lacuerda]``, the harptabs.com tab
  under ``[harptabs]``, and the chart of iReal Pro's forum under ``[ireal]``.
- ``match``: matched against the offline index, alone.
- ``sheet``: the LaCuerda sheet you picked, first (its version's page, and its
  artist's page when the index doesn't name its best version). Else, or when
  LaCuerda can't give it now (said first: a failure, a cooldown, the Ultimate
  Guitar tab you pinned, which no pick replaces), Ultimate Guitar's sheet, from
  as few pages as can be: one page lists every version of its kind with its
  rating, and the best rated is kept (two requests at most; one when the first
  page read is the best). Without one, LaCuerda's, for a song LaCuerda would
  be asked about tonight. The sheet is readable from here on
  (``Progress.readable``). Running, the stage says which site it asks
  (``SHEET_FROM``), once it asks one and again when it turns to the other, for
  caracole serve's line and its Sheet step. Without one from either, iReal Pro's
  forum's chart, from the index the nightly run keeps, for a song it has one of
  (ireal_fetch.py ``wants_a_chart``: no request and no client otherwise), or the
  chart you picked, recorded under ``[ireal]``, asked first; a pick whose thread
  holds no chart of the song's title (nor one chart alone) says so
  (``IREAL_NONE``), before what Ultimate Guitar, asked after it, kept.
- ``pdf``: ChordPro and the PDF (render.py), and the HTML viewer where render
  writes one, for this song alone (``render_all``'s ``song_ids``): another
  song's failure, or its wait for a CJK font, is not this one's.
- ``lyrics``: LRCLIB, then Megalobiz for the timed lyrics LRCLIB left the song without (megalobiz_fetch.py), then
  AZLyrics for a song still without any (azlyrics_fetch.py).
- ``ug``: Ultimate Guitar again, as the nightly run would: the top sheets
  scored against the lyrics (a better one replaces the first, and the others
  are kept beside it, said as "kept beside it: tab B, tab C"), and the text
  tab. It spends only what leaves ``SHEETS_SHARE`` of the hour's
  lookup requests to UG for sheets (``after_the_sheet``), so that an evening
  of lookups keeps getting them.
- ``lacuerda``: LaCuerda, for a Spanish song without a complete sheet; within
  ``SHEETS_SHARE`` too, once the song has a sheet.
- ``gtptabs``: a Guitar Pro file from gtptabs.com, from the index the nightly
  run keeps.
- ``harptabs``: a harmonica tab from harptabs.com, from the index the nightly run
  keeps: the song's candidates read at the lookup pace (harptabs_fetch.py), or the
  tab you picked, recorded under ``[harptabs]``.
- ``gametabs``: a text tab of game music from gametabs.net, from the index the
  nightly run keeps: the song's candidates read at the lookup pace
  (gametabs_fetch.py), or the tab you picked, recorded under ``[gametabs]``.
- ``pages``: the PDF again if the sheet changed, and the page of each harmonica
  tab the song keeps (a song with no sheet's too), then _todo.md and index.html.
- ``songbooks``: the songbooks of songbooks.toml that list the song, made again
  as ``caracole songbook render`` does (a songbook whose inputs did not change
  is left as it is), then _todo.md and index.html again once one was, as they
  show each songbook's files; the others are left alone, and a songbooks.toml
  that can't be read is said and stops nothing.

A block cools its site down and ends that site's stages; a spent budget (the
lookup's or the hour's) and a provider's error leave the song to the nightly
run; neither is a failure, and neither makes a song not found. Nor is a file
that would go where another song, whose name makes the same folder, keeps one
(``library.SharedFolder``): the stage fails, saying so, and nothing is written
over it. The lookup takes caracole's lock in the lookups' lane (``exclusive(...,
lane=True)``), and a nightly run that holds it lets the lookup go first at its
next pause, or between two songs for work that sends no request (auto-chords,
the PDF pass; ``_common.hand_over``). Another lookup in the lane takes turns with
it (``_common.pass_turn``): this one lets it go first before each request but a
client's first, and between two stages (``_turn``), never inside one, and after
a turn reads overrides.toml and its song again, as the other may have pinned a
tab or written the song's row; a song that left the library meanwhile (removed, or
merged into a song of the same name) ends the lookup there, a refusal its song
stage says, the stages left skipped (``_left``). Its good run at a site is what
its own client was answered (``answered_any``), never read by its run id, which
another lookup of the same second shares.
"""

from __future__ import annotations

import json
import logging
import math
import subprocess
import time
from collections.abc import Callable, Mapping
from contextlib import closing
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from caracole import stamps
from caracole.config import Config
from caracole.http import BudgetExhausted, ProviderBlocked, ProviderError

log = logging.getLogger(__name__)

STAGES = (
    ("song", "Find the song"),
    ("match", "Match on UG's catalogue"),
    ("sheet", "Sheet"),
    ("pdf", "PDF"),
    ("lyrics", "Lyrics"),
    ("ug", "UG: versions scored, tab"),
    ("lacuerda", "LaCuerda"),
    ("gtptabs", "Guitar Pro file from gtptabs"),
    ("harptabs", "Harmonica tab from harptabs"),
    ("gametabs", "Game music tab from gametabs"),
    ("pages", "The library page"),
    ("songbooks", "Its songbooks"),
)
STAGE_LABELS = dict(STAGES)
NAMES = {"ug": "Ultimate Guitar", "lrclib": "LRCLIB", "megalobiz": "Megalobiz", "azlyrics": "AZLyrics",
         "lacuerda": "LaCuerda", "gtptabs": "gtptabs.com", "harptabs": "harptabs.com", "gametabs": "gametabs.net",
         "ireal": "iReal Pro's forum"}
PROGRESS_PREFIX = "caracole-progress: "  # a JSON line of `caracole get --progress`
_FIRST_PAGES = 1  # versions pages read before the first sheet is kept: the first lists them all
_FIRST_SCORED = 1  # sheets fetched for it: the best rated
SHEETS_SHARE = 0.5  # of an hour's lookup requests to a site, kept for sheets: what follows one spends the rest
# A running sheet stage's detail, once it asks a site: the site it asks now, which caracole serve's line follows
# (web/status.py), "Fetching from LaCuerda" rather than Ultimate Guitar's, and its Sheet step ("Sheet LaCuerda").
SHEET_FROM = {"lacuerda": "from LaCuerda", "ug": "from UG", "ireal": "from iReal Pro"}
# How the match stage begins for a song the offline index lacks, which caracole serve's Match step reads
# ("Match: not on UG").
MATCH_NOT_FOUND = "not in UG's catalogue"
GTPTABS_KEPT = "Guitar Pro file downloaded"  # the gtptabs stage's detail for a file kept, which caracole serve reads
HARPTABS_KEPT = "harmonica tab kept"  # the harptabs stage's detail for a tab kept
GAMETABS_KEPT = "game music tab kept"  # the gametabs stage's detail for a tab kept
IREAL_KEPT = "chart kept from iReal Pro"  # the sheet stage's detail for iReal Pro's chart kept as the sheet
IREAL_NONE = "iReal Pro's forum: no chart titled “{title}” in that thread"  # a chart you picked that is no chart kept
# The sheet stage's detail for a song Ultimate Guitar can't be asked about, which caracole serve reads.
NOT_IN_INDEX = "not in UG's catalogue, and its artist's UG page is unknown"
# The two UG stages' detail for a pass that asked UG nothing, no address of the artist's page being known
# (ug/fetch.py's ``SongFetchOutcome.artist_page`` UNKNOWN: nothing marked checked), and for one whose tab pages
# read taught none (UNFOUND: checked, as UG was asked); caracole serve's outcome says either (web/outcome.py).
UG_PAGE_UNKNOWN = "UG not asked: its page for this artist isn't known; paste a link to one of their tabs on UG"
# The lyrics stage's words for AZLyrics not asked, the artist's name giving no address of their page (a name in another
# script: azlyrics_fetch.unaddressed); nothing is marked (LookupWords.AZ_NO_ADDRESS on the phone).
AZ_NO_ADDRESS = "AZLyrics not asked: its page for this artist isn't known"
# The lacuerda stage's words, skipped, for a LaCuerda song you picked whose row in the index (LaCuerda's own listing)
# names no chords version: nothing asked, nothing marked (lacuerda_fetch.lists_no_chords; LaCuerdaStages on the phone).
# The harptabs stage's words for a song whose every page to read robots.txt closes: asked nothing, its file the answer,
# so the miss stands (harptabs_fetch.closed_to_caracole; HarpTabsStage.CLOSED on the phone).
HARPTABS_CLOSED = "harptabs' robots.txt closes its pages of this song to caracole"
LACUERDA_LISTS_NO_CHORDS = "your LaCuerda pick waits: LaCuerda lists no chords for it"
UG_PAGE_UNFOUND = "UG's page for this artist wasn't found; paste a link to one of their tabs on UG"
# The words of a caracole with no ChordPro, no wanted.txt and no index.html to write (the phone's: android/): its
# song stage for a song new to it, its pdf stage while it makes no page of the song (skipped) and once it makes them,
# and its pages stage, whose library page is made as it is asked for. Used by nothing here but the conformance corpus
# (tests/test_conformance_lookup.py).
ADDED = "added to the library"
NO_PDFS = "no PDFs on this caracole"
PAGES_MADE = "pages made; no PDFs on this caracole"
LIBRARY_PAGE = "the library shows it as it is now"


@dataclass(frozen=True)
class LookupRequest:
    """A song to look up now, by name; ``songbooks`` False leaves the stage that makes its songbooks again; ``ug`` ("artist-key/song-key") is the Ultimate Guitar song you
    picked, ``tab`` the tab (its page's address, or its id), ``lacuerda`` the LaCuerda song or version
    (its page's address), ``harptabs`` the harptabs.com tab (its page's address), ``gametabs`` the gametabs.net tab
    (its page's address), ``ireal`` the chart of iReal Pro's forum (its thread's address, its post's anchor)."""

    artist: str
    title: str
    album: str | None = None
    duration_ms: int | None = None
    ug: str | None = None
    tab: str | None = None
    lacuerda: str | None = None
    harptabs: str | None = None
    gametabs: str | None = None
    ireal: str | None = None
    songbooks: bool = True  # False: leave the songbooks to a job that makes them once (Get the missing songs)

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}"


@dataclass
class LookupResult:
    song_id: int | None = None
    display: str = ""
    states: dict[str, str] = field(default_factory=dict)
    details: dict[str, str] = field(default_factory=dict)
    sheet: Path | None = None  # the readable sheet, in the library
    files: dict[str, str] = field(default_factory=dict)  # name -> library-relative path
    seconds_to_sheet: float | None = None
    seconds: float = 0.0
    requests: dict[str, int] = field(default_factory=dict)
    bug: str | None = None
    refused: str | None = None

    @property
    def ok(self) -> bool:
        """No bug: a block, a spent budget or a site's error is expected, and no failure of caracole."""
        return self.bug is None


class Progress:
    """What a lookup reports; subclasses print it, or pass it on to caracole serve."""

    def stage(self, name: str, state: str, detail: str = "") -> None:
        """A stage starts (``running``) or ends: ``done``, ``skipped`` (nothing to do, or left for the
        nightly run) or ``failed`` (a site's error, or a bug)."""

    def readable(self, files: Mapping[str, str], seconds: float) -> None:
        """The song's sheet can be read: ``files`` names its library-relative paths (``sheet``, and
        ``pdf`` and ``viewer`` once they are there), ``seconds`` after the lookup began."""

    def song(self, song_id: int, display: str) -> None:
        """The song the lookup is about, once it is in the library."""

    def refused(self, videos: list[dict[str, str]]) -> None:
        """The videos a search of YouTube answered, none of which fits the song, each with why (youtube.py
        ``refused``; none: it answered none): a sheet from YouTube's (youtube_sheet.py)."""


def progress_line(event: Mapping[str, Any]) -> str:
    """A progress event as a line of `caracole get --progress`."""
    return PROGRESS_PREFIX + json.dumps(dict(event), ensure_ascii=False, separators=(",", ":"))


def read_progress_line(line: str) -> dict[str, Any] | None:
    """The event in a line `caracole get --progress` printed, or None for any other line."""
    if not line.startswith(PROGRESS_PREFIX):
        return None
    try:
        event = json.loads(line[len(PROGRESS_PREFIX):])
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def kept_sheet(conn, song):
    """The song's kept sheet (a ``library.KeptFile``): the human one, else the auto-chords one; or None."""
    from caracole.library import kept_files
    from caracole.songs import SHEET_FILE_NAMES

    kept = {f.name: f for f in kept_files(conn, song.id)}
    return next((kept[n] for n in SHEET_FILE_NAMES if n in kept), None)


def readable_files(conn, library_dir: Path, song, *, auto: bool = False) -> dict[str, str]:
    """Where the song's sheet can be read, as paths in the library: ``sheet`` (its text), and ``pdf`` and
    ``viewer`` (render's HTML viewer) when they are there. Empty without a kept sheet. ``auto``: its auto sheet's,
    whatever human sheet it has (a staged job's, which made it)."""
    from caracole.library import kept_files, song_dir
    from caracole.songs import AUTO_SHEET

    kept = (next((f for f in kept_files(conn, song.id) if f.name == AUTO_SHEET), None) if auto
            else kept_sheet(conn, song))
    if kept is None:
        return {}
    folder, base, stem = song_dir(library_dir, song), Path(kept.path).parent, Path(kept.name).stem
    files = {"sheet": kept.path}
    for name, file in (("pdf", f"{stem}.pdf"), ("viewer", f"{stem}.html")):
        if (folder / file).is_file():
            files[name] = (base / file).as_posix()
    return files


def _sheet_said(out) -> tuple[str, str] | str:
    """The sheet stage's words for what its UG pass (a ``SongFetchOutcome``) kept: the tab, or that UG kept none;
    skipped with ``UG_PAGE_UNKNOWN`` when it asked nothing, the artist's page unknown, and ``UG_PAGE_UNFOUND`` when
    the tab pages read named none."""
    from caracole.ug.fetch import PAGE_UNFOUND, PAGE_UNKNOWN

    if out.sheet is not None:
        return f"tab {out.sheet} from UG"
    if out.artist_page == PAGE_UNKNOWN:
        return "skipped", UG_PAGE_UNKNOWN
    return UG_PAGE_UNFOUND if out.artist_page == PAGE_UNFOUND else "UG has no sheet to keep"


def _rest_said(out) -> tuple[str, str] | str:
    """The ug stage's words for what its pass kept: "sheet N · tab M · kept beside it: tab A, tab B"; with nothing
    kept, why when the artist's page wasn't read (as ``_sheet_said``); and each pinned tab UG answered gone (404),
    which pins nothing."""
    from caracole.ug.fetch import PAGE_UNFOUND, PAGE_UNKNOWN

    gone = [f"pinned tab {t} is gone from UG" for t in out.gone_pins]
    if out.sheet is None and out.tab is None and not out.kept_versions:
        if out.artist_page == PAGE_UNKNOWN:
            return "skipped", " · ".join([UG_PAGE_UNKNOWN, *gone])
        if out.artist_page == PAGE_UNFOUND:
            return " · ".join([UG_PAGE_UNFOUND, *gone])
    parts = [f"sheet {out.sheet}" if out.sheet is not None else "no UG sheet"]
    if out.tab is not None:
        parts.append(f"tab {out.tab}")
    if out.kept_versions:
        parts.append("kept beside it: " + ", ".join(f"tab {t}" for t in out.kept_versions))
    return " · ".join(parts + gone)


class _Stop(Exception):
    """The lookup can't go on (an ignored song, a pick that isn't one): said in the song's stage."""


class _Lookup:
    def __init__(self, cfg: Config, request: LookupRequest, progress: Progress, *, runner: Callable,
                 now: datetime | None, clock: Callable[[], float]):
        from caracole.commands._common import handoffs, lookup_run_id, utcnow

        self.cfg, self.request, self.progress = cfg, request, progress
        self.runner, self.clock = runner, clock
        self.started = clock()
        self.now = (now or utcnow()).replace(microsecond=0)
        self.run_id = lookup_run_id(self.now)
        self.result = LookupResult(display=request.display)
        self.clients: dict[str, Any] = {}
        self.blocked: set[str] = set()
        self.failed: set[str] = set()
        self.kept_for_sheets: set[str] = set()  # sites whose client a stage after the sheet holds to SHEETS_SHARE
        self.lacuerda_asked = False
        self.lacuerda_said: tuple[str, str] = ("done", "")  # what LaCuerda's first ask came to
        self.running: str | None = None  # the stage running
        self.sheet_from: str | None = None  # the site the sheet stage said it asks (SHEET_FROM), if it said one
        self.conn = None
        self.overrides = None
        self.asked_under_name = False  # the lyrics stage's: a site asked under [lyrics]' name (``lyrics``)
        self.song = None
        self.sheet_version: int | None = None
        # The handoffs (``_common.handoffs``) the overrides and the song were read at: a turn since, they are read
        # again (``_turn``). Now's, so that a stage run with no ``run`` reads nothing again.
        self.handed = handoffs()

    # --- reporting --------------------------------------------------------------------------------

    def _report(self, name: str, state: str, detail: str = "") -> None:
        self.result.states[name] = state
        if state != "running":
            self.result.details[name] = detail
        self.progress.stage(name, state, detail)

    def stage(self, name: str, run: Callable[[], tuple[str, str] | str | None]) -> None:
        """Run one stage, after a turn (``_turn``); what it returns is its end, ``(state, detail)`` or a detail of
        ``done``."""
        self._turn()
        self._report(name, "running")
        self.running = name
        try:
            out = run()
        except _Stop:
            raise
        except Exception as e:  # a bug: say so, go on with the other stages, exit 1 at the end
            if self._gone():  # the song left the library at a turn in this stage: what failed after it is no bug
                raise self._left() from e
            log.error("The %s stage failed: %s: %s. That's a bug in caracole; its traceback follows.", name,
                      type(e).__name__, e, exc_info=True)
            self.result.bug = self.result.bug or f"{name}: {type(e).__name__}: {e}"
            self._report(name, "failed", f"a bug in caracole: {type(e).__name__}: {e}")
            return
        finally:
            self.running = None
        state, detail = out if isinstance(out, tuple) else ("done", out or "")
        self._report(name, state, detail)
        self._check_readable()

    def _turn(self) -> None:
        """Between two stages, the next lookup in the lane goes first (``pass_turn``: none waits, or this one isn't
        in the lane, and nothing happens), outside any transaction. After a turn, here or in a client's pause
        since the last stage, overrides.toml and the song are read again, as the other lookup may have pinned a
        tab or written the song's row: what this one does next keeps to them, and its index.html shows them. A song
        that left the library meanwhile ends the lookup (``_left``)."""
        from caracole.commands._common import handoffs, overrides_since, pass_turn
        from caracole.songs import get_song

        pass_turn(self.cfg, self.conn)
        if handoffs() == self.handed:
            return
        self.overrides = overrides_since(self.cfg, self.overrides, self.handed)
        if self.song is not None:
            try:
                self.song = get_song(self.conn, self.song.id)
            except KeyError:
                raise self._left() from None
        self.handed = handoffs()

    def _overrides_now(self) -> Any:
        """overrides.toml as it is now: what a lyrics pass reads again once its client handed the lock over (lyrics.py
        ``Turns``)."""
        from caracole.overrides import load_overrides

        return load_overrides(self.cfg.overrides_file)

    def _gone(self) -> bool:
        """Whether the lookup's song left the library after it was found (``_left``); False when the database can't
        say."""
        import sqlite3

        if self.song is None or self.conn is None:
            return False
        try:
            return self.conn.execute("SELECT 1 FROM songs WHERE id = ?", (self.song.id,)).fetchone() is None
        except sqlite3.Error:
            return False

    def _left(self) -> _Stop:
        """The song left the library at a turn: another caracole took it out, or merged it into a song of the same
        name as it made the keys current. The lookup ends there, as a refusal: the song stage says so, the stages
        that hadn't ended are skipped (``_refuse``), and nothing is a bug."""
        return _Stop(f"{self.song.display} left the library during this fetch (removed, or merged into a song of the "
                     "same name)")

    # --- clients and the sites ------------------------------------------------------------------------

    def _usable(self, provider: str) -> str | None:
        """Why a site can't be asked now, or None when it can."""
        from caracole.health import get_state, is_cooling

        if not self.cfg.provider(provider).enabled:
            return f"{NAMES[provider]} is off (caracole.toml)"
        if provider in self.blocked:
            return f"{NAMES[provider]} turned us back; we wait it out, and tonight's run asks again"
        if provider in self.failed:
            return f"{NAMES[provider]} failed earlier in this fetch; tried again tonight"
        if is_cooling(self.conn, provider, self.now):
            until = get_state(self.conn, provider).cooldown_until
            return f"Waiting out {NAMES[provider]} until {stamps.said_soon(until, 'later')}"
        return None

    def client(self, provider: str):
        from caracole.commands._common import make_client

        if provider not in self.clients:
            self.clients[provider] = make_client(self.cfg, self.conn, provider, self.run_id, interactive=True)
        return self.clients[provider]

    def asking(self, provider: str, work: Callable[[Any], tuple[str, str] | str]) -> tuple[str, str] | str:
        """Ask a site, the way every stage does: a block, a spent budget or an error ends it as it ends a
        nightly step, without a miss."""
        from caracole.health import record_block, record_error
        from caracole.library import SharedFolder
        from caracole.report import shared_folder

        why = self._usable(provider)
        if why is not None:
            self._owed(provider)
            return "skipped", why
        client = self.client(provider)
        try:
            return work(client)
        except ProviderBlocked as e:
            self._owed(provider)
            state = record_block(self.conn, e.provider, self.now, str(e))
            self.blocked.add(e.provider)
            until = stamps.said_soon(state.cooldown_until, "later")
            return "skipped", (f"{NAMES[e.provider]} turned us back ({e}). No more asks until {until}. "
                               "Nothing marked not on the sites.")
        except BudgetExhausted as e:
            self._owed(provider)
            p = self.cfg.provider(e.provider)
            # Kept for sheets: by the cut after_the_sheet made, or by the reserve after another lookup's turn
            if e.provider in self.kept_for_sheets or getattr(client, "kept_back", False):
                spent = self._kept_for_sheets(e.provider)
            elif client.policy.budget < p.lookup_requests:
                spent = f"no more asks of {NAMES[e.provider]} this hour ({p.lookup_per_hour} spent)"
            else:
                spent = f"this fetch's {p.lookup_requests} asks of {NAMES[e.provider]} are spent"
            return "skipped", f"{spent}; tonight's run does the rest"
        except ProviderError as e:
            self._owed(provider)
            record_error(self.conn, e.provider, self.now, str(e))
            self.failed.add(e.provider)  # as in a nightly step: an error ends the site's part for this lookup
            return "failed", f"{NAMES.get(e.provider, e.provider)} failed ({e}); tried again tonight"
        except SharedFolder as e:  # nothing written over the other song's file: this one waits, as in the run
            return "failed", shared_folder(e).text

    def _owed(self, provider: str) -> None:
        """A song whose Ultimate Guitar part a cooldown, a block, a spent budget or an error cut short is
        marked to fetch, as ``caracole fetch --song`` marks it: asked for, it is owed a fetch at night,
        even when it was clean (fetched before, nothing new). caracole serve's line then says Not fetched
        yet, and the nightly run does fetch it."""
        from caracole.songs import get_song, update_song

        if provider != "ug" or self.song is None:
            return
        song = get_song(self.conn, self.song.id)
        if song.match_decision in ("accept", "pinned") and not song.ug_dirty:
            update_song(self.conn, song.id, ug_dirty=True)

    def after_the_sheet(self, provider: str, work: Callable[[Any], tuple[str, str] | str]) -> tuple[str, str] | str:
        """Ask a site for what follows the sheet, which the nightly run would do anyway: within what leaves
        ``SHEETS_SHARE`` of the hour's lookup requests to it for sheets, so an evening of songs looked up
        on the spot keeps getting them. The client keeps that share (its ``reserve``) when it counts the
        hour again after another lookup's turn."""
        from caracole.commands._common import lookup_requests_used

        p = self.cfg.provider(provider)
        reserve = math.ceil(p.lookup_per_hour * SHEETS_SHARE)
        left = p.lookup_per_hour - reserve - lookup_requests_used(self.conn, provider)
        if left <= 0 and self._usable(provider) is None:
            self._owed(provider)  # cut short as a spent budget cuts it: owed a fetch at night
            return "skipped", f"{self._kept_for_sheets(provider)}; tonight's run does the rest"

        def within(client) -> tuple[str, str] | str:
            client.reserve = reserve  # the share for sheets, kept after a turn too (a lane client's)
            if client.requests_made + left < client.policy.budget:  # no stage after it asks this site for a sheet
                client.policy = replace(client.policy, budget=client.requests_made + left)
                self.kept_for_sheets.add(provider)
            return work(client)

        return self.asking(provider, within)

    def _kept_for_sheets(self, provider: str) -> str:
        p = self.cfg.provider(provider)  # SHEETS_SHARE is a half
        return (f"half this hour's {p.lookup_per_hour} asks of {NAMES[provider]} are spent; "
                "the rest is kept for sheets")

    # --- what can be read -----------------------------------------------------------------------------

    def _kept_sheet(self):
        return kept_sheet(self.conn, self.song) if self.song is not None else None

    def _check_readable(self) -> None:
        """Say the sheet is readable when one is kept, and again when it, its PDF or its viewer changes."""
        kept = self._kept_sheet()
        if kept is None:
            return
        files = readable_files(self.conn, self.cfg.library_dir, self.song)
        if files == self.result.files and kept.version_id == self.sheet_version:
            return
        first = self.result.seconds_to_sheet is None
        self.sheet_version = kept.version_id
        self.result.files = files
        self.result.sheet = self.cfg.library_dir / kept.path
        if first:
            self.result.seconds_to_sheet = self.clock() - self.started
        self.progress.readable(files, self.clock() - self.started)

    # --- the stages -------------------------------------------------------------------------------

    def find_song(self) -> str:
        from caracole.normalize import identity_key
        from caracole.overrides import (
            OverridesError,
            add_gametabs,
            add_harptabs,
            add_ireal,
            add_lacuerda,
            add_match,
            add_pin,
            gametabs_pick_from_url,
            harptabs_pick_from_url,
            ireal_pick_from_url,
            lacuerda_pick_from_url,
            load_overrides,
            tab_id_from_url,
        )
        from caracole.songs import find_song, update_song
        from caracole.wanted import append_wanted, sync_wanted

        req = self.request
        key = identity_key(req.artist, req.title)
        if key in self.overrides.ignore:
            raise _Stop(f"{req.display} is ignored (overrides.toml [ignore]). Take it out to fetch it")
        if req.tab:
            self._refuse_an_unused_kind(req)
        song = find_song(self.conn, key)
        said = "in the library"
        if song is None:
            try:
                line = append_wanted(self.cfg.wanted_file, req.artist, req.title, req.album, req.duration_ms)
            except ValueError as e:  # a song the file can't hold, such as an artist with " - " in it
                raise _Stop(f"Can't add this song: {e}") from e
            except OSError as e:
                raise _Stop(f"Couldn't write wanted.txt: {e.strerror or e}") from e
            sync_wanted(self.conn, self.cfg.wanted_file, self.now)
            song = find_song(self.conn, line.identity)
            if song is None:
                raise _Stop(f"{req.display} is in wanted.txt, line {line.line_no}, but didn't reach the library")
            said = f"added to wanted.txt, line {line.line_no}"
        if song.status == "ignored":
            raise _Stop(f"{song.display} is ignored (overrides.toml [ignore]). Take it out to fetch it")
        picked = []
        try:
            if req.ug:
                add_match(self.cfg.overrides_file, song.display, req.ug)
                picked.append(f"[match] {req.ug}")
            if req.tab:
                tab_id = tab_id_from_url(req.tab)
                add_pin(self.cfg.overrides_file, song.display, [req.tab, *self._other_pins(song, tab_id, req.tab)])
                picked.append(f"[pin] tab {tab_id}")
            if req.lacuerda:
                pick = lacuerda_pick_from_url(req.lacuerda)
                add_lacuerda(self.cfg.overrides_file, song.display, pick.url)
                update_song(self.conn, song.id, lacuerda_checked_at=None)  # a new pick is asked for at once
                picked.append(f"[lacuerda] {pick.url}")
            if req.harptabs:
                harp = harptabs_pick_from_url(req.harptabs)
                add_harptabs(self.cfg.overrides_file, song.display, harp.url)
                picked.append(f"[harptabs] {harp.url}")
            if req.gametabs:
                game = gametabs_pick_from_url(req.gametabs)
                add_gametabs(self.cfg.overrides_file, song.display, game.url)
                picked.append(f"[gametabs] {game.url}")
            if req.ireal:
                chart = ireal_pick_from_url(req.ireal)
                add_ireal(self.cfg.overrides_file, song.display, chart.url)
                picked.append(f"[ireal] {chart.url}")
            if picked:
                self.overrides = load_overrides(self.cfg.overrides_file)
        except OverridesError as e:
            raise _Stop(f"Couldn't note your pick in overrides.toml: {e}") from e
        self.song = song
        self.result.song_id, self.result.display = song.id, song.display
        tell = getattr(self.progress, "song", None)  # a Progress of another shape may not hear it
        if tell is not None:
            tell(song.id, song.display)
        return said + (f"; noted in overrides.toml: {', '.join(picked)}" if picked else "")

    def _refuse_an_unused_kind(self, req: LookupRequest) -> None:
        """Stop, before anything is written, when the address of the tab asked for names a type caracole doesn't use
        (a Guitar Pro file's page, a bass tab's): its pin would pin nothing (ug/fetch.py)."""
        from caracole.overrides import OverridesError, pin_url, tab_id_from_url
        from caracole.ug.sitemap import BARE, UNRECOGNIZED, classify_tab_url

        try:
            tab_id = tab_id_from_url(req.tab or "")
        except OverridesError:
            return  # said as the pin is recorded
        kind = classify_tab_url(pin_url(req.tab or ""))
        if isinstance(kind, str) and kind not in (BARE, UNRECOGNIZED):
            raise _Stop(f"tab {tab_id} isn't chords, a tab or ukulele chords")

    def _other_pins(self, song, tab_id: int, url: str) -> list[str]:
        """The song's pins that stay beside a tab you pick (``url``), as written: all but those of the pick's kind
        group, which it replaces (the pick goes first anyway). A tab's group is the offline index's type, else the
        kind the song's own version of it was recorded as, else the type an artist page caracole read gives it (a
        bare-id tab), else the type its address names (a slugged URL). A pin whose group none of them knows is kept,
        and every pin is kept beside a pick whose group none knows: an owner's choice is never dropped on a guess.
        Chords and ukulele chords are one group here: either is the sheet (ug/fetch.py)."""
        from caracole.overrides import pin_url
        from caracole.ug.fetch import CHORDS_KINDS, TAB_KINDS, UKULELE_KINDS
        from caracole.ug.sitemap import IndexRow, classify_tab_url

        def kind(tab: int, address: str | None) -> str | None:
            for sql, args in (("SELECT type FROM ug_index WHERE tab_id = ?", (tab,)),
                              ("SELECT kind FROM versions WHERE song_id = ? AND provider = 'ug' AND tab_id = ?",
                               (song.id, str(tab))),
                              ("SELECT type FROM ug_artist_tabs WHERE tab_id = ? ORDER BY read_at DESC, page LIMIT 1",
                               (tab,))):
                row = self.conn.execute(sql, args).fetchone()
                if row is not None:
                    return row[0]
            named = classify_tab_url(pin_url(address)) if address else None
            return named.type if isinstance(named, IndexRow) else None

        def group(tab: int, address: str | None) -> tuple[str, ...] | None:
            known = kind(tab, address)
            kinds = (CHORDS_KINDS + UKULELE_KINDS, TAB_KINDS)  # the groups a pin replaces (ug/fetch.py)
            return next((g for g in kinds if known in g), None)

        mine = group(tab_id, url)
        pasted = self.overrides.pin_urls.get(song.key, ())
        kept = []
        for i, pin in enumerate(self.overrides.pin.get(song.key, ())):
            written = pasted[i] if i < len(pasted) else None
            if pin != tab_id and (mine is None or group(pin, written) != mine):
                kept.append(pasted[i] if i < len(pasted) else str(pin))
        return kept

    def match(self) -> tuple[str, str] | str:
        from caracole.http import CachedAnswers
        from caracole.match import match_all
        from caracole.songs import get_song
        from caracole.ug.artist_tabs import backfill
        from caracole.ug.index import index_state

        # Once, the artist pages caracole read before it kept their tabs for searches: from the HTTP cache
        # alone, which sends nothing and needs no client (the lookup makes Ultimate Guitar's only to ask it,
        # never while it cools down).
        backfill(self.conn, CachedAnswers("ug", self.cfg.cache_dir), self.overrides)
        state = index_state(self.conn)
        [change] = match_all(self.conn, self.overrides, self.cfg.match, songs=[self.song])
        self.song = get_song(self.conn, self.song.id)
        r = change.new
        target = f"{r.artist_key}/{r.song_key}" if r.artist_key and r.song_key else ""
        words = {"accept": f"matched to {target}", "pinned": f"pinned to {target or 'your tab'}",
                 "review": f"not sure which UG song: nearest is {target}",
                 "not_found": MATCH_NOT_FOUND, "ignored": "ignored in overrides.toml"}
        said = words.get(self.song.match_decision or "not_found", self.song.match_decision or "")
        if state != "complete" and r.step not in ("override", "pin"):
            said += (" (UG's catalogue is empty: run caracole index build once)" if state == "empty"
                     else " (UG's catalogue is incomplete)")
        return said

    def _ug_ready(self) -> str | None:
        """Why Ultimate Guitar has nothing to fetch for the song, or None when it has."""
        from caracole.ug.fetch import artist_is_known, needs_artist_page

        song = self.song
        if song.match_decision in ("accept", "pinned"):
            return None
        if needs_artist_page(song) and artist_is_known(self.conn, song, self.overrides):
            return None  # its artist's UG page may list it (A6)
        if song.match_decision == "review":
            return ("not sure which UG song this is: pick it on its card, "
                    "or run caracole review")
        return NOT_IN_INDEX

    def _fetch_context(self, client, *, first: bool):
        from caracole.overrides import load_overrides
        from caracole.ug.fetch import FetchContext

        rank = replace(self.cfg.rank, scored_sheets=_FIRST_SCORED) if first else self.cfg.rank
        # The first pass scores one sheet alone: the versions kept beside it wait for the ug stage.
        extra = {"max_pages_per_group": _FIRST_PAGES, "versions": False} if first else {}
        return FetchContext(conn=self.conn, client=client, overrides=self.overrides, rank=rank,
                            library_dir=self.cfg.library_dir, now=self.now,
                            reload_overrides=lambda: load_overrides(self.cfg.overrides_file), **extra)

    def _picked(self):
        """The LaCuerda song or version you picked for the song (``[lacuerda]``), or None."""
        return self.overrides.lacuerda.get(self.song.key) if self.song is not None else None

    def _holds_pick(self) -> bool:
        """Whether the sheet kept is the LaCuerda one you picked."""
        from caracole.versions import get_version

        pick, kept = self._picked(), self._kept_sheet()
        if pick is None or kept is None:
            return False
        version = get_version(self.conn, kept.version_id)
        return version.provider == "lacuerda" and pick.holds(version.tab_id)

    def _sheet_from(self, provider: str) -> None:
        """Say which site the running sheet stage asks now (``SHEET_FROM``), once it asks one and again when it
        turns to the other: caracole serve's line then says LaCuerda, and Ultimate Guitar again after it, and its
        Sheet step names the site."""
        if self.running != "sheet" or self.sheet_from == provider:
            return
        self.sheet_from = provider
        self._report("sheet", "running", SHEET_FROM[provider])

    def sheet(self) -> tuple[str, str] | str:
        if self._picked() is None:
            # The chart you picked on iReal Pro's forum is the sheet: asked first, Ultimate Guitar's only after it,
            # and the stage says what the pick came to before what it gave, or alone when it gave nothing either.
            if self._chart_picked() is not None:
                charted = self._ireal()
                if charted is not None and self._holds_chart():
                    return charted
                if charted is not None and charted[0] != "done":
                    ug = self._sheet_from_ug()
                    ug_state, ug_said = ug if isinstance(ug, tuple) else ("done", ug)
                    if self._kept_sheet() is not None or ug_state not in ("done", "skipped"):
                        return ug_state, f"{charted[1]}; {ug_said}"
                    return charted
            return self._sheet_from_ug()
        # Your pick on LaCuerda is the sheet; Ultimate Guitar's only when LaCuerda can't give it, and then the
        # stage says why not before what Ultimate Guitar gave.
        lc = self.lacuerda()
        said = lc[1] if isinstance(lc, tuple) else lc
        if self._holds_pick():
            return "done", said
        ug = self._sheet_from_ug()
        ug_state, ug_said = ug if isinstance(ug, tuple) else ("done", ug)
        return ug_state, f"{said}; {ug_said}" if said else ug_said

    def _sheet_from_ug(self) -> tuple[str, str] | str:
        from caracole.songs import get_song
        from caracole.ug.fetch import process_song

        why = self._ug_ready()
        ug: tuple[str, str] | str
        if why is None:
            def first(client) -> tuple[str, str] | str:
                self._sheet_from("ug")
                out = process_song(self._fetch_context(client, first=True), self.song, guitar=False)
                return _sheet_said(out)
            ug = self.asking("ug", first)
            self.song = get_song(self.conn, self.song.id)
        else:
            ug = ("skipped", why)
        if self._kept_sheet() is not None:
            return ug if isinstance(ug, tuple) else ("done", ug)
        # No sheet from UG: LaCuerda's, now, when it would be asked tonight.
        lc = self.lacuerda()
        if self._kept_sheet() is not None:
            return "done", lc[1] if isinstance(lc, tuple) else lc
        # Nor from LaCuerda: iReal Pro's forum's chart, for a song its index has one of (asked nothing otherwise).
        charted = self._ireal()
        if charted is not None and self._kept_sheet() is not None:
            return charted
        ug_state, ug_said = ug if isinstance(ug, tuple) else ("done", ug)
        return ("skipped" if ug_state == "done" else ug_state), ug_said

    def pdf(self) -> tuple[str, str] | str:
        from caracole.render import render_all

        if self._kept_sheet() is None:
            return "skipped", "no sheet yet"
        stats = render_all(self.conn, self.cfg, self.overrides, runner=self.runner, now=self.now,
                           song_ids={self.song.id})
        if stats.font_error:
            return "failed", stats.font_error
        if stats.failed:
            return "failed", "chordpro couldn't make the PDF (see the log)"
        return "made" if stats.rendered else "up to date"

    def lyrics(self) -> tuple[str, str] | str:
        from caracole.lyrics import asked_name, picked_record, picked_said, said_under
        from caracole.songs import get_song, update_song

        record = picked_record(self.song, self.overrides.lyrics)
        self.asked_under_name = False
        if record is not None and record.site != "lrclib":
            # A record you picked is final ([lyrics]): its own site alone is asked, for it alone.
            own = self._megalobiz() if record.site == "megalobiz" else self._azlyrics()
            if own is not None:
                return own
            found = get_song(self.conn, self.song.id).lyrics_status in ("found", "instrumental")
            return "already there" if found else picked_said(record, kept=False, gone=False)
        out = self._lrclib()
        megalobiz = self._megalobiz()
        out = self._then(out, megalobiz)
        out = self._then(out, self._azlyrics())
        # Megalobiz skipped before it was asked (its cooldown) answered no miss: a song LRCLIB missed is put back to
        # pending, as an error or a cut turn puts it (megalobiz_fetch.py), unless AZLyrics then found its lyrics. Not
        # a song whose record you picked: no other site is asked about it, so none's cooldown or error concerns it,
        # and its miss stays the record's, asked again past the cache once its 30 days are over.
        if (record is None and isinstance(megalobiz, tuple)
                and get_song(self.conn, self.song.id).lyrics_status == "missing"):
            update_song(self.conn, self.song.id, lyrics_status="pending", lyrics_at=None)
            self.song = get_song(self.conn, self.song.id)
        name = asked_name(self.song, self.overrides.lyrics) if record is None and self.asked_under_name else None
        return (out[0], said_under(out[1], name)) if isinstance(out, tuple) else said_under(out, name)

    def _lrclib(self) -> tuple[str, str] | str:
        from caracole.lyrics import asked_name, fetch_pending_lyrics, picked_record, picked_said
        from caracole.songs import get_song

        picks = self.overrides.lyrics
        record = picked_record(self.song, picks)
        named = record is None and asked_name(self.song, picks) is not None

        def ask(client) -> tuple[str, str] | str:
            s = fetch_pending_lyrics(self.conn, client, self.cfg.library_dir, self.now, only={self.song.id},
                                     picks=picks, reload_overrides=self._overrides_now)
            self.asked_under_name |= named and bool(s.tried)
            if s.budget_exhausted:
                raise BudgetExhausted("lrclib")
            if s.failures:
                _, e = s.failures[0]
                raise e
            if record is not None and record.site == "lrclib":  # kept, gone, or not asked within its 30 days
                return picked_said(record, kept=bool(s.found or s.instrumental), gone=bool(s.missing))
            return {(1, 0, 0): "found", (0, 1, 0): "LRCLIB has none",
                    (0, 0, 1): "an instrumental"}.get((s.found, s.missing, s.instrumental), "already there")

        song = get_song(self.conn, self.song.id)
        if song.lyrics_status in ("found", "instrumental"):
            return "already there"
        out = self.asking("lrclib", ask)
        self.song = get_song(self.conn, self.song.id)
        return out

    def _then(self, out: tuple[str, str] | str, then: tuple[str, str] | str | None) -> tuple[str, str] | str:
        """What the lyrics stage says once one more site was asked after those before it (None: there was nothing
        to ask it)."""
        from caracole.songs import get_song

        if then is None:
            return out
        self.song = get_song(self.conn, self.song.id)
        has_lyrics = self.song.lyrics_status == "found"
        said = then if isinstance(then, str) else then[1]
        if isinstance(out, str) and (isinstance(then, str) or has_lyrics):
            return f"{out}; {said}"  # the ones before answered: what this one did after, its error a note beside lyrics
        if isinstance(out, str):
            return then  # they missed and this one failed: the lyrics wait, as its stage says
        return said if isinstance(then, str) and has_lyrics else out  # they failed: its lyrics, else their why

    def _megalobiz(self) -> tuple[str, str] | str | None:
        """Megalobiz's timed lyrics for the song, when LRCLIB left it without (megalobiz_fetch.py); None when there
        is nothing to ask it (lyrics timed already, an instrumental, Megalobiz turned off, a record picked on another
        site)."""
        from caracole.lyrics import asked_name, picked_record, picked_said
        from caracole.megalobiz_fetch import megalobiz_lyrics, songs_to_ask

        picks = self.overrides.lyrics
        if (not self.cfg.provider("megalobiz").enabled
                or not songs_to_ask(self.conn, self.now, only={self.song.id}, picks=picks)):
            return None
        record = picked_record(self.song, picks)
        named = record is None and asked_name(self.song, picks) is not None

        def ask(client) -> str:
            s = megalobiz_lyrics(self.conn, client, self.cfg.library_dir, self.now, only={self.song.id}, picks=picks,
                                 reload_overrides=self._overrides_now)
            self.asked_under_name |= named and bool(s.tried)
            if s.budget_exhausted:
                raise BudgetExhausted("megalobiz")
            if s.failures:
                raise s.failures[0][1]
            if record is not None:
                return picked_said(record, kept=bool(s.found or s.timed), gone=bool(s.missing))
            return "timed lyrics from Megalobiz" if s.found or s.timed else "Megalobiz has no timed ones"

        return self.asking("megalobiz", ask)

    def _azlyrics(self) -> tuple[str, str] | str | None:
        """AZLyrics' plain lyrics for the song, when the sites before it left it without any (azlyrics_fetch.py); None
        when there is nothing to ask it (lyrics there already, an instrumental, AZLyrics turned off, a record picked on
        another site); ``AZ_NO_ADDRESS`` when it would be asked but the name gives no address of the artist's page."""
        from caracole.azlyrics_fetch import azlyrics_lyrics, songs_to_ask, unaddressed
        from caracole.lyrics import PAGE_NAMED, asked_name, picked_record, picked_said
        from caracole.overrides import override_key
        from caracole.songs import get_song

        picks, lyrics = self.overrides.azlyrics, self.overrides.lyrics
        if not self.cfg.provider("azlyrics").enabled:
            return None
        if not songs_to_ask(self.conn, self.now, picks=picks, only={self.song.id}, lyrics=lyrics):
            # nothing asked is no miss: a name with no address is said as not asked, never as AZLyrics' none
            song = get_song(self.conn, self.song.id)
            return AZ_NO_ADDRESS if unaddressed(self.conn, song, self.now, picks=picks, lyrics=lyrics) else None
        record = picked_record(self.song, lyrics)
        paged = override_key(self.song.display) in picks  # an [azlyrics] page: asked for it, not by name
        has_name = record is None and asked_name(self.song, lyrics) is not None

        def ask(client) -> str:
            s = azlyrics_lyrics(self.conn, client, self.cfg.library_dir, self.now, picks=picks, only={self.song.id},
                                lyrics=lyrics, reload_overrides=self._overrides_now)
            self.asked_under_name |= has_name and not paged and bool(s.tried)
            if s.budget_exhausted:
                raise BudgetExhausted("azlyrics")
            if s.failures:
                raise s.failures[0][1]
            if record is not None:
                return picked_said(record, kept=bool(s.found), gone=bool(s.missing))
            said = "lyrics from AZLyrics" if s.found else "AZLyrics has none"
            return said + PAGE_NAMED if has_name and paged and s.tried else said

        return self.asking("azlyrics", ask)

    def ug(self) -> tuple[str, str] | str:
        from caracole.songs import get_song
        from caracole.ug.fetch import process_song

        why = self._ug_ready()
        if why is not None:
            return "skipped", why

        def rest(client) -> tuple[str, str] | str:
            return _rest_said(process_song(self._fetch_context(client, first=False),
                                           get_song(self.conn, self.song.id)))

        out = self.after_the_sheet("ug", rest)
        self.song = get_song(self.conn, self.song.id)
        return out

    def lacuerda(self) -> tuple[str, str] | str:
        from caracole.lacuerda_fetch import lacuerda_sheets
        from caracole.songs import get_song

        if self.lacuerda_asked:  # for the sheet: what it came to is said again, a failure as one
            state, said = self.lacuerda_said
            again = "asked already, for the sheet" + (f": {said}" if said else "")
            return ("skipped" if state == "done" else state), again
        self.lacuerda_asked = True

        def ask(client) -> tuple[str, str] | str:
            self._sheet_from("lacuerda")  # for the sheet stage alone
            s = lacuerda_sheets(self.conn, client, self.cfg.library_dir, self.cfg.rank, self.now,
                                overrides=self.overrides, only={self.song.id})
            if s.budget_exhausted:
                raise BudgetExhausted("lacuerda")
            if s.failures:
                _, e = s.failures[0]
                raise e
            if not s.tried and self._holds_pick():
                return "done", "your LaCuerda pick is the sheet already"
            if not s.tried and self._picked() is not None:
                return "skipped", self._pick_waits()
            if not s.tried:
                return "skipped", "not for LaCuerda: not Spanish, a full sheet already, or asked this month"
            return "sheet kept from LaCuerda" if s.kept else ("not on LaCuerda" if s.missing else "kept what it had")

        # Without a sheet yet, LaCuerda's is the sheet, and so is the one you picked there; with one, a better one
        # the nightly run would look for too.
        first = self._kept_sheet() is None or self._picked() is not None
        out = self.asking("lacuerda", ask) if first else self.after_the_sheet("lacuerda", ask)
        self.lacuerda_said = out if isinstance(out, tuple) else ("done", out)
        self.song = get_song(self.conn, self.song.id)
        return out

    def _pick_waits(self) -> str:
        """Why the LaCuerda song you picked wasn't asked for (``lacuerda_fetch._songs_to_try``): the tab you pinned
        on Ultimate Guitar is the sheet kept, which no pick replaces, LaCuerda's listing in the index names no chords
        version of it (nothing asked), or LaCuerda answered for the song this month."""
        from caracole.lacuerda_fetch import lists_no_chords
        from caracole.songs import get_song
        from caracole.versions import get_version

        kept = self._kept_sheet()
        version = get_version(self.conn, kept.version_id) if kept is not None else None
        if (version is not None and version.provider == "ug" and version.tab_id.isdigit()
                and int(version.tab_id) in self.overrides.pin.get(self.song.key, ())):
            return "your pinned UG tab is kept over your LaCuerda pick"
        pick = self._picked()
        if pick is not None and lists_no_chords(self.conn, pick):  # nothing asked: what LaCuerda lists
            return LACUERDA_LISTS_NO_CHORDS
        if get_song(self.conn, self.song.id).lacuerda_checked_at:
            return "your LaCuerda pick waits: asked this month already"
        return "your LaCuerda pick comes tonight"

    def _ireal(self) -> tuple[str, str] | None:
        """iReal Pro's forum's chart as the sheet, for the sheet stage, which says what it came to once it kept one;
        None when the song wants none or its index has no chart of the song (ireal_fetch.py ``wants_a_chart``): nothing
        asked, no client made."""
        from caracole.ireal_fetch import ireal_sheets, wants_a_chart
        from caracole.overrides import load_overrides
        from caracole.songs import get_song

        if not wants_a_chart(self.conn, self.cfg.library_dir, self.now, self.overrides, self.song):
            return None

        def ask(client) -> tuple[str, str] | str:
            self._sheet_from("ireal")
            s = ireal_sheets(self.conn, client, self.cfg.library_dir, self.cfg.rank, self.now,
                             overrides=self.overrides, only={self.song.id}, refresh_index=False,
                             reload_overrides=lambda: load_overrides(self.cfg.overrides_file))
            if s.budget_exhausted:
                raise BudgetExhausted("ireal")
            if s.failures:
                _, e = s.failures[0]
                raise e
            if s.shared:
                raise s.shared[0]
            if s.kept:
                return "done", IREAL_KEPT
            return "skipped", (IREAL_NONE.format(title=self.song.title) if self._chart_picked() is not None
                               else "no chart of it on iReal Pro's forum")

        out = self.asking("ireal", ask)
        self.song = get_song(self.conn, self.song.id)
        return out if isinstance(out, tuple) else ("done", out)

    def _chart_picked(self):
        """The chart you picked for the song on iReal Pro's forum (``[ireal]``), or None."""
        return self.overrides.ireal.get(self.song.key) if self.overrides is not None else None

    def _holds_chart(self) -> bool:
        """Whether the sheet kept is the chart you picked on iReal Pro's forum."""
        from caracole.versions import get_version

        kept, pick = self._kept_sheet(), self._chart_picked()
        version = get_version(self.conn, kept.version_id) if kept is not None else None
        return pick is not None and version is not None and version.provider == "ireal" and pick.holds(version.tab_id)

    def gtptabs(self) -> tuple[str, str] | str:
        from caracole.gtptabs_fetch import gtptabs_files

        def ask(client) -> tuple[str, str] | str:
            s = gtptabs_files(self.conn, client, self.cfg.library_dir, self.now, overrides=self.overrides,
                              only={self.song.id}, refresh_index=False)
            if s.budget_exhausted:
                raise BudgetExhausted("gtptabs")
            if s.failures:
                _, e = s.failures[0]
                raise e
            if not s.tried:
                return "skipped", "no file wanted, or gtptabs doesn't list the artist"
            return GTPTABS_KEPT if s.kept else "no file there"

        return self.asking("gtptabs", ask)

    def harptabs(self) -> tuple[str, str] | str:
        from caracole.harptabs_fetch import closed_to_caracole, harptabs_tabs
        from caracole.songs import get_song

        def ask(client) -> tuple[str, str] | str:
            s = harptabs_tabs(self.conn, client, self.cfg.library_dir, self.now, overrides=self.overrides,
                              only={self.song.id}, refresh_index=False)
            if s.budget_exhausted:
                raise BudgetExhausted("harptabs")
            if s.failures:
                _, e = s.failures[0]
                raise e
            if not s.tried:
                return "skipped", "no tab wanted, or harptabs lists none of this title by the artist"
            if s.missing and closed_to_caracole(self.conn, get_song(self.conn, self.song.id), self.overrides):
                return HARPTABS_CLOSED  # nothing asked: the site's robots.txt is its answer
            return HARPTABS_KEPT if s.kept else "no tab there by the artist"

        return self.asking("harptabs", ask)

    def gametabs(self) -> tuple[str, str] | str:
        from caracole.gametabs_fetch import gametabs_tabs

        def ask(client) -> tuple[str, str] | str:
            s = gametabs_tabs(self.conn, client, self.cfg.library_dir, self.now, overrides=self.overrides,
                              only={self.song.id}, refresh_index=False)
            if s.budget_exhausted:
                raise BudgetExhausted("gametabs")
            if s.failures:
                _, e = s.failures[0]
                raise e
            if not s.tried:
                return "skipped", ("no tab wanted, or gametabs lists none of this title for its game or "
                                   "composer")
            return GAMETABS_KEPT if s.kept else "no tab there of its game or composer"

        return self.asking("gametabs", ask)

    def pages(self) -> str:
        from caracole.inbox import harmonica_files
        from caracole.render import render_all
        from caracole.todo import write_pages

        # A harmonica tab's page is made by the render too, a song with no sheet's among them
        if self._kept_sheet() is not None or harmonica_files(self.conn, self.song.id):
            render_all(self.conn, self.cfg, self.overrides, runner=self.runner, now=self.now,
                       song_ids={self.song.id})
        write_pages(self.conn, self.cfg, self.overrides, self.now)
        return "_todo.md and index.html rewritten"

    def songbooks(self) -> tuple[str, str] | str:
        from caracole.songbook import SongbookError, load_songbooks, render_songbooks, songbooks_file
        from caracole.songbook import songbooks_listing
        from caracole.todo import write_pages

        try:
            books = load_songbooks(songbooks_file(self.cfg.library_dir))
        except SongbookError as e:
            return "skipped", f"can't read songbooks.toml ({e}); no songbook remade"
        if not self.request.songbooks:
            return "skipped", "left for the songbook's own job, after the fetches"
        mine = songbooks_listing(self.conn, books, self.song)
        if not mine:
            return "skipped", "in no songbook"
        names = ", ".join(b.name for b in mine)
        # The stage began as "running" without detail (self.stage); this second event is deliberate: it carries the
        # names for caracole serve's "Remaking songbook X", and Job.stages updates the stage's detail in place.
        self.progress.stage("songbooks", "running", names)
        stats = render_songbooks(self.conn, self.cfg, self.overrides, runner=self.runner,
                                 only=[b.name for b in mine])
        if stats.rendered or stats.failed:  # index.html shows each songbook's files: written again after them
            write_pages(self.conn, self.cfg, self.overrides, self.now)
        if stats.failed:
            return "failed", f"a file of {', '.join(stats.failed)} wasn't made; tried again tonight"
        if stats.font_error:
            return "skipped", stats.font_error
        return f"{names} remade" if stats.rendered else f"{names} up to date"

    # --- the whole lookup ---------------------------------------------------------------------------

    def run(self) -> LookupResult:
        from caracole import db
        from caracole.commands._common import exclusive, handoffs
        from caracole.health import record_ok
        from caracole.overrides import OverridesError, load_overrides
        from caracole.songs import ensure_current_keys
        from caracole.ug.fetch import note_looked_up

        self._report("song", "running")

        def waiting(holder: str) -> None:
            self.progress.stage("song", "running", f"waiting for the library ({holder}); a fetch goes first "
                                                   "at its next pause")

        with exclusive(self.cfg, f"get {self.request.display}", lane=True, on_wait=waiting):
            try:  # once the lock is held: what another caracole wrote while this one waited is read
                self.overrides = load_overrides(self.cfg.overrides_file)
            except OverridesError as e:
                return self._refuse(f"Can't read overrides.toml: {e}")
            self.handed = handoffs()
            with closing(db.connect(self.cfg.db_path)) as conn:
                self.conn = conn
                ensure_current_keys(conn)
                try:
                    try:
                        self._report("song", "done", self.find_song())
                    except _Stop as e:
                        return self._refuse(str(e))
                    left = None  # why the lookup ended before its last stage: its song left the library at a turn
                    try:
                        for name, work in (("match", self.match), ("sheet", self.sheet), ("pdf", self.pdf),
                                           ("lyrics", self.lyrics), ("ug", self.ug), ("lacuerda", self.lacuerda),
                                           ("gtptabs", self.gtptabs), ("harptabs", self.harptabs),
                                           ("gametabs", self.gametabs), ("pages", self.pages),
                                           ("songbooks", self.songbooks)):
                            self.stage(name, work)
                    except _Stop as e:
                        left = str(e)
                    else:
                        note_looked_up(conn, self.song.id)
                    # A site that answered this lookup's own client: a good run (another lookup of the same
                    # second has the same run id, so its errors are never read as this one's)
                    for provider, client in self.clients.items():
                        if provider not in self.blocked and client.answered_any():
                            record_ok(conn, provider, self.now)
                    if left is not None:
                        return self._refuse(left)
                finally:
                    for provider, client in self.clients.items():
                        self.result.requests[provider] = client.requests_made
                        client.close()
        self.result.seconds = self.clock() - self.started
        return self.result

    def _refuse(self, why: str) -> LookupResult:
        """The lookup refused, its song stage failed with ``why``; the stages that hadn't ended, skipped."""
        self.result.refused = why
        self._report("song", "failed", why)
        for name, _ in STAGES[1:]:
            if self.result.states.get(name, "running") == "running":
                self._report(name, "skipped", "")
        self.result.seconds = self.clock() - self.started
        return self.result


def look_up(cfg: Config, request: LookupRequest, progress: Progress | None = None, *,
            runner: Callable = subprocess.run, now: datetime | None = None,
            clock: Callable[[], float] = time.monotonic) -> LookupResult:
    """Look one song up now, stage by stage (see the module docstring), reporting to ``progress``.

    ``runner`` runs chordpro (tests pass a fake); ``now`` is the lookup's time.
    """
    return _Lookup(cfg, request, progress or Progress(), runner=runner, now=now, clock=clock).run()
