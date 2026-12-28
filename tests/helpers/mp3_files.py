"""MP3s made by hand, frame by frame, as encoders and taggers leave them (web/mp3.py; test_web_mp3.py and the vectors
of test_conformance_mp3.py). Each frame holds its number, so that a test knows it again: no decoder makes music of it.

``FILES``: a name, then the file, the frames a player should be told of, in order, and how long each sounds.
"""

from __future__ import annotations

import struct

_KBPS = {44100: (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
         22050: (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}


def frame(number: int, kbps: int = 128, hz: int = 44100, *, mono: bool = False, padded: bool = False,
          says: bytes = b"") -> bytes:
    """A layer III frame, MPEG 1 at 44,100 Hz or MPEG 2 at 22,050, whose data are ``number``; ``says``: what an encoder
    writes after the side information of the frame that is no sound (``Xing``, ``Info``)."""
    size = (144 if hz == 44100 else 72) * kbps * 1000 // hz + padded
    header = bytes([0xFF, 0xFB if hz == 44100 else 0xF3, (_KBPS[hz].index(kbps) + 1) << 4 | padded << 1, 0xC0 if mono else 0x40])
    side = {(44100, False): 32, (44100, True): 17, (22050, False): 17, (22050, True): 9}[hz, mono]
    body = (bytes(side) + says if says else b"") or struct.pack(">H", number) * 8
    return header + body + bytes(size - 4 - len(body))


def tag(size: int, picture: bytes = b"") -> bytes:
    """An ID3v2 tag of ``size`` bytes past its header."""
    return b"ID3\x04\x00\x00" + bytes(size >> shift & 0x7F for shift in (21, 14, 7, 0)) + picture + bytes(size - len(picture))


_VARIED = [frame(k, kbps, padded=k % 3 == 0) for k, kbps in enumerate((32, 320, 128, 64, 256, 40, 192, 112, 320, 32))]
_LOW = [frame(k, kbps, 22050, mono=True) for k, kbps in enumerate((8, 64, 24, 160, 32, 8))]
_LONG, _SHORT = 1152 / 44100, 576 / 22050

FILES: dict[str, tuple[bytes, list[bytes], float]] = {
    "a variable rate": (b"".join(_VARIED), _VARIED, _LONG),
    # The first frame says how the rest was made and is no sound; the next is the silence an encoder begins with.
    "as LAME writes it, tagged": (tag(300) + frame(99, 64, says=b"Xing") + b"".join(_VARIED) + b"TAG" + bytes(125),
                                  _VARIED[1:], _LONG),
    "a constant rate, as LAME writes it": (frame(99, says=b"Info") + b"".join(frame(k) for k in range(5)),
                                           [frame(k) for k in range(1, 5)], _LONG),
    "half the rate, one channel": (b"".join(_LOW), _LOW, _SHORT),
    "a tag whose picture looks like frames": (tag(900, frame(77) + frame(78)[:400]) + b"".join(_VARIED), _VARIED, _LONG),
    "two tags": (tag(40) + tag(60) + b"".join(_VARIED), _VARIED, _LONG),
    "two files joined": (b"".join(_VARIED[:4]) + tag(90, b"\xff\xd8\xff\xe0 a cover \xff\xfb\x90") + b"".join(_VARIED[4:]),
                         _VARIED, _LONG),
    "cut short": (b"".join(_VARIED)[:-50], _VARIED[:-1], _LONG),
    "one frame": (_VARIED[1], _VARIED[1:2], _LONG),
    "no MP3": (b"RIFF" + bytes(600), [], 0.0),
    "nothing": (b"", [], 0.0),
    "a tag alone": (tag(300), [], 0.0),
    "a rate each frame's own to say": (b"".join(b"\xff\xfb\x00\x40" + bytes(400) for _ in range(4)), [], 0.0),  # "free format"
}
