
// The pages' one date form, at the top level so that every later script, and a page of rows.js alone, sees it: a
// stored time (ISO 8601, "2026-12-03T13:05:00Z") in this device's own zone, "3 Dec, 14:05" (caracoleSaid), its day
// alone "3 Dec" (caracoleDay), with the year after the day when it isn't ``now``'s ("3 Dec 2025, 14:05"); a day alone
// ("2026-10-22") as that day, with no zone and no time. English months, no locale API. Anything else as it is (its
// first ten characters); none, "".
const caracoleDay = (stamp, now = new Date()) => {
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(stamp || ""));
  const at = day ? new Date(Number(day[1]), Number(day[2]) - 1, Number(day[3])) : new Date(String(stamp || ""));
  if (!stamp || Number.isNaN(at.getTime())) return String(stamp || "").slice(0, 10);
  const year = now instanceof Date && at.getFullYear() === now.getFullYear() ? "" : " " + at.getFullYear();
  return at.getDate() + " " + MONTHS[at.getMonth()] + year;
};
const caracoleSaid = (stamp, now = new Date()) => {
  const said = caracoleDay(stamp, now);
  const at = new Date(String(stamp || ""));
  if (!stamp || /^\d{4}-\d{2}-\d{2}$/.test(String(stamp)) || Number.isNaN(at.getTime())) return said;
  const pad = (n) => String(n).padStart(2, "0");
  return said + ", " + pad(at.getHours()) + ":" + pad(at.getMinutes());
};

