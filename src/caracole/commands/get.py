"""``caracole get``: one song, now, sheet first (get.py), at the interactive pace.

    caracole get "Oasis - Wonderwall"
    caracole get --print Oasis Wonderwall      # and the sheet itself, the moment it is kept

One text is read as the pages read a query (song_names.py, ``_common.read_song_text``); one that
doesn't say who its artist is looks nothing up (commands/search.py ``offer_songs``).

It says where the sheet is as soon as it is kept, then what each other stage
did. ``--ug`` and ``--tab`` record the Ultimate Guitar song or tab you picked
(``[match]``, ``[pin]``), ``--lacuerda`` the LaCuerda song or version
(``[lacuerda]``), whose sheet is then the one kept, ``--harptabs`` the
harptabs.com tab (``[harptabs]``), kept as a harmonica tab of the song, and
``--gametabs`` the gametabs.net tab (``[gametabs]``), kept as a tab of game music, and ``--ireal`` the
chart of iReal Pro's forum (``[ireal]``), kept as the song's sheet.
``--progress`` adds a JSON line per event, which caracole serve reads
(``get.read_progress_line``). A block or a spent budget
exits 0, as in every command; a song caracole won't look up (ignored, or one
wanted.txt can't hold) exits 1, as does a bug; a usage error exits 2. The
lookup code is imported inside the command, as every command module is
imported on every start.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

import typer

from caracole.commands._common import fail, load_cfg, read_song_text

if TYPE_CHECKING:
    from caracole.config import Config
    from caracole.get import LookupResult
    from caracole.progress import Ticker

_SHORT = {"song": "Song", "match": "Match", "sheet": "Sheet", "pdf": "PDF", "lyrics": "Lyrics", "audio": "Audio",
          "chords": "Chords",  # caracole youtube --sheet's (youtube_sheet.py), said the same way
          "vocals": "Vocals", "words": "Words",  # and caracole transcribe's (transcribe_job.py)
          "ug": "Ultimate Guitar", "lacuerda": "LaCuerda", "gtptabs": "gtptabs.com", "harptabs": "harptabs.com", "gametabs": "gametabs.net",
          "pages": "Pages",
          "songbooks": "Songbooks"}
_SONG_SHAPE = 'a song as "Artist - Title", or as ARTIST TITLE'


def register(app: typer.Typer) -> None:
    @app.command("get")
    def get_cmd(
        ctx: typer.Context,
        song: list[str] = typer.Argument(..., metavar='"ARTIST - TITLE"', help='"Artist - Title", or ARTIST TITLE.'),
        album: str | None = typer.Option(None, "--album", help="The album, for a song new to the library."),
        duration: str | None = typer.Option(None, "--duration", metavar="M:SS",
                                            help="The length, as m:ss or seconds, for a song new to the library."),
        ug: str | None = typer.Option(None, "--ug", metavar="ARTIST-KEY/SONG-KEY",
                                      help="The Ultimate Guitar song to use, as caracole search shows it; "
                                           "recorded under \\[match] in overrides.toml."),
        tab: str | None = typer.Option(None, "--tab", metavar="URL",
                                       help="The Ultimate Guitar tab to use, its page's address or id; "
                                            "recorded under \\[pin] in overrides.toml."),
        lacuerda: str | None = typer.Option(None, "--lacuerda", metavar="URL",
                                            help="The LaCuerda song (its page's address) or version (its sheet's) "
                                                 "to keep the sheet of; recorded under \\[lacuerda] in overrides.toml."),
        harptabs: str | None = typer.Option(None, "--harptabs", metavar="URL",
                                            help="The harptabs.com tab (its page's address) to keep as a harmonica tab "
                                                 "of the song; recorded under \\[harptabs] in overrides.toml."),
        gametabs: str | None = typer.Option(None, "--gametabs", metavar="URL",
                                            help="The gametabs.net tab (its page's address) to keep as a tab of game "
                                                 "music of the song; recorded under \\[gametabs] in overrides.toml."),
        ireal: str | None = typer.Option(None, "--ireal", metavar="URL",
                                         help="The chart of iReal Pro's forum (its thread's address, with its post's "
                                              "#post-N for one of several) to keep as the song's sheet; recorded "
                                              "under \\[ireal] in overrides.toml."),
        show: bool = typer.Option(False, "--print", help="Print the sheet itself as soon as it is kept."),
        progress: bool = typer.Option(False, "--progress", help="A JSON line per stage too, for caracole serve."),
        songbooks: bool = typer.Option(True, "--songbooks/--no-songbooks",
                                       help="Make the songbooks that list the song again (the default); "
                                            "--no-songbooks leaves them, for a job that makes them once."),
    ) -> None:
        """Look one song up now: its sheet first, in seconds, then its lyrics, PDF and the rest."""
        _check_pick(ug, tab, lacuerda, harptabs, gametabs, ireal)
        duration_ms = _duration(duration)
        cfg = load_cfg(ctx)
        artist, title = _artist_title(cfg, song)
        _get(cfg, artist, title, album, duration_ms, ug, tab, lacuerda, harptabs, gametabs, ireal, show=show,
             progress=progress, songbooks=songbooks)


def _artist_title(cfg: Config, words: list[str]) -> tuple[str, str]:
    """ARTIST TITLE as given; one text read as the pages read a query (``_common.read_song_text``), and one that
    doesn't say who its artist is offers the songs of that name and looks nothing up (``offer_songs``)."""
    if len(words) == 2 and all(w.strip() for w in words):
        return words[0].strip(), words[1].strip()
    if len(words) != 1 or not any(c.isalnum() for c in words[0]):
        fail(f"caracole get takes {_SONG_SHAPE}, not {' '.join(words)!r}", 2)
    named = read_song_text(cfg, words[0])
    if named is None:
        from caracole.commands.search import offer_songs  # one name: no song, so nothing is looked up

        offer_songs(cfg, " ".join(words[0].split()), "get")
    return named


