(() => {
  "use strict";
  // The harmonica, the flute and the recorder, for the sheet viewer and a songbook: registered with instruments.js
  // (window.caracoleInstruments.register; inlined after it and before viewer.js), which offers them in the settings'
  // Instrument menu. None takes a capo, so the viewer names the chords as they sound (the capo folded in) and the
  // tables are read at the shift that includes it (``view.shift``). Every element is made with createElement,
  // createElementNS and textContent; nothing is loaded; nothing here computes music theory: it looks each answer up
  // in the page's data, which Python made (page.py):
  //
  //   the harmonica   harp.py's tables: data.harps[mode], the harps for the song, best first, each [position,
  //                   offset, label], the harp's key ``offset`` semitones above the key shown (data.harpKeys names it);
  //                   data.harpForms[f][offset], what a chord plays on that harp (null, or [kind, breath, first, last,
  //                   suffix]), its form ``f`` by its index (data.harpChords[mode][i], data.harpAlts[mode][i][j]);
  //                   data.winds.harps[harp key], each harp's notes, [blow, draw], for the sound of its holes.
  //                   Its line in the header's facts, Harmonica, under the Key line: "G harp (1st position) · C
  //                   harp (2nd)" (harp.py header_line's harps, the line's label the instrument's name). Its
  //                   picture of a chord: the harp's ten holes on two rows, draw on top and blow below, those it
  //                   plays lit in their breath's row, and what to play ("draw 2–5",
  //                   "draw 4–6 (as Dm, minor substitute)", "not on this harp"), on the harp ``view.harp`` (the
  //                   rail's: the one tapped on its circle, else the song's harmonica tab's, else the first of
  //                   that line), named by its place on the circle (data.harpRing). It draws nothing in the
  //                   settings; the song's harmonica tabs are the versions list's Harmonica group.
  //   the flute and   winds.py's tables: data.windForms[f], a chord's notes as steps above its root, its form ``f``
  //   the recorder    by its index (data.windChords[mode][i], data.windAlts[mode][i][j]; mode "" for a sheet with no
  //                   key); each note read is data.winds.low + the root's pitch class as shown + a step, and the key's
  //                   scale data.winds.low + the tonic's + each of data.keyScale[mode], then 12; the notes' names are
  //                   data.tones' for the chord; each note's fingering, data.winds.flute.notes[note - low][0], or
  //                   data.winds.recorder[system][note - low] (which, by the instrument's ``layout``). Their
  //                   picture of a chord: its notes, each with its fingering; its pane in the rail (``rail``, in
  //                   the guitar's necks' place): the instrument's line, the note names (A–G, or Do–Si:
  //                   data.winds.solfege), the recorder's fingering (baroque or German), the key's scale and each
  //                   chord's notes, fingered; with no key, a hint in the scale's place.
  //                   The recorder sounds an octave above the notes it reads (data.instruments' ``sounds``).
  //
  // The note names and the recorder's fingering are the player's, kept for every page (localStorage
  // "caracole-viewer-winds": {"names": "letters" | "solfege", "recorder": "baroque" | "german"}), where the browser
  // keeps anything. A choice in a wind's tab draws the tab again (the rail's ``ui.again``), the focus back on the chip
  // now pressed.
  const kit = window.caracoleInstruments;
  if (!kit) return;
  const NS = "http://www.w3.org/2000/svg";
  const own = Object.prototype.hasOwnProperty;
  const mod12 = (n) => ((n % 12) + 12) % 12;
  const svg = (tag, attrs, parent) => {
    const node = document.createElementNS(NS, tag);
    for (const k in attrs) node.setAttribute(k, String(attrs[k]));
    if (parent) parent.appendChild(node);
    return node;
  };
  const el = (tag, className, parent, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    if (parent) parent.appendChild(node);
    return node;
  };

  // --- the player's choices -------------------------------------------------------------------------------------
  const PREFS = "caracole-viewer-winds";
  const prefs = { names: "letters", recorder: "baroque" };
  try {
    const kept = JSON.parse(localStorage.getItem(PREFS) || "{}");
    if (kept && kept.names === "solfege") prefs.names = "solfege";
    if (kept && kept.recorder === "german") prefs.recorder = "german";
  } catch (err) { /* no storage: the defaults */ }
  const keep = () => {
    try {
      localStorage.setItem(PREFS, JSON.stringify(prefs));
    } catch (err) { /* no storage: for this page alone */ }
  };
  const chipOf = (text, small, pressed, name, onClick) => {
    const b = el("button", "chip", null, text);
    b.type = "button";
    if (small) el("small", "", b, small);
    b.setAttribute("aria-pressed", pressed ? "true" : "false");
    b.dataset.windChip = name;
    b.addEventListener("click", onClick);
    return b;
  };
  // A labelled line of chips; ``f``, the focus's name for it in the rail (overlay.js: data-f), where it is drawn.
  const line = (box, label, f) => {
    const row = el("div", "wd-line", box);
    el("span", "lab", row, label);
    const chips = el("span", "chips", row);
    if (f) chips.dataset.f = f;
    return chips;
  };

  // --- a chord's row in a table by chord: the sheet's in the mode, else one of its alternatives -----------------
  const same = (a, b) => Array.isArray(a) && Array.isArray(b) && a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
  const formOf = (view, byChord, byAlt, chord) => {
    const d = view.data, mode = view.mode || "", i = Number(chord.i);
    if (!byChord || !byChord[mode]) return null;
    const base = mode ? (d.mapped[mode] || [])[i] : d.chords[i];
    if (same(base, chord.rep)) return byChord[mode][i];
    const options = mode && d.alts[mode] ? d.alts[mode][i] || [] : [];
    const j = options.findIndex((a) => same(a, chord.rep));
    return j >= 0 && byAlt && byAlt[mode] && byAlt[mode][i] ? byAlt[mode][i][j] : null;
  };
  const tonicOf = (view) => mod12(view.data.key.tonic + view.shift);

  // --- the harmonica ------------------------------------------------------------------------------------------------
  const harps = (view) => (view.key && view.data.harps && view.data.harps[view.mode]) || [];
  const harpKey = (view, harp) => mod12(tonicOf(view) + harp[1]);
  const harpName = (view, harp) => view.data.harpKeys[harpKey(view, harp)] + " harp";
  // The harp played, ``view.harp`` semitones above the tonic, in words by its place on the circle (data.harpRing:
  // [offset, ordinal, mode], the 1st first): "C harp, 2nd position", and from the 3rd on its mode, "Bb harp, 4th
  // position, aeolian", as harp.py's labels say a harp of the header's list.
  const playedName = (view) => {
    const ring = Array.isArray(view.data.harpRing) ? view.data.harpRing : [];
    const at = ring.findIndex((r) => r[0] === view.harp);
    const words = at < 0 ? "" : ", " + ring[at][1] + " position" + (at >= 2 && ring[at][2] ? ", " + ring[at][2] : "");
    return view.data.harpKeys[mod12(tonicOf(view) + view.harp)] + " harp" + words;
  };
  const entryOf = (view, chord, offset) => {
    const f = formOf(view, view.data.harpChords, view.data.harpAlts, chord);
    const form = f === null || f === undefined ? null : view.data.harpForms[f];
    return form ? form[offset] || null : null;
  };
  // What to play, as harp.py's entry_text writes it.
  const entryText = (entry, root) => {
    if (!entry) return "not on this harp";
    const where = entry[1] + " " + entry[2] + "–" + entry[3];
    if (entry[0] === "yes") return where;
    return where + " (as " + root + entry[4] + (entry[0] === "minor" ? ", minor substitute)" : ")");
  };
  // A chord on the harp (the owner's pick of 2026-12-04, "6A"): two rows of the ten holes as small square boxes, the
  // draw row on top and the blow row under it (the order the Harmonica pane draws a harp in, overlay.js harpChart),
  // the chord's holes filled in the row of the breath they are played with, in that breath's colour (viewer.css: draw
  // the pane's blue, --away; blow its accent), the other boxes empty with their thin border; a chord not on the harp,
  // every box empty. The card's (not ``bare``) numbers the holes 1 to 10 under the two rows; the strip's has no room
  // for numbers. Which row is which the card says once, at its top (``legend``). The svg says what (data-kind: "yes",
  // "part", "minor" or "no"; data-breath, data-holes "2-5"), each box its hole and row (data-hole, data-row). The
  // picture's whole look is here and in viewer.css's .hp rules.
  const BREATHS = ["draw", "blow"];
  const HOLE = { cell: 9, box: 7, gap: 2 };  // a box a hole, ``box`` square, ``cell`` apart; ``gap`` between the rows
  const holes = (entry, title, bare) => {
    const { cell, box, gap } = HOLE;
    const rowY = { draw: 1, blow: 1 + box + gap };
    const under = rowY.blow + box + 7.5;  // the numbers' baseline
    const height = bare ? rowY.blow + box + 1 : under + 1.5;
    const root = svg("svg", { viewBox: "0 0 " + (cell * 10 + 2) + " " + height, role: "img", "aria-label": title,
      class: "hp" + (bare ? " bare" : ""), "data-kind": entry ? entry[0] : "no" });
    if (entry) {
      root.setAttribute("data-breath", entry[1]);
      root.setAttribute("data-holes", entry[2] + "-" + entry[3]);
    }
    for (const breath of BREATHS) {
      for (let k = 1; k <= 10; k++) {
        const on = Boolean(entry) && entry[1] === breath && k >= entry[2] && k <= entry[3];
        svg("rect", { class: "hp-hole" + (on ? " hp-on " + breath : ""), x: 2 + (k - 1) * cell, y: rowY[breath],
          width: box, height: box, rx: 1.4, "data-hole": k, "data-row": breath }, root);
      }
    }
    if (!bare) {
      for (let k = 1; k <= 10; k++) {
        svg("text", { class: "hp-num", x: 1 + (k - 0.5) * cell, y: under }, root).textContent = String(k);
      }
    }
    return root;
  };
  // The card's one line at its top: a swatch of each breath's colour, "top row: draw", "bottom row: blow".
  const legend = () => {
    const line = el("p", "hp-legend");
    BREATHS.forEach((breath, n) => {
      const part = el("span", "hp-key", line);
      el("span", "hp-sw " + breath, part).setAttribute("aria-hidden", "true");
      part.appendChild(document.createTextNode((n === 0 ? "top row: " : "bottom row: ") + breath));
    });
    return line;
  };
  const harmonica = {
    header(view) {
      const list = harps(view);
      return list.map((h) => harpName(view, h) + " (" + h[2] + ")").join(" · ");
    },
    diagram(view, chord, bare) {
      if (view.harp === null || view.harp === undefined) return null;
      const entry = entryOf(view, chord, view.harp);
      const text = entryText(entry, view.names[chord.root]);
      const strip = holes(entry, chord.name + ": " + text, bare);
      if (bare) return strip;
      const box = el("div", "hp-card");
      box.appendChild(strip);
      el("p", "hp-text", box, text);
      el("p", "hp-harp", box, playedName(view));
      return box;
    },
    legend(view) {
      return view.harp === null || view.harp === undefined ? null : legend();
    },
    notes(view, chord) {
      const offset = view.harp;
      const entry = offset === null || offset === undefined ? null : entryOf(view, chord, offset);
      const layout = entry && view.data.winds && view.data.winds.harps
        ? view.data.winds.harps[mod12(tonicOf(view) + offset)] : null;
      if (!layout) return null;
      return (entry[1] === "blow" ? layout[0] : layout[1]).slice(entry[2] - 1, entry[3]);
    },
  };

  // --- the flute and the recorder -------------------------------------------------------------------------------
  const facts = (view) => view.data.winds || null;
  // A whistle's lowest note as it sounds (its variant's ``bottom``): the chart counts from it.
  const isWhistle = (view) => view.instrument.layout === "whistle";
  const bottomOf = (view) => (view.variant && Number.isInteger(view.variant.bottom) ? view.variant.bottom : null);
  // Where a pitch class is played: on a whistle the lowest note at or above its lowest (winds.py whistle_note), on
  // the others in C4 to B4 (data.winds.low).
  const placed = (view, pc) => (isWhistle(view) ? bottomOf(view) + mod12(pc - bottomOf(view)) : facts(view).low + pc);
  const fingeringOf = (view, note) => {
    const w = facts(view);
    if (isWhistle(view)) return ((w.whistle.chart || [])[note - bottomOf(view)] || [])[0] || null;
    const at = note - w.low;
    if (view.instrument.layout === "flute") return (w.flute.notes[at] || [])[0] || null;
    return (w.recorder[prefs.recorder] || [])[at] || null;
  };
  // Whether a whistle's note is out of its chart ("out of range") or at its hard top ("hard"); "" otherwise.
  const reach = (view, note) => {
    if (!isWhistle(view)) return "";
    const at = note - bottomOf(view), w = facts(view).whistle;
    return at < 0 || at >= (w.chart || []).length ? "out of range" : at >= w.hard ? "hard" : "";
  };
  const say = (view, name) => (prefs.names === "solfege" && own.call(facts(view).solfege, name.charAt(0))
    ? facts(view).solfege[name.charAt(0)] + name.slice(1) : name);
  // The chord's notes, each [its name, the note read], in the order data.tones names them.
  const notesOf = (view, chord) => {
    const f = formOf(view, view.data.windChords, view.data.windAlts, chord);
    const steps = f === null || f === undefined ? null : view.data.windForms[f];
    const name = view.names[chord.root] + chord.rep[1] + (chord.bass === null ? "" : "/" + view.names[chord.bass]);
    const named = view.data.tones ? view.data.tones[name] : null;
    if (!steps || !named || !facts(view) || (isWhistle(view) && bottomOf(view) === null)) return [];
    const names = named.split("|")[0].split(" ");
    return steps.map((step, k) => [names[k] || "", placed(view, chord.root) + step]);
  };
  const scaleOf = (view) => {
    const steps = view.key && view.data.keyScale ? view.data.keyScale[view.mode] : null;
    if (!steps || !facts(view) || (isWhistle(view) && bottomOf(view) === null)) return [];
    const tonic = tonicOf(view), from = placed(view, tonic);
    return steps.concat([12]).map((step) => [view.names[mod12(tonic + step)], from + step]);
  };
  // A note's fingering, the instrument's keys or holes down its length: pressed or covered filled, half covered
  // half filled, the others open; the svg says which note (data-note, as read) and how (data-fingering, the page's
  // data's string: "x", "o", "h" a key).
  const FLUTE = {  // where each key is drawn: [x, y, rx, ry]
    "thumb-Bb": [5, 6, 2.2, 1.6], thumb: [5, 13, 3, 3], L1: [15, 13, 4, 4], L2: [15, 23, 4, 4], L3: [15, 33, 4, 4],
    "G#": [22.5, 37, 2.4, 1.7], R1: [15, 48, 4, 4], R2: [15, 58, 4, 4], R3: [15, 68, 4, 4],
    "trill-D": [22.5, 53, 1.8, 1.6], "trill-D#": [22.5, 63, 1.8, 1.6], Eb: [22.5, 74, 2.4, 1.7],
    "C#": [10, 82, 2.4, 1.7], C: [17, 82, 2.4, 1.7],
  };
  const WHISTLE = {
    L1: [13, 16, 4, 4], L2: [13, 26, 4, 4], L3: [13, 36, 4, 4], R1: [13, 50, 4, 4], R2: [13, 60, 4, 4],
    R3: [13, 70, 4, 4],
  };
  const RECORDER = {
    thumb: [5, 8, 3, 3], L1: [15, 14, 3.8, 3.8], L2: [15, 24, 3.8, 3.8], L3: [15, 34, 3.8, 3.8],
    R1: [15, 47, 3.8, 3.8], R2: [15, 57, 3.8, 3.8], R3: [15, 67, 3.8, 3.8], R4: [15, 77, 3.8, 3.8],
  };
  const fingering = (view, note, name) => {
    const states = fingeringOf(view, note);
    const flute = view.instrument.layout === "flute", whistle = isWhistle(view);
    const keys = flute ? facts(view).flute.keys : whistle ? facts(view).whistle.holes : facts(view).recorder.holes;
    const where = flute ? FLUTE : whistle ? WHISTLE : RECORDER;
    const root = svg("svg", { viewBox: "0 0 26 88", role: "img", "aria-label": say(view, name) + " fingering",
      class: "wd", "data-note": note, "data-fingering": states || "" });
    if (!states) return root;
    if (whistle && states.endsWith("+")) {  // overblown: a "+" over the holes
      svg("text", { class: "wd-over", x: 13, y: 8, "text-anchor": "middle" }, root).textContent = "+";
    }
    if (flute) svg("line", { class: "wd-split", x1: 9, y1: 40.5, x2: 21, y2: 40.5 }, root);
    keys.forEach((k, n) => {
      const state = states.charAt(n);
      if (k === "bell") {
        svg("rect", { class: "wd-bell" + (state === "x" ? " wd-on" : ""), x: 10, y: 83, width: 10, height: 3, rx: 1,
          "data-key": k }, root);
        return;
      }
      const at = where[k];
      if (!at) return;
      const [x, y, rx, ry] = at;
      const double = !flute && !whistle && (k === "R3" || k === "R4");
      if (double) {  // two small holes: both covered, the smaller alone (half), or neither
        svg("circle", { class: "wd-key" + (state === "x" ? " wd-on" : ""), cx: x - 2.4, cy: y, r: 2.4, "data-key": k }, root);
        svg("circle", { class: "wd-key" + (state !== "o" ? " wd-on" : ""), cx: x + 3, cy: y, r: 1.7, "data-key": k }, root);
        return;
      }
      svg("ellipse", { class: "wd-key" + (state === "x" ? " wd-on" : ""), cx: x, cy: y, rx, ry, "data-key": k }, root);
      if (state === "h") {  // half covered: its left half filled
        svg("path", { class: "wd-half", d: `M${x} ${y - ry}A${rx} ${ry} 0 0 0 ${x} ${y + ry}Z`, "data-key": k }, root);
      }
    });
    return root;
  };
  const tones = (view, list) => {
    const row = el("div", "wd-tones");
    for (const [name, note] of list) {
      const one = el("span", "wd-tone", row);
      one.appendChild(fingering(view, note, name));
      el("span", "wd-name", one, say(view, name));
      const out = reach(view, note);
      if (out) el("span", "wd-out", one, out);
    }
    return row;
  };
  const wind = (id) => ({
    header() {
      return "";
    },
    diagram(view, chord, bare) {
      const list = notesOf(view, chord);
      if (!list.length) return null;
      if (bare) return el("span", "wd-names", null, list.map(([name]) => say(view, name)).join(" "));
      return tones(view, list);
    },
    // Its pane in the rail: its line, the note names (and the recorder's fingering), the key's scale and each
    // chord's notes, fingered; with no key, a hint. A chip keeps the choice and draws the pane again (ui.again), the
    // focus back on the chip now pressed (its line's data-f).
    rail(view, pane, ui) {
      const box = el("div", "inst-panel", pane);
      el("p", "wd-head", box, String(view.instrument.about || ""));
      if (!facts(view)) return;
      const pick = (what, value) => (e) => {
        prefs[what] = value;
        keep();
        if (e && e.currentTarget && typeof e.currentTarget.focus === "function") e.currentTarget.focus({ preventScroll: true });
        ui.again();
      };
      const names = line(box, "Note names", "wd-names");
      for (const [value, text] of [["letters", "A–G"], ["solfege", "Do–Si"]]) {
        names.appendChild(chipOf(text, "", prefs.names === value, "names-" + value, pick("names", value)));
      }
      if (isWhistle(view) && Array.isArray((view.data.winds.variants || {})[view.instrument.id])) {
        // The whistle's key, a chip a variant, each marked "fits" whose easy keys hold the song's (data.easy.whistle:
        // the tonics relative to the whistle's lowest note); the one played pressed.
        const keys = line(box, "Key", "var");
        const easy = view.key && view.data.easy && view.instrument.easy && view.data.easy[view.instrument.easy]
          ? view.data.easy[view.instrument.easy][view.mode] || [] : [];
        const tonic = view.key ? tonicOf(view) : null;
        for (const [id, label, , bottom] of view.data.winds.variants[view.instrument.id]) {
          const fits = tonic !== null && easy.some((e) => e[0] === mod12(tonic - bottom));
          keys.appendChild(chipOf(label, fits ? "fits" : "", Boolean(view.variant) && view.variant.id === id,
            "var-" + id, (e) => {
              if (e && e.currentTarget && typeof e.currentTarget.focus === "function") {
                e.currentTarget.focus({ preventScroll: true });
              }
              ui.setVariant(id);
            }));
        }
      }
      if (view.instrument.layout === "recorder") {
        const systems = line(box, "Fingering", "wd-system");
        for (const [value, text] of [["baroque", "Baroque"], ["german", "German"]]) {
          systems.appendChild(chipOf(text, "", prefs.recorder === value, "recorder-" + value, pick("recorder", value)));
        }
      }
      const scale = scaleOf(view);
      if (!scale.length) {
        el("p", "hint", box, "No key, so no scale to finger.");  // the chords' notes all the same, as written
      } else {
        const part = el("div", "wd-part", box);
        el("p", "wd-title", part, view.key + " scale");
        part.appendChild(tones(view, scale));
      }
      const rows = el("ul", "wl", box);
      for (const chord of view.chords) {
        const list = notesOf(view, chord);
        if (!list.length) continue;
        const row = el("li", "wl-row wd-row", rows);
        row.dataset.chord = chord.name;
        el("b", "wl-name", row, chord.name);
        row.appendChild(tones(view, list));
      }
    },
    notes(view, chord) {
      const list = notesOf(view, chord);
      const up = Number(view.instrument.sounds) || 0;
      return list.length ? list.map(([, note]) => note + up) : null;
    },
  });

  kit.register("harmonica", harmonica);
  kit.register("flute", wind("flute"));
  kit.register("recorder", wind("recorder"));
  kit.register("whistle", wind("whistle"));
  kit.register("low-whistle", wind("low-whistle"));
})();
