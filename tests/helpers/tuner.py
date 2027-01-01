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
- ``made.strings(seconds, struck, fade = 3)``: strings struck in turn, ``[at, MIDI number, loud = 1]`` each, every one
  left to ring, its first partial fading by e in ``fade`` seconds (a real guitar's in about 0.9), over a faint hiss;
- ``made.listen(samples)``: ``[{ms, note, cents, tuned, ringing} or {ms, note: null}]``, a window every 50 ms, the first
  ones not yet full, as a microphone's are when it opens.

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
  const strings = (seconds, struck, fade = 3) => {
    const faint = hiss(9), fades = [1, 0.85, 0.65, 0.5, 0.35].map((share) => share * fade);
    return sound(seconds, (t) => 0.0003 * faint() + struck.reduce((all, [at, note, loud = 1]) => all + loud *
      pluck(t - at, 440 * 2 ** ((note - 69) / 12), [0.03, 0.03, 0.02, 0.012, 0.008], fades), 0));
  };
  const listen = (samples) => {
    const n = size(RATE), read = detector(n), e = ear(), out = [], window = new Float32Array(n);
    for (let end = RATE / 20; end <= samples.length; end += RATE / 20) {
      const ms = 1000 * end / RATE, heard = samples.subarray(Math.max(0, end - n), end);
      window.set(heard, n - heard.length);
      out.push({ ms, note: null, ...e.hear(read(window, RATE, e.near(), e.rang()), ms) });
    }
    return out;
  };
  return { PARTIALS, tone, hiss, sound, pluck, strings, listen };
})(); 0"""


def ready(browser) -> None:
    browser.js(SOURCE.read_text(encoding="utf-8") + ";0", said="tuner_pitch.js")
    browser.js(MADE, said="window.made")


def heard(browser, script: str) -> Any:
    return json.loads(browser.js(f"JSON.stringify((() => {{ {script} }})())"))


# --- the page, with a microphone stood in for ---------------------------------------------------------------------

# Chromium lets a page that holds a real microphone sound without a press; a stand-in's page needs the switch.
ARGS = ("--autoplay-policy=no-user-gesture-required",)

# In the page before its own scripts: ``navigator.mediaDevices.getUserMedia`` gives a steady string of ``mic.hertz``
# (``mic.tone.frequency`` and ``mic.loud.gain`` change it), fails with the DOMException ``mic.fail`` names, or waits for
# ``mic.answer()`` while ``mic.hold``. ``mic.asked`` counts the questions, ``mic.open`` the microphones open now,
# ``mic.most`` the most there ever were at once. ``clock.ahead`` moves the page's clock on; ``shown(false)`` hides the
# page as another tab in front does. What the policy refused is in ``refused``.
MICROPHONE = """(() => {
  window.refused = [];
  document.addEventListener("securitypolicyviolation",
    (e) => refused.push(e.effectiveDirective + " " + e.blockedURI), true);
  const mic = window.mic = { asked: 0, open: 0, most: 0, hertz: 110, fail: "", hold: false, waiting: [] };
  mic.answer = () => mic.waiting.splice(0).forEach((go) => go());
  const Sound = window.AudioContext;
  navigator.mediaDevices.getUserMedia = async (want) => {
    mic.asked++;
    mic.want = want;
    if (mic.hold) await new Promise((go) => mic.waiting.push(go));
    if (mic.fail) throw new DOMException("stood in for", mic.fail);
    const sound = new Sound(), out = sound.createMediaStreamDestination();
    mic.loud = new GainNode(sound, { gain: 0.1 });
    mic.tone = new OscillatorNode(sound, { frequency: mic.hertz, type: "triangle" });
    mic.tone.connect(mic.loud).connect(out);
    mic.tone.start();
    const track = mic.track = out.stream.getAudioTracks()[0], stop = track.stop.bind(track);
    mic.most = Math.max(mic.most, ++mic.open);
    track.stop = () => {
      if (track.readyState === "live") mic.open--;
      stop();
      sound.close();
    };
    return out.stream;
  };
  const now = performance.now.bind(performance);
  window.clock = { ahead: 0 };
  performance.now = () => now() + clock.ahead;
  window.shown = (is) => {
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => (is ? "visible" : "hidden") });
    Object.defineProperty(document, "hidden", { configurable: true, get: () => !is });
    document.dispatchEvent(new Event("visibilitychange"));
  };
})();
"""


def tuner(browser, url: str, before: str = "") -> None:
    """The tuner at ``url`` in ``browser`` with the stand-in microphone; ``before``, a script more, run after it and
    before the page's own."""
    browser.send("Page.addScriptToEvaluateOnNewDocument", source=MICROPHONE + before)
    browser.open(url)


def state(browser) -> str:
    """What the page says it does: ``html[data-tuner]`` (tuner.js)."""
    return browser.js("document.documentElement.dataset.tuner")
