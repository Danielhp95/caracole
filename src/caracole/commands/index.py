"""Index commands: ``caracole index build``, ``refresh``, ``stats``, ``export`` and ``merge``.

The local UG index is built once from Ultimate Guitar's sitemaps, or from
sitemap files you already have, and the nightly run refreshes it. A block or
a spent budget is not a failure: the sitemaps read so far are kept, and the
command says what happens next; a block sends the one ntfy alert the run sends
(``_common.alert_block``). Every command module is imported on every
start, so the index module is imported inside the commands.

What build and refresh print comes from ``ug.index``'s progress events, put
into words by ``_Report``: what is indexed and what the sitemap index lists,
how much is to download and how long it should take, a line per sitemap with
the time left, then what the index holds and, for a partial index, how to
resume and where. On a terminal the sitemap lines share one live line; in a
journal or a pipe each is a plain line (``caracole.progress.Console``). A
refresh says less: a line per changed sitemap, then one line for it all.

``export`` and ``merge`` move every site's index between two databases as a
file (index_transfer.py): an export reads in one transaction and takes no lock,
so it may run beside the nightly run; a merge takes caracole's lock, backs the
database up first, and says what each site took. A refused merge (another
schema, other columns, no export) exits 2 and changes nothing. caracole serve
queues ``merge --delete --progress -- FILE`` for the index pages a phone posted
(``POST /peer/index``): its stage as JSON lines, the lock waited for as a lookup
waits, and FILE deleted once it is merged, or refused as it was staged (never a
file named by hand: ``--delete`` deletes a refused one only from serve's staging).

``publish`` writes the public catalogue file (catalogues.py) and says what it does as it goes (``_Publishing``):
the export, each site's rows, the check and the gzip, on a terminal one live line, in a journal plain lines.
"""

from __future__ import annotations

import os
import sqlite3
import time
from contextlib import closing, suppress
from dataclasses import dataclass
from datetime import datetime
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING, Callable, NoReturn, TypeVar

import typer

from caracole.commands import _common
from caracole.commands._common import exclusive, fail, load_cfg, open_db, run_id_for, utcnow
from caracole.progress import Console, Pace, about, duration
from caracole.stamps import shown

if TYPE_CHECKING:
    from caracole.config import Config, ProviderPolicy
    from caracole.http import Client
    from caracole.ug.index import Coverage, IndexPlan, IndexStats, SitemapRead

    T = TypeVar("T")


# A full build is about 42 requests (the sitemap index and 41 tab sitemaps), more than one night's budget.
BUILD_BUDGET = 100
_KEPT = "the sitemaps read so far are kept"
_FILE_PACE = 0.5  # seconds to read one 25 MB sitemap file, about: the 41 take about 22 s
clock = time.monotonic  # tests replace it


def console() -> Console:
    """Where the index commands report: stdout, with a live line on a terminal. Tests replace it."""
    return Console()


def register(app: typer.Typer) -> None:
    index = typer.Typer(help="The local index of Ultimate Guitar's tabs, built from its sitemaps; and every site's "
                             "index, moved between two databases (export, merge).",
                        no_args_is_help=True)
    app.add_typer(index, name="index")

    @index.command("build")
    def build_cmd(
        ctx: typer.Context,
        from_dir: Path | None = typer.Option(
            None, "--from", metavar="DIR", exists=True, file_okay=False, dir_okay=True,
            help="Read sitemapN.xml[.gz] and sitemap_last.xml[.gz] from DIR instead (no requests).",
        ),
    ) -> None:
        """Index every UG tab sitemap: about 42 requests, 2.5-5 s apart (about 4 minutes)."""
        _build(load_cfg(ctx, builds_index="index build"), from_dir)

    @index.command("refresh")
    def refresh_cmd(ctx: typer.Context) -> None:
        """Re-read the sitemaps where new tabs appear, as the nightly run does."""
        _refresh(load_cfg(ctx, builds_index="index refresh"))

    @index.command("stats")
    def stats_cmd(ctx: typer.Context) -> None:
        """How many tabs, of which types, and how many artists the index holds."""
        _stats(load_cfg(ctx))

    sites = "ug, lacuerda, gtptabs, musescore, harptabs or gametabs"

    @index.command("export")
    def export_cmd(
        ctx: typer.Context,
        file: Path = typer.Argument(..., metavar="FILE", help="The new SQLite file to write; it must not exist."),
        site: list[str] = typer.Option([], "--site", metavar="SITE",
                                       help=f"Only this site's index: {sites}; repeat for more."),
    ) -> None:
        """Copy every site's index, with its progress, into a new SQLite file, for `caracole index merge`."""
        _export(load_cfg(ctx), file, site)

    @index.command("publish")
    def publish_cmd(
        ctx: typer.Context,
        folder: Path = typer.Argument(..., metavar="DIR", help="The folder the public file is written in."),
        force: bool = typer.Option(False, "--force", help="Publish even where a site holds a tenth fewer rows "
                                                          "than the last file's."),
        kept: list[str] = typer.Option([], "--kept", metavar="NAME",
                                       help="Print those of the NAMEs the Keep rule deletes; exports nothing."),
    ) -> None:
        """Write every site's index as the public, gzipped catalogue file, and its published.json."""
        if kept:  # the Keep rule reads no config and no database, so the service's guard never refuses it
            _kept(kept)
            return
        _publish(load_cfg(ctx, builds_index="index publish"), folder, force)

    @index.command("merge")
    def merge_cmd(
        ctx: typer.Context,
        file: Path = typer.Argument(..., metavar="FILE", help="A file `caracole index export` wrote."),
        site: list[str] = typer.Option([], "--site", metavar="SITE",
                                       help=f"Only this site's index: {sites}; repeat for more."),
        delete: bool = typer.Option(False, "--delete", help="Delete FILE once it is merged; refused, only an "
                                                            "export caracole serve staged (state_dir/peer/index-…"
                                                            ".sqlite), which can never merge here. One that found "
                                                            "no room for the backup first stays."),
        progress: bool = typer.Option(False, "--progress", help="Report its stage as a JSON line, for caracole "
                                                                "serve; it waits for the nightly run as a lookup "
                                                                "does."),
    ) -> None:
        """Take into this database what an export read more recently, page by page; backed up first."""
        _merge(load_cfg(ctx), file, site, delete=delete, progress=progress)


