// What note a microphone hears, for the tuner's page (tuner_page.py, tuner.js): window.caracolePitch. Numbers in,
// numbers out: no DOM, no audio, nothing stored (docs/superpowers/specs/2026-12-31-tuner-design.md says how each
// figure below was chosen, on recordings of real strings).
//
// size(rate) -> how many samples to read at once: a power of 2, about 0.17 s of them.
//
// detector(size) -> read(samples, rate, ringing, rang) -> { hertz, clear, level, own }: the pitch of one window of
// ``size`` samples, by McLeod's method (P. McLeod, G. Wyvill, "A smarter way to find pitch", 2005). ``clear`` (0 to
// 1) is how much the sound repeats itself, ``level`` its RMS, ``own`` that of the note alone. ``ringing``, the pitch
// of the note already sounding (0: none), is kept to while the sound still repeats at it: as a string dies away its
// octave often outlasts it, and a hum outlasts both. ``rang``, the pitches of the strings heard lately, the newest
// last, may ring on under another: two a fourth apart repeat together two octaves under the upper one, a low note
// nobody played. So each is taken out of a sound that may hold two.
//
// ear() -> hear(reading, now) -> { note, cents, side, tuned, ringing } or null: the readings made steady enough to
// look at. ``note`` is a MIDI number (69 the A above middle C); ``side`` -1 when it is too low, 1 too high, 0 close
// enough to be in tune, which ``tuned`` says once it has stayed so; ``ringing`` false while the last note is only
// remembered; null with nothing to show. ``near()`` and ``rang()`` are what to hand the detector's next reading.

