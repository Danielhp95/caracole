"""Sounds made for the tuner's tests, and what tuner_pitch.js hears in them (test_web_tuner_pitch.py).

``ready(browser)`` gives ``browser`` (helpers.browser.Browser, on a page of nothing) tuner_pitch.js
(``window.caracolePitch``) and ``window.made``, which makes sounds and has them heard as the tuner's page does, a window
every 50 ms:

- ``made.PARTIALS``: how loud each partial of a timbre is, the fundamental first (``sine``, ``string``, ``weak``, whose
  fundamental is the faintest of its first four, ``missing``, which has none);
- ``made.tone(rate, hertz, timbre)``: one window of a steady tone;
- ``made.hiss(seed)``: a seeded noise, a number each call, of RMS 1;
- ``made.sound(seconds, at)``: 48 kHz samples, ``at(t)`` the sound at ``t`` seconds;
- ``made.pluck(t, hertz, level, fades)``: a string struck at 0, its partials ``level[i]`` loud and dying away in
  ``fades[i]`` seconds (to 1/e);
- ``made.listen(samples, a4 = 440)``: ``[{ms, note, cents, tuned, ringing} or {ms, note: null}]``, a window every 50 ms.

``heard(browser, script)`` is the value of ``script``, a function's body."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parents[2] / "src" / "caracole" / "web" / "tuner_pitch.js"

MADE = """window.made = (() => {
  const { detector, ear, size } = window.caracolePitch;
  const RATE = 48000, TURN = 2 * Math.PI;
  const PARTIALS = { sine: [1], string: [1, 0.6, 0.4, 0.25, 0.15, 0.1], weak: [0.2, 1, 0.8, 0.6, 0.4, 0.3],
                     missing: [0, 1, 0.8, 0.6, 0.4, 0.2] };
  const sum = (partials, one) => partials.reduce((all, level, i) => all + (level ? one(level, i + 1) : 0), 0);
  const tone = (rate, hertz, timbre) => {
    const out = new Float32Array(size(rate));
    const partials = PARTIALS[timbre].map((level, i) => (hertz * (i + 1) < 0.47 * rate ? level : 0));
    for (let i = 0; i < out.length; i++) {
      out[i] = 0.1 * sum(partials, (level, k) => level * Math.sin(TURN * hertz * k * i / rate + k * k));
    }
    return out;
  };
  const hiss = (seed) => () => {
    let all = 0;
    for (let i = 0; i < 6; i++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      all += seed / 4294967296 - 0.5;
    }
    return all * Math.SQRT2;
  };
  const sound = (seconds, at) => Float32Array.from({ length: Math.round(seconds * RATE) }, (_, i) => at(i / RATE));
  const pluck = (t, hertz, level, fades) => (t < 0 ? 0 : sum(level, (loud, k) =>
    loud * Math.exp(-t / fades[k - 1]) * Math.sin(TURN * hertz * k * t + k)));
  const listen = (samples, a4 = 440) => {
    const n = size(RATE), read = detector(n), e = ear(), out = [];
    for (let end = n; end <= samples.length; end += RATE / 20) {
      const ms = 1000 * end / RATE;
      out.push({ ms, note: null, ...e.hear(read(samples.subarray(end - n, end), RATE, e.near()), ms, a4) });
    }
    return out;
  };
  return { PARTIALS, tone, hiss, sound, pluck, listen };
})(); 0"""


def ready(browser) -> None:
    browser.js(SOURCE.read_text(encoding="utf-8") + ";0", said="tuner_pitch.js")
    browser.js(MADE, said="window.made")


def heard(browser, script: str) -> Any:
    return json.loads(browser.js(f"JSON.stringify((() => {{ {script} }})())"))
