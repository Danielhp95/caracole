"""How well textab.js reads a text tab's rhythm, measured against scores whose rhythm is known
(docs: .superpowers/design/2026-12-10-textab-rhythm-tempo.md, "Measuring").

A developer tool, and the helper of test_web_textab_measure.py: ``python -m tests.helpers.textab_measure [--src
DIR_OR_FILE ...] [--out FILE]`` from the repository's root, in ``nix develop`` (Chromium and alphaTab, as the browser
tests). Each source (a Guitar Pro file, ``.gp3`` ``.gp4`` ``.gp5`` ``.gpx`` ``.gp``, or alphaTex, ``.alphatex``; a
folder, every such file under it; none given, tests/fixtures/textab's made-up ``measure-*.alphatex``) is loaded with
alphaTab (``ScoreLoader.loadScoreFromBytes``, as guitar.js loads one) and its guitar tracks (not percussion, six to
eight strings, a guitar's General MIDI program 24 to 31; none such, every track of six to eight strings) written as
ASCII tab, the first voice alone, a grace note and a tie's end left out, in each of ``STYLES``:

- ``exact``: two columns a sixteenth from one dash after the bar line, a note pushed right only where it would touch
  the one before it;
- ``ug``: as Ultimate Guitar's writers space them: two or three columns a sixteenth for the track, one to three dashes
  after each bar line, each gap a column wider or narrower now and then, the bar line a column early or late
  (``random.Random`` seeded by the track and the style: the same tab every run);
- ``compact``: every note as wide as its fret and one dash, whatever its length (the spacing says nothing);
- ``nobars``: ``exact`` with no bar line inside a line, only at its ends;
- ``padded``: as most tabs are typed by hand: two dashes after the bar line, two columns a sixteenth, and two dashes
  after the bar's last note, whatever its length (``--0---2---3---5--``: the last note's length unwritten).

A score whose first bar isn't in 4/4 says its meter in a line before the tab ("Time signature: 3/4"), as some
writers do. Four bars a line, lines of six (or seven, eight) strings named by the tuning, a blank line between. Each tab is
converted with textab.js (helpers/textab.py ``convert``) and what alphaTab makes of its alphaTex compared with the
score: a note's length is the time from its onset to the next onset in its bar, or to the bar's end (a text tab says
nothing of a rest after a note); ``notes`` is the share of onsets whose length is right, ``bars`` of the score's bars
with notes that come out as one bar of the right length holding exactly their onsets, the first where it should be (a
bar entering after a rest keeps it), ``onset`` the mean distance, in sixteenths, of each onset from where it should be
counted from its bar's start. Onsets are matched in order by
their frets (``difflib``); one unmatched counts wrong. ``measure`` gives them as a dict, by source and track and style
and in all (``total``, each style over every source); the command prints a short table and writes the JSON to
``--out``. It reads the sources and writes nothing but ``--out``: run it on the owner's library by hand, never commit
what it says of their files (the repository is public).
"""

from __future__ import annotations

import argparse
import base64
import difflib
import json
import random
import sys
import tempfile
from pathlib import Path

if __package__ in (None, "", "tests.helpers"):  # run as a module from the root: the tests' own imports
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers.textab import FIXTURES, convert  # noqa: E402

STYLES = ("exact", "ug", "compact", "nobars", "padded")
SUFFIXES = (".gp3", ".gp4", ".gp5", ".gpx", ".gp", ".alphatex")
QUARTER = 960  # alphaTab's ticks a quarter
SIXTEENTH = QUARTER // 4
BARS_A_LINE = 4
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

TRUTH = """(() => {
  const bytes = Uint8Array.from(atob(DATA), (c) => c.charCodeAt(0));
  const s = alphaTab.importer.ScoreLoader.loadScoreFromBytes(bytes, new alphaTab.Settings());
  const tracks = [];
  s.tracks.forEach((t, ti) => t.staves.forEach((st) => {
    if (st.isPercussion || st.tuning.length < 6 || st.tuning.length > 8) return;
    const strings = st.tuning.length;
    const bars = st.bars.map((bar, i) => {
      const m = s.masterBars[i];
      const beats = [];
      let at = 0;
      for (const b of bar.voices.length ? bar.voices[0].beats : []) {
        if (b.graceType) continue;
        const notes = b.isRest ? [] : b.notes.filter((n) => !n.isTieDestination)
          .map((n) => [strings - n.string, n.isDead ? null : n.fret]);
        beats.push({ start: at, dur: b.playbackDuration, notes });
        at += b.playbackDuration;
      }
      return { num: m.timeSignatureNumerator, den: m.timeSignatureDenominator, length: m.calculateDuration(),
               beats };
    });
    tracks.push({ name: t.name, index: ti, program: t.playbackInfo.program, tuning: Array.from(st.tuning), bars });
  }));
  return JSON.stringify(tracks);
})()"""

