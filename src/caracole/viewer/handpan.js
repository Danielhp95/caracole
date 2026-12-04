(() => {
  "use strict";
  // The handpan, for the sheet viewer and a songbook: registered with instruments.js (window.caracoleInstruments
  // .register; inlined after winds.js and before viewer.js), which offers it in the settings' Instrument menu. It
  // takes no capo, so the viewer names the chords as they sound. Every element is made with createElementNS and
  // textContent; nothing is loaded.
  //
  // Its one pan is the page's data (data.winds.pans[the entry's layout], handpan.py's static_data: {name, ding,
  // fields: [[note, angle, distance], …]}, the angle in degrees clockwise from the far side, the distance in
  // hundredths of the shell's radius): no note, spelling or scale is computed here. Two things are this script's
  // own, by ruling R5 of the instruments design: a note is lit when its pitch class is one of a chord's (its root +
  // each step of data.windForms[f], the form winds.py gave it) or of the key's scale (the tonic + each step of
  // data.keyScale[mode]); and the drawing: where a field sits, from its row, and how big, from its place between the
  // pan's lowest and highest fields (1 at the lowest, 0.62 at the highest), as the owner's approved mockup draws it.
  //
  //   rail(view, pane, ui)   its pane in the rail: the instrument's line, the key's pan with its scale lit and what
  //                          of it the pan has ("Dm: every note on the pan", "E: 2 of 7 on the pan · no F#, G#, B,
  //                          C#, D#"), then a pan a chord and what it lacks ("no G#, B", "not on the pan"), the
  //                          chords in a grid (div.pan-grid: two a row on a phone, as many as fit wider, each pan
  //                          as wide as its column); with no key, a hint in the key's pan's place. No control:
  //                          nothing in it takes the focus
  //   diagram(view, chord, bare)
  //                          the card's: the chord's pan and what it lacks; the strip's (bare): the pan alone
  //   notes(view, chord)     the pan's notes the chord lights, low to high
  const kit = window.caracoleInstruments;
  if (!kit) return;
  const NS = "http://www.w3.org/2000/svg";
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
  const two = (n) => n.toFixed(2);  // each number of the drawing written with two decimals

  // The pan the instrument plays, by its layout; null for none in the data.
  const panOf = (view) => {
    const pans = view.data.winds && view.data.winds.pans;
    const pan = pans && view.instrument.layout ? pans[view.instrument.layout] : null;
    return pan && Array.isArray(pan.fields) ? pan : null;
  };
  const notesOfPan = (pan) => [pan.ding, ...pan.fields.map((f) => f[0])];
  const octave = (note) => Math.floor(note / 12) - 1;
  const tonicOf = (view) => mod12(view.data.key.tonic + view.shift);

  // A chord's form in data.windForms: the sheet's in the mode, else one of its alternatives (winds.js's rule).
  const same = (a, b) => Array.isArray(a) && Array.isArray(b) && a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
  const stepsOf = (view, chord) => {
    const d = view.data, mode = view.mode || "", i = Number(chord.i);
    if (!d.windChords || !d.windChords[mode] || !d.windForms) return null;
    const base = mode ? (d.mapped[mode] || [])[i] : d.chords[i];
    let f = null;
    if (same(base, chord.rep)) f = d.windChords[mode][i];
    else {
      const options = mode && d.alts[mode] ? d.alts[mode][i] || [] : [];
      const j = options.findIndex((a) => same(a, chord.rep));
      f = j >= 0 && d.windAlts && d.windAlts[mode] && d.windAlts[mode][i] ? d.windAlts[mode][i][j] : null;
    }
    return f === null || f === undefined ? null : d.windForms[f] || null;
  };
  // What the chord lights and lacks: {root, lit: its pitch classes, lacks: the names of the tones the pan has no
  // note for (data.tones' names, in its order)}; null for a chord the data has no form of.
  const chordOn = (view, pan, chord) => {
    const steps = stepsOf(view, chord);
    if (!steps) return null;
    const name = view.names[chord.root] + chord.rep[1] + (chord.bass === null ? "" : "/" + view.names[chord.bass]);
    const named = view.data.tones && view.data.tones[name] ? view.data.tones[name].split("|")[0].split(" ") : [];
    const held = new Set(notesOfPan(pan).map(mod12));
    const lacks = [];
    steps.forEach((step, k) => {
      if (!held.has(mod12(chord.root + step))) lacks.push(named[k] || view.names[mod12(chord.root + step)]);
    });
    return { root: chord.root, lit: new Set(steps.map((s) => mod12(chord.root + s))), lacks };
  };
  const keyOn = (view, pan) => {
    const steps = view.key && view.data.keyScale ? view.data.keyScale[view.mode] : null;
    if (!steps) return null;
    const tonic = tonicOf(view), held = new Set(notesOfPan(pan).map(mod12));
    const lacks = steps.filter((s) => !held.has(mod12(tonic + s))).map((s) => view.names[mod12(tonic + s)]);
    return { root: tonic, lit: new Set(steps.map((s) => mod12(tonic + s))), lacks, size: steps.length };
  };
  const lacksText = (on) => (on.lacks.length === 0 ? "" : on.lit.size === on.lacks.length ? "not on the pan"
    : "no " + on.lacks.join(", "));

  // The pan from above, 120 units wide: the shell, the ding in its centre, each field an ellipse at its angle and
  // distance, lying along the ring, smaller as its note rises, its name inside (none on the strip's, ``bare``).
  const W = 120, C = W / 2, SHELL = 56.4, DING = 12;
  const draw = (view, pan, on, title, bare) => {
    const root = svg("svg", { viewBox: "0 0 " + W + " " + W, role: "img", class: "pan" + (bare ? " bare" : ""),
      "data-pan": view.instrument.layout });
    svg("circle", { class: "pan-shell", cx: C, cy: C, r: SHELL }, root);
    const fields = pan.fields.map((f) => f[0]);
    const low = Math.min(...fields), high = Math.max(...fields);
    const size = (note) => (high === low ? 1 : 1 - 0.38 * (note - low) / (high - low));
    const lit = [];
    const note = (midi, shape, cx, cy, s) => {
      const pc = mod12(midi), isLit = Boolean(on) && on.lit.has(pc);
      const role = isLit && pc === on.root ? "root" : isLit ? "on" : "off";
      if (isLit) lit.push(view.names[pc] + octave(midi));
      const g = svg("g", { class: "pan-note", "data-note": midi, "data-role": role }, root);
      g.appendChild(shape);
      if (!bare) {
        svg("text", { class: "pan-name", x: two(cx), y: two(cy + 2.4), "text-anchor": "middle",
          "font-size": two(midi === pan.ding ? 7.2 : 6.6 * Math.sqrt(s)) }, g).textContent = view.names[pc] + octave(midi);
      }
    };
    note(pan.ding, svg("circle", { class: "pan-ding", cx: C, cy: C, r: DING }), C, C, 1);
    for (const [midi, angle, distance] of pan.fields) {
      const a = angle * Math.PI / 180, ring = SHELL * distance / 100, s = size(midi);
      const cx = C + ring * Math.sin(a), cy = C - ring * Math.cos(a);
      note(midi, svg("ellipse", { class: "pan-field", cx: two(cx), cy: two(cy), rx: two(11.4 * s), ry: two(9.6 * s),
        transform: "rotate(" + angle + " " + two(cx) + " " + two(cy) + ")" }), cx, cy, s);
    }
    root.setAttribute("aria-label", title + ": " + (lit.length ? lit.join(" ") : "none lit"));
    return root;
  };

  const handpan = {
    header() {
      return "";
    },
    diagram(view, chord, bare) {
      const pan = panOf(view);
      const on = pan ? chordOn(view, pan, chord) : null;
      if (!on) return null;
      const picture = draw(view, pan, on, chord.name + " on the " + String(pan.name), bare);
      if (bare) return picture;
      const box = el("div", "pan-card");
      box.appendChild(picture);
      el("p", "pan-lacks", box, lacksText(on));
      return box;
    },
    rail(view, pane) {
      const box = el("div", "inst-panel", pane);
      el("p", "wd-head", box, String(view.instrument.about || ""));
      const pan = panOf(view);
      if (!pan) return;
      const key = keyOn(view, pan);
      if (!key) {
        el("p", "hint", box, "No key, so no scale to light.");  // each chord's pan all the same, as written
      } else {
        const head = el("section", "pan-key", box);
        el("p", "pan-fit", head, view.key + ": " + (key.lacks.length === 0 ? "every note on the pan"
          : (key.size - key.lacks.length) + " of " + key.size + " on the pan · no " + key.lacks.join(", ")));
        head.appendChild(draw(view, pan, key, view.key + " on the " + String(pan.name), false));
      }
      const grid = el("div", "pan-grid", box);  // two a row on a phone, as many as fit wider (viewer.css)
      for (const chord of view.chords) {
        const on = chordOn(view, pan, chord);
        if (!on) continue;
        const part = el("section", "pan-chord", grid);
        part.dataset.chord = chord.name;
        el("p", "pan-title", part, chord.name);
        part.appendChild(draw(view, pan, on, chord.name + " on the " + String(pan.name), false));
        el("p", "pan-lacks", part, lacksText(on));
      }
    },
    notes(view, chord) {
      const pan = panOf(view);
      const on = pan ? chordOn(view, pan, chord) : null;
      if (!on) return null;
      const lit = notesOfPan(pan).filter((n) => on.lit.has(mod12(n))).sort((a, b) => a - b);
      return lit.length ? lit : null;
    },
  };

  kit.register("handpan", handpan);
})();
