
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const list = byId("list");
  let data;
  try {
    data = JSON.parse(byId("songs").textContent);
  } catch (err) {
    return;
  }
  const songs = new Map((Array.isArray(data.songs) ? data.songs : []).map((s) => [String(s.id), s]));
  if (!list || !songs.size) return;
  // Your songs' lines are in the list and, once a query is asked of the sites, among their results.
  const lists = [list, byId("found")].filter(Boolean);
  const linesOf = (what) => lists.flatMap((box) => Array.from(box.querySelectorAll(what)));
  // Served by caracole serve (the data's ``server``), else the file on disk, or the Android app's copy of it.
  const server = data.server && typeof data.server === "object" ? data.server : null;
  const names = (list) => (Array.isArray(list) ? list : []).map((b) => String(b && b.name || "")).filter(Boolean);
  const { glyph } = caracoleRows({});  // rows.js: the page's glyphs
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  // Each word in single quotes, each ' written '\'': bash and zsh expand ! even in double quotes.
  const shellQuote = (text) => "'" + String(text).replace(/'/g, "'\\''") + "'";
  // The names a command takes, each quoted, after "--" when one starts with "-" (-M-, an artist): caracole would
  // take it for an option ("No such option: -M"). caracole serve's own command lines always have it.
  const shellNames = (...names) => (names.some((n) => String(n).startsWith("-")) ? "-- " : "") +
    names.map(shellQuote).join(" ");
  const picked = [];  // song ids, in the order they were picked: the songbook's order
  let sending = false;  // on caracole serve, until the server answers the panel's form
  let cameFrom = null;  // what had the focus when Select began: + New songbook, or a line's Add to a songbook…

  // The panel of the songs picked, over the list, which stays to be picked from: how many, Clear and its ×; which songbook
  // they go to; a new one's name; and the button that makes it (songbooks.css).
  const bar = el("section", "pickbar");
  bar.hidden = true;
  bar.setAttribute("aria-label", "Make a songbook");
  const form = el("form", "pickbar-form");
  form.id = "pickbar-form";
  // A phone's handle: a press folds the panel to its head, so that the list has the screen, and unfolds it.
  const fold = el("button", "pick-fold");
  fold.type = "button";
  fold.setAttribute("aria-label", "Which songbook");
  fold.setAttribute("aria-controls", form.id);
  fold.append(el("span", "grab"));
  const top = el("div", "sheet-top");
  const words = el("div", "sheet-words");
  const count = el("p", "sheet-title pick-count");
  count.setAttribute("aria-live", "polite");
  const more = el("p", "sheet-sub");
  words.append(count, more);
  const clear = el("button", "btn small edge pick-clear", "Clear");
  clear.type = "button";
  // The way out: the picks stay.
  const done = el("button", "sheet-x pick-done");
  done.type = "button";
  done.setAttribute("aria-label", "Leave Select");
  done.title = "Leave Select (the picks stay)";
  done.append(glyph("close"));
  top.append(words, clear, done);
  // The songbooks there are, a segment each after the new one's: radios of no form (form=""), so that what is sent
  // names its songbook once.
  const into = el("div", "pick-into");
  into.setAttribute("role", "radiogroup");
  into.setAttribute("aria-label", "Into which songbook");
  const segment = (name) => {
    const label = el("label");
    const radio = el("input");
    radio.type = "radio";
    radio.name = "into";
    radio.value = name;
    radio.setAttribute("form", "");
    label.append(radio, el("span", null, name || "New songbook"));
    return label;
  };
  const chosen = () => into.querySelector("input:checked").value;
  const choose = (name) => {
    const radios = Array.from(into.querySelectorAll("input"));
    (radios.find((r) => r.value === name) || radios[0]).checked = true;
  };
  const offer = (books, name) => {
    const shown = Array.from(into.querySelectorAll("input"), (r) => r.value);
    if (shown.join("\n") === ["", ...books].join("\n") && shown.length) return;  // as they are: the focus, a tap on its way
    into.replaceChildren(...["", ...books].map(segment));
    into.hidden = !books.length;
    choose(name);
  };
  offer(names(data.songbooks && data.songbooks.books), "");
  const nameBox = el("div", "card-rows");
  const nameLabel = el("label", "name-row");
  const nameInput = el("input", "pick-name");
  nameInput.maxLength = 80;
  nameInput.autocomplete = "off";
  nameInput.enterKeyHint = "done";
  nameInput.setAttribute("aria-label", "Songbook name");
  nameLabel.append(el("span", null, "Name"), nameInput);
  nameBox.append(nameLabel);
  const submit = el("button", "wide");
  submit.type = "submit";
  const error = el("p", "pick-error");
  error.setAttribute("role", "alert");
  // The file's command, folded: one line of the panel, which Copy copies without unfolding it.
  const command = el("div", "pick-command");
  command.hidden = true;
  const commandFold = el("details");
  commandFold.appendChild(el("summary", null, "The command to run"));
  commandFold.appendChild(el("p", "hint", "Run it where caracole runs:"));
  const commandText = el("code");
  commandFold.appendChild(commandText);
  const copy = el("button", "btn small", "Copy");
  copy.type = "button";
  copy.setAttribute("aria-label", "Copy the command");
  copy.title = "Copy it, to run where caracole runs";
  command.append(commandFold, copy);
  const fields = {};
  if (server) {
    form.method = "post";
    form.setAttribute("action", "/songbook/make");
    for (const name of ["csrf", "name", "songs"]) {
      const field = el("input");
      field.type = "hidden";
      field.name = name;
      form.appendChild(field);
      fields[name] = field;
    }
    fields.csrf.value = String(server.csrf || "");
  }
  form.append(into, nameBox, error, submit);
  bar.append(fold, top, form, command);
  document.body.appendChild(bar);
  // The room the panel takes at the window's foot (--pick-room), none while it is away: left under the list
  // (songbooks.css) and the letter slider (library.css), and under a message (message.css).
  new ResizeObserver(() => {
    const room = bar.offsetHeight && bar.offsetHeight + (parseFloat(getComputedStyle(bar).bottom) || 0);
    document.body.style.setProperty("--pick-room", room + "px");
  }).observe(bar);

  const ordinal = (n) => {
    const tens = n % 100;
    return n + (tens >= 11 && tens <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th");
  };
  // Only what changed is touched: the list's observer sees every change to a line's children.
  const paint = (line) => {
    const at = picked.indexOf(line.dataset.id);
    const box = line.querySelector(".pick input");
    if (box && box.checked !== (at >= 0)) box.checked = at >= 0;
    const n = line.querySelector(".pick-n");
    const number = at >= 0 ? String(at + 1) : "";
    if (n && n.textContent !== number) n.textContent = number;
    // The box's name says its place too: the number on it is hidden from a screen reader.
    const said = line.querySelector(".pick-label");
    const s = songs.get(line.dataset.id);
    const name = s ? "Pick " + s.title + " by " + s.artist + (at >= 0 ? ", " + ordinal(at + 1) : "") : "";
    if (said && s && said.textContent !== name) said.textContent = name;
    if (line.classList.contains("picked") !== (at >= 0)) line.classList.toggle("picked", at >= 0);
  };
  const paintAll = () => {
    for (const line of linesOf("[data-picker]")) paint(line);
    const n = picked.length;
    count.textContent = n ? n + (n === 1 ? " song picked" : " songs picked") : "No songs picked";
    more.textContent = n ? "Tap more to add them" : "Tap songs to add them";
    clear.hidden = !n;
    submit.disabled = sending || !n;
    submit.replaceChildren(glyph("book"), chosen() ? "Add to " + chosen() : "Make songbook");
    nameBox.hidden = Boolean(chosen());
    command.hidden = true;
  };
  const pick = (id, on) => {
    const at = picked.indexOf(id);
    if (on && at < 0) picked.push(id);
    if (!on && at >= 0) picked.splice(at, 1);
    error.textContent = "";
    paintAll();
  };
  // A box on each song's line, as the page's script puts them in the list (it keeps each line it made), once
  // Select is on: until then a line holds nothing to tick (the file's sends nothing, and a review's picker is the
  // line's only choice).
  const selecting = () => document.body.classList.contains("selecting");
  const decorate = () => {
    if (!selecting()) return;
    for (const line of linesOf("[data-id]")) {
      const id = line.dataset.id;
      if (!songs.has(id)) continue;
      if (!line.dataset.picker) {
        line.dataset.picker = "1";
        const s = songs.get(id);
        const label = el("label", "pick");
        const box = el("input");
        box.type = "checkbox";
        const order = el("span", "pick-n");
        order.setAttribute("aria-hidden", "true");
        label.append(box, order, el("span", "visually-hidden pick-label", "Pick " + s.title + " by " + s.artist));
        box.addEventListener("change", () => pick(id, box.checked));
        line.prepend(label);
      }
      paint(line);
    }
  };
  const watch = new MutationObserver(decorate);
  for (const box of lists) watch.observe(box, { childList: true, subtree: true });
  // A tap anywhere on a line while selecting: the stylesheet lets it through to the line itself, all but a
  // tap on its box, which ticks it alone. A key pressed on the line's artist, say, has that for its target, and
  // does what the artist's button says.
  const tapped = (e) => {
    const line = e.target;
    if (!selecting() || !(line instanceof HTMLElement) || !line.dataset.picker) return;
    const box = line.querySelector(".pick input");
    if (box) box.click();  // its change event picks the song, or lets it go
  };
  for (const box of lists) box.addEventListener("click", tapped);

  const setOpen = (on) => {
    bar.classList.toggle("folded", !on);
    fold.setAttribute("aria-expanded", String(on));
  };
  fold.addEventListener("click", () => setOpen(bar.classList.contains("folded")));
  bar.addEventListener("keydown", (e) => {
    // A name may hold a "/", which elsewhere on the page goes to the search box.
    if (e.key === "/" && e.target === nameInput) e.stopPropagation();
    if (e.key === "Escape" && !bar.classList.contains("folded") && fold.checkVisibility()) {
      setOpen(false);
      fold.focus();
    }
  });

  // Select is turned on by the Songbooks tab's + New songbook or a line's Add to a songbook…, and off by the panel's ×
  // or once the server has its songbook.
  const setMode = (on) => {
    if (on) cameFrom = document.activeElement;
    document.body.classList.toggle("selecting", on);
    const inBar = bar.contains(document.activeElement);
    bar.hidden = !on;
    decorate();
    paintAll();
    if (!on && inBar) {  // not lost with the panel: back where Select began, if it shows (a line's), else the Library tab
      const back = cameFrom && cameFrom !== document.body && cameFrom.isConnected && cameFrom.checkVisibility()
        ? cameFrom : byId("tab-library");
      if (back) back.focus({ preventScroll: true });
    }
  };
  done.addEventListener("click", () => setMode(false));
  // A line's "Add to a songbook" (library.js): Select, that song picked, and the songbooks there are, or a new one's name.
  document.addEventListener("caracole:pick", (e) => {
    const id = String(e.detail && e.detail.id);
    if (!songs.has(id)) return;
    if (!selecting()) setMode(true);
    pick(id, true);
    setOpen(true);
    (into.hidden ? nameInput : into.querySelector("input:checked")).focus();
  });
  // The Songbooks tab's + New songbook (songbooks.js, which has shown the library): Select, the panel ready for a new
  // songbook's name, its songs to pick.
  document.addEventListener("caracole:new-songbook", () => {
    if (!selecting()) setMode(true);
    choose("");
    paintAll();
    setOpen(true);
    nameInput.focus();
  });
  clear.addEventListener("click", () => {
    picked.length = 0;
    error.textContent = "";
    paintAll();
    done.focus({ preventScroll: true });  // Clear goes with the last pick
  });
  into.addEventListener("change", paintAll);
  // The songbooks there are now, once a songbook's change is over (library.js): the choice stays.
  document.addEventListener("caracole:songbooks", (e) => {
    offer(names(e.detail && e.detail.songbooks && e.detail.songbooks.books), chosen());
    paintAll();
  });
  // A songbook made from here whose make failed once it ran (songbooks.js): its ticks back, its name and why, so that
  // making it again is one tap; unless songs were picked anew since, which stay.
  document.addEventListener("caracole:unmade", (e) => {
    const detail = e.detail && typeof e.detail === "object" ? e.detail : {};
    if (picked.length) return;
    for (const id of Array.isArray(detail.songs) ? detail.songs : []) {
      if (songs.has(String(id)) && picked.indexOf(String(id)) < 0) picked.push(String(id));
    }
    choose("");
    nameInput.value = String(detail.name || "");
    paintAll();
    error.textContent = String(detail.error || "");
  });
  // A song gone from the library, removed on the page or elsewhere (library.js): no more to pick, nor to send, as its
  // id may come back with the next song added (songs.id has no AUTOINCREMENT).
  document.addEventListener("caracole:gone", (e) => {
    const id = String(e.detail && e.detail.id);
    if (!songs.delete(id)) return;
    const at = picked.indexOf(id);
    if (at >= 0) picked.splice(at, 1);
    paintAll();
  });
  // The server's answer to the panel's form: on its way, the picks go and the mode ends (the page shows the
  // songbook in its tab, songbooks.js); refused, the panel says why, and the picks stay.
  form.addEventListener("caracole:sent", (e) => {
    sending = false;
    if (e.detail && e.detail.ok) {
      picked.length = 0;
      nameInput.value = "";
      choose("");
      setMode(false);
    } else {
      error.textContent = String(e.detail && e.detail.error || "");
      paintAll();
    }
  });
  copy.addEventListener("click", () => {
    // Without the clipboard (refused, or none), the command unfolds, selected, to copy by hand.
    const byHand = () => {
      commandFold.open = true;
      const range = document.createRange();
      range.selectNodeContents(commandText);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(commandText.textContent).then(() => { copy.textContent = "Copied"; }, byHand);
    } else {
      byHand();
    }
  });
  form.addEventListener("submit", (e) => {
    const existing = chosen();
    const name = existing || nameInput.value.split(/\s+/).filter(Boolean).join(" ");
    error.textContent = "";
    if (!picked.length) {
      e.preventDefault();
      error.textContent = "Pick a song first.";
      return;
    }
    if (!name || name.startsWith(".")) {
      e.preventDefault();
      error.textContent = name ? "A songbook's name can't start with a dot." : "Name the songbook.";
      nameInput.focus();
      return;
    }
    if (server) {
      form.setAttribute("action", existing ? "/songbook/add" : "/songbook/make");
      fields.name.value = name;
      fields.songs.value = picked.join(",");
      sending = true;
      submit.disabled = true;
      return;  // the Songbooks tab's script posts it, and its songbook says how it goes
    }
    e.preventDefault();
    const names = shellNames(name, ...picked.map((id) => songs.get(id).display));
    commandText.textContent = "caracole songbook " + (existing ? "add " : "make ") + names;
    commandFold.open = false;
    command.hidden = false;
    copy.textContent = "Copy";
  });
})();
