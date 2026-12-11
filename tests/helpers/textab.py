"""Text guitar tabs for the tests of textab.js, the converter the Guitar Pro page reads a text tab with
(test_web_textab.py, test_web_guitar_browser.py).

``FIXTURES`` is tests/fixtures/textab: made-up tabs in the shapes of real ones (its README says which shape each
holds); ``fixture(name)`` one's text.

``convert(browser, text, title="", options=None)`` is what ``window.caracoleTextab.convert`` makes of ``text`` in
``browser`` (helpers.browser.Browser, on a page of nothing), ``options`` its third argument (``{"tempo": N}``): ``{"tex",
"beats", "blocks", "timed", "spaced", "skipped"}``.

``score(browser, tex)`` is what alphaTab 1.8.4 (``alphatab_dir()``) makes of the alphaTex ``tex``, by
``ScoreLoader.loadScoreFromBytes``, the call guitar.js makes: ``{"title", "tempo", "tuning": [MIDI, top string
first], "tracks", "bars": [str], "sections": {bar: name}, "repeat_start": [bar], "repeat_count": {bar: n}, "ts":
[[numerator, denominator]], "fits": [whether the bar's notes fill its time signature exactly]}``, the bar indexes as
text. A bar is its beats joined by a space; a beat is ``r:D`` or its notes joined by ``+`` in string
order, then ``:D``, then ``d`` when dotted; a note is ``fret.string`` (string 1 the top line), ``x.string`` when
muted, then ``T`` when a tie's end, ``h`` a hammer-on's or pull-off's start, ``/`` when it slides out, ``b`` bent,
``~`` with vibrato.
"""

from __future__ import annotations

import json
from pathlib import Path

from helpers.guitar import alphatab_dir

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "textab"
SOURCE = Path(__file__).resolve().parents[2] / "src" / "caracole" / "web" / "textab.js"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def convert(browser, text: str, title: str = "", options: dict | None = None) -> dict:
    """``window.caracoleTextab.convert(text, title, options)`` in ``browser``."""
    if not browser.js("typeof window.caracoleTextab === 'object'"):
        browser.js(SOURCE.read_text(encoding="utf-8") + ";0", said="textab.js")
    third = f", {json.dumps(options)}" if options is not None else ""
    return json.loads(browser.js(
        f"JSON.stringify(window.caracoleTextab.convert({json.dumps(text)}, {json.dumps(title)}{third}))",
        said="convert"))


SCORE = """(() => {
  const s = alphaTab.importer.ScoreLoader.loadScoreFromBytes(new TextEncoder().encode(TEX), new alphaTab.Settings());
  const staff = s.tracks[0].staves[0];
  const strings = staff.tuning.length;
  const note = (n) => (n.isDead ? "x" : String(n.fret)) + "." + (strings - n.string + 1) +
    (n.isTieDestination ? "T" : "") + (n.isHammerPullOrigin ? "h" : "") + (n.slideOutType ? "/" : "") +
    (n.hasBend ? "b" : "") + (n.vibrato ? "~" : "");
  const beat = (b) => (b.isRest ? "r" : b.notes.slice().sort((x, y) => y.string - x.string).map(note).join("+")) +
    ":" + b.duration + (b.dots ? "d" : "");
  const sections = {}, counts = {}, starts = [];
  s.masterBars.forEach((m, i) => {
    if (m.section && m.section.text) sections[i] = m.section.text;
    if (m.isRepeatStart) starts.push(i);
    if (m.repeatCount > 0) counts[i] = m.repeatCount;
  });
  const ts = s.masterBars.map((m) => [m.timeSignatureNumerator, m.timeSignatureDenominator]);
  const fits = staff.bars.map((b, i) => b.voices[0].beats.reduce((n, x) => n + x.playbackDuration, 0) ===
    s.masterBars[i].calculateDuration());
  return JSON.stringify({
    ts, fits,
    title: s.title, tempo: s.tempo, tuning: Array.from(staff.tuning), tracks: s.tracks.length,
    bars: staff.bars.map((b) => b.voices[0].beats.map(beat).join(" ")),
    sections, repeat_start: starts, repeat_count: counts,
  });
})()"""


def score(browser, tex: str) -> dict:
    """What alphaTab 1.8.4 makes of the alphaTex ``tex``."""
    from caracole.web.alphatab import LIBRARY

    if not browser.js("typeof window.alphaTab === 'object'"):
        browser.js((alphatab_dir() / LIBRARY).read_text(encoding="utf-8") + ";0", said="alphaTab")
    return json.loads(browser.js(SCORE.replace("TEX", json.dumps(tex)), said="score"))
