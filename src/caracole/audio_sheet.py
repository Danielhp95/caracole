"""A song's auto sheet from an audio file you give it, now: ``caracole audio FILE`` (a file on disk, copied) and
``caracole audio --upload ID`` (a file caracole serve staged, moved), which caracole serve's "+" runs; or from the
recording it has already (``--linked``); or the file kept as its recording, with no sheet made (``--only-keep``).

It is youtube_sheet.py's sheet with its download swapped for "keep this file" (``_AudioSheet``, a ``_Sheet``), in one
process, under caracole's lock as asked for now, its stages reported as a lookup reports its own (staged.py):

- ``song``: the song, found in the library or added to wanted.txt as ``caracole add`` adds it, with the file's album
  and length on a new line (so LRCLIB is asked with the file's length), then synced; refused when it is ignored. A
  purchase linked, or YouTube's audio, is no refusal: a file you give a song is its audio whatever it had, the owner's
  decision of 2026-11-25; nor, since 2026-12-04, a human sheet: the auto sheet is made beside it, the human sheet
  staying the song's sheet. No ``[youtube]`` is read or written.
- ``audio``: the file kept as the song's audio in caracole's own folder (audio_store.py ``keep``: an upload moved, a
  file of your own copied, each read as an upload is), "kept as its audio: MP3, 3:18", saying which audio it replaces
  as the song's source (the bought audio, whose file stays in Music/; YouTube's, whose file the next youtube ``tidy``
  lets go of; the file given before, deleted); "has this file's audio already" for the same file again. A file
  caracole doesn't read, or an upload gone, fails it, and the command exits 1. An upload this job moved into place
  before leaves its marker (audio_store.py ``marked``), so the same job again (Try again after this stage, or a run cut
  off) goes on: "has this file's audio already" while the song's audio is the file the marker names, the keep
  finished (``adopt``) when it was cut off after the move; an upload gone with no marker (lost before its keep), or
  whose file is no longer the song's (a later file kept since), is refused "That upload is gone…".
- ``lyrics``, ``vocals``, ``words``, ``chords``, ``pdf`` and ``pages``: the YouTube sheet's. The lyrics sites first,
  the words heard from the file only once every one missed, where this caracole can transcribe and ``[autochords]
  transcribe`` is on; a failure to hear ends its stage alone, never the sheet. Before vocals, words and chords a waiting
  lookup goes first, then the song is checked still this job's (``_still_ours``: not ignored), else the sheet ends
  there, a refusal.

- **From the recording the song has** (``AudioRequest.linked``): a purchase, a file given before or a video's sound,
  whichever ``audio_path`` names: nothing is kept or changed, the audio stage saying which it is ("the recording it
  has: …"). A song that has none, or isn't in the library, is refused, and nothing written.
- **Only kept** (``AudioRequest.only_keep``, ``KEEP_STAGES``): the stages song, audio and pages alone, so that the
  sheet the song has can play it (web/recording.py). No model and no site is asked, so a caracole that makes no chords
  does it as any other; the nightly auto-chords go on by their own rules.

``names_of`` is what a file names its song: the routes' guess and the command's.
"""

from __future__ import annotations

import sqlite3
import subprocess
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from caracole.config import Config
from caracole.get import Progress
from caracole.staged import _Stop
from caracole.youtube_sheet import SheetResult, _Sheet

STAGES = (
    ("song", "Find the song"),
    ("audio", "Your audio file"),
    ("lyrics", "Lyrics"),
    ("vocals", "Where the singing is"),
    ("words", "Transcribing the lyrics"),
    ("chords", "Chords from the audio"),
    ("pdf", "PDF"),
    ("pages", "The library page"),
)
KEEP_STAGES = tuple(stage for stage in STAGES if stage[0] in ("song", "audio", "pages"))  # of a file only kept
SAME_FILE = "has this file's audio already"
KEPT_AS = "kept as its audio: {format}, {length}"  # the audio stage's end, the file's format and length (m:ss)
REPLACES = "; it replaces {replaced} as the song's source"  # after it, the audio the song had
GIVEN_BEFORE = "the file given before"  # what it replaces: a file given before
YOUTUBES = "YouTube's audio"  # and a video's sound
THE_ONE_IT_HAS = "the recording it has: {name}"  # its end for the recording the song has already
NO_RECORDING = "{display} has no recording"  # the song stage's refusal of a song that has none to make a sheet of
CANT_KEEP = "can't keep {what}: {why}"  # its failure of the disk's
THE_UPLOAD = "the upload"  # ``{what}`` of an upload


@dataclass(frozen=True)
class AudioRequest:
    """A song by name, and the audio file to make its sheet of: ``file``, a file on disk (copied), or ``upload``, the
    id of one caracole serve staged (moved); its ``album`` and its length in seconds (``duration``), for a new song's
    wanted.txt line; ``name``, the one ``file`` was given under, where it is the sound taken out of a video. Or
    ``linked``: no file, the recording the song has. ``only_keep``: the file kept as its recording, no sheet made."""

    artist: str
    title: str
    file: Path | None = None
    upload: str | None = None
    album: str | None = None
    duration: float | None = None
    name: str | None = None
    linked: bool = False
    only_keep: bool = False

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}"


