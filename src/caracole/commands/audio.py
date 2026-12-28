"""``caracole audio``: a song's recording, and its auto sheet made from it, now.

``caracole audio FILE`` copies the file into caracole's own folder (``state_dir/audio/``, audio_store.py) as the song's
audio, whatever it had (a purchase, whose file stays in Music/, or YouTube's), and makes its auto sheet from it
(audio_sheet.py): its lyrics from the lyrics sites, else its words heard from the file where this caracole can
transcribe and ``[autochords] transcribe`` is on, the chords from the file, its PDF and viewer, then the pages.
Of a video file, its sound is taken out first (video.py, which needs ffmpeg), and is that audio file; the video is
never kept. ``caracole audio --upload ID`` takes a file caracole serve staged there instead, moved into place (the
library page's "+"). The song is ``--song "ARTIST - TITLE"``, else what the file names (``audio_sheet.names_of``: its
tags, else its own name), said as it is read; a song new to the library goes into wanted.txt with the file's album and length.
``--progress`` adds a JSON line per stage, which caracole serve reads, as ``caracole get --progress`` does; without
it, what a long stage is doing goes on progress.py's ticker.

It takes caracole's lock as asked for now, and hands it to a waiting lookup before each of the vocals, the words and
the chords. It exits 0 once the sheet is made, words or none, and for a site's wait (a block, a cooldown, a spent
budget, a site's error); 1 for a song it won't make a sheet of (ignored, or with a human sheet), a file caracole
doesn't read, audio auto-chords can't read, and, saying so before it reads anything, a caracole that makes no chords
(``youtube_fetch.autochords_problem``: no auto-chords, or its model files missing; neither YouTube nor yt-dlp is
needed); 2 for a file that names no artist with no ``--song``, as for any usage error.

The recording alone, for the song's sheet to play (web/recording.py):

- ``--only-keep``: the file kept as the song's audio, no sheet made of it; any caracole does it, chords or none;
- ``--linked``: the auto sheet from the audio the song has already (a purchase, a file given, a video's sound), 1 for
  a song with none;
- ``--remove``: the song's audio let go of (``_remove``): a file you gave deleted, after which a purchase in Music/ is
  the song's again; a video's sound as ``caracole youtube --none`` lets go of it, so that no night takes it again; a
  purchase refused (1), as caracole never touches Music/. The sheet made from it stays.

Every command module is imported on every start, so the job, the tag reader and the models are imported inside the
command.
"""

from __future__ import annotations

from contextlib import ExitStack, closing
from pathlib import Path
from typing import TYPE_CHECKING

import typer

from caracole.commands._common import exclusive, fail, load_cfg, load_ovr, open_db, song_named, staged_end, utcnow

if TYPE_CHECKING:
    from caracole.audio_sheet import AudioRequest
    from caracole.config import Config

NOT_BUILT = "use the flake's packages.autochords"
NO_CHORDS = "caracole makes no sheet from an audio file here: {problem}"  # refused before anything is read
REFUSED = "No sheet made"  # the last line's start for a job that didn't make its sheet
NOT_KEPT = "Not kept"  # and for one that was only to keep the file
# --remove's last line: what went, and what the song's audio is then
REMOVED = "Removed {display}'s recording: {name}."
BOUGHT_AGAIN = " It is the one you bought again: {file}."
NONE_FROM_YOUTUBE = ' caracole takes none from YouTube for it by itself ("none" under [youtube]).'


