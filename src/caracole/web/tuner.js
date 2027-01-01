// caracole serve's tuner (tuner_page.py): it opens the microphone, has tuner_pitch.js (window.caracolePitch) hear it 20
// times a second, and shows the note, which way it is off, in words, and the sound itself going up and down between the
// notes beside that one, its last seconds behind it.
//
// The microphone is asked for as the page opens, and as it is: no echo cancelling, noise suppression or automatic gain,
// each of which bends a held note. Its sound goes through two high-passes (a room's rumble, lower than any string,
// drowns what repeats) into an analyser and no further: nothing sounds, nothing is recorded or sent. It is closed as
// the page is hidden or left, and after 2 minutes with no note, and opened again as the page is shown again, but never
// one refused; one allowed once the page is hidden or left is closed at once, so that there is one open at most and
// none unseen.
//
// <html data-tuner> says where the page stands, for tuner.css and the tests. It listens: waiting (no note), dumb (not
// the faintest sound: a microphone muted), low, near (close enough, not yet for long enough), high, tuned, last (the
// note that died away). It doesn't yet: starting, asking. It doesn't, and says why, with Listen: refused, none, busy,
// gone, press (the browser wants a press first), quiet (the 2 minutes); and insecure, where no press would do.
//
// The address's fragment is the sheet's, read as text: from (the way back, within caracole's own origin), tuning, and
// theme, which the page's head has read.
(() => {
  "use strict";
  const { size, detector, ear } = window.caracolePitch;
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const asked = new URLSearchParams(location.hash.slice(1));
  const put = (at, text) => {
    const node = typeof at === "string" ? $(at) : at;
    if (node.textContent !== text) node.textContent = text;
  };

  // --- the sheet it was opened from ---

  const tuning = (asked.get("tuning") || "").slice(0, 60);
  put("tuning-now", tuning);
  $("tuning").hidden = !tuning;
  const flats = /[A-G]b|\b[a-g]b\b/.test(tuning) || /half[- ]step down/i.test(tuning);
  const NAMES = (flats ? "C Db D Eb E F Gb G Ab A Bb B" : "C C# D D# E F F# G G# A A# B").split(" ");

  // The ‹: back in the history, where the sheet is as it was left, when it was opened from one in this tab; else the
  // sheet's address, or the library. A Back that takes the page nowhere within LEAVE ms follows the link.
  const LEAVE = 500;
  const from = (() => {
    try {
      const url = new URL(asked.get("from") || "/", location.origin);
      return url.origin === location.origin ? url.href : null;
    } catch (err) {
      return null;
    }
  })();
  const plain = (e) => e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey;
  const back = $("back");
  if (from) back.href = from;
  let leaving = false, going = false;
  const goes = () => { going = true; };
  back.addEventListener("click", (e) => {
    if (!plain(e)) return;
    if (leaving) {
      e.preventDefault();  // pressed again on the way
      return;
    }
    back.classList.add("pressed");
    if (!from || !asked.get("from") || history.length < 2) return;
    e.preventDefault();
    leaving = true;
    going = false;
    window.addEventListener("beforeunload", goes, { once: true });
    history.back();
    setTimeout(() => {
      window.removeEventListener("beforeunload", goes);
      leaving = false;
      if (!going) location.assign(back.href);
    }, LEAVE);
  });

  // --- what it shows ---

  const WORDS = { low: "Too low", near: "", high: "Too high", tuned: "In tune", waiting: "Play a note",
                  dumb: "No sound from the microphone", starting: "" };
  // Drawn (tuner.html's blanks for them): before the words, the way the string is to go, up or down, or a tick; beside
  // the letter, its sharp or its flat.
  const WAYS = { low: "M12 19V5M6 11l6-6 6 6", high: "M12 5v14M6 13l6 6 6-6", tuned: "M5 12.5l4.6 4.6L19 7.5" };
  const MARKS = { "#": "M7 3v23M13.5 2v23M2.5 10.5l15-2.4M2.5 19.4l15-2.4",
                  b: "M5 2v23.5c5-2.2 10-5.6 10-10 0-4.6-6.6-5.2-10-1.2" };
  const MESSAGES = {  // why it doesn't listen, and a line more
    asking: ["Allow the microphone", "The tuner hears your instrument through it. Nothing is recorded or sent."],
    refused: ["Microphone not allowed",
      "Allow it in the browser's settings for this page or, in the app, in Android's settings for caracole."],
    none: ["No microphone found", "Connect one, then press Listen."],
    busy: ["Microphone didn't open", "Another app may be using it."],
    gone: ["Microphone went away", "Connect it again, then press Listen."],
    press: ["Ready to listen", "Press Listen to start."],
    quiet: ["Stopped listening", "There was no note for 2 minutes."],
    insecure: ["No microphone here", "Browsers give it only to a page at a safe address. On a phone, use the caracole " +
      "app. On the computer caracole runs on, open "],
  };
  const TOLD = 2000;  // ms at least between two things said to a screen reader
  let told = 0;

  // The chart (tuner.html's drawings, their heights in cents, high up): the sound at NOW, moving from one reading to the
  // next as they come, and the readings before it to its left, READINGS of them, in a line with no corners: each is the
  // bend between the middles of the two it is between. A note struck again goes on where the one before it stopped, and
  // no line joins two readings no string slides between. At its right an equalizer's bars, one every BAR cents, from the
  // edge: those NEAR the sound reach out for it, the one at its height to the sound itself.
  const EVERY = 50;  // ms from one reading to the next
  const EDGE = 135;  // cents from the note's line to the chart's top, as its viewBox has it
  const NOW = 58;  // where the sound stands, of the 100 it is wide
  const BAR = 5;  // cents from one of the equalizer's bars to the next
  const NEAR = 12;  // cents from the sound, where a bar reaches out a third as far as the one at it
  const REST = 3.5;  // how long a bar is at rest, of the same 100
  const WHOLE = 8;  // and the one on a note's line
  const RISE = 45, FALL = 110;  // ms: how soon the bars come out for a sound, and go back once it has gone
  const READINGS = 80;  // 4 seconds
  const SLIDE = 60;  // cents from one reading to the next: more is another note
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let pitches = [];  // in cents, the oldest first; null where the sound had stopped
  let stopped = false;
  let centre = 0;  // the note's own, on the chart's middle line
  let came = 0;  // when the newest did
  let over = 0;  // the sound, in cents over the note's line
  let out = 0;  // how far the bars have come out for it: 0 at rest, 1 all the way
  let drew = 0;  // when the chart was last drawn
  let frame = 0;
  const bars = () => {
    let drawn = "";
    for (let at = BAR - EDGE; at < EDGE; at += BAR) {
      const long = REST + out * (100 - NOW - REST) * Math.exp(-(((at - over) / NEAR) ** 2));
      drawn += `M${(100 - Math.max(long, at % 100 ? 0 : WHOLE)).toFixed(1)} ${-at}H100`;
    }
    $("bars").setAttribute("d", drawn);
    // Their light is about the sound, and as wide as they are long: none at rest.
    $("loud").setAttribute("gradientTransform", `translate(0 ${out ? -over : 9 * EDGE}) scale(1 ${out || 1})`);
  };
  const joined = (one, next) => one !== null && next !== null && Math.abs(next - one) <= SLIDE;
  const redraw = () => {
    if (!frame) frame = requestAnimationFrame(draw);
  };
  const draw = () => {
    frame = 0;
    const time = performance.now();
    const last = pitches.length - 1;
    // With less motion asked for the bars stay at rest and the dot moves alone.
    const to = last < 0 || stopped || still.matches ? 0 : 1;
    out += (to - out) * (1 - Math.exp(-Math.min(20, time - drew) / (to ? RISE : FALL)));
    if (Math.abs(to - out) < .01) out = to;
    drew = time;
    if (out !== to) redraw();
    if (last < 0) {
      bars();
      return;
    }
    const along = still.matches ? 1 : Math.min(1, (time - came) / EVERY);
    const before = last ? pitches[last - 1] : null;
    const now = joined(before, pitches[last]) ? before + (pitches[last] - before) * along : pitches[last];
    const heard = pitches.slice(0, -1).concat(now);
    const at = (i) => [i === last ? NOW : NOW - (last - 1 - i + along) * NOW / READINGS, centre - heard[i]];
    const spot = (x, y) => `${x.toFixed(2)} ${y.toFixed(1)}`;
    let line = "";
    heard.forEach((pitch, i) => {
      if (pitch === null) return;
      const [x, y] = at(i);
      if (!i || !joined(heard[i - 1], pitch)) line += `M${spot(x, y)}`;
      else if (i === last || !joined(pitch, heard[i + 1])) line += `L${spot(x, y)}`;
      else {
        const [nextX, nextY] = at(i + 1);
        line += `Q${spot(x, y)} ${spot((x + nextX) / 2, (y + nextY) / 2)}`;
      }
    });
    $("trail").setAttribute("d", line);
    over = Math.max(-EDGE, Math.min(EDGE, now - centre));
    $("dot").style.transform = `translateY(${-50 * over / EDGE}%)`;
    bars();
    if (along < 1) redraw();
  };
  const plot = (note) => {
    if (!note && drew && !pitches.length) return;  // at rest already
    if (note) {
      if (stopped) pitches.push(null);
      pitches.push(100 * note.note + note.cents);
      pitches = pitches.slice(-READINGS - 2);
      centre = 100 * note.note;
      came = performance.now();
    } else pitches = [];
    stopped = false;
    redraw();
  };

  const is = (state) => {
    if (root.dataset.tuner !== state) root.dataset.tuner = state;
  };
  const nameOf = (note) => [NAMES[note % 12], String(Math.floor(note / 12) - 1)];
  let stood = null;  // the note it stood at last
  const show = (note, state) => {
    const [name, octave] = note ? nameOf(note.note) : ["", ""];
    put("letter", name.slice(0, 1));
    put("sharp", name.slice(1));
    put("octave", octave);
    $("mark").setAttribute("d", MARKS[name.slice(1)] || "");
    // Close enough, but not yet for long enough, is neither too low nor in tune: the words it had stay, dimmed.
    if (state !== "near" || note.note !== stood) {
      put("words", WORDS[state]);
      $("way").setAttribute("d", WAYS[state] || "");
    }
    stood = note && note.note;
    if (note) {
      for (const [id, one] of [["above", note.note + 1], ["here", note.note], ["below", note.note - 1]]) {
        nameOf(one).forEach((text, i) => put($(id).children[i], text));
      }
    }
    plot(note);
    is(state);
  };
  const say = (state) => {
    const [title, line] = MESSAGES[state] || ["", ""];
    $("face").hidden = Boolean(title);
    $("off").hidden = !title;
    $("listen").hidden = state === "asking" || state === "insecure";
    put("title", title);
    put("message", line);
    put("said", title && `${title}. ${line}`);
    if (title) is(state);
    else show(null, state);
  };
  const tell = (now) => {
    const state = root.dataset.tuner;
    const off = { low: "too low", high: "too high", tuned: "in tune" }[state];
    const text = off ? $("note").textContent + ", " + off : state === "dumb" ? WORDS.dumb : "";
    if (!text || now - told < TOLD || $("said").textContent === text) return;
    told = now;
    put("said", text);
  };

  // --- the microphone ---

  const QUIET = 120000;  // ms without a note, and it stops listening
  const HELD = 1500;  // ms the sound doesn't run: the browser wants a press first
  const DUMB = 3000;  // ms of not the faintest sound
  const ASKING = 1000;  // ms for a microphone allowed before to open: any longer, and the browser is asking
  const RUMBLE = 30;  // hertz: what is lower is no note
  const AS_IT_IS = { echoCancellation: false, noiseSuppression: false, autoGainControl: false };
  const WHY = { NotAllowedError: "refused", SecurityError: "refused", NotFoundError: "none" };
  const hears = ear();
  let turn = 0;  // one more each time it starts or stops: what comes after its turn is closed
  let pending = false;  // the microphone is asked for
  let mic = null;  // the one open: its stream, its context and nodes, and when it last ran, sounded and gave a note
  let again = false;  // closed as the page was hidden or left, or before then by itself: to open as it is shown

  const shut = (stream) => stream.getTracks().forEach((track) => track.stop());
  const stop = (state) => {
    turn++;
    pending = false;
    if (mic) {
      clearInterval(mic.timer);
      shut(mic.stream);
      if (mic.context) mic.context.close().catch(() => {});
      if (mic.lock) mic.lock.release().catch(() => {});
      mic = null;
    }
    hears.forget();
    say(state);
  };

  const hear = () => {
    const now = performance.now();
    if (mic.context.state === "running") mic.ran = now;
    else if (now - mic.ran > HELD) stop("press");
    if (!mic || mic.ran !== now) return;
    mic.analyser.getFloatTimeDomainData(mic.samples);
    const reading = mic.read(mic.samples, mic.context.sampleRate, hears.near(), hears.rang());
    const note = hears.hear(reading, now);
    if (reading.level) mic.sounded = now;
    if (note && note.ringing) mic.noted = now;
    if (now - mic.noted > QUIET) stop("quiet");
    else if (!note) show(null, now - mic.sounded > DUMB ? "dumb" : "waiting");
    else if (!note.ringing) {  // as it was, dimmed, its bars at rest
      if (!stopped) redraw();
      stopped = true;
      is("last");
    }
    else show(note, note.tuned ? "tuned" : ["low", "near", "high"][note.side + 1]);
    tell(now);
  };

  const listen = (stream) => {
    const mine = mic = { stream };
    const track = stream.getAudioTracks()[0];
    track.addEventListener("ended", () => {
      if (mic === mine) stop("gone");
    });
    const has = track.getSettings();
    // Some Androids take them only once the microphone is open.
    if (Object.keys(AS_IT_IS).some((name) => has[name])) track.applyConstraints(AS_IT_IS).catch(() => {});
    try {
      const context = mic.context = new AudioContext({ latencyHint: "interactive" });
      const pass = () => new BiquadFilterNode(context, { type: "highpass", frequency: RUMBLE, Q: -3.01 });
      mic.source = context.createMediaStreamSource(stream);  // held: one let go of falls silent in Firefox
      mic.analyser = new AnalyserNode(context, { fftSize: size(context.sampleRate) });
      [mic.source, pass(), pass(), mic.analyser].reduce((one, next) => one.connect(next));
      context.resume().catch(() => {});  // never awaited: where the browser wants a press, it never answers
    } catch (err) {
      stop("busy");
      return;
    }
    mic.samples = new Float32Array(mic.analyser.fftSize);
    mic.read = detector(mic.analyser.fftSize);
    mic.ran = mic.sounded = mic.noted = performance.now();
    mic.timer = setInterval(hear, EVERY);
    say("waiting");
    put("said", WORDS.waiting);
    if (navigator.wakeLock) {
      navigator.wakeLock.request("screen").then((lock) => {
        if (mic === mine) mic.lock = lock;
        else lock.release().catch(() => {});
      }, () => {});
    }
  };

  const start = async () => {
    const mine = ++turn;
    pending = true;
    again = false;
    say("starting");
    const slow = setTimeout(() => {  // allowed before, it opens sooner
      if (mine === turn) say("asking");
    }, ASKING);
    let stream = null, failed = "";
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: AS_IT_IS });
    } catch (err) {
      failed = WHY[err.name] || "busy";
    }
    clearTimeout(slow);
    if (mine !== turn) {
      if (stream) shut(stream);
      return;
    }
    pending = false;
    if (!stream) stop(failed);
    else if (document.visibilityState !== "hidden") listen(stream);
    else {
      shut(stream);
      again = true;
    }
  };

  const shown = () => {
    if (again && document.visibilityState !== "hidden") start();
  };
  const left = (open) => {  // one closed by itself opens again too: you come back to tune
    if (!open && !["quiet", "gone", "busy"].includes(root.dataset.tuner)) return;
    stop("starting");
    again = true;
  };
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "hidden") shown();
    else left(mic);  // one only asked for is left: Android's question hides the page
  });
  window.addEventListener("pagehide", () => {
    going = true;
    left(mic || pending);
  });
  window.addEventListener("pageshow", () => {
    leaving = false;
    back.classList.remove("pressed");
    shown();
  });
  $("listen").addEventListener("click", start);

  if (!window.isSecureContext || !navigator.mediaDevices) {
    say("insecure");
    const here = document.createElement("a");
    here.href = `http://127.0.0.1${location.port && ":" + location.port}/tuner${location.hash}`;
    here.textContent = here.host + "/tuner";
    here.addEventListener("click", (e) => {
      if (!plain(e)) return;
      e.preventDefault();
      location.replace(here.href);  // in this page's place, so that its ‹ is at the sheet
    });
    $("message").append(here, ".");
    put("said", `${$("title").textContent}. ${$("message").textContent}`);
  } else if (document.visibilityState === "hidden") {
    say("starting");
    again = true;
  } else {
    start();
  }
})();
