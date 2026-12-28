"""An MP3 as a sheet's player gets it: with an MP4's head, which names every frame's place (web/mp3.py)."""

from __future__ import annotations

import json
import subprocess

import pytest
from helpers.mp3_files import FILES, frame, tag

from caracole.web.mp3 import head_of


def packets(tmp_path, data: bytes) -> list[tuple[float, bytes]]:
    """What a demuxer reads: each frame's time in seconds, and its bytes."""
    path = tmp_path / "sound.m4a"
    path.write_bytes(data)
    said = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "packet=pts_time,size,pos", "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout)["packets"]
    return [(float(p["pts_time"]), data[int(p["pos"]):int(p["pos"]) + int(p["size"])]) for p in said]


@pytest.mark.parametrize("name", [name for name, (_, frames, _) in FILES.items() if frames])
def test_every_frame_is_at_its_own_time_and_its_bytes_are_the_files(tmp_path, name):
    data, frames, seconds = FILES[name]
    path = tmp_path / "song.mp3"
    path.write_bytes(data)
    head, first = head_of(path)
    assert packets(tmp_path, head + data[first:]) == [(pytest.approx(k * seconds, abs=1e-5), one) for k, one in enumerate(frames)]


@pytest.mark.parametrize("name", [name for name, (_, frames, _) in FILES.items() if not frames])
def test_a_file_with_no_frames_to_name_has_no_head(tmp_path, name):
    path = tmp_path / "song.mp3"
    path.write_bytes(FILES[name][0])
    assert head_of(path) is None


def test_a_file_changed_since_is_read_again(tmp_path):
    path = tmp_path / "song.mp3"
    path.write_bytes(b"".join(frame(k) for k in range(4)))
    before = head_of(path)
    path.write_bytes(tag(100) + b"".join(frame(k) for k in range(6)))
    assert head_of(path) != before and head_of(path)[1] == 110