(() => {
  "use strict";

  const A4 = 440;  // hertz, always: the owner's word of 2026-12-31, and nothing may set another
  const LOWEST = 27, HIGHEST = 4400;  // hertz: below a five-string bass's low B, above a piccolo's top C
  const FIRST = 0.9;  // the first repeat this close to the best one is the period (McLeod's k)
  const KEPT = 0.8, SHORTER = 0.98;  // the note ringing stays while it repeats this well, and no shorter one this well
  const CLEAR = 0.85;  // a note begins; a sound less clear may be two strings at once
  const LEFT = { clear: 0.75, share: 0.3 };  // what is left without a string is a note: so clear, this much of it all

  const parabola = (a, b, c) => {  // the top of the curve through three neighbours: how far from the middle, how high
    const bend = a - 2 * b + c, off = bend ? (a - c) / (2 * bend) : 0;
    return [off, b - (a - c) * off / 4];
  };
  const semitones = (hertz, from) => 12 * Math.log2(hertz / from);
  const same = (hertz, other) => Math.abs(semitones(hertz, other)) < 0.6;  // one note, a little in or out of tune

  const size = (rate) => Math.min(32768, 2 ** Math.round(Math.log2(rate * 0.17)));

  const detector = (size) => {
    const n = 2 * size;
    const cos = new Float64Array(size), sin = new Float64Array(size);
    const re = new Float64Array(n), im = new Float64Array(n), alike = new Float64Array(size);
    let count = size;  // the samples compared last
    for (let i = 0; i < size; i++) {
      cos[i] = Math.cos(2 * Math.PI * i / n);
      sin[i] = -Math.sin(2 * Math.PI * i / n);
    }

    const fft = () => {
      for (let i = 1, j = 0; i < n; i++) {
        let bit = size;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
          [re[i], re[j]] = [re[j], re[i]];
          [im[i], im[j]] = [im[j], im[i]];
        }
      }
      for (let half = 1; half < n; half *= 2) {
        const step = size / half;
        for (let start = 0; start < n; start += 2 * half) {
          for (let k = 0, t = 0; k < half; k++, t += step) {
            const a = start + k, b = a + half;
            const x = re[b] * cos[t] - im[b] * sin[t], y = re[b] * sin[t] + im[b] * cos[t];
            re[b] = re[a] - x;
            im[b] = im[a] - y;
            re[a] += x;
            im[a] += y;
          }
        }
      }
    };

    // alike[lag]: how alike the sound and itself ``lag`` samples later are, -1 to 1 (McLeod's NSDF), from the
    // autocorrelation that two FFTs give. Returns the sound's RMS.
    const compare = (samples) => {
      count = samples.length;
      re.fill(0);
      im.fill(0);
      re.set(samples);
      fft();
      for (let i = 0; i < n; i++) {
        re[i] = re[i] * re[i] + im[i] * im[i];
        im[i] = 0;
      }
      fft();
      let both = 2 * re[0] / n;
      for (let lag = 0; lag < count; lag++) {
        alike[lag] = both > 1e-12 ? 2 * re[lag] / n / both : 0;
        both -= samples[lag] ** 2 + samples[count - 1 - lag] ** 2;
      }
      return Math.sqrt(re[0] / n / count);
    };

    // The top of each hill above zero past the one at lag 0, from lag ``from`` to ``to``: where (between two samples:
    // a whistle's period is a dozen of them) and how high.
    const hills = (from, to) => {
      const tops = [];
      let lag = 1, top = 0;
      const keep = () => {
        const [off, high] = parabola(alike[top - 1], alike[top], alike[top + 1]);
        if (top >= from) tops.push({ lag: top + off, high });
      };
      while (lag < to && alike[lag] > 0) lag++;
      for (; lag < to; lag++) {
        if (alike[lag] > 0) {
          const peak = alike[lag] > alike[lag - 1] && alike[lag] >= alike[lag + 1];
          if (peak && (!top || alike[lag] > alike[top])) top = lag;
        } else if (top) {
          keep();
          top = 0;
        }
      }
      if (top) keep();
      return tops;
    };

    // The period to a hundredth of a sample: 2, 4, 8… periods on, where the same error counts that much less.
    const refined = (period) => {
      for (let times = 1; ;) {
        const more = Math.min(times * 2, Math.floor(count / 2 / period));
        if (!(more > times)) return period;
        let lag = Math.round(period * more);
        for (let i = 0; i < 6 && alike[lag + 1] > alike[lag]; i++) lag++;
        for (let i = 0; i < 6 && alike[lag - 1] > alike[lag]; i++) lag--;
        if (alike[lag] < 0.5 || alike[lag] < alike[lag - 1] || alike[lag] < alike[lag + 1]) return period;
        period = (lag + parabola(alike[lag - 1], alike[lag], alike[lag + 1])[0]) / more;
        times = more;
      }
    };

    const pick = (samples, rate, ringing) => {
      const level = compare(samples);
      const tops = hills(Math.floor(rate / HIGHEST), Math.min(count - 2, Math.ceil(rate / LOWEST)));
      const best = Math.max(0, ...tops.map((top) => top.high));
      const first = (share) => tops.find((top) => top.high >= share * best);
      let top = first(FIRST);
      if (!top) return { hertz: 0, clear: 0, level };
      if (ringing) {
        const near = (one) => same(rate / one.lag, ringing) && one.high >= KEPT * best;
        top = tops.find((one) => near(one) || one.high >= SHORTER * best && tops.some(near)) || top;
      }
      return { hertz: rate / refined(top.lag), clear: Math.min(1, top.high), level };
    };

    // The sound with the string of this period taken out: from each sample the one a period later (where that falls
    // between two, a share of each). All its partials go at once, and of another string only those the two share.
    const without = (samples, period) => {
      const whole = Math.floor(period), part = period - whole;
      const left = new Float32Array(Math.max(0, samples.length - whole - 1));
      for (let i = 0; i < left.length; i++) {
        left[i] = samples[i] - (1 - part) * samples[i + whole] - part * samples[i + whole + 1];
      }
      return left;
    };

    // Two strings together repeat more slowly than either, or hardly at all. So where the note ringing isn't read
    // clearly, nor the string shown last (struck again), each string heard lately is taken out in turn. What is left is
    // the note when it is higher than what was read, or that was unclear; and only when, with that one taken out
    // instead, the string is still there, or its octave, which outlasts it.
    return (samples, rate, ringing, rang = []) => {
      let one = pick(samples, rate, ringing), sound = samples;
      const { level } = one;
      let own = level;
      for (const [i, old] of rang.entries()) {
        const sure = one.clear >= CLEAR;
        if (sure && same(one.hertz, ringing) || i === rang.length - 1 && same(one.hertz, old)) break;
        const left = without(sound, rate / old), its = pick(left, rate, ringing), again = same(its.hertz, one.hertz);
        if (its.clear < LEFT.clear || its.level < LEFT.share * level) continue;
        if (sure && !again && its.hertz < one.hertz && !same(its.hertz, ringing)) continue;
        const back = pick(without(sound, rate / its.hertz), rate, old).hertz;
        if (!same(back, old) && !same(back, 2 * old)) continue;
        sound = left;
        if (sure && again) continue;
        one = its;
        own = its.level / Math.SQRT2;  // about: taking a string out makes some partials louder, others fainter
      }
      return { ...one, level, own };
    };
  };

  const START = { clear: CLEAR, level: 0.0015 };  // a note begins: about 55 dB at a phone's microphone
  const GOES_ON = { clear: 0.75, level: 0.0005 };  // and rings on
  const AGREE = 3;  // readings in a row, of one pitch, before a note is shown
  const STRUCK = 1.5;  // times the level of a moment ago: struck anew, so no longer the note ringing
  const UNSTRUCK = { level: 0.004, share: 0.25 };  // a note that comes with no strike (slurred, sung) is this loud, and
  // this much of the loudest of the last 3 s: fainter, it is a hum, or what a string leaves as it dies away
  const OPENING = 10;  // readings: the microphone's first window fills, and the level rises with nothing struck
  const GAP = 200, REMEMBERED = 3000;  // ms without a reading: the note no longer rings; it is forgotten
  const STRINGS = 3;  // the last notes shown: the one ringing, and two that may ring on under it
  const IN_TUNE = 3, OUT_OF_TUNE = 5, SETTLED = 300;  // cents, cents, ms

  const ear = () => {
    let shown = null, last = 0, at = 0, run = [], recent = [], levels = [], strings = [], slow = null, since = null;

    const struck = () => levels.length >= OPENING &&
      levels[levels.length - 1] >= STRUCK * Math.min(...levels.slice(-6));
    const forget = () => {
      shown = null;
      levels = [];
      strings = [];
      last = 0;
      run = [];
      recent = [];
      since = null;
      slow = null;
    };
    const median = (list) => [...list].sort((a, b) => a - b)[list.length >> 1];

    // The One Euro filter (G. Casiez, N. Roussel, D. Vogel, 2012): still while the pitch is, quick once it moves.
    const steady = (value, seconds) => {
      const share = (cutoff) => 1 / (1 + 1 / (2 * Math.PI * cutoff * seconds));
      if (!slow) slow = { value, speed: 0 };
      else {
        slow.speed += share(1) * ((value - slow.value) / seconds - slow.speed);
        slow.value += share(0.5 + 5 * Math.abs(slow.speed)) * (value - slow.value);
      }
      return slow.value;
    };

    const hear = ({ hertz, clear, level, own = level }, now) => {
      if (level || levels.length) levels = [...levels.slice(-59), level];  // 3 s of them, from the first sound
      strings = strings.filter((one) => now - one.at < REMEMBERED);
      const other = !same(hertz, last);
      const needs = other ? START : GOES_ON;
      const again = other && run.length && Math.abs(semitones(hertz, run[run.length - 1])) < 0.3;
      const stray = other && !again && !struck() &&
        own < Math.max(UNSTRUCK.level, UNSTRUCK.share * Math.max(...levels));
      if (!hertz || clear < needs.clear || own < needs.level || stray) run = [];
      else run = again ? [...run, hertz] : [hertz];
      if (run.length < (other ? AGREE : 1)) {
        if (shown && now - at > GAP) {
          last = 0;
          since = null;
          shown = now - at > REMEMBERED ? null : { ...shown, tuned: false, ringing: false };
        }
        return shown;
      }
      if (other) {
        recent = run.slice(0, -1);
        slow = null;
        since = null;
      }
      run = [];
      const seconds = Math.min(0.5, Math.max(0.01, (now - at) / 1000));
      last = hertz;
      at = now;
      strings = [...strings.filter((one) => !same(one.hertz, hertz)), { hertz, at }].slice(-STRINGS);
      recent = [...recent.slice(-2), hertz];
      const pitch = 69 + steady(semitones(median(recent), A4), seconds);
      const note = shown && Math.abs(pitch - shown.note) < 0.55 ? shown.note : Math.round(pitch);
      const cents = 100 * (pitch - note);
      const near = Math.abs(cents) <= (shown && shown.tuned && shown.note === note ? OUT_OF_TUNE : IN_TUNE);
      if (!near || (shown && shown.note !== note)) since = null;
      if (near && since === null) since = now;
      shown = { note, cents, side: near ? 0 : Math.sign(cents), tuned: near && now - since >= SETTLED, ringing: true };
      return shown;
    };

    const near = () => (last && !struck() ? last : 0);
    const rang = () => strings.map((one) => one.hertz);

    return { hear, near, rang, forget };
  };

  window.caracolePitch = Object.freeze({ size, detector, ear });
})();
