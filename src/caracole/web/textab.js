// A text guitar tab read into alphaTex, for the Guitar Pro page (guitar_page.py, guitar.js), which alphaTab then
// draws and plays: window.caracoleTextab.convert(text, title, { tempo }) -> { tex, beats, blocks, timed, spaced,
// skipped, tempo }. It reads the text alone (and the tempo it is given): no DOM, no alphaTab, nothing stored. What it
// can't read it leaves out, never guesses; the page shows the tab as written beneath
// (docs/superpowers/specs/2026-11-30-text-tabs-in-alphatab-design.md).
//
// Staff lines. A candidate line starts at its first column (an indented line is a triplet's bracket or a mark under the
// staff, never a string, but in four or more lines in a row indented alike (spaces or tabs), each read past its
// indent, its columns kept: a block whose opening bars were typed as spaces), then an optional string name
// ([A-Ga-g][#b]?, its octave after it where a | follows, "E2|" or "E2 |", or a string number 1-8 followed by a space
// or |) and an optional opening |, || or :, then a body of the tab's
// alphabet alone: - digits | x X h p b r s / \ ~ v ( ) < > . * L g t and spaces, with a - and a digit or a run of four
// -, and no run of three letters; a line of dashes alone (no name, no opening bar, no digit, no |) is an empty string
// beside a line as plain as it or among a block's named or barred lines; alone at a run's edge beside a block of four
// named, or six or more, such lines, between two such blocks of four or more, or in a run of its kind alone, it is a
// rule and none, so it adds no string, spoils no block and hides no header above it. Right against a block that names
// and bars nothing (or four barred lines), one at the run's edge is a rule where the run is a line longer than the
// tab's other runs mostly are, or, none to go by, where the run is seven plain lines, or, the tab's runs mostly seven
// plain lines too, where its length is unlike the block's lines'; at both edges, the one whose length is further from
// the block's lines (a tie, neither).
// Its body stops at its last | (what follows is never notes; "x2" or "[x2]" there repeats the block); a line with no |
// after its body is read to its end, less a repeat after a space (" x2", " [x2]", " x 4", " (x4)"). Lines that begin 1,
// 2, 3… in order with no bar after the number are read with the numbers as labels. A block is 4 to 8 candidate lines in
// a row whose lengths are within 25 % of each other. Any other group is left out (skipped), and so is one a staff-like
// line it can't read (a name or a number, a bar, a dash) spoils, on top of it or between two of its lines: its strings
// below would shift.
//
// Strings by position, the block's top line string 1. The tab has one tuning, its commonest block's size (of two as
// common, the larger), named by the first block of that size whose every line has a note's name (every line named with
// its octave, "E2|", those notes; A E C G a ukulele's, A4 E4 C4 and its G above the C, G4; G D A E a bass's, G2 D2 A1
// E1, and a five-string's B0 below, a six-string's C3 above; else each the octave nearest
// standard tuning's string there; fewer than six lines, the run of standard's strings they fit best: g d a e is the
// bottom four); else standard, its top lines, and B1, F#1 below for 7 and 8. A block of fewer lines is read by
// position; one of more lines, or whose names aren't the tuning's, is left out.
//
// Frets. A run of two digits 10 to 24 (no 0 first) is one fret; any other run is single frets in a row. x is a muted
// note. Frets on different strings whose columns overlap are one beat (a chord); a beat's column is the last of its
// span. Right after a fret: h p a hammer-on or pull-off, / \ s a slide to the next fret, / or \ with no fret after it a
// slide out (down, up), b a bend (a whole tone), ~ v vibrato; anything else is passed over. NbM, M one to three frets
// above N, is a bend to M (two quarter tones a fret) and NbMrN that bend and back: one note. / or \ with no fret before
// it slides into the next (from below, from above). A fret alone in brackets, (7), is a ghost note; a run in brackets
// is frets. NgM: N a grace note before M, no length of its own and no letter, never in a chord, in M's bar (past a bar
// line its own column stands on) and never parted from M where a bar is cut (one first in its bar on the beat, as there
// is no beat before it to take its time from). L carries the note before it on its string on (a tie), left out with
// none before, or none in its bar or the three before it as written (where alphaTab looks; a beat of nothing else a
// rest as long). A line of pm spans (pm…, PM, P.M.) right above or below a block palm-mutes the notes in each span's
// columns.
//
// Bars. A | that half the block's lines have is a bar line (|| one); a block's end is one too. A * at a bar's start
// (the body's first column, or right after a |) opens a repeat, one at its end (right before a |, or the body's last
// column) closes it, played twice; a * elsewhere is passed over. A repeat sign's : beside a bar line (|: :| ||: :||)
// is such a *.
//
// The meter. The tab has one: the first line before any block that states one ("Time signature: 6/8", "4/4 time
// signature", "Time Signature-4/4", "Measure 3/4", "4/4" alone on its line; never a staff line, where 2/4 is a slide),
// else 4/4. A bar's \ts is written only where it differs from the bar's before.
//
// Rhythm, from a rhythm line. A line of W H Q E S T, . and spaces right above a block (lines of | digits - and spaces,
// a triplet's brackets, may sit between) times it, where it has a letter for about every beat: as many letters as the
// block's beats (its grace notes aside), or three or more and half as many at least; one or two over more beats,
// wherever they stand, are a chord's name or a mark ("E", "T  T"), and the block is read from its spacing. In a bar
// with as many letters as beats, each within two columns of its beat, they pair in order; else each letter is its
// beat's when it stands at the beat's column or up to two columns before it (the nearest). "." after a letter dots
// it; a letter over no fret is a rest. A bracket |-3-| between the rhythm line and the block, or right above the
// rhythm line, makes the letters in its columns a triplet's; a bar with part of a triplet plays without it. A beat
// with no letter is an eighth. A timed block with no inner bar line is one bar; a timed bar's time signature is its
// notes' length (x/4, x/8, … the first that holds it whole), so it plays as long as its notes.
//
// An empty bar between two bars of notes in a block, at least half as wide as its bars of notes mostly are, is a bar
// of rest of the meter (timed or not); one at a block's start or end is left out.
//
// Rhythm, from the spacing (every block with no rhythm line, the most of them). A room is a bar between two bar lines,
// or a block with no inner bar line whole; a beat's place its first column there. The tab's spacing, from its rooms
// between two bar lines: where a bar's first note stands (the first quartile, at most the first column), and its
// columns a sixteenth (the median of their widths past it over the meter), steady when three or more such rooms are and
// half of them within 15 % of it. A room between bar lines is a bar of the meter; or, the spacing steady, another whole
// number of the meter's beats (two bars at most) when its width says so clearly (more than 20 % off the meter, within
// 15 % of that number: a pickup, a half bar). A room with no inner bar line is as many bars of the meter as its width
// holds at the tab's scale (none known, its commonest gap an eighth), its notes spread over them, or, when its notes at
// that scale run past those, as many bars as they take. A first note 1.75 sixteenths or more past where the tab's bars
// start has a rest before it. A room of one bar whose padding at its end is no longer than its commonest gap, its last
// note's length unwritten ("--0---2---3---5--", as most tabs are typed), may be read to its last note plus that gap,
// where that fits the grid clearly better (by 0.1 of a sixteenth, its 32nds counted): from its first note, or from the
// tab's bars' start, a rest before it, where that note is late and stands past the column the tab's bars usually start
// at (the first quartile) by more than one. Padding longer than the gap is the last note's length, written. The places,
// scaled so the bars fill their length, go on a grid of 32nds, in order, the first on the bar's start but after a rest
// (a 32nd between two sixteenths costs 0.3 of a sixteenth more); a half (on a bar's first or third beat) whose three
// onsets sit nearer a quarter-note triplet's (0, 8/3, 16/3) is one (six even notes in a bar of 4/4), and a quarter
// in no such half whose three onsets (or two, with a 32nd among them, or else clearly) sit nearer a triplet's eighths
// (0, 4/3, 8/3) is a triplet. Each note lasts to the next
// onset, or its bar's end: a length no one note can have, or one across a bar line, is tied pieces (the largest first;
// a muted note a rest after its first piece), its hammer-on or slide on its last. A room whose places sit 0.3 of a
// sixteenth from the grid on average, or more than its 32nds, fits nothing and is read as before: eighths, a block with
// no inner bar line cut every eight, each bar's time signature its notes' length. Any bar past alphaTab's numerator of
// 32 is cut where it would be. Lengths are counted in 192nds. A room of more notes and points than a few
// hundred bars hold fits each note within a half note of its own place alone, so the widest tab the page takes (512
// KiB on one line) reads in time that grows with its notes.
//
// Tempo. The first line before any block that says it ("BPM- 127", "Tempo: 72", "♩ = 120", "q=120", "120 bpm"
// alone), 30 to 300; else the tempo given (options.tempo, a whole number 30 to 300: the song's, from its sheet);
// else 90. A run of spaces is trimmed by hand, never by a regex that would backtrack along it.
//
// Sections. A line "[name]" (40 characters at most) names the next block read, unless a block is left out first;
// so does a plain label on one of the two lines right above a block: "(Name)" alone, "Name:" alone, or "Guitar 2",
// "Part 1", "Riff 3" (a repeat after it of 2 or more, "x2", the block's), 40 characters and five words at most, no
// quote or comma. Both waiting for one block, its name is the two: "Intro · Guitar 1".
// Names and the title lose ", \ and control characters.
//
// Counts: beats, the notes read (ties and rests none); blocks, those read; timed, those with a rhythm line; spaced,
// those of the rest with a bar read from its spacing; skipped, groups of candidate lines left out, and runs of four
// staff-like lines or more none of which it reads (a name or a number, a bar, a dash; or a | in a line of dashes and
// frets mostly, never a chord chart, lyrics or prose: staffish()). beats 0: nothing readable,
// and tex "". And tempo, the tempo it plays at where the tab states one or is given one (30 to 300), or
// null where neither and the converter writes its own 90 (and where beats is 0), for the page's bpm.
(() => {
  "use strict";
  const DURATIONS = { W: 1, H: 2, Q: 4, E: 8, S: 16, T: 32 };
  const STANDARD = [64, 59, 55, 50, 45, 40, 35, 30];  // E4 B3 G3 D3 A2 E2, then B1 F#1
  const UKULELE = [69, 64, 60, 67];  // A4 E4 C4 G4: its G re-entrant, above its C
  const BASS = [48, 43, 38, 33, 28, 23];  // C3 G2 D2 A1 E1 B0: a six-string bass, its four strings G2 to E1
  const PITCH = { c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11 };
  const SPELLING = ["c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b"];
  // A string's name (its octave after it where a bar follows, after spaces or none: "E2|", "E2 |"), or its number;
  // an opening bar; the body.
  const LINE = /^(?:([A-Ga-g][#b]?)(?:([0-8])(?= *\|))?|([1-8])(?=[ |]))?(\|\||\||:)?(.*)$/;
  const ALPHABET = /^[-0-9|xXhpbrs/\\~v()<>.*Lgt ]+$/;
  const REPEAT = /^\s*\[?\s*(?:[xX]\s*(\d{1,2})|(\d{1,2})\s*[xX])\s*\]?\s*$/;
  // A repeat written after a line with no closing bar, after a space: " x2", " [x2]", " x 4", " (x4)".
  const TRAILING = /\s+([[(]?\s*(?:[xX]\s*\d{1,2}|\d{1,2}\s*[xX])\s*[\])]?)\s*$/;
  // A line that starts as a staff line (a name or a string's number, a bar, a dash after it) but isn't one.
  const TRAILING_MOST = 24;  // the end of a line TRAILING reads: a repeat is a few characters
  const STAFFLIKE = /^(?:[A-Ga-g][#b]?(?:[0-8] *)?|[1-8])\|.*-/;
  // A line that looks like a staff line but isn't one: STAFFLIKE, or, past its indent and a string's name, a line with
  // a | whose marks are dashes, frets and x for half at least (dashes a quarter at least), outside the tab's alphabet
  // a fifth at most, with no capital but X and L and no two letters in a row: a chord chart ("| Am - - - |",
  // "| C - |"), lyrics ("dar-ling |"), a count ("|1-&-2-&-|") and prose are none.
  const TAB_MARK = /[-0-9|xXhpbrs/\\~v()<>.*Lgt:]/;
  const staffish = (line) => {
    const text = line.trim();
    if (STAFFLIKE.test(text)) return true;
    if (!text.includes("|")) return false;
    const body = text.replace(/^(?:[A-Ga-g][#b]?[0-8]?|[1-8])(?= *\|)/, "").replace(/\s/g, "");
    if (body.length < 4 || /[A-KM-WYZ]|[A-Za-z]{2}/.test(body)) return false;
    let [dashes, frets, foreign] = [0, 0, 0];
    for (const mark of body) {
      if (mark === "-") dashes += 1;
      else if (/[0-9xX]/.test(mark)) frets += 1;
      else if (!TAB_MARK.test(mark)) foreign += 1;
    }
    return 4 * dashes >= body.length && 2 * (dashes + frets) >= body.length && 5 * foreign <= body.length;
  };
  const RHYTHM = /^[WHQEST. ]+$/;
  const BRACKET = /^[|0-9 -]+$/;  // with a | digit or - in it (bracket())
  const SECTION = /^\s*\[([^\]]{1,40})\]\s*$/;
  const MARKS = { h: "h", p: "h", "/": "sl", "\\": "sl", s: "sl", b: "b (0 4)", "~": "v", v: "v" };
  const TEMPOS = [
    /^\s*(?:tempo|bpm)\s*[:=-]?\s*(\d{2,3})\b/i,
    /^\s*(?:♩|q)\s*=\s*(\d{2,3})\b/i,
    /^\s*(\d{2,3})\s*bpm\s*$/i,
  ];
  const METERS = [
    /^\s*(?:time\s*signature|measure)\s*[:=-]?\s*(\d{1,2})\s*\/\s*(\d{1,2})\s*$/i,
    /^\s*(\d{1,2})\s*\/\s*(\d{1,2})\s*time\s*signature\s*$/i,
    /^\s*(\d{1,2})\/(\d{1,2})\s*$/,
  ];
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
  // ``indent``: the spaces before it, where every line of its block has as many (read past, its columns kept).
  const staffLine = (text, label = 0, indent = 0) => {
    if (text && indent) text = text.slice(indent);
    if (!text || /^\s/.test(text)) return null;
    const m = label ? [text, null, null, text.slice(0, label), "", text.slice(label)] : LINE.exec(text);
    if (!m) return null;
    const lead = (m[1] || "").length + (m[2] || "").length + (m[3] || "").length + (m[4] || "").length;
    // A repeat sign's colon beside a bar line ("|:", ":|", "||:", ":||") is a repeat dot, in its column.
    let body = m[5].replace(/:(?=\|)|(?<=\|):/g, "*");
    if (body[0] === ":" && (m[4] === "|" || m[4] === "||")) body = "*" + body.slice(1);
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
      octave: m[2] ? Number(m[2]) : null,
      start: indent + lead,
      staff,
      end: indent + lead + staff.length,
      repeat: repeat ? Number(repeat[1] || repeat[2]) : 0,
      bare: !lead && !/[0-9|]/.test(staff),  // dashes alone, with no name and no bar: a rule, or an empty string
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

  const accidentalOf = (name) => (name[1] === "#" ? 1 : name[1] === "b" ? -1 : 0);
  const pitchOf = (name) => (PITCH[name[0].toLowerCase()] + accidentalOf(name) + 12) % 12;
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
    // Every line named with its octave ("E2|"): those notes.
    if (lines.every((line) => line.octave !== null)) {
      return lines.map((line) => PITCH[line.name[0].toLowerCase()] + accidentalOf(line.name) + 12 * (line.octave + 1));
    }
    // Four lines named A E C G: a ukulele's.
    if (pcs.join(" ") === UKULELE.map((note) => note % 12).join(" ")) return UKULELE.slice();
    // G D A E, and a five-string's B below or a six-string's C above too: a bass's, an octave below a guitar's.
    for (const strings of [BASS.slice(1, 5), BASS.slice(1), BASS]) {
      if (pcs.join(" ") === strings.map((note) => note % 12).join(" ")) return strings;
    }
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

  // How many of the bar lines (columns, in order) stand before ``col``: the bar it is in.
  const barsBefore = (barLines, col) => {
    let lo = 0;
    let hi = barLines.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (barLines[mid] < col) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };

  // The first index of a sorted array whose value is more than ``value`` (``after``), or at least ``value``.
  const firstPast = (sorted, value, after = true) => {
    let lo = 0;
    let hi = sorted.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (after ? sorted[mid] <= value : sorted[mid] < value) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };

  // An item's bar: its column's, a grace note's its main note's.
  const barOf = (barLines, item) => barsBefore(barLines, (item.main || item).col);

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
    // Each letter's and beat's bar found once, and each letter's beats among those two columns after it alone (a
    // timed line may be as wide as the page takes).
    const barAt = (col) => barsBefore(barLines, col);
    const lettersIn = new Map();
    const beatsIn = new Map();
    letters.forEach((letter, l) => {
      const n = barAt(letter.col);
      if (!lettersIn.has(n)) lettersIn.set(n, []);
      lettersIn.get(n).push(l);
    });
    beats.forEach((beat, b) => {
      if (beat.grace) return;
      const n = barAt(beat.col);
      if (!beatsIn.has(n)) beatsIn.set(n, []);
      beatsIn.get(n).push(b);
    });
    for (const [n, ls] of lettersIn) {
      const bs = beatsIn.get(n) || [];
      if (ls.length && ls.length === bs.length && ls.every((l, i) => Math.abs(beats[bs[i]].col - letters[l].col) <= 2)) {
        ls.forEach((l, i) => give(l, bs[i]));
      }
    }
    const byCol = beats.map((_, b) => b).filter((b) => !beats[b].grace).sort((x, y) => beats[x].col - beats[y].col || x - y);
    const cols = byCol.map((b) => beats[b].col);
    const pairs = [];
    letters.forEach((letter, l) => {
      const near = [];
      for (let q = firstPast(cols, letter.col, false); q < cols.length && cols[q] <= letter.col + 2; q += 1) near.push(byCol[q]);
      near.sort((x, y) => x - y).forEach((b) => pairs.push({ l, b, distance: beats[b].col - letter.col }));
    });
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
  // The grace notes that end a piece of a bar a later piece follows: moved on to that piece, before their main note
  // (a grace note last in its bar has nothing to lean on, and alphaTab plays it as a length past the bar's).
  const graceOn = (piece) => {
    const graces = [];
    while (piece.length > 1 && piece[piece.length - 1].grace) graces.unshift(piece.pop());
    return graces;
  };
  // Pieces in a row, each one's ending grace notes moved on to the next.
  const gracesOn = (pieces) => {
    for (let n = 0; n + 1 < pieces.length; n += 1) pieces[n + 1].unshift(...graceOn(pieces[n]));
    return pieces;
  };
  // A bar cut where it would be longer than a time signature alphaTab reads (its notes counted whole), never between
  // a grace note and its main note.
  const fitted = (bar) => {
    const out = [];
    let piece = [];
    let length = 0;
    for (const item of bar) {
      if (piece.length && !signature(length + plainLength(item))) {
        out.push(piece);
        piece = graceOn(piece);
        length = piece.reduce((sum, grace) => sum + plainLength(grace), 0);
      }
      piece.push(item);
      length += plainLength(item);
    }
    if (piece.length) out.push(piece);
    return out;
  };

  // A tie's note: alphaTab 1.8.4 looks for it in the tie's bar and the three before (Note.findTieOrigin), and plays a
  // tie it finds none for as an open string, a note the tab hasn't got.
  const TIE_REACH = 3;
  // A bar's items (the bar ``at`` in the score) with each tie whose string has no note within its reach left out (a
  // beat of nothing else a rest as long, a grace note of nothing else none); ``lastOn``, each string's last bar with a
  // note, moved on.
  const reachedTies = (bar, at, lastOn) => bar.flatMap((item) => {
    if (item.rest) return [item];
    const notes = item.notes.filter((note) => !note.tie || lastOn.get(note.string) >= at - TIE_REACH);
    for (const note of notes) lastOn.set(note.string, at);
    if (notes.length === item.notes.length) return [item];
    if (notes.length) return [Object.assign(item, { notes })];
    return item.grace ? [] : [{ rest: true, dur: item.dur, dotted: item.dotted, tu: item.tu }];
  });

  // --- Lengths from spacing ---------------------------------------------------------------------------------------
  // Lengths a note can be in one beat, in 192nds, the largest first (dotted ones among them, never a dotted 32nd),
  // and the triplet ones; a length's [duration, dotted, triplet].
  const STRAIGHT = [288, 192, 144, 96, 72, 48, 36, 24, 18, 12, 6];
  const NOTE_OF = {
    288: [1, true], 192: [1, false], 144: [2, true], 96: [2, false], 72: [4, true], 48: [4, false],
    36: [8, true], 24: [8, false], 18: [16, true], 12: [16, false], 6: [32, false],
  };
  const TRIPLET_OF = { 64: 2, 32: 4, 16: 8 };
  const SIXTEENTH = 12;  // 192nds
  const LATE = 1.75;  // sixteenths a bar's first note stands past the tab's usual start before a rest comes first
  const MISFIT = 0.3;  // the mean distance, in sixteenths, past which a bar's spacing fits no grid
  const THIRTY_SECOND = 0.3;  // what a note on a 32nd between two sixteenths costs, in sixteenths
  // How much better, in sixteenths, a padded room read to its last note and a gap must fit than its own reading: a
  // near tie keeps the bar's own spacing. Measured on random bars of known rhythm (1,600 a style): with no margin a
  // bar typed to its full length is read evenly by a near tie (1 lost of those typed exactly, 7 of those jittered as
  // Ultimate Guitar's writers do); at 0.2, half the hand-padded bars it mends are lost (341 to 150). A room whose own
  // reading is within it already can't be beaten by it, so it is never fitted a second time.
  const EVEN_BETTER = 0.1;
  const median = (values) => {
    const sorted = values.slice().sort((a, b) => a - b);
    const mid = sorted.length >> 1;
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  };

  // A fit's work: past MOST_CELLS (onsets times points: a few hundred bars of notes with no bar line between them),
  // each onset is looked for within BAND 32nds of its own place alone, so a block as wide as the page takes (512 KiB)
  // fits in time and memory that grow with its notes, never with their square.
  const MOST_CELLS = 1 << 20;
  const BAND = 16;
  const cost32 = (u, k) => Math.abs(u - k / 2) + (k % 2 ? THIRTY_SECOND : 0);
  const quantizeBanded = (us, points, late) => {
    const n = us.length;
    const rows = [];  // each onset's points tried: its first, its costs and the point before each (-1 none)
    for (let i = 0; i < n; i += 1) {
      let lo = Math.max(i, Math.floor(2 * us[i]) - BAND);
      let hi = Math.min(points - n + i, Math.ceil(2 * us[i]) + BAND);
      if (i === 0 && !late) [lo, hi] = [0, 0];
      lo = Math.min(lo, hi);
      const row = { lo, cost: new Float64Array(hi - lo + 1).fill(Infinity), back: new Int32Array(hi - lo + 1).fill(-1) };
      if (i === 0) {
        for (let k = lo; k <= hi; k += 1) row.cost[k - lo] = cost32(us[0], k);
      } else {
        const prev = rows[i - 1];
        const prevHi = prev.lo + prev.cost.length - 1;
        let best = Infinity;
        let at = -1;
        let p = prev.lo;
        for (let k = lo; k <= hi; k += 1) {
          for (; p <= Math.min(k - 1, prevHi); p += 1) {
            if (prev.cost[p - prev.lo] < best) {
              best = prev.cost[p - prev.lo];
              at = p;
            }
          }
          if (best < Infinity) {
            row.cost[k - lo] = best + cost32(us[i], k);
            row.back[k - lo] = at;
          }
        }
      }
      rows.push(row);
    }
    const last = rows[n - 1];
    let end = -1;
    for (let k = 0; k < last.cost.length; k += 1) if (end < 0 || last.cost[k] < last.cost[end]) end = k;
    if (end < 0 || last.cost[end] === Infinity) return null;
    const ks = new Array(n);
    for (let i = n - 1, k = last.lo + end; i >= 0; i -= 1) {
      ks[i] = k;
      k = rows[i].back[k - rows[i].lo];
    }
    const at = ks.map((k) => k / 2);
    return { at, miss: us.reduce((sum, u, i) => sum + Math.abs(u - at[i]), 0) / n };
  };

  // Onsets (``u``, in sixteenths from the span's start) put on a grid of 32nds, in order, each on its own point, the
  // first on 0 unless ``late``: the points (in sixteenths) and the mean distance; null when they can't all fit.
  const quantize = (us, length, late) => {
    const points = length * 2;
    const n = us.length;
    if (!n || n > points) return null;
    if (n * points > MOST_CELLS) return quantizeBanded(us, points, late);
    const cost = cost32;
    let row = new Array(points).fill(Infinity);
    const from = [];
    for (let k = 0; k < points; k += 1) row[k] = late || k === 0 ? cost(us[0], k) : Infinity;
    from.push(row.map(() => -1));
    for (let i = 1; i < n; i += 1) {
      const next = new Array(points).fill(Infinity);
      const back = new Array(points).fill(-1);
      let best = Infinity;
      let at = -1;
      for (let k = 1; k < points; k += 1) {
        if (row[k - 1] < best) {
          best = row[k - 1];
          at = k - 1;
        }
        if (best < Infinity) {
          next[k] = best + cost(us[i], k);
          back[k] = at;
        }
      }
      row = next;
      from.push(back);
    }
    let end = -1;
    for (let k = 0; k < points; k += 1) if (end < 0 || row[k] < row[end]) end = k;
    if (end < 0 || row[end] === Infinity) return null;
    const ks = new Array(n);
    for (let i = n - 1, k = end; i >= 0; i -= 1) {
      ks[i] = k;
      k = from[i][k];
    }
    const at = ks.map((k) => k / 2);
    return { at, miss: us.reduce((sum, u, i) => sum + Math.abs(u - at[i]), 0) / n };
  };

  // A half (two beats, whole within its bar, on its first or third beat) whose three onsets, the first on its start,
  // sit nearer a quarter-note triplet's (0, 8/3, 16/3) than the sixteenths and 32nds they were put on (their cost
  // counted): six evenly spaced notes in a bar of 4/4, three in each half. Then a beat (a quarter, whole within its
  // bar, in no such half) whose two or three onsets, the first on its start, sit nearer a triplet's eighths (0, 4/3,
  // 8/3) than the grid (for two onsets clearly nearer): its onsets moved there. ``at`` in sixteenths; the onsets in
  // 192nds, and the triplets' places: each one's start and length in 192nds.
  const triplets = (us, at, bars) => {
    const out = at.map((a) => a * SIXTEENTH);
    const beats = [];
    const straightCost = (inside) =>
      inside.reduce((sum, i) => sum + Math.abs(us[i] - at[i]) + (at[i] % 1 ? THIRTY_SECOND : 0), 0);
    const onsetsIn = (from, length) => {
      const out = [];
      for (let i = firstPast(at, from, false); i < at.length && at[i] < from + length; i += 1) out.push(i);
      return out;
    };
    let start = 0;
    for (const length of bars) {
      const halves = [];
      for (let half = start; half + 8 <= start + length; half += 8) {
        const inside = onsetsIn(half, 8);
        if (inside.length !== 3 || at[inside[0]] !== half) continue;
        const triplet = inside.reduce((sum, i, j) => sum + Math.abs(us[i] - half - (8 * j) / 3), 0);
        if (triplet < straightCost(inside)) {
          inside.forEach((i, j) => { out[i] = (half + (8 * j) / 3) * SIXTEENTH; });
          beats.push({ at: half * SIXTEENTH, span: 96 });
          halves.push(half);
        }
      }
      for (let beat = start; beat + 4 <= start + length; beat += 4) {
        if (halves.some((half) => beat >= half && beat < half + 8)) continue;
        const inside = onsetsIn(beat, 4);
        if (inside.length < 2 || inside.length > 3 || at[inside[0]] !== beat) continue;
        const straight = straightCost(inside);
        const options = inside.length === 3 ? [[0, 4 / 3, 8 / 3]] : [[0, 4 / 3], [0, 8 / 3]];
        for (const option of options) {
          const triplet = inside.reduce((sum, i, j) => sum + Math.abs(us[i] - beat - option[j]), 0);
          if (inside.length === 3 || inside.some((i) => at[i] % 1) ? triplet < straight : triplet + 0.15 < straight / 2) {
            inside.forEach((i, j) => { out[i] = (beat + option[j]) * SIXTEENTH; });
            beats.push({ at: beat * SIXTEENTH, span: 48 });
            break;
          }
        }
      }
      start += length;
    }
    return { at: out, beats };
  };

  // The pieces a note from ``a`` to ``b`` (192nds) is written in: each a length a beat can have, none across a bar
  // line (``edges``) or into or out of a triplet's place (``tripletBeats``, their starts and lengths), tied.
  // (``edges`` in order, ``tripletBeats`` by their starts: none overlaps another.)
  const pieces = (a, b, edges, tripletBeats, starts = tripletBeats.map((t) => t.at)) => {
    const out = [];
    while (a < b) {
      const before = firstPast(starts, a) - 1;
      const inTriplet = before >= 0 && a < tripletBeats[before].at + tripletBeats[before].span ? tripletBeats[before] : undefined;
      const edge = edges[firstPast(edges, a)];
      let limit = edge !== undefined && edge < b ? edge : b;
      if (inTriplet !== undefined) {
        limit = Math.min(limit, inTriplet.at + inTriplet.span);
        const unit = inTriplet.span / 3;
        const length = limit - a >= 2 * unit ? 2 * unit : unit;
        out.push({ length, dur: TRIPLET_OF[length], dotted: false, tu: true });
        a += length;
        continue;
      }
      const next = starts[firstPast(starts, a)];
      if (next !== undefined && next < limit) limit = next;
      const length = STRAIGHT.find((l) => l <= limit - a) || 6;
      out.push({ length, dur: NOTE_OF[length][0], dotted: NOTE_OF[length][1], tu: false });
      a += length;
    }
    return out;
  };

  // The beat a piece after a note's first is: its notes tied on (a muted note can't be: left out), or a rest.
  // A note's marks that lead to the next note on its string (a hammer-on or pull-off, a slide) go on its last
  // piece.
  const LEADING = ["h", "sl", "sou", "sod"];
  const tiedOn = (beat, piece, last) => {
    const notes = beat.notes.filter((note) => !note.dead).map((note) => ({
      string: note.string, tie: true, marks: last ? note.marks.filter((mark) => LEADING.includes(mark)) : [] }));
    return notes.length ? { notes, ...piece, grace: false } : { rest: true, ...piece };
  };

  // A span (a bar, or a block with no inner bar line cut into ``bars``, lengths in sixteenths) read from its onsets'
  // places (``us``, sixteenths from its start; its beats ``beats``, its grace notes ``graces`` before each): each bar's
  // items timed, or null when the spacing fits no grid.
  // Onsets put on the grid, then on a triplet's eighths where they fit those better: ``at`` (192nds), the
  // triplets' beats and ``miss`` (the mean distance, in sixteenths); null when they can't all fit.
  const fitSpan = (us, bars, late) => {
    const fit = quantize(us, bars.reduce((sum, l) => sum + l, 0), late);
    if (!fit) return null;
    const { at, beats } = triplets(us, fit.at, bars);
    const miss = us.reduce((sum, u, i) => sum + Math.abs(u - at[i] / SIXTEENTH), 0) / us.length;
    return { at, tripletBeats: beats, miss };
  };

  // The commonest gap between two places in a row of any of ``rows`` (of two as common, the smaller); 0 for none.
  const commonestGap = (rows) => {
    const counts = new Map();
    for (const at of rows) at.slice(1).forEach((a, i) => counts.set(a - at[i], (counts.get(a - at[i]) || 0) + 1));
    let gap = 0;
    for (const [g, count] of counts) if (!gap || count > counts.get(gap) || (count === counts.get(gap) && g < gap)) gap = g;
    return gap;
  };
  // How badly a span's onsets fit (``fitSpan``'s): their mean distance from the grid, and a 32nd's cost for each
  // put on one between two sixteenths (a triplet's none); Infinity where they can't all fit.
  const fitCost = (fit, us) => {
    if (!fit) return Infinity;
    const thirtySeconds = fit.at.filter((a) => a % SIXTEENTH === SIXTEENTH / 2).length;
    return fit.miss + (THIRTY_SECOND * thirtySeconds) / us.length;
  };

  const spaced = (beats, graces, us, bars, late, fit = fitSpan(us, bars, late)) => {
    const total = bars.reduce((sum, l) => sum + l, 0);
    if (!fit || fit.miss > MISFIT) return null;
    const { at } = fit;
    const tripletBeats = fit.tripletBeats.slice().sort((x, y) => x.at - y.at);
    const starts = tripletBeats.map((t) => t.at);
    const edges = [];
    for (let sum = 0, i = 0; i < bars.length; i += 1) edges.push((sum += bars[i]) * SIXTEENTH);
    const out = bars.map(() => []);
    const put = (pos, item) => out[firstPast(edges, pos)].push(item);
    let pos = 0;
    if (at[0] > 0) {
      for (const piece of pieces(0, at[0], edges, tripletBeats, starts)) {
        put(pos, { rest: true, ...piece });
        pos += piece.length;
      }
    }
    beats.forEach((beat, i) => {
      const end = i + 1 < beats.length ? at[i + 1] : total * SIXTEENTH;
      for (const grace of graces[i]) put(pos, grace);
      const parts = pieces(at[i], end, edges, tripletBeats, starts);
      const tied = parts.slice(1).map((piece, j) => tiedOn(beat, piece, j === parts.length - 2));
      if (tied.length && !tied[tied.length - 1].rest) {
        for (const note of beat.notes) note.marks = note.marks.filter((mark) => note.dead || !LEADING.includes(mark));
      }
      [Object.assign(beat, parts[0])].concat(tied).forEach((item, j) => {
        put(pos, item);
        pos += parts[j].length;
      });
    });
    return out;
  };

  // The rooms of the untimed blocks: a bar between two bar lines, or a block with no inner bar line whole; each with
  // its beats, the grace notes before each, where each beat's first column is, counted from the room's first column,
  // and its width (the columns between its bar lines).
  const roomsOf = (blocks) => {
    const rooms = [];
    for (const block of blocks) {
      if (block.rhythm || !block.items.length) continue;
      const { barLines, body, end, items } = block;
      const count = block.inner ? barLines.length + 1 : 1;
      // Each item's bar found once (a block may be one line of thousands of bars).
      const byBar = block.inner ? new Array(count).fill(null).map(() => []) : [items];
      if (block.inner) for (const item of items) byBar[barOf(barLines, item)].push(item);
      for (let n = 0; n < count; n += 1) {
        const inside = byBar[n];
        if (!inside.length) continue;
        const left = block.inner && n > 0 ? barLines[n - 1] : body - 1;
        const last = inside[inside.length - 1].col;
        const right = block.inner && n < barLines.length ? barLines[n] : barLines.find((col) => col > last) || end;
        const beats = [];
        const graces = [];
        let waiting = [];
        for (const item of inside) {
          if (item.grace) {
            waiting.push(item);
          } else {
            beats.push(item);
            graces.push(waiting);
            waiting = [];
          }
        }
        if (!beats.length || waiting.length) continue;
        const at = beats.map((beat) => Math.min(...beat.notes.map((note) => note.from)) - left - 1);
        rooms.push({ block, n: block.inner ? n : -1, beats, graces, at, width: right - left - 1 });
      }
    }
    return rooms;
  };

  // The time signature of a bar ``length`` sixteenths long, in the tab's meter's denominator where it divides it.
  const signatureOf = (length, den) => {
    const num = (length * den) / 16;
    return Number.isInteger(num) ? [num, den] : signature(length * SIXTEENTH);
  };

  // Each room's bars from its spacing (``room.bars``, their items; ``room.sigs``, their time signatures), or none
  // where it fits no grid. The tab's meter is the one its text states, else 4/4 (a meter guessed from the spacing
  // was measured and left out: a bar starting on a rest, triplets or even spacing read as 3/4 as often as a real
  // one). Then the tab's spacing, from its bars between two bar lines: where a bar's first note usually stands
  // (``pad``, the first quartile: a bar may start on a rest), and its columns a sixteenth (``scale``, the median of
  // their widths past ``pad`` over the meter), steady when three or more such bars are and half of them within 15 %
  // of it.
  const timeRooms = (rooms, stated) => {
    const barred = rooms.filter((room) => room.n >= 0);
    const firsts = barred.map((room) => room.at[0]).sort((a, b) => a - b);
    const usual = firsts.length ? firsts[Math.floor((firsts.length - 1) / 4)] : 1;
    const pad = Math.min(1, usual);
    const [num, den] = stated || [4, 4];
    const meter = (16 * num) / den;  // sixteenths
    const scales = barred.map((room) => (room.width - pad) / meter).filter((c) => c > 0);
    const scale = scales.length ? median(scales) : 0;
    const steady = scales.length >= 3 && scales.filter((c) => Math.abs(c - scale) <= 0.15 * scale).length * 2 >=
      scales.length;
    const gap = commonestGap(rooms.map((room) => room.at));
    const beat = 16 / den;
    for (const room of rooms) {
      const { at, width } = room;
      // A first note well past where the tab's bars start: a rest before it.
      const late = scale > 0 && (at[0] - pad) / scale >= LATE;
      const from = late ? pad : at[0];
      const span = width - from;
      if (span <= 0) continue;
      let bars;
      if (room.n >= 0) {
        // A bar the meter long, unless the tab's steady spacing says clearly it is another whole number of beats.
        let length = meter;
        const said = scale > 0 ? span / scale : meter;
        const beats = Math.round(said / beat);
        if (steady && Math.abs(said - meter) > 0.2 * meter && beats >= 1 && beats * beat <= 2 * meter &&
            Math.abs(said - beats * beat) <= 0.15 * beats * beat) length = beats * beat;
        bars = [length];
      } else {
        // A block with no inner bar line: as many bars of the meter as its spacing holds (at the tab's scale, else
        // its commonest gap taken as an eighth), its notes spread over them; or, when its notes run past those, read
        // at that scale into as many bars as they take, the last note to its bar's end.
        const columns = scale || gap / 2;
        const count = columns > 0 ? Math.min(room.beats.length, Math.max(1, Math.round(span / columns / meter))) : 1;
        const direct = columns > 0 ? at.map((a) => (a - from) / columns) : [];
        const needs = direct.length ? Math.ceil((direct[direct.length - 1] + 0.5) / meter) : 1;
        if (needs > count && needs <= room.beats.length) {
          bars = new Array(needs).fill(meter);
          room.bars = spaced(room.beats, room.graces, direct, bars, late);
          room.sigs = bars.map((length) => signatureOf(length, den));
          continue;
        }
        bars = new Array(count).fill(meter);
      }
      const total = bars.reduce((sum, l) => sum + l, 0);
      let us = at.map((a) => ((a - from) / span) * total);
      let rest = late;
      let fit = fitSpan(us, bars, late);
      // Padding at a bar's end no longer than its gaps (the last note's length left unwritten, "--0---2---3---5--"):
      // a room of one bar read to its last note plus its commonest gap, where that fits the grid clearly better. A
      // room of several bars never (its padding a sliver of it, and a long one would be fitted twice); nor one whose
      // padding is longer than its gaps, whose last note's length is written ("-5-----------3---9---6----------").
      // It starts where the bar's own reading does: at a rest where the first note is late (a riff entering on beat
      // 3), but on its first note where that stands where the tab's bars usually start ("---0---2---3---5--" in a tab
      // of them: late only beside a start of one column at most).
      const evenGap = bars.length === 1 ? commonestGap([at]) : 0;
      const last = at[at.length - 1];
      const cost = fitCost(fit, us);
      if (evenGap > 0 && width - last - 1 <= evenGap && cost > EVEN_BETTER) {
        const evenRest = late && at[0] > usual + 1;
        const evenFrom = evenRest ? pad : at[0];
        const evenSpan = last + evenGap - evenFrom;
        const evenUs = at.map((a) => ((a - evenFrom) / evenSpan) * total);
        const evenFit = evenSpan !== span ? fitSpan(evenUs, bars, evenRest) : null;
        if (fitCost(evenFit, evenUs) + EVEN_BETTER < cost) {
          [us, rest, fit] = [evenUs, evenRest, evenFit];
        }
      }
      room.bars = spaced(room.beats, room.graces, us, bars, rest, fit);
      room.sigs = bars.map((length) => signatureOf(length, den));
    }
  };

  // Repeat dots: a * at a bar's start (the body's first column, or right after a |) opens it, one at its end (right
  // before a |, or the body's last column) closes it; the bars by the bar lines' count before them.
  const repeatDots = (lines, barLines) => {
    const opens = new Set();
    const closes = new Set();
    for (const { staff, start } of lines) {
      for (let c = 0; c < staff.length; c += 1) {
        if (staff[c] !== "*") continue;
        const n = barsBefore(barLines, start + c);
        if (c === 0 || staff[c - 1] === "|") opens.add(n);
        else if (c === staff.length - 1 || staff[c + 1] === "|") closes.add(n);
      }
    }
    return { opens, closes };
  };
  // Where the tab's header ends: its first group of candidate lines (a run of staff-like lines it reads none of, a
  // legend or a muted intro, ends nothing).
  const headerEnd = (lines, groups) => {
    const first = groups.find((g) => !g.unread);
    return first ? first.from : lines.length;
  };
  // The tab's tempo: the first line before any block that says it ("BPM- 127", "Tempo: 72", "♩ = 120", "q=120",
  // "120 bpm" alone), 30 to 300; else the hint (``options.tempo``, 30 to 300), else 90. And whether the tab or the
  // hint gave it: { bpm, known } (known false: the converter's own 90).
  const tempoOf = (lines, groups, hint) => {
    const before = headerEnd(lines, groups);
    const fallback = Number.isInteger(hint) && hint >= 30 && hint <= 300 ? { bpm: hint, known: true }
      : { bpm: 90, known: false };
    for (const line of lines.slice(0, before)) {
      const said = TEMPOS.map((form) => form.exec(line)).find(Boolean);
      if (said) {
        const bpm = Number(said[1]);
        return bpm >= 30 && bpm <= 300 ? { bpm, known: true } : fallback;
      }
    }
    return fallback;
  };
  // The tab's meter: the first line before any block that states one ("Time signature: 6/8", "4/4 time signature",
  // "Time Signature-4/4", "Measure 3/4", "4/4" alone), as [numerator, denominator]; else null.
  const meterOf = (lines, groups) => {
    const before = headerEnd(lines, groups);
    for (const line of lines.slice(0, before)) {
      const said = METERS.map((form) => form.exec(line)).find(Boolean);
      if (!said) continue;
      const [num, den] = [Number(said[1]), Number(said[2])];
      if (num >= 1 && num <= MOST_BEATS && [1, 2, 4, 8, 16].includes(den)) return [num, den];
    }
    return null;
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

  const convert = (text, title = "", options = {}) => {
    const lines = String(text || "").replace(/^\ufeff/, "").replace(/\r/g, "").split("\n");
    const staves = lines.map((line) => staffLine(line));
    // Four lines or more in a row indented alike, by the same spaces or tabs (" ----3---|", a block whose opening bars
    // were typed as a space), each a staff line past its indent: a block, its columns as written. One or two such
    // lines are a triplet's bracket or a mark under the staff.
    const indentOf = (line) => (/^[ \t]+(?=\S)/.exec(line) || [""])[0];
    for (let i = 0; i < lines.length;) {
      const indent = staves[i] ? "" : indentOf(lines[i]);
      if (!indent) {
        i += 1;
        continue;
      }
      const read = [];
      for (let j = i; j < lines.length && !staves[j] && indentOf(lines[j]) === indent; j += 1) {
        const line = staffLine(lines[j], 0, indent.length);
        if (!line) break;
        read.push(line);
      }
      if (read.length >= 4) read.forEach((line, k) => { staves[i + k] = line; });
      i += Math.max(1, read.length);
    }
    // A rule (a line of dashes alone) is no string where it can't be one: in a run of rules alone, alone at a run's
    // edge beside four named lines, or six or more named or barred (a block of its own), or between two such blocks of
    // four lines or more each, with no blank line between. Beside a line as plain as it, beside five such lines (a
    // guitar's block), or among fewer, it is an empty string whose name or bars were left off (as 1.0.4 read it).
    const styled = (line) => !line.bare && (line.start > 0 || line.staff.includes("|"));
    for (let i = 0; i < staves.length;) {
      if (!staves[i]) {
        i += 1;
        continue;
      }
      let j = i;
      while (j < staves.length && staves[j]) j += 1;
      const run = staves.slice(i, j);
      if (run.every((line) => line.bare)) {
        for (let k = i; k < j; k += 1) staves[k] = null;
      } else if (run.some(styled)) {
        // Each stretch of bare lines, and the unbroken lines of the run right above and below it.
        const stretch = (k, step) => {
          let n = 0;
          for (let q = k; q >= 0 && q < run.length && !run[q].bare; q += step) n += 1;
          return n;
        };
        for (let k = 0; k < run.length;) {
          if (!run[k].bare) {
            k += 1;
            continue;
          }
          let e = k;
          while (e < run.length && run[e].bare) e += 1;
          const [up, down] = [stretch(k - 1, -1), stretch(e, 1)];
          const plainNext = (up && !styled(run[k - 1])) || (down && !styled(run[e]));
          // A rule between two blocks of four lines or more each, or, one line alone, at a run's edge beside a block
          // of four named (a ukulele's, a bass's) or of six or more; beside five (a guitar's block with one name left
          // off), four unnamed or fewer, or two lines or more at an edge, the block's own empty strings.
          const side = up + down;
          const four = side === 4 && (up ? run[k - 1] : run[e]).name;
          const edge = e - k === 1 && (four || side >= 6);
          const rule = !plainNext && (up && down ? up >= 4 && down >= 4 : edge);
          if (rule) for (let q = k; q < e; q += 1) staves[i + q] = null;
          k = e;
        }
      }
      i = j;
    }
    // A rule right against a block that names and bars nothing (or four barred lines), which the pass above can't
    // tell from the block's own empty string: a bare line at the run's edge is a rule where the run is one line
    // longer than the tab's other runs mostly are, or, with none to go by, a run of seven plain lines (six strings and
    // a rule, far commoner than a seven-string's empty top or bottom string), or, where the tab's runs are mostly
    // seven plain lines too (each block with its rule), one whose length is unlike its block's other lines'. Bare lines at both edges: the rule is
    // the one whose length is further from the block's other lines (a tie, neither).
    const runs = [];
    for (let i = 0; i < staves.length;) {
      if (!staves[i]) {
        i += 1;
        continue;
      }
      let j = i;
      while (j < staves.length && staves[j]) j += 1;
      runs.push([i, j]);
      i = j;
    }
    runs.forEach(([i, j], r) => {
      const n = j - i;
      if (n < 5 || (!staves[i].bare && !staves[j - 1].bare)) return;
      const counts = new Map();
      runs.forEach(([a, b], q) => {
        if (q !== r && b - a >= 4 && b - a <= 8) counts.set(b - a, (counts.get(b - a) || 0) + 1);
      });
      let usual = 0;
      for (const [size, count] of counts) if (!usual || count > counts.get(usual)) usual = size;
      const run = staves.slice(i, j);
      const seven = n === 7 && !run.some(styled);
      // Every run of the tab seven plain lines with its rule: the rule where its length is unlike its block's lines'.
      const unlike = (line) => {
        const ends = run.filter((other) => other !== line).map((other) => other.end);
        return Math.abs(line.end - median(ends)) > 0.25 * Math.max(...ends);
      };
      const ruled = seven && usual === 7 && [staves[i], staves[j - 1]].some((line) => line.bare && unlike(line));
      if (!(usual ? n - 1 === usual || ruled : seven)) return;
      let at = staves[i].bare ? i : j - 1;
      if (staves[i].bare && staves[j - 1].bare) {
        const ends = run.filter((line) => !line.bare).map((line) => line.end);
        const off = (line) => Math.abs(line.end - median(ends));
        if (off(staves[i]) === off(staves[j - 1])) return;
        at = off(staves[i]) > off(staves[j - 1]) ? i : j - 1;
      }
      staves[at] = null;
    });
    const out = { beats: 0, blocks: 0, timed: 0, spaced: 0, skipped: 0 };
    // The groups of candidate lines in a row. A staff-like line it can't read on top of one, or between two of its
    // lines, spoils it: read, its strings below would shift.
    // One at its first column (an indented one is a bracket or a mark under the staff).
    const spoils = (line) => /^\S/.test(line) && staffish(line);
    const groups = [];
    for (let i = 0; i < lines.length;) {
      const spoiledAbove = !staves[i] && spoils(lines[i]) && staves[i + 1];
      if (!staves[i] && !spoiledAbove) {
        // Four staff-like lines or more in a row (staffish(), indented or not), none a staff line it reads: a part of
        // the tab it can't read, left out and counted so, never dropped unsaid. The last before a block is that
        // block's to spoil.
        let j = i;
        while (j < lines.length && !staves[j] && staffish(lines[j])) j += 1;
        if (j < lines.length && staves[j] && spoils(lines[j - 1])) j -= 1;
        if (j - i >= 4) {
          groups.push({ from: i, to: j, at: i, lines: new Array(j - i).fill(null), whole: false, unread: true });
          i = j;
          continue;
        }
        i += 1;
        continue;
      }
      let j = spoiledAbove ? i + 1 : i;
      let spoiled = Boolean(spoiledAbove);
      for (;;) {
        while (j < lines.length && staves[j]) j += 1;
        if (j + 1 < lines.length && spoils(lines[j]) && staves[j + 1]) {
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
    // The tab's tuning: its commonest block's size (of two as common, the larger), named by the first of that size
    // whose every line is named (an unnamed block before it names nothing), else standard.
    const sizes = new Map();
    for (const g of groups) if (g.whole) sizes.set(g.lines.length, (sizes.get(g.lines.length) || 0) + 1);
    let size = 0;
    for (const [n, count] of sizes) if (!size || count > sizes.get(size) || (count === sizes.get(size) && n > size)) size = n;
    const ofSize = groups.filter((g) => g.whole && g.lines.length === size);
    const namer = ofSize.find((g) => g.lines.every((line) => line.name)) || ofSize[0];
    const tuning = size ? tuningOf(namer.lines) : null;
    const named = (g) => g.lines.every((line, k) => !line.name || pitchOf(line.name) === tuning[k] % 12);

    let section = null;
    const seen = new Set();  // the strings a note was read on, for a tie
    const blocks = [];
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
      // A grace note's bar is its main note's (the next beat's by column, never one starting beside it on another
      // string), past a bar line its own column stands on or before.
      const byColumn = beats.slice().sort((x, y) => x.col - y.col);
      for (let b = byColumn.length - 1, main = null; b >= 0; b -= 1) {
        if (byColumn[b].grace) byColumn[b].main = main;
        else main = byColumn[b];
      }
      // The rhythm line above it, past a triplet's brackets: a letter for about every beat (as many as its beats, or
      // three or more for half of them at least); never a chord's name or a mark or two over a riff ("E", "T  T"),
      // wherever they stand.
      let k = g.at - 1;
      while (k >= 0 && lines[k].trim() && bracket(lines[k])) k -= 1;
      const letters = k >= 0 && RHYTHM.test(lines[k]) ? (lines[k].match(/[WHQEST]/g) || []).length : 0;
      const timeable = beats.filter((beat) => !beat.grace).length;
      const enough = letters >= timeable || (letters >= 3 && 2 * letters >= timeable);
      const rhythm = letters && enough ? lines[k] : null;
      // A triplet's brackets: |--3--| on a line between the rhythm line and the block, or right above the rhythm line.
      const spans = [];
      if (rhythm) {
        for (let q = k - 1; q < g.at; q += 1) {
          if (q < 0 || q === k || !bracket(lines[q])) continue;
          for (const found of lines[q].matchAll(/\|-*3-*\|/g)) spans.push([found.index - 1, found.index + found[0].length]);
        }
      }
      let items = beats.slice();
      if (rhythm) {
        out.timed += 1;
        items = items.concat(timeBeats(rhythm, beats, barLines, spans)).sort((a, b) => a.col - b.col);
      }
      out.beats += kept.filter((event) => !event.tie).length;
      const inner = items.length > 1 && barLines.some((col) => col > items[0].col && col < items[items.length - 1].col);
      const repeat = group.map((line) => line.repeat).find((count) => count >= 2) || labelRepeat;
      const body = Math.min(...group.map((line) => line.start));
      const end = Math.max(...group.map((line) => line.end));
      blocks.push({ section, rhythm, items, barLines, inner, repeat, body, end, ...repeatDots(group, barLines) });
      if (items.length) section = null;
    }
    if (out.beats === 0) return { tex: "", ...out, tempo: null };

    const rooms = roomsOf(blocks);
    const stated = meterOf(lines, groups);
    timeRooms(rooms, stated);
    // A bar of rest as long as the meter, its time signature the meter's.
    const [meterNum, meterDen] = stated || [4, 4];
    const meterLength = (16 * meterNum) / meterDen;
    const restBar = () => pieces(0, meterLength * SIXTEENTH, [meterLength * SIXTEENTH], [])
      .map((piece) => ({ rest: true, ...piece }));

    let signed = "4/4";
    const written = [];
    const lastOn = new Map();  // each string's last bar with a note, for a tie
    for (const block of blocks) {
      const { barLines, inner, items, rhythm } = block;
      // Bars: an untimed one's from its spacing (its room's); else by the bar lines, or by eight when none stands
      // between two of its items (a timed block with no inner bar line one bar), each as long as its notes and no
      // longer than a time signature alphaTab reads.
      const index = (item) => barOf(barLines, item);
      const read = new Map(rooms.filter((room) => room.block === block && room.bars).map((room) => [room.n, room]));
      let cut = [];
      if (inner) {
        const byBar = [];
        for (const item of items) {
          const n = index(item);
          (byBar[n] = byBar[n] || []).push(item);
        }
        // An empty bar between two bars of notes, at least half as wide as the block's bars of notes mostly are: a bar
        // of rest of the meter, so what follows comes in its time (one at the block's start or end is left out).
        const filled = [];
        for (let n = 0; n < byBar.length; n += 1) if (byBar[n]) filled.push(n);
        const widthOf = (n) => (n < barLines.length ? barLines[n] : block.end) - (n > 0 ? barLines[n - 1] : block.body - 1) - 1;
        const usual = filled.length ? median(filled.map(widthOf)) : 0;
        for (let n = filled[0]; n <= filled[filled.length - 1]; n += 1) {
          if (byBar[n]) cut.push({ n, items: byBar[n] });
          else if (widthOf(n) >= 2 && 2 * widthOf(n) >= usual) cut.push({ n, items: restBar(), rest: true });
        }
      } else if (rhythm || read.has(-1)) {
        cut.push({ n: 0, items });  // a timed block with no inner bar line: one bar
      } else {
        const eights = [];
        for (let n = 0; n < items.length; n += 8) eights.push(items.slice(n, n + 8));
        for (const eight of gracesOn(eights)) cut.push({ n: 0, items: eight });
      }
      cut = cut.flatMap(({ n, items: bar, rest }) => {
        if (rest) return [{ n, items: bar, sig: signatureOf(meterLength, meterDen) }];
        const room = read.get(inner ? n : -1);
        if (room) {
          return room.bars.map((piece, b) => ({ n: inner ? n : -1, items: piece, sig: room.sigs[b] || barSignature(piece) }));
        }
        return fitted(bar).map((piece) => ({ n: inner ? n : -1, items: piece }));
      });
      // Wherever its bars were cut (by bar lines, by spacing, by length), no grace note ends one a bar follows.
      gracesOn(cut.map((bar) => bar.items));
      if (read.size) out.spaced += 1;
      cut.forEach(({ n: barNo, items, sig }, n) => {
        const bar = reachedTies(items, written.length, lastOn);
        let head = "";
        if (n === 0 && block.section) head += '\\section "' + block.section + '" ';
        const [sNum, sDen] = sig || barSignature(bar);
        if (sNum + "/" + sDen !== signed) head += "\\ts " + sNum + " " + sDen + " ";
        signed = sNum + "/" + sDen;
        const first = n === 0 || cut[n - 1].n !== barNo || barNo < 0;
        const last = n === cut.length - 1 || cut[n + 1].n !== barNo || barNo < 0;
        if (n === 0 && block.repeat) head += "\\ro ";
        else if (inner ? first && block.opens.has(barNo) : n === 0 && block.opens.size) head += "\\ro ";
        if (n === cut.length - 1 && block.repeat) head += "\\rc " + block.repeat + " ";
        else if (inner ? last && block.closes.has(barNo) : n === cut.length - 1 && block.closes.size) head += "\\rc 2 ";
        written.push(head + barText(bar) + " |\n");
      });
    }
    const name = clean(title);
    const tempo = tempoOf(lines, groups, (options || {}).tempo);
    const head = (name ? '\\title "' + name + '"\n' : "") + "\\tempo " + tempo.bpm + "\n.\n" +
      '\\track "Guitar"\n\\staff {tabs}\n\\tuning ' + tuning.map(noteName).join(" ") + "\n";
    return { tex: head + written.join(""), ...out, tempo: tempo.known ? tempo.bpm : null };
  };

  window.caracoleTextab = Object.freeze({ convert });
})();
