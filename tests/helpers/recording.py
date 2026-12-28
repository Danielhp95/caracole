"""A recording whose beats and chords are known, for a sheet to play and to follow: a person's playing, not a machine's.

``played(bars, beat=0.5)``: what the models would hear (autochords/sheet.py ``Heard``) in a song played loosely: its
``bars``, ``(chord, beats)`` each ("N": nothing sounds), so that a bar of 2 or 3 can stand among 4s, every beat a little
early or late, always the same way. ``sound(heard)``: that song as a 16-bit mono WAV of ``RATE`` Hz, 44 kB a second (past
24 s it is over the 1 MiB caracole serve sends at a time): the chord struck on every beat with a click, a bar's first
louder. ``give(conn, cfg, song, heard)`` makes it the song's own recording, as ``audio_store.keep`` leaves a file you
gave, with what was heard in it kept with the song's auto version, as autochords/run.py keeps it. Pure Python: the
suite's shell has no NumPy.
"""

from __future__ import annotations

import hashlib
import io
import math
import random
import wave
from array import array
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from caracole.autochords.merge import ChordSegment
from caracole.autochords.sheet import Heard

from helpers.synth_music import chord_tones

RATE = 22050


def played(bars: Sequence[tuple[str, int]], beat: float = 0.5) -> Heard:
    """What is heard of ``bars`` played at about ``beat`` seconds a beat, the last beat's end the song's."""
    at, beats, downbeats, starts = 0.0, [], [], []
    for chord, count in bars:
        downbeats.append(round(at, 3))
        starts.append((round(at, 3), chord))
        for _ in range(count):
            beats.append(round(at, 3))
            k = len(beats)
            at += beat * (1 + 0.09 * math.sin(1.7 * k) + 0.05 * math.sin(0.45 * k))
    ends = [start for start, _ in starts[1:]] + [round(at, 3)]
    segments: list[ChordSegment] = []
    for (start, chord), end in zip(starts, ends):
        if segments and segments[-1].label == chord:
            segments[-1] = ChordSegment(segments[-1].start, end, chord)
        else:
            segments.append(ChordSegment(start, end, chord))
    return Heard(segments, beats, downbeats, round(at, 3))


@lru_cache(maxsize=64)
def _struck(chord: str, first: bool) -> array:
    """A chord struck once, fading over a second and a quarter, with a click: louder and higher on a bar's first."""
    n = round(1.25 * RATE)
    out = [0.0] * n
    if chord != "N":
        tones = chord_tones(chord)
        for midi, gain in [(48 + tones[0], 0.22)] + [(60 + pc, 0.12) for pc in tones]:
            step = 2 * math.pi * 440.0 * 2.0 ** ((midi - 69) / 12) / RATE
            for i in range(n):
                fade = min(1.0, i / 90.0) * math.exp(-i / (0.32 * RATE))
                out[i] += gain * fade * (math.sin(step * i) + 0.35 * math.sin(2 * step * i))
    rng = random.Random(7)
    for i in range(round(0.02 * RATE)):
        out[i] += (0.3 if first else 0.14) * math.exp(-i / (0.004 * RATE)) * rng.uniform(-1.0, 1.0)
    return array("h", (max(-32767, min(32767, round(v * 26000))) for v in out))


def sound(heard: Heard) -> bytes:
    """The song ``heard`` as a WAV, silent where nothing was heard."""
    whole = array("h", bytes(2 * round(heard.duration * RATE)))
    ends = heard.beats[1:] + [heard.duration]
    firsts = set(heard.downbeats)
    for start, end in zip(heard.beats, ends):
        chord = next((s.label for s in heard.segments if s.start <= start < s.end), "N")
        at, room = round(start * RATE), round(end * RATE) - round(start * RATE)
        struck = _struck(chord, start in firsts)[:room]
        for i in range(1, min(200, len(struck)) + 1):  # let go of as the next is struck, with no click of its own
            struck[-i] = struck[-i] * (i - 1) // 200
        whole[at:at + len(struck)] = struck
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(whole.tobytes())
    return out.getvalue()


def give(conn, cfg, song, heard: Heard, *, name: str = "", raw: dict[str, Any] | None = None, now: str = "2026-12-27T03:00:00Z"
         ) -> Path:
    """``sound(heard)`` put in the store as the song's own recording, given as ``name``, and what was heard in it kept
    with its auto version (``raw``, more of its record): the path."""
    from caracole.audio_store import FOLDER, NAME_KEY
    from caracole.autochords.sheet import heard_record
    from caracole.db import kv_set
    from caracole.songs import update_song
    from caracole.versions import upsert_version

    data = sound(heard)
    sha16 = hashlib.sha256(data).hexdigest()[:16]
    path = cfg.state_dir / FOLDER / f"{song.id}-{sha16}.wav"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_bytes(data)
    update_song(conn, song.id, audio_path=str(path), audio_mtime=path.stat().st_mtime,
                autochords_mtime=path.stat().st_mtime)
    if name:
        kv_set(conn, f"{NAME_KEY}{song.id}", name)
    upsert_version(conn, provider="auto", tab_id=f"auto-{song.id}", song_id=song.id, slot="sheet", kind="auto", rating=0,
                   votes=0, version=1, label=None, url="", now=now,
                   raw={"heard": heard_record(heard), "audio_sha16": sha16, "lyrics": "plain"} | (raw or {}))
    return path