def register(app: typer.Typer) -> None:
    @app.command("audio")
    def audio_cmd(
        ctx: typer.Context,
        file: Path | None = typer.Argument(
            None, metavar="FILE", exists=True, dir_okay=False,
            help="The audio file (MP3, M4A, FLAC, WAV, Ogg or AIFF), copied into caracole's own folder; or a video "
                 "(MP4, MOV, MKV, WebM), of which its sound alone is.",
        ),
        song: str | None = typer.Option(
            None, "--song", metavar='"ARTIST - TITLE"',
            help="The song; without it, the one the file's tags name, else its name.",
        ),
        upload: str | None = typer.Option(
            None, "--upload", metavar="ID", help="An upload caracole serve staged, in place of FILE: moved into place.",
        ),
        only_keep: bool = typer.Option(
            False, "--only-keep", help="Keep the file as the song's recording, to play on its sheet, and make no sheet.",
        ),
        linked: bool = typer.Option(
            False, "--linked", help="No file: make the sheet from the recording the song has. Needs --song.",
        ),
        remove: bool = typer.Option(
            False, "--remove", help="No file: let go of the song's recording. Needs --song. A track you bought stays.",
        ),
        progress: bool = typer.Option(False, "--progress", help="A JSON line per stage too, for caracole serve."),
    ) -> None:
        """Give a song a recording: an audio file of yours, kept to be played on its sheet, and its auto sheet made from
        it, the lyrics from the lyrics sites, else heard from the file."""
        if [file is not None, upload is not None, linked, remove].count(True) != 1:
            raise typer.BadParameter("give an audio FILE, --upload ID, --linked or --remove, one of them",
                                     param_hint="FILE/--upload/--linked/--remove")
        if (linked or remove) and song is None:
            raise typer.BadParameter("--linked and --remove need --song", param_hint="--song")
        if only_keep and (linked or remove):
            raise typer.BadParameter("--only-keep goes with a FILE or --upload", param_hint="--only-keep")
        if remove:
            _remove(load_cfg(ctx), song or "")
            return
        _audio(load_cfg(ctx), file, upload, song, progress=progress, only_keep=only_keep)


def _audio(cfg: Config, file: Path | None, upload: str | None, display: str | None, *, progress: bool,
           only_keep: bool = False) -> None:
    """``_sheet`` of the file or the upload, once this caracole is known to make chords (no matter for a file only
    kept); of a video, of its sound, taken out before caracole's lock is asked for (``audio_store.given``). With
    neither, the sheet from the recording the song has."""
    from caracole import audio_store
    from caracole.overrides import OverridesError, override_key
    from caracole.youtube_fetch import autochords_problem

    if display is not None:
        try:
            override_key(display)
        except OverridesError as e:
            fail(str(e), 2)
    problem = autochords_problem(cfg) if not only_keep else None
    if problem is not None:
        hint = f"; {NOT_BUILT}" if "built without" in problem else ""
        fail(NO_CHORDS.format(problem=problem + hint))
    if file is None and upload is None:
        from caracole.audio_sheet import AudioRequest

        artist, _, title = (display or "").partition(" - ")
        _make(cfg, AudioRequest(artist.strip(), title.strip(), linked=True), progress=progress)
        return
    if file is None:
        _sheet(cfg, None, upload, display, progress=progress, only_keep=only_keep)
        return
    with ExitStack() as held:
        try:
            sound = held.enter_context(audio_store.given(cfg, file))
        except audio_store.AudioError as e:
            fail(str(e))
        except OSError as e:
            fail(f"can't read {file}: {e.strerror or e}")
        if sound != file:
            typer.echo(f"Took the sound out of {file.name}.")
        _sheet(cfg, sound, None, display, progress=progress, name=file.name, only_keep=only_keep)


def _sheet(cfg: Config, file: Path | None, upload: str | None, display: str | None, *, progress: bool,
           name: str = "", only_keep: bool = False) -> None:
    """The song's auto sheet from the file now, given under ``name``; nothing is written when the file is no audio it
    reads. ``only_keep``: the file kept, no sheet made."""
    from caracole import audio_store
    from caracole.audio_sheet import AudioRequest

    reading: object = file if upload is None else f"the upload {upload}"  # what an OSError couldn't read
    try:
        given = _given_already(cfg, upload, display)
        if given is not None:  # Try again past the Audio stage: the upload is the song's audio now
            reading = given
            found = audio_store.examine(given)
            name, duration, tags = given.name, found.duration, found.tags
        elif upload is not None:
            up = audio_store.staged(cfg, upload)
            name, duration, tags = up.name, up.duration, up.tags
        else:  # FILE, the one of the two given
            found = audio_store.examine(file)
            duration, tags = found.duration, found.tags
    except audio_store.AudioError as e:
        fail(str(e), 2 if e.status == 400 else 1)
    except OSError as e:
        fail(f"can't read {reading}: {e.strerror or e}")
    if display is not None:
        artist, _, title = display.partition(" - ")
    else:
        artist, title = _named(cfg, name, tags)
    _make(cfg, AudioRequest(artist.strip(), title.strip(), file=file, upload=upload, album=tags.get("album"),
                            duration=duration, name=name if file is not None else None, only_keep=only_keep),
          progress=progress)


