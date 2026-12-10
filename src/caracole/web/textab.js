// A text guitar tab read into alphaTex, for the Guitar Pro page (guitar_page.py, guitar.js), which alphaTab then
// draws and plays: window.caracoleTextab.convert(text, title) -> { tex, beats, blocks, timed, skipped }. It reads
// the text alone: no DOM, no alphaTab, nothing stored. What it can't read it leaves out, never guesses; the page
// shows the tab as written beneath (docs/superpowers/specs/2026-11-30-text-tabs-in-alphatab-design.md).
//
// Staff lines. A candidate line starts at its first column (an indented line is a triplet's bracket or a mark under
// the staff, never a string), then an optional string name ([A-Ga-g][#b]?, or a string number 1-8 followed by a
// space or |) and an optional opening |, || or :, then a body of the tab's alphabet alone: - digits | x X h p b r s
// / \ ~ v ( ) < > . * L g t and spaces, with a - and a digit or a run of four -, and no run of three letters. Its
// body stops at its last | (what follows is never notes; "x2" or "[x2]" there repeats the block); a line with no |
// after its body is read to its end, less a repeat after a space (" x2", " [x2]", " x 4", " (x4)"). Lines that begin
// 1, 2, 3… in order with no bar after the number are read with the numbers as labels. A block is 4 to 8 candidate
// lines in a row whose lengths are within 25 % of each other. Any other group is left out (skipped), and so is one a
// staff-like line it can't read (a name or a number, a bar, a dash) spoils, on top of it or between two of its lines:
// its strings below would shift.
//
// Strings by position, the block's top line string 1. The tab has one tuning, its commonest block's size (of two as
// common, the larger), named by the first block of that size when every line has a note's name (each the octave
// nearest standard tuning's string there; fewer than six lines, the run of standard's strings they fit best: g d a e
// is the bottom four); else standard, its top lines, and B1, F#1 below for 7 and 8. A block of fewer lines is read
// by position; one of more lines, or whose names aren't the tuning's, is left out.
//
// Frets. A run of two digits 10 to 24 (no 0 first) is one fret; any other run is single frets in a row. x is a
// muted note. Frets on different strings whose columns overlap are one beat (a chord); a beat's column is the last
// of its span. Right after a fret: h p a hammer-on or pull-off, / \ s a slide to the next fret, / or \ with no fret
// after it a slide out (down, up), b a bend (a whole tone), ~ v vibrato; anything else is passed over. NbM, M one to
// three frets above N, is a bend to M (two quarter tones a fret) and NbMrN that bend and back: one note. / or \ with
// no fret before it slides into the next (from below, from above). A fret alone in brackets, (7), is a ghost note; a
// run in brackets is frets. NgM: N a grace note before M, no length of its own and no letter, never in a chord (one
// first in its bar on the beat, as there is no beat before it to take its time from). L carries the note before it
// on its string on (a tie), left out with none before. A line of pm spans (pm…, PM, P.M.) right above or below a
// block palm-mutes the notes in each span's columns.
//
// Bars. A | that half the block's lines have is a bar line (|| one); a block's end is one too. A block with no bar
// line between its notes is one bar when a rhythm line times it, else cut into bars of eight beats. A * at a bar's
// start (the body's first column, or right after a |) opens a repeat, one at its end (right before a |, or the
// body's last column) closes it, played twice; a * elsewhere is passed over. Each bar's time signature is its notes' length (x/4, x/8,
// … the first that holds it whole), written where it changes, so a bar plays as long as its notes; a bar past
// alphaTab's numerator of 32 is cut where it would be.
//
// Rhythm. A line of W H Q E S T, . and spaces right above a block (lines of | digits - and spaces, a triplet's
// brackets, may sit between) times it. In a bar with as many letters as beats, each within two columns of its beat,
// they pair in order; else each letter is its beat's when it stands at the beat's column or up to two columns before
// it (the nearest). "." after a letter dots it; a letter over no fret is a rest. A bracket |-3-| between the rhythm
// line and the block, or right above the rhythm line, makes the letters in its columns a triplet's; a bar with part
// of a triplet plays without it. Any other beat, and every beat of a block with no such line, is an eighth. Lengths
// are counted in 192nds. The tempo is the first line before any block that says it ("BPM- 127", "Tempo: 72"), 30 to
// 300, else 90. A run of spaces is trimmed by hand, never by a regex that would backtrack along it.
//
// Sections. A line "[name]" (40 characters at most) names the next block read, unless a block is left out first;
// so does a plain label on one of the two lines right above a block: "(Name)" alone, "Name:" alone, or "Guitar 2",
// "Part 1", "Riff 3" (a repeat after it of 2 or more, "x2", the block's), 40 characters and five words at most, no
// quote or comma. Both waiting for one block, its name is the two: "Intro · Guitar 1".
// Names and the title lose ", \ and control characters.
//
// Counts: beats, the notes read (ties and rests none); blocks, those read; timed, those with a rhythm line;
// skipped, groups of candidate lines left out. beats 0: nothing readable, and tex "". And tempo, the tempo the tab
// states (30 to 300), or null where it states none and the converter writes its own 90 (and where beats is 0), for
// the page's bpm.
(() => {
  "use strict";
  const DURATIONS = { W: 1, H: 2, Q: 4, E: 8, S: 16, T: 32 };
  const STANDARD = [64, 59, 55, 50, 45, 40, 35, 30];  // E4 B3 G3 D3 A2 E2, then B1 F#1
  const PITCH = { c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11 };
  const SPELLING = ["c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b"];
  const LINE = /^(?:([A-Ga-g][#b]?)|([1-8])(?=[ |]))?(\|\||\||:)?(.*)$/;
  const ALPHABET = /^[-0-9|xXhpbrs/\\~v()<>.*Lgt ]+$/;
  const REPEAT = /^\s*\[?\s*(?:[xX]\s*(\d{1,2})|(\d{1,2})\s*[xX])\s*\]?\s*$/;
  // A repeat written after a line with no closing bar, after a space: " x2", " [x2]", " x 4", " (x4)".
  const TRAILING = /\s+([[(]?\s*(?:[xX]\s*\d{1,2}|\d{1,2}\s*[xX])\s*[\])]?)\s*$/;
  // A line that starts as a staff line (a name or a string's number, a bar, a dash after it) but isn't one.
  const TRAILING_MOST = 24;  // the end of a line TRAILING reads: a repeat is a few characters
  const STAFFLIKE = /^(?:[A-Ga-g][#b]?|[1-8])\|.*-/;
  const RHYTHM = /^[WHQEST. ]+$/;
  const BRACKET = /^[|0-9 -]+$/;  // with a | digit or - in it (bracket())
  const SECTION = /^\s*\[([^\]]{1,40})\]\s*$/;
  const MARKS = { h: "h", p: "h", "/": "sl", "\\": "sl", s: "sl", b: "b (0 4)", "~": "v", v: "v" };
  const TEMPO = /^\s*(tempo|bpm)\s*[:=-]?\s*(\d{2,3})\b/i;
  const PALM_SPAN = /(?:pm|PM|P\.M\.)[-.~_|]*/g;
  const PALM_LINE = /^\s*(?:(?:pm|PM|P\.M\.)[-.~_|]*\s*)+$/;
  const PLAIN_RIFF = /^((?:guitar|part|riff)\s*\d{1,2})(?:\s+[xX]\s*(\d{1,2}))?$/i;
  const PLAIN_COLON = /^([^:()[\]]+):$/;
  const PLAIN_PAREN = /^\(([^()[\]]+)\)$/;
  const MOST_BEATS = 32;  // alphaTab 1.8.4 reads a time signature's numerator up to 32
  const MAX_FRET = 24;

  const bracket = (line) => BRACKET.test(line) && /[|0-9-]/.test(line);
  const clean = (text) => String(text).replace(/["\\\u0000-\u001f\u007f-\u009f]/g, "").trim();

  // A candidate staff line: its name, where its body starts, the body up to its end, and the repeat after it.
  // ``label``: the length of a string's number written with no bar after it ("1-----"), read as a label.
  const staffLine = (text, label = 0) => {
    if (!text || /^\s/.test(text)) return null;
    const m = label ? [text, null, text.slice(0, label), "", text.slice(label)] : LINE.exec(text);
    if (!m) return null;
    const lead = (m[1] || m[2] || "").length + (m[3] || "").length;
    let body = m[4];
    // trimEnd and slice, never a regex over the whole line: a run of thousands of spaces would backtrack.
    let staff = body.trimEnd();
    let tail = "";
    const last = body.lastIndexOf("|");
    if (last >= 0 && body.slice(0, last).trim() !== "") {
      staff = body.slice(0, last + 1);
      tail = body.slice(last + 1).trim();
    } else {
      const from = Math.max(0, staff.length - TRAILING_MOST);
      const trailing = TRAILING.exec(staff.slice(from));
      if (trailing) {
        tail = trailing[1];
        staff = staff.slice(0, from + trailing.index).trimEnd();
      }
    }
    if (!staff || !ALPHABET.test(staff) || !staff.includes("-")) return null;
    if (!/[0-9]/.test(staff) && !staff.includes("----")) return null;
    if (/[A-Za-z]{3,}/.test(staff)) return null;
    const repeat = REPEAT.exec(tail);
    return {
      name: m[1] || null,
      start: lead,
      staff,
      end: lead + staff.length,
      repeat: repeat ? Number(repeat[1] || repeat[2]) : 0,
    };
  };

  // Lines numbered 1, 2, 3… with no bar after the number: read again, each number a label.
  const numbered = (texts) => {
    if (!texts.every((text, i) => text.startsWith(String(i + 1)) && !/^[0-9]/.test(text.slice(String(i + 1).length)))) {
      return null;
    }
    const read = texts.map((text, i) => staffLine(text, String(i + 1).length));
    return read.every(Boolean) ? read : null;
  };

  const pitchOf = (name) => {
    const letter = PITCH[name[0].toLowerCase()];
    const accidental = name[1] === "#" ? 1 : name[1] === "b" ? -1 : 0;
    return (letter + accidental + 12) % 12;
  };
  const nearest = (pc, ref) => {
    let best = null;
    for (let midi = pc; midi < 128; midi += 12) {
      if (best === null || Math.abs(midi - ref) < Math.abs(best - ref)) best = midi;
    }
    return best;
  };
  // The tuning of a block's lines, as MIDI notes, top string first.
  const tuningOf = (lines) => {
    const n = lines.length;
    if (!lines.every((line) => line.name)) return STANDARD.slice(0, n);
    const pcs = lines.map((line) => pitchOf(line.name));
    let best = null;
    for (let offset = 0; offset + n <= Math.max(6, n); offset += 1) {
      const ref = STANDARD.slice(offset, offset + n);
      const notes = pcs.map((pc, i) => nearest(pc, ref[i]));
      const cost = notes.reduce((sum, note, i) => sum + Math.abs(note - ref[i]), 0);
      if (best === null || cost < best.cost) best = { cost, notes };
    }
    return best.notes;
  };
  const noteName = (midi) => SPELLING[midi % 12] + (Math.floor(midi / 12) - 1);

  // The fret written at ``at`` in a staff (a run of two digits 10 to 24, else one digit): its number and where it
  // ends; null for no digit there.
  const fretAt = (staff, at) => {
    if (!/[0-9]/.test(staff[at] || "")) return null;
    const two = staff.slice(at, at + 2);
    if (/^[1-9][0-9]$/.test(two) && Number(two) <= MAX_FRET && !/[0-9]/.test(staff[at + 2] || "")) {
      return { fret: Number(two), end: at + 2 };
    }
    return { fret: Number(staff[at]), end: at + 1 };
  };

  // The notes, ties and bar lines of a block's lines.
  const eventsOf = (lines) => {
    const events = [];
    const bars = new Map();
    lines.forEach((line, index) => {
      const string = index + 1;
      const { staff, start } = line;
      let last = null;
      let attach = false;
      let into = null;  // a slide into the next fret, from below (sib) or above (sia)
      let ghost = false;  // the next fret is in brackets alone: a ghost note
      let j = 0;
      const marked = (event) => {
        if (into) event.marks.push(into);
        if (ghost) event.marks.push("g");
        into = null;
        ghost = false;
        return event;
      };
      while (j < staff.length) {
        const ch = staff[j];
        const col = start + j;
        if (ch >= "0" && ch <= "9") {
          let k = j;
          while (k < staff.length && staff[k] >= "0" && staff[k] <= "9") k += 1;
          const run = staff.slice(j, k);
          const value = Number(run);
          if (run.length === 2 && run[0] !== "0" && value >= 10 && value <= MAX_FRET) {
            last = marked({ string, fret: value, from: col, to: col + 1, marks: [] });
            events.push(last);
          } else {
            for (let i = 0; i < run.length; i += 1) {
              last = marked({ string, fret: Number(run[i]), from: col + i, to: col + i, marks: [] });
              events.push(last);
            }
          }
          attach = true;
          j = k;
          continue;
        }
        const next = staff[j + 1] || "";
        if (ch === "b" && attach && last && !last.dead) {
          // NbM: a bend up to fret M (one to three frets up), and NbMrN back down: one note.
          const target = fretAt(staff, j + 1);
          if (target && target.fret > last.fret && target.fret - last.fret <= 3) {
            const bend = 2 * (target.fret - last.fret);
            let end = target.end;
            const back = staff[end] === "r" ? fretAt(staff, end + 1) : null;
            if (back && back.fret === last.fret) end = back.end;
            last.marks.push(back && back.fret === last.fret ? "b (0 " + bend + " 0)" : "b (0 " + bend + ")");
            attach = false;
            j = end;
            continue;
          }
        }
        if ((ch === "/" || ch === "\\") && !/[0-9]/.test(next) && attach && last) {
          if (!last.marks.includes("sou") && !last.marks.includes("sod")) last.marks.push(ch === "/" ? "sou" : "sod");
          attach = false;
          j += 1;
          continue;
        }
        if ((ch === "/" || ch === "\\") && /[0-9]/.test(next) && !attach) {
          into = ch === "/" ? "sib" : "sia";
          j += 1;
          continue;
        }
        if (ch === "(") {
          const inside = fretAt(staff, j + 1);
          if (inside && staff[inside.end] === ")") ghost = true;
        }
        if (ch === "x" || ch === "X") {
          last = { string, dead: true, from: col, to: col, marks: [] };
          events.push(last);
          attach = true;
        } else if (ch === "L") {
          events.push({ string, tie: true, from: col, to: col, marks: [] });
          last = null;
          attach = false;
        } else if (ch === "g" && attach && last && /[0-9]/.test(staff[j + 1] || "")) {
          last.grace = true;  // NgM: N a grace note before M
          attach = false;
        } else if (Object.prototype.hasOwnProperty.call(MARKS, ch)) {
          if (attach && last && !last.marks.includes(MARKS[ch])) last.marks.push(MARKS[ch]);
        } else if (ch === "-" || ch === "|" || ch === " ") {
          attach = false;
        }
        if (ch === "|") bars.set(col, (bars.get(col) || 0) + 1);
        j += 1;
      }
    });
    // Bar lines: the columns half the lines have a | at, side by side ones as one.
    const cols = [...bars.entries()].filter(([, count]) => count * 2 >= lines.length).map(([col]) => col)
      .sort((a, b) => a - b);
    const barLines = [];
    for (const col of cols) {
      if (barLines.length && barLines[barLines.length - 1] === col - 1) barLines[barLines.length - 1] = col;
      else barLines.push(col);
    }
    return { events, barLines };
  };

  // Frets whose columns overlap, one beat; ordered by column.
  const beatsOf = (events) => {
    const sorted = events.slice().sort((a, b) => a.from - b.from || a.string - b.string);
    const beats = [];
    for (const event of sorted) {
      const beat = beats[beats.length - 1];
      if (beat && event.from <= beat.col && !beat.grace === !event.grace) {
        beat.notes.push(event);
        beat.col = Math.max(beat.col, event.to);
      } else {
        beats.push({ notes: [event], col: event.to, dur: 8, dotted: false, grace: Boolean(event.grace) });
      }
    }
    beats.forEach((beat) => beat.notes.sort((a, b) => a.string - b.string));
    return beats;
  };

  // A rhythm line's letters given to the beats (a grace note takes none). In a bar with as many letters as beats,
  // each within two columns of its beat, they pair in order; else each letter goes to the nearest beat at its column
  // or up to two after it, a beat one letter at most. A letter left is a rest. A letter in a triplet's bracket
  // (``spans``, [first, last] columns) is a triplet's.
  const timeBeats = (rhythm, beats, barLines, spans) => {
    const letters = [];
    for (let i = 0; i < rhythm.length; i += 1) {
      const dur = DURATIONS[rhythm[i]];
      if (dur) {
        letters.push({ col: i, dur, dotted: rhythm[i + 1] === ".", tu: spans.some(([a, z]) => i >= a && i <= z) });
      }
    }
    const taken = new Set();
    const given = new Set();
    const give = (l, b) => {
      taken.add(l);
      given.add(b);
      beats[b].dur = letters[l].dur;
      beats[b].dotted = letters[l].dotted;
      beats[b].tu = letters[l].tu;
    };
    const barOf = (col) => barLines.filter((line) => line < col).length;
    for (let n = 0; n <= barLines.length; n += 1) {
      const ls = letters.map((_, l) => l).filter((l) => barOf(letters[l].col) === n);
      const bs = beats.map((_, b) => b).filter((b) => !beats[b].grace && barOf(beats[b].col) === n);
      if (ls.length && ls.length === bs.length && ls.every((l, i) => Math.abs(beats[bs[i]].col - letters[l].col) <= 2)) {
        ls.forEach((l, i) => give(l, bs[i]));
      }
    }
    const pairs = [];
    letters.forEach((letter, l) => beats.forEach((beat, b) => {
      const distance = beat.col - letter.col;
      if (!beat.grace && distance >= 0 && distance <= 2) pairs.push({ l, b, distance });
    }));
    pairs.sort((x, y) => x.distance - y.distance || letters[x.l].col - letters[y.l].col);
    for (const { l, b } of pairs) {
      if (!taken.has(l) && !given.has(b)) give(l, b);
    }
    return letters.filter((_, l) => !taken.has(l)).map((letter) => ({ rest: true, ...letter }));
  };

  const noteText = (note) => (note.tie ? "-" : note.dead ? "x" : String(note.fret)) + "." + note.string;
  const beatEffects = (beat) => [].concat(beat.dotted ? ["d"] : [], beat.tu ? ["tu 3"] : [], beat.grace ? ["gr"] : []);
  const beatText = (beat) => {
    if (beat.notes.length === 1) {
      const note = beat.notes[0];
      const effects = note.marks.concat(beatEffects(beat));
      return noteText(note) + (effects.length ? "{" + effects.join(" ") + "}" : "");
    }
    const inner = beat.notes.map((note) => noteText(note) + (note.marks.length ? "{" + note.marks.join(" ") + "}" : ""));
    const effects = beatEffects(beat);
    return "(" + inner.join(" ") + ")" + (effects.length ? "{" + effects.join(" ") + "}" : "");
  };
  // A bar's items as alphaTex: the duration at its start and wherever it changes; a dotted rest as two rests.
  const barText = (items) => {
    const out = [];
    let now = 0;
    const at = (dur) => {
      if (dur !== now) out.push(":" + dur);
      now = dur;
    };
    for (const item of items) {
      if (item.rest) {
        at(item.dur);
        out.push(item.tu ? "r{tu 3}" : "r");
        if (item.dotted) {
          at(item.dur * 2);
          out.push("r");
        }
      } else {
        at(item.dur);
        // A grace note before the beat takes its time from the beat before it: first in its bar, on the beat.
        const text = beatText(item);
        out.push(item.grace && out.every((part) => part.startsWith(":")) ? text.replace("gr}", "gr ob}") : text);
      }
    }
    return out.join(" ");
  };

  // An item's length in 192nds (a triplet's two thirds, a grace note's none), and a bar's time signature from its
  // length: the smallest of x/4, x/8 … x/64 that holds it whole, or null past alphaTab's numerator or for none.
  const lengthOf = (item) => item.grace ? 0 : (192 / item.dur) * (item.dotted ? 1.5 : 1) * (item.tu ? 2 / 3 : 1);
  const plainLength = (item) => lengthOf({ ...item, tu: false, grace: false });
  const signature = (length) => {
    for (const den of [4, 8, 16, 32, 64]) {
      const num = (length * den) / 192;
      if (Number.isInteger(num)) return num > 0 && num <= MOST_BEATS ? [num, den] : null;
    }
    return null;
  };
  // A bar's time signature; a bar its triplets or grace notes leave with none (part of a triplet) played without
  // them.
  const barSignature = (bar) => {
    const sig = signature(bar.reduce((sum, item) => sum + lengthOf(item), 0));
    if (sig) return sig;
    bar.forEach((item) => {
      item.tu = false;
      item.grace = false;
    });
    return signature(bar.reduce((sum, item) => sum + lengthOf(item), 0));
  };
  // A bar cut where it would be longer than a time signature alphaTab reads (its notes counted whole).
  const fitted = (bar) => {
    const out = [];
    let piece = [];
    let length = 0;
    for (const item of bar) {
      if (piece.length && !signature(length + plainLength(item))) {
        out.push(piece);
        piece = [];
        length = 0;
      }
      piece.push(item);
      length += plainLength(item);
    }
    if (piece.length) out.push(piece);
    return out;
  };

  // Repeat dots: a * at a bar's start (the body's first column, or right after a |) opens it, one at its end (right
  // before a |, or the body's last column) closes it; the bars by the bar lines' count before them.
  const repeatDots = (lines, barLines) => {
    const opens = new Set();
    const closes = new Set();
    for (const { staff, start } of lines) {
      for (let c = 0; c < staff.length; c += 1) {
        if (staff[c] !== "*") continue;
        const n = barLines.filter((col) => col < start + c).length;
        if (c === 0 || staff[c - 1] === "|") opens.add(n);
        else if (c === staff.length - 1 || staff[c + 1] === "|") closes.add(n);
      }
    }
    return { opens, closes };
  };
  // The tab's tempo: the first line before any block that says it ("BPM- 127", "Tempo: 72"), 30 to 300; else 90.
  // And whether the tab stated it: { bpm, stated }.
  const tempoOf = (lines, groups) => {
    const before = groups.length ? groups[0].from : lines.length;
    for (const line of lines.slice(0, before)) {
      const said = TEMPO.exec(line);
      if (said) {
        const bpm = Number(said[2]);
        return bpm >= 30 && bpm <= 300 ? { bpm, stated: true } : { bpm: 90, stated: false };
      }
    }
    return { bpm: 90, stated: false };
  };

  // A plain label: "(Name)" alone, "Name:" alone, or "Guitar 2", "Part 1", "Riff 3" with a repeat after it ("x2"),
  // 40 characters and five words at most, no quote or comma (prose), a letter in its name; null for any other line.
  const plainLabel = (line) => {
    const text = line.trim();
    if (!text || text.length > 40 || /["\u201c\u201d,]/.test(text) || text.split(/\s+/).length > 5) return null;
    const found = PLAIN_RIFF.exec(text) || PLAIN_COLON.exec(text) || PLAIN_PAREN.exec(text);
    if (!found || !/[A-Za-z]/.test(found[1]) || REPEAT.test(found[1])) return null;
    const name = clean(found[1]);
    return name ? { name, repeat: found[2] ? Number(found[2]) : 0 } : null;
  };

  const convert = (text, title = "") => {
    const lines = String(text || "").replace(/^\ufeff/, "").replace(/\r/g, "").split("\n");
    const staves = lines.map((line) => staffLine(line));
    const out = { beats: 0, blocks: 0, timed: 0, skipped: 0 };
    // The groups of candidate lines in a row. A staff-like line it can't read on top of one, or between two of its
    // lines, spoils it: read, its strings below would shift.
    const groups = [];
    for (let i = 0; i < lines.length;) {
      const spoiledAbove = !staves[i] && STAFFLIKE.test(lines[i]) && staves[i + 1];
      if (!staves[i] && !spoiledAbove) {
        i += 1;
        continue;
      }
      let j = spoiledAbove ? i + 1 : i;
      let spoiled = Boolean(spoiledAbove);
      for (;;) {
        while (j < lines.length && staves[j]) j += 1;
        if (j + 1 < lines.length && STAFFLIKE.test(lines[j]) && staves[j + 1]) {
          spoiled = true;
          j += 1;
          continue;
        }
        break;
      }
      const at = spoiledAbove ? i + 1 : i;
      let group = staves.slice(at, j);
      const again = !spoiled && group.every((line) => !line.name) ? numbered(lines.slice(at, j)) : null;
      if (again) group = again;
      const ends = group.filter(Boolean).map((line) => line.end);
      const unlike = Math.max(...ends) - Math.min(...ends) > 0.25 * Math.max(...ends);
      const whole = !spoiled && group.length >= 4 && group.length <= 8 && !unlike;
      groups.push({ from: i, to: j, at, lines: group, whole });
      i = j;
    }
    // The tab's tuning: its commonest block's size (of two as common, the larger), named by the first of that size.
    const sizes = new Map();
    for (const g of groups) if (g.whole) sizes.set(g.lines.length, (sizes.get(g.lines.length) || 0) + 1);
    let size = 0;
    for (const [n, count] of sizes) if (!size || count > sizes.get(size) || (count === sizes.get(size) && n > size)) size = n;
    const tuning = size ? tuningOf(groups.find((g) => g.whole && g.lines.length === size).lines) : null;
    const named = (g) => g.lines.every((line, k) => !line.name || pitchOf(line.name) === tuning[k] % 12);

    let section = null;
    let signed = "4/4";
    const seen = new Set();  // the strings a note was read on, for a tie
    const bars = [];
    let next = 0;
    for (let i = 0; i < lines.length;) {
      const g = groups[next] && groups[next].from === i ? groups[next] : null;
      if (!g) {
        const label = SECTION.exec(lines[i]);
        if (label && !REPEAT.test(label[1])) section = clean(label[1]) || null;
        i += 1;
        continue;
      }
      next += 1;
      // A plain label one or two lines above the block: its name, and its repeat ("Riff 1 x2").
      let labelRepeat = 0;
      for (let q = g.at - 1; q >= Math.max(g.at - 2, next > 1 ? groups[next - 2].to : 0); q -= 1) {
        const plain = plainLabel(lines[q]);
        if (plain) {
          // A [Section] still waiting for its block keeps its name first: "Intro · Guitar 1".
          section = section ? section + " · " + plain.name : plain.name;
          labelRepeat = plain.repeat >= 2 ? plain.repeat : 0;
          break;
        }
      }
      i = g.to;
      if (!g.whole || g.lines.length > tuning.length || !named(g)) {
        out.skipped += 1;
        if (g.lines.length >= 4 || g.from !== g.at) section = null;  // a block left out: its name with it
        continue;
      }
      const group = g.lines;
      out.blocks += 1;
      // The rhythm line above it, past a triplet's brackets.
      let k = g.at - 1;
      while (k >= 0 && lines[k].trim() && bracket(lines[k])) k -= 1;
      const rhythm = k >= 0 && RHYTHM.test(lines[k]) && /[WHQEST]/.test(lines[k]) ? lines[k] : null;
      // A triplet's brackets: |--3--| on a line between the rhythm line and the block, or right above the rhythm line.
      const spans = [];
      if (rhythm) {
        for (let q = k - 1; q < g.at; q += 1) {
          if (q < 0 || q === k || !bracket(lines[q])) continue;
          for (const found of lines[q].matchAll(/\|-*3-*\|/g)) spans.push([found.index - 1, found.index + found[0].length]);
        }
      }
      const { events, barLines } = eventsOf(group);
      // Palm mute: a line of pm spans right above or below the block mutes the notes in each span's columns.
      for (const near of [lines[g.at - 1], lines[g.to]]) {
        if (near === undefined || !PALM_LINE.test(near)) continue;
        for (const span of near.matchAll(PALM_SPAN)) {
          const from = span.index;
          const to = span.index + span[0].length - 1;
          for (const event of events) {
            if (!event.tie && event.from >= from && event.to <= to && !event.marks.includes("pm")) event.marks.push("pm");
          }
        }
      }
      events.sort((a, b) => a.from - b.from);
      const kept = events.filter((event) => {
        if (event.tie) return seen.has(event.string);
        seen.add(event.string);
        return true;
      });
      const beats = beatsOf(kept);
      let items = beats.slice();
      if (rhythm) {
        out.timed += 1;
        items = items.concat(timeBeats(rhythm, beats, barLines, spans)).sort((a, b) => a.col - b.col);
      }
      out.beats += kept.filter((event) => !event.tie).length;
      // Bars: by the bar lines, or by eight when none stands between two of its items; each no longer than a time
      // signature alphaTab reads.
      const index = (item) => barLines.filter((col) => col < item.col).length;
      let cut = [];
      const inner = items.length > 1 && barLines.some((col) => col > items[0].col && col < items[items.length - 1].col);
      if (inner) {
        for (const item of items) {
          const n = index(item);
          (cut[n] = cut[n] || []).push(item);
        }
        cut = cut.map((bar, n) => bar && bar.length ? { n, items: bar } : null).filter(Boolean);
      } else {
        if (rhythm) cut.push({ n: 0, items });  // a timed block with no inner bar line: one bar
        else for (let n = 0; n < items.length; n += 8) cut.push({ n: 0, items: items.slice(n, n + 8) });
      }
      // Each bar's pieces once fitted, with the bar line's number they came from (a block with no inner bar: none).
      cut = cut.flatMap(({ n, items: bar }) => fitted(bar).map((piece) => ({ n: inner ? n : -1, items: piece })));
      const repeat = group.map((line) => line.repeat).find((count) => count >= 2) || labelRepeat;
      const { opens, closes } = repeatDots(group, barLines);
      cut.forEach(({ n: barNo, items: bar }, n) => {
        let head = "";
        if (n === 0 && section) head += '\\section "' + section + '" ';
        const [num, den] = barSignature(bar);
        if (num + "/" + den !== signed) head += "\\ts " + num + " " + den + " ";
        signed = num + "/" + den;
        const first = n === 0 || cut[n - 1].n !== barNo || barNo < 0;
        const last = n === cut.length - 1 || cut[n + 1].n !== barNo || barNo < 0;
        if (n === 0 && repeat) head += "\\ro ";
        else if (inner ? first && opens.has(barNo) : n === 0 && opens.size) head += "\\ro ";
        if (n === cut.length - 1 && repeat) head += "\\rc " + repeat + " ";
        else if (inner ? last && closes.has(barNo) : n === cut.length - 1 && closes.size) head += "\\rc 2 ";
        bars.push(head + barText(bar) + " |\n");
      });
      if (cut.length) section = null;
    }
    if (out.beats === 0) return { tex: "", ...out, tempo: null };
    const name = clean(title);
    const tempo = tempoOf(lines, groups);
    const head = (name ? '\\title "' + name + '"\n' : "") + "\\tempo " + tempo.bpm + "\n.\n" +
      '\\track "Guitar"\n\\staff {tabs}\n\\tuning ' + tuning.map(noteName).join(" ") + "\n";
    return { tex: head + bars.join(""), ...out, tempo: tempo.stated ? tempo.bpm : null };
  };

  window.caracoleTextab = Object.freeze({ convert });
})();
