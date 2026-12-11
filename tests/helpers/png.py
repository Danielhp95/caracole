"""A screenshot's pixels, for a test that reads what Chromium drew (``Page.captureScreenshot``'s PNG): ``png_rgb(data)``,
its rows of (r, g, b), no image library needed."""

from __future__ import annotations

import struct
import zlib


def png_rgb(data: bytes) -> list[list[tuple[int, int, int]]]:
    """A screenshot's pixels, row by row: an 8-bit RGB or RGBA PNG, not interlaced, any filter."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    at, idat, width, height, step = 8, b"", 0, 0, 3
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
            assert depth == 8 and colour in (2, 6), (depth, colour)
            step = 4 if colour == 6 else 3
        elif kind == b"IDAT":
            idat += body
        at += 12 + length
    raw, stride, rows, above, i = zlib.decompress(idat), width * step, [], bytearray(width * step), 0
    for _ in range(height):
        kind, line, i = raw[i], bytearray(raw[i + 1:i + 1 + stride]), i + 1 + stride
        for x in range(stride):
            a, b, c = line[x - step] if x >= step else 0, above[x], above[x - step] if x >= step else 0
            if kind == 1:
                line[x] = (line[x] + a) & 255
            elif kind == 2:
                line[x] = (line[x] + b) & 255
            elif kind == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([tuple(line[x:x + 3]) for x in range(0, stride, step)])
        above = line
    return rows
