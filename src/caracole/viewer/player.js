(() => {
  "use strict";
  // The song's recording on its sheet: its sound, the controls at the window's foot, and its beats, a cell each, the
  // one sounding lit (docs/superpowers/specs/2026-12-27-play-the-recording-design.md). On a sheet's page alone
  // (page.py: after hold.js, before viewer.js, which attaches it and lights the sheet by it), and only as caracole
  // serve or the Android app's server sent the page, with the recording in its empty place (#recording,
  // web/recording.py): a page from its file holds null there and shows nothing of this.
  //
  // The clock is the audio element's own (currentTime), and nothing is counted beside it, so nothing drifts: the beat
  // lit is the last one heard at or before it, however uneven the beats are. It is read every frame from SOON ms before
  // the next beat, second or change of the sheet's (host.frame), and in between only while the page moves: a frame for
  // each of the screen's, the whole song long, is a phone's battery. Nothing is loaded until Play is pressed, and
  // nothing stays loaded once it is closed.
  //
  // The beats stand in two rows, the one being played over the next; at its end the next takes its place and the one
  // after it shows. A row holds whole bars: as many of the song's usual length as go into ROOM's beats, an even number
  // of them where there is more than one. A bar that doesn't fit begins the next row, one longer than a row is cut, so a
  // bar of 2 or 5 among 4s moves none of the others out of its place. A cell names its chord where the chord or a bar
  // begins, as a chart does, and holds a dot otherwise; the chord sounding is washed over all its beats. A song that is
  // a chart itself needs none of it (host.charted): its own cells light.
  //
  // In the app a recording may be on the computer alone (``recording.from``, its name): the app's server gets it as it
  // is first asked for the sound, and answers then. Until it sounds the player says where it is coming from, in the
  // beats' place, and where it doesn't come, that; ▶ asks again.
  //
  // window.caracolePlayer (frozen):
  //   attach(recording, host)  the player of what #recording holds, or null where there is nothing this browser can
  //                            play. It fills #player and answers its buttons; the page's own script opens it.
  //     host.charted           true where the sheet's own cells show every beat: no rows
  //     host.name(chord)       a chord as the sheet names it now: one of recording.chords' (the page's chord by its
  //                            index, or [root, suffix])
  //     host.changed(state)    "playing", "paused" or "closed", as it becomes so
  //     host.sized()           its height changed (--player on <html>, 0 while closed: what stands on it moves)
  //     host.frame(ms, beat, chord, sought)  where the song is, at every look at the clock and at every move; beat its
  //                            index in recording.beats, -1 before the first or with none known; chord as name's, null
  //                            for none; sought true where it was gone to, not played to. It answers with the ms the
  //                            sheet next changes at by itself, ms or less for the very next frame
  //   open()      played from its start, from a press (a browser lets no page begin a sound by itself)
  //   stand(ms)   opened there, paused: nothing loaded before ▶
  //   toggle()    paused, or on from there
  //   close()     silent, its place given back
  //   seek(ms)    there, playing or paused as it is
  //   now()       ms into it; length(), its ms; isOpen(), isPlaying()
  //   beats, chords  recording's, read with care: each beat's ms, and [beat, chord] from each beat it changes on
  //   beatAt(ms)  the last beat at or before ms, -1 for none
  //   redraw()    the chords named otherwise, or the window's room another
  //   look()      the page's room is another: the sheet asked (host.frame) at the next frame, not at the next change
  const doc = document.documentElement;
  const ROOM = [8, 16];  // beats a row holds at most: on a phone, and where a row is WIDE px at least
  const WIDE = 560;
  const SOON = 50;  // ms: the clock may be a frame behind, the timer that waits late, and the next frame one more on
  const GONE = "Can't reach the recording. Reload the page and try again";
  const list = (value) => (Array.isArray(value) ? value : []);
  const time = (ms) => {
    const s = Math.max(0, Math.floor(ms / 1000));
    return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
  };

  // The rows of a song whose bars begin at the beats ``bars``, of ``count`` beats, where a row holds ``room`` at most:
  // {cells, rows: [[first beat, how many], …]}.
  const rowsOf = (bars, count, room) => {
    const lengths = bars.map((beat, i) => (i + 1 < bars.length ? bars[i + 1] : count) - beat);
    const times = new Map();
    for (const n of lengths) times.set(n, (times.get(n) || 0) + 1);
    let usual = 1;
    for (const [n, many] of times) if (many > (times.get(usual) || 0) || (many === times.get(usual) && n > usual)) usual = n;
    let abreast = Math.floor(room / usual);
    if (abreast > 1) abreast -= abreast % 2;
    const cells = abreast ? abreast * usual : room;
    const rows = [];
    let from = 0, held = 0;
    const end = () => {
      if (held) rows.push([from, held]);
      from += held;
      held = 0;
    };
    for (let left of lengths) {
      if (held + left > cells) end();
      while (left > cells) {
        held = cells;
        end();
        left -= cells;
      }
      held += left;
    }
    end();
    return { cells, rows };
  };

  const attach = (recording, host) => {
    const $ = (id) => document.getElementById(id);
    const el = $("player"), strip = $("beats"), says = $("player-said"), slider = $("player-seek"), go = $("player-go");
    if (!el || !recording || typeof recording.src !== "string" || typeof recording.type !== "string") return null;
    const audio = document.createElement("audio");
    if (!audio.canPlayType(recording.type)) return null;
    audio.preload = "none";
    el.appendChild(audio);

    // What was heard, as web/follow.py writes it; read with care, as the page and the server may be of two versions.
    const heard = list(recording.beats);
    const beats = heard.length > 1 && heard.every((ms, i) => Number.isFinite(ms) && (!i || ms > heard[i - 1])) ? heard : [];
    const within = (beat) => Number.isInteger(beat) && beat >= 0 && beat < beats.length;
    const bars = beats.length ? [...new Set([0].concat(list(recording.bars).filter(within)))].sort((a, b) => a - b) : [];
    const barAt = new Set(bars);
    const chords = list(recording.chords).filter((c) => Array.isArray(c) && within(c[0])).sort((a, b) => a[0] - b[0]);
    const chordAt = beats.map(() => -1);  // each beat's chord, its index in chords
    chords.forEach(([beat], k) => chordAt.fill(k, beat));
    const chordOf = (beat) => (beat >= 0 && chordAt[beat] >= 0 ? chords[chordAt[beat]][1] : null);

    let state = "closed";
    let dragged = null;  // where the slider is held, in ms: shown at once, gone to as it is let go
    let failed = false;
    const from = typeof recording.from === "string" ? recording.from : "";
    let come = !from;
    const now = () => (state === "closed" ? 0 : audio.currentTime * 1000);
    const here = () => (dragged === null ? now() : dragged);
    const length = () => (Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : Number(recording.seconds) || 0);
    const beatAt = (ms) => {
      let low = 0, high = beats.length;  // the first beat after ms
      while (low < high) {
        const middle = (low + high) >> 1;
        if (beats[middle] <= ms) low = middle + 1;
        else high = middle;
      }
      return low - 1;
    };

    // --- the beats ---------------------------------------------------------------------------------------------------
    const shown = beats.length > 0 && !host.charted;
    let laid = { cells: 0, rows: [] }, room = 0, top = -1, lit = null;
    const cell = (beat, starts) => {
      const one = document.createElement("span");
      one.dataset.beat = String(beat);
      if (barAt.has(beat)) one.dataset.bar = "";
      const chord = chordOf(beat);
      const named = chord !== null && (starts || barAt.has(beat) || chordAt[beat - 1] !== chordAt[beat]);
      const text = named ? host.name(chord) : "";
      one.textContent = text || "·";
      if (text) one.dataset.long = text.length > 6 ? "2" : text.length > 4 ? "1" : "0";
      return one;
    };
    const drawRows = () => {
      strip.textContent = "";
      strip.style.setProperty("--cells", String(laid.cells));
      for (const at of [top, top + 1]) {
        const [from, held] = laid.rows[at] || [0, 0];
        for (let k = 0; k < laid.cells; k++) {
          const one = strip.appendChild(k < held ? cell(from + k, k === 0) : document.createElement("span"));
          one.classList.toggle("next", at !== top);
        }
      }
      lit = null;
    };
    const light = (beat) => {
      if (!shown) return;
      let at = 0;
      while (at + 1 < laid.rows.length && laid.rows[at + 1][0] <= beat) at++;
      if (at !== top) {
        const on = at === top + 1 && state === "playing";
        top = at;
        drawRows();
        // The next row slides up into its place, so that the eye goes with it.
        if (on && strip.animate && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
          for (const one of strip.children) one.animate([{ transform: "translateY(100%)" }, { transform: "none" }], { duration: 160, easing: "ease-out" });
        }
      }
      if (beat === lit) return;
      lit = beat;
      for (const one of strip.children) {
        const mine = one.dataset.beat === undefined ? -2 : Number(one.dataset.beat);
        if (mine === beat) one.setAttribute("aria-current", "true");
        else one.removeAttribute("aria-current");
        one.toggleAttribute("data-on", beat >= 0 && mine >= 0 && chordOf(beat) !== null && chordAt[mine] === chordAt[beat]);
      }
    };

    // --- where it is -------------------------------------------------------------------------------------------------
    let second = -1, resting = 0, frame = 0;
    let leapt = false;  // gone elsewhere in the song since the last look
    const look = (wait) => {  // at the clock again: something changes in ``wait`` ms
      clearTimeout(resting);
      cancelAnimationFrame(frame);
      if (state !== "playing") return;
      if (wait > SOON) resting = setTimeout(tick, wait - SOON);
      else frame = requestAnimationFrame(tick);
    };
    const tick = () => {
      if (state === "closed") return;
      const ms = here(), beat = beatAt(ms), sought = leapt || dragged !== null;
      leapt = false;
      light(beat);
      if (Math.floor(ms / 1000) !== second) {
        second = Math.floor(ms / 1000);
        $("player-at").textContent = time(ms);
        if (dragged === null) slider.value = String(second);
        slider.setAttribute("aria-valuetext", time(ms));
      }
      const next = host.frame(ms, beat, chordOf(beat), sought);
      look(Math.min(next, beat + 1 < beats.length ? beats[beat + 1] : Infinity, (second + 1) * 1000) - ms);
    };
    const measure = () => {
      const seconds = length();
      $("player-length").textContent = seconds ? time(seconds * 1000) : "";
      slider.max = String(Math.max(1, Math.floor(seconds)));
      slider.disabled = !seconds;
      second = -1;
    };
    // Its rows laid out for its width, then its height: each is 0 while it is hidden.
    let height = 0;
    const fit = () => {
      const across = strip.clientWidth, holds = ROOM[across >= WIDE ? 1 : 0];
      if (across && holds !== room) {
        room = holds;
        laid = rowsOf(bars, beats.length, room);
        top = -1;
        light(beatAt(here()));
      }
      const tall = el.offsetHeight;
      if (tall === height) return;
      height = tall;
      if (tall) doc.style.setProperty("--player", tall + "px");
      else doc.style.removeProperty("--player");
      host.sized();
    };

    // --- its state ---------------------------------------------------------------------------------------------------
    // Said in the rows' place: that the sound is on its way, that there is none to be had, or no beat known, with the
    // way to make them known.
    const say = () => {
      says.textContent = "";
      if (failed) says.textContent = come ? GONE : "Can't get it from " + from + ". Is it on, and on this network?";
      else if (!come) says.textContent = "Getting it from " + from;
      else if (!beats.length) {
        says.append("No beats known yet");
        if (typeof recording.makes === "string" && recording.makes.startsWith("/")) {
          const link = document.createElement("a");
          link.setAttribute("href", recording.makes);
          link.textContent = "make auto chords";
          says.append(": ", link, " and it follows them");
        }
      }
      says.hidden = !says.firstChild;
      strip.hidden = !shown || failed || !come;
    };
    const become = (next) => {
      if (next === state) return;
      state = next;
      el.dataset.state = next;
      go.setAttribute("aria-label", next === "playing" ? "Pause" : "Play");
      host.changed(next);
      if (next === "playing") look(0);
      else tick();
    };
    const fail = () => {
      if (state === "closed") return;
      failed = true;
      say();
      become("paused");
      fit();
    };
    const play = () => {
      if (failed) {  // once more, from where it was
        failed = false;
        const from = audio.currentTime;
        audio.load();
        audio.currentTime = from;
        say();
        fit();
      }
      become("playing");
      const asked = audio.play();
      if (asked) {
        asked.catch((err) => {
          if (err.name === "NotAllowedError") become("paused");  // no press of the reader's: theirs to press
          else if (err.name !== "AbortError") fail();
        });
      }
    };
    const appear = () => {
      failed = false;
      el.hidden = false;
      audio.src = recording.src;
      measure();
      say();
      fit();  // before the page is told: the two lay all of it out again, once
    };
    const open = () => {
      if (state === "playing") return;
      if (state === "closed") appear();
      play();
    };
    const stand = (ms) => {
      if (state !== "closed") return;
      appear();
      audio.currentTime = ms / 1000;  // where it begins, once it is loaded
      become("paused");
    };
    const close = () => {
      if (state === "closed") return;
      const mine = el.contains(document.activeElement);
      become("closed");
      dragged = null;
      audio.pause();
      audio.removeAttribute("src");
      audio.load();  // nothing kept of it
      el.hidden = true;
      top = -1;
      fit();
      if (mine && $("play")) $("play").focus({ preventScroll: true });
    };
    const toggle = () => {
      if (state === "playing") audio.pause();
      else open();
    };
    const seek = (ms) => {
      if (state === "closed") return;
      // a hair past it: a browser may land just short of the time asked, still in the beat before
      audio.currentTime = Math.max(0, Math.min(length() || Infinity, (ms + (ms > 0 ? 10 : 0)) / 1000));
      leapt = true;
      tick();
    };

    // What the element says of itself: a pause that wasn't asked here (the phone's own, earphones pulled out) too.
    const heeds = (kind, answer) => audio.addEventListener(kind, () => { if (state !== "closed") answer(); });
    heeds("pause", () => { if (!audio.ended) become("paused"); });
    heeds("play", () => become("playing"));
    heeds("ended", () => {  // back at its start, to be played again
      audio.currentTime = 0;
      become("paused");
    });
    heeds("error", fail);
    heeds("loadedmetadata", () => {
      if (come) return;
      come = true;
      say();
      fit();
    });
    heeds("durationchange", measure);
    heeds("seeking", () => { leapt = true; });  // by the browser's own controls too
    heeds("seeked", tick);

    go.addEventListener("click", toggle);
    $("player-end").addEventListener("click", close);
    slider.addEventListener("input", () => {
      dragged = Number(slider.value) * 1000;
      tick();
    });
    const letGo = () => {
      if (dragged === null) return;
      const to = dragged;
      dragged = null;
      seek(to);
    };
    slider.addEventListener("change", letGo);  // the keyboard's too
    // put back where it was taken it has changed nothing, and no change is said: the hand's going tells
    for (const kind of ["pointerup", "pointercancel"]) window.addEventListener(kind, letGo);
    strip.addEventListener("click", (e) => {
      const one = e.target instanceof Element ? e.target.closest("[data-beat]") : null;
      if (one) seek(beats[Number(one.dataset.beat)]);
    });
    if (typeof ResizeObserver === "function") new ResizeObserver(fit).observe(el);

    return Object.freeze({ open, stand, toggle, close, seek, now, length: () => length() * 1000, beats, chords, beatAt,
      isOpen: () => state !== "closed", isPlaying: () => state === "playing", look: () => look(0),
      redraw() {
        if (state === "closed") return;
        top = -1;
        fit();
        tick();
      } });
  };
  window.caracolePlayer = Object.freeze({ attach });
})();
