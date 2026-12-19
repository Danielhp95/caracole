"""The sound of a video file you give caracole, taken out of it for the audio store (audio_store.py ``stage`` and
``given``), which keeps it as any audio file and never the video (docs/superpowers/plans/2026-12-19-video-file-sheet.md).

- **What may be a video** is read from a file's first bytes (``sniff``): Matroska or WebM, or an ``ftyp`` file (MP4, MOV,
  and an M4A, which ffprobe's tracks tell apart: one with no picture but a cover is the audio file it is).
- **Its sound** is its first audio track (``sound_of``), copied as it is where the store keeps its codec (``COPIES``),
  else as 16-bit FLAC of two channels at most (a FLAC too: copied, it would state the length it had before a cut); ``audio_store.MAX_SECONDS`` and a second of it at most, so that a film
  costs no more than a long song and is refused as too long. The same video gives the same bytes.
- **A video cut short** is refused: ffmpeg ends well on one, so the sound's length is held against the track's own, or,
  where only the whole file's is stated (a track may be shorter than the picture), against that if ffmpeg complained of
  the file; one that states neither is whole unless ffmpeg met its end early (``_cut_short``). Matroska states where a
  track ends, not how long it is: the time of its first packet is taken off.
  A track whose packets do go on to its stated end is whole though its sound is shorter: one stretched to its picture.
- **ffmpeg and ffprobe** (``Config.ffmpeg_bin``, its ffprobe beside it) run with an argument list and no shell, one
  extraction at a time, the file named by ``file:`` and its whole path, the demuxer the one its bytes say and no
  protocol but ``file``: the bytes are anyone's. Polled, so that a run is killed at its time, as caracole is interrupted,
  once the client that sent the video has gone, or as caracole serve stops (``serving``); in caracole's own process group, so that a Ctrl-C or systemd's stop
  ends it too.
- **Its folder** is ``cache_dir/video-<16 hex>/`` (``folder``: 0700, held by an flock), deleted as its work ends; one a
  killed process left, which nothing holds, goes at the next one and as caracole serve starts (``sweep``).

Imported by audio_store.py inside its functions: no page build and no start loads it.
"""

from __future__ import annotations

import fcntl
import json
import logging
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from shutil import which
from typing import Any

from caracole.audio_store import (
    AUDIO_MAX,
    GONE,
    MAX_SECONDS,
    NO_ROOM,
    NO_SOUND,
    UNREAD_VIDEO,
    AudioError,
)
from caracole.config import Config

log = logging.getLogger(__name__)

DEMUXERS = {"MP4": "mov", "Matroska": "matroska"}  # ``sniff``'s answers, and ffmpeg's demuxer of each
# A codec the store keeps as it is: the sound's extension and ffmpeg's muxer of it.
COPIES = {"aac": (".m4a", "ipod"), "alac": (".m4a", "ipod"), "mp3": (".mp3", "mp3"),
          "opus": (".ogg", "ogg"), "vorbis": (".ogg", "ogg")}
UPLOAD_TIMEOUT = 120.0  # seconds an upload's extraction may take, its request waiting
FILE_TIMEOUT = 600.0  # a file of your own's, of any size
PROBE_TIMEOUT = 30.0
SLICE = 0.25  # seconds between two looks at a run: its client gone, its time over
OVER = 4 * 1024 * 1024  # bytes past AUDIO_MAX an upload's sound is written to, so that one too big shows (``-fs``)
SHORT_S, SHORT_PART = 0.5, 0.02  # how much shorter than its track a whole sound may be: seconds, and a part of it
_ENDED = re.compile(r"ended prematurely|partial file")  # ffmpeg of a file whose bytes end before it does
_OF_THE_FILE = re.compile(r"^\[(?:in#|matroska|mov)", re.M)  # ffmpeg's complaints of what it reads, not what it writes
_FOLDER = re.compile(r"video-[0-9a-f]{16}")
_OWNER = ".owner"  # flocked while its folder is in use
_CLOCK = re.compile(r"(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")  # Matroska's DURATION tag

STOP_WAIT = 5.0  # seconds ``serving`` waits, as it stops, for the extraction running to be ended

_one = threading.Lock()  # one extraction at a time
_stopping = threading.Event()  # ``serving`` ending: no extraction goes on
_open: set[Path] = set()  # this process's folders