// Where each thing came from, the pages' glyphs, and a list's lines (``resultRow``), index.html's.
// ``does.searchArtist(name)``: what an artist's name on a site's song's line does (indexLine: shown where its group
// folds into it), the search for them (library.js searchFor, served or from a file).
const caracoleRows = (icons, does) => {
  "use strict";
  const searchArtist = does && typeof does.searchArtist === "function" ? does.searchArtist : null;
  const searchesFor = (artist) => (searchArtist && artist ? () => searchArtist(artist) : null);
  const own = Object.prototype.hasOwnProperty;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const listOf = (value) => (Array.isArray(value) ? value : []);
  const keyName = (key) => (/ minor$/.test(key) ? key : key + " major");
  // The pages' glyphs, each drawn on a 24-unit grid as the paths of a stroke in the text's colour (a circle is two
  // arcs): what a song holds, and what a control does.
  const GLYPHS = {
    // a page, its corner folded, with a note on it
    sheet: ["M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z", "M14 2.5v5h5",
      "M8.7 17a1.8 1.8 0 1 0 3.6 0a1.8 1.8 0 1 0-3.6 0", "M12.3 17v-6.2l2.7.9"],
    // a Guitar Pro file: a page, its corner folded, with ▶ on it, as the file plays
    guitarpro: ["M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z", "M14 2.5v5h5",
      "M9.8 9.5v7l5.5-3.5z"],
    // a text tab: its strings as the text writes them, dashes after a bar, a fret's 0 on one
    tab: ["M4 4v16", "M7 5h1.6M11 5h1.6M15 5h1.6M19 5h1.6", "M7 9.67h1.6M18.4 9.67h1.6",
      "M13.2 7.8a1.2 1.9 0 1 0 0 3.8a1.2 1.9 0 1 0 0-3.8", "M7 14.33h1.6M11 14.33h1.6M15 14.33h1.6M19 14.33h1.6",
      "M7 19h1.6M11 19h1.6M15 19h1.6M19 19h1.6"],
    // a game tab: a game's controller, its cross and two buttons
    gametab: ["M7.5 7h9a4.5 4.5 0 0 1 4.4 3.6l1 5.1a2.6 2.6 0 0 1-4.5 2.2L15.5 16h-7l-1.9 1.9a2.6 2.6 0 0 1-4.5-2.2l1-5.1" +
      "A4.5 4.5 0 0 1 7.5 7z", "M8 10v4M6 12h4", "M15.5 11v.01M17.5 13v.01"],
    // the guitar, the instrument (a Guitar Pro file, a tab and a game tab each have a glyph of their own): its body,
    // sound hole, neck and head
    guitar: ["M10.4 9.6c-1.6-.7-3.6-.3-4.9 1-.7.7-.9 1.6-1.4 2.1-.5.5-1.5.8-1.9 1.7-.6 1.4.2 3.1 1.5 4.4 1.3 1.3 3 2.1 " +
      "4.4 1.5.9-.4 1.2-1.4 1.7-1.9.5-.5 1.4-.7 2.1-1.4 1.3-1.3 1.7-3.3 1-4.9",
    "M7.2 16.8a1.4 1.4 0 1 0 0-2.8a1.4 1.4 0 1 0 0 2.8", "M11 13l8-8", "M17.5 3.5l3 3"],
    // a ukulele: its round body and sound hole, a short neck
    ukulele: ["M3.8 15a5.2 5.2 0 1 0 10.4 0a5.2 5.2 0 1 0-10.4 0", "M7.7 15a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0-2.6 0",
      "M13 11l7-7", "M18.5 2.5l3 3"],
    // a harmonica's front: its covers, and the comb's chambers between them
    harmonica: ["M4 7h16a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z", "M2 10h20M2 14h20",
      "M6 10v4M10 10v4M14 10v4M18 10v4"],
    // a microphone on its stand
    lyrics: ["M9 5.5a3 3 0 0 1 6 0v5a3 3 0 0 1-6 0z", "M5.5 10.5a6.5 6.5 0 0 0 13 0", "M12 17v3.5M8.5 21h7"],
    // two notes beamed together, as a score writes them
    score: ["M9 18V6l11-2.5v12", "M9 9.5l11-2.5", "M4 18a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0",
      "M15 15.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0"],
    // an arrow down onto a line: a copy brought here (Fetch, a file downloaded, a PDF exported), and nothing else
    download: ["M12 3.5v11", "M7.5 10l4.5 4.5 4.5-4.5", "M4.5 20h15"],
    open: ["M5 12h14", "M13 6l6 6-6 6"],
    away: ["M8 16l8.5-8.5", "M9.5 7.5h7v7"],  // out to a site, in a new tab
    chevron: ["M6 9l6 6 6-6"],
    search: ["M4 10.5a6.5 6.5 0 1 0 13 0a6.5 6.5 0 1 0-13 0", "M15.5 15.5l5 5"],
    // the toolbar's: Filter's sliders, Sort's lines shortening by an arrow down
    sliders: ["M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12", "M14 6a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
      "M8 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0", "M16 18a2 2 0 1 0 4 0a2 2 0 1 0-4 0"],
    sort: ["M7 4v16M3 16l4 4 4-4", "M14 6h7M14 12h5M14 18h3"],
    refresh: ["M20 12a8 8 0 1 1-2.34-5.66L20 8.5", "M20 3.5v5h-5"],
    book: ["M5 19.5V4.5A1.5 1.5 0 0 1 6.5 3H19v15H6.5A1.5 1.5 0 0 0 5 19.5a1.5 1.5 0 0 0 1.5 1.5H19v-3",
      "M12 7v6M9 10h6"],
    trash: ["M4 6.5h16", "M9.5 6.5v-2a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v2",
      "M6 6.5l1 13a1.5 1.5 0 0 0 1.5 1.5h7a1.5 1.5 0 0 0 1.5-1.5l1-13", "M10 10.5v6.5M14 10.5v6.5"],
    question: ["M9 9a3 3 0 1 1 4.4 2.7c-.9.5-1.4 1-1.4 2.1v.4", "M12 17.6v.01"],
    info: ["M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0", "M12 11v5.5", "M12 7.5v.01"],
    check: ["M5 12.5l4.5 4.5L19 7.5"],
    close: ["M6 6l12 12M18 6L6 18"],
    plus: ["M12 5v14M5 12h14"],
    minus: ["M5 12h14"],
    phone: ["M8.5 2.5h7A1.5 1.5 0 0 1 17 4v16a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 7 20V4a1.5 1.5 0 0 1 1.5-1.5z",
      "M11 18.5h2"],
    // a recording's ▶ and ❚❚ (a card's own audio, card.js autoRows)
    play: ["M8 5.5v13l10.5-6.5z"],
    pause: ["M8.5 5.5v13", "M15.5 5.5v13"],
    // an index read in part: a pie with a slice cut
    part: ["M12 3v9h9", "M21 12a9 9 0 1 1-9-9"],
    // the Journal's and the Sync tab's: one that waits, a file sent out, another computer
    clock: ["M3.5 12a8.5 8.5 0 1 0 17 0a8.5 8.5 0 1 0-17 0", "M12 7.5V12l3 2"],
    upload: ["M12 14.5v-11", "M7.5 8L12 3.5 16.5 8", "M4.5 14v4.5A1.5 1.5 0 0 0 6 20h12a1.5 1.5 0 0 0 1.5-1.5V14"],
    computer: ["M4.5 4h15A1.5 1.5 0 0 1 21 5.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 14.5v-9A1.5 1.5 0 0 1 4.5 4z",
      "M8.5 20h7M12 16v4"],
  };
  const SVG = "http://www.w3.org/2000/svg";
  // A glyph (``name``, of GLYPHS) as inline SVG, a text's height unless a stylesheet sizes it: named ``label`` for a
  // screen reader and titled so for the pointer, else unheard, as the words beside it say what it is.
  const glyph = (name, label) => {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("class", "glyph glyph-" + name);
    for (const [attr, value] of [["viewBox", "0 0 24 24"], ["width", "1em"], ["height", "1em"], ["fill", "none"],
      ["stroke", "currentColor"], ["stroke-width", "1.8"], ["stroke-linecap", "round"], ["stroke-linejoin", "round"],
      ["focusable", "false"]]) {
      svg.setAttribute(attr, value);
    }
    if (label) {
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", String(label));
      const title = document.createElementNS(SVG, "title");
      title.textContent = String(label);
      svg.appendChild(title);
    } else {
      svg.setAttribute("aria-hidden", "true");
    }
    for (const d of own.call(GLYPHS, name) ? GLYPHS[name] : []) {
      const path = document.createElementNS(SVG, "path");
      path.setAttribute("d", d);
      svg.appendChild(path);
    }
    return svg;
  };
  // Its site's own icon, inlined as a data: URI, else its lettered badge; a glyph for the audio model
  // and the inbox (icons.py). Each is named for a screen reader: "from LaCuerda".
  const ICONS = icons && typeof icons === "object" ? icons : {};
  const PNG_URI = /^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/;
  const sourceMark = (key) => {
    if (typeof key !== "string" || !key) return null;
    const info = own.call(ICONS, key) && ICONS[key] && typeof ICONS[key] === "object" ? ICONS[key] : {};
    const name = "from " + String(info.name || key);
    let mark;
    if (typeof info.src === "string" && PNG_URI.test(info.src)) {
      mark = el("img", "source");
      mark.setAttribute("src", info.src);
      mark.setAttribute("alt", name);
      mark.setAttribute("width", "16");
      mark.setAttribute("height", "16");
    } else {
      mark = el("span", info.glyph ? "source glyph" : "source letters",
        String(info.letters || key.slice(0, 2).toUpperCase()));
      mark.setAttribute("role", "img");
      mark.setAttribute("aria-label", name);
    }
    mark.title = name;
    mark.dataset.source = key;
    return mark;
  };
  // Which sites have a song of yours (``sites``, song_sites.py), as its card shows them (card.js): each site's mark, in
  // its colours where the site has it, grey where it had nothing, fainter and dashed where it wasn't asked yet; its
  // tooltip and its name say which.
  const SITE_STATES = ["have", "none", "unasked"];
  const siteMarks = (sites) => {
    const box = el("span", "line-sites");
    for (const site of listOf(sites)) {
      const mark = site && typeof site === "object" ? sourceMark(String(site.source || "")) : null;
      if (!mark) continue;
      mark.dataset.state = SITE_STATES.indexOf(site.state) >= 0 ? site.state : "unasked";
      const said = String(site.said || "");
      mark.title = said;
      mark.setAttribute(mark.localName === "img" ? "alt" : "aria-label", said);
      box.appendChild(mark);
    }
    return box;
  };
  const safeHref = (href, external) => {
    const value = String(href || "");
    if (external) return /^https?:/i.test(value) ? value : "#";
    return /^[a-z][a-z0-9+.-]*:/i.test(value) || value.startsWith("/") ? "#" : value;
  };
  // A link of an item ({label, href, source}); a file of the library's that is a download (a Guitar Pro file, a
  // score) names the file it saves (``download``: "Eagles - Hotel California (2).gp5"), as caracole serve's header does.
  const link = (item, cls, external) => {
    const a = el("a", cls, String(item.label || "") + (external ? " ↗" : ""));
    a.href = safeHref(item.href, external);
    if (external) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    } else if (typeof item.download === "string" && item.download) {
      a.setAttribute("download", item.download);
    }
    const mark = sourceMark(item.source);  // after the label, so the link reads "Sheet PDF from LaCuerda"
    if (mark) {
      a.classList.add("sourced");
      a.appendChild(mark);
    }
    return a;
  };
  let rowSerial = 0;
  const isWeb = (href) => /^https?:/i.test(String(href || ""));
  // A title that opens what its line's main button opens: around the heading, so the heading
  // stays the song's name alone. Out of the Tab order: the button, which says what it opens, is the keyboard's.
  const titleLink = (href, heading) => {
    const external = isWeb(href);
    const a = el("a", "line-title");
    a.href = safeHref(href, external);
    if (external) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    }
    a.tabIndex = -1;
    a.appendChild(heading);
    return a;
  };
  // An artist's name that searches for them (``onSearch``: the search box filled with it, as typing it would): a
  // button, the name alone, which a header and a line show as they show a name.
  const artistSearch = (name, onSearch, cls) => {
    const who = el("button", cls ? "artist artist-search " + cls : "artist artist-search");
    who.type = "button";
    who.title = "Search " + name;
    who.appendChild(el("span", "artist-name", name));
    who.addEventListener("click", onSearch);
    return who;
  };
  // A line's artist (``cls``, its place): the name that searches for them (``onSearch``), else the name
  // alone.
  const artistOf = (name, onSearch, cls) => (typeof onSearch === "function" ? artistSearch(name, onSearch, cls)
    : el("span", cls, name));
  const shortKey = (key) => String(key).replace(/ minor$/, "m").replace(/ major$/, "");
  // A key as a line shows it ("Am"), and as a screen reader hears it ("Key A minor (from the tab)").
  const keyMark = (cls, r) => {
    const said = String(r.keyText || "Key " + keyName(r.key));
    const key = el("span", cls);
    key.title = said;
    const shown = el("span", null, shortKey(r.key));
    shown.setAttribute("aria-hidden", "true");
    key.appendChild(shown);
    key.appendChild(el("span", "visually-hidden", said));
    return key;
  };
  const linkGroup = (group) => {
    if (group instanceof Node) return group;
    const items = listOf(group && group.links).filter((item) => item && typeof item === "object");
    if (!items.length) return null;
    const box = el("div", "row-group");
    if (group.heading) box.appendChild(el("p", "subhead", group.heading));
    const line = el("div", "actions");
    for (const item of items) line.appendChild(link(item, "btn small", isWeb(item.href)));
    box.appendChild(line);
    return box;
  };
  // What a line's chevron shows (``more``), folded under it: the button ("line-more") and its panel ("line-panel") go
  // at the line's end; nothing more to show, no button. A line unfolds in place, and its button is no icon at all (the
  // owner's choice of 2026-11-22, for the room it took): out of sight (rows.css), the keyboard's and a screen reader's
  // disclosure, pressed by a click on the line's own row, its name or its blank space (below), never on a link, a
  // button or a field in it, nor in its open panel.
  // ``more`` a function: what it returns is made the first time the button opens it (``built``), so the button is
  // always drawn and its panel, empty and hidden until then, has its id from the start, which the button names.
  // ``onToggle(open, panel, event)``: after every open or close (``event``, the click), the panel shown or hidden.
  const foldMore = (item, title, more, onToggle) => {
    const later = typeof more === "function";
    const extra = later ? [] : listOf(more).map(linkGroup).filter(Boolean);
    if (!later && !extra.length) return;
    let built = !later;
    const panel = el("div", "line-panel");
    rowSerial += 1;
    panel.id = "line-more-" + rowSerial;
    panel.hidden = true;
    for (const node of extra) panel.appendChild(node);
    const button = el("button", "line-more");
    button.type = "button";
    button.setAttribute("aria-expanded", "false");
    button.setAttribute("aria-controls", panel.id);
    button.title = "More: " + title;
    button.appendChild(el("span", "visually-hidden", "More: " + title));
    button.addEventListener("click", (e) => {
      const open = button.getAttribute("aria-expanded") !== "true";
      if (open && !built) {
        built = true;
        panel.append(...listOf(more()).map(linkGroup).filter(Boolean));
      }
      button.setAttribute("aria-expanded", String(open));
      panel.hidden = !open;
      if (typeof onToggle === "function") onToggle(open, panel, e);
    });
    item.appendChild(button);
    item.appendChild(panel);
  };
  // A click on a line's own row presses its chevron, heard once for the page (so that a line library.js's refill drew
  // into another's place, with its chevron and panel, is heard as it is now), however many kits the page makes
  // (library.js and sites.js make three: each its own listener would press it three times, open, closed, open).
  // Not on what does something of its own (a link, a button, a field, a summary), nor on what left the line as its own
  // click was handled (Undo, whose request's line is drawn again), nor in its panel (a song's card, under its line),
  // nor while Select ticks lines (select.js: a tap on a line is its tick), nor at the end of a text being selected.
  const OWN = "a, button, input, select, textarea, label, summary, [role=button], [contenteditable]";
  if (!caracoleRows.linesHeard) {
    caracoleRows.linesHeard = true;
    document.addEventListener("click", (e) => {
      const at = e.target instanceof Element ? e.target : null;
      const item = at ? at.closest(".line") : null;
      const more = item ? item.querySelector(":scope > .line-more") : null;
      if (!more || at === more || item.closest(".selecting")) return;
      const panel = document.getElementById(more.getAttribute("aria-controls") || "");
      if (panel && panel.contains(at)) return;
      const does = at.closest(OWN);
      if (does && item.contains(does)) return;
      if (window.getSelection && String(window.getSelection())) return;
      more.click();
    });
  }
  const mainAction = (r) => (r.action instanceof Node ? r.action
    : r.action && typeof r.action === "object" ? link(r.action, "btn small primary", isWeb(r.action.href)) : null);
  // A list's line: index.html's songs, under their artist's name. Its title, which opens what
  // ``href`` says, and right after it ``plays``, a song of yours' button for each thing to play from (card.js plays:
  // none of them first); then the artist (where no group above names it: ``onSearch`` makes it what a group's name
  // is, artistOf), the status's badges, and a site's song's marks of where it came from (``sources``,
  // else ``source``); its key, in muted bold letters; its main action; and its chevron, drawn nowhere (foldMore). One
  // line from 720px; on a phone the title and its buttons, the action and the key, and under them the artist and the
  // badges, when there are any.
  const resultRow = (result) => {
    const r = result && typeof result === "object" ? result : {};
    const title = String(r.title || "");
    const artist = String(r.artist || "");
    const line = el("article", "line");
    line.tabIndex = -1;
    if (r.status) line.dataset.status = String(r.status);
    const heading = el("h3", null, title);
    heading.title = title;
    let named = el("div", "line-title");
    if (r.href) {
      named = titleLink(r.href, heading);
    } else {
      named.appendChild(heading);
      if (r.plays instanceof Node) named.appendChild(r.plays);  // never inside a link: each is one of its own
    }
    line.appendChild(named);
    const meta = el("div", "line-meta");
    if (artist) meta.appendChild(artistOf(artist, r.onSearch, "line-by"));
    const status = el("span", "line-status");
    for (const badge of listOf(r.badges)) {
      if (badge && badge.text) status.appendChild(el("span", "badge " + String(badge.kind || ""), badge.text));
    }
    if (r.facts) {
      const facts = status.appendChild(el("span", "line-facts", r.facts));
      facts.title = String(r.facts);  // the whole of it, where its column cuts it short
    }
    if (status.childNodes.length) meta.appendChild(status);
    const marks = el("span", "line-sources");
    const sources = listOf(r.sources).length ? listOf(r.sources) : [r.source];
    for (const key of sources.filter((k, n) => sources.indexOf(k) === n)) {
      const mark = sourceMark(key);
      if (mark) marks.appendChild(mark);
    }
    if (marks.childNodes.length) meta.appendChild(marks);
    line.appendChild(meta);
    if (typeof r.key === "string" && r.key) line.appendChild(keyMark("line-key", r));
    const action = el("div", "line-action");
    const main = mainAction(r);
    if (main) action.appendChild(main);
    line.appendChild(action);
    foldMore(line, title, r.more, r.onToggle);
    return line;
  };

  // --- the offline indexes' hits, as /api/search and /api/artist give them --------------------------
  // index.html's search draws each song as a line (indexLine, below), its sites' rows on it.
  const many = (n, word) => Number(n || 0).toLocaleString("en") + " " + word + (Number(n) === 1 ? "" : "s");
  // A stored day in full, "22 October 2026", for a chip's tooltip, the day its chip says (caracoleDay): a day alone as
  // it is, a time's in this device's zone. Anything else as it is.
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
    "November", "December"];
  const dayOf = (stamp) => {
    const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(stamp || ""));
    const at = day ? new Date(Number(day[1]), Number(day[2]) - 1, Number(day[3])) : new Date(String(stamp || ""));
    return stamp && !Number.isNaN(at.getTime()) ? { year: at.getFullYear(), month: at.getMonth(), date: at.getDate() }
      : null;
  };
  const dayLong = (stamp) => {
    const d = dayOf(stamp);
    return d ? d.date + " " + MONTHS[d.month] + " " + d.year : String(stamp || "").slice(0, 10);
  };
  const button = (label, cls, onclick, aria) => {
    const b = el("button", "btn " + (cls || "small"), label);
    b.type = "button";
    if (aria) b.setAttribute("aria-label", aria);
    b.addEventListener("click", onclick);
    return b;
  };
  // A line's button that looks a song up now (a song of yours' Fetch now, a site's song's Get it, Add again): the
  // download glyph alone, in the accent, named ``aria`` for a screen reader and the pointer's tooltip; ``onclick``
  // what it does, or none for a form's submit button (library.js fetchForm). Nothing is sent before it is pressed.
  const fetchIcon = (aria, onclick) => {
    const b = el("button", "btn small primary line-fetch");
    b.type = onclick ? "button" : "submit";
    b.setAttribute("aria-label", aria);
    b.title = aria;
    b.appendChild(glyph("download"));
    if (onclick) b.addEventListener("click", onclick);
    return b;
  };
  const KINDS = { chords: "Chords", tabs: "Tab", ukulele: "Ukulele chords" };
  // What a line is for, when it is one instrument's (``instruments``: "ukulele", UG's Ukulele Chords; "harmonica",
  // a harmonica tab of harptabs.com; "score", the scores you filed): a badge each, as a source
  // has its mark. Nothing is left out for it: a chord sheet is every instrument's, and says nothing.
  const INSTRUMENTS = { ukulele: "Ukulele", harmonica: "Harmonica", score: "Score", guitar: "Guitar", bass: "Bass",
    mandolin: "Mandolin", banjo: "Banjo" };  // the last four, gametabs.net's tabs' (``instruments``, as its pages name them)
  const instrumentBadges = (instruments) => listOf(instruments)
    .filter((x, n, all) => own.call(INSTRUMENTS, x) && all.indexOf(x) === n)
    .map((x) => ({ kind: "instrument " + x, text: INSTRUMENTS[x] }));
  // The sites whose index names a title alone, the instrument their pages are for, and what a line of one says (iReal
  // Pro's: a thread unread whose name gives no by-line).
  const SAME = "same title, maybe another song";
  const TITLE_SITES = { harptabs: { name: "harptabs", instrument: "harmonica", said: SAME },
    ireal: { name: "iReal Pro", instrument: "", said: "a thread not read yet, its name alone" } };
  // An Ultimate Guitar song's instruments, by its tabs per type: ukulele, when UG has its Ukulele Chords.
  const ugInstruments = (c) => (c && typeof c === "object" && Number(c.ukulele) > 0 ? ["ukulele"] : []);
  // A song's sheet viewer or PDF, as its line opens it: a link of the library's, relative to the page.
  const opener = (files) => listOf(files).find((f) => f && f.primary && /[.](html|pdf)$/i.test(String(f.name || "")))
    || null;
  const yours = (hit) => (hit && hit.library && typeof hit.library === "object" ? hit.library : null);
  // A song of yours that caracole has found a sheet for (not one still wanted, ignored or never fetched): what a
  // search's results set apart (rows.css, a line of class ``have``).
  const held = (mine) => Boolean(mine) && mine.status === "found";
  // A track's instruments as badges: gametabs.net names them ("Guitar", "Bass").
  const gameInstruments = (hit) => listOf(hit && hit.instruments).map((x) => String(x).toLowerCase());
  // --- index.html's search: a song of the sites a line, under its artist's header --------------------
  // "chords ×9 · tabs ×2": an Ultimate Guitar song's tabs per type, as a line counts them. The index holds no
  // ratings (only the sheets caracole fetched have them), so a line never shows stars.
  const TIMES = { chords: "chords", tabs: "tabs", ukulele: "ukulele chords" };
  const tabCounts = (c) => Object.entries(c && typeof c === "object" ? c : {})
    .map(([kind, n]) => (own.call(TIMES, kind) ? TIMES[kind] : kind) + " ×" + Number(n || 0)).join(" · ");
  const https = (url) => /^https:[/][/]/i.test(String(url || ""));
  // An iReal Pro thread never read, named from its name (``read`` false): its words, and its Fetch's.
  const THREAD_SAID = "thread not read yet";
  const THREAD_FETCH = "Reads this iReal Pro thread and keeps its chart as the song's sheet";
  const THREAD_NAMED = "Named from the thread's name: caracole hasn't read it yet.";
  // An informational sentence behind an ⓘ (the owner's pick 6.b of 2026-12-01: a warning, an error, a request's
  // outcome or a command keeps its words): a small button named ``name`` (else "About this"), its hover or tap showing
  // ``words`` in a popover beside it; the words are in the page all along, clipped while it is closed, and describe the
  // button, so a screen reader hears them. A second tap, a press elsewhere or Escape on it closes it.
  let tipSerial = 0;
  // A tip's opening and closing (``box``, its ``go`` button), the ⓘ's and tapTip's alike.
  const toggles = (box, go) => {
    const away = (e) => { if (!box.contains(e.target)) shut(); };
    const shut = () => {
      go.setAttribute("aria-expanded", "false");
      document.removeEventListener("click", away, true);
    };
    go.addEventListener("click", () => {
      if (go.getAttribute("aria-expanded") === "true") {
        shut();
        return;
      }
      go.setAttribute("aria-expanded", "true");
      document.addEventListener("click", away, true);
    });
    box.addEventListener("keydown", (e) => {
      if (e.key !== "Escape" || go.getAttribute("aria-expanded") !== "true") return;
      e.stopPropagation();
      shut();
    });
  };
  const infoTip = (words, name) => {
    const box = el("span", "info-tip");
    const go = box.appendChild(el("button", "info-tip-btn"));
    go.type = "button";
    go.setAttribute("aria-label", name || "About this");
    go.setAttribute("aria-expanded", "false");
    go.appendChild(glyph("info"));
    const text = box.appendChild(el("span", "info-tip-text", words));
    tipSerial += 1;
    text.id = "info-tip-" + tipSerial;
    text.setAttribute("role", "note");
    go.setAttribute("aria-describedby", text.id);
    toggles(box, go);
    return box;
  };
  // A label whose tooltip says more (the owner's card pass of 2026-12-01: the key's source, the day's whole date, a
  // site's state): ``shown`` (a text or a node) in a button whose name is ``words`` (in it, visually hidden), and the
  // same words in a popover a hover (where the pointer hovers) or a tap shows, as the ⓘ's, so a touch screen keeps what
  // a mouse's tooltip said. ``cls`` names its box.
  const tapTip = (shown, words, cls) => {
    const box = el("span", "info-tip tap-tip" + (cls ? " " + cls : ""));
    const go = box.appendChild(el("button", "info-tip-btn tap-tip-btn"));
    go.type = "button";
    go.setAttribute("aria-expanded", "false");
    const seen = go.appendChild(shown instanceof Node ? el("span", "tap-tip-shown") : el("span", "tap-tip-shown", shown));
    if (shown instanceof Node) seen.appendChild(shown);
    seen.setAttribute("aria-hidden", "true");
    go.appendChild(el("span", "visually-hidden", words));
    box.appendChild(el("span", "info-tip-text", words)).setAttribute("aria-hidden", "true");
    toggles(box, go);
    return box;
  };
  // One song of the offline indexes (``item``): each site's row of it, as /api/search gives them (``ug``, an Ultimate
  // Guitar song; ``lacuerda`` and ``gtptabs``, a song of theirs; ``removed``, a song caracole removed), on one line
  // with each site's mark and its counts, and its identity (``key``) as the line's ``data-hit``. Get it looks the
  // song up as Ultimate Guitar's song (whose lookup gets gtptabs.com's Guitar Pro file too), else keeping
  // LaCuerda's sheet, else by its names; a removed song's is Add again, which asks for it again as the request form
  // does. Its name, as its blank space, opens its card (foldMore; the owner's pick B4 of 2026-12-19), drawn as a song of
  // yours' is: at its head its name, its artist and Fetch (the line's own button, its word shown); then Versions, with how
  // many on how many sites, and a tile a kind (``kinds``), which ``acts.tiles`` draws (card.js siteTiles).
  // ``acts``: { get, again }, each called (pick, display, line, button), and ``tiles``: ``pick`` is the form
  // POST /lookup takes (a song of yours by its id, else its artist and title; the UG song, the tab).
  const indexLine = (item, acts) => {
    const it = item && typeof item === "object" ? item : {};
    const rowOf = (x) => (x && typeof x === "object" ? x : null);
    const ug = rowOf(it.ug);
    const lc = rowOf(it.lacuerda);
    const gtp = rowOf(it.gtptabs);
    const ht = rowOf(it.harptabs);
    const gt = rowOf(it.gametabs);
    const ir = rowOf(it.ireal);
    const mine = [ug, lc, gtp, ht, gt, ir].map(yours).find(Boolean) || null;  // a song of yours the page has no line of yet
    const gone = mine ? null : rowOf(it.removed);
    const first = ug || lc || gtp || ht || gt || ir || gone || {};
    const title = String(first.title || "");
    const artist = String(first.artist || "");
    const display = mine ? String(mine.display || "") : artist + " - " + title;
    const pick = (extra) => Object.assign(mine ? { song: mine.id, identity: mine.identity } : { artist, title }, extra);
    const chords = Boolean(lc) && https(lc.sheet) && https(lc.url);
    const sheet = chords ? { lacuerda: String(lc.url) } : {};
    const harp = ht && https(ht.url) ? { harptabs: String(ht.url) } : null;
    const game = gt && https(gt.url) ? { gametabs: String(gt.url) } : null;
    const chart = ir && https(ir.url) ? { ireal: String(ir.url) } : null;  // iReal Pro's chart, kept as the sheet
    const thread = Boolean(ir) && ir.read === false;
    const a = acts && typeof acts === "object" ? acts : {};
    let line = null;
    const here = () => line;
    let main;
    if (gone) {
      const back = { artist, title };
      main = fetchIcon("Add " + display + " again", (e) => a.again(back, display, here(), e.currentTarget));
      main.title = "Back into wanted.txt, and fetched";
    } else {
      const chosen = ug ? pick({ ug: ug.ug }) : chords ? pick(sheet) : chart ? pick(chart) : harp ? pick(harp)
        : game ? pick(game) : pick(sheet);
      main = fetchIcon((mine ? "Fetch " + display + " again" : "Fetch " + display) + (ug ? " from UG"
        : chords ? " from LaCuerda" : chart && thread ? ", reading its iReal Pro thread"
          : chart ? " with its iReal Pro chart" : harp ? " with its harptabs harmonica tab"
          : game ? " with its gametabs tab" : gtp ? " with a Guitar Pro file from gtptabs" : ""),
      (e) => a.get(chosen, display, here(), e.currentTarget));
      main.title = ug ? "Fetches songs"
        : chords ? "Fetches the song and keeps this LaCuerda sheet"
        : chart ? (thread ? THREAD_FETCH : "Fetches the song and keeps this iReal Pro chart as its sheet")
        : harp ? "Fetches the song and keeps this harptabs tab"
        : game ? "Fetches the song and keeps this gametabs tab"
        : gtp ? "Fetches the sheet, then a Guitar Pro file from gtptabs"
        : "Fetches the song. LaCuerda has no chords for it.";
    }
    main.appendChild(el("span", "line-word", gone ? "Add again" : mine ? "Fetch again" : "Fetch"));  // an open card's
    // What the sites have of it, a kind each, in the order of a song of yours' tiles: { kind, glyph, name, unit, count,
    // rows, page }: ``rows``, a version each ({ source, name, note, url, site, said, fetch, tip }: ``fetch(button)`` what
    // its Fetch does, none where there is nothing to keep), or ``page``, the one page it opens.
    const kinds = [];
    const fetches = (extra) => (button) => a.get(pick(extra), display, here(), button);
    const kindOf = (kind, name, unit, rows, count, more) => {
      if (rows.length) kinds.push(Object.assign({ kind, glyph: kind, name, unit, rows, count }, more));
    };
    const tabs = ug ? listOf(ug.tabs).filter((t) => t && typeof t === "object") : [];
    const ofType = (type) => Number(ug && ug.counts && ug.counts[type]) || 0;
    const ugVersions = (type) => tabs.filter((t) => t.type === type).map((t, n) => ({ source: "ug",
      name: "Version " + (n + 1), note: t.label ? String(t.label) : "", url: t.url, site: "UG",
      said: KINDS[type] + " " + (n + 1) + " of " + (ofType(type) || n + 1) + (t.label ? " · " + t.label : "") + ", " + display,
      fetch: fetches({ ug: ug.ug, tab: t.url }) }));
    const lcCount = lc ? Number(lc.versions) || 1 : 0;
    const irCount = ir ? Number(ir.uploads) || 1 : 0;
    kindOf("sheet", "Chords", "version", [...ugVersions("chords"),
      ...(lc ? [{ source: "lacuerda", name: "LaCuerda", note: chords ? many(lcCount, "version") : "no chords",
        url: lc.url, site: "LaCuerda", said: display + ", keeping LaCuerda's sheet", fetch: chords ? fetches(sheet) : null }] : []),
      ...(ir ? [{ source: "ireal", name: thread ? "iReal Pro thread" : "iReal Pro chart", note: thread ? "not read yet" : "",
        tip: thread ? THREAD_NAMED : "", url: ir.url, site: "iReal Pro", said: display + (thread
          ? ", reading iReal Pro's thread for its chart" : ", keeping iReal Pro's chart as its sheet"),
        fetch: chart ? fetches(chart) : null }] : [])], ofType("chords") + lcCount + irCount);
    const gtpCount = gtp ? Number(gtp.uploads) || 1 : 0;
    if (gtp) {
      kinds.push({ kind: "guitar", glyph: "guitarpro", name: "Guitar Pro", unit: "file", count: gtpCount, rows: [],
        page: { href: gtp.url, source: "gtptabs", site: "gtptabs" } });
    }
    kindOf("tab", "Tab", "version", ugVersions("tabs"), ofType("tabs"));
    kindOf("ukulele", "Ukulele", "version", ugVersions("ukulele"), ofType("ukulele"));
    const harps = ht ? listOf(ht.tabs).filter((t) => t && typeof t === "object" && https(t.url)) : [];
    kindOf("harmonica", "Harmonica", "tab", harps.map((t) => ({ source: "harptabs", name: String(t.title || ""),
      note: [t.key ? "key " + String(t.key) : "", Number(t.views) ? many(t.views, "view") : ""].filter(Boolean).join(" · "),
      url: t.url, site: "harptabs", said: display + " with the tab " + String(t.title || ""),
      fetch: fetches({ harptabs: String(t.url) }) })), harps.length);
    const games = gt ? listOf(gt.tabs).filter((t) => t && typeof t === "object" && https(t.url)) : [];
    kindOf("gametab", "Game tab", "tab", games.map((t, n) => ({ source: "gametabs", name: "Tab " + (n + 1),
      note: [...listOf(t.instruments), ...listOf(t.composers).map((c) => "by " + c),
        Number(t.views) ? many(t.views, "view") : ""].filter(Boolean).join(" · "),
      url: t.url, site: "gametabs", said: display + " with Tab " + (n + 1),
      fetch: fetches({ gametabs: String(t.url) }) })), games.length);
    const opens = mine ? opener(mine.links) : null;
    if (opens) {
      kinds.push({ kind: "yours", glyph: "book", name: "In your library", from: opens.label, rows: [], count: 0,
        page: { href: opens.href, source: opens.source } });
    }
    const sites = kinds.flatMap((k) => (k.rows.length ? k.rows.map((x) => x.source) : k.count ? [k.page.source] : []))
      .filter((x, n, all) => all.indexOf(x) === n);
    const total = kinds.reduce((n, k) => n + k.count, 0);
    const only = sites.length === 1 && own.call(ICONS, sites[0]) && ICONS[sites[0]] ? ICONS[sites[0]].name : "";
    const count = total ? many(total, "version") + " on " + (only || many(sites.length, "site")) : "";
    const tiles = typeof a.tiles === "function" ? a.tiles(kinds, display, count) : null;
    const more = [];
    if (tiles) more.push(tiles);
    const facts = [ug ? tabCounts(ug.counts) : "",
      lc ? "LaCuerda ×" + (Number(lc.versions) || 1) + (chords ? "" : " no chords") : "",
      gtp ? "Guitar Pro file" + ((Number(gtp.uploads) || 1) > 1 ? " ×" + Number(gtp.uploads) : "") : "",
      ht ? "harmonica tab" + ((Number(ht.uploads) || 1) > 1 ? " ×" + Number(ht.uploads) : "") : "",
      gt ? "game tab" + ((Number(gt.uploads) || 1) > 1 ? " ×" + Number(gt.uploads) : "") : "",
      ir ? (thread ? THREAD_SAID : "iReal Pro chart" + ((Number(ir.uploads) || 1) > 1 ? " ×" + Number(ir.uploads) : ""))
        : ""];
    const badges = gone ? [{ kind: "removed", text: "Removed " + caracoleDay(gone.removed_at) }]
      : mine ? [{ kind: "found", text: "In your library" }] : [];
    line = resultRow({ title, artist, onSearch: searchesFor(artist),
      sources: [ug && "ug", lc && "lacuerda", ir && "ireal", gtp && "gtptabs", ht && "harptabs", gt && "gametabs"]
        .filter(Boolean),
      facts: facts.filter(Boolean).join(" · "),
      badges: [...badges, ...instrumentBadges([...(ug ? ugInstruments(ug.counts) : []), ...(ht ? ["harmonica"] : []),
        ...(gt && !ug && !lc && !gtp && !ht ? gameInstruments(gt) : [])])],
      action: main, more, status: gone ? "removed" : "" });
    line.classList.add("hit");
    // Closed, the line says the artist and the song; of what the sites have of it, a quiet glyph a kind (the owner's ask
    // of 2026-12-19), its counts, badges and sites' marks a screen reader's and the tooltip's (rows.css), and its card's.
    const there = kinds.filter((k) => k.kind !== "yours" && (k.page || k.rows.some((x) => x.fetch)));
    if (there.length) {
      const holds = el("span", "line-holds");
      for (const name of there.map((k) => k.glyph).filter((x, n, all) => all.indexOf(x) === n)) holds.appendChild(glyph(name));
      holds.title = facts.filter(Boolean).join(" · ");
      line.querySelector(".line-meta").appendChild(holds);
    }
    if (held(mine)) line.classList.add("have");
    if (gone) line.classList.add("removed-hit");
    line.dataset.hit = String(it.key || "");
    // The source its Fetch keeps first (``chosen``'s order), then the line's others.
    line.dataset.source = ug ? "ug" : chords ? "lacuerda" : chart ? "ireal" : harp ? "harptabs" : game ? "gametabs"
      : lc ? "lacuerda" : gtp ? "gtptabs" : ht ? "harptabs" : gt ? "gametabs" : ir ? "ireal" : "removed";
    if (ug) line.dataset.ug = String(ug.ug || "");
    return line;
  };
  // A page of a site whose index names a title alone (harptabs.com's, a harmonica tab; iReal Pro's thread of no
  // by-line: its ``source``, harptabs.com's when none), so a possible match: a link to open.
  const titleLine = (h) => {
    const hit = h && typeof h === "object" ? h : {};
    const title = String(hit.title || "");
    const source = own.call(TITLE_SITES, String(hit.source)) ? String(hit.source) : "harptabs";
    const site = TITLE_SITES[source];
    const line = resultRow({ title, sources: [source], facts: site.said,
      badges: instrumentBadges([site.instrument]), action: { label: "Open", href: hit.url } });
    const open = line.querySelector(".line-action a");
    if (open) open.setAttribute("aria-label", "Open " + title + " on " + site.name + ", new tab");
    line.classList.add("hit");
    line.dataset.source = source;
    line.dataset.hit = source + ":" + String(hit.url || "");
    return line;
  };
  // A job of LaCuerda's index queued (POST ``address``, the form ``body``), then followed until it is over;
  // ``said(text)`` hears how it goes, in ``words`` (``asking``, ``running``; ``failed``, a refusal without words).
  // Resolves with the job, or with why there is none.
  const queueAndFollow = (address, body, said, words) => new Promise((resolve) => {
    const gone = () => resolve({ error: "No answer from caracole serve. Is it running?" });
    said(words.asking);
    fetch(address, { method: "POST", body, headers: { Accept: "application/json" } })
      .then((r) => r.json().catch(() => null).then((data) => ({ ok: r.ok, data })))
      .then(({ ok, data }) => {
        if (!ok || !data || typeof data.url !== "string" || !/^[/]api[/]jobs[/]\d+$/.test(data.url)) {
          resolve({ error: (data && data.error) || words.failed });
          return;
        }
        const follow = () => fetch(data.url, { cache: "no-store", headers: { Accept: "application/json" } })
          .then((r) => (r.ok ? r.json() : null))
          .then((job) => {
            if (!job || typeof job !== "object") {
              resolve({ error: "Request lost. caracole serve may have restarted." });
            } else if (job.active) {
              said(job.state === "queued" ? "Waiting for the one before" : words.running);
              setTimeout(follow, 700);
            } else {
              resolve({ job });
            }
          }, gone);
        follow();
      }, gone);
  });
  // Read a LaCuerda artist's page now (POST lacuerda/artist: caracole lacuerda --artist, a job in the queue), by
  // the slug of a page the index lists (``who.slug``) or by a name (``who.name``), or a harptabs.com artist's (POST
  // harptabs/artist: caracole harptabs --artist), by its path (``who.harptabs``), or an Ultimate Guitar artist's
  // page that UG's artist directory names (POST ug/link: caracole ug --link), by its address (``who.ugPage``), then
  // follow the job until it is over; ``said(text)`` hears how it goes. Resolves with the job, or with why there is none.
  const readArtistPage = (csrf, who, said) => {
    const w = who && typeof who === "object" ? who : {};
    if (w.ugPage) {
      return queueAndFollow("ug/link", new URLSearchParams({ csrf: String(csrf || ""), url: String(w.ugPage) }),
        said, { asking: "Asking", running: "Reading their page on UG", failed: "Page not read." });
    }
    if (w.harptabs) {
      return queueAndFollow("harptabs/artist", new URLSearchParams({ csrf: String(csrf || ""), path: String(w.harptabs) }),
        said, { asking: "Asking", running: "Reading harptabs",
          failed: "Page not read." });
    }
    const body = new URLSearchParams(w.slug ? { csrf: String(csrf || ""), slug: String(w.slug) }
      : { csrf: String(csrf || ""), name: String(w.name || "") });
    return queueAndFollow("lacuerda/artist", body, said, { asking: "Asking",
      running: "Reading LaCuerda", failed: "Page not read." });
  };
  // LaCuerda's own search for a query, now (POST lacuerda/search: caracole lacuerda --search, a job in the queue),
  // sent by the page by itself, or ``byHand`` (its button); then the job followed, as readArtistPage does.
  const searchLaCuerda = (csrf, query, byHand, said) => {
    const body = new URLSearchParams({ csrf: String(csrf || ""), q: String(query || "") });
    if (byHand) body.set("by_hand", "1");
    const searching = "Searching LaCuerda for “" + String(query || "") + "”";
    return queueAndFollow("lacuerda/search", body, said, { asking: searching, running: searching,
      failed: "LaCuerda not searched." });
  };
  // LaCuerda's own search for the query a page shows the results of (/api/search's ``lacuerda_search``, the gate:
  // its ``state``, the ``query`` and its ``key``), one line under the results. State "auto": sent by itself once
  // the query has settled, the box unchanged for ``SETTLE`` ms (``typed()`` hears each key; a query is new to the
  // box when its first answer is shown) and still what ``current()`` gives, its line then put under the results
  // (``place(line)``). Enter (``enter(query, shown)``) sends it at once, by hand as the button does, when the gate
  // says "auto" or "button" (not "failed": its button asks again): for the answer on the screen (``shown``), its
  // line given back, else with the query's next answer, which ``show`` then gives; the settle's wait for it ends.
  // ``leave()``, the results left before that answer, takes such an Enter back. Never twice for one query in a page.
  // State "button", the hour's share of such searches spent: "Ask LaCuerda for “…” (1 request)", by hand; state
  // "failed", its search failed lately (or three did): the gate's ``why``, and the button. While it runs the line
  // says so ("Searching LaCuerda for “…”"), then what LaCuerda answered, or why the search was refused, and
  // ``done(query)`` asks the page's search again, whose answer the job's end left fresh: that query's line stays
  // under its results, with the button when the gate offers it now (a search refused or failed: the words name it).
  // ``show(gate, query, asks)`` gives the line to put under them, or null. One LaCuerda button at a time: where the
  // page shows Ask LaCuerda for a name its listings don't reach yet (``asks``), the line has no button of its own, and
  // that one's press asks ``ask(query, go)`` first, which sends the search by hand when the gate lets one go
  // (``searchable``) and none is on its way, else leaves the press to the name's page.
  const SETTLE = 1500;
  // Ask LaCuerda, the one LaCuerda button on the screen, a tile: what it asks for, ``name``, and that it is one
  // request; with ``quiet``, under a search that found nothing, what LaCuerda has in the name's place (the box says it).
  const askTile = (name, cls, onclick, quiet) => {
    const go = el("button", "card-row ask-tile " + cls);
    go.type = "button";
    go.setAttribute("aria-label", "Ask LaCuerda for “" + name + "”, 1 request");
    go.append(icoOf("search"), wordsOf("Ask LaCuerda", quiet ? "1 request, songs in Spanish" : "“" + name + "” · 1 request"),
      glyph("chevron"));
    go.addEventListener("click", onclick);
    return go;
  };
  // A tile's glyph square and its words: its name over a short muted line, if any.
  const icoOf = (name) => {
    const ico = el("span", "tile-ico");
    ico.setAttribute("aria-hidden", "true");
    ico.appendChild(glyph(name));
    return ico;
  };
  const wordsOf = (name, said) => {
    const words = el("span", "tile-words");
    words.appendChild(el("span", "tile-name", name));
    if (said) words.append(" ", el("span", "tile-from", said));
    return words;
  };
  // Whether a gate lets LaCuerda's search go by hand now: "auto" (the page would send it by itself) or "button".
  const searchable = (gate) => Boolean(gate && typeof gate === "object" && (gate.state === "auto" ||
    gate.state === "button"));
  const lacuerdaSearcher = (csrf, current, done, place) => {
    const lines = new Map();  // the line of each query's key, the same node from one draw to the next
    const keys = new Map();  // each query's key, as its first gate gave it: a later answer may have none
    const sent = new Set();
    const running = new Set();  // the keys whose search is on its way
    const gates = new Map();  // each query's gate, as its newest answer gave it (null: none)
    let entered = null;  // the query an Enter waits for the answer of
    const firstShown = new Map();
    let lastKey = 0;
    let timer = 0;
    let pending = null;  // { key, query, gate } the timer waits to send
    const lineOf = (key) => {
      if (!lines.has(key)) lines.set(key, el("div", "lacuerda-search"));
      return lines.get(key);
    };
    const send = (gate, query, byHand) => {
      const key = String(gate.key);
      sent.add(key);
      running.add(key);
      const line = lineOf(key);
      const words = el("p", "hint lacuerda-search-said", "Searching LaCuerda for “" + query + "”");
      words.setAttribute("role", "status");
      line.replaceChildren(words);
      searchLaCuerda(csrf, query, byHand, (text) => { words.textContent = text; }).then((asked) => {
        running.delete(key);
        gates.set(query, null);  // what it lets now, the answer done() brings says
        if (asked.error) {
          words.textContent = asked.error;
        } else {
          const job = asked.job && typeof asked.job === "object" ? asked.job : {};
          const said = job.line && typeof job.line === "object" && typeof job.line.text === "string"
            ? job.line.text : "";
          words.textContent = said || "LaCuerda searched.";
        }
        done(query);  // its rows; or, refused or failed, what the gate says now
      });
      return line;
    };
    // A line as the page shows it: without a button of its own while Ask LaCuerda's is on the screen (``asks``); none
    // when it says nothing.
    const drawn = (line, asks) => {
      const go = line.querySelector(".lacuerda-search-go");
      if (asks && go) go.remove();
      return line.firstChild ? line : null;
    };
    // The button that sends it by hand, under what the line says: the gate's ``why``, or what the search this page
    // sent said; while Ask LaCuerda's is on the screen (``asks``), the words alone.
    const offer = (gate, query, asks) => {
      const key = String(gate.key);
      const line = lineOf(key);
      let go = line.querySelector(".lacuerda-search-go");
      if (!go && !sent.has(key)) {
        const why = gate.state === "failed" && typeof gate.why === "string" ? gate.why : "";
        line.replaceChildren(...(why ? [el("p", "hint lacuerda-search-said", why)] : []));
      }
      if (!go && !asks) {
        go = askTile(query, "lacuerda-search-go", () => {
          go.disabled = true;
          send(gate, query, true);
        });
        go.title = "LaCuerda's own search, 1 request. Adding to its catalogue. Enter in the search box sends it too";
        line.appendChild(go);
      }
      return drawn(line, asks);
    };
    const fire = () => {
      timer = 0;
      const wait = pending;
      if (!wait) return;
      if (current() !== wait.query || sent.has(wait.key)) {  // typed on: the next answer says
        pending = null;
        return;
      }
      const settled = Math.max(lastKey, firstShown.get(wait.query) || 0) + SETTLE - performance.now();
      if (settled > 0) {
        timer = setTimeout(fire, settled);
        return;
      }
      pending = null;
      if (navigator.onLine === false) return;  // offline: a search that goes by itself waits for a network
      place(send(wait.gate, wait.query, false));
    };
    // A search by hand of the key's query: the settle's wait for it ends.
    const settled = (key) => {
      if (!pending || pending.key !== key) return;
      clearTimeout(timer);
      timer = 0;
      pending = null;
    };
    // Enter's search, by hand, when the gate sends one (and none went for the query yet): the settle's wait ends.
    const entering = (g, query) => {
      if (!searchable(g) || sent.has(String(g.key))) return null;
      settled(String(g.key));
      return send(g, query, true);
    };
    const show = (gate, query, asks) => {
      const g = gate && typeof gate === "object" && typeof gate.key === "string" && gate.key ? gate : null;
      if (!firstShown.has(query)) firstShown.set(query, performance.now());
      if (g && !keys.has(query)) keys.set(query, String(g.key));
      gates.set(query, g);
      if (entered !== null && current() !== entered) entered = null;  // the box holds another query now
      const wanted = entered === query;
      if (wanted) entered = null;
      const key = g ? String(g.key) : keys.get(query);
      const byHand = g && (g.state === "button" || g.state === "failed");
      if (key && running.has(key)) return lineOf(key);
      const now = wanted ? entering(g, query) : null;  // Enter came before the answer
      if (now) return now;
      // Over: what it said, and the button when the gate still offers a search (refused, failed or cancelled).
      if (key && sent.has(key)) {
        return g && (byHand || g.state === "auto") ? offer(g, query, asks) : drawn(lineOf(key), asks);
      }
      if (key && !byHand && lines.has(key) && lines.get(key).firstChild) {  // offered already
        return drawn(lineOf(key), asks);
      }
      if (!g) return null;
      if (byHand) return offer(g, query, asks);
      if (g.state === "spent") {  // said afresh each time: in an hour, the same query may be sent
        const line = el("div", "lacuerda-search");
        line.appendChild(el("p", "hint lacuerda-search-said", "LaCuerda turned us back, or no more asks this hour. " +
          "Its search waits."));
        return line;
      }
      if (g.state === "auto" && !(pending && pending.key === key && pending.query === query)) {
        clearTimeout(timer);
        pending = { key, query, gate: g };
        timer = setTimeout(fire, SETTLE);
      }
      return null;
    };
    const typed = () => {
      lastKey = performance.now();
      entered = null;
    };
    // Enter for ``query``: its search now, when the answer on the screen is the query's (``shown``) and its gate
    // sends one (the line, to put under the results), else null; or, its answer on its way, with that answer.
    const enter = (query, shown) => {
      if (shown) return gates.has(query) ? entering(gates.get(query), query) : null;
      entered = query;
      return null;
    };
    // The results left (Escape, the ←, the ×): an Enter waiting for the answer is taken back, and the settle's
    // timer sends nothing, as nothing of the sites is on the screen; back in them, the next answer arms it again.
    const leave = () => {
      entered = null;
      clearTimeout(timer);
      timer = 0;
      pending = null;
    };
    // Ask LaCuerda's button pressed (``go``), where it stands for this line's too: the search of ``query`` now, by
    // hand, when its newest gate lets one go and none is on its way (its line put under the results, ``go``
    // disabled: true); else false, and the button reads the name's page.
    const ask = (query, go) => {
      const g = gates.get(query);
      if (!searchable(g) || running.has(String(g.key))) return false;
      settled(String(g.key));
      if (go) go.disabled = true;
      place(send(g, query, true));
      return true;
    };
    return { show, typed, enter, leave, ask };
  };
  // A read that left no songs to list: what the site answered (LaCuerda's, or harptabs.com's: ``harp``), as its
  // request's line says it ("Not read: waiting out LaCuerda until…", "Not found: …"), and its output in the library
  // page's Requests tab.
  const readOutcome = (job, harp) => {
    const j = job && typeof job === "object" ? job : {};
    const line = j.line && typeof j.line === "object" && typeof j.line.text === "string" ? j.line.text : "";
    const site = harp === "ug" ? "UG" : harp ? "harptabs" : "LaCuerda";
    const said = /^(Read|Not read|Not found|Searched|Not searched|Nothing found|Found already): /.test(line)
      ? line + " "
      : site + " gave us none of their songs this time. ";
    const why = el("p", "hint read-outcome", said);
    const id = Number(j.id);
    if (Number.isInteger(id) && id > 0) {
      const details = el("a", null, "See it in the Journal");
      details.href = "/#tab=requests&job=" + id;
      why.appendChild(details);
      why.appendChild(document.createTextNode("."));
    }
    return why;
  };
  // --- what a search says beside its results (/api/search) ------------------------------------------------------
  const SITE_NAMES = { ug: "UG", lacuerda: "LaCuerda", gtptabs: "gtptabs.com", harptabs: "harptabs.com" };
  // An artist's songs on the site whose index names them (``s``, a suggestion: its ``songs`` and ``source``), "212
  // songs on UG"; on harptabs.com, the harmonica tabs their page says they have.
  const songsOn = (s) => {
    const harp = Boolean(s && s.source === "harptabs");
    return (Number(s && s.songs) ? many(s.songs, harp ? "harmonica tab" : "song") : harp ? "harmonica tabs" : "songs") +
      (s && own.call(SITE_NAMES, s.source) ? " on " + SITE_NAMES[s.source] : "");
  };
  // What a suggestion is called, as the line under the search box names the first: an artist's name, a song's title by
  // its artist ("Hotel California by Eagles").
  const meantName = (s) => (s && s.title ? String(s.title) + " by " + String(s.artist || "") : String(s && s.artist || ""));
  // Where caracole looked (``looked``: a site each, its ``source``, ``name``, ``state``, ``label`` and one line of
  // ``detail``) and what it found there, as the row of marks under a search box (countMarks): your songs first, by
  // the page's own logo, then each site that found something (sourceMark), in the order caracole searches them, its
  // name in full from 720 px where the row has room for it on one line (fitCounts), and the count beside it (foundOn),
  // in the text's colour, its state in a glyph as well as a colour, never in a colour alone: amber and a pie with a
  // slice cut where its index is read in part, a dashed edge where it is empty yet. Then the others, whatever their
  // state, in one quiet mark, "0 on 4 more": a site at 0, one turned off (it is searched
  // nowhere, so it finds nothing); each one's name and state in its words for a screen reader ("gtptabs.com ·
  // catalogue empty"), its count, state and detail in its tooltip ("0 on gtptabs.com · catalogue empty",
  // "gametabs.net: off").
  // No row at all when every count is 0 (the list's line says so). A mark is no control: its name for a screen reader
  // says it all ("7 on LaCuerda · index in part, up to C"), its tooltip that and its detail, which is its description
  // too. drawCountMarks draws the row; countsSaid says the counts in words, those that aren't 0, for the
  // line a screen reader hears as the answer comes.
  const STATES = ["done", "partial", "empty", "off"];
  const SEARCHED = ["done", "partial", "empty"];
  const stateOf = (s) => (STATES.indexOf(s.state) >= 0 ? s.state : "off");
  const siteName = (s) => String(s.name || s.label || s.source || "");
  const sitesOf = (looked) => listOf(looked).filter((x) => x && typeof x === "object");
  // What a site found in an answer of /api/search (its songs, and its artists'): its songs, as the library page's
  // lines show them, one a song however many of its lists name it (an artist's most tabbed among the songs a query
  // names, by the identity key's two parts), and an artist none of whose songs is listed (a LaCuerda artist whose page
  // caracole hasn't read) one; a row with no keys (a page of a title alone) one.
  const FOUND_IN = { ug: ["index", "artists"], gtptabs: ["gtptabs"], lacuerda: ["lacuerda", "lacuerda_artists"],
    harptabs: ["harptabs", "harptabs_artists"], gametabs: ["gametabs"], ireal: ["ireal"] };
  const rowsOf = (value) => listOf(value).filter((x) => x && typeof x === "object");
  const foundOn = (data, source) => {
    const [songs, artists] = own.call(FOUND_IN, source) ? FOUND_IN[source] : [];
    const seen = new Set();
    let n = 0;
    const song = (row) => {
      const keyed = typeof row.artist_key === "string" && typeof row.title_key === "string" && row.title_key;
      const key = keyed ? row.artist_key + "/" + row.title_key : null;
      if (key !== null && seen.has(key)) return;
      if (key !== null) seen.add(key);
      n += 1;
    };
    rowsOf(data[songs]).forEach(song);
    for (const a of artists ? rowsOf(data[artists]) : []) {
      const top = rowsOf(a.top);
      if (top.length) top.forEach(song);
      else n += 1;
    }
    return n;
  };
  const number = (n) => Number(n || 0).toLocaleString("en");
  const yoursSaid = (n) => number(n) + " of your songs";
  // A site's name and its state in words ("LaCuerda · index in part, up to C", "gtptabs.com · catalogue empty",
  // "gametabs.net: off"; its name alone where its index was searched whole), and that after its count ("0 on
  // gtptabs.com · catalogue empty"; "gametabs.net: off", which was searched nowhere).
  const siteSaid = (s) => {
    const name = siteName(s);
    const state = stateOf(s);
    if (state === "off") return name + ": off";
    if (state === "empty") return name + " · catalogue empty";
    if (state !== "partial") return name;
    const label = String(s.label || "");
    const how = label.indexOf(name + ": ") === 0 ? label.slice(name.length + 2) : "";
    return name + " · catalogue in part" + (how && how !== "in part" ? ", " + how : "");
  };
  const countSaid = (s, n) => (stateOf(s) === "off" ? siteSaid(s) : number(n) + " on " + siteSaid(s));
  const named = (mark, said) => {
    if (mark.localName === "img") {
      mark.setAttribute("alt", said);
    } else {
      mark.setAttribute("role", "img");
      mark.setAttribute("aria-label", said);
      mark.removeAttribute("aria-hidden");
    }
    mark.removeAttribute("title");  // the mark's item's, around it: with its detail
    return mark;
  };
  const shownOnly = (node) => {
    node.setAttribute("aria-hidden", "true");  // the mark's name says it
    return node;
  };
  const countOf = (item, n) => {
    item.dataset.n = String(Number(n) || 0);
    item.appendChild(shownOnly(el("span", "count-n", number(n))));
  };
  // What each site of an answer (``d``, /api/search's) found: its songs where the page counts them itself (``found``:
  // the library page, its lines, those "+ N more" listed too), else foundOn's; none where it wasn't searched (turned
  // off). In ``looked``'s order, each with its state.
  const foundIn = (d, found, source) => (found && own.call(found, source) ? Number(found[source]) || 0
    : foundOn(d, source));
  const foundAt = (d, found) => sitesOf(d.looked).map((s) => {
    const state = stateOf(s);
    const source = String(s.source || "");
    return { s, state, source, n: SEARCHED.indexOf(state) >= 0 ? foundIn(d, found, source) : 0 };
  });
  // The marks of an answer (``data``), each a list's item; ``yours``, how many of your songs it shows, for the first
  // (none where it is null); ``found``, as foundAt has it. None at all when every count is 0.
  const countMarks = (data, yours, found) => {
    const d = data && typeof data === "object" ? data : {};
    const sites = foundAt(d, found);
    if (!(Number(yours) > 0) && sites.every((x) => !(x.n > 0))) return [];
    const items = [];
    if (yours !== null && yours !== undefined) {
      const said = yoursSaid(yours);
      const item = el("li", "count-mark yours");
      Object.assign(item.dataset, { source: "library", state: "done" });
      item.title = said;
      const page = document.querySelector("svg.mark");  // the page's own logo, in its bar
      const mark = page ? page.cloneNode(true) : el("span", "source letters", "c");
      mark.setAttribute("class", page ? "yours-mark" : "source letters");
      item.appendChild(named(mark, said));
      countOf(item, yours);
      items.push(item);
    }
    const rest = [];
    for (const { s, state, source, n } of sites) {
      if (!(n > 0)) {
        rest.push(s);
        continue;
      }
      const said = countSaid(s, n);
      const item = el("li", "count-mark");
      Object.assign(item.dataset, { source, state });
      const mark = sourceMark(source) || el("span", "source letters", siteName(s).slice(0, 2).toUpperCase());
      item.appendChild(named(mark, said));
      item.title = s.detail ? said + "\n" + String(s.detail) : said;
      if (s.detail) mark.setAttribute("aria-description", String(s.detail));
      item.appendChild(shownOnly(el("span", "count-name", siteName(s))));
      countOf(item, n);
      if (state === "partial") item.appendChild(glyph("part"));
      items.push(item);
    }
    if (rest.length) {
      const said = "0 on " + number(rest.length) + " more";
      const item = el("li", "count-mark rest");
      Object.assign(item.dataset, { source: "rest", n: "0" });
      item.append(shownOnly(el("span", "count-rest", said)),
        el("span", "visually-hidden", said + ": " + rest.map(siteSaid).join("; ")));
      item.title = rest.map((s) => countSaid(s, 0) + (s.detail ? "\n" + String(s.detail) : "")).join("\n\n");
      items.push(item);
    }
    return items;
  };
  // Whether the row's marks name their sites in full (shown from 720 px): only while they all fit on one line, else
  // the list is ``short``, their marks alone; fitted again as the list's room changes (its parent's width, once a
  // frame: a fit inside the observer's callback would resize what it observes).
  const fitted = typeof WeakSet === "function" ? new WeakSet() : null;
  const fitCounts = (list) => {
    if (!list) return;
    if (fitted && !fitted.has(list) && typeof ResizeObserver === "function") {
      fitted.add(list);
      let asked = false;
      const watch = new ResizeObserver(() => {
        if (asked) return;
        asked = true;
        requestAnimationFrame(() => {
          asked = false;
          fitCounts(list);
        });
      });
      watch.observe(list);
      if (list.parentElement) watch.observe(list.parentElement);
    }
    list.classList.remove("short");
    const name = list.querySelector(".count-name");
    if (!name || !name.getClientRects().length) return;
    const tops = new Set(Array.from(list.children, (item) => item.offsetTop));
    if (tops.size > 1) list.classList.add("short");
  };
  // The row of an answer's marks drawn into ``list`` (a ``ul.counts``): hidden when there are none,
  // its sites named where they fit. The marks drawn.
  const drawCountMarks = (list, data, yours, found) => {
    const items = countMarks(data, yours, found);
    list.replaceChildren(...items);
    list.hidden = !items.length;
    fitCounts(list);
    return items;
  };
  // The same in words, the sites that found something alone: "1 of your songs · 7 on Ultimate Guitar · 5 on
  // gametabs.net", or "Nothing in your songs or the site catalogues" ("1 of your songs · nothing in the sites'
  // indexes"). One turned off, the owner's own choice, goes unsaid here: the rest's words and its tooltip say it.
  const countsSaid = (data, yours, found) => {
    const d = data && typeof data === "object" ? data : {};
    const mine = Number(yours) > 0 ? [yoursSaid(yours)] : [];
    const at = foundAt(d, found);
    const sites = at.filter((x) => x.n > 0).map((x) => number(x.n) + " on " + siteName(x.s));
    return mine.concat(sites.length ? sites
      : [mine.length ? "nothing in the site catalogues" : "Nothing in your songs or the site catalogues"]).join(" · ");
  };
  // Why the query may name an artist the Ultimate Guitar index can't see (``unseen``), folded: what to paste into
  // overrides.toml, and the line that adds a song by its title; or, where the answer says its own way (``said``: the
  // phone's, which has neither overrides.toml nor a nightly run), those words alone.
  const whyUnseen = (unseen, query) => {
    const u = unseen && typeof unseen === "object" ? unseen : null;
    if (!u) return null;
    const fold = el("details", "why-unseen");
    const head = fold.appendChild(el("summary", "card-row"));
    head.append(icoOf("question"), wordsOf("Why isn't it found?"));
    if (u.said) {
      fold.appendChild(el("p", null, String(u.said)));
      return fold;
    }
    fold.appendChild(el("p", null, "UG's sitemaps name some artists by a number only, mostly names with " +
      "accents or non-Latin letters (Joaquín Sabina, Maná, 宋冬野), so we can't see their tabs. If “" + query +
      "” is one, find their page on ultimate-guitar.com and paste its address into overrides.toml:"));
    const entry = el("pre");
    entry.appendChild(el("code", null, String(u.entry || "")));
    fold.appendChild(entry);
    fold.appendChild(el("p", null, "The nightly run then looks there for their songs."));
    if (u.add) {
      const title = el("p", null, "A title needs its artist too: ");
      title.appendChild(el("code", null, String(u.add)));
      title.appendChild(document.createTextNode("."));
      fold.appendChild(title);
    }
    return fold;
  };
  // The read of a name LaCuerda's listings don't reach yet (``lacuerda_unlisted``: { name, letter }), one request:
  // ``ask(button)``; ``quiet`` (askTile): the tile leaves the name out, the search having found nothing. The one
  // LaCuerda button on the screen: the page's ``ask`` sends LaCuerda's search first, while its gate lets one go
  // (lacuerdaSearcher's ``ask``), as the tooltip says when the answer's gate does (``search``, the query).
  const askLaCuerda = (unlisted, ask, quiet, search) => {
    const u = unlisted && typeof unlisted === "object" ? unlisted : null;
    if (!u) return null;
    const name = String(u.name || "");
    const letter = String(u.letter || "");
    const go = askTile(name, "ask-lacuerda", (e) => ask(e.currentTarget), quiet);
    go.title = search
      ? "LaCuerda's own search for “" + search + "”, 1 request. Its songs join our copy of its catalogue. " +
        "Once asked, we read its page for “" + name + "” instead: its list doesn't reach " + letter + " yet. " +
        "Enter in the search box sends it too."
      : "LaCuerda's list doesn't reach " + letter + " yet. We read its page for “" + name + "”, 1 request.";
    return go;
  };
  // A search that found nothing on the sites, as a group of its own, last: its heading alone, "Nothing found in your
  // songs or the site catalogues" ("in the site catalogues" where songs of yours show, ``yours``, under a heading of
  // their own), Enter's place as a result's line is. What may find more are the page's tiles under it: the request by
  // name, and notesLine's. Where caracole looked is the row of marks under the box (countMarks).
  const nothingFound = (query, yours) => {
    const box = el("section", "nothing");
    box.dataset.query = String(query);
    rowSerial += 1;
    const line = el("article", "miss-box");
    line.tabIndex = -1;
    const head = el("h2", "card-label miss-said", "Nothing found");
    head.append(" ", el("em", null, "in " + (yours ? "" : "your songs or ") + "the site catalogues"));
    head.id = "nothing-" + rowSerial;
    box.setAttribute("aria-labelledby", head.id);
    line.appendChild(head);
    box.appendChild(line);
    return box;
  };
  // Under the results and the request by name, what may find more, a tile each: Ask LaCuerda while its listings don't
  // reach the name (``does.ask(button)``, LaCuerda's search first while its gate, ``data.lacuerda_search``, lets
  // one go), and why caracole may not see an artist, folded (``does.unfolded``: open from the start, the same query
  // drawn again); ``does.quiet``: the search found nothing (askTile). None when neither: null.
  const notesLine = (data, query, does) => {
    const d = data && typeof data === "object" ? data : {};
    const ask = Boolean(d.lacuerda_unlisted && does.ask);
    if (!ask && !d.unseen) return null;
    const line = el("div", "notes-line");
    if (ask) {
      line.appendChild(askLaCuerda(d.lacuerda_unlisted, does.ask, does.quiet,
        searchable(d.lacuerda_search) ? query : null));
    }
    const why = whyUnseen(d.unseen, query);
    if (why) {
      why.open = Boolean(does.unfolded);
      line.appendChild(why);
    }
    return line;
  };
  return { resultRow, sourceMark, siteMarks, glyph, link, safeHref, titleLink, artistSearch, button, fetchIcon, many,
    dayLong, shortKey, instrumentBadges, readArtistPage, searchLaCuerda, lacuerdaSearcher, readOutcome, indexLine, titleLine,
    songsOn, meantName, countMarks, fitCounts, drawCountMarks, countsSaid, nothingFound, notesLine,
    infoTip, tapTip };
};
