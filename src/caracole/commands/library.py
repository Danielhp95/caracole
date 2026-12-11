"""Library commands: ``caracole todo``, ``caracole review`` and ``caracole scan``.

Each rewrites _todo.md and index.html for what it changed (``review`` only when
an answer changed something), holding caracole's lock while it writes; ``review``
takes it only after the questions, never while it waits for you. ``review
--song S --pick N`` (or ``--none``, or ``--drop``) answers for one song with no question, so
it holds the lock from reading the song to rewriting the pages: it is what
caracole serve's picker runs. An
overrides.toml that can't be read still gets the to-do page rewritten, leading
with why, and the command exits 2, as the nightly run does. The pages are built
by modules that import the matcher and the index, so those are imported inside
the commands: every command module is imported on every start.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Collection
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import typer

from caracole import logs
from caracole.commands._common import (
    exclusive,
    fail,
    load_cfg,
    load_ovr,
    open_db,
    utcnow,
    write_pages,
)
from caracole.overrides import Overrides, OverridesError, load_overrides

if TYPE_CHECKING:
    from caracole.config import Config
    from caracole.music import ScanStats
    from caracole.review import ReviewStats
    from caracole.songs import Song


def _overrides_for_pages(conn: sqlite3.Connection, cfg: Config, now: datetime) -> Overrides:
    """overrides.toml, to build the pages with.

    One that can't be read still gets the to-do page rewritten, leading with why, and then exits 2.
    index.html is left as it was: built without your overrides it would lose your transpositions and
    ignored songs.
    """
    from caracole.todo import build_todo, write_todo

    try:
        return load_overrides(cfg.overrides_file)
    except OverridesError as e:
        try:
            path = write_todo(cfg.library_dir, build_todo(conn, cfg, Overrides(), now, overrides_error=str(e)))
            typer.echo(f"Wrote {path}, which leads with this error; index.html was left as it was")
        except OSError as w:
            logs.say(logging.ERROR, f"can't write {cfg.library_dir / '_todo.md'}: {w.strerror or w}")
        fail(f"overrides: {e}", 2)


def _rewrite_pages(conn: sqlite3.Connection, cfg: Config, what: str, *,
                   rematch: bool | Collection[int] = False) -> tuple[Path, Path]:
    """Rewrite _todo.md and index.html, holding caracole's lock as ``what``, after matching again
    every song with ``rematch=True``, or the songs whose ids ``rematch`` holds; a library caracole
    can't write exits 1."""
    with exclusive(cfg, what):
        now = utcnow()
        overrides = _overrides_for_pages(conn, cfg, now)
        if rematch:
            from caracole.match import match_all

            match_all(conn, overrides, cfg.match, song_ids=None if rematch is True else rematch)
        return write_pages(conn, cfg, overrides, now)


def _counts(stats: ReviewStats) -> str:
    return (f"accepted {stats.accepted}, pinned {stats.pinned}, ignored {stats.ignored}, "
            f"rejected {stats.rejected}, dropped {stats.dropped}, skipped {stats.skipped}")


def _song_named(conn: sqlite3.Connection, display: str) -> Song:
    """The song ``--song`` names; a name that isn't "Artist - Title" exits 2, one not in the library 1."""
    from caracole.overrides import override_key
    from caracole.songs import find_song

    try:
        key = override_key(display)
    except OverridesError as e:
        fail(f"--song: {e}", 2)
    found = find_song(conn, key)
    if found is None:
        fail(f'No song "{display}" in the library.')
    return found


def _seen_candidate(text: str) -> dict[str, str]:
    """A ``--seen`` UG song, as a candidate; one that isn't ARTIST/SONG exits 2."""
    artist_key, sep, song_key = text.strip().partition("/")
    if not sep or not artist_key or not song_key or "/" in song_key:
        fail(f"--seen: {text!r} isn't a UG song: write it as ARTIST/SONG, as caracole review lists it", 2)
    return {"artist_key": artist_key, "song_key": song_key}