def _check_pick(ug: str | None, tab: str | None, lacuerda: str | None = None, harptabs: str | None = None,
                gametabs: str | None = None, ireal: str | None = None) -> None:
    from caracole.overrides import (
        OverridesError,
        gametabs_pick_from_url,
        harptabs_pick_from_url,
        ireal_pick_from_url,
        lacuerda_pick_from_url,
        tab_id_from_url,
    )

    if ug is not None:
        artist_key, sep, song_key = ug.strip().partition("/")
        if not sep or not artist_key or not song_key or "/" in song_key:
            fail(f"--ug takes an Ultimate Guitar song as artist-key/song-key (radiohead/creep), not {ug!r}", 2)
    if tab is not None:
        try:
            tab_id_from_url(tab)
        except OverridesError as e:
            fail(f"--tab: {e}", 2)
    if lacuerda is not None:
        try:
            lacuerda_pick_from_url(lacuerda)
        except OverridesError as e:
            fail(f"--lacuerda: {e}", 2)
    if harptabs is not None:
        try:
            harptabs_pick_from_url(harptabs)
        except OverridesError as e:
            fail(f"--harptabs: {e}", 2)
    if gametabs is not None:
        try:
            gametabs_pick_from_url(gametabs)
        except OverridesError as e:
            fail(f"--gametabs: {e}", 2)
    if ireal is not None:
        try:
            ireal_pick_from_url(ireal)
        except OverridesError as e:
            fail(f"--ireal: {e}", 2)


def _duration(text: str | None) -> int | None:
    if text is None:
        return None
    from caracole.wanted import parse_duration

    try:
        ms = parse_duration(text)
    except ValueError as e:
        fail(f"--duration: {e}", 2)
    if ms is None:
        fail(f"--duration: {text.strip()!r} isn't a duration: write m:ss, h:mm:ss or seconds", 2)
    return ms


def _get(cfg: Config, artist: str, title: str, album: str | None, duration_ms: int | None, ug: str | None,
         tab: str | None, lacuerda: str | None = None, harptabs: str | None = None, gametabs: str | None = None,
         ireal: str | None = None, *, show: bool, progress: bool,
         songbooks: bool = True) -> None:
    from caracole.get import LookupRequest, look_up

    request = LookupRequest(artist, title, album=album, duration_ms=duration_ms, ug=ug, tab=tab, lacuerda=lacuerda,
                            harptabs=harptabs, gametabs=gametabs, ireal=ireal, songbooks=songbooks)
    reporter = _Lines(cfg.library_dir, show=show, json_lines=progress)
    result = look_up(cfg, request, reporter)
    reporter.flush()
    typer.echo(_totals(result))
    if progress:
        typer.echo(reporter.event({"done": {"seconds": round(result.seconds, 3), "requests": result.requests,
                                            "seconds_to_sheet": result.seconds_to_sheet, "ok": result.ok,
                                            "refused": result.refused}}))
    if result.refused or not result.ok:
        raise typer.Exit(1)