def names_of(conn: sqlite3.Connection | None, name: str, tags: Mapping[str, str | None]) -> tuple[str | None, str]:
    """The artist and the title an audio file names: its artist and title tags, the title cleaned as a video's is
    (song_names.py ``clean``); else its own name, less its extension and its track number (music.py's), read as the
    pages read a query (``read_names``); else that name as the title alone, its artist None. ``name`` is the file's
    name (an upload's, the name it was sent under), ``tags`` its artist, title and album as audio_store.py reads
    them."""
    from caracole.music import _TRACK_PREFIX
    from caracole.song_names import clean, read_names

    artist, title = (tags.get("artist") or "").strip(), (tags.get("title") or "").strip()
    if artist and title:
        return artist, clean(title) or title
    stem = Path(name).stem
    stem = _TRACK_PREFIX.sub("", stem).strip() or stem
    return read_names(conn, stem) or (None, clean(stem) or stem)


class _AudioSheet(_Sheet):
    STAGES = STAGES

    def _still_ours(self, song: Any) -> None:
        """Not ignored: audio of its own is no refusal, as the file given replaces it, nor a human sheet, beside which
        the auto sheet is made."""
        self._unignored(song)

    def find_song(self) -> str:
        req = self.request
        if req.linked and self._recording_of_it() is None:  # refused before wanted.txt is touched
            raise _Stop(NO_RECORDING.format(display=req.display))
        duration_ms = round(req.duration * 1000) if req.duration and req.duration >= 1 else None
        song, said = self._the_song(album=req.album, duration_ms=duration_ms)
        self._still_ours(song)
        self.song = song
        self.result.song_id, self.result.display = song.id, song.display
        self.progress.song(song.id, song.display)
        return said

    def _recording_of_it(self) -> Path | None:
        """The recording the request's song has, its file there; None for a song with none, or not in the library."""
        from caracole.normalize import identity_key
        from caracole.songs import find_song

        song = find_song(self.conn, identity_key(self.request.artist, self.request.title))
        path = Path(song.audio_path) if song is not None and song.audio_path else None
        return path if path is not None and path.is_file() else None

    def audio(self) -> tuple[str, str]:
        """The file kept as the song's audio, and which audio it replaces as its source; or the recording it has."""
        from caracole import audio_store
        from caracole.wanted import format_duration
        from caracole.youtube_fetch import youtube_audio

        self._song_again()  # still in the library: the file is linked to it
        song, req = self.song, self.request
        if req.linked:
            return "done", THE_ONE_IT_HAS.format(name=audio_store.recording_name(self.conn, song))
        before = audio_store.uploaded(self.cfg, song)
        if before is not None:
            replaced = GIVEN_BEFORE
        elif song.audio_path and youtube_audio(self.conn, song) is not None:
            replaced = YOUTUBES
        elif song.audio_path:
            replaced = "the bought audio (its file in Music/ stays)"
        else:
            replaced = None
        move = req.upload is not None
        # Moved into place by this job before (Try again after its Audio stage, or a run cut off): its marker says so.
        mark = audio_store.marked(self.cfg, req.upload) if move and audio_store.gone(self.cfg, req.upload) else None
        if mark is not None and mark.done and before == mark.path:
            return "done", SAME_FILE  # this upload is the song's audio
        try:
            if mark is not None and not mark.done:  # cut off after the move, before the song's row: finished
                kept = audio_store.adopt(self.cfg, self.conn, song, req.upload)
            else:  # an upload gone with no marker, or whose file is no longer the song's: "That upload is gone…"
                source = audio_store.staged(self.cfg, req.upload).path if move else req.file
                kept = audio_store.keep(self.cfg, self.conn, song, source, move=move, name=req.name)
            found = audio_store.examine(kept)
        except audio_store.AudioError as e:  # in its words, as a stage's: "not an audio file caracole reads (…)"
            said = str(e).rstrip(".")
            return self._fail(said[:1].lower() + said[1:])
        except OSError as e:  # the disk's, reading the file or writing its copy
            return self._fail(CANT_KEEP.format(what=req.file or THE_UPLOAD, why=e.strerror or e))
        self._song_again()  # its audio the kept file's now, for the stages after
        if kept == before:
            return "done", SAME_FILE
        said = KEPT_AS.format(format=found.format, length=format_duration(round(found.duration * 1000)))
        return "done", said + (REPLACES.format(replaced=replaced) if replaced else "")

    def run(self) -> SheetResult:
        self._run(f"audio {self.request.display}")
        return self.result


class _KeptAudio(_AudioSheet):
    """The file kept as the song's recording, and nothing made of it."""

    STAGES = KEEP_STAGES


def make_audio_sheet(cfg: Config, request: AudioRequest, progress: Progress | None = None, *,
                     runner: Callable = subprocess.run, recognizer: Any = None, beats_fn: Any = None,
                     separator: Any = None, transcriber: Any = None, hears: bool | None = None,
                     now: datetime | None = None, clock: Callable[[], float] = time.monotonic) -> SheetResult:
    """Make one song's auto sheet from an audio file now, stage by stage (see the module docstring), reporting to
    ``progress``; the models, ``hears``, ``now`` and ``clock`` as ``youtube_sheet.make_sheet`` takes them. The caller
    checks first that this caracole can make chords of audio (``youtube_fetch.autochords_problem``), but for a file
    only kept."""
    job = _KeptAudio if request.only_keep else _AudioSheet
    return job(cfg, request, progress or Progress(), runner=runner, recognizer=recognizer, beats_fn=beats_fn,
               separator=separator, transcriber=transcriber, hears=hears, now=now, clock=clock).run()
