// The Requests tab, on the page caracole serve serves (the file on disk has none): every request the server
// remembers, as /requests.json gives them (web/feed.py), under a first line that counts the library's wanted songs and
// those that need review (the list's foot's two links, library.js's statusLinks). In the song card's style (tiles.css):
// a heading and a box of rows for each group. Under Needs you, what failed and still offers a next step; under Now, the
// request that runs and those queued, each with Cancel; then what ended, newest first under Today and Earlier. A row
// is a mark of what the request is about (``MARKS``), its artist over its title (the data's ``song``; its name whole
// when it has none, never split), its outcome as a coloured word over when it ended, and a chevron: a tap opens it, to
// its reason, its next steps (a link, or a form), its steps (library.js's list of them, as a song's open card draws it)
// and its Output: what it ran, and what each command printed, which the tab asks for once it is opened (?open=N), with
// Export, its file for debugging, beside it. The
// first that needs you shows open, and one that runs; nothing but you shuts a row again (``folds``).
// #tab=requests&job=N opens that request and its Output and brings it into view (a request line's Details, the server
// sending a form back here). The last row is Export for debugging.
// Shown, the tab asks again every 1.5 s while a request waits or runs, every 10 s otherwise, and not at all once
// another tab shows; each answer draws again only the requests that changed, each where it was, its Output open or
// shut as you left it. Cancel, Try again and Get it from there post with fetch(), the page staying where it is: the
// song's line follows the request they queue (library.js's ``track``); a failed removal's Try again asks what goes
// on the server's own page. A song offered a transcription of its lyrics (library.js's word: the data's
// ``server.transcribe``, read again once a song's job is over) has Transcribe the lyrics on its newest request that
// ended Ready, as its card has it, posted the same way and then gone from both; a request seen over tells library.js,
// which reads the offer again when it may have changed, and the tab is drawn again when it did. Every text is put in
// with textContent.
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const panel = byId("requests");
  const tab = byId("tab-requests");
  const tabs = window.caracoleTabs || null;
  let data;
  try {
    data = JSON.parse(byId("songs").textContent);
  } catch (err) {
    return;
  }
  const server = data.server && typeof data.server === "object" ? data.server : null;
  if (!panel || !tab || !tabs || !server) return;
  const lib = window.caracoleLibrary || null;  // library.js: a request followed on its song's line
  const listOf = (value) => (Array.isArray(value) ? value : []);
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const rows = typeof caracoleRows === "function" ? caracoleRows({}) : null;  // rows.js: the page's glyphs
  const glyph = (name) => (rows ? rows.glyph(name) : el("span"));
  // What a request is about (the data's ``about``), as a glyph; one that waits has a clock.
  const MARKS = { song: "download", sheet: "sheet", lyrics: "lyrics", search: "search", songbook: "book", sync: "computer",
    remove: "trash", pages: "refresh", download: "download", file: "sheet" };
  const mark = (name) => {
    const tile = el("span", "tile-ico");
    tile.appendChild(glyph(name));
    return tile;
  };
  const hidden = (name, value) => {
    const field = el("input");
    field.setAttribute("type", "hidden");
    field.setAttribute("name", name);
    field.setAttribute("value", String(value));
    return field;
  };
  // A timer of the page's, in ms: its own, unless the tests that drive it on real time set it (WebControls.timers).
  const paced = (name, ms) => {
    const set = server.timers && typeof server.timers === "object" ? Number(server.timers[name]) : NaN;
    return set > 0 && set < Infinity ? set : ms;
  };
  const POLL = paced("poll", 1500);  // while a request waits or runs
  const IDLE = paced("idle", 10000);  // while none does: one from another device shows within seconds
  const UNREACHABLE = "No answer from caracole serve. Trying again.";
  // The forms the server answers with data, so the page stays where it is; any other (a failed removal's Try again,
  // POST /remove) posts as a form, and the server asks what goes on a page of its own.
  const SENT = ["/jobs/cancel", "/jobs/again", "/lookup", "/youtube"];
  // Lyrics transcribed from a song's audio (web/transcribe_routes.py): where this caracole transcribes, the song a
  // request names (``display``, as the song's card names it) when it is offered one now: library.js's word, which it
  // reads again; without library.js, the songs offered when the page was made.
  const TRANSCRIBE = server.transcribe && typeof server.transcribe === "object" && server.transcribe.ok === true
    ? server.transcribe : null;
  const offered = new Map();  // without library.js: a song's "Artist - Title" -> its card, for each song offered one
  if (TRANSCRIBE && !(lib && typeof lib.offeredSong === "function")) {
    const ids = new Set(listOf(TRANSCRIBE.songs).map(Number));
    for (const s of listOf(data.songs)) {
      if (s && typeof s === "object" && ids.has(Number(s.id))) offered.set(String(s.display || ""), s);
    }
  }
  const transcribed = new Set();  // without library.js: the songs asked for from this tab
  let going = new Set();  // the requests that waited or ran in the last answer, which tell library.js once over

  // A file for debugging (web/journal_export_routes.py, debug_export.py): the whole Journal's, or a request's, made
  // with the form token, then its link followed, once: the browser saves it, the phone hands it to its share sheet.
  // With the Journal's, what a file holds (a request's says it as its title); under each, what went wrong. The Journal's is a row of its own, its last; a request's
  // a button beside its Output.
  const HOLDS = "Your songs' names, the sites' addresses asked and this device's records of them. No password or token.";
  // What went wrong with each one's last Export, by request id ("journal": the Journal's), kept apart from its row,
  // which is drawn again as what it says changes, and the line now drawn for each.
  const exportSaid = new Map();
  const exportLine = new Map();
  const sayExport = (key, words) => {
    if (words) exportSaid.set(key, words);
    else exportSaid.delete(key);
    const line = exportLine.get(key);
    if (line) line.textContent = words;
  };
  // Makes ``go`` the button of one (``key``: its request's id, or "journal"): gives the line that says what went wrong.
  const exporting = (go, doc, key) => {
    go.type = "button";
    go.dataset.focus = "export";
    const said = el("p", "req-error req-export-said");
    said.setAttribute("role", "status");
    said.textContent = exportSaid.get(key) || "";
    exportLine.set(key, said);
    go.addEventListener("click", () => {
      go.disabled = true;
      sayExport(key, "");
      fetch("journal/export", {
        method: "POST", body: JSON.stringify(doc),
        headers: { "Content-Type": "application/json", Accept: "application/json",
          "X-Caracole-Form-Token": String(server.csrf || "") },
      }).then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
        .then((answer) => {
          go.disabled = false;
          const made = answer.body && typeof answer.body === "object" ? answer.body : null;
          if (!answer.ok || !made || typeof made.export !== "string") {
            sayExport(key, (made && made.error) || "caracole serve answered " + answer.status + ". Reload the page.");
            return;
          }
          const link = el("a", null, String(made.name || "caracole.json"));
          link.href = "api/journal/export?export=" + encodeURIComponent(made.export);
          link.download = String(made.name || "caracole.json");
          link.click();
        }, () => {
          go.disabled = false;
          sayExport(key, "No answer from caracole serve. Is it running?");
        });
    });
    return said;
  };
  const exportRow = () => {
    const box = el("div", "card-rows reqs-export");
    const go = el("button", "card-row");
    const words = el("span", "tile-words");
    words.append(el("span", "row-name", "Export for debugging"), el("span", "req-holds", HOLDS));
    const chevron = el("span", "req-chevron aside");
    chevron.appendChild(glyph("chevron"));
    go.append(mark("upload"), words, chevron);
    box.append(go, exporting(go, {}, "journal"));
    return box;
  };

  const status = el("p", "reqs-status");
  status.setAttribute("role", "status");
  const empty = el("p", "reqs-empty", "Nothing asked yet. Ask for a song from ");
  const toLibrary = el("a", null, "the library");
  toLibrary.href = "#tab=library";
  empty.append(toLibrary, ".");
  empty.hidden = true;
  const groupsBox = el("div", "req-groups");
  // The tab's first line: the library's wanted songs and those that need review, as links (library.js's
  // statusLinks), each opening the Library with that Status; none when both are zero. Drawn again at
  // each change of the counts ("caracole:counts").
  const counts = el("p", "reqs-counts");
  const drawCounts = () => {
    if (!lib || !lib.statusLinks) return;
    const links = lib.statusLinks();
    const words = links.map((a) => a.textContent).join(" · ");
    if (words !== counts.textContent) {  // unchanged: a focused link keeps it
      counts.replaceChildren(...links.flatMap((a, i) => (i ? [" · ", a] : [a])));
    }
    counts.hidden = !links.length;
  };
  counts.hidden = true;
  drawCounts();
  document.addEventListener("caracole:counts", drawCounts);
  panel.append(counts, status, empty, groupsBox, exportRow());

  const opened = new Set();  // the requests whose Output is open
  const folds = new Map();  // request id -> whether its row is open: by your tap, or as it was first shown open
  const items = new Map();  // request id -> { key, node, ago }: what it was drawn from, and its line
  const sections = new Map();  // a group's name -> { node, list }
  let fed = null;  // the last answer
  let timer = 0;
  let asking = false;
  // Asked for the showing the page is in (pageshow or visibilitychange, whichever came first): let go as the page is
  // hidden or left, so that a showing asks once.
  let askedShowing = false;
  let again = false;
  let want = null;  // the request job=N asked for: opened and brought into view once drawn

  const count = (n) => {
    const badge = tab.querySelector(".n");
    if (badge) badge.textContent = n ? String(n) : "";
  };
  const say = (text) => {
    if (status.textContent !== text) status.textContent = text;
  };
  // Puts ``nodes`` in ``parent`` in that order, moving only those out of place, so that a request drawn as it was
  // keeps its place and its focus; whatever else is there goes.
  const place = (parent, nodes) => {
    nodes.forEach((node, i) => {
      if (parent.children[i] !== node) parent.insertBefore(node, parent.children[i] || null);
    });
    while (parent.children.length > nodes.length) parent.lastElementChild.remove();
  };

  // A request's steps (outcome.py's): the list library.js draws under a song's open card, one line a step (its
  // ``stepList``, never a copy of it here); a finished request's skipped steps folded into one last line. Without
  // library.js, their names as plain words.
  const stepsOf = (chips, over) => {
    if (lib && typeof lib.stepList === "function") return lib.stepList(chips, over);
    return el("p", "req-reason", chips.map((c) => String(c.name)).join(", "));
  };

  const refuse = (item, text) => {
    if (!item) return;
    let line = item.querySelector(".req-error:not(.req-export-said)");
    if (!line) {
      line = el("p", "req-error");
      line.setAttribute("role", "alert");
      (folds.get(Number(item.id.replace(/^req-/, ""))) && item.querySelector(".req-next") || item).appendChild(line);
    }
    line.textContent = text;
  };
  // A next step posted as the page's script: the request it queues is followed on its song's line, and the tab asks
  // again at once; a refusal says why, under the request. ``done``: told once the server queued it.
  const post = (form, go, done) => {
    const item = form.closest("li.req");
    go.disabled = true;
    fetch(form.getAttribute("action"), {
      method: "POST", body: new URLSearchParams(new FormData(form)), headers: { Accept: "application/json" },
    }).then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
      .then((answer) => {
        go.disabled = false;
        const body = answer.body && typeof answer.body === "object" ? answer.body : null;
        if (!answer.ok || !body || body.error) {
          refuse(item, (body && body.error) || "caracole serve answered " + answer.status + ". Reload the page.");
          return;
        }
        const view = body.view && typeof body.view === "object" ? body.view
          : body.job && typeof body.job === "object" ? body.job : null;
        if (view && lib) lib.track(view);
        if (done) done();
        ask();
      }, () => {
        go.disabled = false;
        refuse(item, "No answer from caracole serve. Is it running?");
      });
  };
  // A next step: a link (an address of the server's, or a site's), or a one-button form posted with the form token.
  // ``lead``: the tab's one filled button, the first next step of the first request that needs you.
  const actionOf = (a, lead) => {
    if (!a || typeof a !== "object" || !a.label) return null;
    const cls = "btn act" + (lead ? " primary" : "");
    if (typeof a.href === "string") {
      const link = el("a", cls, a.label);
      link.href = /^(\/|https?:\/\/)/i.test(a.href) ? a.href : "#";
      if (a.aria) link.setAttribute("aria-label", String(a.aria));
      link.dataset.focus = "act:" + a.label;
      return link;
    }
    if (typeof a.post !== "string" || !/^\/[\w/-]*$/.test(a.post)) return null;
    const form = el("form", "req-form");
    form.setAttribute("method", "post");
    form.setAttribute("action", a.post);
    form.appendChild(hidden("csrf", String(server.csrf || "")));
    const fields = a.fields && typeof a.fields === "object" ? a.fields : {};
    for (const name of Object.keys(fields)) form.appendChild(hidden(name, fields[name]));
    const go = el("button", cls, a.label);
    if (a.post === "/jobs/again") go.prepend(glyph("refresh"));
    go.type = "submit";
    if (a.aria) go.setAttribute("aria-label", String(a.aria));
    go.dataset.focus = "act:" + a.label;
    form.appendChild(go);
    if (SENT.indexOf(a.post) >= 0) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        post(form, go);
      });
    }
    return form;
  };
  // The song a request names when it is offered a transcription now: as its card offers it (library.js's word: not
  // while a request of it waits or runs, nor once asked for, here or on its card, until it reads the offer again once
  // that request is over: a transcription that failed is offered again in both); without library.js, as the page was
  // made, and not once asked for from here. Else null.
  const offeredFor = (name) => {
    if (lib && typeof lib.offeredSong === "function") return lib.offeredSong(name);
    const s = offered.get(name) || null;
    return s && !transcribed.has(Number(s.id)) ? s : null;
  };
  // The requests that offer one, by id, each its song's card: a song's newest that ended Ready, while none of the song
  // waits or runs.
  const offersIn = (groups) => {
    const found = new Map();
    if (!TRANSCRIBE) return found;
    const all = [];
    for (const g of groups) for (const r of listOf(g.requests)) if (r && typeof r === "object") all.push(r);
    const running = new Set(all.filter((r) => r.state === "queued" || r.state === "running")
      .map((r) => String(r.display || "")));
    const seen = new Set();
    for (const r of all) {
      const name = String(r.display || "");
      const says = r.says && typeof r.says === "object" ? r.says : {};
      if (seen.has(name) || running.has(name) || says.tone !== "ready" || says.text !== "Ready") continue;
      seen.add(name);
      const s = offeredFor(name);
      if (s) found.set(Number(r.id), s);
    }
    return found;
  };
  // The requests over since the last answer, each told to library.js by its song's name, which reads the offer again
  // when the song may be offered one now, or no more.
  const overNow = (groups) => {
    const now = new Set();
    for (const g of groups) {
      for (const r of listOf(g.requests)) {
        if (!r || typeof r !== "object") continue;
        if (r.state === "queued" || r.state === "running") now.add(Number(r.id));
        else if (going.has(Number(r.id)) && lib && typeof lib.requestOver === "function") lib.requestOver(r.display);
      }
    }
    going = now;
  };
  // Transcribe the lyrics, the card's form (library.js's ``transcribeOffer``): the song by its id and its identity key,
  // and how long it takes here.
  const transcribeForm = (s) => {
    const form = el("form", "transcribe");
    form.setAttribute("method", "post");
    form.setAttribute("action", "/transcribe");
    form.appendChild(hidden("csrf", String(server.csrf || "")));
    form.appendChild(hidden("song", Number(s.id)));
    if (s.identity) form.appendChild(hidden("identity", String(s.identity)));
    const go = el("button", "btn small", "Transcribe the lyrics");
    go.type = "submit";
    go.setAttribute("aria-label", "Transcribe the lyrics of " + String(s.title) + " by " + String(s.artist) +
      " from its audio");
    go.title = "Whisper hears the words, and the auto sheet is made again with its chords over them.";
    go.dataset.focus = "act:Transcribe the lyrics";
    form.append(go, el("p", "hint", lib && typeof lib.transcribeHint === "function" ? lib.transcribeHint()
      : "From the audio, " + String(TRANSCRIBE.time || "") + "."));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      post(form, go, () => {
        transcribed.add(Number(s.id));
        if (lib && typeof lib.transcribing === "function") lib.transcribing(Number(s.id));
      });
    });
    return form;
  };
  // What a request ran: a lookup's stages, or its commands, each with how it went (a badge), why, and what it printed.
  const stepsList = (entries, cls) => {
    const list = el("ol", cls);
    for (const s of entries) {
      if (!s || typeof s !== "object") continue;
      const li = el("li", "req-step");
      const head = el("div", "req-step-head");
      const badge = s.badge && typeof s.badge === "object" ? s.badge : {};
      const mark = el("span", "badge " + String(badge.tone || "").replace(/[^a-z]/g, ""), badge.text || "");
      head.append(el("span", null, s.label || ""), mark);
      li.appendChild(head);
      if (s.note) li.appendChild(el("p", "req-note", s.note));
      if (s.detail) li.appendChild(el("p", "req-meta", s.detail));
      if (listOf(s.lines).length) li.appendChild(el("pre", null, listOf(s.lines).map(String).join("\n")));
      list.appendChild(li);
    }
    return list;
  };
  // The videos YouTube answered a sheet's search with, none of which fits (feed.py's ``videos``): each its title, a link
  // to it, its length, its channel, why it was refused, and Use this one. Their words are YouTube's: text alone.
  const videosOf = (videos) => {
    const box = el("div", "req-videos");
    box.appendChild(el("p", "req-meta", videos.said || ""));
    const list = el("ol", "req-steps");
    for (const v of listOf(videos.found)) {
      if (!v || typeof v !== "object" || !/^https:\/\/www\.youtube\.com\/watch\?v=[\w-]{11}$/.test(v.href)) continue;
      const li = el("li", "req-step");
      const head = el("div", "req-step-head");
      const link = el("a", null, v.title || v.href);
      link.href = v.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      head.append(link, el("span", "req-when", v.length || ""));
      const next = el("div", "req-next");
      next.appendChild(el("p", "req-reason", [v.channel, v.why].filter(Boolean).join(" · ")));
      const use = v.action && v.action.post ? actionOf(v.action, false) : null;
      link.dataset.focus = "video:" + v.href;
      if (use) {
        use.querySelector("button").dataset.focus = "use:" + v.href;
        next.appendChild(use);
      }
      li.append(head, next);
      list.appendChild(li);
    }
    if (list.children.length) box.appendChild(list);
    return box;
  };
  // Output: its button, and what it opens: the request's title and when it was asked for, its stages and its commands.
  // Opened, the tab asks for what each command printed, unless this answer has it.
  const outputOf = (id, given) => {
    const o = given && typeof given === "object" ? given : {};
    const box = el("div", "req-output");
    box.id = "req-output-" + id;
    box.appendChild(el("p", "req-meta", o.meta || ""));
    if (listOf(o.stages).length) box.appendChild(stepsList(listOf(o.stages), "req-steps stages"));
    box.appendChild(stepsList(listOf(o.steps), "req-steps"));
    const go = el("button", "btn act", "Output");
    go.type = "button";
    go.dataset.focus = "output";
    go.setAttribute("aria-controls", box.id);
    const show = (open) => {
      box.hidden = !open;
      go.setAttribute("aria-expanded", String(open));
      if (!open) {
        opened.delete(id);
      } else if (!opened.has(id) || o.opened !== true) {
        opened.add(id);
        if (o.opened !== true) ask();
      }
    };
    box.hidden = !opened.has(id);
    go.setAttribute("aria-expanded", String(opened.has(id)));
    go.addEventListener("click", () => show(box.hidden));
    return { go, box, show };
  };
  // Whether a request that runs says what it does in its step alone: its line is the words of the step that runs
  // ("Looking for lyrics under “Radiohead - Creep”" over that step, a command's own label), so the open row says them
  // once, in the step, whose mark and words a screen reader hears as running (the owner's ask of 2026-12-04, "Remove
  // the duplicated line"). Where the line says more (a lookup's "Fetching from LaCuerda" over "Sheet · LaCuerda",
  // what a long stage does) both stay; an ended request keeps its outcome's word; without library.js's list, the line.
  const saidByItsStep = (state, text, chips) => {
    if (state !== "running" || !(lib && typeof lib.stepList === "function")) return false;
    const at = chips.filter((c) => c.state === "running");
    if (at.length !== 1 || at[0].found) return false;
    const step = String(at[0].name) + (at[0].site ? " · " + String(at[0].site) : "");
    return text === step;
  };
  const makeItem = (r, offer, lead) => {
    const id = Number(r.id);
    const state = String(r.state || "");
    const active = state === "running" || state === "queued";
    const item = el("li", "req " + (active ? state : "over"));
    item.id = "req-" + id;
    item.dataset.state = state;
    item.tabIndex = -1;
    const says = r.says && typeof r.says === "object" ? r.says : {};
    const tone = String(says.tone || "");
    item.dataset.tone = tone;
    const chips = listOf(r.steps).filter((c) => c && typeof c === "object" && c.name);

    // The row: what it is about, its names, how it stands over when, its chevron; a queued one's Cancel at its end.
    const go = el("button", "card-row req-go");
    go.type = "button";
    go.dataset.focus = "row";
    const names = el("span", "tile-words");
    const song = r.song && typeof r.song === "object" ? r.song : null;
    if (song) {
      names.append(el("span", "req-by", song.artist || ""), document.createTextNode(" "),
        el("span", "row-name req-song", song.title || ""));
    } else {
      names.appendChild(el("span", "row-name req-song", r.display || ""));
    }
    const word = el("span", "req-says", says.text || "");
    word.dataset.tone = tone;
    if (saidByItsStep(state, String(says.text || ""), chips)) word.dataset.step = "";  // unsaid while its step shows
    const end = el("span", "req-end");
    (state === "running" ? names : end).append(document.createTextNode(" "), word);  // what one does can be a sentence
    let ago = null;
    if (typeof r.ago === "string") {
      ago = el("span", "req-when req-ago", r.ago);
      end.append(document.createTextNode(" "), ago);
    }
    const when = r.when && typeof r.when === "object" ? r.when : null;
    if (when) {
      const time = el("time", "req-when", when.text || "");
      if (when.stamp) time.setAttribute("datetime", String(when.stamp));
      end.append(document.createTextNode(" "), time);
    }
    go.append(mark(state === "queued" ? "clock" : MARKS[r.about] || "info"), names, end);
    const row = el("div", "req-row");
    row.appendChild(go);
    const actions = listOf(r.actions).map((a, i) => actionOf(a, lead && i === 0)).filter(Boolean);
    if (state === "queued") {
      row.append(...actions);
    } else {
      const chevron = el("span", "req-chevron");
      chevron.appendChild(glyph("chevron"));
      go.appendChild(chevron);
    }

    // What it opens to.
    const more = el("div", "req-more");
    more.id = "req-more-" + id;
    go.setAttribute("aria-controls", more.id);
    const output = outputOf(id, r.output);
    const next = el("div", "req-next");
    if (typeof r.reason === "string" && r.reason) next.appendChild(el("p", "req-reason", r.reason));
    const buttons = el("div", "req-buttons");
    const save = el("button", "btn act", "Export");
    save.setAttribute("aria-label", "Export this request");
    save.title = HOLDS;
    buttons.append(output.go, save, ...(state === "queued" ? [] : actions));
    next.append(buttons, exporting(save, { job: id }, id));
    if (chips.length) more.appendChild(stepsOf(chips, !active));
    more.appendChild(next);
    if (r.videos && typeof r.videos === "object") more.appendChild(videosOf(r.videos));
    if (offer) more.appendChild(transcribeForm(offer));
    more.appendChild(output.box);
    const unfold = (open) => {
      more.hidden = !open;
      item.classList.toggle("open", open);
      go.setAttribute("aria-expanded", String(open));
    };
    unfold(folds.get(id) === true);
    go.addEventListener("click", () => {
      folds.set(id, more.hidden);
      unfold(more.hidden);
    });
    item.append(row, more);
    return { node: item, ago, unfold, output: output.show };
  };
  // A request's element: the one drawn before while it says the same (how long ago it started is written in place)
  // and offers the same (``offer``: its song's card, when it offers a transcription; ``lead``: its button the filled
  // one), else drawn again.
  const itemFor = (r, offer, lead) => {
    const id = Number(r.id);
    const key = JSON.stringify(Object.assign({}, r, { ago: null, lead, offer: offer ? Number(offer.id) : null }));
    const had = items.get(id);
    if (had && had.key === key) {
      if (had.ago && typeof r.ago === "string" && had.ago.textContent !== r.ago) had.ago.textContent = r.ago;
      return had.node;
    }
    const made = makeItem(r, offer, lead);
    items.set(id, Object.assign({ key }, made));
    return made.node;
  };
  const sectionOf = (name) => {
    if (!sections.has(name)) {
      const slug = name.toLowerCase().replace(/[^a-z]+/g, "-");
      const node = el("section", "card-sect req-group " + slug);
      const head = el("h2", "card-label", name);
      head.id = "req-h-" + slug;
      node.setAttribute("aria-labelledby", head.id);
      const list = el("ol", "card-rows req-list");
      node.append(head, list);
      sections.set(name, { node, list });
    }
    return sections.get(name);
  };
  const reveal = (id) => {
    const at = items.get(id);
    if (!at) return;
    folds.set(id, true);
    at.unfold(true);
    at.output(true);
    at.node.scrollIntoView({ block: "start" });
    at.node.focus({ preventScroll: true });
    try {
      const params = new URLSearchParams(location.hash.slice(1));
      if (params.has("job")) {
        params.delete("job");
        history.replaceState(history.state, "", "#" + params.toString());
      }
    } catch (err) {
      // A malformed address, or a local file: nothing to drop.
    }
  };
  const draw = (given) => {
    fed = given;
    count(Number(given.active) || 0);
    // Where the focus is, by its request and what it is there (its Output, a next step), to find it again in the
    // request drawn again.
    const at = panel.contains(document.activeElement) ? document.activeElement.closest("li.req") : null;
    const focusId = at ? Number(at.id.replace(/^req-/, "")) : null;
    const focusWhat = at && document.activeElement.dataset ? document.activeElement.dataset.focus || "" : "";
    const groups = listOf(given.groups).filter((g) => g && typeof g === "object" && g.name);
    overNow(groups);
    const offering = offersIn(groups);
    const seen = new Set();
    const first = groups.find((g) => g.name === "Needs you");
    const needs = first ? Number((listOf(first.requests)[0] || {}).id) : 0;
    const shown = groups.map((g) => {
      const section = sectionOf(String(g.name));
      place(section.list, listOf(g.requests).filter((r) => r && typeof r === "object" && Number(r.id) > 0)
        .map((r) => {
          const id = Number(r.id);
          seen.add(id);
          // Shown open, once, unless you shut it: the first that needs you, and one that runs, for its steps.
          if (!folds.has(id) && (id === needs || r.state === "running")) {
            folds.set(id, true);
            if (items.has(id)) items.get(id).unfold(true);
          }
          return itemFor(r, offering.get(id) || null, id === needs);
        }));
      return section.node;
    });
    place(groupsBox, shown);
    empty.hidden = shown.length > 0;
    for (const id of Array.from(items.keys())) if (!seen.has(id)) items.delete(id);
    for (const id of Array.from(opened)) if (!seen.has(id)) opened.delete(id);
    for (const id of Array.from(folds.keys())) if (!seen.has(id)) folds.delete(id);
    for (const id of Array.from(exportLine.keys())) {
      if (id !== "journal" && !seen.has(id)) {
        exportLine.delete(id);
        exportSaid.delete(id);
      }
    }
    if (focusId !== null && !panel.contains(document.activeElement) && items.has(focusId)) {
      const node = items.get(focusId).node;
      const same = focusWhat ? Array.from(node.querySelectorAll("[data-focus]"))
        .find((n) => n.dataset.focus === focusWhat) : null;
      (same || node).focus({ preventScroll: true });
    }
    if (want !== null && items.has(want)) {
      reveal(want);
      want = null;
    }
  };
  const later = (delay) => {
    clearTimeout(timer);
    timer = 0;
    if (tabs.current() !== "requests") return;
    const busy = fed && Number(fed.active) > 0;
    timer = setTimeout(ask, delay !== undefined ? delay : busy && !document.hidden ? POLL : IDLE);
  };
  const ask = () => {
    clearTimeout(timer);
    timer = 0;
    if (asking) {
      again = true;
      return;
    }
    asking = true;
    const open = Array.from(new Set(Array.from(opened).concat(want !== null ? [want] : [])));
    fetch("requests.json" + (open.length ? "?open=" + open.join(",") : ""), {
      cache: "no-store",
      headers: { Accept: "application/json", "X-Caracole-Form-Token": String(server.csrf || "") },
    }).then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
      .then((answer) => {
        asking = false;
        const body = answer.body && typeof answer.body === "object" ? answer.body : null;
        if (!answer.ok || !body || !Array.isArray(body.groups)) {
          const library = window.caracoleLibrary;
          // Shown again, its server restarted meanwhile (the showing's own ask on its way, or a reload under way): loaded
          // again, nothing said; a page holding unsent text isn't, and says so as any page does.
          if (answer.status === 403 && library && (library.catchingUp() || library.reloading()) &&
              library.reloadOnce()) {
            return;
          }
          say((body && typeof body.error === "string" ? body.error : "caracole serve answered " + answer.status +
            ". Reload the page.") + (answer.status === 403 ? "" : " Trying again."));
          if (answer.status !== 403) later(IDLE);  // 403: the server restarted since this page was loaded
          return;
        }
        say("");
        draw(body);
        if (again) {
          again = false;
          ask();
        } else {
          later();
        }
      }, () => {
        asking = false;
        say(UNREACHABLE);
        later(IDLE);
      });
  };
  // Shown: asked at once, with the request the address names (job=N) opened.
  const start = (words) => {
    const job = Number(words && typeof words.get === "function" ? words.get("job") : NaN);
    if (Number.isInteger(job) && job > 0) {
      want = job;
      opened.add(job);
    }
    ask();
  };
  document.addEventListener("caracole:tab", (e) => {
    const said = e.detail || {};
    if (said.name === "requests") start(said.words);
    else later();  // another tab: no more asking
  });
  document.addEventListener("caracole:transcribe", () => {  // library.js read the offer again, and it changed
    if (fed) draw(fed);
  });
  // Shown (its tab in sight again, or the page restored alive from the browser's back/forward cache, its timers frozen
  // while it was away): asked at once, but once a showing, whichever of its visibilitychange and pageshow comes first
  // (a browser's order is its own); a 403 then (its server restarted meanwhile) loads the page again through
  // library.js, and says nothing.
  const askShown = () => {
    if (askedShowing || tabs.current() !== "requests") return;
    askedShowing = true;
    ask();
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) askedShowing = false;
    else askShown();
  });
  addEventListener("pagehide", () => { askedShowing = false; });
  addEventListener("pageshow", (e) => {
    if (e.persisted) askShown();
  });
  if (tabs.current() === "requests") {
    let words = null;
    try {
      words = new URLSearchParams(location.hash.slice(1));
    } catch (err) {
      // A malformed address: no request to open.
    }
    start(words);
  }
})();