# --- caracole index build ------------------------------------------------------------------------


def _build(cfg: Config, from_dir: Path | None) -> None:
    from caracole.config import ProviderPolicy
    from caracole.ug.index import build_index

    with exclusive(cfg, "index build"), closing(open_db(cfg)) as conn:
        now = utcnow()
        out = console()
        try:
            if from_dir is not None:
                report = _Report(out, files=from_dir)
                report.intro()
                try:
                    stats = _interruptible(conn, report, lambda: build_index(conn, None, now, from_dir=from_dir,
                                                                              progress=report))
                except (OSError, ValueError) as e:
                    report.finish(conn)
                    fail(f"index build: {e}")
                report.finish(conn, stats=stats)
                return
            ug = cfg.provider("ug")
            policy = ProviderPolicy(budget=max(BUILD_BUDGET, ug.budget), delay=ug.delay)
            report = _Report(out, delay=policy.delay, budget=policy.budget)
            report.intro()
            outcome = _interruptible(conn, report, lambda: _with_ug(
                conn, cfg, now, policy, report, lambda client: build_index(conn, client, now, progress=report)))
            report.finish(conn, stats=outcome.stats)
            if outcome.failure is not None:
                fail(outcome.failure)
        finally:
            out.close()


# --- caracole index refresh ----------------------------------------------------------------------


def _refresh(cfg: Config) -> None:
    from caracole.ug.index import index_count, refresh_index

    with exclusive(cfg, "index refresh"), closing(open_db(cfg)) as conn:
        now = utcnow()
        if index_count(conn) == 0:
            fail("The index is empty: run `caracole index build` first.")
        policy = cfg.provider("ug")
        out = console()
        try:
            report = _Report(out, refresh=True, delay=policy.delay, budget=policy.budget)
            outcome = _interruptible(conn, report, lambda: _with_ug(
                conn, cfg, now, policy, report, lambda client: refresh_index(conn, client, now, progress=report)))
            dirty = len(outcome.stats.songs_marked) if outcome.stats is not None else None
            report.finish(conn, stats=outcome.stats, refetch=dirty)
            if outcome.failure is not None:
                fail(outcome.failure)
        finally:
            out.close()


# --- caracole index stats ------------------------------------------------------------------------


def _stats(cfg: Config) -> None:
    """The UG index's counts, then how far UG's artist directory, harptabs.com's artist index, gametabs.net's game
    index and iReal Pro's forum's index have got, once begun."""
    from caracole.gametabs_index import index_state as game_state
    from caracole.harptabs_index import index_state
    from caracole.ireal_index import index_state as ireal_state
    from caracole.ug.bands import LETTERS
    from caracole.ug.directory import index_state as directory_state
    from caracole.ug.index import index_stats

    with closing(open_db(cfg)) as conn:
        s = index_stats(conn)
        harp = index_state(conn)
        game = game_state(conn)
        ireal = ireal_state(conn)
        directory = directory_state(conn)
    if not s["rows"]:
        typer.echo("The index is empty: run `caracole index build`.")
    else:
        types = ", ".join(f"{kind} {n:,}" for kind, n in s["types"].items())
        typer.echo(f"Tabs: {s['rows']:,} ({types})")
        typer.echo(f"Artists: {s['artists']:,}")
        typer.echo(f"Sitemaps indexed: {s['sitemaps']}")
        typer.echo(f"Newest tab id: {s['newest_tab_id']}")
        typer.echo(f"Built: {s['built_at'] or 'never'}; refreshed: {s['refreshed_at'] or 'never'}")
    if directory.artists or any(state.started for state in directory.letters.values()):
        # How far its listings and its bare artists' pages have got; a round's artists seen against UG's own count.
        rest = ("" if directory.complete and directory.read >= directory.bare
                else "; caracole ug --directory reads the rest")
        typer.echo(f"UG's artist directory: {directory.artists:,} of about {directory.counted:,} artists, "
                   f"{directory.letters_read} of {len(LETTERS)} listings read whole; {directory.read:,} of "
                   f"{directory.bare:,} bare artists' pages read{rest}.")
    if harp.artists:
        rest = "" if harp.complete else "; caracole harptabs --index reads the rest"
        typer.echo(f"harptabs.com: {harp.read:,} of {harp.artists:,} artist pages read, "
                   f"{harp.tabs:,} tab{'' if harp.tabs == 1 else 's'}{rest}.")
    if game.pages:
        rest = "" if game.complete else "; caracole gametabs --index reads the rest"
        typer.echo(f"gametabs.net: {game.read:,} of {game.pages:,} game pages read, "
                   f"{game.tabs:,} tab{'' if game.tabs == 1 else 's'}{rest}.")
    if ireal.threads or ireal.read:
        rest = "" if ireal.complete else "; caracole ireal --index reads the rest"
        typer.echo(f"iReal Pro's forum: {ireal.threads:,} thread{'' if ireal.threads == 1 else 's'}, "
                   f"{ireal.playlists_read:,} of {ireal.playlists:,} "
                   f"playlists read, {ireal.charts:,} chart{'' if ireal.charts == 1 else 's'}{rest}.")


