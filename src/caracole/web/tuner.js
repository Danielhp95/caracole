// caracole serve's tuner (tuner_page.py): it opens the microphone, has tuner_pitch.js (window.caracolePitch) hear it 20
// times a second, and shows the note, which side of it the sound is and how far, on one fixed scale.
//
// The microphone is asked for as the page opens, and as it is: no echo cancelling, noise suppression or automatic gain,
// each of which bends a held note. Its sound goes through two high-passes (a room's rumble, lower than any string,
// drowns what repeats) into an analyser and no further: nothing sounds, nothing is recorded or sent. It is closed as
// the page is hidden or left, opened again as it is shown, and closed for good after 2 minutes with no note; one
// allowed once the page is hidden or left is closed at once, so that there is one open at most and none unseen.
//
// <html data-tuner> says where the page stands, for tuner.css and the tests. It listens: waiting (no note), dumb (not
// the faintest sound: a microphone muted), low, near (close enough, not yet for long enough), high, tuned, last (the
// note that died away). It doesn't yet: starting, asking. It doesn't, and says why, with Listen: refused, none, busy,
// gone, press (the browser wants a press first), quiet (the 2 minutes); and insecure, where no press would do.
//
// The address's fragment is the sheet's, read as text: from (the way back, within caracole's own origin), tuning, and
// theme, which the page's head has read. What A is stays in the browser (localStorage).
(() => {
  "use strict";
  const { size, detector, ear } = window.caracolePitch;
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const asked = new URLSearchParams(location.hash.slice(1));
  const put = (id, text) => {
    if ($(id).textContent !== text) $(id).textContent = text;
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

  // --- what A is ---

  const A = { least: 415, most: 466, kept: "caracole-tuner-a" };
  let a4 = 440;
  try {
    const kept = Number(localStorage.getItem(A.kept));
    if (Number.isInteger(kept) && kept >= A.least && kept <= A.most) a4 = kept;
  } catch (err) { /* no storage: 440 each time */ }
  const setA = (hertz) => {
    a4 = Math.min(A.most, Math.max(A.least, hertz));
    put("a-now", a4 + " Hz");
    $("a-down").setAttribute("aria-disabled", String(a4 === A.least));
    $("a-up").setAttribute("aria-disabled", String(a4 === A.most));
  };
  const stepA = (by) => {
    setA(a4 + by);
    try {
      localStorage.setItem(A.kept, String(a4));
    } catch (err) { /* for this visit, then */ }
  };
  $("a-down").addEventListener("click", () => stepA(-1));
  $("a-up").addEventListener("click", () => stepA(1));
  setA(a4);

  // --- what it shows ---

  const WORDS = { low: "Too low", near: "", high: "Too high", tuned: "✓ In tune", waiting: "Play a note",
                  dumb: "No sound from the microphone", starting: "" };
  const MESSAGES = {
    asking: "Allow the microphone, so that caracole can hear your instrument.",
    refused: "caracole isn't allowed to use the microphone. Allow it in the browser's settings for this page or, in " +
      "the app, in Android's settings for caracole.",
    none: "No microphone found.",
    busy: "The microphone didn't open. Another app may be using it.",
    gone: "The microphone went away.",
    press: "Press Listen to start.",
    quiet: "No note for 2 minutes, so the tuner stopped listening.",
    insecure: "Browsers give the microphone only to a page at a safe address. On a phone, use the caracole app. On the " +
      "computer caracole runs on, open ",
  };
  const TOLD = 2000;  // ms at least between two things said to a screen reader
  let told = 0;

  const is = (state) => {
    if (root.dataset.tuner !== state) root.dataset.tuner = state;
  };
  const show = (note, state) => {
    const name = note ? NAMES[note.note % 12] : "–";
    const cents = note ? Math.round(note.cents) : 0;
    put("letter", name[0]);
    put("sharp", name.slice(1));
    put("octave", note ? String(Math.floor(note.note / 12) - 1) : "");
    put("words", WORDS[state]);
    put("cents", note ? (cents < 0 ? "−" : cents > 0 ? "+" : "") + Math.abs(cents) + (Math.abs(cents) === 1 ? " cent" : " cents") : "");
    if (note) $("hand").style.transform = `translateX(${Math.max(-50, Math.min(50, note.cents))}%)`;
    is(state);
  };
  const say = (state) => {
    const message = MESSAGES[state] || "";
    $("face").hidden = Boolean(message);
    $("off").hidden = !message;
    $("listen").hidden = state === "asking" || state === "insecure";
    put("message", message);
    put("said", message);
    if (message) is(state);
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

  const EVERY = 50;  // ms from one reading to the next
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
  let again = false;  // closed because the page was hidden or left: to open as it is shown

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
    const reading = mic.read(mic.samples, mic.context.sampleRate, hears.near());
    const note = hears.hear(reading, now, a4);
    if (reading.level) mic.sounded = now;
    if (note && note.ringing) mic.noted = now;
    if (now - mic.noted > QUIET) stop("quiet");
    else if (!note) show(null, now - mic.sounded > DUMB ? "dumb" : "waiting");
    else if (!note.ringing) is("last");  // as it was, dimmed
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
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "hidden") shown();
    else if (mic) {  // one only asked for is left: Android's question hides the page
      stop("starting");
      again = true;
    }
  });
  window.addEventListener("pagehide", () => {
    going = true;
    if (!mic && !pending) return;
    stop("starting");
    again = true;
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
  } else if (document.visibilityState === "hidden") {
    say("starting");
    again = true;
  } else {
    start();
  }
})();