def _make(cfg: Config, request: AudioRequest, *, progress: bool) -> None:
    """What the request asks for, now (audio_sheet.py), said a stage a line, as ``caracole get`` says its own."""
    from caracole.audio_sheet import make_audio_sheet
    from caracole.commands.get import _Lines
    from caracole.logs import plural, provider_name
    from caracole.progress import ticker

    with _Lines(cfg.library_dir, show=False, json_lines=progress, ticker=None if progress else ticker()) as reporter:
        result = make_audio_sheet(cfg, request, reporter)
        sent = ", ".join(plural(n, f"{provider_name(p)} request") for p, n in result.requests.items() if n)
        staged_end(reporter, result, progress=progress, refused=NOT_KEPT if request.only_keep else REFUSED,
                   done=f"Done in {result.seconds:.1f} s" + (f": {sent}." if sent else ", asking nothing."))


def _remove(cfg: Config, display: str) -> None:
    """``--remove``: the song's recording let go of, whichever it is (the module's docstring), its pages rewritten."""
    from caracole import audio_store
    from caracole.music import scan_music
    from caracole.songs import get_song
    from caracole.todo import write_pages
    from caracole.youtube_fetch import decline, youtube_audio

    with exclusive(cfg, f"audio --remove {display}", interactive=True), closing(open_db(cfg)) as conn:
        overrides = load_ovr(cfg)
        song = song_named(conn, display, overrides)
        name = audio_store.recording_name(conn, song)
        if name is None:
            typer.echo(audio_store.NOTHING_THERE.format(display=song.display))
            return
        said = REMOVED.format(display=song.display, name=name)
        if youtube_audio(conn, song) is not None:
            overrides = decline(conn, cfg, song.display)
            said += NONE_FROM_YOUTUBE
        elif audio_store.let_go(cfg, conn, song):
            scan_music(conn, cfg.music_dir, uploads=audio_store.folder(cfg))
            bought = get_song(conn, song.id).audio_path
            said += BOUGHT_AGAIN.format(file=Path(bought).name) if bought else ""
        else:
            fail(audio_store.BOUGHT.format(display=song.display, file=name))
        write_pages(conn, cfg, overrides, utcnow())
        typer.echo(said)


def _given_already(cfg: Config, upload: str | None, display: str | None) -> Path | None:
    """The kept file a gone ``upload`` became, by its marker (``audio_store.marked``): this job's upload, moved into
    place by a run before (Try again after the Audio stage, or a run cut off), read for its names; the audio stage
    then checks it is still the song's (audio_sheet.py). None for an upload not gone, one with no marker, or no
    ``--song``."""
    from caracole import audio_store

    if upload is None or display is None or not audio_store.gone(cfg, upload):
        return None
    mark = audio_store.marked(cfg, upload)
    return mark.path if mark is not None else None


def _named(cfg: Config, name: str, tags: dict[str, str | None]) -> tuple[str, str]:
    """The song the file names, by its tags or its name, said; exit 2 for one that names no artist. A database
    caracole can't open now knows no artist, and the name is read all the same."""
    import sqlite3

    from caracole import db
    from caracole.audio_sheet import names_of

    try:
        conn: sqlite3.Connection | None = db.connect(cfg.db_path)
    except (OSError, sqlite3.Error):
        conn = None
    try:
        artist, title = names_of(conn, name, tags)
    finally:
        if conn is not None:
            conn.close()
    if artist is None:
        fail(f"Its tags and its name don't say who its artist is: name the song, --song \"ARTIST - {title}\"", 2)
    typer.echo(f"Read “{name}” as {artist} - {title}.")
    return artist, title