READ = """(() => {
  const s = alphaTab.importer.ScoreLoader.loadScoreFromBytes(new TextEncoder().encode(TEX), new alphaTab.Settings());
  const st = s.tracks[0].staves[0];
  const strings = st.tuning.length;
  return JSON.stringify(st.bars.map((bar, i) => {
    const beats = [];
    let at = 0;
    for (const b of bar.voices[0].beats) {
      if (b.graceType) continue;
      const notes = b.isRest ? [] : b.notes.filter((n) => !n.isTieDestination)
        .map((n) => [strings - n.string, n.isDead ? null : n.fret]);
      beats.push({ start: at, dur: b.playbackDuration, notes });
      at += b.playbackDuration;
    }
    return { length: s.masterBars[i].calculateDuration(), beats };
  }));
})()"""


def _load_alphatab(browser) -> None:
    from caracole.web.alphatab import LIBRARY

    from helpers.guitar import alphatab_dir

    if not browser.js("typeof window.alphaTab === 'object'"):
        browser.js((alphatab_dir() / LIBRARY).read_text(encoding="utf-8") + ";0", said="alphaTab")


def tracks_of(browser, data: bytes) -> list[dict]:
    """The guitar tracks of a Guitar Pro file or alphaTex (bytes), as alphaTab reads them."""
    _load_alphatab(browser)
    found = json.loads(browser.js(TRUTH.replace("DATA", json.dumps(base64.b64encode(data).decode())),
                                  said="the score"))
    guitars = [t for t in found if 24 <= t["program"] <= 31]
    return [t for t in (guitars or found) if any(b["notes"] for bar in t["bars"] for b in bar["beats"])]


def _line_names(tuning: list[int]) -> list[str]:
    names = [NAMES[n % 12] for n in tuning]
    names[0] = names[0].lower() if len(names[0]) == 1 else names[0]
    width = max(len(n) for n in names)
    return [n.ljust(width) for n in names]


def _onsets(bar: dict) -> list[dict]:
    return [b for b in bar["beats"] if b["notes"]]


def _bar_columns(bar: dict, style: str, rng: random.Random, scale: int) -> tuple[list[tuple[int, dict]], int]:
    """Where each onset of a bar is written (columns after its opening bar line) and the bar's width."""
    onsets = _onsets(bar)
    length = bar["length"] / SIXTEENTH
    placed: list[tuple[int, dict]] = []
    end = -1  # the last column the note before took
    if style == "compact":
        col = 1
        for beat in onsets:
            placed.append((col, beat))
            col += _width(beat) + 1
        return placed, max(col, 2)
    pad = {"exact": 1, "nobars": 1, "padded": 2}.get(style) or rng.randint(1, 3)
    for beat in onsets:
        col = pad + round(beat["start"] / SIXTEENTH * scale)
        if style == "ug" and placed and rng.random() < 0.3:
            col += rng.choice((-1, 1))
        col = max(col, end + 2)
        placed.append((col, beat))
        end = col + _width(beat) - 1
    width = pad + round(length * scale)
    if style == "padded" and placed:
        width = end + 3
    if style == "ug" and rng.random() < 0.3:
        width += rng.choice((-1, 1))
    return placed, max(width, end + 2)


def _width(beat: dict) -> int:
    return max(len("x" if fret is None else str(fret)) for _, fret in beat["notes"])


def write_tab(track: dict, style: str, seed: int = 0) -> str:
    """A track's bars as ASCII tab in a style of ``STYLES``."""
    rng = random.Random(f"{seed}:{track['index']}:{style}")
    scale = rng.choice((2, 3)) if style == "ug" else 2
    strings = len(track["tuning"])
    names = _line_names(track["tuning"])
    out = []
    bars = track["bars"]
    for first in range(0, len(bars), BARS_A_LINE):
        rows = [[] for _ in range(strings)]
        for n, bar in enumerate(bars[first:first + BARS_A_LINE]):
            placed, width = _bar_columns(bar, style, rng, scale)
            cells = [["-"] * width for _ in range(strings)]
            for col, beat in placed:
                for line, fret in beat["notes"]:
                    text = "x" if fret is None else str(fret)
                    for k, ch in enumerate(text):
                        cells[line][col + k] = ch
            for line in range(strings):
                if n and style != "nobars":
                    rows[line].append("|")
                rows[line].append("".join(cells[line]))
        out.append("\n".join(names[line] + "|" + "".join(rows[line]) + "|" for line in range(strings)))
    head = ""
    if bars and (bars[0]["num"], bars[0]["den"]) != (4, 4):
        head = f"Time signature: {bars[0]['num']}/{bars[0]['den']}\n\n"
    return head + "\n\n".join(out) + "\n"


def read_tex(browser, tex: str) -> list[dict]:
    """The bars alphaTab makes of textab.js's alphaTex."""
    _load_alphatab(browser)
    return json.loads(browser.js(READ.replace("TEX", json.dumps(tex)), said="the alphaTex"))


def _key(beat: dict) -> str:
    return " ".join(f"{line}:{fret}" for line, fret in sorted(beat["notes"], key=lambda n: n[0]))


