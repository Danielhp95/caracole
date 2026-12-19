// The Songbooks tab (songbook_section.py gives its data): the songbooks as lines, and the one opened as a set list.
// Served, each song can be dragged (or moved with ↑ and ↓ on its grip) or got now (Fetch), and a tap opens it as a card
// in the list: its sheet, where the songbook plays it (key, mode, capo, instrument: applied at once, sent once the taps
// settle), and Remove; the songbook gets its missing songs, a song from your library or the
// indexes (Add a song), another name, or deleted (its ⋯). Each is one form posted with fetch(), queued as a caracole
// songbook command; the songbook's status line says how it goes, a lookup's line its song's, and once a change, a
// lookup or a removal is over /jobs.json brings the songbooks as they are now (library.js tells: "caracole:songbooks").
// The file on disk shows them read-only, with the commands that change them. Every text is put in with textContent.
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const panel = byId("songbooks");
  const tabBooks = byId("tab-songbooks");
  const tabs = window.caracoleTabs || null;  // tabs.js: which tab shows
  let data;
  try {
    data = JSON.parse(byId("songs").textContent);
  } catch (err) {
    return;
  }
  if (!panel || !tabBooks || !tabs) return;
  const listOf = (value) => (Array.isArray(value) ? value : []);
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const button = (label, cls, onclick, aria) => {
    const b = el("button", cls, label);
    b.type = "button";
    if (aria) b.setAttribute("aria-label", aria);
    if (onclick) b.addEventListener("click", onclick);
    return b;
  };
  // Served by caracole serve (the data's ``server``), else the file on disk, or the Android app's copy of it.
  const server = data.server && typeof data.server === "object" ? data.server : null;
  const lib = window.caracoleLibrary || null;  // library.js: track a job, write a request's line
  const rows = window.caracole || null;  // rows.js, through library.js: a line
  const kit = typeof caracoleRows === "function" ? caracoleRows({}) : null;  // rows.js: its glyphs
  // A glyph in its square (card.css): a tile's or a row's.
  const icon = (name, cls) => {
    const box = el("span", cls || "row-ico");
    if (kit) box.appendChild(kit.glyph(name));
    return box;
  };
  const isActive = (view) => Boolean(view) && (view.state === "queued" || view.state === "running");
  const plural = (n, word) => n + " " + word + (Number(n) === 1 ? "" : "s");
  const shellQuote = (text) => "'" + String(text).replace(/'/g, "'\\''") + "'";
  // The names a command takes, each quoted, after "--" when one starts with "-" (-M-, an artist): caracole would
  // take it for an option ("No such option: -M"). caracole serve's own command lines always have it.
  const shellNames = (...names) => (names.some((n) => String(n).startsWith("-")) ? "-- " : "") +
    names.map(shellQuote).join(" ");
  const shelfOf = (value) => (value && typeof value === "object" ? value : {});
  let shelf = shelfOf(data.songbooks);
  const books = () => listOf(shelf.books).filter((b) => b && typeof b === "object");
  // A songbook Select was making whose make failed where it ran: songbooks.toml hasn't got it, and nothing deleted it.
  // It stays as it would have been, its line saying it couldn't be made and its status line why, until it is made
  // (under its name, or with the picks it gave back under another) or forgotten (``letGo``).
  const unmade = new Map();  // its name -> its book
  const withUnmade = (given) => {
    const named = new Set(listOf(given.books).map((b) => String(b && b.name)));
    for (const name of Array.from(unmade.keys())) if (named.has(name)) unmade.delete(name);
    return unmade.size ? Object.assign({}, given, { books: listOf(given.books).concat(Array.from(unmade.values())) })
      : given;
  };
  const songs = listOf(data.songs);
  // Whether a songbook offers to get a song of your library now (Get the missing songs now), as
  // songbook.songs_to_get has it: one with no sheet yet (no file of it is its sheet's), unless it is ignored.
  const gettable = (id) => {
    const s = songs.find((x) => x && Number(x.id) === Number(id));
    return Boolean(s) && s.status !== "ignored" && !listOf(s.files).some((f) => f && f.primary);
  };

  // --- the tab, and the address ---------------------------------------------------------------------------
  // #tab=songbooks shows it (tabs.js), and book=NAME the songbook open; the library's own words in the address stay.
  const state = { book: "" };
  try {
    state.book = new URLSearchParams(location.hash.slice(1)).get("book") || "";
  } catch (err) {
    // A malformed address: no songbook open.
  }
  const onBooks = () => tabs.current() === "songbooks";
  const save = () => {
    let params = new URLSearchParams();
    try {
      params = new URLSearchParams(location.hash.slice(1));
    } catch (err) {
      // A malformed address: the tab's words alone.
    }
    params.delete("book");
    if (onBooks() && state.book) params.set("book", state.book);
    try {
      history.replaceState(history.state, "", "#" + params.toString());
    } catch (err) {
      // Some browsers refuse this for local files: the page works the same.
    }
  };
  const showTab = (name) => tabs.show(name);
  document.addEventListener("caracole:tab", save);

  // --- the jobs it shows ---------------------------------------------------------------------------------
  const newest = new Map();  // a songbook's name -> the newest view of a change of it
  const lookupViews = new Map();  // job id -> the newest view of a lookup that a song added here waits for
  const songViews = new Map();  // song id -> the newest view of its lookup
  // The set list's lines of a lookup's song: by its id, and by its identity key where both have one, which an id
  // given again never shares (songs.id has no AUTOINCREMENT: once the newest song is removed, in another tab or by
  // caracole remove, the next one added gets its id, while a set list drawn before still has the removed one's).
  const songLines = (root, view) => Array.from(root.querySelectorAll('.set-line[data-song="' + Number(view.songId) +
    '"]')).filter((li) => !view.identity || !li.dataset.key || li.dataset.key === String(view.identity));
  const changes = new Map();  // job id -> the newest view of a songbook's change
  // A songbook's name -> the one a rename sent gives it: over its set list from the tap until the rename is over, so
  // that nothing beside it moves then.
  const renaming = new Map();
  const placed = new Map();  // job id -> the line that shows it (a song added, before the songbook has it)
  const namesOf = (view) => {
    const book = view && view.songbook && typeof view.songbook === "object" ? view.songbook : null;
    return book ? [String(book.name), book.after === null || book.after === undefined ? "" : String(book.after)] : [];
  };
  const busyBook = (name, but) => Array.from(changes.values())
    .some((v) => isActive(v) && v.id !== but && namesOf(v).indexOf(name) >= 0);
  const showLine = (p, view) => {
    if (lib) lib.showLine(p, view);
    else p.textContent = String(view && view.line && view.line.text || "");
  };
  const failed = (text) => ({ line: { tone: "failed", text } });
  const UNREACHABLE = "No answer from caracole serve. Is it running?";
  const failure = (reply) => (reply.body && reply.body.error) || "caracole serve answered " + reply.status +
    ". Reload the page.";
  const postTo = (path, body) => fetch(path, {
    method: "POST", body, headers: { Accept: "application/json" }, keepalive: true,  // sent though the page goes
  }).then((r) => r.json().catch(() => null).then((answer) => ({ ok: r.ok, status: r.status, body: answer })));
  const fields = (book, more) => {
    const body = new URLSearchParams({ csrf: String(server && server.csrf || ""), name: String(book) });
    for (const [k, v] of Object.entries(more || {})) {
      if (v !== undefined && v !== null && v !== "") body.set(k, String(v));
    }
    return body;
  };
  // A line under a set list's song, made the first time, as a song's in the library (library.js's progressIn).
  const lineIn = (item) => {
    let p = item.querySelector(":scope > .progress");
    if (!p) {
      p = el("p", "progress");
      p.setAttribute("role", "status");
      item.appendChild(p);
    }
    return p;
  };

  // --- the list of songbooks -------------------------------------------------------------------------------
  const inner = el("div", "books-in");
  const side = el("nav", "book-list");
  side.setAttribute("aria-label", "Songbooks");
  const lines = el("ul", "book-lines");
  const sideError = el("p", "sb-error");
  sideError.setAttribute("role", "alert");
  const sideEmpty = el("p", "hint book-none");
  const newBook = button(null, "card-row new-book", () => {
    showTab("library");
    document.dispatchEvent(new CustomEvent("caracole:new-songbook"));
  });
  newBook.append(icon("plus"), el("span", "row-name", "New songbook"));
  newBook.title = "Pick its songs in the library, then name it";
  const shelfBox = el("div", "card-rows book-shelf");
  shelfBox.append(lines, newBook);
  side.append(shelfBox, sideEmpty, sideError);
  inner.appendChild(side);
  panel.appendChild(inner);
  const wide = window.matchMedia ? window.matchMedia("(min-width: 900px)") : { matches: true };
  const openName = () => {
    const named = books().find((b) => b.name === state.book);
    if (named) return named.name;
    return wide.matches && books().length ? String(books()[0].name) : "";
  };
  // A songbook's counts, then its day (made, or not): the list draws them a line each.
  const metaOf = (b) => [[plural(Number(b.songs) || 0, "song"),
    Number(b.missing) ? b.missing + " without a sheet" : ""].filter(Boolean).join(" · "),
  b.changed ? "made " + caracoleDay(b.changed) : b.failed ? "not made" : b.pending ? "on its way" : "not made yet"];
  const gone = new Set();  // what a change left on the page, until your next click or key: nothing moves meanwhile
  const sweep = () => {
    if (!gone.size) return;
    for (const node of gone) node.remove();
    gone.clear();
    if (!book || !book.isConnected) draw();
  };
  document.addEventListener("pointerdown", sweep, true);
  document.addEventListener("keydown", sweep, true);
  const drawList = () => {
    const shownNow = new Map(Array.from(lines.children).map((li) => [li.dataset.book, li]));
    const open = openName();
    const kept = [];
    for (const b of books()) {
      const name = String(b.name);
      const li = shownNow.get(name) || el("li");
      shownNow.delete(name);
      li.dataset.book = name;
      li.classList.remove("gone");
      li.style.minHeight = "";
      const go = button(null, "book-line", () => openBook(name, true));
      go.dataset.book = name;
      // Its counts, then its day, a line each, read as one text: the separator is a screen reader's alone.
      const [counts, day] = metaOf(b);
      const meta = el("span", "book-meta");
      meta.append(el("span", "", counts), el("span", "visually-hidden", " · "), el("span", "", day));
      const words = el("span", "book-words");
      words.append(el("span", "book-name", name), meta);
      go.append(words, icon("chevron", "book-go"));
      if (name === open) go.setAttribute("aria-current", "true");
      const focused = li.contains(document.activeElement);
      li.replaceChildren(go);
      if (focused) go.focus({ preventScroll: true });
      kept.push(li);
    }
    for (const [name, li] of shownNow) {  // gone from songbooks.toml: says so where it was, until your next click
      if (!gone.has(li)) {
        const tall = li.getBoundingClientRect().height;  // as tall as it was: the lines under it stay where they were
        if (tall) li.style.minHeight = tall + "px";
        const left = el("p", "book-line gone");
        left.append(el("span", "book-name", name), el("span", "book-meta", "deleted"));
        li.replaceChildren(left);
        li.classList.add("gone");
        gone.add(li);
      }
      const at = Array.from(lines.children).indexOf(li);
      kept.splice(Math.min(at, kept.length), 0, li);
    }
    lines.replaceChildren(...kept);
    lines.hidden = !kept.length;
    newBook.hidden = !songs.length;  // its songs are picked in the library: with none, there is nothing to pick
    sideEmpty.textContent = books().length || shelf.error ? "" : !songs.length
      ? "No songbook yet. Your library has no songs to pick from: add one first."
      : "No songbook yet. + New songbook picks its songs from your library.";
    sideEmpty.hidden = !sideEmpty.textContent;
    sideError.textContent = shelf.error ? String(shelf.error) : "";
    sideError.hidden = !shelf.error;
    const count = tabBooks.querySelector(".n");
    if (count) count.textContent = books().length ? String(books().length) : "";
  };

  // --- the songbook opened: a set list ----------------------------------------------------------------------
  let book = null;  // its article
  let bookName = "";
  let status = null;  // its status line, which says how its changes go
  const said = el("p", "visually-hidden set-said");  // where a song moved, for a screen reader
  said.setAttribute("aria-live", "polite");
  const keys = listOf(shelf.keys);
  const modes = listOf(shelf.modes);
  const capoMax = Number(shelf.capoMax) || 11;
  // The viewer's instruments, each [id, name, whether it takes a capo], and for one that comes in several (a
  // whistle) its variants, [[id, name], …], and its default's id: on one that takes none, the key is the key the song
  // sounds in (the data's ``at.sounds``), and the capo menu is off.
  const instruments = listOf(shelf.instruments).filter((i) => Array.isArray(i) && i.length >= 3);
  const variantsOf = (id) => {
    const found = instruments.find((i) => String(i[0]) === id);
    return found && Array.isArray(found[3]) ? found[3].filter((v) => Array.isArray(v) && v.length >= 2) : [];
  };
  const takesCapo = (id) => {
    const found = instruments.find((i) => String(i[0]) === id);
    return !found || found[2] !== false;
  };
  const titleOf = (text) => String(text).charAt(0).toUpperCase() + String(text).slice(1);
  // The songbook locked while a change of it waits or runs: each control it disables is marked (``sbLocked``), and
  // unlocked, only those come back, so one off for its own reason (a capo on the piano, a pending line's) stays off.
  const lockBook = (on) => {
    if (!book || book.classList.contains("sb-busy") === on) return;
    book.classList.toggle("sb-busy", on);
    for (const control of book.querySelectorAll("button, input, select")) {
      if (control.closest(".add-song") || control.classList.contains("book-back")
          || control.classList.contains("book-forget")) continue;
      if (on && !control.disabled) {
        control.disabled = true;
        control.dataset.sbLocked = "1";
      } else if (!on && control.dataset.sbLocked) {
        control.disabled = false;
        delete control.dataset.sbLocked;
      }
    }
  };
  // A control the page would enable again: while the songbook is locked, it waits for the lock to end.
  const enable = (control) => {
    if (book && book.contains(control) && book.classList.contains("sb-busy")) control.dataset.sbLocked = "1";
    else control.disabled = false;
  };
  const lineOf = (ev) => ev.currentTarget.closest(".set-line");  // a line drawn again keeps its element
  // A song's Guitar Pro mark, after its title (the data's ``guitar``): a set list is a playlist too. A Guitar Pro or
  // Power Tab file caracole keeps is a guitar drawn solid: served, it opens caracole serve's Guitar Pro page (with
  // alphaTab there); else, and on the file on disk, it downloads the file under the song's name, as the library's line
  // does. The guitar is body.html's #guitar-glyph, an SVG the HTML parser made (a body, its sound hole and bridge, a
  // neck and a headstock), cloned: no namespace to name, nothing parsed here.
  const glyph = byId("guitar-glyph");
  const guitarGlyph = () => (glyph && glyph.content && glyph.content.firstElementChild
    ? glyph.content.firstElementChild.cloneNode(true) : el("span", null, "GP"));
  const relativeHref = (href) => (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith("/") ? "#" : href);
  const guitarMark = (e) => {
    const g = e.guitar && typeof e.guitar === "object" ? e.guitar : null;
    const href = g && g.kind === "file" && typeof g.href === "string" ? g.href : "";
    if (!href) return null;
    const song = String(e.title || "");
    const a = el("a", "set-gp");
    const page = server && server.guitar && typeof g.page === "string" && g.page ? g.page : "";
    const file = typeof g.download === "string" && g.download ? g.download : song;
    a.href = relativeHref(page || href);
    if (!page && typeof g.download === "string" && g.download) a.setAttribute("download", g.download);
    a.setAttribute("aria-label", "Guitar Pro tab " + file + (page ? ": open" : ": download"));
    a.title = page ? "Open the Guitar Pro tab" : "Download " + file;
    a.appendChild(guitarGlyph());
    return a;
  };
  // Where a song plays, as its line says it: its key, short ("Am", "G Dorian"), then under it what else there is to say
  // ("capo 2 · piano"); in the accent where the songbook sets it.
  const shortKey = (words) => words.replace(/ Minor$/, "m").replace(/ Major$/, "");
  const playsMark = (e) => {
    const [first, ...rest] = wordsOf(e).split(", ");
    const mark = el("span", "plays" + (nowOf(e).own ? "" : " set"));
    mark.appendChild(el("span", "plays-key", shortKey(first)));
    if (rest.length) mark.appendChild(el("span", "plays-more", rest.join(" · ")));
    mark.title = nowOf(e).own ? "The song's own key" : "Where this songbook plays it";
    return mark;
  };
  // A song's line: its grip, its place, its artist over its title, its key at the end. Served, the title is a button as
  // wide as the line, which opens the song as a card (``toggle``); on the file, a link to its sheet.
  const setLine = (e, total, readOnly) => {
    const title = String(e.title || "");
    const li = el("li", "set-line");
    li.dataset.entry = String(e.entry || "");
    li.dataset.key = String(e.key || "");
    if (e.id !== null && e.id !== undefined) li.dataset.song = String(e.id);
    if (e.pending) li.classList.add("pending");
    const head = el("div", "set-head");
    if (!readOnly) {
      const grip = button(null, "grip", null, "Move " + title + ", " + e.n + " of " + total +
        ": drag, or press ↑ or ↓");
      grip.title = "Drag it, or press ↑ or ↓";
      const dots = el("span", null, "⠿");
      dots.setAttribute("aria-hidden", "true");
      grip.appendChild(dots);
      if (e.pending) grip.disabled = true;
      head.appendChild(grip);
    }
    head.appendChild(el("span", "set-n", e.n));
    const words = el("div", "set-words");
    const over = el("div", "set-over");
    over.appendChild(el("span", "set-by", e.artist || ""));
    if (e.missing) over.appendChild(el("span", "set-missing", titleOf(e.missing)));
    const heading = el("h3");
    heading.title = title;
    // Its title opens its sheet; the rest of its row, its card.
    const name = e.href && !e.pending ? el("a", "set-title", title) : el("span", "set-title", title);
    if (name.tagName === "A") name.href = relativeHref(String(e.href));
    heading.appendChild(name);
    words.append(over, heading);
    head.appendChild(words);
    if (!readOnly && !e.pending) {
      const open = button("", "set-open", (ev) => toggle(lineOf(ev)), title + (e.artist ? " by " + e.artist : "") +
        (e.plays ? ", plays in " + wordsOf(e) + (nowOf(e).own ? ", its own key" : " here") : "") +
        (e.missing ? ", " + e.missing : "") + (e.at ? ": change" : ": open"));
      open.setAttribute("aria-expanded", "false");
      head.appendChild(open);
    }
    const gp = guitarMark(e);
    if (gp) head.appendChild(gp);
    if (e.get && server && !readOnly) {
      const get = button("Fetch", "btn small set-get", (ev) => getOne(lineOf(ev), e), "Fetch " + title);
      get.title = "Fetches it, as caracole get does, then remakes the songbook";
      head.appendChild(get);
    }
    const slot = el("span", "set-plays");
    if (e.plays) slot.appendChild(playsMark(e));
    else if (e.pending) slot.appendChild(el("span", "plays pending", "…"));
    head.appendChild(slot);
    if (!readOnly && !e.pending) head.appendChild(icon("chevron", "set-fold"));
    li.appendChild(head);
    return li;
  };
  // A line drawn again as fresh where it is: its own request line kept (a live region, read out to the last), its card
  // open still, what its controls say drawn again in place (a tap under way lands), the
  // focus kept on what had it (the grip after ↑, say).
  const refill = (old, fresh) => {
    const head = old.querySelector(":scope > .set-head");
    const at = document.activeElement;
    const focused = head && head.contains(at) ? at.classList[0] : "";
    const open = old.classList.contains("open");
    const again = fresh.querySelector(":scope > .set-head");
    if (head) head.replaceWith(again);
    else old.prepend(again);
    old.className = fresh.className;
    for (const name of Object.keys(old.dataset)) delete old.dataset[name];
    Object.assign(old.dataset, fresh.dataset);
    if (open) openCard(old);
    if (focused) {
      const control = old.querySelector("." + focused);
      const kept = old.querySelector(":scope > .progress");
      if (control && !control.disabled) control.focus({ preventScroll: true });
      else if (kept && lib) lib.focusOn(kept);
    }
    return old;
  };
  const renumber = () => {
    if (!book) return;
    const shown = Array.from(book.querySelectorAll(".set > .set-line:not(.gone)"));
    shown.forEach((li, i) => {
      const n = li.querySelector(".set-n");
      if (n && n.textContent !== String(i + 1)) n.textContent = String(i + 1);
      const grip = li.querySelector(".grip");
      const title = li.querySelector("h3") ? li.querySelector("h3").textContent : "";
      if (grip) grip.setAttribute("aria-label", "Move " + title + ", " + (i + 1) + " of " + shown.length +
        ": drag, or press ↑ or ↓");
    });
  };
  let moving = 0;  // a drag, or ↑ and ↓ waiting to be sent: the set list isn't drawn again under it
  const drawSet = (b, readOnly) => {
    const list = book.querySelector(".set");
    const entries = listOf(b.set).filter((e) => e && typeof e === "object");
    const before = Array.from(list.children);
    const byEntry = new Map(before.filter((li) => !li.classList.contains("gone")).map((li) => [li.dataset.entry, li]));
    const byKey = new Map(before.filter((li) => li.classList.contains("pending")).map((li) => [li.dataset.key, li]));
    const final = entries.map((e) => {
      const fresh = setLine(e, entries.length, readOnly);
      const was = byEntry.get(String(e.entry)) || (e.key ? byKey.get(String(e.key)) : null);
      if (!was) return fresh;
      byEntry.delete(was.dataset.entry);
      return refill(was, fresh);
    });
    for (const li of byEntry.values()) {  // taken out: it says so where it was, until your next click or key
      if (!gone.has(li)) {
        const left = el("div", "set-head");
        left.appendChild(el("h3", null, li.querySelector("h3") ? li.querySelector("h3").textContent : ""));
        const kept = li.querySelector(":scope > .progress");
        left.appendChild(el("span", "set-gone", li.classList.contains("pending") ? "Not added" : "Taken out"));
        li.replaceChildren(left);
        if (kept) li.appendChild(kept);
        li.className = "set-line gone";
        gone.add(li);
      }
      final.splice(Math.min(before.indexOf(li), final.length), 0, li);
    }
    for (const li of before) if (gone.has(li) && final.indexOf(li) < 0) final.splice(before.indexOf(li), 0, li);
    list.replaceChildren(...final);
    for (const view of songViews.values()) {  // a lookup's line, on its song's line
      for (const li of songLines(list, view)) showLine(lineIn(li), view);
    }
    renumber();
  };
  const fileCommands = (b) => {
    const first = listOf(b.set)[0];
    const song = first ? String(first.entry) : "ARTIST - TITLE";
    const setting = "--key G --mode dorian --capo 0";  // before "--", when the names need it
    const names = shellNames(b.name, song);
    const box = el("div", "book-commands");
    box.appendChild(el("p", "hint", "This page changes nothing. Where caracole runs, these do (or edit songbooks.toml):"));
    const list = el("ul", "commands");
    for (const [what, command] of [
      ["Add a song", "caracole songbook add " + shellNames(b.name, "ARTIST - TITLE")],
      ["Move a song", "caracole songbook move " + names + " 2"],
      ["Play it elsewhere", "caracole songbook set " +
        (names.startsWith("--") ? setting + " " + names : names + " " + setting)],
      ["Take it out", "caracole songbook remove " + names],
      ["Rename it", "caracole songbook rename " + shellNames(b.name, "NEW NAME")],
      ["Delete it", "caracole songbook delete " + shellNames(b.name)],
    ]) {
      const item = el("li");
      item.append(el("span", "command-what", what), el("code", null, command));
      list.appendChild(item);
    }
    box.appendChild(list);
    return box;
  };
  // A file of the songbook's, a tile: its glyph and its name ("Phone page" is Phone there, whole to a screen reader).
  const FILE_GLYPHS = { "Phone page": "phone", ChordPro: "download" };
  const fileTile = (tag, label) => {
    const tile = el(tag, "tile file-tile");
    const short = label === "Phone page" ? "Phone" : label;
    if (short !== label) tile.setAttribute("aria-label", label);
    tile.append(icon(FILE_GLYPHS[label] || "sheet", "tile-ico"), el("span", "tile-name", short));
    return tile;
  };
  const drawFiles = (b, readOnly) => {
    const row = book.querySelector(".book-files");
    const links = listOf(b.files).filter((f) => f && typeof f === "object").map((f) => {
      const a = fileTile("a", String(f.label));
      a.href = relativeHref(String(f.href));
      return a;
    });
    // On its way (Select's make): the files it will have, and its button to get the songs without a sheet, there
    // already, not to be used until it is made, so that nothing under them moves then.
    const coming = Boolean(b.pending) && !b.failed && !links.length && listOf(shelf.fileLabels).length > 0;
    const soon = (label) => {
      const go = fileTile("button", label);
      go.type = "button";
      go.disabled = true;
      go.title = "Its files come once it's made.";
      return go;
    };
    const parts = links.length ? links : coming ? listOf(shelf.fileLabels).map((label) => soon(String(label)))
      : [el("p", "hint", b.failed ? "Not made. + New songbook makes it again."
        : b.pending ? "Its files come once it's made."
        : "Not made yet: caracole render or caracole songbook render makes its files.")];
    if (b.failed && !links.length) {
      const name = b.name;
      parts.push(button("Forget", "btn small book-forget", () => {
        letGo(name);
        const li = Array.from(lines.children).find((x) => x.dataset.book === name);
        if (li) li.remove();  // gone at your tap: nothing says so where it was
        if (state.book === name) {
          state.book = "";
          save();
        }
        draw();
        const line = lines.querySelector("button.book-line");
        (line || newBook).focus({ preventScroll: true });
      }, "Forget " + name + ": take it off the page"));
    }
    // Fetch the missing songs from two of them: one is its own line's Get it alone (one way each, the owner's ask of
    // 2026-12-01).
    const toGet = listOf(b.set).filter((e) => e && (coming ? e.pending && gettable(e.id) : e.get)).length;
    const was = row.querySelector("form.get-missing");
    if (toGet < 2 && was && !gone.has(was)) {  // one or none left to get: its room kept until your next click or key
      was.classList.add("spent");
      for (const control of was.querySelectorAll("button")) control.disabled = true;
      gone.add(was);
    }
    if (was && gone.has(was)) parts.push(was);
    if (toGet >= 2 && server && !readOnly) {
      const go = el("button", "card-row");
      go.append(icon("download"), el("span", "row-name", "Fetch the " + toGet + " missing songs"));
      if (coming) {
        const box = el("div", "get-missing card-rows");  // as the form will hold it
        go.type = "button";
        go.disabled = true;
        box.appendChild(go);
        parts.push(box);
      } else {
        const form = el("form", "get-missing card-rows");
        form.method = "post";
        form.setAttribute("action", "/songbook/get");
        go.type = "submit";
        go.title = "Fetches each, as caracole get does, then remakes the songbook";
        form.appendChild(go);
        parts.push(form);
      }
    }
    row.replaceChildren(...parts);
  };
  const moreForms = (name) => {
    const more = el("div", "book-more card-rows");
    more.id = "book-more";
    more.hidden = true;
    const rename = el("form", "book-rename");
    rename.method = "post";
    rename.setAttribute("action", "/songbook/rename");
    const label = el("label", "f", "New name");
    const input = el("input");
    input.name = "new";
    input.required = true;
    input.maxLength = 80;
    input.autocomplete = "off";
    input.value = name;
    label.appendChild(input);
    const go = el("button", "btn small", "Rename");
    go.type = "submit";
    rename.append(label, go);
    const del = el("form", "book-delete");
    del.method = "post";
    del.setAttribute("action", "/songbook/delete");
    const sure = el("label", "sb-sure");
    const box = el("input");
    box.type = "checkbox";
    box.required = true;
    sure.append(box, document.createTextNode(" Delete it and the files we made of it"));
    const drop = el("button", "btn small drop", "Delete songbook");
    drop.type = "submit";
    del.append(sure, drop);
    more.append(rename, del);
    return more;
  };
  const openBook = (name, focus) => {
    flush();
    sweep();
    state.book = name;
    save();
    draw();
    if (focus && book) {
      const heading = book.querySelector("h2");
      heading.focus({ preventScroll: true });
      if (!wide.matches) panel.scrollIntoView({ block: "start" });
    }
  };
  const draw = () => {
    drawList();
    const name = openName();
    const b = books().find((x) => x.name === name) || null;
    const readOnly = !server;
    inner.classList.toggle("has-book", Boolean(b) && Boolean(state.book || wide.matches));
    if (!b) {
      if (book && !gone.has(book)) book.remove();
      if (book && !book.isConnected) book = null;
      return;
    }
    if (book && bookName !== b.name && !gone.has(book)) {
      book.remove();
      book = null;
    }
    if (!book || !book.isConnected) {
      book = el("article", "book" + (readOnly ? " read-only" : ""));
      book.setAttribute("aria-labelledby", "book-title");
      const back = button(null, "book-tool book-back", () => {
        flush();
        const was = state.book;
        state.book = "";
        save();
        draw();
        const line = lines.querySelector('.book-line[data-book="' + CSS.escape(was) + '"]');
        if (line) line.focus({ preventScroll: true });
      }, "Songbooks");
      back.title = "Songbooks";
      back.appendChild(icon("chevron", "back-ico"));
      const head = el("header", "book-head");
      const titles = el("div", "book-titles");
      const h2 = el("h2");
      h2.id = "book-title";
      h2.tabIndex = -1;
      titles.append(h2, el("p", "book-meta"));
      head.append(back, titles);
      const more = readOnly ? null : moreForms(b.name);
      if (more) {
        const opens = button(null, "book-tool book-more-open", () => {
          more.hidden = !more.hidden;
          opens.setAttribute("aria-expanded", String(!more.hidden));
        }, "Rename or delete");
        opens.title = "Rename or delete";
        opens.setAttribute("aria-expanded", "false");
        opens.setAttribute("aria-controls", more.id);
        const dots = el("span", null, "⋯");
        dots.setAttribute("aria-hidden", "true");
        opens.appendChild(dots);
        head.appendChild(opens);
      }
      status = el("p", "progress book-status");
      status.setAttribute("role", "status");
      const files = el("div", "book-files");
      const set = el("ol", "set");
      set.setAttribute("aria-label", "Its songs, in order");
      book.append(head, status);
      if (more) book.appendChild(more);
      book.append(files, set, said);
      book.appendChild(readOnly ? fileCommands(b) : addSong());
      inner.appendChild(book);
      bookName = b.name;
      const view = newest.get(b.name);
      if (view) showLine(status, view);
      lockBook(locked(b.name));
    }
    bookName = b.name;
    book.dataset.songbook = b.name;
    showTitle(b.name);
    book.querySelector(".book-meta").textContent = metaOf(b).join(" · ");
    drawFiles(b, readOnly);
    if (!moving) drawSet(b, readOnly);
    const adder = book.querySelector(".add-song");
    if (adder) adder.hidden = Boolean(b.failed);
    if (b.failed) lockBook(true);
    const rename = book.querySelector(".book-rename input[name=new]");
    if (rename && document.activeElement !== rename) rename.value = b.name;
  };
  const showTitle = (name) => {
    const h2 = book && book.querySelector("h2");
    const title = renaming.get(name) || name;
    if (h2 && h2.textContent !== title) h2.textContent = title;
  };
  // A rename or a deletion waits: the songbook's controls wait with it (a form sent meanwhile would name it wrong).
  const busyFor = (name) => Array.from(changes.values()).some((v) => isActive(v) && namesOf(v).indexOf(name) >= 0 &&
    v.songbook && (v.songbook.action === "rename" || v.songbook.action === "delete"));
  const locked = (name) => busyFor(name) || unmade.has(name);  // or never made: nothing in it to change
  // A songbook whose make failed, off the page: made again, or forgotten (its Forget it).
  const letGo = (name) => {
    if (!unmade.delete(name)) return;
    shelf = Object.assign({}, shelf, { books: books().filter((x) => x.name !== name) });
    if (book && bookName === name) {
      book.remove();
      book = null;
    }
  };

  // --- the songbook's changes -------------------------------------------------------------------------------------
  // A change posted; ``spot``, a line it shows on as well (a set list's song, an Add a song result).
  const change = (path, body, spot, lookups) => {
    const name = bookName;
    if (status) showLine(status, { line: { tone: "queued", text: "Sending…" } });
    if (spot) showLine(lineIn(spot), { line: { tone: "queued", text: "Sending…" } });
    return postTo(path, body).then((reply) => {
      const view = reply.ok && reply.body && reply.body.job;
      if (!view || typeof view !== "object") {
        if (status && bookName === name) showLine(status, failed(failure(reply)));
        if (spot) showLine(lineIn(spot), failed(failure(reply)));
        return null;
      }
      follow(view);
      for (const each of listOf(reply.body.jobs)) {  // its lookups: each on its song's line, not in the corner's list
        if (!each || typeof each !== "object") continue;
        if (lookups) lookups(each);
        if (lib) lib.track(each, { quiet: true });
      }
      return view;
    }, () => {
      if (status && bookName === name) showLine(status, failed(UNREACHABLE));
      if (spot) showLine(lineIn(spot), failed(UNREACHABLE));
      return null;
    });
  };
  const follow = (view) => {
    changes.set(Number(view.id), view);
    for (const n of namesOf(view)) if (n) newest.set(n, view);
    if (lib) lib.track(view);
    shown(view);
  };
  const shown = (view) => {
    if (view.kind === "songbook") {
      changes.set(Number(view.id), view);
      const names = namesOf(view);
      for (const n of names) if (n) newest.set(n, view);
      if (book && status && names.indexOf(bookName) >= 0) showLine(status, view);
      if (book && names.indexOf(bookName) >= 0) lockBook(locked(bookName));
      const spot = placed.get(Number(view.id));
      // A song new to the library has its lookup's line there until that is over, then the songbook's change's.
      const lookup = spot ? lookupViews.get(Number(spot.dataset.lookup)) : null;
      const looking = lookup && (lookup.state === "queued" || lookup.state === "running");
      if (spot && spot.isConnected && !looking) showLine(lineIn(spot), view);
      const asked = Array.from(asks.values()).find((a) => a.job === Number(view.id));
      if (asked && !isActive(view)) {
        if (view.state !== "done") unset(asked, view);
        else if (!view.songbooks) over(asked);  // else once the songbooks it brings are the page's (below)
      }
    } else if (view.kind === "song") {
      const spot = placed.get(Number(view.id));
      if (spot) {  // a song added here: its line, even before the lookup has found the song (no songId yet)
        spot.dataset.lookup = String(Number(view.id));
        lookupViews.set(Number(view.id), view);
      }
      if (view.songId !== null && view.songId !== undefined) {
        songViews.set(Number(view.songId), view);
        if (book) for (const li of songLines(book, view)) showLine(lineIn(li), view);
      }
      if (spot && spot.isConnected) showLine(lineIn(spot), view);
    }
  };
  document.addEventListener("caracole:job", (e) => {
    const view = e.detail;
    if (view && typeof view === "object") shown(view);
  });
  // A song gone from the library, removed on the page or elsewhere (library.js): Add a song offers it no more, as its
  // id may come back with the next song added (songs.id has no AUTOINCREMENT).
  document.addEventListener("caracole:gone", (e) => {
    const s = songs.find((x) => x && Number(x.id) === Number(e.detail && e.detail.id));
    if (s) s.status = "removed";
  });
  document.addEventListener("caracole:songbooks", (e) => {
    const detail = e.detail && typeof e.detail === "object" ? e.detail : {};
    const before = books();
    shelf = shelfOf(detail.songbooks);
    const view = detail.view && typeof detail.view === "object" ? detail.view : null;
    const [was, after] = view ? namesOf(view) : ["", ""];
    if (view && view.songbook && view.songbook.action === "rename" && !isActive(view)) renaming.delete(was);
    if (view && view.state === "failed" && view.songbook && view.songbook.action === "make") {
      const b = before.find((x) => x.name === was && x.pending);
      if (b && !books().some((x) => x.name === was)) {  // never made, not deleted; the Select bar gets its ticks back
        unmade.set(was, Object.assign(b, { failed: true }));
        const why = String(view.line && view.line.text || "");
        document.dispatchEvent(new CustomEvent("caracole:unmade", { detail: {
          name: was, songs: listOf(b.set).map((x) => x && x.id).filter((id) => id !== null && id !== undefined),
          error: "“" + was + "” wasn't made" + (why ? ": " + why : ".") } }));
      }
    }
    shelf = withUnmade(shelf);
    const asked = view && Array.from(asks.values()).find((a) => a.job === Number(view.id));
    if (asked) (view.state === "done" ? over : (a) => unset(a, view))(asked);
    if (view && view.state === "done" && view.songbook) {
      if (view.songbook.action === "rename") {  // its line in the list, where it was, under its new name
        const li = Array.from(lines.children).find((x) => x.dataset.book === was);
        if (li) li.dataset.book = after;
      }
      if (view.songbook.action === "rename" && bookName === was) {  // the songbook open, under its new name
        if (state.book === was) {
          state.book = after;
          save();
        }
        bookName = after;
      }
      if (view.songbook.action === "delete" && bookName === was && book) {  // says Deleted where it was
        state.book = "";
        save();
        // As tall as it was, its way back's room kept: nothing on the screen moves until your next click or key.
        const tall = book.getBoundingClientRect().height;
        if (tall) book.style.minHeight = tall + "px";
        const back = book.querySelector(".book-back");
        if (back) back.style.visibility = "hidden";
        for (const part of book.querySelectorAll(".book-files, .set, .add-song, .book-more, .book-more-open")) part.remove();
        if (status) showLine(status, view);
        book.classList.add("gone");
        gone.add(book);
        book = null;
        drawList();
        return;
      }
    }
    if (book && view && busyBook(bookName, view.id)) {  // another change of it still on its way: once it is over
      drawList();
      return;
    }
    draw();
  });

  // Each song's controls.
  const takeOut = (li, e) => {
    const asked = asks.get(askKey(bookName, e.entry));
    if (asked) {  // a change of where it plays, not sent yet: gone with it
      clearTimeout(asked.timer);
      asks.delete(askKey(asked.book, asked.entry));
    }
    li.classList.add("leaving");
    change("/songbook/remove", fields(bookName, { song: e.entry })).then((view) => {
      if (!view) li.classList.remove("leaving");
    });
  };
  const getOne = (li, e) => {
    const go = li.querySelector(".set-get");
    if (go) go.disabled = true;
    // by its id and its identity key, so that an id another song has since the page was made gets nothing
    change("/songbook/get", fields(bookName, { song: e.id, identity: e.key || "" }), li, null).then((view) => {
      if (!view && go) go.disabled = false;
    });
  };
  // --- a song's card: where the songbook plays it ---------------------------------------------------------------
  // A change of its key, mode, capo or instrument shows at once, here and on its line, and is sent a moment after the
  // last tap (``SETTLE``), so that + + + + is one command: an ask, one a song. While its command waits or runs, what is
  // tapped meanwhile waits for its end and goes as one more. Over, the song says what the songbook has; failed, why, on
  // its line, and what it had.
  const SETTLE = 700;
  const asks = new Map();  // a songbook and its entry -> {book, entry, at, own, timer, sending, job, again, turn}
  const askKey = (name, entry) => String(name) + "\x1f" + String(entry);
  const entryIn = (name, entry) => listOf((books().find((b) => b.name === name) || {}).set)
    .find((e) => e && String(e.entry) === String(entry)) || null;
  const entryOf = (li) => entryIn(bookName, li.dataset.entry);
  const lineFor = (a) => (book && bookName === a.book ? Array.from(book.querySelectorAll(".set > .set-line:not(.gone)"))
    .find((li) => li.dataset.entry === a.entry) || null : null);
  // Where the song plays as the page shows it: what was asked last, else what the songbook has.
  const nowOf = (e) => {
    const a = asks.get(askKey(bookName, e.entry));
    return a ? { at: a.at, own: a.own } : { at: e.at, own: Boolean(e.own) };
  };
  // A key's name as the chord sheets spell it in its mode (viewer/theory.py _spelling's tonic): G# minor, Ab major.
  const LETTERS = "CDEFGAB";
  const NATURAL = [0, 2, 4, 5, 7, 9, 11];
  const keyWords = (tonic, mode) => {
    const degree = Math.max(0, modes.findIndex((m) => String(m[0]) === mode));
    const major = "CDDEEFFGAABB"[(tonic - NATURAL[degree] + 12) % 12];  // its relative major's letter
    const letter = (LETTERS.indexOf(major) + degree) % 7;
    const accidental = ((tonic - NATURAL[letter] + 18) % 12) - 6;
    const spelt = LETTERS[letter] + (accidental > 0 ? "#" : "b").repeat(Math.abs(accidental));
    const name = { "E#": "F", "B#": "C", Fb: "E", Cb: "B" }[spelt] || spelt;
    return name + " " + String((modes[degree] || [])[1] || "");
  };
  // Where it plays in words, as the songbook's data says it ("E Minor, capo 2", "A Major, piano").
  const wordsOf = (e) => {
    const a = asks.get(askKey(bookName, e.entry));
    if (!a) return String(e.plays || "");
    if (a.own && e.home) return String(e.home.plays || "");
    const at = a.at;
    const said = [at.tonic === null ? String(e.plays || "").split(", ")[0] : keyWords(at.tonic, at.mode)];
    if (takesCapo(at.inst) && at.capo) said.push("capo " + at.capo);
    if (at.inst !== "guitar") {
      const name = String((instruments.find((i) => String(i[0]) === at.inst) || [])[1] || "");
      const variant = variantsOf(at.inst).find((v) => String(v[0]) === at.variant);
      said.push(name.charAt(0).toLowerCase() + name.slice(1) + (variant ? " " + variant[1] : ""));
    }
    return said.join(", ");
  };
  // Its line and its card, drawn again from where it plays now.
  const repaint = (li) => {
    const e = li && entryOf(li);
    if (e) refill(li, setLine(Object.assign({}, e, { n: places().indexOf(li) + 1 }), places().length, !server));
  };
  const failedHere = new WeakSet();  // the lines that say a change of where they play failed
  const clearFailed = (li) => {
    if (!li || !failedHere.delete(li)) return;
    const line = li.querySelector(":scope > .progress");
    if (line) line.remove();
  };
  const dropAsk = (a) => {
    clearTimeout(a.timer);
    asks.delete(askKey(a.book, a.entry));
    repaint(lineFor(a));
  };
  // Its command is over: what was tapped meanwhile goes now; with nothing more, the song is as the songbook has it.
  const over = (a) => {
    a.job = null;
    a.sending = false;
    if (a.timer) return;
    if (a.again) settle(a);
    else dropAsk(a);
  };
  const unset = (a, view) => {
    const li = lineFor(a);
    if (li && !a.timer && !a.again) {
      showLine(lineIn(li), view);
      failedHere.add(li);
    }
    over(a);
  };
  // What was asked sent, unless it is what the songbook has; ``leaving``, the page or the songbook is left: sent now,
  // whatever runs.
  const settle = (a, leaving) => {
    clearTimeout(a.timer);
    a.timer = 0;
    const going = a.sending || a.job !== null;
    if (going && !leaving) {
      a.again = true;
      return;
    }
    a.again = false;
    const e = entryIn(a.book, a.entry);
    if (!e || !e.at) {
      dropAsk(a);
      return;
    }
    const at = a.at, has = e.at;
    const otherInstrument = at.inst !== has.inst || (at.variant || "") !== (has.variant || "");
    const same = a.own ? Boolean(e.own)
      : !otherInstrument && at.tonic === has.tonic && at.mode === has.mode && at.capo === has.capo;
    if (same && !going) {
      dropAsk(a);
      return;
    }
    const said = { song: a.entry };
    if (a.own) {
      said.clear = "1";
    } else {
      if (at.tonic !== null) Object.assign(said, { key: keys[at.tonic], mode: at.mode });
      if (takesCapo(at.inst)) said.capo = at.capo;
      // An instrument only once it or its variant changes, and the variant with it then, none for Default (the
      // instrument alone names none: the player's own)
      if (otherInstrument || going) Object.assign(said, { instrument: at.inst, variant: at.variant || "" });
    }
    a.sending = true;
    a.turn += 1;
    const turn = a.turn;
    change("/songbook/set", fields(a.book, said)).then((view) => {
      if (a.turn !== turn || asks.get(askKey(a.book, a.entry)) !== a) return;
      a.sending = false;
      if (view) a.job = Number(view.id);
      else unset(a, { line: { tone: "failed", text: status ? status.textContent : UNREACHABLE } });
    });
  };
  const flush = () => {
    for (const a of Array.from(asks.values())) if (a.timer || a.again) settle(a, true);
  };
  window.addEventListener("pagehide", flush);
  // A song's card asks for another place to play it: ``move`` changes it (its ``at``), or says its own (true).
  const ask = (li, move) => {
    const e = entryOf(li);
    if (!e || !e.at) return;
    const key = askKey(bookName, e.entry);
    const a = asks.get(key) || { book: bookName, entry: String(e.entry), at: Object.assign({}, e.at), own: Boolean(e.own),
      timer: 0, sending: false, job: null, again: false, turn: 0 };
    asks.set(key, a);
    a.own = move(a.at, e) === true;
    if (a.own) a.at = Object.assign({}, e.own ? e.at : (e.home && e.home.at) || e.at);
    clearTimeout(a.timer);
    a.timer = setTimeout(() => settle(a), SETTLE);
    clearFailed(li);
    repaint(li);
    said.textContent = String(e.title || "") + ": " + wordsOf(e);
  };
  // Another instrument: one with no capo plays the key the song sounds in; back on one that takes a capo before that was
  // sent, the capo it had, else none, in the key it sounds in.
  const toInstrument = (at, id) => {
    const had = takesCapo(at.inst), has = takesCapo(id);
    if (had && !has) {
      at.shapes = { sounds: at.tonic === null ? null : (at.tonic + at.capo) % 12, capo: at.capo };
      at.tonic = at.shapes.sounds;
      at.capo = 0;
    } else if (!had && has && at.shapes && at.shapes.sounds === at.tonic) {
      at.capo = at.shapes.capo;
      if (at.tonic !== null) at.tonic = (at.tonic - at.capo + 12) % 12;
    }
    if (id !== at.inst) at.variant = "";
    at.inst = id;
  };
  // A row of the card: its name (and a muted line under it), then its control.
  const row = (name, under, ...controls) => {
    const box = el("div", "set-row");
    const words = el("span", "tile-words");
    words.appendChild(el("span", "row-name", name));
    if (under) words.appendChild(el("span", "row-under", under));
    box.append(words, ...controls);
    return box;
  };
  // − value +: at an end (or with nothing to change) a step stays in the tab order and does nothing.
  const stepper = (value, less, more, act) => {
    const box = el("span", "steps-of");
    const step = (glyphName, label, by) => {
      const b = button(null, "step-" + glyphName, () => {
        if (b.getAttribute("aria-disabled") !== "true") act(by);
      }, label);
      b.appendChild(icon(glyphName, "step-ico"));
      return b;
    };
    const down = step("minus", less, -1), up = step("plus", more, 1);
    box.append(down, value, up);
    return { box, down, up };
  };
  const off = (control, on) => {
    if (on) control.setAttribute("aria-disabled", "true");
    else control.removeAttribute("aria-disabled");
  };
  const cards = new WeakMap();  // an open line -> {shape, node, paint}
  // What a card is made of: the same, its controls are only painted again, so that a tap under way lands.
  const shapeOf = (e) => JSON.stringify([e.entry, Boolean(e.at), Boolean(e.at) && e.at.tonic === null, e.href || "",
    e.guitar && e.guitar.href || "", e.guitar && e.guitar.page || ""]);
  const makeCard = (li, e) => {
    const title = String(e.title || "");
    const node = el("div", "set-card");
    const paints = [];
    const box = (...rowsIn) => {
      const made = el("div", "card-rows");
      made.append(...rowsIn);
      node.appendChild(made);
      return made;
    };
    // What it opens: its sheet, its Guitar Pro tab (its line's mark's link).
    const opens = [];
    if (e.href) {
      const sheet = el("a", "card-row set-sheet");
      sheet.href = relativeHref(String(e.href));
      sheet.setAttribute("aria-label", "Open sheet of " + title);
      sheet.append(icon("sheet"), el("span", "row-name", "Open sheet"));
      opens.push(sheet);
    }
    const gp = guitarMark(e);
    if (gp) {
      gp.className = "card-row";
      gp.replaceChildren(icon("guitar"), el("span", "row-name", "Guitar Pro"));
      opens.push(gp);
    }
    if (opens.length) box(...opens).classList.add("beside");
    if (e.at) {
      const settings = box();
      if (e.at.tonic === null) {
        settings.appendChild(row("Key", "No key we can read in its sheet."));
      } else {
        const mode = el("select", "step-value set-mode");
        mode.setAttribute("aria-label", "Key and mode of " + title);
        mode.title = "Another mode";
        for (const m of modes) mode.appendChild(new Option("", String(m[0])));
        mode.addEventListener("change", () => ask(li, (at) => { at.mode = mode.value; }));
        const key = stepper(mode, "A semitone lower", "A semitone higher", (by) => ask(li, (at) => {
          at.tonic = (at.tonic + by + 12) % 12;
        }));
        settings.appendChild(row("Key", "", key.box));
        paints.push((at) => {
          for (const o of mode.options) {
            const words = keyWords(at.tonic, o.value);
            if (o.textContent !== words) o.textContent = words;
          }
          mode.value = at.mode;
        });
      }
      const fret = el("span", "step-value set-capo");
      const capo = stepper(fret, "Capo down a fret", "Capo up a fret", (by) => ask(li, (at) => { at.capo += by; }));
      settings.appendChild(row("Capo", "", capo.box));
      paints.push((at) => {
        const none = !takesCapo(at.inst);
        fret.textContent = at.capo && !none ? String(at.capo) : "None";
        off(capo.down, none || at.capo <= 0);
        off(capo.up, none || at.capo >= capoMax);
      });
      if (instruments.length > 1) {
        // The first two a switch, every other one in the menu at its end, which says the one it is.
        const pick = el("span", "set-switch");
        pick.setAttribute("role", "group");
        pick.setAttribute("aria-label", "Instrument");
        const choose = (id) => ask(li, (at) => toInstrument(at, id));
        const first = instruments.slice(0, 2).map((i) => {
          const b = button(String(i[1]), "switch-" + String(i[0]), () => {
            if (b.getAttribute("aria-pressed") !== "true") choose(String(i[0]));
          });
          return [String(i[0]), b];
        });
        const others = el("select", "set-inst");
        others.setAttribute("aria-label", "Another instrument");
        const none = new Option("More", "");
        none.hidden = true;
        others.appendChild(none);
        for (const i of instruments.slice(2)) others.appendChild(new Option(String(i[1]), String(i[0])));
        others.addEventListener("change", () => {
          if (others.value) choose(others.value);
        });
        pick.append(...first.map(([, b]) => b), others);
        settings.appendChild(row("Instrument", "", pick));
        // One that comes in several (a whistle's keys): a menu of them, Default first (none named: the player's own).
        const which = el("select", "set-variant");
        const variants = row("", "", which);
        settings.appendChild(variants);
        which.addEventListener("change", () => ask(li, (at) => { at.variant = which.value; }));
        let listed = "";
        paints.push((at) => {
          for (const [id, b] of first) b.setAttribute("aria-pressed", String(id === at.inst));
          others.value = first.some(([id]) => id === at.inst) ? "" : at.inst;
          others.classList.toggle("on", Boolean(others.value));
          const list = variantsOf(at.inst);
          variants.hidden = !list.length;
          if (list.length && listed !== at.inst) {
            listed = at.inst;
            const name = String((instruments.find((i) => String(i[0]) === at.inst) || [])[1] || "");
            variants.querySelector(".row-name").textContent = name;
            which.setAttribute("aria-label", name);
            which.replaceChildren(new Option("Default", ""), ...list.map(([id, text]) => new Option(String(text),
              String(id))));
          }
          which.value = at.variant || "";
        });
      }
      const own = button(null, "card-row as-own", () => {
        if (own.getAttribute("aria-disabled") !== "true") ask(li, () => true);
      });
      const under = el("span", "row-under");
      const words = el("span", "tile-words");
      words.append(el("span", "row-name", "Use the song's own key"), under);
      own.append(words, icon("chevron", "row-go"));
      settings.appendChild(own);
      paints.push((at, isOwn, fresh) => {
        under.textContent = String((fresh.home ? fresh.home.plays : fresh.plays) || "");
        off(own, isOwn);
      });
    }
    const out = button(null, "card-row remove set-out", () => takeOut(li, e), "Remove " + title + " from this songbook");
    out.append(icon("trash"), el("span", "row-name", "Remove from this songbook"));
    box(out);
    return { shape: shapeOf(e), node, paint: (fresh) => {
      const now = nowOf(fresh);
      for (const p of paints) p(now.at, now.own, fresh);
    } };
  };
  const cardSerial = { n: 0 };
  // The line's card, open: made the first time, or when the song has other things to show, else painted where it is.
  const openCard = (li) => {
    const e = entryOf(li);
    const open = li.querySelector(".set-open");
    let card = cards.get(li);
    if (!e || !open) {
      if (card) card.node.remove();
      cards.delete(li);
      return;
    }
    if (!card || card.shape !== shapeOf(e)) {
      const made = makeCard(li, e);
      const at = document.activeElement;
      const focused = card && card.node.contains(at) ? at.classList[at.classList.length - 1] : "";
      cardSerial.n += 1;
      made.node.id = "set-card-" + cardSerial.n;
      if (card) card.node.replaceWith(made.node);
      else li.querySelector(":scope > .set-head").after(made.node);
      card = made;
      cards.set(li, card);
      const again = focused && card.node.querySelector("." + focused);
      if (again) again.focus({ preventScroll: true });
    }
    li.classList.add("open");
    open.setAttribute("aria-expanded", "true");
    open.setAttribute("aria-controls", card.node.id);
    card.paint(e);
  };
  const toggle = (li) => {
    const card = cards.get(li);
    if (!card) {
      openCard(li);
      return;
    }
    card.node.remove();
    cards.delete(li);
    li.classList.remove("open");
    const open = li.querySelector(".set-open");
    open.setAttribute("aria-expanded", "false");
    open.removeAttribute("aria-controls");
  };

  // The forms of the songbook (Get the missing songs now, Rename, Delete) and the Select bar's Make songbook (or Add
  // to), once select.js has checked it: posted here, they leave you where you are; the Select bar's lands here.
  const FORM = /^\/songbook\/(make|add|get|rename|delete)$/;
  document.addEventListener("submit", (e) => {
    const form = e.target;
    if (e.defaultPrevented || !(form instanceof HTMLFormElement) || !server) return;
    const action = form.getAttribute("action") || "";
    if (!FORM.test(action)) return;
    const bar = form.closest(".pickbar");
    if (!bar && !panel.contains(form)) return;
    e.preventDefault();
    if (bar) {
      fromSelect(form, action);
      return;
    }
    flush();  // what a song's card changed goes first, under the name the songbook has now
    const body = fields(bookName, Object.fromEntries(new FormData(form).entries()));
    const renamed = /\/rename$/.test(action) ? bookName : null;
    if (renamed !== null) {  // its new name as caracole keeps it (songbook.check_name), at once
      renaming.set(renamed, String(body.get("new") || "").normalize("NFC").split(/\s+/).filter(Boolean).join(" ") ||
        renamed);
      showTitle(renamed);
    }
    if (/\/get$/.test(action)) {
      for (const li of book.querySelectorAll(".set-line")) {
        const entry = listOf((books().find((b) => b.name === bookName) || {}).set)
          .find((x) => x && String(x.entry) === li.dataset.entry);
        if (entry && entry.get) showLine(lineIn(li), { line: { tone: "queued", text: "Sending…" } });
      }
    }
    for (const control of form.querySelectorAll("button")) control.disabled = true;
    change(action, body).then((view) => {
      for (const control of form.querySelectorAll("button")) enable(control);
      if (!view && renamed !== null && renaming.delete(renamed) && bookName === renamed) showTitle(renamed);  // refused
      if (view && /\/delete$/.test(action)) lockBook(true);
    });
  });
  const fromSelect = (form, action) => {
    const name = String(form.elements.namedItem("name").value);
    const ids = String(form.elements.namedItem("songs").value).split(",").filter(Boolean).map(Number);
    postTo(action, new URLSearchParams(new FormData(form))).then((reply) => {
      const view = reply.ok && reply.body && reply.body.job;
      form.dispatchEvent(new CustomEvent("caracole:sent", {
        detail: { ok: Boolean(view && view.songbook), error: view ? "" : failure(reply) } }));
      if (!view || !view.songbook) return;
      const after = String(view.songbook.after || name);
      // One whose make failed, made again (under its name, or with the picks it gave back under another): off the
      // page, its article too; the one sent comes as new, its line where that one's was.
      const sent = ids.join(",");
      for (const [was, b] of Array.from(unmade)) {
        if (was !== after && !(sent && listOf(b.set).map((x) => Number(x && x.id)).join(",") === sent)) continue;
        const li = Array.from(lines.children).find((x) => x.dataset.book === was);
        if (li && !books().some((x) => x.name === after)) li.dataset.book = after;
        letGo(was);
      }
      // Until it is done, the songbook as it will be: its songs as the library names them, at its end.
      let b = books().find((x) => x.name === after);
      if (!b) {
        b = { name: after, songs: 0, missing: 0, files: [], set: [], pending: true };
        shelf = Object.assign({}, shelf, { books: books().concat([b]) });
      }
      const set = listOf(b.set).slice();
      for (const id of ids) {
        const s = songs.find((x) => Number(x.id) === id);
        if (!s || set.some((x) => Number(x.id) === id)) continue;
        set.push({ n: set.length + 1, entry: String(s.display), key: String(s.identity || ""), title: s.title,
                   artist: s.artist, id, pending: true });
      }
      Object.assign(b, { set, songs: set.length });
      showTab("songbooks");
      openBook(after, true);
      follow(view);
    }, () => form.dispatchEvent(new CustomEvent("caracole:sent", { detail: { ok: false, error: UNREACHABLE } })));
  };

  // --- moving a song: a drag on its grip, or ↑ and ↓ ------------------------------------------------------------
  // A drag moves the line with the pointer, and the lines it passes make room, as transforms (nothing on the page
  // is laid out again until you let go); let go, the line takes its place and its move is sent. ↑ and ↓ move it at
  // once, and the move is sent a moment after the last key, so that ↑ ↑ ↑ is one move.
  const places = () => Array.from(book.querySelectorAll(".set > .set-line:not(.gone)"));
  // Until the server has it, the set list isn't drawn again either: an older change's songbooks would put the line
  // back where it was, for a moment. Refused, it is drawn as the songbook is.
  const sendMove = (li, from) => {
    const to = places().indexOf(li);
    if (to < 0 || to === from) return;
    moving += 1;
    change("/songbook/move", fields(bookName, { song: li.dataset.entry, position: to + 1 })).then((view) => {
      moving -= 1;
      if (!view) draw();
    });
  };
  const smooth = !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  panel.addEventListener("pointerdown", (e) => {
    const grip = e.target instanceof Element ? e.target.closest(".grip") : null;
    if (!grip || grip.disabled || e.button !== 0 || !book) return;
    const li = grip.closest(".set-line");
    e.preventDefault();
    grip.focus({ preventScroll: true });
    grip.setPointerCapture(e.pointerId);
    const others = places();
    const from = others.indexOf(li);
    const boxes = others.map((x) => x.getBoundingClientRect());
    const tall = boxes[from].height;
    const middles = boxes.map((r) => r.top + r.height / 2);
    const startY = e.clientY;
    let to = from;
    moving += 1;
    li.classList.add("dragging");
    const move = (ev) => {
      const dy = ev.clientY - startY;
      li.style.transform = "translateY(" + dy + "px)";
      const centre = middles[from] + dy;
      to = from;
      while (to < others.length - 1 && centre > middles[to + 1]) to += 1;
      while (to > 0 && centre < middles[to - 1]) to -= 1;
      others.forEach((x, i) => {
        if (x === li) return;
        const shift = i > from && i <= to ? -tall : i < from && i >= to ? tall : 0;
        x.style.transform = shift ? "translateY(" + shift + "px)" : "";
        x.classList.toggle("making-room", smooth);
      });
    };
    // pointerup drops the line where it is; pointercancel (the browser taking the gesture) puts it back and sends nothing.
    const finish = (cancelled) => {
      grip.removeEventListener("pointermove", move);
      grip.removeEventListener("pointerup", end);
      grip.removeEventListener("pointercancel", cancel);
      if (cancelled) to = from;
      for (const x of others) {
        x.style.transform = "";
        x.classList.remove("making-room");
      }
      li.classList.remove("dragging");
      if (to !== from) {
        const list = li.parentNode;
        const anchor = others[to];
        list.insertBefore(li, to > from ? anchor.nextSibling : anchor);
        renumber();
        said.textContent = (li.querySelector("h3") || {}).textContent + ": " + (to + 1) + " of " + others.length;
      }
      moving -= 1;
      if (!cancelled) sendMove(li, from);
    };
    const end = () => finish(false);
    const cancel = () => finish(true);
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", end);
    grip.addEventListener("pointercancel", cancel);
  });
  const keyMoves = new Map();  // a line moved with ↑ and ↓ -> {from, timer}
  panel.addEventListener("keydown", (e) => {
    const grip = e.target instanceof Element ? e.target.closest(".grip") : null;
    if (!grip || (e.key !== "ArrowUp" && e.key !== "ArrowDown") || !book) return;
    e.preventDefault();
    const li = grip.closest(".set-line");
    const all = places();
    const at = all.indexOf(li);
    const to = e.key === "ArrowUp" ? at - 1 : at + 1;
    if (at < 0 || to < 0 || to >= all.length) return;
    const pending = keyMoves.get(li) || { from: at, timer: 0 };
    if (!pending.timer) moving += 1;
    clearTimeout(pending.timer);
    li.parentNode.insertBefore(li, e.key === "ArrowUp" ? all[to] : all[to].nextSibling);
    grip.focus({ preventScroll: true });
    renumber();
    said.textContent = (li.querySelector("h3") || {}).textContent + ": " + (to + 1) + " of " + all.length;
    pending.timer = setTimeout(() => {
      keyMoves.delete(li);
      moving -= 1;
      sendMove(li, pending.from);
    }, 700);
    keyMoves.set(li, pending);
  });

  // --- Add a song: your songs and the indexes', as you type -------------------------------------------------------
  const fold = lib ? lib.fold : (text) => String(text).toLowerCase();  // the library's search's, as it reads songs
  const words = (text) => fold(text).split(/\s+/).map((w) => w.replace(/['’‘`´ʼ]/g, "")
    .replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "")).filter(Boolean);
  const HAN = /\p{Script=Han}/u;
  const enough = (text) => (String(text).match(/[\p{L}\p{N}]/gu) || []).length >= (HAN.test(text) ? 2 : 3);
  const SEARCH_PAUSE = 250;
  // Add a song's id, sent with each search: one typed on stops this box's older ones alone (web/search_routes.py).
  const SEARCH_BOX = Math.random().toString(36).slice(2, 12) || "songbook";
  function addSong() {
    const box = el("div", "add-song card-rows");
    const label = el("label", "add-label");  // the whole row lands in its field
    const name = el("span", "row-name", "Add a song");
    const field = el("span", "add-field");
    const input = el("input");
    input.type = "search";
    input.id = "add-q";
    label.htmlFor = input.id;
    input.placeholder = "Yours, or any the sites have";
    input.autocomplete = "off";
    input.setAttribute("autocapitalize", "off");
    input.setAttribute("autocorrect", "off");
    input.spellcheck = false;
    input.setAttribute("enterkeyhint", "search");
    field.append(name, input);
    label.append(icon("plus", "tile-ico"), field);
    const note = el("p", "bar-status add-status");
    note.setAttribute("aria-live", "polite");
    const found = el("div", "lines add-results");
    found.hidden = true;
    box.append(label, note, found);
    let timer = 0;
    let asking = null;
    let asked = 0;
    let answer = null;  // the newest answer of the server's, for its query
    let failedFor = null;  // the query whose search failed (refused, not JSON, no answer): the note says so
    const inBook = (key, id) => {
      const b = books().find((x) => x.name === bookName);
      return listOf(b && b.set).some((x) => x && ((id !== null && id !== undefined && Number(x.id) === Number(id)) ||
        (key && String(x.key) === key)));
    };
    const line = (hit) => {
      const has = inBook(hit.key, hit.id);
      const go = button(has ? "In it" : "Add", "btn small" + (has ? "" : " primary"), null,
        has ? hit.title + " is in " + bookName + " already" : "Add " + hit.title + " by " + hit.artist + " to " + bookName);
      go.disabled = has;
      const row = rows ? rows.resultRow({ title: hit.title, artist: hit.artist, sources: hit.sources,
        facts: hit.facts, badges: hit.id !== null && hit.id !== undefined ? [{ kind: "found", text: "Yours" }] : [],
        action: go }) : el("article", "line", hit.title);
      go.addEventListener("click", () => add(hit, row, go));
      return row;
    };
    const show = (q) => {
      const typed = words(q);
      const hits = [];
      const seen = new Set();
      const push = (hit) => {
        const key = hit.id !== null && hit.id !== undefined ? "id:" + hit.id : "key:" + hit.key;
        if (seen.has(key) || (hit.key && seen.has("key:" + hit.key))) return;
        seen.add(key);
        if (hit.key) seen.add("key:" + hit.key);
        hits.push(hit);
      };
      if (typed.length) {  // yours, as the library's own search reads them
        for (const s of songs) {
          if (s.status === "removed" || !typed.every((w) => String(s.search || "").indexOf(w) >= 0)) continue;
          push({ id: s.id, key: String(s.identity || ""), identity: String(s.identity || ""), title: s.title,
                 artist: s.artist, sources: [s.source] });
          if (hits.length >= 5) break;
        }
      }
      const a = answer && answer.q === q ? answer.data : null;
      if (a) {
        for (const s of listOf(a.library)) {
          if (s && typeof s === "object") push({ id: s.id, key: "", title: s.title, artist: s.artist, sources: [s.source] });
        }
        const keyOf = (r) => String(r.artist_key || "") + "/" + String(r.title_key || "");
        for (const r of listOf(a.index)) {
          if (!r || typeof r !== "object") continue;
          const mine = r.library && typeof r.library === "object" ? r.library : null;
          push(mine ? { id: mine.id, key: keyOf(r), title: mine.title, artist: mine.artist, sources: ["ug"] }
            : { key: keyOf(r), title: r.title, artist: r.artist, sources: ["ug"], pick: { ug: r.ug },
                facts: Object.entries(r.counts && typeof r.counts === "object" ? r.counts : {})
                  .map(([k, n]) => k + " ×" + n).join(" · ") });
        }
        for (const [site, rows_] of [["lacuerda", a.lacuerda], ["gtptabs", a.gtptabs]]) {
          for (const r of listOf(rows_)) {
            if (!r || typeof r !== "object") continue;
            const mine = r.library && typeof r.library === "object" ? r.library : null;
            const chords = site === "lacuerda" && /^https:[/][/]/i.test(String(r.sheet || "")) &&
              /^https:[/][/]/i.test(String(r.url || ""));
            push(mine ? { id: mine.id, key: keyOf(r), title: mine.title, artist: mine.artist, sources: [site] }
              : { key: keyOf(r), title: r.title, artist: r.artist, sources: [site],
                  pick: chords ? { lacuerda: r.url } : {} });
          }
        }
      }
      found.replaceChildren(...hits.slice(0, 8).map(line));
      found.hidden = !hits.length;
      note.textContent = !q.trim() ? "" : hits.length ? ""
        : server && enough(q) && !a ? (failedFor === q ? "No answer from the search. Type on to ask again."
          : "Searching your songs and the site catalogues…") : "Nothing found yet.";
    };
    const ask = (q) => {
      clearTimeout(timer);
      if (asking) asking.abort();
      asked += 1;
      const mine = asked;
      if (!enough(q)) return;
      timer = setTimeout(() => {
        asking = new AbortController();
        fetch("api/search?q=" + encodeURIComponent(q.trim()) + "&box=" + SEARCH_BOX, {
          signal: asking.signal, cache: "no-store", headers: { Accept: "application/json" },
        }).then((r) => (r.ok ? r.json().catch(() => null) : null)).then((body) => {
          if (mine !== asked) return;
          if (!body || typeof body !== "object") {  // refused, or not JSON (a proxy's page): said, never left waiting
            failedFor = q;
            show(q);
            return;
          }
          if (body.superseded) {
            ask(q);
            return;
          }
          answer = { q, data: body };
          show(q);
        }, () => {
          if (mine !== asked) return;  // aborted for a newer one
          failedFor = q;
          show(q);
        });
      }, SEARCH_PAUSE);
    };
    input.addEventListener("input", () => {
      show(input.value);
      ask(input.value);
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "/") e.stopPropagation();  // a title may hold one: the library's own key is for its search
      if (e.key === "Enter") e.preventDefault();  // Enter spends nothing: Add does
    });
    // A song added: at once a line of its own at the set list's end, which its lookup and the songbook's change say
    // how they go on; the set list draws it again as the songbook has it once it is done.
    const add = (hit, row, go) => {
      go.disabled = true;
      const list = book.querySelector(".set");
      const entry = { n: places().length + 1, entry: hit.artist + " - " + hit.title, key: hit.key, title: hit.title,
                      artist: hit.artist, id: hit.id, pending: true };
      const spot = setLine(entry, entry.n, false);
      showLine(lineIn(spot), { line: { tone: "queued", text: "Sending…" } });  // its height, from the tap
      list.appendChild(spot);
      renumber();
      // a song of yours by its id, with its identity key where the page has it (web/app.py ``same_song``)
      const pick = hit.id !== null && hit.id !== undefined ? { song: hit.id, identity: hit.identity }
        : Object.assign({ artist: hit.artist, title: hit.title }, hit.pick || {});
      change("/songbook/add-song", fields(bookName, pick), row, (lookup) => placed.set(Number(lookup.id), spot))
        .then((view) => {
          if (!view) {
            spot.remove();
            renumber();
            go.disabled = false;
            return;
          }
          placed.set(Number(view.id), spot);
          go.textContent = "In it";
        });
    };
    return box;
  }

  // --- the jobs on their way when the page loaded, and the first drawing --------------------------------------------
  for (const view of listOf(server && server.jobs)) {
    if (!view || typeof view !== "object") continue;
    if (view.kind === "songbook") {
      changes.set(Number(view.id), view);
      for (const n of namesOf(view)) if (n) newest.set(n, view);
    } else if (view.kind === "song" && view.songId !== null && view.songId !== undefined) {
      songViews.set(Number(view.songId), view);
    }
  }
  if (wide.addEventListener) wide.addEventListener("change", draw);
  draw();
  save();
})();
