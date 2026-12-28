"""An MP3 as a sheet's player gets it: its own frames after an MP4's head (``head_of``), which names every frame's place.

An MP3 says of no time where in the file it is, but for a hundred rough places at most. So after a jump a browser guesses
where it landed, and its clock, by which the beats light, stays wrong by its guess's error: in a variable-rate file up to
0.75 s in Chromium and 7 to 24 s in Firefox (measured 2026-12-28), within 0.03 s with this head. Nothing is decoded,
nothing written to the disk, and no byte of the sound changes. The song's card, and the phone that copies the recording,
get the file as it is.

The phone's twin is server/files/Mp3.kt, the same to the byte (vectors/web/mp3.jsonl).
"""

from __future__ import annotations

import struct
from functools import lru_cache
from pathlib import Path

_KBPS = {3: (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),  # MPEG 1's, by the header's four bits less 1
         2: (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}  # MPEG 2's and 2.5's
_HZ = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
_NO_SOUND = (b"Xing", b"Info", b"VBRI")  # in a first frame that says how the rest was made


def head_of(path: Path) -> tuple[bytes, int] | None:
    """The MP4's head for the MP3 at ``path``, and where in the file the bytes begin that follow it, to the file's end;
    None for a file with no layer III frames whose lengths can be told. OSError for one that can't be read."""
    found = path.stat()
    return _head_of(path, found.st_mtime_ns, found.st_size)


@lru_cache(maxsize=8)
def _head_of(path: Path, _mtime_ns: int, _size: int) -> tuple[bytes, int] | None:
    data = path.read_bytes()
    places, sizes, sound = _frames(data)
    if not places:
        return None
    first = places[0]

    def head(length: int) -> bytes:  # ``length``: its own, from which every place in it counts
        return _mp4(*sound, sizes, [at - first + length for at in places], len(data) - first)

    return head(len(head(0))), first


def _frame(data: bytes, at: int) -> tuple[int, int, int] | None:
    """The length of the frame that begins at ``at``, and its MPEG version's and sample rate's bits; None for none."""
    if at + 4 > len(data) or data[at] != 0xFF or data[at + 1] & 0xE6 != 0xE2:  # layer III's sync
        return None
    version, kbps, hz = data[at + 1] >> 3 & 3, data[at + 2] >> 4, data[at + 2] >> 2 & 3
    if version == 1 or kbps in (0, 15) or hz == 3:
        return None
    rate = _KBPS[3 if version == 3 else 2][kbps - 1] * 1000
    return (144 if version == 3 else 72) * rate // _HZ[version][hz] + (data[at + 2] >> 1 & 1), version, hz


def _frames(data: bytes) -> tuple[list[int], list[int], tuple[int, int, int]]:
    """Where each frame begins, its length, and what they are: samples a second, samples a frame, channels. After
    anything else a frame counts where another follows it, or the file's end: two bytes of a picture may look like one.
    The encoder's own frame, and the silence it begins with after it, are left out, as a browser leaves them out."""
    at = 0
    while data[at:at + 3] == b"ID3" and at + 10 <= len(data):
        at += 10 + (data[at + 6] << 21 | data[at + 7] << 14 | data[at + 8] << 7 | data[at + 9]) + (data[at + 5] >> 4 & 1) * 10
    places: list[int] = []
    sizes: list[int] = []
    kind, inside = None, False
    while 0 <= at < len(data):
        found = _frame(data, at)
        after = at + found[0] if found else 0
        inside = (found is not None and kind in (None, found[1:]) and after <= len(data)
                  and (inside or after == len(data) or (_frame(data, after) or found[:1])[1:] == found[1:]))
        if inside:
            kind = found[1:]
            places.append(at)
            sizes.append(found[0])
        at = after if inside else data.find(b"\xff", at + 1)
    if kind is None:
        return [], [], (0, 0, 0)
    begins = data[places[0]:places[0] + 40]
    skip = 2 if any(word in begins for word in _NO_SOUND) else 0
    return places[skip:], sizes[skip:], (_HZ[kind[0]][kind[1]], 1152 if kind[0] == 3 else 576, 1 if begins[3] >> 6 == 3 else 2)


def _box(kind: bytes, *parts: bytes) -> bytes:
    return struct.pack(">I", 8 + sum(map(len, parts))) + kind + b"".join(parts)


def _n(*numbers: int) -> bytes:
    return struct.pack(f">{len(numbers)}I", *numbers)


def _mp4(hz: int, samples: int, channels: int, sizes: list[int], places: list[int], sound: int) -> bytes:
    """An MP4's head (ISO/IEC 14496-12, -14) for one track of MP3 frames of ``sizes`` and ``samples`` each, at ``places``
    in the MP4, up to its ``sound`` bytes' beginning."""
    count, length = len(sizes), len(sizes) * samples
    matrix = _n(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    config = b"\x04\x0d" + (b"\x6b" if samples == 1152 else b"\x69") + b"\x15" + bytes(11)  # MPEG 1's audio, or 2's
    esds = _box(b"esds", _n(0), b"\x03\x15\x00\x01\x00", config, b"\x06\x01\x02")
    entry = _box(b"mp4a", bytes(6), b"\x00\x01", bytes(8), struct.pack(">HH", channels, 16), bytes(4), _n(hz << 16), esds)
    table = _box(
        b"stbl", _box(b"stsd", _n(0, 1), entry), _box(b"stts", _n(0, 1, count, samples)), _box(b"stsc", _n(0, 1, 1, 1, 1)),
        _box(b"stsz", _n(0, 0, count, *sizes)), _box(b"stco", _n(0, count, *places)))
    media = _box(
        b"mdia", _box(b"mdhd", _n(0, 0, 0, hz, length), b"\x55\xc4\x00\x00"), _box(b"hdlr", _n(0, 0), b"soun", bytes(13)),
        _box(b"minf", _box(b"smhd", _n(0, 0)), _box(b"dinf", _box(b"dref", _n(0, 1), _box(b"url ", _n(1)))), table))
    track = _box(b"trak", _box(b"tkhd", _n(7, 0, 0, 1, 0, length, 0, 0, 0, 0x01000000), matrix, _n(0, 0)), media)
    movie = _box(b"mvhd", _n(0, 0, 0, hz, length, 0x10000, 0x01000000, 0, 0), matrix, bytes(24), _n(2))
    return _box(b"ftyp", b"isom", _n(512), b"isommp41") + _box(b"moov", movie, track) + _n(8 + sound) + b"mdat"