def _answer(cfg: Config, display: str, pick: str | None, seen: list[dict[str, str]], *,
            drop: bool = False) -> None:
    """One song's answer, as ``caracole review`` takes it, with no question: ``pick`` (a number or
    ARTIST/SONG), none of the candidates (those ``seen``, else every one it lists), or, with ``drop``,
    Drop the review (``[no_review]``), which needs no candidate.

    A song not found has no review, but ``pick`` may be one of what ``caracole search`` finds for
    it (``review.search_candidates``): that writes ``[match]`` alone. It holds caracole's lock from
    reading the song to rewriting the pages, as nothing waits for you here: what caracole serve's
    picker runs (web/review_routes.py). It matches again only the songs the answer can change: the song, whose
    ``[match]``, ``[reject]`` or ``[no_review]`` it is, and, when it writes an ``[alias]``, every song with that artist
    among its artists (aliases apply by each artist's ``slug_key``, as ``overrides.add_alias`` keys them).
    """
    from caracole.normalize import slug_key
    from caracole.review import (
        ReviewStats,
        accept,
        candidates_of,
        ref,
        reject,
        search_candidates,
        writes_alias,
    )
    from caracole.review import drop as drop_review  # ``drop`` names the flag here
    from caracole.songs import get_song, list_songs

    with exclusive(cfg, "review", interactive=True):  # an answer given now
        overrides = load_ovr(cfg)
        conn = open_db(cfg)
        song = _song_named(conn, display)
        searched = pick is not None and _searched(song, overrides)
        if song.status == "ignored" or song.key in overrides.ignore or not (song.review or searched):
            fail(f'"{song.display}" doesn\'t need review, so nothing was written.')
        if searched:
            cands = search_candidates(conn, song, rejected=overrides.reject.get(song.key, frozenset()))
        else:
            cands = candidates_of(song)
        # It lists them numbered as --pick takes them, which caracole search doesn't: it numbers the
        # songs rejected for the song too.
        again = f'caracole review --song "{song.display}"'
        stats = ReviewStats()
        changed = {song.id}
        try:
            if drop:
                drop_review(conn, cfg, song)
                stats.dropped += 1
                typer.echo(f"{song.display}: under [no_review], its review dropped")
            elif pick is not None:
                chosen = _picked(cands, pick.strip())
                if chosen is None:
                    fail(f'"{song.display}" has no candidate {pick.strip()} now: {again} lists them.')
                accept(conn, cfg, song, chosen)
                stats.accepted += 1
                alias = (f', and [alias] "{song.artist}" = "{chosen["artist_key"]}"'
                         if writes_alias(song, chosen) else "")
                if alias:
                    artist = slug_key(song.artist)
                    changed |= {s.id for s in list_songs(conn)
                                if any(slug_key(a) == artist for a in s.artists or [s.artist])}
                typer.echo(f'{song.display}: "{ref(chosen)}" under [match]{alias}')
            else:
                rejected = seen or cands
                if not rejected:
                    fail(f'"{song.display}" has no candidates to reject: {again} offers the rest.')
                reject(conn, cfg, song, rejected)
                stats.rejected += 1
                typer.echo(f"{song.display}: {', '.join(ref(c) for c in rejected)} under [reject]")
        except OverridesError as e:  # the file broke since it was read
            fail(f"overrides: {e}", 2)
        path, page = _rewrite_pages(conn, cfg, "review", rematch=changed)
        typer.echo(_counts(stats))
        typer.echo(f"Wrote {path} and {page}")
        typer.echo(_now(get_song(conn, song.id)))


def _searched(song: Song, overrides: Overrides) -> bool:
    """Whether ``--pick`` takes one of the song's search hits: a song not found, and not ignored."""
    return (not song.review and song.match_decision == "not_found" and song.status != "ignored"
            and song.key not in overrides.ignore)


def _list_hits(conn: sqlite3.Connection, song: Song, overrides: Overrides) -> None:
    """``caracole review --song`` of a song not found: what ``caracole search`` finds for it, numbered
    as ``--pick`` takes them (``review.search_candidates``), without the songs rejected for it, which
    ``caracole search`` lists and numbers too. It writes nothing, so it takes no lock."""
    from caracole.normalize import clean_title
    from caracole.review import candidate_page, ref, search_candidates

    hits = search_candidates(conn, song, rejected=overrides.reject.get(song.key, frozenset()))
    if not hits:
        typer.echo(f"{song.display}: not found, and caracole search finds nothing close to it in the offline "
                   "Ultimate Guitar index. caracole goes on looking for it, on its artist's UG page too.")
        return
    search = f'caracole search "{song.artist} {clean_title(song.title)}"'
    typer.echo(f"{song.display}: not found under this name. What {search} finds for it, without the songs "
               "you rejected for it:")
    for n, c in enumerate(hits, start=1):
        page = candidate_page(conn, c["artist_key"], c["song_key"])
        url = f"  {page}" if page else ""
        typer.echo(f"  {n}) {float(c.get('score') or 0):.0f}  {ref(c)}{url}")
    typer.echo(f'Pick one with caracole review --song "{song.display}" --pick N, or ARTIST/SONG: that writes '
               "[match] alone, no [alias].")


def _picked(cands: list[dict], pick: str) -> dict | None:
    """The candidate ``--pick`` names: its number in the list, or its ARTIST/SONG."""
    from caracole.review import ref

    if pick.isdigit():
        n = int(pick)
        return cands[n - 1] if 1 <= n <= len(cands) else None
    return next((c for c in cands if ref(c) == pick), None)


def _now(song: Song) -> str:
    """Where the song stands after the rematch."""
    if song.match_decision in ("accept", "pinned") and song.match_artist_key and song.match_song_key:
        return (f"Now matched to {song.match_artist_key}/{song.match_song_key}: "
                f'caracole fetch --song "{song.display}" fetches it now, or the nightly run does.')
    if song.match_decision == "review":
        return f'Still in review, with other candidates: caracole review --song "{song.display}" lists them.'
    if song.match_decision == "not_found":
        return "Not found now: caracole goes on looking for it, on its artist's UG page too."
    return f"Now {song.match_decision or 'not matched yet'}."


