"""``caracole render``: a ChordPro file and a PDF, in your key, for every kept sheet.

``--song`` renders one song's sheets alone, as the step after a web pick's
fetch does (web/jobs.py), so another song's failure is not its own, and
neither is a songbook's. Then it rewrites _todo.md, which says when the PDFs
were last made and which failed, and index.html, which links them. While a
pass over every song goes, it says which song it is on, "PDFs · 37 of 214 songs",
with the time left (progress.py's ``Ticker``: a live line on stderr on a terminal,
a line a minute in the journal).

``--song --version QUERY`` exports the sheet's PDF in that version; with
``--mine`` it makes that version the song's own instead (overrides.toml's
``[version]``, written once caracole's lock is held, as caracole serve's "Make
this my version" asks), kept as the key it plays in, then renders the song in it.

``--redraw`` and ``--not-now`` answer the library page's question after an upgrade that draws sheets in a new design
(pages_design.py, viewer/page.py ``PAGES_VERSION``): every page drawn in it, or the pages left as they are and the
question not asked again for it. caracole serve queues each from the page's Redraw and Not now (web/pages_routes.py),
as asked for now.
"""

from __future__ import annotations

from contextlib import closing

import typer

from caracole.commands import _common
from caracole.commands._common import exclusive, load_cfg, load_ovr, open_db, song_named, utcnow, write_pages
from caracole.commands.songbook import songbooks_line


def register(app: typer.Typer) -> None:
    @app.command("render")
    def render_cmd(
        ctx: typer.Context,
        force: bool = typer.Option(
            False, "--force", help="Render every PDF again, even those that are up to date."
        ),
        song: str | None = typer.Option(
            None, "--song", metavar='"ARTIST - TITLE"', help="Render only this song's sheets.",
        ),
        version: str | None = typer.Option(
            None, "--version", metavar="QUERY",
            help="With --song: export the sheet's PDF in this version (the viewer's address: "
                 "'t=2&mode=dorian&capo=0'), as 'sheet (G Dorian, capo 0).pdf'; with trad=1, a Chinese sheet's in "
                 "Traditional characters, as 'sheet (G Dorian, capo 0, Traditional).pdf'.",
        ),
        mine: bool = typer.Option(
            False, "--mine",
            help="With --version: make it the song's own version (overrides.toml \\[version], kept as the key it "
                 "plays in) instead of exporting it; its PDF, its viewer and its songbooks then start there.",
        ),
        redraw: bool = typer.Option(
            False, "--redraw",
            help="Draw every sheet's page in this version's design, as the library page's Redraw does.",
        ),
        not_now: bool = typer.Option(
            False, "--not-now",
            help="Answer the library page's question Not now: the sheets keep their design, and it isn't asked "
                 "again for this one. Renders nothing.",
        ),
        progress_lines: bool = typer.Option(
            False, "--progress",
            help="With --redraw: report how far it has got as JSON lines, for caracole serve.",
        ),
    ) -> None:
        """Write sheet.cho and sheet.pdf, in the song's own version as overrides.toml says (\\[version], else
        \\[transpose]), for every sheet (or one song's, with --song); then the files of every songbook that
        needs them (caracole songbook).

        With --song and --version, only that song's export in that version: another key, capo, mode, chosen
        shapes or swaps, written to a PDF beside the sheet's own. A later render remakes it when the sheet
        or the style changes; caracole remove deletes it. With --mine too, that version becomes the song's
        own in overrides.toml, kept as the key it plays in, its mode and its capo, so that a sheet in another key
        in its place plays there too (or it leaves it, when it is where the song plays without one), and the song
        is rendered in it.

        With --redraw, every sheet's page in this version's design, after a newer caracole asked (the library
        page's question); with --not-now, that question answered Not now, and nothing rendered.

        Exits 1 when a sheet or a songbook could not be rendered, or songbooks.toml can't be read; a
        warning says which and why. With --song, only when that song's sheets could not be.
        """
        from caracole import progress
        from caracole.render import render_all, rendering
        from caracole.songbook import render_songbooks

        if (redraw or not_now) and (redraw and not_now or song or version is not None or force):
            _common.fail("--redraw and --not-now go alone: they answer the question of the whole library.", code=2)
        if progress_lines and not redraw:
            _common.fail("--progress goes with --redraw alone (caracole serve's Redraw).", code=2)
        stage = _redraw_stage(progress_lines)
        if not_now:
            _not_now(load_cfg(ctx))
            return
        if version is not None and not song:
            _common.fail("--version needs --song: the version is one song's.", code=2)
        if mine and version is None:
            _common.fail("--mine needs --version: the version to make the song's own.", code=2)
        cfg = load_cfg(ctx)
        overrides = load_ovr(cfg)
        if version is not None and not mine:
            _export(cfg, overrides, song, version)
            return
        paged: set[int] = set()  # a Redraw's songs, those the question counted: one with no sheet is none of them
        drawn = 0
        with exclusive(cfg, "render", interactive=bool(song) or redraw), closing(open_db(cfg)) as conn:
            if redraw:
                from caracole import pages_design

                pages_design.accept(conn)
                paged = pages_design.sheets(conn)
            if mine:
                _make_mine(conn, cfg, overrides, song, version)
                overrides = load_ovr(cfg)
            song_ids = {song_named(conn, song, overrides).id} if song else None
            # A waiting lookup goes between two songs: --force renders every PDF, minutes of work.
            handed = _common.handoffs()
            with progress.Ticker() if song else progress.ticker() as ticker:
                on_song = rendering(ticker)

                def counted(n: int, total: int, one) -> None:
                    nonlocal drawn
                    on_song(n, total, one)
                    if one.id in paged:
                        drawn += 1
                        stage("running", f"Redrawing sheets · {drawn:,} of {len(paged):,}", done=drawn, total=len(paged))

                stats = render_all(conn, cfg, overrides, force=force, between=lambda: _common.hand_over(cfg, conn),
                                   waiting=lambda: _common.hand_over_due(cfg), song_ids=song_ids, on_song=counted)
            overrides = _common.overrides_since(cfg, overrides, handed)  # what such a lookup changed
            # After the sheets, which they hold; --force --song forces that song's PDFs alone.
            books = render_songbooks(conn, cfg, overrides, force=force and not song)
            write_pages(conn, cfg, overrides, utcnow())
        typer.echo(f"{stats.rendered} rendered, {stats.skipped} up to date, {stats.failed} failed")
        if redraw:
            typer.echo(REDRAWN)
        if books.error:
            typer.echo(f"Songbooks: songbooks.toml can't be read: {books.error}")
        elif books.rendered or books.skipped or books.failed:
            typer.echo(f"Songbooks: {songbooks_line(books)}")
        if stats.failed or (not song and (books.failed or books.error)):
            stage("failed", f"Sheets not redrawn: {stats.failed:,} failed" if stats.failed else
                  "Songbooks: songbooks.toml can't be read" if books.error else "Songbooks: some not rendered")
            raise typer.Exit(1)
        stage("done", f"Sheets redrawn · {drawn:,} song" + ("" if drawn == 1 else "s"))