def sniff(head: bytes) -> str | None:
    """What a file's first bytes say it may be a video of (a key of ``DEMUXERS``), or None."""
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "Matroska"
    return "MP4" if head[4:8] == b"ftyp" else None


def programs(cfg: Config) -> tuple[str, str] | None:
    """ffmpeg and the ffprobe beside it (else PATH's), or None where either isn't there."""
    ffmpeg = which(cfg.ffmpeg_bin)
    if ffmpeg is None:
        return None
    beside = Path(ffmpeg).with_name("ffprobe")
    ffprobe = str(beside) if os.access(beside, os.X_OK) else which("ffprobe")
    return None if ffprobe is None else (ffmpeg, ffprobe)


# --- its folder -----------------------------------------------------------------------------------------------------


@contextmanager
def folder(cfg: Config) -> Iterator[Path]:
    """A folder for one video and its sound, deleted with all it holds however the work ends."""
    cfg.cache_dir.mkdir(parents=True, exist_ok=True)
    path = cfg.cache_dir / f"video-{secrets.token_hex(8)}"
    fd = -1
    _open.add(path)
    try:
        with _alone(cfg.cache_dir):
            _sweep(cfg.cache_dir)
            os.mkdir(path, 0o700)
            fd = os.open(path / _OWNER, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
        _open.discard(path)
        if fd >= 0:
            os.close(fd)


@contextmanager
def _alone(cache_dir: Path) -> Iterator[None]:
    """An flock of ``cache_dir`` itself, held while a folder is made and locked and while folders are swept: so that no
    sweep, of this process or another, meets one made and not locked yet."""
    fd = os.open(cache_dir, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def sweep(cache_dir: Path) -> list[str]:
    """Delete each video folder in ``cache_dir`` that no process holds; the names deleted."""
    try:
        with _alone(cache_dir):
            return _sweep(cache_dir)
    except OSError:
        return []


def _sweep(cache_dir: Path) -> list[str]:
    gone = []
    for entry in list(os.scandir(cache_dir)):
        try:
            if not _FOLDER.fullmatch(entry.name) or not entry.is_dir(follow_symlinks=False) or _held(Path(entry.path)):
                continue
            shutil.rmtree(entry.path)
            gone.append(entry.name)
        except OSError:
            continue
    return gone


@contextmanager
def serving(cache_dir: Path) -> Iterator[None]:
    """caracole serve's run: the folders nobody holds swept as it starts; as it stops, the extraction running ended, its
    program killed, and this process's folders deleted, as its requests' threads end with it wherever they are."""
    sweep(cache_dir)
    try:
        yield
    finally:
        _stopping.set()
        if _one.acquire(timeout=STOP_WAIT):
            _one.release()
        for path in list(_open):
            shutil.rmtree(path, ignore_errors=True)
        _stopping.clear()


def _held(path: Path) -> bool:
    try:
        fd = os.open(path / _OWNER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


# --- its sound ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Tracks:
    picture: bool  # a picture track that is no cover
    codec: str | None  # the first audio track's; None: no sound
    channels: int
    length: float | None  # that track's own length, where the file states it
    whole: float | None  # the whole file's, from where that track starts
    delay: float  # seconds that track starts after the file does
    first: float = 0.0  # when its first packet plays


def sound_of(cfg: Config, video: Path, into: Path, kind: str, *, audio: bool, upload: bool = True,
             gone: Callable[[], bool] = lambda: False) -> Path | None:
    """The sound of the file ``video`` (``sniff``'s ``kind`` of it), as an audio file in the folder ``into``. None for
    one that is the audio file its bytes say (``audio``: ``audio_store.sniff`` knows them) with no picture, or that
    ffprobe can't read: the store's to judge. AudioError (415): no sound, or none that can be read whole. ``upload``
    bounds its time and size as an upload's; ``gone`` (its client went away) ends it, as ``GONE``."""
    both = programs(cfg)
    assert both is not None, "no ffmpeg: the caller asks first"
    ffmpeg, ffprobe = both
    source = f"file:{os.path.abspath(video)}"
    left, gone = gone, lambda: _stopping.is_set() or left()
    while not _one.acquire(timeout=SLICE):
        if gone():
            raise AudioError(GONE, 404)
    try:
        tracks = _probe(ffprobe, source, kind, gone)
        if audio and (tracks is None or not tracks.picture):
            return None
        if tracks is None:
            raise AudioError(UNREAD_VIDEO, 415)
        if tracks.codec is None:
            raise AudioError(NO_SOUND, 415)
        flac = (".flac", "flac", ["-c:a", "flac", "-sample_fmt", "s16", "-ac", str(min(max(tracks.channels, 1), 2))])
        ways = [(*COPIES[tracks.codec], ["-c:a", "copy"])] if tracks.codec in COPIES else []
        until = time.monotonic() + (UPLOAD_TIMEOUT if upload else FILE_TIMEOUT)
        for ext, muxer, codec in [*ways, flac]:
            out = into / f"sound{ext}"
            args = [ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-y", "-protocol_whitelist", "file",
                    "-f", DEMUXERS[kind], "-i", source, "-map", "0:a:0", "-map_chapters", "-1", "-vn", "-sn", "-dn",
                    "-t", str(MAX_SECONDS + 1 + tracks.delay), "-avoid_negative_ts", "make_zero", *(["-fs", str(AUDIO_MAX + OVER)] if upload else []), *codec,
                    "-fflags", "+bitexact", "-flags:a", "+bitexact", "-f", muxer, f"file:{os.path.abspath(out)}"]
            code, _, said = _run(args, until - time.monotonic(), gone)
            if code == 0 and _size(out) > 0:
                # One stopped at the size's bound is too big, whatever its length: the store says so.
                if not (upload and _size(out) > AUDIO_MAX) and _cut_short(
                        tracks, _length(ffprobe, out, muxer, gone), said,
                        lambda: _last(ffprobe, source, kind, tracks, gone)):
                    log.warning("A video's sound is shorter than the video says: %s", said.strip()[-300:])
                    raise AudioError(UNREAD_VIDEO, 415)
                return out
            if "No space left on device" in said:
                raise AudioError(NO_ROOM, 507)
            log.info("ffmpeg gave no %s of a video's sound: %s", ext, said.strip()[-300:])
            out.unlink(missing_ok=True)
        raise AudioError(UNREAD_VIDEO, 415)
    finally:
        _one.release()


def _cut_short(tracks: _Tracks, got: float | None, said: str, last: Callable[[], float]) -> bool:
    """Whether a sound of ``got`` seconds is only the beginning of its track; ``said``, ffmpeg's errors. A length that
    isn't known is no damage, nor is a track whose packets go on to the end it states (``last``, when its last one
    plays) though they hold less: one stretched to its picture."""
    stated = tracks.length if tracks.length is not None else tracks.whole if _OF_THE_FILE.search(said) else None
    if got is None or stated is None:
        return _ENDED.search(said) is not None
    stated = min(stated, MAX_SECONDS + 1)
    most = max(SHORT_S, SHORT_PART * stated)
    return stated - got > most and (_ENDED.search(said) is not None or stated - (last() - tracks.first) > most)


def _probe(ffprobe: str, source: str, kind: str, gone: Callable[[], bool]) -> _Tracks | None:
    """The file's tracks; None for one ffprobe can't read."""
    code, out, _ = _run([ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", DEMUXERS[kind],
                         "-show_entries", "stream=codec_type,codec_name,channels,duration:stream_disposition=attached_pic:"
                         "stream_tags:format=duration,start_time", "-of", "json", source], PROBE_TIMEOUT, gone)
    try:
        found = json.loads(out) if code == 0 else None
    except (ValueError, RecursionError):
        found = None
    streams = [s for s in (found or {}).get("streams") or [] if isinstance(s, dict)]
    if not streams:
        return None
    picture = any(s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")
                  for s in streams)
    sound = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if sound is None:
        return _Tracks(picture, None, 0, None, None, 0.0)
    whole, length = _seconds((found.get("format") or {}).get("duration")), _seconds(sound.get("duration"))
    first = _first(ffprobe, source, kind, gone)
    delay = max(0.0, first - (_number((found.get("format") or {}).get("start_time")) or 0.0))
    tags = {str(k).upper(): v for k, v in (sound.get("tags") or {}).items()}
    tagged = next((v for k, v in tags.items() if k == "DURATION" or k.startswith("DURATION-")), None)
    if kind == "Matroska":
        # It gives no track a length but by that tag, the time the track ends at. One ffprobe gives all the same is
        # its guess from the bit rate, as the whole file's is then (or a FLAC's, of when it ends).
        if length is not None and tagged is None:
            whole = None
        length = _seconds(tagged)
        length = length - first if length is not None and length > first else None
    whole = whole - first if whole is not None and whole > first else None
    return _Tracks(picture, str(sound.get("codec_name") or "unknown"), int(sound.get("channels") or 1), length, whole,
                   delay, first)


def _first(ffprobe: str, source: str, kind: str, gone: Callable[[], bool]) -> float:
    """When the first audio track's first packet plays, which ffprobe's ``start_time`` of a FLAC doesn't say."""
    _, out, _ = _run([ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", DEMUXERS[kind], "-select_streams",
                      "a:0", "-read_intervals", "%+#1", "-show_entries", "packet=pts_time", "-of", "json", source],
                     PROBE_TIMEOUT, gone)
    try:
        return _number(json.loads(out)["packets"][0]["pts_time"]) or 0.0
    except (ValueError, KeyError, IndexError, TypeError, RecursionError):
        return 0.0


def _last(ffprobe: str, source: str, kind: str, tracks: _Tracks, gone: Callable[[], bool]) -> float:
    """When the first audio track's last packet plays, read from a little before the end it states; its first one's
    time where there is none there."""
    near = tracks.first + min(tracks.length or tracks.whole or 0.0, MAX_SECONDS + 1) - 5
    _, out, _ = _run([ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", DEMUXERS[kind], "-select_streams",
                      "a:0", "-read_intervals", f"{max(near, 0.0):.3f}%+20", "-show_entries", "packet=pts_time", "-of",
                      "json", source], PROBE_TIMEOUT, gone)
    try:
        times = [_number(p.get("pts_time")) for p in json.loads(out)["packets"]]
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        times = []
    return max((t for t in times if t is not None), default=tracks.first)


def _length(ffprobe: str, path: Path, demuxer: str, gone: Callable[[], bool]) -> float | None:
    demuxer = "mov" if demuxer == "ipod" else demuxer
    code, out, _ = _run([ffprobe, "-v", "error", "-protocol_whitelist", "file", "-f", demuxer, "-show_entries",
                         "format=duration", "-of", "json", f"file:{os.path.abspath(path)}"], PROBE_TIMEOUT, gone)
    try:
        return _seconds(json.loads(out)["format"]["duration"]) if code == 0 else None
    except (ValueError, KeyError, TypeError, RecursionError):
        return None


def _seconds(value: Any) -> float | None:
    """A length ffprobe gives: seconds, or a Matroska tag's 00:03:18.2; None for none over 0."""
    clock = _CLOCK.fullmatch(str(value).strip())
    try:
        found = (int(clock[1]) * 3600 + int(clock[2]) * 60 + float(clock[3])) if clock else float(value)
    except (TypeError, ValueError):
        return None
    return found if 0 < found < float("inf") else None


def _number(value: Any) -> float | None:
    try:
        found = float(value)
    except (TypeError, ValueError):
        return None
    return found if abs(found) < float("inf") else None


def _size(path: Path) -> int:
    try:
        entry = os.lstat(path)
    except OSError:
        return 0
    return entry.st_size if stat.S_ISREG(entry.st_mode) else 0


def _run(args: list[str], seconds: float, gone: Callable[[], bool]) -> tuple[int, str, str]:
    """A program run to its end: its exit code, output and errors. AudioError once ``seconds`` are over, or its client
    is gone; killed and reaped then, and on whatever else ends the wait (a Ctrl-C)."""
    from caracole.youtube import ytdlp_env

    if gone():
        raise AudioError(GONE, 404)
    until = time.monotonic() + seconds
    try:
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=ytdlp_env(os.environ), umask=0o077)
    except OSError as e:
        raise AudioError(UNREAD_VIDEO, 415) from e
    try:
        while True:
            try:
                out, err = proc.communicate(timeout=SLICE)
                return proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
            except subprocess.TimeoutExpired:
                if gone():
                    raise AudioError(GONE, 404) from None
                if time.monotonic() > until:
                    log.warning("%s was stopped: it took too long.", Path(args[0]).name)
                    raise AudioError(UNREAD_VIDEO, 415) from None
    finally:
        if proc.poll() is None:
            proc.kill()
            for pipe in (proc.stdout, proc.stderr):  # never read to their end: a wrapper's child may hold them still
                pipe.close()
            proc.wait()