def _flat(bars: list[dict]) -> list[dict]:
    """Every onset in order: its bar, its start in the bar, its length (to the next onset, or the bar's end)."""
    out = []
    for n, bar in enumerate(bars):
        onsets = _onsets(bar)
        for i, beat in enumerate(onsets):
            nxt = onsets[i + 1]["start"] if i + 1 < len(onsets) else bar["length"]
            out.append({"bar": n, "start": beat["start"], "length": nxt - beat["start"], "key": _key(beat)})
    return out


def score(truth: list[dict], read: list[dict]) -> dict:
    """``notes``, ``bars``, ``onset`` (and the counts they come from) of what was read against the truth."""
    want = _flat(truth)
    got = _flat(read)
    match: dict[int, int] = {}
    sm = difflib.SequenceMatcher(None, [o["key"] for o in want], [o["key"] for o in got], autojunk=False)
    for block in sm.get_matching_blocks():
        for k in range(block.size):
            match[block.a + k] = block.b + k
    right = sum(1 for i, j in match.items() if want[i]["length"] == got[j]["length"])
    by_bar: dict[int, list[int]] = {}
    for i, o in enumerate(want):
        by_bar.setdefault(o["bar"], []).append(i)
    got_by_bar: dict[int, list[int]] = {}
    for j, o in enumerate(got):
        got_by_bar.setdefault(o["bar"], []).append(j)
    bars_right = 0
    errors = []
    for n, idx in by_bar.items():
        js = [match.get(i) for i in idx]
        if None not in js and len({got[j]["bar"] for j in js}) == 1:
            out_bar = got[js[0]]["bar"]
            if (got_by_bar[out_bar] == js and read[out_bar]["length"] == truth[n]["length"]
                    and got[js[0]]["start"] == want[idx[0]]["start"]):
                bars_right += 1
        for i, j in zip(idx, js):
            if j is not None:  # from the bar's start: a rest the bar begins with, dropped, moves every onset
                errors.append(abs(got[j]["start"] - want[i]["start"]))
    return {
        "onsets": len(want), "read": len(got), "matched": len(match), "notes_right": right,
        "bars": len(by_bar), "bars_right": bars_right,
        "notes": right / len(want) if want else 1.0,
        "bars_share": bars_right / len(by_bar) if by_bar else 1.0,
        "onset": (sum(errors) / SIXTEENTH / len(want)) if want else 0.0,
    }


def _sum(scores: list[dict]) -> dict:
    onsets = sum(s["onsets"] for s in scores)
    bars = sum(s["bars"] for s in scores)
    return {
        "onsets": onsets, "bars": bars,
        "notes": sum(s["notes_right"] for s in scores) / onsets if onsets else 1.0,
        "bars_share": sum(s["bars_right"] for s in scores) / bars if bars else 1.0,
        "onset": sum(s["onset"] * s["onsets"] for s in scores) / onsets if onsets else 0.0,
    }


def sources(paths: list[Path]) -> list[Path]:
    found = []
    for path in paths:
        if path.is_dir():
            found += sorted(p for p in path.rglob("*") if p.suffix.lower() in SUFFIXES and p.is_file())
        else:
            found.append(path)
    return found


def measure(browser, paths: list[Path], styles: tuple[str, ...] = STYLES) -> dict:
    """Each source's guitar tracks in each style, converted and scored; and each style's total."""
    report: dict = {"sources": [], "total": {}}
    every: dict[str, list[dict]] = {style: [] for style in styles}
    for path in paths:
        entry = {"source": str(path), "tracks": []}
        for track in tracks_of(browser, path.read_bytes()):
            row = {"track": track["name"], "styles": {}}
            for style in styles:
                tex = convert(browser, write_tab(track, style))["tex"]
                got = score(track["bars"], read_tex(browser, tex) if tex else [])
                row["styles"][style] = got
                every[style].append(got)
            entry["tracks"].append(row)
        report["sources"].append(entry)
    report["total"] = {style: _sum(scores) for style, scores in every.items()}
    return report


def table(report: dict) -> str:
    lines = [f"{'style':8} {'notes':>6} {'bars':>6} {'onset':>6}  (onsets, bars)"]
    for style, t in report["total"].items():
        lines.append(f"{style:8} {t['notes']:6.1%} {t['bars_share']:6.1%} {t['onset']:6.2f}  ({t['onsets']}, {t['bars']})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tests.helpers.textab_measure", description=__doc__.split("\n")[0])
    parser.add_argument("--src", action="append", type=Path, help="a Guitar Pro or alphaTex file, or a folder of them")
    parser.add_argument("--out", type=Path, help="where to write the JSON report")
    args = parser.parse_args(argv)
    import helpers.browser as browsers

    browsers.marked = True  # a tool, not a test: no @in_chromium to say so
    paths = sources(args.src or [FIXTURES])
    if not args.src:
        paths = [p for p in paths if p.name.startswith("measure-")]
    with tempfile.TemporaryDirectory() as tmp:
        browser = browsers.Browser(Path(tmp) / "chrome")
        try:
            report = measure(browser, paths)
        finally:
            browser.close()
    if args.out:
        args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(table(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