# --- caracole index export and merge -------------------------------------------------------------


def _export(cfg: Config, file: Path, sites: list[str]) -> None:
    from caracole import backup
    from caracole import index_transfer as transfer

    with closing(open_db(cfg)) as conn:
        try:
            exported = transfer.export(conn, file, sites or None, now=utcnow())
        except transfer.TransferError as e:
            fail(f"index export: {e}", 2)
    titles = [f"{transfer.SITES[name].title}'s" for name in exported.sites]
    named = titles[0] if len(titles) == 1 else ", ".join(titles[:-1]) + " and " + titles[-1]
    typer.echo(f"Exported {named} {'index' if len(titles) == 1 else 'indexes'} to {exported.path} "
               f"({backup.size_text(exported.size)}):")
    for name in exported.sites:
        typer.echo(f"  {transfer.SITES[name].title}: "
                   + ", ".join(f"{table} {exported.rows[table]:,}" + (" rows" if n == 0 else "")
                               for n, table in enumerate(transfer.SITES[name].tables)) + ".")


def _kept(names: list[str]) -> None:
    """``caracole index publish --kept NAME…``: those of the names the Keep rule deletes, a line each."""
    from caracole import catalogues, db

    keep = catalogues.kept(names, schema=db.SCHEMA_VERSION, now=utcnow())
    for name in dict.fromkeys(names):
        if name not in keep:
            typer.echo(name)


def _publish(cfg: Config, folder: Path, force: bool) -> None:
    """``caracole index publish DIR``. ``--force`` passes the rows' guard (and a sidecar that can't be read), never
    the clock's: a file named before the last one's minute is refused either way (``catalogues.publish``'s
    ``after``)."""
    from caracole import backup, catalogues

    now = utcnow()
    out = console()
    with closing(open_db(cfg)) as conn:
        try:
            try:
                previous = catalogues.published(folder)
            except catalogues.PublishError:
                if not force:
                    raise
                previous = None
            made = catalogues.publish(conn, folder, now=now, last=None if force else previous, private=[
                str(p) for p in (cfg.state_dir, cfg.library_dir, cfg.cache_dir, cfg.music_dir, Path.home())],
                progress=_Publishing(out, folder), after=previous)
        except catalogues.PublishError as e:
            with suppress(BrokenPipeError):
                out.close()
            fail(f"index publish: {e}")
        except BaseException:
            with suppress(BrokenPipeError):
                out.close()
            raise
    try:
        out.say(f"Published {folder / made.name} ({backup.size_text(made.bytes)}, "
                f"{backup.size_text(made.raw_bytes)} unpacked):")
        for site, count in made.rows.items():
            out.say(f"  {site}: {count:,} rows.")
    except BrokenPipeError:  # published: an output cut off (`| head`) is no failure of it
        _cut_off(out.stream)