def _music_line(cfg: Config, music: ScanStats) -> str:
    if not music.seen:  # scan_music unlinks nothing then: a disk that isn't mounted tonight, say
        why = "has no audio files" if cfg.music_dir.is_dir() else "is missing"
        return f"Music: {cfg.music_dir} {why}, so nothing was unlinked"
    files = "file" if music.seen == 1 else "files"
    return f"Music: {music.seen} {files}, {music.matched} linked, {len(music.unmatched)} unmatched"


def register(app: typer.Typer) -> None:
    @app.command("todo")
    def todo_cmd(ctx: typer.Context) -> None:
        """Rewrite Library/_todo.md and Library/index.html from the database."""
        cfg = load_cfg(ctx)
        path, page = _rewrite_pages(open_db(cfg), cfg, "todo")
        typer.echo(f"Wrote {path} and {page}")

    @app.command("review")
    def review_cmd(
        ctx: typer.Context,
        song: str | None = typer.Option(
            None, "--song", metavar='"ARTIST - TITLE"',
            help="Only this song: ask about it alone (a song not found: list the search hits --pick takes), "
                 "or answer for it with --pick, --none or --drop.",
        ),
        pick: str | None = typer.Option(
            None, "--pick", metavar="N|ARTIST/SONG",
            help="With --song: this candidate is the song, by its number or as ARTIST/SONG. Writes \\[match], "
                 "and \\[alias] as answering its number does.",
        ),
        none: bool = typer.Option(
            False, "--none", help="With --song: none of its candidates is the song. Writes them under \\[reject].",
        ),
        drop: bool = typer.Option(
            False, "--drop", help="With --song: no candidate is the song, and caracole stops asking. Writes it "
                                  "under \\[no_review].",
        ),
        seen: list[str] = typer.Option(
            [], "--seen", metavar="ARTIST/SONG",
            help="With --none: a candidate you were shown; only those are rejected. Repeat for each.",
        ),
    ) -> None:
        """Settle uncertain matches; each answer is written to overrides.toml."""
        from caracole.review import ReviewIO, review_songs

        if (pick is not None or none or drop) and song is None:
            fail("--pick, --none and --drop answer for one song: name it with --song", 2)
        if drop and (pick is not None or none):
            fail("--drop answers alone: not with --pick or --none", 2)
        if pick is not None and none:
            fail("--pick or --none, not both", 2)
        if seen and not none:
            fail("--seen goes with --none", 2)
        shown = [_seen_candidate(text) for text in seen]
        cfg = load_cfg(ctx)
        if song is not None and (pick is not None or none or drop):
            _answer(cfg, song, pick, shown, drop=drop)
            return
        overrides = load_ovr(cfg)  # a broken file stops here, before a question whose answer it couldn't keep
        conn = open_db(cfg)
        only = None
        if song is not None:
            one = _song_named(conn, song)
            if _searched(one, overrides):  # nothing to ask: what --pick takes for it
                _list_hits(conn, one, overrides)
                return
            only = {one.id}
        written: list[Path] = []

        def read(prompt: str) -> str:  # the prompts end in ": "; Enter answers ""
            return typer.prompt(prompt, default="", show_default=False, prompt_suffix="")

        def settle() -> None:  # after the questions, when an answer changed something
            written.extend(_rewrite_pages(conn, cfg, "review", rematch=True))

        try:
            stats = review_songs(conn, cfg, ReviewIO(read=read, write=typer.echo), rematch=settle, only=only)
        except OverridesError as e:  # the file broke while review waited for an answer
            fail(f"overrides: {e}", 2)
        typer.echo(_counts(stats))
        if written:
            typer.echo(f"Wrote {written[0]} and {written[1]}")

    @app.command("scan")
    def scan_cmd(ctx: typer.Context) -> None:
        """Link purchased audio in Music/ to songs, and file Guitar Pro downloads from _inbox/."""
        from caracole.audio_store import folder
        from caracole.inbox import file_inbox
        from caracole.music import scan_music

        cfg = load_cfg(ctx)
        conn = open_db(cfg)
        with exclusive(cfg, "scan"):
            music = scan_music(conn, cfg.music_dir, uploads=folder(cfg))
            inbox = file_inbox(conn, cfg.library_dir)
            typer.echo(_music_line(cfg, music))
            refused = len(inbox.refused)  # links, never read: the to-do page names them
            links = f", {refused} symbolic link{'s' if refused != 1 else ''} refused" if refused else ""
            unread = f", {len(inbox.unreadable)} unreadable" if inbox.unreadable else ""
            unread += f", {len(inbox.stuck)} not taken out of _inbox" if inbox.stuck else ""
            typer.echo(f"Inbox: {len(inbox.filed)} filed, {len(inbox.duplicates)} duplicates, "
                       f"{len(inbox.unmatched)} left{links}{unread}")
            for path, why in inbox.failed:
                typer.echo(f"  {path.name}: {why}")
            path, page = _rewrite_pages(conn, cfg, "scan")
        typer.echo(f"Wrote {path} and {page}")