REDRAWN = "Sheets drawn in this version's design."


def _redraw_stage(on: bool):
    """A Redraw's one stage, ``redraw``, as get.py's JSON lines when caracole serve asked for them (``--progress``):
    its running detail how far it has got, in the phone's words (PhoneKinds.REDRAW), and as numbers, ``done`` of
    ``total`` (the library page's "120 / 312 sheets redrawn", jobs_routes.view), then done or failed."""
    def stage(state: str, detail: str = "", **counted: int) -> None:
        if on:
            from caracole.get import progress_line

            typer.echo(progress_line({"stage": "redraw", "state": state, "detail": detail} | counted))

    stage("running")
    return stage
NOT_NOW = "Not now: the sheets keep their design until you redraw them (caracole render --redraw)."


def _not_now(cfg) -> None:
    """``--not-now``: the question of this design answered Not now (pages_design.py), under caracole's lock as asked
    for now (caracole serve queues it, from the library page's Not now)."""
    from caracole import pages_design

    with exclusive(cfg, "render", interactive=True), closing(open_db(cfg)) as conn:
        pages_design.decline(conn)
    typer.echo(NOT_NOW)


def _make_mine(conn, cfg, overrides, song_name: str, query: str) -> None:
    """``--mine``: the version ``query`` holds becomes the song's own in overrides.toml, under caracole's lock,
    kept by the key it plays in on the song's sheet (``render.ExportSheet.entry``); one that plays that sheet
    where the song plays without one (its ``[transpose]``, else as written) takes the song's ``[version]`` out
    instead, so the song follows its sheet again (``ExportSheet.kept``)."""
    from caracole.overrides import OverridesError, add_version
    from caracole.render import RenderError, export_sheet, export_version

    song = song_named(conn, song_name, overrides)
    try:
        sheet = export_sheet(conn, cfg, song)
        v = export_version(query, sheet.own(overrides))
        label = sheet.label(v)
        entry = sheet.kept(v, overrides)
    except RenderError as e:
        _common.fail(f"no version of {song.display}: {e}")
    try:
        add_version(cfg.overrides_file, song.display, entry)
    except OverridesError as e:
        _common.fail(f"overrides: {e}", 2)
    typer.echo(f"Your version of {song.display}: {label}")


def _export(cfg, overrides, song_name: str, query: str) -> None:
    """``--version``: the one export, then the pages, which list it."""
    from caracole.render import RenderError, export_sheet, export_traditional, export_version, render_version

    with exclusive(cfg, "render", interactive=True), closing(open_db(cfg)) as conn:
        song = song_named(conn, song_name, overrides)
        try:
            v = export_version(query, export_sheet(conn, cfg, song).own(overrides))
            path = render_version(conn, cfg, overrides, song, v, traditional=export_traditional(query))
        except (RenderError, OSError) as e:
            _common.fail(f"no export for {song.display}: {e}")
        write_pages(conn, cfg, overrides, utcnow())
    typer.echo(f"Exported {path}")
