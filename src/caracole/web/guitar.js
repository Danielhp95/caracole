// caracole serve's Guitar Pro page (guitar_page.py): the song's Guitar Pro file, drawn and played by alphaTab.
//
// The file's bytes are in the page (#gp, base64); alphaTab, its music font and its SoundFont come in the one
// script caracole serve sends with it (window.caracoleAlphaTab, web/alphatab.py). The page runs in a sandbox, an
// origin of its own, and loads nothing else: the font is a data: URI, the SoundFont is handed over as bytes, and
// alphaTab's synthesizer runs in a worker made from a blob: of the library's own text. Its audio goes through a
// ScriptProcessor, since an AudioWorklet module can't be loaded here. Every element is made with createElement and
// textContent. The page says where it stands on <html> (data-rendered, the times the score was drawn;
// data-player: loading, ready, playing, paused, or none when there is no score to play; data-track, the tracks shown,
// their indexes joined by commas; data-textab, a text tab's counts), for the tests.
//
// A text tab (#gp's data-kind="text": tab.txt, gametab-N.txt) is read as UTF-8 (a byte that isn't is replaced),
// converted to alphaTex by textab.js (window.caracoleTextab: the song's tempo, #gp's data-tempo when a sheet of the
// song states one, its tempo where the tab states none), and its alphaTex's bytes handed to the same loader a
// Guitar Pro file's are: one track, "Guitar", drawn and played as any score. Under the score, the tab as written
// (details#as-written, folded), for what the converter leaves out; open, with no score, when it read no note ("No tab
// in this file the player can read") or alphaTab refused what it made ("Couldn't read this tab"), and open too
// when the converter left parts of it out, which a line under the header counts (#gp-left). A tab with blocks with no
// rhythm line says so in an ⓘ at the end of the file's line (#gp-note: its rhythm guessed from the spacing, or even
// eighths where the spacing fits nothing, there or where it gives none).
//
// One bar at the foot (#gp-foot), in the sheet viewer's form: Play (its word and its title Pause while it plays),
// Tempo (its value over its word, and the slider with its word and what it comes to, "96 bpm · 100%": the bpm in
// force where the cursor is, sayTempo), Tracks, View (#gp-view: Tab only, Score and tab) and More (#gp-more), which
// opens Settings (#gp-settings): Text, the tab's size (A−, #size-now, A+: 75 to 200 %) and the theme (Auto, Light,
// Dark), and File (Download or a text tab's Text, and Back to the start). View is a popover opening upward, Settings
// a sheet at the foot (a panel over the bar's right end from 1200 px), and under 1200 px Tempo a panel over the bar,
// one of the three open at a time; each closes on a press outside it or Escape inside it, View on a choice too,
// Settings by its × or More again (× and Escape give the focus to its tool; a press outside leaves it where the press
// put it). The size and the theme are kept in the address's hash (keep: `size`, `theme`; the head's THEME_HEAD set
// html[data-theme] before the body), the score drawn again at once, keeping the bar in view (keepPlace).
// Tempo's panel holds Count-in and Metronome too, and the bar a sixth tool, Loop (#gp-loop, before View: Off, Song,
// Bars from #loop-from to #loop-to, or a mouse's drag across the score), both made here once the score is read
// (Practice, below); the clicks are kept in the hash with the size and the theme (countin, metronome).
// From 1200 px (the viewer's wide break) the bar is one row and holds the slider and the track chips itself, the
// chips scrolling sideways in their own box. Play scrolls nothing: playing, the page moves only to bring the bar
// played back above the foot (follow).
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const status = $("gp-status");
  const say = (text, failed) => {
    status.textContent = text;
    status.classList.toggle("failed", Boolean(failed));
  };
  // View and More: a press outside one closes it, and Escape inside it, which gives its summary the focus back (a
  // choice in View closes it; Settings, More's, stays open while its choices are pressed); one opening closes the
  // other.
  const more = $("gp-more");
  const viewMenu = $("gp-view");
  const menus = [more, viewMenu];  // Loop's joins them once the score is read (loopTool, below)
  const popover = (menu) => {
    const menuAway = (e) => { if (!menu.contains(e.target)) menu.open = false; };
    menu.addEventListener("toggle", () => {
      if (menu.open) {
        for (const other of menus) if (other !== menu) other.open = false;
        shutTempo(false);
        document.addEventListener("click", menuAway, true);
      } else {
        document.removeEventListener("click", menuAway, true);
      }
    });
    menu.addEventListener("keydown", (e) => {
      if (e.key !== "Escape" || !menu.open) return;
      e.stopPropagation();
      menu.open = false;
      menu.querySelector("summary").focus();
    });
  };
  for (const menu of menus) popover(menu);
  $("gp-file").addEventListener("click", () => { more.open = false; });
  $("gp-settings-x").addEventListener("click", () => {
    more.open = false;
    more.querySelector("summary").focus();
  });
  // Settings' Text (#gp-settings): the tab's size (A−, #size-now, A+: SIZES, in % of the size the page draws it at)
  // and the theme (Auto, Light, Dark: html[data-theme], which THEME_HEAD set from the address before the body). Each
  // choice is kept in the address's hash (keep), the page's one memory in its sandbox: `size` (none at 100) and
  // `theme` (none for Auto), every other member kept as it came, written in place with no history step; a value it
  // doesn't know is Auto or 100 %. The Sheet icon carries the theme back to the sheet (#theme=), and `awake`. The score
  // is drawn again at once (drawAgain, once there is one: below), keeping the bar in view where it was (keepPlace).
  const SIZES = [75, 100, 125, 150, 175, 200];
  const address = () => {
    try {
      return new URLSearchParams(location.hash.slice(1));
    } catch (e) {
      return new URLSearchParams();
    }
  };
  let size = SIZES.find((n) => String(n) === address().get("size")) || 100;
  let theme = root.dataset.theme || "auto";
  // Count-in and Metronome (beside the tempo, below), each kept as `countin=1` and `metronome=1` while on.
  let countIn = address().get("countin") === "1";
  let metronome = address().get("metronome") === "1";
  let drawAgain = null;
  // Loop's selection on the score marked again for the tracks shown (markBars, once there is one: below).
  let markLoop = () => {};
  const keep = () => {
    const params = address();
    params.delete("size");
    if (size !== 100) params.append("size", String(size));
    params.delete("theme");
    if (theme !== "auto") params.append("theme", theme);
    params.delete("countin");
    if (countIn) params.append("countin", "1");
    params.delete("metronome");
    if (metronome) params.append("metronome", "1");
    const hash = params.toString();
    try {
      history.replaceState(history.state, "", hash ? "#" + hash : location.pathname + location.search);
    } catch (e) {
      // an address the browser won't rewrite: the choice holds until the page is left
    }
  };
  const smaller = $("smaller");
  const bigger = $("bigger");
  const saySize = () => {
    $("size-now").textContent = size + "%";
    smaller.setAttribute("aria-disabled", String(size === SIZES[0]));
    bigger.setAttribute("aria-disabled", String(size === SIZES[SIZES.length - 1]));
  };
  const step = (by) => {
    const next = SIZES[SIZES.indexOf(size) + by];
    if (next === undefined) return;  // at an end: nothing drawn again
    size = next;
    saySize();
    keep();
    if (drawAgain) drawAgain();
  };
  smaller.addEventListener("click", () => step(-1));
  bigger.addEventListener("click", () => step(1));
  // A link pressed that loads another page keeps its tint until that page shows (base.css a[href].pressed): a plain
  // click (the main button, no modifier) that nothing prevented, on a link whose address is another than the page's
  // beyond its fragment, with no download and that opens here (no target, or _self), sets class pressed on it alone
  // (pressLink), and so does the ‹ that goes back in the history (below, whose own listener prevents its link); every
  // pressed is taken off as a page is shown (pageshow: the page brought back from the browser's cache comes back as it
  // left) and PRESSED_MS after it was set (a link the app answers itself leaves the page where it is).
  // library_assets/library.js and viewer/layers.js have the same block, as each page inlines its own scripts.
  const PRESSED_MS = 3000;
  let pressedTimer = 0;
  const unpress = () => {
    clearTimeout(pressedTimer);
    for (const a of document.querySelectorAll("a.pressed")) a.classList.remove("pressed");
  };
  const pressLink = (a) => {
    unpress();
    a.classList.add("pressed");
    pressedTimer = setTimeout(unpress, PRESSED_MS);
  };
  // The link's own parts (an <a> reads its address as location does): an SVG link has none, and is no page's.
  const leavesPage = (a) => ["http:", "https:", "file:"].includes(a.protocol) &&
    (a.origin !== location.origin || a.pathname !== location.pathname || a.search !== location.search);
  const opensHere = (a) => !a.hasAttribute("download") &&
    ["", "_self"].includes((a.getAttribute("target") || "").toLowerCase());
  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target instanceof Element ? e.target.closest("a[href]") : null;
    if (a && opensHere(a) && leavesPage(a)) pressLink(a);
  });
  window.addEventListener("pageshow", unpress);
  // The ‹ to the song in the library: back in the history when the library is the page behind, so that it comes
  // back as it was left (scrolled, on its tab, with its search); else the link. Behind, as layers.js says it for the
  // viewer's pages: the page's entry the one a link loaded it at (the page makes no entry of its own but the Tracks
  // sheet's, a modal one), history.length above 1, and the referrer it was loaded with (heard) the link's page, origin
  // and path ("/" and "/index.html" the same), its query and fragment left out. A Back that took the page
  // nowhere within LEAVE_MS (no entry behind in this tab: history.length counts those ahead too) follows the link; a
  // page on its way out (beforeunload, pagehide: a slow server's page still to come) waits for it. A click with a
  // modifier is the browser's.
  const backLink = document.querySelector("a.gp-back");
  const LEAVE_MS = 500;
  const pageOf = (address) => {
    try {
      const url = new URL(address);
      const path = url.pathname;
      return url.origin + (path.endsWith("/index.html") ? path.slice(0, -"index.html".length) : path);
    } catch (err) {
      return null;
    }
  };
  // The referrer the page's entry was first loaded with, kept in its state ({ caracoleFrom: 0, caracoleReferrer }, as
  // layers.js marks a viewer page's), since a sandboxed page loaded again has none; null where the entry is none a
  // link loaded (a reload, Back or Forward onto one unmarked) or can't be marked.
  const heard = (() => {
    const state = history.state;
    if (state && state.caracoleFrom === 0 && typeof state.caracoleReferrer === "string") return state.caracoleReferrer;
    let type = "";
    try {
      type = performance.getEntriesByType("navigation")[0].type;
    } catch (err) { /* a browser that can't say */ }
    if (state !== null || type !== "navigate") return null;
    try {
      history.replaceState({ caracoleFrom: 0, caracoleReferrer: document.referrer }, "");
      return document.referrer;
    } catch (err) {
      return null;
    }
  })();
  let leaving = false;
  let going = false;
  const sure = () => {  // heard, the beforeunload listener takes itself off: the page left keeps none (Firefox's cache)
    going = true;
    window.removeEventListener("beforeunload", sure);
  };
  window.addEventListener("pagehide", sure);
  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    going = false;
    leaving = false;
    window.removeEventListener("beforeunload", sure);
  });
  if (backLink) {
    backLink.addEventListener("click", (e) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      if (leaving) {
        e.preventDefault();  // pressed again on the way
        return;
      }
      const from = heard ? pageOf(heard) : null;
      if (history.length < 2 || from === null || from !== pageOf(backLink.href)) return;
      e.preventDefault();
      pressLink(backLink);
      leaving = true;
      going = false;
      window.addEventListener("beforeunload", sure);
      history.back();
      setTimeout(() => {
        if (!leaving || going) return;
        leaving = false;
        window.removeEventListener("beforeunload", sure);
        location.assign(backLink.href);
      }, LEAVE_MS);
    });
  }
  const sheetLink = document.querySelector("a.gp-sheet");
  const sheetHref = sheetLink ? sheetLink.getAttribute("href") : "";
  const themes = ["auto", "light", "dark"].map((name) => [name, $("theme-" + name)]);
  // The Sheet icon carries back what the sheet's own address understands (screen.js carry): the theme, and the
  // screen's minutes (`awake`) as the sheet's link brought them, which keep holds.
  const sayTheme = () => {
    for (const [name, button] of themes) button.setAttribute("aria-pressed", String(name === theme));
    if (!sheetLink) return;
    const back = new URLSearchParams();
    if (theme !== "auto") back.set("theme", theme);
    const awake = address().get("awake");
    if (awake !== null) back.set("awake", awake);
    const hash = back.toString();
    sheetLink.setAttribute("href", hash ? sheetHref + "#" + hash : sheetHref);
  };
  for (const [name, button] of themes) {
    button.addEventListener("click", () => {
      if (name === theme) return;
      theme = name;
      if (name === "auto") delete root.dataset.theme;
      else root.dataset.theme = name;
      sayTheme();
      keep();
      if (drawAgain) drawAgain();  // the score's colours are the tokens' (colours)
    });
  }
  saySize();
  sayTheme();
  // Tempo, under 1200 px: its tool opens the slider in a panel over the bar (#tempo-box[data-open]), which a press
  // outside it, Escape inside it (the focus back on the tool), a menu opening or a screen widened to 1200 px close.
  const tempoBox = $("tempo-box");
  const tempoOpen = $("tempo-open");
  const tempoAway = (e) => { if (!tempoBox.contains(e.target)) shutTempo(false); };
  const shutTempo = (refocus) => {
    if (!tempoBox.hasAttribute("data-open")) return;
    tempoBox.removeAttribute("data-open");
    tempoOpen.setAttribute("aria-expanded", "false");
    document.removeEventListener("click", tempoAway, true);
    if (refocus) tempoOpen.focus();
  };
  tempoOpen.addEventListener("click", () => {
    if (tempoBox.hasAttribute("data-open")) {
      shutTempo(false);
      return;
    }
    for (const menu of menus) menu.open = false;
    tempoBox.setAttribute("data-open", "");
    tempoOpen.setAttribute("aria-expanded", "true");
    document.addEventListener("click", tempoAway, true);
  });
  tempoBox.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !tempoBox.hasAttribute("data-open")) return;
    e.stopPropagation();
    shutTempo(true);
  });
  // An ⓘ (``id``): a button named ``name`` whose tap (Enter or Space), or a hovering pointer, shows ``words`` in a
  // popover beside it; the words are in the page all along, clipped while it is closed, so a screen reader hears them
  // as the button's description. A second tap, a press elsewhere or Escape on it closes it.
  const SVG = "http://www.w3.org/2000/svg";
  const infoTip = (id, words, name) => {
    const box = document.createElement("span");
    box.id = id;
    box.className = "gp-tip";
    const button = box.appendChild(document.createElement("button"));
    button.type = "button";
    button.className = "gp-tip-btn";
    button.setAttribute("aria-label", name);
    button.setAttribute("aria-expanded", "false");
    const glyph = button.appendChild(document.createElementNS(SVG, "svg"));
    glyph.setAttribute("viewBox", "0 0 24 24");
    glyph.setAttribute("aria-hidden", "true");
    glyph.setAttribute("focusable", "false");
    for (const d of ["M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0", "M12 11v5.5", "M12 7.5v.01"]) {
      glyph.appendChild(document.createElementNS(SVG, "path")).setAttribute("d", d);
    }
    const text = box.appendChild(document.createElement("span"));
    text.className = "gp-tip-text";
    text.id = id + "-words";
    text.setAttribute("role", "note");
    text.textContent = words;
    button.setAttribute("aria-describedby", text.id);
    const away = (e) => { if (!box.contains(e.target)) shut(); };
    const shut = () => {
      button.setAttribute("aria-expanded", "false");
      document.removeEventListener("click", away, true);
    };
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-expanded") === "true") {
        shut();
        return;
      }
      button.setAttribute("aria-expanded", "true");
      document.addEventListener("click", away, true);
    });
    box.addEventListener("keydown", (e) => {
      if (e.key !== "Escape" || button.getAttribute("aria-expanded") !== "true") return;
      e.stopPropagation();
      shut();
    });
    return box;
  };
  const bytesOf = (text) => {
    const raw = atob(text);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
    return bytes;
  };
  const gp = $("gp");
  let bytes = bytesOf(gp.textContent.trim());
  // A text tab: the tab as written, under the score, whatever comes of it.
  const isText = gp.dataset.kind === "text";
  const text = isText ? new TextDecoder("utf-8").decode(bytes) : "";
  let written = null;
  if (isText) {
    written = document.createElement("details");
    written.id = "as-written";
    written.className = "gp-written";
    const summary = written.appendChild(document.createElement("summary"));
    summary.textContent = "The tab as written";
    written.appendChild(document.createElement("pre")).textContent = text;
    $("score").after(written);
  }
  // No score to play: the reason, the tab as written open.
  const none = (words, isFailure) => {
    say(words, isFailure);
    if (written) written.open = true;
    root.dataset.player = "none";
  };
  const at = window.caracoleAlphaTab;
  const lib = window.alphaTab;
  if (!at || !lib) {
    if (isText) none("Couldn't read this tab: it is below, as written.", true);
    else say("alphaTab didn't load. Download the file instead.", true);
    return;
  }

  // alphaTab's workers run the library itself, the very text the bundle holds, as a blob: the sandbox lets the
  // page load no script from the server into a worker, and one of the page's own is allowed (worker-src blob:).
  const workerUrl = URL.createObjectURL(new Blob(["(" + at.library.toString() + ")();"],
    { type: "text/javascript" }));
  lib.Environment.initializeMain(
    (settings, name) => new Worker(workerUrl, { name }),
    () => Promise.reject(new Error("no audio worklet on this page")));

  const narrow = window.matchMedia("(max-width: 599px)");  // a phone: Tab only at first, drawn at 0.8
  const wide = window.matchMedia("(min-width: 1200px)");  // the chips and the slider in the bar
  wide.addEventListener("change", () => shutTempo(false));
  const dark = window.matchMedia("(prefers-color-scheme: dark)");
  const views = Array.from(document.querySelectorAll("input[name=view]"));
  const tabOnly = () => (views.find((v) => v.checked) || {}).value !== "score";
  (views.find((v) => v.value === (narrow.matches ? "tab" : "score")) || views[0]).checked = true;

  // The score's colours, the page's own tokens (base.css), light or dark.
  const token = (name) => getComputedStyle(root).getPropertyValue(name).trim();
  const colours = () => ({
    display: {
      resources: {
        mainGlyphColor: token("--text"),
        secondaryGlyphColor: token("--muted"),
        scoreInfoColor: token("--text"),
        barNumberColor: token("--muted"),
        staffLineColor: token("--border-strong"),
        barSeparatorColor: token("--control-edge"),
      },
    },
  });
  // Tab only shows a track's tablature alone, which a track without one (a piano's, the drums') hasn't got: that
  // one is shown as a score, whatever the switch says, and the switch waits for a track with a tab.
  const percussion = (track) => track.staves.some((staff) => staff.isPercussion) ||
    (track.playbackInfo && track.playbackInfo.primaryChannel === 9);  // MIDI's channel 10
  const hasTab = (track) => Boolean(track) && !percussion(track) && track.staves.some((staff) =>
    staff.showTablature && staff.tuning && staff.tuning.length > 0);
  // A drum kit: a percussion track, or one written as strings that are all tuned to MIDI's note 0, as Guitar Pro 5
  // files from elsewhere carry the drums (on channel 10, which alphaTab moves when the track isn't marked as drums):
  // its tab's numbers are the drums' notes, so its tab is still shown.
  const drums = (track) => percussion(track) || track.staves.some((staff) =>
    staff.tuning && staff.tuning.length > 0 && staff.tuning.every((note) => note === 0));
  // The track the page opens on, the first a guitarist would want. Of the tracks with notes and a tab (not the
  // drums'), the first whose name says a guitar; else the first whose name says nothing of it, a guitar's sound
  // (General MIDI's 24 to 31) first; else the first whose name says a voice, keys, a synth, the drums or a bass. Else
  // the first track with notes, else the first. A Guitar Pro 3 file writes every track as a tab, the vocals' too.
  const GUITAR = /guit|gitar|chitar|gtr|\bgt\b/i;
  const ELSE = /voc|voice|vox|sing|choir|piano|keys|keyb|organ|synth|string|drum|perc/i;
  const notes = (track) => track.staves.some((staff) => staff.bars.some((bar) => bar.voices.some((voice) =>
    voice.beats.some((beat) => beat.notes.length > 0))));
  const wanted = (track) => {
    if (!notes(track)) return 5;
    if (!hasTab(track) || drums(track)) return 4;
    const name = String(track.name || "");
    if (/bass/i.test(name)) return 3;  // a bass guitar too
    if (GUITAR.test(name)) return 0;
    if (ELSE.test(name)) return 3;
    const program = track.playbackInfo ? track.playbackInfo.program : -1;
    return program >= 24 && program <= 31 ? 1 : 2;
  };
  const opening = (tracks) => {
    const ranks = tracks.map(wanted);
    return ranks.indexOf(Math.min(...ranks));
  };
  let score = null;
  let shown = [0];  // the indexes of the tracks shown, in the score's order
  const viewSwitch = $("view");
  const look = (s) => {
    s.fillFromJson(colours());
    const tab = score === null || shown.every((index) => hasTab(score.tracks[index]));
    viewSwitch.disabled = !tab;
    s.display.staveProfile = tabOnly() && tab ? lib.StaveProfile.Tab : lib.StaveProfile.Default;
    s.display.scale = (narrow.matches ? 0.8 : 1) * size / 100;
  };

  // alphaTab's canvas (1.8.4) draws each part of the score (the header, the tuning's box, each line of bars, its
  // name at the foot) on a fresh <canvas> the size of the part's box, and some of what it draws reaches past that
  // box: the header's first line, drawn hanging from the box's very top in a font whose letters rise above that
  // line, a tempo's note over the bars. A canvas cuts it. So each one is made ROOM px taller above the box and below
  // it, its drawing moved down by as much and the canvas itself up by as much: what alphaTab draws lands where it
  // put it, and what reaches past the box shows, in the room between two parts, as in alphaTab's SVG (whose parts
  // are overflow: visible). The fresh 2D context starts black, too, and alphaTab gives it a colour only when that
  // differs from the last colour it set: a part that starts in the colour the one before ended in (the score's
  // header, after notes drawn in the same --text) was drawn black, unreadable on the dark page. Each fresh context
  // is given the colour alphaTab takes it to have.
  const ROOM = 12;
  const contexts = (canvas) => Object.values(canvas).filter((v) => v instanceof CanvasRenderingContext2D);
  const mend = (canvas) => {
    const proto = Object.getPrototypeOf(canvas);
    if (proto.caracoleMended) return;
    proto.caracoleMended = true;
    const begin = proto.beginRender;
    proto.beginRender = function (width, height, ...rest) {
      const before = contexts(this);
      const result = begin.call(this, width, height + 2 * ROOM, ...rest);
      const context = contexts(this).find((c) => !before.includes(c));
      if (context) {
        const element = context.canvas;
        const m = context.getTransform();  // alphaTab's scale: the page's pixel ratio times the score's
        context.setTransform(m.a, m.b, m.c, m.d, m.e, m.f + ROOM * element.height / (height + 2 * ROOM));
        element.style.position = "relative";
        element.style.top = -ROOM + "px";
        context.fillStyle = context.strokeStyle = this.color.rgba;
      }
      return result;
    };
  };

  const settings = new lib.Settings();
  settings.core.engine = "html5";  // a canvas: SVG would set thousands of style attributes
  settings.core.useWorkers = true;
  settings.core.enableLazyLoading = false;
  settings.core.fontDirectory = "";
  settings.core.smuflFontSources = new Map([[lib.FontFileFormat.Woff2, at.font]]);
  settings.player.playerMode = lib.PlayerMode.EnabledSynthesizer;
  settings.player.outputMode = lib.PlayerOutputMode.WebAudioScriptProcessor;
  settings.player.enableCursor = true;
  settings.player.scrollMode = lib.ScrollMode.Off;  // the page moves only to follow the bar played (follow, below)
  settings.display.layoutMode = lib.LayoutMode.Page;

  const failed = (e) => {
    if (isText) none("Couldn't read this tab: it is below, as written.", true);
    else say("alphaTab couldn't read this file (" + String((e && (e.message || e)) || "an error") +
      "). Download it instead.", true);
  };
  let read = null;
  if (isText) {
    try {
      const heading = document.querySelector("header.gp-head h1");
      // The song's tempo its sheets state (#gp's data-tempo, guitar_routes.song_tempo), for a tab that states none.
      const options = { tempo: gp.dataset.tempo ? Number(gp.dataset.tempo) : undefined };
      read = window.caracoleTextab.convert(text, heading ? heading.textContent : "", options);
    } catch (e) {
      failed(e);
      return;
    }
    root.dataset.textab = JSON.stringify({ beats: read.beats, blocks: read.blocks, timed: read.timed,
      spaced: read.spaced, skipped: read.skipped });
    if (!read.beats) {
      none("No tab in this file the player can read: it is below, as written.", false);
      return;
    }
    bytes = new TextEncoder().encode(read.tex);
  }
  try {
    score = lib.importer.ScoreLoader.loadScoreFromBytes(bytes, settings);
  } catch (e) {
    failed(e);
    return;
  }
  if (read) {
    // Where the tab gives no rhythm, an ⓘ at the end of the file's line (how the player reads it: guessed from the
    // spacing, or even eighths); how many parts of the tab were left out, in words under the header (something is
    // missing: the tab as written then open).
    if (read.timed < read.blocks) {
      const sub = document.querySelector(".gp-sub");
      const untimed = read.blocks - read.timed;
      const how = !read.spaced ? "Even eighths" : read.spaced < untimed ? "Rhythm guessed from the spacing, or even eighths,"
        : "Rhythm guessed from the spacing";
      sub.append(" ", infoTip("gp-note", read.timed ? how + " where this tab gives no rhythm."
        : how + ": this tab gives no rhythm.", "About this tab"));
    }
    if (read.skipped) {
      const note = document.createElement("p");
      note.id = "gp-left";
      note.className = "gp-note";
      note.textContent = read.skipped === 1 ? "1 part of the tab is left out: it is below, as written."
        : read.skipped + " parts of the tab are left out: they are below, as written.";
      document.querySelector("header.gp-head").after(note);
      written.open = true;
    }
  }
  shown = [Math.max(0, opening(score.tracks))];
  look(settings);

  const api = new lib.AlphaTabApi($("score"), settings);
  window.caracoleGuitar = api;
  if (api.renderer.instance && api.renderer.instance.canvas) mend(api.renderer.instance.canvas);
  let drawn = 0;
  let ready = false;
  root.dataset.rendered = "0";
  root.dataset.player = "loading";
  const play = $("play");
  const stop = $("stop");
  // The drawings the page asked for (asked) and those over (over: postRenderFinished, never more than asked), which
  // alphaTab makes in the order asked; one it can't make (an error) settles them all, and at no width it makes none
  // and says nothing, so none is counted (ask). alphaTab's own drawings on a resize (a phone turned) come in that
  // order too, each announced by its resize event as it asks for it: `queued` holds, in order, whether each drawing
  // to come is the page's, so a resize's ending is never counted as a press's (its renderStarted says no resize when
  // alphaTab draws it whole, so that event can't tell them apart). Its one blind spot: a resize that posts no finish
  // would leave the queue off by one; the page's Page layout always posts one (in alphaTab 1.8.4 only
  // HorizontalScreen has supportsResize false, and an invisible container defers the resize and its event until it
  // shows).
  let asked = 0;
  let over = 0;
  let kept = null;
  const queued = [];
  const ask = () => {
    if (api.container.width) {
      asked += 1;
      queued.push(true);
    } else kept = null;
  };
  api.resize.on(() => queued.push(false));
  const redraw = () => {
    look(api.settings);
    api.updateSettings();
    ask();
    api.render();
  };
  api.error.on(failed);
  say("Drawing the tab");
  // A new size or theme keeps the bar in view where it was: before the drawing, the first bar whose box ends below the
  // window's top and its top's place in the window (alphaTab's bounds, in the surface's pixels, as follow reads them);
  // once the drawing it asked for is over (postRenderFinished), that bar back at that place, 12 px under the window's
  // top at the least. Nothing kept while the page hasn't scrolled, nor while a drawing is underway (its bounds aren't
  // known). Presses in a row keep the place the first one saw until the last drawing they asked for is over
  // (kept.until), whatever drawings end before it (an earlier press's, the tracks', alphaTab's own on a resize); a
  // drawing alphaTab can't make (an error, or none at all at no width) keeps nothing for later ones.
  const surfaceTop = () => {
    const surface = document.querySelector("#score .at-surface");
    return surface ? surface.getBoundingClientRect().top : null;
  };
  const placeNow = () => {
    const lookup = api.renderer.boundsLookup;
    const top = surfaceTop();
    if (window.scrollY <= 0 || !lookup || !lookup.isFinished || top === null) return null;
    for (const system of lookup.staffSystems) {
      for (const bar of system.bars) {
        const b = bar.visualBounds;
        if (top + b.y + b.h > 0) return { index: bar.index, offset: Math.max(12, top + b.y) };
      }
    }
    return null;
  };
  const keepPlace = () => {
    if (!kept) kept = placeNow();
    if (kept) kept.until = asked + 1;  // the drawing asked for next
  };
  const placeAgain = (place) => {
    const lookup = api.renderer.boundsLookup;
    const found = lookup && lookup.isFinished ? lookup.findMasterBarByIndex(place.index) : null;
    const top = surfaceTop();
    if (!found || top === null) return;
    window.scrollTo({ top: window.scrollY + top + found.visualBounds.y - place.offset, behavior: "auto" });
  };
  api.postRenderFinished.on(() => {
    if (!queued.shift()) return;  // a resize's drawing (or one the page didn't ask for)
    over = Math.min(asked, over + 1);
    if (!kept || over < kept.until) return;
    const place = kept;
    kept = null;
    // The surface takes its new height in the frames after: the place is found again once it has.
    requestAnimationFrame(() => requestAnimationFrame(() => placeAgain(place)));
  });
  api.error.on(() => {
    over = asked;
    queued.length = 0;
    kept = null;
  });
  // The reader's own scroll while a drawing is owed (a wheel, a finger moving, a scrolling key) is where they are now:
  // the kept place is let go, never snapped back to. A key a focused control takes as its own is no scroll: Space on a
  // button, a summary or an input (its press; on a link Space scrolls the page), the arrows, Home and End on an input;
  // the page keys (PageUp, PageDown, and the arrows on a button A+ kept the focus of) are. A touch's start alone is no
  // scroll (a tap on A+ starts with one), nor the page's own scrollTo.
  const SCROLL_KEYS = new Set(["PageUp", "PageDown", "ArrowUp", "ArrowDown", "Home", "End", " "]);
  const ownKey = (target, key) => {
    if (!(target instanceof Element)) return false;
    if (target.closest("textarea, select, [contenteditable]")) return true;
    if (key === " " && target.closest("button, summary, input")) return true;
    return key !== "PageUp" && key !== "PageDown" && target.closest("input") !== null;
  };
  const letGo = () => {
    kept = null;
  };
  window.addEventListener("wheel", letGo, { passive: true });
  window.addEventListener("touchmove", letGo, { passive: true });
  window.addEventListener("keydown", (e) => {
    if (SCROLL_KEYS.has(e.key) && !ownKey(e.target, e.key)) letGo();
  });
  drawAgain = () => {
    keepPlace();
    say("Drawing the tab");
    redraw();
  };

  // The tracks, laid out: a button for each, its name and its kind (its strings, the drums, or no tab: a voice's,
  // a piano's), pressed while it is shown, and a speaker on it that mutes it. A name cut short is whole in the
  // button's title, and a kind the name says already ("Drums") isn't said twice. A tap shows that track alone; with
  // Shift, Ctrl or ⌘ held it is shown beside those shown, or taken away from them (the last one stays), and so on a
  // touch screen with a long press (HOLD ms, the finger still), whose tap at the end does nothing more. A track
  // stays muted, whichever is shown, while the page is open: the synthesizer mutes its channels at once, playing or
  // not, and keeps them muted (alphaTab never resets them; and the track's playbackInfo says so too). The page
  // keeps which are muted itself, none at first: a track the file saves muted (its playbackInfo says so) is
  // heard, alphaTab never applying that to the synthesizer, so it is shown as heard.
  //
  // Under 1200 px (guitar.css) the chips give way to the bar's Tracks, #tracks-open, which opens a sheet of the
  // tracks, a modal <dialog>: a row each with a tick (shown), its name and kind, and a speaker (muted). The ticks only
  // choose: the tracks ticked are drawn once, when the sheet closes, since alphaTab draws the whole score again for a
  // change of tracks, which takes a moment on a phone. The page's one track shown can't be unticked. Done, a tap
  // outside the sheet, Escape and Android's Back close it, and so does a screen widened to 1200 px (Tracks pressed
  // while the screen is wide opens nothing). Both are built whatever the screen, for a score of two tracks or more,
  // and each shows by its width; Tracks says "Tracks" alone (the sheet's ticks say which are shown).
  const HOLD = 450;
  const bar = $("tracks");
  bar.title = "A tap shows a track alone; Shift-click, or hold it, to show it beside the others";  // the chips' hint
  const trackName = (track, index) => String(track.name || "").trim() || "Track " + (index + 1);
  const trackKind = (track) => {
    if (drums(track)) return "drums";
    const staff = track.staves[0];
    const strings = staff && staff.tuning ? staff.tuning.length : 0;
    return strings ? strings + " strings" : "no tab";
  };
  const says = (name, kind) => kind === "drums" && /drum|perc/i.test(name);
  const speaker = () => {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    const shape = (d, cls) => {
      const path = svg.appendChild(document.createElementNS(SVG, "path"));
      path.setAttribute("d", d);
      if (cls) path.setAttribute("class", cls);
    };
    shape("M4 9h4l5-4v14l-5-4H4z", "cone");
    shape("M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12", "waves");
    shape("M16 9l6 6M22 9l-6 6", "cross");
    return svg;
  };
  const buttons = [];  // each track's chip
  const rows = [];  // each track's row in the sheet, index for index with buttons
  const opener = $("tracks-open");  // the bar's Tracks, which opens the sheet
  const silenced = score.tracks.map(() => false);  // each track's mute, as this page set it
  const markMuted = () => buttons.forEach(({ item, button }, index) => {
    const muted = silenced[index];
    item.classList.toggle("muted", muted);
    button.setAttribute("aria-pressed", String(muted));
    if (rows[index]) {
      rows[index].li.classList.toggle("muted", muted);
      rows[index].mute.setAttribute("aria-pressed", String(muted));
    }
  });
  const mark = () => {
    root.dataset.track = shown.join(",");
    buttons.forEach(({ show }, index) => show.setAttribute("aria-pressed", String(shown.includes(index))));
    rows.forEach(({ tick }, index) => { tick.checked = shown.includes(index); });
    markMuted();
    reveal();
  };
  // On a wide screen the chips are one row in the bar, scrolling sideways: the first track shown is brought into the
  // row's view by its own scroll alone (never scrollIntoView, which may move the page).
  const reveal = () => {
    if (!wide.matches || bar.hidden || !buttons[shown[0]]) return;
    const room = bar.getBoundingClientRect();
    const chip = buttons[shown[0]].item.getBoundingClientRect();
    if (chip.left < room.left) bar.scrollLeft += chip.left - room.left;
    else if (chip.right > room.right) bar.scrollLeft += Math.min(chip.right - room.right, chip.left - room.left);
  };
  const showTracks = (indexes) => {
    shown = indexes;
    mark();
    say("Drawing the tab");
    look(api.settings);
    api.updateSettings();
    ask();
    markLoop();  // the selection let go of the old first track's beats, which the drawing won't hold
    api.renderTracks(shown.map((index) => score.tracks[index]));
  };
  const mute = (index, muted) => {
    const track = score.tracks[index];
    silenced[index] = muted;
    track.playbackInfo.isMute = muted;
    api.changeTrackMute([track], muted);
    markMuted();
  };
  score.tracks.forEach((track, index) => {
    const name = trackName(track, index);
    const item = bar.appendChild(document.createElement("div"));
    item.className = "track";
    const button = item.appendChild(document.createElement("button"));
    button.type = "button";
    button.className = "mute";
    button.setAttribute("aria-label", "Mute " + name);
    button.setAttribute("aria-pressed", "false");
    button.title = "Mute " + name;
    button.appendChild(speaker());
    const show = item.appendChild(document.createElement("button"));
    show.type = "button";
    show.className = "show";
    const label = show.appendChild(document.createElement("span"));
    label.className = "name";
    label.textContent = name;
    const kind = trackKind(track);
    if (says(name, kind)) {
      show.setAttribute("aria-label", name);
    } else {
      const small = show.appendChild(document.createElement("span"));
      small.className = "kind";
      small.textContent = kind;
      show.setAttribute("aria-label", name + ", " + kind);
    }
    buttons.push({ item, button, show, label, name });
    button.addEventListener("click", () => mute(index, button.getAttribute("aria-pressed") !== "true"));
    const toggle = () => {
      const next = shown.includes(index) ? shown.filter((i) => i !== index) : shown.concat(index).sort((a, b) => a - b);
      if (next.length && next.join() !== shown.join()) showTracks(next);
    };
    let held = false;  // the long press that ends in this tap has done its work
    let press = null;  // a finger down: where, and its timer
    const lift = () => {
      if (press) clearTimeout(press.timer);
      press = null;
    };
    const hold = () => {
      lift();
      held = true;
      toggle();
    };
    show.addEventListener("pointerdown", (e) => {
      held = false;
      lift();
      if (e.pointerType !== "touch" || !e.isPrimary) return;
      press = { x: e.clientX, y: e.clientY, timer: setTimeout(hold, HOLD) };
    });
    show.addEventListener("pointermove", (e) => {
      if (press && Math.hypot(e.clientX - press.x, e.clientY - press.y) > 10) lift();
    });
    show.addEventListener("pointerup", lift);
    show.addEventListener("pointercancel", lift);
    show.addEventListener("keydown", () => { held = false; });  // a key's click is no long press's end
    // A long press is a context menu's too, where the browser has one (Chrome on Android), sometimes before HOLD.
    show.addEventListener("contextmenu", (e) => {
      if (!press && !held) return;
      e.preventDefault();
      if (press) hold();
    });
    show.addEventListener("click", (e) => {
      if (held) {
        held = false;
      } else if (e.shiftKey || e.ctrlKey || e.metaKey) {
        toggle();
      } else if (shown.length !== 1 || shown[0] !== index) {
        showTracks([index]);
      }
    });
  });
  bar.hidden = score.tracks.length < 2;
  opener.hidden = bar.hidden;

  let sheet = null;
  let pending = null;  // the tracks ticked while the sheet is open, in the score's order; none while it is shut
  // The sheet holds a history entry while it is open (no address: the page's sandbox has an opaque origin), so that
  // Android's Back closes it and leaves the page. Closing any other way takes the entry away with history.back(),
  // whose popstate is `skip`ped, not read as a Back; a sheet asked for before it comes waits for it (`again`), so
  // that the traversal never takes the new entry.
  let entry = false;
  let skip = 0;
  let again = false;
  const rowTitles = () => rows.forEach(({ label, name, text }) => {
    if (text.scrollWidth > text.clientWidth) label.title = name;
    else label.removeAttribute("title");
  });
  const closeSheet = () => {
    if (!pending) return;  // Done and the dialog's own close (Escape) both end here, once
    const ticked = pending;
    pending = null;
    if (sheet.open) sheet.close();
    if (entry) {
      entry = false;
      skip += 1;
      history.back();
    }
    opener.setAttribute("aria-expanded", "false");
    if (ticked.join() !== shown.join()) showTracks(ticked);
    // Tracks is hidden once the screen is wide: the focus goes to the chip of the first track shown instead.
    (wide.matches ? buttons[shown[0]].show : opener).focus();
  };
  const openSheet = () => {
    if (wide.matches) return;  // a wide screen has the chips
    if (pending && !sheet.open) closeSheet();  // Escape shut it, and its close event hasn't come yet
    if (pending) return;
    if (skip) {
      again = true;
      return;
    }
    pending = shown.slice();
    rows.forEach(({ tick }, index) => { tick.checked = pending.includes(index); });
    lockLast();
    history.pushState({ tracksSheet: true }, "");
    entry = true;
    sheet.showModal();
    opener.setAttribute("aria-expanded", "true");
    rowTitles();
  };
  // The only tick left is shut: a track stays shown.
  // Its row's speaker takes the keyboard then, which a box shut would lose to the page.
  const lockLast = () => rows.forEach(({ tick, mute: speaker }, index) => {
    const shut = pending.length === 1 && pending[0] === index;
    if (shut && document.activeElement === tick) speaker.focus();
    tick.disabled = shut;
  });
  if (!bar.hidden) {
    sheet = document.body.appendChild(document.createElement("dialog"));
    sheet.id = "tracks-sheet";
    sheet.className = "tracks-sheet";
    sheet.setAttribute("aria-labelledby", "tracks-title");
    sheet.appendChild(document.createElement("div")).className = "grip";
    const head = sheet.appendChild(document.createElement("div"));
    head.className = "tracks-head";
    const title = head.appendChild(document.createElement("h2"));
    title.id = "tracks-title";
    title.textContent = "Tracks";
    const done = head.appendChild(document.createElement("button"));
    done.type = "button";
    done.id = "tracks-done";
    done.className = "btn";
    done.textContent = "Done";
    const list = sheet.appendChild(document.createElement("ul"));
    list.className = "tracks-list";
    score.tracks.forEach((track, index) => {
      const name = trackName(track, index);
      const li = list.appendChild(document.createElement("li"));
      li.className = "row";
      const label = li.appendChild(document.createElement("label"));
      const tick = label.appendChild(document.createElement("input"));
      tick.type = "checkbox";
      const text = label.appendChild(document.createElement("span"));
      text.className = "name";
      text.textContent = name;
      const kind = trackKind(track);
      if (!says(name, kind)) {
        const small = label.appendChild(document.createElement("span"));
        small.className = "kind";
        small.textContent = kind;
      }
      const silence = li.appendChild(document.createElement("button"));
      silence.type = "button";
      silence.className = "mute";
      silence.setAttribute("aria-label", "Mute " + name);
      silence.setAttribute("aria-pressed", "false");
      silence.title = "Mute " + name;
      silence.appendChild(speaker());
      rows.push({ li, label, tick, text, name, mute: silence });
      silence.addEventListener("click", () => mute(index, silence.getAttribute("aria-pressed") !== "true"));
      tick.addEventListener("change", () => {
        pending = tick.checked ? pending.concat(index).sort((a, b) => a - b) : pending.filter((i) => i !== index);
        lockLast();
      });
    });
    opener.addEventListener("click", openSheet);
    done.addEventListener("click", closeSheet);
    // Escape closes a modal dialog by itself; a close event that comes late, once it is open again, is not this one's.
    sheet.addEventListener("close", () => { if (!sheet.open) closeSheet(); });
    // The backdrop is the dialog's own target, as is its box where no child is: only a tap outside its box closes.
    sheet.addEventListener("click", (e) => {
      const box = sheet.getBoundingClientRect();
      const inside = e.clientX >= box.left && e.clientX <= box.right && e.clientY >= box.top && e.clientY <= box.bottom;
      if (e.target === sheet && !inside) closeSheet();
    });
    window.addEventListener("popstate", () => {
      if (skip) {
        skip -= 1;
        if (!skip && again) {
          again = false;
          openSheet();
        }
      } else if (pending) {
        entry = false;  // Back took it
        closeSheet();
      }
    });
    // A screen that widens to 1200 px has the chips, no sheet: it closes, its ticks drawn.
    wide.addEventListener("change", () => { if (wide.matches) closeSheet(); });
  }
  mark();
  const titles = () => buttons.forEach(({ show, label, name }) => {
    if (label.scrollWidth > label.clientWidth) show.title = name;
    else show.removeAttribute("title");
  });
  titles();

  api.renderFinished.on(() => {
    drawn += 1;
    root.dataset.rendered = String(drawn);
    say(ready ? "" : "Loading the sound");
  });
  api.playerReady.on(() => {
    ready = true;
    play.disabled = false;
    stop.disabled = false;
    if (root.dataset.player === "loading") root.dataset.player = "ready";
    if (drawn) say("");
  });
  api.playerStateChanged.on((e) => {
    const playing = e.state === lib.synth.PlayerState.Playing;
    if (ready && (playing || root.dataset.player !== "ready")) root.dataset.player = playing ? "playing" : "paused";
    // Play's word and its tooltip say what a press does, the viewer's ▶ or ❚❚ its picture.
    play.classList.toggle("playing", playing);
    play.querySelector(".gp-w").textContent = playing ? "Pause" : "Play";
    play.title = playing ? "Pause" : "Play";
  });
  play.addEventListener("click", () => api.playPause());
  // Playing, the page stays where it is while the bar played is in view, between the window's top and the bar at the
  // foot; once it leaves that room, the page moves to bring it back, 12 px under the window's top. alphaTab's own
  // scrolling is off: its Continuous mode moves at the first beat, and counts the window under the bar as in view.
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const follow = (beat) => {
    if (root.dataset.player !== "playing" || !beat) return;
    const lookup = api.renderer.boundsLookup;
    const found = lookup && lookup.findBeat(beat);
    const surface = document.querySelector("#score .at-surface");
    if (!found || !surface) return;
    const b = found.barBounds.masterBarBounds.visualBounds;  // in the surface's pixels
    const top = surface.getBoundingClientRect().top + b.y;
    const room = $("gp-foot").getBoundingClientRect().top;
    if (top < 0 || top + b.h > room) {
      window.scrollTo({ top: window.scrollY + top - 12, behavior: reduced.matches ? "auto" : "smooth" });
    }
  };
  api.playedBeatChanged.on(follow);
  stop.addEventListener("click", () => {  // Back to the start, in Settings' File
    more.open = false;
    api.stop();
  });
  // The page takes no key: Space is the browser's (and Vimium's), and a focused button's own press, Play's among them.

  // Tempo: beside the slider, its word and what it comes to, "96 bpm · 100%" (for a screen reader "96 bpm, 100%"):
  // the tempo in force at the cursor's tick, times the slider's %, rounded. That tempo is alphaTab's tick lookup's
  // (tickCache, once the MIDI is made): the bar whose ticks hold the cursor (the last one past the end), and of its
  // tempo changes the last one at or before the cursor; before it is made, the file's first tempo (score.tempo).
  // playerPositionChanged moves the cursor while it plays and at a seek (a click on the score, Back to the start).
  // A text tab whose tempo neither it nor its song's sheet states (textab.js's tempo null: the converter's own 90)
  // says the % alone; one played at its song's tempo (#gp's data-tempo) says that bpm, the tempo it plays at.
  const tempo = $("tempo");
  const withBpm = !read || read.tempo !== null;
  let tick = 0;
  let saidTempo = "";
  const percentOf = () => Math.min(125, Math.max(50, Number(tempo.value) || 100));
  const tempoAt = (at) => {
    const bars = api.tickCache && api.tickCache.masterBars;
    if (!bars || !bars.length) return score.tempo;
    const bar = bars.find((b) => b.start <= at && at < b.end) || bars[bars.length - 1];
    let now = bar.tempoChanges[0].tempo;
    for (const change of bar.tempoChanges) if (change.tick <= at) now = change.tempo;
    return now;
  };
  const sayTempo = () => {
    const percent = percentOf();
    const bpm = withBpm ? Math.round(tempoAt(tick) * percent / 100) + " bpm" : "";
    const text = bpm + "|" + percent;
    if (text === saidTempo) return;
    saidTempo = text;
    $("tempo-bpm").textContent = bpm;
    $("tempo-pct").textContent = (bpm ? " · " : "") + percent + "%";
    $("tempo-val").textContent = percent + "%";
    $("tempo-open").title = "Tempo: " + percent + "%";
    tempo.setAttribute("aria-valuetext", (bpm ? bpm + ", " : "") + percent + "%");
  };
  tempo.addEventListener("input", () => {
    sayTempo();
    api.playbackSpeed = percentOf() / 100;
  });
  api.playerPositionChanged.on((e) => {
    tick = e.currentTick;
    sayTempo();
  });
  sayTempo();
  api.playbackSpeed = percentOf() / 100;  // a slider the browser restored on a reload (Firefox does) is the speed

  // Practice. Count-in (a bar of clicks before playing starts) and Metronome (a click on each beat while it plays):
  // two switches in Tempo's panel (#count-in, #metronome, aria-pressed), beside the slider from 1200 px; on, alphaTab's
  // countInVolume or metronomeVolume is CLICK, off 0. Each is kept in the address (keep: countin=1, metronome=1).
  const CLICK = 1;
  const clicks = document.createElement("span");
  clicks.className = "gp-clicks";
  clicks.setAttribute("role", "group");
  clicks.setAttribute("aria-label", "Clicks");
  const switchOf = (id, words, get, set) => {
    const button = clicks.appendChild(document.createElement("button"));
    button.type = "button";
    button.id = id;
    button.className = "gp-switch";
    button.textContent = words;
    const show = () => button.setAttribute("aria-pressed", String(get()));
    button.addEventListener("click", () => {
      set(!get());
      show();
      keep();
    });
    show();
  };
  const volumes = () => {
    api.countInVolume = countIn ? CLICK : 0;
    api.metronomeVolume = metronome ? CLICK : 0;
  };
  switchOf("count-in", "Count-in", () => countIn, (on) => { countIn = on; volumes(); });
  switchOf("metronome", "Metronome", () => metronome, (on) => { metronome = on; volumes(); });
  $("tempo-panel").appendChild(clicks);
  volumes();

  // Loop, a tool of the bar before View (#gp-loop, a popover as View's): Off, Song (the whole song again and again:
  // alphaTab's isLooping) or Bars (#loop-from to #loop-to: alphaTab's playbackRange, from the first time the first bar
  // is played to the end of the last's first time after it, and isLooping), the bars drawn as alphaTab's selection on
  // the score. From here (#loop-here) makes Bars of the bar the cursor is in and the three after it: on a phone, a tap
  // on the score and From here pick bars whose tiny numbers are hard to read. With a mouse, a drag across the score is
  // alphaTab's own selection: it becomes the loop, whole bars from
  // the one it starts in to the one it ends in. A plain click on the score seeks, which alphaTab takes as clearing its
  // range: while bars loop the loop stays (put back, the cursor where the click put it when that is inside it). Its
  // tool is tinted while a loop is on, its title saying which. The choices wait for the player (the bars' ticks are
  // its tick lookup's); nothing of it is kept in the address.
  const loopMenu = document.createElement("details");
  loopMenu.className = "gp-pop gp-loop";
  loopMenu.id = "gp-loop";
  const loopSummary = loopMenu.appendChild(document.createElement("summary"));
  loopSummary.className = "gp-tool";
  const loopGlyph = loopSummary.appendChild(document.createElementNS(SVG, "svg"));
  loopGlyph.setAttribute("viewBox", "0 0 16 16");
  loopGlyph.setAttribute("aria-hidden", "true");
  loopGlyph.appendChild(document.createElementNS(SVG, "path")).setAttribute("d",
    "M11.5 2.2 14 4.5l-2.5 2.3V5.3H5a2 2 0 0 0-2 2v.9H1.5v-.9A3.5 3.5 0 0 1 5 3.8h6.5zM4.5 13.8 2 11.5l2.5-2.3v1.5H11" +
    "a2 2 0 0 0 2-2v-.9h1.5v.9a3.5 3.5 0 0 1-3.5 3.5H4.5z");
  const loopWord = loopSummary.appendChild(document.createElement("span"));
  loopWord.className = "gp-w";
  loopWord.textContent = "Loop";
  const loopBox = loopMenu.appendChild(document.createElement("div"));
  loopBox.className = "gp-menu gp-loop-menu";
  const loopHead = loopBox.appendChild(document.createElement("div"));
  loopHead.className = "gp-menu-head";
  loopHead.id = "loop-head";
  loopHead.textContent = "Loop";
  const modes = loopBox.appendChild(document.createElement("span"));
  modes.className = "gp-seg";
  modes.id = "loop-mode";
  modes.setAttribute("role", "group");
  modes.setAttribute("aria-labelledby", "loop-head");
  const modeButtons = [["off", "Off"], ["song", "Song"], ["bars", "Bars"]].map(([name, words]) => {
    const button = modes.appendChild(document.createElement("button"));
    button.type = "button";
    button.id = "loop-" + name;
    button.textContent = words;
    button.disabled = true;
    return [name, button];
  });
  const barsLine = loopBox.appendChild(document.createElement("div"));
  barsLine.className = "gp-loop-bars";
  barsLine.setAttribute("role", "group");
  barsLine.setAttribute("aria-label", "Bars");
  const barCount = score.masterBars.length;
  const number = (id, words, value) => {
    const label = barsLine.appendChild(document.createElement("label"));
    label.appendChild(document.createElement("span")).textContent = words;
    const input = label.appendChild(document.createElement("input"));
    input.type = "number";
    input.id = id;
    input.min = "1";
    input.max = String(barCount);
    input.step = "1";
    input.inputMode = "numeric";
    input.value = String(value);
    input.disabled = true;
    return input;
  };
  const fromInput = number("loop-from", "From bar", 1);
  const toInput = number("loop-to", "to", Math.min(barCount, 4));
  // From here: the bar the cursor is in (a tap or a click on the score puts it there, as playing does) and the
  // HERE_BARS - 1 after it, at most to the end, as Bars; To stays the box to change.
  const here = loopBox.appendChild(document.createElement("button"));
  here.type = "button";
  here.id = "loop-here";
  here.className = "gp-switch gp-loop-here";
  here.textContent = "From here";
  here.disabled = true;
  const hint = loopBox.appendChild(document.createElement("p"));
  hint.className = "gp-loop-hint";
  hint.textContent = "Or drag across bars on the score";
  viewMenu.before(loopMenu);
  menus.push(loopMenu);
  popover(loopMenu);

  let loopMode = "off";
  let loopFrom = 1;
  let loopTo = Math.min(barCount, 4);
  let loopAt = null;  // the start of the play of bar loopFrom looped (rangeOf's `at`), null for its first
  const lookups = () => (api.tickCache && api.tickCache.masterBars) || [];
  const barAt = (at) => {
    const all = lookups();
    const found = all.find((b) => b.start <= at && at < b.end) || all[all.length - 1];
    return found ? found.masterBar.index + 1 : 1;
  };
  // The bars' ticks, as alphaTab plays them (its tick lookup holds a bar once each time it is played, repeats and jumps
  // followed): the play of bar `from` that tick `at` is in (From here's, the cursor's; a drag's) or else its first,
  // to the end of the first play of bar `to` after it, as alphaTab's own selection ends (50 ticks short, so the next
  // beat isn't begun). What can't be made as asked is made true to what plays, and the numbers say it: a From never
  // played is the nearest bar that is (the later one of two as near), and a To never played after it the last bar
  // between them that is. Nothing played at all, none (null): Loop goes back to Off.
  const rangeOf = (from, to, at) => {
    const all = lookups();
    if (!all.length) return null;
    const playOf = (bar) => all.find((b) => b.masterBar.index === bar - 1 && b.start <= at && at < b.end)
      || all.find((b) => b.masterBar.index === bar - 1);
    let first = playOf(from);
    if (!first) {
      const near = all.reduce((best, b) => {
        const gap = Math.abs(b.masterBar.index + 1 - from);
        const was = Math.abs(best.masterBar.index + 1 - from);
        return gap < was || (gap === was && b.masterBar.index > best.masterBar.index) ? b : best;
      });
      from = near.masterBar.index + 1;
      to = Math.max(to, from);
      first = playOf(from);
    }
    const after = all.filter((b) => b.start >= first.start);
    let last = after.find((b) => b.masterBar.index === to - 1);
    if (!last) {
      last = first;
      for (const b of after) {
        const bar = b.masterBar.index + 1;
        if (bar <= to && bar > last.masterBar.index + 1) last = b;
      }
      to = last.masterBar.index + 1;
    }
    const range = lib.synth && lib.synth.PlaybackRange ? new lib.synth.PlaybackRange() : {};
    range.startTick = first.start;
    range.endTick = last.end - 50;
    return { range, from, to, at: first.start };
  };
  // alphaTab finds each end's place in its last drawing at every drawing, and throws for a beat it didn't draw (another
  // track's, once the tracks shown change): the selection is made only of beats that drawing holds, and of one beat
  // (no place looked up) until then; each drawing over marks it again (postRenderFinished), with places of its own.
  const beatsOf = (index) => {
    const staff = score.tracks[shown[0]].staves[0];
    const voice = staff && staff.bars[index] ? staff.bars[index].voices[0] : null;
    return voice && voice.beats.length ? voice.beats : null;
  };
  const anyBeat = () => {
    for (const bar of score.tracks[shown[0]].staves[0].bars) {
      if (bar.voices[0] && bar.voices[0].beats.length) return bar.voices[0].beats[0];
    }
    return null;
  };
  const drawnBeat = (beat) => {
    const lookup = api.renderer.boundsLookup;
    return !!(lookup && lookup.isFinished && lookup.findBeat(beat));
  };
  const markBars = () => {
    const first = beatsOf(loopFrom - 1);
    const last = beatsOf(loopTo - 1);
    const end = last && last[last.length - 1];
    if (loopMode === "bars" && first && end && drawnBeat(first[0]) && drawnBeat(end)) {
      api.highlightPlaybackRange(first[0], end);
    } else {
      const one = first ? first[0] : anyBeat();
      if (one) api.highlightPlaybackRange(one, one);
    }
  };
  markLoop = markBars;
  api.postRenderFinished.on(markBars);
  const sayLoop = () => {
    for (const [name, button] of modeButtons) button.setAttribute("aria-pressed", String(name === loopMode));
    fromInput.value = String(loopFrom);
    toInput.value = String(loopTo);
    loopMenu.classList.toggle("on", loopMode !== "off");
    loopSummary.title = loopMode === "off" ? "Loop: off" : loopMode === "song" ? "Loop: the whole song"
      : loopFrom === loopTo ? "Loop: bar " + loopFrom : "Loop: bars " + loopFrom + " to " + loopTo;
  };
  const loop = (mode) => {
    const made = mode === "bars" ? rangeOf(loopFrom, loopTo, loopAt) : null;
    loopMode = mode === "bars" && !made ? "off" : mode;
    if (made) {
      loopFrom = made.from;
      loopTo = made.to;
      loopAt = made.at;
      api.playbackRange = made.range;
    } else if (api.playbackRange) {
      api.playbackRange = null;
    }
    api.isLooping = loopMode !== "off";
    markBars();
    sayLoop();
  };
  const clampBar = (value, low) => Math.min(barCount, Math.max(low, Math.round(Number(value)) || low));
  const loopBars = (from, to, at = null) => {
    loopFrom = clampBar(from, 1);
    loopTo = clampBar(to, loopFrom);
    loopAt = at;
    loop("bars");
  };
  for (const [name, button] of modeButtons) button.addEventListener("click", () => loop(name));
  fromInput.addEventListener("change", () => loopBars(fromInput.value, Math.max(Number(toInput.value) || 1,
    clampBar(fromInput.value, 1))));
  toInput.addEventListener("change", () => {  // To alone changed: the same play of From
    const from = clampBar(fromInput.value, 1);
    loopBars(from, toInput.value, from === loopFrom ? loopAt : null);
  });
  const HERE_BARS = 4;
  here.addEventListener("click", () => {
    const at = api.tickPosition;
    const from = barAt(at);
    loopBars(from, from + HERE_BARS - 1, at);
  });
  // A drag's range taken as the loop: its bars, whole, from the play it began in.
  const takeDrag = (range) => loopBars(barAt(range.startTick), barAt(Math.max(range.startTick, range.endTick - 1)),
    range.startTick);
  api.beatMouseUp.on(() => {
    if (!ready) return;
    const range = api.playbackRange;
    if (range) {  // a drag
      takeDrag(range);
    } else if (loopMode === "bars") {  // a click, a seek: the loop stays
      const at = api.tickPosition;
      loop("bars");
      const kept = api.playbackRange;
      if (kept && at >= kept.startTick && at < kept.endTick) api.tickPosition = at;
    }
  });
  api.playerReady.on(() => {
    for (const [, button] of modeButtons) button.disabled = false;
    fromInput.disabled = false;
    here.disabled = false;
    toInput.disabled = false;
    // A drag across the score before the player was ready left alphaTab its range, which the loop takes as it takes
    // a drag after, so nothing plays that Loop doesn't say.
    if (api.playbackRange) takeDrag(api.playbackRange);
  });
  sayLoop();
  for (const view of views) {
    view.addEventListener("change", () => {
      viewMenu.open = false;
      say("Drawing the tab");
      redraw();
    });
  }
  dark.addEventListener("change", redraw);
  narrow.addEventListener("change", () => { titles(); redraw(); });
  wide.addEventListener("change", () => { titles(); reveal(); });  // the chips shown or hidden: a name cut short or not

  api.loadSoundFont(bytesOf(at.soundFont), false);
  ask();
  api.renderScore(score, shown);
})();
