// The sync with another caracole, one flow on both devices (sync-sheet.html, the sheet; on caracole serve's page also
// sync-panel.html, the Sync tab): what to sync, a card for each conflict, the sync followed to its end,
// and what it did; and a library exported to a file, or a file imported and synced with as if its caracole were here.
// Its words are sync-words.js's (window.caracoleSyncWords); it asks the routes both servers answer alike
// (docs/superpowers/plans/2026-11-03-sync-redesign.md §3.4), every path relative, and puts every text in with
// textContent.
//
// The sheet opens from the Sync tab's buttons (Sync, Export, Choose a file), from the address (#sheet=sync,
// #sheet=export, #sheet=import, which it takes out of the address once open; #tab=sync on a page with no Sync tab,
// the phone's, is #sheet=sync) and, on the phone, from the app's sync button, which loads that address.
//
// - **What to sync**: it compares as it opens (POST /sync/compare with the address, the Sync tab's field's on the
//   computer, the one remembered on the phone; POST /sync/import/compare for a file sent), then shows the three parts, a
//   row each with its switch, Library, Songbooks and Site catalogues, and what waits in each: "12 to take · 3 to give",
//   "Up to date", "Newer on Desk · read today" (a song a songbook lists comes along with Songbooks where Library is off;
//   a song removed is one change, with its removal's record). A part a file doesn't hold is greyed, "Not in this file".
//   What changed on both sides in the parts switched on has a row of its own under them, in amber: it opens the cards,
//   to pick before Sync goes, and comes back, each pick counted on its side; picked again, the cards again.
// - **A card for each conflict** in the parts switched on that no pick has settled yet, as Sync goes: the unit's name,
//   "1 of N", each side's version told apart (GET /api/sync/unit, once a card), this device first, each with its Keep,
//   and Same for the other N, which settles every conflict left the same way. No Skip: the ×, at any step before Sync
//   goes, ends it with nothing taken or given and nothing sent.
// - **Sync** posts the comparison, the parts and each conflict's side in one field (POST /sync/apply); a refusal says
//   the server's words, and one the server makes because the two changed since (409) compares again.
// - **On its way**: the sync is a request as any (library.js's ``track``, quietly: the sheet says how it goes); a row a
//   part, the one it is at with its stage's words and a bar (as full as its count says, else moving), a ✓ on each that
//   is up to date, the catalogues waiting for theirs. The × hides it, and it goes on. One on its way as the page loads
//   (the server's ``jobs``) is followed, and the sheet opened then shows it, never another sync.
// - **What it did**: "Synced with" and the other side's name, when, and the same rows, each saying what came of it ("12
//   taken · 3 given", "Nothing new", "Updated · 1 Dec") and opening on it: what was taken, given (why), kept over a
//   file's and left as it was, each change on both with whose version was kept (where its side was taken or given), a
//   songbook with what changed in it, each site's new tabs ("up to date", or "all new here" for a side that had none, a
//   fall in red; never a total as if new), the pages the phone failed to copy. A stage that failed though the sync went
//   on past it is said in its words, its part with no ✓. Drawn from the comparison and the choices the sheet holds, and
//   the view's outcome and report (§3.5); from the outcome alone for a sync it didn't start.
// - **Export**: the parts with their sizes (GET /api/sync/sizes), Site catalogues off; Export makes the file (POST
//   /sync/export) and downloads it (GET /api/sync/export, once), a link, which the phone hands to its share sheet.
// - **Import a file**: the file input (#sync-file: the browser's chooser, the phone's picker), the file sent in parts
//   of 8 MiB, one at a time (POST /sync/import/open, /sync/import/part), then the sheet as a sync, with the file in the
//   other side's place.
// - **Alone**, the phone's page alone (no Sync panel): ``alone=1`` beside ``sheet`` in the address (the app's Settings,
//   which opens the sheet in a screen of its own over itself: Sync, Export and Import a file) shows the sheet with nothing of
//   the page around it (``html.sheet-alone``: sync.css), and its close, the ×, Done or Escape, goes to
//   ``app/settings``, which the app answers by closing that screen, back to Settings. Kept for the page's tab
//   (sessionStorage) with the flow open, so the page loaded again in that screen (a new form token, the page shown
//   again) stays alone: a sync on its way followed, else that flow opened again from its start.
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const sheet = byId("sync-sheet");
  const W = window.caracoleSyncWords;
  if (!sheet || !W || typeof sheet.showModal !== "function") return;
  let data;
  try {
    data = JSON.parse(byId("songs").textContent);
  } catch (err) {
    return;
  }
  const server = data && data.server && typeof data.server === "object" ? data.server : null;
  if (!server) return;
  const lib = window.caracoleLibrary || null;
  const tabs = window.caracoleTabs || null;
  const panel = byId("sync");  // the Sync tab's panel: caracole serve's page alone
  const own = Object.prototype.hasOwnProperty;
  const listOf = (v) => (Array.isArray(v) ? v : []);
  const objOf = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : null);
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const kit = typeof caracoleRows === "function" ? caracoleRows({}) : null;  // rows.js: the page's glyphs
  const icon = (name, cls) => {
    const node = el("span", cls);
    if (kit) node.appendChild(kit.glyph(name));
    return node;
  };
  for (const node of document.querySelectorAll("[data-icon]")) {
    if (kit && !node.firstChild) node.appendChild(kit.glyph(node.dataset.icon));
  }

  const title = byId("sync-title");
  const sub = byId("sync-sub");
  const behindLine = byId("sync-behind");
  // The phone's: its version and the computer's differ (core.sync.Behind's words), none on caracole serve's page: as the
  // last sync left it, then as each comparison reads the computer (it may have been updated since).
  let behind = objOf(server.behind);
  const both = byId("sync-both");
  const status = byId("sync-status");
  const cancel = byId("sync-cancel");
  const go = byId("sync-go");
  const fileInput = byId("sync-file");
  const partsBox = byId("sync-parts");
  const boxes = Array.from(sheet.querySelectorAll("input[name=part]"));
  const card = { by: byId("sync-card-by"), name: byId("sync-card-name"), at: byId("sync-card-at"),
                 here: byId("sync-card-here"), there: byId("sync-card-there"), keepHere: byId("sync-keep-here"),
                 keepThere: byId("sync-keep-there"), same: byId("sync-same"), sameSaid: byId("sync-same-said"),
                 sameRow: byId("sync-same-row") };
  const goingLine = byId("sync-going-line");
  const rowsBox = byId("sync-rows");
  const fileNote = byId("sync-file-note");
  const run = byId("sync-run");  // a sync on its way and what it did: the same rows
  const PANES = { what: byId("sync-what"), conflict: byId("sync-conflict"), going: run, done: run };
  if (!title || !sub || !both || !status || !cancel || !go || !partsBox || !goingLine || !rowsBox || !fileNote
      || Object.values(PANES).some((v) => !v) || Object.values(card).some((v) => !v)) return;

  const PARTS = ["library", "songbooks", "indexes"];
  const NAMES = { library: "Library", songbooks: "Songbooks", indexes: "Site catalogues" };
  const ICONS = { library: "score", songbooks: "book", indexes: "search" };
  // Each kind of unit and its part (peer_sync.part_of): a song a songbook lists comes along with Songbooks too.
  const PART_OF = [["song", "library"], ["removed", "library"], ["songbook", "songbooks"], ["alias", "library"],
                   ["artist_url", "library"], ["block", "library"]];
  const PART_SIZE = 8 * 1024 * 1024;  // an import's part at most (peer_import.PART_MAX)
  const UNREACHABLE = "This caracole didn't answer: reload the page.";
  const TOKEN = String(server.csrf || "");

  // --- the server -------------------------------------------------------------------------------------------------
  const answerOf = (r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body }));
  // A read, with the form's token in its header: a unit's two documents are the page's own script's alone to ask.
  const ask = (path) => fetch(path, {
    cache: "no-store", headers: { Accept: "application/json", "X-Caracole-Form-Token": TOKEN },
  }).then(answerOf);
  // A form posted as the page's script, with the form's token: its answer as data, never a page.
  const post = (path, fields) => {
    const body = new URLSearchParams({ csrf: TOKEN });
    for (const [name, value] of fields) body.set(name, value);
    return fetch(path, { method: "POST", body, headers: { Accept: "application/json" } }).then(answerOf);
  };
  // A JSON document or bytes, the token in its header.
  const send = (path, body, type) => fetch(path, {
    method: "POST", body, headers: { Accept: "application/json", "Content-Type": type, "X-Caracole-Form-Token": TOKEN },
  }).then(answerOf);
  const refusal = (answer) => (answer && answer.body && typeof answer.body.error === "string" && answer.body.error
    ? answer.body.error : "This caracole answered " + (answer ? answer.status : "nothing") + ": try again.");

  // --- what the sheet holds ------------------------------------------------------------------------------------
  let me = null;  // GET /api/sync's answer: this caracole, its device, the address it synced with last, its peers
  let meAsked = null;
  let flow = "sync";  // the sheet's flow: sync, export or import
  let view = "what";
  let turn = 0;  // each opening and each Cancel a turn of its own: an answer for an earlier one is dropped
  let busy = false;  // a comparison, an upload, an export or a sync's post on its way
  // POST /sync/apply on its way: whatever the sheet does meanwhile (its ×, Escape), its answer is followed.
  let posting = false;
  let compared = null;  // the comparison: POST /sync/compare's answer, or /sync/import/compare's
  let source = null;  // whom it compares with: {address} or {import, file} (``import`` once the file is opened)
  const choices = new Map();  // a conflict's unit id -> "here" or "there"
  // A conflict as compared (id, both digests) -> its side: kept across a comparison again within one opening (a 409),
  // never past a Cancel.
  const kept = new Map();
  const docs = new Map();  // a unit id -> GET /api/sync/unit's {here, there}, or {error}
  let conflicts = [];  // the conflicts the cards ask, in order
  let at = 0;  // the card shown
  let picking = false;  // the cards opened from the panel's row, to come back to it, not by Sync
  let following = null;  // the sync's job id, while it waits or runs
  let sent = null;  // what the sheet sent it with: the comparison, the choices, the parts, the flow
  let ended = null;  // the sync over: its last view and what it was sent with, for the summary
  let sizes = null;  // GET /api/sync/sizes's answer
  let exported = false;  // the export's file made and downloaded: Export is Done
  let alone = false;  // the sheet alone over the app's Settings, which its close goes back to (the address, below)

  const device = () => (me && me.device === "phone") || (!me && !panel) ? "phone" : "computer";
  const peerOf = () => objOf(compared && compared.peer) || {};
  const isFile = () => flow === "import" || peerOf().kind === "file";
  const nameOf = () => {
    const peer = peerOf();
    if (isFile()) return String(peer.name || "") || "a caracole";
    const where = source && source.address ? source.address : "";
    const known = listOf(me && me.peers).find((p) => p && p.address === where);
    return String(peer.name || (known && known.name) || where) || "another caracole";
  };
  const sidesNow = () => W.sides(device(), isFile() ? { kind: "file", name: nameOf() }
    : { kind: device() === "phone" ? "computer" : null, name: nameOf(), address: source && source.address });
  // Who each side is by its sync id, for an auto sheet's maker on a card (sync-words.js ``autoOf``): this caracole's
  // (GET /api/sync's ``server``) and the other's (the comparison's peer's); a file's caracole by its library's name
  // (else the device its record names), never "the file".
  const makersNow = () => {
    const named = sidesNow();
    const fileOf = String(peerOf().name || "").trim() || null;
    return { here: { id: me && typeof me.server === "string" ? me.server : null, the: named.here.the },
             there: { id: typeof peerOf().server === "string" ? peerOf().server : null,
                      the: isFile() ? fileOf : named.there.the } };
  };
  const lowered = (text) => String(text).charAt(0).toLowerCase() + String(text).slice(1);
  const say = (text, tone) => {
    status.replaceChildren();
    if (text) status.append(...(Array.isArray(text) ? text : [text]));
    status.dataset.tone = tone || "";
  };
  const differences = () => listOf(compared && compared.differences)
    .filter((d) => objOf(d) && typeof d.id === "string");
  const kindOf = (d) => d.id.split("/")[0];
  const partOf = (d) => {
    if (typeof d.part === "string") return d.part;
    const found = PART_OF.find(([kind]) => kind === kindOf(d));
    return found ? found[1] : null;
  };
  const ticked = () => boxes.filter((b) => b.checked && !b.disabled).map((b) => b.value);
  const none = (v) => v === null || v === undefined;
  // peer_sync._removes: whether the sync may remove the unit on a side, one side lacking it and the proposal not to
  // bring it there.
  const removes = (d) => (none(d.here) && d.proposal !== "theirs") || (none(d.there) && d.proposal !== "mine");
  // peer_sync.in_scope, as POST /sync/apply reads it: a difference of a part ticked, or a song a songbook lists while
  // Songbooks is, which comes along to the side that lacks it, never removed (a removal is the library's alone).
  const inScope = (d, parts) => parts.indexOf(partOf(d)) >= 0
    || (kindOf(d) === "song" && parts.indexOf("songbooks") >= 0 && listOf(d.with).length > 0 && !removes(d));
  const scoped = () => differences().filter((d) => inScope(d, ticked()));
  // The units a person counts as a change: a song removed on one side is the song gone and its removal's record
  // (song/<key>, removed/<key>), the record never apart from its song (nor taken where the song is given:
  // peer_sync.answered_by_its_song, vectors/sync/kept.jsonl).
  const apart = (ids) => ids.filter((id) => !id.startsWith("removed/")
    || ids.indexOf("song/" + id.slice("removed/".length)) < 0);
  const keyOf = (d) => [d.id, d.here || "", d.there || ""].join("\n");

  const setView = (name) => {
    view = name;
    sheet.dataset.view = name;
    sheet.dataset.flow = flow;
    for (const node of Object.values(PANES)) node.hidden = node !== PANES[name];
  };
  // The sheet's one wide button: its glyph and its word.
  const goAs = (glyph, word) => go.replaceChildren(...icon(glyph).childNodes, word);

  // --- what to sync -------------------------------------------------------------------------------------------
  const partSaid = (part, words) => {
    const line = partsBox.querySelector(`.sync-part[data-part="${part}"] .sync-part-said`);
    if (line) line.textContent = words;
  };
  const upper = (text) => String(text).charAt(0).toUpperCase() + String(text).slice(1);
  const tell = (counted) => counted.filter(([n]) => n > 0).map(([n, word]) => W.tabs(n) + " " + word).join(" · ");
  // What waits in a part: "12 to take · 3 to give", each change picked on both counted on its side; "Newer on Desk · read
  // today"; or why no index goes either way, in the server's words (indexes_skipped: the other's database of another
  // schema).
  const waiting = (part) => {
    if (part === "indexes") {
      if (typeof compared.indexes_skipped === "string" && compared.indexes_skipped) return compared.indexes_skipped;
      const newer = (side) => listOf(compared.indexes).filter((s) => objOf(s) && s.newer === side);
      const [there, here] = [newer("there"), isFile() ? [] : newer("here")];
      const on = [isFile() ? "in the file" : "on " + nameOf(), lowered(sidesNow().here.on)];
      if (there.length && here.length) return "Some newer " + on[0] + ", some " + on[1];
      if (!there.length && !here.length) return "Up to date";
      const read = W.readOn((there.length ? there.map((s) => s.there) : here.map((s) => s.here)).map(String).sort().pop());
      return "Newer " + (there.length ? on[0] : on[1]) + (read ? " · read " + read : "");
    }
    const ids = new Set(apart(differences().map((d) => d.id)));
    const along = part === "songbooks" && ticked().indexOf("library") < 0;  // the songs that come along with them
    const mine = differences().filter((d) => ids.has(d.id)
      && (partOf(d) === part || (along && inScope(d, ["songbooks"]))));
    const count = (proposal, side) => mine.filter((d) => d.proposal === proposal
      || (d.proposal === "conflict" && choices.get(d.id) === side)).length;
    return tell([[count("theirs", "there"), "to take"], [isFile() ? 0 : count("mine", "here"), "to give"]])
      || tell([[mine.filter((d) => d.proposal === "conflict" && !choices.has(d.id)).length, "changed on both"]])
      || "Up to date";
  };
  // What changed on both sides in the parts switched on: the row that asks which version to keep.
  const drawBoth = () => {
    const found = compared && flow !== "export" ? scoped().filter((d) => d.proposal === "conflict") : [];
    both.hidden = !found.length;
    both.querySelector(".row-name").textContent = (found.every((d) => kindOf(d) === "song")
      ? W.counted(found.length, "song") : W.tabs(found.length)) + " changed on both";
    const left = found.some((d) => !choices.has(d.id));
    both.dataset.state = left ? "" : "picked";
    both.querySelector(".sync-line").textContent = left ? "You pick which version to keep" : "Picked · pick again";
  };
  const PART_WORDS = { library: "Your songs and their sheets", songbooks: "Your songbooks and their set lists",
                       indexes: "For searching offline" };
  const drawWhat = () => {
    // One side behind, at the top of a sync with the computer: why the Sync button carries its dot.
    behindLine.textContent = behind ? String(behind.said || "") : "";
    behindLine.hidden = !behind || !behind.said || flow === "export" || isFile();
    partsBox.hidden = flow === "import" && !compared;
    if (flow === "export") {
      title.textContent = "Export this library";
      const s = sizes || {};
      sub.textContent = [String(s.name || (me && me.name) || ""), Number.isInteger(s.songs) ? W.counted(s.songs, "song")
        : "", caracoleDay(s.made)].filter(Boolean).join(" · ");
      partSaid("library", PART_WORDS.library + (typeof s.library === "number" ? " · " + W.size(s.library) : ""));
      partSaid("songbooks", Number.isInteger(s.songbooks) ? W.counted(s.songbooks, "songbook") : PART_WORDS.songbooks);
      partSaid("indexes", PART_WORDS.indexes + (typeof s.indexes === "number" ? " · " + W.size(s.indexes)
        : Number.isInteger(s.tabs) ? " · " + W.tabs(s.tabs) + " tabs" : ""));
      goAs("upload", "Export");
      go.disabled = busy || !sizes || !ticked().some((p) => p === "library" || p === "songbooks");
    } else if (flow === "import" && !compared) {
      title.textContent = "Import a file";
      sub.textContent = source && source.file ? String(source.file.name || "")
        : "A file a phone or a computer exported, synced as if its caracole were here";
      goAs("file", "Choose a file");
      go.disabled = busy;
    } else {
      const peer = peerOf();
      title.textContent = "Sync with " + (isFile() ? "a file from " : "") + nameOf();
      const known = listOf(me && me.peers).find((p) => p && source && p.address === source.address);
      const last = compared ? compared.synced_before : !isFile() && known && known.synced_at;
      sub.textContent = isFile()
        ? [source && source.file ? String(source.file.name || "") : "",
           peer.made ? "exported " + caracoleSaid(peer.made) : "",
           last ? "last synced with it " + W.when(last) : ""].filter(Boolean).join(" · ")
        : last ? "Last synced " + W.when(last) : compared ? "Never synced yet" : "";
      const holds = compared ? listOf(compared.holds) : PARTS;
      for (const part of PARTS) {
        const box = boxes.find((b) => b.value === part);
        const held = !compared || holds.indexOf(part) >= 0;
        if (box) {
          box.disabled = !held;
          if (!held) box.checked = false;
        }
        partSaid(part, !held ? "Not in this file" : compared ? waiting(part) : PART_WORDS[part]);
      }
      goAs("refresh", !compared && !busy && source ? "Compare again" : "Sync");
      go.disabled = busy || (compared ? !ticked().length : !source);
    }
    cancel.hidden = false;
    go.hidden = false;
    drawBoth();
  };
  for (const box of boxes) {
    box.addEventListener("change", () => {
      if (view === "what") drawWhat();
    });
  }

  // --- opening and closing -------------------------------------------------------------------------------------
  const loadMe = () => {
    if (!meAsked) {
      meAsked = ask("api/sync").then((answer) => {
        if (answer.ok && objOf(answer.body)) me = answer.body;
        else meAsked = null;
        return answer;
      }, () => {
        meAsked = null;
        return { ok: false, status: 0, body: { error: UNREACHABLE } };
      });
    }
    return meAsked;
  };
  const show = () => {
    if (!sheet.open) {
      sheet.showModal();
      document.documentElement.classList.add("sheet-open");
    }
  };
  const reset = () => {
    exported = false;
    compared = null;
    source = null;
    sizes = null;
    busy = false;
    choices.clear();
    kept.clear();
    docs.clear();
    conflicts = [];
    at = 0;
    picking = false;
    for (const box of boxes) {
      box.disabled = false;
      box.checked = true;
    }
    say("");
  };
  // A file sent for an import that no Sync took (a Cancel, a sheet closed after the comparison, an upload that
  // failed), dropped at once (POST /sync/import/drop), so that another may be imported right after: caracole serve
  // stages one at a time.
  const dropFile = (id) => {
    send("sync/import/drop", JSON.stringify({ import: id }), "application/json").catch(() => null);
  };
  const letGo = () => {
    const id = source && source.import;
    if (!id || posting || following !== null || ended) return;
    source.import = null;
    dropFile(id);
  };
  // Back to the app's Settings, which opened the sheet alone over itself: the app closes the sheet's screen. The tab's
  // note of alone (below), the flow open, goes with it.
  const ALONE = "caracole-sheet-alone";
  const note = (to) => {
    try {
      sessionStorage.setItem(ALONE, to);
    } catch (err) {
      // No storage: a reload goes back to Settings.
    }
  };
  const backToSettings = () => {
    try {
      sessionStorage.removeItem(ALONE);
    } catch (err) {
      // No storage: nothing was kept.
    }
    location.replace("app/settings");
  };
  const close = () => {
    turn += 1;
    partsBox.disabled = false;
    if (sheet.open) sheet.close();
    document.documentElement.classList.remove("sheet-open");
    const over = view === "done" || (ended && following === null);
    if (over) {
      ended = null;
      sent = null;
    }
    letGo();
    if (following === null && !posting) reset();
    if (alone) backToSettings();
    else if (over && lib) lib.check();  // the list as the sync left it
  };
  // ``to``: the flow (sync, export, import); ``how``: ``address`` (sync), ``file`` (import).
  const open = (to, how) => {
    const opts = how || {};
    if (alone) note(to);  // kept for a reload under the sheet
    if (following !== null || ended || posting) {  // a sync on its way, or over while the sheet was shut: that one
      show();
      if (ended) drawDone();
      else drawGoing(sent ? sent.view : null);
      return;
    }
    turn += 1;
    letGo();
    reset();
    flow = to;
    setView("what");
    show();
    const mine = turn;
    if (to === "export") {
      boxes.forEach((b) => { b.checked = b.value !== "indexes"; });
      drawWhat();
      ask("api/sync/sizes").then((answer) => {
        if (mine !== turn) return;
        if (!answer.ok || !objOf(answer.body)) {
          say(refusal(answer), "failed");
          return;
        }
        sizes = answer.body;
        drawWhat();
      }, () => mine === turn && say(UNREACHABLE, "failed"));
      loadMe();
      return;
    }
    drawWhat();
    loadMe().then((answer) => {
      if (mine !== turn) return;
      if (to === "import") {
        if (opts.file) upload(opts.file);
        else drawWhat();
        return;
      }
      const where = String(opts.address || (panel && byId("sync-address") ? byId("sync-address").value : "") || "")
        .trim() || (me && typeof me.address === "string" ? me.address : "");
      if (!where) {
        say(answer.ok ? (device() === "phone" ? "No computer to sync with yet: give its address in Settings."
          : "Give the other caracole's address first.") : refusal(answer), "failed");
        drawWhat();
        return;
      }
      compareWith(where);
    });
  };
  cancel.addEventListener("click", () => close());
  sheet.addEventListener("cancel", (e) => {  // Escape: Cancel before Sync, Done after it
    e.preventDefault();
    close();
  });

  // --- the comparison --------------------------------------------------------------------------------------------
  const took = (answer) => answer.ok && objOf(answer.body) && Array.isArray(answer.body.differences);
  const onCompared = (answer, mine, said) => {
    if (mine !== turn) return;
    busy = false;
    if (!took(answer)) {
      say(said ? [said, " ", refusal(answer)] : refusal(answer), "failed");
      drawWhat();
      return;
    }
    compared = answer.body;
    if (!isFile()) {
      behind = objOf(compared.behind);
      if (lib) lib.syncBehind(behind);
    }
    choices.clear();
    for (const d of differences()) {
      if (kept.has(keyOf(d))) choices.set(d.id, kept.get(keyOf(d)));
    }
    if (said) say(said, "failed");
    else if (!differences().length && !listOf(compared.indexes).length) {
      // Pages aren't compared: those the computer drew again (its Redraw) come with the sync all the same.
      const pages = device() === "phone" && !isFile() ? " Sync still brings the pages the computer drew again." : "";
      say("Nothing differs." + pages, "done");
    } else say("");
    drawWhat();
    go.focus({ preventScroll: true });
  };
  const compareWith = (address, said) => {
    const mine = turn;
    busy = true;
    compared = null;
    docs.clear();
    source = { address };
    say(said ? [said, " Comparing again."] : "Comparing with " + nameOf(), said ? "failed" : "running");
    drawWhat();
    post("sync/compare", [["address", address]]).then((answer) => onCompared(answer, mine, said),
                                                       () => onCompared({ ok: false, status: 0, body: null }, mine, said));
  };
  const compareFile = (id, file, said) => {
    const mine = turn;
    busy = true;
    compared = null;
    docs.clear();
    source = { import: id, file };
    say(said ? [said, " Comparing again."] : "Reading the file", said ? "failed" : "running");
    drawWhat();
    post("sync/import/compare", [["import", id]]).then((answer) => onCompared(answer, mine, said),
                                                        () => onCompared({ ok: false, status: 0, body: null }, mine,
                                                                        said));
  };
  const compareAgain = (said) => {
    if (source && source.import) compareFile(source.import, source.file, said);
    else if (source && source.address) compareWith(source.address, said);
  };

  // --- a card for each conflict --------------------------------------------------------------------------------
  const drawSide = (box, keep, side) => {
    box.querySelector(".tile-ico").replaceChildren(...icon(side.icon).childNodes);
    box.querySelector(".sync-side-head").textContent = side.on;
    keep.setAttribute("aria-label", "Keep the version " + lowered(side.on));
  };
  const drawLines = (box, lines, which) => {
    const list = box.querySelector(".sync-lines");
    const items = [];
    for (const line of lines) items.push(el("dt", null, line.what), el("dd", null, line[which]));
    list.replaceChildren(...items);
  };
  const drawCard = () => {
    const d = conflicts[at];
    if (!d) return;
    const shown = docs.get(d.id);
    for (const [box, which] of [[card.here, "here"], [card.there, "there"]]) {
      const list = box.querySelector(".sync-lines");
      if (!shown) {
        list.dataset.state = "reading";
        list.replaceChildren(el("dd", null, "Reading both versions"));
      } else if (shown.error) {
        list.dataset.state = "failed";
        list.replaceChildren(el("dd", null, shown.error));
      } else {
        list.dataset.state = "";
        const lines = W.differ(kindOf(d), shown.here, shown.there, makersNow());
        if (lines.length) drawLines(box, lines, which);
        else list.replaceChildren(el("dd", null, shown[which] ? "As the other side's" : W.NONE));
      }
    }
  };
  const readUnit = (d) => {
    if (docs.has(d.id) || !compared) return;
    docs.set(d.id, null);
    const mine = turn;
    ask("api/sync/unit?comparison=" + encodeURIComponent(String(compared.comparison || "")) + "&id="
        + encodeURIComponent(d.id)).then((answer) => {
      if (mine !== turn) return;
      docs.set(d.id, answer.ok && objOf(answer.body)
        ? { here: answer.body.here, there: answer.body.there } : { error: refusal(answer) });
      if (view === "conflict" && conflicts[at] && conflicts[at].id === d.id) drawCard();
    }, () => {
      if (mine !== turn) return;
      docs.set(d.id, { error: UNREACHABLE });
      if (view === "conflict" && conflicts[at] && conflicts[at].id === d.id) drawCard();
    });
  };
  const showCard = () => {
    setView("conflict");
    const d = conflicts[at];
    const names = objOf(d.names);
    const sides = sidesNow();
    title.textContent = "Which version to keep?";
    sub.textContent = "Both sides changed it";
    behindLine.hidden = true;
    card.by.textContent = names ? String(names.artist) : "";
    card.name.textContent = names ? String(names.title) : upper(d.label || d.id);
    card.at.textContent = (at + 1) + " of " + conflicts.length;
    drawSide(card.here, card.keepHere, sides.here);
    drawSide(card.there, card.keepThere, sides.there);
    const left = conflicts.length - at - 1;
    card.sameRow.hidden = left < 1;
    card.same.checked = false;
    card.sameSaid.textContent = "Same for the other " + left;
    cancel.hidden = false;
    go.hidden = true;
    say("");
    drawCard();
    readUnit(d);
    card.keepHere.focus({ preventScroll: true });
  };
  const choose = (side) => {
    const d = conflicts[at];
    if (!d || view !== "conflict") return;
    const rest = card.same.checked ? conflicts.slice(at) : [d];
    for (const e of rest) {
      choices.set(e.id, side);
      kept.set(keyOf(e), side);
    }
    at += rest.length;
    if (at < conflicts.length) showCard();
    else if (picking) {
      setView("what");
      drawWhat();
      go.focus({ preventScroll: true });
    } else apply();
  };
  card.keepHere.addEventListener("click", () => choose("here"));
  card.keepThere.addEventListener("click", () => choose("there"));

  // --- the sync ------------------------------------------------------------------------------------------------
  // The cards of the conflicts in the parts switched on: from the panel's row all of them, to pick or pick again, then
  // back to it; as Sync goes those no pick has settled, then the sync.
  const startSync = (fromRow) => {
    if (!compared || busy) return;
    picking = fromRow;
    conflicts = scoped().filter((d) => d.proposal === "conflict" && (picking || !choices.has(d.id)));
    at = 0;
    if (conflicts.length) showCard();
    else if (!picking) apply();
  };
  both.addEventListener("click", () => startSync(true));
  const syncingWith = () => (isFile() ? "Syncing with a file from " : "Syncing with ") + nameOf();
  const apply = () => {
    const mine = turn;
    const parts = ticked();
    const chosen = scoped().filter((d) => d.proposal === "conflict" && choices.has(d.id))
      .map((d) => choices.get(d.id) + "\t" + d.id);
    busy = true;
    posting = true;
    sent = { compared, choices: new Map(choices), docs: new Map(docs), parts, flow, sides: sidesNow(),
             waits: Object.fromEntries(PARTS.map((part) => [part, waiting(part)])), title: syncingWith(), view: null };
    drawGoing(null);
    // Its answer is never dropped: once posted, a sync queued is followed, the sheet shut meanwhile or not (Escape
    // on its way, as the ×, only hides it). A refusal queued nothing: the sheet still open says it and compares again;
    // shut, the next opening compares afresh.
    const refused = (said, again) => {
      sent = null;
      if (!sheet.open) {
        letGo();
        reset();
        return;
      }
      setView("what");
      if (again) compareAgain(said);  // the two changed since, or it is gone: afresh
      else {
        say(said, "failed");
        drawWhat();
      }
    };
    post("sync/apply", [["comparison", String(compared.comparison || "")], ["prefer", ""],
                        ["choices", chosen.join("\n")], ["parts", parts.join(",")]]).then((answer) => {
      posting = false;
      busy = false;
      const job = answer.ok && answer.body && objOf(answer.body.job);
      if (!job) {
        refused(refusal(answer), answer.status === 409);
        return;
      }
      follow(job);
      if (sheet.open && mine === turn) title.focus({ preventScroll: true });
    }, () => {
      posting = false;
      busy = false;
      refused(UNREACHABLE, false);
    });
  };
  go.addEventListener("click", () => {
    if (go.disabled) return;
    if (view === "done" || exported) close();
    else if (flow === "export") makeExport();
    else if (flow === "import" && !compared) {
      if (fileInput) fileInput.click();
    } else if (!compared) compareAgain();
    else startSync(false);
  });

  // --- on its way ------------------------------------------------------------------------------------------------
  const isActive = (job) => job.state === "queued" || job.state === "running";
  // A part's row, a sync's on its way or over: its glyph and its name, what is said of it, its ✓, its bar; with
  // ``lists``, a fold that opens on them.
  const partRow = (part, lists) => {
    const folds = lists && lists.length > 0;
    const box = el(folds ? "details" : "div", "sync-item");
    box.dataset.part = part;
    const head = el(folds ? "summary" : "div", "card-row");
    const words = el("span", "tile-words");
    words.append(el("span", "row-name", NAMES[part]), el("span", "sync-line"));
    const tick = el("span", "sync-ok");
    if (kit) tick.appendChild(kit.glyph("check", "Done"));
    head.append(icon(ICONS[part], "tile-ico"), words, tick);
    const bar = el("span", "sync-bar how-far");
    bar.appendChild(el("i"));
    box.append(head, bar);
    if (folds) box.appendChild(el("div", "sync-lists")).append(...lists);
    return box;
  };
  // ``state``: now (at it, its bar shown), waiting, done (its ✓), failed, or "" for one that came in part.
  const tellRow = (box, state, said) => {
    box.dataset.state = state;
    const line = box.querySelector(".sync-line");
    if (line.textContent !== said) line.textContent = said;
    const full = W.filled(said);
    const bar = box.querySelector(".sync-bar");
    bar.classList.toggle("moving", full === null);
    bar.firstElementChild.style.width = full === null ? "" : Math.round(full * 100) + "%";
  };
  const STAGES = { compare: "Comparing", check: "Reading the file", take: "Taking", give: "Giving",
                   render: "Making the pages", mirror: "Copying the pages", agree: "Finishing" };
  // What a stage at work says: "Taking 6 changes", its own count ("9 of 15 songs"), or its words; before any, its name's.
  const stageSaid = (stage) => {
    const detail = String(stage.detail || "");
    if (/^[\d,]+ changes?$/.test(detail)) return (STAGES[stage.name] || "Syncing") + " " + detail;
    return detail ? upper(detail) : STAGES[stage.name] || "Bringing them up to date";
  };
  const isOver = (stage) => stage.state === "done" || stage.state === "skipped";
  const drawGoing = (job) => {
    // Its rows, drawn once and told as it goes: a bar that moves is never begun again.
    const parts = sent ? sent.parts : PARTS;
    if (view !== "going" || rowsBox.children.length !== parts.length) {
      rowsBox.replaceChildren(...parts.map((part) => partRow(part)));
    }
    setView("going");
    // The sheet's own sync by the name it compared with; one it didn't start by its request's name ("Sync with
    // Desk", "Sync with a file from Phone").
    const shown = String(job && job.display || "").replace(/^Sync with /, "");
    title.textContent = sent && sent.title ? sent.title : "Syncing with " + (shown || "another caracole");
    sub.textContent = "You can close this. It goes on.";
    behindLine.hidden = true;
    fileNote.hidden = true;
    const line = job && objOf(job.line) ? job.line : {};
    goingLine.textContent = String(line.text || (job ? job.state : "") || "Sending the sync");
    const steps = listOf(job && job.steps).filter((s) => objOf(s));
    const running = steps.find((s) => s.state === "running");
    const songs = steps.filter((s) => s.name !== "index");  // the library's stages and the songbooks', as one
    const first = parts.find((part) => part !== "indexes") || parts[0];  // what is said first: the catalogues' alone too
    for (const box of rowsBox.children) {
      const part = box.dataset.part;
      const its = part === "indexes" ? steps.filter((s) => s.name === "index") : songs;
      const known = sent && sent.waits ? sent.waits[part] === "Up to date" : false;
      if ((its.length && its.every(isOver)) || (known && part !== first)) tellRow(box, "done", "Up to date");
      else if (running && (running.name === "index" ? part === "indexes" : part === first)) {
        tellRow(box, "now", stageSaid(running));
      } else if (part === first && !running) tellRow(box, "now", job ? goingLine.textContent : "Sending the sync");
      else tellRow(box, "waiting", "Waiting");
    }
    say("");
    cancel.hidden = false;
    go.hidden = true;
  };
  const showJob = (job) => {
    if (sent) sent.view = job;
    const line = objOf(job.line) || {};
    if (isActive(job) && line.tone !== "failed") {
      if (sheet.open && view === "going") drawGoing(job);
      return;
    }
    following = null;  // over (or the server can't answer this page any more: library.js's line says so)
    ended = { job, sent };
    if (sheet.open) {
      drawDone();
      return;
    }
    // Over while its sheet is closed (its ×, Escape): said at the foot (message.js), once. Changes it left on both
    // sides with Choose, which opens the sheet again; else its own line, the Journal's, with Journal.
    // One sayer a sync: the unattended one's end (the phone's Sync on Wi-Fi, a pull's quiet sync: its view's appSays)
    // is the app's to say, the sheet then as where the page loaded before it began (the app's Choose compares afresh).
    const foot = window.caracoleMessage;
    const appSays = job.appSays === true;
    if (!foot && !appSays) return;
    const both = W.bothSides(objOf(job.outcome) || {});
    // One side behind (the phone's sync that first found that pair of versions: its outcome's `behind`), a sentence
    // after the outcome; Details opens the app's Settings at the computer's card, where Choose isn't needed.
    const behind = typeof (objOf(job.outcome) || {}).behind === "string" ? job.outcome.behind : "";
    const after = (text) => (behind ? text + ". " + behind : text);
    if (both || appSays) {
      // Choose is a sync again, compared afresh, where those changes are cards to choose on: this one is over, as
      // the sheet's Done leaves it.
      ended = null;
      sent = null;
      letGo();
      if (!posting) reset();
      if (!appSays) foot.say(after(both), "Choose", "#sheet=sync");
    } else if (line.text && behind) foot.say(after(String(line.text)), "Details", "/app/settings?card=computer");
    else if (line.text) foot.say(String(line.text), "Journal", "#tab=requests&job=" + Number(job.id));
    if (lib) lib.check({ unasked: appSays });  // its words go along to the page loaded again (message.js)
  };
  const follow = (job) => {
    following = Number(job.id);
    showJob(job);
    if (lib) lib.track(job, { quiet: true });
  };
  document.addEventListener("caracole:job", (e) => {
    const job = e.detail;
    if (objOf(job) && following !== null && Number(job.id) === following) showJob(job);
  });

  // --- what it did ---------------------------------------------------------------------------------------------
  const byIdentity = new Map(listOf(data.songs).filter((s) => objOf(s) && s.identity)
    .map((s) => [String(s.identity), s]));
  // A unit as the summary names it: a song "Title – Artist", from the comparison, else the library's card of it, else
  // its key; anything else by its label.
  const rowName = (unit, d) => {
    const names = d && objOf(d.names);
    if (names) return String(names.title) + " – " + String(names.artist);
    const [kind, ...rest] = unit.split("/");
    const key = rest.join("/");
    const songCard = kind === "song" ? byIdentity.get(key) : null;
    if (songCard) return String(songCard.title) + " – " + String(songCard.artist);
    if (d && d.label) return kind === "songbook" ? String(d.label).replace(/^(the )?songbook /, "") : String(d.label);
    if (kind === "songbook") return key;
    if (kind === "song" || kind === "removed") {
      const cut = key.indexOf("/");
      return cut > 0 ? key.slice(cut + 1) + " – " + key.slice(0, cut) : key;
    }
    return unit;
  };
  const row = (name, said, cls) => {
    const item = el("li", cls);
    if (Array.isArray(name)) item.append(...name);
    else item.appendChild(el("span", "sync-row-name", name));
    if (said) item.appendChild(el("span", "sync-row-said", said));
    return item;
  };
  // A list a part's row opens on, under its heading: none where nothing is in it.
  const listing = (kind, head, rows) => {
    if (!rows.length) return [];
    const box = el("section", "sync-list");
    box.dataset.kind = kind;
    const heading = el("h3");
    heading.append(...(Array.isArray(head) ? head : [head]));
    const list = el("ul");
    list.append(...rows);
    box.append(heading, list);
    return [box];
  };
  const toned = (news) => el("span", news.tone === "up" ? "sync-up" : news.tone === "down" ? "sync-down" : null,
                             news.said);
  const drawDone = () => {
    if (!ended) return;
    const job = ended.job;
    const was = ended.sent;
    setView("done");
    const outcome = objOf(job.outcome) || {};
    const report = objOf(outcome.report);
    const withWhom = report ? objOf(report.with) || {} : {};
    const fromDisplay = String(job.display || "").replace(/^Sync with (?:a file from )?/, "");
    const file = withWhom.kind ? withWhom.kind === "file" : was ? was.flow === "import" || (was.compared && objOf(
      was.compared.peer) && was.compared.peer.kind === "file") : /^Sync with a file from /.test(String(job.display));
    const name = String(withWhom.name || (was && was.sides ? was.sides.there.name : "") || fromDisplay
                        || "the other caracole");
    const sides = W.sides(device(), file ? { kind: "file", name } : {
      kind: withWhom.kind || (device() === "phone" ? "computer" : null), name, address: withWhom.address });
    const failed = job.state === "failed" || job.state === "interrupted" || job.state === "cancelled"
      || (objOf(job.line) && job.line.tone === "failed");
    // A stage that failed though the sync went on past it (the phone's indexes or its copy of the computer's pages,
    // its job done, its line the stage's words in a waiting tone; the computer's indexes, its job failed): said in
    // its words, with no tick, and a row of what it left as it was.
    const steps = listOf(job.steps).filter((s) => objOf(s));
    const broke = steps.find((s) => s.state === "failed" && s.detail);
    const lineSaid = objOf(job.line) && job.line.text ? String(job.line.text) : "";
    const taken = listOf(outcome.taken).map(String);
    const given = file ? [] : listOf(outcome.given).map(String);
    // Synced where changes were taken or given, though a later stage failed (the computer's job failed, the phone's
    // done: the same words on both); not synced only where none was.
    const shared = taken.length > 0 || listOf(outcome.given).length > 0;
    title.textContent = ((failed || broke) && !shared ? "Not synced with " : "Synced with ")
      + (file ? "a file from " : "") + name;
    const at_ = report && typeof report.at === "string" ? new Date(report.at) : new Date();
    sub.textContent = Math.abs(Date.now() - at_.getTime()) < 120000 ? "Just now" : upper(W.when(at_.toISOString()));
    behindLine.hidden = true;
    // Which part a failure was in: the catalogues' own stage, the phone's copy of the pages (the library's), else all.
    const where = !failed && !broke ? "" : broke && broke.name === "index" ? "indexes"
      : broke && broke.name === "mirror" ? "library" : "all";
    const came = (part) => where === "" || (where !== "all" && where !== part);
    // The comparison and the choices it was sent with, where this sheet sent it.
    const found = new Map(listOf(was && was.compared && was.compared.differences)
      .filter((d) => objOf(d) && typeof d.id === "string").map((d) => [d.id, d]));
    const chosen = was ? was.choices : new Map();
    const read = was && was.docs ? was.docs : new Map();  // each card's two documents, as it showed them
    const books = objOf(was && was.compared && was.compared.songbooks) || {};
    const left = listOf(outcome.left).map((e) => (Array.isArray(e) ? e.map((v) => String(v || "")) : [String(e), ""]));
    const parts = was && was.compared ? was.parts : listOf(report && report.parts).length ? PARTS.filter((part) =>
      report.parts.indexOf(part) >= 0) : PARTS;
    // A change on both sides, settled: whose version was kept, and what of it differed. Said only of a unit that came
    // from the side picked (taken: there's; given: here's), or that a file's sync kept here.
    const keptSaid = (u, side, which) => {
      const shown = read.get(u);
      const lines = shown && !shown.error ? W.differ(u.split("/")[0], shown.here, shown.there) : [];
      const how = lines.map((l) => lowered(l.what) + " " + l[which]).join("; ");
      return "Changed on both, " + side.whose + " version kept" + (how ? ": " + how : "");
    };
    const isConflict = (u) => (found.get(u) || {}).proposal === "conflict";
    const rowOf = (u, way) => {
      const d = found.get(u);
      const [side, which, other] = way === "taken" ? [sides.there, "there", "here"] : [sides.here, "here", "there"];
      const docsOf = u.startsWith("songbook/") ? objOf(books[u]) || {} : null;
      const named = docsOf && (objOf(docsOf[which]) || objOf(docsOf[other]));
      const change = d ? listOf(d.change)[way === "taken" ? 1 : 0] : null;
      const why = isConflict(u) && chosen.get(u) === which ? keptSaid(u, side, which)
        : docsOf ? (named ? W.bookChange(docsOf[other], docsOf[which]) : "")
          : u.startsWith("removed/") ? W.changed("gone", side)
            : way === "given" || change === "gone" ? W.changed(change, side) : "";
      return row(named && named.name ? String(named.name) : rowName(u, d), why);
    };
    const out = [];
    for (const part of parts.filter((p) => p !== "indexes")) {
      const its = (u) => (u.startsWith("songbook/") ? "songbooks" : "library") === part;
      const took_ = apart(taken).filter(its);
      const gave = apart(given).filter(its);
      const stayed = left.filter(([u]) => its(u));
      // Kept here over a file's, which takes nothing back: in no list of the outcome's.
      const kept_ = !file || where === "all" ? [] : Array.from(found.keys()).filter((u) => its(u) && isConflict(u)
        && chosen.get(u) === "here" && inScope(found.get(u), was.parts) && taken.indexOf(u) < 0
        && !stayed.some(([v]) => v === u));
      const lists = [
        ...listing("taken", "Taken from " + (file ? "the file" : name), took_.map((u) => rowOf(u, "taken"))),
        ...listing("given", "Given to " + name, gave.map((u) => rowOf(u, "given"))),
        ...listing("kept", "Kept as it is here", kept_.map((u) => row(rowName(u, found.get(u)),
                                                                      keptSaid(u, sides.here, "here")))),
        ...listing("left", "Left as " + (stayed.length === 1 ? "it was" : "they were"),
                   stayed.map(([u, why]) => row(rowName(u, found.get(u)), why))),
        // The phone's copy of the computer's pages, where it failed.
        ...listing("pages", "Pages not brought up to date", part === "library" && broke && broke.name === "mirror"
          ? [row(String(broke.label || "Copy"), String(broke.detail))] : []),
      ];
      const said = tell([[took_.length, "taken"], [gave.length, "given"], [kept_.length, "kept"],
                         [stayed.length, "left"]]);
      const box = partRow(part, lists);
      tellRow(box, came(part) ? "done" : said ? "" : "failed",
              said || (came(part) ? "Nothing new" : "Nothing taken or given"));
      out.push(box);
    }
    // The indexes: what each site's merge added, the tabs that side hadn't, never its whole size as if new.
    const sites = listOf(report && report.indexes).filter((s) => objOf(s));
    const indexed = sites.length ? [] : listOf(outcome.indexed).map(String);
    const indexStep = steps.find((s) => s.name === "index");
    const indexFailed = broke && broke.name === "index" ? broke : null;
    // Of another schema there, the index stage skipped before any download (the report's indexes_skipped; for a sync
    // this sheet compared, the comparison's words its stage said too).
    const skippedWhy = report && typeof report.indexes_skipped === "string" && report.indexes_skipped
      ? report.indexes_skipped : indexStep && indexStep.state === "skipped" && was && was.compared
        && typeof was.compared.indexes_skipped === "string" && was.compared.indexes_skipped === indexStep.detail
        ? was.compared.indexes_skipped : "";
    if (parts.indexOf("indexes") >= 0) {
      const directions = new Set(sites.map((s) => s.direction));
      const went = sites.length || indexed.length;
      const head = [];
      const rows = sites.map((s) => {
        // A site given: its tabs on the other side, and no date (what the other side read of it is its own). Taken
        // and given in one sync, each row says which way it went, so a site's two rows differ at a glance.
        const given_ = s.direction === "given";
        const news = W.indexNews(s, given_ ? "on " + sides.there.the : "here");
        const words = [directions.size > 1 ? W.went(s.direction, sides.there.the) : "",
                       news.all && news.all + (given_ ? " on " + sides.there.the : ""),
                       news.tone === "down" ? "its listings no longer name them, so they would not have opened" : "",
                       !given_ && s.read ? "read by " + sides.there.the + " on " + caracoleDay(s.read) : ""]
          .filter(Boolean).join(" · ");
        return row([el("span", "sync-row-name", String(s.title || s.site) + " · "), toned(news)], words);
      }).concat(indexed.map((site) => row(site, "")));
      if (went) {
        const how = directions.size > 1 ? "taken or given" : directions.has("given") ? "given" : "taken";
        const many = sites.length ? new Set(sites.map((s) => String(s.site))).size : indexed.length;
        const news = sites.length ? W.newTabs(sites, { taken: "here", given: "on " + sides.there.the }) : null;
        head.push(W.counted(many, "catalogue") + " " + how);
        if (news && how === "given" && !news.tone) head.push(" · nothing new for " + sides.there.the);
        else if (news) head.push(" · ", toned(news), how === "given" ? " for " + sides.there.the : "");
      } else head.push("Catalogues not brought up to date");
      if (indexFailed) rows.push(row(String(indexFailed.label || "Catalogues"), String(indexFailed.detail)));
      const latest = sites.filter((s) => s.direction !== "given" && s.read).map((s) => String(s.read)).sort().pop();
      const box = partRow("indexes", listing("indexes", head, rows));
      const said = went ? (directions.size === 1 && directions.has("given") ? "Given to " + name
        : "Updated" + (latest ? " · " + caracoleDay(latest) : "")) + (indexFailed ? " · not all" : "")
        : skippedWhy || (came("indexes") ? "Nothing new" : "Not brought up to date");
      tellRow(box, came("indexes") && !skippedWhy ? "done" : went || skippedWhy ? "" : "failed", said);
      out.push(box);
    }
    rowsBox.replaceChildren(...out);
    fileNote.hidden = !file;
    if (failed) say(lineSaid || "The sync failed.", "failed");
    else if (broke) say(lineSaid && job.line.tone === "waiting" ? lineSaid : String(broke.detail) + ".", "failed");
    else say("");
    goingLine.textContent = "";
    cancel.hidden = true;
    go.hidden = false;
    goAs("check", "Done");
    go.disabled = false;
    go.focus({ preventScroll: true });
  };

  // --- export ----------------------------------------------------------------------------------------------------
  const makeExport = () => {
    const mine = turn;
    const parts = ticked();
    busy = true;
    drawWhat();
    say("Making the file", "running");
    send("sync/export", JSON.stringify({ parts }), "application/json").then((answer) => {
      if (mine !== turn) return;
      busy = false;
      const made = answer.ok && objOf(answer.body) && typeof answer.body.export === "string" ? answer.body : null;
      if (!made) {
        say(refusal(answer), "failed");
        drawWhat();
        return;
      }
      const link = el("a", "sync-download", String(made.name || "caracole.caracole"));
      link.href = "api/sync/export?export=" + encodeURIComponent(made.export);
      link.download = String(made.name || "caracole.caracole");
      const once = el("span", "sync-once");
      // caracole serve sends the file once (GET /api/sync/export, then 404): the link after its first click says so,
      // never a download of nothing.
      let clicked = false;
      link.addEventListener("click", (e) => {
        if (!clicked) {
          clicked = true;
          return;
        }
        e.preventDefault();
        once.textContent = " · sent once already: Export again for another copy";
      });
      say(["Made ", link, typeof made.size === "number" ? " · " + W.size(made.size) : "", once], "done");
      partsBox.disabled = true;
      goAs("check", "Done");
      go.disabled = false;
      exported = true;
      link.click();  // the browser saves it; the phone hands it to its share sheet
    }, () => {
      if (mine !== turn) return;
      busy = false;
      say(UNREACHABLE, "failed");
      drawWhat();
    });
  };

  // --- import ----------------------------------------------------------------------------------------------------
  const sending = (have, size) => "Sending the file: " + W.sizeOf(have, size);
  const upload = (file) => {
    const mine = turn;
    flow = "import";
    source = { file };
    busy = true;
    drawWhat();
    say(sending(0, file.size), "running");
    send("sync/import/open", JSON.stringify({ size: file.size, name: file.name }), "application/json")
      .then((answer) => {
        const opened = answer.ok && objOf(answer.body) && typeof answer.body.import === "string" ? answer.body : null;
        if (mine !== turn) {  // cancelled while it was opened: let it go at once
          if (opened) dropFile(opened.import);
          return null;
        }
        if (!opened) {
          busy = false;
          say(refusal(answer), "failed");
          drawWhat();
          return null;
        }
        const id = opened.import;
        source.import = id;  // a Cancel from here drops it (letGo)
        const part = Math.max(1, Math.min(Number(opened.part) || PART_SIZE, PART_SIZE));
        let have = 0;
        const next = () => {
          if (mine !== turn) return null;
          if (have >= file.size) {
            compareFile(id, file);
            return null;
          }
          const end = Math.min(have + part, file.size);
          return send("sync/import/part?import=" + encodeURIComponent(id) + "&at=" + have, file.slice(have, end),
                      "application/octet-stream").then((sent_) => {
            if (mine !== turn) return null;
            if (!sent_.ok || !objOf(sent_.body) || typeof sent_.body.have !== "number") {
              busy = false;
              letGo();  // what it has of the file is of no use: dropped, so the file may be chosen again at once
              say(refusal(sent_), "failed");
              drawWhat();
              return null;
            }
            have = sent_.body.have;
            say(sending(have, file.size), "running");
            return next();
          });
        };
        return next();
      }).catch(() => {
        if (mine !== turn) return;
        busy = false;
        letGo();
        say(UNREACHABLE, "failed");
        drawWhat();
      });
  };
  if (fileInput) {
    fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file) return;
      fileInput.value = "";  // the same file may be chosen again
      if (following !== null || ended) {
        open("sync");
        return;
      }
      open("import", { file });
    });
  }

  // --- the Sync tab's panels (caracole serve's page) -------------------------------------------------------------
  if (panel) {
    const address = byId("sync-address");
    const said = byId("sync-said");  // why the tab can't read this caracole; Sync's sheet says the other's
    const last = byId("sync-last");
    const start = byId("sync-start");
    const exporting = byId("sync-export");
    const peers = byId("sync-peers");
    const form = byId("sync-with");
    const drawLast = () => {
      if (!address || !last) return;
      const where = address.value.trim();
      const known = listOf(me && me.peers).find((p) => p && p.address === where);
      last.textContent = known && known.synced_at ? "Last synced with " + String(known.name || where) + " "
        + caracoleSaid(known.synced_at) : where && me ? "Never synced with it" : "";
      if (start) start.disabled = !where;
    };
    const loadPanel = () => {
      loadMe().then((answer) => {
        if (!answer.ok) {
          if (said) {
            said.textContent = refusal(answer);
            said.dataset.tone = "failed";
          }
          return;
        }
        if (address && !address.value.trim() && typeof me.address === "string") address.value = me.address;
        if (peers) {
          peers.replaceChildren(...listOf(me.peers).filter((p) => objOf(p) && p.address).map((p) => {
            const option = el("option");
            option.value = String(p.address);
            if (p.name) option.label = String(p.name);
            return option;
          }));
        }
        drawLast();
      });
    };
    if (address) {
      address.addEventListener("input", drawLast);
    }
    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        if (start && !start.disabled) open("sync", { address: address.value.trim() });
      });
    }
    if (exporting) exporting.addEventListener("click", () => open("export"));
    // Choose a file: a button, so the keyboard reaches it as it does Export; the file input itself is hidden.
    const choose = byId("sync-choose");
    if (choose && fileInput) choose.addEventListener("click", () => fileInput.click());
    drawLast();
    document.addEventListener("caracole:tab", (e) => {
      if (e.detail && e.detail.name === "sync") loadPanel();
    });
    if (tabs && tabs.current() === "sync") loadPanel();
  }

  // --- the address -----------------------------------------------------------------------------------------------
  const FLOWS = ["sync", "export", "import"];
  const words = (hash) => {
    try {
      return new URLSearchParams(String(hash || "").replace(/^#/, ""));
    } catch (err) {
      return new URLSearchParams();
    }
  };
  // #sheet=sync, export or import: the sheet at that flow, the word taken out of the address once it is open;
  // #tab=sync on a page with no Sync tab (the phone's, where outcome.py's Compare again leads) is #sheet=sync.
  const addressed = (hash) => {
    const params = words(hash === undefined ? location.hash : hash);
    let asked = params.get("sheet");
    if (!asked && !panel && params.get("tab") === "sync") asked = "sync";
    if (FLOWS.indexOf(asked) < 0) return false;
    params.delete("sheet");
    params.delete("alone");
    if (!panel && params.get("tab") === "sync") params.delete("tab");
    try {
      history.replaceState(history.state, "", "#" + params.toString());
    } catch (err) {
      // Some browsers refuse this for local files: the sheet opens the same.
    }
    open(asked);
    return true;
  };
  window.addEventListener("hashchange", (e) => {  // its new address, whatever tabs.js made of it since
    const to = String(e.newURL || "");
    addressed(to.indexOf("#") >= 0 ? to.slice(to.indexOf("#")) : location.hash);
  });

  // A sync on its way as the page loads (a reload, a second tab, the phone's notification): followed, never another.
  const going = listOf(server.jobs).find((v) => objOf(v) && v.kind === "sync" && isActive(v));
  if (going) {
    sent = { compared: null, choices: new Map(), parts: PARTS.slice(), flow: "sync", sides: null, view: going };
    follow(going);
  }
  // The address the page was loaded with: tabs.js, before this script, has taken out a tab this page hasn't got.
  let first = location.hash;
  try {
    const loaded = performance.getEntriesByType("navigation")[0];
    if (loaded && typeof loaded.name === "string" && loaded.name.indexOf("#") >= 0) {
      first = loaded.name.slice(loaded.name.indexOf("#"));
    }
  } catch (err) {
    first = location.hash;
  }
  // Alone: asked by the address, or by the page before it in this tab (a reload under the sheet: a new form token,
  // the page shown again), which noted the flow it had open; the phone's page alone.
  let noted = null;
  if (!panel) {
    try {
      noted = sessionStorage.getItem(ALONE);
    } catch (err) {
      noted = null;  // no storage: the address alone
    }
    alone = words(first).get("alone") === "1" || noted !== null;
    if (alone) document.documentElement.classList.add("sheet-alone");
  }
  if (addressed(first)) return;
  if (alone) {
    if (going) open("sync");
    else if (FLOWS.indexOf(noted) >= 0) open(noted);  // the same flow again, from its start: a file chosen again
    else backToSettings();
  } else if (going && panel && tabs && tabs.current() === "sync") open("sync");
})();