class _Publishing:
    """What ``caracole index publish`` prints as it goes (``catalogues.Progress``'s steps, put into words).

    A line as the export starts; each site's tables and rows once they are copied, the next site's copy under way
    on a terminal's live line; leaving out what stays private; the check; then the gzip, "Compressing · 31 of 75
    MB", by the bytes of the unpacked export read: on a terminal the live line, rewritten at most every
    ``LIVE_EVERY`` seconds (and at its end), anywhere else (a journal) a line as each quarter is passed. Its rows
    are those copied, before what stays private is left out; the summary after it counts the file's. Once its output
    is cut off (``BrokenPipeError``: ``| head``), it says nothing more and the publish goes on."""

    LIVE_EVERY = 0.25

    def __init__(self, console: Console, folder: Path) -> None:
        from caracole import index_transfer as transfer

        self.console = console
        self.folder = folder
        self._sites = list(transfer.SITES.values())
        self._rows: dict[str, int] = {}
        self._shown_at: float | None = None
        self._quarter = 0
        self._cut = False

    def _say(self, say: Callable[..., None], *args: str) -> None:
        if self._cut:
            return
        try:
            say(*args)
        except BrokenPipeError:
            self._cut = True
            _cut_off(self.console.stream)

    def exporting(self) -> None:
        self._say(self.console.note, f"Exporting every site's index into {self.folder}...")
        self._copying()

    def copied(self, table: str, rows: int) -> None:
        self._rows[table] = rows
        while self._sites and all(t in self._rows for t in self._sites[0].tables):
            site = self._sites.pop(0)
            self._say(self.console.step, f"  {site.title}: " + ", ".join(
                f"{t} {self._rows[t]:,}" + (" rows copied" if n == 0 else "") for n, t in enumerate(site.tables))
                + ".")
            self._copying()

    def _copying(self) -> None:
        if self._sites:
            self._say(self.console.status, f"Copying {self._sites[0].title}'s index...")

    def omitting(self) -> None:
        self._say(self.console.step, "Leaving out what stays private, and compacting the export...")

    def checking(self) -> None:
        self._say(self.console.step,
                  "Checking the export: no path of this machine in it, then SQLite's quick check...")

    def compressing(self, done: int, total: int) -> None:
        line = f"Compressing \u00b7 {_amount(done, total)}"
        if self.console.live:
            now = clock()
            if done >= total or self._shown_at is None or now - self._shown_at >= self.LIVE_EVERY:
                self._shown_at = now
                self._say(self.console.status, line)
            return
        quarter = 4 if done >= total else done * 4 // total
        if quarter > self._quarter:
            self._quarter = quarter
            self._say(self.console.step, line)