class _Lines:
    """The lookup as lines: one per stage, the sheet's path the moment it is readable.

    With a ``ticker`` (progress.py's, a staged job's by hand: ``caracole transcribe``, ``youtube --sheet``), what a
    running stage says it does goes there ("Vocals · 2 of ~12 min"): a live line on a terminal, cleared before each
    line said here, and a line a minute in the journal; ``close`` clears it for good. ``caracole get`` passes none."""

    def __init__(self, library: Path, *, show: bool, json_lines: bool, ticker: Ticker | None = None):
        self.library, self.show, self.json_lines = library, show, json_lines
        self.held: str | None = None  # the sheet stage's line, said with its path
        self.files: dict[str, str] = {}
        self.ticker = ticker

    def event(self, event: Mapping) -> str:
        from caracole.get import progress_line

        return progress_line(event)

    def _json(self, event: Mapping) -> None:
        if self.json_lines:
            self._echo(self.event(event))

    def _echo(self, line: str) -> None:
        if self.ticker is not None:
            self.ticker.clear()  # the live line off, for a line of its own
        typer.echo(line)

    def flush(self) -> None:
        if self.held is not None:
            self._echo(self.held)
            self.held = None

    def close(self) -> None:
        """The held line said, and the ticker's live line cleared for good: before a command's last lines."""
        self.flush()
        if self.ticker is not None:
            self.ticker.close()

    def __enter__(self) -> _Lines:
        return self

    def __exit__(self, *exc: object) -> None:
        if self.ticker is not None:
            self.ticker.close()

    # --- what get.py calls ---------------------------------------------------------------------

    def stage(self, name: str, state: str, detail: str = "") -> None:
        self._json({"stage": name, "state": state, "detail": detail})
        if state == "running":
            self.flush()
            if self.ticker is not None:
                label = _SHORT.get(name, name)
                self.ticker.show(f"{label} · {detail}" if detail else f"{label}")
            return
        said = detail or state
        if state != "done" and detail:
            said = f"{state}: {detail}"
        line = f"{_SHORT.get(name, name)}: {said}."
        if name == "sheet" and state == "done":
            self.held = line  # said with the sheet's path, next
            return
        self._echo(line)

    def song(self, song_id: int, display: str) -> None:
        self._json({"song": {"id": song_id, "display": display}})

    def refused(self, videos: list[dict[str, str]]) -> None:
        self._json({"event": "videos", "videos": videos})

    def readable(self, files: Mapping[str, str], seconds: float) -> None:
        self._json({"files": dict(files), "seconds": round(seconds, 3)})
        first = not self.files
        sheet = self.library / files["sheet"]
        if first:
            said = (self.held or "Sheet").rstrip(".")
            self.held = None
            self._echo(f"{said}: {sheet}, readable after {seconds:.1f} s.")
            if self.show:
                self._echo(_sheet_text(sheet))
        else:
            for name, label in (("pdf", "PDF"), ("viewer", "Viewer")):
                if name in files and name not in self.files:
                    self._echo(f"{label}: {self.library / files[name]}")
            if files == self.files:
                self._echo(f"Sheet: a better one replaced it, in {sheet}.")
                if self.show:
                    self._echo(_sheet_text(sheet))
        self.files = dict(files)


def _sheet_text(path: Path) -> str:
    from caracole.library import read_regular

    try:
        return read_regular(path).decode("utf-8", "replace").rstrip("\n")
    except OSError as e:
        return f"(the sheet can't be read: {e.strerror or e})"


def _totals(result: LookupResult) -> str:
    from caracole.get import NAMES

    sent = {p: n for p, n in result.requests.items() if n}
    total = sum(sent.values())
    words = f"{total} ask" + ("" if total == 1 else "s")
    if sent:
        words += " (" + ", ".join(f"{NAMES.get(p, p)} {n}" for p, n in sent.items()) + ")"
    if result.refused:
        return f"Nothing fetched: {result.refused}."
    return f"Done in {result.seconds:.1f} s: {words}."
