"""Small videos for the tests of a video's sound, made by the machine's own ffmpeg: ``clip(path, ...)``. A test that
makes one is marked with ``needs_ffmpeg`` (``slow``: it starts a program; skipped where there is none)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

FFMPEG = shutil.which("ffmpeg")  # by its whole path: conftest.py hides the name from caracole


def needs_ffmpeg(test):
    return pytest.mark.slow(pytest.mark.skipif(FFMPEG is None, reason="needs ffmpeg to make a video")(test))


def run(*args: str | Path) -> None:
    subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-y", *map(str, args)], check=True, env=dict(os.environ))


def clip(path: Path, sound: str | None = "aac", *, seconds: float = 2, picture: float | None = None,
         extra: tuple[str, ...] = ()) -> Path:
    """A video at ``path`` of ``picture`` seconds (the sound's, unless given) with ``seconds`` of a tone as the codec
    ``sound`` (None: no sound track), tagged Nick Cani - Vikingos veganos."""
    moving = "libvpx" if path.suffix == ".webm" else "mpeg4"
    tone = ["-f", "lavfi", "-i", f"sine=d={seconds}"] if sound else []
    run("-f", "lavfi", "-i", f"testsrc=s=64x64:r=5:d={picture or seconds}", *tone, "-c:v", moving,
        *(["-c:a", sound] if sound else []), "-metadata", "title=Vikingos veganos", "-metadata", "artist=Nick Cani",
        *extra, f"file:{path}")
    return path


def cut(path: Path, part: float) -> Path:
    """The file at ``path`` cut to ``part`` of its bytes."""
    data = path.read_bytes()
    path.write_bytes(data[:int(len(data) * part)])
    return path