def _cut_off(stream) -> None:
    """A stream whose reader is gone (``| head``) pointed at /dev/null, so that what it still holds is dropped at
    exit rather than failing it (Python exits 120 when stdout can't be flushed)."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        try:
            os.dup2(devnull, stream.fileno())
        finally:
            os.close(devnull)
    except (OSError, ValueError, AttributeError):  # no file descriptor: nothing to flush at exit either
        pass


def _amount(done: int, total: int) -> str:
    """"31 of 75 MB": the two in the unit of the larger, as ``backup.size_text`` picks it."""
    for unit, scale, places in (("GB", 1 << 30, 1), ("MB", 1 << 20, 0), ("KB", 1 << 10, 0)):
        if total >= scale:
            return f"{done / scale:.{places}f} of {total / scale:.{places}f} {unit}"
    return f"{done:,} of {total:,} bytes"


def merge_console() -> Console:
    """Where a merge says how far it has got: stderr, so that stdout stays its report, by the ticker's rules: a live
    line on a terminal at the default verbosity alone (``progress.live_here``), plain lines else, none at -q. Tests
    replace it."""
    import sys

    from caracole import logs, progress

    return Console(sys.stderr, live=progress.live_here(), quiet=logs.level() == logs.QUIET)


class Merging:
    """What a merge says as it goes (``index_transfer.merge``'s ``progress`` and ``backing_up``, in ``MergeWords``'
    words), for ``caracole index merge`` and commands/peer.py's merges of indexes.

    With ``stage`` (a ``--progress`` run's: caracole serve reads it), each step as that stage's running detail. Else
    on ``console``: on a terminal one live line, rewritten as each site, action and chunk of UG's sitemap rows goes
    by; anywhere else (a journal, a pipe) a plain line as the comparison and the backup begin, as each action of a
    site begins, and as each quarter of UG's sitemap rows is passed. ``say`` is another step of the caller's (a
    file's indexes copied out first), said the same way. ``close`` clears a live line left.

    A live line is taken off before the log writes a record (``logs.clears_first``), so a warning mid-merge has a line
    of its own. Once what it writes to fails (``BrokenPipeError``: ``| head``, a caracole serve stopped; a terminal
    gone, EIO; a stream closed), it says nothing more and the merge goes on, as ``_Publishing`` does: the stream it
    wrote to (the console's, else ``stream``, where ``stage`` writes) is pointed at /dev/null, so that what the command
    says after is dropped rather than failing it. ``words``: another ``MergeWords`` (a sync's, of the sites it
    updates), else one of its own."""

    def __init__(self, *, console: Console | None = None, stage: Callable[[str], None] | None = None,
                 stream=None, words=None) -> None:
        from caracole import logs
        from caracole.index_transfer import MergeWords

        self.console = console
        self.stage = stage
        self.stream = console.stream if stage is None and console is not None else stream
        self._words = MergeWords() if words is None else words
        self._quarter = 0
        self._cut = False
        live = stage is None and console is not None and console.live
        self._undo = logs.clears_first(self._clear) if live else None

    def _clear(self) -> None:
        if self.console is not None:
            self._tell(self.console.close)

    def _tell(self, say: Callable[..., None], *args: str) -> None:
        if self._cut:
            return
        try:
            say(*args)
        except (OSError, ValueError):  # its reader gone (a broken pipe), its terminal gone, its stream closed
            self._cut = True
            self._unhook()
            if self.stream is not None:
                _cut_off(self.stream)

    def _unhook(self) -> None:
        if self._undo is not None:
            self._undo()
            self._undo = None

    def say(self, text: str) -> None:
        if self.stage is not None:
            self._tell(self.stage, text)
        elif self.console is not None:
            self._tell(self.console.step, f"{text}...")

    def backing_up(self) -> None:
        self.say(self._words.BACKING_UP)

    def __call__(self, site: str, action: str, done: int, total: int) -> None:
        from caracole.index_transfer import UG_TABS

        said = self._words(site, action, done, total)
        if self.stage is not None:
            self._tell(self.stage, said)
        elif self.console is None:
            return
        elif action == UG_TABS:
            if self.console.live:
                self._tell(self.console.status, said)
            elif total and (quarter := 4 if done >= total else done * 4 // total) > self._quarter:
                self._quarter = quarter
                self._tell(self.console.step, said)
        elif action:
            self._quarter = 0
            self._tell(self.console.step, f"{said}...")
        else:
            self._tell(self.console.status, f"{said}...")  # a site: the live line alone; a journal hears its actions

    def close(self) -> None:
        self._clear()
        self._unhook()


def _merge(cfg: Config, file: Path, sites: list[str], *, delete: bool = False, progress: bool = False) -> None:
    """``caracole index merge``. With ``progress`` (caracole serve's, the pages a phone posted: web/jobs.py
    ``index_merge_job``), its one stage, ``merge``, as get.py's JSON lines, ending ``failed`` however the command
    ends short of a merge (the lock or the database not to be had too), and the lock waited for as a lookup waits
    (the nightly run lets it go first at its next pause); how far the merge has got is that stage's running detail
    (``Merging``). Without it, how far it has got goes to stderr (``merge_console``), its report to stdout. A refusal
    of an export caracole serve staged names it "the index export", never the path it is staged at. With
    ``delete``, FILE deleted once it is merged; refused, only when it is an export caracole serve staged
    (``peer_push.staged_indexes``), which can never merge here, never a file named by hand (the database itself, a
    backup, a typo); and kept when only the backup first failed, or the lock or the database wasn't to be had, for
    Try again."""
    import sys

    from caracole import backup
    from caracole import index_transfer as transfer

    ended = False

    def stage(state: str, detail: str = "") -> None:
        nonlocal ended
        ended = state in ("done", "failed")
        if progress:
            from caracole.get import progress_line

            typer.echo(progress_line({"stage": "merge", "state": state, "detail": detail}))

    def said_of(e: Exception) -> str:
        return transfer.refusal_words(e, file, "The file of site catalogues") if _staged_here(cfg, file) else str(e)

    def refused(said: str, code: int, *, done_with: bool) -> NoReturn:
        stage("failed", said)
        if delete and done_with and _staged_here(cfg, file):
            file.unlink(missing_ok=True)
        fail(f"index merge: {said}", code)

    stage("running")
    try:
        with exclusive(cfg, "index merge", interactive=progress), closing(open_db(cfg)) as conn:
            told = (Merging(stage=lambda said: stage("running", said), stream=sys.stdout) if progress
                    else Merging(console=merge_console()))
            try:
                try:
                    merged = transfer.merge(conn, file, sites or None, state_dir=cfg.state_dir, now=utcnow(),
                                            progress=told, backing_up=told.backing_up)
                finally:
                    told.close()
            except transfer.NoBackup as e:
                refused(said_of(e), 2, done_with=False)
            except transfer.TransferError as e:
                refused(said_of(e), 2, done_with=True)
            except backup.BackupError as e:
                refused(f"No backup, so no merge: {e}. Nothing changed.", 1, done_with=False)
    except typer.Exit:
        if not ended:  # caracole's lock or its database not to be had: their words are the log's
            stage("failed", "Not merged: couldn't get the lock or the database (see the log). "
                            "Nothing changed.")
        raise
    except Exception as e:
        if not ended:
            stage("failed", f"Not merged: {type(e).__name__}: {e}")
        raise
    if delete:
        file.unlink(missing_ok=True)
    if not merged.changed:
        typer.echo(f"Nothing to merge: {cfg.db_path} holds everything {file} does, read as recently.")
        stage("done", "Nothing newer")
        return
    if merged.backup is not None:
        typer.echo(f"Backed up the database to {merged.backup} first.")
    typer.echo(f"Merged {file} into {cfg.db_path}:")
    took = []
    for done in merged.sites:
        title = transfer.SITES[done.site].title
        if not done.changed:
            typer.echo(f"  {title}: nothing read more recently.")
            continue
        what = [transfer.counted(n, noun) for noun, n in done.taken]
        if done.records:
            what.append("its progress (" + ", ".join(done.records) + ")")
        took.append(f"{title}: {', '.join(what)}")
        rows = []
        for n, (table, (before, after)) in enumerate(done.rows.items()):
            unit = " rows" if n == 0 else ""
            rows.append(f"{table} {after:,}{unit} (unchanged)" if before == after else
                        f"{table} {before:,} → {after:,}{unit}")
        typer.echo(f"  {title}: {', '.join(what)}; {', '.join(rows)}.")
    stage("done", "; ".join(took))


def _staged_here(cfg: Config, file: Path) -> bool:
    """Whether ``file`` is an index export caracole serve staged (``POST /peer/index``), by its path."""
    from caracole import peer_push

    try:
        target = file.resolve()
        return any(path.resolve() == target for path in peer_push.staged_indexes(cfg.state_dir))
    except OSError:
        return False


# --- shared ------------------------------------------------------------------------------------


@dataclass
class _Outcome:
    """What ``_with_ug`` came to: the action's stats, unless it stopped; a failure to exit 1 with."""

    stats: IndexStats | None = None
    failure: str | None = None


def _with_ug(conn: sqlite3.Connection, cfg: Config, now: datetime, policy: ProviderPolicy, report: _Report,
             action: Callable[[Client], IndexStats]) -> _Outcome:
    """Run ``action`` with a polite UG client, the way the nightly run treats UG.

    A cooldown means no request is sent; a block starts (or doubles) the
    cooldown; neither, nor a spent budget, is a failure: the report says so, and
    the outcome has no stats. Any other provider error is recorded and comes
    back as the outcome's failure, which exits 1 once the report is out. The
    client is the commands' own (``make_client``), with ``policy`` for UG's.
    """
    from caracole.health import get_state, is_cooling, record_block, record_error, record_ok
    from caracole.http import BudgetExhausted, Event, ProviderBlocked, ProviderError

    if is_cooling(conn, "ug", now):
        until = get_state(conn, "ug").cooldown_until
        report.stopped(f"Ultimate Guitar is cooling down after a block until {shown(until)}; no request was sent.",
                       until=until)
        return _Outcome()
    answered = 0

    def on_event(event: Event) -> None:
        nonlocal answered
        if event.decision in ("ok", "not_modified"):  # an error or a block is no answer
            answered += 1

    report.asking()
    client = _common.make_client(cfg, conn, "ug", run_id_for(now), policy=policy, on_event=on_event)
    report.requests = lambda: client.requests_made
    outcome = _Outcome()
    try:
        outcome.stats = action(client)
    except ProviderBlocked as e:
        state = record_block(conn, "ug", now, str(e))
        message = (f"Ultimate Guitar blocked caracole ({e}). No more requests to it until "
                   f"{shown(state.cooldown_until)} (block #{state.strikes}); {_KEPT}.")
        _common.alert_block(cfg, "ug", message, strikes=state.strikes)
        report.stopped(message, until=state.cooldown_until)
        return outcome
    except BudgetExhausted:
        report.stopped(f"The Ultimate Guitar budget of {policy.budget} requests is spent; {_KEPT}.")
    except ProviderError as e:
        record_error(conn, "ug", now, str(e))
        outcome.failure = f"Ultimate Guitar failed: {e}. The sitemaps read so far are kept."
    finally:
        client.close()
    if answered:
        record_ok(conn, "ug", now)  # UG answered without a block, as the nightly run records it
    return outcome


def _interruptible(conn: sqlite3.Connection, report: _Report, action: Callable[[], T]) -> T:
    """``action()``; on Ctrl-C, the report of what was done and how to resume, then Ctrl-C goes on
    (to exit 130, as it ends any command)."""
    try:
        return action()
    except KeyboardInterrupt:
        report.stopped(f"Stopped by Ctrl-C; {_KEPT}.")
        report.finish(conn)
        raise


class _Report:
    """What ``caracole index build`` and ``refresh`` print, from ``ug.index``'s progress events.

    ``intro`` and ``asking`` come before the first request, the events
    (``__call__``, the ``progress`` callback) as the sitemaps are read, and
    ``stopped`` with ``finish`` at the end. The time left starts from the
    pacing, ``delay``, and moves to the pace measured (``Pace``).
    """

    def __init__(self, console: Console, *, refresh: bool = False, files: Path | None = None,
                 delay: tuple[float, float] = (0.0, 0.0), budget: int | None = None):
        self.console = console
        self.refresh = refresh
        self.files = files
        self.delay = delay
        self.budget = budget
        self.requests: Callable[[], int] = lambda: 0  # how many this run sent, once the client is made
        self.started = clock()
        self.plan: IndexPlan | None = None
        self.reads: list[SitemapRead] = []
        self.until: datetime | None = None  # when UG's cooldown ends, after a block
        self._stopped = False
        self._pace: Pace | None = None

    # -- before the first request --------------------------------------------------------------

    def intro(self) -> None:
        """What a build indexes, and from what."""
        self.console.note("Indexing Ultimate Guitar's tab pages as rows of artist, title and type, "
                          "to match your songs offline.")
        if self.files is not None:
            self.console.note(f"Only the sitemap files in {self.files} are read: no request is sent.")
        else:
            self.console.note("Only the sitemaps UG publishes for search engines are read: no tab itself is downloaded.")

    def asking(self) -> None:
        """The first request, for the sitemap index, is about to go."""
        self.console.step("Checking the sitemap index for new tabs..." if self.refresh else "Reading the sitemap index...")

    # -- the progress events -------------------------------------------------------------------

    def __call__(self, event: IndexPlan | SitemapRead) -> None:
        from caracole.ug.index import IndexPlan

        if isinstance(event, IndexPlan):
            self._planned(event)
        else:
            self._read(event)

    def _planned(self, plan: IndexPlan) -> None:
        from caracole.ug.index import SITEMAP_MAX_URLS, describe_sitemaps

        self.plan = plan
        self._pace = Pace(_FILE_PACE if self.files is not None else sum(self.delay) / 2, clock=clock)
        reads = len(plan.reads)
        eta = about(self._pace.left(reads))
        urls = f"About {_roughly(plan.expected_urls)} tab URLs (up to {SITEMAP_MAX_URLS:,} a sitemap)"
        if self.files is not None:
            self.console.note(f"Found {_count(reads, 'sitemap file')} ({describe_sitemaps(plan.reads)}).")
            self.console.note(f"{urls}: {eta}.")
        elif self.refresh:
            new = [n for n in plan.reads if n not in plan.indexed]
            checks = [n for n in plan.reads if n in plan.indexed]
            if new:  # more than the nightly look at the newest sitemaps: say what and how long
                also = f", and checking {describe_sitemaps(checks)}" if checks else ""
                self.console.note(f"Reading {describe_sitemaps(new)}, not indexed yet{also}: "
                                  f"{_count(reads, 'request')}, {self._pacing()}, {eta}.")
        else:
            parts = [f"{len(plan.downloads):,} to download"] if plan.downloads else []
            if plan.cached:
                parts.append(f"{len(plan.cached):,} in the HTTP cache")
            if plan.indexed:
                parts.append(f"{len(plan.indexed):,} indexed already, asked for again and skipped if unchanged")
            self.console.note(f"The sitemap index lists {_count(len(plan.listed), 'tab sitemap')} "
                              f"({describe_sitemaps(plan.listed)}): {', '.join(parts)}.")
            work = f"{_count(reads, 'request')}, {self._pacing()}: {eta}."
            self.console.note(f"{urls}. {work}" if plan.expected_urls else work)
        if plan.reads:
            first = plan.reads[0]
            self.console.status(f"[{1:>{len(str(reads))}}/{reads}] {_label(first)}...", f"{reads:,} left, {eta}")

    def _read(self, event: SitemapRead) -> None:
        self.reads.append(event)
        if self._pace is not None:
            self._pace.step()
        left = event.total - event.position
        tail = f"{left:,} left, {about(self._pace.left(left))}" if left and self._pace is not None else ""
        if self.refresh and event.unchanged:
            self.console.status(_sitemap_line(event), tail)  # on a terminal only: a refresh stays compact
        else:
            self.console.step(_sitemap_line(event), tail)

    # -- the end -------------------------------------------------------------------------------

    def stopped(self, message: str, *, until: datetime | None = None) -> None:
        """Why the run stopped short: a block, a cooldown, the budget or Ctrl-C."""
        self._stopped = True
        self.until = until
        self.console.say(message, fg="yellow")

    def finish(self, conn: sqlite3.Connection, *, stats: IndexStats | None = None, refetch: int | None = None) -> None:
        """What the run did and what the index holds, then its state: complete, or how to resume.

        ``stats`` is None when the run stopped short; the events so far say what it did.
        """
        from caracole.ug.index import index_coverage, index_state

        if self.plan is None and not self._stopped:
            return  # it failed before it knew what to read: the error says it all
        if self.refresh:
            self._refresh_summary(stats, refetch)
        elif self.plan is not None:
            self._build_summary(conn, finished=stats is not None)
        self._state(index_state(conn), index_coverage(conn), finished=stats is not None)

    def _build_summary(self, conn: sqlite3.Connection, *, finished: bool) -> None:
        from caracole.ug.index import index_coverage, index_stats

        parsed = sum(1 for e in self.reads if not e.unchanged)
        unchanged = len(self.reads) - parsed
        new = _count(sum(len(e.new_tab_ids) for e in self.reads), "new tab")
        if not finished:
            some = f" ({parsed:,} read, {unchanged:,} unchanged)" if unchanged else ""
            self.console.say(f"Index build stopped after {len(self.reads):,} of {len(self.plan.reads):,} "
                             f"sitemaps{some}; {new}.")
        elif self.files is not None:
            self.console.say(f"Index built from {_count(parsed, 'sitemap file')}; {new}.")
        else:
            some = f", {unchanged:,} unchanged" if unchanged else ""
            self.console.say(f"Index built: {_count(parsed, 'sitemap')} read{some}; {new}.")
        s = index_stats(conn)
        if s["rows"]:
            self._row("Indexed", f"{_count(s['rows'], 'tab')}: " + ", ".join(f"{k} {n:,}" for k, n in s["types"].items()))
            self._row("Artists", f"{s['artists']:,}")
        tabs = index_coverage(conn).tabs
        if tabs.urls:
            self._row("Bare ids", f"{tabs.bare:,} of {tabs.urls:,} tab URLs ({100 * tabs.bare / tabs.urls:.1f}%): "
                      "with no artist or title in the URL, only artist pages lead to them")
            left_out = []
            if tabs.other_total:
                kinds = ", ".join(f"{k} {n:,}" for k, n in sorted(tabs.other.items(), key=lambda kn: (-kn[1], kn[0])))
                left_out.append(f"{tabs.other_total:,} of {'another type' if tabs.other_total == 1 else 'other types'}"
                                f" ({kinds})")
            if tabs.unrecognized:
                left_out.append(f"{tabs.unrecognized:,} unrecognized")
            if left_out:
                self._row("Left out", "; ".join(left_out))
            closed = tabs.closed + self.plan.dropped
            self._row("robots.txt", f"{_count(closed, 'tab')} left out: robots.txt closes their pages"
                      if closed else "no tab left out")
        self._row("Requests", "none: read from files" if self.files is not None
                  else f"{self.requests():,} of a budget of {self.budget:,}")
        self._row("Duration", duration(clock() - self.started))

    def _refresh_summary(self, stats: IndexStats | None, refetch: int | None) -> None:
        cost = f"{_count(self.requests(), 'request')}, {duration(clock() - self.started)}"
        if stats is not None:
            self.console.say(f"Index refreshed: {stats.summary(refetch)}. {cost}.")
        elif self.reads:
            self.console.say(f"Index refresh stopped: {_stats_of(self.reads).summary()}. {cost}.")

    def _state(self, state: str, cov: Coverage, *, finished: bool) -> None:
        after = f" after {shown(self.until)}" if self.until is not None else ""
        if state == "complete":
            if self.refresh:
                return  # the summary says it: "the index is now complete" when this refresh made it so
            if finished:
                self.console.say("The index is complete: `caracole match` can now match your songs against it, "
                                 "and the nightly run keeps it up to date.", fg="green")
            else:
                self.console.say("The index is still complete: the sitemaps this build didn't get to keep "
                                 "what they held.", fg="green")
            return
        if state == "empty":
            self.console.say(f"The index is empty: run `caracole index build` again{after}.", fg="yellow")
            return
        of = (f"{len(cov.indexed):,} of {_count(len(cov.listed), 'tab sitemap')}" if cov.listed is not None
              else _count(len(cov.indexed), "tab sitemap"))
        self.console.say(f"The index is partial: {of} indexed, so no song is matched against it yet.", fg="yellow")
        self.console.say(self._resume(cov, after))

    def _resume(self, cov: Coverage, after: str) -> str:
        from caracole.ug.index import describe_sitemaps

        if self.files is not None:
            return (f"To finish, run `caracole index build --from {self.files}` again: it reads every file again, "
                    "with no request.")
        if cov.listed is None:
            return (f"To resume, run `caracole index refresh`{after}: it reads the sitemaps not indexed yet. "
                    "The nightly run does the same.")
        checks = [n for n in cov.refresh if n not in cov.left]
        cost = f"{_count(len(cov.refresh) + 1, 'request')}, {about(len(cov.refresh) * sum(self.delay) / 2)}"
        if not cov.left:
            return (f"To finish, run `caracole index refresh`{after}: every sitemap is indexed, and checking "
                    f"{describe_sitemaps(checks)} marks the index complete ({cost}).")
        what = "the sitemap left" if len(cov.left) == 1 else f"the {len(cov.left):,} sitemaps left"
        also = f", and checks {describe_sitemaps(checks)}" if checks else ""
        return (f"To resume, run `caracole index refresh`{after}: it reads {what}, {describe_sitemaps(cov.left)}"
                f"{also} ({cost}). The nightly run does the same.")

    def _row(self, label: str, value: str) -> None:
        self.console.note(f"  {label:<11} {value}")

    def _pacing(self) -> str:
        low, high = self.delay
        return f"{low:g} s apart" if low == high else f"{low:g}-{high:g} s apart"


def _sitemap_line(event: SitemapRead) -> str:
    """``[ 7/41] sitemap7.xml  50,000 tabs: 44,120 indexed, 1,409 bare ids, 4,471 of other types``."""
    head = f"[{event.position:>{len(str(event.total))}}/{event.total}] {event.label}"
    if event.unchanged:
        return f"{head}  unchanged"
    tabs, new = event.tabs, len(event.new_tab_ids)
    parts = [f"{tabs.indexed:,} indexed" + ("" if new == tabs.indexed else f" ({new:,} new)" if new else " (none new)")]
    if tabs.bare:
        parts.append(_count(tabs.bare, "bare id"))
    if tabs.other_total:
        parts.append(f"{tabs.other_total:,} of {'another type' if tabs.other_total == 1 else 'other types'}")
    if tabs.closed:
        parts.append(f"{tabs.closed:,} closed by robots.txt")
    if tabs.unrecognized:
        parts.append(f"{tabs.unrecognized:,} unrecognized")
    source = " (from the HTTP cache)" if event.from_cache else ""
    return f"{head}  {_count(tabs.urls, 'tab')}{source}: {', '.join(parts)}"


def _stats_of(reads: list[SitemapRead]) -> IndexStats:
    """What the sitemaps read so far did, as ``refresh_index`` would have returned it."""
    from caracole.ug.index import IndexStats

    parsed = [e for e in reads if not e.unchanged]
    return IndexStats(sitemaps_fetched=len(parsed), sitemaps_unchanged=len(reads) - len(parsed),
                      rows=sum(e.tabs.indexed for e in parsed),
                      new_tab_ids=tuple(chain.from_iterable(e.new_tab_ids for e in parsed)),
                      parsed=tuple(e.name for e in parsed))


def _label(name: str) -> str:
    from caracole.ug.sitemap import sitemap_label

    return sitemap_label(name)


def _roughly(n: int) -> str:
    return f"{n / 1_000_000:.1f}".removesuffix(".0") + " million" if n >= 1_000_000 else f"{n:,}"


def _count(n: int, noun: str) -> str:
    return f"{n:,} {noun}" if n == 1 else f"{n:,} {noun}s"
