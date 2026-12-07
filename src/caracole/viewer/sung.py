"""The song's timed lyrics matched to its sheet's lines, so the page can light the line being sung.

``sung_lines(drawn, timed)`` takes the sheet's lines as the page draws them (page.py ``_drawn_lines``: the lines the
data's ``pinyin`` indexes, a line of chords alone "" among them) and the lyrics' timed lines (lyrics.py
``synced_lines``: ``(seconds, text)`` in time order), and gives each timed line the sheet line it is sung on, by its
index, or None: the page's data ``sung``, ``[[ms, n or null], …]`` (page.py ``build_viewer``).

- **Top to bottom.** The sheet reads top to bottom as the song is sung, so the match is monotone: a timed line is
  sung on a sheet line below the one before it, never above. Of all such matches, the one that pairs the most lines
  (a longest common subsequence), and among those, each timed line paired as early as it can be: a sheet that writes
  a chorus once lights it the first time it is sung, and the times it comes back light nothing.
- **Words written otherwise.** Two lines meet when their keys (``line_key``: their words as normalize.py's
  ``name_words`` cuts them, accents and case folded, punctuation and apostrophes dropped) are rapidfuzz's ``ratio``
  ``LINE_MATCH`` or more alike, so "driftin'" is "drifting"; a line with no words (an instrumental break, a line of
  chords alone) meets none.
- **Chinese as pinyin.** A line that holds Chinese is keyed by its pinyin (normalize.py ``romanize``, as coverage.py
  compares a sheet with its lyrics: "Chinese is compared as pinyin"), then cut into words as any other: so lyrics in
  Traditional characters meet a sheet in Simplified ones and the other way round, a character written otherwise
  (妳 for 你, 著 for 着) and a tabber's spaces between characters ("斑 马 斑 马") still meet, while a line that changes
  a word (我爱你, 我恨你) doesn't; a line with no Chinese is keyed by its words alone.
- **Enough or nothing.** A match of fewer than ``MIN_LINES`` lines, or of fewer than ``MIN_SHARE`` of the sheet's
  lines with words, is no match: the lyrics are of another version, or barely the sheet's, and the page lights
  nothing (None, and the data has no ``sung``).
- **A time the song can be at.** A timed line from 0 s to under ``MAX_SECONDS`` (a day) alone is read, so its time
  in milliseconds, ``round(seconds * 1000)`` (Python's, half to even), is a finite whole number; any other is left
  out.

``heard_chords(written, segments, shift)`` takes an auto sheet's chords as the models heard them, snapped to the beats
(merge.py ``snap_to_beats``, as the sheet was laid out), and gives the page the chord sounding from each time on, on
the lyrics' clock: its data's ``heard``, ``[[ms, c or null], …]`` (page.py ``build_viewer``), which the page plays
along with the song (viewer.js).

- **On the lyrics' clock.** A time is the audio's less the seconds the timed lyrics were shifted by to fit it
  (autochords ``raw["lyrics_shift"]``, 0 for none), so that the line lit and the chord played keep together; in
  milliseconds as ``sung_lines`` makes them, half to even, and under ``MAX_SECONDS`` either way, any other chord left
  out (a time no float of a song holds: NaN, an infinity).
- **The chord written.** ``c`` is the chord's index among the sheet's chords as written (``Sheet.chords``, the data's
  ``chords``) by its name, the name the sheet was written with; null for one the sheet never writes. A gap between
  two chords (no chord heard, "N") is a rest, ``[its start, null]``, and the last chord's end is one too.
- **Forward alone.** A chord that would start before the one before it ends starts at that end, and one left with no
  millisecond to sound is left out: the times only go forward.

``chart_lines(sung, rows, shift, whole)`` times an auto sheet's chart (its lines of chords alone, ``| G | D | Em | C |
x3``) bar by bar, for the page to light the row playing and mark its bar: ``rows`` each chart row's line, its index
in the lines the page draws, and the bars it stands for in the audio's seconds (merge.py ``chart_rows``: the
layout's own code run again over the hearing, page.py ``build_viewer``), merged into ``sung``, the page's ``sung``.

- **A bar an entry.** Each bar of a row is ``[ms, n]``, ``n`` the row's line, on the lyrics' clock (the audio's less
  ``shift``, as ``heard_chords``), so a row played three times (``x3``) is three times its bars, each in turn: the page
  finds the bar playing by the entry's place in its row's run.
- **Beside the lines sung.** The lyrics' entries keep their place, but for a break (``[ms, null]``) that falls inside
  a bar, which would put out the row while it plays; at a tie the bar comes after the line, so it is the one lit.
  ``whole``: the sheet is a chart of the whole song over plain lyrics, whose rows alone light (the owner's choice of
  2026-12-07), so the lyrics' entries are dropped.
- **The song's end.** After a row's last bar, where nothing starts within a bar of its end (a bar the median of all
  the rows' bars, in whole milliseconds: the song's end, a long rest), ``[its end, null]``: the page's song ends there, never at the last bar's start.

rapidfuzz is imported by ``sung_lines`` alone, when there are enough timed lines to match: a page with no timed
lyrics, and importing ``caracole.cli``, never load it; pypinyin by ``romanize`` alone, for a line that holds Chinese.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence

from typing import TYPE_CHECKING

from caracole.normalize import name_words, romanize

if TYPE_CHECKING:
    from caracole.autochords.merge import ChordSegment

LINE_MATCH = 80  # rapidfuzz ratio of two lines' keys for the one to be sung on the other
MIN_SHARE = 0.5  # of the sheet's lines with words, the share a match must light
MIN_LINES = 4  # and the lines it must light at least
MAX_SECONDS = 86400  # a timed line at a day or more is no song's


def line_key(text: str) -> str:
    """A line's words as the match compares them: a line that holds Chinese in its pinyin (``romanize``), then as
    ``name_words`` cuts them, one space between; "" for a line with none."""
    return " ".join(name_words(romanize(text)))


def sung_lines(drawn: Sequence[str], timed: Sequence[Sequence]) -> list[list[int | None]] | None:
    """For each timed line ``(seconds, text)`` of ``timed`` from 0 to under ``MAX_SECONDS``, in the order given,
    ``[round(seconds * 1000), n]``: ``n`` the index in ``drawn`` of the sheet line it is sung on, or None (the
    module's docstring says how they are matched). None for the whole when fewer than ``MIN_LINES``, or fewer than
    ``MIN_SHARE`` of ``drawn``'s lines with words, are matched."""
    sung = [(round(s * 1000), line_key(t)) for s, t in timed if 0 <= s < MAX_SECONDS]
    if len(sung) < MIN_LINES:
        return None
    from rapidfuzz import fuzz

    keys = [line_key(t) for t in drawn]
    n, m = len(keys), len(sung)
    fits = [[bool(a) and bool(b) and fuzz.ratio(a, b) >= LINE_MATCH for _, b in sung] for a in keys]
    # best[i][j]: the most pairs matchable from sheet line i and timed line j on (0 past either's end)
    best = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        row, below = best[i], best[i + 1]
        for j in range(m - 1, -1, -1):
            row[j] = max(below[j], row[j + 1], 1 + below[j + 1] if fits[i][j] else 0)
    on: list[int | None] = [None] * m
    i = j = 0
    while i < n and j < m:
        if fits[i][j] and best[i][j] == 1 + best[i + 1][j + 1]:
            on[j] = i
            i += 1
            j += 1
        elif best[i][j + 1] >= best[i + 1][j]:
            j += 1  # a timed line this sheet line isn't sung on
        else:
            i += 1
    matched = best[0][0]
    if matched < MIN_LINES or matched < MIN_SHARE * sum(1 for key in keys if key):
        return None
    return [[ms, line] for (ms, _), line in zip(sung, on)]


def heard_chords(written: Sequence[str], segments: Sequence[ChordSegment],
                 shift: float = 0.0) -> list[list[int | None]] | None:
    """For each chord of ``segments`` (heard and snapped to the beats, in time order), ``[ms, c]``: its start on the
    lyrics' clock (the audio's less ``shift`` seconds), in milliseconds, and its index in ``written`` (the sheet's
    chords as written, each once) by its name, or None for one ``written`` lacks; a gap before it ``[ms, None]``, and
    after the last its end ``[ms, None]``. None for the whole when no chord is left (the module's docstring says
    which are)."""
    index = {name: i for i, name in enumerate(written)}
    out: list[list[int | None]] = []
    end: int | None = None
    for s in segments:
        a, b = s.start - shift, s.end - shift
        if not (-MAX_SECONDS < a < MAX_SECONDS and -MAX_SECONDS < b < MAX_SECONDS):
            continue
        at, to = round(a * 1000), round(b * 1000)
        if end is not None and at < end:
            at = end  # never back
        if to <= at:
            continue
        if end is not None and at > end:
            out.append([end, None])  # a rest
        out.append([at, index.get(s.label)])
        end = to
    if end is None:
        return None
    out.append([end, None])
    return out


def chart_lines(sung: Sequence[Sequence] | None, rows: Sequence[tuple[int, Sequence[tuple[float, float]]]],
                shift: float = 0.0, whole: bool = False) -> list[list[int | None]] | None:
    """``sung`` (``sung_lines``' ``[[ms, n or null], …]``, or None) with each bar of ``rows`` (``(n, bars)``: a chart
    row's line among those the page draws and its bars, ``(start, end)`` in the audio's seconds, in time order) as
    ``[ms, n]`` on the lyrics' clock, the audio's less ``shift``, in time order (the module's docstring says how they
    meet); ``whole`` drops the lyrics' entries. A bar whose start or end, shifted, is not under ``MAX_SECONDS`` either
    way, or that has no millisecond, is left out. None when nothing is left."""
    bars: list[tuple[int, int, int]] = []
    last: list[tuple[int, int]] = []  # each row's last bar
    for n, spans in rows:
        found = None
        for start, end in spans:
            a, b = start - shift, end - shift
            if not (-MAX_SECONDS < a < MAX_SECONDS and -MAX_SECONDS < b < MAX_SECONDS):
                continue
            at, to = round(a * 1000), round(b * 1000)
            if to <= at:
                continue
            bars.append((at, to, n))
            found = (at, to)
        if found is not None:
            last.append(found)
    lyrics = [] if whole or sung is None else [
        [ms, n] for ms, n in sung if n is not None or not any(at <= ms < to for at, to, _ in bars)]
    entries = lyrics + [[at, n] for at, _, n in bars]
    starts = [ms for ms, _ in entries]
    bar = statistics.median(to - at for at, to, _ in bars) if bars else 0
    ends: list[list[int | None]] = [[to, None] for _, to in last if not any(to <= ms < to + bar for ms in starts)]
    out = sorted(entries + ends, key=lambda e: e[0])
    return out or None
